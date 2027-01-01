import pytest

from src import agent, llm
from src.memory import Memory
from src.tools.registry import Tools


def tool_call(name, arguments, call_id='c1'):
    return {
        'id': call_id,
        'type': 'function',
        'function': {'name': name, 'arguments': arguments},
    }


def make_fake_llm(monkeypatch, responses):
    calls = []
    scripted = list(responses)

    def fake_chat(memory, tools):
        calls.append({
            'messages': memory.get_messages(),
            'tools': tools,
        })
        if not scripted:
            raise AssertionError('fake llm ran out of responses')
        item = scripted.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(llm, 'chat', fake_chat)
    return calls


def test_direct_final_answer(tmp_path, monkeypatch):
    calls = make_fake_llm(monkeypatch, [{'role': 'assistant', 'content': '你好'}])
    memory = Memory()
    tools = Tools(tmp_path)

    result = agent.run('hi', memory, tools)

    assert result == '你好'
    assert len(calls) == 1
    assert [m['role'] for m in memory.get_messages()] == ['user', 'assistant']
    assert calls[0]['messages'][0] == {'role': 'user', 'content': 'hi'}
    assert {item['function']['name'] for item in calls[0]['tools']} == {
        'read_file', 'write_file', 'apply_patch', 'list_dir', 'find_files', 'grep',
        'web_search', 'web_fetch', 'clock',
    }


def test_tool_call_then_final(tmp_path, monkeypatch):
    (tmp_path / 'a.txt').write_text('hello\n', encoding='utf-8')
    make_fake_llm(monkeypatch, [
        {'role': 'assistant', 'content': None, 'tool_calls': [
            tool_call('read_file', '{"path": "a.txt"}'),
        ]},
        {'role': 'assistant', 'content': '读完了'},
    ])
    memory = Memory()
    result = agent.run('读 a.txt', memory, Tools(tmp_path))

    assert result == '读完了'
    messages = memory.get_messages()
    assert [m['role'] for m in messages] == ['user', 'assistant', 'tool', 'assistant']
    assert messages[2]['tool_call_id'] == 'c1'
    assert '1| hello' in messages[2]['content']


def test_multiple_tool_calls_in_one_message(tmp_path, monkeypatch):
    (tmp_path / 'a.txt').write_text('a\n', encoding='utf-8')
    make_fake_llm(monkeypatch, [
        {'role': 'assistant', 'content': None, 'tool_calls': [
            tool_call('read_file', '{"path": "a.txt"}', 'c1'),
            tool_call('list_dir', '{"path": "."}', 'c2'),
        ]},
        {'role': 'assistant', 'content': 'done'},
    ])
    memory = Memory()
    result = agent.run('x', memory, Tools(tmp_path))

    assert result == 'done'
    tool_messages = [m for m in memory.get_messages() if m['role'] == 'tool']
    assert [m['tool_call_id'] for m in tool_messages] == ['c1', 'c2']


def test_invalid_json_arguments_return_error_result(tmp_path, monkeypatch):
    calls = make_fake_llm(monkeypatch, [
        {'role': 'assistant', 'content': None, 'tool_calls': [
            tool_call('read_file', '{bad'),
        ]},
        {'role': 'assistant', 'content': 'ok'},
    ])
    memory = Memory()
    result = agent.run('x', memory, Tools(tmp_path))

    assert result == 'ok'
    assert len(calls) == 2
    tool_message = [m for m in memory.get_messages() if m['role'] == 'tool'][0]
    assert '不是合法 JSON' in tool_message['content']


def test_non_object_arguments_return_error_result(tmp_path, monkeypatch):
    make_fake_llm(monkeypatch, [
        {'role': 'assistant', 'content': None, 'tool_calls': [
            tool_call('read_file', '["a.txt"]'),
        ]},
        {'role': 'assistant', 'content': 'ok'},
    ])
    memory = Memory()
    agent.run('x', memory, Tools(tmp_path))
    tool_message = [m for m in memory.get_messages() if m['role'] == 'tool'][0]
    assert '必须是 JSON 对象' in tool_message['content']


def test_unknown_tool_returns_error_result(tmp_path, monkeypatch):
    make_fake_llm(monkeypatch, [
        {'role': 'assistant', 'content': None, 'tool_calls': [
            tool_call('nope', '{}'),
        ]},
        {'role': 'assistant', 'content': 'ok'},
    ])
    memory = Memory()
    agent.run('x', memory, Tools(tmp_path))
    tool_message = [m for m in memory.get_messages() if m['role'] == 'tool'][0]
    assert '未知工具 nope' in tool_message['content']


def test_reasoning_content_is_kept_in_memory(tmp_path, monkeypatch):
    make_fake_llm(monkeypatch, [
        {'role': 'assistant', 'content': None, 'reasoning_content': '先想一下', 'tool_calls': [
            tool_call('list_dir', '{"path": "."}'),
        ]},
        {'role': 'assistant', 'content': 'ok', 'reasoning_content': '收尾'},
    ])
    memory = Memory()
    agent.run('x', memory, Tools(tmp_path))
    assistant_messages = [m for m in memory.get_messages() if m['role'] == 'assistant']
    assert assistant_messages[0]['reasoning_content'] == '先想一下'
    assert assistant_messages[1]['reasoning_content'] == '收尾'


def test_llm_exception_rolls_back_turn(tmp_path, monkeypatch):
    make_fake_llm(monkeypatch, [RuntimeError('网络挂了')])
    memory = Memory()
    memory.add({'role': 'system', 'content': 'sys'})

    with pytest.raises(RuntimeError, match='网络挂了'):
        agent.run('hi', memory, Tools(tmp_path))

    assert memory.get_messages() == [{'role': 'system', 'content': 'sys'}]


def test_llm_exception_after_tool_step_rolls_back_whole_turn(tmp_path, monkeypatch):
    (tmp_path / 'a.txt').write_text('a\n', encoding='utf-8')
    make_fake_llm(monkeypatch, [
        {'role': 'assistant', 'content': None, 'tool_calls': [
            tool_call('read_file', '{"path": "a.txt"}'),
        ]},
        RuntimeError('第二步挂了'),
    ])
    memory = Memory()
    memory.add({'role': 'system', 'content': 'sys'})

    with pytest.raises(RuntimeError):
        agent.run('hi', memory, Tools(tmp_path))

    assert memory.get_messages() == [{'role': 'system', 'content': 'sys'}]


def test_max_steps_limit(tmp_path, monkeypatch):
    calls = make_fake_llm(monkeypatch, [
        {'role': 'assistant', 'content': None, 'tool_calls': [
            tool_call('list_dir', '{"path": "."}'),
        ]},
        {'role': 'assistant', 'content': None, 'tool_calls': [
            tool_call('list_dir', '{"path": "."}'),
        ]},
    ])
    memory = Memory()
    result = agent.run('x', memory, Tools(tmp_path), max_steps=2)

    assert len(calls) == 2
    assert '已达工具调用上限（2 轮）' in result

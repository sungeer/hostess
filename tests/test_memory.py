from src.memory import Memory


def test_add_and_get_returns_copy():
    memory = Memory()
    memory.add({'role': 'user', 'content': 'hi'})
    messages = memory.get_messages()
    assert messages == [{'role': 'user', 'content': 'hi'}]
    messages.append({'role': 'assistant', 'content': 'x'})
    assert len(memory.get_messages()) == 1


def test_drop_last():
    memory = Memory()
    memory.add({'role': 'user', 'content': 'a'})
    memory.add({'role': 'assistant', 'content': 'b'})
    memory.drop_last()
    assert memory.get_messages() == [{'role': 'user', 'content': 'a'}]
    memory.clear()
    memory.drop_last()
    assert memory.get_messages() == []


def test_truncate():
    memory = Memory()
    for i in range(4):
        memory.add({'role': 'user', 'content': str(i)})
    memory.truncate(2)
    assert [m['content'] for m in memory.get_messages()] == ['0', '1']
    memory.truncate(10)
    assert len(memory.get_messages()) == 2


def test_clear():
    memory = Memory()
    memory.add({'role': 'user', 'content': 'a'})
    memory.clear()
    assert memory.get_messages() == []

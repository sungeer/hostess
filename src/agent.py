import json

from src import llm
from src.memory import Memory
from src.tools.registry import Tools
from src.tools.result import ToolResult

MAX_STEPS = 100


def _run_tool(tools: Tools, call: dict) -> ToolResult:
    """解析一条 tool_call 并执行，参数错误也返回错误结果不抛异常。"""
    function = call.get('function') or {}
    name = function.get('name') or ''
    raw_args = function.get('arguments') or '{}'

    try:
        args = json.loads(raw_args)
    except json.JSONDecodeError as exc:
        return ToolResult.error(f'错误：工具 {name} 参数不是合法 JSON — {exc}')

    if not isinstance(args, dict):
        return ToolResult.error(f'错误：工具 {name} 参数必须是 JSON 对象')

    return tools.execute(name, args)


def run(user_input: str, memory: Memory, tools: Tools, max_steps: int = MAX_STEPS) -> str:
    """一次用户输入对应的工具调用循环。"""
    before = len(memory.get_messages())
    memory.add({'role': 'user', 'content': user_input})

    try:
        for step in range(1, max_steps + 1):
            print(f'* [step-{step}] touch llm, start', flush=True)

            message = llm.chat(memory, tools.schemas())
            memory.add(message)

            tool_calls = message.get('tool_calls') or []

            if not tool_calls:
                content = message.get('content') or ''
                print(f'* [step-{step}] final, end', flush=True)
                return content

            for call in tool_calls:
                name = (call.get('function') or {}).get('name', '')
                print(f'* [step-{step}] tool call, name={name}', flush=True)

                result = _run_tool(tools, call)
                print(f'* [step-{step}] tool result, result={str(result)[:100]}', flush=True)

                memory.add({
                    'role': 'tool',
                    'tool_call_id': call.get('id', ''),
                    'content': str(result),
                })
    except Exception:
        memory.truncate(before)
        raise

    return f'* 已达工具调用上限（{max_steps} 轮），本轮中断。可以回复「继续」接着做。'

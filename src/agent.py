import json

from rich.console import Console

from src import llm
from src.memory import Memory
from src.tools.registry import Tools
from src.tools.result import ToolResult

console = Console()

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


def run(user_input: str, memory: Memory, tools: Tools) -> str:
    """一次用户输入对应的工具调用循环，直到模型给出最终答案或被打断。"""
    before = len(memory.get_messages())
    memory.add({'role': 'user', 'content': user_input})

    step = 0
    try:
        while True:
            step += 1
            console.print(f'[dim]* \[step-{step}] touch llm[/dim]')

            message = llm.chat(memory, tools.schemas())
            memory.add(message)

            tool_calls = message.get('tool_calls') or []

            if not tool_calls:
                content = message.get('content') or ''
                console.print(f'[green]* \[step-{step}] final[/green]')
                return content

            for call in tool_calls:
                name = (call.get('function') or {}).get('name', '')
                console.print(f'[cyan]* \[step-{step}] tool use, name={name}[/cyan]')

                result = _run_tool(tools, call)

                memory.add({
                    'role': 'tool',
                    'tool_call_id': call.get('id', ''),
                    'content': str(result),
                })
    except (KeyboardInterrupt, Exception):
        memory.truncate(before)
        raise

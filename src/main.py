import os

from src import settings
from src.agent import run as run_agent
from src.http import httpx
from src.memory import Memory
from src.prompt import system_prompt
from src.tools.registry import Tools


def main() -> None:
    if not (settings.LLM_BASE_URL and settings.LLM_KEY and settings.LLM_MODEL):
        print('* 缺少模型配置：请在 .env 里设置 LLM_BASE_URL / LLM_KEY / LLM_MODEL')
        return

    httpx.init()

    print('* An agentic tool that lives in your terminal.')
    print('* Press /exit to quit, /clear to clear memory')

    workspace = os.getcwd()
    tools = Tools(workspace)

    prompt = system_prompt.replace(
        '{workspace}', workspace.replace(os.sep, '/')
    )

    system_message = {
        'role': 'system',
        'content': prompt,
    }
    memory = Memory()
    memory.add(system_message)

    while True:
        try:
            user_input = input('\n> ').strip()
        except (EOFError, KeyboardInterrupt):
            httpx.close()
            print('\n* Bye！')
            break

        if not user_input:
            continue

        if user_input.lower() in ('/exit', '/q', '/quit'):
            httpx.close()
            print('\n* Bye！')
            break

        if user_input.lower() == '/clear':
            memory.clear()
            memory.add(system_message)
            print('* clear memory')
            continue

        try:
            result = run_agent(user_input, memory, tools)
        except Exception as exc:
            print(f'● this is error:\n{exc}')
            continue

        print(f'● {result}')

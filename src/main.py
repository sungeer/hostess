import os
import time

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from src import settings
from src.agent import run as run_agent
from src.memory import Memory
from src.project_rules import load_project_rules
from src.prompt import system_prompt
from src.tools.registry import Tools


def main() -> None:
    console = Console()

    if not (settings.LLM_BASE_URL and settings.LLM_KEY and settings.LLM_MODEL):
        console.print(
            '[red]* 缺少模型配置：请在 .env 里设置 '
            'LLM_BASE_URL / LLM_KEY / LLM_MODEL[/red]'
        )
        return

    console.print(Panel.fit(
        'An agentic tool that lives in your terminal.\n'
        'Press /exit to quit, /clear to clear memory'
    ))

    workspace = os.getcwd()
    tools = Tools(workspace)

    prompt = system_prompt.replace(
        '{workspace}', workspace.replace(os.sep, '/')
    ).replace(
        '{project_rules}', load_project_rules(workspace) or '（无）',
    )

    system_message = {
        'role': 'system',
        'content': prompt,
    }
    memory = Memory()
    memory.add(system_message)

    last_interrupt = 0.0

    while True:
        try:
            user_input = input('\n> ').strip()
        except EOFError:
            print('\n* Bye！')
            break
        except KeyboardInterrupt:
            now = time.monotonic()
            if now - last_interrupt <= 2.0:
                print('\n* Bye！')
                break
            last_interrupt = now
            console.print('\n* 再按一次 Ctrl+C 退出')
            continue

        if not user_input:
            continue

        if user_input.lower() in ('/exit', '/q', '/quit'):
            print('\n* Bye！')
            break

        if user_input.lower() == '/clear':
            memory.clear()
            memory.add(system_message)
            print('* clear memory')
            continue

        try:
            result = run_agent(user_input, memory, tools)
        except KeyboardInterrupt:
            console.print('\n* 已中断')
            continue
        except Exception as exc:
            console.print(Panel(str(exc), title='Error', border_style='red'))
            continue

        console.print(Markdown(result))

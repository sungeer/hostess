import requests

from src import settings
from src.memory import Memory

TIMEOUT = (5.0, 300.0)


def chat(memory: Memory, tools: list) -> dict:
    """调用 chat completions，返回 assistant message（含 reasoning_content / tool_calls）。"""
    url = f'{settings.LLM_BASE_URL}/chat/completions'

    headers = {
        'Authorization': f'Bearer {settings.LLM_KEY}',
        'Content-Type': 'application/json',
    }

    payload = {
        'model': settings.LLM_MODEL,
        'messages': memory.get_messages(),
        'max_completion_tokens': 131072,
        'temperature': 1.0,
        'top_p': 0.95,
        'tools': tools,
        'tool_choice': 'auto',
        'stream': False,
        'thinking': {
            'type': 'enabled'
        }
    }

    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=TIMEOUT
    )

    if response.status_code >= 400:
        raise RuntimeError(f'LLM 返回 HTTP {response.status_code}：{response.text[:500]}')

    data = response.json()
    choices = data.get('choices') or []
    if not choices:
        raise RuntimeError(f'LLM 响应缺少 choices：{str(data)[:500]}')

    message = choices[0].get('message')
    if not isinstance(message, dict):
        raise RuntimeError('LLM 响应 message 格式异常')
    return message

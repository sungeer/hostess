import time

import requests

from src import settings
from src.memory import Memory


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

    # just retry 1
    for attempt in range(2):
        retryable_status = {429, 500, 502, 503, 504}

        try:
            response = requests.post(
                url, headers=headers,
                json=payload,
                timeout=(5.0, 300.0)
            )
            if response.status_code in retryable_status and attempt == 0:
                if response.status_code == 429:
                    wait = int(response.headers.get('Retry-After', 3))
                else:
                    wait = 1
                time.sleep(wait)
                continue

            response.raise_for_status()
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            if attempt == 0:
                time.sleep(1)
                continue
            raise RuntimeError(f'LLM 重试失败\n{e}')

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

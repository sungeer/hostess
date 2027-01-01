import re
from urllib.parse import parse_qs, unquote, urlparse

from src.http import httpx
from src.tools.result import ToolResult
from src.tools.web_common import normalize, strip_tags

DEFAULT_COUNT = 5
MAX_COUNT = 10
SEARCH_URL = 'https://duckduckgo.com/html/'
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
TIMEOUT = 20.0

NAME = 'web_search'
DESCRIPTION = '在线搜索网页，返回标题、URL 和摘要；需要读具体页面内容时用 web_fetch。'
PARAMETERS = {
    'type': 'object',
    'properties': {
        'query': {'type': 'string', 'minLength': 1, 'description': '搜索关键词'},
        'count': {
            'type': 'integer', 'minimum': 1, 'maximum': MAX_COUNT,
            'description': f'最多返回条数，默认 {DEFAULT_COUNT}',
        },
    },
    'required': ['query'],
    'additionalProperties': False,
}


def _decode_url(href: str) -> str:
    """DuckDuckGo 结果链接是重定向地址，解析出真实的 uddg 参数。"""
    parsed = urlparse('https:' + href if href.startswith('//') else href)
    return unquote(parse_qs(parsed.query).get('uddg', [href])[0])


def _parse_results(text: str) -> list[dict]:
    titles = re.findall(
        r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', text,
    )
    snippets = re.findall(r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>', text, re.S)
    items = []
    for index, (href, title) in enumerate(titles):
        snippet = snippets[index] if index < len(snippets) else ''
        items.append({
            'title': normalize(strip_tags(title)),
            'url': _decode_url(href),
            'content': normalize(strip_tags(snippet)),
        })
    return items


def _format_results(query: str, items: list[dict], count: int) -> str:
    if not items:
        return f'未找到关于「{query}」的结果'
    lines = [f'「{query}」的搜索结果：', '']
    for index, item in enumerate(items[:count], 1):
        lines.append(f'{index}. {item["title"]}')
        lines.append(f'   {item["url"]}')
        if item['content']:
            lines.append(f'   {item["content"]}')
    return '\n'.join(lines)


def run(workspace, query: str, count: int = DEFAULT_COUNT) -> ToolResult:
    try:
        client = httpx.get_client()
        response = client.get(
            SEARCH_URL,
            params={'q': query},
            headers={'User-Agent': USER_AGENT},
            timeout=TIMEOUT,
            follow_redirects=True,
        )
    except RuntimeError as exc:
        return ToolResult.error(f'错误：HTTP 客户端未初始化 — {exc}')
    except Exception as exc:
        return ToolResult.error(f'错误：搜索失败 — {exc}')

    if response.status_code >= 400:
        return ToolResult.error(f'错误：搜索失败（HTTP {response.status_code}）')

    items = _parse_results(response.text)
    return ToolResult(_format_results(query, items, count))

import html
import re
from urllib.parse import urlparse


def strip_tags(text: str) -> str:
    """去掉 HTML 标签、脚本和样式，返回纯文本。"""
    text = re.sub(r'<script[\s\S]*?</script>', '', text, flags=re.I)
    text = re.sub(r'<style[\s\S]*?</style>', '', text, flags=re.I)
    text = re.sub(r'<[^>]+>', '', text)
    return html.unescape(text).strip()


def normalize(text: str) -> str:
    """压缩行内多余空白，合并连续空行。"""
    text = re.sub(r'[ \t]+', ' ', text)
    return re.sub(r'\n{3,}', '\n\n', text).strip()


def validate_url(url: str) -> tuple[bool, str]:
    """校验 http/https URL 且带域名，返回 (是否合法, 错误信息)。"""
    try:
        parsed = urlparse(url)
    except ValueError as exc:
        return False, str(exc)
    if parsed.scheme not in ('http', 'https'):
        return False, f"只允许 http/https，得到 '{parsed.scheme or '无'}'"
    if not parsed.netloc:
        return False, '缺少域名'
    return True, ''

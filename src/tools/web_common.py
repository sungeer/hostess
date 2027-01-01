import html
import ipaddress
import re
import socket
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


# SSRF 拦截段：回环、私有、链路本地、组播、保留地址。
# 故意不拦截 198.18.0.0/15 —— FlClash fake-ip 模式会把所有域名解析到该段，
# 拦截它会导致所有经代理的域名请求被误杀。
_BLOCKED_NETWORKS = [
    ipaddress.ip_network('0.0.0.0/8'),
    ipaddress.ip_network('10.0.0.0/8'),
    ipaddress.ip_network('100.64.0.0/10'),
    ipaddress.ip_network('127.0.0.0/8'),
    ipaddress.ip_network('169.254.0.0/16'),
    ipaddress.ip_network('172.16.0.0/12'),
    ipaddress.ip_network('192.168.0.0/16'),
    ipaddress.ip_network('224.0.0.0/4'),
    ipaddress.ip_network('240.0.0.0/4'),
    ipaddress.ip_network('::/128'),
    ipaddress.ip_network('::1/128'),
    ipaddress.ip_network('::ffff:0:0/96'),
    ipaddress.ip_network('64:ff9b::/96'),
    ipaddress.ip_network('64:ff9b:1::/48'),
    ipaddress.ip_network('2001::/32'),  # Teredo
    ipaddress.ip_network('2002::/16'),  # 6to4
    ipaddress.ip_network('fc00::/7'),
    ipaddress.ip_network('fe80::/10'),
    ipaddress.ip_network('ff00::/8'),
]

_NUMERIC_IP_LABEL_RE = re.compile(r'^(?:0x[0-9a-f]+|[0-9]+)$')


def _normalize_addr(addr):
    """把 IPv4-mapped IPv6（::ffff:127.0.0.1）归一化回 IPv4，否则内网判断会漏。"""
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        return addr.ipv4_mapped
    return addr


def _is_blocked_addr(addr) -> bool:
    normalized = _normalize_addr(addr)
    if normalized.is_multicast or normalized.is_reserved:
        return True
    return any(normalized in net for net in _BLOCKED_NETWORKS)


def _is_non_canonical_ip_literal(hostname: str) -> bool:
    """是否是绕过形式的 IP 字面量（0x7f000001、2130706433、127.1 等）。"""
    if not hostname:
        return True
    try:
        socket.inet_aton(hostname)
        return True
    except OSError:
        pass
    labels = hostname.split('.')
    if any(not label for label in labels):
        return True
    return (
        all(_NUMERIC_IP_LABEL_RE.fullmatch(label) is not None for label in labels)
        or labels[-1].isdigit()
    )


def validate_url_target(url: str) -> tuple[bool, str]:
    """SSRF 防护：校验 URL 目标不是内网/保留地址，返回 (是否合法, 错误信息)。"""
    try:
        parsed = urlparse(url)
    except ValueError as exc:
        return False, str(exc)
    if parsed.scheme not in ('http', 'https'):
        return False, f"只允许 http/https，得到 '{parsed.scheme or '无'}'"
    try:
        host = parsed.hostname
    except ValueError as exc:
        return False, f'URL 不合法 — {exc}'
    if not host:
        return False, '缺少域名'
    if any(char.isspace() for char in host):
        return False, '主机名含空白字符'

    host = host.rstrip('.').lower()

    # localhost 直接拦截，不依赖 DNS 解析。
    if host == 'localhost' or host.endswith('.localhost'):
        return False, f'目标地址被拦截（内网或保留地址）：{host}'

    # 标准 IP 字面量（含 IPv6），直接校验，不需要 DNS。
    try:
        addr = ipaddress.ip_address(host)
        if _is_blocked_addr(addr):
            return False, f'目标地址被拦截（内网或保留地址）：{host}'
        return True, ''
    except ValueError:
        pass

    # 非规范 IP 字面量（十六进制/十进制/去零），一律拦截。
    if _is_non_canonical_ip_literal(host):
        return False, f'非规范 IP 字面量被拦截：{host}'

    # 域名：解析并校验所有 IP。fake-ip 代理环境下可能只能看到假 IP，
    # 此分支是尽力而为，不保证拦截所有内网域名。
    try:
        infos = socket.getaddrinfo(host, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except socket.gaierror:
        return False, f'无法解析域名：{host}'
    for info in infos:
        try:
            addr = ipaddress.ip_address(info[4][0])
        except (ValueError, IndexError, TypeError):
            continue
        if _is_blocked_addr(addr):
            return False, f'域名 {host} 解析到内网地址 {addr}，已拦截'
    return True, ''

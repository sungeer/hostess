import socket

from src.tools import web_search
from src.tools.registry import Tools
from src.tools.web_common import validate_url, validate_url_target
from src.tools.web_fetch import _BANNER


def test_validate_url_accepts_http_and_https():
    assert validate_url('https://example.com/a') == (True, '')
    assert validate_url('http://example.com') == (True, '')


def test_validate_url_rejects_non_http_scheme():
    ok, error = validate_url('ftp://example.com')
    assert ok is False
    assert 'http/https' in error


def test_validate_url_rejects_missing_host():
    ok, error = validate_url('https:///path')
    assert ok is False
    assert '域名' in error


def test_decode_url_extracts_uddg_param():
    href = '//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.python.org%2F&rut=abc'
    assert web_search._decode_url(href) == 'https://www.python.org/'


def test_parse_results_extracts_title_url_snippet():
    html = (
        '<a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg='
        'https%3A%2F%2Fexample.com%2F&amp;rut=x">Example <b>Title</b></a>'
        '<a class="result__snippet">Some snippet &amp; text</a>'
    )
    items = web_search._parse_results(html)
    assert items == [{
        'title': 'Example Title',
        'url': 'https://example.com/',
        'content': 'Some snippet & text',
    }]


def test_format_results_no_items():
    assert web_search._format_results('x', [], 5) == '未找到关于「x」的结果'


def test_web_search_registered_and_requires_query(tmp_path):
    tools = Tools(tmp_path)
    names = tools.names()
    assert 'web_search' in names
    assert 'web_fetch' in names
    result = tools.execute('web_search', {})
    assert result.is_error is True
    assert '缺少必填参数：query' in result


def test_web_search_rejects_count_below_minimum(tmp_path):
    result = Tools(tmp_path).execute('web_search', {'query': 'x', 'count': 0})
    assert result.is_error is True
    assert 'count 不能小于 1' in result


def test_web_fetch_rejects_bad_url_without_network(tmp_path):
    result = Tools(tmp_path).execute('web_fetch', {'url': 'ftp://example.com'})
    assert result.is_error is True
    assert 'URL 不合法' in result


def test_web_fetch_banner_constant():
    assert '外部内容' in _BANNER


def test_validate_url_target_blocks_private_ip_literals():
    for url in [
        'http://127.0.0.1/',
        'http://127.0.0.1:8080/x',
        'http://192.168.1.1/',
        'http://10.0.0.1/',
        'http://172.16.0.1/',
        'http://169.254.169.254/latest/meta-data/',
        'http://0.0.0.0/',
        'http://224.0.0.1/',
        'http://240.0.0.1/',
        'http://[::1]/',
        'http://[::ffff:127.0.0.1]/',
        'http://[fc00::1]/',
        'http://[fe80::1]/',
    ]:
        ok, error = validate_url_target(url)
        assert ok is False, url
        assert '拦截' in error, url


def test_validate_url_target_blocks_localhost():
    ok, error = validate_url_target('http://localhost:8080/')
    assert ok is False
    assert '拦截' in error


def test_validate_url_target_blocks_non_canonical_ip_literals():
    for url in ['http://0x7f000001/', 'http://2130706433/', 'http://127.1/']:
        ok, error = validate_url_target(url)
        assert ok is False, url
        assert '拦截' in error, url


def test_validate_url_target_allows_public_ip_literal():
    ok, error = validate_url_target('http://8.8.8.8/')
    assert ok is True


def test_validate_url_target_blocks_domain_resolving_to_private(monkeypatch):
    def fake_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        return [(socket.AF_INET, socket.SOCK_STREAM, 0, '', ('10.0.0.5', 0))]
    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    ok, error = validate_url_target('http://internal.example.com/')
    assert ok is False
    assert '内网' in error


def test_validate_url_target_allows_public_domain(monkeypatch):
    def fake_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        return [(socket.AF_INET, socket.SOCK_STREAM, 0, '', ('93.184.216.34', 0))]
    monkeypatch.setattr(socket, 'getaddrinfo', fake_getaddrinfo)
    ok, error = validate_url_target('http://example.com/')
    assert ok is True


def test_web_fetch_blocks_private_url_without_network(tmp_path):
    result = Tools(tmp_path).execute('web_fetch', {'url': 'http://192.168.1.1/'})
    assert result.is_error is True
    assert '拦截' in result

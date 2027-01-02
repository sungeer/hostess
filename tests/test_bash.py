import pytest

from src import settings
from src.tools.registry import Tools


def make_tools(workspace):
    return Tools(workspace)


def test_bash_requires_command(tmp_path):
    result = make_tools(tmp_path).execute('bash', {})
    assert result.is_error is True
    assert '缺少必填参数：command' in result


def test_bash_rejects_non_string_command(tmp_path):
    result = make_tools(tmp_path).execute('bash', {'command': 123})
    assert result.is_error is True
    assert '类型必须是' in result


@pytest.fixture
def bash_configured():
    if not settings.BASH_PATH:
        pytest.skip('未配置 BASH_PATH')
    return settings.BASH_PATH


def test_bash_missing_bash_path(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'BASH_PATH', None)
    result = make_tools(tmp_path).execute('bash', {'command': 'echo hi'})
    assert result.is_error is True
    assert 'BASH_PATH' in result


def test_bash_echo(tmp_path, bash_configured):
    result = make_tools(tmp_path).execute('bash', {'command': 'echo hello'})
    assert result.is_error is False
    assert 'hello' in result


def test_bash_nonzero_exit(tmp_path, bash_configured):
    result = make_tools(tmp_path).execute('bash', {'command': 'exit 3'})
    assert result.is_error is True
    assert '退出码 3' in result


def test_bash_timeout_kills(tmp_path, bash_configured):
    result = make_tools(tmp_path).execute(
        'bash', {'command': 'sleep 5', 'timeout': 1},
    )
    assert result.is_error is True
    assert '超时' in result

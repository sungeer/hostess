import os
import time
from pathlib import Path

import pytest

from src.tools import bash
from src.tools.registry import Tools

BASH_PATH = os.environ.get('BASH_PATH') or r'C:\Apps\Git\bin\bash.exe'

pytestmark = pytest.mark.skipif(
    not Path(BASH_PATH).exists(), reason='Git Bash not available',
)


def make_tools(workspace):
    return Tools(workspace, bash_path=BASH_PATH)


def test_exec_echo(tmp_path):
    result = make_tools(tmp_path).execute('exec', {'command': 'echo hello'})
    assert result.is_error is False
    assert result == 'hello\n[退出码 0]'


def test_exec_merges_stderr_and_exit_code(tmp_path):
    result = make_tools(tmp_path).execute(
        'exec', {'command': 'echo err >&2; exit 3'},
    )
    assert result.is_error is False
    assert result == 'err\n[退出码 3]'


def test_exec_empty_output(tmp_path):
    result = make_tools(tmp_path).execute('exec', {'command': 'true'})
    assert result == '（无输出）\n[退出码 0]'


def test_exec_runs_in_workspace(tmp_path):
    (tmp_path / 'marker.txt').write_text('in workspace', encoding='utf-8')
    result = make_tools(tmp_path).execute('exec', {'command': 'cat marker.txt'})
    assert 'in workspace' in result


def test_exec_heredoc_command(tmp_path):
    command = 'cat <<\'EOF\' > out.txt\nline with "q" and \\\nEOF\ncat out.txt'
    result = make_tools(tmp_path).execute('exec', {'command': command})
    assert result.is_error is False
    assert 'line with "q" and \\' in result
    assert (tmp_path / 'out.txt').read_text(encoding='utf-8') == 'line with "q" and \\\n'


def test_exec_timeout_kills_and_returns(tmp_path):
    start = time.monotonic()
    result = make_tools(tmp_path).execute(
        'exec', {'command': 'sleep 10', 'timeout': 1},
    )
    elapsed = time.monotonic() - start
    assert elapsed < 6
    assert '[退出码 124]' in result
    assert '命令超时（1 秒）' in result


def test_exec_background_child_does_not_hang(tmp_path):
    start = time.monotonic()
    result = make_tools(tmp_path).execute(
        'exec', {'command': 'sleep 8 &', 'timeout': 1},
    )
    elapsed = time.monotonic() - start
    assert elapsed < 6
    assert '[退出码 124]' in result
    assert '命令超时（1 秒）' in result
    assert '后台进程可能仍在运行' in result


def test_exec_truncates_output(tmp_path, monkeypatch):
    monkeypatch.setattr(bash, 'MAX_OUTPUT_CHARS', 20)
    result = make_tools(tmp_path).execute(
        'exec', {'command': "printf '%0.sx' {1..100}"},
    )
    assert result.is_error is False
    assert '[已截断：共 100 字符]' in result


def test_exec_validates_timeout_minimum(tmp_path):
    result = make_tools(tmp_path).execute(
        'exec', {'command': 'echo hi', 'timeout': 0},
    )
    assert result.is_error is True
    assert 'timeout 不能小于 1' in result


def test_exec_validates_command_required(tmp_path):
    result = make_tools(tmp_path).execute('exec', {})
    assert result.is_error is True
    assert '缺少必填参数：command' in result


def test_exec_missing_bash_path(tmp_path, monkeypatch):
    monkeypatch.delenv('BASH_PATH', raising=False)
    result = Tools(tmp_path).execute('exec', {'command': 'echo hi'})
    assert result.is_error is True
    assert '未配置 BASH_PATH' in result


def test_exec_missing_bash_executable(tmp_path):
    result = Tools(tmp_path, bash_path=str(tmp_path / 'nope.exe')).execute(
        'exec', {'command': 'echo hi'},
    )
    assert result.is_error is True
    assert '无法启动 bash' in result

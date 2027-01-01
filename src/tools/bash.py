import os
import signal
import subprocess

from src.tools.result import ToolResult

MAX_OUTPUT_CHARS = 50_000
DEFAULT_TIMEOUT = 120
KILL_WAIT_SECONDS = 2

_SYSTEM_ROOT = os.environ.get('SystemRoot', r'C:\Windows')

NAME = 'exec'
DESCRIPTION = '在 Git Bash 中执行一条命令，返回合并后的 stdout+stderr 和退出码；超时会杀掉进程树。'
PARAMETERS = {
    'type': 'object',
    'properties': {
        'command': {'type': 'string', 'minLength': 1, 'description': '要执行的 shell 命令'},
        'timeout': {
            'type': 'integer', 'minimum': 1, 'maximum': 600,
            'description': f'超时秒数，默认 {DEFAULT_TIMEOUT}',
        },
    },
    'required': ['command'],
    'additionalProperties': False,
}


def _kill_tree(pid: int) -> None:
    """杀掉 bash 及其子进程，防止子进程占着输出管道。"""
    if os.name == 'nt':
        subprocess.run(
            [os.path.join(_SYSTEM_ROOT, 'System32', 'taskkill.exe'), '/F', '/T', '/PID', str(pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def _clip(text: str, limit: int) -> str:
    """超长输出掐头去尾，避免单条结果撑爆上下文。"""
    if len(text) <= limit:
        return text
    total = len(text)
    head = limit * 7 // 10
    tail = limit - head
    return f'{text[:head]}\n[已截断：共 {total} 字符]\n{text[-tail:]}'


def run(
    workspace,
    command: str,
    timeout: int = DEFAULT_TIMEOUT,
    bash_path: str | None = None,
) -> ToolResult:
    exe = bash_path if bash_path is not None else os.environ.get('BASH_PATH')
    if not exe:
        return ToolResult.error('错误：未配置 BASH_PATH')

    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    try:
        proc = subprocess.Popen(
            [exe, '-c', command],
            cwd=str(workspace),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )
    except OSError as exc:
        return ToolResult.error(f'错误：无法启动 bash（{exe}）：{exc}')

    timed_out = False
    background = False
    try:
        raw, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_tree(proc.pid)
        try:
            raw, _ = proc.communicate(timeout=KILL_WAIT_SECONDS)
        except subprocess.TimeoutExpired:
            proc.kill()
            background = True
            raw = b''

    text = raw.decode('utf-8', errors='replace').replace('\r', '').rstrip('\n')
    body = _clip(text, MAX_OUTPUT_CHARS) if text else '（无输出）'

    if timed_out:
        parts = [body, f'[错误：命令超时（{timeout} 秒），进程已终止]']
        if background:
            parts.append('（有后台进程可能仍在运行）')
        parts.append('[退出码 124]')
        return ToolResult('\n'.join(parts))

    return ToolResult(f'{body}\n[退出码 {proc.returncode}]')

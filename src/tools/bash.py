import subprocess

from src import settings
from src.tools._windows_job import WindowsJob
from src.tools.result import ToolResult

DEFAULT_MAX_CHARS = 50_000
_CREATE_SUSPENDED = getattr(subprocess, 'CREATE_SUSPENDED', 0x00000004)

NAME = 'bash'
DESCRIPTION = '用 git bash 执行 shell 命令；超时或出错会强杀整个进程树（Job Object）。'
PARAMETERS = {
    'type': 'object',
    'properties': {
        'command': {'type': 'string', 'minLength': 1, 'description': '要执行的 shell 命令'},
        'timeout': {
            'type': 'integer', 'minimum': 1,
            'description': '超时秒数，默认不超时；超时会强杀整个进程树',
        },
        'max_chars': {
            'type': 'integer', 'minimum': 100,
            'description': f'最多返回字符数，默认 {DEFAULT_MAX_CHARS}',
        },
    },
    'required': ['command'],
    'additionalProperties': False,
}


def run(workspace, command: str, timeout: int | None = None, max_chars: int = DEFAULT_MAX_CHARS) -> ToolResult:
    bash_path = settings.BASH_PATH
    if not bash_path:
        return ToolResult.error('错误：未配置 BASH_PATH，无法执行 bash 命令')

    job = WindowsJob.create()
    try:
        try:
            proc = subprocess.Popen(
                [bash_path, '-c', command],
                cwd=workspace,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=_CREATE_SUSPENDED,
            )
        except FileNotFoundError:
            job.close()
            return ToolResult.error(f'错误：BASH_PATH 不存在：{bash_path}')
        except OSError as exc:
            job.close()
            return ToolResult.error(f'错误：启动 bash 失败：{exc}')

        try:
            job.assign_and_resume(proc.pid)
        except Exception as exc:
            return ToolResult.error(f'错误：进程加入 Job Object 失败：{exc}')
    except Exception as exc:
        job.terminate()
        return ToolResult.error(f'错误：执行失败：{exc}')

    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        job.terminate()
        try:
            out, err = proc.communicate()
        except Exception:
            out, err = b'', b''
        timed_out = True
    else:
        job.release()
        timed_out = False

    stdout = out.decode('utf-8', errors='replace').rstrip('\n')
    stderr = err.decode('utf-8', errors='replace').rstrip('\n')

    parts = []
    if stdout:
        parts.append(stdout)
    if stderr:
        parts.append(stderr)
    body = '\n'.join(parts)

    original_len = len(body)
    truncated = original_len > max_chars
    if truncated:
        body = body[:max_chars]

    lines = [body] if body else ['（无输出）']
    if truncated:
        lines.append(f'[已截断：原文共 {original_len} 字符]')
    if timed_out:
        lines.append(f'[命令超时（{timeout} 秒），已强杀整个进程树]')
    lines.append(f'[退出码 {proc.returncode}]')
    text = '\n'.join(lines)

    if proc.returncode != 0 or timed_out:
        return ToolResult.error(text)
    return ToolResult(text)

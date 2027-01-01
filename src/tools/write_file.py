import os
import tempfile
from pathlib import Path

from src.tools.paths import display_path, resolve_path
from src.tools.result import ToolResult

NAME = 'write_file'
DESCRIPTION = '新建文件；已存在则拒绝，自动创建父目录。'
PARAMETERS = {
    'type': 'object',
    'properties': {
        'path': {'type': 'string', 'minLength': 1, 'description': '文件路径，工作区内相对路径或绝对路径'},
        'content': {'type': 'string', 'description': '要写入的完整文件内容'},
    },
    'required': ['path', 'content'],
    'additionalProperties': False,
}


def run(workspace, path: str, content: str) -> ToolResult:
    """只允许新建文件，先写临时文件再原子替换。"""
    try:
        target = resolve_path(workspace, path)
    except ValueError as exc:
        return ToolResult.error(f'错误：{exc}')

    if target.exists():
        return ToolResult.error(f'错误：文件已存在：{path}（修改已有文件请用 apply_patch）')

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix='.write-')
        try:
            with os.fdopen(fd, 'wb') as handle:
                handle.write(content.encode('utf-8'))
            os.replace(tmp_name, target)
        except Exception:
            Path(tmp_name).unlink(missing_ok=True)
            raise
    except OSError as exc:
        return ToolResult.error(f'错误：写入失败：{exc}')

    shown = display_path(workspace, target)
    return ToolResult(f'已写入 {len(content)} 个字符：{shown}')

from pathlib import Path

from src.tools.paths import IGNORE_DIRS, resolve_path
from src.tools.result import ToolResult

DEFAULT_MAX_ENTRIES = 200

NAME = 'list_dir'
DESCRIPTION = '列出目录内容，跳过常见噪音目录（.git、node_modules、__pycache__ 等）。'
PARAMETERS = {
    'type': 'object',
    'properties': {
        'path': {'type': 'string', 'minLength': 1, 'description': '要列出的目录路径'},
        'recursive': {'type': 'boolean', 'description': '是否递归列出所有文件，默认 false'},
        'max_entries': {
            'type': 'integer', 'minimum': 1,
            'description': f'最多返回条目数，默认 {DEFAULT_MAX_ENTRIES}',
        },
    },
    'required': ['path'],
    'additionalProperties': False,
}


def _walk(directory: Path, prefix: str, recursive: bool, entries: list[str]) -> None:
    try:
        children = sorted(directory.iterdir(), key=lambda item: item.name)
    except OSError:
        return
    for child in children:
        rel = f'{prefix}{child.name}'
        if child.is_dir():
            if child.name in IGNORE_DIRS:
                continue
            entries.append(rel + '/')
            if recursive and not child.is_symlink():
                _walk(child, rel + '/', recursive, entries)
        else:
            entries.append(rel)


def run(workspace, path: str, recursive: bool = False, max_entries: int | None = None) -> ToolResult:
    try:
        target = resolve_path(workspace, path, allow_outside=True)
    except ValueError as exc:
        return ToolResult.error(f'错误：{exc}')

    if not target.exists():
        return ToolResult.error(f'错误：路径不存在：{path}')
    if not target.is_dir():
        return ToolResult.error(f'错误：不是目录：{path}')

    entries: list[str] = []
    _walk(target, '', recursive, entries)
    if not entries:
        return ToolResult('（空目录）')

    cap = max_entries or DEFAULT_MAX_ENTRIES
    total = len(entries)
    if total > cap:
        entries = entries[:cap]
        entries.append(f'（已截断：显示 {cap} / {total} 项）')
    return ToolResult('\n'.join(entries))

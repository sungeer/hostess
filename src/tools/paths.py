from pathlib import Path

IGNORE_DIRS = {
    '.git', 'node_modules', '__pycache__', '.venv', 'venv',
    'dist', 'build', '.tox', '.mypy_cache', '.pytest_cache',
    '.ruff_cache', '.coverage', 'htmlcov',
}


def resolve_path(workspace, path, allow_outside: bool = False) -> Path:
    """把用户路径解析为绝对路径；allow_outside=False 时越界直接报错。"""
    if not isinstance(path, str) or not path.strip():
        raise ValueError('路径为空')
    if '\x00' in path:
        raise ValueError('路径包含空字节')
    root = Path(workspace).resolve()
    raw = Path(path)
    target = raw if raw.is_absolute() else root / raw
    resolved = target.resolve()
    if not allow_outside:
        try:
            resolved.relative_to(root)
        except ValueError:
            raise ValueError(f'路径越出工作区：{path}')
    return resolved


def display_path(workspace, target: Path) -> str:
    """返回相对工作区的 POSIX 路径；工作区外时返回绝对路径。"""
    resolved = target.resolve()
    root = Path(workspace).resolve()
    try:
        rel = resolved.relative_to(root)
    except ValueError:
        return resolved.as_posix()
    return rel.as_posix() or '.'


def is_binary(raw: bytes) -> bool:
    return b'\x00' in raw[:8192]

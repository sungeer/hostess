from pathlib import Path

IGNORE_DIRS = {
    '.git', 'node_modules', '__pycache__', '.venv', 'venv',
    'dist', 'build', '.tox', '.mypy_cache', '.pytest_cache',
    '.ruff_cache', '.coverage', 'htmlcov',
}


def resolve_path(workspace, path) -> Path:
    """把用户路径解析到工作区内，越界直接报错。"""
    if not isinstance(path, str) or not path.strip():
        raise ValueError('路径为空')
    if '\x00' in path:
        raise ValueError('路径包含空字节')
    root = Path(workspace).resolve()
    raw = Path(path)
    target = raw if raw.is_absolute() else root / raw
    resolved = target.resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        raise ValueError(f'路径越出工作区：{path}')
    return resolved


def display_path(workspace, target: Path) -> str:
    """返回相对工作区的 POSIX 路径，用于展示。"""
    rel = target.resolve().relative_to(Path(workspace).resolve())
    return rel.as_posix() or '.'


def is_binary(raw: bytes) -> bool:
    return b'\x00' in raw[:8192]

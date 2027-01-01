import fnmatch
import re
from pathlib import Path

from src.tools.paths import IGNORE_DIRS

TYPE_GLOBS = {
    'py': ('*.py', '*.pyi'),
    'python': ('*.py', '*.pyi'),
    'js': ('*.js', '*.jsx', '*.mjs', '*.cjs'),
    'ts': ('*.ts', '*.tsx', '*.mts', '*.cts'),
    'json': ('*.json',),
    'md': ('*.md', '*.mdx'),
    'markdown': ('*.md', '*.mdx'),
    'yaml': ('*.yaml', '*.yml'),
    'yml': ('*.yaml', '*.yml'),
    'toml': ('*.toml',),
    'go': ('*.go',),
    'rs': ('*.rs',),
    'java': ('*.java',),
    'sh': ('*.sh', '*.bash'),
    'sql': ('*.sql',),
    'html': ('*.html', '*.htm'),
    'css': ('*.css', '*.scss', '*.sass'),
}


def _expand_braces(pattern: str) -> list[str]:
    match = re.search(r'\{([^{}]*)\}', pattern)
    if not match:
        return [pattern]
    results: list[str] = []
    for option in match.group(1).split(','):
        expanded = pattern[:match.start()] + option + pattern[match.end():]
        results.extend(_expand_braces(expanded))
    return results


def match_glob(rel_path: str, pattern: str | None) -> bool:
    if not pattern:
        return True
    name = rel_path.rsplit('/', 1)[-1]
    for part in _expand_braces(pattern):
        candidates = [part]
        if part.startswith('**/'):
            candidates.append(part[3:])
        for candidate in candidates:
            if fnmatch.fnmatchcase(rel_path, candidate):
                return True
            if '/' not in candidate and fnmatch.fnmatchcase(name, candidate):
                return True
    return False


def match_type(name: str, file_type: str | None) -> bool:
    if not file_type:
        return True
    globs = TYPE_GLOBS.get(file_type.lower(), (f'*.{file_type}',))
    return any(fnmatch.fnmatchcase(name, glob) for glob in globs)


def iter_files(target: Path):
    """按路径排序递归遍历文件，跳过忽略目录和符号链接目录。"""
    if target.is_file():
        yield target
        return
    pending = [target]
    while pending:
        current = pending.pop()
        try:
            entries = sorted(current.iterdir(), key=lambda item: item.name)
        except OSError:
            continue
        directories = []
        for entry in entries:
            if entry.is_dir():
                if entry.name in IGNORE_DIRS or entry.is_symlink():
                    continue
                directories.append(entry)
            elif entry.is_file():
                yield entry
        pending.extend(reversed(directories))


def page_footer(offset: int, shown: int) -> str:
    return f'（还有更多，用 offset={offset + shown} 继续）'

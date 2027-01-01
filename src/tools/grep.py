import re

from src.tools.paths import display_path, is_binary, resolve_path
from src.tools.result import ToolResult
from src.tools.search_common import iter_files, match_glob, match_type, page_footer

DEFAULT_LIMIT = 250
MAX_RENDERED_LINE_CHARS = 2000
MAX_SCAN_FILE_BYTES = 2_000_000

NAME = 'grep'
DESCRIPTION = '在文本文件中按正则或字面量搜索，默认返回匹配行及上下文和位置。'
PARAMETERS = {
    'type': 'object',
    'properties': {
        'pattern': {'type': 'string', 'minLength': 1, 'description': '正则表达式；fixed_strings=true 时按字面量'},
        'path': {'type': 'string', 'minLength': 1, 'description': "搜索根目录，默认 '.'"},
        'glob': {'type': 'string', 'description': "相对根目录的 glob，如 'src/**/*.py'；不带 / 的 '*.py' 匹配任意深度"},
        'type': {'type': 'string', 'description': "文件类型，如 'py'、'ts'、'md'、'json'"},
        'case_insensitive': {'type': 'boolean', 'description': '忽略大小写，默认 false'},
        'fixed_strings': {'type': 'boolean', 'description': '按字面量搜索，默认 false'},
        'output_mode': {
            'type': 'string',
            'enum': ['content', 'files_with_matches', 'count'],
            'description': 'content：匹配行加上下文（默认）；files_with_matches：只给文件路径；count：每个文件的匹配数',
        },
        'context_before': {
            'type': 'integer', 'minimum': 0, 'maximum': 20,
            'description': '匹配行之前的上下文行数，默认 5',
        },
        'context_after': {
            'type': 'integer', 'minimum': 0, 'maximum': 20,
            'description': '匹配行之后的上下文行数，默认 5',
        },
        'head_limit': {
            'type': 'integer', 'minimum': 0, 'maximum': 1000,
            'description': f'最多返回条数，默认 {DEFAULT_LIMIT}；0 表示不限',
        },
        'offset': {
            'type': 'integer', 'minimum': 0, 'maximum': 100000,
            'description': '跳过前多少条',
        },
    },
    'required': ['pattern'],
    'additionalProperties': False,
}


def _read_lines(file_path) -> list[str] | None:
    try:
        if file_path.stat().st_size > MAX_SCAN_FILE_BYTES:
            return None
        raw = file_path.read_bytes()
    except OSError:
        return None
    if is_binary(raw):
        return None
    text = raw.decode('utf-8', errors='replace').replace('\r\n', '\n')
    lines = text.split('\n')
    if text.endswith('\n'):
        lines.pop()
    return lines


def _content_groups(rel: str, lines: list[str], hits: list[int], before: int, after: int) -> list[list[str]]:
    """把命中行连同上下文合并成若干连续分组。"""
    ranges: list[tuple[int, int]] = []
    for index in hits:
        start = max(0, index - before)
        end = min(len(lines) - 1, index + after)
        if ranges and start <= ranges[-1][1] + 1:
            ranges[-1] = (ranges[-1][0], max(ranges[-1][1], end))
        else:
            ranges.append((start, end))

    hit_set = set(hits)
    groups: list[list[str]] = []
    for start, end in ranges:
        group: list[str] = []
        for index in range(start, end + 1):
            rendered = lines[index]
            if len(rendered) > MAX_RENDERED_LINE_CHARS:
                rendered = rendered[:MAX_RENDERED_LINE_CHARS] + '...'
            if index in hit_set:
                group.append(f'{rel}:{index + 1}: {rendered}')
            else:
                group.append(f'{rel}-{index + 1}- {rendered}')
        groups.append(group)
    return groups


def run(
    workspace,
    pattern: str,
    path: str = '.',
    glob: str | None = None,
    type: str | None = None,
    case_insensitive: bool = False,
    fixed_strings: bool = False,
    output_mode: str = 'content',
    context_before: int = 5,
    context_after: int = 5,
    head_limit: int = DEFAULT_LIMIT,
    offset: int = 0,
) -> ToolResult:
    try:
        target = resolve_path(workspace, path, allow_outside=True)
    except ValueError as exc:
        return ToolResult.error(f'错误：{exc}')
    if not target.exists():
        return ToolResult.error(f'错误：路径不存在：{path}')

    flags = re.IGNORECASE if case_insensitive else 0
    try:
        regex = re.compile(re.escape(pattern) if fixed_strings else pattern, flags)
    except re.error as exc:
        return ToolResult.error(f'错误：正则表达式不合法：{exc}')

    entries: list[list[str]] = []
    for file_path in iter_files(target):
        rel = display_path(workspace, file_path)
        if not match_glob(rel, glob) or not match_type(file_path.name, type):
            continue
        lines = _read_lines(file_path)
        if lines is None:
            continue
        hits = [index for index, line in enumerate(lines) if regex.search(line)]
        if not hits:
            continue

        if output_mode == 'files_with_matches':
            entries.append([rel])
        elif output_mode == 'count':
            entries.append([f'{rel}:{len(hits)}'])
        else:
            entries.extend(_content_groups(rel, lines, hits, context_before, context_after))

    if not entries:
        return ToolResult('未找到匹配内容')

    limit = None if head_limit == 0 else head_limit
    page = entries[offset:] if limit is None else entries[offset:offset + limit]
    if not page:
        return ToolResult('未找到匹配内容')

    output: list[str] = []
    for group in page:
        if output and output_mode == 'content':
            output.append('--')
        output.extend(group)
    if offset + len(page) < len(entries):
        output.append(page_footer(offset, len(page)))
    return ToolResult('\n'.join(output))

from src.tools.paths import display_path, resolve_path
from src.tools.result import ToolResult
from src.tools.search_common import iter_files, match_glob, match_type, page_footer

DEFAULT_LIMIT = 200

NAME = 'find_files'
DESCRIPTION = '按名称、glob 或文件类型查找工作区内的文件，返回相对路径。'
PARAMETERS = {
    'type': 'object',
    'properties': {
        'path': {'type': 'string', 'minLength': 1, 'description': "搜索根目录，默认 '.'"},
        'query': {'type': 'string', 'description': '路径关键词，忽略大小写，空格分隔且全部命中'},
        'glob': {'type': 'string', 'description': "相对根目录的 glob，如 'src/**/*.py'；不带 / 的 '*.py' 匹配任意深度"},
        'type': {'type': 'string', 'description': "文件类型，如 'py'、'ts'、'md'、'json'"},
        'head_limit': {
            'type': 'integer', 'minimum': 0, 'maximum': 1000,
            'description': f'最多返回条数，默认 {DEFAULT_LIMIT}；0 表示不限',
        },
        'offset': {
            'type': 'integer', 'minimum': 0, 'maximum': 100000,
            'description': '跳过前多少条',
        },
    },
    'additionalProperties': False,
}


def run(
    workspace,
    path: str = '.',
    query: str | None = None,
    glob: str | None = None,
    type: str | None = None,
    head_limit: int = DEFAULT_LIMIT,
    offset: int = 0,
) -> ToolResult:
    try:
        target = resolve_path(workspace, path, allow_outside=True)
    except ValueError as exc:
        return ToolResult.error(f'错误：{exc}')
    if not target.exists():
        return ToolResult.error(f'错误：路径不存在：{path}')

    terms = query.lower().split() if query else []
    matches: list[str] = []
    for file_path in iter_files(target):
        rel = display_path(workspace, file_path)
        if not match_glob(rel, glob):
            continue
        if not match_type(file_path.name, type):
            continue
        if terms and not all(term in rel.lower() for term in terms):
            continue
        matches.append(rel)

    if not matches:
        return ToolResult('未找到匹配文件')

    limit = None if head_limit == 0 else head_limit
    page = matches[offset:] if limit is None else matches[offset:offset + limit]
    if not page:
        return ToolResult('未找到匹配文件')

    lines = list(page)
    if offset + len(page) < len(matches):
        lines.append(page_footer(offset, len(page)))
    return ToolResult('\n'.join(lines))

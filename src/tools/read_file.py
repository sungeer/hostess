import stat

from src.tools.paths import is_binary, resolve_path
from src.tools.result import ToolResult

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_READ_CHARS = 128_000
MAX_LINE_CHARS = 2000
DEFAULT_LIMIT = 2000

NAME = 'read_file'
DESCRIPTION = '读取文本文件，按行号分页返回，可用 offset/limit 定位范围。'
PARAMETERS = {
    'type': 'object',
    'properties': {
        'path': {'type': 'string', 'minLength': 1, 'description': '文件路径，工作区内相对路径或绝对路径'},
        'offset': {'type': 'integer', 'minimum': 1, 'description': '起始行号，从 1 开始，默认 1'},
        'limit': {'type': 'integer', 'minimum': 1, 'description': f'最多读取行数，默认 {DEFAULT_LIMIT}'},
    },
    'required': ['path'],
    'additionalProperties': False,
}


def run(workspace, path: str, offset: int = 1, limit: int | None = None) -> ToolResult:
    """读文本文件，限制单行和总字符数，避免撑爆上下文。"""
    try:
        target = resolve_path(workspace, path, allow_outside=True)
    except ValueError as exc:
        return ToolResult.error(f'错误：{exc}')

    if not target.exists():
        return ToolResult.error(f'错误：文件不存在：{path}')
    info = target.stat()
    if not stat.S_ISREG(info.st_mode):
        return ToolResult.error(f'错误：不是文件：{path}')
    if info.st_size > MAX_FILE_BYTES:
        return ToolResult.error(
            f'错误：文件过大（{info.st_size} 字节，上限 {MAX_FILE_BYTES}）：{path}'
        )

    raw = target.read_bytes()
    if is_binary(raw):
        return ToolResult.error(f'错误：二进制文件无法读取：{path}')
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        return ToolResult.error(f'错误：不是合法的 UTF-8 文本：{path}')

    text = text.replace('\r\n', '\n').replace('\r', '\n')
    lines = text.split('\n') if text else []
    if text.endswith('\n'):
        lines.pop()
    total = len(lines)
    if total == 0:
        return ToolResult(f'（空文件：{path}）')

    if offset > total:
        return ToolResult.error(f'错误：offset {offset} 超出文件行数（共 {total} 行）')

    selected_limit = limit or DEFAULT_LIMIT
    numbered: list[str] = []
    notes: list[str] = []
    used_chars = 0
    line_no = offset
    while line_no <= total and len(numbered) < selected_limit:
        line = lines[line_no - 1]
        if len(line) > MAX_LINE_CHARS:
            line = line[:MAX_LINE_CHARS]
            notes.append(f'（第 {line_no} 行超过 {MAX_LINE_CHARS} 字符已截断）')
        rendered = f'{line_no}| {line}'
        extra = len(rendered) + (1 if numbered else 0)
        if numbered and used_chars + extra > MAX_READ_CHARS:
            break
        numbered.append(rendered)
        used_chars += extra
        line_no += 1

    end = offset + len(numbered) - 1
    body = '\n'.join(numbered)
    if end < total:
        footer = f'（已显示第 {offset}-{end} 行，共 {total} 行。用 offset={end + 1} 继续）'
    else:
        footer = f'（文件结束，共 {total} 行）'
    notes_text = '\n'.join(notes)
    return ToolResult(body + ('\n\n' + notes_text if notes_text else '') + '\n\n' + footer)

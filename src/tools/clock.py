from datetime import datetime, timezone

from src.tools.result import ToolResult

NAME = 'clock'
DESCRIPTION = '读取当前日期和时间，返回本地时区和 UTC 两种表示。'
PARAMETERS = {
    'type': 'object',
    'properties': {},
    'additionalProperties': False,
}


def run(workspace) -> ToolResult:
    local = datetime.now().astimezone()
    utc = datetime.now(timezone.utc)

    offset_str = ''
    offset = local.utcoffset()
    if offset is not None:
        total_minutes = int(offset.total_seconds() // 60)
        sign = '+' if total_minutes >= 0 else '-'
        total_minutes = abs(total_minutes)
        hours, minutes = divmod(total_minutes, 60)
        offset_str = f' (UTC{sign}{hours:02d}:{minutes:02d})'

    body = (
        f'本地时间：{local.strftime("%Y-%m-%d %H:%M:%S")}{offset_str}\n'
        f'UTC：{utc.strftime("%Y-%m-%d %H:%M:%S")}'
    )
    return ToolResult(body)

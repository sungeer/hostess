import re
from datetime import datetime, timezone

from src.tools.registry import Tools

_TIME_RE = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$')


def test_clock_registered_and_runs(tmp_path):
    result = Tools(tmp_path).execute('clock', {})
    assert result.is_error is False
    assert '本地时间：' in result
    assert 'UTC：' in result


def test_clock_reports_recent_time(tmp_path):
    result = str(Tools(tmp_path).execute('clock', {}))
    local_line = result.splitlines()[0]
    utc_line = result.splitlines()[1]

    local_text = local_line.replace('本地时间：', '').split(' (')[0]
    utc_text = utc_line.replace('UTC：', '')

    assert _TIME_RE.match(local_text)
    assert _TIME_RE.match(utc_text)

    now = datetime.now().strftime('%Y-%m-%d')
    assert local_text.startswith(now)

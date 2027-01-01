import pytest

from src.tools import grep as grep_module
from src.tools.registry import Tools


def make_workspace(tmp_path):
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs' / 'a.md').write_text(
        'Alpha\nbeta\nGamma\nneedle here\nmore\nend\n', encoding='utf-8',
    )
    (tmp_path / 'docs' / 'b.txt').write_text('needle again\n', encoding='utf-8')
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'main.py').write_text('print("x")\n', encoding='utf-8')
    (tmp_path / 'src' / 'util').mkdir()
    (tmp_path / 'src' / 'util' / 'helper.py').write_text('def f():\n    pass\n', encoding='utf-8')
    (tmp_path / '.git').mkdir()
    (tmp_path / '.git' / 'config').write_text('needle\n', encoding='utf-8')
    (tmp_path / 'node_modules').mkdir()
    (tmp_path / 'node_modules' / 'x.md').write_text('needle\n', encoding='utf-8')
    (tmp_path / 'docs' / 'bin.dat').write_bytes(b'needle\x00rest')
    return tmp_path


def test_find_files_lists_workspace_files(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('find_files', {})
    assert result.is_error is False
    assert result.splitlines() == [
        'docs/a.md', 'docs/b.txt', 'docs/bin.dat',
        'src/main.py', 'src/util/helper.py',
    ]


def test_find_files_filters_by_query_and_glob(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('find_files', {'query': 'docs', 'glob': '*.md'})
    assert result.splitlines() == ['docs/a.md']


def test_find_files_filters_by_type(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('find_files', {'type': 'py'})
    assert result.splitlines() == ['src/main.py', 'src/util/helper.py']


def test_find_files_pagination(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('find_files', {'head_limit': 1, 'offset': 1})
    assert result.splitlines() == [
        'docs/b.txt', '（还有更多，用 offset=2 继续）',
    ]


def test_find_files_no_match(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('find_files', {'query': 'zzz'})
    assert result == '未找到匹配文件'


def test_find_files_allows_outside(tmp_path):
    (tmp_path / 'outer.md').write_text('x', encoding='utf-8')
    workspace = tmp_path / 'ws'
    workspace.mkdir()
    result = Tools(workspace).execute('find_files', {'path': '..'})
    assert result.is_error is False
    assert 'outer.md' in result


def test_find_files_missing_path(tmp_path):
    result = Tools(tmp_path).execute('find_files', {'path': 'nope'})
    assert result.is_error is True
    assert '路径不存在：nope' in result


def test_grep_content_with_context(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('grep', {
        'pattern': 'needle', 'context_before': 1, 'context_after': 0,
    })
    assert result.is_error is False
    assert 'docs/a.md-3- Gamma' in result
    assert 'docs/a.md:4: needle here' in result
    assert 'docs/b.txt:1: needle again' in result
    assert '.git' not in result
    assert 'node_modules' not in result
    assert 'bin.dat' not in result


def test_grep_files_with_matches(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('grep', {
        'pattern': 'needle', 'output_mode': 'files_with_matches',
    })
    assert result.splitlines() == ['docs/a.md', 'docs/b.txt']


def test_grep_count(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('grep', {'pattern': 'needle', 'output_mode': 'count'})
    assert result.splitlines() == ['docs/a.md:1', 'docs/b.txt:1']


def test_grep_case_insensitive(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('grep', {
        'pattern': 'gamma', 'case_insensitive': True,
        'context_before': 0, 'context_after': 0,
    })
    assert result == 'docs/a.md:3: Gamma'


def test_grep_fixed_strings(tmp_path):
    (tmp_path / 'x.txt').write_text('a.c\nabc\n', encoding='utf-8')
    result = Tools(tmp_path).execute('grep', {
        'pattern': 'a.c', 'fixed_strings': True,
        'context_before': 0, 'context_after': 0,
    })
    assert result == 'x.txt:1: a.c'


def test_grep_glob_filter(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('grep', {
        'pattern': 'needle', 'glob': '*.md', 'output_mode': 'files_with_matches',
    })
    assert result.splitlines() == ['docs/a.md']


def test_grep_invalid_regex(tmp_path):
    result = Tools(tmp_path).execute('grep', {'pattern': '['})
    assert result.is_error is True
    assert '正则表达式不合法' in result


def test_grep_no_match(tmp_path):
    (tmp_path / 'a.txt').write_text('hello\n', encoding='utf-8')
    result = Tools(tmp_path).execute('grep', {'pattern': 'zzz'})
    assert result == '未找到匹配内容'


def test_grep_pagination(tmp_path):
    tools = Tools(make_workspace(tmp_path))
    result = tools.execute('grep', {
        'pattern': 'needle', 'output_mode': 'files_with_matches',
        'head_limit': 1,
    })
    assert result.splitlines() == ['docs/a.md', '（还有更多，用 offset=1 继续）']


def test_grep_truncates_long_lines(tmp_path, monkeypatch):
    monkeypatch.setattr(grep_module, 'MAX_RENDERED_LINE_CHARS', 10)
    (tmp_path / 'a.txt').write_text('needle-' + 'x' * 30 + '\n', encoding='utf-8')
    result = Tools(tmp_path).execute('grep', {
        'pattern': 'needle', 'context_before': 0, 'context_after': 0,
    })
    assert result == 'a.txt:1: needle-xxx...'


def test_grep_allows_outside(tmp_path):
    (tmp_path / 'outer.txt').write_text('needle here', encoding='utf-8')
    workspace = tmp_path / 'ws'
    workspace.mkdir()
    result = Tools(workspace).execute('grep', {'pattern': 'needle', 'path': '..'})
    assert result.is_error is False
    assert 'needle' in result

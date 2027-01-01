from src.tools import read_file
from src.tools.registry import Tools


def make_tools(workspace):
    return Tools(workspace)


def test_read_file_numbers_lines(tmp_path):
    (tmp_path / 'a.txt').write_text('alpha\nbeta\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('read_file', {'path': 'a.txt'})
    assert result.is_error is False
    assert result.startswith('1| alpha\n2| beta')
    assert '（文件结束，共 2 行）' in result


def test_read_file_offset_and_limit(tmp_path):
    (tmp_path / 'a.txt').write_text('1\n2\n3\n4\n5\n', encoding='utf-8')
    result = make_tools(tmp_path).execute(
        'read_file', {'path': 'a.txt', 'offset': 2, 'limit': 2},
    )
    assert result.startswith('2| 2\n3| 3')
    assert '（已显示第 2-3 行，共 5 行。用 offset=4 继续）' in result


def test_read_file_offset_past_end(tmp_path):
    (tmp_path / 'a.txt').write_text('a\n', encoding='utf-8')
    result = make_tools(tmp_path).execute(
        'read_file', {'path': 'a.txt', 'offset': 9},
    )
    assert result.is_error is True
    assert 'offset 9 超出文件行数（共 1 行）' in result


def test_read_file_empty(tmp_path):
    (tmp_path / 'a.txt').write_text('', encoding='utf-8')
    result = make_tools(tmp_path).execute('read_file', {'path': 'a.txt'})
    assert result == '（空文件：a.txt）'


def test_read_file_missing(tmp_path):
    result = make_tools(tmp_path).execute('read_file', {'path': 'nope.txt'})
    assert result.is_error is True
    assert '文件不存在：nope.txt' in result


def test_read_file_directory(tmp_path):
    (tmp_path / 'sub').mkdir()
    result = make_tools(tmp_path).execute('read_file', {'path': 'sub'})
    assert result.is_error is True
    assert '不是文件：sub' in result


def test_read_file_allows_outside(tmp_path):
    (tmp_path / 'outside.txt').write_text('secret', encoding='utf-8')
    workspace = tmp_path / 'ws'
    workspace.mkdir()
    result = make_tools(workspace).execute('read_file', {'path': '../outside.txt'})
    assert result.is_error is False
    assert 'secret' in result


def test_read_file_rejects_binary(tmp_path):
    (tmp_path / 'bin.dat').write_bytes(b'abc\x00def')
    result = make_tools(tmp_path).execute('read_file', {'path': 'bin.dat'})
    assert result.is_error is True
    assert '二进制文件无法读取' in result


def test_read_file_rejects_invalid_utf8(tmp_path):
    (tmp_path / 'bad.txt').write_bytes(b'\xff\xfe\xfa')
    result = make_tools(tmp_path).execute('read_file', {'path': 'bad.txt'})
    assert result.is_error is True
    assert '不是合法的 UTF-8 文本' in result


def test_read_file_truncates_long_line(tmp_path, monkeypatch):
    monkeypatch.setattr(read_file, 'MAX_LINE_CHARS', 10)
    (tmp_path / 'a.txt').write_text('x' * 50 + '\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('read_file', {'path': 'a.txt'})
    assert result.startswith('1| xxxxxxxxxx')
    assert '（第 1 行超过 10 字符已截断）' in result


def test_read_file_caps_total_chars(tmp_path, monkeypatch):
    monkeypatch.setattr(read_file, 'MAX_READ_CHARS', 20)
    (tmp_path / 'a.txt').write_text('aaaa\nbbbb\ncccc\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('read_file', {'path': 'a.txt'})
    assert '1| aaaa' in result
    assert '用 offset=3 继续' in result
    assert '3| cccc' not in result


def test_read_file_rejects_too_large(tmp_path, monkeypatch):
    monkeypatch.setattr(read_file, 'MAX_FILE_BYTES', 4)
    (tmp_path / 'a.txt').write_text('123456789', encoding='utf-8')
    result = make_tools(tmp_path).execute('read_file', {'path': 'a.txt'})
    assert result.is_error is True
    assert '文件过大' in result


def test_write_file_creates_new_file(tmp_path):
    result = make_tools(tmp_path).execute(
        'write_file', {'path': 'docs/plan.md', 'content': '# plan\n'},
    )
    assert result.is_error is False
    assert result == '已写入 7 个字符：docs/plan.md'
    assert (tmp_path / 'docs' / 'plan.md').read_text(encoding='utf-8') == '# plan\n'


def test_write_file_rejects_existing(tmp_path):
    (tmp_path / 'plan.md').write_text('old', encoding='utf-8')
    result = make_tools(tmp_path).execute(
        'write_file', {'path': 'plan.md', 'content': 'new'},
    )
    assert result.is_error is True
    assert '文件已存在：plan.md' in result
    assert (tmp_path / 'plan.md').read_text(encoding='utf-8') == 'old'


def test_write_file_rejects_escape(tmp_path):
    workspace = tmp_path / 'ws'
    workspace.mkdir()
    result = make_tools(workspace).execute(
        'write_file', {'path': '../evil.md', 'content': 'x'},
    )
    assert result.is_error is True
    assert '路径越出工作区' in result
    assert not (tmp_path / 'evil.md').exists()


def test_write_file_accepts_absolute_inside(tmp_path):
    result = make_tools(tmp_path).execute(
        'write_file', {'path': str(tmp_path / 'abs.md'), 'content': 'x'},
    )
    assert result.is_error is False
    assert (tmp_path / 'abs.md').exists()


def test_list_dir_lists_entries_and_ignores_noise(tmp_path):
    (tmp_path / 'README.md').write_text('x', encoding='utf-8')
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'main.py').write_text('x', encoding='utf-8')
    for noise in ('.git', 'node_modules', '__pycache__', '.venv'):
        (tmp_path / noise).mkdir()
        (tmp_path / noise / 'junk.txt').write_text('x', encoding='utf-8')
    result = make_tools(tmp_path).execute('list_dir', {'path': '.'})
    assert result.is_error is False
    assert result.splitlines() == ['README.md', 'src/']


def test_list_dir_recursive(tmp_path):
    (tmp_path / 'a' / 'b').mkdir(parents=True)
    (tmp_path / 'a' / 'b' / 'c.md').write_text('x', encoding='utf-8')
    result = make_tools(tmp_path).execute(
        'list_dir', {'path': '.', 'recursive': True},
    )
    assert result.splitlines() == ['a/', 'a/b/', 'a/b/c.md']


def test_list_dir_max_entries_truncates(tmp_path):
    for i in range(3):
        (tmp_path / f'f{i}.txt').write_text('x', encoding='utf-8')
    result = make_tools(tmp_path).execute(
        'list_dir', {'path': '.', 'max_entries': 2},
    )
    assert result.splitlines() == ['f0.txt', 'f1.txt', '（已截断：显示 2 / 3 项）']


def test_list_dir_rejects_file(tmp_path):
    (tmp_path / 'a.txt').write_text('x', encoding='utf-8')
    result = make_tools(tmp_path).execute('list_dir', {'path': 'a.txt'})
    assert result.is_error is True
    assert '不是目录：a.txt' in result


def test_list_dir_allows_outside(tmp_path):
    (tmp_path / 'outer').mkdir()
    (tmp_path / 'outer' / 'a.txt').write_text('x', encoding='utf-8')
    workspace = tmp_path / 'ws'
    workspace.mkdir()
    result = make_tools(workspace).execute('list_dir', {'path': '../outer'})
    assert result.is_error is False
    assert 'a.txt' in result


def test_list_dir_empty(tmp_path):
    result = make_tools(tmp_path).execute('list_dir', {'path': '.'})
    assert result == '（空目录）'

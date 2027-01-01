from src.tools.registry import Tools


def make_tools(workspace):
    return Tools(workspace)


def test_replace_success_and_summary(tmp_path):
    (tmp_path / 'a.md').write_text('a\nb\nc\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'replace', 'old_text': 'b\n', 'new_text': 'B\n'}],
    })
    assert result.is_error is False
    assert result.startswith('已应用补丁：')
    assert '- 修改 a.md (+1/-1)' in result
    assert (tmp_path / 'a.md').read_text(encoding='utf-8') == 'a\nB\nc\n'


def test_replace_preserves_crlf(tmp_path):
    (tmp_path / 'a.md').write_bytes(b'a\r\nb\r\n')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'replace', 'old_text': 'b', 'new_text': 'B'}],
    })
    assert result.is_error is False
    assert (tmp_path / 'a.md').read_bytes() == b'a\r\nB\r\n'


def test_replace_not_found_gives_closest_match_hint(tmp_path):
    (tmp_path / 'a.md').write_text('alpha\nbeta\ngamma\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'replace', 'old_text': 'betta\n', 'new_text': 'x'}],
    })
    assert result.is_error is True
    assert 'old_text 在 a.md 中未找到' in result
    assert '最接近的匹配' in result


def test_replace_not_found_no_hint(tmp_path):
    (tmp_path / 'a.md').write_text('aaaa\nbbbb\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'replace', 'old_text': 'zzzzzzzzzz\n', 'new_text': 'x'}],
    })
    assert result.is_error is True
    assert 'old_text 在 a.md 中未找到' in result
    assert '最接近的匹配' not in result


def test_replace_duplicate_match_lists_lines(tmp_path):
    (tmp_path / 'a.md').write_text('x\ny\nx\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'replace', 'old_text': 'x\n', 'new_text': 'z\n'}],
    })
    assert result.is_error is True
    assert 'old_text 在 a.md 中出现多次（第 1、3 行）' in result
    assert (tmp_path / 'a.md').read_text(encoding='utf-8') == 'x\ny\nx\n'


def test_replace_requires_old_text(tmp_path):
    (tmp_path / 'a.md').write_text('a\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'replace', 'old_text': '', 'new_text': 'x'}],
    })
    assert result.is_error is True
    assert 'replace 需要 old_text：a.md' in result


def test_replace_missing_file(tmp_path):
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'nope.md', 'action': 'replace', 'old_text': 'a', 'new_text': 'b'}],
    })
    assert result.is_error is True
    assert '要修改的文件不存在：nope.md' in result


def test_create_new_file_creates_parents_and_trailing_newline(tmp_path):
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'docs/plan.md', 'action': 'create', 'new_text': 'hello'}],
    })
    assert result.is_error is False
    assert '- 新增 docs/plan.md (+1/-0)' in result
    assert (tmp_path / 'docs' / 'plan.md').read_text(encoding='utf-8') == 'hello\n'


def test_create_rejects_existing_file(tmp_path):
    (tmp_path / 'plan.md').write_text('old', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'plan.md', 'action': 'create', 'new_text': 'new'}],
    })
    assert result.is_error is True
    assert '要创建的文件已存在：plan.md' in result
    assert (tmp_path / 'plan.md').read_text(encoding='utf-8') == 'old'


def test_add_appends_and_glues_newline(tmp_path):
    (tmp_path / 'a.md').write_text('line', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'add', 'new_text': 'more'}],
    })
    assert result.is_error is False
    assert (tmp_path / 'a.md').read_text(encoding='utf-8') == 'line\nmore\n'


def test_multiple_edits_same_file_applied_in_order(tmp_path):
    (tmp_path / 'a.md').write_text('a\nb\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [
            {'path': 'a.md', 'action': 'replace', 'old_text': 'a\n', 'new_text': 'x\n'},
            {'path': 'a.md', 'action': 'replace', 'old_text': 'b\n', 'new_text': 'y\n'},
        ],
    })
    assert result.is_error is False
    assert (tmp_path / 'a.md').read_text(encoding='utf-8') == 'x\ny\n'
    assert '- 修改 a.md (+2/-2)' in result


def test_batch_is_all_or_nothing(tmp_path):
    (tmp_path / 'a.md').write_text('a\n', encoding='utf-8')
    (tmp_path / 'b.md').write_text('b\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [
            {'path': 'a.md', 'action': 'replace', 'old_text': 'a\n', 'new_text': 'A\n'},
            {'path': 'b.md', 'action': 'replace', 'old_text': 'missing\n', 'new_text': 'B\n'},
        ],
    })
    assert result.is_error is True
    assert (tmp_path / 'a.md').read_text(encoding='utf-8') == 'a\n'
    assert (tmp_path / 'b.md').read_text(encoding='utf-8') == 'b\n'


def test_dry_run_does_not_write(tmp_path):
    (tmp_path / 'a.md').write_text('a\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'replace', 'old_text': 'a\n', 'new_text': 'A\n'}],
        'dry_run': True,
    })
    assert result.is_error is False
    assert result.startswith('补丁预检通过（未写盘）：')
    assert (tmp_path / 'a.md').read_text(encoding='utf-8') == 'a\n'


def test_noop_patch_reports_no_changes(tmp_path):
    (tmp_path / 'a.md').write_text('a\n', encoding='utf-8')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'replace', 'old_text': 'a\n', 'new_text': 'a\n'}],
    })
    assert result.is_error is False
    assert '- 无变更' in result


def test_unknown_action_rejected_by_validation(tmp_path):
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'delete'}],
    })
    assert result.is_error is True
    assert '错误：apply_patch 参数不合法' in result


def test_edits_required_and_non_empty(tmp_path):
    tools = make_tools(tmp_path)
    assert '缺少必填参数：edits' in tools.execute('apply_patch', {})
    assert 'edits 至少需要 1 项' in tools.execute('apply_patch', {'edits': []})


def test_create_rejects_old_text(tmp_path):
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a.md', 'action': 'create', 'old_text': 'x', 'new_text': 'y'}],
    })
    assert result.is_error is True
    assert 'create 不接受 old_text：a.md' in result


def test_rejects_path_escape(tmp_path):
    workspace = tmp_path / 'ws'
    workspace.mkdir()
    result = make_tools(workspace).execute('apply_patch', {
        'edits': [{'path': '../evil.md', 'action': 'create', 'new_text': 'x'}],
    })
    assert result.is_error is True
    assert '路径越出工作区' in result
    assert not (tmp_path / 'evil.md').exists()


def test_rejects_null_byte_in_path(tmp_path):
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'a\x00b.md', 'action': 'create', 'new_text': 'x'}],
    })
    assert result.is_error is True
    assert '包含空字节' in result


def test_rejects_non_utf8_file(tmp_path):
    (tmp_path / 'bad.md').write_bytes(b'\xff\xfe')
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [{'path': 'bad.md', 'action': 'replace', 'old_text': 'x', 'new_text': 'y'}],
    })
    assert result.is_error is True
    assert '不是 UTF-8 文本' in result


def test_does_not_touch_file_when_write_fails(tmp_path, monkeypatch):
    (tmp_path / 'a.md').write_text('a\n', encoding='utf-8')
    (tmp_path / 'b.md').write_text('b\n', encoding='utf-8')

    original_replace = __import__('os').replace

    def flaky_replace(src, dst):
        if str(dst).endswith('b.md'):
            raise OSError('disk full')
        return original_replace(src, dst)

    monkeypatch.setattr('src.tools.apply_patch.os.replace', flaky_replace)
    result = make_tools(tmp_path).execute('apply_patch', {
        'edits': [
            {'path': 'a.md', 'action': 'replace', 'old_text': 'a\n', 'new_text': 'A\n'},
            {'path': 'b.md', 'action': 'replace', 'old_text': 'b\n', 'new_text': 'B\n'},
        ],
    })
    assert result.is_error is True
    assert 'disk full' in result
    assert (tmp_path / 'a.md').read_text(encoding='utf-8') == 'a\n'
    assert (tmp_path / 'b.md').read_text(encoding='utf-8') == 'b\n'

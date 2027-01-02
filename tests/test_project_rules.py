from src.project_rules import load_project_rules


def test_load_project_rules_reads_file(tmp_path):
    (tmp_path / 'AGENTS.md').write_text('# 规范\n称呼迅哥\n', encoding='utf-8')
    assert load_project_rules(str(tmp_path)) == '# 规范\n称呼迅哥'


def test_load_project_rules_missing(tmp_path):
    assert load_project_rules(str(tmp_path)) == ''


def test_load_project_rules_truncates(tmp_path):
    (tmp_path / 'AGENTS.md').write_text('x' * 5000, encoding='utf-8')
    result = load_project_rules(str(tmp_path))
    assert result.endswith('…（已截断）')
    assert len(result) == 4000 + len('\n…（已截断）')


def test_load_project_rules_non_utf8(tmp_path):
    (tmp_path / 'AGENTS.md').write_bytes(b'\xff\xfe\x00garbage')
    assert load_project_rules(str(tmp_path)) == ''

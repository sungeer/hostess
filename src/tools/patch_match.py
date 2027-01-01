import difflib

_CLOSEST_MATCH_MAX_CHARS = 512_000
_CLOSEST_MATCH_MAX_LINES = 20_000
_CLOSEST_MATCH_MIN_SCORE = 55.0
_CLOSEST_MATCH_SNIPPET_LIMIT = 14
_CLOSEST_MATCH_LINE_CHARS = 200
_DUPLICATE_LINE_LIMIT = 5


def closest_match_error(path: str, norm_content: str, norm_old: str) -> str:
    """old_text 找不到时，给出最接近的匹配片段，方便模型自己修正。"""
    missing = f'old_text 在 {path} 中未找到'
    if (
        len(norm_content) > _CLOSEST_MATCH_MAX_CHARS
        or len(norm_old) > _CLOSEST_MATCH_SNIPPET_LIMIT * _CLOSEST_MATCH_LINE_CHARS
        or norm_content.count('\n') > _CLOSEST_MATCH_MAX_LINES
    ):
        return missing
    needle = norm_old.removesuffix('\n')
    win_len = needle.count('\n') + 1
    if not needle or win_len > _CLOSEST_MATCH_SNIPPET_LIMIT:
        return missing

    file_lines = norm_content.split('\n')
    best_score = 0.0
    best_start = 0
    matcher = difflib.SequenceMatcher()
    matcher.set_seq2(needle)
    for idx in range(len(file_lines) - win_len + 1):
        candidate = file_lines[idx] if win_len == 1 else '\n'.join(file_lines[idx:idx + win_len])
        matcher.set_seq1(candidate)
        score = matcher.ratio() * 100
        if score > best_score:
            best_score = score
            best_start = idx
    if best_score < _CLOSEST_MATCH_MIN_SCORE:
        return missing

    ctx_start = max(0, best_start - 1)
    ctx_end = min(len(file_lines), best_start + win_len + 1)
    if ctx_end - ctx_start > _CLOSEST_MATCH_SNIPPET_LIMIT:
        ctx_start = best_start
        ctx_end = min(len(file_lines), best_start + _CLOSEST_MATCH_SNIPPET_LIMIT)
    snippet = '\n'.join(
        f'{line_no}| {file_lines[line_no - 1][:_CLOSEST_MATCH_LINE_CHARS]}'
        for line_no in range(ctx_start + 1, ctx_end + 1)
    )
    return f'{missing}。最接近的匹配（第 {ctx_start + 1}-{ctx_end} 行）：\n{snippet}'


def duplicate_match_error(path: str, norm_content: str, norm_old: str, first_pos: int) -> str:
    """old_text 命中多处时，列出行号并拒绝修改。"""
    lines: list[int] = [1 + norm_content.count('\n', 0, first_pos)]
    search_from = first_pos + 1
    has_more = False
    while True:
        found = norm_content.find(norm_old, search_from)
        if found < 0:
            break
        if len(lines) >= _DUPLICATE_LINE_LIMIT:
            has_more = True
            break
        lines.append(1 + norm_content.count('\n', 0, found))
        search_from = found + 1
    suffix = ' 等' if has_more else ''
    locations = '、'.join(str(line) for line in lines)
    return (
        f'old_text 在 {path} 中出现多次（第 {locations} 行{suffix}）；'
        '请带上上下文使其唯一匹配'
    )


def diff_stats(before: str, after: str) -> tuple[int, int]:
    """统计新增/删除行数，用于补丁摘要。"""
    before_lines = before.replace('\r\n', '\n').splitlines()
    after_lines = after.replace('\r\n', '\n').splitlines()
    added = deleted = 0
    matcher = difflib.SequenceMatcher(None, before_lines, after_lines, autojunk=False)
    for tag, src_start, src_end, dst_start, dst_end in matcher.get_opcodes():
        if tag in ('replace', 'delete'):
            deleted += src_end - src_start
        if tag in ('replace', 'insert'):
            added += dst_end - dst_start
    return added, deleted

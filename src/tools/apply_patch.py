import os
import stat
import tempfile
from pathlib import Path

from src.tools.patch_match import closest_match_error, diff_stats, duplicate_match_error
from src.tools.paths import display_path, resolve_path
from src.tools.result import ToolResult

NAME = 'apply_patch'
DESCRIPTION = '编辑文件（支持多文件批量）；replace 的 new_text 留空可删除该段行。'
PARAMETERS = {
    'type': 'object',
    'properties': {
        'edits': {
            'type': 'array',
            'description': '按顺序执行的编辑列表',
            'minItems': 1,
            'maxItems': 20,
            'items': {
                'type': 'object',
                'properties': {
                    'path': {'type': 'string', 'minLength': 1, 'description': '文件路径，工作区内相对路径或绝对路径'},
                    'action': {
                        'type': 'string',
                        'enum': ['replace', 'add', 'create'],
                        'description': 'add 追加或新建；create 要求文件不存在；replace 替换唯一精确匹配',
                    },
                    'old_text': {'type': 'string', 'description': 'replace 使用的唯一精确匹配文本'},
                    'new_text': {'type': 'string', 'description': 'replace、add、create 写入的新文本'},
                },
                'required': ['path', 'action'],
                'additionalProperties': False,
            },
        },
        'dry_run': {'type': 'boolean', 'description': '只校验并返回摘要，不写盘'},
    },
    'required': ['edits'],
    'additionalProperties': False,
}


def _validate_path(path) -> str:
    if not isinstance(path, str) or not path.strip():
        raise ValueError('补丁 path 不能为空')
    if '\x00' in path:
        raise ValueError(f'补丁 path 包含空字节：{path!r}')
    return path.strip()


def _read_target(target: Path, raw_path: str) -> str | None:
    if not target.exists():
        return None
    if not stat.S_ISREG(target.stat().st_mode):
        raise ValueError(f'不是普通文件：{raw_path}')
    try:
        return target.read_bytes().decode('utf-8')
    except UnicodeDecodeError:
        raise ValueError(f'不是 UTF-8 文本：{raw_path}')


def _atomic_write(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix='.patch-')
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(content.encode('utf-8'))
        os.replace(tmp_name, target)
    except Exception:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def _commit(originals: dict, changes: dict) -> None:
    """全部写盘；中途失败则把已经写过的文件恢复原样。"""
    attempted: list[Path] = []
    try:
        for target, final in changes.items():
            attempted.append(target)
            _atomic_write(target, final)
    except Exception:
        for target in reversed(attempted):
            original = originals[target]
            try:
                if original is None:
                    target.unlink(missing_ok=True)
                else:
                    _atomic_write(target, original)
            except OSError:
                pass
        raise


def _apply_text_edit(action: str, current: str | None, raw_path: str, edit: dict) -> str:
    """在内存里算出一条编辑后的完整文本。"""
    if action in ('create', 'add'):
        if edit.get('old_text') not in (None, ''):
            raise ValueError(f'{action} 不接受 old_text：{raw_path}')
        new_text = edit.get('new_text')
        if not isinstance(new_text, str):
            raise ValueError(f'{action} 需要 new_text：{raw_path}')
        if action == 'create' and current is not None:
            raise ValueError(f'要创建的文件已存在：{raw_path}')
        existing = current or ''
        norm_content = existing.replace('\r\n', '\n')
        norm_new = new_text.replace('\r\n', '\n')
        if (
            norm_content and norm_new
            and not norm_content.endswith('\n')
            and not norm_new.startswith('\n')
        ):
            norm_content += '\n'
        updated = norm_content + norm_new
        if updated and not updated.endswith('\n'):
            updated += '\n'
        use_crlf = '\r\n' in existing or (current is None and '\r\n' in new_text)
        return updated.replace('\n', '\r\n') if use_crlf else updated

    old_text = edit.get('old_text')
    if not isinstance(old_text, str) or not old_text:
        raise ValueError(f'replace 需要 old_text：{raw_path}')
    new_text = edit.get('new_text')
    if not isinstance(new_text, str):
        raise ValueError(f'replace 需要 new_text：{raw_path}')
    if current is None:
        raise ValueError(f'要修改的文件不存在：{raw_path}')
    norm_content = current.replace('\r\n', '\n')
    norm_old = old_text.replace('\r\n', '\n')
    pos = norm_content.find(norm_old)
    if pos < 0:
        raise ValueError(closest_match_error(raw_path, norm_content, norm_old))
    if norm_content.find(norm_old, pos + 1) >= 0:
        raise ValueError(duplicate_match_error(raw_path, norm_content, norm_old, pos))
    updated = (
        norm_content[:pos]
        + new_text.replace('\r\n', '\n')
        + norm_content[pos + len(norm_old):]
    )
    return updated.replace('\n', '\r\n') if '\r\n' in current else updated


def run(workspace, edits: list, dry_run: bool = False) -> ToolResult:
    try:
        return _run(workspace, edits, dry_run)
    except PermissionError as exc:
        return ToolResult.error(f'错误：{exc}')
    except Exception as exc:
        return ToolResult.error(f'错误：apply_patch 执行失败 — {exc}')


def _run(workspace, edits: list, dry_run: bool) -> ToolResult:
    originals: dict[Path, str | None] = {}
    state: dict[Path, str | None] = {}

    for edit in edits:
        if not isinstance(edit, dict):
            raise ValueError('每条编辑必须是对象')
        raw_path = _validate_path(edit.get('path'))
        target = resolve_path(workspace, raw_path)
        action = edit.get('action')
        if action not in ('replace', 'add', 'create'):
            raise ValueError(f'未知的 action：{action}')
        if target not in state:
            originals[target] = state[target] = _read_target(target, raw_path)
        state[target] = _apply_text_edit(action, state[target], raw_path, edit)

    changes = {target: value for target, value in state.items() if originals[target] != value}
    summaries: list[str] = []
    for target, final in changes.items():
        original = originals[target] or ''
        action_name = '新增' if originals[target] is None else '修改'
        added, deleted = diff_stats(original, final)
        stats = f' (+{added}/-{deleted})' if added or deleted else ''
        summaries.append(f'- {action_name} {display_path(workspace, target)}{stats}')
    summary = '\n'.join(summaries) if summaries else '- 无变更'

    if dry_run:
        return ToolResult(f'补丁预检通过（未写盘）：\n{summary}')

    _commit(originals, changes)
    return ToolResult(f'已应用补丁：\n{summary}')

from pathlib import Path

MAX_PROJECT_RULES_CHARS = 4000


def load_project_rules(workspace: str) -> str:
    """读取工作区根目录 AGENTS.md 作为项目规范；不存在或读取失败返回空串。"""
    rules_path = Path(workspace) / 'AGENTS.md'
    try:
        text = rules_path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return ''
    if len(text) > MAX_PROJECT_RULES_CHARS:
        text = text[:MAX_PROJECT_RULES_CHARS] + '\n…（已截断）'
    return text.strip()

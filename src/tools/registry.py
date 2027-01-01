from src.tools import (
    apply_patch,
    bash,
    find_files,
    grep,
    list_dir,
    read_file,
    web_fetch,
    web_search,
    write_file,
)
from src.tools.result import ToolResult
from src.tools.validate import validate

TOOL_MODULES = (
    read_file,
    write_file,
    apply_patch,
    list_dir,
    find_files,
    grep,
    bash,
    web_search,
    web_fetch,
)


class Tools:
    """工具集合：聚合 schema、校验参数并分发执行。"""

    def __init__(self, workspace, bash_path=None, modules=TOOL_MODULES) -> None:
        self.workspace = workspace
        self.bash_path = bash_path
        self._tools = {module.NAME: module for module in modules}

    def names(self) -> list[str]:
        return list(self._tools)

    def schemas(self) -> list[dict]:
        return [
            {
                'type': 'function',
                'function': {
                    'name': module.NAME,
                    'description': module.DESCRIPTION,
                    'parameters': module.PARAMETERS,
                },
            }
            for module in self._tools.values()
        ]

    def execute(self, name: str, params) -> ToolResult:
        module = self._tools.get(name)
        if module is None:
            return ToolResult.error(f'错误：未知工具 {name}')
        if not isinstance(params, dict):
            return ToolResult.error(f'错误：{name} 参数必须是 JSON 对象')

        errors = validate(params, {**module.PARAMETERS, 'type': 'object'})
        if errors:
            return ToolResult.error(f'错误：{name} 参数不合法 — ' + '；'.join(errors))

        try:
            if module is bash:
                result = module.run(self.workspace, bash_path=self.bash_path, **params)
            else:
                result = module.run(self.workspace, **params)
        except Exception as exc:
            return ToolResult.error(f'错误：{name} 执行异常 — {exc}')

        if isinstance(result, ToolResult):
            return result
        return ToolResult(result)

class ToolResult(str):
    """工具执行结果：保留字符串行为，同时带失败标记。"""

    def __new__(
        cls,
        content: str,
        *,
        is_error: bool = False,
        error_code: str | None = None,
    ) -> 'ToolResult':
        obj = str.__new__(cls, content)
        obj.is_error = is_error
        obj.error_code = error_code
        return obj

    @classmethod
    def error(cls, content: str, *, error_code: str | None = None) -> 'ToolResult':
        return cls(content, is_error=True, error_code=error_code)

class Memory:

    def __init__(self) -> None:
        self._messages: list = []

    def add(self, message) -> None:
        """添加一条消息"""
        self._messages.append(message)

    def get_messages(self) -> list:
        """返回消息列表的副本"""
        return list(self._messages)

    def drop_last(self) -> None:
        """撤掉最后一条消息"""
        if self._messages:
            self._messages.pop()

    def truncate(self, size: int) -> None:
        """截断到指定条数，用于一次失败回合的回滚"""
        del self._messages[size:]

    def clear(self) -> None:
        """清空全部历史"""
        self._messages.clear()

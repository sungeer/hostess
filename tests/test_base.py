import pytest

from src.tools.result import ToolResult
from src.tools.registry import Tools
from src.tools.validate import validate


class EchoModule:
    NAME = 'echo'
    DESCRIPTION = '回显消息'
    PARAMETERS = {
        'type': 'object',
        'properties': {
            'msg': {'type': 'string', 'minLength': 1},
            'n': {'type': 'integer', 'minimum': 1, 'maximum': 5},
            'mode': {'type': 'string', 'enum': ['a', 'b']},
        },
        'required': ['msg'],
        'additionalProperties': False,
    }

    @staticmethod
    def run(workspace, msg, n=1, mode='a'):
        return msg * n


class BoomModule:
    NAME = 'boom'
    DESCRIPTION = '总是抛异常'
    PARAMETERS = {'type': 'object', 'properties': {}, 'additionalProperties': False}

    @staticmethod
    def run(workspace):
        raise RuntimeError('kaboom')


def make_tools(tmp_path):
    return Tools(tmp_path, modules=(EchoModule, BoomModule))


def test_result_keeps_string_behaviour():
    result = ToolResult('ok')
    assert result == 'ok'
    assert result.is_error is False
    assert result.error_code is None


def test_result_error_flag():
    result = ToolResult.error('bad', error_code='E1')
    assert result == 'bad'
    assert result.is_error is True
    assert result.error_code == 'E1'


def test_validate_ok():
    schema = EchoModule.PARAMETERS
    assert validate({'msg': 'a', 'n': 2, 'mode': 'b'}, schema) == []


def test_validate_type():
    assert validate({'msg': 1}, EchoModule.PARAMETERS) == ['msg 类型必须是 string']


def test_validate_required():
    assert validate({}, EchoModule.PARAMETERS) == ['缺少必填参数：msg']


def test_validate_minimum_and_maximum():
    schema = EchoModule.PARAMETERS
    assert validate({'msg': 'a', 'n': 0}, schema) == ['n 不能小于 1']
    assert validate({'msg': 'a', 'n': 9}, schema) == ['n 不能大于 5']


def test_validate_enum():
    assert validate({'msg': 'a', 'mode': 'c'}, EchoModule.PARAMETERS) == [
        "mode 必须是 ['a', 'b'] 之一",
    ]


def test_validate_min_length():
    assert validate({'msg': ''}, EchoModule.PARAMETERS) == ['msg 长度不能小于 1']


def test_validate_unknown_field():
    assert validate({'msg': 'a', 'extra': 1}, EchoModule.PARAMETERS) == ['未知参数：extra']


def test_tools_runs_valid_tool(tmp_path):
    result = make_tools(tmp_path).execute('echo', {'msg': 'ab', 'n': 2})
    assert result == 'abab'
    assert result.is_error is False


def test_tools_unknown_tool(tmp_path):
    result = make_tools(tmp_path).execute('nope', {})
    assert result.is_error is True
    assert result == '错误：未知工具 nope'


def test_tools_rejects_invalid_parameters(tmp_path):
    result = make_tools(tmp_path).execute('echo', {})
    assert result.is_error is True
    assert '错误：echo 参数不合法 — 缺少必填参数：msg' in result


def test_tools_rejects_non_object(tmp_path):
    result = make_tools(tmp_path).execute('echo', ['msg'])
    assert result.is_error is True
    assert result == '错误：echo 参数必须是 JSON 对象'


def test_tools_wraps_execute_exceptions(tmp_path):
    result = make_tools(tmp_path).execute('boom', {})
    assert result.is_error is True
    assert result == '错误：boom 执行异常 — kaboom'


def test_schemas_use_function_calling_shape(tmp_path):
    schemas = make_tools(tmp_path).schemas()
    assert [item['function']['name'] for item in schemas] == ['echo', 'boom']
    assert schemas[0]['type'] == 'function'
    assert schemas[0]['function']['description'] == '回显消息'
    assert schemas[0]['function']['parameters'] is EchoModule.PARAMETERS

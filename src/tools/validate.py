def _is_integer(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


_TYPE_CHECKS = {
    'string': lambda value: isinstance(value, str),
    'integer': _is_integer,
    'number': lambda value: isinstance(value, (int, float)) and not isinstance(value, bool),
    'boolean': lambda value: isinstance(value, bool),
    'array': lambda value: isinstance(value, list),
    'object': lambda value: isinstance(value, dict),
    'null': lambda value: value is None,
}


def validate(value, schema: dict, path: str = '') -> list[str]:
    """按 JSON Schema 子集校验参数，返回错误信息列表。"""
    label = path or '参数'
    errors: list[str] = []

    if 'type' in schema:
        expected = schema['type']
        types = expected if isinstance(expected, list) else [expected]
        if not any(_TYPE_CHECKS.get(name, lambda value: False)(value) for name in types):
            return [f'{label} 类型必须是 {expected}']

    if 'enum' in schema and value not in schema['enum']:
        errors.append(f'{label} 必须是 {schema["enum"]} 之一')

    if isinstance(value, str) and 'minLength' in schema and len(value) < schema['minLength']:
        errors.append(f'{label} 长度不能小于 {schema["minLength"]}')

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if 'minimum' in schema and value < schema['minimum']:
            errors.append(f'{label} 不能小于 {schema["minimum"]}')
        if 'maximum' in schema and value > schema['maximum']:
            errors.append(f'{label} 不能大于 {schema["maximum"]}')

    if isinstance(value, list):
        if 'minItems' in schema and len(value) < schema['minItems']:
            errors.append(f'{label} 至少需要 {schema["minItems"]} 项')
        if 'maxItems' in schema and len(value) > schema['maxItems']:
            errors.append(f'{label} 最多 {schema["maxItems"]} 项')
        if 'items' in schema:
            for index, item in enumerate(value):
                errors.extend(validate(item, schema['items'], f'{label}[{index}]'))

    if isinstance(value, dict):
        prefix = f'{path}.' if path else ''
        for required in schema.get('required', []):
            if required not in value:
                errors.append(f'缺少必填参数：{prefix}{required}')
        properties = schema.get('properties', {})
        if schema.get('additionalProperties') is False:
            for key in value:
                if key not in properties:
                    errors.append(f'未知参数：{key}')
        for key, item in value.items():
            if key in properties:
                errors.extend(validate(item, properties[key], f'{prefix}{key}'))

    return errors

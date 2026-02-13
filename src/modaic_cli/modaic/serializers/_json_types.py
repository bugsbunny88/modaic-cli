import typing

import dspy
from pydantic import Field
from pydantic import create_model


TYPE_KEY: typing.Final = 'type'
OBJECT_KEY: typing.Final = 'object'
ARRAY_KEY: typing.Final = 'array'

INCLUDED_FIELD_KWARGS: typing.Final = frozenset((
    'desc',
    'alias',
    'alias_priority',
    'validation_alias',
    'serialization_alias',
    'title',
    'description',
    'exclude',
    'discriminator',
    'deprecated',
    'frozen',
    'validate_default',
    'repr',
    'init',
    'init_var',
    'kw_only',
    'pattern',
    'strict',
    'coerce_numbers_to_str',
    'gt',
    'ge',
    'lt',
    'le',
    'multiple_of',
    'allow_inf_nan',
    'max_digits',
    'decimal_places',
    'min_length',
    'max_length',
    'union_mode',
    'fail_fast',
))


def _handle_object(
    schema_dict: dict,
    defs: dict | None = None,
) -> type:
    """Deserialize basic object types into dict type.

    Returns:
        A dict type annotation.
    """
    additional = schema_dict.get('additionalProperties')
    if additional is True:
        return dict
    value_type = json_to_type(additional, defs)
    return dict[str, value_type]


def _handle_array(
    schema_dict: dict,
    defs: dict | None = None,
) -> type:
    """Deserialize arrays into lists, sets, or tuple type.

    Returns:
        A list, set, or tuple type annotation.

    Raises:
        ValueError: If the array schema is invalid.
    """
    array_elements = schema_dict.get('items')
    if array_elements is not None:
        collection = set if schema_dict.get('uniqueItems') else list
        if not array_elements:
            return collection
        return collection[json_to_type(array_elements, defs)]
    has_bounds = 'maxItems' in schema_dict and 'minItems' in schema_dict
    prefix = schema_dict.get('prefixItems')
    if has_bounds and prefix:
        type_entries = tuple(json_to_type(entry, defs) for entry in prefix)
        return tuple[type_entries]
    msg = f'Invalid array: {schema_dict}'
    raise ValueError(msg)


def _build_single_field(
    field_spec: dict,
    defs: dict | None,
) -> tuple:
    """Build a single Pydantic field tuple for create_model.

    Returns:
        A tuple of (type, Field) for the model.
    """
    field_kwargs = {
        key: attr for key, attr in field_spec.items() if key in INCLUDED_FIELD_KWARGS
    }
    default_val = field_spec.get('default')
    field_type = json_to_type(field_spec, defs)
    if default_val:
        return (field_type, Field(default=default_val, **field_kwargs))
    return (field_type, Field(..., **field_kwargs))


def _build_model_fields(
    properties: dict,
    defs: dict | None,
) -> dict:
    """Build all field tuples from schema properties.

    Returns:
        A dict mapping field names to (type, Field) tuples.
    """
    return {
        fname: _build_single_field(fspec, defs) for fname, fspec in properties.items()
    }


def _handle_custom_type(
    ref: str,
    defs: dict | None = None,
) -> type:
    """Deserialize custom types from $def into dspy types.

    Returns:
        The resolved Python type.

    Raises:
        ValueError: If the type definition is invalid.
    """
    dspy_types = {
        'dspy.Image': dspy.Image,
        'dspy.Audio': dspy.Audio,
        'dspy.History': dspy.History,
        'dspy.Tool': dspy.Tool,
        'dspy.ToolCalls': dspy.ToolCalls,
        'dspy.Code': dspy.Code,
    }
    type_name = ref.rsplit('/', maxsplit=1)[-1]
    type_def = defs[type_name]
    if dspy_types.get(type_def[TYPE_KEY]):
        return dspy_types.get(type_def[TYPE_KEY])
    if type_def[TYPE_KEY] != OBJECT_KEY:
        msg = f'Invalid type: {type_def}'
        raise ValueError(msg)
    return create_model(
        type_name,
        **_build_model_fields(type_def['properties'], defs),
    )


def _resolve_typed_schema(
    type_key: str,
    json_type: dict,
    defs: dict | None,
) -> type:
    """Resolve a schema with an explicit type field.

    Returns:
        The resolved Python type.

    Raises:
        ValueError: If the type key is unrecognized.
    """
    primitive_types = {
        'string': str,
        'number': float,
        'integer': int,
        'boolean': bool,
        'null': None,
    }
    primitive = primitive_types.get(type_key)
    if primitive is not None:
        return primitive
    if type_key == ARRAY_KEY:
        return _handle_array(json_type, defs)
    if type_key == OBJECT_KEY:
        return _handle_object(json_type, defs)
    msg = f'Invalid type: {type_key}'
    raise ValueError(msg)


def json_to_type(
    json_type: dict,
    defs: dict | None = None,
) -> type:
    """Deserialize a JSON schema into a Python type.

    Returns:
        The resolved Python type.

    Raises:
        ValueError: If the JSON schema is invalid.
    """
    type_key = json_type.get(TYPE_KEY)
    if type_key is not None:
        return _resolve_typed_schema(type_key, json_type, defs)
    ref = json_type.get('$ref')
    if ref:
        return _handle_custom_type(ref, defs)
    any_of = json_type.get('anyOf')
    if any_of:
        union = json_to_type(any_of[0], defs)
        for entry in any_of[1:]:
            union |= json_to_type(entry, defs)
        return union
    msg = f'Invalid json schema: {json_type}'
    raise ValueError(msg)

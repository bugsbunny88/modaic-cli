import inspect
import typing

import dspy
from pydantic import BeforeValidator
from pydantic import PlainSerializer
from pydantic.json_schema import GenerateJsonSchema
from pydantic.json_schema import JsonSchemaValue

from modaic_cli.modaic.serializers._json_types import INCLUDED_FIELD_KWARGS
from modaic_cli.modaic.serializers._json_types import json_to_type


if typing.TYPE_CHECKING:
    from pydantic.json_schema import CoreSchemaOrField

_DSPY_SCHEMA_TYPES: typing.Final = (
    dspy.Image,
    dspy.Audio,
    dspy.History,
    dspy.Tool,
    dspy.ToolCalls,
    dspy.Code,
)


def _build_signature_field(
    field_spec: dict,
    defs: dict,
) -> tuple:
    """Build a single DSPy signature field tuple.

    Returns:
        A tuple of (type, field) for the DSPy signature.
    """
    field_kwargs = {
        key: attr for key, attr in field_spec.items() if key in INCLUDED_FIELD_KWARGS
    }
    field_fn = (
        dspy.InputField
        if field_spec.get('__dspy_field_type') == 'input'
        else dspy.OutputField
    )
    if field_spec.get('default'):
        return (
            json_to_type(field_spec, defs),
            field_fn(default=field_spec.get('default'), **field_kwargs),
        )
    return (json_to_type(field_spec, defs), field_fn(**field_kwargs))


def _deserialize_dspy_signatures(
    signature_data: dict | type[dspy.Signature],
) -> type[dspy.Signature]:
    """Deserialize a dictionary into a DSPy signature.

    Not all signatures can be deserialized.
    - All fields (and fields of fields) cannot have default factories
    - Frozensets will be serialized to sets
    - tuples without arguments will be serialized to lists.

    Returns:
        A DSPy Signature class.
    """
    if inspect.isclass(signature_data) and issubclass(
        signature_data,
        dspy.Signature,
    ):
        return signature_data
    defs = signature_data.get('$defs', {})
    properties = signature_data.get('properties', {})
    fields = {
        name: _build_signature_field(spec, defs) for name, spec in properties.items()
    }
    return dspy.make_signature(
        signature=fields,
        instructions=signature_data.get('description'),
        signature_name=signature_data.get('title'),
    )


def _resolve_dspy_type(
    name: str,
    schema: dict,
    parent_generate: typing.Callable,
) -> dict:
    """Generate schema for a DSPy type.

    Returns:
        The generated JSON schema dict.
    """
    schema['metadata']['pydantic_js_functions'] = [
        lambda _cls, _core_schema: {'type': f'dspy.{name}'},
    ]
    return parent_generate(schema)


class DSPyTypeSchemaGenerator(GenerateJsonSchema):
    """JSON schema generator with DSPy type support."""

    def generate_inner(
        self,
        schema: 'CoreSchemaOrField',
    ) -> JsonSchemaValue:
        """Generate inner schema, handling DSPy types.

        Returns:
            The JSON schema value.
        """
        schema_cls = schema.get('cls')
        parent_generate = super().generate_inner
        for dspy_type in _DSPY_SCHEMA_TYPES:
            if schema_cls is dspy_type:
                return _resolve_dspy_type(
                    dspy_type.__name__,
                    schema,
                    parent_generate,
                )
        return parent_generate(schema)


def _deserialize_dspy_lm(
    lm_config: dict | dspy.LM,
) -> dspy.LM | None:
    """Deserialize a language model configuration.

    Returns:
        A dspy.LM instance, or None if not deserializable.
    """
    if isinstance(lm_config, dspy.LM):
        return lm_config
    if isinstance(lm_config, dict):
        return dspy.LM(**lm_config)
    return None


SerializableSignature = typing.Annotated[
    type[dspy.Signature],
    BeforeValidator(_deserialize_dspy_signatures),
    PlainSerializer(
        lambda sig: sig.model_json_schema(
            schema_generator=DSPyTypeSchemaGenerator,
        ),
    ),
]

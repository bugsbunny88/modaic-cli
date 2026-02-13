"""Core RPC schema types for fields, signatures, demos, and language models."""

from __future__ import annotations

from typing import Any
from typing import Literal

from pydantic import BaseModel


FieldType = Literal['string', 'number', 'integer', 'boolean', 'array', 'object'] | dict


class RPCField(BaseModel):
    """A single input or output field in a signature."""

    prefix: str
    type: FieldType
    kind: Literal['input', 'output']
    description: str | None = None


class RPCSignature(BaseModel):
    """A prompt signature defining input and output fields."""

    instructions: str
    input_fields: dict[str, RPCField]
    output_fields: dict[str, RPCField]

    def with_instructions(self, instructions: str) -> RPCSignature:
        """Return a copy with updated instructions."""
        return self.model_copy(update={'instructions': instructions})


class RPCDemo(BaseModel):
    """A single demonstration example with input and output."""

    input: dict[str, Any]
    output: dict[str, Any]


class RPCLM(BaseModel):
    """Language model configuration for RPC rollouts."""

    model: str
    model_type: Literal['chat', 'text', 'responses'] = 'chat'
    temperature: float | None = None
    rollout_id: int | None = None

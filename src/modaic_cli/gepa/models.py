"""Cross-language data models for the GEPA adapter."""

from typing import Any

from gepa import EvaluationBatch
from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from typing_extensions import TypedDict


Example = dict[str, Any]

# Core Cross Language Models ##


class Prediction(BaseModel):
    """Model prediction output with optional error details."""

    model_config = ConfigDict(populate_by_name=True)
    output: Any | None
    error_type: str | None = Field(default=None, alias='errorType')
    error_message: str | None = Field(default=None, alias='errorMessage')
    error_traceback: str | None = Field(default=None, alias='errorTraceback')


class TraceEntry(BaseModel):
    """Single predictor invocation within a trace."""

    predictor: str
    input: Any
    output: Any


class ScoreWithFeedback(BaseModel):
    """Numeric score paired with optional textual feedback."""

    score: float
    feedback: str | None


class Trace(BaseModel):
    """Full execution trace for a single example."""

    example_ind: int
    example: Example
    prediction: Prediction
    trace: list[TraceEntry]
    score: ScoreWithFeedback


################################

# GEPA Adapter Models ##


class ReflectiveExample(TypedDict):
    """Example annotated with generated outputs and feedback for reflection."""

    inputs: Example  # Predictor inputs (may include str, dspy.Image, etc.)
    generated_outputs: (
        Prediction  # Success: dict with output fields, Failure: error message string
    )
    feedback: str  # Always a string - from metric function or parsing error message


# Request Models ##


class EvaluateRequest(BaseModel):
    """Request payload for the /evaluate endpoint."""

    batch: list[Example]
    candidate: dict[str, str]
    capture_traces: bool = False


class MakeReflectiveDatasetRequest(BaseModel):
    """Request payload for the /make_reflective_dataset endpoint."""

    candidate: dict[str, str]
    eval_batch: EvaluationBatch[Trace, Prediction]
    components_to_update: list[str]

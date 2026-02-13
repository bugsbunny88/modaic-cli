"""Test that all vendored packages import cleanly."""


def test_optiglot_models_import():
    from modaic_cli.optiglot.models.predictor import RPCModule

    assert RPCModule is not None


def test_optiglot_settings_import():
    from modaic_cli.optiglot.settings import Settings

    assert Settings is not None


def test_optiglot_utils_import():
    from modaic_cli.optiglot.evaluator import Evaluator

    assert Evaluator is not None


def test_optiglot_optimizers_import():
    from modaic_cli.optiglot.optimizers.bootstrap import BootstrapFewShot
    from modaic_cli.optiglot.optimizers.teleprompt import RPCTeleprompter
    from modaic_cli.optiglot.optimizers.vanilla import LabeledFewShot

    assert BootstrapFewShot is not None
    assert LabeledFewShot is not None
    assert RPCTeleprompter is not None


def test_optiglot_top_level_import():
    from modaic_cli.optiglot.evaluator import Evaluator
    from modaic_cli.optiglot.models.predictor import RPCModule
    from modaic_cli.optiglot.optimizers.bootstrap import BootstrapFewShot
    from modaic_cli.optiglot.optimizers.vanilla import LabeledFewShot

    assert BootstrapFewShot is not None
    assert Evaluator is not None
    assert LabeledFewShot is not None
    assert RPCModule is not None


def test_modaic_auto_import():
    from modaic_cli.modaic.auto._auto_classes import AutoProgram

    assert AutoProgram is not None


def test_modaic_precompiled_import():
    from modaic_cli.modaic.precompiled._program import PrecompiledProgram

    assert PrecompiledProgram is not None


def test_modaic_constants_import():
    from modaic_cli.modaic.constants import MODAIC_API_URL

    assert MODAIC_API_URL is not None


def test_modaic_exceptions_import():
    from modaic_cli.modaic.exceptions.base import ModaicError

    assert ModaicError is not None


def test_modaic_hub_import():
    from modaic_cli.modaic.hub._models import Commit

    assert Commit is not None


def test_modaic_batch_types_import():
    from modaic_cli.modaic.batch.types import BatchRequest
    from modaic_cli.modaic.batch.types import FailedPrediction

    assert BatchRequest is not None
    assert FailedPrediction is not None


def test_gepa_adapter_import():
    from modaic_cli.gepa.adapter import RPCAdapter

    assert RPCAdapter is not None


def test_gepa_models_import():
    from modaic_cli.gepa.models import Prediction

    assert Prediction is not None


def test_gepa_top_level_import():
    from modaic_cli.gepa.adapter import RPCAdapter
    from modaic_cli.gepa.models import Prediction

    assert RPCAdapter is not None
    assert Prediction is not None

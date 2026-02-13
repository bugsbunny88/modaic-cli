"""Predict program with hub serialization and batch support."""

# isort: skip_file
import shutil
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

import dspy
from dspy.signatures import ensure_signature

from modaic_cli.modaic.batch._polling import BatchPollingConfig
from modaic_cli.modaic.batch.types import FailedPrediction
from modaic_cli.modaic.batch.batch import abatch
from modaic_cli.modaic.hub._models import Commit, PushConfig
from modaic_cli.modaic.precompiled._config import PrecompiledConfig
from modaic_cli.modaic.precompiled._program import PrecompiledProgram
from modaic_cli.modaic.serializers._dspy_serde import SerializableSignature


if TYPE_CHECKING:
    from modaic_cli.modaic.probe import ProbeModel


# Config takes in a signature and also an LM since sometimes
# dspy.configure does not set the lm that is serialized.
class PredictConfig(PrecompiledConfig):
    """Configuration for the Predict program."""

    signature: SerializableSignature


ConfigType = PredictConfig | dict
SignatureType = dspy.Signature | str


class _PredictHubMixin:
    """Hub serialization methods for Predict."""

    probe: Optional['ProbeModel']

    def push_to_hub(
        self,
        config: PushConfig,
        *,
        with_code: bool | None = None,
        probe: Optional['ProbeModel'] = None,
    ) -> Commit:
        if with_code is not None:
            warnings.warn(
                'push_to_hub(with_code=...) is not supported'
                ' for modaic.Predict, it will be ignored',
                stacklevel=2,
            )
        self.probe = probe
        return super().push_to_hub(config, with_code=False)

    def save_precompiled(self, path: str, *, _with_auto_classes: bool = False) -> None:
        super().save_precompiled(path, _with_auto_classes=_with_auto_classes)
        path = Path(path)
        # save probe model if it exists
        if self.probe is not None:
            self.probe.save(path)
        # otherwise copy it over from source dir.
        elif self._source is not None:
            self._copy_probe_files(path)

    def _copy_probe_files(self, target_path: Path) -> None:
        pweights = self._source / 'probe.safetensors'
        pconfig = self._source / 'probe.json'
        if pweights.exists() and pconfig.exists():
            shutil.copy2(pweights, target_path / 'probe.safetensors')
            shutil.copy2(pconfig, target_path / 'probe.json')


class Predict(_PredictHubMixin, PrecompiledProgram, dspy.Predict):
    """DSPy Predict module with hub serialization and batch support."""

    config: PredictConfig
    probe: Optional['ProbeModel'] = None

    def __init__(
        self,
        config: ConfigType | SignatureType,
        lm: dspy.LM | None = None,
        **lm_kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> None:
        """Initialize from a config or signature.

        Args:
            config: A config type (dict or PredictConfig)
                or a signature type (dspy.Signature or str).
            lm: Optional dspy.LM.
            **lm_kwargs: Additional keyword arguments to pass to dspy.Predict.
        """
        if not isinstance(config, (dict, PredictConfig)):
            signature = ensure_signature(config)
            config = PredictConfig(signature=signature)
        super().__init__(config, signature=config.signature, **lm_kwargs)
        self.config = self.ensure_config(config)
        self.lm_kwargs = lm_kwargs
        if lm is not None:
            self.lm = lm

    async def abatch(
        self,
        inputs: list[dict],
        *,
        show_progress: bool = True,
        polling: BatchPollingConfig | None = None,
    ) -> list[dspy.Prediction | FailedPrediction]:
        """Run batch inference on a list of inputs.

        Returns:
            A list of Prediction or FailedPrediction results.
        """
        return await abatch(
            self,
            inputs,
            show_progress=show_progress,
            polling=polling,
        )

    @property
    def config_dict(self) -> dict:
        """Deprecated: access .lm_kwargs directly."""
        warnings.warn(
            'modaic.Predict does not store extra lm kwargs'
            ' in self.config, use .lm_kwargs instead',
            UserWarning,
            stacklevel=2,
        )
        return self.lm_kwargs

    def update_config(self, **kwargs: Any) -> None:  # noqa: ANN401 - generic: forwarded kwargs
        """Update LM kwargs (deprecated, use update_lm_kwargs)."""
        warnings.warn(
            'modaic.Predict does not store extra lm kwargs'
            ' in self.config, use update_lm_kwargs instead',
            UserWarning,
            stacklevel=2,
        )
        self.lm_kwargs = {**self.lm_kwargs, **kwargs}

    def update_lm_kwargs(self, **kwargs: Any) -> None:  # noqa: ANN401 - generic: forwarded kwargs
        """Update LM keyword arguments."""
        self.lm_kwargs = {**self.lm_kwargs, **kwargs}

    def load_state(self, state: dict) -> 'Predict':
        """Load state, keeping existing LM only if state has no LM.

        Returns:
            The updated Predict instance.
        """
        existing_lm = self.lm
        loaded = super().load_state(state)
        if state.get('lm') is None and existing_lm is not None:
            self.lm = existing_lm
        return loaded

    def _forward_preprocess(self, **kwargs: Any) -> dict:  # noqa: ANN401 - generic: forwarded kwargs
        # safely call super._forward_preprocess so that it does not override config
        modaic_config = self.config
        self.config = self.lm_kwargs
        preprocessed = super()._forward_preprocess(**kwargs)
        self.lm_kwargs = self.config
        self.config = modaic_config
        return preprocessed

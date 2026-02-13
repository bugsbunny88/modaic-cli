"""PrecompiledConfig base class for program and retriever configs."""

import json
import warnings
from pathlib import Path
from typing import Any
from typing import Self

from pydantic import BaseModel
from pydantic import field_validator

from modaic_cli.modaic.precompiled._path_utils import is_local_path
from modaic_cli.modaic.precompiled._serialization import DspySignatureCodec


_UTF8: str = 'utf-8'


def _write_json(file_path: Path, payload: dict) -> None:
    """Write a dictionary as pretty-printed JSON."""
    with file_path.open('w', encoding=_UTF8) as fh:
        json.dump(payload, fh, indent=2)


def _write_auto_classes(save_dir: Path, auto_map: dict) -> None:
    """Write the auto_classes.json mapping file."""
    from modaic_cli.modaic.module_utils._paths import (  # noqa: PLC0415 - lazy: startup perf
        _module_path,
    )

    class_paths = {name: _module_path(klass) for name, klass in auto_map.items()}
    _write_json(save_dir / 'auto_classes.json', class_paths)


def ensure_config(
    owner: Any,  # noqa: ANN401 - generic: accepts any object with __annotations__
    config: Any,  # noqa: ANN401 - generic: accepts config instance, dict, or None
) -> 'PrecompiledConfig':
    """Validate and coerce a config into the expected type.

    Args:
        owner: The object whose config annotation to look up.
        config: A config instance, dict, or None.

    Returns:
        A validated PrecompiledConfig instance.

    Raises:
        ValueError: If config is not the expected type.
    """
    expected_cls = owner.__annotations__.get('config', PrecompiledConfig)
    if config is None:
        return expected_cls()
    if isinstance(config, dict):
        return expected_cls(**config)
    if config.__class__ is not expected_cls:
        owner_name = owner.__class__.__name__
        msg = (
            'config must be an instance of '
            + owner_name
            + "'s config class ("
            + str(expected_cls)
            + '). Subclasses are not allowed.'
        )
        raise ValueError(msg)
    return config


class PrecompiledConfig(BaseModel):
    """Base configuration for precompiled programs and retrievers."""

    model: str | None = None

    def __getattr__(self, name: str) -> Any:  # noqa: ANN401 - generic: dynamic attribute access
        """Emit deprecation warning when accessing model attribute.

        Returns:
            The attribute value.
        """
        if name == 'model':
            warnings.warn(
                '`model` is deprecated and will be removed in a future release.',
                FutureWarning,
                stacklevel=3,
            )
            return self.model
        return super().__getattr__(name)

    def save_precompiled(
        self,
        path: str | Path,
        extra_auto_classes: dict[str, object] | None = None,
    ) -> None:
        """Save config.json and optionally auto_classes.json.

        Args:
            path: The local folder to save the config to.
            extra_auto_classes: Internal mapping of auto
                class names to instances.
        """
        save_dir = Path(path)
        save_dir.mkdir(parents=True, exist_ok=True)
        _write_json(save_dir / 'config.json', self.to_dict())

        if extra_auto_classes is None:
            return

        auto_map = {'AutoConfig': self, **extra_auto_classes}
        _write_auto_classes(save_dir, auto_map)

    @classmethod
    def from_precompiled(
        cls,
        path: str | Path,
        access_token: str | None = None,
        rev: str = 'main',
        **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> Self:
        """Load config from a local directory or Modaic Hub repo.

        Args:
            path: Local directory or hub repo identifier.
            access_token: Hub access token.
            rev: Git revision to load.
            **kwargs: Overrides for the loaded config.

        Returns:
            An instance of the config class.
        """
        from modaic_cli.modaic.hub._snapshot import (  # noqa: PLC0415 - lazy: startup perf
            load_repo,
        )

        local = is_local_path(path)
        local_dir, _ = load_repo(
            path,
            access_token=access_token,
            is_local=local,
            rev=rev,
        )
        return cls.from_json(str(local_dir / 'config.json'), **kwargs)

    @classmethod
    def from_dict(cls, config_data: dict, **kwargs: Any) -> Self:  # noqa: ANN401 - generic: forwarded kwargs
        """Create a config from a dictionary.

        Args:
            config_data: A dictionary containing config fields.
            **kwargs: Overrides applied on top of config_data.

        Returns:
            An instance of the config class.
        """
        deserialized = DspySignatureCodec.deserialize(config_data)
        overrides = DspySignatureCodec.deserialize(kwargs)
        return cls(**{**deserialized, **overrides})

    @classmethod
    def from_json(cls, path: str, **kwargs: Any) -> Self:  # noqa: ANN401 - generic: forwarded kwargs
        """Load config from a JSON file.

        Args:
            path: Path to the JSON file.
            **kwargs: Overrides applied on top of loaded config.

        Returns:
            An instance of the config class.
        """
        with Path(path).open(encoding=_UTF8) as fh:
            config_dict = json.load(fh)
        return cls.from_dict(config_dict, **kwargs)

    def to_dict(self) -> dict:
        """Convert the config to a dict, serializing DSPy signatures.

        Returns:
            The serialized config dict.
        """
        raw = self.model_dump()
        return DspySignatureCodec.serialize(raw)

    @field_validator('model', mode='before')
    @classmethod
    def _warn_model_deprecated(cls, model_value: str | None) -> Any:  # noqa: ANN401 - generic: pydantic validator return
        if model_value is not None:
            warnings.warn(
                '`model` is deprecated and will be removed in a future release.',
                FutureWarning,
                stacklevel=3,
            )
        return model_value

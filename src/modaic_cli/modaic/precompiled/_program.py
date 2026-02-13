"""PrecompiledProgram class for DSPy-based programs."""

import inspect
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from typing import Self

import dspy

from modaic_cli.modaic.hub._models import Commit
from modaic_cli.modaic.hub._models import PushConfig
from modaic_cli.modaic.hub._push import sync_and_push
from modaic_cli.modaic.hub._snapshot import load_repo
from modaic_cli.modaic.precompiled import _secrets
from modaic_cli.modaic.precompiled._config import PrecompiledConfig
from modaic_cli.modaic.precompiled._config import ensure_config
from modaic_cli.modaic.precompiled._path_utils import is_local_path
from modaic_cli.modaic.precompiled._retriever import Retriever


@dataclass(frozen=True, slots=True)
class LoadCredentials:
    """Credentials for loading a program from a hub repo."""

    access_token: str | None = None
    api_key: str | dict[str, str] | None = None
    hf_token: str | dict[str, str] | None = None


def _resolve_program_config(
    cls: type,
    local_dir: Path,
    config: PrecompiledConfig | dict | None,
) -> PrecompiledConfig:
    """Load and resolve the config for a program class.

    Returns:
        The resolved PrecompiledConfig instance.
    """
    config_class = cls.__annotations__.get('config', PrecompiledConfig)
    overrides = config or {}
    return config_class.from_precompiled(local_dir, **overrides)


def _instantiate_with_config(
    cls: type,
    config: PrecompiledConfig,
    **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
) -> 'PrecompiledProgram':
    """Create a program, passing config if the constructor accepts it.

    Returns:
        The instantiated PrecompiledProgram.
    """
    sig = inspect.signature(cls.__init__)
    if 'config' in sig.parameters:
        return cls(config=config, **kwargs)
    return cls(**kwargs)


def _load_program_state(
    program: 'PrecompiledProgram',
    local_dir: Path,
    api_key: str | dict[str, str] | None,
    hf_token: str | dict[str, str] | None,
) -> None:
    """Load state from program.json or legacy agent.json."""
    program_path = local_dir / 'program.json'
    agent_path = local_dir / 'agent.json'
    state_path = program_path if program_path.exists() else agent_path

    if not state_path.exists():
        return

    secrets = {'api_key': api_key, 'hf_token': hf_token}
    state = _secrets._get_state_with_secrets(state_path, secrets)  # noqa: SLF001 - internal: calling package-private secret helper
    program.load_state(state)


class PrecompiledProgram(dspy.Module):
    """Base class for precompiled DSPy programs.

    Attributes:
        config: The config for the program.
        retriever: The retriever for the program.
    """

    config: PrecompiledConfig
    retriever: Retriever | None
    _source: Path = None
    _source_commit: Commit | None = None
    _from_auto: bool = False

    def __init__(
        self,
        config: PrecompiledConfig | dict | None = None,
        *,
        retriever: Retriever | None = None,
        **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> None:
        self.config = ensure_config(self, config)
        super().__init__(**kwargs)
        self.retriever = retriever

    def save_precompiled(
        self,
        path: str,
        *,
        _with_auto_classes: bool = False,
    ) -> None:
        """Save program.json and config.json to a local folder.

        Args:
            path: The local folder path.
            _with_auto_classes: Whether to save the
                auto classes mapping.
        """
        save_dir = Path(path)
        extra_auto_classes = None
        if _with_auto_classes:
            extra_auto_classes = {'AutoProgram': self}
            if self.retriever is not None:
                extra_auto_classes['AutoRetriever'] = self.retriever
        self.config.save_precompiled(save_dir, extra_auto_classes)
        self.save(save_dir / 'program.json')
        _secrets._clean_secrets(save_dir / 'program.json')  # noqa: SLF001 - internal: calling package-private secret helper

    @classmethod
    def from_precompiled(
        cls,
        path: str | Path,
        config: PrecompiledConfig | dict | None = None,
        credentials: LoadCredentials | None = None,
        rev: str = 'main',
        **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> Self:
        """Load program and config from a local path or hub repo.

        Args:
            path: Local path or hub repo identifier.
            config: Config overrides.
            credentials: Hub and LM credentials.
            rev: Git revision.
            **kwargs: Forwarded to the constructor.

        Returns:
            An instance of the program class.

        Raises:
            ValueError: If called directly on PrecompiledProgram.
        """
        if cls is PrecompiledProgram:
            msg = (
                'from_precompiled() can only be used '
                'on a subclass of PrecompiledProgram.'
            )
            raise ValueError(
                msg,
            )

        creds = credentials or LoadCredentials()
        local_dir, source_commit = load_repo(
            path,
            access_token=creds.access_token,
            is_local=is_local_path(path),
            rev=rev,
        )
        resolved = _resolve_program_config(cls, local_dir, config)
        program = _instantiate_with_config(cls, resolved, **kwargs)
        _load_program_state(program, local_dir, creds.api_key, creds.hf_token)
        program._source = local_dir  # noqa: SLF001 - internal: setting auto-load metadata in classmethod
        program._source_commit = source_commit  # noqa: SLF001 - internal: setting auto-load metadata in classmethod
        return program

    def push_to_hub(
        self,
        config: PushConfig,
        *,
        with_code: bool | None = True,
    ) -> Commit:
        """Push the program and config to Modaic Hub.

        Args:
            config: Hub push configuration.
            with_code: Whether to include source code.

        Returns:
            A Commit representing the pushed state.
        """
        if with_code is None:
            with_code = self._from_auto

        return sync_and_push(self, config, with_code=with_code)

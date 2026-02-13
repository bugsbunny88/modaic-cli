import json
import typing
import warnings
from pathlib import Path

from modaic_cli.modaic.auto._loaders import DEFAULT_REV
from modaic_cli.modaic.auto._loaders import load_auto_class
from modaic_cli.modaic.hub._snapshot import load_repo
from modaic_cli.modaic.precompiled._config import PrecompiledConfig
from modaic_cli.modaic.precompiled._path_utils import is_local_path
from modaic_cli.modaic.precompiled._program import LoadCredentials
from modaic_cli.modaic.precompiled._program import PrecompiledProgram
from modaic_cli.modaic.precompiled._retriever import Retriever


DEFAULT_REV_STR: typing.Final = DEFAULT_REV


def _set_auto_metadata(
    instance: PrecompiledProgram | Retriever,
    repo_dir: Path,
    source_commit: str | None,
) -> None:
    """Stamp auto-load metadata onto a program or retriever."""
    instance._source = repo_dir  # noqa: SLF001 - internal: auto-load metadata stamping
    instance._source_commit = source_commit  # noqa: SLF001 - internal: auto-load metadata stamping
    instance._from_auto = True  # noqa: SLF001 - internal: auto-load metadata stamping


def _try_load_program_class(
    repo_dir: Path,
    hub_path: str | None,
    rev: str,
) -> type[PrecompiledProgram]:
    """Load program class with legacy AutoAgent fallback.

    Returns:
        The resolved PrecompiledProgram subclass.
    """
    try:
        return load_auto_class(
            repo_dir,
            'AutoProgram',
            hub_path=hub_path,
            rev=rev,
        )
    except KeyError:
        return load_auto_class(
            repo_dir,
            'AutoAgent',
            hub_path=hub_path,
            rev=rev,
        )


class AutoConfig:
    """Config loader for precompiled programs and retrievers."""

    @classmethod
    def from_precompiled(
        cls,
        repo_path: str,
        rev: str = DEFAULT_REV_STR,
        **kwargs: object,
    ) -> PrecompiledConfig:
        """Load a config from a precompiled repo.

        Returns:
            The loaded PrecompiledConfig instance.
        """
        hub_path = None if is_local_path(repo_path) else repo_path
        repo_dir, _ = load_repo(
            repo_path,
            is_local=hub_path is None,
            rev=rev,
        )
        return cls._from_precompiled(
            repo_dir,
            hub_path=hub_path,
            **kwargs,
        )

    @classmethod
    def _from_precompiled(
        cls,
        repo_dir: Path,
        hub_path: str | None = None,
        rev: str = DEFAULT_REV_STR,
        **kwargs: object,
    ) -> PrecompiledConfig:
        """Load config from a local repo directory.

        Returns:
            The loaded PrecompiledConfig instance.

        Raises:
            FileNotFoundError: If config.json is not found in the repo.
        """
        cfg_path = repo_dir / 'config.json'
        if not cfg_path.exists():
            location = hub_path or str(repo_dir)
            msg = f'config.json not found in {location}'
            raise FileNotFoundError(
                msg,
            )
        cfg = json.loads(cfg_path.read_text(encoding='utf-8'))
        config_class = load_auto_class(
            repo_dir,
            'AutoConfig',
            hub_path=hub_path,
            rev=rev,
        )
        return config_class.from_dict(cfg, **kwargs)


class AutoProgram:
    """Dynamic loader for precompiled programs."""

    @classmethod
    def from_precompiled(
        cls,
        repo_path: str,
        *,
        access_token: str | None = None,
        config: dict | None = None,
        rev: str = DEFAULT_REV_STR,
        **kw: object,
    ) -> PrecompiledProgram:
        """Load a compiled program from the given identifier.

        Returns:
            The loaded PrecompiledProgram instance.
        """
        hub_path = None if is_local_path(repo_path) else repo_path
        repo_dir, source_commit = load_repo(
            repo_path,
            access_token=access_token,
            is_local=hub_path is None,
            rev=rev,
        )
        creds = LoadCredentials(
            api_key=kw.pop('api_key', None),
            hf_token=kw.pop('hf_token', None),
        )
        program = _try_load_program_class(
            repo_dir,
            hub_path,
            rev,
        ).from_precompiled(
            repo_dir,
            config=config,
            credentials=creds,
            **kw,
        )
        _set_auto_metadata(program, repo_dir, source_commit)
        return program


class AutoRetriever:
    """Dynamic loader for precompiled retrievers."""

    @classmethod
    def from_precompiled(
        cls,
        repo_path: str,
        *,
        config: dict | None = None,
        rev: str = DEFAULT_REV_STR,
        **kw: object,
    ) -> Retriever:
        """Load a compiled retriever from the given identifier.

        Returns:
            The loaded Retriever instance.
        """
        hub_path = None if is_local_path(repo_path) else repo_path
        repo_dir, source_commit = load_repo(
            repo_path,
            is_local=hub_path is None,
            rev=rev,
        )
        cfg = AutoConfig._from_precompiled(  # noqa: SLF001 - internal: calling private classmethod in same module
            repo_dir,
            hub_path=hub_path,
            rev=rev,
            **(config or {}),
        )
        retriever = load_auto_class(
            repo_dir,
            'AutoRetriever',
            hub_path=hub_path,
            rev=rev,
        )(config=cfg, **kw)
        _set_auto_metadata(retriever, repo_dir, source_commit)
        return retriever


class AutoAgent(AutoProgram):
    """Deprecated: Use AutoProgram instead."""

    @classmethod
    def from_precompiled(
        cls,
        repo_path: str,
        *,
        config: dict | None = None,
        **kw: object,
    ) -> PrecompiledProgram:
        """Load a program (deprecated, use AutoProgram).

        Returns:
            The loaded PrecompiledProgram instance.
        """
        warnings.warn(
            'AutoAgent is deprecated and will be removed'
            ' in a future version. Please use AutoProgram'
            ' instead for better parity with DSPy.',
            DeprecationWarning,
            stacklevel=2,
        )
        return AutoProgram.from_precompiled(
            repo_path,
            config=config,
            **kw,
        )

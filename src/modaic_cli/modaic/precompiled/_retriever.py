"""Retriever and Indexer base classes for precompiled retrievers."""

import abc
import inspect
from pathlib import Path
from typing import Any
from typing import Self

from modaic_cli.modaic import observability
from modaic_cli.modaic.hub._models import Commit
from modaic_cli.modaic.hub._models import PushConfig
from modaic_cli.modaic.hub._push import sync_and_push
from modaic_cli.modaic.hub._snapshot import load_repo
from modaic_cli.modaic.precompiled._config import PrecompiledConfig
from modaic_cli.modaic.precompiled._path_utils import is_local_path


def _resolve_retriever_config(
    cls: type,
    local_dir: Path,
    config: dict | None,
) -> PrecompiledConfig:
    """Load and resolve the config for a retriever class.

    Returns:
        The resolved PrecompiledConfig instance.
    """
    config_class = cls.__annotations__['config']
    overrides = config or {}
    return config_class.from_precompiled(local_dir, **overrides)


def _instantiate_retriever(
    cls: type,
    config: PrecompiledConfig,
    **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
) -> 'Retriever':
    """Create a retriever, passing config if the constructor accepts it.

    Returns:
        The instantiated Retriever.
    """
    sig = inspect.signature(cls.__init__)
    if 'config' in sig.parameters:
        return cls(config=config, **kwargs)
    return cls(**kwargs)


class Retriever(abc.ABC, observability.Trackable):
    """Abstract base class for precompiled retrievers.

    Attributes:
        config: The retriever configuration.
    """

    config: PrecompiledConfig
    _source: Path | None = None
    _source_commit: Commit | None = None
    _from_auto: bool = False

    def __init__(
        self,
        config: PrecompiledConfig | dict | None = None,
        **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> None:
        from modaic_cli.modaic.precompiled._config import (  # noqa: PLC0415 - lazy: startup perf
            ensure_config,
        )

        abc.ABC.__init__(self)
        observability.Trackable.__init__(self, **kwargs)
        self.config = ensure_config(self, config)

    @observability.track_modaic_obj
    @abc.abstractmethod
    def retrieve(self, query: str, **kwargs: Any) -> Any:  # noqa: ANN401 - generic: forwarded kwargs
        """Retrieve results for the given query."""
        ...

    @classmethod
    def from_precompiled(
        cls,
        path: str | Path,
        config: dict | None = None,
        access_token: str | None = None,
        rev: str = 'main',
        **kwargs: Any,  # noqa: ANN401 - generic: forwarded kwargs
    ) -> Self:
        """Load a retriever and config from a local path or hub repo.

        Returns:
            An instance of the retriever class.

        Raises:
            ValueError: If called directly on Retriever.
        """
        if cls is Retriever:
            msg = 'from_precompiled() can only be used on a subclass of Retriever.'
            raise ValueError(
                msg,
            )

        local = is_local_path(path)
        local_dir, source_commit = load_repo(
            path,
            access_token=access_token,
            is_local=local,
            rev=rev,
        )
        resolved = _resolve_retriever_config(cls, local_dir, config)
        retriever = _instantiate_retriever(cls, resolved, **kwargs)
        retriever._source = local_dir  # noqa: SLF001 - internal: setting auto-load metadata in classmethod
        retriever._source_commit = source_commit  # noqa: SLF001 - internal: setting auto-load metadata in classmethod
        return retriever

    def save_precompiled(
        self,
        path: str | Path,
        *,
        _with_auto_classes: bool = False,
    ) -> None:
        """Save retriever configuration to the given path.

        Args:
            path: The path to save configuration to.
            _with_auto_classes: Whether to save the
                auto classes mapping.
        """
        save_dir = Path(path)
        extra_auto_classes = None
        if _with_auto_classes:
            extra_auto_classes = {'AutoRetriever': self}
        self.config.save_precompiled(save_dir, extra_auto_classes)

    def push_to_hub(
        self,
        config: PushConfig,
        *,
        with_code: bool | None = None,
    ) -> Commit:
        """Push the retriever and config to Modaic Hub.

        Args:
            config: Hub push configuration.
            with_code: Whether to include source code.

        Returns:
            A Commit representing the pushed state.
        """
        if with_code is None:
            with_code = self._from_auto

        return sync_and_push(self, config, with_code=with_code)


class Indexer(Retriever):
    """Retriever that also supports indexing documents."""

    config: PrecompiledConfig

    @abc.abstractmethod
    def index(self, documents: Any, **kwargs: Any) -> Any:  # noqa: ANN401 - generic: forwarded kwargs
        """Index the given documents."""
        ...

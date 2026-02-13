import typing
import warnings

from modaic_cli.modaic.precompiled._config import PrecompiledConfig
from modaic_cli.modaic.precompiled._program import PrecompiledProgram
from modaic_cli.modaic.precompiled._retriever import Retriever


class _AutoRegistrar:
    """Class-based decorator that registers a class on call."""

    _registry: typing.ClassVar[dict[str, dict]] = {}

    def __init__(self, name: str, auto_type: str) -> None:
        self._name = name
        self._auto_type = auto_type

    def __call__(self, target: type) -> type:
        register(self._name, self._auto_type, target)
        return target


def register(
    name: str,
    auto_type: typing.Literal['AutoConfig', 'AutoProgram', 'AutoRetriever'],
    target: type[PrecompiledConfig | PrecompiledProgram | Retriever],
) -> None:
    """Register a class under a given auto type."""
    registry = _AutoRegistrar._registry  # noqa: SLF001 - internal: accessing same-module class registry
    entry = registry.get(name)
    if entry is None:
        registry[name] = {auto_type: target}
    else:
        entry[auto_type] = target


def builtin_program(name: str) -> _AutoRegistrar:
    """Create a registrar decorator for a builtin program.

    Returns:
        A registrar that registers the class as an AutoProgram.
    """
    return _AutoRegistrar(name, 'AutoProgram')


def builtin_agent(name: str) -> _AutoRegistrar:
    """Return a registrar for a builtin program (deprecated, use builtin_program).

    Returns:
        A registrar that registers the class as an AutoProgram.
    """
    warnings.warn(
        'builtin_agent is deprecated and will be removed'
        ' in a future version. Please use builtin_program'
        ' instead for better parity with DSPy.',
        DeprecationWarning,
        stacklevel=2,
    )
    return _AutoRegistrar(name, 'AutoProgram')


def builtin_indexer(name: str) -> _AutoRegistrar:
    """Create a registrar decorator for a builtin indexer.

    Returns:
        A registrar that registers the class as an AutoRetriever.
    """
    return _AutoRegistrar(name, 'AutoRetriever')


def builtin_config(name: str) -> _AutoRegistrar:
    """Create a registrar decorator for a builtin config.

    Returns:
        A registrar that registers the class as an AutoConfig.
    """
    return _AutoRegistrar(name, 'AutoConfig')

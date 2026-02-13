"""Registry for built-in programs, indexers, and configs."""

import functools
import warnings
from collections.abc import Callable
from importlib import import_module
from typing import NamedTuple


class Key(NamedTuple):
    """Registry key with name and type."""

    name: str
    type: str  # yes, attribute name 'type' is fine here


class Registry:
    """Class registry for built-in modules."""

    def __init__(self) -> None:
        """Initialize the registry."""
        self._paths: dict[Key, tuple[str, str]] = {}
        self._cache: dict[Key, type] = {}
        self._frozen: bool = False

    def register(self, key: Key, target_cls: type) -> None:
        """Register a class under the given key.

        Raises:
            RuntimeError: If the registry is frozen.
            KeyError: If the key is already registered.
            TypeError: If target_cls is not a class.
        """
        if self._frozen:
            msg = 'Registry is frozen; no further registrations allowed.'
            raise RuntimeError(msg)
        existing = self._paths.get(key)
        if existing is not None:
            registered_to = f'{existing[0]}:{existing[1]}'
            msg = f'Collision for {key}: already registered to {registered_to}'
            raise KeyError(
                msg,
            )
        if not isinstance(target_cls, type):
            msg = 'register() expects a class as the second argument.'
            raise TypeError(msg)

        self._paths[key] = (target_cls.__module__, target_cls.__qualname__)
        self._cache.pop(key, None)  # just in case

    def freeze(self) -> None:
        """Freeze the registry to prevent further registrations."""
        self._frozen = True

    def get(self, key: Key) -> type:
        """Retrieve a registered class by key.

        Returns:
            The registered class.

        Raises:
            KeyError: If the key is not registered.
        """
        cached = self._cache.get(key)
        if cached is not None:
            return cached

        path_entry = self._paths.get(key)
        if path_entry is None:
            msg = f'Unknown key {key}. Was it registered before freeze()?'
            raise KeyError(msg)

        resolved = self._resolve_class(path_entry)
        self._cache[key] = resolved
        return resolved

    def _resolve_class(self, path_entry: tuple[str, str]) -> type:  # noqa: PLR6301 - WPS602 forbids @staticmethod
        module_path, qualname = path_entry
        resolved = import_module(module_path)
        for part in qualname.split('.'):
            resolved = getattr(resolved, part)

        if not isinstance(resolved, type):
            msg = f'Resolved {module_path}:{qualname} is not a class.'
            raise TypeError(msg)

        return resolved

    def _apply_registration(self, key: Key, target_cls: type) -> type:
        self.register(key, target_cls)
        return target_cls


# Instantiate per "kind"
ProgramRegistry = Registry()


def builtin_program(name: str) -> Callable[[type], type]:
    """Create a decorator to register a builtin program.

    Returns:
        A partial that registers the class as a program.
    """
    return functools.partial(ProgramRegistry._apply_registration, Key(name, 'program'))  # noqa: SLF001 - internal: registry decorator factory


def builtin_agent(name: str) -> Callable[[type], type]:
    """Return a registrar for a builtin program (deprecated, use builtin_program).

    Returns:
        A partial that registers the class as a program.
    """
    warnings.warn(
        'builtin_agent is deprecated and will be removed in a future version. '
        'Please use builtin_program instead for better parity with DSPy.',
        DeprecationWarning,
        stacklevel=2,
    )
    return functools.partial(ProgramRegistry._apply_registration, Key(name, 'program'))  # noqa: SLF001 - internal: registry decorator factory


def builtin_indexer(name: str) -> Callable[[type], type]:
    """Create a decorator to register a builtin indexer.

    Returns:
        A partial that registers the class as an indexer.
    """
    return functools.partial(ProgramRegistry._apply_registration, Key(name, 'indexer'))  # noqa: SLF001 - internal: registry decorator factory


def builtin_config(name: str) -> Callable[[type], type]:
    """Create a decorator to register a builtin config.

    Returns:
        A partial that registers the class as a config.
    """
    return functools.partial(ProgramRegistry._apply_registration, Key(name, 'config'))  # noqa: SLF001 - internal: registry decorator factory

"""DSPy signature serialization and deserialization."""

import importlib
import sys
import warnings
from pathlib import Path
from typing import Any


_DSPY_SIGNATURE_PREFIX: str = '__dspy_signature__:'


class DspySignatureCodec:
    """Encodes and decodes DSPy Signature classes for JSON storage."""

    @classmethod
    def is_signature(cls, candidate: Any) -> bool:  # noqa: ANN401 - generic: recursive serializer
        """Check if an object is a DSPy Signature class (not instance).

        Returns:
            True if the candidate is a DSPy Signature subclass.
        """
        import dspy  # noqa: PLC0415 - lazy: heavy import

        try:
            return isinstance(candidate, type) and issubclass(
                candidate,
                dspy.Signature,
            )
        except (TypeError, AttributeError):
            return False

    @classmethod
    def get_module_path(cls, sig_class: type) -> str:
        """Get the fully-qualified module path for a DSPy signature class.

        Returns:
            The dotted module path string.
        """
        module_name = sig_class.__module__
        if module_name == '__main__':
            resolved = cls._resolve_main_path(sig_class)
            if resolved is not None:
                return resolved
        return f'{module_name}.{sig_class.__name__}'

    @classmethod
    def serialize(cls, payload: Any) -> Any:  # noqa: ANN401 - generic: recursive serializer
        """Recursively serialize DSPy Signature classes.

        Returns:
            The serialized payload.
        """
        if cls.is_signature(payload):
            path = cls.get_module_path(payload)
            return f'{_DSPY_SIGNATURE_PREFIX}{path}'
        return cls._serialize_collection(payload)

    @classmethod
    def deserialize(cls, payload: Any) -> Any:  # noqa: ANN401 - generic: recursive serializer
        """Recursively deserialize DSPy Signature classes.

        Returns:
            The deserialized payload.
        """
        if not isinstance(payload, str) or not payload.startswith(
            _DSPY_SIGNATURE_PREFIX,
        ):
            return cls._deserialize_collection(payload)
        module_path = payload[len(_DSPY_SIGNATURE_PREFIX) :]
        mod_name, _sep, class_name = module_path.rpartition('.')
        try:
            return getattr(importlib.import_module(mod_name), class_name)
        except (ImportError, AttributeError) as err:
            warnings.warn(
                'Failed to import DSPy signature '
                f"'{module_path}': {err}. "
                'Returning the serialized string instead.',
                stacklevel=2,
            )
            return payload

    @classmethod
    def _resolve_main_path(cls, sig_class: type) -> str | None:
        """Resolve the module path for a class defined in __main__.

        Returns:
            The resolved module path, or None if unresolvable.
        """
        from modaic_cli.modaic.module_utils._pyproject import (  # noqa: PLC0415 - lazy: startup perf
            resolve_project_root,
        )

        module = sys.modules['__main__']
        if not hasattr(module, '__file__') or not module.__file__:
            return None

        file_path = Path(module.__file__)
        try:
            project_root = resolve_project_root()
        except (ValueError, FileNotFoundError):
            return sig_class.__name__

        rel_path = file_path.relative_to(project_root).with_suffix('')
        mod_path = str(rel_path).replace('/', '.')
        return f'{mod_path}.{sig_class.__name__}'

    @classmethod
    def _serialize_collection(cls, payload: Any) -> Any:  # noqa: ANN401 - generic: recursive serializer
        """Serialize dict/list/tuple contents recursively.

        Returns:
            The serialized collection.
        """
        if isinstance(payload, dict):
            return {key: cls.serialize(entry) for key, entry in payload.items()}
        if isinstance(payload, (list, tuple)):
            return type(payload)(cls.serialize(el) for el in payload)
        return payload

    @classmethod
    def _deserialize_collection(cls, payload: Any) -> Any:  # noqa: ANN401 - generic: recursive serializer
        """Deserialize dict/list/tuple contents recursively.

        Returns:
            The deserialized collection.
        """
        if isinstance(payload, dict):
            return {key: cls.deserialize(entry) for key, entry in payload.items()}
        if isinstance(payload, (list, tuple)):
            return type(payload)(cls.deserialize(el) for el in payload)
        return payload

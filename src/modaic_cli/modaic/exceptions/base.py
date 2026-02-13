"""Base exception classes for Modaic."""


class ModaicError(Exception):
    """Base class for all Modaic errors."""


class ModaicHubError(ModaicError):
    """Base class for all hub-related errors."""


class SchemaError(ModaicError):
    """Raised when a schema is invalid."""


class BackendCompatibilityError(ModaicError):
    """Raised when a feature is not supported by a backend."""

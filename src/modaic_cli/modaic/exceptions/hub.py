"""Hub-related exception classes."""

from modaic_cli.modaic.exceptions.base import ModaicHubError


class RevisionNotFoundError(ModaicHubError):
    """Raised when revision is not found."""

    message: str
    rev: str

    def __init__(self, message: str, rev: str) -> None:
        """Initialize with message and revision.

        Args:
            message: The error message.
            rev: The revision that was not found.
        """
        self.message = message
        self.rev = rev
        super().__init__(message)


class RepositoryExistsError(ModaicHubError):
    """Raised when repository already exists."""


class AuthenticationError(ModaicHubError):
    """Raised when authentication fails."""


class RepositoryNotFoundError(ModaicHubError):
    """Raised when repository does not exist."""


class MissingSecretError(AuthenticationError):
    """Raised when a secret is missing."""

    def __init__(self, message: str, secret_name: str) -> None:
        """Initialize with message and secret name.

        Args:
            message: The error message.
            secret_name: The name of the missing secret.
        """
        self.message = message
        self.secret_name = secret_name
        super().__init__(message)

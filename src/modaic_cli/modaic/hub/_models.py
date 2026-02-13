"""Data models for hub operations."""

from dataclasses import dataclass
from typing import Literal


@dataclass
class Commit:
    """Represents a commit in a git repository.

    Args:
        repo: The path to the git repository.
        sha: The full commit SHA.
    """

    repo: str
    sha: str

    def __repr__(self) -> str:
        return f'{self.repo}@{self.sha}'

    def __str__(self) -> str:
        return f'{self.repo}@{self.sha}'


@dataclass
class Revision:
    """Represents a revision of a git repository.

    Args:
        type: The type of the revision.
        name: The name of the revision.
        sha: Full commit SHA of the revision.
    """

    type: Literal['branch', 'tag', 'commit']
    name: str
    sha: str


@dataclass(frozen=True, slots=True)
class PushConfig:
    """Configuration for pushing a module to Modaic Hub.

    Args:
        repo_path: Hub repo path (user/repo).
        access_token: Modaic access token.
        commit_message: Commit message for the push.
        private: Whether the repo is private.
        branch: Target branch.
        tag: Optional tag.
    """

    repo_path: str
    access_token: str | None = None
    commit_message: str = '(no commit message)'
    private: bool = False
    branch: str = 'main'
    tag: str | None = None

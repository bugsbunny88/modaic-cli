"""Low-level git operations for Modaic Hub."""

import git
from git.repo.fun import BadName

from modaic_cli.modaic.exceptions.base import ModaicError
from modaic_cli.modaic.hub import _constants as const
from modaic_cli.modaic.hub._api import get_user_info


def _has_ref(repo: git.Repo, ref: str) -> bool:
    """Check whether *repo* can resolve *ref*.

    Returns:
        True if the ref can be resolved.
    """
    try:
        repo.rev_parse(ref)
    except BadName:
        return False
    return True


def _attempt_push(
    repo: git.Repo,
    branch_name: str,
    tag_name: str | None = None,
) -> None:
    """Push branch (and optional tag) to origin.

    Raises:
        ModaicError: If the git push fails.
    """
    refs = [branch_name]
    if tag_name:
        _create_tag(repo, tag_name)
        refs.append(tag_name)

    try:
        repo.remotes.origin.push(refs)
    except git.exc.GitCommandError as push_err:
        msg = f'Git push failed: {push_err.stderr}'
        raise ModaicError(
            msg,
        ) from None


def _create_tag(repo: git.Repo, tag_name: str) -> None:
    """Create a lightweight git tag; raise on conflict.

    Raises:
        ModaicError: If the tag already exists.
    """
    try:
        repo.git.tag(tag_name)
    except git.exc.GitCommandError:
        msg = f'tag: {tag_name} already exists'
        raise ModaicError(
            msg,
        ) from None


def _smart_commit(
    repo: git.Repo,
    commit_message: str,
    access_token: str,
) -> None:
    """Commit staged changes with user identity."""
    user_info = get_user_info(access_token)
    repo.git.config(
        'user.email',
        user_info[const.KEY_EMAIL],
    )
    repo.git.config(
        'user.name',
        user_info[const.KEY_NAME],
    )
    try:
        repo.git.commit('-m', commit_message)
    except git.exc.GitCommandError as commit_err:
        _raise_commit_error(commit_err)


def _raise_commit_error(
    commit_err: git.exc.GitCommandError,
) -> None:
    """Convert a git commit error into a ModaicError.

    Raises:
        ModaicError: Always, with details about the failure.
    """
    if 'nothing to commit' in str(commit_err).lower():
        msg = 'Nothing to commit'
        raise ModaicError(msg) from None
    msg = f'Git commit failed: {commit_err.stderr}'
    raise ModaicError(
        msg,
    ) from commit_err


def _make_git_url(
    repo_path: str,
    access_token: str | None = None,
) -> str:
    """Build a remote URL with optional embedded auth.

    Returns:
        The constructed git remote URL string.
    """
    from modaic_cli.modaic import (  # noqa: PLC0415 - lazy: startup perf
        constants as app_const,
    )
    from modaic_cli.modaic.hub._api import (  # noqa: PLC0415 - lazy: startup perf
        _parse_api_url,
    )

    protocol, base = _parse_api_url(
        app_const.MODAIC_GIT_URL,
    )
    if access_token is None:
        return f'{protocol}{base}/{repo_path}.git'
    username = get_user_info(access_token)[const.KEY_LOGIN]
    return f'{protocol}{username}:{access_token}@{base}/{repo_path}.git'

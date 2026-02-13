"""Repository snapshot and loading for Modaic Hub."""

import shutil
from pathlib import Path

import git

from modaic_cli.modaic import constants as app_const
from modaic_cli.modaic.exceptions.base import ModaicError
from modaic_cli.modaic.exceptions.hub import RepositoryNotFoundError
from modaic_cli.modaic.hub import _constants as const
from modaic_cli.modaic.hub._git_ops import _make_git_url
from modaic_cli.modaic.hub._models import Commit
from modaic_cli.modaic.hub._resolve import resolve_revision
from modaic_cli.modaic.module_utils._staging import smart_link
from modaic_cli.modaic.runtime import aggressive_rmtree


def load_repo(
    repo_path: str,
    access_token: str | None = None,
    *,
    is_local: bool = False,
    rev: str = const.DEFAULT_BRANCH,
) -> tuple[Path, Commit | None]:
    """Load a repo from a local path or the hub.

    Returns:
        A tuple of (repo directory path, Commit or None).

    Raises:
        FileNotFoundError: If the local path does not exist.
    """
    if is_local:
        path = Path(repo_path)
        if not path.exists():
            msg = f'Local repo path {repo_path} not found'
            raise FileNotFoundError(msg)
        return path, None
    return git_snapshot(
        repo_path,
        access_token=access_token,
        rev=rev,
    )


def git_snapshot(
    repo_path: str,
    *,
    rev: str = const.DEFAULT_BRANCH,
    access_token: str | None = None,
) -> tuple[Path, Commit | None]:
    """Ensure a local cached checkout and return its path.

    Args:
      repo_path: Hub path ("user/repo").
      access_token: Optional access token for authentication.
      rev: Branch, tag, or full commit SHA.

    Returns:
      Tuple of (checkout path, Commit).
    """
    if access_token is None and app_const.MODAIC_TOKEN:
        access_token = app_const.MODAIC_TOKEN

    program_dir = Path(app_const.MODAIC_HUB_CACHE) / repo_path

    try:
        return _do_snapshot(
            repo_path,
            program_dir,
            rev,
            access_token,
        )
    except Exception as snap_err:
        _handle_snapshot_error(
            program_dir,
            snap_err,
            repo_path,
        )
        raise


def _do_snapshot(
    repo_path: str,
    program_dir: Path,
    rev: str,
    access_token: str | None,
) -> tuple[Path, Commit]:
    """Core snapshot logic: clone, fetch, checkout.

    Returns:
        A tuple of (revision directory, Commit).
    """
    main_dir = program_dir / const.DEFAULT_BRANCH
    main_dir.parent.mkdir(parents=True, exist_ok=True)

    remote_url = _make_git_url(repo_path, access_token)
    main_repo = _ensure_main_clone(main_dir, remote_url)
    _attach_origin(main_repo, remote_url)
    main_repo.remotes.origin.fetch()

    revision = resolve_revision(main_repo, rev)
    rev_dir = _checkout_revision(
        main_repo,
        program_dir,
        revision,
    )
    return rev_dir, Commit(repo_path, revision.sha)


def _ensure_main_clone(
    main_dir: Path,
    remote_url: str,
) -> git.Repo:
    """Clone the main branch if needed.

    Returns:
        The git.Repo object for the main directory.
    """
    if not (main_dir / '.git').exists():
        shutil.rmtree(main_dir, ignore_errors=True)
        git.Repo.clone_from(
            remote_url,
            main_dir,
            multi_options=[
                '--branch',
                const.DEFAULT_BRANCH,
            ],
        )
    return git.Repo(main_dir)


def _attach_origin(
    repo: git.Repo,
    remote_url: str,
) -> None:
    """Ensure origin remote exists with correct URL."""
    remote_names = [remote.name for remote in repo.remotes]
    if const.ORIGIN_REMOTE in remote_names:
        repo.remotes.origin.set_url(remote_url)
    else:
        repo.create_remote(const.ORIGIN_REMOTE, remote_url)


def _checkout_revision(
    main_repo: git.Repo,
    program_dir: Path,
    revision: object,
) -> Path:
    """Check out a revision as a worktree.

    Returns:
        The path to the checked-out revision directory.
    """
    if revision.type in {const.COMMIT_TYPE, const.TAG_TYPE}:
        rev_dir = program_dir / revision.sha

        if not rev_dir.exists():
            main_repo.git.worktree(
                'add',
                str(rev_dir.resolve()),
                revision.sha,
            )

        shortcut = program_dir / revision.name
        shortcut.unlink(missing_ok=True)
        smart_link(shortcut, rev_dir)
        return rev_dir

    rev_dir = program_dir / revision.name
    origin_ref = f'{const.ORIGIN_REMOTE}/{revision.name}'

    if rev_dir.exists():
        branch_repo = git.Repo(rev_dir)
        branch_repo.remotes.origin.pull(revision.name)
    else:
        main_repo.git.worktree(
            'add',
            str(rev_dir.resolve()),
            origin_ref,
        )
    return rev_dir


def _handle_snapshot_error(
    program_dir: Path,
    exc: Exception,
    repo_path: str,
) -> None:
    """Clean up and re-classify snapshot failures.

    Raises:
        ModaicError: If the cache directory is corrupt.
        RepositoryNotFoundError: If the remote repository is not found.
    """
    try:
        aggressive_rmtree(program_dir)
    except OSError:
        msg = f'{const.CACHE_CORRUPT_MSG} {app_const.MODAIC_CACHE}'
        raise ModaicError(
            msg,
        ) from exc

    is_git_err = isinstance(
        exc,
        git.exc.GitCommandError,
    )
    if is_git_err and 'remote: Not found.' in exc.stderr:
        msg = f"Repository '{repo_path}' does not exist"
        raise RepositoryNotFoundError(
            msg,
        ) from None

"""Git push workflow implementation for Modaic Hub."""

import contextlib
from pathlib import Path

import git

from modaic_cli.modaic import constants as app_const
from modaic_cli.modaic.exceptions.base import ModaicError
from modaic_cli.modaic.exceptions.hub import RepositoryNotFoundError
from modaic_cli.modaic.hub import _constants as const
from modaic_cli.modaic.hub import _git_ops
from modaic_cli.modaic.hub import _sync
from modaic_cli.modaic.hub._models import Commit
from modaic_cli.modaic.hub._models import PushConfig
from modaic_cli.modaic.runtime import aggressive_rmtree


class PushWorkflow:
    """Encapsulates the git push workflow state."""

    def __init__(
        self,
        sync_dir: Path,
        config: PushConfig,
        module: object,
        *,
        is_probe: bool,
    ) -> None:
        self._sync_dir = sync_dir
        self._repo_path = config.repo_path
        self._token = config.access_token
        self._message = config.commit_message
        self._branch = config.branch
        self._tag = config.tag
        self._module = module
        self._is_probe = is_probe
        self._repo_dir = app_const.STAGING_DIR / self._repo_path

    def run(self) -> Commit:
        """Execute the full push workflow.

        Returns:
            A Commit object representing the pushed commit.
        """
        self._repo_dir.mkdir(parents=True, exist_ok=True)
        self._repo = git.Repo.init(self._repo_dir)
        _attach_and_fetch(
            self._repo,
            self._repo_path,
            self._token,
        )
        mirror = not self._is_probe
        if self._branch == const.DEFAULT_BRANCH:
            return self._push_main(mirror=mirror)
        return self._push_branch(mirror=mirror)

    def _push_main(self, *, mirror: bool) -> Commit:
        """Push changes to the main branch.

        Returns:
            A Commit object with the pushed SHA.
        """
        origin_main = f'{const.ORIGIN_REMOTE}/{const.DEFAULT_BRANCH}'
        with contextlib.suppress(git.exc.GitCommandError):
            self._repo.git.switch(
                const.GIT_SWITCH_CREATE,
                const.DEFAULT_BRANCH,
                origin_main,
            )
        self._sync_commit(mirror=mirror)
        _git_ops._attempt_push(  # noqa: SLF001 - internal: calling package-private git helper
            self._repo,
            const.DEFAULT_BRANCH,
            self._tag,
        )
        return Commit(
            self._repo_path,
            self._repo.head.commit.hexsha,
        )

    def _push_branch(self, *, mirror: bool) -> Commit:
        """Push changes to a non-main branch.

        Returns:
            A Commit object with the pushed SHA.
        """
        self._ensure_main(mirror=mirror)
        self._switch_branch()
        self._sync_commit(mirror=mirror)
        _git_ops._attempt_push(  # noqa: SLF001 - internal: calling package-private git helper
            self._repo,
            self._branch,
            self._tag,
        )
        return Commit(
            self._repo_path,
            self._repo.head.commit.hexsha,
        )

    def _ensure_main(self, *, mirror: bool) -> None:
        """Make sure main branch exists on remote."""
        origin_main = f'{const.ORIGIN_REMOTE}/{const.DEFAULT_BRANCH}'
        try:
            self._repo.git.switch(
                const.GIT_SWITCH_CREATE,
                const.DEFAULT_BRANCH,
                origin_main,
            )
        except git.exc.GitCommandError:
            self._sync_commit(mirror=mirror)
            self._repo.remotes.origin.push(
                const.DEFAULT_BRANCH,
            )

    def _switch_branch(self) -> None:
        """Switch to the target branch, creating if needed."""
        origin_ref = f'{const.ORIGIN_REMOTE}/{self._branch}'
        try:
            self._repo.git.switch(
                const.GIT_SWITCH_CREATE,
                self._branch,
                origin_ref,
            )
        except git.exc.GitCommandError:
            source = self._module._source_commit  # noqa: SLF001 - internal: reading source commit for branch creation
            start_ref = self._branch
            if source and _git_ops._has_ref(  # noqa: SLF001 - internal: calling package-private git helper
                self._repo,
                source.sha,
            ):
                start_ref = source.sha
            self._repo.git.switch(
                const.GIT_SWITCH_CREATE,
                self._branch,
                start_ref,
            )

    def _sync_commit(self, *, mirror: bool) -> None:
        """Sync files, stage, and commit."""
        working = Path(self._repo.working_dir)
        _sync._sync_repo(self._sync_dir, working, mirror=mirror)  # noqa: SLF001 - internal: calling package-private sync helper
        self._repo.git.add('-A')
        _git_ops._smart_commit(  # noqa: SLF001 - internal: calling package-private git helper
            self._repo,
            self._message,
            self._token,
        )


def _attach_and_fetch(
    repo: git.Repo,
    repo_path: str,
    token: str,
) -> None:
    """Set origin remote and fetch."""
    url = _git_ops._make_git_url(repo_path, token)  # noqa: SLF001 - internal: calling package-private git helper
    remote_names = [remote.name for remote in repo.remotes]
    if const.ORIGIN_REMOTE in remote_names:
        repo.remotes.origin.set_url(url)
    else:
        repo.create_remote(const.ORIGIN_REMOTE, url)

    try:
        repo.remotes.origin.fetch()
    except git.exc.GitCommandError as fetch_err:
        _handle_fetch_error(fetch_err, repo_path)


def _handle_fetch_error(
    fetch_err: git.exc.GitCommandError,
    repo_path: str,
) -> None:
    """Raise clear errors for fetch failures.

    Raises:
        RepositoryNotFoundError: If the repository does not exist.
        ModaicError: For other fetch failures.
    """
    stderr_lower = fetch_err.stderr.lower()
    is_not_found = 'repository' in stderr_lower and 'not found' in stderr_lower
    if is_not_found:
        msg = f"Repository '{repo_path}' does not exist"
        raise RepositoryNotFoundError(
            msg,
        ) from None
    msg = f'Git fetch failed: {fetch_err.stderr}'
    raise ModaicError(
        msg,
    ) from None


def cleanup_push_failure(
    repo_dir: Path,
    original_err: Exception,
) -> None:
    """Remove staging dir on failure; re-raise.

    Raises:
        ModaicError: If the staging directory cannot be removed.
    """
    try:
        aggressive_rmtree(repo_dir)
    except OSError:
        msg = f'{const.CACHE_CORRUPT_MSG} {app_const.MODAIC_CACHE}'
        raise ModaicError(
            msg,
        ) from original_err

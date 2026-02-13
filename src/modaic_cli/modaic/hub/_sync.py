"""File synchronisation helpers for Modaic Hub."""

import subprocess  # noqa: S404 - internal process
import sys
from pathlib import Path

import git

from modaic_cli.modaic.hub import _constants as const


def _sync_repo(
    sync_dir: Path,
    repo_dir: Path,
    *,
    mirror: bool = True,
) -> None:
    """Sync a layout directory to a git repo directory.

    On Windows uses robocopy; on Unix uses rsync.
    """
    if sys.platform.startswith(const.WINDOWS_PREFIX):
        _robocopy_sync(sync_dir, repo_dir, mirror=mirror)
    else:
        _rsync_sync(sync_dir, repo_dir, mirror=mirror)


def _robocopy_sync(
    sync_dir: Path,
    repo_dir: Path,
    *,
    mirror: bool,
) -> None:
    cmd = [
        'robocopy',
        f'{sync_dir.resolve()}/',
        f'{repo_dir.resolve()}/',
    ]
    if mirror:
        cmd.append('/MIR')
    cmd.extend(['/XD', '.git'])
    subprocess.run(cmd, check=False)  # noqa: S603 - internal process


def _rsync_sync(
    sync_dir: Path,
    repo_dir: Path,
    *,
    mirror: bool,
) -> None:
    cmd = ['rsync', '-aL']
    if mirror:
        cmd.append('--delete')
    cmd.extend([
        '--ignore-times',
        f'{sync_dir.resolve()}/',
        f'{repo_dir.resolve()}/',
        '--exclude',
        '.git',
    ])
    subprocess.run(cmd, check=False)  # noqa: S603 - internal process


def _move_to_commit_sha_folder(
    repo: git.Repo,
) -> git.Repo:
    """Move a repo to a folder named by its HEAD SHA.

    Currently unused; kept for future use.

    Returns:
        A git.Repo for the new location.
    """
    commit = repo.head.commit
    repo_dir = Path(repo.working_dir)
    new_path = repo_dir / commit.hexsha
    repo_dir.rename(new_path)
    return git.Repo(new_path)

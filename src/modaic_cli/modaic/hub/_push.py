"""Push workflow for syncing modules to Modaic Hub."""

from typing import TYPE_CHECKING

from modaic_cli.modaic import constants as app_const
from modaic_cli.modaic.exceptions.base import ModaicError
from modaic_cli.modaic.exceptions.hub import AuthenticationError
from modaic_cli.modaic.hub import _api
from modaic_cli.modaic.hub._models import PushConfig
from modaic_cli.modaic.hub._push_workflow import PushWorkflow
from modaic_cli.modaic.module_utils._sync import create_sync_dir
from modaic_cli.modaic.module_utils._sync import sync_dir_from


if TYPE_CHECKING:
    from pathlib import Path

    from modaic_cli.modaic.hub._models import Commit
    from modaic_cli.modaic.precompiled._program import PrecompiledProgram
    from modaic_cli.modaic.precompiled._retriever import Retriever
    from modaic_cli.modaic.probe import ProbeModel


def sync_and_push(
    module: 'PrecompiledProgram | Retriever | ProbeModel',
    config: PushConfig,
    *,
    with_code: bool = False,
) -> 'Commit':
    """Sync a module to a git repo and push to the hub.

    Warning:
        No merging/rebasing is done. This simply pushes
        to make the remote mirror the local directory.

    Returns:
        A Commit object representing the pushed commit.
    """
    resolved_token = _resolve_token(config.access_token)
    _validate_push_args(config.branch, config.repo_path)
    sync_dir = _build_sync_dir(module, config.repo_path, with_code=with_code)
    _save_module(module, sync_dir, with_code=with_code)

    _api.create_remote_repo(
        config.repo_path,
        resolved_token,
        exist_ok=True,
        private=config.private,
    )

    resolved_config = PushConfig(
        repo_path=config.repo_path,
        access_token=resolved_token,
        commit_message=config.commit_message,
        private=config.private,
        branch=config.branch,
        tag=config.tag,
    )

    return PushWorkflow(
        sync_dir,
        resolved_config,
        module,
        is_probe=_is_probe(module),
    ).run()


def _build_sync_dir(
    module: object,
    repo_path: str,
    *,
    with_code: bool,
) -> 'Path':
    """Create the sync directory for the push.

    Returns:
        The path to the sync directory.
    """
    if module._from_auto:  # noqa: SLF001 - internal: reading auto-load metadata for push logic
        return sync_dir_from(module._source)  # noqa: SLF001 - internal: reading auto-load source path
    return create_sync_dir(
        repo_path,
        with_code=with_code,
    )


def _resolve_token(
    access_token: str | None,
) -> str:
    """Resolve access token from arg or environment.

    Returns:
        The resolved access token string.

    Raises:
        AuthenticationError: If no token is available.
    """
    if access_token:
        return access_token
    if app_const.MODAIC_TOKEN:
        return app_const.MODAIC_TOKEN
    msg = 'MODAIC_TOKEN is not set'
    raise AuthenticationError(
        msg,
    )


def _validate_push_args(
    branch: str,
    repo_path: str,
) -> None:
    """Validate branch and repo_path format.

    Raises:
        ModaicError: If the branch name contains a slash.
        NotImplementedError: If repo_path has no slash (fast paths).
        ValueError: If repo_path contains extra slashes.
    """
    if '/' in branch:
        msg = (
            f"Branch name '{branch}' is invalid."
            ' Must be a single branch name without'
            " any remote prefix (e.g., 'main',"
            " not 'origin/main')"
        )
        raise ModaicError(
            msg,
        )
    if '/' not in repo_path:
        msg = (
            'Modaic fast paths not yet implemented.'
            " Please use 'user/repo' or 'org/repo'"
        )
        raise NotImplementedError(
            msg,
        )
    if repo_path.count('/') > 1:
        msg = f"Extra '/' in repo_path: {repo_path}"
        raise ValueError(msg)


def _save_module(
    module: object,
    sync_dir: 'Path',
    *,
    with_code: bool,
) -> None:
    """Save module artifacts to the sync directory."""
    if _is_probe(module):
        module.save(sync_dir)
        return

    save_auto = with_code and not module._from_auto  # noqa: SLF001 - internal: checking auto-load flag for save logic
    module.save_precompiled(
        sync_dir,
        _with_auto_classes=save_auto,
    )


def _is_probe(module: object) -> bool:
    """Check if a module is a ProbeModel.

    Returns:
        True if the module has _is_probe set to True.
    """
    return hasattr(module, '_is_probe') and module._is_probe  # noqa: SLF001 - internal: checking probe marker attribute

from pathlib import Path

from modaic_cli.modaic.constants import SYNC_DIR
from modaic_cli.modaic.module_utils._pyproject import get_extra_paths
from modaic_cli.modaic.module_utils._pyproject import get_ignored_files
from modaic_cli.modaic.module_utils._pyproject import resolve_project_root
from modaic_cli.modaic.module_utils._pyproject_bundle import create_pyproject_toml
from modaic_cli.modaic.module_utils._staging import _link_common_files
from modaic_cli.modaic.module_utils._staging import _link_module_files
from modaic_cli.modaic.module_utils._staging import smart_link
from modaic_cli.modaic.runtime import smart_rmtree


def create_sync_dir(
    repo_path: str,
    *,
    with_code: bool = True,
) -> Path:
    """Create the sync directory for the given repository path.

    Contains a symlink directory layout of all files
    that will be pushed to modaic hub.

    Returns:
        The path to the sync directory.
    """
    sync_dir = SYNC_DIR / repo_path
    smart_rmtree(sync_dir, ignore_errors=True)
    sync_dir.mkdir(parents=True, exist_ok=False)
    project_root = resolve_project_root()
    ignored_paths = get_ignored_files()
    _link_common_files(sync_dir, project_root, ignored_paths)
    if not with_code:
        return sync_dir
    _link_module_files(sync_dir, project_root, ignored_paths)
    _link_extra_files(sync_dir, project_root)
    package_name = repo_path.rsplit('/', maxsplit=1)[-1]
    create_pyproject_toml(sync_dir, package_name)
    return sync_dir


def _link_extra_files(sync_dir: Path, project_root: Path) -> None:
    """Link extra include paths to the sync directory."""
    for extra_file in get_extra_paths():
        sync_path = sync_dir / extra_file.relative_to(project_root)
        smart_link(sync_path, extra_file)


def sync_dir_from(source_dir: Path) -> Path:
    """Mirror the source directory as symlinks to a new directory.

    Returns:
        The path to the new sync directory.
    """
    sync_dir = SYNC_DIR / source_dir.parent.parent.name / source_dir.parent.name
    smart_rmtree(sync_dir, ignore_errors=True)
    sync_dir.mkdir(parents=True, exist_ok=False)
    excluded_names = {'.git', 'program.json', 'config.json'}
    for src_path in source_dir.iterdir():
        if src_path.name not in excluded_names:
            sync_path = sync_dir / src_path.relative_to(source_dir)
            smart_link(sync_path, src_path)
    return sync_dir

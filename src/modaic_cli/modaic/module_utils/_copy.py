import shutil
import typing
import warnings
from pathlib import Path

from modaic_cli.modaic.module_utils._pyproject import get_extra_paths
from modaic_cli.modaic.module_utils._pyproject import get_ignored_files
from modaic_cli.modaic.module_utils._pyproject import is_path_ignored
from modaic_cli.modaic.module_utils._pyproject import resolve_project_root
from modaic_cli.modaic.module_utils._pyproject_bundle import create_pyproject_toml
from modaic_cli.modaic.module_utils._staging import _clear_git_repo
from modaic_cli.modaic.module_utils._staging import _resolve_py_source


INIT_FILENAME: typing.Final = '__init__.py'
README_FILE: typing.Final = 'README.md'


def copy_update_program_dir(
    target_dir: Path,
    repo_path: str,
    *,
    with_code: bool = True,
) -> None:
    """Copy files from workspace to the staging directory (Windows)."""
    _clear_git_repo(target_dir)
    project_root = resolve_project_root()
    ignored_paths = get_ignored_files()
    _copy_common_files(target_dir, project_root, ignored_paths)
    if not with_code:
        return
    _copy_module_files(target_dir, project_root, ignored_paths)
    _copy_extra_files(target_dir, project_root)
    package_name = repo_path.rsplit('/', maxsplit=1)[-1]
    create_pyproject_toml(target_dir, package_name)


def _copy_common_files(
    target_dir: Path,
    project_root: Path,
    ignored_paths: list[Path],
) -> None:
    """Copy common repository files to target dir."""
    common_files = (README_FILE, 'LICENSE', 'CONTRIBUTING.md')
    for file_name in common_files:
        file_src = project_root / file_name
        if file_src.exists() and not is_path_ignored(
            file_src,
            ignored_paths,
        ):
            shutil.copy2(file_src, target_dir / file_name)
        elif file_name == README_FILE:
            warnings.warn(
                f'{README_FILE} not found in current directory.'
                ' Please add one when pushing to the hub.',
                stacklevel=4,
            )


def _copy_module_files(
    target_dir: Path,
    project_root: Path,
    ignored_paths: list[Path],
) -> None:
    """Copy internal module files to target dir."""
    from modaic_cli.modaic.module_utils._introspection import (  # noqa: PLC0415 - lazy: startup perf
        get_internal_imports,
    )

    seen_files: set[Path] = set()
    for module in get_internal_imports().values():
        src_path = _resolve_py_source(
            module,
            ignored_paths,
            seen_files,
        )
        if src_path is None:
            continue
        rel_path = Path(
            getattr(module, '__file__', ''),
        ).relative_to(project_root)
        target_path = target_dir / rel_path
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, target_path)
        _copy_init_file(project_root, rel_path, target_path, seen_files)


def _copy_init_file(
    project_root: Path,
    rel_path: Path,
    target_path: Path,
    seen_files: set[Path],
) -> None:
    """Copy __init__.py if it exists at the parent level."""
    src_init = project_root / rel_path.parent / INIT_FILENAME
    target_init = target_path.parent / INIT_FILENAME
    if src_init.exists() and not target_init.exists():
        shutil.copy2(src_init, target_init)
        seen_files.add(src_init)


def _copy_extra_files(
    target_dir: Path,
    project_root: Path,
) -> None:
    """Copy extra include paths to target dir."""
    for extra_path in get_extra_paths():
        target_path = target_dir / extra_path.relative_to(project_root)
        if extra_path.is_dir():
            shutil.copytree(extra_path, target_path)
        else:
            shutil.copy2(extra_path, target_path)


def copy_update_from(target_dir: Path, source_dir: Path) -> None:
    """Update target dir by copying in files from source directory."""
    _clear_git_repo(target_dir)
    for src_path in source_dir.iterdir():
        if src_path.name == '.git':
            continue
        if src_path.is_dir():
            shutil.copytree(src_path, target_dir / src_path.name)
        else:
            shutil.copy2(src_path, target_dir / src_path.name)

import shutil
import sys
import typing
import warnings
from pathlib import Path

from modaic_cli.modaic.module_utils._pyproject import is_path_ignored


INIT_FILENAME: typing.Final = '__init__.py'
README_FILE: typing.Final = 'README.md'


def smart_link(link: Path, source: Path) -> None:
    """Symlink on mac/linux, hardlink on windows."""
    if sys.platform.startswith('win'):
        if source.is_dir():
            link.parent.mkdir(parents=True, exist_ok=True)
            recursive_hard_link(link, source)
        else:
            link.hardlink_to(source)
    else:
        link.symlink_to(
            source,
            target_is_directory=source.is_dir(),
        )


def recursive_hard_link(link: Path, source: Path) -> None:
    """Create a hard link to the source directory."""
    if source.is_dir():
        link.mkdir(parents=True, exist_ok=True)
        for src_path in source.iterdir():
            recursive_hard_link(link / src_path.name, src_path)
    else:
        link.hardlink_to(source)


def _clear_git_repo(repo_dir: Path) -> None:
    """Clear the git repository of all files except .git."""
    for path in repo_dir.iterdir():
        if path == repo_dir / '.git':
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()


def _link_common_files(
    sync_dir: Path,
    project_root: Path,
    ignored_paths: list[Path],
) -> None:
    """Link common repository files to sync dir."""
    common_files = (README_FILE, 'LICENSE', 'CONTRIBUTING.md')
    for file_name in common_files:
        file_src = project_root / file_name
        if file_src.exists() and not is_path_ignored(
            file_src,
            ignored_paths,
        ):
            smart_link(sync_dir / file_name, file_src)
        elif file_name == README_FILE:
            warnings.warn(
                f'{README_FILE} not found in current directory.'
                ' Please add one when pushing to the hub.',
                stacklevel=4,
            )


def _resolve_py_source(
    module: object,
    ignored_paths: list[Path],
    seen_files: set[Path],
) -> Path | None:
    """Resolve a module to its .py source path, or None.

    Returns:
        The resolved Path, or None if not applicable.
    """
    module_file = getattr(module, '__file__', None)
    try:
        src_path = Path(module_file).resolve() if module_file else None
    except OSError:
        src_path = None
    if src_path is None:
        return None
    if (
        src_path.suffix != '.py'
        or is_path_ignored(src_path, ignored_paths)
        or src_path in seen_files
    ):
        return None
    seen_files.add(src_path)
    return src_path


def _link_init_file(
    project_root: Path,
    rel_path: Path,
    sync_path: Path,
    seen_files: set[Path],
) -> None:
    """Link __init__.py if it exists at the parent level."""
    src_init = project_root / rel_path.parent / INIT_FILENAME
    sync_init = sync_path.parent / INIT_FILENAME
    if src_init.exists() and not sync_init.exists():
        smart_link(sync_init, src_init)
        seen_files.add(src_init)


def _link_module_files(
    sync_dir: Path,
    project_root: Path,
    ignored_paths: list[Path],
) -> None:
    """Link internal module files and their __init__.py ancestors."""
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
        sync_path = sync_dir / rel_path
        sync_path.parent.mkdir(parents=True, exist_ok=True)
        smart_link(sync_path, src_path)
        _link_init_file(
            project_root,
            rel_path,
            sync_path,
            seen_files,
        )

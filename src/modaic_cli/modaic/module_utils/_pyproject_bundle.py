import re
import typing
import warnings
from pathlib import Path

import tomlkit as tomlk


PYPROJECT_FILE: typing.Final = 'pyproject.toml'
TOOL_KEY: typing.Final = 'tool'
PROJECT_KEY: typing.Final = 'project'
DEPS_KEY: typing.Final = 'dependencies'
UV_KEY: typing.Final = 'uv'
SOURCES_KEY: typing.Final = 'sources'
UTF8: typing.Final = 'utf-8'


def warn_if_local(source_config: dict[str, dict]) -> None:
    """Warn if the program is bundled with a local package."""
    for source, cfg in source_config.items():
        if 'path' in cfg:
            warnings.warn(
                f'Bundling program with local package {source}'
                f' installed from {cfg.get("path")}.'
                ' This is not recommended.',
                stacklevel=5,
            )


def _copy_uv_sources(doc_old: dict, doc_new: dict) -> None:
    """Copy [tool.uv.sources] from old doc to new if present."""
    tool_section = doc_old.get(TOOL_KEY, {})
    uv_section = tool_section.get(UV_KEY, {})
    uv_sources = uv_section.get(SOURCES_KEY)
    if uv_sources is not None:
        doc_new[TOOL_KEY] = {UV_KEY: {SOURCES_KEY: uv_sources}}
        warn_if_local(uv_sources)


def create_pyproject_toml(
    repo_dir: Path,
    package_name: str,
) -> None:
    """Create a new pyproject.toml for the bundled program.

    Raises:
        KeyError: If the TOML has no [project] table.
    """
    old_text = Path(PYPROJECT_FILE).read_text(encoding=UTF8)
    doc_old = tomlk.parse(old_text)
    doc_new = tomlk.document()
    if PROJECT_KEY not in doc_old:
        msg = f'No [{PROJECT_KEY}] table in TOML'
        raise KeyError(msg)
    doc_new[PROJECT_KEY] = doc_old[PROJECT_KEY]
    doc_new[PROJECT_KEY][DEPS_KEY] = get_final_dependencies(
        doc_old[PROJECT_KEY][DEPS_KEY],
    )
    _copy_uv_sources(doc_old, doc_new)
    doc_new[PROJECT_KEY]['name'] = package_name
    new_path = repo_dir / PYPROJECT_FILE
    with Path(new_path).open('w', encoding=UTF8) as out_fp:
        tomlk.dump(doc_new, out_fp)


def get_final_dependencies(
    current_deps: list[str],
) -> list[str]:
    """Filter and extend dependencies per modaic config.

    Returns:
        The filtered and extended dependency list.
    """
    from modaic_cli.modaic.module_utils._pyproject import (  # noqa: PLC0415 - lazy: startup perf
        _read_modaic_config,
    )

    exclude_deps = _read_modaic_config('exclude', DEPS_KEY)
    include_deps = _read_modaic_config('include', DEPS_KEY)
    if not exclude_deps:
        return current_deps + include_deps
    escaped = '|'.join(re.escape(dep) for dep in exclude_deps)
    pattern = re.compile(rf'\b({escaped})\b')
    filtered = [pkg for pkg in current_deps if not pattern.search(pkg)]
    return filtered + include_deps

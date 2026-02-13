"""Path utilities for precompiled module resolution."""

from pathlib import Path


_HUB_ID_SEGMENT_COUNT = 2


def is_local_path(path_or_id: str | Path) -> bool:
    """Check whether a string refers to a local filesystem path.

    Args:
        path_or_id: A local path or a hub repo identifier.

    Returns:
        True if the path is a local filesystem path.

    Raises:
        ValueError: If the input is ambiguous (single segment).
    """
    if isinstance(path_or_id, Path):
        return True
    path_str = str(path_or_id)

    if Path(path_str).is_absolute() or path_str.startswith(('.', '/', '\\')):
        return True
    parts = path_str.split('/')
    # hub IDs use "user/repo" format
    if len(parts) == 1:
        msg = (
            f"Invalid repo: '{path_str}'. Please prefix local "
            "paths with './', '/', or '../' . And use "
            "'user/repo' format for hub paths."
        )
        raise ValueError(
            msg,
        )
    return not (len(parts) == _HUB_ID_SEGMENT_COUNT and all(parts))

"""Runtime utilities for caching, validation, and filesystem operations."""

from __future__ import annotations

import os
import re
import shutil
import subprocess  # noqa: S404 - internal process
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING
from typing import Self


if TYPE_CHECKING:
    from types import TracebackType

from dotenv import find_dotenv
from dotenv import load_dotenv
from platformdirs import user_cache_dir


env_file = find_dotenv(usecwd=True)
load_dotenv(env_file)


def compute_cache_dir() -> Path:
    """Return the cache directory used to stage internal modules."""
    cache_dir_env = os.getenv('MODAIC_CACHE')
    if sys.platform.startswith('win'):
        default_cache_dir = Path(user_cache_dir('modaic', appauthor=False))
    else:
        default_cache_dir = Path(Path('~').expanduser()) / '.cache' / 'modaic'
    cache_dir = (
        Path(cache_dir_env).expanduser().resolve()
        if cache_dir_env
        else default_cache_dir.resolve()
    )
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir


def validate_project_name(text: str) -> bool:
    """Letters, numbers, underscore, hyphen.

    Raises:
        ValueError: If the project name contains invalid characters.
    """
    if not re.match(r'^[a-zA-Z0-9_]+$', text):
        msg = (
            'Invalid project name. Must contain only letters, numbers, and underscore.'
        )
        raise ValueError(msg)


class Timer:
    """Context manager that measures and prints elapsed time."""

    def __init__(self, name: str) -> None:
        """Initialize the timer.

        Args:
            name: Label printed with the elapsed time.
        """
        self.start_time = time.time()
        self.name = name

    def __enter__(self) -> Self:
        """Enter the timer context.

        Returns:
            The Timer instance.
        """
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Exit the timer context and print elapsed time."""
        self.done()

    def done(self) -> None:
        """Print the elapsed time since initialization."""
        elapsed = time.time() - self.start_time
        sys.stdout.write(f'{self.name}: {elapsed}s\n')


def smart_rmtree(path: Path, *, ignore_errors: bool = False) -> None:
    """Remove a directory and all its contents.

    Use rmdir /s on Windows, shutil.rmtree elsewhere.
    """
    if sys.platform.startswith('win'):
        try:
            shutil.rmtree(path, ignore_errors=False)
        except PermissionError:
            subprocess.run(  # noqa: S603 - internal process
                ['cmd', '/c', 'rmdir', '/s', '/q', str(path)],  # noqa: S607 - internal process
                check=not ignore_errors,
            )
        except Exception:
            if not ignore_errors:
                raise
    else:
        shutil.rmtree(path, ignore_errors=ignore_errors)


def aggressive_rmtree(path: Path, *, missing_ok: bool = True) -> None:
    """Remove a directory tree aggressively, killing processes if needed.

    Raises:
        FileNotFoundError: If the path does not exist and missing_ok is False.
    """
    try:
        shutil.rmtree(path, ignore_errors=False)
    except FileNotFoundError:
        if not missing_ok:
            raise
    except Exception:
        if sys.platform.startswith('win'):
            subprocess.run(
                ['taskkill', '/F', '/IM', 'git.exe'],  # noqa: S607 - internal process
                capture_output=True,
                check=False,
            )
            time.sleep(0.5)
            subprocess.run(  # noqa: S603 - internal process
                ['cmd', '/c', 'rmdir', '/s', '/q', str(path)],  # noqa: S607 - internal process
                capture_output=True,
                check=True,
            )
        else:
            raise

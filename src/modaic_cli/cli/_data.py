"""Dataset loading utilities: JSONL, Parquet, HF datasets, and stdin."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def load_dataset(path: str) -> list[dict[str, Any]]:
    """Load a dataset from a file path, HF dataset name, or stdin.

    Supported formats:
        - JSONL / JSON files
        - Parquet files
        - Arrow files
        - HuggingFace dataset names
        - "-" for stdin (reads JSONL)

    Args:
        path: File path, HF dataset identifier, or "-" for stdin.

    Returns:
        List of example dicts.
    """
    if path == '-':
        return _load_stdin()
    suffix = Path(path).suffix
    ext_loaders = {
        '.jsonl': _load_jsonl,
        '.json': _load_jsonl,
        '.parquet': _load_parquet,
        '.arrow': _load_arrow,
    }
    loader = ext_loaders.get(suffix, _load_hf)
    return loader(path)


def _load_stdin() -> list[dict[str, Any]]:
    """Read JSONL from stdin.

    Returns:
        List of parsed JSON records.
    """
    return _parse_jsonl_lines(sys.stdin)


def _load_jsonl(path: str) -> list[dict[str, Any]]:
    """Load JSONL or JSON file.

    Args:
        path: Path to the file.

    Raises:
        FileNotFoundError: If the file does not exist.

    Returns:
        List of parsed JSON records.
    """
    source_file = Path(path)
    if not source_file.exists():
        msg = f'File not found: {path}'
        raise FileNotFoundError(msg)

    text = source_file.read_text(encoding='utf-8')

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = None

    if isinstance(parsed, list):
        return parsed
    return _parse_jsonl_lines(text.splitlines())


def _parse_jsonl_lines(lines: Iterable[str]) -> list[dict[str, Any]]:
    """Parse JSONL from an iterable of lines.

    Args:
        lines: Iterable of raw text lines.

    Returns:
        List of parsed JSON records.
    """
    records: list[dict[str, Any]] = []
    for raw_line in lines:
        stripped = raw_line.strip()
        if stripped:
            records.append(json.loads(stripped))
    return records


def _load_parquet(path: str) -> list[dict[str, Any]]:
    """Load Parquet file using datasets library.

    Args:
        path: Path to the Parquet file.

    Returns:
        List of records from the Parquet file.
    """
    from datasets import load_dataset as hf_load_dataset

    ds = hf_load_dataset('parquet', data_files=path, split='train')
    return ds.to_list()


def _load_arrow(path: str) -> list[dict[str, Any]]:
    """Load Arrow file using datasets library.

    Args:
        path: Path to the Arrow file.

    Returns:
        List of records from the Arrow file.
    """
    from datasets import load_dataset as hf_load_dataset

    ds = hf_load_dataset('arrow', data_files=path, split='train')
    return ds.to_list()


def _load_hf(name: str) -> list[dict[str, Any]]:
    """Load HuggingFace dataset.

    Args:
        name: HuggingFace dataset identifier.

    Returns:
        List of records from the dataset.
    """
    from datasets import load_dataset as hf_load_dataset

    ds = hf_load_dataset(name, split='train')
    return ds.to_list()

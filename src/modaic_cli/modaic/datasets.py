"""Dataset loading and conversion utilities."""

import pathlib

import dspy


class Dataset:
    """Wrapper for dataset records with conversion helpers."""

    def __init__(self, records: list) -> None:
        """Initialize with a list of records.

        Args:
            records: The dataset records.
        """
        self.records = records

    def to_dspy(self) -> list:
        """Convert records to a DSPy Dataset.

        Returns:
            A DSPy Dataset instance.
        """
        return dspy.Dataset(self.records)

    @classmethod
    def from_csv(cls, file_path: str) -> 'Dataset':
        """Load a dataset from a CSV file.

        Args:
            file_path: Path to the CSV file.

        Returns:
            A Dataset instance containing the CSV text.
        """
        csv_text = pathlib.Path(file_path).read_text(encoding='utf-8')
        return cls(csv_text)

    @classmethod
    def from_hub(cls, dataset_name: str) -> 'Dataset':
        """Load a dataset from HuggingFace Hub.

        Args:
            dataset_name: The HuggingFace dataset identifier.

        Returns:
            A Dataset instance containing the loaded data.
        """
        from datasets import load_dataset  # noqa: PLC0415 - lazy: heavy import

        loaded = load_dataset(dataset_name)
        return cls(loaded)

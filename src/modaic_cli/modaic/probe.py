"""Probe model for linear and nonlinear classification."""

from pathlib import Path
from typing import Final
from typing import Literal

from pydantic import BaseModel
from safetensors.torch import load_file
from safetensors.torch import save_file

from modaic_cli.modaic.exceptions.base import ModaicError
from modaic_cli.modaic.hub._models import Commit
from modaic_cli.modaic.hub._models import PushConfig
from modaic_cli.modaic.hub._push import sync_and_push
from modaic_cli.modaic.hub._snapshot import load_repo


try:
    import torch
except ImportError as exc:  # pragma: no cover - requires missing torch
    msg = 'torch must be installed to use ProbeModel'
    raise ImportError(msg) from exc

DEFAULT_DROPOUT: Final = 0


class ProbeConfig(BaseModel):
    """Configuration for a probe model."""

    probe_version: str = 'v1'
    embedding_dim: int = 768
    model_path: str = 'Qwen/Qwen3-VL-32B-Instruct'
    dropout: float = DEFAULT_DROPOUT
    layer_index: int = -1  # Which layer was used for training (-1 means middle layer)
    num_layers: int | None = (
        None  # Total number of layers in the source model (for reference)
    )
    probe_type: Literal['linear', 'nonlinear'] = (
        'linear'  # Type of probe: "linear" or "nonlinear"
    )


class ProbeModel(torch.nn.Module):
    """Neural network probe for embedding classification."""

    _source: Path | None = None
    _source_commit: Commit | None = None
    _is_probe: bool = True
    _from_auto: bool = False

    def __init__(self, config: ProbeConfig) -> None:
        """Initialize the probe model.

        Args:
            config: The probe configuration.
        """
        super().__init__()
        self.config = config
        has_dropout = config.dropout > 0
        self.dropout = torch.nn.Dropout(config.dropout) if has_dropout else None
        self.linear = torch.nn.Linear(config.embedding_dim, 1)

    def forward(
        self,
        embeddings: torch.Tensor,
        **_kwargs: object,
    ) -> torch.Tensor:
        """Run the forward pass through the probe.

        Args:
            embeddings: Input embedding tensor.
            **_kwargs: Additional keyword arguments (unused).

        Returns:
            Sigmoid-activated logits tensor.
        """
        if self.dropout is not None:
            embeddings = self.dropout(embeddings)
        logits = self.linear(embeddings)
        return torch.sigmoid(logits)

    @classmethod
    def load(cls, directory: Path | str) -> 'ProbeModel':
        """Load a probe model from a directory.

        Args:
            directory: Path to the directory containing probe files.

        Returns:
            The loaded ProbeModel instance.

        Raises:
            ModaicError: If probe files are not found in the directory.
        """
        directory = Path(directory)

        if (
            not (directory / 'probe.safetensors').exists()
            or not (directory / 'probe.json').exists()
        ):
            msg = f'No probe model found in {directory}'
            raise ModaicError(msg)

        json_text = Path(directory / 'probe.json').read_text(encoding='utf-8')
        config = ProbeConfig.model_validate_json(json_text)
        model = cls(config)
        state_dict = load_file(str(directory / 'probe.safetensors'))
        model.load_state_dict(state_dict)
        model._source = directory
        return model

    def save(self, directory: Path | str) -> None:
        """Save the probe model to a directory.

        Args:
            directory: Path to save probe files to.
        """
        directory = Path(directory)
        save_file(
            self.state_dict(),
            str(directory / 'probe.safetensors'),
        )
        Path(directory / 'probe.json').write_text(
            self.config.model_dump_json(),
            encoding='utf-8',
        )

    def push_to_hub(self, config: PushConfig) -> Commit:
        """Push the probe model to the given repo.

        Can be used on non-existing repos, existing repos
        with probes, or existing repos without probes.
        """
        sync_and_push(self, config, with_code=False)


def load_probe(
    repo: str,
    access_token: str | None = None,
    rev: str = 'main',
) -> ProbeModel:
    """Load a probe model from a hub repository.

    Args:
        repo: The repository identifier.
        access_token: Optional access token for authentication.
        rev: The revision to load.

    Returns:
        The loaded ProbeModel with source metadata.
    """
    local_dir, source_commit = load_repo(repo, access_token, rev=rev)

    model = ProbeModel.load(local_dir)
    model._source_commit = source_commit  # noqa: SLF001 - internal: setting source commit after hub load
    return model


if __name__ == '__main__':
    _TEST_EMBEDDING_DIM: Final = 777
    probe = ProbeModel(
        ProbeConfig(embedding_dim=_TEST_EMBEDDING_DIM, layer_index=1),
    )
    probe.push_to_hub(PushConfig(repo_path='tytodd/predict-test-repo', branch='main'))

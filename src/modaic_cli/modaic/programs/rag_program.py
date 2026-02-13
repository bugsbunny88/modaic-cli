"""Built-in RAG program and indexer."""

from typing import Any

from modaic_cli.modaic.precompiled._config import PrecompiledConfig
from modaic_cli.modaic.precompiled._program import PrecompiledProgram
from modaic_cli.modaic.precompiled._retriever import Indexer
from modaic_cli.modaic.programs.registry import builtin_config
from modaic_cli.modaic.programs.registry import builtin_indexer
from modaic_cli.modaic.programs.registry import builtin_program


program_name = 'basic-rag'


@builtin_config(program_name)
class RAGProgramConfig(PrecompiledConfig):
    """Configuration for the basic RAG program."""

    def __init__(self) -> None:
        """Initialize RAG program configuration."""

    def forward(  # noqa: PLR6301 - interface method
        self,
        _query: str,
    ) -> str:
        """Run forward pass (stub).

        Returns:
            A stub string response.
        """
        return 'hello'


@builtin_indexer(program_name)
class RAGIndexer(Indexer):
    """Indexer for the basic RAG program."""

    def index(self, documents: Any, **kwargs: Any) -> None:  # noqa: ANN401 - generic: indexer accepts varied doc types
        """Index documents for retrieval."""


@builtin_program(program_name)
class RAGProgram(PrecompiledProgram):
    """Basic RAG program with retrieval and generation."""

    def __init__(self, config: RAGProgramConfig, indexer: RAGIndexer) -> None:
        """Initialize with config and indexer.

        Args:
            config: The RAG program configuration.
            indexer: The RAG indexer.
        """
        super().__init__(config)
        self.indexer = indexer

    def forward(  # noqa: PLR6301 - interface method
        self,
        _query: str,
    ) -> str:
        """Run forward pass (stub).

        Returns:
            A stub string response.
        """
        return 'hello'

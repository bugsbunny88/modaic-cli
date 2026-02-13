# isort: skip_file
from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from typing import Any
from typing import Final

if TYPE_CHECKING:
    from collections.abc import Callable

    from rich.console import Group
    from rich.panel import Panel
    from rich.table import Table


logger = logging.getLogger(__name__)

SECONDS_PER_MINUTE: Final = 60
SECONDS_PER_HOUR: Final = 3600
TABLE_MIN_WIDTH: Final = 20

_STATUS_KEY: Final = 'status'
_TERMINAL_STATUSES = frozenset(('completed', 'failed', 'cancelled', 'expired'))


class BatchProgressDisplay:
    """Handles the rich-based progress display for batch jobs."""

    def __init__(
        self,
        num_requests: int,
        provider: str,
        status_callback: Callable | None = None,
    ) -> None:
        import time  # noqa: PLC0415 - lazy: startup perf

        self.num_requests = num_requests
        self.provider = provider
        self.user_callback = status_callback
        self.status: dict[str, Any] = {
            'id': None,
            _STATUS_KEY: 'submitting',
            'progress': 0,
            'metadata': {'num_requests': num_requests},
            'start_time': time.time(),
        }

    def update(
        self,
        batch_id: str,
        status: str,
        progress: int | None,
        metadata: dict,
    ) -> None:
        """Update internal status and call user callback if provided."""
        self.status['id'] = batch_id
        self.status[_STATUS_KEY] = status
        self.status['progress'] = progress
        self.status['metadata'] = metadata

        if self.user_callback:
            self.user_callback(batch_id, status, progress, metadata)

        logger.debug(
            'Batch progress update: batch_id=%s status=%s progress=%s',
            batch_id,
            status,
            progress,
        )

    def make_panel(self) -> Panel:
        """Create a rich Panel representing the current batch status.

        Returns:
            A rich Panel object showing batch progress.
        """
        table = self._build_status_table()
        panel_body = self._build_panel_body(table)
        from rich.panel import Panel  # noqa: PLC0415 - lazy: heavy import

        return Panel(
            panel_body,
            title='[bold blue]Batch Processing[/bold blue]',
            border_style='blue',
            padding=(1, 2),
        )

    def _build_status_table(self) -> Table:
        import time  # noqa: PLC0415 - lazy: startup perf

        from rich.table import Table  # noqa: PLC0415 - lazy: heavy import

        table = Table.grid(padding=(0, 4))
        table.add_column(style='cyan', justify='right')
        table.add_column(style='white', min_width=TABLE_MIN_WIDTH)

        table.add_row('Batch ID:', self.status['id'] or '[dim]submitting...[/dim]')
        table.add_row('Provider:', f'[magenta]{self.provider}[/magenta]')
        table.add_row()

        num = self.status['metadata'].get('num_requests') or self.num_requests
        table.add_row('Requests:', f'[bold]{num}[/bold]')

        table.add_row(
            'Status:',
            _style_status((self.status[_STATUS_KEY] or 'unknown').lower()),
        )

        progress_val = self.status['progress']
        table.add_row(
            'Progress:',
            '[dim]N/A[/dim]'
            if progress_val is None
            else f'[bold]{progress_val}%[/bold]',
        )

        elapsed = time.time() - self.status['start_time']
        table.add_row(
            'Elapsed:',
            f'[dim]{_format_elapsed(elapsed)}[/dim]',
        )
        return table

    def _build_panel_body(self, table: Table) -> Group:
        from rich.console import Group  # noqa: PLC0415 - lazy: heavy import
        from rich.spinner import Spinner  # noqa: PLC0415 - lazy: heavy import
        from rich.text import Text  # noqa: PLC0415 - lazy: heavy import

        raw_status = (self.status[_STATUS_KEY] or 'unknown').lower()
        show_spinner = raw_status not in _TERMINAL_STATUSES
        return Group(
            table,
            Text(''),
            Spinner('dots', text=' Processing...') if show_spinner else Text(''),
        )


def _style_status(status: str) -> str:
    if status == 'completed':
        return '[green]completed[/green]'
    if status in _TERMINAL_STATUSES:
        return f'[red]{status}[/red]'
    return f'[yellow]{status}[/yellow]'


def _format_elapsed(seconds: float) -> str:
    if seconds < SECONDS_PER_MINUTE:
        return f'{seconds:.0f}s'
    if seconds < SECONDS_PER_HOUR:
        mins, secs = divmod(int(seconds), SECONDS_PER_MINUTE)
        return f'{mins}m {secs}s'
    hours, remainder = divmod(int(seconds), SECONDS_PER_HOUR)
    mins, secs = divmod(remainder, SECONDS_PER_MINUTE)
    return f'{hours}h {mins}m {secs}s'

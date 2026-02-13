"""Shared constants for the batch clients package."""

from typing import Final


# Status strings
STATUS_COMPLETED: Final = 'completed'
STATUS_IN_PROGRESS: Final = 'in_progress'
STATUS_FAILED: Final = 'failed'
STATUS_CANCELLED: Final = 'cancelled'
STATUS_EXPIRED: Final = 'expired'

TERMINAL_STATUSES: Final = frozenset((
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_CANCELLED,
    STATUS_EXPIRED,
))

TERMINAL_FAILURE_STATUSES: Final = frozenset((
    STATUS_FAILED,
    STATUS_CANCELLED,
    STATUS_EXPIRED,
))

# Time conversion
SECONDS_PER_MINUTE: Final = 60
SECONDS_PER_HOUR: Final = 3600
DEFAULT_POLL_TIME: Final = '24h'

# Network / client
CLIENT_TIMEOUT: Final = 300.0
HTTPX_LONG_TIMEOUT: Final = 120.0
HTTPX_SHORT_TIMEOUT: Final = 30.0
DEFAULT_MAX_RETRIES: Final = 5
SUBMIT_MAX_RETRIES: Final = 7
PERCENT_FULL: Final = 100

# Retry backoff
BACKOFF_BASE: Final = 2
BACKOFF_JITTER_MAX: Final = 2

# Consecutive failure warning threshold
FAILURE_WARN_THRESHOLD: Final = 3

# API paths
CHAT_COMPLETIONS_PATH: Final = '/v1/chat/completions'
BATCH_PURPOSE: Final = 'batch'
COMPLETION_WINDOW: Final = '24h'
ENCODING_UTF8: Final = 'utf-8'

# Default max tokens for Anthropic requests
ANTHROPIC_DEFAULT_MAX_TOKENS: Final = 4096

# Error display limit in failure messages
ERROR_DISPLAY_LIMIT: Final = 5

# Cleanup temp files after upload
CLEANUP_TEMP_FILES: Final = True

# Dataset wait (Fireworks)
DATASET_READY_POLL_LIMIT: Final = 60

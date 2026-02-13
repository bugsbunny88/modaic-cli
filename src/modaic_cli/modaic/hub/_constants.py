"""Shared constants for the hub package."""

from typing import Final


# HTTP status codes
HTTP_UNAUTHORIZED: Final = 401
HTTP_FORBIDDEN: Final = 403
HTTP_CONFLICT_CODES: Final = frozenset((409, 422))

# Timeouts and limits
REQUEST_TIMEOUT: Final = 30
USER_INFO_CACHE_SIZE: Final = 32
MAX_REPO_NAME_LENGTH: Final = 100

# Git constants
DEFAULT_BRANCH: Final = 'main'
ORIGIN_REMOTE: Final = 'origin'
GIT_SWITCH_CREATE: Final = '-C'

# Protocol prefixes
HTTPS_PREFIX: Final = 'https://'
HTTP_PREFIX: Final = 'http://'

# Revision type literals
BRANCH_TYPE: Final = 'branch'
TAG_TYPE: Final = 'tag'
COMMIT_TYPE: Final = 'commit'

# Platform prefix
WINDOWS_PREFIX: Final = 'win'

# User info keys
KEY_LOGIN: Final = 'login'
KEY_EMAIL: Final = 'email'
KEY_AVATAR: Final = 'avatar_url'
KEY_NAME: Final = 'name'

# Cache cleanup error message
CACHE_CORRUPT_MSG: Final = (
    'Failed to cleanup MODAIC_CACHE after a'
    ' failed operation. We recommend manually'
    ' deleting your modaic cache as it may be'
    ' corrupted. Your cache is located at'
)

"""HTTP API helpers for Modaic Hub."""

import contextlib
from functools import lru_cache
from typing import Any

import requests

from modaic_cli.modaic.constants import MODAIC_API_URL
from modaic_cli.modaic.constants import MODAIC_GIT_URL
from modaic_cli.modaic.constants import USE_GITHUB
from modaic_cli.modaic.exceptions.base import ModaicError
from modaic_cli.modaic.exceptions.hub import AuthenticationError
from modaic_cli.modaic.exceptions.hub import RepositoryExistsError
from modaic_cli.modaic.hub import _constants as const


def get_headers(access_token: str) -> dict[str, str]:
    """Build HTTP headers for API requests.

    Returns:
        A dict of HTTP headers.
    """
    if USE_GITHUB:
        return {
            'Accept': 'application/vnd.github+json',
            'Authorization': f'Bearer {access_token}',
            'X-GitHub-Api-Version': '2022-11-28',
        }
    return {
        'Authorization': f'token {access_token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'User-Agent': 'ModaicClient/1.0',
    }


def get_repos_endpoint() -> str:
    """Return the API endpoint for repository creation."""
    if USE_GITHUB:
        return 'https://api.github.com/user/repos'
    return f'{MODAIC_API_URL}/api/v2/repos'


def get_repo_payload(
    repo_path: str,
    *,
    private: bool = False,
) -> dict[str, Any]:
    """Build the JSON payload for repo creation.

    Returns:
        A dict with the repository creation payload.

    Raises:
        ValueError: If the repository name exceeds 100 characters.
    """
    repo_user, repo_name = repo_path.strip().split('/')

    if len(repo_name) > const.MAX_REPO_NAME_LENGTH:
        msg = 'Repository name too long (max 100 chars)'
        raise ValueError(msg)

    payload: dict[str, Any] = {
        'username': repo_user,
        const.KEY_NAME: repo_name,
        'description': '',
        'private': private,
        'auto_init': True,
        'default_branch': const.DEFAULT_BRANCH,
    }
    if not USE_GITHUB:
        payload['trust_model'] = 'default'
    return payload


def _parse_api_url(git_url: str) -> tuple[str, str]:
    """Extract protocol and base from a git URL.

    Returns:
        A tuple of (protocol, base) strings.
    """
    if git_url.startswith(const.HTTPS_PREFIX):
        protocol = const.HTTPS_PREFIX
    else:
        protocol = const.HTTP_PREFIX
    base = git_url.replace(
        const.HTTPS_PREFIX,
        '',
    ).replace(const.HTTP_PREFIX, '')
    return protocol, base


@lru_cache(maxsize=const.USER_INFO_CACHE_SIZE)
def get_user_info(access_token: str) -> dict[str, Any]:
    """Return user info for the given access token.

    Caches the user info in-process by access_token.
    """
    if USE_GITHUB:
        url = 'https://api.github.com/user'
        name_key = const.KEY_NAME
    else:
        protocol, base = _parse_api_url(MODAIC_GIT_URL)
        url = f'{protocol}{base}/api/v1/user'
        name_key = 'full_name'

    response = requests.get(
        url,
        headers=get_headers(access_token),
        timeout=const.REQUEST_TIMEOUT,
    ).json()

    return {
        const.KEY_LOGIN: response[const.KEY_LOGIN],
        const.KEY_EMAIL: response[const.KEY_EMAIL],
        const.KEY_AVATAR: response[const.KEY_AVATAR],
        const.KEY_NAME: response[name_key],
    }


def _handle_create_error(
    response: requests.Response,
    repo_path: str,
    *,
    exist_ok: bool,
) -> bool:
    """Classify and raise errors from repo creation.

    Returns:
        False when the repo already exists and exist_ok is True.

    Raises:
        RepositoryExistsError: If the repo exists and exist_ok is False.
        AuthenticationError: If authentication fails.
        ModaicError: For other creation failures.
    """
    error_data: dict[str, Any] = {}
    with contextlib.suppress(Exception):
        error_data = response.json()

    msg = error_data.get(
        'message',
        f'HTTP {response.status_code}',
    )
    is_conflict = (
        response.status_code in const.HTTP_CONFLICT_CODES
        or 'already exists' in msg.lower()
    )

    if is_conflict and exist_ok:
        return False
    if is_conflict:
        msg = f"Repository '{repo_path}' already exists"
        raise RepositoryExistsError(
            msg,
        )
    if response.status_code in {
        const.HTTP_UNAUTHORIZED,
        const.HTTP_FORBIDDEN,
    }:
        msg = 'Authentication failed or access denied'
        raise AuthenticationError(
            msg,
        )
    msg = f'Failed to create repository: {msg}'
    raise ModaicError(
        msg,
    )


def create_remote_repo(
    repo_path: str,
    access_token: str,
    *,
    exist_ok: bool = False,
    private: bool = False,
) -> bool:
    """Create a remote repository on Modaic Hub.

    Returns:
        True if created, False if it already existed (when exist_ok=True).

    Raises:
        ValueError: If repo_path is empty.
        ModaicError: If the request fails.
    """
    if not repo_path or not repo_path.strip():
        msg = 'Repository ID cannot be empty'
        raise ValueError(msg)

    headers = get_headers(access_token)
    payload = get_repo_payload(repo_path, private=private)

    try:
        response = requests.post(
            get_repos_endpoint(),
            json=payload,
            headers=headers,
            timeout=const.REQUEST_TIMEOUT,
        )
    except requests.exceptions.RequestException as req_err:
        msg = f'Request failed: {req_err!s}'
        raise ModaicError(
            msg,
        ) from req_err

    if response.ok:
        return True
    return _handle_create_error(
        response,
        repo_path,
        exist_ok=exist_ok,
    )

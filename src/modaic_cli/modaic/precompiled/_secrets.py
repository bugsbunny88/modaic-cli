"""Secret masking and injection for program state files."""

import json
import warnings
from pathlib import Path

from modaic_cli.modaic.exceptions.hub import MissingSecretError
from modaic_cli.modaic.precompiled._constants import COMMON_SECRETS
from modaic_cli.modaic.precompiled._constants import SECRET_MASK


def _mask_predictor_secrets(
    predictor: dict,
    secret_keys: tuple[str, ...],
) -> None:
    """Replace secret values with the mask in a single predictor."""
    lm_config = predictor.get('lm')
    if lm_config is None:
        return
    for key_name in lm_config:
        if key_name in secret_keys:
            lm_config[key_name] = SECRET_MASK


def _clean_secrets(
    path: Path,
    extra_secrets: list[str] | None = None,
) -> None:
    """Remove all secret keys from lm dicts in a program.json file."""
    secret_keys = COMMON_SECRETS + tuple(extra_secrets or [])

    with Path(path).open(encoding='utf-8') as fh:
        state = json.load(fh)

    if all(isinstance(pred, dict) for pred in state.values()):
        for predictor in state.values():
            _mask_predictor_secrets(predictor, secret_keys)
    else:
        _mask_predictor_secrets(state, secret_keys)

    with Path(path).open('w', encoding='utf-8') as fh:
        json.dump(state, fh, indent=2)


def _resolve_secret(
    secrets: dict,
    predictor_name: str | None,
    secret_name: str,
) -> str | None:
    """Look up a secret value for a given predictor and secret name.

    Returns:
        The secret string value, or None if not found.
    """
    secret_val = secrets.get(secret_name)
    if isinstance(secret_val, str):
        return secret_val
    if isinstance(secret_val, dict):
        return secret_val.get(predictor_name)
    return None


def _warn_if_exposed(
    state_path: Path,
    key_name: str,
    key_val: str,
) -> None:
    """Emit a warning when a known secret key holds a non-masked value."""
    if key_name not in COMMON_SECRETS:
        return
    if key_val in {'', SECRET_MASK}:
        return
    warnings.warn(
        f'{state_path} exposes the secret key {key_name}. '
        'Please remove it or ensure this file is not made public.',
        stacklevel=4,
    )


def _validate_and_set(
    predictor_name: str | None,
    lm_config: dict,
    key_name: str,
    key_val: str,
    secret: str | None,
) -> None:
    """Validate a secret value and store it in the lm config.

    Raises:
        ValueError: If the secret key is already set to a non-mask value.
        MissingSecretError: If a required secret is not provided.
    """
    if secret is not None and key_val not in {'', SECRET_MASK}:
        msg = (
            'Failed to insert secret value '
            f"for {predictor_name}['lm']['{key_name}']. "
            f'It is already set to {key_val}'
        )
        raise ValueError(
            msg,
        )
    if secret is None and key_name in COMMON_SECRETS:
        msg = f'Please specify a value for {key_name} in the secrets dictionary'
        raise MissingSecretError(
            msg,
            key_name,
        )
    if secret is not None:
        lm_config[key_name] = secret


def _apply_secrets_to_predictor(
    state_path: Path,
    predictor_name: str | None,
    predictor: dict,
    secrets: dict,
) -> None:
    """Validate and fill secrets for a single predictor."""
    lm_config = predictor.get('lm') or {}
    for key_name, key_val in lm_config.items():
        _warn_if_exposed(state_path, key_name, key_val)
        secret = _resolve_secret(secrets, predictor_name, key_name)
        _validate_and_set(predictor_name, lm_config, key_name, key_val, secret)


def _get_state_with_secrets(
    path: Path,
    secrets: dict[str, str | dict[str, str] | None],
) -> dict:
    """Fill secret keys in lm dicts inside a program.json.

    Args:
        path: The path to the program.json file.
        secrets: A dictionary mapping secret names to values.

    Returns:
        The program state dict with secrets filled in.
    """
    with Path(path).open(encoding='utf-8') as fh:
        named_predictors = json.load(fh)

    if all(isinstance(pred, dict) for pred in named_predictors.values()):
        for pred_name, predictor in named_predictors.items():
            _apply_secrets_to_predictor(path, pred_name, predictor, secrets)
    else:
        _apply_secrets_to_predictor(path, None, named_predictors, secrets)
    return named_predictors

"""Observability and tracing integration via Opik."""

# isort: skip_file
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import wraps
from typing import Any, Concatenate, TypeVar, cast

import dspy
import opik
from opik.integrations.dspy.callback import OpikCallback
from typing_extensions import ParamSpec

from modaic_cli.modaic.runtime import validate_project_name


FnParams = ParamSpec('FnParams')
ReturnT = TypeVar('ReturnT')
TrackableT = TypeVar('TrackableT', bound='Trackable')

_PROJECT_KEY: str = 'project'
_TAGS_KEY: str = 'tags'


@dataclass
class ModaicSettings:
    """Global settings for Modaic observability."""

    tracing: bool = False
    project: str | None = None
    base_url: str = 'https://api.modaic.dev'
    modaic_token: str | None = None
    default_tags: dict[str, str] = field(default_factory=dict)
    log_inputs: bool = True
    log_outputs: bool = True

    def effective_settings(
        self,
        project: str | None = None,
        tags: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Get effective settings by merging global and local parameters.

        Returns:
            A dict with project and tags keys.
        """
        effective_project = project or self.project
        if effective_project:
            validate_project_name(effective_project)
        effective_tags = {**self.default_tags}
        if tags:
            effective_tags.update(tags)
        return {_PROJECT_KEY: effective_project, _TAGS_KEY: effective_tags}

    def resolve_capture(
        self,
        *,
        capture_input: bool | None,
        capture_output: bool | None,
    ) -> tuple[bool, bool]:
        """Resolve capture flags, defaulting to global settings.

        Returns:
            A tuple of (capture_input, capture_output) booleans.
        """
        log_in = self.log_inputs if capture_input is None else capture_input
        log_out = self.log_outputs if capture_output is None else capture_output
        return log_in, log_out


# global settings instance
_settings = ModaicSettings()


def configure(
    settings: ModaicSettings,
    **opik_kwargs: Any,  # noqa: ANN401 - generic: forwarded to opik
) -> None:
    """Configure Modaic observability settings globally.

    Args:
        settings: Complete observability configuration.
        **opik_kwargs: Additional arguments passed to opik.configure().
    """
    _settings.tracing = settings.tracing
    _settings.project = settings.project
    _settings.base_url = settings.base_url
    _settings.modaic_token = settings.modaic_token
    _settings.default_tags = dict(settings.default_tags)
    _settings.log_inputs = settings.log_inputs
    _settings.log_outputs = settings.log_outputs

    if settings.tracing:
        opik.configure(
            use_local=True,
            url=settings.base_url,
            force=True,
            automatic_approvals=True,
            **opik_kwargs,
        )
        opik_callback = OpikCallback(
            project_name=settings.project,
            log_graph=False,
        )
        dspy.configure(callbacks=[opik_callback])

    opik.config.update_session_config('track_disable', not settings.tracing)


def _build_opik_args(
    settings: dict[str, Any],
    capture_flags: tuple[bool, bool],
    metadata: dict[str, Any] | None,
    **opik_kwargs: Any,  # noqa: ANN401 - generic: forwarded to opik
) -> dict[str, Any]:
    """Build the keyword arguments dict for opik.track.

    Returns:
        A dict of keyword arguments for opik.track.
    """
    track_args: dict[str, Any] = {
        'type': settings['span_type'],
        'capture_input': capture_flags[0],
        'capture_output': capture_flags[1],
        **opik_kwargs,
    }
    if settings[_PROJECT_KEY]:
        track_args['project_name'] = settings[_PROJECT_KEY]
    span_name = settings.get('span_name')
    if span_name:
        track_args['name'] = span_name
    merged_meta = {**(metadata or {})}
    if settings[_TAGS_KEY]:
        merged_meta[_TAGS_KEY] = settings[_TAGS_KEY]
    if merged_meta:
        track_args['metadata'] = merged_meta
    return track_args


@dataclass
class TrackConfig:
    """Configuration for the track decorator."""

    name: str | None = None
    project: str | None = None
    tags: dict[str, str] | None = None
    span_type: str = 'general'
    capture_input: bool | None = None
    capture_output: bool | None = None
    metadata: dict[str, Any] | None = None


def track(
    cfg: TrackConfig | None = None,
    **opik_kwargs: Any,  # noqa: ANN401 - generic: forwarded to opik
) -> Callable[[Callable[FnParams, ReturnT]], Callable[FnParams, ReturnT]]:
    """Decorate a function to track calls with Opik.

    Args:
        cfg: Track configuration (uses defaults if None).
        **opik_kwargs: Additional arguments passed to opik.track.

    Returns:
        A decorator that wraps the function with Opik tracking.
    """
    resolved = cfg or TrackConfig()

    def decorator(func: Callable) -> Callable:
        if not _settings.tracing:
            return func

        merged = _settings.effective_settings(resolved.project, resolved.tags)
        merged['span_name'] = resolved.name
        merged['span_type'] = resolved.span_type
        capture_flags = _settings.resolve_capture(
            capture_input=resolved.capture_input,
            capture_output=resolved.capture_output,
        )
        track_args = _build_opik_args(
            merged,
            capture_flags,
            resolved.metadata,
            **opik_kwargs,
        )
        return cast(
            'Callable[FnParams, ReturnT]',
            opik.track(**track_args)(func),
        )

    return decorator


class Trackable:
    """Base class for objects that support automatic tracking.

    Manages the attributes project, and commit for classes that subclass it.
    All Modaic classes except PrecompiledProgram should inherit from this class.
    """

    def __init__(
        self,
        project: str | None = None,
        commit: str | None = None,
        *,
        trace: bool = False,
    ) -> None:
        """Initialize trackable with project, commit, and trace flag.

        Args:
            project: The project name for tracking.
            commit: The commit hash for tracking.
            trace: Whether tracing is enabled.
        """
        self.project = project
        self.commit = commit
        self.trace = trace

    def configure_tracking(
        self,
        project: str | None = None,
        *,
        trace: bool = True,
    ) -> None:
        """Update the project for this trackable object."""
        self.project = project
        self.trace = trace


MethodDecorator = Callable[
    [Callable[Concatenate[TrackableT, FnParams], ReturnT]],
    Callable[Concatenate[TrackableT, FnParams], ReturnT],
]


def track_modaic_obj(
    func: Callable[Concatenate[TrackableT, FnParams], ReturnT],
) -> Callable[Concatenate[TrackableT, FnParams], ReturnT]:
    """Wrap a Trackable method with automatic Opik tracking.

    Uses self.project to automatically set project
    for modaic.track, then wraps the function with modaic.track.

    Usage:
        class Retriever(Trackable):
            @track_modaic_obj
            def retrieve(self, query: str):
                ...

    Returns:
        The wrapped method with tracking applied.
    """

    @wraps(func)
    def wrapper(
        self: TrackableT,
        *args: FnParams.args,
        **kwargs: FnParams.kwargs,
    ) -> ReturnT:
        if not isinstance(self, Trackable):
            msg = (
                '@track_modaic_obj can only be used on methods of Trackable subclasses'
            )
            raise TypeError(
                msg,
            )

        project = getattr(self, _PROJECT_KEY, None)

        if not _settings.tracing or not self.trace:
            return cast(
                'Callable[FnParams, ReturnT]',
                func.__get__(self, type(self)),
            )(*args, **kwargs)

        span_name = f'{type(self).__name__}.{func.__name__}'
        cfg = TrackConfig(name=span_name, project=project, span_type='general')
        tracker = track(cfg)
        tracked = cast('MethodDecorator', tracker)(func)
        return cast(
            'Callable[FnParams, ReturnT]',
            tracked.__get__(self, type(self)),
        )(*args, **kwargs)

    return cast('Callable[Concatenate[TrackableT, FnParams], ReturnT]', wrapper)

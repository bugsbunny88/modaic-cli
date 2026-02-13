"""Revision resolution for Modaic Hub repositories."""

import contextlib
import re

import git
from git.repo.fun import BadName
from git.repo.fun import BadObject
from git.repo.fun import name_to_object

from modaic_cli.modaic.exceptions.hub import RevisionNotFoundError
from modaic_cli.modaic.hub import _constants as const
from modaic_cli.modaic.hub._models import Revision


_REF_RULES = (
    (
        re.compile(r'^refs/tags/(?P<tag>.+)$'),
        const.TAG_TYPE,
        'tag',
    ),
    (
        re.compile(r'^refs/heads/(?P<branch>.+)$'),
        const.BRANCH_TYPE,
        const.BRANCH_TYPE,
    ),
    (
        re.compile(
            r'^refs/remotes/(?P<remote>[^/]+)'
            r'/(?P<branch>.+)$',
        ),
        const.BRANCH_TYPE,
        const.BRANCH_TYPE,
    ),
    (
        re.compile(r'^(?P<remote>[^/]+)/(?P<branch>.+)$'),
        const.BRANCH_TYPE,
        const.BRANCH_TYPE,
    ),
)


def resolve_revision(
    repo: git.Repo,
    rev: str,
) -> Revision:
    """Resolve a revision string to a Revision object.

    Fetches from origin first, then determines whether
    *rev* is a branch, tag, or commit SHA.

    Returns:
        A Revision with type, name, and sha.
    """
    repo.remotes.origin.fetch()
    ref, rev = _parse_ref(repo, rev)

    if isinstance(ref, git.objects.Commit):
        return _commit_revision(ref)

    return _classify_named_ref(repo, ref, rev)


def _parse_ref(
    repo: git.Repo,
    rev: str,
) -> tuple[object, str]:
    """Parse rev into a git ref object.

    Falls back to origin/<rev> for remote-only branches.

    Returns:
        A tuple of (ref object, resolved rev string).

    Raises:
        RevisionNotFoundError: If the revision cannot be resolved.
    """
    with contextlib.suppress(BadName):
        return repo.rev_parse(rev), rev

    origin_rev = f'{const.ORIGIN_REMOTE}/{rev}'
    try:
        return repo.rev_parse(origin_rev), origin_rev
    except BadName:
        msg = f"Revision '{rev}' is not a valid branch, tag, or commit SHA"
        raise RevisionNotFoundError(
            msg,
            rev=rev,
        ) from None


def _commit_revision(ref: git.objects.Commit) -> Revision:
    """Build a Revision for a bare commit SHA.

    Returns:
        A Revision with commit type.
    """
    full_sha = ref.hexsha
    return Revision(
        type=const.COMMIT_TYPE,
        name=full_sha[:7],
        sha=full_sha,
    )


def _classify_named_ref(
    repo: git.Repo,
    ref: object,
    rev: str,
) -> Revision:
    """Classify a named ref as branch, tag, or commit.

    Returns:
        A Revision with the appropriate type.

    Raises:
        RevisionNotFoundError: If the ref cannot be classified.
    """
    if not isinstance(ref, git.objects.Commit):
        msg = f"Revision '{rev}' is not a valid branch, tag, or commit SHA"
        raise RevisionNotFoundError(
            msg,
            rev=rev,
        ) from None

    with contextlib.suppress(BadObject):
        ref = name_to_object(repo, rev, return_ref=True)

    if isinstance(ref, git.objects.Commit):
        return _commit_revision(ref)

    matched = _match_ref_patterns(ref)
    if matched is not None:
        return matched

    return _fallback_resolve(repo, ref, rev)


def _match_ref_patterns(ref: object) -> Revision | None:
    """Try standard ref patterns: tags, heads, remotes.

    Returns:
        A Revision if matched, or None.
    """
    for pattern, rev_type, group in _REF_RULES:
        found = pattern.match(ref.name)
        if found:
            return Revision(
                type=rev_type,
                name=found.group(group),
                sha=ref.commit.hexsha,
            )
    return None


def _fallback_resolve(
    repo: git.Repo,
    ref: object,
    rev: str,
) -> Revision:
    """Last-resort resolution via heads, tags, commit.

    Returns:
        A Revision for the resolved ref.

    Raises:
        RevisionNotFoundError: If no resolution succeeds.
    """
    with contextlib.suppress(BadName, BadObject, ValueError):
        head_ref = name_to_object(
            repo,
            f'refs/heads/{ref.name}',
            return_ref=True,
        )
        return Revision(
            type=const.BRANCH_TYPE,
            name=ref.name,
            sha=head_ref.commit.hexsha,
        )

    with contextlib.suppress(BadName, BadObject, ValueError):
        tag_ref = name_to_object(
            repo,
            f'refs/tags/{ref.name}',
            return_ref=True,
        )
        return Revision(
            type=const.TAG_TYPE,
            name=ref.name,
            sha=tag_ref.commit.hexsha,
        )

    with contextlib.suppress(BadName, BadObject, ValueError):
        commit_obj = repo.commit(ref.name)
        return Revision(
            type=const.COMMIT_TYPE,
            name=commit_obj.hexsha,
            sha=commit_obj.hexsha,
        )

    msg = f"Revision '{rev}' is not a valid branch, tag, or commit SHA"
    raise RevisionNotFoundError(
        msg,
        rev=rev,
    ) from None

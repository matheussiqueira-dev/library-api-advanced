"""Entity tags for conditional GET (RFC 9110, sections 8.8.3 and 13.1.2)."""

import hashlib


def compute_etag(body: bytes) -> str:
    """Return a strong, quoted entity tag derived from the representation bytes."""
    return f'"{hashlib.sha256(body).hexdigest()[:32]}"'


def if_none_match_matches(header: str | None, etag: str) -> bool:
    """Apply the weak comparison that If-None-Match requires.

    The header may be ``*`` or a comma-separated list of tags, each optionally
    prefixed with ``W/``.
    """
    if not header:
        return False
    target = etag.removeprefix("W/")
    for candidate in header.split(","):
        tag = candidate.strip()
        if tag == "*":
            return True
        if tag.removeprefix("W/") == target:
            return True
    return False

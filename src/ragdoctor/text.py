"""Text normalization and stable IDs shared by test sets, matching and fingerprints."""

from __future__ import annotations

import hashlib
import re
import unicodedata

_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """NFKC, casefold and collapse whitespace.

    Applied before every comparison so that Unicode variants, case and
    line wrapping never decide whether two texts match.
    """
    text = unicodedata.normalize("NFKC", text).casefold()
    return _WHITESPACE.sub(" ", text).strip()


def stable_id(text: str, prefix: str = "q_") -> str:
    """A short ID that stays the same as long as the normalized text does."""
    digest = hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()
    return f"{prefix}{digest[:12]}"

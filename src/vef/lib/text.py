"""Text handling shared by every labeller: normalisation, tokens and a stable feature hash."""
from __future__ import annotations

import re
import unicodedata
import zlib

_SPLIT = re.compile(r"[^\w']+", re.UNICODE)
STOP = frozenset(
    "the a an of to in on for and or is are we this that with it at by be i you my vs ft "
    "le la les un une des du de et en au aux pour sur avec ce cette on j'ai "
    "der die das ein eine und mit für im ich zu von den dem des".split()
)


def norm(s: str) -> str:
    """Case-folded, punctuation-free form used to match aliases: 'T. Rex' and 't-rex' both become 't rex'."""
    s = unicodedata.normalize("NFKC", s).casefold()
    return " ".join(t for t in _SPLIT.split(s) if t)


def raw_tokens(s: str) -> list[str]:
    """Tokens with their original casing (casing tells a title-case name from a common noun)."""
    return [t for t in _SPLIT.split(unicodedata.normalize("NFKC", s)) if t]


def words(s: str) -> list[str]:
    """Content words for features."""
    return [t for t in norm(s).split() if len(t) > 1 and t not in STOP and not t.isdigit()]


def fhash(feature: str, dim: int) -> int:
    return zlib.crc32(feature.encode()) % dim


def n_tokens(s: str) -> int:
    """Close to the ~4 characters per token most LLM providers bill by."""
    return max(1, len(s) // 4)

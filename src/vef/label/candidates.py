"""
Candidate generation: find spans of a video's text that match an alias in the knowledge graph.

Longest match wins. A match that sits inside a longer title-case name ("Doom" in "Doom Legends") is flagged, because
that is how a new entity that is not in the graph yet usually shows up.
"""
from __future__ import annotations

from dataclasses import dataclass

from vef.lib.text import norm, raw_tokens
from vef.world.kg import KnowledgeGraph

FIELDS = ("title", "description", "transcript")


@dataclass(frozen=True)
class Mention:
    surface: str          # normalised alias
    field: str
    position: int
    candidates: tuple[str, ...]
    in_longer_name: bool
    longer_name: str = ""  # the whole title-case name, when in_longer_name


def _known_words() -> frozenset[str]:
    from vef.world.vocab import FILLER, KIDS_CUES, MATURE_CUES, TITLES, TYPE_CUES
    ws = {w for d in (FILLER,) for v in d.values() for w in v}
    ws |= {w for d in (KIDS_CUES, MATURE_CUES) for v in d.values() for p in v for w in p.split()}
    ws |= {w for t in TYPE_CUES.values() for v in t.values() for p in v for w in p.split()}
    ws |= {w for v in TITLES.values() for t in v for w in t.replace("{m}", " ").split()}
    return frozenset(norm(w) for w in ws)


# German capitalises every noun, so "Jordan Karriere" is not a longer name: a capitalised dictionary word is not
# evidence of a new entity. (Found while debugging a false wave of "new names" in German uploads.)
KNOWN_WORDS = _known_words()


def _is_name(tok: str) -> bool:
    return tok[:1].isupper() and norm(tok) not in KNOWN_WORDS


def mentions(kg: KnowledgeGraph, title: str, description: str, transcript: str) -> list[Mention]:
    out: list[Mention] = []
    for field, text in zip(FIELDS, (title, description, transcript)):
        toks = raw_tokens(text)
        low = [norm(t) for t in toks]
        i = 0
        while i < len(toks):
            hit = None
            for n in range(min(kg.max_alias_len, len(toks) - i), 0, -1):
                key = " ".join(low[i:i + n])
                if key in kg.alias_index:
                    hit = (n, key)
                    break
            if not hit:
                i += 1
                continue
            n, key = hit
            longer = (field != "transcript" and _is_name(toks[i]) and i + n < len(toks) and _is_name(toks[i + n])
                      and " ".join(low[i:i + n + 1]) not in kg.alias_index)
            full = ""
            if longer:
                j = i + n
                while j < len(toks) and _is_name(toks[j]):
                    j += 1
                full = " ".join(toks[i:j])
            out.append(Mention(key, field, i, tuple(kg.candidates(key)), longer, full))
            i += n
    return out


def candidate_ids(ms: list[Mention]) -> set[str]:
    return {c for m in ms for c in m.candidates}

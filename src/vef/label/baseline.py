"""
Status quo: an alias dictionary over the title and description, the most popular entity for every match, and a
keyword list for audience. This is what many catalogues run before anyone adds a model.
"""
from __future__ import annotations

from vef.label.candidates import mentions
from vef.label.types import Label
from vef.lib.text import norm
from vef.world.kg import KnowledgeGraph
from vef.world.videos import Video
from vef.world.vocab import KIDS_CUES, MATURE_CUES

_MATURE = {norm(w) for ws in MATURE_CUES.values() for w in ws}
_KIDS = {norm(w) for ws in KIDS_CUES.values() for w in ws}


class StatusQuo:
    name = "status_quo"

    def __init__(self, kg: KnowledgeGraph):
        self.kg = kg

    def label(self, v: Video) -> Label:
        ms = mentions(self.kg, v.title, v.description, "")
        ents = sorted({max(m.candidates, key=lambda c: (self.kg.get(c).popularity, c)) for m in ms})
        text = norm(f"{v.title} {v.description}")
        if any(w in text for w in _MATURE) or any(self.kg.get(e).maturity == 2 for e in ents):
            suit = "mature"
        elif any(w in text for w in _KIDS):
            suit = "kids"
        else:
            suit = "general"
        return Label(v.id, ents, suit)

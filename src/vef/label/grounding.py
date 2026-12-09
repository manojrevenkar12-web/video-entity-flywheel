"""
Grounding: a label may only name an entity that exists in the knowledge graph and that a span of the video's own
text can refer to. Fabricated ids and topics the model brought in from outside are dropped and counted.
"""
from __future__ import annotations

from vef.label.candidates import Mention, candidate_ids
from vef.label.types import Label
from vef.world.kg import KnowledgeGraph


def ground(label: Label, kg: KnowledgeGraph, ms: list[Mention]) -> Label:
    allowed = candidate_ids(ms)
    kept, rejected = [], list(label.rejected)
    for e in label.entities:
        if e not in kg:
            rejected.append((e, "not_in_graph"))
        elif e not in allowed:
            rejected.append((e, "no_supporting_span"))
        else:
            kept.append(e)
    # one entity per span: if two kept ids compete for the same single-span mention, keep the one the model ranked first
    seen_spans: dict[tuple[str, ...], str] = {}
    final = []
    for e in kept:
        spans = [m.candidates for m in ms if e in m.candidates]
        only = spans and all(len(s) > 1 for s in spans) and len({s for s in spans}) == 1
        if only and spans[0] in seen_spans:
            rejected.append((e, "competes_for_span"))
            continue
        if only:
            seen_spans[spans[0]] = e
        final.append(e)
    return Label(label.video, sorted(final), label.suitability, label.tokens_in, label.tokens_out, label.used_teacher,
                 label.confidence, rejected, label.scores)

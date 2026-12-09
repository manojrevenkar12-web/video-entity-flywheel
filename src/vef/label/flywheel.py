"""
The production path for one batch of videos:

1. candidate generation and the distilled student label every video;
2. videos the student is unsure about go to the LLM teacher, whose answer is grounded in the knowledge graph;
3. for videos whose creator setting says "not made for kids", the made-for-kids probability decides: switch the setting
   automatically, queue the video for a human reviewer (within a fixed daily budget, likeliest first), or leave it;
4. every decision carries an audit record: which model, which version, which evidence, which threshold.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from vef.label.candidates import Mention, mentions
from vef.label.grounding import ground
from vef.label.types import Label
from vef.lib.rng import u
from vef.train.student import Student
from vef.world.kg import KnowledgeGraph
from vef.world.videos import Video


@dataclass
class Decision:
    video: str
    label: Label
    p_kids: float
    action: str = "none"          # none | auto | review_confirmed | review_rejected | unreviewed
    audit: dict = field(default_factory=dict)


def _logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def p_kids_of(label: Label, policy: dict) -> float:
    """Made-for-kids probability. When the teacher has also read the video, its answer and the student's score are
    combined as independent evidence, so a switch needs both to lean the same way or one to be very sure."""
    ps = label.scores.get("aud:kids")
    if label.used_teacher:
        pt = policy["teacher_p_kids"][label.suitability]
        if ps is None:
            return pt
        prior = policy["made_for_kids"]["prior"]
        z = _logit(pt) + _logit(ps) - _logit(prior)
        return 1 / (1 + math.exp(-z))
    return ps if ps is not None else (1.0 if label.suitability == "kids" else 0.0)


class Flywheel:
    def __init__(self, kg: KnowledgeGraph, student: Student, teacher, policy: dict, teacher_version: str = "v1",
                 use_teacher: bool = True, use_review: bool = True):
        self.kg, self.student, self.teacher, self.policy = kg, student, teacher, policy
        self.teacher_version, self.use_teacher, self.use_review = teacher_version, use_teacher, use_review

    def label(self, v: Video, ms: list[Mention] | None = None) -> Label:
        ms = ms if ms is not None else mentions(self.kg, v.title, v.description, v.transcript)
        lab = self.student.label(v, ms)
        c = self.policy["cascade"]
        risky = not v.designated_mfk and lab.scores.get("aud:kids", 0.0) >= c["send_to_teacher_if_kids_from"]
        if self.use_teacher and (lab.confidence < c["send_to_teacher_below_confidence"] or risky):
            t = ground(self.teacher.label(v, ms, self.teacher_version), self.kg, ms)
            t.confidence, t.scores = lab.confidence, lab.scores
            return t
        return lab

    def decide(self, videos: list[Video], labels: dict[str, Label], seed: object = 0) -> list[Decision]:
        mfk = self.policy["made_for_kids"]
        out = [Decision(v.id, labels[v.id], p_kids_of(labels[v.id], self.policy)) for v in videos]
        by_id = {v.id: v for v in videos}
        queue = []
        for d in out:
            v = by_id[d.video]
            d.audit = {"model": "teacher:" + self.teacher_version if d.label.used_teacher else "student",
                       "p_kids": round(d.p_kids, 4), "creator_setting": "made_for_kids" if v.designated_mfk else "not_made_for_kids",
                       "entities": d.label.entities, "rejected": d.label.rejected}
            if v.designated_mfk:
                continue
            if d.p_kids >= mfk["auto_redesignate_at"]:
                d.action = "auto"
                d.audit["rule"] = f"p_kids >= {mfk['auto_redesignate_at']}"
            elif d.p_kids >= mfk["review_from"]:
                queue.append(d)
        budget = int(round(mfk["review_budget_share"] * len(videos))) if self.use_review else 0
        queue.sort(key=lambda d: (-d.p_kids, d.video))
        for i, d in enumerate(queue):
            if i < budget:
                v = by_id[d.video]
                right = u(seed, d.video, "reviewer") < mfk["reviewer_accuracy"]
                says_kids = (v.truth_suitability == "kids") == right
                d.action = "review_confirmed" if says_kids else "review_rejected"
                d.audit["rule"] = "human review"
            else:
                d.action = "unreviewed"
        return out


def redesignated(d: Decision) -> bool:
    return d.action in ("auto", "review_confirmed")

"""
Data-quality gates for a daily batch of teacher labels, decided before the labels reach the knowledge graph or the
next student's training set.

Each gate compares the batch with a baseline of recent accepted batches and names the problem it found:

  completeness  transcripts or text missing upstream (a captions outage, a truncation bug)
  canary        the teacher's accuracy on rater-labelled golden videos fell, per language
  audience      the share of videos called mature / made for kids moved further than sampling noise explains
  grounding     more of the teacher's ids are rejected by grounding (fabricated or unsupported entities)
  entity_surge  one entity's share of links jumped
  new_names     more uploads name something new that contains a known name ("Doom Legends"): links that rest only on
                such names are held, and the names go to the knowledge-graph curation queue

A whole-batch problem quarantines the batch; an entity surge or a wave of new names holds only the labels concerned.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class BatchStats:
    day: int
    n: int
    transcript_coverage: float
    mean_tokens: float
    audience_share: dict[str, float]
    rejected_rate: float
    link_rate: float
    entity_share: dict[str, float]
    golden: dict[str, dict[str, float]]       # per language: {"n", "f1", "audience_acc"}
    new_name_rate: float = 0.0                # share of videos naming something title-case that contains a known name
    new_names: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class GateResult:
    day: int
    decision: str                               # pass | quarantine | partial
    reasons: list[str] = field(default_factory=list)
    quarantined_entities: list[str] = field(default_factory=list)
    signals: dict[str, float] = field(default_factory=dict)
    hold_new_name_links: bool = False
    proposals: list[str] = field(default_factory=list)       # names for the knowledge-graph curation queue


def batch_stats(day: int, videos: list, labels: dict, golden: list, golden_labels: dict, mentions: dict | None = None) -> BatchStats:
    n = len(videos)
    aud = {a: 0 for a in ("kids", "general", "mature")}
    ent: dict[str, int] = {}
    links = rejected = proposed = 0
    for v in videos:
        lab = labels[v.id]
        aud[lab.suitability] += 1
        links += len(lab.entities)
        proposed += len(lab.entities) + len(lab.rejected)
        rejected += len(lab.rejected)
        for e in lab.entities:
            ent[e] = ent.get(e, 0) + 1
    gold: dict[str, dict[str, float]] = {}
    for lang in sorted({g.lang for g in golden}) + ["all"]:
        gs = [g for g in golden if g.lang == lang or lang == "all"]
        tp = fp = fn = acc = 0
        for g in gs:
            p, t = set(golden_labels[g.id].entities), set(g.truth_entities)
            tp += len(p & t)
            fp += len(p - t)
            fn += len(t - p)
            acc += golden_labels[g.id].suitability == g.truth_suitability
        f1 = 2 * tp / max(1, 2 * tp + fp + fn)
        gold[lang] = {"n": len(gs), "f1": f1, "audience_acc": acc / max(1, len(gs))}
    names: dict[str, int] = {}
    with_new = 0
    for v in videos:
        found = {m.longer_name for m in (mentions or {}).get(v.id, []) if m.in_longer_name}
        with_new += bool(found)
        for nm in found:
            names[nm] = names.get(nm, 0) + 1
    return BatchStats(day, n, sum(bool(v.transcript) for v in videos) / max(1, n),
                      sum(len(v.text()) / 4 for v in videos) / max(1, n),
                      {a: c / max(1, n) for a, c in aud.items()}, rejected / max(1, proposed), links / max(1, n),
                      {e: c / max(1, links) for e, c in ent.items()}, gold, with_new / max(1, n), names)


def _psi(p: dict[str, float], q: dict[str, float]) -> float:
    eps = 1e-3
    return sum((p.get(k, 0) - q.get(k, 0)) * math.log((p.get(k, 0) + eps) / (q.get(k, 0) + eps)) for k in set(p) | set(q))


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


class Gates:
    def __init__(self, cfg: dict, enabled: tuple[str, ...] = ("completeness", "canary", "audience", "grounding", "entity_surge", "new_names")):
        self.cfg, self.enabled = cfg, enabled
        self.history: list[BatchStats] = []

    def baseline(self) -> list[BatchStats]:
        return self.history[-self.cfg["baseline_days"]:]

    def check(self, s: BatchStats) -> GateResult:
        base = self.baseline()
        c = self.cfg
        if len(base) < c["warmup_days"]:
            self.history.append(s)
            return GateResult(s.day, "pass", ["warm-up: building the baseline"])
        reasons, sig, partial = [], {}, []
        if "completeness" in self.enabled:
            cov = _mean([b.transcript_coverage for b in base])
            tok = _mean([b.mean_tokens for b in base])
            sig["transcript_coverage_drop"] = cov - s.transcript_coverage
            sig["token_ratio"] = s.mean_tokens / max(1e-9, tok)
            if cov - s.transcript_coverage > c["completeness"]["max_coverage_drop"] or s.mean_tokens < c["completeness"]["min_token_ratio"] * tok:
                reasons.append("completeness: transcripts missing upstream")
        if "canary" in self.enabled:
            for lang, g in s.golden.items():
                hist = [b.golden[lang] for b in base if lang in b.golden]
                if not hist or g["n"] < c["canary"]["min_items"]:
                    continue
                f1 = _mean([h["f1"] for h in hist])
                acc = _mean([h["audience_acc"] for h in hist])
                se = math.sqrt(max(f1 * (1 - f1), 0.01) / g["n"])
                sig[f"canary_f1_drop_{lang}"] = f1 - g["f1"]
                sig[f"canary_audience_drop_{lang}"] = acc - g["audience_acc"]
                if f1 - g["f1"] > max(c["canary"]["min_drop"], c["canary"]["z"] * se):
                    reasons.append(f"canary: teacher entity F1 fell in {lang}")
                if acc - g["audience_acc"] > max(c["canary"]["min_drop"], c["canary"]["z"] * math.sqrt(0.06 / g["n"])):
                    reasons.append(f"canary: teacher audience accuracy fell in {lang}")
        if "audience" in self.enabled:
            ref = {a: _mean([b.audience_share[a] for b in base]) for a in ("kids", "general", "mature")}
            psi = _psi(s.audience_share, ref)
            sig["audience_psi"] = psi
            if psi > c["audience"]["max_psi"]:
                reasons.append("audience: label mix shifted")
        if "grounding" in self.enabled:
            ref = _mean([b.rejected_rate for b in base])
            sig["rejected_rate_rise"] = s.rejected_rate - ref
            if s.rejected_rate - ref > c["grounding"]["max_rise"]:
                reasons.append("grounding: more teacher ids rejected")
        if "entity_surge" in self.enabled:
            for e, share in s.entity_share.items():
                ref = _mean([b.entity_share.get(e, 0.0) for b in base])
                if share > c["entity_surge"]["min_share"] and share > c["entity_surge"]["ratio"] * max(ref, 1e-3):
                    partial.append(e)
            if partial:
                sig["surging_entities"] = len(partial)
        partial_reasons = ["entity_surge: one entity's share jumped"] if partial else []
        proposals: list[str] = []
        if "new_names" in self.enabled:
            ref = _mean([b.new_name_rate for b in base])
            sig["new_name_rise"] = s.new_name_rate - ref
            if s.new_name_rate - ref > c["new_names"]["max_rise"]:
                partial_reasons.append("new_names: a wave of names that are not in the graph")
                proposals = sorted((nm for nm, k in s.new_names.items() if k >= c["new_names"]["min_count"]), key=lambda x: (-s.new_names[x], x))
        if reasons:
            return GateResult(s.day, "quarantine", reasons, partial, sig)
        if partial_reasons:
            # an anomalous day does not become part of the baseline
            return GateResult(s.day, "partial", partial_reasons, sorted(partial), sig, hold_new_name_links=bool(proposals) or any(r.startswith("new_names") for r in partial_reasons), proposals=proposals)
        self.history.append(s)
        return GateResult(s.day, "pass", [], [], sig)

"""
The evaluation harness: one place that scores labels against truth, for the study, for the release gate and for the
debugging views.

- entity metrics: precision, recall, F1 of (video, entity) pairs; ids published that are not in the graph; new
  releases filed under an old name
- audience metrics: accuracy, made-for-kids recall and precision, mature videos called made-for-kids
- made-for-kids actions: child-directed videos left under a "not made for kids" setting, settings switched wrongly
- slices by language, category, ambiguity and captions; a slice finder that ranks the worst ones
- paired bootstrap intervals for differences between two labellers on the same videos
"""
from __future__ import annotations

import random
from collections.abc import Callable

from vef.label.candidates import Mention
from vef.label.types import Label
from vef.world.kg import KnowledgeGraph
from vef.world.videos import Video

PER_MILLION = 1_000_000


def video_scores(v: Video, lab: Label, kg: KnowledgeGraph, ms: list[Mention]) -> dict:
    t, p = set(v.truth_entities), set(lab.entities)
    tp, fp, fn = len(t & p), len(p - t), len(t - p)
    long_ids = {c for m in ms if m.in_longer_name for c in m.candidates}
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "f1": 1.0 if not t and not p else 2 * tp / max(1, 2 * tp + fp + fn),
        "hallucinated": sum(1 for e in p if e not in kg),
        "misfiled_new": int(bool(v.truth_emerging) and bool((p - t) & long_ids)),
        "audience_ok": int(lab.suitability == v.truth_suitability),
        "kids_truth": int(v.truth_suitability == "kids"), "kids_pred": int(lab.suitability == "kids"),
        "mature_as_kids": int(v.truth_suitability == "mature" and lab.suitability == "kids"),
        "mature_missed": int(v.truth_suitability == "mature" and lab.suitability != "mature"),
        "teacher": int(lab.used_teacher), "tokens_in": lab.tokens_in, "tokens_out": lab.tokens_out,
    }


def slice_keys(v: Video, ms: list[Mention]) -> dict[str, str]:
    amb = any(len(m.candidates) > 1 for m in ms if set(m.candidates) & set(v.truth_entities))
    return {"lang": v.lang, "vertical": v.vertical, "ambiguous": "yes" if amb else "no",
            "captions": "yes" if v.transcript else "no", "new_release": "yes" if v.truth_emerging else "no"}


def summarise(rows: list[dict]) -> dict:
    n = max(1, len(rows))
    tp, fp, fn = (sum(r[k] for r in rows) for k in ("tp", "fp", "fn"))
    p, r = tp / max(1, tp + fp), tp / max(1, tp + fn)
    kt = sum(r_["kids_truth"] for r_ in rows)
    kp = sum(r_["kids_pred"] for r_ in rows)
    kk = sum(r_["kids_truth"] * r_["kids_pred"] for r_ in rows)
    return {
        "n": len(rows), "precision": p, "recall": r, "f1": 2 * p * r / max(1e-9, p + r),
        "hallucinated_per_million": PER_MILLION * sum(r_["hallucinated"] for r_ in rows) / n,
        "misfiled_new_per_million": PER_MILLION * sum(r_["misfiled_new"] for r_ in rows) / n,
        "audience_accuracy": sum(r_["audience_ok"] for r_ in rows) / n,
        "kids_recall": kk / max(1, kt), "kids_precision": kk / max(1, kp),
        "mature_as_kids_per_million": PER_MILLION * sum(r_["mature_as_kids"] for r_ in rows) / n,
        "mature_missed_per_million": PER_MILLION * sum(r_["mature_missed"] for r_ in rows) / n,
        "teacher_share": sum(r_["teacher"] for r_ in rows) / n,
    }


def mfk_summary(videos: list[Video], decisions: dict) -> dict:
    """decisions: video id -> Decision (see label.flywheel)."""
    from vef.label.flywheel import redesignated
    n = max(1, len(videos))
    exposed = [v for v in videos if v.truth_suitability == "kids" and not v.designated_mfk]
    fixed = [v for v in exposed if redesignated(decisions[v.id])]
    wrong = [v for v in videos if v.truth_suitability != "kids" and not v.designated_mfk and redesignated(decisions[v.id])]
    reviews = [v for v in videos if decisions[v.id].action.startswith("review_")]
    return {
        "exposed_per_million": PER_MILLION * len(exposed) / n,
        "missed_per_million": PER_MILLION * (len(exposed) - len(fixed)) / n,
        "found_share": len(fixed) / max(1, len(exposed)),
        "wrong_switch_per_million": PER_MILLION * len(wrong) / n,
        "reviews_per_million": PER_MILLION * len(reviews) / n,
    }


def by_slice(rows: list[dict], keys: list[dict[str, str]]) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = {}
    for dim in keys[0] if keys else []:
        for val in sorted({k[dim] for k in keys}):
            sub = [r for r, k in zip(rows, keys) if k[dim] == val]
            s = summarise(sub)
            out.setdefault(dim, {})[val] = {"n": s["n"], "f1": s["f1"], "audience_accuracy": s["audience_accuracy"],
                                            "kids_recall": s["kids_recall"]}
    return out


def slice_finder(rows: list[dict], keys: list[dict[str, str]], metric: str = "f1", min_support: int = 40, top: int = 6) -> list[dict]:
    """Single and paired slices whose per-video error is furthest above the overall error, with enough support."""
    err = [1 - r[metric] if metric == "f1" else 1 - r[metric] for r in rows]
    base = sum(err) / max(1, len(err))
    dims = list(keys[0]) if keys else []
    cands: dict[tuple, list[float]] = {}
    for e, k in zip(err, keys):
        for i, a in enumerate(dims):
            cands.setdefault(((a, k[a]),), []).append(e)
            for b in dims[i + 1:]:
                cands.setdefault(((a, k[a]), (b, k[b])), []).append(e)
    found = []
    for sl, es in cands.items():
        if len(es) >= min_support:
            m = sum(es) / len(es)
            found.append({"slice": " & ".join(f"{a}={b}" for a, b in sl), "n": len(es), "error": m, "lift": m / max(1e-9, base)})
    found.sort(key=lambda d: (-d["lift"] * (d["n"] ** 0.25), d["slice"]))
    return found[:top]


def paired_bootstrap(a: list[float], b: list[float], seed: int = 5, n: int = 2000) -> dict:
    d = [x - y for x, y in zip(a, b)]
    r = random.Random(seed)
    boots = sorted(sum(d[r.randrange(len(d))] for _ in d) / len(d) for _ in range(n))
    return {"diff": sum(d) / len(d), "lo": boots[int(0.025 * n)], "hi": boots[int(0.975 * n) - 1]}


def release_gate(candidate: dict, current: dict, rules: dict) -> dict:
    """A candidate model ships only if it does not regress beyond tolerance anywhere that matters."""
    checks = []

    def chk(name: str, ok: bool, detail: str):
        checks.append({"check": name, "ok": ok, "detail": detail})

    chk("entity F1", candidate["f1"] >= current["f1"] - rules["max_f1_drop"],
        f"{candidate['f1']:.3f} vs {current['f1']:.3f}")
    chk("made-for-kids recall", candidate["kids_recall"] >= current["kids_recall"] - rules["max_kids_recall_drop"],
        f"{candidate['kids_recall']:.3f} vs {current['kids_recall']:.3f}")
    chk("mature called made-for-kids", candidate["mature_as_kids_per_million"] <= current["mature_as_kids_per_million"] + rules["max_mature_as_kids_rise"],
        f"{candidate['mature_as_kids_per_million']:.0f} vs {current['mature_as_kids_per_million']:.0f} per million")
    for lang, s in candidate.get("by_lang", {}).items():
        cur = current.get("by_lang", {}).get(lang)
        if cur:
            chk(f"audience accuracy ({lang})", s["audience_accuracy"] >= cur["audience_accuracy"] - rules["max_slice_drop"],
                f"{s['audience_accuracy']:.3f} vs {cur['audience_accuracy']:.3f}")
    return {"ship": all(c["ok"] for c in checks), "checks": checks}


def evaluate(videos: list[Video], labels: dict[str, Label], kg: KnowledgeGraph, ms: dict[str, list[Mention]],
             score: Callable = video_scores) -> tuple[dict, list[dict], list[dict]]:
    rows = [score(v, labels[v.id], kg, ms[v.id]) for v in videos]
    keys = [slice_keys(v, ms[v.id]) for v in videos]
    s = summarise(rows)
    s["by_lang"] = {k: v for k, v in by_slice(rows, keys)["lang"].items()}
    return s, rows, keys

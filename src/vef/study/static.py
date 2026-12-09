"""
Every design labels the same evaluation videos once; each is scored against the truth.

  status_quo   alias dictionary, most popular entity, keyword audience rules
  teacher_raw  the LLM teacher on every video, its answer published as given
  teacher_all  the LLM teacher on every video, grounded in the knowledge graph (the most expensive option)
  student      the distilled student alone
  cascade      student, with uncertain videos sent to the teacher
  flywheel     cascade plus a human reviewer queue with a fixed budget for made-for-kids switches
"""
from __future__ import annotations

import time

from vef.evals.harness import evaluate, mfk_summary, paired_bootstrap, slice_finder
from vef.label.flywheel import Decision, Flywheel, p_kids_of
from vef.label.types import Label
from vef.study.common import Context
from vef.train.student import Student

DESIGNS = ("status_quo", "teacher_raw", "teacher_all", "student", "cascade", "flywheel")


def _decide_simple(videos, labels, threshold: float, policy: dict) -> dict[str, Decision]:
    out = {}
    for v in videos:
        lab = labels[v.id]
        p = p_kids_of(lab, policy) if lab.scores or lab.used_teacher else (1.0 if lab.suitability == "kids" else 0.0)
        d = Decision(v.id, lab, p)
        if not v.designated_mfk and p >= threshold:
            d.action = "auto"
        out[v.id] = d
    return out


def costs(ctx: Context, rows: list[dict], decisions: dict, ms_per_video: float, uses_student: bool) -> dict:
    p = ctx.cfg["teacher"]["price_eur_per_m"]
    c = ctx.cfg["policy"]["costs"]
    n = max(1, len(rows))
    teacher = sum(r["tokens_in"] * p["input"] + r["tokens_out"] * p["output"] for r in rows) / 1e6
    student = (ms_per_video / 1000 / 3600) * c["vcpu_hour_eur"] * n if uses_student else 0.0
    reviews = sum(1 for d in decisions.values() if d.action.startswith("review_")) * c["review_eur"]
    per_m = 1_000_000 / n
    return {"teacher_eur_per_million": teacher * per_m, "compute_eur_per_million": student * per_m,
            "review_eur_per_million": reviews * per_m, "total_eur_per_million": (teacher + student + reviews) * per_m}


def run_static(ctx: Context, videos: list, student: Student, ms: dict, ms_per_video: float, seed: object) -> dict:
    policy = ctx.cfg["policy"]
    auto = policy["made_for_kids"]["auto_redesignate_at"]
    labels: dict[str, dict[str, Label]] = {}
    labels["status_quo"] = {v.id: ctx.status_quo.label(v) for v in videos}
    labels["teacher_raw"] = {v.id: ctx.teacher.label(v, ms[v.id]) for v in videos}
    labels["teacher_all"] = {v.id: ctx.teacher_label(v, ms[v.id]) for v in videos}
    labels["student"] = {v.id: student.label(v, ms[v.id]) for v in videos}
    cas = Flywheel(ctx.kg, student, ctx.teacher, policy, use_review=False)
    labels["cascade"] = {v.id: cas.label(v, ms[v.id]) for v in videos}
    labels["flywheel"] = labels["cascade"]
    decisions = {
        "status_quo": _decide_simple(videos, labels["status_quo"], 0.5, policy),
        "teacher_raw": _decide_simple(videos, labels["teacher_raw"], auto, policy),
        "teacher_all": _decide_simple(videos, labels["teacher_all"], auto, policy),
        "student": _decide_simple(videos, labels["student"], auto, policy),
        "cascade": {d.video: d for d in cas.decide(videos, labels["cascade"], seed)},
        "flywheel": {d.video: d for d in Flywheel(ctx.kg, student, ctx.teacher, policy).decide(videos, labels["flywheel"], seed)},
    }
    out, rows_by = {}, {}
    for name in DESIGNS:
        s, rows, keys = evaluate(videos, labels[name], ctx.kg, ms)
        rows_by[name] = rows
        s.update(mfk_summary(videos, decisions[name]))
        s.update(costs(ctx, rows, decisions[name], ms_per_video, name in ("student", "cascade", "flywheel")))
        out[name] = s
    keys = [k for k in evaluate(videos, labels["flywheel"], ctx.kg, ms)[2]]
    exposed = [i for i, v in enumerate(videos) if v.truth_suitability == "kids" and not v.designated_mfk]
    from vef.label.flywheel import redesignated

    def found(name):
        return [int(redesignated(decisions[name][videos[i].id])) for i in exposed]

    diffs = {
        "flywheel_vs_status_quo_f1": paired_bootstrap([r["f1"] for r in rows_by["flywheel"]], [r["f1"] for r in rows_by["status_quo"]]),
        "student_vs_teacher_f1": paired_bootstrap([r["f1"] for r in rows_by["student"]], [r["f1"] for r in rows_by["teacher_all"]]),
        "flywheel_vs_status_quo_found": paired_bootstrap(found("flywheel"), found("status_quo")),
        "flywheel_vs_student_found": paired_bootstrap(found("flywheel"), found("student")),
    }
    slices = slice_finder(rows_by["flywheel"], keys, "f1", top=10)
    examples = pick_examples(ctx, videos, labels, decisions, ms)
    return {"designs": out, "diff": diffs, "worst_slices": slices, "examples": examples, "n": len(videos)}


def pick_examples(ctx, videos, labels, decisions, ms) -> list[dict]:
    """A few videos for the debugger view: ambiguous names, a new release, a made-for-kids switch."""
    want = []
    for v in videos:
        amb = any(len(m.candidates) > 1 for m in ms[v.id])
        tags = ([("ambiguous name", amb)] + [("new release", bool(v.truth_emerging))] +
                [("made for kids, not marked", v.truth_suitability == "kids" and not v.designated_mfk)])
        for tag, ok in tags:
            if ok and sum(1 for w in want if w["tag"] == tag) < 2:
                want.append({"tag": tag, "video": v})
                break
        if len(want) >= 6:
            break
    out = []
    for w in want:
        v = w["video"]
        out.append({
            "tag": w["tag"], "id": v.id, "lang": v.lang, "vertical": v.vertical, "title": v.title,
            "description": v.description[:240], "transcript": v.transcript[:240],
            "truth": {"entities": [ctx.kg.get(e).name for e in v.truth_entities], "new": v.truth_emerging,
                      "audience": v.truth_suitability, "creator_setting": "made_for_kids" if v.designated_mfk else "not_made_for_kids"},
            "mentions": [{"surface": m.surface, "field": m.field, "in_longer_name": m.in_longer_name,
                          "candidates": [{"id": c, "name": ctx.kg.get(c).name, "type": ctx.kg.get(c).type,
                                          "student_p": labels["student"][v.id].scores.get(f"link:{c}")} for c in m.candidates]}
                         for m in ms[v.id]][:6],
            "designs": {name: {"entities": [ctx.kg.get(e).name if e in ctx.kg else e + " (not in graph)" for e in labels[name][v.id].entities],
                               "audience": labels[name][v.id].suitability, "teacher": labels[name][v.id].used_teacher,
                               "rejected": labels[name][v.id].rejected, "action": decisions[name][v.id].action,
                               "p_kids": round(decisions[name][v.id].p_kids, 3)} for name in DESIGNS},
            "audit": decisions["flywheel"][v.id].audit,
        })
    return out


def time_student(student: Student, videos: list, n: int = 600) -> float:
    from vef.infra.optimize import profile
    t = time.perf_counter()
    prof = profile(student, videos[:n])
    _ = t
    return prof["total"]

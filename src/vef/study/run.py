"""The whole study for one split: static comparison of designs, serving optimisation, the Beam check and the stream."""
from __future__ import annotations

import time

from vef.evals.harness import evaluate
from vef.infra.optimize import profile, prune, quantize_int8, stored_bytes
from vef.label.flywheel import Flywheel
from vef.pipeline import beam_jobs
from vef.study.common import Context, split, train_v1
from vef.study.static import run_static
from vef.study.stream import run_stream
from vef.train.student import Student


def optimisation(ctx: Context, st: Student, videos: list, ms: dict) -> dict:
    variants = {"float32": st, "int8": quantize_int8(st), "pruned_10pct_int8": quantize_int8(prune(st, 0.10)),
                "pruned_3pct": prune(st, 0.03)}
    out = {}
    sample = videos[:800]
    for name, m in variants.items():
        labels = {v.id: m.label(v, ms[v.id]) for v in videos}
        s, _, _ = evaluate(videos, labels, ctx.kg, ms)
        prof = profile(m, sample)
        out[name] = {"f1": s["f1"], "audience_accuracy": s["audience_accuracy"], "kids_recall": s["kids_recall"],
                     "bytes": stored_bytes(m), "ms_per_video": prof["total"], "videos_per_second": prof["videos_per_second"],
                     "same_audience_as_float32": None}
        if name != "float32":
            base = {v.id: st.label(v, ms[v.id]).suitability for v in sample}
            out[name]["same_audience_as_float32"] = sum(m.label(v, ms[v.id]).suitability == base[v.id] for v in sample) / len(sample)
    out["profile_float32"] = profile(st, sample)
    return out


def beam_check(ctx: Context, st: Student, videos: list, ms: dict) -> dict:
    fw = Flywheel(ctx.kg, st, ctx.teacher, ctx.cfg["policy"])
    sample = videos[:1500]
    t = time.perf_counter()
    rows, stats = beam_jobs.run(sample, fw, seed="beam")
    secs = time.perf_counter() - t
    labels = {v.id: fw.label(v, ms[v.id]) for v in sample}
    decisions = {d.video: d for d in fw.decide(sample, labels, "beam")}
    same = all(r["entities"] == labels[r["video"]].entities and r["audience"] == labels[r["video"]].suitability
               and r["action"] == decisions[r["video"]].action for r in rows)
    return {"videos": len(rows), "identical_to_python": same and len(rows) == len(sample), "seconds": round(secs, 2),
            "batches": len(stats)}


def run_split(ctx: Context, name: str, student: Student | None = None, silver: list | None = None) -> dict:
    t0 = time.perf_counter()
    sp = split(ctx, name)
    if student is None:
        student, silver = train_v1(ctx, sp)
    roles = {c.id: c.role for c in sp["channels"]}
    eval_videos = [v for v in sp["videos"] if roles[v.channel] in ("validate", "eval")]
    ms = {v.id: ctx.mentions(v) for v in eval_videos}
    prof = profile(student, eval_videos[:800])
    static = run_static(ctx, eval_videos, student, ms, prof["total"], (name, "static"))
    opt = optimisation(ctx, student, eval_videos, ms)
    beam = beam_check(ctx, student, eval_videos, ms)
    streams = {d: run_stream(ctx, sp, name, student, silver, d) for d in ("ungated", "gated")}
    return {
        "split": name,
        "world": {"channels": len(sp["channels"]), "eval_videos": len(eval_videos), "golden": len(sp["golden"]),
                  "stream_videos": ctx.cfg["stream"]["days"] * ctx.cfg["stream"]["videos_per_day"],
                  "langs": {lb: sum(v.lang == lb for v in eval_videos) / len(eval_videos) for lb in ("en", "fr", "de")}},
        "static": static, "optimisation": opt, "beam": beam, "stream": streams,
        "seconds": round(time.perf_counter() - t0, 1),
    }, student, silver

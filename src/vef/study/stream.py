"""
Thirty days of production, run twice on the same uploads and the same incidents:

  ungated  every teacher label is published and joins the silver set; each retrained student ships at once
  gated    data-quality gates on each day's teacher labels; a release gate, a shadow run and a canary for each
           new student, with automatic rollback

Every day: the serving student labels the uploads, uncertain videos go to the teacher, the teacher also labels a
random audit sample (the silver set the next student is trained on) and the golden canary, and made-for-kids
switches are decided. Truth is used only to score the outcome, never to decide anything, except where a human
reviewer or the rater-labelled golden set would know it in real life.
"""
from __future__ import annotations

from vef.evals.harness import evaluate, mfk_summary, release_gate, summarise, video_scores
from vef.gates.gates import Gates, batch_stats
from vef.infra.registry import Registry
from vef.label.flywheel import Flywheel
from vef.label.types import Label
from vef.lib.rng import rng, u
from vef.study.common import Context
from vef.train.student import Student
from vef.world.videos import Video


def incidents_on(cfg: dict, day: int) -> dict:
    out = {"teacher_version": "v1", "transcripts_missing": 0.0, "emerging_rate": None, "names": []}
    for inc in cfg["incidents"]:
        if day in inc["days"]:
            out["names"].append(inc["name"])
            if inc["kind"] == "teacher_version":
                out["teacher_version"] = inc["value"]
            elif inc["kind"] == "transcripts_missing":
                out["transcripts_missing"] = inc["value"]
            elif inc["kind"] == "emerging_rate":
                out["emerging_rate"] = inc["value"]
    return out


def day_batch(sp: dict, split_name: str, day: int, n: int, inc: dict, clean: bool = False) -> list[Video]:
    """The day's uploads. clean=True regenerates the same uploads as they look once an upstream bug is fixed."""
    spec, factory = sp["spec"], sp["factory"]
    chans = [c for c in sp["channels"]]
    out = []
    for i in range(n):
        r = rng(spec["seed"], split_name, "stream", day, i)
        ch = chans[r.randrange(len(chans))]
        missing = (not clean) and u(spec["seed"], day, i, "captions") < inc["transcripts_missing"]
        rate = inc["emerging_rate"] if inc["emerging_rate"] is not None else spec["emerging_rate"]
        out.append(factory.video(ch, f"{split_name}-d{day:02d}-{i:04d}", rate, (spec["seed"], split_name, "stream"), day,
                                 transcript_ok=not missing, mixed_kids_share=spec["mixed_kids_share"],
                                 explicit_setting=spec["explicit_setting"], spillover=spec["spillover"]))
    return out


def train_candidate(ctx: Context, silver: list, label_noise: float = 0.0, seed: object = 0) -> Student:
    items = silver
    if label_noise:
        auds = ("kids", "general", "mature")
        items = []
        for v, ms, lab in silver:
            if u(seed, v.id, "joinbug") < label_noise:
                lab = Label(lab.video, lab.entities, auds[int(u(seed, v.id, "pick") * 3)], used_teacher=True)
            items.append((v, ms, lab))
    st = Student(ctx.kg).fit(items)
    st.link_threshold = ctx.cfg["release"]["link_threshold"]
    return st


def differs(a: Label, b: Label) -> bool:
    """Two models disagree on a video if they pick different entities or a different audience."""
    return a.suitability != b.suitability or set(a.entities) != set(b.entities)


def hold_new_name_links(lab: Label, ms: list) -> Label:
    """Drop links whose only support in the video is a name that is longer than the known one."""
    keep, held = [], []
    for e in lab.entities:
        support = [m for m in ms if e in m.candidates]
        (held if support and all(m.in_longer_name for m in support) else keep).append(e)
    if not held:
        return lab
    return Label(lab.video, keep, lab.suitability, lab.tokens_in, lab.tokens_out, lab.used_teacher, lab.confidence,
                 lab.rejected + [(e, "held_new_name") for e in held], lab.scores)


def golden_eval(ctx: Context, st: Student, golden: list, gms: dict) -> dict:
    labels = {g.id: st.label(g, gms[g.id]) for g in golden}
    s, _, _ = evaluate(golden, labels, ctx.kg, gms)
    return s


def run_stream(ctx: Context, sp: dict, split_name: str, v1: Student, v1_silver: list, design: str) -> dict:
    cfg, policy = ctx.cfg["stream"], ctx.cfg["policy"]
    gated = design == "gated"
    reg = Registry()
    reg.register("student-v1", v1.to_bytes(), {"source": "dev teacher labels", "examples": len(v1_silver)}, 0)
    reg.move("student-v1", "serving", 0, "initial deployment")
    models: dict[str, Student] = {"student-v1": v1}
    silver = list(v1_silver)
    gates = Gates(ctx.cfg["gates"])
    golden_pool = sp["golden"]
    gms = {g.id: ctx.mentions(g) for g in golden_pool}
    canary: dict | None = None
    days, all_rows, all_videos, all_decisions = [], [], [], {}
    teacher_calls = reviews = 0
    per_day = cfg["videos_per_day"]
    for day in range(1, cfg["days"] + 1):
        inc = incidents_on(cfg, day)
        videos = day_batch(sp, split_name, day, per_day, inc)
        golden = [golden_pool[(day * 37 + j) % len(golden_pool)] for j in range(ctx.cfg["world"]["golden"]["per_batch"])]
        serving = models[reg.serving]
        canary_ids: set[str] = set()
        if canary:
            canary_ids = {v.id for v in videos if u(split_name, day, v.id, "canary") < ctx.cfg["release"]["canary"]["traffic_share"]}

        def run_day(vids: list[Video], tv: str) -> tuple[dict, dict, dict, dict]:
            ms = {v.id: ctx.mentions(v) for v in vids}
            fw = Flywheel(ctx.kg, serving, ctx.teacher, policy, teacher_version=tv)
            labels = {}
            for v in vids:
                if v.id in canary_ids:
                    labels[v.id] = Flywheel(ctx.kg, canary["model"], ctx.teacher, policy, teacher_version=tv).label(v, ms[v.id])
                else:
                    labels[v.id] = fw.label(v, ms[v.id])
            audit = {v.id: ctx.teacher_label(v, ms[v.id], tv) for v in vids if u(split_name, day, v.id, "audit") < cfg["audit_share"]}
            gold = {g.id: ctx.teacher_label(g, gms[g.id], tv) for g in golden}
            return ms, labels, audit, gold

        ms, labels, audit, gold = run_day(videos, inc["teacher_version"])
        teacher_labelled = {k: lb for k, lb in labels.items() if lb.used_teacher} | audit
        stats = batch_stats(day, videos, {**labels, **teacher_labelled}, golden, gold, ms)
        gate = gates.check(stats) if gated else None
        delayed = False
        held_entities: list[str] = []
        if gate and gate.decision == "quarantine":
            # hold the day; re-run it once the upstream problem is fixed (the clean inputs, the previous teacher)
            delayed = True
            videos = day_batch(sp, split_name, day, per_day, inc, clean=True)
            ms, labels, audit, gold = run_day(videos, "v1")
        elif gate and gate.decision == "partial":
            held_entities = list(gate.quarantined_entities)
            if gate.hold_new_name_links:
                labels = {k: hold_new_name_links(lb, ms[k]) for k, lb in labels.items()}
                audit = {k: hold_new_name_links(lb, ms[k]) for k, lb in audit.items()}
            for k, lab in list(labels.items()):
                if set(lab.entities) & set(held_entities):
                    labels[k] = Label(lab.video, [e for e in lab.entities if e not in held_entities], lab.suitability,
                                      lab.tokens_in, lab.tokens_out, lab.used_teacher, lab.confidence,
                                      lab.rejected + [(e, "held_for_review") for e in held_entities if e in lab.entities], lab.scores)
            audit = {k: Label(lb.video, [e for e in lb.entities if e not in held_entities], lb.suitability, lb.tokens_in, lb.tokens_out, True)
                     for k, lb in audit.items()}
        fw = Flywheel(ctx.kg, serving, ctx.teacher, policy)
        decisions = {d.video: d for d in fw.decide(videos, labels, (split_name, design, day))}
        # the silver set: the teacher's (grounded) labels of the day, both the audit sample and the routed videos
        admitted = [(v, ms[v.id], audit.get(v.id) or labels[v.id]) for v in videos if v.id in audit or labels[v.id].used_teacher]
        poisoned = sum(1 for v, _, lab in admitted
                       if lab.suitability != v.truth_suitability or set(lab.entities) != set(v.truth_entities))
        silver += admitted
        rows = [video_scores(v, labels[v.id], ctx.kg, ms[v.id]) for v in videos]
        teacher_calls += sum(r["teacher"] for r in rows) + len(audit) + len(golden)
        reviews += sum(1 for d in decisions.values() if d.action.startswith("review_"))
        s = summarise(rows)
        m = mfk_summary(videos, decisions)
        all_rows += rows
        all_videos += videos
        all_decisions.update(decisions)
        events: list[str] = []

        # ---------- model lifecycle ----------
        if canary:
            c = canary
            # compare the models themselves, not the cascade's output: the cascade would hide a broken student by
            # sending its uncertain videos to the LLM (correct labels, a much larger bill)
            dis = sum(1 for v in videos if v.id in canary_ids and differs(c["model"].label(v, ms[v.id]), serving.label(v, ms[v.id])))
            rate = dis / max(1, len(canary_ids))
            c["canary_disagreement"] = rate
            if gated and rate > c["shadow_disagreement"] + ctx.cfg["release"]["canary"]["max_disagreement_rise"]:
                reg.move(c["version"], "rolled_back", day, f"canary disagreement {rate:.2f} vs {c['shadow_disagreement']:.2f} in shadow")
                events.append(f"rolled back {c['version']}")
            else:
                reg.move(c["version"], "serving", day, f"canary held: disagreement {rate:.2f}")
                models[reg.serving] = c["model"]
                events.append(f"promoted {c['version']}")
            canary = None
        if day in cfg["retrain_days"]:
            k = cfg["retrain_days"].index(day) + 2
            cands = [(f"student-v{k}", train_candidate(ctx, silver, 0.0, (split_name, day)))]
            bad = cfg["bad_candidate"]
            if day == bad["day"]:
                cands.insert(0, (f"student-v{k}-joinbug", train_candidate(ctx, silver, bad["label_noise"], (split_name, day))))
            current = golden_eval(ctx, serving, golden_pool, gms)
            for name, st in cands:
                mv = reg.register(name, st.to_bytes(), {"source": "silver set", "examples": len(silver), "through_day": day}, day)
                ev = golden_eval(ctx, st, golden_pool, gms)
                mv.metrics = {"golden_f1": round(ev["f1"], 4), "golden_kids_recall": round(ev["kids_recall"], 4),
                              "golden_audience_accuracy": round(ev["audience_accuracy"], 4)}
                if not gated:
                    reg.move(name, "serving", day, "shipped on training completion (no release checks)")
                    served = st.copy()
                    served.serving_skew = cfg.get("serving_skew_version") == name
                    models[name] = served
                    events.append(f"shipped {name}")
                    continue
                gate_r = release_gate(ev, current, ctx.cfg["release"]["gate"])
                mv.metrics["release_checks"] = gate_r["checks"]
                if not gate_r["ship"]:
                    failed = [c["check"] for c in gate_r["checks"] if not c["ok"]]
                    reg.move(name, "blocked", day, "release gate: " + ", ".join(failed))
                    events.append(f"blocked {name}")
                    continue
                dis = sum(1 for v in videos if differs(st.label(v, ms[v.id]), serving.label(v, ms[v.id]))) / len(videos)
                if dis > ctx.cfg["release"]["shadow"]["max_disagreement"]:
                    reg.move(name, "blocked", day, f"shadow disagreement {dis:.2f}")
                    continue
                reg.move(name, "canary", day, f"shadow disagreement {dis:.2f}")
                served = st.copy()
                # the new serving build for v3 ships with a tokenizer that differs from training
                served.serving_skew = cfg.get("serving_skew_version") == name
                canary = {"version": name, "model": served, "shadow_disagreement": dis}
                events.append(f"canary {name}")
                break
        days.append({
            "day": day, "incidents": inc["names"], "gate": gate.decision if gate else "none",
            "gate_reasons": gate.reasons if gate else [], "held_entities": [ctx.kg.get(e).name for e in held_entities],
            "proposed_names": gate.proposals if gate else [],
            "delayed": delayed, "serving": reg.serving, "events": events,
            "f1": round(s["f1"], 4), "audience_accuracy": round(s["audience_accuracy"], 4),
            "teacher_share": round(s["teacher_share"], 4),
            "mature_as_kids": sum(r["mature_as_kids"] for r in rows),
            "mature_missed": sum(r["mature_missed"] for r in rows),
            "wrong_labels": sum(r["fp"] + r["fn"] + (1 - r["audience_ok"]) for r in rows),
            "silver_admitted": len(admitted), "silver_wrong": poisoned,
            "silver_from_incident": len(admitted) if (inc["names"] and not delayed) else 0,
            "missed_mfk": round(m["missed_per_million"] * len(videos) / 1e6),
            "wrong_switch": round(m["wrong_switch_per_million"] * len(videos) / 1e6),
            "hallucinated": sum(r["hallucinated"] for r in rows), "misfiled_new": sum(r["misfiled_new"] for r in rows),
            "signals": {k: round(v, 4) for k, v in (gate.signals.items() if gate else [])},
        })
    total = summarise(all_rows)
    total.update(mfk_summary(all_videos, all_decisions))
    total["teacher_calls_per_million"] = 1e6 * teacher_calls / len(all_videos)
    total["delayed_days"] = sum(d["delayed"] for d in days)
    bad = {f"student-v{cfg['retrain_days'].index(cfg['bad_candidate']['day']) + 2}-joinbug", cfg.get("serving_skew_version")}
    total["bad_model_days"] = sum(1 for d in days if d["serving"] in bad)
    inc_days = {d for i in cfg["incidents"] for d in i["days"]}
    total["false_quarantines"] = sum(1 for d in days if d["gate"] == "quarantine" and d["day"] not in inc_days)
    total["incident_days_caught"] = sum(1 for d in days if d["day"] in inc_days and d["gate"] in ("quarantine", "partial"))
    total["incident_days"] = len(inc_days)
    inc_rows = [d for d in days if d["day"] in inc_days]
    total["incident_day_wrong_labels"] = sum(d["wrong_labels"] for d in inc_rows)
    total["clean_day_wrong_labels_mean"] = sum(d["wrong_labels"] for d in days if d["day"] not in inc_days) / max(1, len(days) - len(inc_rows))
    total["silver_wrong_admitted"] = sum(d["silver_wrong"] for d in days)
    total["silver_from_incident"] = sum(d["silver_from_incident"] for d in days)
    total["silver_wrong_admitted_incident_days"] = sum(d["silver_wrong"] for d in inc_rows)
    total["last_days_f1"] = summarise([r for r, v in zip(all_rows, all_videos) if v.day >= cfg["days"] - 2])["f1"]
    total["last_days_audience_accuracy"] = summarise([r for r, v in zip(all_rows, all_videos) if v.day >= cfg["days"] - 2])["audience_accuracy"]
    last = [d for d in days if d["day"] > cfg["days"] - 3]
    before = [d for d in days if cfg["days"] - 10 < d["day"] <= cfg["days"] - 3]
    total["teacher_share_last_days"] = sum(d["teacher_share"] for d in last) / max(1, len(last))
    total["teacher_share_before"] = sum(d["teacher_share"] for d in before) / max(1, len(before))
    total["after_retrain"] = summarise([r for r, v in zip(all_rows, all_videos) if v.day > cfg["retrain_days"][0]])
    return {"design": design, "summary": total, "days": days, "registry": reg.to_json()}

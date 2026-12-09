"""README.md and docs/charts/*.svg are generated from results/*.json and docs/README.template.md; CI checks they match."""
from __future__ import annotations

import json
import re
from pathlib import Path

LABEL = {"status_quo": "Keyword rules + alias lookup", "teacher_raw": "LLM on every video, answer as given",
         "teacher_all": "LLM on every video, grounded", "student": "Distilled student alone",
         "cascade": "Student + LLM for risky videos", "flywheel": "Flywheel (cascade + reviewer queue)"}
INK, MUTED, GRID = "#1d2433", "#5b6475", "#e3e6ec"
C1, C2 = "#2f5aa8", "#c46a1c"


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def num(x: float) -> str:
    return f"{x:,.0f}"


def eur(x: float) -> str:
    return f"€{x:,.0f}" if x >= 10 else f"€{x:,.2f}"


def bars_svg(res: dict, title: str) -> str:
    d = res["static"]["designs"]
    names = list(LABEL)
    w, left, top, row = 860, 290, 74, 44
    h = top + row * len(names) + 30
    plot = w - left - 60
    x = lambda v: left + v * plot  # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="Helvetica, Arial, sans-serif" role="img" aria-label="{title}">',
         f'<rect width="{w}" height="{h}" fill="#fff"/>', f'<text x="20" y="30" font-size="17" font-weight="600" fill="{INK}">{title}</text>',
         f'<rect x="20" y="44" width="13" height="10" rx="2" fill="{C1}"/><text x="39" y="53" font-size="12" fill="{MUTED}">Unmarked made-for-kids videos found</text>',
         f'<rect x="290" y="44" width="13" height="10" rx="2" fill="{C2}"/><text x="309" y="53" font-size="12" fill="{MUTED}">Entity F1</text>']
    for g in (0, 0.25, 0.5, 0.75, 1):
        o.append(f'<line x1="{x(g):.0f}" y1="{top - 6}" x2="{x(g):.0f}" y2="{h - 22}" stroke="{GRID}"/>')
        o.append(f'<text x="{x(g):.0f}" y="{h - 8}" font-size="11" fill="{MUTED}" text-anchor="middle">{int(g * 100)}%</text>')
    for i, n in enumerate(names):
        y = top + i * row
        o.append(f'<text x="{left - 10}" y="{y + 19}" font-size="12.5" fill="{INK}" text-anchor="end">{LABEL[n]}</text>')
        for j, (k, c) in enumerate((("found_share", C1), ("f1", C2))):
            v = d[n][k]
            by = y + 3 + j * 17
            o.append(f'<rect x="{left}" y="{by}" width="{max(2, x(v) - left):.1f}" height="14" rx="2" fill="{c}"><title>{LABEL[n]}: {k} {pct(v)}</title></rect>')
            o.append(f'<text x="{x(v) + 5:.1f}" y="{by + 11}" font-size="11" fill="{MUTED}">{pct(v)}</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


def stream_svg(res: dict, title: str) -> str:
    days = {k: res["stream"][k]["days"] for k in ("ungated", "gated")}
    n = len(days["gated"])
    w, left, top, h = 860, 60, 70, 346
    plot_w, plot_h = w - left - 30, 190
    x = lambda dday: left + (dday - 0.5) * plot_w / n  # noqa: E731
    y = lambda v: top + plot_h - v * plot_h  # noqa: E731
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="Helvetica, Arial, sans-serif" role="img" aria-label="{title}">',
         f'<rect width="{w}" height="{h}" fill="#fff"/>', f'<text x="20" y="30" font-size="17" font-weight="600" fill="{INK}">{title}</text>',
         f'<line x1="20" y1="49" x2="34" y2="49" stroke="{C2}" stroke-width="2"/><text x="39" y="53" font-size="12" fill="{MUTED}">Share of videos sent to the LLM, no gates</text>',
         f'<line x1="330" y1="49" x2="344" y2="49" stroke="{C1}" stroke-width="2"/><text x="349" y="53" font-size="12" fill="{MUTED}">Same, with gates and release checks</text>',
         f'<rect x="610" y="44" width="12" height="10" fill="#f4dcd2"/><text x="627" y="53" font-size="12" fill="{MUTED}">Incident day</text>']
    for d in days["gated"]:
        if d["incidents"]:
            o.append(f'<rect x="{x(d["day"]) - plot_w / n / 2:.1f}" y="{top}" width="{plot_w / n:.1f}" height="{plot_h}" fill="#f4dcd2"><title>day {d["day"]}: {", ".join(d["incidents"])}</title></rect>')
    for g in (0, 0.25, 0.5, 0.75, 1):
        o.append(f'<line x1="{left}" y1="{y(g):.1f}" x2="{w - 30}" y2="{y(g):.1f}" stroke="{GRID}"/>')
        o.append(f'<text x="{left - 8}" y="{y(g) + 4:.1f}" font-size="11" fill="{MUTED}" text-anchor="end">{int(g * 100)}%</text>')
    for k, c in (("ungated", C2), ("gated", C1)):
        pts = " ".join(f"{x(d['day']):.1f},{y(d['teacher_share']):.1f}" for d in days[k])
        o.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="2"/>')
    mark = {"quarantine": "Q", "partial": "P"}
    for d in days["gated"]:
        if d["gate"] in mark:
            o.append(f'<text x="{x(d["day"]):.1f}" y="{top + plot_h + 18}" font-size="11" font-weight="700" fill="{INK}" text-anchor="middle">{mark[d["gate"]]}<title>{"; ".join(d["gate_reasons"])}</title></text>')
        for e in d["events"]:
            if e.startswith(("blocked", "rolled back")):
                o.append(f'<text x="{x(d["day"]):.1f}" y="{top + plot_h + 34}" font-size="11" fill="#a8321c" text-anchor="middle">✕<title>{e}</title></text>')
    for dd in range(1, n + 1, 3):
        o.append(f'<text x="{x(dd):.1f}" y="{top + plot_h + 52}" font-size="11" fill="{MUTED}" text-anchor="middle">day {dd}</text>')
    o.append(f'<text x="{left}" y="{h - 8}" font-size="11" fill="{MUTED}">Q = batch quarantined and re-run after the fix, P = labels resting on new names held, ✕ = model blocked or rolled back</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


def designs_table(res: dict) -> str:
    d = res["static"]["designs"]
    head = ("| Design | Unmarked kids videos found | Wrong switches / M | Entity F1 | Mature videos missed / M | Sent to LLM | LLM € / M | Reviews € / M |\n"
            "|---|---:|---:|---:|---:|---:|---:|---:|")
    rows = [f"| {LABEL[n]} | {'**' if n == 'flywheel' else ''}{pct(v['found_share'])}{'**' if n == 'flywheel' else ''} | {num(v['wrong_switch_per_million'])} | {pct(v['f1'])} | "
            f"{num(v['mature_missed_per_million'])} | {pct(v['teacher_share'])} | {eur(v['teacher_eur_per_million'])} | {eur(v['review_eur_per_million'])} |"
            for n, v in ((n, d[n]) for n in LABEL)]
    return "\n".join([head, *rows])


def opt_table(res: dict) -> str:
    o = res["optimisation"]
    head = "| Student build | Size on disk | Entity F1 | Audience accuracy | Same audience as float32 | ms / video |\n|---|---:|---:|---:|---:|---:|"
    rows = []
    for k in ("float32", "int8", "pruned_10pct_int8", "pruned_3pct"):
        v = o[k]
        same = "—" if v["same_audience_as_float32"] is None else pct(v["same_audience_as_float32"])
        rows.append(f"| {k} | {v['bytes'] / 1024:,.0f} KB | {pct(v['f1'])} | {pct(v['audience_accuracy'])} | {same} | {v['ms_per_video']:.3f} |")
    p = o["profile_float32"]
    rows.append(f"\nHot path per video on one core: candidates {p['candidates']:.3f} ms, linker {p['link']:.3f} ms, audience {p['audience']:.3f} ms "
                f"({num(p['videos_per_second'])} videos per second).")
    return "\n".join([head, *rows])


def stream_table(res: dict) -> str:
    g, u = res["stream"]["gated"]["summary"], res["stream"]["ungated"]["summary"]
    rows = [("Incident days acted on", f"{u['incident_days_caught']} of {u['incident_days']}", f"{g['incident_days_caught']} of {g['incident_days']}"),
            ("Clean days quarantined by mistake", num(u["false_quarantines"]), num(g["false_quarantines"])),
            ("Teacher labels made under an incident that reached the training set", num(u["silver_from_incident"]), num(g["silver_from_incident"])),
            ("Days a known-bad student served", num(u["bad_model_days"]), num(g["bad_model_days"])),
            ("Share of videos sent to the LLM, last 3 days", pct(u["teacher_share_last_days"]), pct(g["teacher_share_last_days"])),
            ("Made-for-kids switches made wrongly, per million", num(u["wrong_switch_per_million"]), num(g["wrong_switch_per_million"])),
            ("Mature videos not called mature, per million", num(u["mature_missed_per_million"]), num(g["mature_missed_per_million"])),
            ("Days delayed (held, then re-run after the fix)", num(u["delayed_days"]), num(g["delayed_days"]))]
    return "\n".join(["| Over thirty days | No gates | Gates + release checks |\n|---|---:|---:|"] + [f"| {a} | {b} | {c} |" for a, b, c in rows])


def incidents_table(res: dict, cfg_incidents: list[dict]) -> str:
    days = res["stream"]["gated"]["days"]
    out = ["| Incident | Days | What the gates said |\n|---|---|---|"]
    for inc in cfg_incidents:
        said = sorted({r.split(":")[0] for d in days if d["day"] in inc["days"] for r in d["gate_reasons"]})
        acted = sum(1 for d in days if d["day"] in inc["days"] and d["gate"] in ("quarantine", "partial"))
        out.append(f"| {inc['what']} | {', '.join(map(str, inc['days']))} | {', '.join(said) or 'nothing'} (acted on {acted} of {len(inc['days'])} days) |")
    return "\n".join(out)


def registry_table(res: dict) -> str:
    out = ["| Model | Status | Why |\n|---|---|---|"]
    for m in res["stream"]["gated"]["registry"]:
        out.append(f"| {m['version']} | {m['status'].replace('_', ' ')} | {m['history'][-1]['why']} |")
    return "\n".join(out)


def slices_table(res: dict) -> str:
    out = ["| Slice | Videos | Entity error | Times the average |\n|---|---:|---:|---:|"]
    seen = set()
    for s in res["static"]["worst_slices"]:
        if (s["n"], round(s["error"], 6)) in seen:
            continue   # the same videos under another name
        seen.add((s["n"], round(s["error"], 6)))
        out.append(f"| {s['slice']} | {s['n']} | {pct(s['error'])} | {s['lift']:.1f}× |")
    return "\n".join(out)


def claims_table(dev: list[dict], held: list[dict] | None) -> str:
    head = "| Claim | Dev | Held-out |\n|---|:---:|:---:|" if held else "| Claim | Dev |\n|---|:---:|"
    rows = []
    for i, c in enumerate(dev):
        cell = ("holds" if c["holds"] else "fails")
        if held:
            rows.append(f"| {c['text']} | {cell} | **{'holds' if held[i]['holds'] else 'fails'}** |")
        else:
            rows.append(f"| {c['text']} | {cell} |")
    return "\n".join([head, *rows])


def render(root: Path) -> str:
    import yaml
    r = root / "results"
    dev = json.loads((r / "dev.json").read_text())
    held = json.loads((r / "heldout.json").read_text()) if (r / "heldout.json").exists() else None
    cdev = json.loads((r / "claims-dev.json").read_text()) if (r / "claims-dev.json").exists() else []
    cheld = json.loads((r / "claims-heldout.json").read_text()) if (r / "claims-heldout.json").exists() else None
    lock = (r / "heldout.lock").read_text().strip() if (r / "heldout.lock").exists() else ""
    stream_cfg = yaml.safe_load((root / "configs" / "stream.yml").read_text())
    main = held or dev
    (root / "docs" / "charts").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "charts" / "designs.svg").write_text(bars_svg(main, ("Held-out" if held else "Dev") + " channels: what each design finds"))
    (root / "docs" / "charts" / "stream.svg").write_text(stream_svg(main, "Thirty days of production: the LLM share, incidents, and what the gates did"))
    d = main["static"]["designs"]
    f, sq, ta = d["flywheel"], d["status_quo"], d["teacher_all"]
    tokens = {
        "SPLIT": "held-out channels (run once, after the claims were committed)" if held else "dev channels (held-out not run yet)",
        "FOUND": pct(f["found_share"]), "FOUND_SQ": pct(sq["found_share"]), "FOUND_TA": pct(ta["found_share"]),
        "WRONG": num(f["wrong_switch_per_million"]), "WRONG_TA": num(ta["wrong_switch_per_million"]),
        "F1": pct(f["f1"]), "F1_SQ": pct(sq["f1"]), "LLM": eur(f["teacher_eur_per_million"]), "LLM_TA": eur(ta["teacher_eur_per_million"]),
        "SAVING": pct(1 - f["teacher_eur_per_million"] / ta["teacher_eur_per_million"]),
        "REVIEW": eur(f["review_eur_per_million"]),
        "HALL_RAW": num(d["teacher_raw"]["hallucinated_per_million"]), "EXPOSED": num(f["exposed_per_million"]),
        "N": num(main["world"]["eval_videos"]), "STREAM_N": num(main["world"]["stream_videos"]),
        "VPS": num(main["optimisation"]["profile_float32"]["videos_per_second"]),
        "INT8_X": f"{main['optimisation']['float32']['bytes'] / main['optimisation']['int8']['bytes']:.1f}",
        "BEAM": "identical" if main["beam"]["identical_to_python"] else "NOT identical",
        "CLAIMS_SUMMARY": (f"{sum(c['holds'] for c in cheld)} of {len(cheld)} pre-registered claims hold on the held-out channels" if cheld
                           else f"{sum(c['holds'] for c in cdev)} of {len(cdev)} claims hold on dev; held-out not run yet"),
        "DESIGNS": designs_table(main), "OPT": opt_table(main), "STREAM": stream_table(main),
        "INCIDENTS": incidents_table(main, stream_cfg["incidents"]), "REGISTRY": registry_table(main),
        "SLICES": slices_table(main), "CLAIMS": claims_table(cdev, cheld) if cdev else "_No claims checked yet._",
        "LOCK": f"```\n{lock}\n```" if lock else "_Not run yet._",
    }
    text = (root / "docs" / "README.template.md").read_text()

    def sub(m: re.Match) -> str:
        if m.group(1) not in tokens:
            raise KeyError(f"unknown token {m.group(1)}")
        return tokens[m.group(1)]

    out = re.sub(r"\{\{([A-Z0-9_]+)\}\}", sub, text)
    (root / "README.md").write_text(out)
    return out

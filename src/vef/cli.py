"""
vef: the one entry point.

  vef dev        run the study on the dev split; writes results/dev.json and the v1 student
  vef claims     check configs/claims.yml against results/dev.json
  vef heldout    run the held-out split once, at a committed claims commit; writes a lock and refuses a second run
  vef readme     regenerate README.md and docs/charts from results/
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys

import yaml

from vef.evals.claims import evaluate
from vef.study.common import ROOT, context, split, train_v1
from vef.study.run import run_split

RESULTS = ROOT / "results"


def _write(name: str, data) -> None:
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str) + "\n")


def _claims() -> list[dict]:
    return yaml.safe_load((ROOT / "configs" / "claims.yml").read_text())["claims"]


def _print_claims(rs: list[dict]) -> None:
    for r in rs:
        print(f"{'holds' if r['holds'] else 'FAILS'}  {r['id']:<40} {r['lhs']:.4g} vs {r['rhs']:.4g}")
    print(f"{sum(r['holds'] for r in rs)}/{len(rs)} claims hold")


def cmd_dev(_args) -> int:
    ctx = context()
    res, student, _ = run_split(ctx, "dev")
    blob = student.to_bytes()
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "student-v1.npz").write_bytes(blob)
    res["student_v1_sha256"] = hashlib.sha256(blob).hexdigest()[:16]
    _write("dev.json", res)
    if (ROOT / "configs" / "claims.yml").exists():
        rs = evaluate(res, _claims())
        _write("claims-dev.json", rs)
        _print_claims(rs)
    print(f"dev study done in {res['seconds']} s")
    return 0


def cmd_claims(_args) -> int:
    res = json.loads((RESULTS / "dev.json").read_text())
    rs = evaluate(res, _claims())
    _write("claims-dev.json", rs)
    _print_claims(rs)
    return 0 if all(r["holds"] for r in rs) else 1


def cmd_heldout(_args) -> int:
    if (RESULTS / "heldout.lock").exists():
        print("results/heldout.lock exists: the held-out split has been run. It runs once.", file=sys.stderr)
        return 1
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "src", "configs"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if dirty:
        print(f"src/ or configs/ has uncommitted changes; commit the claims first:\n{dirty}", file=sys.stderr)
        return 1
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    ctx = context()
    student, silver = train_v1(ctx, split(ctx, "dev"))
    blob = student.to_bytes()
    saved = json.loads((RESULTS / "dev.json").read_text())["student_v1_sha256"]
    if hashlib.sha256(blob).hexdigest()[:16] != saved:
        print("the retrained v1 student does not match the one evaluated on dev", file=sys.stderr)
        return 1
    res, _, _ = run_split(ctx, "heldout", student, silver)
    res["student_v1_sha256"] = saved
    _write("heldout.json", res)
    digest = hashlib.sha256((RESULTS / "heldout.json").read_bytes()).hexdigest()[:16]
    (RESULTS / "heldout.lock").write_text(f"claims_commit: {commit}\nresults_sha256_16: {digest}\n")
    rs = evaluate(res, _claims())
    _write("claims-heldout.json", rs)
    _print_claims(rs)
    return 0


def cmd_readme(_args) -> int:
    from vef.report.readme import render
    render(ROOT)
    print("README.md and docs/charts regenerated")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vef", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("dev", cmd_dev), ("claims", cmd_claims), ("heldout", cmd_heldout), ("readme", cmd_readme)):
        sub.add_parser(name).set_defaults(fn=fn)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

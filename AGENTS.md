# AGENTS.md

## Fast feedback

```bash
pip install -e ".[dev]"
ruff check src tests
pytest                     # about 10 s
vef dev                    # about 40 s -> results/dev.json, results/student-v1.npz, claims-dev.json
vef readme                 # README.md and docs/charts from results/
cd dashboard && npm ci && npm test && npm run build
```

## Invariants

1. **The student never sees truth.** It is trained on the teacher's grounded labels only. Truth is used to score, and only where a human reviewer or the rater-labelled golden set would know it in real life.
2. **Same luck for every design.** Randomness comes from `vef.lib.rng.u(*keys)` keyed by names (video, entity, purpose), never by call order; a new teacher version changes rates, not draws.
3. **One labelling path.** The study, the Beam job and the stream all call `Flywheel.label` and `Flywheel.decide`; the Beam job is checked label for label against the Python path.
4. **Nothing ungrounded is published.** Every label passes `label.grounding.ground`: ids must exist in the graph and be named by a span of the video.
5. **Settings live in `configs/`.** World, teacher error rates, policy thresholds, gates, release rules, stream incidents. Prices and reviewer accuracy are assumptions and say so.
6. **Generated files are generated.** `README.md`, `docs/charts/*`, `results/*` and `dashboard/public/data/*` come from the CLI. Edit `docs/README.template.md`.
7. **The held-out split runs once.** Claims go in `configs/claims.yml` and are committed first; `vef heldout` refuses to run with uncommitted `src/` or `configs/`, checks the v1 student's hash against dev, writes `results/heldout.lock` and refuses a second run.

## Conventions

- Python 3.11+, ruff, line length 120. Type hints on public functions.
- A gate or a release check must name its reason in words a reviewer understands.
- Results that went the wrong way stay in the README, with the reason.

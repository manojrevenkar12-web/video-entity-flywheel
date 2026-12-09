# SKILLS.md

## Ship a new student

1. Train it on the silver set (`study.stream.train_candidate`), register it (`infra.registry.Registry.register`).
2. Release gate on the golden pool (`evals.harness.release_gate`, rules in `configs/release.yml`).
3. Shadow it on a day's traffic; canary it on 15%; compare the models themselves, not the cascade's output.
4. Done when: it serves, or it is blocked or rolled back with a reason in the registry.

## Add a gate

1. Add the statistic to `gates.batch_stats` and the check to `Gates.check`, with a reason string.
2. Thresholds in `configs/gates.yml`, tuned on dev clean days.
3. Add a unit test in `tests/test_infra.py` that the gate passes clean data and names the problem on bad data.
4. Done when: `vef dev` shows no new false quarantines and the incident table names the new reason.

## Add an entity or a language

1. Add it to `world/vocab.py` (aliases per language; namesakes are the point), and cue words for its type.
2. Run `pytest tests/test_world.py tests/test_labelling.py`.
3. Done when: dev claims still hold (`vef claims`).

## Investigate a bad slice

1. `results/dev.json` → `static.worst_slices` lists the slices with the highest error.
2. Open examples in the dashboard's inspector (mentions, candidates, student scores, teacher answer, audit).
3. Fix in candidate generation, features or policy; never by tuning on held-out.

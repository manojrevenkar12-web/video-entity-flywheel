# Held-out log

- **Run:** once, on 9 December 2026, with `vef heldout`.
- **Claims commit:** `b18c8a491c725edc81bddebe47e70ae095f6f42f`. The claims were first committed in `d390fe4`; `b18c8a4` changed only CI, tests and the dashboard, and all four CI jobs were green on it before the run.
- **Results hash:** `fc49a02bba559af6` (first 16 hex of SHA-256 of `results/heldout.json`).
- **Channels:** 300 channels nobody tuned on: 6,600 evaluation videos, 600 golden, 12,000 stream uploads. 32% French and 26% German (dev 25% / 20%), noisier captions, more mixed channels, more new releases. The v1 student trained on dev was used unchanged; its weights hash matched the dev run.
- **Outcome: 22 of 23 claims hold.**

## Headline

The flywheel found 90.3% of child-directed videos under a "not made for kids" setting (keyword rules 48.1%, the LLM on every video 92.0%). It switched 1,667 settings wrongly per million videos, against 19,697 for the LLM on every video. It spent €107 of LLM per million videos against €394.

## The claim that failed

`pruning-costs-accuracy`, a pre-registered negative result: pruning the student to 3% of its weights cost 1.39 points of audience accuracy on held-out against a bar of 1.5 (dev: 3.8 points). Pruning is cheaper than the claim said on these channels. The int8 build, which is the one we would ship, held both of its claims.

## A weakness the claims did not cover

The prompt edit on days 22 to 24 (the teacher calls about half of mature videos "general") passed every gate on held-out; on dev the golden canary caught two of its three days. The change moves only one class, and with 48 golden videos a day the per-language canary has little power for it. A per-class canary (mature recall on golden) and a larger golden sample on prompt-change days are the obvious fixes; they would be tested on a fresh split, not on this one.

## Also seen

- The broken serving build in the run without release checks raised the share of uploads sent to the LLM from 24% to 75% while label quality barely moved: the cascade covered for it. With release checks the canary rolled it back (disagreement 0.37 against 0.10 in shadow).
- The weakest slice on held-out is French tech videos with ambiguous names (17% entity error, 4.6 times the average), the same slice as on dev.
- Nothing in `src/` or `configs/` was changed after the run.

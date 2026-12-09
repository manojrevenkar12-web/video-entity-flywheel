# 2. Distil the teacher, then route by risk

**Status:** accepted

**Context.** An LLM on every upload is accurate but costs hundreds of euros per million videos; a student alone is cheap but misses most child-directed videos under a "not made for kids" setting.

**Decision.** The student labels everything. Videos it is unsure about, and any "not made for kids" video it scores at 0.15 or more, go to the LLM. Teacher and student are combined as independent evidence; a switch is automatic at 0.90, reviewed between 0.45 and 0.90 within a daily budget.

**Consequences.** Most of the LLM's recall at about a quarter of its cost, and far fewer wrong switches than the LLM alone. A broken student does not hurt labels much (the cascade routes it to the LLM) but raises the bill, so the release checks watch the model directly.

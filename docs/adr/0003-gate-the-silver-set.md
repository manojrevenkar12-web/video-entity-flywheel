# 3. Gate the silver set, and every model release

**Status:** accepted

**Context.** The teacher's labels become the next student's training data. A bad model rollout, a prompt edit, a captions outage or a wave of new releases would quietly flow into the knowledge graph and into the next model.

**Decision.** Daily gates on the teacher's labels: completeness, a golden canary per language, audience mix, grounding rejections, entity surges and new names. Whole-batch problems quarantine the day (re-run after the fix); entity-level problems hold only those links and queue the new names for curation. Each new student must pass a release gate on the golden set, a shadow run and a canary, with rollback.

**Consequences.** Some days are delayed; false quarantines are counted and pre-registered. Prompt edits that move only one class are the hardest to catch.

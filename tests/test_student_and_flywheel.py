from vef.evals.harness import evaluate
from vef.label.flywheel import Flywheel, p_kids_of
from vef.label.types import Label
from vef.train.student import Student


def _val(dev):
    roles = {c.id: c.role for c in dev["channels"]}
    return [v for v in dev["videos"] if roles[v.channel] == "validate"][:600]


def test_student_learns_from_teacher_labels(ctx, dev, student):
    st, _ = student
    val = _val(dev)
    ms = {v.id: ctx.mentions(v) for v in val}
    s, _, _ = evaluate(val, {v.id: st.label(v, ms[v.id]) for v in val}, ctx.kg, ms)
    assert s["f1"] > 0.9 and s["audience_accuracy"] > 0.85


def test_student_round_trips(ctx, student):
    st, _ = student
    back = Student.from_bytes(ctx.kg, st.to_bytes())
    assert (back.w_link == st.w_link).all() and back.link_threshold == st.link_threshold


def test_serving_skew_changes_predictions(ctx, dev, student):
    st, _ = student
    skewed = st.copy()
    skewed.serving_skew = True
    val = _val(dev)[:200]
    diff = sum(st.label(v, ctx.mentions(v)).entities != skewed.label(v, ctx.mentions(v)).entities for v in val)
    assert diff > 20


def test_combined_probability_needs_agreement(ctx):
    pol = ctx.cfg["policy"]
    both = Label("v", [], "kids", used_teacher=True, scores={"aud:kids": 0.8})
    teacher_only = Label("v", [], "kids", used_teacher=True, scores={"aud:kids": 0.1})
    assert p_kids_of(both, pol) >= pol["made_for_kids"]["auto_redesignate_at"]
    assert p_kids_of(teacher_only, pol) < pol["made_for_kids"]["auto_redesignate_at"]


def test_review_budget_is_respected(ctx, dev, student):
    st, _ = student
    fw = Flywheel(ctx.kg, st, ctx.teacher, ctx.cfg["policy"])
    vids = _val(dev)
    labels = {v.id: fw.label(v) for v in vids}
    ds = fw.decide(vids, labels, "t")
    reviewed = sum(d.action.startswith("review_") for d in ds)
    assert reviewed <= round(ctx.cfg["policy"]["made_for_kids"]["review_budget_share"] * len(vids))
    assert all(d.audit["model"] for d in ds)
    assert not any(d.action != "none" for d, v in zip(ds, vids) if v.designated_mfk)

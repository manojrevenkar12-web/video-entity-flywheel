from vef.evals.claims import evaluate as check
from vef.evals.harness import paired_bootstrap, release_gate, slice_finder
from vef.gates.gates import BatchStats, Gates
from vef.infra.optimize import prune, quantize_int8, stored_bytes
from vef.infra.registry import Registry


def _stats(day, **kw):
    base = dict(day=day, n=400, transcript_coverage=0.9, mean_tokens=120.0, audience_share={"kids": 0.2, "general": 0.65, "mature": 0.15},
                rejected_rate=0.01, link_rate=1.5, entity_share={"a": 0.02}, golden={"fr": {"n": 16, "f1": 0.95, "audience_acc": 0.93}},
                new_name_rate=0.01, new_names={})
    base.update(kw)
    return BatchStats(**base)


def test_gates_name_the_problem(ctx):
    g = Gates(ctx.cfg["gates"])
    for d in range(1, 8):
        assert g.check(_stats(d)).decision == "pass"
    assert "completeness" in g.check(_stats(8, transcript_coverage=0.2)).reasons[0]
    r = g.check(_stats(9, golden={"fr": {"n": 16, "f1": 0.5, "audience_acc": 0.5}}))
    assert r.decision == "quarantine" and any("fr" in x for x in r.reasons)
    r = g.check(_stats(10, new_name_rate=0.2, new_names={"Doom Legends": 30}))
    assert r.decision == "partial" and r.proposals == ["Doom Legends"]
    assert g.check(_stats(11)).decision == "pass"


def test_release_gate_blocks_regressions():
    cur = {"f1": 0.95, "kids_recall": 0.9, "mature_as_kids_per_million": 0, "by_lang": {"fr": {"audience_accuracy": 0.93}}}
    bad = {"f1": 0.95, "kids_recall": 0.7, "mature_as_kids_per_million": 0, "by_lang": {"fr": {"audience_accuracy": 0.80}}}
    r = release_gate(bad, cur, {"max_f1_drop": 0.01, "max_kids_recall_drop": 0.02, "max_mature_as_kids_rise": 5000, "max_slice_drop": 0.03})
    assert not r["ship"] and sum(not c["ok"] for c in r["checks"]) == 2
    assert release_gate(cur, cur, {"max_f1_drop": 0.01, "max_kids_recall_drop": 0.02, "max_mature_as_kids_rise": 5000, "max_slice_drop": 0.03})["ship"]


def test_registry_rollback():
    reg = Registry()
    reg.register("v1", b"a", {}, 0)
    reg.move("v1", "serving", 0, "first")
    reg.register("v2", b"b", {}, 5)
    reg.move("v2", "serving", 5, "better")
    reg.rollback("v2", "v1", 6, "canary")
    assert reg.serving == "v1" and reg.models["v2"].status == "rolled_back"
    assert reg.models["v1"].sha256 != reg.models["v2"].sha256


def test_quantisation_and_pruning(ctx, student):
    st, _ = student
    q = quantize_int8(st)
    assert q._int8[0].nbytes * 4 == st.w_link.nbytes and q._int8[0].dtype.itemsize == 1
    assert stored_bytes(q) < stored_bytes(st)
    assert abs(float(q.w_link.max()) - float(st.w_link.max())) < 1e-2
    p = prune(st, 0.05)
    assert (p.w_link != 0).sum() <= 0.06 * (st.w_link != 0).sum() + 1


def test_bootstrap_and_slices():
    d = paired_bootstrap([1, 1, 1, 0] * 50, [1, 0, 0, 0] * 50)
    assert d["lo"] < 0.5 < d["hi"] and abs(d["diff"] - 0.5) < 1e-9
    rows = [{"f1": 0.0 if i % 4 == 0 else 1.0} for i in range(400)]
    keys = [{"lang": "fr" if i % 4 == 0 else "en", "vertical": "x"} for i in range(400)]
    assert slice_finder(rows, keys, min_support=20)[0]["slice"].startswith("lang=fr")


def test_claims_arithmetic():
    res = {"a": {"x": 2.0, "y": 0.5}, "flag": True}
    rs = check(res, [{"id": "1", "text": "", "check": "a.x - a.y >= 1.5"}, {"id": "2", "text": "", "check": "a.y <= 0.2 * a.x"},
                     {"id": "3", "text": "", "check": "flag >= 1"}])
    assert [r["holds"] for r in rs] == [True, False, True]

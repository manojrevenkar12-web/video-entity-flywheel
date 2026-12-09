from vef.label.flywheel import Flywheel
from vef.pipeline import beam_jobs


def test_beam_job_matches_python(ctx, dev, student):
    st, _ = student
    fw = Flywheel(ctx.kg, st, ctx.teacher, ctx.cfg["policy"])
    vids = dev["videos"][:120]
    rows, stats = beam_jobs.run(vids, fw, seed="t", shards=3)
    labels = {v.id: fw.label(v) for v in vids}
    ds = {d.video: d for d in fw.decide(vids, labels, "t")}
    assert len(rows) == len(vids)
    for r in rows:
        assert r["entities"] == labels[r["video"]].entities
        assert r["action"] == ds[r["video"]].action
    assert stats["0"]["n"] == len(vids)

from vef.lib.text import norm
from vef.world.kg import KnowledgeGraph
from vef.world.videos import make_split


def test_deterministic(ctx):
    a = make_split("dev", ctx.cfg["world"], ctx.kg)["videos"][:50]
    b = make_split("dev", ctx.cfg["world"], ctx.kg)["videos"][:50]
    assert [v.text() for v in a] == [v.text() for v in b]


def test_truth_entities_are_named_in_the_text(ctx, dev):
    for v in dev["videos"][:800]:
        ms = ctx.mentions(v)
        found = {c for m in ms for c in m.candidates}
        assert set(v.truth_entities) <= found, v.id


def test_ambiguous_aliases_exist():
    kg = KnowledgeGraph()
    for alias in ("apple", "python", "mercury", "paris", "jordan", "madrid"):
        assert len(kg.candidates(alias)) >= 2, alias
    assert norm("T. Rex") == norm("t-rex") == "t rex"


def test_child_directed_videos_hide_under_channel_defaults(dev):
    vids = dev["videos"]
    exposed = [v for v in vids if v.truth_suitability == "kids" and not v.designated_mfk]
    assert 0.02 < len(exposed) / len(vids) < 0.10
    assert any(v.vertical != "kids" for v in exposed)


def test_new_releases_are_not_in_the_graph(ctx, dev):
    news = [v for v in dev["videos"] if v.truth_emerging]
    assert news
    for v in news[:20]:
        assert not any(ctx.kg.get(e).name in v.truth_emerging for e in v.truth_entities)

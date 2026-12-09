from vef.label.candidates import mentions
from vef.label.grounding import ground
from vef.label.types import Label


def test_longest_match_and_new_names(ctx):
    ms = mentions(ctx.kg, "Doom Legends gameplay", "", "")
    assert ms[0].surface == "doom" and ms[0].in_longer_name and ms[0].longer_name == "Doom Legends"
    ms = mentions(ctx.kg, "Real Madrid highlights", "", "")
    assert ms[0].surface == "real madrid" and len(ms[0].candidates) == 1


def test_german_nouns_are_not_new_names(ctx):
    # German capitalises nouns; a capitalised dictionary word after a known name is not a new entity
    ms = mentions(ctx.kg, "Jordan Karriere", "", "")
    assert not ms[0].in_longer_name


def test_grounding_drops_fabricated_and_unsupported_ids(ctx):
    ms = mentions(ctx.kg, "Minecraft speedrun", "", "")
    mc = ctx.kg.by_key["minecraft"].id
    other = ctx.kg.by_key["fortnite"].id
    g = ground(Label("v", [mc, other, "/kg/deadbeef"], "general"), ctx.kg, ms)
    assert g.entities == [mc]
    assert {r for _, r in g.rejected} == {"not_in_graph", "no_supporting_span"}


def test_teacher_is_deterministic_and_costed(ctx, dev):
    v = dev["videos"][3]
    ms = ctx.mentions(v)
    a, b = ctx.teacher.label(v, ms), ctx.teacher.label(v, ms)
    assert a.entities == b.entities and a.suitability == b.suitability
    assert a.tokens_in > ctx.cfg["teacher"]["prompt_overhead_tokens"]
    assert ctx.teacher.cost_eur(a) > 0


def test_teacher_regression_is_language_specific(ctx, dev):
    fr = [v for v in dev["videos"] if v.lang == "fr"][:400]
    en = [v for v in dev["videos"] if v.lang == "en"][:400]

    def wrong(vs, ver):
        return sum(ctx.teacher.label(v, ctx.mentions(v), ver).suitability != v.truth_suitability for v in vs)

    assert wrong(fr, "v2_fr_regression") > 2 * wrong(fr, "v1")
    assert wrong(en, "v2_fr_regression") == wrong(en, "v1")


def test_status_quo_picks_the_popular_namesake(ctx, dev):
    from vef.world.videos import Video
    v = Video("x", "c", "cooking", "en", "apple pie recipe", "", "", [], [], "general")
    assert ctx.status_quo.label(v).entities == [ctx.kg.by_key["apple_inc"].id]

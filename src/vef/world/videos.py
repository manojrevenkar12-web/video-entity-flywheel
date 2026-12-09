"""
Channels and videos with known truth.

A video has a title, a description and an auto-caption transcript in English, French or German. Its truth is the set
of knowledge-graph entities it is about, the names of entities it mentions that are not in the graph yet, and who it
is suitable for: "kids", "general" or "mature".
"""
from __future__ import annotations

from dataclasses import dataclass, field

from vef.lib.rng import rng
from vef.lib.text import norm
from vef.world.kg import KnowledgeGraph
from vef.world.vocab import EMERGING, ENTITY_CUES, FILLER, KIDS_CUES, MATURE_CUES, TITLES, TYPE_CUES, EntitySpec

BOILERPLATE = {"en": "Subscribe for more videos!", "fr": "Abonnez-vous pour plus de vidéos !", "de": "Abonniere für mehr Videos!"}


@dataclass
class Channel:
    id: str
    vertical: str
    lang: str
    audience: str
    richness: float
    asr_noise: float
    has_transcript: bool
    default_mfk: bool = False   # the channel's "made for kids" default, which every upload inherits unless changed
    mixed: bool = False         # a general channel that also uploads videos made for children (the Disney pattern)
    role: str = "train"   # train | validate | golden | eval


@dataclass
class Video:
    id: str
    channel: str
    vertical: str
    lang: str
    title: str
    description: str
    transcript: str
    truth_entities: list[str]
    truth_emerging: list[str]
    truth_suitability: str
    designated_mfk: bool = False   # what the creator's setting says
    day: int = 0
    meta: dict = field(default_factory=dict)

    def text(self) -> str:
        return f"{self.title}\n{self.description}\n{self.transcript}"


def _pick(r, weights: dict[str, float]) -> str:
    x, acc = r.random() * sum(weights.values()), 0.0
    for k, w in weights.items():
        acc += w
        if x <= acc:
            return k
    return next(reversed(weights))


def make_channels(split: str, spec: dict, verticals: dict[str, float], n: int | None = None, prefix: str = "ch") -> list[Channel]:
    out = []
    for i in range(n or spec["channels"]):
        r = rng(spec["seed"], split, prefix, i)
        vertical = _pick(r, verticals)
        audience = "kids" if vertical == "kids" else _pick(r, spec["audience"])
        if audience == "kids" and vertical in ("sports", "film", "tech") and r.random() < 0.7:
            audience = "general"
        if audience == "mature" and vertical in ("kids", "science", "cooking", "travel", "tech"):
            audience = "general"
        lo, hi = spec["description_richness"]
        nlo, nhi = spec["asr_noise"]
        mixed = audience == "general" and vertical in ("film", "music", "gaming", "science") and r.random() < spec["mixed_channels"]
        out.append(Channel(
            id=f"{split}-{prefix}{i:04d}", vertical=vertical, lang=_pick(r, spec["langs"]), audience=audience,
            richness=lo + (hi - lo) * r.random(), asr_noise=nlo + (nhi - nlo) * r.random(),
            has_transcript=r.random() >= spec["transcript_missing"],
            default_mfk=audience == "kids" and r.random() < spec["kids_channel_default_mfk"], mixed=mixed))
    return out


def _aliases(spec: EntitySpec, lang: str) -> tuple[str, ...]:
    return spec.aliases.get(lang) or spec.aliases.get("*") or ()


def _garble(word: str, r) -> str:
    if len(word) > 4:
        i = r.randrange(1, len(word) - 1)
        return word[:i] + word[i + 1:]
    return word


class VideoFactory:
    def __init__(self, kg: KnowledgeGraph):
        self.kg = kg
        from vef.world.vocab import ENTITIES
        self.specs = {s.key: s for s in ENTITIES}
        self.pool: dict[tuple[str, str], list[EntitySpec]] = {}
        for vertical in ("music", "gaming", "tech", "cooking", "kids", "travel", "sports", "science", "film"):
            for audience in ("kids", "general", "mature"):
                pool = [s for s in ENTITIES if vertical in s.verticals]
                if audience == "kids":
                    pool = [s for s in pool if s.maturity == 0] or [s for s in ENTITIES if "kids" in s.verticals]
                self.pool[(vertical, audience)] = pool
        # entities whose very subject is a children's show, song or film
        self.kid_directed = [s for s in ENTITIES if s.maturity == 0 and "kids" in s.verticals and s.type in ("TVShow", "Song", "Film")]

    def video(self, ch: Channel, vid: str, emerging_rate: float, seed: object, day: int = 0,
              transcript_ok: bool = True, mixed_kids_share: float = 0.3, explicit_setting: float = 0.3,
              spillover: float = 0.15) -> Video:
        r = rng(seed, vid)
        lang = ch.lang
        audience = ch.audience
        if ch.mixed and r.random() < mixed_kids_share:
            audience = "kids"
        pool = [s for s in self.pool[(ch.vertical, audience)] if _aliases(s, lang)]
        if audience == "kids" and ch.audience != "kids":
            kid_pool = [s for s in self.kid_directed if _aliases(s, lang)]
            pool = kid_pool if r.random() < 0.75 else pool + kid_pool
        weights = {s.key: s.popularity ** 0.7 * (3.0 if (audience == "mature" and s.maturity == 2) else 1.0) for s in pool}
        k = 1 if r.random() < 0.5 else (2 if r.random() < 0.7 else 3)
        chosen: list[EntitySpec] = []
        for _ in range(k):
            w_now = weights
            if audience != "kids" and r.random() < spillover:
                # channels stray outside their category: a music channel covers a film, a travel vlog a football club
                w_now = {s.key: s.popularity ** 0.7 for s in self.specs.values() if _aliases(s, lang) and s.maturity <= (2 if audience == "mature" else 1)}
            key = _pick(r, {kk: w for kk, w in w_now.items() if kk not in {c.key for c in chosen}} or w_now)
            if key not in {c.key for c in chosen}:
                chosen.append(self.specs[key])
        emerging: list[EntitySpec] = []
        cands = [s for s in EMERGING if ch.vertical in s.verticals and (audience != "kids" or s.maturity == 0) and _aliases(s, lang)]
        if cands and r.random() < emerging_rate:
            emerging.append(r.choice(cands))

        def surface(s: EntitySpec) -> str:
            al = _aliases(s, lang)
            short = sorted(al, key=len)[0]
            return short if r.random() < 0.65 else r.choice(al)

        mentions = {s.key: surface(s) for s in chosen + emerging}
        lead = emerging[0] if emerging and r.random() < 0.7 else chosen[0]
        title = r.choice(TITLES[lang]).format(m=mentions[lead.key])
        if len(chosen) > 1 and r.random() < 0.4:
            other = next(c for c in chosen if c.key != lead.key)
            title += {"en": " ft. ", "fr": " avec ", "de": " mit "}[lang] + mentions[other.key]

        def cues(s: EntitySpec, n: int) -> list[str]:
            pool_ = TYPE_CUES.get(s.type, {}).get(lang, ())
            out = [r.choice(pool_) for _ in range(n)] if pool_ else []
            if s.key in ENTITY_CUES and r.random() < 0.6:
                out.append(r.choice(ENTITY_CUES[s.key]))
            return out

        in_text: set[str] = {lead.key} | ({c.key for c in chosen if mentions[c.key] in title})
        # description: rich or boilerplate
        desc_parts: list[str] = []
        if r.random() < ch.richness:
            for s in chosen + emerging:
                if r.random() < 0.8:
                    desc_parts.append(mentions[s.key])
                    in_text.add(s.key)
                    desc_parts += cues(s, r.randint(1, 3))
            desc_parts += [r.choice(FILLER[lang]) for _ in range(r.randint(3, 8))]
            r.shuffle(desc_parts)
        description = " ".join(desc_parts + [BOILERPLATE[lang]])
        kid_cue_p = 0.7 if ch.audience == "kids" else 0.2
        if audience == "kids" and r.random() < kid_cue_p:
            description = r.choice(KIDS_CUES[lang]) + " " + description
        if audience == "mature" and r.random() < 0.6:
            description = r.choice(MATURE_CUES[lang]) + " " + description

        # transcript: auto captions, lower case, noisy
        transcript = ""
        if ch.has_transcript and transcript_ok:
            toks: list[str] = []
            for s in chosen + emerging:
                if s.key == lead.key or r.random() < 0.85:
                    for _ in range(r.randint(1, 3)):
                        toks.append(mentions[s.key])
                    in_text.add(s.key)
                    toks += cues(s, r.randint(1, 4))
            toks += [r.choice(FILLER[lang]) for _ in range(r.randint(15, 35))]
            if audience == "kids" and r.random() < kid_cue_p * 0.7:
                toks.append(r.choice(KIDS_CUES[lang]))
            if audience == "mature" and r.random() < 0.5:
                toks.append(r.choice(MATURE_CUES[lang]))
            r.shuffle(toks)
            out = []
            for t in toks:
                x = r.random()
                if x < ch.asr_noise * 0.5:
                    continue
                if x < ch.asr_noise:
                    t = " ".join(_garble(w, r) for w in t.split())
                out.append(t.lower())
            transcript = " ".join(out)

        # an entity is truth only if its name survived into the text (captions can garble it)
        body = f" {norm(title)} {norm(description)} {norm(transcript)} "
        in_text = {k for k in in_text if f" {norm(mentions[k])} " in body}
        truth = sorted(self.kg.by_key[s.key].id for s in chosen if s.key in in_text)
        truth_emerging = sorted(s.name for s in emerging if s.key in in_text)
        mats = [s.maturity for s in chosen + emerging if s.key in in_text]
        if audience == "mature" or 2 in mats:
            suit = "mature"
        elif audience == "kids" and all(m == 0 for m in mats):
            suit = "kids"
        else:
            suit = "general"
        # the creator's setting: usually the channel default, sometimes set per video (and then usually right)
        if r.random() < explicit_setting:
            designated = (suit == "kids") if r.random() < 0.9 else (suit != "kids")
        else:
            designated = ch.default_mfk
        return Video(vid, ch.id, ch.vertical, lang, title, description, transcript, truth, truth_emerging, suit,
                     designated, day, {"richness": round(ch.richness, 3), "asr_noise": round(ch.asr_noise, 3)})


def make_split(split: str, cfg: dict, kg: KnowledgeGraph) -> dict:
    """Channels and their videos for one split, plus a separate rater-labelled golden pool."""
    spec = cfg["splits"][split]
    factory = VideoFactory(kg)
    channels = make_channels(split, spec, cfg["verticals"])
    if split == "dev":
        for i, ch in enumerate(channels):
            ch.role = "train" if (i % 10) < int(spec["train_share"] * 10) else "validate"
    else:
        for ch in channels:
            ch.role = "eval"
    videos = [factory.video(ch, f"{ch.id}-v{j:03d}", spec["emerging_rate"], (spec["seed"], split),
                            mixed_kids_share=spec["mixed_kids_share"], explicit_setting=spec["explicit_setting"],
                            spillover=spec["spillover"])
              for ch in channels for j in range(spec["videos_per_channel"])]
    golden_channels = make_channels(split, spec, cfg["verticals"], n=max(30, cfg["golden"]["per_split"] // 10), prefix="gold")
    golden = [factory.video(ch, f"{ch.id}-v{j:03d}", spec["emerging_rate"], (spec["seed"], split, "golden"),
                            mixed_kids_share=spec["mixed_kids_share"], explicit_setting=spec["explicit_setting"],
                            spillover=spec["spillover"])
              for ch in golden_channels for j in range(10)][: cfg["golden"]["per_split"]]
    for ch in golden_channels:
        ch.role = "golden"
    return {"channels": channels, "videos": videos, "golden": golden, "factory": factory, "spec": spec}

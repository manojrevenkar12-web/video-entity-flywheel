"""
The teacher: an LLM that reads a video's text and returns entity ids and an audience label.

In the study the teacher is simulated (SimulatedLLM): it knows the truth and errs at configured rates where real models
err. Everything around it is real code: the prompt, structured parsing, grounding, cost accounting, distillation and
the gates. llm_client.LLMTeacher calls a real model with the same interface.
"""
from __future__ import annotations

import copy
import hashlib

from vef.label.candidates import Mention
from vef.label.types import Label
from vef.lib.rng import u
from vef.lib.text import n_tokens, norm
from vef.world.kg import KnowledgeGraph
from vef.world.videos import Video
from vef.world.vocab import TYPE_CUES


def resolve_versions(cfg: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for name, v in cfg["versions"].items():
        base = copy.deepcopy(out[v["base"]]) if "base" in v else {}
        base.update({k: copy.deepcopy(x) for k, x in v.items() if k != "base"})
        out[name] = base
    return out


def type_cue_present(kg: KnowledgeGraph, eid: str, text: str, lang: str) -> bool:
    cues = TYPE_CUES.get(kg.get(eid).type, {}).get(lang, ())
    t = f" {norm(text)} "
    return any(f" {norm(c)} " in t for c in cues)


def entity_cue_present(kg: KnowledgeGraph, eid: str, text: str) -> bool:
    from vef.world.vocab import ENTITY_CUES
    t = f" {norm(text)} "
    return any(f" {norm(c)} " in t for c in ENTITY_CUES.get(kg.get(eid).key, ()))


class SimulatedLLM:
    def __init__(self, kg: KnowledgeGraph, cfg: dict, version: str = "v1", seed: object = 0):
        self.kg, self.cfg, self.seed = kg, cfg, seed
        self.versions = resolve_versions(cfg)
        self.version = version

    @property
    def name(self) -> str:
        return f"teacher:{self.version}"

    def cost_eur(self, label: Label) -> float:
        p = self.cfg["price_eur_per_m"]
        return (label.tokens_in * p["input"] + label.tokens_out * p["output"]) / 1e6

    def label(self, v: Video, ms: list[Mention], version: str | None = None) -> Label:
        ver = version or self.version
        c = self.versions[ver]
        mult = c["lang_multiplier"].get(v.lang, 1.0)
        noise = v.meta.get("asr_noise", 0.0) if v.transcript else 0.0
        text = v.text()
        key = (self.seed, v.id)   # same draws for every version: a new version changes rates, not luck
        ents: list[str] = []
        for eid in v.truth_entities:
            miss_draw = u(self.seed, eid, v.lang, "miss") if u(key, eid, "miss?") < c["systematic_share"] else u(key, eid, "miss")
            if miss_draw < min(0.95, c["miss"] * mult):
                continue
            spans = [m for m in ms if eid in m.candidates]
            others = sorted({x for m in spans for x in m.candidates} - {eid})
            if others:
                own_vertical = v.vertical in self.kg.get(eid).verticals and not any(v.vertical in self.kg.get(o).verticals for o in others)
                if type_cue_present(self.kg, eid, text, v.lang) or entity_cue_present(self.kg, eid, text):
                    cat = "wrong_ambiguous_with_cues"
                elif own_vertical:
                    cat = "wrong_ambiguous_vertical_only"
                else:
                    cat = "wrong_ambiguous_no_cues"
            else:
                cat = "wrong_base"
            p = c[cat]
            p = min(0.95, (p + c["lang_extra"].get(v.lang, 0.0) + c["asr_noise_coef"] * noise) * mult)
            # most of a model's mistakes are systematic: the same name in the same setting goes wrong every time
            draw = u(self.seed, eid, v.vertical, v.lang, cat, "sys") if u(key, eid, "sys?") < c["systematic_share"] else u(key, eid, "wrong")
            if others and draw < p:
                # the usual mistake: the more famous namesake
                ents.append(max(others, key=lambda x: (self.kg.get(x).popularity + 40 * u(key, x, "pick"), x)))
            else:
                ents.append(eid)
        for name in v.truth_emerging:
            x = u(key, name, "emerging")
            spans = [m for m in ms if m.in_longer_name]
            if spans and x < c["emerging_link_existing"] * mult:
                ents.append(sorted(spans[0].candidates)[0])
            elif x < (c["emerging_link_existing"] + c["emerging_fabricate"]) * mult:
                ents.append("/kg/" + hashlib.sha1(name.encode()).hexdigest()[:7] + "x")
        if u(key, "spurious") < c["spurious_topic"] * mult:
            pool = sorted((e for e in self.kg.entities.values() if v.vertical in e.verticals), key=lambda e: -e.popularity)
            if pool:
                ents.append(pool[int(u(key, "spurious_pick") * min(5, len(pool)))].id)
        row = c["suitability"][v.truth_suitability]
        x, acc, suit = u(key, "suit"), 0.0, v.truth_suitability
        flip = min(1.0, (1 - row[v.truth_suitability]) * mult)
        if x < flip:
            others_s = {k: w for k, w in row.items() if k != v.truth_suitability and w > 0}
            tot = sum(others_s.values()) or 1.0
            y = u(key, "suit_pick") * tot
            for k, w in others_s.items():
                acc += w
                if y <= acc:
                    suit = k
                    break
        tokens_in = self.cfg["prompt_overhead_tokens"] + n_tokens(text) + 8 * len({c2 for m in ms for c2 in m.candidates})
        return Label(v.id, sorted(set(ents)), suit, tokens_in, self.cfg["output_tokens"], used_teacher=True)

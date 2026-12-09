"""
The student: two small linear models distilled from the teacher's grounded labels.

- linker: for every (video, candidate entity) pair found by candidate generation, the probability the video is about
  that entity. Features are hashed crosses of the candidate's type and id with the words around it, the channel's
  category, the language and where the name appears.
- audience: kids / general / mature from the video's words and the entities the linker chose.

Both are trained on teacher labels, never on the truth: that is what distillation means, and it is why the quality of
the teacher's labels (and the gates that guard them) decides the quality of the student.
"""
from __future__ import annotations

import io
import math
from dataclasses import dataclass

import numpy as np

from vef.label.candidates import Mention
from vef.label.types import Label
from vef.lib.text import fhash, norm, words
from vef.world.kg import KnowledgeGraph
from vef.world.videos import Video

AUDIENCES = ("kids", "general", "mature")
KID_TYPES = ("TVShow", "Song", "Film")


def _bucket(x: int) -> int:
    return min(9, x // 10)


@dataclass
class Example:
    idx: np.ndarray
    y: int


class Student:
    name = "student"

    def __init__(self, kg: KnowledgeGraph, dim: int = 2**18, seed: int = 7):
        self.kg, self.dim, self.seed = kg, dim, seed
        self.w_link = np.zeros(dim, dtype=np.float32)
        self.b_link = 0.0
        self.w_aud = np.zeros((len(AUDIENCES), dim), dtype=np.float32)
        self.b_aud = np.zeros(len(AUDIENCES), dtype=np.float32)
        self.link_threshold = 0.5
        self.serving_skew = False   # set by a serving build whose tokenizer differs from training (see infra.deploy)

    def _words(self, text: str) -> list[str]:
        return words(text)

    # ---------- features ----------
    def _h(self, feats: list[str]) -> np.ndarray:
        # serving_skew: a serving build hashing into a different table size than training did, so features land on
        # the wrong weights (training/serving skew)
        dim = self.dim // 2 if self.serving_skew else self.dim
        return np.unique(np.fromiter((fhash(f, dim) for f in feats), dtype=np.int64, count=len(feats)))

    def link_features(self, v: Video, ms: list[Mention]) -> dict[str, np.ndarray]:
        surfaces = {w for m in ms for w in m.surface.split()}
        ctx = sorted({w for w in self._words(v.text()) if w not in surfaces})[:120]
        out = {}
        for c in sorted({c for m in ms for c in m.candidates}):
            e = self.kg.get(c)
            own = [m for m in ms if c in m.candidates]
            ncand = max(len(m.candidates) for m in own)
            f = ["b", f"e:{c}", f"t:{e.type}", f"pop:{_bucket(e.popularity)}", f"nc:{min(ncand, 4)}",
                 f"lang:{v.lang}|t:{e.type}", f"v:{v.vertical}|t:{e.type}", f"v:{v.vertical}|e:{c}",
                 f"nc:{min(ncand, 4)}|pop:{_bucket(e.popularity)}"]
            f += [f"f:{m.field}" for m in own] + [f"ln:{m.in_longer_name}|f:{m.field}" for m in own]
            if ncand > 1:
                f += [f"t:{e.type}|w:{w}" for w in ctx] + [f"e:{c}|w:{w}" for w in ctx]
            out[c] = self._h(f)
        return out

    def audience_features(self, v: Video, entities: list[str]) -> np.ndarray:
        f = ["b", f"v:{v.vertical}", f"lang:{v.lang}", f"tx:{bool(v.transcript)}"]
        f += [f"w:{w}" for w in set(self._words(v.text()))]
        f += [f"bg:{a}_{b}" for a, b in zip(norm(v.description).split(), norm(v.description).split()[1:])][:60]
        mats = [self.kg.get(e).maturity for e in entities]
        f += [f"e:{e}" for e in entities] + [f"t:{self.kg.get(e).type}" for e in entities]
        f.append(f"maxmat:{max(mats) if mats else -1}")
        if any(self.kg.get(e).maturity == 0 and "kids" in self.kg.get(e).verticals and self.kg.get(e).type in KID_TYPES for e in entities):
            f.append("kid_directed_entity")
        f.append(f"v:{v.vertical}|maxmat:{max(mats) if mats else -1}")
        return self._h(f)

    # ---------- training ----------
    def copy(self) -> "Student":
        c = Student.from_bytes(self.kg, self.to_bytes())
        return c

    def fit(self, items: list[tuple[Video, list[Mention], Label]], epochs: int = 6, lr: float = 0.08, l2: float = 1e-6) -> "Student":
        rnd = np.random.default_rng(self.seed)
        link_ex: list[Example] = []
        aud_ex: list[Example] = []
        for v, ms, lab in items:
            pos = set(lab.entities)
            for c, idx in self.link_features(v, ms).items():
                link_ex.append(Example(idx, int(c in pos)))
            aud_ex.append(Example(self.audience_features(v, lab.entities), AUDIENCES.index(lab.suitability)))
        for ep in range(epochs):
            step = lr / (1 + ep)
            for i in rnd.permutation(len(link_ex)):
                ex = link_ex[i]
                z = float(self.w_link[ex.idx].sum()) + self.b_link
                p = 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))
                g = p - ex.y
                self.w_link[ex.idx] -= step * (g + l2 * self.w_link[ex.idx])
                self.b_link -= step * g
            for i in rnd.permutation(len(aud_ex)):
                ex = aud_ex[i]
                z = self.w_aud[:, ex.idx].sum(axis=1) + self.b_aud
                z = z - z.max()
                p = np.exp(z) / np.exp(z).sum()
                p[ex.y] -= 1.0
                self.w_aud[:, ex.idx] -= step * (p[:, None] + l2 * self.w_aud[:, ex.idx])
                self.b_aud -= step * p
        return self

    # ---------- inference ----------
    def link_scores(self, v: Video, ms: list[Mention]) -> dict[str, float]:
        out = {}
        for c, idx in self.link_features(v, ms).items():
            z = float(self.w_link[idx].sum()) + self.b_link
            out[c] = 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))
        return out

    def audience_probs(self, v: Video, entities: list[str]) -> dict[str, float]:
        idx = self.audience_features(v, entities)
        z = self.w_aud[:, idx].sum(axis=1) + self.b_aud
        z = z - z.max()
        p = np.exp(z) / np.exp(z).sum()
        return {a: float(x) for a, x in zip(AUDIENCES, p)}

    def label(self, v: Video, ms: list[Mention]) -> Label:
        scores = self.link_scores(v, ms)
        chosen: set[str] = set()
        # one entity per span: within each span the best candidate, if it clears the threshold
        for m in ms:
            best = max(m.candidates, key=lambda c: (scores[c], c))
            if scores[best] >= self.link_threshold:
                chosen.add(best)
        ents = sorted(chosen)
        probs = self.audience_probs(v, ents)
        suit = max(probs, key=probs.get)
        link_unc = max((min(s, 1 - s) for c, s in scores.items()), default=0.0) * 2      # 1 = a coin flip
        aud_unc = 1 - max(probs.values())
        conf = 1 - max(link_unc, aud_unc * 1.5)
        return Label(v.id, ents, suit, confidence=max(0.0, conf),
                     scores={**{f"link:{c}": round(s, 4) for c, s in scores.items()}, **{f"aud:{a}": round(p, 4) for a, p in probs.items()}})

    # ---------- persistence ----------
    def to_bytes(self) -> bytes:
        buf = io.BytesIO()
        np.savez_compressed(buf, w_link=self.w_link, b_link=np.array([self.b_link]), w_aud=self.w_aud, b_aud=self.b_aud,
                            thr=np.array([self.link_threshold]))
        return buf.getvalue()

    @classmethod
    def from_bytes(cls, kg: KnowledgeGraph, data: bytes) -> "Student":
        z = np.load(io.BytesIO(data))
        s = cls(kg, dim=z["w_link"].shape[0])
        s.w_link, s.b_link, s.w_aud, s.b_aud = z["w_link"], float(z["b_link"][0]), z["w_aud"], z["b_aud"]
        s.link_threshold = float(z["thr"][0])
        return s

"""Shared setup for the study: configs, the knowledge graph, splits, candidate mentions and the v1 student."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

from vef.label.baseline import StatusQuo
from vef.label.candidates import Mention, mentions
from vef.label.grounding import ground
from vef.label.teacher import SimulatedLLM
from vef.label.types import Label
from vef.train.student import Student
from vef.world.kg import KnowledgeGraph
from vef.world.videos import Video, make_split

ROOT = Path(os.environ.get("VEF_ROOT", Path(__file__).resolve().parents[3]))


def load_configs() -> dict:
    return {n: yaml.safe_load((ROOT / "configs" / f"{n}.yml").read_text()) for n in ("world", "teacher", "policy", "gates", "stream", "release")}


@dataclass
class Context:
    cfg: dict
    kg: KnowledgeGraph
    teacher: SimulatedLLM
    status_quo: StatusQuo

    def mentions(self, v: Video) -> list[Mention]:
        return mentions(self.kg, v.title, v.description, v.transcript)

    def teacher_label(self, v: Video, ms: list[Mention], version: str = "v1") -> Label:
        return ground(self.teacher.label(v, ms, version), self.kg, ms)


def context(cfg: dict | None = None) -> Context:
    cfg = cfg or load_configs()
    kg = KnowledgeGraph()
    return Context(cfg, kg, SimulatedLLM(kg, cfg["teacher"], "v1", seed="teacher"), StatusQuo(kg))


def split(ctx: Context, name: str) -> dict:
    return make_split(name, ctx.cfg["world"], ctx.kg)


def train_v1(ctx: Context, dev: dict) -> tuple[Student, list]:
    """The first student: distilled from grounded teacher labels on dev training channels only."""
    roles = {c.id: c.role for c in dev["channels"]}
    items = []
    for v in dev["videos"]:
        if roles[v.channel] == "train":
            ms = ctx.mentions(v)
            items.append((v, ms, ctx.teacher_label(v, ms)))
    st = Student(ctx.kg).fit(items)
    st.link_threshold = ctx.cfg["release"]["link_threshold"]
    return st, items

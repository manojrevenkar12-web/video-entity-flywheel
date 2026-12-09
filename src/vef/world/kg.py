"""The knowledge graph the labels must point into: stable ids, types, maturity and a multilingual alias index."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from vef.lib.text import norm
from vef.world.vocab import ENTITIES, EntitySpec


@dataclass(frozen=True)
class Entity:
    id: str
    key: str
    name: str
    type: str
    maturity: int
    popularity: int
    verticals: tuple[str, ...]


def kg_id(key: str) -> str:
    return "/kg/" + hashlib.sha1(key.encode()).hexdigest()[:7]


class KnowledgeGraph:
    def __init__(self, specs: list[EntitySpec] = ENTITIES):
        self.entities: dict[str, Entity] = {}
        self.by_key: dict[str, Entity] = {}
        self.alias_index: dict[str, set[str]] = {}
        for s in specs:
            e = Entity(kg_id(s.key), s.key, s.name, s.type, s.maturity, s.popularity, s.verticals)
            self.entities[e.id] = e
            self.by_key[s.key] = e
            for _lang, names in s.aliases.items():
                for a in names:
                    self.alias_index.setdefault(norm(a), set()).add(e.id)
        self.max_alias_len = max(len(a.split()) for a in self.alias_index)

    def __contains__(self, eid: str) -> bool:
        return eid in self.entities

    def get(self, eid: str) -> Entity:
        return self.entities[eid]

    def candidates(self, alias: str) -> list[str]:
        return sorted(self.alias_index.get(norm(alias), ()))

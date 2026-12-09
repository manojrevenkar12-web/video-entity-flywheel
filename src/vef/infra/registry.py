"""
A model registry: every student version is stored with the hash of its weights, what it was trained on, its
evaluation, and every status change (candidate, blocked, shadow, canary, serving, rolled back), with the reason.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field


@dataclass
class ModelVersion:
    version: str
    sha256: str
    trained_on: dict
    metrics: dict = field(default_factory=dict)
    status: str = "candidate"
    history: list[dict] = field(default_factory=list)


class Registry:
    def __init__(self):
        self.models: dict[str, ModelVersion] = {}
        self.blobs: dict[str, bytes] = {}
        self.serving: str | None = None

    def register(self, version: str, blob: bytes, trained_on: dict, day: int) -> ModelVersion:
        mv = ModelVersion(version, hashlib.sha256(blob).hexdigest()[:16], trained_on)
        mv.history.append({"day": day, "status": "candidate", "why": "registered"})
        self.models[version], self.blobs[version] = mv, blob
        return mv

    def move(self, version: str, status: str, day: int, why: str) -> None:
        mv = self.models[version]
        mv.status = status
        mv.history.append({"day": day, "status": status, "why": why})
        if status == "serving":
            if self.serving and self.serving != version:
                self.move(self.serving, "retired", day, f"replaced by {version}")
            self.serving = version

    def rollback(self, version: str, to: str, day: int, why: str) -> None:
        self.move(version, "rolled_back", day, why)
        self.models[to].status = "serving"
        self.models[to].history.append({"day": day, "status": "serving", "why": f"restored after rollback of {version}"})
        self.serving = to

    def to_json(self) -> list[dict]:
        return [{"version": m.version, "sha256": m.sha256, "trained_on": m.trained_on, "status": m.status,
                 "metrics": m.metrics, "history": m.history} for m in self.models.values()]

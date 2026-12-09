"""What every labeller returns."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Label:
    video: str
    entities: list[str]
    suitability: str
    tokens_in: int = 0
    tokens_out: int = 0
    used_teacher: bool = False
    confidence: float = 1.0
    rejected: list[tuple[str, str]] = field(default_factory=list)   # (id, reason) dropped by grounding
    scores: dict[str, float] = field(default_factory=dict)

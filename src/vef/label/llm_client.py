"""
A real LLM teacher with the same interface as SimulatedLLM.

It sends the video's text and the candidate entities found in it, and asks for structured JSON: the candidate ids the
video is about, and who it is suitable for. It speaks the OpenAI-compatible chat API, which hosted Gemini, vLLM and
most gateways accept. The answer is validated; anything that does not parse becomes an empty, low-confidence label
that grounding and the gates then treat like any other.
"""
from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable

from vef.label.candidates import Mention
from vef.label.types import Label
from vef.lib.text import n_tokens
from vef.world.kg import KnowledgeGraph
from vef.world.videos import Video

SYSTEM = (
    "You label videos for a knowledge graph. From the candidate list, return only the ids of entities the video is "
    "actually about; a name can refer to several candidates, so use the surrounding words. If a name refers to "
    "something that is not in the list (for example a new game), leave it out. Then say who the video is suitable "
    "for: kids, general or mature (violence, horror, gambling, alcohol). Answer with JSON only."
)

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["entities", "suitability"],
    "properties": {
        "entities": {"type": "array", "items": {"type": "string"}},
        "suitability": {"type": "string", "enum": ["kids", "general", "mature"]},
    },
}

Transport = Callable[[str, dict, dict], dict]


def _http(url: str, headers: dict, body: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - the URL comes from configuration
        return json.loads(resp.read())


class LLMTeacher:
    def __init__(self, kg: KnowledgeGraph, base_url: str, model: str, api_key: str = "", transport: Transport = _http):
        self.kg, self.base_url, self.model, self.api_key, self.transport = kg, base_url.rstrip("/"), model, api_key, transport

    @property
    def name(self) -> str:
        return f"llm:{self.model}"

    def prompt(self, v: Video, ms: list[Mention]) -> str:
        cands = sorted({c for m in ms for c in m.candidates})
        lines = [f"- {c}: {self.kg.get(c).name} ({self.kg.get(c).type})" for c in cands]
        return (f"Language: {v.lang}\nTitle: {v.title}\nDescription: {v.description}\nTranscript: {v.transcript or '(none)'}\n\n"
                f"Candidates:\n" + ("\n".join(lines) or "(none)"))

    def label(self, v: Video, ms: list[Mention], version: str | None = None) -> Label:
        body = {"model": self.model, "temperature": 0,
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": self.prompt(v, ms)}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "video_label", "strict": True, "schema": SCHEMA}}}
        headers = {"content-type": "application/json", **({"authorization": f"Bearer {self.api_key}"} if self.api_key else {})}
        data = self.transport(f"{self.base_url}/chat/completions", headers, body)
        usage = data.get("usage", {})
        t_in = usage.get("prompt_tokens") or n_tokens(SYSTEM + self.prompt(v, ms))
        t_out = usage.get("completion_tokens") or 0
        try:
            parsed = json.loads(data["choices"][0]["message"]["content"])
            ents = [e for e in parsed["entities"] if isinstance(e, str)]
            suit = parsed["suitability"]
            if suit not in ("kids", "general", "mature"):
                raise ValueError(suit)
            return Label(v.id, sorted(set(ents)), suit, t_in, t_out, used_teacher=True)
        except (KeyError, IndexError, ValueError, TypeError, json.JSONDecodeError):
            return Label(v.id, [], "general", t_in, t_out, used_teacher=True, confidence=0.0,
                         rejected=[("*", "unparseable_answer")])

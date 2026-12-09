"""
Serving-cost work on the student: int8 weight quantisation and magnitude pruning, measured for size, speed and
quality against the float32 model on the same videos; plus a stage-by-stage profile of the labelling hot path.
"""
from __future__ import annotations

import io
import time

import numpy as np

from vef.label.candidates import mentions
from vef.train.student import Student


def quantize_int8(s: Student) -> Student:
    """Symmetric per-tensor int8 for the linker and per-class int8 for the audience head, de-quantised at load."""
    q = Student(s.kg, dim=s.dim)
    q.link_threshold, q.b_link, q.b_aud = s.link_threshold, s.b_link, s.b_aud.copy()
    scale = float(np.abs(s.w_link).max()) / 127 or 1.0
    q.w_link = (np.round(s.w_link / scale).clip(-127, 127).astype(np.int8)).astype(np.float32) * scale
    scales = np.abs(s.w_aud).max(axis=1, keepdims=True) / 127
    scales[scales == 0] = 1.0
    q.w_aud = (np.round(s.w_aud / scales).clip(-127, 127).astype(np.int8)).astype(np.float32) * scales
    q._int8 = (np.round(s.w_link / scale).astype(np.int8), np.round(s.w_aud / scales).astype(np.int8))
    return q


def prune(s: Student, keep: float) -> Student:
    """Zero all but the largest-magnitude share `keep` of weights."""
    p = Student(s.kg, dim=s.dim)
    p.link_threshold, p.b_link, p.b_aud = s.link_threshold, s.b_link, s.b_aud.copy()
    for name in ("w_link", "w_aud"):
        w = getattr(s, name).copy()
        nz = np.abs(w[w != 0])
        if nz.size:
            cut = np.quantile(nz, 1 - keep)
            w[np.abs(w) < cut] = 0
        setattr(p, name, w)
    return p


def stored_bytes(s: Student) -> int:
    """Size on disk: dense float32 for the base model; int8 or sparse (index + value) where that is smaller."""
    buf = io.BytesIO()
    if hasattr(s, "_int8"):
        np.savez_compressed(buf, l=s._int8[0], a=s._int8[1])
    else:
        nz_l, nz_a = np.flatnonzero(s.w_link), np.flatnonzero(s.w_aud)
        dense = s.w_link.nbytes + s.w_aud.nbytes
        sparse = (nz_l.size + nz_a.size) * 8
        if sparse < dense:
            np.savez_compressed(buf, il=nz_l.astype(np.int32), vl=s.w_link.ravel()[nz_l].astype(np.float16),
                                ia=nz_a.astype(np.int32), va=s.w_aud.ravel()[nz_a].astype(np.float16))
        else:
            np.savez_compressed(buf, l=s.w_link, a=s.w_aud)
    return len(buf.getvalue())


def profile(s: Student, videos: list, repeat: int = 1) -> dict:
    """Milliseconds per video for each stage of the hot path, single core."""
    t = {"candidates": 0.0, "link": 0.0, "audience": 0.0}
    for _ in range(repeat):
        for v in videos:
            a = time.perf_counter()
            ms = mentions(s.kg, v.title, v.description, v.transcript)
            b = time.perf_counter()
            sc = s.link_scores(v, ms)
            ents = sorted(c for c, p in sc.items() if p >= s.link_threshold)
            c = time.perf_counter()
            s.audience_probs(v, ents)
            d = time.perf_counter()
            t["candidates"] += b - a
            t["link"] += c - b
            t["audience"] += d - c
    n = max(1, len(videos) * repeat)
    out = {k: 1000 * x / n for k, x in t.items()}
    out["total"] = sum(out.values())
    out["videos_per_second"] = 1000 / out["total"]
    return out

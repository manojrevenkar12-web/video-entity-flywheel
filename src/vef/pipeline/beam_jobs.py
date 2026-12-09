"""
The batch labelling job as an Apache Beam pipeline: read videos, find candidate entities, label with the serving
student (and the teacher for uncertain videos), ground, decide made-for-kids actions per batch, and write sharded
JSON lines plus per-batch statistics for the gates.

It runs on Beam's in-process runner here; the same transforms run on Dataflow. The study checks that its output is
identical to the plain-Python path video for video.
"""
from __future__ import annotations

import glob
import json
import os
import tempfile

import apache_beam as beam
from apache_beam.options.pipeline_options import PipelineOptions

from vef.label.flywheel import Flywheel
from vef.label.types import Label


class LabelVideo(beam.DoFn):
    def __init__(self, flywheel: Flywheel):
        self.fw = flywheel

    def process(self, v):
        lab = self.fw.label(v)
        yield (str(v.day), (v, lab))


class DecideBatch(beam.DoFn):
    """Made-for-kids decisions need the whole batch (the review budget is per batch)."""

    def __init__(self, flywheel: Flywheel, seed: str):
        self.fw, self.seed = flywheel, seed

    def process(self, kv):
        batch, items = kv
        items = sorted(items, key=lambda x: x[0].id)
        videos = [v for v, _ in items]
        labels = {v.id: lab for v, lab in items}
        for d in self.fw.decide(videos, labels, self.seed):
            lab: Label = labels[d.video]
            yield json.dumps({"video": d.video, "batch": batch, "entities": lab.entities, "audience": lab.suitability,
                              "teacher": lab.used_teacher, "p_kids": round(d.p_kids, 6), "action": d.action,
                              "rejected": lab.rejected}, sort_keys=True)


def batch_stats_fn(rows: list[dict]) -> dict:
    n = len(rows)
    return {"n": n, "teacher_share": sum(r["teacher"] for r in rows) / max(1, n),
            "kids_share": sum(r["audience"] == "kids" for r in rows) / max(1, n),
            "switched": sum(r["action"] in ("auto", "review_confirmed") for r in rows)}


def run(videos: list, flywheel: Flywheel, seed: str = "beam", shards: int = 4) -> tuple[list[dict], dict]:
    out_dir = tempfile.mkdtemp(prefix="vef-beam-")
    opts = PipelineOptions(["--runner=BundleBasedDirectRunner"])
    with beam.Pipeline(options=opts) as p:
        rows = (p | "Read" >> beam.Create(videos)
                  | "Label" >> beam.ParDo(LabelVideo(flywheel))
                  | "ByBatch" >> beam.GroupByKey()
                  | "Decide" >> beam.ParDo(DecideBatch(flywheel, seed)))
        rows | "Write" >> beam.io.WriteToText(os.path.join(out_dir, "labels"), file_name_suffix=".jsonl", num_shards=shards)
    out = [json.loads(line) for f in sorted(glob.glob(os.path.join(out_dir, "labels*"))) for line in open(f)]
    out.sort(key=lambda r: r["video"])
    stats = {}
    for b in sorted({r["batch"] for r in out}):
        stats[b] = batch_stats_fn([r for r in out if r["batch"] == b])
    for f in glob.glob(os.path.join(out_dir, "*")):
        os.remove(f)
    os.rmdir(out_dir)
    return out, stats

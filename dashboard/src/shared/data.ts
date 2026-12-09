import { useEffect, useState } from "react";

/* The results files are large and their shape is documented in src/vef; the dashboard reads the fields it shows. */
export type Design = Record<string, number> & { by_lang?: Record<string, Record<string, number>> };
export interface Day {
  day: number; incidents: string[]; gate: string; gate_reasons: string[]; held_entities: string[]; proposed_names: string[];
  delayed: boolean; serving: string; events: string[]; f1: number; audience_accuracy: number; teacher_share: number;
  mature_as_kids: number; mature_missed: number; missed_mfk: number; wrong_switch: number; wrong_labels: number;
  silver_admitted: number; silver_wrong: number; silver_from_incident: number; signals: Record<string, number>;
}
export interface ModelEntry { version: string; sha256: string; status: string; trained_on: Record<string, unknown>;
  metrics: Record<string, unknown> & { release_checks?: { check: string; ok: boolean; detail: string }[] };
  history: { day: number; status: string; why: string }[] }
export interface Stream { design: string; summary: Record<string, number>; days: Day[]; registry: ModelEntry[] }
export interface Example {
  tag: string; id: string; lang: string; vertical: string; title: string; description: string; transcript: string;
  truth: { entities: string[]; new: string[]; audience: string; creator_setting: string };
  mentions: { surface: string; field: string; in_longer_name: boolean; candidates: { id: string; name: string; type: string; student_p: number | null }[] }[];
  designs: Record<string, { entities: string[]; audience: string; teacher: boolean; rejected: [string, string][]; action: string; p_kids: number }>;
  audit: Record<string, unknown>;
}
export interface Results {
  split: string;
  world: { channels: number; eval_videos: number; golden: number; stream_videos: number };
  static: { designs: Record<string, Design>; worst_slices: { slice: string; n: number; error: number; lift: number }[]; examples: Example[] };
  optimisation: Record<string, Record<string, number | null>>;
  beam: { videos: number; identical_to_python: boolean };
  stream: { ungated: Stream; gated: Stream };
}
export interface ClaimRow { id: string; text: string; holds: boolean }

export type Load<T> = { state: "loading" } | { state: "error"; message: string } | { state: "empty" } | { state: "ready"; data: T };

export function useJson<T>(path: string): Load<T> {
  const [load, setLoad] = useState<Load<T>>({ state: "loading" });
  useEffect(() => {
    let live = true;
    setLoad({ state: "loading" });
    fetch(path)
      .then(async (r) => {
        if (r.status === 404) return live && setLoad({ state: "empty" });
        if (!r.ok) throw new Error(`${path} answered HTTP ${r.status}`);
        const data = (await r.json()) as T;
        if (live) setLoad({ state: "ready", data });
      })
      .catch((e: Error) => live && setLoad({ state: "error", message: e.message }));
    return () => { live = false; };
  }, [path]);
  return load;
}

export const pct = (x: number) => `${(100 * x).toFixed(1)}%`;
export const num = (x: number) => Math.round(x).toLocaleString("en-GB");
export const eur = (x: number) => (x >= 10 ? `€${Math.round(x).toLocaleString("en-GB")}` : `€${x.toFixed(2)}`);

export const DESIGN_LABEL: Record<string, string> = {
  status_quo: "Keyword rules + alias lookup", teacher_raw: "LLM on every video, as given", teacher_all: "LLM on every video, grounded",
  student: "Distilled student alone", cascade: "Student + LLM for risky videos", flywheel: "Flywheel",
};
export const DESIGN_ORDER = ["status_quo", "teacher_raw", "teacher_all", "student", "cascade", "flywheel"];

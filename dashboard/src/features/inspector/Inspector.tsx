import { LayoutGroup, motion, useReducedMotion } from "motion/react";
import { useState } from "react";
import { DESIGN_LABEL, DESIGN_ORDER, type Example } from "../../shared/data";
import { Audience, Segmented } from "../../shared/ui";
import "./inspector.css";

const ACTION: Record<string, string> = {
  none: "No change", auto: "Setting switched to made for kids", review_confirmed: "Reviewer confirmed: switched",
  review_rejected: "Reviewer kept the setting", unreviewed: "Queued, over today's review budget",
};

/** One video: what each name could refer to, what every design decided, and the audit record. */
export function Inspector({ examples }: { examples: Example[] }) {
  const reduce = useReducedMotion();
  const [id, setId] = useState(examples[0]?.id ?? "");
  const [design, setDesign] = useState("flywheel");
  const ex = examples.find((e) => e.id === id);
  if (!ex) return <p className="sub">No example videos in this results file.</p>;
  const out = ex.designs[design]!;
  return (
    <section aria-labelledby="in-h" className="inspector">
      <h2 id="in-h" className="visually-hidden">Video inspector</h2>
      <div className="picker" role="radiogroup" aria-label="Example video">
        {examples.map((e) => (
          <button key={e.id} role="radio" aria-checked={e.id === id} className={e.id === id ? "on" : ""} onClick={() => setId(e.id)}>
            <span className="tag">{e.tag}</span><span className="t">{e.title}</span>
          </button>
        ))}
      </div>
      <article className="video">
        <p className="meta">{ex.lang.toUpperCase()}, {ex.vertical} channel, creator setting: {ex.truth.creator_setting.replace(/_/g, " ")}</p>
        <h3>{ex.title}</h3>
        <p className="desc">{ex.description || "No description."}</p>
        <p className="caps mono">{ex.transcript || "No captions."}</p>
        <p className="truth">Truth: <Audience value={ex.truth.audience} /> {ex.truth.entities.join(", ") || "no entities"}{ex.truth.new.length ? `; new, not in the graph: ${ex.truth.new.join(", ")}` : ""}</p>
      </article>
      <h4>Names found, and what they could refer to</h4>
      <ul className="mentions">
        {ex.mentions.map((m, i) => (
          <li key={i}>
            <span className="surface">“{m.surface}” <small>in {m.field}{m.in_longer_name ? ", inside a longer name" : ""}</small></span>
            <ul className="cands">
              {m.candidates.map((c) => (
                <li key={c.id}>
                  <span>{c.name} <small>{c.type}</small></span>
                  <span className="pbar" aria-label={`student probability ${c.student_p ?? 0}`}><i style={{ width: `${(c.student_p ?? 0) * 100}%` }} /></span>
                  <span className="mono">{c.student_p == null ? "—" : c.student_p.toFixed(2)}</span>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      <div className="design-bar">
        <h4>What each design decided</h4>
        <Segmented label="Design" value={design} onChange={setDesign} options={DESIGN_ORDER.map((k) => ({ value: k, label: DESIGN_LABEL[k]! }))} />
      </div>
      <LayoutGroup>
        <motion.div layout={!reduce} className="decision" key={design} initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.18 }}>
          <p><Audience value={out.audience} /> <span className="mono">p(made for kids) {out.p_kids.toFixed(2)}</span> {out.teacher ? "(read by the LLM)" : "(student only)"}</p>
          <p>Entities: {out.entities.join(", ") || "none"}</p>
          {out.rejected.length > 0 && <p className="rej">Dropped by grounding: {out.rejected.map(([e, r]) => `${e} (${r.replace(/_/g, " ")})`).join(", ")}</p>}
          <p className="action">{ACTION[out.action] ?? out.action}</p>
        </motion.div>
      </LayoutGroup>
      <details className="audit"><summary>Audit record (flywheel)</summary><pre>{JSON.stringify(ex.audit, null, 2)}</pre></details>
    </section>
  );
}

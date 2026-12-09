import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useState } from "react";
import { type Day, num, pct, type Results } from "../../shared/data";
import "./production.css";

const GATE_MARK: Record<string, string> = { quarantine: "Held", partial: "Part held" };

function Strip({ days, selected, onSelect, label }: { days: Day[]; selected: number; onSelect: (d: number) => void; label: string }) {
  return (
    <div className="strip-row">
      <span className="strip-label">{label}</span>
      <div className="strip" role="listbox" aria-label={`${label}: days`}>
        {days.map((d) => (
          <button key={d.day} role="option" aria-selected={d.day === selected} onClick={() => onSelect(d.day)}
            className={`cell ${d.incidents.length ? "incident" : ""} ${d.day === selected ? "sel" : ""}`}
            aria-label={`Day ${d.day}: ${Math.round(d.teacher_share * 100)}% to the LLM${d.incidents.length ? `, incident ${d.incidents.join(", ")}` : ""}${d.gate !== "none" && d.gate !== "pass" ? `, gate ${d.gate}` : ""}`}>
            <i style={{ height: `${Math.min(1, d.teacher_share) * 100}%` }} />
            {GATE_MARK[d.gate] && <em className="mark">{d.gate === "quarantine" ? "Q" : "P"}</em>}
            {d.events.some((e) => e.startsWith("blocked") || e.startsWith("rolled back")) && <em className="mark x">✕</em>}
          </button>
        ))}
      </div>
    </div>
  );
}

export function Production({ res }: { res: Results }) {
  const reduce = useReducedMotion();
  const g = res.stream.gated, u = res.stream.ungated;
  const first = g.days.find((d) => d.incidents.length)?.day ?? 1;
  const [day, setDay] = useState(first);
  const gd = g.days[day - 1]!, ud = u.days[day - 1]!;
  const rows: [string, string, string][] = [
    ["Incident days acted on", `${u.summary.incident_days_caught} of ${u.summary.incident_days}`, `${g.summary.incident_days_caught} of ${g.summary.incident_days}`],
    ["Clean days held by mistake", num(u.summary.false_quarantines!), num(g.summary.false_quarantines!)],
    ["Teacher labels made under an incident that reached training", num(u.summary.silver_from_incident!), num(g.summary.silver_from_incident!)],
    ["Days a known-bad student served", num(u.summary.bad_model_days!), num(g.summary.bad_model_days!)],
    ["Videos sent to the LLM, last 3 days", pct(u.summary.teacher_share_last_days!), pct(g.summary.teacher_share_last_days!)],
  ];
  return (
    <section aria-labelledby="pr-h">
      <h2 id="pr-h" className="lead">Thirty days of uploads, the same incidents twice: once with no checks, once with gates and release checks.</h2>
      <table className="sumtable">
        <thead><tr><th /><th className="num">No checks</th><th className="num">Gates + release checks</th></tr></thead>
        <tbody>{rows.map(([a, b, c]) => <tr key={a}><td>{a}</td><td className="num">{b}</td><td className="num strong">{c}</td></tr>)}</tbody>
      </table>
      <p className="sub">Each column is a day; its height is the share of uploads sent to the LLM. Shaded days had an incident. Select a day to see what happened.</p>
      <Strip days={u.days} selected={day} onSelect={setDay} label="No checks" />
      <Strip days={g.days} selected={day} onSelect={setDay} label="With checks" />
      <AnimatePresence mode="wait">
        <motion.div key={day} className="daypanel" initial={reduce ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
          exit={reduce ? undefined : { opacity: 0, transition: { duration: 0.1 } }} transition={{ duration: 0.2, ease: [0.2, 0, 0, 1] }}>
          <h3>Day {day}{gd.incidents.length ? `: ${gd.incidents.join(", ").replace(/_/g, " ")}` : ", no incident"}</h3>
          <div className="cols">
            <div>
              <p className="k">With checks</p>
              <p className="v">{gd.gate === "pass" ? "Passed the gates" : gd.gate === "quarantine" ? "Held, then re-run after the fix" : gd.gate === "partial" ? "Some labels held" : "No gates"}</p>
              {gd.gate_reasons.length > 0 && <ul className="reasons">{gd.gate_reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
              {gd.proposed_names.length > 0 && <p className="note">New names sent to graph curation: {gd.proposed_names.join(", ")}</p>}
              {gd.events.length > 0 && <p className="note">Models: {gd.events.join("; ")}</p>}
              <p className="note">Serving {gd.serving}; {pct(gd.teacher_share)} to the LLM; entity F1 {pct(gd.f1)}</p>
            </div>
            <div>
              <p className="k">No checks</p>
              <p className="v">Published as labelled</p>
              {ud.events.length > 0 && <p className="note">Models: {ud.events.join("; ")}</p>}
              <p className="note">Serving {ud.serving}; {pct(ud.teacher_share)} to the LLM; entity F1 {pct(ud.f1)}</p>
              <p className="note">{num(ud.silver_from_incident)} teacher labels made under an incident joined the training set</p>
            </div>
          </div>
        </motion.div>
      </AnimatePresence>
    </section>
  );
}

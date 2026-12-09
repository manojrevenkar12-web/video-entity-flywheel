import { motion, useReducedMotion } from "motion/react";
import { type ClaimRow, DESIGN_LABEL, DESIGN_ORDER, eur, num, pct, type Results } from "../../shared/data";
import { Verdict } from "../../shared/ui";
import "./overview.css";

export function Overview({ res, claims }: { res: Results; claims?: ClaimRow[] }) {
  const reduce = useReducedMotion();
  const d = res.static.designs;
  const f = d.flywheel!, sq = d.status_quo!;
  const maxWrong = Math.max(...DESIGN_ORDER.map((k) => d[k]!.wrong_switch_per_million!), 1);
  return (
    <section aria-labelledby="ov-h">
      <h2 id="ov-h" className="lead">
        Of every million uploads, {num(f.exposed_per_million!)} are made for children but marked otherwise.
        The flywheel finds <strong>{pct(f.found_share!)}</strong> of them; keyword rules find {pct(sq.found_share!)}.
      </h2>
      <p className="sub">{num(res.world.eval_videos)} videos on {res.split === "heldout" ? "held-out" : "dev"} channels, every design on the same videos.
        A switch flips the creator's setting; a wrong one switches off a creator's comments and personalised ads.</p>
      <div className="designs" role="table" aria-label="Designs compared">
        <div className="drow dhead" role="row">
          <span role="columnheader">Design</span><span role="columnheader">Unmarked kids videos found</span>
          <span role="columnheader">Wrong switches per million</span><span role="columnheader" className="num">LLM per million</span>
        </div>
        {DESIGN_ORDER.map((k, i) => {
          const v = d[k]!;
          return (
            <div key={k} className={`drow ${k === "flywheel" ? "is-ours" : ""}`} role="row">
              <span role="cell" className="dname">{DESIGN_LABEL[k]}</span>
              <span role="cell" className="dbar">
                <motion.i className="fill kids" style={{ width: `${v.found_share! * 100}%`, originX: 0 }}
                  initial={reduce ? false : { scaleX: 0 }} animate={{ scaleX: 1 }}
                  transition={{ duration: 0.3, ease: [0.2, 0, 0, 1], delay: reduce ? 0 : i * 0.04 }} />
                <b>{pct(v.found_share!)}</b>
              </span>
              <span role="cell" className="dbar">
                <motion.i className="fill wrong" style={{ width: `${(v.wrong_switch_per_million! / maxWrong) * 100}%`, originX: 0 }}
                  initial={reduce ? false : { scaleX: 0 }} animate={{ scaleX: 1 }}
                  transition={{ duration: 0.3, ease: [0.2, 0, 0, 1], delay: reduce ? 0 : i * 0.04 + 0.02 }} />
                <b>{num(v.wrong_switch_per_million!)}</b>
              </span>
              <span role="cell" className="num">{eur(v.teacher_eur_per_million!)}</span>
            </div>
          );
        })}
      </div>
      <div className="facts">
        <div><b>{pct(f.f1!)}</b><span>entity F1 against the knowledge graph (alias lookup {pct(sq.f1!)})</span></div>
        <div><b>{num(d.teacher_raw!.hallucinated_per_million!)} → 0</b><span>ids not in the graph per million, raw LLM → flywheel</span></div>
        <div><b>{num(res.optimisation.profile_float32!.videos_per_second!)}</b><span>videos per second per CPU core for the student</span></div>
        <div><b>{res.beam.identical_to_python ? "Identical" : "Different"}</b><span>Apache Beam job vs plain Python, label for label</span></div>
      </div>
      <h3>Where the flywheel is weakest</h3>
      <ul className="slices">
        {res.static.worst_slices.slice(0, 4).map((s) => (
          <li key={s.slice}><code>{s.slice}</code><span>{num(s.n)} videos, entity error {pct(s.error)}, {s.lift.toFixed(1)}× the average</span></li>
        ))}
      </ul>
      {claims && (
        <>
          <h3>Pre-registered claims: {claims.filter((c) => c.holds).length} of {claims.length} hold</h3>
          <ul className="claims">{claims.map((c) => <li key={c.id}><span>{c.text}</span><Verdict ok={c.holds} /></li>)}</ul>
        </>
      )}
    </section>
  );
}

import { pct, type Results } from "../../shared/data";
import "./models.css";

const STATUS: Record<string, string> = { serving: "Serving", retired: "Retired", blocked: "Blocked", rolled_back: "Rolled back", canary: "Canary", candidate: "Candidate" };

export function Models({ res }: { res: Results }) {
  const reg = res.stream.gated.registry;
  const o = res.optimisation;
  const builds = ["float32", "int8", "pruned_10pct_int8", "pruned_3pct"];
  return (
    <section aria-labelledby="mo-h">
      <h2 id="mo-h" className="lead">Every student version, what it was checked against, and why it serves or does not.</h2>
      <ol className="models">
        {reg.map((m) => (
          <li key={m.version} className={`model st-${m.status}`}>
            <div className="mhead">
              <code>{m.version}</code>
              <span className="status">{STATUS[m.status] ?? m.status}</span>
              <span className="hash mono">{m.sha256}</span>
            </div>
            <ol className="history">
              {m.history.map((h, i) => <li key={i}><span className="day">day {h.day}</span><span>{h.status.replace("_", " ")}: {h.why}</span></li>)}
            </ol>
            {m.metrics.release_checks && (
              <ul className="checks">
                {m.metrics.release_checks.map((c) => <li key={c.check} className={c.ok ? "ok" : "bad"}><span>{c.check}</span><span className="mono">{c.detail}</span></li>)}
              </ul>
            )}
          </li>
        ))}
      </ol>
      <h3>Serving cost of the student</h3>
      <table className="opt">
        <thead><tr><th>Build</th><th className="num">Size</th><th className="num">Entity F1</th><th className="num">Audience accuracy</th><th className="num">Same audience as float32</th></tr></thead>
        <tbody>
          {builds.map((b) => {
            const v = o[b]!;
            return (
              <tr key={b}>
                <td><code>{b}</code></td><td className="num">{Math.round(v.bytes! / 1024)} KB</td><td className="num">{pct(v.f1!)}</td>
                <td className="num">{pct(v.audience_accuracy!)}</td><td className="num">{v.same_audience_as_float32 == null ? "—" : pct(v.same_audience_as_float32)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}

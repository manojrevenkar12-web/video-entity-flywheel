import { useEffect, useState } from "react";
import { Inspector } from "./features/inspector/Inspector";
import { Models } from "./features/models/Models";
import { Overview } from "./features/overview/Overview";
import { Production } from "./features/production/Production";
import { type ClaimRow, type Load, type Results, useJson } from "./shared/data";
import { Segmented, Skeleton, StateMessage } from "./shared/ui";
import "./app.css";

type Split = "dev" | "heldout";
type View = "overview" | "production" | "models" | "inspector";
const VIEWS: { value: View; label: string; hint: string }[] = [
  { value: "overview", label: "Overview", hint: "Every design on the same videos" },
  { value: "production", label: "Production", hint: "Thirty days, gates and incidents" },
  { value: "models", label: "Models", hint: "Registry, release checks, serving cost" },
  { value: "inspector", label: "Inspector", hint: "One video, every decision" },
];

export function App({ base = "./data" }: { base?: string }) {
  const dev = useJson<Results>(`${base}/dev.json`);
  const held = useJson<Results>(`${base}/heldout.json`);
  const cDev = useJson<ClaimRow[]>(`${base}/claims-dev.json`);
  const cHeld = useJson<ClaimRow[]>(`${base}/claims-heldout.json`);
  const [split, setSplit] = useState<Split>("dev");
  const [view, setView] = useState<View>("overview");
  useEffect(() => { if (held.state === "ready") setSplit("heldout"); }, [held.state]);
  const cur: Load<Results> = split === "dev" ? dev : held;
  const claims = split === "dev" ? cDev : cHeld;
  return (
    <div className="shell">
      <aside className="side">
        <p className="brand">Made-for-kids flywheel</p>
        <p className="brand-sub">Review desk for entity and audience labels</p>
        <nav aria-label="Views">
          {VIEWS.map((v) => (
            <button key={v.value} aria-current={view === v.value ? "page" : undefined} className={view === v.value ? "on" : ""} onClick={() => setView(v.value)}>
              <span>{v.label}</span><small>{v.hint}</small>
            </button>
          ))}
        </nav>
        <Segmented label="Channels" value={split} onChange={setSplit} options={[
          { value: "dev", label: "Dev" },
          { value: "heldout", label: "Held-out", disabled: held.state !== "ready" },
        ]} />
      </aside>
      <main className="main">
        {cur.state === "loading" && <Skeleton />}
        {cur.state === "error" && (
          <StateMessage kind="error" title="The results could not be loaded.">
            <p>{cur.message}. Run <code>vef dev</code> in the repository, then <code>npm run sync</code> here.</p>
          </StateMessage>
        )}
        {cur.state === "empty" && (
          <StateMessage kind="empty" title={split === "dev" ? "No results yet." : "The held-out channels have not been run."}>
            <p>{split === "dev" ? <>Run <code>vef dev</code>, then <code>npm run sync</code>.</> : "They run once, after the claims are committed."}</p>
          </StateMessage>
        )}
        {cur.state === "ready" && view === "overview" && <Overview res={cur.data} claims={claims.state === "ready" ? claims.data : undefined} />}
        {cur.state === "ready" && view === "production" && <Production res={cur.data} />}
        {cur.state === "ready" && view === "models" && <Models res={cur.data} />}
        {cur.state === "ready" && view === "inspector" && <Inspector examples={cur.data.static.examples} />}
        <footer className="foot">Simulated platform and simulated LLM with known truth. The numbers describe the simulation; the pipeline is real code.</footer>
      </main>
    </div>
  );
}

import type { ReactNode } from "react";
import "./ui.css";

export function Segmented<T extends string>({ label, value, options, onChange }:
  { label: string; value: T; options: { value: T; label: string; disabled?: boolean }[]; onChange: (v: T) => void }) {
  return (
    <div className="segmented" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} role="radio" aria-checked={o.value === value} disabled={o.disabled}
          className={o.value === value ? "on" : ""} onClick={() => onChange(o.value)}>{o.label}</button>
      ))}
    </div>
  );
}

export function StateMessage({ kind, title, children }: { kind: "error" | "empty"; title: string; children?: ReactNode }) {
  return (
    <div className={`state state-${kind}`} role={kind === "error" ? "alert" : "status"}>
      <p className="state-title">{title}</p>
      {children && <div className="state-body">{children}</div>}
    </div>
  );
}

export function Skeleton({ rows = 6 }: { rows?: number }) {
  return <div aria-busy="true" aria-label="Loading results">{Array.from({ length: rows }, (_, i) => <div key={i} className="skeleton-row" />)}</div>;
}

export function Audience({ value }: { value: string }) {
  const label: Record<string, string> = { kids: "Made for kids", general: "General", mature: "Mature" };
  return <span className={`aud aud-${value}`}>{label[value] ?? value}</span>;
}

export function Verdict({ ok, yes = "Holds", no = "Fails" }: { ok: boolean; yes?: string; no?: string }) {
  return <span className={ok ? "verdict ok" : "verdict bad"}>{ok ? yes : no}</span>;
}

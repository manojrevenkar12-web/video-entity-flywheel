import { fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

const results = join(__dirname, "..", "..", "results");
const dev = JSON.parse(readFileSync(join(results, "dev.json"), "utf8"));
const claims = JSON.parse(readFileSync(join(results, "claims-dev.json"), "utf8"));

function serve(files: Record<string, unknown>, fail = false) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (fail) return new Response("boom", { status: 500 });
    const name = url.split("/").pop()!;
    return name in files ? new Response(JSON.stringify(files[name]), { status: 200 }) : new Response("", { status: 404 });
  }));
}
afterEach(() => vi.unstubAllGlobals());

describe("review desk", () => {
  it("loads, then shows the headline and every design", async () => {
    serve({ "dev.json": dev, "claims-dev.json": claims });
    render(<App base="/data" />);
    expect(screen.getByLabelText("Loading results")).toBeTruthy();
    expect(await screen.findByText(/made for children but marked otherwise/)).toBeTruthy();
    expect(screen.getAllByRole("row").length).toBe(7);
    expect(screen.getByText(new RegExp(`${claims.length} of ${claims.length} hold`))).toBeTruthy();
  });

  it("keeps held-out disabled until it exists, and explains errors", async () => {
    serve({ "dev.json": dev });
    const { unmount } = render(<App base="/data" />);
    await screen.findByText(/made for children/);
    expect((screen.getByRole("radio", { name: "Held-out" }) as HTMLButtonElement).disabled).toBe(true);
    unmount();
    serve({}, true);
    render(<App base="/data" />);
    expect(within(await screen.findByRole("alert")).getByText(/vef dev/)).toBeTruthy();
  });

  it("shows an empty state before any study has run", async () => {
    serve({});
    render(<App base="/data" />);
    expect(await screen.findByText("No results yet.")).toBeTruthy();
  });

  it("production: selecting an incident day shows what the gates said", async () => {
    serve({ "dev.json": dev });
    render(<App base="/data" />);
    await screen.findByText(/made for children/);
    fireEvent.click(screen.getByRole("button", { name: /Production/ }));
    const held = dev.stream.gated.days.find((d: { gate: string }) => d.gate === "quarantine");
    fireEvent.click(within(screen.getByRole("listbox", { name: /With checks/ })).getAllByRole("option")[held.day - 1]!);
    expect(await screen.findByText(`Day ${held.day}: ${held.incidents.join(", ").replace(/_/g, " ")}`)).toBeTruthy();
    expect(screen.getByText(held.gate_reasons[0])).toBeTruthy();
  });

  it("models: blocked and rolled-back students say why", async () => {
    serve({ "dev.json": dev });
    render(<App base="/data" />);
    await screen.findByText(/made for children/);
    fireEvent.click(screen.getByRole("button", { name: /Models/ }));
    expect(await screen.findByText("Blocked")).toBeTruthy();
    expect(screen.getByText("Rolled back")).toBeTruthy();
  });

  it("inspector: switching design changes the decision shown", async () => {
    serve({ "dev.json": dev });
    render(<App base="/data" />);
    await screen.findByText(/made for children/);
    fireEvent.click(screen.getByRole("button", { name: /Inspector/ }));
    const ex = dev.static.examples[0];
    fireEvent.click(await screen.findByRole("radio", { name: "Keyword rules + alias lookup" }));
    const want = ex.designs.status_quo.entities.join(", ") || "none";
    expect(screen.getByText(`Entities: ${want}`)).toBeTruthy();
  });
});

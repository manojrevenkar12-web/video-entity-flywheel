// Copies the study's results into public/data. Generated; never edit public/data by hand.
import { copyFileSync, existsSync, mkdirSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const results = join(here, "..", "..", "results");
const out = join(here, "..", "public", "data");
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
for (const f of ["dev.json", "heldout.json", "claims-dev.json", "claims-heldout.json"]) {
  if (existsSync(join(results, f))) copyFileSync(join(results, f), join(out, f));
}
console.log("public/data synced from results/");

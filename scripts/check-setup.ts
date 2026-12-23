import { config } from "dotenv";
import { existsSync, readdirSync } from "node:fs";
import path from "node:path";

config({ path: ".env.local" });

let failures = 0;
const ok = (msg: string) => console.log(`  [OK] ${msg}`);
const warn = (msg: string) => console.log(`  [INFO] ${msg}`);
const bad = (msg: string, fix: string) => {
  console.log(`  [FAIL] ${msg}\n         -> ${fix}`);
  failures++;
};

async function main() {
  const root = process.cwd();
  const engineUrl = (process.env.ENGINE_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

  console.log("\n1. Runtime & Environment");
  const major = Number(process.versions.node.split(".")[0]);
  if (major >= 20) {
    ok(`Node.js v${process.versions.node}`);
  } else {
    bad(`Node.js v${process.versions.node} < 20`, "Install Node.js 20+");
  }
  ok(`ENGINE_API_URL = ${engineUrl}`);

  console.log("\n2. Fixtures & Policy Files");
  const requiredPaths = [
    "data/tariffs/sample_residential_placeholder.json",
    "data/tariffs/sample_commercial_tod_placeholder.json",
    "data/policies/solar_subsidy_sample.json",
    "data/fixtures/sample_meter_7d_15min.csv",
  ];
  for (const rel of requiredPaths) {
    const abs = path.join(root, rel);
    if (existsSync(abs)) {
      ok(rel);
    } else {
      bad(`Missing ${rel}`, "Copy fixture from data/ source");
    }
  }

  console.log("\n3. PII Hygiene (data/ directory)");
  const dataDir = path.join(root, "data");
  const suspicious = existsSync(dataDir)
    ? readdirSync(dataDir).filter((f) => /\.(csv|xlsx|xls)$/i.test(f))
    : [];
  if (suspicious.length === 0) {
    ok("No raw user CSV/Excel files staged in data/ root");
  } else {
    warn(`Found file(s) in data/ root: ${suspicious.join(", ")} (verify no PII before committing)`);
  }

  console.log("\n4. Python FastAPI Engine & SQLite WAL");
  try {
    const res = await fetch(`${engineUrl}/api/v1/health`, { signal: AbortSignal.timeout(4000) });
    if (!res.ok) {
      bad(`GET ${engineUrl}/api/v1/health returned HTTP ${res.status}`, "Check uvicorn logs");
    } else {
      const health = (await res.json()) as {
        status?: string;
        engine_version?: string;
        db_journal_mode?: string;
        tariff_count?: number;
      };
      ok(`Engine status: ${health.status ?? "ok"} (v${health.engine_version ?? "?"})`);
      if (String(health.db_journal_mode ?? "").toLowerCase() === "wal") {
        ok(`SQLite journal mode: ${health.db_journal_mode}`);
      } else {
        warn(`SQLite journal mode: ${health.db_journal_mode ?? "unknown"} (expected wal)`);
      }
      if ((health.tariff_count ?? 0) > 0) {
        ok(`Tariff packs loaded: ${health.tariff_count}`);
      } else {
        bad("No tariff packs loaded", "Run npm run db:seed");
      }
    }
  } catch (err) {
    bad(
      `FastAPI engine unreachable at ${engineUrl}: ${err instanceof Error ? err.message : String(err)}`,
      "Start uvicorn: cd services/engine; .\\.venv\\Scripts\\uvicorn.exe gridpilot_engine.api:app --port 8000"
    );
  }

  console.log("\n5. Optional AI Advisory (GEMINI_API_KEY)");
  if (process.env.GEMINI_API_KEY && process.env.GEMINI_API_KEY.trim().length > 0) {
    ok(`GEMINI_API_KEY set (model: ${process.env.GEMINI_MODEL ?? "gemini-2.5-flash"})`);
  } else {
    warn("GEMINI_API_KEY not set — offline deterministic templates (OFFLINE_TEMPLATE) will be used");
  }

  console.log(failures ? `\n${failures} check(s) failed.\n` : "\nAll checks passed.\n");
  process.exitCode = failures ? 1 : 0;
}

main();

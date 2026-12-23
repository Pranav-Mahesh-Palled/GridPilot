import { config } from "dotenv";

config({ path: ".env.local" });

async function main() {
  const engineUrl = (process.env.ENGINE_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
  console.log(`Seeding GridPilot via POST ${engineUrl}/api/v1/demo/load ...`);

  const res = await fetch(`${engineUrl}/api/v1/demo/load`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal: AbortSignal.timeout(15000),
  });

  if (!res.ok) {
    const body = await res.text();
    console.error(`Seed failed (HTTP ${res.status}): ${body}`);
    process.exit(1);
  }

  const data = (await res.json()) as {
    pack_id: string;
    pack_hash: string;
    dropped_pii_columns: string[];
    row_count: number;
    sample_total_kwh_7d: number;
    isPlaceholderSample: boolean;
  };

  console.log("\nSeed complete:");
  console.log(`  pack_id:             ${data.pack_id}`);
  console.log(`  pack_hash:           ${data.pack_hash}`);
  console.log(`  rows_ingested:       ${data.row_count}`);
  console.log(`  sample_total_kwh_7d: ${data.sample_total_kwh_7d}`);
  console.log(`  dropped_pii_columns: ${data.dropped_pii_columns.length ? data.dropped_pii_columns.join(", ") : "(none)"}`);
  console.log(`  isPlaceholderSample: ${data.isPlaceholderSample}\n`);
}

main().catch((err) => {
  console.error(`Seed error: ${err instanceof Error ? err.message : String(err)}`);
  process.exit(1);
});

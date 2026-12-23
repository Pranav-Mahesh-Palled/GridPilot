import { proxyEngineJson } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function POST() {
  return proxyEngineJson("/api/v1/demo/load", { method: "POST", timeoutMs: 25000 });
}

import { proxyEngineJson } from "@/lib/http";

export const dynamic = "force-dynamic";

export async function GET() {
  return proxyEngineJson("/api/v1/tariffs", { method: "GET" });
}

import { proxyEngineJson } from "@/lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function GET() {
  return proxyEngineJson("/api/v1/policies/subsidy", { method: "GET" });
}

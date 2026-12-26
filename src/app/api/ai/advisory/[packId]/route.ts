import { proxyEngineJson } from "@/lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function GET(
  _request: Request,
  context: { params: Promise<{ packId: string }> }
) {
  const { packId } = await context.params;
  return proxyEngineJson(`/api/v1/advisory/briefs/${encodeURIComponent(packId)}`, { method: "GET" });
}

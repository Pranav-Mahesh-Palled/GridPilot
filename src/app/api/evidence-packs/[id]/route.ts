import { proxyEngineJson } from "@/lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function GET(
  _request: Request,
  context: { params: Promise<{ id: string }> }
) {
  const { id } = await context.params;
  return proxyEngineJson(`/api/v1/evidence-packs/${encodeURIComponent(id)}`, { method: "GET" });
}

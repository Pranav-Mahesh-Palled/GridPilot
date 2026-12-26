import { proxyEngineJson } from "@/lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function GET() {
  return proxyEngineJson("/api/v1/evidence-packs", { method: "GET" });
}

export async function POST(request: Request) {
  const body = await request.text();
  return proxyEngineJson("/api/v1/evidence-packs", {
    method: "POST",
    body: body || "{}",
  });
}

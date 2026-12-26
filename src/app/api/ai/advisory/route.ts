import { NextResponse } from "next/server";
import { proxyEngineJson } from "@/lib/http";
import { AdvisoryBriefRequestSchema } from "@/lib/schemas";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function POST(request: Request) {
  const raw = await request.json().catch(() => null);
  const parsed = AdvisoryBriefRequestSchema.safeParse(raw);
  if (!parsed.success) {
    return NextResponse.json({ error: "invalid_request", issues: parsed.error.issues }, { status: 400 });
  }
  return proxyEngineJson("/api/v1/advisory/brief", {
    method: "POST",
    body: JSON.stringify(parsed.data),
    timeoutMs: 55000,
  });
}

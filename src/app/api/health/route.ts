import { NextResponse } from "next/server";
import { getEngineApiUrl, isGeminiConfigured } from "@/lib/config";
import type { EngineHealth } from "@/lib/types";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function GET() {
  const engineUrl = getEngineApiUrl();
  try {
    const res = await fetch(`${engineUrl}/api/v1/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(55000),
    });
    if (!res.ok) {
      return NextResponse.json(
        {
          status: "degraded",
          engine_reachable: false,
          engine_status: res.status,
          gemini_configured: isGeminiConfigured(),
        },
        { status: 502 }
      );
    }
    const health = (await res.json()) as EngineHealth;
    return NextResponse.json({
      ...health,
      engine_reachable: true,
      gemini_configured: isGeminiConfigured(),
    });
  } catch (err) {
    return NextResponse.json(
      {
        status: "offline",
        engine_reachable: false,
        engine_url: engineUrl,
        gemini_configured: isGeminiConfigured(),
        detail: err instanceof Error ? err.message : String(err),
      },
      { status: 502 }
    );
  }
}

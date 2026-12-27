import { NextResponse } from "next/server";
import { getEngineApiUrl } from "@/lib/config";
import { formatUpstreamError } from "@/lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function GET(
  request: Request,
  context: { params: Promise<{ id: string }> }
) {
  const { id } = await context.params;
  const { searchParams } = new URL(request.url);
  const format = searchParams.get("format") === "md" ? "md" : "html";
  const lang = searchParams.get("lang") ?? "en";

  const url = `${getEngineApiUrl()}/api/v1/evidence-packs/${encodeURIComponent(id)}/export?format=${encodeURIComponent(format)}&lang=${encodeURIComponent(lang)}`;
  try {
    const res = await fetch(url, {
      method: "GET",
      cache: "no-store",
      signal: AbortSignal.timeout(55000),
    });

    if (!res.ok) {
      const contentType = res.headers.get("content-type") ?? "text/plain";
      const errText = await res.text();
      return NextResponse.json(formatUpstreamError(res.status, contentType, errText), {
        status: res.status,
      });
    }

    const contentType =
      res.headers.get("content-type") ??
      (format === "md" ? "text/markdown; charset=utf-8" : "text/html; charset=utf-8");
    const disposition =
      res.headers.get("content-disposition") ??
      `attachment; filename="gridpilot-${id}-${lang}.${format}"`;

    return new NextResponse(res.body, {
      status: 200,
      headers: {
        "Content-Type": contentType,
        "Content-Disposition": disposition,
        "Cache-Control": "no-store",
      },
    });
  } catch (err) {
    return NextResponse.json(
      { error: "engine_unreachable", detail: err instanceof Error ? err.message : String(err) },
      { status: 502 }
    );
  }
}

import { NextResponse } from "next/server";
import { getEngineApiUrl } from "@/lib/config";
import { formatUpstreamError } from "@/lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function POST(request: Request) {
  const url = `${getEngineApiUrl()}/api/v1/meter/analyze`;
  try {
    const incoming = await request.formData();
    const outgoing = new FormData();
    for (const [key, value] of incoming.entries()) {
      outgoing.append(key, value);
    }

    const res = await fetch(url, {
      method: "POST",
      body: outgoing,
      cache: "no-store",
      signal: AbortSignal.timeout(55000),
    });

    const contentType = res.headers.get("content-type") ?? "application/json";
    const bodyText = await res.text();
    if (!res.ok) {
      return NextResponse.json(formatUpstreamError(res.status, contentType, bodyText), {
        status: res.status,
      });
    }
    if (contentType.includes("application/json")) {
      try {
        return NextResponse.json(JSON.parse(bodyText), { status: res.status });
      } catch {
        return NextResponse.json(formatUpstreamError(502, contentType, bodyText), { status: 502 });
      }
    }
    return NextResponse.json(formatUpstreamError(502, contentType, bodyText), { status: 502 });
  } catch (err) {
    return NextResponse.json(
      { error: "meter_proxy_failed", status: 502, detail: err instanceof Error ? err.message : String(err) },
      { status: 502 }
    );
  }
}

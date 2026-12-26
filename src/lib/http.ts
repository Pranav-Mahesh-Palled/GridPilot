import { NextResponse } from "next/server";
import { getEngineApiUrl } from "./config";

export const BFF_UPSTREAM_TIMEOUT_MS = 55000;

export async function proxyEngineJson(
  path: string,
  init?: RequestInit & { timeoutMs?: number }
): Promise<NextResponse> {
  const { timeoutMs = BFF_UPSTREAM_TIMEOUT_MS, ...rest } = init ?? {};
  const url = `${getEngineApiUrl()}${path}`;
  try {
    const res = await fetch(url, {
      ...rest,
      headers: {
        "Content-Type": "application/json",
        ...(rest.headers ?? {}),
      },
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    });

    const contentType = res.headers.get("content-type") ?? "application/json";
    const text = await res.text();
    if (contentType.includes("application/json")) {
      try {
        return NextResponse.json(JSON.parse(text), { status: res.status });
      } catch {
        return new NextResponse(text, { status: res.status, headers: { "Content-Type": contentType } });
      }
    }
    return new NextResponse(text, {
      status: res.status,
      headers: { "Content-Type": contentType },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return NextResponse.json(
      { error: "engine_unreachable", detail: `FastAPI engine unreachable at ${url}: ${message}` },
      { status: 502 }
    );
  }
}

export async function fetchEngineServer<T>(path: string, timeoutMs = 5000): Promise<T | null> {
  const url = `${getEngineApiUrl()}${path}`;
  try {
    const res = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(timeoutMs) });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

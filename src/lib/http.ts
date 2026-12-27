import { NextResponse } from "next/server";
import { getEngineApiUrl } from "./config";

export const BFF_UPSTREAM_TIMEOUT_MS = 55000;

export interface SanitizedUpstreamError {
  error: string;
  status: number;
  detail: string;
}

const MAX_ERROR_DETAIL_LEN = 240;

function isHtmlOrFontBlob(text: string, contentType: string): boolean {
  const ct = contentType.toLowerCase();
  if (ct.includes("text/html")) return true;
  const lower = text.toLowerCase();
  return (
    lower.includes("<!doctype") ||
    lower.includes("<html") ||
    lower.includes("<style") ||
    lower.includes("data:font/") ||
    lower.includes("base64,")
  );
}

function truncateText(text: string, maxLen = MAX_ERROR_DETAIL_LEN): string {
  const normalized = text.replace(/\s+/g, " ").trim();
  if (normalized.length <= maxLen) return normalized;
  return `${normalized.slice(0, maxLen - 1)}…`;
}

export function formatUpstreamError(
  status: number,
  contentType: string,
  bodyText: string
): SanitizedUpstreamError {
  const isWakeStatus = status === 502 || status === 503 || status === 504;

  if (isHtmlOrFontBlob(bodyText, contentType)) {
    return {
      error: "upstream_unavailable",
      status,
      detail: isWakeStatus
        ? "Calculation engine is waking up or restarting on Render. Please wait a few seconds and retry."
        : "Calculation engine returned an unexpected error.",
    };
  }

  if (contentType.toLowerCase().includes("application/json")) {
    try {
      const parsed = JSON.parse(bodyText) as { detail?: unknown; error?: unknown };
      const rawMsg =
        typeof parsed.detail === "string"
          ? parsed.detail
          : typeof parsed.error === "string"
          ? parsed.error
          : "";
      if (rawMsg) {
        if (isHtmlOrFontBlob(rawMsg, "")) {
          return {
            error: "upstream_unavailable",
            status,
            detail: isWakeStatus
              ? "Calculation engine is waking up or restarting on Render. Please wait a few seconds and retry."
              : "Calculation engine returned an unexpected error.",
          };
        }
        return {
          error: typeof parsed.error === "string" ? parsed.error : "upstream_error",
          status,
          detail: truncateText(rawMsg),
        };
      }
    } catch {
      // Fall through to plain-text sanitization
    }
  }

  const stripped = truncateText(bodyText.replace(/<[^>]*>/g, " "));
  return {
    error: isWakeStatus ? "upstream_unavailable" : "upstream_error",
    status,
    detail:
      stripped ||
      (isWakeStatus
        ? "Calculation engine is waking up or restarting on Render. Please wait a few seconds and retry."
        : "Calculation engine returned an unexpected error."),
  };
}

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
    if (!res.ok) {
      return NextResponse.json(formatUpstreamError(res.status, contentType, text), {
        status: res.status,
      });
    }
    if (contentType.includes("application/json")) {
      try {
        return NextResponse.json(JSON.parse(text), { status: res.status });
      } catch {
        return NextResponse.json(formatUpstreamError(502, contentType, text), { status: 502 });
      }
    }
    return new NextResponse(text, {
      status: res.status,
      headers: { "Content-Type": contentType },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return NextResponse.json(
      {
        error: "engine_unreachable",
        status: 502,
        detail: truncateText(`Calculation engine is unreachable: ${message}`),
      },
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

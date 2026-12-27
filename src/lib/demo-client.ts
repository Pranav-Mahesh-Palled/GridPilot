export function isTransientStatus(status: number): boolean {
  return status === 502 || status === 503 || status === 504;
}

export function extractHttpStatus(err: unknown): number | null {
  const msg = err instanceof Error ? err.message : String(err);
  const match = msg.match(/\bAPI\s+(\d{3})\b/);
  return match ? Number(match[1]) : null;
}

export function isTransientDemoError(err: unknown): boolean {
  const status = extractHttpStatus(err);
  if (status !== null) {
    return isTransientStatus(status);
  }
  const msg = err instanceof Error ? err.message.toLowerCase() : String(err).toLowerCase();
  return (
    msg.includes("fetch") ||
    msg.includes("network") ||
    msg.includes("timeout") ||
    msg.includes("abort")
  );
}

export function isNotFoundError(err: unknown): boolean {
  return extractHttpStatus(err) === 404;
}

export function sanitizeErrorMessage(raw: string, status?: number, maxLen = 220): string {
  const lower = raw.toLowerCase();
  const looksHtml =
    lower.includes("<!doctype") ||
    lower.includes("<html") ||
    lower.includes("<style") ||
    lower.includes("data:font/") ||
    lower.includes("base64,");

  if (looksHtml) {
    return status !== undefined && isTransientStatus(status)
      ? "Calculation engine is waking up or restarting on Render. Please wait a few seconds and retry."
      : "Calculation engine returned an unexpected error.";
  }

  let candidate = raw;
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown; error?: unknown };
    if (typeof parsed.detail === "string" && parsed.detail.trim()) {
      candidate = parsed.detail;
    } else if (typeof parsed.error === "string" && parsed.error.trim()) {
      candidate = parsed.error;
    }
  } catch {
    // Plain text fallback
  }

  const cleaned = candidate.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
  if (!cleaned) {
    return status !== undefined && isTransientStatus(status)
      ? "Calculation engine is waking up or restarting on Render. Please wait a few seconds and retry."
      : "Calculation engine returned an unexpected error.";
  }
  return cleaned.length <= maxLen ? cleaned : `${cleaned.slice(0, maxLen - 1)}…`;
}

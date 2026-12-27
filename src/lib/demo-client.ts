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

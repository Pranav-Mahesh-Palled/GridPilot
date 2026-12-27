import { describe, expect, it } from "vitest";
import {
  extractHttpStatus,
  isNotFoundError,
  isTransientDemoError,
  isTransientStatus,
  sanitizeErrorMessage,
} from "./demo-client";

const RENDER_502_HTML = `<!DOCTYPE html>
<html lang="en">
<head><style>@font-face{font-family:'Roobert';src:url(data:font/woff2;base64,d09GMgABAAAA...);}</style></head>
<body><h1>502 Bad Gateway</h1></body>
</html>`;

describe("demo-client error helpers", () => {
  it("extracts HTTP status codes from API error messages", () => {
    expect(extractHttpStatus(new Error("API 502: bad gateway"))).toBe(502);
    expect(extractHttpStatus(new Error("API 404: pack not found"))).toBe(404);
    expect(extractHttpStatus(new Error("Network failure"))).toBeNull();
  });

  it("identifies transient cold-start failures for retry", () => {
    expect(isTransientStatus(502)).toBe(true);
    expect(isTransientStatus(503)).toBe(true);
    expect(isTransientStatus(504)).toBe(true);
    expect(isTransientStatus(400)).toBe(false);
    expect(isTransientDemoError(new Error("API 502: upstream waking"))).toBe(true);
    expect(isTransientDemoError(new Error("API 504: timeout"))).toBe(true);
    expect(isTransientDemoError(new Error("Failed to fetch"))).toBe(true);
    expect(isTransientDemoError(new Error("API 400: bad input"))).toBe(false);
  });

  it("identifies 404 stale pack errors for graceful recovery", () => {
    expect(isNotFoundError(new Error("API 404: EvidencePack not found"))).toBe(true);
    expect(isNotFoundError(new Error("API 500: server error"))).toBe(false);
  });

  it("sanitizes HTML 502 font blobs and caps long text cleanly", () => {
    const clean = sanitizeErrorMessage(RENDER_502_HTML, 502);
    expect(clean).not.toMatch(/<!DOCTYPE|<html|<style|base64,|data:font/i);
    expect(clean).toContain("waking up or restarting on Render");

    const jsonErr = sanitizeErrorMessage(JSON.stringify({ detail: "Tariff pack missing" }), 404);
    expect(jsonErr).toBe("Tariff pack missing");

    const longPlain = "x".repeat(400);
    expect(sanitizeErrorMessage(longPlain, 500, 100).length).toBeLessThanOrEqual(100);
  });
});

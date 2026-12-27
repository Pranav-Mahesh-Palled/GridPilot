import { describe, expect, it } from "vitest";
import { formatUpstreamError } from "./http";

const RENDER_502_HTML = `<!DOCTYPE html>
<html lang="en">
<head><style>@font-face{font-family:'Neue Montreal';src:url(data:font/woff2;base64,AAEAAAARAQAABAAQRFNJRw==);}</style></head>
<body><h1>502 Bad Gateway</h1><p>Render waking up</p></body>
</html>`;

describe("formatUpstreamError", () => {
  it("replaces HTML 502 font error pages with safe JSON", () => {
    const out = formatUpstreamError(502, "text/html; charset=utf-8", RENDER_502_HTML);
    expect(out.error).toBe("upstream_unavailable");
    expect(out.status).toBe(502);
    expect(out.detail).toContain("waking up or restarting on Render");
    expect(out.detail).not.toMatch(/<!DOCTYPE|<html|<style|base64,|data:font/i);
  });

  it("preserves clean JSON detail messages and truncates very long text", () => {
    const json = formatUpstreamError(404, "application/json", JSON.stringify({ detail: "Pack not found" }));
    expect(json).toEqual({ error: "upstream_error", status: 404, detail: "Pack not found" });

    const longText = formatUpstreamError(500, "text/plain", `<b>${"a".repeat(400)}</b>`);
    expect(longText.detail).not.toContain("<b>");
    expect(longText.detail.length).toBeLessThanOrEqual(240);
  });
});

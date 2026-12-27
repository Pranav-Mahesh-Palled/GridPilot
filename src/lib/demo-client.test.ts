import { describe, expect, it } from "vitest";
import {
  extractHttpStatus,
  isNotFoundError,
  isTransientDemoError,
  isTransientStatus,
} from "./demo-client";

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
});

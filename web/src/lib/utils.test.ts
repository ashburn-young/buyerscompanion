import { describe, it, expect, beforeEach, vi } from "vitest";
import { fmt, fmtCurrency, fmtPct, cn } from "./utils";

describe("formatters", () => {
  it("fmt formats integer with thousands separator", () => {
    expect(fmt(1234567)).toBe("1,234,567");
  });

  it("fmtCurrency prefixes with $ and rounds", () => {
    expect(fmtCurrency(1234.56)).toBe("$1,235");
  });

  it("fmtPct treats <=1 as fraction and >1 as already-percent", () => {
    expect(fmtPct(0.425)).toBe("42.5%");
    expect(fmtPct(42.5)).toBe("42.5%");
  });

  it("cn merges tailwind classes and resolves conflicts", () => {
    const out = cn("p-2", "p-4", "text-red-500");
    expect(out).toContain("p-4");
    expect(out).not.toContain("p-2");
    expect(out).toContain("text-red-500");
  });
});

describe("getApiBase (via API_BASE export)", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("returns /api on server side (no window)", async () => {
    // @ts-expect-error - simulate SSR
    delete (globalThis as any).window;
    const mod = await import("./utils");
    expect(mod.API_BASE).toBe("/api");
  });

  it("uses :8788 only when on localhost:3000 dev server", async () => {
    (globalThis as any).window = {
      location: { hostname: "localhost", port: "3000", origin: "http://localhost:3000" },
    };
    const mod = await import("./utils");
    expect(mod.API_BASE).toBe("http://localhost:8788/api");
  });

  it("uses same-origin when hostname is 127.0.0.1 (not dev server)", async () => {
    (globalThis as any).window = {
      location: { hostname: "127.0.0.1", port: "", origin: "http://127.0.0.1" },
    };
    const mod = await import("./utils");
    expect(mod.API_BASE).toBe("http://127.0.0.1/api");
  });

  it("uses same-origin in production", async () => {
    (globalThis as any).window = {
      location: { hostname: "buyercomp.azurewebsites.net", port: "", origin: "https://buyercomp.azurewebsites.net" },
    };
    const mod = await import("./utils");
    expect(mod.API_BASE).toBe("https://buyercomp.azurewebsites.net/api");
  });
});

import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function fmt(n: number): string {
  return n.toLocaleString("en-US", { maximumFractionDigits: 0 });
}

export function fmtCurrency(n: number): string {
  return "$" + n.toLocaleString("en-US", { maximumFractionDigits: 0 });
}

export function fmtPct(n: number): string {
  const v = n <= 1 ? n * 100 : n;
  return v.toFixed(1) + "%";
}

function getApiBase(): string {
  if (typeof window === "undefined") return "/api";

  // Allow override via build-time env (e.g. previews, Teams webview)
  const override = (process.env.NEXT_PUBLIC_API_BASE || "").trim();
  if (override) return override.replace(/\/$/, "");

  // Local Next.js dev server only (npm run dev on :3000). Everything else
  // (127.0.0.1, internal hostnames, prod) is treated as same-origin.
  const h = window.location.hostname;
  const isLocalDev =
    (h === "localhost" || h === "127.0.0.1") && window.location.port === "3000";
  if (isLocalDev) return "http://localhost:8788/api";

  return window.location.origin + "/api";
}

export const API_BASE = getApiBase();

export async function api<T = unknown>(
  path: string,
  opts?: RequestInit
): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 300000); // 5 min timeout

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
      ...opts,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: res.statusText }));
      throw new Error(err.error || err.detail || res.statusText);
    }
    return res.json();
  } finally {
    clearTimeout(timeout);
  }
}

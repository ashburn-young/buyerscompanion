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
  // In production the API serves the static files, so same origin
  if (window.location.hostname !== "localhost") {
    return window.location.origin + "/api";
  }
  // Local dev: API runs on port 8788
  return "http://localhost:8788/api";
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

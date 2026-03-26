"use client";

import { cn } from "@/lib/utils";
import { type ReactNode } from "react";

/* ─── Card ──────────────────────────────────────────────── */
export function Card({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "rounded-xl border border-[var(--color-border)] bg-white p-5 shadow-sm",
        className
      )}
    >
      {children}
    </div>
  );
}

/* ─── Metric Card ───────────────────────────────────────── */
export function MetricCard({
  label,
  value,
  delta,
  accent = "blue",
  icon,
}: {
  label: string;
  value: string | number;
  delta?: string;
  accent?: "blue" | "green" | "amber" | "red" | "purple" | "cyan";
  icon?: ReactNode;
}) {
  const accentColors = {
    blue: "border-l-indigo-600 from-indigo-50",
    green: "border-l-teal-600 from-teal-50",
    amber: "border-l-amber-500 from-amber-50",
    red: "border-l-red-500 from-red-50",
    purple: "border-l-indigo-600 from-indigo-50",
    cyan: "border-l-teal-600 from-teal-50",
  };

  return (
    <div
      className={cn(
        "group relative overflow-hidden rounded-xl border border-[var(--color-border)] bg-gradient-to-br to-white p-5 border-l-4 transition-all duration-300 hover:scale-[1.02] hover:shadow-md",
        accentColors[accent]
      )}
    >
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-[var(--color-text-muted)]">
            {label}
          </p>
          <p className="mt-1 text-3xl font-extrabold tracking-tight text-[var(--color-text)]">
            {value}
          </p>
          {delta && (
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
              {delta}
            </p>
          )}
        </div>
        {icon && (
          <div className="text-[var(--color-text-muted)] opacity-50 group-hover:opacity-100 transition-opacity">
            {icon}
          </div>
        )}
      </div>
    </div>
  );
}

/* ─── Badge ─────────────────────────────────────────────── */
export function Badge({
  children,
  variant = "default",
}: {
  children: ReactNode;
  variant?: "default" | "chase" | "rtv" | "markdown" | "a" | "b" | "c";
}) {
  const styles = {
    default: "bg-gray-100 text-gray-600",
    chase: "bg-teal-50 text-teal-700 ring-1 ring-teal-200",
    rtv: "bg-amber-50 text-amber-700 ring-1 ring-amber-200",
    markdown: "bg-red-50 text-red-700 ring-1 ring-red-200",
    a: "bg-teal-50 text-teal-700 font-bold",
    b: "bg-indigo-50 text-indigo-700 font-bold",
    c: "bg-gray-100 text-gray-500 font-bold",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold",
        styles[variant]
      )}
    >
      {children}
    </span>
  );
}

/* ─── Button ────────────────────────────────────────────── */
export function Button({
  children,
  onClick,
  variant = "primary",
  size = "md",
  loading = false,
  disabled = false,
  className,
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "secondary" | "ghost" | "success" | "danger";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
  disabled?: boolean;
  className?: string;
}) {
  const variants = {
    primary:
      "bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm",
    secondary:
      "bg-white hover:bg-gray-50 text-[var(--color-text)] border border-[var(--color-border)]",
    ghost: "hover:bg-gray-100 text-[var(--color-text-secondary)]",
    success:
      "bg-teal-600 hover:bg-teal-700 text-white shadow-sm",
    danger:
      "bg-red-600 hover:bg-red-700 text-white shadow-sm",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs",
    md: "px-4 py-2 text-sm",
    lg: "px-6 py-3 text-base",
  };

  return (
    <button
      onClick={onClick}
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg font-semibold transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed",
        variants[variant],
        sizes[size],
        className
      )}
    >
      {loading && (
        <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
            fill="none"
          />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
          />
        </svg>
      )}
      {children}
    </button>
  );
}

/* ─── Tabs ──────────────────────────────────────────────── */
export function Tabs({
  tabs,
  active,
  onChange,
}: {
  tabs: { id: string; label: string; icon?: ReactNode }[];
  active: string;
  onChange: (id: string) => void;
}) {
  return (
    <div className="flex gap-1 rounded-xl bg-[var(--color-surface)] p-1 border border-[var(--color-border)]">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          onClick={() => onChange(tab.id)}
          className={cn(
            "flex items-center gap-2 rounded-lg px-4 py-2.5 text-sm font-medium transition-all duration-200",
            active === tab.id
              ? "bg-indigo-600 text-white shadow-sm"
              : "text-[var(--color-text-muted)] hover:text-[var(--color-text)] hover:bg-gray-100"
          )}
        >
          {tab.icon}
          {tab.label}
        </button>
      ))}
    </div>
  );
}

/* ─── Data Table ────────────────────────────────────────── */
export function DataTable({
  columns,
  data,
  rowClass,
}: {
  columns: { key: string; label: string; render?: (val: unknown, row: Record<string, unknown>) => ReactNode }[];
  data: Record<string, unknown>[];
  rowClass?: (row: Record<string, unknown>) => string;
}) {
  return (
    <div className="overflow-auto rounded-xl border border-[var(--color-border)]">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-[var(--color-border)] bg-[var(--color-surface)]">
            {columns.map((col) => (
              <th
                key={col.key}
                className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--color-text-muted)]"
              >
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--color-border)]">
          {data.map((row, i) => (
            <tr
              key={i}
              className={cn(
                "transition-colors hover:bg-gray-50",
                rowClass?.(row)
              )}
            >
              {columns.map((col) => (
                <td key={col.key} className="px-4 py-3 text-[var(--color-text-secondary)]">
                  {col.render
                    ? col.render(row[col.key], row)
                    : String(row[col.key] ?? "")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* ─── Progress Bar ──────────────────────────────────────── */
export function Progress({
  value,
  label,
}: {
  value: number;
  label?: string;
}) {
  return (
    <div className="space-y-1.5">
      {label && (
        <div className="flex justify-between text-sm">
          <span className="text-[var(--color-text-secondary)]">{label}</span>
          <span className="font-semibold text-[var(--color-text)]">{value}%</span>
        </div>
      )}
      <div className="h-2 w-full overflow-hidden rounded-full bg-gray-200">
        <div
          className="h-full rounded-full bg-gradient-to-r from-indigo-600 to-teal-500 transition-all duration-700 ease-out"
          style={{ width: `${value}%` }}
        />
      </div>
    </div>
  );
}

/* ─── Select ────────────────────────────────────────────── */
export function Select({
  value,
  onChange,
  options,
  placeholder,
}: {
  value: string;
  onChange: (v: string) => void;
  options: { value: string; label: string }[];
  placeholder?: string;
}) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="rounded-lg border border-[var(--color-border)] bg-white px-3 py-2 text-sm text-[var(--color-text)] outline-none focus:ring-2 focus:ring-indigo-500/30 transition-all"
    >
      {placeholder && <option value="">{placeholder}</option>}
      {options.map((o) => (
        <option key={o.value} value={o.value}>
          {o.label}
        </option>
      ))}
    </select>
  );
}

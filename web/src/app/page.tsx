"use client";

import { useState, useRef, useEffect } from "react";
import {
  BarChart3,
  Rocket,
  Package,
  ClipboardList,
  Mail,
  MessageCircle,
  Play,
  Download,
  ShoppingBag,
  TrendingUp,
  AlertTriangle,
  Tag,
  Send,
  Check,
  X,
  Sparkles,
  ArrowRight,
  Zap,
  Target,
  DollarSign,
  RotateCcw,
  Settings,
  Upload,
  Sliders,
  Info,
  Boxes,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  ScatterChart,
  Scatter,
  Treemap,
  Legend,
} from "recharts";
import {
  Card,
  MetricCard,
  Badge,
  Button,
  Tabs,
  DataTable,
  Progress,
  Select,
} from "@/components/ui";
import { api, API_BASE, fmt, fmtCurrency, fmtPct, cn } from "@/lib/utils";

/* ─── Types ─────────────────────────────────────────────── */
interface PipelineResult {
  timestamp: string;
  summary: {
    total_skus: number;
    subcategories: number;
    total_revenue: number;
    avg_gm: number;
    chase_skus: number;
    rtv_skus: number;
    md_skus: number;
    total_chase_units: number;
    total_oh_units: number;
    total_it_units: number;
    total_oh_dollars: number;
    total_it_dollars: number;
  };
  ranked: Record<string, unknown>[];
  chase: Record<string, unknown>[];
  rtv_md: Record<string, unknown>[];
  rollup: Record<string, unknown>[];
  emails: { recipient_type: string; recipient_name: string; subject: string; body: string }[];
  subcat_sales: Record<string, unknown>[];
  category_revenue: Record<string, unknown>[];
  inventory: Record<string, unknown>[];
  action_sheet_path: string;
}

/* ─── Color constants ───────────────────────────────────── */
const COLORS = {
  green: "#0d9488",
  blue: "#4f46e5",
  amber: "#d97706",
  red: "#dc2626",
  purple: "#4f46e5",
  cyan: "#0d9488",
  slate: "#64748b",
};

const PIE_COLORS = [COLORS.green, COLORS.blue, COLORS.slate];

/* ─── Chart tooltip ─────────────────────────────────────── */
function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: Record<string, unknown>[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-gray-200 bg-white px-3 py-2 shadow-lg">
      <p className="text-xs font-semibold text-gray-700">{label}</p>
      {payload.map((p: Record<string, unknown>, i: number) => (
        <p key={i} className="text-sm" style={{ color: p.color as string }}>
          {String(p.name)}: {typeof p.value === "number" ? fmt(p.value) : String(p.value)}
        </p>
      ))}
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* MAIN PAGE                                                 */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
export default function Home() {
  const [data, setData] = useState<PipelineResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [subcatFilter, setSubcatFilter] = useState("");
  const [emailStates, setEmailStates] = useState<string[]>([]);
  const [chatMessages, setChatMessages] = useState<{ role: string; content: string }[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [topN, setTopN] = useState(5);
  const [bottomN, setBottomN] = useState(5);
  const [wosThreshold, setWosThreshold] = useState(20);
  const [chaseWeeks, setChaseWeeks] = useState(4);
  const [uploadedPath, setUploadedPath] = useState<string | null>(null);
  const [uploadedName, setUploadedName] = useState<string | null>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatMessages]);

  /* ── Run pipeline ──────────────────────────────────────── */
  async function runPipeline() {
    setLoading(true);
    setProgress(0);
    setError(null);

    const steps = [10, 25, 40, 55, 70, 85, 95, 100];
    const interval = setInterval(() => {
      setProgress((p) => {
        const next = steps.find((s) => s > p);
        return next ?? p;
      });
    }, 800);

    try {
      const result = await api<PipelineResult>("/run", {
        method: "POST",
        body: JSON.stringify({
          workbook_path: uploadedPath || undefined,
          top_n: topN,
          bottom_n: bottomN,
          wos_rtv_threshold: wosThreshold,
          chase_weeks: chaseWeeks,
        }),
      });
      setData(result);
      setEmailStates(result.emails.map(() => "pending"));
    } catch (err) {
      console.error(err);
      setError(err instanceof Error ? err.message : "Pipeline failed. Check that the API server is running on port 8788.");
    } finally {
      clearInterval(interval);
      setProgress(100);
      setTimeout(() => setLoading(false), 800);
    }
  }

  /* ── Chat ──────────────────────────────────────────────── */
  async function sendChat() {
    if (!chatInput.trim()) return;
    const msg = chatInput.trim();
    setChatInput("");
    setChatMessages((prev) => [...prev, { role: "user", content: msg }]);
    setChatLoading(true);

    try {
      const res = await api<{ answer: string }>("/chat", {
        method: "POST",
        body: JSON.stringify({ question: msg, history: chatMessages }),
      });
      setChatMessages((prev) => [...prev, { role: "assistant", content: res.answer }]);
    } catch {
      setChatMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Sorry, I encountered an error. Please try again." },
      ]);
    } finally {
      setChatLoading(false);
    }
  }

  /* ── Reset ─────────────────────────────────────────────── */
  function resetSession() {
    setData(null);
    setActiveTab("overview");
    setSubcatFilter("");
    setEmailStates([]);
    setChatMessages([]);
    setChatInput("");
    setError(null);
    setProgress(0);
  }

  /* ── File upload ───────────────────────────────────────── */
  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    try {
      const res = await fetch(`${API_BASE}/upload`, { method: "POST", body: formData });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || errData.error || "Upload failed");
      }
      const data = await res.json();
      setUploadedPath(data.path);
      setUploadedName(data.filename);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "File upload failed. Please try again.");
    }
  }

  /* ── Tab config ────────────────────────────────────────── */
  const tabs = [
    { id: "overview", label: "Overview", icon: <BarChart3 size={16} /> },
    { id: "chase", label: "Chase Orders", icon: <Rocket size={16} /> },
    { id: "exit", label: "Exit Actions", icon: <Package size={16} /> },
    { id: "inventory", label: "Inventory Position", icon: <Boxes size={16} /> },
    { id: "rollup", label: "Rollup", icon: <ClipboardList size={16} /> },
    { id: "emails", label: "Emails", icon: <Mail size={16} /> },
    { id: "chat", label: "Chat", icon: <MessageCircle size={16} /> },
  ];

  /* ── Subcategory options ───────────────────────────────── */
  const subcatOptions = data
    ? [
        { value: "", label: "All Subcategories" },
        ...Array.from(new Set(data.ranked.map((r) => String(r.Subcategory))))
          .sort()
          .map((s) => ({ value: s, label: s })),
      ]
    : [];

  /* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
  /* RENDER                                                   */
  /* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
  return (
    <div className="min-h-screen">
      {/* ── Hero ─────────────────────────────────────────── */}
      <header className="relative overflow-hidden border-b border-gray-200">
        <div className="absolute inset-0 bg-gradient-to-r from-indigo-50 via-white to-teal-50" />

        <div className="relative mx-auto max-w-7xl px-6 py-8">
          <div className="flex items-center justify-between">
            <div>
              <div className="flex items-center gap-3 mb-2">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-teal-500 shadow-sm">
                  <ShoppingBag size={20} className="text-gray-900" />
                </div>
                <h1 className="text-3xl font-black tracking-tight text-gray-900">
                  Buyer Companion
                </h1>
              </div>
              <p className="text-gray-400 text-sm max-w-md">
                AI-powered Monday Review — Chase winners, exit losers, protect margin.
                Powered by <span className="text-indigo-600 font-medium">gpt-4o</span> on Azure AI Foundry.
              </p>
            </div>

            <div className="flex items-center gap-3">
              {data && (
                <Button onClick={resetSession} variant="secondary" size="lg" className="gap-2">
                  <RotateCcw size={16} /> New Session
                </Button>
              )}

              <Button onClick={() => setShowSettings(!showSettings)} variant="ghost" size="lg">
                <Settings size={18} />
              </Button>

              <Button
                onClick={runPipeline}
                loading={loading}
                size="lg"
                className="gap-2"
              >
                {loading ? (
                  "Running Pipeline..."
                ) : (
                  <>
                    <Play size={18} /> Run Monday Review
                  </>
                )}
              </Button>
            </div>
          </div>

          {/* Settings panel */}
          {showSettings && (
            <div className="mt-4 rounded-xl border border-gray-200 bg-white/90 p-5 backdrop-blur">
              <div className="flex items-center gap-2 mb-4">
                <Sliders size={16} className="text-indigo-600" />
                <h3 className="text-sm font-semibold text-gray-900">Analysis Settings</h3>
              </div>
              <div className="grid grid-cols-2 gap-6 md:grid-cols-5">
                <div>
                  <label className="block text-xs text-gray-400 mb-1">Top N SKUs</label>
                  <input type="number" min={1} max={20} value={topN} onChange={(e) => setTopN(Number(e.target.value))}
                    className="w-full rounded-lg border border-gray-200 bg-gray-100 px-3 py-2 text-sm text-gray-900 outline-none focus:ring-2 focus:ring-blue-500/50" />
                </div>
                <div>
                  <label className="block text-xs text-gray-400 mb-1">Bottom N SKUs</label>
                  <input type="number" min={1} max={20} value={bottomN} onChange={(e) => setBottomN(Number(e.target.value))}
                    className="w-full rounded-lg border border-gray-200 bg-gray-100 px-3 py-2 text-sm text-gray-900 outline-none focus:ring-2 focus:ring-blue-500/50" />
                </div>
                <div>
                  <label className="block text-xs text-gray-400 mb-1">WOS → RTV Threshold</label>
                  <input type="number" min={10} max={40} step={0.5} value={wosThreshold} onChange={(e) => setWosThreshold(Number(e.target.value))}
                    className="w-full rounded-lg border border-gray-200 bg-gray-100 px-3 py-2 text-sm text-gray-900 outline-none focus:ring-2 focus:ring-blue-500/50" />
                </div>
                <div>
                  <label className="block text-xs text-gray-400 mb-1">Chase Horizon (weeks)</label>
                  <input type="number" min={1} max={12} value={chaseWeeks} onChange={(e) => setChaseWeeks(Number(e.target.value))}
                    className="w-full rounded-lg border border-gray-200 bg-gray-100 px-3 py-2 text-sm text-gray-900 outline-none focus:ring-2 focus:ring-blue-500/50" />
                </div>
                <div>
                  <label className="block text-xs text-gray-400 mb-1">Upload Workbook</label>
                  <label className="flex items-center gap-2 cursor-pointer rounded-lg border border-dashed border-gray-600 bg-gray-100 px-3 py-2 text-sm text-gray-400 hover:border-blue-500 hover:text-indigo-600 transition">
                    <Upload size={14} />
                    {uploadedName || "Choose .xlsx"}
                    <input type="file" accept=".xlsx" onChange={handleFileUpload} className="hidden" />
                  </label>
                </div>
              </div>
              {uploadedName && (
                <div className="mt-3 flex items-center gap-2 text-xs text-teal-600">
                  <Check size={14} /> Using: {uploadedName}
                </div>
              )}
            </div>
          )}

          {loading && (
            <div className="mt-4">
              <Progress value={progress} label="Pipeline Progress" />
            </div>
          )}

          {error && !loading && (
            <div className="mt-4 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-600">
              <strong>Error:</strong> {error}
            </div>
          )}
        </div>
      </header>

      {/* ── Main content ─────────────────────────────────── */}
      <main className="mx-auto max-w-7xl px-6 py-6">
        {!data ? (
          /* ── Empty state ─────────────────────────────── */
          <EmptyState onRun={runPipeline} loading={loading} />
        ) : (
          <>
            {/* ── KPI Strip ────────────────────────────── */}
            <div className="grid grid-cols-2 gap-4 mb-6 md:grid-cols-4">
              <div className="animate-fade-in-up stagger-1">
                <KpiCard
                  label="Total SKUs"
                  value={fmt(data.summary.total_skus)}
                  delta={`${data.summary.subcategories} subcategories`}
                  accent="blue"
                  icon={<Target size={24} />}
                  tooltip={`${fmt(data.summary.total_skus)} unique SKUs analyzed across ${data.summary.subcategories} subcategories in Apparel, Footwear, Accessories, Gear, and Outerwear for Men's, Women's, and Children's.`}
                  chatQuestion="Tell me about the overall SKU distribution across categories"
                  onChat={(q) => { setActiveTab("chat"); setChatInput(q); }}
                />
              </div>
              <div className="animate-fade-in-up stagger-2">
                <KpiCard
                  label="Chase Opportunities"
                  value={String(data.summary.chase_skus)}
                  delta="A/B/C Priority ranked"
                  accent="green"
                  icon={<TrendingUp size={24} />}
                  tooltip={`${data.summary.chase_skus} SKUs have chase quantities > 0, meaning their 4-week projected demand exceeds current inventory. These are ranked A (high GM + low WOS), B (moderate), or C (monitor).`}
                  chatQuestion="Explain the chase opportunities and why some SKUs have zero chase"
                  onChat={(q) => { setActiveTab("chat"); setChatInput(q); }}
                />
              </div>
              <div className="animate-fade-in-up stagger-3">
                <KpiCard
                  label="RTV Recommended"
                  value={String(data.summary.rtv_skus)}
                  delta="Return to Vendor"
                  accent="amber"
                  icon={<AlertTriangle size={24} />}
                  tooltip={`${data.summary.rtv_skus} SKUs have Weeks of Supply >= 20, indicating excess inventory that should be returned to the vendor to free up open-to-buy dollars.`}
                  chatQuestion="Which SKUs are flagged for RTV and why?"
                  onChat={(q) => { setActiveTab("chat"); setChatInput(q); }}
                />
              </div>
              <div className="animate-fade-in-up stagger-4">
                <KpiCard
                  label="Markdown Actions"
                  value={String(data.summary.md_skus)}
                  delta="20-30% reduction"
                  accent="red"
                  icon={<Tag size={24} />}
                  tooltip={`${data.summary.md_skus} SKUs have WOS < 20 but are underperforming. Recommended markdowns range from 20% (high GM items) to 30% (low GM items) to accelerate sell-through.`}
                  chatQuestion="What are the markdown recommendations and estimated impact?"
                  onChat={(q) => { setActiveTab("chat"); setChatInput(q); }}
                />
              </div>
            </div>

            {/* ── Tabs ─────────────────────────────────── */}
            <div className="mb-6">
              <Tabs tabs={tabs} active={activeTab} onChange={setActiveTab} />
            </div>

            {/* ── Tab content ──────────────────────────── */}
            <div className="animate-fade-in-up">
              {activeTab === "overview" && <OverviewTab data={data} subcatFilter={subcatFilter} onSubcatChange={setSubcatFilter} subcatOptions={subcatOptions} />}
              {activeTab === "chase" && <ChaseTab data={data} subcatFilter={subcatFilter} onSubcatChange={setSubcatFilter} subcatOptions={subcatOptions} />}
              {activeTab === "exit" && <ExitTab data={data} subcatFilter={subcatFilter} onSubcatChange={setSubcatFilter} subcatOptions={subcatOptions} />}
              {activeTab === "inventory" && <InventoryTab data={data} subcatFilter={subcatFilter} onSubcatChange={setSubcatFilter} subcatOptions={subcatOptions} />}
              {activeTab === "rollup" && <RollupTab data={data} />}
              {activeTab === "emails" && <EmailsTab data={data} emailStates={emailStates} setEmailStates={setEmailStates} />}
              {activeTab === "chat" && (
                <ChatTab
                  messages={chatMessages}
                  input={chatInput}
                  onInputChange={setChatInput}
                  onSend={sendChat}
                  loading={chatLoading}
                  chatEndRef={chatEndRef}
                />
              )}
            </div>
          </>
        )}
      </main>

      {/* ── Footer ───────────────────────────────────────── */}
      <footer className="mt-12 border-t border-gray-200 py-6 text-center text-xs text-gray-400">
        Buyer Companion Agent &middot; Powered by Azure AI Foundry (gpt-4o) &middot; Entra ID Auth &middot; Next.js + Tailwind CSS
      </footer>
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* KPI CARD WITH TOOLTIP + CLICK-TO-CHAT                     */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function KpiCard({
  label, value, delta, accent = "blue", icon, tooltip, chatQuestion, onChat,
}: {
  label: string; value: string | number; delta?: string;
  accent?: "blue" | "green" | "amber" | "red" | "purple" | "cyan";
  icon?: React.ReactNode; tooltip: string; chatQuestion: string;
  onChat: (question: string) => void;
}) {
  return (
    <div className="relative group">
      {/* Click the card to go to chat */}
      <div
        onClick={() => onChat(chatQuestion)}
        className="cursor-pointer"
        role="button"
        tabIndex={0}
      >
        <MetricCard label={label} value={value} delta={delta} accent={accent} icon={icon} />
      </div>

      {/* Hover tooltip - appears on hover, positioned above */}
      <div className="pointer-events-none absolute z-30 bottom-full left-1/2 -translate-x-1/2 mb-3 w-72 rounded-xl border border-gray-200 bg-white/95 p-4 shadow-2xl backdrop-blur opacity-0 group-hover:opacity-100 transition-opacity duration-200">
        <p className="text-sm text-gray-600 leading-relaxed">{tooltip}</p>
        <p className="mt-2 text-[11px] text-indigo-600">Click card to ask AI about this</p>
        {/* Arrow */}
        <div className="absolute top-full left-1/2 -translate-x-1/2 w-0 h-0 border-l-8 border-r-8 border-t-8 border-l-transparent border-r-transparent border-t-gray-700" />
      </div>
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* EMPTY STATE                                               */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function EmptyState({ onRun, loading }: { onRun: () => void; loading: boolean }) {
  const steps = [
    { icon: <Zap size={20} />, title: "Ingest & Validate", desc: "1,000 SKUs across 18 subcategories" },
    { icon: <BarChart3 size={20} />, title: "Rank Top/Bottom 5", desc: "By Units Sold per subcategory" },
    { icon: <Rocket size={20} />, title: "Chase Calculator", desc: "4-week qty with A/B/C priority" },
    { icon: <Package size={20} />, title: "RTV/Markdown", desc: "WOS ≥ 20 → RTV, else markdown" },
    { icon: <ClipboardList size={20} />, title: "Subcategory Rollup", desc: "Decision-ready summary" },
    { icon: <Mail size={20} />, title: "Action Sheets + Emails", desc: "AI-drafted communications" },
    { icon: <Sparkles size={20} />, title: "Chat Follow-up", desc: "gpt-4o powered Q&A" },
  ];

  return (
    <div className="mt-8">
      {/* Architecture visual */}
      <div className="mb-8 text-center">
        <h2 className="text-2xl font-bold text-gray-900 mb-2">Monday Review Pipeline</h2>
        <p className="text-gray-400 max-w-lg mx-auto">
          Automates analysis of Hercules vendor data — from raw Excel to chase orders,
          exit actions, and AI-drafted emails — in seconds.
        </p>
      </div>

      <div className="grid gap-3 md:grid-cols-7 mb-8">
        {steps.map((step, i) => (
          <div key={i} className="group relative">
            <Card className="text-center p-4 h-full hover:border-indigo-300 transition-all duration-300 hover:scale-105">
              <div className="mx-auto mb-2 flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-600/20 text-indigo-600 group-hover:bg-indigo-600/30 transition-colors">
                {step.icon}
              </div>
              <p className="text-xs font-semibold text-gray-900">{step.title}</p>
              <p className="text-[10px] text-gray-400 mt-0.5">{step.desc}</p>
            </Card>
            {i < steps.length - 1 && (
              <div className="hidden md:flex absolute top-1/2 -right-2 z-10 text-gray-600">
                <ArrowRight size={14} />
              </div>
            )}
          </div>
        ))}
      </div>

      <div className="text-center">
        <Button onClick={onRun} loading={loading} size="lg">
          <Play size={18} /> Launch Pipeline
        </Button>
      </div>
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* OVERVIEW TAB                                               */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function OverviewTab({ data, subcatFilter, onSubcatChange, subcatOptions }: {
  data: PipelineResult;
  subcatFilter: string;
  onSubcatChange: (v: string) => void;
  subcatOptions: { value: string; label: string }[];
}) {
  const [chartMetric, setChartMetric] = useState<"units" | "revenue">("units");

  const salesData = [...data.subcat_sales]
    .sort((a, b) =>
      chartMetric === "units"
        ? (b.total_units as number) - (a.total_units as number)
        : (b.total_revenue as number) - (a.total_revenue as number)
    )
    .slice(0, 12);

  const filtered = subcatFilter
    ? data.ranked.filter((r) => r.Subcategory === subcatFilter)
    : data.ranked;

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Sales by subcategory */}
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-gray-600 flex items-center gap-2">
              <BarChart3 size={16} className="text-indigo-600" />
              {chartMetric === "units" ? "Units Sold" : "Revenue ($)"} by Subcategory
            </h3>
            <div className="flex gap-1 rounded-lg bg-gray-100 p-0.5">
              <button
                onClick={() => setChartMetric("units")}
                className={cn(
                  "px-3 py-1 text-xs rounded-md font-medium transition-all",
                  chartMetric === "units" ? "bg-indigo-600 text-white" : "text-gray-500 hover:text-gray-900"
                )}
              >
                Units
              </button>
              <button
                onClick={() => setChartMetric("revenue")}
                className={cn(
                  "px-3 py-1 text-xs rounded-md font-medium transition-all",
                  chartMetric === "revenue" ? "bg-indigo-600 text-white" : "text-gray-500 hover:text-gray-900"
                )}
              >
                Revenue ($)
              </button>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={380}>
            <BarChart data={salesData} layout="vertical" margin={{ left: 120 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis
                type="number"
                tick={{ fill: "#64748b", fontSize: 11 }}
                tickFormatter={(v) => chartMetric === "revenue" ? `$${(v/1000).toFixed(0)}K` : fmt(v)}
              />
              <YAxis
                type="category"
                dataKey="Subcategory"
                tick={{ fill: "#374151", fontSize: 11 }}
                width={115}
              />
              <Tooltip content={<ChartTooltip />} />
              <Bar
                dataKey={chartMetric === "units" ? "total_units" : "total_revenue"}
                fill={chartMetric === "units" ? COLORS.blue : COLORS.green}
                radius={[0, 4, 4, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </Card>

        {/* Revenue pie */}
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-gray-600 flex items-center gap-2">
              <TrendingUp size={16} className="text-teal-600" />
              {chartMetric === "units" ? "Units Distribution" : "Revenue Distribution"}
            </h3>
          </div>
          <ResponsiveContainer width="100%" height={380}>
            <PieChart>
              <Pie
                data={data.category_revenue.reduce((acc: { name: string; value: number }[], cur) => {
                  const cat = String(cur.Category);
                  const existing = acc.find((a) => a.name === cat);
                  if (existing) existing.value += (chartMetric === "units" ? (cur.sku_count as number || 0) : (cur.revenue as number));
                  else acc.push({ name: cat, value: chartMetric === "units" ? (cur.sku_count as number || 0) : (cur.revenue as number) });
                  return acc;
                }, [])}
                cx="50%"
                cy="50%"
                innerRadius={80}
                outerRadius={140}
                paddingAngle={3}
                dataKey="value"
                label={({ value, percent }) =>
                  chartMetric === "revenue"
                    ? `${fmtCurrency(value)} (${(percent * 100).toFixed(1)}%)`
                    : `${fmt(value)} SKUs (${(percent * 100).toFixed(1)}%)`
                }
              >
                {[COLORS.blue, COLORS.green, COLORS.amber, COLORS.purple, COLORS.cyan].map((c, i) => (
                  <Cell key={i} fill={c} />
                ))}
              </Pie>
              <Tooltip content={<ChartTooltip />} />
              <Legend
                verticalAlign="bottom"
                wrapperStyle={{ fontSize: 12, color: "#64748b" }}
              />
            </PieChart>
          </ResponsiveContainer>
        </Card>
      </div>

      {/* Ranked SKU table */}
      <Card>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-gray-600">
            Top & Bottom 5 SKUs by Subcategory
          </h3>
          <Select value={subcatFilter} onChange={onSubcatChange} options={subcatOptions} />
        </div>
        <DataTable
          columns={[
            { key: "Subcategory", label: "Subcategory" },
            {
              key: "Rank Type",
              label: "Rank",
              render: (v) => (
                <Badge variant={v === "Top" ? "chase" : "markdown"}>
                  {String(v)}
                </Badge>
              ),
            },
            { key: "Rank", label: "#" },
            { key: "SKU", label: "SKU", render: (v) => <span className="font-mono text-xs text-indigo-600">{String(v)}</span> },
            { key: "Item Name", label: "Item", render: (v) => <span className="max-w-[200px] truncate block">{String(v)}</span> },
            { key: "Units Sold", label: "Units", render: (v) => <span className="font-semibold text-gray-900">{fmt(Number(v))}</span> },
            { key: "Gross Margin %", label: "GM%", render: (v) => fmtPct(Number(v)) },
            { key: "WOS", label: "WOS", render: (v) => Number(v).toFixed(1) },
          ]}
          data={filtered.slice(0, 50)}
          rowClass={(row) =>
            row["Rank Type"] === "Top"
              ? "bg-teal-50"
              : "bg-red-50"
          }
        />
      </Card>
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* CHASE ORDERS TAB                                          */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function ChaseTab({ data, subcatFilter, onSubcatChange, subcatOptions }: {
  data: PipelineResult;
  subcatFilter: string;
  onSubcatChange: (v: string) => void;
  subcatOptions: { value: string; label: string }[];
}) {
  const filtered = subcatFilter
    ? data.chase.filter((r) => r.Subcategory === subcatFilter)
    : data.chase;

  const priorityCounts = ["A", "B", "C"].map((p) => ({
    name: p,
    value: data.chase.filter((r) => r.Priority === p).length,
  }));

  const hasChaseOpportunities = data.summary.chase_skus > 0;

  return (
    <div className="space-y-6">
      {hasChaseOpportunities ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <h3 className="text-sm font-semibold text-gray-600 mb-4">Priority Distribution</h3>
            <ResponsiveContainer width="100%" height={280}>
              <PieChart>
                <Pie
                  data={priorityCounts}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={100}
                  paddingAngle={4}
                  dataKey="value"
                >
                  {PIE_COLORS.map((c, i) => (
                    <Cell key={i} fill={c} />
                  ))}
                </Pie>
                <Tooltip content={<ChartTooltip />} />
                <Legend wrapperStyle={{ fontSize: 12, color: "#64748b" }} />
              </PieChart>
            </ResponsiveContainer>
          </Card>

          <Card>
            <h3 className="text-sm font-semibold text-gray-600 mb-4">WOS vs GM$ Contribution</h3>
            <ResponsiveContainer width="100%" height={280}>
              <ScatterChart margin={{ left: 10, bottom: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis
                  dataKey="WOS"
                  name="WOS"
                  tick={{ fill: "#64748b", fontSize: 11 }}
                  label={{ value: "Weeks of Supply", position: "bottom", fill: "#6b7280", fontSize: 11 }}
                />
                <YAxis
                  dataKey="GM$ Contribution"
                  name="GM$"
                  tick={{ fill: "#64748b", fontSize: 11 }}
                />
                <Tooltip content={<ChartTooltip />} />
                <Scatter
                  data={data.chase.filter((r) => r.Priority === "A")}
                  fill={COLORS.green}
                  name="A Priority"
                />
                <Scatter
                  data={data.chase.filter((r) => r.Priority === "B")}
                  fill={COLORS.blue}
                  name="B Priority"
                />
                <Scatter
                  data={data.chase.filter((r) => r.Priority === "C")}
                  fill={COLORS.slate}
                  name="C Priority"
                />
                <Legend wrapperStyle={{ fontSize: 12, color: "#64748b" }} />
              </ScatterChart>
            </ResponsiveContainer>
          </Card>
        </div>
      ) : (
        <Card className="text-center py-8">
          <p className="text-gray-400 text-sm">No chase opportunities identified. Current inventory covers projected 4-week demand for all top SKUs.</p>
        </Card>
      )}

      <Card>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-gray-600">Chase Order Recommendations</h3>
          <Select value={subcatFilter} onChange={onSubcatChange} options={subcatOptions} />
        </div>
        <DataTable
          columns={[
            { key: "Subcategory", label: "Subcategory" },
            {
              key: "Priority",
              label: "Priority",
              render: (v) => {
                const p = String(v).toLowerCase() as "a" | "b" | "c";
                return <Badge variant={p}>{String(v)}</Badge>;
              },
            },
            { key: "SKU", label: "SKU", render: (v) => <span className="font-mono text-xs text-indigo-600">{String(v)}</span> },
            { key: "Item Name", label: "Item", render: (v) => <span className="max-w-[180px] truncate block">{String(v)}</span> },
            { key: "4-Week Chase Qty", label: "Chase Qty", render: (v) => <span className="font-bold text-teal-600">{fmt(Number(v))}</span> },
            { key: "PO Date", label: "PO Date", render: (v) => <span className="text-teal-600">{String(v)}</span> },
            { key: "WOS", label: "WOS", render: (v) => Number(v).toFixed(1) },
            { key: "Gross Margin %", label: "GM%", render: (v) => fmtPct(Number(v)) },
            { key: "GM$ Contribution", label: "GM$", render: (v) => fmtCurrency(Number(v)) },
          ]}
          data={filtered.slice(0, 60)}
          rowClass={(row) =>
            row.Priority === "A"
              ? "bg-teal-500/[0.04]"
              : row.Priority === "B"
              ? "bg-indigo-50"
              : ""
          }
        />
      </Card>
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* EXIT ACTIONS TAB                                          */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function ExitTab({ data, subcatFilter, onSubcatChange, subcatOptions }: {
  data: PipelineResult;
  subcatFilter: string;
  onSubcatChange: (v: string) => void;
  subcatOptions: { value: string; label: string }[];
}) {
  const filtered = subcatFilter
    ? data.rtv_md.filter((r) => r.Subcategory === subcatFilter)
    : data.rtv_md;

  const rtvBySubcat = Object.entries(
    data.rtv_md
      .filter((r) => String(r.Action).includes("RTV"))
      .reduce((acc: Record<string, number>, r) => {
        const s = String(r.Subcategory);
        acc[s] = (acc[s] || 0) + Number(r["Units OH"] || 0);
        return acc;
      }, {})
  )
    .map(([name, units]) => ({ name, units }))
    .sort((a, b) => b.units - a.units);

  const mdBySubcat = Object.entries(
    data.rtv_md
      .filter((r) => String(r.Action).includes("Markdown"))
      .reduce((acc: Record<string, number>, r) => {
        const s = String(r.Subcategory);
        acc[s] = (acc[s] || 0) + Number(r["Units OH"] || 0);
        return acc;
      }, {})
  )
    .map(([name, units]) => ({ name, units }))
    .sort((a, b) => b.units - a.units);

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h3 className="text-sm font-semibold text-amber-600 mb-4 flex items-center gap-2">
            <AlertTriangle size={16} /> RTV — {data.summary.rtv_skus} SKUs
          </h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={rtvBySubcat.slice(0, 10)} layout="vertical" margin={{ left: 120 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" tick={{ fill: "#64748b", fontSize: 11 }} />
              <YAxis type="category" dataKey="name" tick={{ fill: "#374151", fontSize: 10 }} width={115} />
              <Tooltip content={<ChartTooltip />} />
              <Bar dataKey="units" fill={COLORS.amber} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>

        <Card>
          <h3 className="text-sm font-semibold text-red-600 mb-4 flex items-center gap-2">
            <Tag size={16} /> Markdown — {data.summary.md_skus} SKUs
          </h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={mdBySubcat.slice(0, 10)} layout="vertical" margin={{ left: 120 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis type="number" tick={{ fill: "#64748b", fontSize: 11 }} />
              <YAxis type="category" dataKey="name" tick={{ fill: "#374151", fontSize: 10 }} width={115} />
              <Tooltip content={<ChartTooltip />} />
              <Bar dataKey="units" fill={COLORS.red} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <Card>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-gray-600">Exit Action Details</h3>
          <Select value={subcatFilter} onChange={onSubcatChange} options={subcatOptions} />
        </div>
        <DataTable
          columns={[
            { key: "Subcategory", label: "Subcategory" },
            { key: "SKU", label: "SKU", render: (v) => <span className="font-mono text-xs text-indigo-600">{String(v)}</span> },
            { key: "Item Name", label: "Item", render: (v) => <span className="max-w-[180px] truncate block">{String(v)}</span> },
            {
              key: "Action",
              label: "Action",
              render: (v) => (
                <Badge variant={String(v).includes("RTV") ? "rtv" : "markdown"}>
                  {String(v)}
                </Badge>
              ),
            },
            { key: "Units OH", label: "OH", render: (v) => fmt(Number(v)) },
            { key: "WOS", label: "WOS", render: (v) => Number(v).toFixed(1) },
            { key: "Gross Margin %", label: "GM%", render: (v) => fmtPct(Number(v)) },
            { key: "Expected $ Impact", label: "$ Impact", render: (v) => <span className={String(v).startsWith("-") ? "text-red-600" : "text-teal-600"}>{String(v)}</span> },
            { key: "Time to Clear", label: "Clear" },
          ]}
          data={filtered.slice(0, 60)}
          rowClass={(row) =>
            String(row.Action).includes("RTV")
              ? "bg-amber-50"
              : "bg-red-50"
          }
        />
      </Card>
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* INVENTORY POSITION TAB                                    */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function InventoryTab({ data, subcatFilter, onSubcatChange, subcatOptions }: {
  data: PipelineResult;
  subcatFilter: string;
  onSubcatChange: (v: string) => void;
  subcatOptions: { value: string; label: string }[];
}) {
  const inventory = data.inventory || [];
  const filtered = subcatFilter
    ? inventory.filter((r) => r.Subcategory === subcatFilter)
    : inventory;

  // Summary by subcategory for chart
  const subcatInventory = Object.values(
    inventory.reduce((acc: Record<string, { name: string; oh_units: number; it_units: number; oh_dollars: number; it_dollars: number }>, r) => {
      const sub = String(r.Subcategory);
      if (!acc[sub]) acc[sub] = { name: sub, oh_units: 0, it_units: 0, oh_dollars: 0, it_dollars: 0 };
      acc[sub].oh_units += Number(r["Units OH"]) || 0;
      acc[sub].it_units += Number(r["Units In Transit"]) || 0;
      acc[sub].oh_dollars += Number(r["OH $"]) || 0;
      acc[sub].it_dollars += Number(r["In Transit $"]) || 0;
      return acc;
    }, {})
  ).sort((a, b) => (b.oh_dollars + b.it_dollars) - (a.oh_dollars + a.it_dollars));

  const [invMetric, setInvMetric] = useState<"dollars" | "units">("dollars");

  return (
    <div className="space-y-6">
      {/* Summary KPIs */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <MetricCard label="Total On-Hand" value={fmt(data.summary.total_oh_units || 0)} delta={`${fmtCurrency(data.summary.total_oh_dollars || 0)} at cost`} accent="blue" />
        <MetricCard label="Total In-Transit" value={fmt(data.summary.total_it_units || 0)} delta={`${fmtCurrency(data.summary.total_it_dollars || 0)} at cost`} accent="cyan" />
        <MetricCard label="Total Inventory" value={fmt((data.summary.total_oh_units || 0) + (data.summary.total_it_units || 0))} delta={`${fmtCurrency((data.summary.total_oh_dollars || 0) + (data.summary.total_it_dollars || 0))} at cost`} accent="purple" />
        <MetricCard label="Avg WOS" value={inventory.length ? (inventory.reduce((s, r) => s + (Number(r.WOS) || 0), 0) / inventory.length).toFixed(1) : "0"} delta="Weeks of Supply" accent="amber" />
      </div>

      {/* Inventory chart */}
      <Card>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-gray-600 flex items-center gap-2">
            <Boxes size={16} className="text-indigo-600" /> Inventory by Subcategory
          </h3>
          <div className="flex gap-1 rounded-lg bg-gray-100 p-0.5">
            <button onClick={() => setInvMetric("dollars")} className={cn("px-3 py-1 text-xs rounded-md font-medium transition-all", invMetric === "dollars" ? "bg-indigo-600 text-white" : "text-gray-400 hover:text-gray-900")}>
              Dollars ($)
            </button>
            <button onClick={() => setInvMetric("units")} className={cn("px-3 py-1 text-xs rounded-md font-medium transition-all", invMetric === "units" ? "bg-indigo-600 text-white" : "text-gray-400 hover:text-gray-900")}>
              Units
            </button>
          </div>
        </div>
        <ResponsiveContainer width="100%" height={380}>
          <BarChart data={subcatInventory} margin={{ bottom: 60 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="name" tick={{ fill: "#64748b", fontSize: 10 }} angle={-40} textAnchor="end" interval={0} />
            <YAxis tick={{ fill: "#64748b", fontSize: 11 }} tickFormatter={(v) => invMetric === "dollars" ? `$${(v/1000).toFixed(0)}K` : fmt(v)} />
            <Tooltip content={<ChartTooltip />} />
            <Legend wrapperStyle={{ fontSize: 12, color: "#64748b" }} />
            <Bar dataKey={invMetric === "dollars" ? "oh_dollars" : "oh_units"} name="On-Hand" fill={COLORS.blue} radius={[4, 4, 0, 0]} stackId="inv" />
            <Bar dataKey={invMetric === "dollars" ? "it_dollars" : "it_units"} name="In-Transit" fill={COLORS.green} radius={[4, 4, 0, 0]} stackId="inv" />
          </BarChart>
        </ResponsiveContainer>
      </Card>

      {/* Inventory detail table */}
      <Card>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-gray-600">Item-Level Inventory</h3>
          <Select value={subcatFilter} onChange={onSubcatChange} options={subcatOptions} />
        </div>
        <DataTable
          columns={[
            { key: "Subcategory", label: "Subcategory" },
            { key: "SKU", label: "SKU", render: (v) => <span className="font-mono text-xs text-indigo-600">{String(v)}</span> },
            { key: "Item Name", label: "Item", render: (v) => <span className="max-w-[180px] truncate block">{String(v)}</span> },
            { key: "Units OH", label: "OH (units)", render: (v) => <span className="font-semibold">{fmt(Number(v))}</span> },
            { key: "OH $", label: "OH ($)", render: (v) => fmtCurrency(Number(v)) },
            { key: "Units In Transit", label: "In Transit (units)", render: (v) => fmt(Number(v)) },
            { key: "In Transit $", label: "In Transit ($)", render: (v) => fmtCurrency(Number(v)) },
            { key: "Total Units", label: "Total Units", render: (v) => <span className="font-semibold">{fmt(Number(v))}</span> },
            { key: "Total Inventory $", label: "Total ($)", render: (v) => <span className="font-semibold text-indigo-600">{fmtCurrency(Number(v))}</span> },
            { key: "WOS", label: "WOS", render: (v) => Number(v).toFixed(1) },
            { key: "Gross Margin %", label: "GM%", render: (v) => fmtPct(Number(v)) },
          ]}
          data={filtered.slice(0, 100)}
        />
      </Card>
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* ROLLUP TAB                                                */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function RollupTab({ data }: { data: PipelineResult }) {
  const chartData = data.rollup.map((r) => ({
    name: String(r.Subcategory).replace(/'/g, ""),
    Chase: Number(r["Chase SKUs"]) || 0,
    RTV: Number(r["RTV SKUs"]) || 0,
    Markdown: Number(r["Markdown SKUs"]) || 0,
    "GM$ Uplift": Number(r["Est. GM$ Uplift"]) || 0,
    "RTV $ Recovered": Number(r["RTV $ Recovered"]) || 0,
    "MD $ Loss": Number(r["Est. MD $ Loss"]) || 0,
  }));

  function RollupTooltip({ active, payload, label }: { active?: boolean; payload?: Record<string, unknown>[]; label?: string }) {
    if (!active || !payload?.length) return null;
    const row = payload[0]?.payload as Record<string, unknown> | undefined;
    return (
      <div className="rounded-lg border border-gray-200 bg-white px-4 py-3 shadow-lg">
        <p className="text-xs font-semibold text-gray-700 mb-2">{label}</p>
        {payload.map((p: Record<string, unknown>, i: number) => (
          <p key={i} className="text-sm" style={{ color: p.color as string }}>
            {String(p.name)}: {String(p.value)} SKUs
          </p>
        ))}
        {row && (
          <div className="mt-2 pt-2 border-t border-gray-100 text-xs text-gray-500">
            <p>GM$ Uplift: {fmtCurrency(Number(row["GM$ Uplift"]) || 0)}</p>
            <p>RTV Recovered: {fmtCurrency(Number(row["RTV $ Recovered"]) || 0)}</p>
            <p>MD Loss: {fmtCurrency(Number(row["MD $ Loss"]) || 0)}</p>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Card>
        <h3 className="text-sm font-semibold text-gray-600 mb-4">SKU Action Distribution by Subcategory</h3>
        <ResponsiveContainer width="100%" height={400}>
          <BarChart data={chartData} margin={{ bottom: 60 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis
              dataKey="name"
              tick={{ fill: "#64748b", fontSize: 10 }}
              angle={-40}
              textAnchor="end"
              interval={0}
            />
            <YAxis tick={{ fill: "#64748b", fontSize: 11 }} />
            <Tooltip content={<RollupTooltip />} />
            <Legend wrapperStyle={{ fontSize: 12, color: "#64748b" }} />
            <Bar dataKey="Chase" fill={COLORS.green} radius={[4, 4, 0, 0]} />
            <Bar dataKey="RTV" fill={COLORS.amber} radius={[4, 4, 0, 0]} />
            <Bar dataKey="Markdown" fill={COLORS.red} radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </Card>

      <Card>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-gray-600">Subcategory Summary</h3>
          <a href="/api/download-actions" className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-gray-900 hover:bg-indigo-700 transition shadow-lg shadow-indigo-200">
            <Download size={16} /> Download Action Sheets
          </a>
        </div>
        <DataTable
          columns={[
            { key: "Subcategory", label: "Subcategory", render: (v) => <span className="font-semibold text-gray-900">{String(v)}</span> },
            { key: "Chase SKUs", label: "Chase", render: (v) => <Badge variant="chase">{String(v)}</Badge> },
            { key: "Total Chase Units", label: "Chase Units", render: (v) => fmt(Number(v)) },
            { key: "Est. GM$ Uplift", label: "GM$ Uplift", render: (v) => <span className="text-teal-600">{fmtCurrency(Number(v))}</span> },
            { key: "RTV SKUs", label: "RTV", render: (v) => <Badge variant="rtv">{String(v)}</Badge> },
            { key: "RTV Units OH", label: "RTV Units", render: (v) => fmt(Number(v)) },
            { key: "RTV $ Recovered", label: "$ Recovered", render: (v) => <span className="text-amber-600">{fmtCurrency(Number(v))}</span> },
            { key: "Markdown SKUs", label: "MD", render: (v) => <Badge variant="markdown">{String(v)}</Badge> },
            { key: "Est. MD $ Loss", label: "MD $ Loss", render: (v) => <span className="text-red-600">{fmtCurrency(Number(v))}</span> },
          ]}
          data={data.rollup}
        />
      </Card>
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* EMAILS TAB                                                */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function EmailsTab({ data, emailStates, setEmailStates }: {
  data: PipelineResult;
  emailStates: string[];
  setEmailStates: (s: string[]) => void;
}) {
  const [editingIdx, setEditingIdx] = useState<number | null>(null);
  const [editBodies, setEditBodies] = useState<Record<number, string>>({});

  const icons: Record<string, React.ReactNode> = {
    manager: <span className="text-2xl">👔</span>,
    planner: <span className="text-2xl">📊</span>,
    vendor: <span className="text-2xl">🏭</span>,
  };

  function approve(idx: number) {
    const next = [...emailStates];
    next[idx] = "approved";
    setEmailStates(next);
    setEditingIdx(null);
  }

  function reject(idx: number) {
    const next = [...emailStates];
    next[idx] = "rejected";
    setEmailStates(next);
    setEditingIdx(null);
  }

  function startEdit(idx: number, body: string) {
    setEditBodies((prev) => ({ ...prev, [idx]: prev[idx] ?? body }));
    setEditingIdx(idx);
  }

  function saveEdit(idx: number) {
    if (editBodies[idx] !== undefined) {
      data.emails[idx].body = editBodies[idx];
    }
    setEditingIdx(null);
  }

  const approved = emailStates.filter((s) => s === "approved").length;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-gray-600">
          Human-in-the-Loop Review
        </h3>
        <Badge variant={approved === data.emails.length ? "chase" : "default"}>
          {approved}/{data.emails.length} approved
        </Badge>
      </div>

      {data.emails.map((email, idx) => {
        const state = emailStates[idx] || "pending";
        return (
          <Card
            key={idx}
            className={cn(
              "transition-all duration-300",
              state === "approved" && "border-teal-500/40 bg-teal-50",
              state === "rejected" && "border-red-500/40 bg-red-50 opacity-60"
            )}
          >
            <div className="flex items-start gap-4">
              <div className="pt-1">{icons[email.recipient_type] || "📧"}</div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs text-gray-400">
                      To: {email.recipient_name} ({email.recipient_type})
                    </p>
                    <h4 className="font-bold text-gray-900 mt-0.5">{email.subject}</h4>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {state === "pending" ? (
                      <>
                        <Badge>Pending</Badge>
                      </>
                    ) : state === "approved" ? (
                      <Badge variant="chase">✓ Approved</Badge>
                    ) : (
                      <Badge variant="markdown">✗ Rejected</Badge>
                    )}
                  </div>
                </div>

                <div className="mt-3 max-h-[300px] overflow-y-auto rounded-lg bg-gray-50 p-4 text-sm text-gray-600 leading-relaxed border border-gray-200">
                  {editingIdx === idx ? (
                    <textarea
                      value={editBodies[idx] ?? email.body}
                      onChange={(e) => setEditBodies((prev) => ({ ...prev, [idx]: e.target.value }))}
                      className="w-full min-h-[200px] bg-transparent text-gray-700 outline-none resize-y leading-relaxed"
                    />
                  ) : (
                    <div className="whitespace-pre-wrap">{editBodies[idx] ?? email.body}</div>
                  )}
                </div>

                {state === "pending" && (
                  <div className="mt-3 flex gap-2">
                    <Button variant="success" size="sm" onClick={() => approve(idx)}>
                      <Check size={14} /> Approve & Send
                    </Button>
                    {editingIdx === idx ? (
                      <Button variant="secondary" size="sm" onClick={() => saveEdit(idx)}>
                        <Check size={14} /> Save Edit
                      </Button>
                    ) : (
                      <Button variant="secondary" size="sm" onClick={() => startEdit(idx, email.body)}>
                        ✏️ Edit
                      </Button>
                    )}
                    <Button variant="danger" size="sm" onClick={() => reject(idx)}>
                      <X size={14} /> Reject
                    </Button>
                  </div>
                )}
              </div>
            </div>
          </Card>
        );
      })}

      {approved === data.emails.length && (
        <div className="rounded-xl border border-teal-500/30 bg-teal-500/5 p-4 text-center">
          <p className="text-teal-600 font-semibold">
            🎉 All emails approved! Ready to send via Outlook/Teams.
          </p>
        </div>
      )}
    </div>
  );
}

/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
/* CHAT TAB                                                  */
/* ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ */
function ChatTab({
  messages,
  input,
  onInputChange,
  onSend,
  loading,
  chatEndRef,
}: {
  messages: { role: string; content: string }[];
  input: string;
  onInputChange: (v: string) => void;
  onSend: () => void;
  loading: boolean;
  chatEndRef: React.RefObject<HTMLDivElement | null>;
}) {
  return (
    <Card className="flex flex-col h-[600px]">
      <div className="flex items-center gap-2 mb-4 pb-3 border-b border-gray-200">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500 to-purple-600">
          <Sparkles size={16} className="text-gray-900" />
        </div>
        <div>
          <h3 className="text-sm font-semibold text-gray-900">Buyer Companion AI</h3>
          <p className="text-xs text-gray-400">Ask about SKUs, recommendations, or analysis</p>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-3 pr-2">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-gray-400">
            <MessageCircle size={40} className="mb-3 opacity-30" />
            <p className="text-sm">Ask a question about your merchandising data</p>
            <div className="mt-4 flex flex-wrap gap-2">
              {[
                "What are the top performers?",
                "Why are RTV items flagged?",
                "Show me Children's Footwear",
              ].map((q) => (
                <button
                  key={q}
                  onClick={() => {
                    onInputChange(q);
                  }}
                  className="rounded-full border border-gray-200 px-3 py-1.5 text-xs text-gray-400 hover:border-blue-500 hover:text-indigo-600 transition"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div
            key={i}
            className={cn(
              "flex",
              msg.role === "user" ? "justify-end" : "justify-start"
            )}
          >
            <div
              className={cn(
                "max-w-[80%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed",
                msg.role === "user"
                  ? "bg-indigo-600 text-white rounded-br-md"
                  : "bg-gray-100 text-gray-700 rounded-bl-md border border-gray-200"
              )}
            >
              <div className="whitespace-pre-wrap">{msg.content}</div>
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="rounded-2xl bg-gray-100 border border-gray-200 px-4 py-3 rounded-bl-md">
              <div className="flex gap-1.5">
                <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
                <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
                <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
              </div>
            </div>
          </div>
        )}

        <div ref={chatEndRef} />
      </div>

      {/* Input */}
      <div className="mt-4 flex gap-2 pt-3 border-t border-gray-200">
        <input
          type="text"
          value={input}
          onChange={(e) => onInputChange(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && onSend()}
          placeholder="Ask about your data..."
          className="flex-1 rounded-xl border border-gray-200 bg-white px-4 py-2.5 text-sm text-gray-900 placeholder-gray-500 outline-none focus:ring-2 focus:ring-blue-500/50 transition"
          disabled={loading}
        />
        <Button onClick={onSend} disabled={loading || !input.trim()}>
          <Send size={16} />
        </Button>
      </div>
    </Card>
  );
}

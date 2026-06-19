import type { ReactNode } from "react";
import type { RiskLevel } from "./api";

export const RISK_STYLES: Record<
  RiskLevel,
  { badge: string; dot: string; bar: string; accent: string; soft: string; text: string; label: string }
> = {
  high: {
    badge: "bg-red-50 text-red-700 ring-red-600/20",
    dot: "bg-red-500",
    bar: "bg-red-500",
    accent: "bg-red-500",
    soft: "bg-red-50",
    text: "text-red-700",
    label: "High",
  },
  medium: {
    badge: "bg-amber-50 text-amber-800 ring-amber-600/20",
    dot: "bg-amber-500",
    bar: "bg-amber-500",
    accent: "bg-amber-400",
    soft: "bg-amber-50",
    text: "text-amber-800",
    label: "Medium",
  },
  low: {
    badge: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
    dot: "bg-emerald-500",
    bar: "bg-emerald-500",
    accent: "bg-emerald-400",
    soft: "bg-emerald-50",
    text: "text-emerald-700",
    label: "Low",
  },
};

/** Small uppercase eyebrow label, à la Nixo's section headers. */
export function Eyebrow({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <span className={`text-[11px] font-semibold uppercase tracking-[0.12em] text-violet-500 ${className}`}>{children}</span>
  );
}

export function RiskBadge({ level, size = "md" }: { level: RiskLevel; size?: "sm" | "md" }) {
  const s = RISK_STYLES[level];
  const pad = size === "sm" ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-xs";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full font-semibold ring-1 ring-inset ${pad} ${s.badge}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} />
      {s.label} risk
    </span>
  );
}

/** Horizontal score meter. Score range in this app is ~0–15+; we clamp to 15. */
export function RiskMeter({ level, score }: { level: RiskLevel; score: number }) {
  const pct = Math.max(6, Math.min(100, (score / 15) * 100));
  const s = RISK_STYLES[level];
  return (
    <div className="w-full">
      <div className="flex items-baseline justify-between">
        <span className="text-[11px] font-medium uppercase tracking-wide text-slate-400">Risk score</span>
        <span className="text-sm font-semibold tabular-nums text-slate-700">{score.toFixed(1)}</span>
      </div>
      <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-100">
        <div className={`h-2 rounded-full ${s.bar} transition-all duration-500`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export function SentimentChip({ value }: { value: number | null }) {
  if (value === null || value === undefined) return null;
  const cls =
    value <= -0.3 ? "bg-red-50 text-red-600" : value >= 0.3 ? "bg-emerald-50 text-emerald-600" : "bg-slate-100 text-slate-500";
  const label = value <= -0.3 ? "negative" : value >= 0.3 ? "positive" : "neutral";
  return <span className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${cls}`}>{label}</span>;
}

const SEVERITY_LABEL = ["", "trivial", "low", "moderate", "high", "critical"];
export function SeverityTag({ severity }: { severity: number }) {
  const cls = severity >= 5 ? "bg-red-50 text-red-600" : severity >= 3 ? "bg-amber-50 text-amber-700" : "bg-slate-100 text-slate-500";
  return (
    <span className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${cls}`}>
      sev {severity} · {SEVERITY_LABEL[severity] ?? severity}
    </span>
  );
}

export function relativeTime(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  const mins = Math.round((Date.now() - d.getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.round(hrs / 24);
  return `${days}d ago`;
}

/* ── Minimal inline icon set (no icon dependency) ──────────────────────── */

type IconProps = { className?: string };
const base = "h-4 w-4";

export const Icon = {
  Signal: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="M2 20h.01M7 20v-4M12 20v-8M17 20V8M22 4v16" />
    </svg>
  ),
  Arrow: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="M5 12h14M13 6l6 6-6 6" />
    </svg>
  ),
  Clock: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  ),
  Inbox: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="M3 12h5l2 3h4l2-3h5" />
      <path d="M5 6h14l2 6v6a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-6z" />
    </svg>
  ),
  Bolt: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="currentColor" className={className}>
      <path d="M13 2 4.5 13.5H11l-1 8.5 8.5-12H12l1-8z" />
    </svg>
  ),
  Sliders: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6" />
    </svg>
  ),
  Search: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-3.5-3.5" />
    </svg>
  ),
  Sort: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="M4 7h13M4 12h9M4 17h5" />
      <path d="m17 14 3 3 3-3M20 7v10" />
    </svg>
  ),
  Check: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="m5 12 4 4L19 6" />
    </svg>
  ),
  Moon: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="M20.9 14.3A8 8 0 0 1 9.7 3.1 8.6 8.6 0 1 0 20.9 14.3z" />
    </svg>
  ),
  Sun: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </svg>
  ),
  Chevron: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="M6 9l6 6 6-6" />
    </svg>
  ),
  Close: ({ className = base }: IconProps) => (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <path d="M18 6 6 18M6 6l12 12" />
    </svg>
  ),
};

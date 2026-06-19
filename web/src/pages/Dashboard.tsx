import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { fetchCustomers, type CustomerSummary, type RiskLevel } from "../api";
import { RiskBadge, RISK_STYLES, Icon, Eyebrow, relativeTime } from "../ui";

type Filter = "all" | RiskLevel;
type SortMode = "risk" | "activity" | "issues" | "name";

export default function Dashboard() {
  const { data: customers, isLoading, error } = useQuery({
    queryKey: ["customers"],
    queryFn: fetchCustomers,
    refetchInterval: 5000, // SSE is the fast path; this is a safety net for the ~10s requirement
  });
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<SortMode>("risk");

  if (error) return <ErrorBox message={(error as Error).message} />;

  const allCustomers = customers ?? [];
  const counts = {
    all: allCustomers.length,
    high: allCustomers.filter((c) => c.risk_level === "high").length,
    medium: allCustomers.filter((c) => c.risk_level === "medium").length,
    low: allCustomers.filter((c) => c.risk_level === "low").length,
  };
  const openIssues = allCustomers.reduce((sum, c) => sum + c.open_issue_count, 0);
  const avgRisk = allCustomers.length
    ? allCustomers.reduce((sum, c) => sum + c.risk_score, 0) / allCustomers.length
    : 0;
  const lastComputed = latestDate(allCustomers.map((c) => c.computed_at));
  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return allCustomers
      .filter((c) => filter === "all" || c.risk_level === filter)
      .filter((c) => {
        if (!needle) return true;
        return [c.name, c.plan, c.segment, c.explanation, c.most_relevant_signal, c.top_signal, c.next_action]
          .filter(Boolean)
          .some((value) => value.toLowerCase().includes(needle));
      })
      .sort((a, b) => {
        if (sort === "activity") return dateValue(b.last_activity) - dateValue(a.last_activity);
        if (sort === "issues") return b.open_issue_count - a.open_issue_count || b.risk_score - a.risk_score;
        if (sort === "name") return a.name.localeCompare(b.name);
        return b.risk_score - a.risk_score;
      });
  }, [allCustomers, filter, query, sort]);

  return (
    <div className="animate-in">
      <section className="mb-5 flex flex-col gap-4 border-b border-slate-200/80 pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Eyebrow>Customer health</Eyebrow>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">
            Where to focus
          </h1>
          <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-500">
            {counts.all} accounts monitored, {counts.high + counts.medium} need attention, {openIssues} open issue
            {openIssues === 1 ? "" : "s"}.
          </p>
        </div>
        <div className="grid grid-cols-2 gap-2 text-sm sm:w-64">
          <MiniMetric label="Avg risk" value={avgRisk.toFixed(1)} />
          <MiniMetric label="Updated" value={lastComputed ? relativeTime(lastComputed) : "waiting"} />
        </div>
      </section>

      {/* Stat cards double as filters — glance to see where attention is needed. */}
      <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <StatCard label="All accounts" value={counts.all} helper="Full book" active={filter === "all"} onClick={() => setFilter("all")} tone="neutral" total={counts.all} />
        <StatCard label="High risk" value={counts.high} helper="Escalate first" active={filter === "high"} onClick={() => setFilter("high")} tone="high" total={counts.all} />
        <StatCard label="Medium risk" value={counts.medium} helper="Watch closely" active={filter === "medium"} onClick={() => setFilter("medium")} tone="medium" total={counts.all} />
        <StatCard label="Low risk" value={counts.low} helper="Stable" active={filter === "low"} onClick={() => setFilter("low")} tone="low" total={counts.all} />
      </div>

      <div className="mb-4 rounded-xl border border-slate-200/80 bg-white/80 p-2">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <label className="relative block flex-1">
            <Icon.Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search account, plan, signal, or next action"
              className="h-10 w-full rounded-lg border border-slate-200 bg-white/90 pl-9 pr-3 text-sm text-slate-800 outline-none transition placeholder:text-slate-400 focus:border-violet-300 focus:ring-4 focus:ring-violet-100"
            />
          </label>
          <label className="relative block sm:w-52">
            <Icon.Sort className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value as SortMode)}
              className="h-10 w-full appearance-none rounded-lg border border-slate-200 bg-white/90 pl-9 pr-9 text-sm font-medium text-slate-700 outline-none transition focus:border-violet-300 focus:ring-4 focus:ring-violet-100"
            >
              <option value="risk">Sort by risk</option>
              <option value="activity">Sort by activity</option>
              <option value="issues">Sort by open issues</option>
              <option value="name">Sort by name</option>
            </select>
            <Icon.Chevron className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          </label>
        </div>
      </div>

      {isLoading ? (
        <SkeletonList />
      ) : (
        <ul className="space-y-3">
          {shown.map((c, i) => (
            <CustomerRow key={c.id} c={c} index={i} />
          ))}
          {shown.length === 0 && (
            <p className="rounded-xl border border-dashed border-slate-200 bg-white/50 p-8 text-center text-sm text-slate-400">
              No customers match this view.
            </p>
          )}
        </ul>
      )}
    </div>
  );
}

function StatCard({
  label,
  value,
  helper,
  active,
  onClick,
  tone,
  total,
}: {
  label: string;
  value: number;
  helper: string;
  active: boolean;
  onClick: () => void;
  tone: "neutral" | RiskLevel;
  total: number;
}) {
  const dot = tone === "neutral" ? "bg-slate-400" : RISK_STYLES[tone].dot;
  const bar = tone === "neutral" ? "bg-slate-500" : RISK_STYLES[tone].bar;
  const pct = total ? Math.max(value === 0 ? 0 : 8, (value / total) * 100) : 0;
  return (
    <button
      onClick={onClick}
      className={`card card-hover flex min-h-24 flex-col items-start p-3 text-left ${
        active ? "border-slate-400 bg-slate-50 ring-1 ring-slate-300/70" : "bg-white/85"
      }`}
    >
      <div className="flex w-full items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <span className={`h-2 w-2 rounded-full ${dot}`} />
          <span className="text-xs font-medium text-slate-500">{label}</span>
        </div>
        {active && <Icon.Check className="h-3.5 w-3.5 text-slate-500" />}
      </div>
      <span className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{value}</span>
      <span className="mt-auto text-xs text-slate-400">{helper}</span>
      <span className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
        <span className={`block h-full rounded-full ${bar}`} style={{ width: `${pct}%` }} />
      </span>
    </button>
  );
}

function CustomerRow({ c, index }: { c: CustomerSummary; index: number }) {
  const accent = RISK_STYLES[c.risk_level].accent;
  const meterPct = Math.max(6, Math.min(100, (c.risk_score / 15) * 100));
  return (
    <li className="animate-in" style={{ animationDelay: `${Math.min(index, 8) * 30}ms` }}>
      <Link to={`/c/${c.id}`} className="card card-hover group relative block overflow-hidden bg-white/90 p-4 pl-5">
        {/* Risk accent stripe */}
        <span className={`absolute inset-y-0 left-0 w-1 ${accent}`} />
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h3 className="truncate text-base font-semibold text-slate-900">{c.name}</h3>
              <RiskBadge level={c.risk_level} size="sm" />
              <span className="text-xs text-slate-400">
                {c.plan} · {c.segment}
              </span>
            </div>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{c.explanation}</p>

            <div className="mt-2.5 flex items-start gap-1.5 text-xs text-slate-500">
              <Icon.Signal className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
              <span className="min-w-0">
                <span className="font-medium text-slate-400">Top signal — </span>
                {c.most_relevant_signal || c.top_signal}
              </span>
            </div>

            <div className="mt-2.5 flex items-start gap-2 border-t border-slate-100 pt-2.5 text-sm">
              <Icon.Arrow className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
              <span>
                <span className="font-medium text-slate-500">Next: </span>
                <span className="text-slate-800">{c.next_action}</span>
              </span>
            </div>
          </div>

          <div className="flex w-24 shrink-0 flex-col items-end">
            <div className="text-2xl font-semibold tabular-nums text-slate-900">{c.risk_score.toFixed(1)}</div>
            <div className="text-[10px] uppercase tracking-wide text-slate-400">risk score</div>
            <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
              <div className={`h-full rounded-full ${RISK_STYLES[c.risk_level].bar}`} style={{ width: `${meterPct}%` }} />
            </div>
            <div className="mt-3 space-y-1 text-right text-[11px] text-slate-400">
              <div className="flex items-center justify-end gap-1">
                <Icon.Inbox className="h-3.5 w-3.5" /> {c.open_issue_count} open
              </div>
              <div className="flex items-center justify-end gap-1">
                <Icon.Clock className="h-3.5 w-3.5" /> {relativeTime(c.last_activity)}
              </div>
            </div>
            <div className="mt-3 flex items-center gap-1 text-[11px] font-medium text-slate-500 opacity-0 transition group-hover:opacity-100">
              Open <Icon.Arrow className="h-3.5 w-3.5" />
            </div>
          </div>
        </div>
      </Link>
    </li>
  );
}

function MiniMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="mini-metric rounded-lg border border-slate-200/80 bg-white/70 px-3 py-2">
      <div className="text-[10px] font-medium uppercase tracking-wide text-slate-400">{label}</div>
      <div className="mt-0.5 truncate text-sm font-semibold text-slate-800">{value}</div>
    </div>
  );
}

function dateValue(iso: string | null): number {
  return iso ? new Date(iso).getTime() : 0;
}

function latestDate(values: Array<string | null>): string | null {
  const latest = values.reduce((max, value) => Math.max(max, dateValue(value)), 0);
  return latest ? new Date(latest).toISOString() : null;
}

function SkeletonList() {
  return (
    <div className="space-y-3">
      {[0, 1, 2, 3].map((i) => (
        <div key={i} className="h-32 animate-pulse rounded-2xl border border-slate-200 bg-white/60" />
      ))}
    </div>
  );
}

function ErrorBox({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      Could not reach the API ({message}). Is the backend running on :8000?
    </div>
  );
}

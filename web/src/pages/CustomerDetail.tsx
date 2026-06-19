import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { fetchCustomer, type IssueDetail, type Signal } from "../api";
import { RiskBadge, RiskMeter, SentimentChip, SeverityTag, Icon, relativeTime } from "../ui";

export default function CustomerDetail() {
  const { id } = useParams();
  const { data: c, isLoading, error } = useQuery({
    queryKey: ["customers", id],
    queryFn: () => fetchCustomer(id!),
    enabled: !!id,
    refetchInterval: 5000, // SSE-driven; polling fallback ensures liveness
  });

  if (error) return <p className="text-sm text-red-600">Failed to load customer.</p>;
  if (isLoading || !c) return <div className="h-64 animate-pulse rounded-2xl bg-white/60" />;

  return (
    <div className="animate-in">
      <Link to="/" className="inline-flex items-center gap-1 text-sm text-slate-500 transition hover:text-slate-800">
        <Icon.Arrow className="h-4 w-4 rotate-180" />
        Back to dashboard
      </Link>

      {/* Header card: identity + risk meter + the call to action together. */}
      <div className="card mt-3 overflow-hidden">
        <div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-3">
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{c.name}</h1>
              <RiskBadge level={c.risk_level} />
            </div>
            <div className="mt-1 text-sm text-slate-400">
              {c.plan} · {c.segment} · {c.open_issue_count} open issue{c.open_issue_count === 1 ? "" : "s"} · last activity {relativeTime(c.last_activity)}
            </div>
          </div>
          <div className="w-full sm:w-56">
            <RiskMeter level={c.risk_level} score={c.risk_score} />
          </div>
        </div>

        {/* Recommended next action — the FDE's call to action, in the brand voice */}
        <div className="brand-gradient flex items-start gap-3 p-5 text-white">
          <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white/15">
            <Icon.Arrow className="h-4 w-4" />
          </span>
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-white/70">Recommended next step</div>
            <div className="mt-0.5 text-base leading-snug">{c.next_action}</div>
          </div>
        </div>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        {/* Why flagged */}
        <section className="lg:col-span-2">
          <h2 className="mb-2 text-sm font-semibold text-slate-700">Why flagged</h2>
          <div className="card p-4">
            <p className="text-sm leading-relaxed text-slate-700">{c.explanation}</p>
            <p className="mt-2 flex items-start gap-1.5 text-xs text-slate-500">
              <Icon.Signal className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
              <span>
                <span className="font-medium text-slate-400">Most relevant signal: </span>
                {c.most_relevant_signal || c.top_signal}
              </span>
            </p>
            <div className="mt-4 space-y-3">
              {c.signals.length === 0 && (
                <p className="text-sm text-slate-400">No risk signals — healthy account.</p>
              )}
              {c.signals.map((s) => (
                <SignalBar key={s.key} s={s} />
              ))}
            </div>
          </div>
        </section>

        {/* Grouped issues + timeline */}
        <div className="space-y-6 lg:col-span-3">
          <section>
            <h2 className="mb-2 text-sm font-semibold text-slate-700">
              Grouped issues <span className="font-normal text-slate-400">({c.issues.length})</span>
            </h2>
            <div className="space-y-3">
              {c.issues.length === 0 && (
                <p className="card p-4 text-sm text-slate-400">No open issues. Recent activity is casual or positive.</p>
              )}
              {c.issues.map((i) => (
                <IssueCard key={i.id} issue={i} />
              ))}
            </div>
          </section>

          <section>
            <h2 className="mb-2 text-sm font-semibold text-slate-700">Recent activity</h2>
            <div className="card overflow-hidden">
              <ul className="divide-y divide-slate-100">
                {c.timeline.map((e) => (
                  <li key={e.id} className="px-4 py-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-slate-500">
                        {e.author || (e.kind === "system" ? "system" : "—")}
                      </span>
                      <span className="flex items-center gap-2 text-[11px] text-slate-400">
                        <SentimentChip value={e.sentiment} />
                        {relativeTime(e.ts)}
                      </span>
                    </div>
                    <p className="mt-0.5 text-sm text-slate-700">{e.text}</p>
                  </li>
                ))}
              </ul>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}

function SignalBar({ s }: { s: Signal }) {
  const width = Math.min(100, (s.points / 4) * 100);
  return (
    <div>
      <div className="flex items-baseline justify-between text-sm">
        <span className="font-medium text-slate-700">{s.label}</span>
        <span className="tabular-nums text-xs text-slate-400">+{s.points}</span>
      </div>
      <div className="mt-1 h-1.5 w-full rounded-full bg-slate-100">
        <div className="brand-gradient h-1.5 rounded-full transition-all duration-500" style={{ width: `${width}%` }} />
      </div>
      <p className="mt-1 text-xs leading-relaxed text-slate-500">{s.detail}</p>
    </div>
  );
}

function IssueCard({ issue }: { issue: IssueDetail }) {
  const [open, setOpen] = useState(issue.events.length > 1);
  return (
    <div className="card p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-medium text-slate-800">{issue.title}</h3>
            {issue.mention_count > 1 && (
              <span className="rounded-full bg-slate-900 px-2 py-0.5 text-[11px] font-semibold text-white">
                {issue.mention_count}× mentioned
              </span>
            )}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-400">
            <SeverityTag severity={issue.severity} />
            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-500">{issue.category ?? "uncategorized"}</span>
            <span className="capitalize">{issue.status}</span>
            <span>· first seen {relativeTime(issue.first_seen)}</span>
          </div>
        </div>
        {issue.events.length > 1 && (
          <button
            onClick={() => setOpen((o) => !o)}
            className="flex shrink-0 items-center gap-1 text-xs font-medium text-slate-500 transition hover:text-slate-800"
          >
            {open ? "Hide" : `Show ${issue.events.length} messages`}
            <Icon.Chevron className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`} />
          </button>
        )}
      </div>

      {open && (
        <ul className="mt-3 space-y-2 border-l-2 border-slate-100 pl-3">
          {issue.events.map((e) => (
            <li key={e.id} className="text-sm">
              <div className="flex items-center gap-2 text-[11px] text-slate-400">
                {e.author || "system"} · {relativeTime(e.ts)} <SentimentChip value={e.sentiment} />
              </div>
              <p className="text-slate-700">{e.text}</p>
            </li>
          ))}
        </ul>
      )}
      {!open && issue.events.length === 1 && issue.events[0] && (
        <p className="mt-2 text-sm italic text-slate-600">“{issue.events[0].text}”</p>
      )}
    </div>
  );
}

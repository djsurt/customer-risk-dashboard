import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchCustomers, fetchScenarios, postEvent, runScenario } from "../api";
import { Icon } from "../ui";

/**
 * DemoDock is a developer/demo affordance — NOT part of the product surface.
 * It lives in a floating, clearly-labeled dock pinned to the bottom-right so
 * the dashboard reads like a real FDE tool. Firing a scenario POSTs to the
 * same /api/events ingest path a real Slack Events receiver would use; the
 * dashboard then updates over SSE within ~1s.
 */
export default function DemoDock() {
  const [open, setOpen] = useState(false);
  const { data: scenarios } = useQuery({ queryKey: ["scenarios"], queryFn: fetchScenarios });
  const { data: customers } = useQuery({ queryKey: ["customers"], queryFn: fetchCustomers });
  const [busy, setBusy] = useState<string | null>(null);
  const [customCustomer, setCustomCustomer] = useState("acme");
  const [customText, setCustomText] = useState("We are still blocked and need an update today.");
  const [customBusy, setCustomBusy] = useState(false);

  async function fire(id: string) {
    setBusy(id);
    try {
      await runScenario(id);
    } finally {
      setTimeout(() => setBusy(null), 600);
    }
  }

  async function sendCustom() {
    const text = customText.trim();
    if (!text || !customCustomer) return;
    setCustomBusy(true);
    try {
      await postEvent(customCustomer, text);
      setCustomText("");
    } finally {
      setTimeout(() => setCustomBusy(false), 600);
    }
  }

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="fixed bottom-5 right-5 z-20 flex items-center gap-2 rounded-full border border-slate-200 bg-white/90 px-3.5 py-2 text-sm font-medium text-slate-600 shadow-sm backdrop-blur transition hover:border-slate-300 hover:text-slate-900"
      >
        <Icon.Sliders className="h-4 w-4" />
        Inject live events
      </button>
    );
  }

  return (
    <div className="animate-in fixed bottom-5 right-5 z-20 w-[340px] rounded-xl border border-slate-200 bg-white shadow-lg shadow-slate-900/10">
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-slate-100 text-slate-500">
            <Icon.Sliders className="h-3.5 w-3.5" />
          </span>
          <div className="leading-tight">
            <div className="text-sm font-semibold text-slate-800">Inject live events</div>
            <div className="text-[10px] uppercase tracking-wide text-slate-400">simulated source</div>
          </div>
        </div>
        <button onClick={() => setOpen(false)} className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600">
          <Icon.Close className="h-4 w-4" />
        </button>
      </div>

      <div className="px-4 py-3">
        <p className="mb-3 text-xs leading-relaxed text-slate-500">
          Inject Slack-shaped events into the ingest pipeline. The dashboard reflects the new risk within ~1s.
        </p>
        <div className="space-y-2">
          {scenarios?.map((s) => (
            <button
              key={s.id}
              onClick={() => fire(s.id)}
              disabled={busy === s.id}
              title={s.description}
              className="group flex w-full items-center justify-between rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-sm transition hover:border-slate-300 hover:bg-slate-50 disabled:opacity-50"
            >
              <span className="min-w-0">
                <span className="block truncate font-medium text-slate-700">{s.label}</span>
                <span className="block truncate text-[11px] text-slate-400">{s.event_count} event{s.event_count > 1 ? "s" : ""}</span>
              </span>
              <span className="ml-2 shrink-0 text-slate-500">
                {busy === s.id ? (
                  <span className="text-[11px] font-medium">Sending…</span>
                ) : (
                  <Icon.Bolt className="h-4 w-4 opacity-60 transition group-hover:opacity-100" />
                )}
              </span>
            </button>
          ))}
        </div>

        <div className="mt-4 border-t border-slate-100 pt-3">
          <div className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-slate-400">Custom event</div>
          <div className="space-y-2">
            <label className="relative block">
              <select
                value={customCustomer}
                onChange={(e) => setCustomCustomer(e.target.value)}
                className="h-9 w-full appearance-none rounded-lg border border-slate-200 bg-white px-3 pr-8 text-sm text-slate-700 outline-none transition focus:border-slate-300"
              >
                {(customers ?? []).map((c) => (
                  <option key={c.external_id} value={c.external_id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <Icon.Chevron className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            </label>
            <textarea
              value={customText}
              onChange={(e) => setCustomText(e.target.value)}
              rows={3}
              placeholder="Type a reviewer test message..."
              className="w-full resize-none rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 outline-none transition placeholder:text-slate-400 focus:border-slate-300"
            />
            <button
              onClick={sendCustom}
              disabled={customBusy || !customText.trim() || !customCustomer}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-200 bg-slate-900 px-3 py-2 text-sm font-medium text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {customBusy ? "Sending..." : "Send custom event"}
              {!customBusy && <Icon.Arrow className="h-4 w-4" />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

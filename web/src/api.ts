import { useEffect } from "react";

export type RiskLevel = "high" | "medium" | "low";

export interface Signal {
  key: string;
  label: string;
  detail: string;
  points: number;
}

export interface EventBrief {
  id: number;
  author: string;
  text: string;
  ts: string | null;
  kind: string;
  category: string | null;
  sentiment: number | null;
  is_actionable: boolean | null;
  issue_id: number | null;
}

export interface IssueDetail {
  id: number;
  title: string;
  category: string | null;
  status: string;
  severity: number;
  mention_count: number;
  first_seen: string | null;
  last_seen: string | null;
  events: EventBrief[];
}

export interface CustomerSummary {
  id: number;
  external_id: string;
  name: string;
  plan: string;
  segment: string;
  risk_level: RiskLevel;
  risk_score: number;
  explanation: string;
  top_signal: string;
  next_action: string;
  most_relevant_signal: string;
  open_issue_count: number;
  last_activity: string | null;
  computed_at: string | null;
}

export interface CustomerDetail extends CustomerSummary {
  signals: Signal[];
  issues: IssueDetail[];
  timeline: EventBrief[];
}

export interface Scenario {
  id: string;
  label: string;
  description: string;
  event_count: number;
}

async function getJSON<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json() as Promise<T>;
}

export const fetchCustomers = () => getJSON<CustomerSummary[]>("/api/customers");
export const fetchCustomer = (id: number | string) =>
  getJSON<CustomerDetail>(`/api/customers/${id}`);
export const fetchScenarios = () => getJSON<Scenario[]>("/api/simulate/scenarios");

export async function runScenario(id: string): Promise<void> {
  const res = await fetch(`/api/simulate/${id}`, { method: "POST" });
  if (!res.ok) throw new Error(`scenario failed: ${res.status}`);
}

export async function postEvent(customerId: string, text: string, author = "reviewer@example.com"): Promise<void> {
  const res = await fetch("/api/events", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      events: [{ customer_external_id: customerId, text, author }],
    }),
  });
  if (!res.ok) throw new Error(`ingest failed: ${res.status}`);
}

/** Subscribe to backend SSE; calls onUpdate whenever risk is recomputed. */
export function useEventStream(onUpdate: () => void, onStatus?: (ok: boolean) => void) {
  useEffect(() => {
    const es = new EventSource("/api/stream");
    es.addEventListener("ping", () => onStatus?.(true));
    es.addEventListener("update", () => onUpdate());
    es.onerror = () => onStatus?.(false);
    return () => es.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
}

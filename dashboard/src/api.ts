const API_BASE =
  (import.meta.env.VITE_API_BASE as string | undefined) ?? "http://localhost:8000";

export interface CallEntry {
  id: string;
  ts: string;
  client_id: string | null;
  tool_name: string;
  method: string;
  status: "ok" | "error" | "rejected" | "flagged";
  latency_ms: number | null;
  error_msg: string | null;
}

export interface ToolStats {
  tool_name: string;
  count: number;
  error_count: number;
  error_rate: number;
  p50_latency_ms: number | null;
  p95_latency_ms: number | null;
  mean_latency_ms: number | null;
}

export interface StatsResponse {
  window: string;
  since: string;
  total_calls: number;
  error_count: number;
  flagged_count: number;
  by_tool: ToolStats[];
}

export interface AnomalyEntry {
  id: string;
  audit_log_id: string;
  ts: string;
  detector: string;
  signal: string;
  severity: "low" | "medium" | "high";
}

export interface PolicyEntry {
  id: string;
  client_id: string;
  tool_name: string;
  action: "allow" | "deny";
  created_at: string;
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export const api = {
  calls: (limit = 50) => getJson<CallEntry[]>(`/api/calls?limit=${limit}`),
  stats: (window = "1h") => getJson<StatsResponse>(`/api/calls/stats?window=${window}`),
  anomalies: (limit = 20) => getJson<AnomalyEntry[]>(`/api/anomalies?limit=${limit}`),
  policies: () => getJson<PolicyEntry[]>(`/api/policies`),
  createPolicy: (p: { client_id: string; tool_name: string; action: "allow" | "deny" }) =>
    postJson<PolicyEntry>(`/api/policies`, p),
};

import { useEffect, useState } from "react";
import { api, type CallEntry } from "../api";

const STATUS_COLORS: Record<CallEntry["status"], string> = {
  ok: "text-emerald-400",
  error: "text-rose-400",
  rejected: "text-amber-400",
  flagged: "text-fuchsia-400",
};

export function LiveFeed() {
  const [calls, setCalls] = useState<CallEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const data = await api.calls(100);
        if (alive) {
          setCalls(data);
          setError(null);
        }
      } catch (e) {
        if (alive) setError(String(e));
      }
    };
    tick();
    const id = setInterval(tick, 3000);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, []);

  if (error) {
    return <div className="text-rose-400">Failed to load feed: {error}</div>;
  }

  return (
    <div className="bg-panel border border-edge rounded-lg overflow-hidden">
      <table className="w-full text-sm">
        <thead className="bg-edge text-slate-300 text-xs uppercase tracking-wide">
          <tr>
            <th className="text-left px-3 py-2 font-medium">When</th>
            <th className="text-left px-3 py-2 font-medium">Client</th>
            <th className="text-left px-3 py-2 font-medium">Method</th>
            <th className="text-left px-3 py-2 font-medium">Tool</th>
            <th className="text-left px-3 py-2 font-medium">Status</th>
            <th className="text-right px-3 py-2 font-medium">Latency</th>
          </tr>
        </thead>
        <tbody>
          {calls.length === 0 && (
            <tr>
              <td colSpan={6} className="px-3 py-6 text-center text-slate-500">
                No calls yet. Send a request through the proxy.
              </td>
            </tr>
          )}
          {calls.map((c) => (
            <tr key={c.id} className="border-t border-edge hover:bg-edge/40">
              <td className="px-3 py-2 text-slate-400 whitespace-nowrap">
                {new Date(c.ts).toLocaleTimeString()}
              </td>
              <td className="px-3 py-2 font-mono text-xs">{c.client_id ?? "-"}</td>
              <td className="px-3 py-2 font-mono text-xs">{c.method}</td>
              <td className="px-3 py-2 font-mono text-xs">{c.tool_name}</td>
              <td className={`px-3 py-2 font-medium ${STATUS_COLORS[c.status]}`}>
                {c.status}
              </td>
              <td className="px-3 py-2 text-right tabular-nums text-slate-300">
                {c.latency_ms == null ? "—" : `${c.latency_ms}ms`}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

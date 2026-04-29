import { useEffect, useState } from "react";
import { api, type AnomalyEntry } from "../api";

const SEVERITY_COLOR: Record<AnomalyEntry["severity"], string> = {
  low: "text-amber-300",
  medium: "text-orange-400",
  high: "text-rose-400",
};

export function Anomalies() {
  const [items, setItems] = useState<AnomalyEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const data = await api.anomalies(50);
        if (alive) {
          setItems(data);
          setError(null);
        }
      } catch (e) {
        if (alive) setError(String(e));
      }
    };
    tick();
    const id = setInterval(tick, 5000);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, []);

  if (error) return <div className="text-rose-400">Failed to load anomalies: {error}</div>;

  return (
    <div className="space-y-3">
      {items.length === 0 && (
        <div className="bg-panel border border-edge rounded-lg p-8 text-center text-slate-500">
          No anomalies detected.
        </div>
      )}
      {items.map((a) => (
        <div key={a.id} className="bg-panel border border-edge rounded-lg p-4">
          <div className="flex items-center gap-3 text-xs">
            <span className={`font-semibold uppercase ${SEVERITY_COLOR[a.severity]}`}>
              {a.severity}
            </span>
            <span className="text-slate-400">{new Date(a.ts).toLocaleString()}</span>
            <span className="text-slate-500 font-mono">{a.detector}</span>
            <span className="ml-auto text-slate-500 font-mono">
              audit: {a.audit_log_id.slice(0, 8)}
            </span>
          </div>
          <div className="mt-2 text-sm text-slate-200 font-mono break-all">{a.signal}</div>
        </div>
      ))}
    </div>
  );
}

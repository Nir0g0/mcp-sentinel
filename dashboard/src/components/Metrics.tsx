import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, type StatsResponse } from "../api";

const WINDOWS = ["5m", "15m", "1h", "6h", "24h", "7d"] as const;

export function Metrics() {
  const [window, setWindow] = useState<(typeof WINDOWS)[number]>("1h");
  const [stats, setStats] = useState<StatsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const data = await api.stats(window);
        if (alive) {
          setStats(data);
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
  }, [window]);

  if (error) return <div className="text-rose-400">Failed to load metrics: {error}</div>;
  if (!stats) return <div className="text-slate-400">Loading…</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <span className="text-sm text-slate-400">Window:</span>
        {WINDOWS.map((w) => (
          <button
            key={w}
            onClick={() => setWindow(w)}
            className={`px-2.5 py-1 rounded text-xs ${
              window === w ? "bg-accent text-ink" : "bg-edge text-slate-300 hover:bg-edge/70"
            }`}
          >
            {w}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-3 gap-4">
        <Card label="Total calls" value={stats.total_calls} />
        <Card label="Errors" value={stats.error_count} accent="rose" />
        <Card label="Flagged" value={stats.flagged_count} accent="fuchsia" />
      </div>

      <div className="bg-panel border border-edge rounded-lg p-4">
        <h3 className="text-sm font-medium text-slate-300 mb-2">Calls per tool</h3>
        <div style={{ width: "100%", height: 280 }}>
          <ResponsiveContainer>
            <BarChart data={stats.by_tool}>
              <CartesianGrid stroke="#1f242c" strokeDasharray="3 3" />
              <XAxis dataKey="tool_name" stroke="#94a3b8" tick={{ fontSize: 11 }} />
              <YAxis stroke="#94a3b8" tick={{ fontSize: 11 }} />
              <Tooltip
                contentStyle={{ background: "#13161b", border: "1px solid #1f242c" }}
                cursor={{ fill: "rgba(94,234,212,0.06)" }}
              />
              <Bar dataKey="count" fill="#5eead4" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="bg-panel border border-edge rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-edge text-slate-300 text-xs uppercase tracking-wide">
            <tr>
              <th className="text-left px-3 py-2 font-medium">Tool</th>
              <th className="text-right px-3 py-2 font-medium">Calls</th>
              <th className="text-right px-3 py-2 font-medium">Errors</th>
              <th className="text-right px-3 py-2 font-medium">Err rate</th>
              <th className="text-right px-3 py-2 font-medium">p50</th>
              <th className="text-right px-3 py-2 font-medium">p95</th>
            </tr>
          </thead>
          <tbody>
            {stats.by_tool.map((t) => (
              <tr key={t.tool_name} className="border-t border-edge">
                <td className="px-3 py-2 font-mono text-xs">{t.tool_name}</td>
                <td className="px-3 py-2 text-right tabular-nums">{t.count}</td>
                <td className="px-3 py-2 text-right tabular-nums">{t.error_count}</td>
                <td className="px-3 py-2 text-right tabular-nums">
                  {(t.error_rate * 100).toFixed(1)}%
                </td>
                <td className="px-3 py-2 text-right tabular-nums">
                  {fmtMs(t.p50_latency_ms)}
                </td>
                <td className="px-3 py-2 text-right tabular-nums">
                  {fmtMs(t.p95_latency_ms)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Card({
  label,
  value,
  accent = "accent",
}: {
  label: string;
  value: number;
  accent?: "accent" | "rose" | "fuchsia";
}) {
  const colors = {
    accent: "text-accent",
    rose: "text-rose-400",
    fuchsia: "text-fuchsia-400",
  };
  return (
    <div className="bg-panel border border-edge rounded-lg p-4">
      <div className="text-xs uppercase tracking-wide text-slate-400">{label}</div>
      <div className={`mt-1 text-2xl font-semibold ${colors[accent]}`}>{value}</div>
    </div>
  );
}

function fmtMs(v: number | null) {
  if (v == null) return "—";
  return `${v.toFixed(0)}ms`;
}

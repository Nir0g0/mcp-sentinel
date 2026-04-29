import { useState } from "react";
import { LiveFeed } from "./components/LiveFeed";
import { Metrics } from "./components/Metrics";
import { Anomalies } from "./components/Anomalies";
import { Policies } from "./components/Policies";

type Tab = "feed" | "metrics" | "anomalies" | "policies";

const TABS: { id: Tab; label: string }[] = [
  { id: "feed", label: "Live feed" },
  { id: "metrics", label: "Metrics" },
  { id: "anomalies", label: "Anomalies" },
  { id: "policies", label: "Policies" },
];

export default function App() {
  const [tab, setTab] = useState<Tab>("feed");

  return (
    <div className="flex flex-col h-full">
      <header className="border-b border-edge bg-panel px-6 py-4 flex items-center gap-4">
        <h1 className="text-lg font-semibold tracking-tight">
          MCP <span className="text-accent">Sentinel</span>
        </h1>
        <span className="text-xs text-slate-400">
          security &amp; observability for MCP servers
        </span>
        <nav className="ml-auto flex gap-1">
          {TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`px-3 py-1.5 rounded text-sm transition ${
                tab === t.id
                  ? "bg-accent text-ink font-medium"
                  : "text-slate-300 hover:bg-edge"
              }`}
            >
              {t.label}
            </button>
          ))}
        </nav>
      </header>
      <main className="flex-1 overflow-auto p-6">
        {tab === "feed" && <LiveFeed />}
        {tab === "metrics" && <Metrics />}
        {tab === "anomalies" && <Anomalies />}
        {tab === "policies" && <Policies />}
      </main>
    </div>
  );
}

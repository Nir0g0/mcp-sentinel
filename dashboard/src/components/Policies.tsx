import { FormEvent, useEffect, useState } from "react";
import { api, type PolicyEntry } from "../api";

export function Policies() {
  const [items, setItems] = useState<PolicyEntry[]>([]);
  const [clientId, setClientId] = useState("*");
  const [toolName, setToolName] = useState("");
  const [action, setAction] = useState<"allow" | "deny">("deny");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const refresh = async () => {
    try {
      const data = await api.policies();
      setItems(data);
      setError(null);
    } catch (e) {
      setError(String(e));
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!toolName.trim()) return;
    setSubmitting(true);
    try {
      await api.createPolicy({ client_id: clientId, tool_name: toolName, action });
      setToolName("");
      await refresh();
    } catch (err) {
      setError(String(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <form
        onSubmit={onSubmit}
        className="bg-panel border border-edge rounded-lg p-4 flex flex-wrap gap-3 items-end"
      >
        <div className="flex flex-col">
          <label className="text-xs text-slate-400 mb-1">Client ID</label>
          <input
            value={clientId}
            onChange={(e) => setClientId(e.target.value)}
            className="bg-ink border border-edge rounded px-2 py-1 text-sm w-40 font-mono"
          />
        </div>
        <div className="flex flex-col">
          <label className="text-xs text-slate-400 mb-1">Tool name</label>
          <input
            value={toolName}
            onChange={(e) => setToolName(e.target.value)}
            placeholder="shell.exec"
            className="bg-ink border border-edge rounded px-2 py-1 text-sm w-64 font-mono"
          />
        </div>
        <div className="flex flex-col">
          <label className="text-xs text-slate-400 mb-1">Action</label>
          <select
            value={action}
            onChange={(e) => setAction(e.target.value as "allow" | "deny")}
            className="bg-ink border border-edge rounded px-2 py-1 text-sm"
          >
            <option value="deny">deny</option>
            <option value="allow">allow</option>
          </select>
        </div>
        <button
          type="submit"
          disabled={submitting || !toolName.trim()}
          className="bg-accent text-ink rounded px-3 py-1.5 text-sm font-medium disabled:opacity-50"
        >
          Add policy
        </button>
        {error && <span className="text-rose-400 text-xs">{error}</span>}
      </form>

      <div className="bg-panel border border-edge rounded-lg overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-edge text-slate-300 text-xs uppercase tracking-wide">
            <tr>
              <th className="text-left px-3 py-2 font-medium">Client</th>
              <th className="text-left px-3 py-2 font-medium">Tool</th>
              <th className="text-left px-3 py-2 font-medium">Action</th>
              <th className="text-left px-3 py-2 font-medium">Created</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 && (
              <tr>
                <td colSpan={4} className="px-3 py-6 text-center text-slate-500">
                  No policies. The proxy is allow-all by default.
                </td>
              </tr>
            )}
            {items.map((p) => (
              <tr key={p.id} className="border-t border-edge">
                <td className="px-3 py-2 font-mono text-xs">{p.client_id}</td>
                <td className="px-3 py-2 font-mono text-xs">{p.tool_name}</td>
                <td
                  className={`px-3 py-2 font-medium ${
                    p.action === "deny" ? "text-rose-400" : "text-emerald-400"
                  }`}
                >
                  {p.action}
                </td>
                <td className="px-3 py-2 text-slate-400">
                  {new Date(p.created_at).toLocaleString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

import React from "react";

const STATES = {
  pending:  { color: "bg-slate-200 text-slate-500", label: "queued" },
  running:  { color: "bg-brand-100 text-brand-700 animate-pulse", label: "running" },
  ok:       { color: "bg-emerald-100 text-emerald-700", label: "ok" },
  fail:     { color: "bg-red-100 text-red-700", label: "fail" },
  skipped:  { color: "bg-slate-100 text-slate-500", label: "skipped" },
};

export default function PipelineStatus({ steps }) {
  return (
    <ol className="space-y-3">
      {steps.map((s, i) => {
        const st = STATES[s.status] || STATES.pending;
        return (
          <li key={i} className="flex items-center gap-3 card py-3">
            <div className="w-8 h-8 rounded-full flex items-center justify-center font-semibold bg-slate-100 text-slate-700">
              {i + 1}
            </div>
            <div className="flex-1">
              <div className="font-medium text-slate-800">{s.title}</div>
              {s.detail && (
                <div className="text-sm text-slate-500 mono break-all">{s.detail}</div>
              )}
            </div>
            <span className={`badge ${st.color}`}>{st.label}</span>
          </li>
        );
      })}
    </ol>
  );
}

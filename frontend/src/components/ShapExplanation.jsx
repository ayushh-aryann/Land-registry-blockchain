import React from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";

export default function ShapExplanation({ shap = {}, reasons = [] }) {
  const data = Object.entries(shap).map(([f, v]) => ({ feature: f, value: +Number(v).toFixed(4) }));
  data.sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
  return (
    <div className="space-y-4">
      <div className="card">
        <div className="text-sm font-semibold text-slate-700 mb-2">SHAP feature contributions</div>
        <div className="h-56">
          <ResponsiveContainer>
            <BarChart layout="vertical" data={data} margin={{ left: 30 }}>
              <XAxis type="number" />
              <YAxis dataKey="feature" type="category" width={170} />
              <Tooltip />
              <Bar dataKey="value">
                {data.map((d, i) => (
                  <Cell key={i} fill={d.value < 0 ? "#10b981" : "#ef4444"} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      {reasons.length > 0 && (
        <div className="card">
          <div className="text-sm font-semibold text-slate-700 mb-2">Top reasons</div>
          <ul className="list-disc pl-5 text-sm text-slate-700 space-y-1">
            {reasons.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

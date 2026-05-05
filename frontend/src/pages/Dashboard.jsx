import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart, Bar, PieChart, Pie, LineChart, Line, XAxis, YAxis,
         Tooltip, ResponsiveContainer, Cell, CartesianGrid, Legend } from "recharts";
import api from "../utils/api.js";
import metrics from "../utils/model_metrics.json";

const PIE_COLORS = ["#10b981", "#ef4444"];

function StatCard({ label, value, sub, accent }) {
  return (
    <div className="card">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`text-3xl font-bold mt-1 ${accent || "text-slate-800"}`}>{value}</div>
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}

const DEMO = {
  total: 128,
  approved: 104,
  rejected: 24,
  approval_rate: 104 / 128,
  avg_risk: 0.214,
  trend: [
    { date: "04-28", approved: 12, rejected: 3 },
    { date: "04-29", approved: 15, rejected: 2 },
    { date: "04-30", approved: 18, rejected: 4 },
    { date: "05-01", approved: 14, rejected: 5 },
    { date: "05-02", approved: 16, rejected: 3 },
    { date: "05-03", approved: 17, rejected: 4 },
    { date: "05-04", approved: 12, rejected: 3 },
  ],
  risk_buckets: { low: 92, medium: 24, high: 12 },
  recent: [
    { id: 1, parcel_id: "PLT-2031-A", approved: true,  risk_score: 0.12, submitted_at: "2026-05-04" },
    { id: 2, parcel_id: "PLT-2031-B", approved: false, risk_score: 0.78, submitted_at: "2026-05-04" },
    { id: 3, parcel_id: "PLT-1989-C", approved: true,  risk_score: 0.21, submitted_at: "2026-05-03" },
    { id: 4, parcel_id: "PLT-1102-A", approved: true,  risk_score: 0.18, submitted_at: "2026-05-03" },
    { id: 5, parcel_id: "PLT-7745-D", approved: false, risk_score: 0.84, submitted_at: "2026-05-02" },
  ],
};

export default function Dashboard() {
  const [d, setD] = useState(null);
  const [demoMode, setDemoMode] = useState(false);

  useEffect(() => {
    api.get("/api/analytics/dashboard")
      .then(r => setD(r.data))
      .catch(() => { setD(DEMO); setDemoMode(true); });
  }, []);

  if (!d) return <div className="text-slate-500">Loading…</div>;

  const pie = [
    { name: "Approved", value: d.approved },
    { name: "Rejected", value: d.rejected },
  ];

  const m = metrics.headline;
  const pct = (x) => `${(x * 100).toFixed(2)}%`;

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Dashboard</h2>
          <p className="text-sm text-slate-500">
            Live overview of submissions, approvals and risk.
            {demoMode && <span className="ml-2 badge bg-amber-100 text-amber-700">demo data</span>}
          </p>
        </div>
        <Link to="/submit" className="btn btn-primary">+ New Submission</Link>
      </div>

      {/* AI Model Performance — REAL metrics from trained model */}
      <div className="card border-l-4 border-emerald-500">
        <div className="flex items-end justify-between mb-3">
          <div>
            <div className="text-sm font-semibold text-slate-700">AI Fraud Detector — Model Performance</div>
            <div className="text-xs text-slate-500">
              {metrics.primary === "xgboost" ? "XGBoost" : "Random Forest"} ·
              trained on {metrics.n_train.toLocaleString()} samples ·
              evaluated on {metrics.n_test.toLocaleString()} held-out samples
            </div>
          </div>
          <div className="text-xs text-slate-400">5-fold CV mean accuracy: {pct(metrics.cv_mean_accuracy)}</div>
        </div>
        <div className="grid md:grid-cols-5 gap-3">
          <StatCard label="Accuracy"  value={pct(m.accuracy)}  accent="text-emerald-600" />
          <StatCard label="ROC-AUC"   value={m.roc_auc.toFixed(4)} accent="text-emerald-600" />
          <StatCard label="Precision" value={pct(m.precision)} />
          <StatCard label="Recall"    value={pct(m.recall)} />
          <StatCard label="F1 Score"  value={pct(m.f1)} />
        </div>
      </div>

      <div className="grid md:grid-cols-4 gap-4">
        <StatCard label="Total Submissions" value={d.total} />
        <StatCard label="Approved" value={d.approved} sub={`${(d.approval_rate*100).toFixed(1)}%`} />
        <StatCard label="Rejected" value={d.rejected} />
        <StatCard label="Avg Risk Score" value={d.avg_risk.toFixed(3)} />
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <div className="card lg:col-span-2">
          <div className="text-sm font-semibold text-slate-700 mb-2">Submissions per day (7d)</div>
          <div className="h-64">
            <ResponsiveContainer>
              <BarChart data={d.trend}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Bar dataKey="approved" stackId="a" fill="#10b981" />
                <Bar dataKey="rejected" stackId="a" fill="#ef4444" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <div className="text-sm font-semibold text-slate-700 mb-2">Approved vs Rejected</div>
          <div className="h-64">
            <ResponsiveContainer>
              <PieChart>
                <Pie data={pie} dataKey="value" nameKey="name" innerRadius={50} outerRadius={90} label>
                  {pie.map((_, i) => <Cell key={i} fill={PIE_COLORS[i]} />)}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <div className="card lg:col-span-2">
          <div className="text-sm font-semibold text-slate-700 mb-2">5-fold cross-validation (real)</div>
          <div className="h-64">
            <ResponsiveContainer>
              <LineChart data={metrics.cv_folds}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="fold" tickFormatter={(v) => `F${v}`} />
                <YAxis domain={[0.9, 1.0]} tickFormatter={(v) => v.toFixed(2)} />
                <Tooltip formatter={(v) => Number(v).toFixed(4)} />
                <Legend />
                <Line type="monotone" dataKey="accuracy" stroke="#10b981" strokeWidth={2} dot />
                <Line type="monotone" dataKey="auc"      stroke="#3b82f6" strokeWidth={2} dot />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <div className="text-sm font-semibold text-slate-700 mb-2">Risk score distribution</div>
          <div className="grid grid-cols-3 gap-3">
            {Object.entries(d.risk_buckets).map(([k, v]) => (
              <div key={k} className="p-4 rounded-lg bg-slate-50">
                <div className="text-xs text-slate-500">{k}</div>
                <div className="text-2xl font-bold">{v}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="text-sm font-semibold text-slate-700 mb-2">Recent submissions</div>
        <table className="w-full text-sm">
          <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="py-2">Parcel</th>
              <th>Status</th>
              <th>Risk</th>
              <th>Submitted</th>
            </tr>
          </thead>
          <tbody>
            {d.recent.map(r => (
              <tr key={r.id} className="border-t border-slate-100">
                <td className="py-2 mono">{r.parcel_id}</td>
                <td>
                  <span className={`badge ${r.approved ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>
                    {r.approved ? "approved" : "rejected"}
                  </span>
                </td>
                <td>{Number(r.risk_score).toFixed(3)}</td>
                <td className="text-slate-500">{r.submitted_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

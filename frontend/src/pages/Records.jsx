import React, { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import api from "../utils/api.js";

export default function Records() {
  const [rows, setRows] = useState([]);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [minRisk, setMinRisk] = useState("");
  const [maxRisk, setMaxRisk] = useState("");

  async function load() {
    const params = {};
    if (status) params.status = status;
    if (minRisk) params.min_risk = minRisk;
    if (maxRisk) params.max_risk = maxRisk;
    const { data } = await api.get("/api/land/records", { params });
    setRows(data.records);
  }
  useEffect(() => { load(); }, [status, minRisk, maxRisk]);

  const filtered = useMemo(() => {
    if (!q) return rows;
    const s = q.toLowerCase();
    return rows.filter(r =>
      r.parcel_id.toLowerCase().includes(s) ||
      (r.location || "").toLowerCase().includes(s) ||
      (r.seller_name || "").toLowerCase().includes(s) ||
      (r.buyer_name  || "").toLowerCase().includes(s)
    );
  }, [rows, q]);

  return (
    <div className="space-y-4">
      <div className="flex items-end justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Records</h2>
          <p className="text-sm text-slate-500">Filter, search and inspect every submission.</p>
        </div>
      </div>

      <div className="card">
        <div className="grid md:grid-cols-4 gap-3">
          <input className="input" placeholder="Search parcel / owner / location"
                 value={q} onChange={e => setQ(e.target.value)} />
          <select className="input" value={status} onChange={e => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </select>
          <input className="input" type="number" step="0.01" placeholder="Min risk"
                 value={minRisk} onChange={e => setMinRisk(e.target.value)} />
          <input className="input" type="number" step="0.01" placeholder="Max risk"
                 value={maxRisk} onChange={e => setMaxRisk(e.target.value)} />
        </div>
      </div>

      <div className="card overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="py-2">Parcel</th>
              <th>Seller → Buyer</th>
              <th>Location</th>
              <th>Status</th>
              <th>Risk</th>
              <th>Date</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map(r => (
              <tr key={r.id} className="border-t border-slate-100 hover:bg-slate-50">
                <td className="py-2 mono">{r.parcel_id}</td>
                <td>{r.seller_name} → {r.buyer_name}</td>
                <td className="text-slate-500">{r.location}</td>
                <td>
                  <span className={`badge ${r.approved ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>
                    {r.approved ? "approved" : "rejected"}
                  </span>
                </td>
                <td className="mono">{Number(r.risk_score).toFixed(3)}</td>
                <td className="text-slate-500">{r.submitted_at}</td>
                <td>
                  <Link to={`/records/${r.id}`} className="text-brand-600 hover:underline">Detail</Link>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr><td colSpan="7" className="py-6 text-center text-slate-500">No records.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

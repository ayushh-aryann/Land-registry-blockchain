import React, { useEffect, useMemo, useState } from "react";
import api from "../utils/api.js";
import toast from "react-hot-toast";

function toCSV(rows) {
  if (!rows.length) return "";
  const cols = ["id","parcel_id","submitter_user_id","approved","risk_score","fraud_score",
                "nlp_score","vision_score","decision_reason","fabric_tx_hash",
                "eth_anchor_tx","deed_ipfs_cid","submitted_at"];
  const header = cols.join(",");
  const body = rows.map(r => cols.map(c => JSON.stringify(r[c] ?? "")).join(",")).join("\n");
  return header + "\n" + body;
}

export default function AuditTrail() {
  const [rows, setRows] = useState([]);
  const [q, setQ] = useState("");

  useEffect(() => { api.get("/api/land/audit").then(r => setRows(r.data.records)); }, []);

  const filtered = useMemo(() => {
    if (!q) return rows;
    const s = q.toLowerCase();
    return rows.filter(r =>
      JSON.stringify(r).toLowerCase().includes(s)
    );
  }, [rows, q]);

  function exportCSV() {
    const blob = new Blob([toCSV(filtered)], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `audit_trail_${new Date().toISOString().slice(0,10)}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
    toast.success("Exported");
  }

  return (
    <div className="space-y-4">
      <div className="flex items-end justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Audit Trail</h2>
          <p className="text-sm text-slate-500">Full history of every submission, approved or rejected.</p>
        </div>
        <button className="btn btn-primary" onClick={exportCSV}>Export CSV</button>
      </div>

      <div className="card">
        <input className="input" placeholder="Search anything…"
               value={q} onChange={e => setQ(e.target.value)} />
      </div>

      <div className="card overflow-x-auto">
        <table className="w-full text-xs">
          <thead className="text-left uppercase text-slate-500">
            <tr>
              <th className="py-2">Time</th>
              <th>User</th>
              <th>Parcel</th>
              <th>Decision</th>
              <th>Risk</th>
              <th>Fraud</th>
              <th>NLP</th>
              <th>Vision</th>
              <th>Flagged by</th>
              <th>Reason</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map(r => {
              const flagged = [];
              if (r.fraud_score  >= 0.5) flagged.push("fraud");
              if (r.nlp_score    >= 0.4) flagged.push("nlp");
              if (r.vision_score >= 0.5) flagged.push("vision");
              return (
                <tr key={r.id} className="border-t border-slate-100">
                  <td className="py-2 text-slate-500">{r.submitted_at}</td>
                  <td>#{r.submitter_user_id}</td>
                  <td className="mono">{r.parcel_id}</td>
                  <td>
                    <span className={`badge ${r.approved ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>
                      {r.approved ? "approved" : "rejected"}
                    </span>
                  </td>
                  <td className="mono">{Number(r.risk_score).toFixed(3)}</td>
                  <td className="mono">{Number(r.fraud_score).toFixed(3)}</td>
                  <td className="mono">{Number(r.nlp_score).toFixed(3)}</td>
                  <td className="mono">{Number(r.vision_score).toFixed(3)}</td>
                  <td>{flagged.join(", ") || "—"}</td>
                  <td className="text-slate-600 max-w-xs truncate">{r.decision_reason}</td>
                </tr>
              );
            })}
            {filtered.length === 0 && (
              <tr><td colSpan="10" className="py-6 text-center text-slate-500">No records.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

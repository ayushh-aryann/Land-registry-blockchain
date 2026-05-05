import React, { useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";

export default function Verify() {
  const [parcelId, setParcelId] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function go(e) {
    e.preventDefault();
    setBusy(true); setErr(""); setResult(null);
    try {
      // Public endpoint - no JWT
      const { data } = await axios.get(`/api/land/verify/${encodeURIComponent(parcelId)}`);
      setResult(data);
    } catch (e2) { setErr(e2?.response?.data?.detail || "Verification failed"); }
    finally { setBusy(false); }
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-100 to-slate-200 p-8">
      <div className="max-w-3xl mx-auto space-y-4">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-slate-800">Public verification</h1>
          <Link to="/login" className="text-brand-600 hover:underline text-sm">Login</Link>
        </div>
        <p className="text-slate-500 text-sm">
          Confirm dual-chain (Fabric + Ethereum) anchoring for any parcel.
          No login required.
        </p>
        <form onSubmit={go} className="card flex gap-2">
          <input className="input" placeholder="Parcel ID e.g. PARCEL001"
                 value={parcelId} onChange={e => setParcelId(e.target.value)} required />
          <button disabled={busy} className="btn btn-primary">{busy ? "Verifying…" : "Verify"}</button>
        </form>
        {err && <div className="card bg-red-50 text-red-700">{err}</div>}
        {result && (
          <div className="card space-y-3">
            <div className="flex items-center gap-2">
              <span className={`badge ${result.verified ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>
                {result.verified ? "VERIFIED" : "NOT FOUND"}
              </span>
              <span className="text-sm text-slate-500">{result.reason || ""}</span>
            </div>

            <div className="grid md:grid-cols-2 gap-3">
              <div className="p-3 rounded bg-slate-50">
                <div className="text-xs text-slate-500">Fabric</div>
                <div className="text-sm">{result.fabric?.exists ? "On ledger" : "Missing"}</div>
                <div className="mono text-xs break-all text-slate-600">{result.fabric?.tx}</div>
              </div>
              <div className="p-3 rounded bg-slate-50">
                <div className="text-xs text-slate-500">Ethereum</div>
                <div className="text-sm">{result.ethereum?.exists ? "Anchored" : "Missing"}</div>
                <div className="mono text-xs break-all text-slate-600">{result.ethereum?.tx}</div>
              </div>
            </div>

            <div className="text-sm">
              <div className="text-xs text-slate-500">IPFS</div>
              <div className="mono text-xs break-all">deed: {result.ipfs?.deed_cid || "—"}</div>
              <div className="mono text-xs break-all">map:  {result.ipfs?.site_map_cid || "—"}</div>
            </div>

            <div className="text-xs text-slate-500">Anchored at: {result.anchored_at || "—"}</div>
          </div>
        )}
      </div>
    </div>
  );
}

import React, { useEffect, useState } from "react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import api from "../utils/api.js";

export default function FabricExplorer() {
  const [net, setNet] = useState(null);
  const [parcels, setParcels] = useState([]);
  const [throughput, setThroughput] = useState([]);

  useEffect(() => {
    api.get("/api/fabric/network").then(r => setNet(r.data));
    api.get("/api/fabric/parcels").then(r => setParcels(r.data || []));
    // Synthetic real-time throughput (every 2s, 30 buckets)
    const series = [];
    let t = 0;
    const id = setInterval(async () => {
      try {
        const { data } = await api.get("/api/analytics/dashboard");
        series.push({ t: t++, total: data.total, approved: data.approved });
        if (series.length > 30) series.shift();
        setThroughput([...series]);
      } catch {}
    }, 2000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-800">Fabric Explorer</h2>
        <p className="text-sm text-slate-500">Live view of the permissioned ledger.</p>
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <div className="card">
          <div className="text-xs uppercase tracking-wide text-slate-500">Channel</div>
          <div className="text-2xl font-bold mono">{net?.channel || "land-channel"}</div>
        </div>
        <div className="card">
          <div className="text-xs uppercase tracking-wide text-slate-500">Chaincode</div>
          <div className="text-2xl font-bold mono">{net?.chaincode || "land-registry"}</div>
        </div>
        <div className="card">
          <div className="text-xs uppercase tracking-wide text-slate-500">Total parcels</div>
          <div className="text-2xl font-bold">{parcels.length}</div>
        </div>
      </div>

      <div className="card">
        <div className="text-sm font-semibold text-slate-700 mb-2">Network components</div>
        <div className="grid md:grid-cols-3 gap-3 text-sm">
          <div>
            <div className="text-xs text-slate-500 mb-1">Peers</div>
            {(net?.peers || []).map(p => (
              <div key={p.name} className="flex justify-between">
                <span className="mono text-xs">{p.name}</span>
                <span className="badge bg-emerald-100 text-emerald-700">up</span>
              </div>
            ))}
            {(!net || !net.peers || net.peers.length === 0) && <div className="text-slate-400">none</div>}
          </div>
          <div>
            <div className="text-xs text-slate-500 mb-1">Orderers</div>
            {(net?.orderers || []).map(o => (
              <div key={o.name} className="flex justify-between">
                <span className="mono text-xs">{o.name}</span>
                <span className="badge bg-emerald-100 text-emerald-700">up</span>
              </div>
            ))}
            {(!net || !net.orderers || net.orderers.length === 0) && <div className="text-slate-400">none</div>}
          </div>
          <div>
            <div className="text-xs text-slate-500 mb-1">CAs</div>
            {(net?.cas || []).map(c => (
              <div key={c.name} className="flex justify-between">
                <span className="mono text-xs">{c.name}</span>
                <span className="badge bg-emerald-100 text-emerald-700">up</span>
              </div>
            ))}
            {(!net || !net.cas || net.cas.length === 0) && <div className="text-slate-400">none</div>}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="text-sm font-semibold text-slate-700 mb-2">Live throughput</div>
        <div className="h-56">
          <ResponsiveContainer>
            <LineChart data={throughput}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="t" />
              <YAxis />
              <Tooltip />
              <Line type="monotone" dataKey="total" stroke="#0ea5e9" />
              <Line type="monotone" dataKey="approved" stroke="#10b981" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card overflow-x-auto">
        <div className="text-sm font-semibold text-slate-700 mb-2">Parcels in world state</div>
        <table className="w-full text-sm">
          <thead className="text-left text-xs uppercase text-slate-500">
            <tr>
              <th className="py-2">Parcel</th><th>Owner DID</th><th>Status</th>
              <th>Risk</th><th>IPFS</th><th>Updated</th>
            </tr>
          </thead>
          <tbody>
            {parcels.map((p, i) => (
              <tr key={i} className="border-t border-slate-100">
                <td className="py-2 mono">{p.parcelId || p.parcel_id}</td>
                <td className="mono text-xs">{p.ownerDID || p.owner_did}</td>
                <td>
                  <span className="badge bg-slate-100 text-slate-700">{p.status}</span>
                </td>
                <td className="mono">{Number(p.riskScore || p.risk_score || 0).toFixed(3)}</td>
                <td className="mono text-xs">{(p.ipfsCid || "").slice(0, 16)}…</td>
                <td className="text-slate-500">{p.updatedAt}</td>
              </tr>
            ))}
            {parcels.length === 0 && (
              <tr><td colSpan="6" className="py-6 text-center text-slate-500">No parcels in world state.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import api from "../utils/api.js";
import RiskGauge from "../components/RiskGauge.jsx";
import BlockchainBadge from "../components/BlockchainBadge.jsx";
import ShapExplanation from "../components/ShapExplanation.jsx";

export default function RecordDetail() {
  const { id } = useParams();
  const [r, setR] = useState(null);
  const [history, setHistory] = useState([]);

  useEffect(() => {
    api.get(`/api/land/records/${id}`).then(res => {
      setR(res.data);
      api.get(`/api/fabric/parcel/${res.data.parcel_id}/history`)
        .then(h => setHistory(h.data || []))
        .catch(() => setHistory([]));
    });
  }, [id]);

  if (!r) return <div className="text-slate-500">Loading…</div>;

  const ipfsBase = "http://localhost:8080/ipfs";
  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Parcel {r.parcel_id}</h2>
          <p className="text-sm text-slate-500">{r.location} · ₹{Number(r.property_value).toLocaleString()}</p>
        </div>
        <span className={`badge text-sm ${r.approved ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>
          {r.approved ? "approved" : "rejected"}
        </span>
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <div className="card">
          <div className="text-sm font-semibold text-slate-700 mb-2">Combined risk</div>
          <RiskGauge value={r.risk_score} />
          <div className="text-xs text-slate-500 mt-2 text-center">{r.decision_reason}</div>
        </div>
        <div className="card lg:col-span-2 space-y-3">
          <div className="text-sm font-semibold text-slate-700">AI subscores</div>
          {[
            ["Fraud detection", r.fraud_score, "#ef4444"],
            ["NLP analysis",   r.nlp_score,   "#f59e0b"],
            ["Computer vision",r.vision_score,"#0ea5e9"],
          ].map(([n, v, c]) => (
            <div key={n}>
              <div className="text-xs flex justify-between"><span>{n}</span><span className="mono">{Number(v||0).toFixed(3)}</span></div>
              <div className="h-2 bg-slate-100 rounded">
                <div className="h-2 rounded" style={{ width:`${(Number(v||0)*100).toFixed(0)}%`, background: c }} />
              </div>
            </div>
          ))}
          {r.flags && (
            <div className="grid grid-cols-2 gap-2 text-sm">
              <div>
                <div className="text-xs text-slate-500">NLP flags</div>
                <div>{(r.flags.nlp || []).join(", ") || <span className="text-slate-400">none</span>}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Vision flags</div>
                <div>{(r.flags.vision || []).join(", ") || <span className="text-slate-400">none</span>}</div>
              </div>
            </div>
          )}
        </div>
      </div>

      {r.explanation?.shap_values && (
        <ShapExplanation shap={r.explanation.shap_values} reasons={r.explanation.top_reasons} />
      )}

      <div className="grid lg:grid-cols-2 gap-4">
        <BlockchainBadge label="Fabric TX hash"   value={r.fabric_tx_hash} />
        <BlockchainBadge label="Ethereum anchor TX" value={r.eth_anchor_tx} />
        <BlockchainBadge label="Merkle root"       value={r.merkle_root} />
        <BlockchainBadge label="IPFS deed CID"
                         value={r.deed_ipfs_cid}
                         link={r.deed_ipfs_cid ? `${ipfsBase}/${r.deed_ipfs_cid}` : null} />
        {r.site_map_ipfs_cid && (
          <BlockchainBadge label="IPFS site-map CID"
                           value={r.site_map_ipfs_cid}
                           link={`${ipfsBase}/${r.site_map_ipfs_cid}`} />
        )}
      </div>

      <div className="card">
        <div className="text-sm font-semibold text-slate-700 mb-2">Ownership history (Fabric)</div>
        {history.length === 0 ? (
          <div className="text-slate-500 text-sm">No history yet.</div>
        ) : (
          <ol className="relative border-l border-slate-200 pl-4 space-y-3">
            {history.map((h, i) => (
              <li key={i}>
                <div className="text-xs text-slate-500">{h.timestamp}</div>
                <div className="text-sm">
                  TX <span className="mono">{(h.txId || "").slice(0, 16)}…</span>
                  {h.value?.ownerDID && <> · owner <span className="mono">{h.value.ownerDID}</span></>}
                </div>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}

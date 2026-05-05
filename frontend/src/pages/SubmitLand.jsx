import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import api from "../utils/api.js";
import PipelineStatus from "../components/PipelineStatus.jsx";
import ShapExplanation from "../components/ShapExplanation.jsx";
import BlockchainBadge from "../components/BlockchainBadge.jsx";
import RiskGauge from "../components/RiskGauge.jsx";

const empty = {
  parcel_id: "",
  seller_name: "",
  buyer_name: "",
  location: "",
  property_value: "",
  deed_text: "",
  ownership_change_count: 1,
  price_deviation_pct: 5,
  same_party_transactions: 0,
};

const initialSteps = [
  { title: "Running Fraud Detection (XGBoost+RF)…",  status: "pending" },
  { title: "Analyzing Deed Text (NLP / spaCy + BERT)…",status: "pending" },
  { title: "Verifying Site Map (CV / OpenCV+ResNet)…", status: "pending" },
  { title: "Computing Final Decision (weighted, τ=0.35)…", status: "pending" },
  { title: "Writing to Hyperledger Fabric…",          status: "pending" },
  { title: "Anchoring to Ethereum…",                  status: "pending" },
  { title: "Storing on IPFS…",                        status: "pending" },
];

async function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(r.result);
    r.onerror = reject;
    r.readAsDataURL(file);
  });
}

export default function SubmitLand() {
  const [form, setForm] = useState(empty);
  const [file, setFile] = useState(null);
  const [steps, setSteps] = useState(initialSteps);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  function set(k, v) { setForm(s => ({ ...s, [k]: v })); }

  function patch(i, patchObj) {
    setSteps(prev => prev.map((s, idx) => idx === i ? { ...s, ...patchObj } : s));
  }

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setResult(null);
    setSteps(initialSteps.map(s => ({ ...s })));

    try {
      let b64 = null;
      if (file) b64 = await fileToBase64(file);

      patch(0, { status: "running" });
      patch(1, { status: "running" });
      patch(2, { status: "running" });
      patch(3, { status: "running" });

      const payload = {
        parcel_id:      form.parcel_id,
        seller_name:    form.seller_name,
        buyer_name:     form.buyer_name,
        location:       form.location,
        property_value: Number(form.property_value || 0),
        deed_text:      form.deed_text,
        site_map_b64:   b64,
        features: {
          ownership_change_count:  Number(form.ownership_change_count),
          price_deviation_pct:     Number(form.price_deviation_pct),
          same_party_transactions: Number(form.same_party_transactions),
          transaction_age_days:    365,
          doc_size_kb:             (form.deed_text?.length ?? 0) / 1024,
          party_frequency:         0.3,
        },
      };
      const { data } = await api.post("/api/land/submit", payload);

      // Update each step from the response
      patch(0, { status: "ok", detail: `risk=${data.report.fraud.risk_score.toFixed(3)}, fraud=${data.report.fraud.is_fraud}` });
      patch(1, { status: data.report.nlp.is_valid ? "ok" : "fail",
                 detail: `flags: ${(data.report.nlp.flags || []).join(", ") || "none"}` });
      patch(2, { status: data.report.vision.is_valid ? "ok" : "fail",
                 detail: `tampering=${data.report.vision.tampering_score.toFixed(3)} flags=${(data.report.vision.flags||[]).join(", ")||"none"}` });
      patch(3, { status: data.status === "approved" ? "ok" : "fail",
                 detail: `combined risk=${data.report.combined_risk.toFixed(3)} (τ=${data.report.threshold}) → ${data.status.toUpperCase()}` });

      if (data.status === "approved") {
        patch(4, { status: "ok", detail: data.fabric_tx });
        patch(5, { status: "ok", detail: data.eth_tx });
        patch(6, { status: "ok", detail: data.ipfs.deed_cid });
      } else {
        patch(4, { status: "skipped" });
        patch(5, { status: "skipped" });
        patch(6, { status: "skipped" });
      }

      setResult(data);
      if (data.status === "approved") toast.success("Approved & committed");
      else toast.error("Rejected by AI screening");
    } catch (err) {
      setSteps(s => s.map(x => x.status === "running" ? { ...x, status: "fail", detail: err?.response?.data?.detail || String(err) } : x));
      toast.error(err?.response?.data?.detail || "Submission failed");
    } finally { setBusy(false); }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-800">Submit Land Record</h2>
        <p className="text-sm text-slate-500">All submissions pass through AI screening before reaching the ledger.</p>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={submit} className="card space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Parcel ID</label>
              <input className="input" value={form.parcel_id} onChange={e => set("parcel_id", e.target.value)} required />
            </div>
            <div>
              <label className="label">Property Value (₹)</label>
              <input type="number" className="input" value={form.property_value} onChange={e => set("property_value", e.target.value)} required />
            </div>
            <div>
              <label className="label">Seller name</label>
              <input className="input" value={form.seller_name} onChange={e => set("seller_name", e.target.value)} required />
            </div>
            <div>
              <label className="label">Buyer name</label>
              <input className="input" value={form.buyer_name} onChange={e => set("buyer_name", e.target.value)} required />
            </div>
            <div className="col-span-2">
              <label className="label">Location</label>
              <input className="input" value={form.location} onChange={e => set("location", e.target.value)} required />
            </div>
          </div>

          <div>
            <label className="label">Deed text</label>
            <textarea className="input min-h-[150px]" value={form.deed_text} onChange={e => set("deed_text", e.target.value)} required />
          </div>

          <div>
            <label className="label">Site map (image)</label>
            <input type="file" accept="image/*" onChange={e => setFile(e.target.files?.[0] ?? null)} />
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="label">Ownership changes</label>
              <input type="number" className="input" value={form.ownership_change_count}
                     onChange={e => set("ownership_change_count", e.target.value)} />
            </div>
            <div>
              <label className="label">Price deviation %</label>
              <input type="number" className="input" value={form.price_deviation_pct}
                     onChange={e => set("price_deviation_pct", e.target.value)} />
            </div>
            <div>
              <label className="label">Same-party tx</label>
              <input type="number" className="input" value={form.same_party_transactions}
                     onChange={e => set("same_party_transactions", e.target.value)} />
            </div>
          </div>

          <button disabled={busy} className="btn btn-primary w-full">
            {busy ? "Validating & committing…" : "Submit for AI screening"}
          </button>
        </form>

        <div className="space-y-4">
          <PipelineStatus steps={steps} />
        </div>
      </div>

      {result && (
        <div className="grid lg:grid-cols-3 gap-4">
          <div className="card">
            <div className="text-sm font-semibold text-slate-700 mb-2">Combined risk</div>
            <RiskGauge value={result.report.combined_risk} label="combined risk" />
            <div className="text-xs text-slate-500 mt-2 text-center">
              {result.report.decision_reason}
            </div>
          </div>
          <div className="card lg:col-span-2 space-y-3">
            <div className="text-sm font-semibold text-slate-700">AI subscores</div>
            {[
              ["Fraud", result.report.fraud.risk_score, "#ef4444"],
              ["NLP",   result.report.nlp.risk_score,   "#f59e0b"],
              ["Vision",result.report.vision.tampering_score,"#0ea5e9"],
            ].map(([n, v, c]) => (
              <div key={n}>
                <div className="text-xs flex justify-between">
                  <span>{n}</span><span className="mono">{v.toFixed(3)}</span>
                </div>
                <div className="h-2 bg-slate-100 rounded">
                  <div className="h-2 rounded" style={{ width: `${(v*100).toFixed(0)}%`, background: c }} />
                </div>
              </div>
            ))}
          </div>
          <div className="lg:col-span-3 grid lg:grid-cols-2 gap-4">
            <ShapExplanation
              shap={result.report.explanation?.shap_values}
              reasons={result.report.explanation?.top_reasons}
            />
            {result.status === "approved" && (
              <div className="space-y-3">
                <BlockchainBadge label="Fabric TX" value={result.fabric_tx} />
                <BlockchainBadge label="Ethereum TX" value={result.eth_tx} />
                <BlockchainBadge label="IPFS deed CID" value={result.ipfs?.deed_cid} link={result.ipfs?.deed_url} />
                <BlockchainBadge label="IPFS site map CID" value={result.ipfs?.site_map_cid} link={result.ipfs?.site_map_url} />
                <BlockchainBadge label="Merkle root" value={result.merkle_root} />
                <button className="btn btn-primary w-full" onClick={() => nav(`/records/${result.record.id}`)}>
                  View full record
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

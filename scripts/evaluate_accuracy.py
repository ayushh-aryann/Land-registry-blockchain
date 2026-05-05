"""Empirical accuracy + latency evaluation.

Runs the full validate-then-commit pipeline over the synthetic test set,
reports precision/recall/F1, ROC-AUC, confusion matrix, and end-to-end
latency breakdowns. Saves a JSON report to results/accuracy_report.json.
"""
from __future__ import annotations

import asyncio
import base64
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

# Add project root to path for direct execution
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from sklearn.metrics import (
    classification_report, confusion_matrix, roc_auc_score,
)

from backend.ai import combined_validator, fraud_detector, nlp_analyzer, vision_analyzer
from backend.blockchain import ethereum_client, fabric_client, ipfs_client

ROOT = Path(__file__).resolve().parents[1]
RECS = ROOT / "test_data" / "records"
IMGS = ROOT / "test_data" / "images"
OUT  = ROOT / "results"; OUT.mkdir(parents=True, exist_ok=True)


def _load_records() -> List[Dict[str, Any]]:
    files = sorted(RECS.glob("*.json"))
    out = []
    for fp in files:
        d = json.loads(fp.read_text())
        d["_path"] = str(fp)
        d["_truth"] = 1 if d["kind"] == "fraudulent" else 0
        out.append(d)
    return out


def _pick_image(truth: int, idx: int) -> bytes:
    pool = sorted(IMGS.glob("sitemap_tampered_*.png" if truth else "sitemap_authentic_*.png"))
    if not pool:
        return b""
    return pool[idx % len(pool)].read_bytes()


async def _evaluate_one(rec: Dict[str, Any], idx: int) -> Dict[str, Any]:
    img_bytes = _pick_image(rec["_truth"], idx)
    img_b64   = base64.b64encode(img_bytes).decode() if img_bytes else None

    payload = {
        "features":       rec["features"],
        "deed_text":      rec.get("deed_text", ""),
        "parcel_id":      rec["parcel_id"],
        "seller_name":    rec["seller_name"],
        "buyer_name":     rec["buyer_name"],
        "site_map_image": img_b64,
    }
    t0 = time.perf_counter()
    rep = await combined_validator.validate(payload)
    t1 = time.perf_counter()
    return {
        "parcel_id":   rec["parcel_id"],
        "truth":       rec["_truth"],
        "predicted":   0 if rep.approved else 1,
        "combined":    rep.combined_risk,
        "fraud":       rep.fraud["risk_score"],
        "nlp":         rep.nlp["risk_score"],
        "vision":      rep.vision["tampering_score"],
        "ai_ms":       (t1 - t0) * 1000.0,
    }


def _per_module_metrics(rows: List[Dict[str, Any]], key: str, threshold: float = 0.5):
    y_true = [r["truth"] for r in rows]
    y_pred = [1 if r[key] >= threshold else 0 for r in rows]
    y_score = [r[key] for r in rows]
    auc = float("nan")
    try:
        auc = roc_auc_score(y_true, y_score)
    except Exception:
        pass
    return {
        "auc": auc,
        "report": classification_report(y_true, y_pred, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
    }


async def _run_blockchain_micro_bench():
    fab = fabric_client.get_client()
    eth = ethereum_client.get_client()
    fab_lat, eth_lat, end2end = [], [], []
    for i in range(10):
        t0 = time.perf_counter()
        tx = fab.invoke_chaincode("RegisterParcel", [
            f"BENCH-{int(time.time()*1000)}-{i}",
            "did:landreg:bench",
            "Bench Loc",
            "1000000.00",
            "QmBench",
            "0.05",
            "",
        ])
        t1 = time.perf_counter()
        eth_tx = eth.anchor_record(f"BENCH-{i}", tx, "QmBench", 0.05, "")
        t2 = time.perf_counter()
        fab_lat.append((t1 - t0) * 1000)
        eth_lat.append((t2 - t1) * 1000)
        end2end.append((t2 - t0) * 1000)

    return {
        "fabric_ms": {
            "min": min(fab_lat), "max": max(fab_lat),
            "avg": statistics.mean(fab_lat),
            "p95": float(np.percentile(fab_lat, 95)),
        },
        "ethereum_ms": {
            "min": min(eth_lat), "max": max(eth_lat),
            "avg": statistics.mean(eth_lat),
            "p95": float(np.percentile(eth_lat, 95)),
        },
        "fabric_to_anchor_ms": {
            "avg": statistics.mean(end2end),
            "p95": float(np.percentile(end2end, 95)),
        },
        "samples": len(fab_lat),
    }


async def main():
    print("==> Warming AI models...")
    fraud_detector.get_detector()

    print("==> Loading test records...")
    records = _load_records()
    print(f"   {len(records)} records ({sum(1 for r in records if r['_truth'])} fraudulent)")

    print("==> Running AI validation...")
    rows = []
    for i, r in enumerate(records):
        row = await _evaluate_one(r, i)
        rows.append(row)
        if (i + 1) % 20 == 0:
            print(f"   {i+1}/{len(records)} done")

    y_true = [r["truth"]     for r in rows]
    y_pred = [r["predicted"] for r in rows]
    y_scor = [r["combined"]  for r in rows]

    overall = {
        "n": len(rows),
        "report": classification_report(y_true, y_pred, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
        "roc_auc": float(roc_auc_score(y_true, y_scor)) if len(set(y_true)) > 1 else None,
        "ai_latency_ms": {
            "avg": statistics.mean(r["ai_ms"] for r in rows),
            "p95": float(np.percentile([r["ai_ms"] for r in rows], 95)),
            "min": min(r["ai_ms"] for r in rows),
            "max": max(r["ai_ms"] for r in rows),
        },
    }

    breakdown = {
        "fraud":  _per_module_metrics(rows, "fraud",  0.5),
        "nlp":    _per_module_metrics(rows, "nlp",    0.4),
        "vision": _per_module_metrics(rows, "vision", 0.5),
    }

    print("==> Running blockchain micro-bench...")
    chain = await _run_blockchain_micro_bench()

    full = {
        "overall":           overall,
        "per_module":        breakdown,
        "blockchain_bench":  chain,
        "config": {
            "tau":      combined_validator.TAU,
            "weights":  {"fraud": combined_validator.W_FRAUD,
                         "nlp":   combined_validator.W_NLP,
                         "vision":combined_validator.W_VISION},
        },
    }
    out_path = OUT / "accuracy_report.json"
    out_path.write_text(json.dumps(full, indent=2, default=str))

    # Pretty print summary
    print("\n=========== SUMMARY ===========")
    rep = overall["report"]
    print(f"Samples:    {overall['n']}")
    print(f"Accuracy:   {rep['accuracy']:.3f}")
    print(f"Precision:  fraud={rep['1']['precision']:.3f}  legit={rep['0']['precision']:.3f}")
    print(f"Recall:     fraud={rep['1']['recall']:.3f}    legit={rep['0']['recall']:.3f}")
    print(f"F1:         fraud={rep['1']['f1-score']:.3f} legit={rep['0']['f1-score']:.3f}")
    print(f"ROC-AUC:    {overall['roc_auc']}")
    print(f"AI latency: avg={overall['ai_latency_ms']['avg']:.1f}ms p95={overall['ai_latency_ms']['p95']:.1f}ms")
    print(f"Fabric tx:  avg={chain['fabric_ms']['avg']:.1f}ms p95={chain['fabric_ms']['p95']:.1f}ms")
    print(f"Eth anchor: avg={chain['ethereum_ms']['avg']:.1f}ms p95={chain['ethereum_ms']['p95']:.1f}ms")
    print(f"Full report saved: {out_path}")


if __name__ == "__main__":
    asyncio.run(main())

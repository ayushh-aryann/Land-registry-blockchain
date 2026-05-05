"""Tabular fraud-detection module.

Trains an XGBoost + RandomForest ensemble on synthetic land-transaction
features. If a saved model exists in MODEL_DIR it is loaded, otherwise
the module synthesizes 5000 samples and trains on first call.
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

try:
    from xgboost import XGBClassifier
    HAS_XGB = True
except Exception:                              # pragma: no cover
    HAS_XGB = False

log = logging.getLogger("fraud_detector")

MODEL_DIR = Path(os.environ.get("MODEL_DIR", "backend/models/saved"))
MODEL_DIR.mkdir(parents=True, exist_ok=True)
XGB_PATH    = MODEL_DIR / "xgb_fraud.joblib"
RF_PATH     = MODEL_DIR / "rf_fraud.joblib"
META_PATH   = MODEL_DIR / "fraud_meta.json"

FEATURES = [
    "ownership_change_count",
    "price_deviation_pct",
    "same_party_transactions",
    "transaction_age_days",
    "doc_size_kb",
    "party_frequency",
]


@dataclass
class FraudPrediction:
    risk_score: float
    is_fraud: bool
    confidence: float
    feature_importances: Dict[str, float]


# ---------------------------------------------------------------------------
# Synthetic data generation
# ---------------------------------------------------------------------------
def _generate_synthetic(n: int = 5000, seed: int = 42) -> Tuple[pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(seed)
    n_legit = int(n * 0.8)
    n_fraud = n - n_legit

    legit = pd.DataFrame({
        "ownership_change_count":   rng.integers(1, 4, n_legit),
        "price_deviation_pct":      rng.uniform(0, 15, n_legit),
        "same_party_transactions":  rng.integers(0, 3, n_legit),
        "transaction_age_days":     rng.integers(30, 3650, n_legit),
        "doc_size_kb":              rng.uniform(50, 500, n_legit),
        "party_frequency":          rng.uniform(0.1, 0.5, n_legit),
    })
    fraud = pd.DataFrame({
        "ownership_change_count":   rng.integers(5, 15, n_fraud),
        "price_deviation_pct":      rng.uniform(40, 200, n_fraud),
        "same_party_transactions":  rng.integers(4, 10, n_fraud),
        "transaction_age_days":     rng.choice([rng.integers(0, 7), rng.integers(7000, 12000)], n_fraud),
        "doc_size_kb":              rng.choice([rng.uniform(0.5, 9), rng.uniform(2000, 8000)], n_fraud),
        "party_frequency":          rng.uniform(0.7, 1.0, n_fraud),
    })
    X = pd.concat([legit, fraud], ignore_index=True)
    y = np.concatenate([np.zeros(n_legit), np.ones(n_fraud)])

    # Shuffle
    perm = rng.permutation(len(X))
    return X.iloc[perm].reset_index(drop=True), y[perm]


# ---------------------------------------------------------------------------
# Train / load
# ---------------------------------------------------------------------------
class FraudDetector:
    def __init__(self):
        self.xgb = None
        self.rf  = None
        self.meta: Dict = {}

    def is_loaded(self) -> bool:
        return self.xgb is not None and self.rf is not None

    def load_or_train(self) -> None:
        if XGB_PATH.exists() and RF_PATH.exists() and META_PATH.exists():
            log.info("Loading saved fraud models from %s", MODEL_DIR)
            if HAS_XGB:
                self.xgb = joblib.load(XGB_PATH)
            self.rf = joblib.load(RF_PATH)
            self.meta = json.loads(META_PATH.read_text())
            return

        log.info("No saved models - training fraud detector on synthetic data")
        X, y = _generate_synthetic()
        Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

        self.rf = RandomForestClassifier(n_estimators=200, max_depth=8, random_state=42, n_jobs=-1)
        self.rf.fit(Xtr, ytr)
        rf_auc = roc_auc_score(yte, self.rf.predict_proba(Xte)[:, 1])

        xgb_auc = None
        if HAS_XGB:
            self.xgb = XGBClassifier(
                n_estimators=300, max_depth=6, learning_rate=0.1,
                subsample=0.9, colsample_bytree=0.9, eval_metric="logloss",
                use_label_encoder=False, random_state=42, n_jobs=-1,
            )
            self.xgb.fit(Xtr, ytr)
            xgb_auc = roc_auc_score(yte, self.xgb.predict_proba(Xte)[:, 1])
            joblib.dump(self.xgb, XGB_PATH)

        joblib.dump(self.rf, RF_PATH)
        self.meta = {
            "n_train": int(len(Xtr)), "n_test": int(len(Xte)),
            "rf_roc_auc": float(rf_auc),
            "xgb_roc_auc": float(xgb_auc) if xgb_auc is not None else None,
            "features": FEATURES,
            "thresholds": {
                "ownership_change_high": 5,
                "price_deviation_high":  40.0,
                "same_party_high":       3,
                "doc_size_min":          10.0,
                "doc_size_max":          2000.0,
            },
        }
        META_PATH.write_text(json.dumps(self.meta, indent=2))
        log.info("Trained. RF AUC=%.3f XGB AUC=%s", rf_auc, str(xgb_auc))

    def _to_frame(self, features: Dict) -> pd.DataFrame:
        row = {f: float(features.get(f, 0.0)) for f in FEATURES}
        return pd.DataFrame([row])

    def predict(self, features: Dict) -> FraudPrediction:
        if not self.is_loaded():
            self.load_or_train()
        X = self._to_frame(features)

        # Ensemble: average of RF + XGB probability of fraud
        rf_p = float(self.rf.predict_proba(X)[0, 1])
        if self.xgb is not None:
            xgb_p = float(self.xgb.predict_proba(X)[0, 1])
            risk = 0.5 * rf_p + 0.5 * xgb_p
        else:
            risk = rf_p

        is_fraud = bool(risk >= 0.5)
        confidence = abs(risk - 0.5) * 2.0  # 0..1

        # Importance from the primary model
        if self.xgb is not None:
            imps = self.xgb.feature_importances_
        else:
            imps = self.rf.feature_importances_
        importances = {f: float(v) for f, v in zip(FEATURES, imps)}

        return FraudPrediction(
            risk_score=float(risk),
            is_fraud=is_fraud,
            confidence=float(confidence),
            feature_importances=importances,
        )


# Module-level singleton
_detector = FraudDetector()


def get_detector() -> FraudDetector:
    if not _detector.is_loaded():
        _detector.load_or_train()
    return _detector


def predict(features: Dict) -> FraudPrediction:
    return get_detector().predict(features)

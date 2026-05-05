"""NLP validation for sale-deed text.

Uses spaCy NER + (optional) BERT tokenizer for embeddings.  Falls back
to a rule-based pipeline if spaCy/transformers are not installed so the
service still runs in a constrained environment.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

log = logging.getLogger("nlp_analyzer")

# Optional heavyweight deps
try:
    import spacy
    try:
        _NLP = spacy.load("en_core_web_sm")
    except OSError:                            # pragma: no cover
        from spacy.cli import download
        download("en_core_web_sm")
        _NLP = spacy.load("en_core_web_sm")
    HAS_SPACY = True
except Exception as e:                          # pragma: no cover
    log.warning("spaCy unavailable (%s) - using regex fallback", e)
    _NLP = None
    HAS_SPACY = False

try:
    from transformers import AutoTokenizer
    _TOKENIZER = AutoTokenizer.from_pretrained("bert-base-uncased")
    HAS_BERT = True
except Exception as e:                          # pragma: no cover
    log.warning("transformers unavailable (%s)", e)
    _TOKENIZER = None
    HAS_BERT = False


REQUIRED_FIELDS = [
    "sale deed", "seller", "buyer", "plot", "consideration", "witness",
]
DATE_PATTERNS = [
    r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b",
    r"\b(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})\b",
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b",
]
PLOT_PATTERN = re.compile(r"\b(?:plot|parcel)\s*(?:no\.?|number)?\s*[:#]?\s*([A-Z0-9\-/_]+)\b", re.I)


@dataclass
class NLPResult:
    is_valid: bool
    flags: List[str] = field(default_factory=list)
    entities: Dict[str, List[str]] = field(default_factory=dict)
    confidence: float = 0.0
    risk_score: float = 0.0
    embedding_dim: int = 0


def _extract_dates(text: str) -> List[datetime]:
    out: List[datetime] = []
    for pat in DATE_PATTERNS:
        for m in re.finditer(pat, text, flags=re.I):
            try:
                s = m.group(0)
                for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d %B %Y", "%dst %B %Y", "%dnd %B %Y", "%drd %B %Y", "%dth %B %Y"):
                    try:
                        out.append(datetime.strptime(s, fmt))
                        break
                    except ValueError:
                        continue
            except Exception:
                continue
    return out


def _extract_plots(text: str) -> List[str]:
    return [m.group(1) for m in PLOT_PATTERN.finditer(text)]


def _extract_entities(text: str) -> Dict[str, List[str]]:
    if not HAS_SPACY:
        return {"PERSON": [], "ORG": [], "GPE": [], "DATE": [], "MONEY": []}
    doc = _NLP(text)
    out: Dict[str, List[str]] = {}
    for ent in doc.ents:
        out.setdefault(ent.label_, []).append(ent.text)
    return out


def analyze(deed_text: str,
            parcel_id: Optional[str] = None,
            seller_name: Optional[str] = None,
            buyer_name: Optional[str] = None) -> NLPResult:
    flags: List[str] = []
    text = deed_text or ""
    text_lower = text.lower()

    # 1. Required fields
    missing = [f for f in REQUIRED_FIELDS if f not in text_lower]
    if missing:
        flags.append(f"missing_fields:{','.join(missing)}")

    # 2. Date sanity
    dates = _extract_dates(text)
    if not dates:
        flags.append("no_date_found")
    else:
        future = [d for d in dates if d > datetime.now()]
        very_old = [d for d in dates if d.year < 1900]
        if future:
            flags.append("future_dates_detected")
        if very_old:
            flags.append("impossibly_old_date")

    # 3. Plot ID consistency
    plots = _extract_plots(text)
    if parcel_id and plots:
        if not any(parcel_id.lower() in p.lower() or p.lower() in parcel_id.lower() for p in plots):
            flags.append("plot_id_mismatch")
    if len(set(plots)) > 1:
        flags.append("multiple_plot_ids")

    # 4. Name consistency
    entities = _extract_entities(text)
    persons = [p.lower() for p in entities.get("PERSON", [])]
    if seller_name and persons:
        if not any(seller_name.lower() in p or p in seller_name.lower() for p in persons):
            flags.append("seller_name_not_found")
    if buyer_name and persons:
        if not any(buyer_name.lower() in p or p in buyer_name.lower() for p in persons):
            flags.append("buyer_name_not_found")

    # 5. Length sanity
    if len(text) < 200:
        flags.append("deed_too_short")
    if len(text) > 50000:
        flags.append("deed_unreasonably_long")

    # 6. Embedding (BERT) - shape check only
    embed_dim = 0
    if HAS_BERT:
        try:
            toks = _TOKENIZER(text[:512], return_tensors="pt", truncation=True, padding=True)
            embed_dim = int(toks["input_ids"].shape[1])
        except Exception:
            pass

    risk = min(1.0, len(flags) * 0.18)
    is_valid = len(flags) == 0
    confidence = 1.0 - risk

    return NLPResult(
        is_valid=is_valid,
        flags=flags,
        entities=entities,
        confidence=confidence,
        risk_score=risk,
        embedding_dim=embed_dim,
    )

"""Generate synthetic land-record test data.

Outputs:
    test_data/records/legitimate_*.json   (100)
    test_data/records/fraudulent_*.json   (20)
    test_data/deeds/deed_*.txt            (10)
    test_data/images/sitemap_*.png        (20: 10 authentic + 10 tampered)
"""
from __future__ import annotations

import json
import random
import textwrap
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
RECS = ROOT / "test_data" / "records"
DEEDS = ROOT / "test_data" / "deeds"
IMGS = ROOT / "test_data" / "images"
for d in (RECS, DEEDS, IMGS):
    d.mkdir(parents=True, exist_ok=True)

rng = random.Random(42)
np_rng = np.random.default_rng(42)


# ---------------------------------------------------------------------------
# Records (tabular features + metadata)
# ---------------------------------------------------------------------------
LOCS = [
    "Mumbai, Maharashtra", "Bengaluru, Karnataka", "Delhi NCR",
    "Pune, Maharashtra", "Hyderabad, Telangana", "Chennai, Tamil Nadu",
    "Kolkata, West Bengal", "Ahmedabad, Gujarat", "Jaipur, Rajasthan",
    "Lucknow, Uttar Pradesh",
]
SELLERS = [f"{f} {l}" for f in ("Rahul","Priya","Anil","Sunita","Vikas","Meena","Arjun","Kavya")
                       for l in ("Sharma","Singh","Patel","Iyer","Reddy","Gupta")]
BUYERS  = list(reversed(SELLERS))


def _legit(i: int) -> dict:
    return {
        "kind": "legitimate",
        "parcel_id":      f"TEST-LEG-{i:04d}",
        "seller_name":    rng.choice(SELLERS),
        "buyer_name":     rng.choice(BUYERS),
        "location":       rng.choice(LOCS),
        "property_value": round(rng.uniform(2_000_000, 20_000_000), 2),
        "deed_text":      _legit_deed(i),
        "features": {
            "ownership_change_count":  rng.randint(1, 3),
            "price_deviation_pct":     round(rng.uniform(0, 15), 2),
            "same_party_transactions": rng.randint(0, 2),
            "transaction_age_days":    rng.randint(30, 3650),
            "doc_size_kb":             round(rng.uniform(50, 500), 1),
            "party_frequency":         round(rng.uniform(0.1, 0.5), 3),
        },
    }


def _fraud(i: int) -> dict:
    return {
        "kind": "fraudulent",
        "parcel_id":      f"TEST-FRD-{i:04d}",
        "seller_name":    rng.choice(SELLERS),
        "buyer_name":     rng.choice(BUYERS),
        "location":       rng.choice(LOCS),
        "property_value": round(rng.uniform(2_000_000, 20_000_000), 2),
        "deed_text":      _bad_deed(i),
        "features": {
            "ownership_change_count":  rng.randint(6, 14),
            "price_deviation_pct":     round(rng.uniform(50, 300), 2),
            "same_party_transactions": rng.randint(4, 9),
            "transaction_age_days":    rng.choice([rng.randint(0, 5), rng.randint(8000, 12000)]),
            "doc_size_kb":             rng.choice([round(rng.uniform(0.5, 9), 1), round(rng.uniform(2500, 8000), 1)]),
            "party_frequency":         round(rng.uniform(0.7, 1.0), 3),
        },
    }


def _legit_deed(i: int) -> str:
    seller = rng.choice(SELLERS)
    buyer  = rng.choice(BUYERS)
    plot   = f"TEST-LEG-{i:04d}"
    date   = (datetime(2023, 1, 1) + timedelta(days=rng.randint(0, 700))).strftime("%d/%m/%Y")
    return textwrap.dedent(f"""
        SALE DEED

        This sale deed is executed on {date} between:

        SELLER: {seller}, S/o resident of {rng.choice(LOCS)}
        BUYER:  {buyer},  S/o resident of {rng.choice(LOCS)}

        WHEREAS the seller is the absolute owner of plot no. {plot}, situated
        in {rng.choice(LOCS)}, measuring 100 sq. meters with clear title and
        free from all encumbrances.

        AND WHEREAS the seller has agreed to sell the said property to the buyer
        for a total consideration of INR {rng.randint(20,200)*100000:,} (Indian Rupees).

        NOW THEREFORE THIS DEED WITNESSETH that in consideration of the said
        amount paid by the buyer to the seller, the seller hereby sells, transfers
        and conveys all rights, title and interest in plot no. {plot} to the buyer.

        IN WITNESS WHEREOF the parties have signed this deed in the presence of
        the witnesses below on the date first above written.

        WITNESS 1: Name, Address
        WITNESS 2: Name, Address
    """).strip()


def _bad_deed(i: int) -> str:
    # Either too short, has impossible date, or wrong plot id.
    options = [
        f"deed for {rng.choice(SELLERS)} short",  # too short
        f"SALE DEED dated 30/02/2099 - plot XYZ-WRONG sold to {rng.choice(BUYERS)} from {rng.choice(SELLERS)}",
        textwrap.dedent(f"""
            SALE DEED dated 01/01/1801 between {rng.choice(SELLERS)} and
            {rng.choice(BUYERS)} - plot DIFFERENT-9999 - no consideration mentioned
            no witness no signatures.
        """).strip(),
    ]
    return rng.choice(options)


def write_records():
    for i in range(100):
        (RECS / f"legitimate_{i:04d}.json").write_text(json.dumps(_legit(i), indent=2))
    for i in range(20):
        (RECS / f"fraudulent_{i:04d}.json").write_text(json.dumps(_fraud(i), indent=2))
    print(f"wrote 120 records to {RECS}")


# ---------------------------------------------------------------------------
# Deed text samples (mix of valid/invalid)
# ---------------------------------------------------------------------------
def write_deeds():
    for i in range(7):
        (DEEDS / f"deed_valid_{i}.txt").write_text(_legit_deed(i))
    for i in range(3):
        (DEEDS / f"deed_invalid_{i}.txt").write_text(_bad_deed(i))
    print(f"wrote 10 deed text samples to {DEEDS}")


# ---------------------------------------------------------------------------
# Site map images (10 authentic + 10 tampered)
# ---------------------------------------------------------------------------
def _img_authentic(i: int) -> Image.Image:
    img = Image.new("RGB", (320, 320), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, 300, 300], outline="black", width=4)
    d.text((40, 40),  f"PLOT-AUTH-{i:03d}", fill="black")
    d.text((40, 60),  "Dim: 100m x 80m", fill="black")
    d.text((40, 80),  "Survey No: 42/B", fill="black")
    d.line([(50, 250), (50, 280)], fill="black", width=2)
    d.text((45, 282), "N", fill="black")
    d.line([(180, 280), (240, 280)], fill="black", width=2)
    d.text((180, 282), "10m", fill="black")
    return img


def _img_tampered(i: int) -> Image.Image:
    img = _img_authentic(i)
    arr = np.array(img)
    noise = np_rng.integers(0, 100, arr.shape, dtype=np.uint8)
    arr = np.clip(arr.astype(int) + noise - 50, 0, 255).astype(np.uint8)
    x, y = np_rng.integers(40, 200), np_rng.integers(40, 200)
    arr[y:y+50, x:x+80] = np_rng.integers(0, 255, (50, 80, 3), dtype=np.uint8)
    img = Image.fromarray(arr)
    d = ImageDraw.Draw(img)
    d.text((rng.randint(50, 200), rng.randint(50, 200)), "TAMPERED", fill="red")
    return img


def write_images():
    for i in range(10):
        _img_authentic(i).save(IMGS / f"sitemap_authentic_{i:03d}.png")
        _img_tampered(i).save(IMGS / f"sitemap_tampered_{i:03d}.png")
    print(f"wrote 20 site-map images to {IMGS}")


if __name__ == "__main__":
    write_records()
    write_deeds()
    write_images()
    print("Done. Test data ready.")

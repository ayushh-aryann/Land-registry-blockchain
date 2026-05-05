"""Ethereum (Hardhat) anchor client."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

log = logging.getLogger("ethereum_client")

try:
    from web3 import Web3
    HAS_WEB3 = True
except Exception:                              # pragma: no cover
    HAS_WEB3 = False

ETH_NODE      = os.environ.get("ETH_NODE", "http://127.0.0.1:8545")
ETH_DRY_RUN   = os.environ.get("ETH_DRY_RUN", "0") == "1"
ADDR_PATH     = Path(os.environ.get(
    "ETH_ADDRESSES",
    str(Path(__file__).parent / "contract_addresses.json"),
))
ABI_DIR       = Path(__file__).parent / "abi"


def _b32(s: str) -> bytes:
    """Pad / truncate a string to bytes32."""
    if isinstance(s, bytes):
        return (s + b"\0" * 32)[:32]
    if s.startswith("0x") and len(s) <= 66:
        h = s[2:]
        return bytes.fromhex(h.ljust(64, "0"))[:32]
    b = s.encode("utf-8")
    return (b + b"\0" * 32)[:32]


class EthereumClient:
    def __init__(self):
        self.w3 = None
        self.anchor = None
        self.registry = None
        self.account = None
        self.address = {}
        self._dry_records: Dict[str, Dict[str, Any]] = {}
        self._connect()

    def _connect(self) -> None:
        if ETH_DRY_RUN or not HAS_WEB3:
            log.warning("Ethereum running in dry-run mode")
            return
        try:
            self.w3 = Web3(Web3.HTTPProvider(ETH_NODE))
            if not self.w3.is_connected():
                log.warning("web3 not connected to %s - dry-run", ETH_NODE)
                self.w3 = None
                return
            self.account = self.w3.eth.accounts[0]
            self._load_contracts()
        except Exception as e:                  # pragma: no cover
            log.warning("Ethereum connect failed: %s", e)
            self.w3 = None

    def _load_contracts(self) -> None:
        if not ADDR_PATH.exists():
            log.warning("Contract addresses file not found at %s", ADDR_PATH)
            return
        self.address = json.loads(ADDR_PATH.read_text())
        anchor_abi = json.loads((ABI_DIR / "LandRegistryAnchor.json").read_text())
        self.anchor = self.w3.eth.contract(
            address=Web3.to_checksum_address(self.address["LandRegistryAnchor"]),
            abi=anchor_abi,
        )
        try:
            registry_abi = json.loads((ABI_DIR / "LandRegistry.json").read_text())
            self.registry = self.w3.eth.contract(
                address=Web3.to_checksum_address(self.address["LandRegistry"]),
                abi=registry_abi,
            )
        except FileNotFoundError:
            self.registry = None

    def is_connected(self) -> bool:
        return ETH_DRY_RUN or (self.w3 is not None and self.w3.is_connected())

    def anchor_record(self, parcel_id: str, fabric_tx_hash: str,
                      ipfs_cid: str, risk_score: float,
                      merkle_root: str) -> str:
        risk_scaled = int(round(risk_score * 1000))
        if self.w3 is None or self.anchor is None:
            tx = "0x" + os.urandom(32).hex()
            self._dry_records[parcel_id] = {
                "fabricTxHash": fabric_tx_hash,
                "ipfsCid": ipfs_cid,
                "riskScore": risk_scaled,
                "merkleRoot": merkle_root,
                "tx": tx,
            }
            return tx

        tx = self.anchor.functions.anchor(
            _b32(parcel_id),
            _b32(fabric_tx_hash),
            _b32(ipfs_cid),
            risk_scaled,
            _b32(merkle_root),
        ).transact({"from": self.account})
        receipt = self.w3.eth.wait_for_transaction_receipt(tx, timeout=120)
        return receipt.transactionHash.hex()

    def get_anchored_record(self, parcel_id: str) -> Optional[Dict[str, Any]]:
        if self.w3 is None or self.anchor is None:
            return self._dry_records.get(parcel_id)
        try:
            r = self.anchor.functions.getRecord(_b32(parcel_id)).call()
            return {
                "fabricTxHash": "0x" + r[0].hex(),
                "ipfsCid":      "0x" + r[1].hex(),
                "riskScore":    int(r[2]),
                "merkleRoot":   "0x" + r[3].hex(),
                "oracle":       r[4],
                "timestamp":    int(r[5]),
                "exists":       bool(r[6]),
            }
        except Exception:                       # pragma: no cover
            return None

    def verify_on_chain(self, parcel_id: str) -> bool:
        if self.w3 is None or self.anchor is None:
            return parcel_id in self._dry_records
        try:
            return bool(self.anchor.functions.verify(_b32(parcel_id)).call())
        except Exception:
            return False

    def total_anchored(self) -> int:
        if self.w3 is None or self.anchor is None:
            return len(self._dry_records)
        return int(self.anchor.functions.getTotalAnchored().call())


_client: Optional[EthereumClient] = None


def get_client() -> EthereumClient:
    global _client
    if _client is None:
        _client = EthereumClient()
    return _client

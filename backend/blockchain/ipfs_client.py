"""IPFS client wrapper.

Prefers a real Kubo node (HTTP API on /ip4/127.0.0.1/tcp/5001) but
falls back to local on-disk storage with a deterministic CID-like
identifier so the API never breaks if IPFS is offline.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

log = logging.getLogger("ipfs_client")

IPFS_API     = os.environ.get("IPFS_API", "/ip4/127.0.0.1/tcp/5001")
IPFS_GATEWAY = os.environ.get("IPFS_GATEWAY", "http://localhost:8080")
IPFS_DRY_DIR = Path(os.environ.get("IPFS_DRY_DIR", "backend/_ipfs_local"))
IPFS_DRY_DIR.mkdir(parents=True, exist_ok=True)

try:
    import ipfshttpclient
    HAS_IPFS = True
except Exception:                              # pragma: no cover
    HAS_IPFS = False

try:
    import requests
    HAS_REQUESTS = True
except Exception:                              # pragma: no cover
    HAS_REQUESTS = False


def _fake_cid(data: bytes) -> str:
    """Deterministic CID-like identifier (Qm... for visual parity)."""
    h = hashlib.sha256(data).hexdigest()
    return "Qm" + h[:44]


class IPFSClient:
    def __init__(self):
        self.client = None
        self.api_url = self._http_api_url(IPFS_API)
        self._connect()

    @staticmethod
    def _http_api_url(multi: str) -> str:
        if multi.startswith("http"):
            return multi.rstrip("/")
        # /ip4/127.0.0.1/tcp/5001 -> http://127.0.0.1:5001
        parts = multi.strip("/").split("/")
        if len(parts) >= 4:
            return f"http://{parts[1]}:{parts[3]}"
        return "http://127.0.0.1:5001"

    def _connect(self) -> None:
        if HAS_IPFS:
            try:
                self.client = ipfshttpclient.connect(IPFS_API)
                self.client.id()  # ping
                return
            except Exception as e:              # pragma: no cover
                log.warning("ipfshttpclient connect failed: %s", e)
                self.client = None

    def _http_post(self, endpoint: str, files=None, params=None) -> Optional[Dict[str, Any]]:
        if not HAS_REQUESTS:
            return None
        try:
            r = requests.post(f"{self.api_url}{endpoint}", files=files, params=params, timeout=20)
            if r.status_code != 200:
                return None
            try:
                return r.json()
            except Exception:
                # Newline-delimited JSON
                lines = [l for l in r.text.splitlines() if l.strip()]
                return json.loads(lines[-1]) if lines else None
        except Exception as e:                  # pragma: no cover
            log.warning("IPFS HTTP call failed: %s", e)
            return None

    def is_connected(self) -> bool:
        if self.client is not None:
            return True
        if HAS_REQUESTS:
            try:
                r = requests.post(f"{self.api_url}/api/v0/id", timeout=5)
                return r.status_code == 200
            except Exception:
                return False
        return False

    # ---------- public ----------
    def add_file(self, file_bytes: bytes, filename: str = "blob") -> str:
        if self.client is not None:
            try:
                res = self.client.add_bytes(file_bytes)
                return res
            except Exception as e:              # pragma: no cover
                log.warning("IPFS add_bytes failed: %s", e)

        if HAS_REQUESTS:
            res = self._http_post("/api/v0/add", files={"file": (filename, file_bytes)})
            if res and "Hash" in res:
                return res["Hash"]

        # Fallback - write to local IPFS_DRY_DIR
        cid = _fake_cid(file_bytes)
        (IPFS_DRY_DIR / cid).write_bytes(file_bytes)
        return cid

    def add_json(self, data: Dict[str, Any]) -> str:
        return self.add_file(json.dumps(data, sort_keys=True).encode("utf-8"), "data.json")

    def get_file(self, cid: str) -> Optional[bytes]:
        if self.client is not None:
            try:
                return self.client.cat(cid)
            except Exception:
                pass
        if HAS_REQUESTS:
            try:
                r = requests.post(f"{self.api_url}/api/v0/cat", params={"arg": cid}, timeout=20)
                if r.status_code == 200:
                    return r.content
            except Exception:
                pass
        path = IPFS_DRY_DIR / cid
        return path.read_bytes() if path.exists() else None

    def get_gateway_url(self, cid: str) -> str:
        return f"{IPFS_GATEWAY.rstrip('/')}/ipfs/{cid}"


_client: Optional[IPFSClient] = None


def get_client() -> IPFSClient:
    global _client
    if _client is None:
        _client = IPFSClient()
    return _client

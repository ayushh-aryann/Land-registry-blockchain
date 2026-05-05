"""Merkle tree builder for batched Fabric -> Ethereum anchoring.

Batch size = 5 by default. When a batch fills, the caller computes the
root and submits an `anchor()` call to LandRegistryAnchor on Ethereum.
"""
from __future__ import annotations

import hashlib
import threading
from typing import Callable, List, Optional


def _h(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


class MerkleTree:
    def __init__(self, leaves: List[str]):
        # accept hex strings or "0x..." strings
        self.leaves: List[bytes] = []
        for l in leaves:
            s = l.lower()
            if s.startswith("0x"):
                s = s[2:]
            try:
                self.leaves.append(bytes.fromhex(s.zfill(64)) if len(s) % 2 == 0 else _h(l.encode()))
            except ValueError:
                self.leaves.append(_h(l.encode()))

    def root(self) -> str:
        if not self.leaves:
            return "0x" + "0" * 64
        layer = list(self.leaves)
        while len(layer) > 1:
            nxt = []
            for i in range(0, len(layer), 2):
                a = layer[i]
                b = layer[i + 1] if i + 1 < len(layer) else a
                nxt.append(_h(a + b))
            layer = nxt
        return "0x" + layer[0].hex()


class MerkleBatcher:
    """Thread-safe FIFO accumulator that fires a callback when full."""

    def __init__(self, batch_size: int = 5,
                 on_full: Optional[Callable[[List[str], str], None]] = None):
        self.batch_size = batch_size
        self.on_full = on_full
        self._lock = threading.Lock()
        self._pending: List[str] = []

    def add(self, tx_hash: str) -> Optional[str]:
        """Add a tx hash. Returns the merkle root if a batch was completed."""
        with self._lock:
            self._pending.append(tx_hash)
            if len(self._pending) < self.batch_size:
                return None
            batch = self._pending[: self.batch_size]
            self._pending = self._pending[self.batch_size:]

        root = MerkleTree(batch).root()
        if self.on_full is not None:
            try:
                self.on_full(batch, root)
            except Exception as e:              # pragma: no cover
                import logging
                logging.getLogger("merkle").warning("on_full failed: %s", e)
        return root

    def flush(self) -> Optional[str]:
        """Force-anchor whatever is left."""
        with self._lock:
            if not self._pending:
                return None
            batch = list(self._pending)
            self._pending.clear()
        root = MerkleTree(batch).root()
        if self.on_full is not None:
            self.on_full(batch, root)
        return root

    def pending_count(self) -> int:
        with self._lock:
            return len(self._pending)

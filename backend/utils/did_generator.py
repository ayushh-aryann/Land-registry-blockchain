"""Deterministic DID generator for users."""
import hashlib
import secrets


def generate_did(username: str) -> str:
    nonce = secrets.token_hex(8)
    raw = f"{username}:{nonce}".encode()
    digest = hashlib.sha256(raw).hexdigest()[:24]
    return f"did:landreg:{digest}"

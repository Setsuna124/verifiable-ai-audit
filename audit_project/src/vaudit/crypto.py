"""Cryptographic helpers for the audit prototype.

Only standard library + ``cryptography`` (Ed25519) are used.  The module is
deliberately small so that the trust assumptions are easy to inspect.
"""
from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def canonical_json(obj: Any) -> str:
    """Deterministic JSON used for every hash and signature in this project."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def hash_obj(obj: Any) -> str:
    return sha256_hex(canonical_json(obj))


def b64e(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64d(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


@dataclass
class KeyPair:
    """An Ed25519 key pair with JSON-friendly signatures."""

    name: str
    private: Ed25519PrivateKey
    public: Ed25519PublicKey

    @classmethod
    def from_seed(cls, name: str, seed: str) -> "KeyPair":
        # Deterministic development keys.  They are NOT secret and must not be
        # used outside this course prototype.
        raw = hashlib.sha256(("vaudit-dev-key:" + seed).encode("utf-8")).digest()
        private = Ed25519PrivateKey.from_private_bytes(raw)
        return cls(name=name, private=private, public=private.public_key())

    @property
    def public_bytes(self) -> bytes:
        return self.public.public_bytes(Encoding.Raw, PublicFormat.Raw)

    @property
    def public_key_b64(self) -> str:
        return b64e(self.public_bytes)

    def sign_bytes(self, message: bytes) -> str:
        return b64e(self.private.sign(message))

    def sign_obj(self, obj: Any) -> str:
        return self.sign_bytes(canonical_json(obj).encode("utf-8"))

    def verify_bytes(self, message: bytes, signature_b64: str) -> bool:
        try:
            self.public.verify(b64d(signature_b64), message)
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False

    def verify_obj(self, obj: Any, signature_b64: str) -> bool:
        return self.verify_bytes(canonical_json(obj).encode("utf-8"), signature_b64)


def verify_obj_with_public(public_bytes: bytes, obj: Any, signature_b64: str) -> bool:
    try:
        pub = Ed25519PublicKey.from_public_bytes(public_bytes)
        pub.verify(b64d(signature_b64), canonical_json(obj).encode("utf-8"))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False

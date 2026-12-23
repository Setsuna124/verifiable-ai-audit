"""A small, real Fiat-Shamir proof for a single linear inference relation.

This is intentionally a *toy* construction used to exercise the audit layer with
real modular arithmetic and Ed25519 signatures.  It is NOT zkLLM and makes no
claim of production security.  The group is a 254-bit safe-prime subgroup.

Relation proved (all arithmetic modulo q):
    C = g^x,  y = w*x + b  (mod q)
The proof reveals y (the public inference output) and hides x under the
discrete-log assumption in the toy group.
"""
from __future__ import annotations

import hashlib
import secrets
from typing import Any

from .crypto import canonical_json, hash_obj

# Safe prime p = 2q + 1, g of order q.  Generated once for the prototype.
P = 92882184728317790397207441008588954837862178677222943718375561909894859458603
Q = 46441092364158895198603720504294477418931089338611471859187780954947429729301
G = 89903345291645747493244073681222593528189220113367991398385932799939829218389
SCHEME = "schnorr_linear_toy_v1"
GROUP_ID = "safe-prime-254-toy"


def _challenge(c_hex: str, y: int, r_hex: str, context: dict[str, Any]) -> int:
    payload = {
        "scheme": SCHEME,
        "group": GROUP_ID,
        "C": c_hex,
        "y": y,
        "R": r_hex,
        "context": context,
    }
    digest = hashlib.sha256(canonical_json(payload).encode("utf-8")).digest()
    return int.from_bytes(digest, "big") % Q


def commit(x: int) -> int:
    return pow(G, x % Q, P)


def prove_linear(x: int, w: int, b: int, context: dict[str, Any], k: int | None = None) -> dict[str, Any]:
    """Prove y = w*x+b and knowledge of x for C=g^x.

    ``k`` is exposed only for deterministic unit tests; production-like runs use
    ``secrets``.  This toy protocol is not constant-time.
    """
    x %= Q
    w %= Q
    b %= Q
    C = pow(G, x, P)
    y = (w * x + b) % Q
    k = (secrets.randbelow(Q - 1) + 1) if k is None else k % Q
    R = pow(G, k, P)
    c_hex = format(C, "x")
    r_hex = format(R, "x")
    c = _challenge(c_hex, y, r_hex, context)
    z = (k + c * x) % Q
    return {
        "scheme": SCHEME,
        "group": GROUP_ID,
        "C": c_hex,
        "y": y,
        "R": r_hex,
        "z": z,
    }


def verify_linear(proof: dict[str, Any], w: int, b: int, expected_c_hex: str,
                  expected_y: int | None, context: dict[str, Any]) -> tuple[bool, str]:
    """Verify the proof.  Returns (ok, reason)."""
    required = {"scheme", "group", "C", "y", "R", "z"}
    if not required.issubset(proof):
        return False, "missing_proof_fields"
    if proof["scheme"] != SCHEME or proof["group"] != GROUP_ID:
        return False, "unsupported_scheme"
    try:
        C = int(proof["C"], 16)
        R = int(proof["R"], 16)
        y = int(proof["y"])
        z = int(proof["z"])
    except (TypeError, ValueError):
        return False, "malformed_proof"
    if not (1 < C < P and 1 < R < P and 0 <= z < Q):
        return False, "value_out_of_range"
    if format(C, "x") != expected_c_hex:
        return False, "input_commitment_mismatch"
    if expected_y is not None and y != expected_y:
        return False, "output_mismatch"
    # Homomorphic check: g^y == C^w * g^b
    if pow(G, y, P) != (pow(C, w % Q, P) * pow(G, b % Q, P)) % P:
        return False, "linear_relation_failed"
    c = _challenge(proof["C"], y, proof["R"], context)
    if pow(G, z, P) != (R * pow(C, c, P)) % P:
        return False, "schnorr_check_failed"
    return True, "ok"

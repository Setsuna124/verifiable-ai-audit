"""Evidence adapters: a toy zero-knowledge linear proof and a simulated TEE report.

Trust boundary (important):
* ``zk_linear`` is a real Fiat-Shamir proof over a 254-bit subgroup, but only for
  a single linear relation.  It is a teaching construction, not zkLLM.
* ``tee_attestation_sim`` is a *software-signed simulated report*.  It exercises
  the audit workflow and is not a hardware security guarantee.  The report is
  explicitly marked as simulated in the ledger.
"""
from __future__ import annotations

import json
import time
from typing import Any

from .crypto import KeyPair, hash_obj, sha256_hex
from .zk_linear import Q, SCHEME, commit, prove_linear, verify_linear
from .models import model_root_for


def _context(request_id: str, model_root: str, input_commitment: str,
             output_commitment: str, claim: str) -> dict[str, Any]:
    return {
        "request_id": request_id,
        "model_root": model_root,
        "input_commitment": input_commitment,
        "output_commitment": output_commitment,
        "claim": claim,
    }


class ZKLinearAdapter:
    """Generate and verify a toy proof that y = w*x+b for a committed x."""

    evidence_type = "zk_linear"

    def __init__(self, x: int, w: int, b: int) -> None:
        self.x = x % Q
        self.w = w % Q
        self.b = b % Q

    def input_commitment(self) -> str:
        return format(commit(self.x), "x")

    def generate(self, request_id: str, model_root: str, claim: str,
                 coverage: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        input_commitment = self.input_commitment()
        output_commitment = self._output_commitment(input_commitment, model_root, request_id, claim)
        ctx = _context(request_id, model_root, input_commitment, output_commitment, claim)
        proof = prove_linear(self.x, self.w, self.b, ctx)
        evidence = {
            "evidence_type": self.evidence_type,
            "proof": proof,
            "coverage": coverage,
            "numeric_semantics": {"format": "mod_q_254", "quantization": "none", "tolerance": 0},
            "environment": {"kind": "toy_zk_linear", "verifier_id": "verifier"},
        }
        return evidence, ctx

    def _output_commitment(self, input_commitment: str, model_root: str, request_id: str, claim: str) -> str:
        # The output value y is public in this toy proof; the commitment binds the
        # public statement (model, request, input, claim) to the output value.
        y = (self.w * self.x + self.b) % Q
        return hash_obj({
            "model_root": model_root,
            "request_id": request_id,
            "input_commitment": input_commitment,
            "y": y,
            "claim": claim,
        })

    def verify(self, evidence: dict[str, Any], request: dict[str, Any]) -> tuple[bool, str]:
        proof = evidence.get("proof", {})
        ctx = _context(request["request_id"], request["model_root"], request["input_commitment"],
                       request["output_commitment"], request["claim"])
        return verify_linear(proof, self.w, self.b, request["input_commitment"], None, ctx)


class TEEAttestationAdapter:
    """A *simulated* TEE attestation report signed by a registered verifier key.

    The signature is real Ed25519 and can be checked by the verifier service; the
    hardware isolation it represents is NOT real.  Use only to exercise the
    heterogeneous-evidence audit flow.
    """

    evidence_type = "tee_attestation_sim"

    def __init__(self, tee_key: KeyPair) -> None:
        self.tee_key = tee_key

    def generate(self, request_id: str, model_root: str, input_commitment: str,
                 output_commitment: str, claim: str, coverage: dict[str, Any]) -> dict[str, Any]:
        statement = {
            "request_id": request_id,
            "model_root": model_root,
            "input_commitment": input_commitment,
            "output_commitment": output_commitment,
            "claim": claim,
        }
        report = {
            "kind": "tee_attestation_sim",
            "simulated": True,
            "measurement": sha256_hex(model_root + ":measurement"),
            "statement": statement,
            "issued_at": time.time(),
            "nonce": sha256_hex(f"nonce:{request_id}:{model_root}"),
        }
        report["signature"] = self.tee_key.sign_obj(report)
        return {
            "evidence_type": self.evidence_type,
            "report": report,
            "coverage": coverage,
            "numeric_semantics": {"format": "int8_dequantized", "quantization": "per_tensor", "tolerance": 0},
            "environment": {"kind": "tee_sim", "verifier_id": "verifier", "simulated": True},
        }

    def verify(self, evidence: dict[str, Any], request: dict[str, Any],
               public_key_b64: str) -> tuple[bool, str]:
        import base64
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from .crypto import b64d
        report = evidence.get("report", {})
        if not report.get("simulated") is True:
            return False, "report_not_marked_simulated"
        stmt = report.get("statement", {})
        if stmt.get("request_id") != request["request_id"]:
            return False, "statement_request_mismatch"
        if stmt.get("model_root") != request["model_root"]:
            return False, "statement_model_mismatch"
        if stmt.get("input_commitment") != request["input_commitment"]:
            return False, "statement_input_mismatch"
        if stmt.get("output_commitment") != request["output_commitment"]:
            return False, "statement_output_mismatch"
        try:
            pub = Ed25519PublicKey.from_public_bytes(b64d(public_key_b64))
            pub.verify(b64d(report.get("signature", "")),
                       json.dumps({k: v for k, v in report.items() if k != "signature"},
                                  sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
        except Exception:
            return False, "bad_tee_signature"
        return True, "ok"


def evidence_digest(evidence: dict[str, Any]) -> str:
    """Digest of the evidence object; the full object is stored off-chain."""
    return hash_obj(evidence)

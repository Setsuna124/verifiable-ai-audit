"""End-to-end audit workflow over the permissioned-ledger simulator.

This is the integration layer used by experiments and tests.  It makes the
distinction between three states explicit:
    OUTPUT_COMMITTED -> EVIDENCE_SUBMITTED -> VERIFIED / REJECTED
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from .crypto import KeyPair, hash_obj
from .evidence import TEEAttestationAdapter, ZKLinearAdapter, evidence_digest
from .ledger import (FULL_POLICY, LedgerError, Member, PermissionedLedger, Policy,
                     coverage_for_claim)
from .models import DEFAULT_MODEL, LinearModel
from .zk_linear import Q


@dataclass
class Workflow:
    ledger: PermissionedLedger
    model: LinearModel
    zk_adapter: ZKLinearAdapter
    tee_adapter: TEEAttestationAdapter
    x: int

    def request_id(self, n: int) -> str:
        return f"req-{n:04d}"

    def evidence_id(self, n: int) -> str:
        return f"ev-{n:04d}"


def build_workflow(policy: Policy | None = None, model: LinearModel | None = None,
                   x: int = 123456789, with_members: bool = True) -> Workflow:
    ledger = PermissionedLedger(policy=policy or FULL_POLICY)
    if with_members:
        ledger.setup_default_members()
    model = model or DEFAULT_MODEL
    zk_adapter = ZKLinearAdapter(x=x, w=model.w, b=model.b)
    # TEE report signer: a separate hardware-like key held by the service provider.
    tee_key = KeyPair.from_seed("tee-device-01", "tee-device-01")
    tee_adapter = TEEAttestationAdapter(tee_key)
    return Workflow(ledger=ledger, model=model, zk_adapter=zk_adapter, tee_adapter=tee_adapter, x=x)


def register_model(wf: Workflow, model: LinearModel | None = None) -> dict[str, Any]:
    model = model or wf.model
    m = wf.ledger.members
    payload = {"model_id": model.model_id, "version": model.version,
               "model_root": model.model_root(), "config": model.config()}
    tx = wf.ledger.make_tx("REGISTER_MODEL", payload, m["publisher"], endorsers=[m["auditor"]])
    return wf.ledger.submit(tx)


def _create_request(wf: Workflow, request_id: str, claim: str = "forward_only") -> dict[str, Any]:
    m = wf.ledger.members
    payload = {
        "request_id": request_id,
        "model_id": wf.model.model_id,
        "version": wf.model.version,
        "model_root": wf.model.model_root(),
        "input_commitment": wf.zk_adapter.input_commitment(),
        "claim": claim,
    }
    tx = wf.ledger.make_tx("CREATE_REQUEST", payload, m["provider"])
    return wf.ledger.submit(tx)


def run_audit(wf: Workflow, n: int, evidence_type: str = "zk_linear",
              claim: str = "forward_only", coverage: dict[str, Any] | None = None,
              tamper_evidence: bool = False) -> dict[str, Any]:
    """Run one full audit transaction sequence and return a trace dict."""
    ledger = wf.ledger
    m = ledger.members
    rid = wf.request_id(n)
    eid = wf.evidence_id(n)
    vid = f"ver-{n:04d}"
    trace: dict[str, Any] = {"request_id": rid, "evidence_id": eid, "steps": []}

    def step(name: str, receipt: dict[str, Any]) -> None:
        trace["steps"].append({"name": name, "accepted": receipt.get("accepted"),
                               "reason": receipt.get("reason"), "txid": receipt.get("txid")})

    model_key = f"{wf.model.model_id}@{wf.model.version}"
    if model_key not in ledger.state()["models"]:
        register_model(wf)

    r = _create_request(wf, rid, claim)
    step("create_request", r)
    if not r["accepted"]:
        return trace

    input_commitment = wf.zk_adapter.input_commitment()
    output_commitment = wf.zk_adapter._output_commitment(input_commitment, wf.model.model_root(), rid, claim)
    r = ledger.submit(ledger.make_tx("COMMIT_OUTPUT",
                                     {"request_id": rid, "output_commitment": output_commitment},
                                     m["provider"]))
    step("commit_output", r)
    if not r["accepted"]:
        return trace

    cov = coverage or coverage_for_claim(claim)
    if evidence_type == "zk_linear":
        evidence, _ = wf.zk_adapter.generate(rid, wf.model.model_root(), claim, cov)
    elif evidence_type == "tee_attestation_sim":
        evidence = wf.tee_adapter.generate(rid, wf.model.model_root(), input_commitment,
                                           output_commitment, claim, cov)
    else:
        raise ValueError("unsupported evidence_type")
    if tamper_evidence:
        # Change the public output inside the zk proof or TEE statement; the
        # verifier should reject, and the audit layer should record REJECTED.
        if evidence_type == "zk_linear":
            evidence["proof"]["y"] = (evidence["proof"]["y"] + 1) % Q
        else:
            evidence["report"]["statement"]["output_commitment"] = hash_obj({"tampered": True})

    digest = evidence_digest(evidence)
    storage_uri = f"evidence/{eid}.json"
    ev_payload = {
        "evidence_id": eid,
        "request_id": rid,
        "evidence_type": evidence_type,
        "model_root": wf.model.model_root(),
        "input_commitment": input_commitment,
        "output_commitment": output_commitment,
        "coverage": cov,
        "numeric_semantics": evidence["numeric_semantics"],
        "environment": evidence["environment"],
        "storage_uri": storage_uri,
        "evidence_digest": digest,
    }
    r = ledger.submit(ledger.make_tx("SUBMIT_EVIDENCE", ev_payload, m["provider"]))
    step("submit_evidence", r)
    if not r["accepted"]:
        return trace

    # The off-chain verifier checks the evidence and produces a signed decision.
    if evidence_type == "zk_linear":
        ok, reason = wf.zk_adapter.verify(evidence, {
            "request_id": rid, "model_root": wf.model.model_root(),
            "input_commitment": input_commitment,
            "output_commitment": output_commitment, "claim": claim,
        })
    else:
        ok, reason = wf.tee_adapter.verify(evidence, {
            "request_id": rid, "model_root": wf.model.model_root(),
            "input_commitment": input_commitment,
            "output_commitment": output_commitment, "claim": claim,
        }, wf.tee_adapter.tee_key.public_key_b64)
    decision = "VERIFIED" if ok else "REJECTED"
    ver_payload = {
        "verification_id": vid,
        "evidence_id": eid,
        "request_id": rid,
        "decision": decision,
        "reason": reason,
        "algorithm_version": "vaudit-verifier-v1",
    }
    r = ledger.submit(ledger.make_tx("SUBMIT_VERIFICATION", ver_payload, m["verifier"]))
    step("submit_verification", r)
    trace["verified"] = ok
    trace["decision"] = decision
    trace["reason"] = reason
    trace["request_status"] = ledger.request_status(rid)
    return trace


def revoke(wf: Workflow, reason: str = "security_fix") -> dict[str, Any]:
    m = wf.ledger.members
    tx = wf.ledger.make_tx("REVOKE_MODEL",
                           {"model_id": wf.model.model_id, "version": wf.model.version,
                            "reason": reason},
                           m["auditor"], endorsers=[m["publisher"]])
    return wf.ledger.submit(tx)

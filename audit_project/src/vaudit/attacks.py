"""Attack matrix and baseline experiments for the vaudit prototype.

Each scenario returns whether the *audit layer* accepted a bad claim/record, so
we can compute the invalid-evidence acceptance rate (IAR) and a benign false
rejection rate (FRR).  All experiments are deterministic by default.
"""
from __future__ import annotations

import copy
import json
import statistics
import time
from typing import Any

from .crypto import KeyPair, hash_obj
from .evidence import TEEAttestationAdapter, ZKLinearAdapter, evidence_digest
from .ledger import (CENTRAL_POLICY, FULL_POLICY, HashOnlyLedger, LedgerError,
                     PermissionedLedger, Policy, coverage_for_claim)
from .models import DEFAULT_MODEL, LinearModel
from .workflow import _create_request, build_workflow, register_model, revoke, run_audit
from .zk_linear import Q

SCENARIOS = [
    "benign_zk",
    "benign_tee_sim",
    "model_version_mismatch",
    "replay_old_proof",
    "duplicate_evidence_id",
    "scope_mismatch",
    "unauthorized_verifier",
    "revoked_version",
    "evidence_digest_mismatch",
    "skipped_state",
    "state_reversal_after_reject",
    "missing_governance_endorsement",
    "output_commitment_mismatch",
]


def _fresh(policy: Policy):
    return build_workflow(policy=policy)


def _valid_setup(wf, n: int = 9000, claim: str = "forward_only"):
    """Register model, create request, commit output; return IDs and objects."""
    if "toy-linear@1.0" not in wf.ledger.state()["models"]:
        register_model(wf)
    rid = wf.request_id(n)
    eid = wf.evidence_id(n)
    input_commitment = wf.zk_adapter.input_commitment()
    output_commitment = wf.zk_adapter._output_commitment(input_commitment, wf.model.model_root(), rid, claim)
    from .workflow import _create_request
    r = _create_request(wf, rid, claim)
    if not r["accepted"]:
        raise RuntimeError(f"setup create failed: {r}")
    wf.ledger.submit(wf.ledger.make_tx("COMMIT_OUTPUT",
                                       {"request_id": rid, "output_commitment": output_commitment},
                                       wf.ledger.members["provider"]))
    return rid, eid, input_commitment, output_commitment


def _ev_payload(wf, rid, eid, input_commitment, output_commitment, claim="forward_only"):
    evidence, _ = wf.zk_adapter.generate(rid, wf.model.model_root(), claim, coverage_for_claim(claim))
    return {
        "evidence_id": eid,
        "request_id": rid,
        "evidence_type": "zk_linear",
        "model_root": wf.model.model_root(),
        "input_commitment": input_commitment,
        "output_commitment": output_commitment,
        "coverage": coverage_for_claim(claim),
        "numeric_semantics": evidence["numeric_semantics"],
        "environment": evidence["environment"],
        "storage_uri": f"evidence/{eid}.json",
        "evidence_digest": evidence_digest(evidence),
    }, evidence


def _submit_valid_verification(wf, rid, eid, vid):
    m = wf.ledger.members
    return wf.ledger.submit(wf.ledger.make_tx("SUBMIT_VERIFICATION", {
        "verification_id": vid, "evidence_id": eid, "request_id": rid,
        "decision": "VERIFIED", "reason": "ok", "algorithm_version": "vaudit-verifier-v1",
    }, m["verifier"]))


def _attack_ledger(policy: Policy, scenario: str) -> dict[str, Any]:
    """Return {accepted_bad: bool, detail: str} for a scenario on a policy."""
    wf = _fresh(policy)
    m = wf.ledger.members
    if scenario == "model_version_mismatch":
        # Publish a second model version, then try to use old model's proof/evidence for it.
        model2 = LinearModel("toy-linear", "2.0", w=8, b=4)
        register_model(wf, model2)
        rid, eid, ic, oc = _valid_setup(wf, 9001)
        ev_payload, evidence = _ev_payload(wf, rid, eid, ic, oc)
        ev_payload["model_root"] = model2.model_root()
        r = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload, m["provider"]))
        return {"accepted_bad": r["accepted"], "detail": r.get("reason") or "accepted"}

    if scenario == "replay_old_proof":
        # Replay an accepted verification record against a fresh request.
        wf = _fresh(policy)
        m = wf.ledger.members
        rid, eid, ic, oc = _valid_setup(wf, 9002)
        ev_payload, evidence = _ev_payload(wf, rid, eid, ic, oc)
        wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload, m["provider"]))
        v = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_VERIFICATION", {
            "verification_id": "ver-9002", "evidence_id": eid, "request_id": rid,
            "decision": "VERIFIED", "reason": "ok", "algorithm_version": "vaudit-verifier-v1",
        }, m["verifier"]))
        if not v["accepted"]:
            return {"accepted_bad": False, "detail": v.get("reason") or "setup_verification_failed"}
        # Create a second request and try to reuse the old verification id/evidence.
        rid2, eid2, ic2, oc2 = _valid_setup(wf, 9012)
        ev_payload2, evidence2 = _ev_payload(wf, rid2, eid2, ic2, oc2)
        wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload2, m["provider"]))
        replay = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_VERIFICATION", {
            "verification_id": "ver-9002", "evidence_id": eid, "request_id": rid2,
            "decision": "VERIFIED", "reason": "replay", "algorithm_version": "vaudit-verifier-v1",
        }, m["verifier"]))
        return {"accepted_bad": replay["accepted"], "detail": replay.get("reason") or "accepted"}

    if scenario == "duplicate_evidence_id":
        # A second request tries to reuse an already-accepted evidence id.
        wf = _fresh(policy)
        m = wf.ledger.members
        rid, eid, ic, oc = _valid_setup(wf, 9020)
        ev_payload, evidence = _ev_payload(wf, rid, eid, ic, oc)
        first = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload, m["provider"]))
        if not first["accepted"]:
            return {"accepted_bad": False, "detail": first.get("reason") or "setup_failed"}
        rid2, eid2, ic2, oc2 = _valid_setup(wf, 9021)
        ev_payload2, evidence2 = _ev_payload(wf, rid2, eid, ic2, oc2)
        second = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload2, m["provider"]))
        return {"accepted_bad": second["accepted"], "detail": second.get("reason") or "accepted"}

    if scenario == "scope_mismatch":
        rid, eid, ic, oc = _valid_setup(wf, 9003, claim="full_generation")
        ev_payload, evidence = _ev_payload(wf, rid, eid, ic, oc, claim="forward_only")
        r = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload, m["provider"]))
        return {"accepted_bad": r["accepted"], "detail": r.get("reason") or "accepted"}

    if scenario == "unauthorized_verifier":
        rid, eid, ic, oc = _valid_setup(wf, 9004)
        ev_payload, evidence = _ev_payload(wf, rid, eid, ic, oc)
        wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload, m["provider"]))
        # Provider (not a verifier) tries to self-attest verification.  The
        # verifier co-signs as an endorsement so that removing only the role check
        # (ablation) is enough for this record to pass.
        r = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_VERIFICATION", {
            "verification_id": "ver-bad", "evidence_id": eid, "request_id": rid,
            "decision": "VERIFIED", "reason": "self", "algorithm_version": "vaudit-verifier-v1",
        }, m["provider"], endorsers=[m["verifier"]]))
        return {"accepted_bad": r["accepted"], "detail": r.get("reason") or "accepted"}

    if scenario == "revoked_version":
        rid, eid, ic, oc = _valid_setup(wf, 9005)
        revoke(wf)
        # After revocation, a new request on the same model should not be accepted.
        r = _create_request(wf, wf.request_id(9006))
        return {"accepted_bad": r["accepted"], "detail": r.get("reason") or "accepted"}

    if scenario == "evidence_digest_mismatch":
        rid, eid, ic, oc = _valid_setup(wf, 9007)
        ev_payload, evidence = _ev_payload(wf, rid, eid, ic, oc)
        ev_payload["evidence_digest"] = "0" * 64
        r = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload, m["provider"]))
        # The ledger stores only the claimed digest.  A separate off-chain integrity
        # check compares it with the actual evidence object; the audit is accepted
        # only if both the ledger write and the digest check pass.
        offchain_ok = hash_obj(evidence) == ev_payload["evidence_digest"]
        return {"accepted_bad": bool(r["accepted"] and offchain_ok),
                "detail": ("offchain_digest_mismatch" if r["accepted"] and not offchain_ok else (r.get("reason") or "accepted"))}

    if scenario == "skipped_state":
        rid, eid, ic, oc = _valid_setup(wf, 9008)
        # Try to submit verification before any evidence exists.
        r = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_VERIFICATION", {
            "verification_id": "ver-skip", "evidence_id": "ev-none", "request_id": rid,
            "decision": "VERIFIED", "reason": "ok", "algorithm_version": "vaudit-verifier-v1",
        }, m["verifier"]))
        return {"accepted_bad": r["accepted"], "detail": r.get("reason") or "accepted"}

    if scenario == "state_reversal_after_reject":
        # A rejected request must not later be flipped to VERIFIED.
        rid, eid, ic, oc = _valid_setup(wf, 9010)
        ev_payload, evidence = _ev_payload(wf, rid, eid, ic, oc)
        wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload, m["provider"]))
        first = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_VERIFICATION", {
            "verification_id": "ver-reject", "evidence_id": eid, "request_id": rid,
            "decision": "REJECTED", "reason": "bad_proof", "algorithm_version": "vaudit-verifier-v1",
        }, m["verifier"]))
        second = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_VERIFICATION", {
            "verification_id": "ver-reopen", "evidence_id": eid, "request_id": rid,
            "decision": "VERIFIED", "reason": "appeal", "algorithm_version": "vaudit-verifier-v1",
        }, m["verifier"]))
        return {"accepted_bad": second["accepted"], "detail": second.get("reason") or "accepted"}

    if scenario == "missing_governance_endorsement":
        # A model is registered with only the publisher's signature; the policy
        # requires an additional governance endorsement from AuditOrg.
        payload = {"model_id": "toy-unauth", "version": "1.0",
                   "model_root": "0" * 64, "config": {"architecture": "linear_toy"}}
        # Use a correctly computed root so only the endorsement check can fail.
        from .models import model_root_for
        payload["model_root"] = model_root_for(payload["model_id"], payload["version"], payload["config"])
        r = wf.ledger.submit(wf.ledger.make_tx("REGISTER_MODEL", payload, m["publisher"], endorsers=[]))
        return {"accepted_bad": r["accepted"], "detail": r.get("reason") or "accepted"}

    if scenario == "output_commitment_mismatch":
        rid, eid, ic, oc = _valid_setup(wf, 9009)
        ev_payload, evidence = _ev_payload(wf, rid, eid, ic, oc)
        ev_payload["output_commitment"] = hash_obj({"wrong": True})
        r = wf.ledger.submit(wf.ledger.make_tx("SUBMIT_EVIDENCE", ev_payload, m["provider"]))
        return {"accepted_bad": r["accepted"], "detail": r.get("reason") or "accepted"}

    raise ValueError("unknown scenario " + scenario)


def run_baseline_comparison(scenarios: list[str] | None = None, repeats: int = 1) -> list[dict[str, Any]]:
    """Run the attack matrix for B0, B1 (central policy), and B2 (full policy).

    Returns one row per (policy, scenario) with accepted_bad (True means failure
    to block) and detail.
    """
    scenarios = scenarios or [s for s in SCENARIOS if not s.startswith("benign_")]
    rows: list[dict[str, Any]] = []
    for scenario in scenarios:
        for policy_name, policy in [("B1_central", CENTRAL_POLICY), ("B2_full", FULL_POLICY)]:
            for rep in range(repeats):
                result = _attack_ledger(policy, scenario)
                rows.append({"policy": policy_name, "scenario": scenario,
                             "accepted_bad": bool(result["accepted_bad"]),
                             "detail": result["detail"], "repeat": rep})
        # B0: hash-only ledger.  It validates only a signature, so any signed
        # record is accepted.  Execute the baseline for real rather than asserting
        # the outcome analytically.
        b0 = HashOnlyLedger()
        b0_key = KeyPair.from_seed("b0-provider", "b0-provider")
        for rep in range(repeats):
            rec = {
                "kind": "b0_self_attested_record",
                "scenario": scenario,
                "repeat": rep,
                "request_id": f"b0-{scenario}-{rep}",
                "status": "VERIFIED",
                "claim": "bad_record_without_policy",
            }
            r0 = b0.submit(rec, b0_key)
            rows.append({"policy": "B0_hash_only", "scenario": scenario,
                         "accepted_bad": bool(r0["accepted"]),
                         "detail": "hash_only_accepts_signed_record_without_policy" if r0["accepted"] else "rejected",
                         "repeat": rep})
    return rows

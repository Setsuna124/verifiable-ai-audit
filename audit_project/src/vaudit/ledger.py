"""A small permissioned-ledger simulator used as the audit layer.

Design notes
------------
* Three organisations (ModelOrg, VerifierOrg, AuditOrg), Ed25519 member keys.
* Transactions carry a client signature and organisation endorsements.
* Chaincode validation is explicit and policy-configurable, so the same code can
  represent the full audit policy or a reduced "central operator" baseline.
* Every accepted transaction is appended to a hash-linked block and replicated
  to one peer per organisation.  Replicas keep their own copy of state.

This is a *simulator*, not Hyperledger Fabric.  It is intended to make the audit
logic and trust assumptions inspectable and reproducible in a course setting.
"""
from __future__ import annotations

import copy
import time
from dataclasses import dataclass, field
from typing import Any

from .crypto import KeyPair, hash_obj, sha256_hex
from .models import model_root_for

SUPPORTED_EVIDENCE = {"zk_linear", "tee_attestation_sim"}
TX_TYPES = {
    "REGISTER_MODEL",
    "REVOKE_MODEL",
    "CREATE_REQUEST",
    "COMMIT_OUTPUT",
    "SUBMIT_EVIDENCE",
    "SUBMIT_VERIFICATION",
}


class LedgerError(Exception):
    """Raised when a transaction is rejected by the ledger/chaincode."""


@dataclass
class Policy:
    # Validation switches.  The full policy enables all of them.
    schema: bool = True
    model_binding: bool = True
    unique_ids: bool = True
    scope_check: bool = True
    version_validity: bool = True
    role_enforcement: bool = True
    state_machine: bool = True
    require_governance_endorsement: bool = True
    require_verifier_endorsement: bool = True


FULL_POLICY = Policy()


CENTRAL_POLICY = Policy(
    schema=True,
    model_binding=True,
    unique_ids=True,
    scope_check=True,
    version_validity=True,
    role_enforcement=False,
    state_machine=True,
    require_governance_endorsement=False,
    require_verifier_endorsement=False,
)


@dataclass
class Member:
    member_id: str
    org: str
    role: str
    key: KeyPair


@dataclass
class Replica:
    org: str
    peer_id: str
    state: dict[str, Any] = field(default_factory=dict)
    blocks: list[dict[str, Any]] = field(default_factory=list)


def _required(payload: dict[str, Any], fields: list[str]) -> None:
    missing = [f for f in fields if f not in payload]
    if missing:
        raise LedgerError("missing_fields:" + ",".join(missing))


def _model_key(model_id: str, version: str) -> str:
    return f"{model_id}@{version}"


def _empty_state() -> dict[str, Any]:
    return {
        "models": {},
        "requests": {},
        "evidences": {},
        "verifications": {},
        "events": [],
    }


def coverage_for_claim(claim: str) -> dict[str, Any]:
    if claim == "forward_only":
        return {
            "forward_pass": True,
            "sampling_included": False,
            "token_range": "single_forward",
        }
    if claim == "full_generation":
        return {
            "forward_pass": True,
            "sampling_included": True,
            "token_range": "full_generation",
        }
    raise LedgerError("unsupported_claim")


def scope_covers(claim: str, coverage: dict[str, Any]) -> bool:
    try:
        required = coverage_for_claim(claim)
    except LedgerError:
        return False
    if not isinstance(coverage, dict):
        return False
    for key in ("forward_pass", "sampling_included", "token_range"):
        if key not in coverage:
            return False
    # For forward_only, we require forward_pass=True and token_range single_forward.
    # sampling_included is not required for forward_only (it is expected False),
    # but for full_generation it must be True.
    if coverage.get("forward_pass") is not True:
        return False
    if coverage.get("token_range") != required["token_range"]:
        return False
    if claim == "full_generation" and coverage.get("sampling_included") is not True:
        return False
    return True


class PermissionedLedger:
    def __init__(self, policy: Policy | None = None, proposer_org: str = "AuditOrg"):
        self.policy = policy or FULL_POLICY
        self.members: dict[str, Member] = {}
        self.replicas: list[Replica] = []
        self.rejected: list[dict[str, Any]] = []
        self._tx_counter = 0
        self.proposer_org = proposer_org
        self._validator_key = KeyPair.from_seed("validator:" + proposer_org, "validator:" + proposer_org)
        self._initialize_replicas()

    def _initialize_replicas(self) -> None:
        # One peer per organisation, three independent copies of state.
        for org in ("ModelOrg", "VerifierOrg", "AuditOrg"):
            self.replicas.append(Replica(org=org, peer_id=f"{org}-peer0", state=_empty_state(), blocks=[]))

    # ------------------------------------------------------------------ members
    def add_member(self, member_id: str, org: str, role: str, key: KeyPair) -> Member:
        if member_id in self.members:
            raise LedgerError("member_already_exists")
        m = Member(member_id=member_id, org=org, role=role, key=key)
        self.members[member_id] = m
        return m

    def setup_default_members(self) -> dict[str, Member]:
        specs = [
            ("publisher", "ModelOrg", "model_publisher"),
            ("provider", "ModelOrg", "service_provider"),
            ("verifier", "VerifierOrg", "verifier"),
            ("auditor", "AuditOrg", "auditor"),
        ]
        for member_id, org, role in specs:
            self.add_member(member_id, org, role, KeyPair.from_seed(member_id, member_id))
        return self.members

    # --------------------------------------------------------------- tx helpers
    def _tx_body(self, tx_type: str, payload: dict[str, Any], signer: Member) -> dict[str, Any]:
        self._tx_counter += 1
        body = {
            "tx_type": tx_type,
            "payload": payload,
            "signer": signer.member_id,
            "org": signer.org,
            "tx_seq": self._tx_counter,
            "timestamp": time.time(),
        }
        return body

    def make_tx(self, tx_type: str, payload: dict[str, Any], signer: Member,
                endorsers: list[Member] | None = None) -> dict[str, Any]:
        body = self._tx_body(tx_type, payload, signer)
        signature = signer.key.sign_obj(body)
        endorsements = []
        for e in endorsers or []:
            endorsements.append({
                "endorser": e.member_id,
                "org": e.org,
                "role": e.role,
                "signature": e.key.sign_obj(body),
            })
        return {"body": body, "signature": signature, "endorsements": endorsements,
                "txid": hash_obj(body)}

    def _required_orgs(self, tx_type: str) -> set[str]:
        return {
            "REGISTER_MODEL": {"ModelOrg", "AuditOrg"},
            "REVOKE_MODEL": {"AuditOrg", "ModelOrg"},
            "CREATE_REQUEST": {"ModelOrg"},
            "COMMIT_OUTPUT": {"ModelOrg"},
            "SUBMIT_EVIDENCE": {"ModelOrg"},
            "SUBMIT_VERIFICATION": {"VerifierOrg"},
        }.get(tx_type, set())

    def _allowed_primary_roles(self, tx_type: str) -> set[tuple[str, str]]:
        return {
            "REGISTER_MODEL": {("ModelOrg", "model_publisher")},
            "REVOKE_MODEL": {("AuditOrg", "auditor")},
            "CREATE_REQUEST": {("ModelOrg", "service_provider")},
            "COMMIT_OUTPUT": {("ModelOrg", "service_provider")},
            "SUBMIT_EVIDENCE": {("ModelOrg", "service_provider")},
            "SUBMIT_VERIFICATION": {("VerifierOrg", "verifier")},
        }.get(tx_type, set())

    def _verify_tx_auth(self, tx: dict[str, Any]) -> Member:
        body = tx.get("body", {})
        txid = tx.get("txid")
        if txid != hash_obj(body):
            raise LedgerError("txid_mismatch")
        signer_id = body.get("signer")
        signer = self.members.get(signer_id)
        if signer is None:
            raise LedgerError("unknown_signer")
        if not signer.key.verify_obj(body, tx.get("signature", "")):
            raise LedgerError("bad_client_signature")
        if body.get("org") != signer.org:
            raise LedgerError("org_mismatch")
        if tx.get("txid") in self._seen_txids():
            raise LedgerError("duplicate_txid")
        if self.policy.role_enforcement:
            if (signer.org, signer.role) not in self._allowed_primary_roles(body.get("tx_type", "")):
                raise LedgerError("unauthorized_role")
        # Endorsements are always cryptographically verified; policy decides which
        # organisations are required.  A transaction may be endorsed by a different
        # organisation than the signer.
        seen_orgs = {signer.org}
        for endorsement in tx.get("endorsements", []):
            endorser = self.members.get(endorsement.get("endorser"))
            if endorser is None:
                raise LedgerError("unknown_endorser")
            if not endorser.key.verify_obj(body, endorsement.get("signature", "")):
                raise LedgerError("bad_endorsement_signature")
            if endorsement.get("org") != endorser.org:
                raise LedgerError("endorser_org_mismatch")
            seen_orgs.add(endorser.org)
        if body.get("tx_type") in ("REGISTER_MODEL", "REVOKE_MODEL") and self.policy.require_governance_endorsement:
            required = self._required_orgs(body.get("tx_type", ""))
            if not required.issubset(seen_orgs):
                raise LedgerError("missing_required_endorsement")
        if body.get("tx_type") == "SUBMIT_VERIFICATION" and self.policy.require_verifier_endorsement:
            if "VerifierOrg" not in seen_orgs:
                raise LedgerError("missing_verifier_endorsement")
        return signer

    def _seen_txids(self) -> set[str]:
        return {tx["txid"] for rep in self.replicas for block in rep.blocks for tx in block["txs"]}

    # --------------------------------------------------------------- chaincode
    def _apply_tx(self, state: dict[str, Any], body: dict[str, Any]) -> None:
        tx_type = body["tx_type"]
        payload = body["payload"]
        now = body["timestamp"]
        signer = self.members[body["signer"]]

        if tx_type == "REGISTER_MODEL":
            _required(payload, ["model_id", "version", "model_root", "config"])
            key = _model_key(payload["model_id"], payload["version"])
            if self.policy.unique_ids and key in state["models"]:
                raise LedgerError("model_already_exists")
            expected = model_root_for(payload["model_id"], payload["version"], payload["config"])
            if self.policy.model_binding and payload["model_root"] != expected:
                raise LedgerError("model_root_mismatch")
            state["models"][key] = {
                "model_id": payload["model_id"],
                "version": payload["version"],
                "model_root": payload["model_root"],
                "config": payload["config"],
                "status": "ACTIVE",
                "created_at": now,
                "created_by": signer.member_id,
            }
            state["events"].append({"type": tx_type, "model_key": key, "at": now, "txid": body.get("txid", "")})

        elif tx_type == "REVOKE_MODEL":
            _required(payload, ["model_id", "version", "reason"])
            key = _model_key(payload["model_id"], payload["version"])
            model = state["models"].get(key)
            if model is None:
                raise LedgerError("model_not_found")
            if model["status"] == "REVOKED":
                raise LedgerError("model_already_revoked")
            model["status"] = "REVOKED"
            model["revoked_at"] = now
            model["revoke_reason"] = payload["reason"]
            state["events"].append({"type": tx_type, "model_key": key, "at": now})

        elif tx_type == "CREATE_REQUEST":
            _required(payload, ["request_id", "model_id", "version", "model_root",
                                "input_commitment", "claim"])
            req_id = payload["request_id"]
            if self.policy.unique_ids and req_id in state["requests"]:
                raise LedgerError("request_already_exists")
            model = state["models"].get(_model_key(payload["model_id"], payload["version"]))
            if model is None:
                raise LedgerError("model_not_found")
            if self.policy.version_validity and model["status"] != "ACTIVE":
                raise LedgerError("model_not_active")
            if self.policy.model_binding and payload["model_root"] != model["model_root"]:
                raise LedgerError("model_root_mismatch")
            if self.policy.schema and payload.get("claim") not in ("forward_only", "full_generation"):
                raise LedgerError("unsupported_claim")
            state["requests"][req_id] = {
                "request_id": req_id,
                "model_id": payload["model_id"],
                "version": payload["version"],
                "model_root": payload["model_root"],
                "input_commitment": payload["input_commitment"],
                "claim": payload["claim"],
                "status": "CREATED",
                "created_at": now,
                "output_commitment": None,
                "evidence_id": None,
                "verified_at": None,
            }
            state["events"].append({"type": tx_type, "request_id": req_id, "at": now})

        elif tx_type == "COMMIT_OUTPUT":
            _required(payload, ["request_id", "output_commitment"])
            req = state["requests"].get(payload["request_id"])
            if req is None:
                raise LedgerError("request_not_found")
            if self.policy.state_machine and req["status"] != "CREATED":
                raise LedgerError("invalid_state_for_output")
            req["output_commitment"] = payload["output_commitment"]
            req["status"] = "OUTPUT_COMMITTED"
            req["output_committed_at"] = now
            state["events"].append({"type": tx_type, "request_id": req["request_id"], "at": now})

        elif tx_type == "SUBMIT_EVIDENCE":
            _required(payload, ["evidence_id", "request_id", "evidence_type", "model_root",
                                "input_commitment", "output_commitment", "coverage",
                                "numeric_semantics", "environment", "storage_uri",
                                "evidence_digest"])
            req = state["requests"].get(payload["request_id"])
            if req is None:
                raise LedgerError("request_not_found")
            if self.policy.state_machine and req["status"] != "OUTPUT_COMMITTED":
                raise LedgerError("invalid_state_for_evidence")
            if self.policy.unique_ids and (payload["evidence_id"] in state["evidences"] or req["evidence_id"] is not None):
                raise LedgerError("evidence_already_submitted")
            if payload["evidence_type"] not in SUPPORTED_EVIDENCE:
                raise LedgerError("unsupported_evidence_type")
            if self.policy.model_binding:
                if payload["model_root"] != req["model_root"]:
                    raise LedgerError("model_root_mismatch")
                if payload["input_commitment"] != req["input_commitment"]:
                    raise LedgerError("input_commitment_mismatch")
                if payload["output_commitment"] != req["output_commitment"]:
                    raise LedgerError("output_commitment_mismatch")
            if self.policy.scope_check and not scope_covers(req["claim"], payload["coverage"]):
                raise LedgerError("evidence_scope_not_covering_claim")
            if self.policy.schema:
                if not isinstance(payload["numeric_semantics"], dict) or "format" not in payload["numeric_semantics"]:
                    raise LedgerError("bad_numeric_semantics")
                if not isinstance(payload["environment"], dict) or not payload["environment"]:
                    raise LedgerError("bad_environment")
                if len(str(payload["evidence_digest"])) != 64:
                    raise LedgerError("bad_evidence_digest")
                if not payload.get("storage_uri"):
                    raise LedgerError("missing_storage_uri")
            state["evidences"][payload["evidence_id"]] = {
                "evidence_id": payload["evidence_id"],
                "request_id": payload["request_id"],
                "evidence_type": payload["evidence_type"],
                "model_root": payload["model_root"],
                "input_commitment": payload["input_commitment"],
                "output_commitment": payload["output_commitment"],
                "coverage": payload["coverage"],
                "numeric_semantics": payload["numeric_semantics"],
                "environment": payload["environment"],
                "storage_uri": payload["storage_uri"],
                "evidence_digest": payload["evidence_digest"],
                "status": "SUBMITTED",
                "submitted_at": now,
            }
            req["evidence_id"] = payload["evidence_id"]
            req["status"] = "EVIDENCE_SUBMITTED"
            state["events"].append({"type": tx_type, "evidence_id": payload["evidence_id"],
                                    "request_id": req["request_id"], "at": now})

        elif tx_type == "SUBMIT_VERIFICATION":
            _required(payload, ["verification_id", "evidence_id", "request_id",
                                "decision", "reason", "algorithm_version"])
            req = state["requests"].get(payload["request_id"])
            ev = state["evidences"].get(payload["evidence_id"])
            if req is None or ev is None:
                raise LedgerError("request_or_evidence_not_found")
            if self.policy.state_machine and req["status"] != "EVIDENCE_SUBMITTED":
                raise LedgerError("invalid_state_for_verification")
            if self.policy.unique_ids and payload["verification_id"] in state["verifications"]:
                raise LedgerError("verification_already_exists")
            if payload["decision"] not in ("VERIFIED", "REJECTED"):
                raise LedgerError("bad_decision")
            if self.policy.role_enforcement and signer.role != "verifier":
                raise LedgerError("only_verifier_can_verify")
            if self.policy.state_machine and req["status"] in ("VERIFIED", "REJECTED"):
                raise LedgerError("terminal_state_cannot_reopen")
            state["verifications"][payload["verification_id"]] = {
                "verification_id": payload["verification_id"],
                "evidence_id": payload["evidence_id"],
                "request_id": payload["request_id"],
                "decision": payload["decision"],
                "reason": payload["reason"],
                "algorithm_version": payload["algorithm_version"],
                "verifier": signer.member_id,
                "at": now,
            }
            req["status"] = payload["decision"]
            req["verified_at"] = now
            state["events"].append({"type": tx_type, "request_id": req["request_id"],
                                    "decision": payload["decision"], "at": now})
        else:
            raise LedgerError("unknown_tx_type")

    # ----------------------------------------------------------------- submit
    def submit(self, tx: dict[str, Any]) -> dict[str, Any]:
        body = tx.get("body", {})
        try:
            signer = self._verify_tx_auth(tx)
            # Execute chaincode against a scratch copy first.
            scratch = copy.deepcopy(self.replicas[0].state)
            self._apply_tx(scratch, body)
        except LedgerError as exc:
            receipt = {"accepted": False, "reason": str(exc), "txid": tx.get("txid"),
                       "tx_type": body.get("tx_type")}
            self.rejected.append(receipt)
            return receipt
        except Exception as exc:  # defensive: never accept on unexpected validation error
            receipt = {"accepted": False, "reason": f"validation_error:{type(exc).__name__}",
                       "txid": tx.get("txid"), "tx_type": body.get("tx_type")}
            self.rejected.append(receipt)
            return receipt

        # Accepted: create one block and replicate.
        prev_hash = self.replicas[0].blocks[-1]["hash"] if self.replicas[0].blocks else "GENESIS"
        height = len(self.replicas[0].blocks) + 1
        block = {
            "height": height,
            "prev_hash": prev_hash,
            "timestamp": body["timestamp"],
            "txs": [{"txid": tx["txid"], "tx_type": body["tx_type"],
                     "payload": body["payload"], "signer": body["signer"],
                     "org": body["org"], "endorsements": tx.get("endorsements", [])}],
            "state_root": hash_obj(scratch),
            "proposer": self.proposer_org,
        }
        block["hash"] = hash_obj(block)
        block["proposer_sig"] = self._validator_key.sign_obj(block)

        for replica in self.replicas:
            # Each replica maintains its own copy (simulated independent state).
            replica.state = copy.deepcopy(scratch)
            replica.blocks.append(copy.deepcopy(block))
        return {"accepted": True, "txid": tx["txid"], "block_height": height,
                "block_hash": block["hash"]}

    # --------------------------------------------------------------- inspection
    def state(self) -> dict[str, Any]:
        return self.replicas[0].state

    def request_status(self, request_id: str) -> str | None:
        req = self.replicas[0].state["requests"].get(request_id)
        return req["status"] if req else None

    def verify_chain(self, replica_index: int = 0) -> tuple[bool, str]:
        blocks = self.replicas[replica_index].blocks
        prev = "GENESIS"
        for i, block in enumerate(blocks):
            if block["height"] != i + 1:
                return False, "bad_height"
            if block["prev_hash"] != prev:
                return False, "prev_hash_mismatch"
            unsigned = {k: v for k, v in block.items() if k not in ("hash", "proposer_sig")}
            if hash_obj(unsigned) != block["hash"]:
                return False, "block_hash_mismatch"
            signed = {k: v for k, v in block.items() if k != "proposer_sig"}
            if not self._validator_key.verify_obj(signed, block["proposer_sig"]):
                return False, "bad_proposer_signature"
            prev = block["hash"]
        # state root of last block must match state hash
        if blocks and hash_obj(self.replicas[replica_index].state) != blocks[-1]["state_root"]:
            return False, "state_root_mismatch"
        return True, "ok"

    def replicas_agree(self) -> bool:
        hashes = [hash_obj(r.state) for r in self.replicas]
        block_hashes = [[b["hash"] for b in r.blocks] for r in self.replicas]
        return len(set(hashes)) == 1 and len({tuple(x) for x in block_hashes}) == 1

    def tamper_replica(self, replica_index: int, block_index: int, payload_patch: dict[str, Any]) -> None:
        """Test helper: modify a replica's block without updating hashes/signatures."""
        self.replicas[replica_index].blocks[block_index]["txs"][0]["payload"].update(payload_patch)


class HashOnlyLedger:
    """B0 baseline: an append-only list of signed hashes, with no audit policy.

    It is intentionally weak.  It represents the common "put the hash on-chain"
    pattern and accepts any signed record, including self-attested verification.
    """

    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def submit(self, record: dict[str, Any], signer: KeyPair) -> dict[str, Any]:
        rec = dict(record)
        rec["record_hash"] = hash_obj(rec)
        rec["signature"] = signer.sign_obj(rec)
        self.records.append(rec)
        return {"accepted": True, "record_hash": rec["record_hash"]}

    def request_status(self, request_id: str) -> str | None:
        status = None
        for rec in self.records:
            if rec.get("request_id") == request_id and "status" in rec:
                status = rec["status"]
        return status

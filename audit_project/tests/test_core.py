"""Unit and integration tests for the vaudit prototype (standard unittest)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT.parent / ".deps", ROOT.parent / ".pydeps"):
    if p.exists():
        sys.path.insert(0, str(p))

from vaudit.attacks import _attack_ledger
from vaudit.crypto import hash_obj
from vaudit.ledger import CENTRAL_POLICY, FULL_POLICY, Policy
from vaudit.models import DEFAULT_MODEL
from vaudit.workflow import build_workflow, register_model, revoke, run_audit
from vaudit.zk_linear import Q, commit, prove_linear, verify_linear


class ZKLinearTests(unittest.TestCase):
    def setUp(self):
        self.x, self.w, self.b = 12345, 7, 3
        self.ctx = {"request_id": "r1", "model_root": "root", "claim": "forward_only"}
        self.proof = prove_linear(self.x, self.w, self.b, self.ctx, k=987654321)
        self.c = format(commit(self.x), "x")
        self.y = (self.w * self.x + self.b) % Q

    def test_valid_proof_verifies(self):
        ok, reason = verify_linear(self.proof, self.w, self.b, self.c, self.y, self.ctx)
        self.assertTrue(ok, reason)

    def test_wrong_weight_fails(self):
        ok, reason = verify_linear(self.proof, self.w + 1, self.b, self.c, self.y, self.ctx)
        self.assertFalse(ok)

    def test_tampered_output_fails(self):
        bad = dict(self.proof)
        bad["y"] = (self.y + 1) % Q
        ok, _ = verify_linear(bad, self.w, self.b, self.c, None, self.ctx)
        self.assertFalse(ok)

    def test_wrong_context_fails(self):
        ok, _ = verify_linear(self.proof, self.w, self.b, self.c, self.y,
                              {**self.ctx, "request_id": "r2"})
        self.assertFalse(ok)


class WorkflowTests(unittest.TestCase):
    def test_benign_full_workflow(self):
        wf = build_workflow()
        trace = run_audit(wf, 1)
        self.assertEqual(trace["request_status"], "VERIFIED")
        self.assertEqual(wf.ledger.verify_chain(), (True, "ok"))
        self.assertTrue(wf.ledger.replicas_agree())
        self.assertEqual(len(wf.ledger.replicas), 3)
        self.assertGreater(len(wf.ledger.replicas[0].blocks), 0)

    def test_tee_sim_workflow(self):
        wf = build_workflow()
        trace = run_audit(wf, 1, evidence_type="tee_attestation_sim")
        self.assertEqual(trace["request_status"], "VERIFIED")
        ev = wf.ledger.state()["evidences"]["ev-0001"]
        self.assertTrue(ev["environment"]["simulated"])
        self.assertEqual(ev["evidence_type"], "tee_attestation_sim")

    def test_tampered_zk_evidence_is_rejected(self):
        wf = build_workflow()
        trace = run_audit(wf, 1, tamper_evidence=True)
        self.assertEqual(trace["request_status"], "REJECTED")
        self.assertFalse(trace["verified"])

    def test_revocation_blocks_new_request(self):
        wf = build_workflow()
        run_audit(wf, 1)
        r = revoke(wf)
        self.assertTrue(r["accepted"])
        trace = run_audit(wf, 2)
        self.assertEqual(trace["steps"][0]["reason"], "model_not_active")

    def test_duplicate_request_rejected(self):
        wf = build_workflow()
        run_audit(wf, 1)
        trace = run_audit(wf, 1)
        # second run with same request id must be rejected at creation
        self.assertFalse(trace["steps"][0]["accepted"])
        self.assertEqual(trace["steps"][0]["reason"], "request_already_exists")

    def test_tampered_replica_detected(self):
        wf = build_workflow()
        run_audit(wf, 1)
        self.assertTrue(wf.ledger.verify_chain(1)[0])
        wf.ledger.tamper_replica(1, 0, {"version": "9.9"})
        ok, reason = wf.ledger.verify_chain(1)
        self.assertFalse(ok)
        self.assertIn(reason, {"block_hash_mismatch", "state_root_mismatch"})

    def test_wrong_role_endorsement_does_not_help_unauthorized_verifier(self):
        # A provider with a valid verifier co-signature still cannot be the
        # primary verifier under the full policy.
        result = _attack_ledger(FULL_POLICY, "unauthorized_verifier")
        self.assertFalse(result["accepted_bad"])
        self.assertEqual(result["detail"], "unauthorized_role")

    def test_central_policy_allows_self_verification(self):
        result = _attack_ledger(CENTRAL_POLICY, "unauthorized_verifier")
        self.assertTrue(result["accepted_bad"])

    def test_ablation_each_check_is_load_bearing(self):
        cases = [
            (Policy(model_binding=False), "model_version_mismatch"),
            (Policy(unique_ids=False), "duplicate_evidence_id"),
            (Policy(scope_check=False), "scope_mismatch"),
            (Policy(version_validity=False), "revoked_version"),
            (Policy(role_enforcement=False), "unauthorized_verifier"),
            (Policy(state_machine=False), "state_reversal_after_reject"),
            (Policy(require_governance_endorsement=False), "missing_governance_endorsement"),
        ]
        for policy, scenario in cases:
            with self.subTest(scenario=scenario):
                self.assertTrue(_attack_ledger(policy, scenario)["accepted_bad"])

    def test_full_policy_blocks_all_attacks(self):
        scenarios = ["model_version_mismatch", "replay_old_proof", "duplicate_evidence_id",
                     "scope_mismatch", "unauthorized_verifier", "revoked_version",
                     "evidence_digest_mismatch", "skipped_state",
                     "state_reversal_after_reject", "missing_governance_endorsement",
                     "output_commitment_mismatch"]
        for scenario in scenarios:
            with self.subTest(scenario=scenario):
                self.assertFalse(_attack_ledger(FULL_POLICY, scenario)["accepted_bad"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

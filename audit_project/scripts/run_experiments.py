"""Experiment runner: attack matrix, benign verification, ablation, performance."""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
for _p in (ROOT.parent / ".deps", ROOT.parent / ".pydeps"):
    if _p.exists():
        sys.path.insert(0, str(_p))

from vaudit.attacks import SCENARIOS, _attack_ledger, run_baseline_comparison  # noqa: E402
from vaudit.ledger import CENTRAL_POLICY, FULL_POLICY, Policy  # noqa: E402
from vaudit.workflow import build_workflow, run_audit, revoke  # noqa: E402


def run_attack_matrix(out: Path, repeats: int = 20) -> list[dict[str, Any]]:
    rows = run_baseline_comparison(repeats=repeats)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "attack_matrix.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    with open(out / "attack_matrix.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["policy", "scenario", "accepted_bad", "detail", "repeat"])
        w.writeheader()
        w.writerows(rows)
    return rows


def run_benign(out: Path, n: int = 30) -> dict[str, Any]:
    """Run n benign audits through the full policy and measure latency."""
    wf = build_workflow()
    latencies = []
    statuses = []
    for i in range(1, n + 1):
        t0 = time.perf_counter()
        trace = run_audit(wf, i)
        latencies.append((time.perf_counter() - t0) * 1000)
        statuses.append(trace.get("request_status"))
    result = {
        "n": n,
        "verified": sum(1 for s in statuses if s == "VERIFIED"),
        "statuses": {s: statuses.count(s) for s in sorted(set(statuses))},
        "latency_ms": {
            "mean": round(statistics.mean(latencies), 3),
            "median": round(statistics.median(latencies), 3),
            "p95": round(sorted(latencies)[max(0, int(0.95 * len(latencies)) - 1)], 3),
            "min": round(min(latencies), 3),
            "max": round(max(latencies), 3),
        },
        "chain_valid": wf.ledger.verify_chain(),
        "replicas_agree": wf.ledger.replicas_agree(),
        "blocks": len(wf.ledger.replicas[0].blocks),
    }
    with open(out / "benign_results.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return result


def run_ablation(out: Path) -> list[dict[str, Any]]:
    """Remove one audit check at a time and test whether its target attack slips through."""
    cases = [
        ("no_model_binding", Policy(model_binding=False), "model_version_mismatch"),
        ("no_unique_ids", Policy(unique_ids=False), "duplicate_evidence_id"),
        ("no_scope_check", Policy(scope_check=False), "scope_mismatch"),
        ("no_version_validity", Policy(version_validity=False), "revoked_version"),
        ("no_role_enforcement", Policy(role_enforcement=False), "unauthorized_verifier"),
        ("no_state_machine", Policy(state_machine=False), "state_reversal_after_reject"),
        ("no_governance_endorsement", Policy(require_governance_endorsement=False),
         "missing_governance_endorsement"),
    ]
    rows = []
    for name, policy, scenario in cases:
        res = _attack_ledger(policy, scenario)
        rows.append({"ablation": name, "target_scenario": scenario,
                     "accepted_bad": res["accepted_bad"], "detail": res["detail"]})
    with open(out / "ablation_results.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    return rows


def run_performance(out: Path, n: int = 200) -> list[dict[str, Any]]:
    """Measure latency distribution for a single audit and ledger verification."""
    wf = build_workflow()
    lat = []
    verify_lat = []
    for i in range(1, n + 1):
        t0 = time.perf_counter()
        run_audit(wf, i)
        lat.append((time.perf_counter() - t0) * 1000)
        t1 = time.perf_counter()
        ok, _ = wf.ledger.verify_chain()
        verify_lat.append((time.perf_counter() - t1) * 1000)
    lat.sort()
    rows = [{
        "n": n,
        "audit_mean_ms": round(statistics.mean(lat), 3),
        "audit_median_ms": round(statistics.median(lat), 3),
        "audit_p95_ms": round(lat[int(0.95 * n) - 1], 3),
        "audit_p99_ms": round(lat[int(0.99 * n) - 1], 3),
        "verify_chain_mean_ms": round(statistics.mean(verify_lat), 3),
        "blocks": len(wf.ledger.replicas[0].blocks),
        "chain_valid": wf.ledger.verify_chain()[0],
    }]
    with open(out / "performance_results.json", "w", encoding="utf-8") as f:
        json.dump({"summary": rows[0], "latencies_ms": lat}, f, ensure_ascii=False, indent=2)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--repeats", type=int, default=20)
    args = ap.parse_args()
    out = Path(args.out)
    print("== attack matrix ==")
    rows = run_attack_matrix(out, repeats=1 if args.quick else args.repeats)
    for r in rows:
        if r["repeat"] == 0:
            print(f"{r['policy']:14s} {r['scenario']:28s} accepted_bad={r['accepted_bad']} detail={r['detail']}")
    print(f"  total rows={len(rows)}, repeats={1 if args.quick else args.repeats}")
    print("== benign ==")
    print(run_benign(out, n=10 if args.quick else 30))
    print("== ablation ==")
    for r in run_ablation(out):
        print(r)
    print("== performance ==")
    print(run_performance(out, n=30 if args.quick else 200))


if __name__ == "__main__":
    main()

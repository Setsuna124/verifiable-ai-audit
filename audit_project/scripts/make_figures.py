"""Generate publication-style figures from experiment results (Chinese labels)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT.parent / ".deps", ROOT.parent / ".pydeps"):
    if p.exists():
        import sys
        sys.path.insert(0, str(p))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

# Pick an available CJK font on Windows; fall back silently if none.
for name in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Arial Unicode MS"):
    if any(name.lower() in f.name.lower() for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.sans-serif"] = [name]
        break
plt.rcParams["axes.unicode_minus"] = False

RESULTS = ROOT / "results"
FIG = RESULTS / "figures"
FIG.mkdir(parents=True, exist_ok=True)

BLUE = "#2E74B5"
LIGHT = "#9CC3E6"
RED = "#C0392B"
GREEN = "#27AE60"
GREY = "#7F8C8D"


def load(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def fig_iar():
    rows = load("attack_matrix.json")
    policies = ["B0_hash_only", "B1_central", "B2_full"]
    labels = ["B0\n僅存證", "B1\n中心化政策", "B2\n完整方案"]
    rates = []
    for p in policies:
        subset = [r for r in rows if r["policy"] == p]
        rates.append(100 * sum(r["accepted_bad"] for r in subset) / len(subset))
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=160)
    bars = ax.bar(labels, rates, color=[GREY, LIGHT, BLUE], width=0.55)
    for b, v in zip(bars, rates):
        ax.text(b.get_x() + b.get_width() / 2, v + 2, f"{v:.1f}%", ha="center", fontsize=12, fontweight="bold")
    ax.set_ylim(0, 112)
    ax.set_ylabel("無效證據接受率 IAR（%）")
    ax.set_title("攻擊矩陣：無效證據接受率（11 個攻擊情境）", fontsize=13)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "fig_iar_comparison.png")
    plt.close(fig)
    return rates


def fig_scenarios():
    rows = load("attack_matrix.json")
    policies = ["B0_hash_only", "B1_central", "B2_full"]
    scenarios = []
    for r in rows:
        if r["scenario"] not in scenarios:
            scenarios.append(r["scenario"])
    # 0 = blocked, 1 = bad accepted
    matrix = []
    for p in policies:
        vals = []
        for s in scenarios:
            hit = [r for r in rows if r["policy"] == p and r["scenario"] == s]
            vals.append(1 if hit and hit[0]["accepted_bad"] else 0)
        matrix.append(vals)
    fig, ax = plt.subplots(figsize=(10.8, 3.8), dpi=160)
    im = ax.imshow(matrix, cmap="RdYlGn_r", vmin=0, vmax=1, aspect="auto")
    ax.set_yticks(range(len(policies)))
    ax.set_yticklabels(["B0 僅存證", "B1 中心化政策", "B2 完整方案"])
    ax.set_xticks(range(len(scenarios)))
    short = {
        "model_version_mismatch": "模型版本\n錯配", "replay_old_proof": "重放\n舊驗證",
        "duplicate_evidence_id": "重複\n證據ID", "scope_mismatch": "範圍\n不符",
        "unauthorized_verifier": "未授權\n驗證者", "revoked_version": "已撤銷\n版本",
        "evidence_digest_mismatch": "摘要\n不符", "skipped_state": "跳過\n狀態",
        "state_reversal_after_reject": "駁回後\n翻案", "missing_governance_endorsement": "缺治理\n背書",
        "output_commitment_mismatch": "輸出承諾\n不符",
    }
    ax.set_xticklabels([short.get(s, s) for s in scenarios], fontsize=8.5)
    for i in range(len(policies)):
        for j in range(len(scenarios)):
            ax.text(j, i, "接受" if matrix[i][j] else "阻擋", ha="center", va="center",
                    fontsize=8, color="black")
    ax.set_title("各攻擊情境的審計層判定（紅=接受無效證據，綠=阻擋）", fontsize=12)
    fig.tight_layout()
    fig.savefig(FIG / "fig_attack_heatmap.png")
    plt.close(fig)


def fig_ablation():
    rows = load("ablation_results.json")
    names = {
        "no_model_binding": "移除模型根綁定",
        "no_unique_ids": "移除唯一性檢查",
        "no_scope_check": "移除證據範圍檢查",
        "no_version_validity": "移除版本有效期檢查",
        "no_role_enforcement": "移除驗證者角色檢查",
        "no_state_machine": "移除狀態機",
        "no_governance_endorsement": "移除治理背書要求",
    }
    labels = [names.get(r["ablation"], r["ablation"]) for r in rows]
    vals = [1 if r["accepted_bad"] else 0 for r in rows]
    fig, ax = plt.subplots(figsize=(9.6, 4.2), dpi=160)
    colors = [RED if v else GREEN for v in vals]
    bars = ax.barh(range(len(labels)), vals, color=colors, height=0.55)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlim(0, 1.25)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["仍被阻擋", "攻擊成功"])
    ax.set_title("消融實驗：移除單一檢查後，目標攻擊是否得逞", fontsize=12)
    for b, v in zip(bars, vals):
        ax.text(v + 0.03, b.get_y() + b.get_height() / 2,
                "得逞" if v else "仍阻擋", va="center", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "fig_ablation.png")
    plt.close(fig)


def fig_latency():
    perf = load("performance_results.json")
    lat = sorted(perf["latencies_ms"])
    s = perf["summary"]
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=160)
    ax.hist(lat, bins=24, color=LIGHT, edgecolor="white")
    for key, color in [("audit_mean_ms", BLUE), ("audit_p95_ms", RED)]:
        ax.axvline(s[key], color=color, linestyle="--", linewidth=1.6,
                   label=f"{'均值' if 'mean' in key else 'P95'} {s[key]:.1f} ms")
    ax.set_xlabel("單次完整審計延遲（ms）")
    ax.set_ylabel("次數")
    ax.set_title(f"審計延遲分布（n={s['n']}，完整方案）", fontsize=12)
    ax.legend(fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "fig_latency_hist.png")
    plt.close(fig)


if __name__ == "__main__":
    rates = fig_iar()
    fig_scenarios()
    fig_ablation()
    fig_latency()
    print("Figures generated in", FIG)
    print("IAR:", rates)

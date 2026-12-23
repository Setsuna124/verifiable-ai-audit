"""Create results/summary.md from JSON so reported numbers are generated, not typed."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
rows = json.loads((R / "attack_matrix.json").read_text(encoding="utf-8"))
benign = json.loads((R / "benign_results.json").read_text(encoding="utf-8"))
perf = json.loads((R / "performance_results.json").read_text(encoding="utf-8"))["summary"]
abl = json.loads((R / "ablation_results.json").read_text(encoding="utf-8"))
policies = ["B0_hash_only", "B1_central", "B2_full"]
labels = {"B0_hash_only": "B0 僅存證", "B1_central": "B1 中心化政策", "B2_full": "B2 完整方案"}
lines = ["# 實驗結果摘要（自動產生）", "",
         "本文件由 `scripts/summarize_results.py` 從 `results/*.json` 產生，避免手抄數據出錯。", ""]
lines.append(f"- 攻擊情境數：{len({r['scenario'] for r in rows})}")
for p in policies:
    s = [r for r in rows if r["policy"] == p]
    bad = sum(r["accepted_bad"] for r in s)
    lines.append(f"- {labels[p]}：{bad}/{len(s)} 接受無效證據（IAR {100*bad/len(s):.1f}%）")
lines.append(f"- 正常請求：{benign['verified']}/{benign['n']} VERIFIED，3 組織副本一致={benign['replicas_agree']}，鏈驗證={benign['chain_valid']}")
lines.append(f"- 效能（n={perf['n']}）：平均 {perf['audit_mean_ms']} ms，中位 {perf['audit_median_ms']} ms，P95 {perf['audit_p95_ms']} ms，P99 {perf['audit_p99_ms']} ms，全鏈驗證平均 {perf['verify_chain_mean_ms']} ms")
lines.append(f"- 消融：{sum(r['accepted_bad'] for r in abl)}/{len(abl)} 移除單一檢查後目標攻擊得逞")
lines.append("")
lines.append("## B1 仍然接受的攻擊")
lines.append("")
seen = []
for r in rows:
    if r["policy"] == "B1_central" and r["accepted_bad"] and r["scenario"] not in seen:
        seen.append(r["scenario"])
        count = sum(1 for x in rows if x["policy"] == "B1_central" and x["scenario"] == r["scenario"] and x["accepted_bad"])
        total = sum(1 for x in rows if x["policy"] == "B1_central" and x["scenario"] == r["scenario"])
        lines.append(f"- `{r['scenario']}`：{count}/{total} 次接受（{r['detail']}）")
lines.append("")
lines.append("## 詳細數據")
lines.append("")
for f in ["attack_matrix.json", "attack_matrix.csv", "benign_results.json", "ablation_results.json", "performance_results.json", "test_output.txt"]:
    lines.append(f"- `results/{f}`")
(R / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("summary written")

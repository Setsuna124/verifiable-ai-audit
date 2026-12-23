# 實驗結果摘要（自動產生）

本文件由 `scripts/summarize_results.py` 從 `results/*.json` 產生，避免手抄數據出錯。

- 攻擊情境數：11
- B0 僅存證：220/220 接受無效證據（IAR 100.0%）
- B1 中心化政策：40/220 接受無效證據（IAR 18.2%）
- B2 完整方案：0/220 接受無效證據（IAR 0.0%）
- 正常請求：30/30 VERIFIED，3 組織副本一致=True，鏈驗證=[True, 'ok']
- 效能（n=200）：平均 56.379 ms，中位 55.823 ms，P95 108.693 ms，P99 114.05 ms，全鏈驗證平均 51.221 ms
- 消融：7/7 移除單一檢查後目標攻擊得逞

## B1 仍然接受的攻擊

- `unauthorized_verifier`：20/20 次接受（accepted）
- `missing_governance_endorsement`：20/20 次接受（accepted）

## 詳細數據

- `results/attack_matrix.json`
- `results/attack_matrix.csv`
- `results/benign_results.json`
- `results/ablation_results.json`
- `results/performance_results.json`
- `results/test_output.txt`

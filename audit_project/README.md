# vaudit — 許可鏈上的可驗證 AI 推理審計原型

時間壓縮版課程專題的**可運行原型、攻擊實驗與重現包**。主線不是重造 zkLLM，而是做一個許可鏈審計層：把模型版本、推理請求、異質證據、驗證結論與生命週期綁定到同一套狀態機，並用攻擊實驗檢驗它。

> **重要定位：** `PermissionedLedger` 是 Python 實作的**許可鏈模擬器**（3 組織、Ed25519 簽章、多組織背書、區塊雜湊鏈、3 份獨立副本），不是 Hyperledger Fabric，也不是生產級區塊鏈。`zk_linear` 是**真實的有限域 Schnorr/Fiat-Shamir 教學證明**，但只覆蓋一條線性關係；`tee_attestation_sim` 是**軟體簽章的模擬 TEE 報告**，不代表硬體安全。報告與投影片都明確標示這些邊界。

## 快速開始

需求：Python 3.10+；`cryptography`（簽章）；`matplotlib`（畫圖）。本機已安裝在工作區的 `.deps/`（被 `.gitignore` 忽略）。若在你的環境執行：

```powershell
python -m pip install cryptography matplotlib
$env:PYTHONPATH = "E:\Blockchain\audit_project\src"
python audit_project\tests\test_core.py
python audit_project\scripts\run_experiments.py
python audit_project\scripts\make_figures.py
python audit_project\scripts\make_diagrams.py
```

Windows 注意：若 matplotlib 無法寫入使用者目錄，設定 `$env:MPLCONFIGDIR = "audit_project\results\.mplconfig"`。

## 目錄

```text
audit_project/
├── src/vaudit/
│   ├── crypto.py        # Ed25519 簽章、canonical JSON、SHA-256
│   ├── zk_linear.py     # 真實 Schnorr 線性關係證明（教學用，非 zkLLM）
│   ├── models.py        # 小型線性推理模型與模型根
│   ├── evidence.py      # zk_linear 與 tee_attestation_sim 適配器
│   ├── ledger.py        # 許可鏈模擬器、政策開關、baseline
│   ├── workflow.py      # 端到端審計流程
│   └── attacks.py       # 11 個攻擊情境與 baseline 比較
├── scripts/
│   ├── run_experiments.py
│   ├── make_figures.py
│   └── make_diagrams.py
├── tests/test_core.py   # 14 個 unittest
├── results/             # JSON/CSV 數據與 PNG 圖表
└── docs/                # 詳細設計、實驗與限制
```

## 核心機制

1. **模型根綁定**：模型清單（id、version、config）以 canonical JSON 雜湊成 model root；請求與證據都必須指向同一個根。
2. **異質證據適配**：`zk_linear` 與 `tee_attestation_sim` 都必須聲明 `coverage`、`numeric_semantics`、`environment`；鏈碼檢查證據範圍是否覆蓋請求聲明（`forward_only` vs `full_generation`）。
3. **許可鏈狀態機**：`CREATED → OUTPUT_COMMITTED → EVIDENCE_SUBMITTED → VERIFIED / REJECTED`；跳步、重放、駁回後翻案都會被拒。
4. **角色與背書**：ModelOrg（publisher / provider）、VerifierOrg（verifier）、AuditOrg（auditor）；模型登記需 AuditOrg 背書，驗證只能由 verifier 提交。
5. **版本有效期與撤銷**：模型撤銷後不能接受新請求，但歷史事件仍保留。
6. **鏈上鏈下分工**：鏈上只存摘要、索引、狀態；完整證據與模型放鏈下，並由 verifier 驗證。**鏈上一致 ≠ 計算正確。**

## 實驗結果（實測，2026-12-23）

### 攻擊矩陣（11 個攻擊情境，每個重複 20 次，共 220 次/方案）

| 方案 | 無效證據接受率 IAR | 說明 |
|---|---:|---|
| B0 僅存證（hash-only） | 100.0%（220/220） | 沒有 schema、綁定、範圍或狀態機 |
| B1 中心化政策 | 18.2%（40/220） | 保留綁定與狀態機，但沒有角色強制與治理背書 |
| B2 完整方案 | **0.0%（0/220）** | 全部攻擊被拒 |

B1 仍會接受的兩個攻擊（各 20/20）：`unauthorized_verifier`（服務商自行提交「已驗證」）與 `missing_governance_endorsement`（模型登記缺少審計組織背書）。這說明**許可鏈的價值不只在存 hash，而在角色與多方治理規則**。

### 正常請求

- 30 個正常請求全部 `VERIFIED`，鏈驗證通過，3 個組織副本一致。
- 平均延遲 9.847 ms（n=30，小型原型；此數字只作流程成本參考，不代表生產效能）。

### 效能（n=200）

| 指標 | 數值 |
|---|---:|
| 單次完整審計平均 | 56.379 ms |
| 中位數 | 55.823 ms |
| P95 | 108.693 ms |
| P99 | 114.05 ms |
| 全鏈驗證平均 | 51.221 ms |
| 區塊數 | 801 |

> 注意：延遲隨帳本增大而上升（每次交易都複製完整 state 與 blocks，屬原型實作限制）。不能把這些數字外推成 Fabric 或生產系統的效能。

### 消融實驗

移除以下任一檢查，對應的目標攻擊都會得逞：模型根綁定、唯一性檢查、證據範圍檢查、版本有效期、驗證者角色、狀態機、治理背書要求。見 `results/ablation_results.json`。

## 圖表

- `results/figures/fig_architecture.png` — 系統架構
- `results/figures/fig_state_machine.png` — 請求審計狀態機
- `results/figures/fig_iar_comparison.png` — 三種方案的 IAR
- `results/figures/fig_attack_heatmap.png` — 11 個攻擊情境的判定
- `results/figures/fig_ablation.png` — 消融實驗
- `results/figures/fig_latency_hist.png` — 延遲分布

## 測試

```powershell
$env:PYTHONPATH = "E:\Blockchain\audit_project\src"
python -m unittest discover -s audit_project\tests -v
```

結果：14 tests OK（涵蓋 ZK 證明、正常 zk/TEE 流程、篡改證據、撤銷、重複請求、副本篡改、角色、全部攻擊與全部消融）。

## 限制與不主張

- **不是 Fabric**：Python 模擬器，沒有真實共識、P2P 網路、MSP、Raft 或正式 smart-contract runtime。
- **不是 zkLLM**：`zk_linear` 只證一條線性關係；沒有覆蓋 Transformer、Softmax、量化或完整生成。
- **TEE 是模擬**：`tee_attestation_sim` 的簽章是真的，硬體隔離是假的；不能作為硬體安全證據。
- **延遲不是生產數據**：原型有 O(n) 狀態複製，帳本越大越慢。
- **沒有處理**：共謀驗證者、資料可用性攻擊、側信道、完整撤銷/爭議仲裁、隨機性操縱、真實 LLM 語義質量。
- **不是完整文獻回顧**：背景見根目錄既有綜述與規劃文件。

## 對應課程評分

| 評分項 | 本專題的證據 |
|---|---|
| 選題意義與價值 | 模型替換、量化差異、服務商問責、跨組織審計需求 |
| 研究方法科學性 | RQ、威脅模型、baseline、攻擊矩陣、消融、限制 |
| 實驗/原型設計與結果分析 | 可運行原型、14 測試、11 攻擊、200 次效能、4 張實驗圖 |
| 成果先進性 | 證據聲明範圍綁定 + 異質證據狀態機 + 可重複攻擊基準（相對「只存 hash」） |
| 應用價值 | 小型聯盟鏈審計流程、角色治理、部署成本取捨 |

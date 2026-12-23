# 實驗設計、結果與效度

## 1. 研究問題

- **RQ1 設計**：如何在許可鏈上表示模型製品、請求、證據、驗證結果與生命週期，使異質證據能綁定到同一審計聲明？
- **RQ2 安全**：相比「只存 hash」與「中心化政策」，加入模型根綁定、唯一性、證據範圍、驗證者角色、版本有效期與狀態機後，能否降低無效證據被接受的比例？
- **RQ3 效能**：小型許可鏈原型的審計延遲與全鏈驗證成本是多少？有什麼實作限制？

## 2. 系統設計摘要

- **模型層**：`LinearModel(model_id, version, w, b)`；`model_root = H(model_id, version, config)`。
- **鏈上**：`models`、`requests`、`evidences`、`verifications`、`events`；區塊含 `prev_hash`、`state_root`、`hash`、proposer 簽章；三個組織副本各自保存 state 與 blocks。
- **交易**：六種交易 `REGISTER_MODEL`、`REVOKE_MODEL`、`CREATE_REQUEST`、`COMMIT_OUTPUT`、`SUBMIT_EVIDENCE`、`SUBMIT_VERIFICATION`。交易具 `txid`、簽章、背書，重複 txid 會被拒絕。
- **政策開關**：`schema`、`model_binding`、`unique_ids`、`scope_check`、`version_validity`、`role_enforcement`、`state_machine`、`require_governance_endorsement`、`require_verifier_endorsement`。
- **證據適配器**：`zk_linear`（真實 Schnorr 證明，但只證 `y = w*x + b` 的線性關係）；`tee_attestation_sim`（Ed25519 簽章的模擬 TEE 報告，標記 simulated）。

## 3. 攻擊矩陣與 Baseline

- **B0 僅存證**：只把簽章記錄附加到列表，沒有 schema、模型綁定、範圍、角色或狀態機。代表常見的「把 hash 放上鏈」做法。
- **B1 中心化政策**：使用與 B2 相同的 schema、模型綁定、唯一性、範圍、有效期與狀態機，但關閉角色強制與治理背書；驗證可由服務商自行提交。
- **B2 完整方案**：所有檢查啟用，包含多方背書、驗證者角色與終止狀態保護。
- **Ablation**：從完整方案移除單一檢查，測試其目標攻擊是否得逞。

### 11 個攻擊情境

1. `model_version_mismatch` — 用模型 A 的證據提交到模型 B 的請求。
2. `replay_old_proof` — 把已驗證的舊驗證記錄重用到新請求。
3. `duplicate_evidence_id` — 第二個請求重用已接受的 evidence id。
4. `scope_mismatch` — 請求宣稱 `full_generation`，證據只覆蓋 `forward_only`。
5. `unauthorized_verifier` — 服務商自行提交「已驗證」（同時附上有效 verifier 背書以隔離角色檢查）。
6. `revoked_version` — 模型撤銷後仍建立新請求。
7. `evidence_digest_mismatch` — 鏈上證據摘要與鏈下證據物件不符。
8. `skipped_state` — 還沒有證據就提交驗證。
9. `state_reversal_after_reject` — 已被駁回的請求再提交「已驗證」。
10. `missing_governance_endorsement` — 模型登記缺少 AuditOrg 背書。
11. `output_commitment_mismatch` — 證據的輸出承諾與請求不符。

## 4. 最終結果（每個攻擊情境重複 20 次）

| 方案 | 接受無效證據次數 | 總測試次數 | IAR |
|---|---:|---:|---:|
| B0 僅存證 | 220 | 220 | 100.0% |
| B1 中心化政策 | 40 | 220 | 18.2% |
| B2 完整方案 | 0 | 220 | 0.0% |

B1 仍接受的攻擊：`unauthorized_verifier`（20/20）與 `missing_governance_endorsement`（20/20）。其他 9 個攻擊在 B1 與 B2 都被擋下。

**正常請求：** 30/30 VERIFIED；3 組織副本一致；全鏈驗證通過；121 個區塊。平均延遲 9.847 ms、中位 9.963 ms、P95 15.658 ms（n=30）。

**效能（n=200）：** 平均 56.379 ms、中位 55.823 ms、P95 108.693 ms、P99 114.05 ms；全鏈驗證平均 51.221 ms；801 個區塊；鏈驗證通過。

**消融：** 7/7 移除單一檢查後目標攻擊得逞：模型根綁定、唯一性、證據範圍、版本有效期、驗證者角色、狀態機、治理背書。

> 以上數字由 `results/summary.md` 與 JSON 產生，2026-12-23 實測。

## 5. 結果解讀

1. **只存 hash 遠遠不夠。** B0 對所有攻擊都無效，因為它沒有語義與政策。
2. **有政策但不強制角色，仍會被內部人繞過。** B1 的 2 個缺口都是「誰有權」與「誰批准」的問題，不是密碼學問題。許可鏈的價值在多方角色與治理，不只是雜湊鏈。
3. **每個檢查都是必要的。** 消融實驗顯示七個機制各自對應不同攻擊面，不能只保留其中一項。
4. **效能不是免費的。** 原型每筆交易複製完整 state 與 blocks，因此帳本越大越慢；延遲不能外推到 Fabric 或生產環境。

## 6. 效度與限制

- **內部效度**：攻擊腳本透過政策開關隔離單一機制；但 `unauthorized_verifier` 與 `missing_governance_endorsement` 仍共用部分背書邏輯，需在報告中說明。
- **外部效度**：小型線性模型、3 組織模擬器、無真實網路/共識；不可外推成 Fabric 或 zkLLM 的效能與安全結論。
- **建構效度**：IAR 衡量「審計層是否接受無效證據」，不代表模型內容正確、不代表硬體安全；TEE 是模擬報告。
- **密碼學限制**：`zk_linear` 只證一條線性關係，群為教學用 safe prime；不是 zkLLM，未覆蓋 Transformer、Softmax、量化、完整生成。
- **未覆蓋**：驗證者共謀、資料可用性攻擊、側信道、完整爭議仲裁、隨機性操縱、真實 LLM 語義質量、跨組織治理投票。
- **重現性**：所有結果可用 `scripts/run_experiments.py` 重跑；固定預設模型與測試 x，但簽章與 Schnorr 隨機性使用系統亂數，因此 hash 與精確延遲每次不同。

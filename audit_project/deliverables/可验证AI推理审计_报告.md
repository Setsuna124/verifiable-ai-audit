# 許可鏈上的可驗證 AI 推理審計：證據綁定、版本治理與生命週期

**區塊鏈與人工智能課程專題報告**

2026 年 12 月

## 摘要

大模型推理服務的呼叫者往往只能看到輸入、輸出與少量服務元資料，難以確認服務端是否使用約定模型版本、是否更改量化與路由設定。既有文獻提出 zkML／zkLLM、可信執行環境（TEE）、樂觀複核與統計審計等證據，但這些證據的覆蓋範圍、數值語義與信任假設不同，缺少一個把它們綁定到同一請求、模型版本與生命週期的許可鏈審計層。本文設計並實作 vaudit 原型：以三組織許可鏈模擬器承載模型登記、請求、證據、驗證與撤銷狀態；以機器可讀的證據聲明欄位記錄模型根、輸入輸出承諾、覆蓋範圍、數值語義與環境；以政策可配置的鏈碼檢查模型綁定、唯一性、範圍、角色、版本有效期與狀態轉移。原型包含一個真實的有限域 Schnorr 線性關係證明適配器，以及一個明確標示為模擬的 TEE 報告適配器。實驗以 11 個攻擊情境、每情境重複 20 次，比較僅存 hash、中心化政策與完整方案：無效證據接受率分別為 100%、18.2% 與 0%；7 項消融實驗中，移除任一檢查都使對應攻擊得逞；30 個正常請求全部通過，200 次審計平均延遲 56.4 ms。結果表明，許可鏈審計的價值不只在存證，而在把證據聲明範圍、角色與生命週期變成可執行規則；但本原型是教學用模擬器，不能外推為 Fabric 或 zkLLM 的生產效能。

**關鍵詞：** 可驗證 AI 推理；許可鏈；區塊鏈審計；零知識證明；狀態機；證據綁定

## 1 緒論

### 1.1 研究背景

線上推理服務存在明顯的資訊不對稱。使用者提交請求後，服務端會經過身分認證、路由、提示模板、模型版本選擇、量化與注意力內核等環節，最後只返回文字與少量計費欄位。使用者很難判斷服務端是否替換了較小的模型、改動了量化策略、截斷了上下文，或使用了不同的停止條件。這些變更不一定會在輸出中留下可辨認的痕跡，即使服務品質下降，也很難區分是模型能力、隨機採樣、輸入分布，還是服務商沒有履行承諾。

可驗證 AI 推理嘗試把服務聲明變成可檢查的證據。密碼學路線（如 zkML、zkLLM）能對固定計算關係給出形式化保證；TEE 以硬體隔離與遠端證明提供較低常態成本的替代方案；樂觀複核與統計審計則以較低的常態成本換取概率性或爭議觸發的保證。這些路線各有適用邊界，不能簡單互相取代。

區塊鏈在其中的角色，是讓多個不完全互信的主體共享一份追加式狀態：模型版本何時獲批、某次請求提交了什麼證據、驗證結論由誰作出、版本何時被撤銷、爭議如何結束。但既有文獻也反覆指出：**鏈上記錄一致，不能推出離線計算正確；哈希只能指向記錄，不能證明神經網路算對。** 因此，真正的問題不是「把 hash 放上鏈」，而是如何把不同強度的證據、模型版本與治理規則綁定成可執行的審計流程。

本專題的前期文獻綜述已梳理 zkML、zkLLM、TEE、樂觀複核、行為審計與區塊鏈治理的研究，並指出「跨機構審計體系尚缺統一語義與可比評價基準」。本報告在這個缺口上往下做一個可運行的原型與攻擊實驗，而不是再寫一篇文獻回顧。

### 1.2 研究問題

本專題聚焦三個研究問題：

- **RQ1（設計）**：如何在許可鏈上表示模型製品、請求、證據、驗證結果與生命週期狀態，使不同類型的證據能綁定到同一個審計聲明？
- **RQ2（安全）**：相比「只存 hash」與「中心化政策」，加入模型根綁定、唯一性、證據範圍、驗證者角色、版本有效期與狀態機後，能否降低無效證據被接受的比例？
- **RQ3（效能）**：小型許可鏈原型的審計延遲與全鏈驗證成本是多少？有哪些實作限制？

### 1.3 主要貢獻

1. **證據聲明模型**：以機器可讀欄位描述「這份證據到底證了什麼」，包括模型根、請求、輸入輸出承諾、覆蓋範圍、數值語義、環境、驗證者與演算法版本。
2. **許可鏈上的審計狀態機**：將模型版本生命週期、請求狀態、證據提交、驗證通過／拒絕、撤銷與更正串成一條可執行的狀態機，並用鏈碼檢查角色與狀態轉移。
3. **異質證據適配與明確信任邊界**：提供 `zk_linear` 與 `tee_attestation_sim` 兩個適配器；前者是真實的有限域證明（但只證線性關係），後者是軟體簽章的模擬 TEE 報告（明確標示 simulated）。
4. **可重複的攻擊基準**：設計 11 個攻擊情境、三種 baseline、7 項消融實驗與 200 次效能測試，並提供可重跑的程式碼、測試與圖表。

### 1.4 範圍與定位

本專題的貢獻是**許可鏈上的審計綁定與治理層**，不是新的 zkML 證明系統，也不是 Fabric 的生產部署。具體邊界如下：

- 區塊鏈部分是 Python 實作的許可鏈模擬器：三組織、Ed25519 簽章、多組織背書、區塊雜湊鏈、三份獨立副本；沒有真實共識、P2P 網路、MSP 或 Fabric 的 smart-contract runtime。
- 密碼學部分是真實的 Schnorr/Fiat-Shamir 證明，但只覆蓋一條線性關係 `y = w*x + b`；不是 zkLLM，沒有覆蓋 Transformer、Softmax、量化或完整生成。
- TEE 部分是真實 Ed25519 簽章的**模擬報告**，不代表硬體隔離；報告中明確標記 `simulated: true`。
- 實驗使用小型線性模型與模擬聯盟鏈；效能數字不能外推到 Fabric 或生產系統。

## 2 相關工作

### 2.1 可驗證機器學習

SafetyNets 較早把神經網路外包推理寫成算術電路與互動證明問題；Slalom 將線性計算交給 GPU、非線性與保密部分留在可信硬體；Mystique 研究算術／布林、公開／私有、定點／浮點之間的表示轉換；zkCNN 與 ezDPS 分別針對卷積網路與多階段機器學習流水線設計專用證明；zkLLM 以 tlookup 與 zkAttn 將零知識證明擴展到十億參數級語言模型的前向推理。這些工作說明：專用算子協議可以顯著降低證明成本，但證明端仍遠慢於普通推理，且證明語義、量化與算子覆蓋範圍必須明確定義。

### 2.2 硬體、樂觀複核與統計審計

TEE 路線以硬體遠端證明取代密碼學證明，常態成本較低，但安全邊界依賴晶片、韌體、微架構與應用綁定；Foreshadow、Spectre 等攻擊說明隔離假設並非絕對。樂觀複核只在爭議時啟動昂貴重算，適合資料可得、挑戰者有能力且可及時行動的場景。Proof-of-Learning、模型等價檢驗與模型指紋則提供概率性或統計性的證據，成本較低，但檢出能力受樣本數、錯誤比例、測試設計與對手規避影響。**證據強度不同，不能混成一句「已驗證」。**

### 2.3 區塊鏈審計與研究缺口

Hawk 與 Ekiden 分別從隱私智能合約與鏈下 TEE 執行討論機密合約與可信執行；驗證者困境指出，若复核成本高而獎勵不足，理性節點可能選擇不驗證。既有區塊鏈 AI 審計文獻多集中於架構設計、模型登記、憑證索引與治理討論，較少提供可執行的攻擊矩陣與可比實驗。

本專題的定位是：**不主張新的密碼學原語，而是把模型版本、證據範圍、角色與生命週期做成可執行、可攻擊、可重複實驗的許可鏈審計層。** 這正好補上前期綜述指出的「缺少統一語義與可比評價基準」的一部分。

## 3 系統設計

### 3.1 設計目標與威脅模型

設計目標包括：（R1）把模型版本、請求與證據綁定到同一審計聲明；（R2）讓不同證據明確聲明其覆蓋範圍與信任假設；（R3）用狀態機管理生命週期，禁止跳步與駁回後翻案；（R4）以多方角色與背書體現許可鏈治理；（R5）所有實驗可重跑、可檢查。

**威脅模型**考慮以下對手能力：惡意服務商替換模型版本、篡改輸出承諾、重放舊證據、用弱證據冒充強聲明；未授權參與者自行提交「已驗證」；模型撤銷後仍嘗試新請求；外部攻擊者替換鏈下證據檔案。假設：Ed25519 簽章與 SHA-256 抗碰撞性成立；三組織的金鑰不被同時攻破；鏈下驗證者按其角色執行驗證（驗證者合謀不在本原型的防禦範圍）；治理參與者不會同時背叛。**不在範圍內**：側信道、資料可用性攻擊、驗證者合謀、真實共識攻擊、完整爭議仲裁與經濟激勵。

### 3.2 總體架構

![圖 1　可驗證 AI 推理的許可鏈審計原型架構](../results/figures/fig_architecture.png)

系統分三層：

- **離鏈層**：模型權重、配置、量化參數、完整證據（zk 證明或 TEE 報告）、原始輸入輸出與日誌。體積大或含敏感資訊，不上鏈。
- **許可鏈層**：模型登記、請求登記、證據登記、驗證與狀態機、區塊雜湊鏈與三組織副本、撤銷與爭議事件。鏈上只存摘要、索引、狀態與承諾。
- **參與方**：ModelOrg（發布者與服務商）、VerifierOrg（獨立驗證者）、AuditOrg（審計與治理）。模型登記需要 AuditOrg 背書；驗證只能由 verifier 提交。

**信任邊界：** 簽章與雜湊鏈提供記錄完整性；證據是否正確由適配器與驗證者檢查。鏈上記錄一致不代表離線計算正確。

### 3.3 證據聲明模型

每份證據必須附帶以下機器可讀欄位，鏈碼會檢查必要欄位與範圍：

| 欄位 | 含義 | 鏈碼是否檢查 |
|---|---|---|
| `evidence_id` / `request_id` | 證據與請求的唯一識別 | 是（唯一性、關聯） |
| `evidence_type` | `zk_linear` 或 `tee_attestation_sim` | 是（白名單） |
| `model_root` | 模型清單的雜湊 | 是（與請求一致） |
| `input_commitment` / `output_commitment` | 輸入與輸出的承諾 | 是（與請求一致） |
| `coverage` | 是否覆蓋前向計算、是否包含採樣、token 範圍 | 是（必須覆蓋 claim） |
| `numeric_semantics` | 數值格式、量化方式、容差 | 是（基本 schema） |
| `environment` | 證據類型、驗證者、是否模擬 | 是（非空） |
| `storage_uri` / `evidence_digest` | 鏈下位置與內容摘要 | 是（摘要格式與鏈下核對） |

`coverage` 的檢查邏輯是：`forward_only` 要求 `forward_pass=true` 且 `token_range=single_forward`；`full_generation` 還要求 `sampling_included=true` 且 `token_range=full_generation`。因此，只證明前向計算的證據不能用來宣稱完整生成。

### 3.4 許可鏈資料模型與交易

鏈上狀態包含 `models`、`requests`、`evidences`、`verifications` 與 `events`。每筆交易包含交易類型、載荷、簽章者、組織、序號、時間戳、簽章與背書；交易 ID 為交易主體的雜湊。六種交易如下：

| 交易類型 | 主要內容 | 主要簽章者 | 必要背書 |
|---|---|---|---|
| `REGISTER_MODEL` | 模型 ID、版本、模型根、配置 | publisher（ModelOrg） | AuditOrg |
| `REVOKE_MODEL` | 模型 ID、版本、原因 | auditor（AuditOrg） | ModelOrg |
| `CREATE_REQUEST` | 請求 ID、模型版本、模型根、輸入承諾、claim | provider（ModelOrg） | — |
| `COMMIT_OUTPUT` | 請求 ID、輸出承諾 | provider | — |
| `SUBMIT_EVIDENCE` | 證據 ID、請求 ID、證據類型、模型根、輸入輸出承諾、範圍、語義、環境、摘要、位置 | provider | — |
| `SUBMIT_VERIFICATION` | 驗證 ID、證據 ID、請求 ID、決定、原因、演算法版本 | verifier（VerifierOrg） | — |

### 3.5 審計狀態機

![圖 2　請求的審計狀態機](../results/figures/fig_state_machine.png)

請求狀態依序為：

`CREATED → OUTPUT_COMMITTED → EVIDENCE_SUBMITTED → VERIFIED / REJECTED`

任何一步都不能跳過；`VERIFIED` 與 `REJECTED` 是終止狀態，駁回後不能再提交「已驗證」；模型撤銷以追加事件記錄，不刪除歷史，但不再接受新請求。這套狀態機把「結果已返回」、「證據已提交」、「驗證通過」、「模型內容正確」明確區分開來。

### 3.6 異質證據適配器

**`zk_linear`（真實但教學用）**：對線性推理 `y = w*x + b (mod q)`，證明者公開 `C = g^x`，選隨機 `k`，計算 `R = g^k`，以 Fiat-Shamir 得到挑戰 `c = H(C, y, R, context)`，回覆 `z = k + c*x mod q`。驗證者檢查 `g^z = R·C^c` 與 `g^y = C^w·g^b`。這是真實的 Schnorr 型證明，但只覆蓋一條線性關係，群是教學用 254-bit safe prime，不是 zkLLM。

**`tee_attestation_sim`（模擬）**：以 Ed25519 簽章簽署一份包含請求、模型根、輸入輸出承諾與測量值的報告，報告明確標記 `simulated: true`。簽章是真的，硬體隔離是假的；它只用來驗證「異質證據可以走同一審計流程」，不能作為硬體安全保證。

### 3.7 失敗模式與信任假設

系統會攔截：模型版本錯配、重放、重複證據 ID、範圍不符、未授權驗證者、已撤銷版本、摘要不符、跳過狀態、駁回後翻案、缺少治理背書、輸出承諾不符。**無法防禦**：授權驗證者合謀給出假結論、鏈下檔案永久遺失、側信道泄露、模型內容本身錯誤、真實硬體被攻破。這些都寫入報告的限制章節，而不是被「已驗證」一詞掩蓋。

## 4 實作

### 4.1 技術棧與環境

本機沒有 Docker、Go、Node，因此時間限制下沒有部署真正的 Hyperledger Fabric。原型以 Python 3.12 實作，使用 `cryptography` 進行 Ed25519 簽章、`matplotlib` 產圖；核心程式約一千多行，另有測試與實驗腳本。這樣的取捨讓主線能在時間內完成可運行系統與可重複實驗，並在報告中明確標示「許可鏈模擬器」而非冒充 Fabric。

| 模組 | 職責 |
|---|---|
| `crypto.py` | canonical JSON、SHA-256、Ed25519 簽章與驗證 |
| `zk_linear.py` | 線性關係 Schnorr 證明與驗證 |
| `models.py` | 小型線性模型、模型根 |
| `evidence.py` | `zk_linear` 與 `tee_attestation_sim` 適配器 |
| `ledger.py` | 許可鏈模擬器、政策開關、交易與區塊、三組織副本 |
| `workflow.py` | 端到端審計流程 |
| `attacks.py` | 11 個攻擊情境與 baseline 比較 |

### 4.2 簽章、區塊與副本

每個參與方持有 Ed25519 金鑰；交易主體以 canonical JSON 序列化後簽章。鏈碼先驗證交易 ID、簽章者簽章、背書簽章與必要背書組織，再在狀態副本上執行政策檢查；只有通過才產生區塊。區塊包含前一個區塊的雜湊、狀態根、交易、提案組織與提案簽章；三個組織各自保存獨立的 state 與 blocks 副本。`verify_chain` 會檢查高度、前後雜湊、區塊雜湊、提案簽章與最後的狀態根；`replicas_agree` 檢查三份狀態與區塊雜湊是否一致。測試中直接篡改其中一個副本的區塊，會被 `verify_chain` 檢出。

### 4.3 原型規模與可重現性

原型包含 14 個單元與整合測試，涵蓋：ZK 證明正確／錯誤權重／篡改輸出／錯誤上下文、正常 zk 與 TEE 模擬流程、篡改證據被拒、撤銷後拒絕新請求、重複請求被拒、副本篡改被檢出、角色檢查、全部 11 個攻擊被完整方案攔截、以及 7 項消融各自使目標攻擊得逞。測試結果為 `14 tests OK`。

## 5 實驗設計

### 5.1 Baseline

| 代號 | 做法 | 用途 |
|---|---|---|
| B0 僅存證 | 只把簽章記錄附加到列表，沒有 schema、模型綁定、範圍、角色或狀態機 | 代表「把 hash 放上鏈」的常見做法 |
| B1 中心化政策 | 與 B2 相同的 schema、模型綁定、唯一性、範圍、有效期與狀態機，但關閉角色強制與治理背書 | 隔離「許可鏈角色與多方治理」的價值 |
| B2 完整方案 | 所有檢查啟用，包含多方背書、驗證者角色與終止狀態保護 | 本文方案 |
| 消融 | 從 B2 每次移除一個檢查 | 檢查每個機制是否真正必要 |

B0 以 `HashOnlyLedger` 真實執行：它只驗簽章，任何簽章記錄都接受。B1 與 B2 使用同一套程式與政策開關，避免不同實作造成混淆。

### 5.2 攻擊矩陣

| 編號 | 情境 | 錯誤做法 | 預期攔截點 |
|---|---|---|---|
| A1 | 模型版本錯配 | 拿模型 A 的證據提交到模型 B 的請求 | model_root 不一致 |
| A2 | 重放舊驗證 | 把已驗證的舊驗證記錄重用到新請求 | verification_id 唯一性 |
| A3 | 重複證據 ID | 第二個請求重用已接受的 evidence id | evidence_id 唯一性 |
| A4 | 範圍不符 | 請求宣稱完整生成，證據只覆蓋前向 | coverage 不覆蓋 claim |
| A5 | 未授權驗證者 | 服務商自行提交「已驗證」（附有效 verifier 背書以隔離角色檢查） | 驗證者角色 |
| A6 | 已撤銷版本 | 模型撤銷後仍建立新請求 | 版本有效期 |
| A7 | 摘要不符 | 鏈上證據摘要與鏈下證據物件不符 | 鏈下摘要核對 |
| A8 | 跳過狀態 | 還沒有證據就提交驗證 | 狀態機 |
| A9 | 駁回後翻案 | 已被駁回的請求再提交「已驗證」 | 終止狀態保護 |
| A10 | 缺少治理背書 | 模型登記缺少 AuditOrg 背書 | 必要背書檢查 |
| A11 | 輸出承諾不符 | 證據的輸出承諾與請求不符 | output_commitment 綁定 |

### 5.3 指標與程序

- **無效證據接受率 IAR**：在給定政策下，攻擊情境被接受的比例；越低越好。
- **正常請求通過率**：30 個良性請求是否全部 `VERIFIED`。
- **延遲**：完整審計流程（四個交易加上鏈下驗證）的平均、中位、P95、P99；全鏈驗證延遲。
- **消融**：移除單一檢查後，目標攻擊是否得逞（`accepted_bad=true` 表示該檢查是必要的）。
- **重複次數**：每個攻擊情境在每個政策下重複 20 次，共 660 筆攻擊測試；效能測試 200 次；正常請求 30 次。

實驗在同一台 Windows 機器、Python 3.12 下執行；攻擊情境的檢查是確定性的，20 次重複主要確認沒有隨機性造成的差異，而不是做統計顯著性推論。

## 6 結果與分析

### 6.1 攻擊矩陣結果

![圖 3　三種方案的無效證據接受率 IAR](../results/figures/fig_iar_comparison.png)

| 方案 | 接受無效證據次數 | 總測試次數 | IAR |
|---|---:|---:|---:|
| B0 僅存證 | 220 | 220 | 100.0% |
| B1 中心化政策 | 40 | 220 | 18.2% |
| B2 完整方案 | 0 | 220 | 0.0% |

![圖 4　各攻擊情境的審計層判定（紅＝接受無效證據，綠＝阻擋）](../results/figures/fig_attack_heatmap.png)

B0 對 11 個情境全部接受，說明沒有語義與政策的「只存 hash」無法支撐審計。B1 仍接受 `unauthorized_verifier`（20/20）與 `missing_governance_endorsement`（20/20）；其餘 9 個情境被 B1 與 B2 擋下。這兩個缺口都不是密碼學問題，而是「誰有權驗證」與「誰批准模型」的治理問題。

### 6.2 消融實驗

![圖 5　消融實驗：移除單一檢查後，目標攻擊是否得逞](../results/figures/fig_ablation.png)

7 項消融全部顯示：移除對應檢查後，目標攻擊得逞。包括模型根綁定、唯一性、證據範圍、版本有效期、驗證者角色、狀態機、治理背書。這表示完整方案的 0% 不是因為某個檢查特別強，而是多個機制共同覆蓋不同攻擊面。

### 6.3 正常請求與效能

30 個良性請求全部 `VERIFIED`；三組織副本一致；全鏈驗證通過；共 121 個區塊。正常請求的平均延遲為 9.847 ms，中位 9.963 ms，P95 15.658 ms。

![圖 6　審計延遲分布（n=200）](../results/figures/fig_latency_hist.png)

| 指標 | 數值 |
|---|---:|
| 單次完整審計平均（n=200） | 56.379 ms |
| 中位數 | 55.823 ms |
| P95 | 108.693 ms |
| P99 | 114.05 ms |
| 全鏈驗證平均 | 51.221 ms |
| 區塊數 | 801 |

需要特別說明：效能測試中，每次交易都會深層複製完整 state 與 blocks，因此帳本越大、延遲越高；這是原型實作的限制，不是區塊鏈本身的固有成本。56 ms 與 51 ms 只能作為「這個小型原型能做到什麼」的參考，不能外推到 Fabric 或生產系統。

### 6.4 結果分析

1. **只存 hash 不夠。** B0 的 100% IAR 直接說明了「哈希只能指向記錄，不能證明計算正確」。
2. **政策不強制角色，仍會被內部人繞過。** B1 的兩個缺口都是角色與治理問題，而非演算法問題；這正是許可鏈相比公開鏈或中心化日誌的價值所在。
3. **每個檢查都有對應攻擊面。** 消融顯示七項檢查各自必要，不能只保留單一機制。
4. **效能與安全需要權衡。** 完整方案增加了檢查與背書，但換來對 11 類攻擊的攔截；在小規模聯盟鏈中，這個成本是可接受的，但原型還需最佳化。

## 7 討論

### 7.1 為什麼需要許可鏈

如果把這套系統改成中心化資料庫，單一管理員仍可修改記錄、事後否認版本批准，或讓未授權的服務商自行宣稱「已驗證」。許可鏈提供三方共享的追加式狀態、角色與背書規則，讓「誰在何時批准了哪個模型根」、「哪個驗證者提交了什麼結論」、「版本何時被撤銷」可被共同檢查。**但許可鏈本身不提供計算正確性**；它提供的是可追溯、不可否認的審計框架，證據正確性仍要靠 zk、TEE、統計檢驗或獨立复核。

### 7.2 先進性與應用價值

本專題的先進性不在新的密碼學原語，而在於把「證據聲明範圍」、「異質證據」、「角色治理」與「生命週期」做成可執行的狀態機，並用可重複的攻擊矩陣驗證。相比文獻綜述，本專題新增了可運行原型、14 個測試、11 個攻擊情境、7 項消融與 200 次效能數據。應用上，這套模式可用於跨機構 AI 服務審計、模型版本登記、合規問責與高價值請求的抽檢；成本主要是鏈上交易、背書簽章與鏈下驗證，對於小型聯盟鏈是可負擔的。

### 7.3 效度與限制

- **內部效度**：攻擊情境以政策開關隔離單一機制；但 `unauthorized_verifier` 與 `missing_governance_endorsement` 仍共用部分背書邏輯，這是設計上的耦合。
- **外部效度**：小型線性模型、三組織模擬器、無真實共識與網路；不能外推為 Fabric、zkLLM 或生產系統的效能與安全結論。
- **建構效度**：IAR 衡量的是審計層是否接受無效證據，不代表模型內容正確，也不代表硬體安全；TEE 是模擬報告。
- **密碼學限制**：`zk_linear` 只證一條線性關係，群是教學用 safe prime；不是 zkLLM，未覆蓋 Transformer、Softmax、量化與完整生成。
- **未覆蓋**：驗證者合謀、資料可用性攻擊、側信道、完整爭議仲裁、隨機性操縱、真實 LLM 語義質量、跨組織治理投票。
- **重現性**：攻擊與正常請求使用固定模型與測試輸入；簽章與 Schnorr 隨機性使用系統亂數，因此每次 hash 與精確延遲會略有不同；所有結果可用同一腳本重跑。

### 7.4 未來工作

1. 將模擬器遷移到 Hyperledger Fabric，使用真實鏈碼、MSP、共識與 Caliper 壓測。
2. 以 EZKL、circom 或小型 zkML 工具對小型神經網路生成真實證明，替換 `zk_linear` 的教學證明。
3. 接入真實 TEE 遠端證明，或至少以硬體模擬器產生可驗證的 attestation。
4. 加入驗證者激勵、質押、挑戰期與爭議仲裁，研究「驗證者困境」。
5. 探討資料可用性、隱私與側信道，以及更長上下文、採樣與工具調用的證據邊界。
6. 與真正的 LLM 推理服務整合，評估審計層對延遲、吞吐與使用者體驗的影響。

## 8 結論

本專題設計並實作了一個許可鏈上的可驗證 AI 推理審計原型。它把模型版本、請求、證據範圍、數值語義、環境、驗證者角色與生命週期綁定到同一套可執行狀態機，並以三組織許可鏈模擬器、真實 Ed25519 簽章、區塊雜湊鏈與三份副本承載共享審計狀態。11 個攻擊情境的結果顯示：僅存 hash 的 IAR 為 100%，中心化政策為 18.2%，完整方案為 0%；7 項消融全部證明單一檢查的必要性；30 個正常請求全部通過，200 次審計平均延遲 56.4 ms。這些結果支持一個核心結論：**鏈上記錄一致不等於離線計算正確；許可鏈審計的價值在於把證據、角色與生命週期變成可執行、可驗證的規則，而不是把 hash 放上鏈。** 本原型仍是教學用模擬器，未來需在 Fabric、真實 zkML、TEE 與生產規模上進一步驗證。

## 參考文獻

[1] GOLDWASSER S, MICALI S, RACKOFF C. The Knowledge Complexity of Interactive Proof Systems[J]. SIAM Journal on Computing, 1989, 18(1): 186-208.

[2] GHODSI Z, GU T, GARG S. SafetyNets: Verifiable Execution of Deep Neural Networks on an Untrusted Cloud[C]//Advances in Neural Information Processing Systems 30. 2017.

[3] TRAMÈR F, BONEH D. Slalom: Fast, Verifiable and Private Execution of Neural Networks in Trusted Hardware[C]//ICLR. 2019.

[4] WENG C, YANG K, XIE X, et al. Mystique: Efficient Conversions for Zero-Knowledge Proofs with Applications to Machine Learning[C]//USENIX Security. 2021: 501-518.

[5] LIU T, XIE X, ZHANG Y. zkCNN: Zero Knowledge Proofs for Convolutional Neural Network Predictions and Accuracy[C]//ACM CCS. 2021: 2968-2985.

[6] WANG H, HOANG T. ezDPS: An Efficient and Zero-Knowledge Machine Learning Inference Pipeline[J]. Proceedings on Privacy Enhancing Technologies, 2023, 2023(2): 430-448.

[7] SUN H, LI J, ZHANG H. zkLLM: Zero Knowledge Proofs for Large Language Models[C]//ACM CCS. 2024: 4405-4419.

[8] KOSBA A, MILLER A, SHI E, et al. Hawk: The Blockchain Model of Cryptography and Privacy-Preserving Smart Contracts[C]//IEEE S&P. 2016: 839-858.

[9] CHENG R, ZHANG F, KOS J, et al. Ekiden: A Platform for Confidentiality-Preserving, Trustworthy, and Performant Smart Contracts[C]//IEEE EuroS&P. 2019: 185-200.

[10] LUU L, TEUTSCH J, KULKARNI R, et al. Demystifying Incentives in the Consensus Computer[C]//ACM CCS. 2015: 706-719.

[11] JIA H, YAGHINI M, CHOQUETTE-CHOO C A, et al. Proof-of-Learning: Definitions and Practice[C]//IEEE S&P. 2021: 1039-1056.

[12] GAO I, LIANG P, GUESTRIN C. Model Equality Testing: Which Model Is This API Serving?[C]//ICLR. 2025.

[13] VAN BULCK J, MINKIN M, WEISSE O, et al. Foreshadow: Extracting the Keys to the Intel SGX Kingdom with Transient Out-of-Order Execution[C]//USENIX Security. 2018.

[14] KOCHER P, HORN J, FOGH A, et al. Spectre Attacks: Exploiting Speculative Execution[C]//IEEE S&P. 2019: 1-19.

## 附錄 A　重現方式

```powershell
cd E:\Blockchain
python -m pip install -r audit_project\requirements.txt
$env:PYTHONPATH = "E:\Blockchain\audit_project\src"
python -m unittest discover -s audit_project\tests -v
python audit_project\scripts\run_experiments.py --repeats 20
$env:MPLCONFIGDIR = "audit_project\results\.mplconfig"
python audit_project\scripts\make_figures.py
python audit_project\scripts\summarize_results.py
```

主要輸出：`audit_project/results/attack_matrix.json`、`attack_matrix.csv`、`benign_results.json`、`ablation_results.json`、`performance_results.json`、`test_output.txt` 與 `figures/` 下的六張圖。若只需快速檢查，可執行 `run_experiments.py --quick`。

## 附錄 B　對應課程評分

| 評分項 | 本專題的證據 |
|---|---|
| 選題的意義與價值 | 模型替換、量化差異、服務商問責與跨組織審計需求；前期綜述已建立問題動機 |
| 研究方法的科學性 | RQ1–RQ3、威脅模型、baseline、11 個攻擊情境、20 次重複、消融與限制 |
| 實驗設計或原型系統設計、實施與結果分析 | 可運行原型、14 個測試、660 筆攻擊測試、200 次效能、6 張圖 |
| 成果的先進性 | 證據聲明範圍綁定 + 異質證據狀態機 + 可重複攻擊基準；相對「只存 hash」與中心化日誌 |
| 成果的應用價值 | 小型聯盟鏈審計流程、三方角色治理、可部署性與成本取捨 |

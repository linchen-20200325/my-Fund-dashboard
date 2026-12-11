# 67｜AI 行動語意 SSOT 與 One AI Brain（2026-10-27）

> ⛔ **狀態：語意邊界 SSOT（客戶 2026-10-27 裁示）／不構成任何實作授權。**
> 本檔只定六個行動詞的**語意邊界**與 One AI Brain 的**結構**；客戶原話：「本輪先定義「語意邊界」。」「不要自行發明數值 threshold。」本檔**不含任何數值門檻、切點、權重或分數**。
> 客戶原話：「不要在正式公式／Risk Cap／trigger 尚未完成前做假的 AI 投資建議。」

- **建立日**：2026-10-27。**量測基準**：第 1 節與第 5.3 節的 repo 現況為撰寫時量測（main `c1d4ecab`、`02615e41`），其中第 5.3 節 `rule_version`、第 5.7 節 `build_ai_summary` 兩項已於 2026-12-08 以 main `912db1df` 重查（見各節）。程式位置寫「檔案::符號」，不寫行號；會漂移，引用前請現場重查。
- **決策出處**：`docs/DECISIONS.md` `DEC-2026-10-27-22`（六個行動語意）、`DEC-2026-10-27-18`（One AI Brain）、`DEC-2026-10-27-14`（Gate 7A：有限 supersede 與固定鏈）。逐字存檔 `docs/evidence/decisions/2026-10-27_vnext_gate_rulings.md` 第四、七、八節。
- **位階**：受 `CLAUDE.md` §-2 ＋ §-1.5 ＋ §-1 與 `PROJECT_RULES.md` 管轄；**不凌駕** `docs/v2/44_fund_ui_ssot.md`（凍結 SSOT）與子法 1（併讀 `docs/v2/57` 正式修正案 #8）。方向性輸出的准入仍依 44 第七節第三小節之四其二的三條件（正式規格經客戶核准、證據足夠、新鮮度與出處合格）與 `DEC-2026-10-16-08`；本檔是那個「正式規格」中**語意**的部分，不是它的全部。
- **待辦登記**：`docs/BACKLOG.md` BL-0495（Risk Cap 正式定義）、BL-0496（減碼 deterministic trigger 定義）、BL-0490（批次 7 One AI Brain integration）。登記不構成動工授權。
- **章節地圖**：第 1～4 節＝固定鏈、六個行動詞、One AI Brain 結構與未查證揭露；第 5 節＝Decision Digest Contract（最小契約，`DEC-2026-10-29-06`）；第 6 節＝One AI Brain contract（6.1 OneBrain 輸出的頁面承接，依 r06 §2、§6；6.2 六詞與 r06 §7 動作清單對映）；第 7 節＝第 5、6 節未查證揭露；第 8 節＝Final UI／Decision System Contract（五條鐵則、System Action State、Constraint Precedence、Risk Cap 禁止事項、Field-Level Provenance／Freshness Policy schema、Digest Full Context 與 OneBrain context 三分、Traceability、qualitative outlook、OneBrain 輸出四區方向、UI-15 邊界；`DEC-2026-11-02-07`、`DEC-2026-11-03-02`，自 `docs/v2/79` 回寫；第 8.12 節＝OneBrain 證據母集／狀態碼／版本／有效期限／失效條件／窗內反證，2026-12-10 整併）。待辦見 BL-0527（Digest 缺口與守衛）。

---

## 1. 固定鏈與現行可用性

**新允許的輸出一律必須來自（客戶逐字）**：

```text
Raw Data → Validate → Normalize → Domain / Formula → Deterministic Rules → Risk Cap → AI Explanation
```

| 環節 | repo 現況（量測 `c1d4ecab`；文件組單組讀檔，不宣稱窮舉） |
|---|---|
| Raw Data → Validate → Normalize | B 線各頁已有部分（例：`services/v2_tables/market_indicator.py::INDICATOR_SPECS`）；各頁資料缺口見 `docs/design/vnext_visual_blueprint.md` 第 8.11 節 |
| Domain / Formula | 部分已定（例：台股 EPS × PE，`docs/v2/66` 第 4 節）；多項未定（規格第 8 節 `G-FORM` 列） |
| Deterministic Rules | 六個行動詞的觸發規則**未定義**（含減碼 trigger，BL-0496；「正式降低部位條件」同樣未定義） |
| Risk Cap | **未定義**：repo 內只以名稱出現，沒有定義、公式、門檻或資料欄位（規格 `AI-5`；BL-0495） |
| AI Explanation | B 線現無 AI（44 第七節第三小節之四其六）；結構見第 3 節 |

**⇒ 現行可用性（文件組讀法，可被客戶推翻）**：在 Deterministic Rules 與 Risk Cap 正式定義並經客戶裁示之前，系統可以產生的行動詞**只有「無法判定」**；其餘五詞的定義本身就引用了尚未存在的正式規則或 Risk Cap，不得由 AI 或 UI 自行填補。現有守衛（例：`ui_v2/**/logic.py::FORBIDDEN_DIRECTION_WORDS`、`tests/test_no_direct_trade_advice_20260914.py`）本檔不改；何時、如何調整，隨正式規則的實作批一起處理。

---

## 2. 六個行動詞（語意邊界 SSOT）

> 「代表」「不代表」「必須顯示」「前提」「至少比較」各欄以客戶原話為準（逐字存檔第七節）；「層級」與「本檔補充」為文件組整理，可被客戶推翻。

### 2.1 續抱

| 欄 | 內容 |
|---|---|
| 代表（客戶原話） | 目前正式規則與 Risk Cap 沒有要求降低部位，且資料完整度足以判定。 |
| 不代表（客戶原話） | 加碼；強烈看多；保證上漲。 |
| 層級 | 單一基金／單一部位 |
| 前提（本檔補充） | 正式規則存在且已評估；Risk Cap 存在且已評估；資料完整度足以判定。三者任一不成立 → 「無法判定」，**不是**續抱（見 2.6）。 |

### 2.2 觀察

| 欄 | 內容 |
|---|---|
| 代表（客戶原話） | 出現值得追蹤的惡化／不確定因素，但尚未達正式降低部位條件。 |
| 必須顯示（客戶原話） | 觀察原因；相關指標；下一個需要確認的條件。 |
| 層級 | 單一基金或組合（文件組讀法） |
| 本檔補充 | 「正式降低部位條件」未定義前，觀察與降低曝險／減碼的分界不存在，故不得產生（第 1 節）。觀察不是行動指令。 |

### 2.3 降低曝險

| 欄 | 內容 |
|---|---|
| 層級（客戶原話） | 屬 portfolio／asset-class／region／style 層級。 |
| 代表（客戶原話） | 某類型曝險過高或風險環境改變，建議降低該 exposure。 |
| 不代表（客戶原話） | 不等同指定單一基金一定要賣。 |
| 本檔補充 | 依賴類型／區域／風格的可靠 mapping（規格 `AL-5`～`AL-7`、`HL-6`，多為 `G-DATA`）與曝險判定規則；mapping 不可靠時該類型「無法判定」，不得以基金名稱猜屬性（`DEC-2026-10-23-10` (5)）。不得變成 AI 自行決定的資產水位或持股比例（`DEC-2026-10-27-14` 仍然禁止項）。 |

### 2.4 減碼

| 欄 | 內容 |
|---|---|
| 層級（客戶原話） | 屬單一基金／單一部位的具體方向性動作。 |
| 正式使用前必須有（客戶原話） | deterministic trigger；足夠資料；Risk Cap；可追溯依據。 |
| 限制（客戶原話） | trigger 尚未正式定義前，AI 不得自行決定減碼。 |
| 本檔補充 | 四項前提缺一 → 不得輸出減碼；改顯示「無法判定」（「觀察」須另有其正式條件）。trigger 的定義屬 BL-0496，需客戶裁示；本檔不定任何數值。Missing／Unknown 不得經單軸訊號重新產生減碼（`DEC-2026-10-24-10`、`-12`）。 |

### 2.5 替代比較

| 欄 | 內容 |
|---|---|
| 代表（客戶原話） | 現有基金出現弱化／不適配，且候選池存在可比較標的，進入 replacement comparison。 |
| 不代表（客戶原話） | 不代表 AI 自動換基金。 |
| 至少比較（客戶原話） | 原基金；候選基金；類型；風險；績效／回撤；配置影響；資料完整度。 |
| 本檔補充 | 「弱化／不適配」的判定規則未定義；候選池定義待 `docs/v2/62` CAP-GATE-05（候選池／觀察清單是否同一份）。比較表中任一欄缺值顯示 Missing，不補值。比較的呈現不得冠「精選」「推薦」「最佳」（44 現行 🔍 規則；是否調整屬 `DEC-2026-10-27-13` 的 44 逐項解凍）。 |

### 2.6 無法判定

| 欄 | 內容 |
|---|---|
| 使用時機（客戶原話） | 當關鍵資料 Missing、stale、error，或規則所需證據不足。 |
| 正式規定（客戶原話） | 無法判定 ≠ 續抱；無法判定 ≠ 安全；無法判定 ≠ 中性。 |
| 本檔補充 | 也包括：正式規則或 Risk Cap 尚未定義（第 1 節）。畫面須說明缺的是什麼（資料未備／證據不足），沿用 44 既有字型「⬜ 無法判定（資料未備／證據不足）」（44 第七節第三小節之四其三）；不得以「正常」「中性」語氣或非灰色狀態色呈現，顏色不得是唯一語意載體（`PROJECT_RULES.md` 13.2 第 3 條）。 |

### 2.7 共通禁止（取自 `DEC-2026-10-27-14` 仍然禁止七項）

黑盒單一總分；用單一 0～100 分數決定市場好壞；AI 自己決定資產水位；AI 自己發明持股比例；AI 自己發明 threshold；關鍵資料不足仍硬給方向；AI 覆寫 deterministic rule。

---

## 3. One AI Brain, Many Data Views（`DEC-2026-10-27-18`）

### 3.1 結構

- **全站唯一 AI Brain**；不是每頁各有一個獨立 AI Brain（客戶原話）。
- **各頁只提供四種輸入**（客戶原話）：Data View、Domain Result、Rule Result、Local Explanation。
- **整合順序（客戶原話）**：市場 → 資產配置 → 持股 → 候選基金 → Missing／freshness → Risk Cap → 最終行動摘要。

### 3.2 固定六項輸出（客戶原話）

1. 市場
2. 配置
3. 持股
4. 候選基金
5. 主要風險
6. 本期最多 3 項行動

- 每一項未來須能展開「查看依據」（客戶原話：「每一項未來都必須能展開："查看依據"」）。句子 → evidence／rule 的對映格式未定義（規格 `AI-3`，`G-FORM`）。
- 第 6 項的行動詞只能取自第 2 節六詞，且受第 1 節現行可用性約束；Risk Cap 未定義前，第 6 項只能是「無法判定」並說明缺的是什麼（文件組讀法，可被客戶推翻）。
- 「一句話市場結論」不是單一總分，只是多個已計算結果的自然語言摘要（`DEC-2026-10-27-14` 客戶原話）。

### 3.3 AI 禁止事項（客戶原話）

AI 不得：自己生成市場數字；自己補 Missing；自己改 threshold；自己新增資料來源；自己改 Risk Cap；自己推翻 deterministic rule。

### 3.4 尚未定義（登記，不裁決）

| 項目 | 狀態 | 登記 |
|---|---|---|
| 四種輸入的 schema（輸入輸出 contract） | 未定義 | 規格 `AI-1`；BL-0490 |
| 模型與 provider 選擇、評估方式 | 未定義 | 規格 `AI-1`；BL-0490 |
| Risk Cap | **未定義**（repo 內無定義、公式、門檻或欄位） | 規格 `AI-5`；BL-0495 |
| 減碼 deterministic trigger；「正式降低部位條件」 | 未定義 | BL-0496 |
| 細部線框、啟用／降級、權利、caller | 未定義；位置已由 r06 §2 定為四投資頁頁底全寬單一槽（原「右側 AI 區」入口形式退出現行目標），不在此重定 | `DEC-2026-10-27-13`；BL-0494；r06 §2 |

---

## 4. 本檔沒有查證的部分（誠實揭露）

1. 本檔撰寫當時為文件組單組寫成（歷史量測，`CLAUDE.md` §-2 規則 6）；屬 investment meaning 等級，依 `PROJECT_RULES.md` 第 8 節須至少 1 組真正獨立稽核。現行 PR 簽核以 #1451 PR comment 為準。
2. 「Risk Cap 在 repo 內未定義」沿用規格 `AI-5` 的查找（文件組單組，取決於有沒有漏看，不宣稱窮舉）。
3. 第 1 節「現行可用性」、各詞「本檔補充」與第 3.2 節第 6 項的限制為文件組讀法，可被客戶推翻。
4. 客戶裁示經總管派工單轉達並逐字存檔，文件組未見客戶對話本身。

---

## 5. Decision Digest Contract（最小契約；客戶 2026-10-29，`DEC-2026-10-29-06`）

> **出處**：客戶 2026-10-29 第三則訊息第四～六、十、十五～十七節，逐字存檔 `docs/evidence/decisions/2026-10-29_presentation_contract_migration.md` 第三段圍欄。**本節是最小契約，不是 schema**：客戶原話「不要現在武斷建立全新巨大 schema。先盤點 repo 既有資料結構並設計最小契約。」既有結構的盤點（調查組 3，單組）摘要在 `docs/v2/71_presentation_contract_migration.md` 第八節。
> **為什麼落在本檔**：本檔是 One AI Brain 的現行正式規格（`DEC-2026-10-27-18` 的落點），Decision Digest 是 Brain 的輸入層，兩者放同一份才不會出現兩套 AI 規格；`docs/v2/54` 自述 Non-production，不適合當正式落點；`docs/v2/71` 是遷移盤點，不放規格（執行組判斷，可推翻）。

### 5.1 架構鏈與硬規則（客戶原話）

```text
Raw Sources → Canonical Data → Rules / Indicators / Risk Cap → Decision Digest → One AI Brain → 各頁 OneBrain 輸出
```

- 與第 1 節固定鏈的關係（執行組讀法，可推翻）：兩條鏈同向。第 1 節的 `Raw Data → Validate → Normalize` 對應這裡的 Raw Sources → Canonical Data；`Domain / Formula → Deterministic Rules → Risk Cap` 對應 Rules／Indicators／Risk Cap；Decision Digest 是新插進 Risk Cap 與 AI 之間的一層，把前段結果整理成 AI 讀得到的結構化輸入。第 1 節的現行可用性（Rules 與 Risk Cap 未定義前只能「無法判定」）照舊。
- **Presentation Simplification must never reduce AI Decision Context.**（客戶原話）UI 可以壓縮、聚合、收合、少顯示欄位、少顯示圖表；但不得因此刪除或降低：canonical data、rule results、indicator results、Risk Cap inputs／outputs、provenance、source、as_of、stale、missing、confidence／quality state（若既有 contract 有）、identity、relevant history、AI Decision Context。
- **Data View ≠ Decision Context ≠ AI Output**（客戶原話）。UI 主畫面可以只顯示 5 個數字，Decision Digest 可以保留 30 項以上的有效資訊，One AI Brain 讀完整的 Decision Digest。不得因為「使用者看不到」就把資料從 AI context 移除；也不得因為「AI 需要」就把資料全部塞進 UI。

### 5.2 Decision Digest 的責任

1. 它是 AI 的完整、結構化決策輸入層，**不是 UI scrape**；由 canonical data＋正式規則結果直接建立（客戶原話）。
2. AI 不得：從 Streamlit widget 文字反推 canonical data；從顏色猜狀態；依 UI 隱藏或展開狀態決定讀不讀資料；因為 UI 沒顯示某指標就認定該資料不存在（客戶原話）。
3. 由盤點得出、本契約明寫的界線（執行組讀法，可推翻）：
   - B 線各頁的 page model（`ui_v2/*/logic.py` 產出的 block）屬呈現層；其中 `value_text` 是已格式化的字串，**不得當 Digest 的值來源**（值要回 canonical 表取）。
   - `◇`、`◆`、`⬜` 等符號是渲染結果（`ui_v2/symbols.py` 在渲染時才把狀態換成符號），**不是資料語意**；Digest 記的是狀態本身，不是符號。
   - 目前「規則結果」只有使用者門檻驅動的比較（`HLD-0` 偏離筆數、`ALO-0` 帶內帶外、`EXP` 篩選候選集），而且住在 L3 的 `ui_v2/*/logic.py`。它們是純函式、不是 widget，但屬呈現層；要不要先下沉到 domain／service 層再給 Digest 讀，是 Phase 7 前置的缺口（第 5.6 節），本契約不定。

### 5.3 每個可判斷項的最低概念欄位（客戶第六節）與 repo 既有承載

> 「既有承載」欄只說 repo 現在有什麼可以對上，不是指定欄名；量測 main `02615e41`，調查組 3 讀碼結果；執行組抽查四件：`value_text`（page model 只留格式化字串）、`rule_version`（零命中）、`build_ai_summary`（零命中，第 5.7 節）、B 線沒有 AI 呼叫（第 5.7 節）；**表內其餘欄位是撰寫時的量測，未重驗**。

| 概念（客戶原文） | repo 既有承載 | 缺口 |
|---|---|---|
| identifier | `indicator_key`（`market_indicator`）、`domain`（`market_view`）、`fund_code`、`holding_id`、`policy_id`；DG-2 Shadow 的 `base_fund_code`（flag 預設關） | 沒有跨類別統一的 identifier；`domain` 與 `indicator_key` 是兩套鍵；基金三層身份（`DEC-2026-10-29-03`）尚未 canonical 化 |
| value／result | `value_num`、`points[].value_num`、`nav_orig_ccy`、`exp_profile` Cell 的 `value` | page model 只留 `value_text` 字串（不得當來源，第 5.2 節） |
| unit（如適用） | `value_unit`、`ccy` | 同一族兩種單位（殖利率 `%`、利差 `pp`），Digest 照記、不換算 |
| source | `market_view` 的 `source`（provider 標籤）、nav 的 `provenance.source`、Cell 的 `sources`／`failed_sources` | `market_indicator` 列沒有 provider，只有 `source_tier`；provider 要從 `INDICATOR_SPECS` 反查 |
| as_of | `obs_date`、`release_date`、`nav_date`、`ex_date`、Cell 的 `observed_at` | 欄名不統一；PIT 該取哪一欄未定 |
| retrieved_at（如既有） | 各表的 `fetched_at`；Cell 的 `fetched_at` 是「來源 → 時間」對照 | 形狀不一 |
| stale／freshness state | nav 的 `provenance.stale`、`cache_fallback`；設定頁總表的「不是最新」；市場指標的延遲天數 | 淨值過期直接併進「資料未備」，沒有獨立 stale；市場指標 stale 門檻未定；三套說法 |
| missing／unavailable state | 44 第五節第一小節四狀態；Cell 的 `not_ready`／`fetch_failed`／`inconsistent`；設定頁總表四類；`market_view` 的 `reason_code` | **狀態字彙至少三套，沒有對照表** |
| provenance | nav 的 `provenance`；`market_view` 整份 view 的 provenance；Cell 的 `raw`、`source_status`；`is_revised`、`is_estimated` | 逐項 provenance 只有 nav 與 Cell 有 |
| rule result | 第 5.2 節第 3 點所列的使用者門檻比較 | 正式 deterministic investment rules 尚不存在（第 1 節）；現有比較住在呈現層 |
| relevant threshold／policy reference | `user_setting` 的 `setting_key`（例 `alo_tolerance_pp`）；淨值不可用天數常數 | **正式投資規則沒有 rule_version**（2026-10-29 於 `02615e41` 實跑 `git grep` 無輸出；2026-12-08 於 main `912db1df` 重查：非測試程式只有 `ui_v3/viewmodels/reminder_events.py` 的提醒事件身份使用 `rule_version`，那是呼叫端提供的提醒規則版號，不是正式 deterministic investment rule 的版本契約；此為讀碼判讀，可推翻）；門檻引用沒有統一格式 |
| confidence／evidence state（僅若既有系統已有正式語意） | 沒有正式語意（`docs/v2/54` 第 2、15 節自述 Non-production；44 `SET-0` 的「可信度」是資料可信度燈，不是投資信心） | **不納入**（客戶第六節的條件不成立） |

→ 決策欄位 schema 與 Freshness Policy schema 見第 8.5 節（`DEC-2026-11-02-07` UI-8 A）；讀本節須併讀 8.5。

### 5.4 Missing 保持 Missing

1. 不得 Missing → 0；Missing → neutral；not evaluated → safe；unavailable → HOLD（客戶原話）。
2. 下列項目現在**未定義**，Digest 裡只能以 Missing／未定義表示，不得由 AI 或任何一層補值：Risk Cap 的輸入、輸出、作用層級與 Missing 行為（BL-0495）；減碼 trigger 與正式降低部位條件（BL-0496）；觀察與降低曝險的分界；🌍 綜合狀態判定規則；`MK-2` 風險分級；`AL-3` 配置風險位階；第 2.5 節「弱化／不適配」判定；候選池定義（`docs/v2/62` CAP-GATE-05）。
3. 固定輸出的「本期行動」在 Risk Cap 正式定義前只能輸出「無法判定」並寫出缺什麼（第 1 節現行可用性、第 3.2 節第 6 項）。

### 5.5 與 `docs/v2/54` 第 15 節 Decision Snapshot 的關係

- Decision Digest＝**現在**給 One AI Brain 讀的結構化輸入層（本契約）。
- 54 第 15 節 Decision Snapshot＝Phase 7 研究項，自述 Non-production、「schema 格式 Phase 7 再定」。兩者概念重疊（rule version、evidence references 等），但**本契約不固定 54 第 15 節的 schema**，也不把 Digest 當成要保存的 snapshot；兩者怎麼銜接留到 Phase 7（執行組讀法，可推翻）。

### 5.6 缺口（Phase 7 前置；登記 `docs/BACKLOG.md` BL-0527，不構成動工授權）

1. 狀態字彙對照表（44 四狀態 ↔ Cell status ↔ 設定頁總表四類 ↔ `reason_code`），含「⬜ 無法判定」與「未定義」。
2. 市場指標逐項 provider。
3. as_of 與 stale 的統一定義（哪一欄、PIT 用不用 `release_date`、市場指標 stale 門檻）——涉及正式 threshold 時走 Decision Gate（`PROJECT_RULES.md` 第 4 節）。
4. 規則結果的正式來源層與 threshold／rule 的引用格式（含 rule_version）。
5. 跨類別 identifier（隨 DG-2 三層身份）。
6. 「查看依據」：句子 → Digest 項目的對映格式（規格 `AI-3`）。
7. Risk Cap 欄位：只能是未定義（第 5.4 節）。

**七項的適用語意（唯讀候選，來源 P1 [`7579278057`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1435#issuecomment-7579278057)；單人結果、未經第二組驗證；不是契約、不新增欄名／schema、不選方案；標〔已決＋出處〕者有核准出處，標〔NV＋誰裁〕者仍待裁）**：

| 項 | 適用語意 | 已決（出處） | 仍 NV（誰裁） |
|---|---|---|---|
| 1 狀態字彙對照 | 唯讀對照、不是 Digest 狀態集；Missing／Unavailable／Not evaluated／Stale／Conflict 不得壓成同一種「缺」；「未定義」≠「無法判定」；不得 Missing → 0；Missing → neutral；not evaluated → safe；unavailable → HOLD（客戶原話，第 5.4 節第 1 點） | 〔已決〕本檔第 5.4 節、第 6 節第 5 點；`DEC-2026-11-02-01` | 〔NV＋N1〕Digest 內部是否分五態；`not_evaluated`／`conflict` 無核准字樣（GPT／客戶） |
| 2 逐項 provider | 每個市場指標回溯到唯一具體來源名（`INDICATOR_SPECS` 的 `source`）；缺＝如實標「來源未提供」 | 〔已決〕第 8.5 節「來源未提供不虛構」 | 〔NV＋G1／B1〕Provider 是否升格為契約欄；逐項清單 |
| 3 as_of／stale | `as_of`＝觀測日；`release_date`＝公布日（來源不提供則「來源未提供」）；`retrieved_at`＝取得時間；延遲＝取得日−資料日（不是距今、不是新舊判定）；`stale` 只在有已核門檻時才判，無門檻＝「⬜ 門檻待裁示」，不稱新鮮亦不稱過期 | 〔已決〕第 8.5 節；F5 ③；`DEC-2026-11-02-07` UI-8 A | 〔NV＋Threshold Gate〕`stale_after` 值；PIT 取 `release_date` 或 `obs_date`；`[STALE: XXd]` 是否沿用 |
| 4 規則結果來源層 | 只能引用已核正式規則；現行僅有使用者門檻驅動比較（HLD-0／ALO-0／EXP，在 L3），不得當正式 deterministic rule；`rule_ref` 在正式規則存在前只能「未定義」，不得自造 Rule ID／rule_version | 〔已決〕第 5.2 節第 3 點、第 8.7 節 | 〔NV＋UI-10 格式 Gate〕Rule ID／rule_version／threshold 引用格式；規則是否下沉 domain／service 層 |
| 5 跨類別 identifier | 同一標的跨表／頁指向同一 canonical identifier；resolved／unresolved 兩態，unresolved 不與任何 resolved 合併（不猜、不模糊匹配）；三層身份 canonical 化前 `domain`／`indicator_key`／`fund_code`／`holding_id` 並存、不宣稱已統一 | 〔已決〕第 8.6 節 Identity 群；DG-2 方向 | 〔NV＋B1／C1／本人〕統一格式與 DG-2 實作 |
| 6 「查看依據」 | 每句至少對應一個可回溯項（Digest 欄位→Rule Result→Rule ID→Canonical Data→source／as_of，第 8.7 節五段鏈）；對不到依據的句子不得輸出（輸出「無法判定」並列缺什麼） | 〔已決〕第 8.7 節 | 〔NV〕句子→項目對映格式（`AI-3`）；「最大反證」定義（見 `docs/v2/75` 兩義分名） |
| 7 Risk Cap | 只能「未定義」，任何層不得補值、不得推論門檻；「本期行動」在正式定義前只能輸出「⬜ 無法判定」＋缺什麼；不得出現「可維持」類結論蓋過上層 | 〔已決〕第 5.4 節第 2／3 點、第 8.3／8.4 節 | 〔NV＋客戶／GPT〕BL-0495／0496 輸入／輸出／觸發 |
| 兩守衛 | AI 不讀畫面（不從 widget 文字／顏色／展開狀態反推事實）；AI 輸出不回寫 canonical 表 | 〔已決〕第 6 節第 5／6 點 | 現況：`test_onebrain_offline_guard` 的 AST import 白名單結構性間接覆蓋，無專門守衛；Phase 7 實作批前補 |

### 5.7 實作前的 Stop Gate（客戶第十五、十六節）

1. Decision Digest 契約定義前，不寫 prompt 或 LLM glue。
2. repo 內沒有 `build_ai_summary`：`git grep -n "build_ai_summary"` 於 `02615e41`（執行組 2026-10-29）與 main `912db1df`（2026-12-08 重查）皆無輸出。現有 AI 呼叫只在舊線（A compatibility line），每一處都是「該頁自己組文字快照 → 自己呼叫 LLM」，沒有一處吃結構化 canonical data＋rule result，也沒有一處帶 Risk Cap；B 線沒有任何 AI 呼叫（盤點見 `docs/v2/71` 第八節）。⇒ 沒有現成函式可以宣稱為 One AI Brain；可重用的只有傳輸層（多 provider、多金鑰輪替），其餘屬 replace（調查組讀法，可推翻）。任何既有函式要被重用，先盤點 input、scope、provenance、missing、freshness、Risk Cap 整合、跨頁一致性。

---

## 6. One AI Brain contract（2026-10-29 整合；`DEC-2026-10-27-18`、`-25`、`-26`、44 第七節第三小節之十八其一與其二、藍圖 `SH-4`、客戶第三則第七～十節）

1. **一個 Brain、一份 Digest**：全站唯一 AI Brain（第 3.1 節）。各頁只提供 Data View、Domain Result、Rule Result、Local Explanation（`-18` 四項）；客戶本輪另列「Local AI Summary（若需要）」——它必須來自同一個 Brain、同一份 Decision Digest 的對應 slice，不得 🌍、💼、🔍 各自生成一套 AI 而彼此結論不一致（客戶第七節）。
2. **整合順序**：市場 → 資產配置／持有 → 持股 → 候選基金 → Missing／freshness → Risk Cap → 最終行動摘要。讀法（執行組依總管指定，可推翻）：客戶本輪第八節列的順序沒有「Missing／freshness」那一段，但同一節寫「全站 AI 最終整合順序維持正式方向」，而正式方向就是 `-18`（正式裁示，有這一段）；拿掉就是悄悄少一環，故保留。
3. **綜合決策輸出的候選格式（客戶第八節；承接頁見第 6.1 節）**：市場一句；持有一句；持股一句；候選基金一句；主要風險 1～3 點；本期行動至多 3 項。每一句都要能「查看依據」，回鏈到 Decision Digest、canonical evidence 或 rule result（對映格式未定，`AI-3`）。第 2 項 `-18` 原稱「配置」，現行頁名為「持有」，範圍＝持有頁整體、含資產配置區段（執行組讀法，可推翻）。第 6 項受第 5.4 節第 3 點限制。
4. **OneBrain 輸出的禁止事項（客戶第九節）**：它不是另一個大型資料頁；不複製原始圖表、不重列市場資料、不另做持股表、不重複其他頁的內容、不產生大量 AI 長文。它只做：現在怎麼看 → 為什麼 → 風險在哪 → 是否要行動；證據按需要展開。第 3.3 節 AI 六項禁止照舊。
5. **AI 只讀**：資料層 ≠ AI 推理層；canonical data 只由正式 data pipeline 建立；AI 不回寫 canonical data；missing ≠ 0、unavailable ≠ neutral、not evaluated ≠ safe；provenance 保留；顏色不是唯一資訊載體（客戶第十七節；`PROJECT_RULES.md` 第 13 節第 1 條、13.1）。
6. **AI 不讀畫面**：第 5.2 節第 2 點。repo 內原本沒有這條規則，也沒有對應守衛（調查組 3 盤點；「沒找到」只代表那幾條字串查不到）；守衛登記 BL-0527，Phase 7 實作批之前補上。
7. **入口位置（現行目標＝r06 §2、§6）**：頁集合為市場／標的／持有／我的／資料與設定五頁（`docs/design/new_ui2_current_target_r06_2026_12_07.md` §2；S0 導覽見 `docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md`）；**不設獨立頂層 AI 頁**。有投資內容的四頁（市場、標的、持有、我的；依 r06 §2，「我的」含候選池、綜合決策、提醒，為四投資頁之一；細部線框、權利、caller 仍依原 Gate）頁底各一個唯一 OneBrain 槽（有主圖／側重點的頁，位於 8:4 兩欄之後的全寬單一槽）；「我的」承接跨頁綜合決策；資料與設定無投資 AI。現行頁集合及頁底位置依r06 §2/6；舊獨立AI頁G1入口已退出現行目標，現行runtime及逐頁呈現只讀HANDOFF/LIVE，不以舊G1當現況。靜態槽不等於OneBrain接線；Phase7及D2/Digest/Provider/Runtime/權利/私人資料Gate維持。凍結原件（44／79／80）與 Phase 7 前置 Gate 另列、不被本檔改動；`DEC-2026-10-29-07` 方案 C 的入口形式（獨立頂層 🤖 頁）由客戶核准的 r06 取代，DEC 本文不改；`DEC-2026-10-27-25`／`-26` 與藍圖 `SH-4` 中與上述衝突的入口形式同樣由 r06 取代，「各頁不得各自呼叫獨立 AI」「桌機第一屏至多 1 個 AI 摘要入口」等不衝突部分照舊。
8. **舊方向的 supersede**：`docs/BACKLOG.md` BL-0293 承接的 2026-10-17 Roadmap 標籤「未來 AI page interpretation」，其文件組讀法「未來 AI 可解讀頁面內容」與第 5.2 節（Digest 不是 UI scrape、AI 不讀畫面）方向相反；自 `DEC-2026-10-29-06` 起，該讀法由第 5.2 節取代，標籤讀作「AI 解讀各頁對應的 Digest slice」（執行組讀法，可推翻；BL-0293 列尾有對應記載）。

---

### 6.1 OneBrain 輸出的頁面承接（現行目標 r06 §2、§6；`DEC-2026-10-29-07` 的來源鏈與一致性要求保留）

逐字存檔 `docs/evidence/decisions/2026-10-29_batch_a_rulings.md`。本小節把現行目標落成契約，不是動工授權；不改凍結原件，不宣稱已接線。

0. **與 DEC 的關係**：`DEC-2026-10-29-07` 方案 C 的入口形式（獨立頂層 🤖 頁、各頁 local summary 鏡像入口）由客戶核准的 r06 取代；DEC 本文不改，其「來源鏈只有一條」與「各頁結論一致」的要求保留。
1. **定義**：全站只有一個 OneBrain，來源鏈只有一條：Canonical Data → Rules／Indicators／Risk Cap → Decision Digest（第 5 節）→ One AI Brain → 各頁輸出。不得由 UI 文字拼湊。Brain 的輸入是**分批完整合格證據**（r06 §6：合法證據 ledger → 分域包 → 分批／快取／增量 → 統一跨域核對 → 各頁輸出）。
2. **各頁輸出＝完整合格證據分析的投影**：市場、標的、持有、我的四頁（依 r06 §2，「我的」含候選池、綜合決策、提醒，為四投資頁之一）頁底各一個全寬 OneBrain 槽（r06 §2 的產品目標，非已接線；未啟用／降級／權利／caller／細部線框仍照原 Gate）；各頁輸出是同一份完整合格證據分析結果（同一份 Decision Digest）在該頁的**輸出投影**，不是以 UI 或單頁 slice 限縮核心分析母集；不得自行重新呼叫另一套 prompt、另建 Brain，各頁結論必須跨頁一致且可查看依據。資料與設定頁無投資 AI。
3. **各頁責任**：市場／標的／持有頁頁底用白話回答目前變化、為何、短中長展望、支持與反證、本人影響、替代與風險、下一步與重新評估時點（r06 §6；摘要五項內、每項 1–2 句為候選呈現，非硬限）。「我的」承接跨頁綜合決策（候選池、觀察、提醒、本人風險期限偏好）。第 6 節第 3 點的固定輸出語句（市場、資產、持股、候選基金各一句；主要風險 1～3 點；本期行動至多 3 項）作為綜合決策輸出的候選格式，對映格式仍待定（`AI-3`）。
4. **新查詢標的**：無有效快取時，先呈現確定性數據與圖表，OneBrain 分析由使用者手動點擊才觸發；瀏覽、翻頁、跨頁跳轉、搜尋不自動呼叫（r06 §6）。按需觸發仍須原 caller、權利與額度 Gate，按鈕不是放行。
5. **導覽與實作邊界**：導覽以 r06 §2 與 S0 為準；`ui_v2/app_preview.py::PAGES` 與頁數頁序守衛不因本小節改動；Phase 7 實作 OneBrain 前須另過線框與 Gate。
6a. **離線切片頁集合對照（P1 [`7579278057`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1435#issuecomment-7579278057) D1；只標對照、不改切片、不宣稱現行頁集）**：`services/onebrain/page_slice.PAGES`＝`(market, assets, fund_search)` 三頁，無「我的」，命名亦非現行頁名（`assets`≈持有、`fund_search`≈標的）；現行頁集合以 r06 §2、逐字導覽以 S0 §3 為準；ui_v3 實有槽為 mkt／exp_lookup／assets 三處。「我的」上線序、Auth 與 G1 仍待核（r06 §9）。
6. **本小節沒有查證的部分**：「各頁槽不計各頁塊數」「我的承接綜合決策的細節」「Brain 輸入母集的 Required／Optional／Excluded」為讀法或待核項（r06 §10），可被客戶推翻；四區版面見第 8.9 節。

### 6.2 六個行動詞與 r06 §7 動作清單的對映（只對映，不新增語意）

r06 §7 列出的正式 Action 動詞為：買進／加碼／續抱／減碼／退出／轉換（各具觸發、有效期、失效、風險、證據日、規則版）。r06 §7 的動詞是**產品 Action 目標**；本檔第 2 節的六詞是**既有 AI 輸出語意**——兩者不是同一組機器列舉，下表只做詞面對照。正式 Action／Risk Cap 只來自確定性核准規則（第 8.2 節的 System Action State 是既有 deterministic 值域（現行值僅「無法判定」，規則未定前），OneBrain 只能引用，不得被讀成 AI 產生狀態或正式 Action；現行契約與 r06 未來目標的區別以第 8.2 節為準）；**對不上者不強做一對一映射，不可推導、不可新增 enum、交易或公式，也不改變任一方的語意或 Gate**；「無法判定」是狀態，不是交易動作；不得把 r06 整組動詞說成已經可以產生。

| 本檔六詞 | r06 §7 動作 | 對映狀態 |
|---|---|---|
| 續抱 | 續抱 | 同詞；本檔語意邊界（第 2.1 節）照舊，r06 另要求觸發／有效期／失效／證據日／規則版 |
| 減碼 | 減碼 | 同詞；同上（第 2.4 節） |
| 觀察 | （無） | 研究／提醒語意；r06 §8 的「一般觀察」是提醒類別，不是動作詞，不當作對映 |
| 降低曝險 | （無） | 風險方向，不必然是減碼；r06 §7 的「配置與曝險」是配置面向，不是動作詞 |
| 替代比較 | （無；最近者為「轉換」） | 研究比較，不是轉換指令 |
| 無法判定 | （無） | 未能產生正式動作之狀態，不強做一對一映射；r06 §4 的 L3 降級與「⬜ 無法判定」是狀態與降級，不是動作詞 |
| （本檔無） | 買進、加碼、退出、轉換 | r06 正式產品目標；未核規則與詞彙 Gate 前不進現行 runtime 值域，本檔現有六詞保留至原合法契約 amendment 核定；AI 僅解釋確定性規則，不新增動作、不修改 FORBIDDEN 守衛 |

## 7. 第 5、6 節沒有查證的部分

1. 第 5、6 節由執行組寫成；屬 AI decision semantics 與 data semantics 等級（`PROJECT_RULES.md` 第 8 節）。驗收記錄以 #1451 PR comment 為準；第 5.3 節讀碼量測與產品實機為 NV。
2. 第 5.3 節「既有承載」與第 5.7 節的現有 AI 盤點是調查組 3 單組讀碼結果；執行組抽查四件（與第 5.3 節檔頭同一份清單）：`value_text`、`rule_version`、`build_ai_summary`、B 線沒有 AI 呼叫，其餘照錄，欄位是讀建構函式得出，沒有跑過實際回傳值。
3. 第 5.1 節兩條鏈的對位、第 5.2 節第 3 點、第 5.5 節、第 6 節第 2、3、8 點為讀法，可被客戶推翻。

## 8. Final UI／Decision System Contract（客戶 2026-11-02 裁示，`DEC-2026-11-02-07`）

> 出處：`docs/v2/79_final_ui_contract_freeze.md` 第 13 節 UI-1、UI-6、UI-7、UI-8、UI-9、UI-14，客戶 2026-11-02 依總管推薦 A 採用（`docs/DECISIONS.md` `DEC-2026-11-02-07`；逐字存檔 `docs/evidence/decisions/2026-11-02_new_ui2_ng_and_final_ui_contract_ruling.md`）。UI-1 選項 A 原文「全採，回寫 67 新節＋DEC」、UI-9 選項 A 原文「採用並回寫 67」，本節即該回寫；依 79 檔頭落盤策略，自本日起本節是這些規則的正式住址，79 對應各處只保留 rationale、不再作為條文引用來源。
> 本節只把 79 已核准的 A 內容轉錄成條文，不新增任何行動詞、狀態符號、門檻數值、權重或分數；不構成任何實作授權（`ui_v3` production 另受 Model／Mode／Effort Change Gate 約束，`DEC-2026-11-02-04`）。各小節標「仍待」者照舊另走 Gate。

### 8.1 五條鐵則（UI-1 A；79 第 2 節）

| 鐵則 | 一句話 | 本節正式化的明文（79 第 2 節「本提案新增」欄） |
|---|---|---|
| **C-1 Single Action Authority** | 唯一的動作權威＝Deterministic Rules＋Risk Cap 產出的 System Action State；OneBrain 不另發 action | 「System Action State」這個具名中介物（第 8.2 節）；OneBrain 只能引用、不能產生 action |
| **C-2 No Uncalibrated Probability** | 沒有 calibration contract 前，畫面與 AI 輸出禁止任何 % 機率、信心值；LLM 不得自估機率 | calibration contract 的最低構成：historical labels、prediction target、backtest、calibration、reliability curve 或同等、Brier score 或同等、versioning；七項缺一即不得出現機率；**只適用於機率／信心類輸出**，不適用於 deterministic 公式結果（例：已核准的情境指數） |
| **C-3 Constraint Precedence** | Hard Constraint ＞ interpretation；解讀永遠不能推翻約束 | 優先序的完整排列與「衝突時顯示什麼」（第 8.3 節） |
| **C-4 Field-Level Provenance** | 每個進入決策的欄位各自帶 source／as_of／freshness 等，不靠頁級時間戳 | 欄位 schema 與「global timestamp 只代表 render 時間」（第 8.5 節）；Freshness Policy schema（不填值） |
| **C-5 Auditability** | 任何一句畫面字可回溯：UI → Decision Digest → Rule → Canonical Data → Source | 回溯鏈的固定五段與 AI 句子的 traceability 要求（第 8.7 節） |

**共同邊界**（79 第 2 節）：五條都不新增行動詞、不新增狀態符號、不填任何門檻數值、不授權任何實作；C-2 不禁止 deterministic 計算出的比率（例：配置占比 %、報酬率 %）與已核准的 deterministic 情境值（44 之十八其十的情境指數），禁止的是「機率」與「信心」這類對未來或對判斷本身的機率陳述。各條的既有依據見 79 第 2 節表格。

### 8.2 System Action State（UI-6 A；C-1；79 第 6.1 節）

| 項 | 內容 |
|---|---|
| 定義 | Deterministic Rules＋Risk Cap 評估後，對某個作用對象（組合／類型／單檔）的唯一動作狀態 |
| 值域 | 只用本檔第 2 節六詞：續抱、觀察、降低曝險、減碼、替代比較、無法判定；**不新增行動詞** |
| 現行值 | Rules 與 Risk Cap 未定義前只會是「無法判定」（本檔第 1 節現行可用性；`DEC-2026-10-27-40`） |
| 產生者 | 只有 deterministic layer；OneBrain 只能引用（C-1） |
| 必帶欄位 | 作用對象、值、原因（含「缺什麼」）、Rule ID（若存在）、評估時間、輸入 Digest 參照；正式動作另須可追溯觸發條件、有效期、失效條件、風險、證據日、規則版本，缺必要證據不得產生有效正式動作，未評估狀態不虛構這些欄；鍵名／型別／Rule ID 與版本、時間單位及持久化沿 BL-0527／D2-G2／N5，不提前接 producer |
| 呈現 | 沿用本檔第 2.6 節「⬜ 無法判定（資料未備／證據不足）」字型 |

- 再平衡政策未定時的原因：「待再平衡決策」是「無法判定」的**原因字樣，不是新行動詞**（UI-6 A）。**仍待**：畫面字樣待客戶定字（79 第 6.3 節）。

### 8.3 Constraint Precedence（UI-6 A；C-3；79 第 6.2 節）

```text
資料狀態（取數失敗／資料未備／不是最新／尚未評估〔無法判定〕）
  ＞ Hard Constraints（含 Risk Cap 超限）
  ＞ Deterministic Rule Result
  ＞ System Action State
  ＞ OneBrain interpretation
```

上層不成立時，下層不得產生比上層更樂觀的結論（例：資料未備時不得出現續抱；Risk Cap 超限時 OneBrain 不得寫「可以維持」）。依據：本檔第 2.6 節、第 5.4 節；`PROJECT_RULES.md` 13.1；`DEC-2026-10-24-10`。

### 8.4 Risk Cap 禁止事項（UI-6 A；79 第 6.3 節右欄）

以下不可做（79 第 6.3 節右欄，客戶依 UI-6 A 核准此清單）：
1. AI 選擇要賣哪一檔基金（本檔第 2.3、3.3 節；75 第 11 節）。
2. 計算贖回金額（`DEC-2026-10-27-14`：AI 不得決定資產水位）。
3. 決定核心或衛星先賣誰（75 第 11 節：不得自行創造 core／satellite 規則）。
4. 決定成本或稅務優先序。

**不在核准範圍（仍待）**：79 第 6.3 節左欄的 Risk Cap 候選行為（顯示超限與幅度、「凍結加碼」、顯示 constraint reason 與 Rule ID、「需進一步再平衡決策」標示）**未核准**；Risk Cap 數值、trigger 與輸出定義仍走 BL-0495／BL-0496。若日後要表達「禁止新增曝險」，須在本檔六詞框架內另走詞彙 Gate，不得作為隱含新詞出現在畫面、Digest 或 OneBrain 輸出（79 第 6.3 節註）。再平衡政策的未定義清單見 79 第 6.3 節（Rebalance Policy Gap）。

### 8.5 Field-Level Provenance 與 Freshness Policy schema（UI-8 A；C-4；79 第 7 節）

**決策欄位 schema**（作為 Decision Digest／L2 契約目標；對照本檔第 5.3 節最低概念欄位，補充第 5.3 節）：

| 欄 | 意思 | 本檔第 5.3 節已有概念？ |
|---|---|---|
| value | 值 | 是（value／result） |
| unit | 單位 | 是 |
| source | 具體來源名 | 是 |
| provenance | 來源鏈與修正紀錄 | 是 |
| as_of | 觀測日 | 是 |
| release_date | 公布日 | 部分（as_of 欄內） |
| retrieved_at | 取得時間 | 是 |
| frequency | 頻率 | 否（新增） |
| freshness_state | 依 Freshness Policy 判出的狀態 | 是（stale／freshness state） |
| stale | 是否不是最新 | 同上 |
| missing／unavailable／error | 三種不同的缺 | 是（missing／unavailable state） |

- 正式 source 不提供 release date 時**不虛構**，該欄寫「來源未提供」（`CLAUDE.md` §2.3、§1）。
- **global timestamp 只代表 UI render／summary refresh 時間，不得被讀成資料時間。**
- **評估時點**獨立於觀測／公布／取得／render；發布→取得延遲、觀測距評估的日曆時間、來源適用交易日數與 TTL 分列，各帶單位與時區；下一應有發布依已核來源日曆，無證不猜日期或新鮮度；累積變化口徑見 r06 §6，正式欄名與逐源門檻沿 N5／BL-0531。

**Freshness Policy schema**（只定欄位，不填任何門檻值）：

| 欄 | 意思 |
|---|---|
| policy_id | 政策識別碼 |
| frequency | 日／週／月／季 |
| expected_lag | 正常發布延遲（文字或天數，取自來源事實） |
| stale_after | **值待裁示**（Threshold Gate） |
| authority | 誰裁示（DEC 編號） |

**仍待**：`stale_after` 等門檻值 per source 另走 Threshold Gate（UI-8 A；`docs/BACKLOG.md` BL-0531 後續項 (5)）；`CLAUDE.md` §2.4 的 TTL 與舊 SPEC 門檻不因本節搬進新 UI；月度指標 `[STALE: XXd]` 標籤規則是否沿用，由 Digest／OneBrain 批決定（79 第 7.2 節）。

### 8.6 Decision Digest Full Context 與 OneBrain context 三分（UI-9 A；79 第 8.1～8.3 節）

**原則**：UI 可以只顯示 10%，Digest 必須保留 100% 有決策意義的 context（10%／100% 為示意比例，不是指標）。這是本檔第 5.1 節客戶原話「Presentation Simplification must never reduce AI Decision Context」與「Data View ≠ Decision Context ≠ AI Output」的展開。

**欄位群**（79 第 8.2 節；**只列欄位群，不是 schema**；落地時以第 5.3 節最低概念欄位為核心，依 BL-0527 缺口逐步擴充，不一次建立全欄位結構 —— 第 5 節「不要現在武斷建立全新巨大 schema」照舊）：

| 群 | 欄位 |
|---|---|
| Identity | canonical identifier、類別、identity resolution 狀態（resolved／unresolved） |
| Value | value、unit、currency／share class |
| Time | as_of、release_date、retrieved_at、frequency |
| Source | source（具體名）、source_tier、provenance、fallback 是否發生、權利狀態（依 BL-0540／r06 §6，不另增欄） |
| Health | freshness_state、stale、missing、unavailable、error、reason_code |
| Domain | domain calculation 結果與其輸入參照 |
| Rule | rule result、Rule ID、rule_version、threshold 引用 |
| Risk | Risk Cap 輸入／輸出（目前只能「未定義」）、System Action State |
| Audit | digest id、schema version、fingerprint、policy version、建立時間；每項證據須有唯一可追溯 ID、版本、來源與權利狀態（Source 群），75 的 evidence／contradictions 引用同一合格證據、不自造來源、不暴露私人鍵；正式元素 schema／反證範圍與 producer 依 BL-0527 及原 Gate，非新增平行 Digest |

confidence：**不納入**（本檔第 5.3 節，條件不成立；C-2）。

**OneBrain context 三分**：

| 類 | 定義 | 例 |
|---|---|---|
| Required | 沒有就不能做正式分析；缺時 OneBrain 輸出「無法判定」並列出缺什麼 | identity、value、as_of、health、rule result、System Action State |
| Optional | 有則用、缺則在 missing 清單揭露，不阻擋分析 | 歷史序列、補充 provenance |
| Excluded | 不得進入 Digest 與 fingerprint | widget 展開狀態、scroll、container 順序、cosmetic color、session-only display metadata |

**OneBrain 不得**從 UI 顏色、widget visibility、圖的位置、收合狀態、UI 文案反推 canonical fact（本檔第 5.2 節第 2 點、75 第 6.3 節）。

**仍待**：Required 清單可能隨 Digest 實作調整（79 UI-9 風險欄）；Digest schema 版本與 fingerprint 另走 Gate；Digest 缺口見 BL-0527。

### 8.7 Traceability（C-5，UI-1 A；79 第 8.4 節）

```text
AI sentence → Digest fields → Rule Result → Rule ID → Canonical Data → source／as_of
```

每次 OneBrain 正式輸出至少含：核心理由；使用了哪些 Rule Result；最大反證（Falsification Condition：什麼事實出現就推翻本判讀）；Missing／uncertainty 清單。

**仍待**：Rule ID 編碼、rule_version、門檻引用格式另走格式 Gate（BL-0527 第 4 項；79 UI-10）；「查看依據」對映（`AI-3`）。

### 8.8 OneBrain qualitative outlook（UI-7 A；79 第 8.5 節）

**維持 proposal，不得 production；不是本檔的行動或狀態詞彙。** 候選項目與候選值只住在 79 第 8.5 節（proposal，Illustrative Only），本檔不收；一致性定義與輸出 schema 隨 OneBrain 批另走 Gate。在該 Gate 通過前，qualitative outlook 屬 interpretation 層，不是 System Action State，不得被畫成 regime chip，也不得帶 %（C-2）。

### 8.9 OneBrain 輸出版面四區（UI-14 A；79 第 9.4 節；套用於 r06 頁級槽與「我的」綜合決策）

**方向核准**：System State（deterministic）／OneBrain Interpretation（AI）／Maximum Falsification（最大反證）／Evidence（可展開「查看依據」）四區分隔——deterministic 與 AI 分區、要有反證。四區語意全數保留，套用在 r06 的頁級 OneBrain 槽與「我的」綜合決策，**不因此恢復獨立 AI 頁**。Maximum Falsification 超出本檔第 6.1 節輸出，屬新增內容。

**仍待**：精確版面於 Phase 7 實作時出線框再定；屆時擴充第 6.1 節輸出者再回寫本檔（BL-0531 UI-14 子項）。四區是否逐頁全套或精簡由線框決定，不預設。

### 8.10 本節沒有查證的部分

1. 本節由單組轉錄（文件組依 79 第 2、6～9 節）；本批已經 1 組獨立稽核（含 delta 複驗），無剩餘 blocker（總管回報）。屬 AI decision semantics 等級（`DEC-2026-10-16-05`）。
2. 轉錄範圍的取捨（只收 UI-1、UI-6、UI-7、UI-8、UI-9、UI-14；UI-2～UI-5、UI-10、UI-12、UI-13、UI-15 不收）是總管派工單的範圍、文件組照辦，可被客戶推翻。79 第 3 節概念鏈未綁任何 UI 題，本節未收。
3. 第 8.5 節依 79 第 2 節 C-4「建議落點：67 第 5 節增補」，本節是該欄位 schema 的落點；讀第 5.3 節時須併讀第 8.5 節。

### 8.11 UI-15 的 Digest／OneBrain 邊界（UI-15 A；79 第 17.2、17.4、17.6、17.10 節；`DEC-2026-11-03-02` G7）

> 本節轉錄 UI-15 的 Digest／OneBrain 邊界（Prior-Ruling Audit，`DEC-2026-11-03-02` G7；UI-15 不在 8.10 第 2 點的轉錄範圍內，故在此補列）。以下由 79 原文轉錄，不新增語意；字句有出入時以 79 第 17 節為準。UI-15 A 只凍結 ownership／semantic boundary／migration contract，不授權 production migration（`DEC-2026-11-02-07` 讀法 (d)）。

1. **Delivery metadata 必須 Excluded**（79 第 17.10 節）：LINE 是否已送達／已讀（delivery status）、notification retry count、Flex／PNG renderer metadata、delivery channel health、test notification state、UI widget state、Old UI presentation metadata，不得進投資 Decision Digest／OneBrain fingerprint；它們屬 notification infrastructure／audit，不得污染投資推理 fingerprint。
2. **Objective facts 可作 Digest 候選輸入**（79 第 17.10 節）：若未來 Dividend Event 會影響 cash-flow reasoning，record date、ex-dividend date、confirmed／scheduled／estimated state、payment date、Missing、provenance、revision 可以是 Decision Digest 候選輸入；是否納入 Required／Optional 隨 Digest schema Gate。
3. **Notification Preference 不是 Investment Rule**（79 第 17.2 節）：⚙️ 擁有通知偏好／delivery health／audit，但不得因此取得 Risk Cap 編輯權、action rule 編輯權、threshold 編輯權。
4. **legacy `is_actual` 不等於 `confirmed`**（79 第 17.2、17.4 節）：`is_actual` 只證明既有資料內有實際紀錄；沒有可追溯 authority／announcement provenance 時，不足以宣稱「官方已確認」；`estimated` 不得被寫成 `confirmed`。
5. **估算引擎的 `confidence` 不是 LLM 信心或機率**（79 第 17.6 節，C-2 對齊）：現行 `services/dividend_calendar.py` 的 `confidence` 是 deterministic 內部 gating evidence；Final UI 不得把它當成未校準成功機率或 AI 信心值；`evidence_count`、error window、estimation method 可作 objective evidence，不得轉譯成未經 calibration 的「成功率」。

⚠️ 本節屬 AI decision semantics 等級（`DEC-2026-10-16-05`）：由執行組單組轉錄，須至少 1 組真正獨立稽核後才視為已驗；本節未經第二組驗證。


---

### 8.12 OneBrain 證據母集：條目、狀態碼、版本、有效期限、失效條件與窗內反證（r06 §3／§6／§10 整併；2026-12-10）

> **性質**：把散在 r06 §3／§4／§6／§7／§10、本檔第 5.3～5.4、8.5～8.9 節與 `docs/v2/75` 第 6～7、12 節的有效條文，整併成**單一**母集定義；一次性整頓（#1296 `c7588298341`）要求「同一事項只保留唯一權威正文」，故本節是 OneBrain「分析合格證據」母集的唯一落點，他處只引用。**不新增需求語意、不訂任何門檻值／天數／比例、不擴金融契約、不放行 producer／caller／Phase 7／私人資料／權利／費用**；條文沒有定的項目一律維持 Missing／NV，不由本節補值，原 Gate 全保留。
> **量測基準**：main `990a1bba`（2026-12-10）；程式位置依本檔慣例寫「檔案::符號」。**未經第二組驗證**；屬 AI decision semantics 等級（`DEC-2026-10-16-05`），須非作者獨立覆核後才視為已驗。
> **與 B1 需求母集共用需求身分與來源映射；各軸獨立分母**：下列第 1 點第①～③層（需求母集、合法可用、實際取得）的需求身分、去重與來源映射以 `docs/v2/49_data_integration_plan.md` 第 9 節（B1 獨立需求母集與來源台帳，r06 §3）為準，本節不另定義；各層、各軸各自有獨立分母，不共用同一個數字；**④ 另建「本次應分析合格證據」母集**，只由本節定義。

**1. 母集分層與分母**（r06 §3：四者不可混用）

| 層 | 定義 | 定義處 | 現況 |
|---|---|---|---|
| ① 獨立需求母集與來源台帳 | 「應有」項目；逐項唯一識別（標的／級別／資料面向／觀測窗／頻率／必要欄），同需求多來源只計一次；已定義但無合法來源仍列需求缺口，不縮分母 | `docs/v2/49_data_integration_plan.md` 第 9 節（B1 需求母集與來源台帳；r06 §3） | 清單未定（r06 §10；以該節為準） |
| ② 合法可用母集 | ① 中來源權利與取數已核者 | G1／B1（權利逐源獨立，不入四軸） | 逐源 NV |
| ③ 實際取得 | 已取得的必要需求項（依需求 ID 去重）；現行 `ok` 缺來源／日期者仍可列取得、另列證據缺漏及不可用（r06 §3）；**取得不等於合法可用、權利已核或分析合格**；未核來源不新增取數、不允許未授權值展示或外送。具來源與日期、權利及其他必要檢查屬第④層「合格證據」判準，不反向縮減取得分子 | 四軸①（`docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md` 第 2 節） | 見該檔 |
| **④ 分析合格證據母集（本節）** | **本次應分析的合格證據**之獨立母集（分母）；**非** UI Top-N、**非**已讀清單倒推；分子＝母集中已實際完成分析的必要合格證據，必要／可選分列、不以可選項數灌分；具體 Required／Optional／Excluded 集合依 D2-G2 核定 | 本節 | **無分母**：`services/onebrain/evidence_input.py::EvidenceBundle` 只有 `approved`／`refused`，無「應讀」母集 |

規則（皆取自 r06 §3、§6，不新增）：
1. 分母＝④ 的應分析母集（本次應分析合格證據）；分子＝其中已實際完成分析的必要合格證據，必要／可選分列。母集未定或分母 0＝**無法判定**，不顯示 0/0、0% 或 100%。真缺值不轉 0／100%／中性／安全；真 0 須有證據。
2. 完成分析數單列；未讀、拒收、過期、權利未核、反證缺口及批次版本與有效期**分維度揭露**，各自不是分子、不直接相加、不重複計數（一筆同時過期又權利未核，只在各維度各列一次，不併成一個「未完成」數）。
3. 母集全讀但必要原始資料缺，仍不得稱整體完整；`card_status` 只有 `partial`／`insufficient`，**沒有「完整」**，也沒有「正常」「無異常」。
4. 完整度不得以局部段落有值比例、靜態槽或無 producer／caller 之物冒充；現況 real＝`ui_v3/adapters/onebrain_bundle.py::real_ai_view`（`admit([])` 空包）＝分析完整度軸無法判定。

**2. 證據項欄位（Digest 欄位群 ↔ 現行承載）**（欄位群取自第 8.6 節；現行承載＝`evidence_input.py`）

| 欄位群 | 條文要求 | 現行承載 | 現況 |
|---|---|---|---|
| Identity | canonical identifier、identity resolution 狀態 | `AdmittedCard.card_id`（卡級）、`support_refs[].metric`（字串） | 缺：無跨類別 identifier（BL-0527 第 5 項） |
| Value | value、unit、currency／share class | 證據項僅 `_FORBIDDEN_EVIDENCE_KEYS` 禁結論類鍵（`risk_level`／`action`／`score` 等）；無 value／unit／ccy 欄位驗證 | 缺：不得以字串型 `note` 當值來源（第 5.2 節） |
| Time | as_of、release_date、retrieved_at、frequency | `PROVENANCE_FIELDS`＝`source`／`as_of`（ISO 日期）／`fetched_at`（含時區 ISO 時間）；`evidence_provenance` 逐項回報 `missing`（沒帶）與 `invalid`（格式不合）兩類，不修復、不補 | 部分：無 `release_date`、`frequency`；來源不提供公布日寫「來源未提供」，不虛構 |
| Source | source、source_tier、provenance、fallback、權利狀態 | `_valid_source`（非空字串）；權利 `RightGrant` 三軸 R2／R3／R4 | 部分：無 `source_tier`、fallback 旗標、provenance 鏈 |
| Health | freshness_state、stale、missing、unavailable、error、reason_code | `data_gaps`（固定碼）、`rejected_metrics`（上游已拒指標，只作追溯）、拒收 `reason_codes` | 部分：無 `freshness_state`／`stale`（門檻待裁示） |
| Domain／Rule／Risk | domain 結果與輸入參照；Rule ID、rule_version、threshold；Risk Cap、System Action State | 無 | 缺：Risk Cap 只能 Missing（第 5.4 節）；規則結果來源層未定（BL-0527 第 4 項） |
| 反證 | 最大反證（第 8.7、8.9 節） | `contradicting_evidence_refs`＋`contradiction_search` | 已承載（離線切片；見第 5 點） |
| Audit | digest id、schema version、fingerprint、policy／prompt version | `FINGERPRINT_VERSION`（`services/onebrain/evidence_input.py`；版本字面以常數本身為準，本檔不寫死）、`bundle_canonical_form`、`ui_v3/adapters/onebrain_bundle.py::evidence_key` | 部分：無 digest id、Digest schema version、policy／prompt version |
| Excluded | widget 展開、scroll、container 順序、cosmetic color、session-only metadata、delivery metadata | 指紋輸入不含 UI 狀態（`bundle_canonical_form`）；卡先後順序與 dict 鍵序不影響結果 | 已承載 |

**3. 狀態碼分列**（各自獨立；**不新增狀態列舉**、不互轉、不合併成單一「未取得」；字彙對照見 `docs/evidence/data_state_vocabulary_crosswalk_d3a_2026_11_08.md`，其檔頭自述為對照表非契約）

| 類 | 值（現行字面） | 語意與進分子規則 |
|---|---|---|
| 資料狀態（顯示規則鍵，`shared/ui_semantics/rules.py::ENTRIES`） | `ok`／`attention`／`missing`（資料未備）／`undetermined`（無法判定）／`not_applicable`／`fetch_failed`／`not_configured`／`stale`／`threshold_pending`／`neutral`／`user_param_unset`（`ENTRIES` 全部 11 鍵） | `attention` 是下層規則已判出的注意事項之呈現（≠ 賣出訊號），`neutral` 只是 metadata chip 的中性樣式，**兩者都不是資料健康狀態、不進分子判定**；`missing` 與 `undetermined` ≠ 0、≠ 中性、≠ 安全；`stale` 僅在正式門檻判舊才用，門檻未裁示時為 `threshold_pending`，**不判新舊**；`not_configured`（未執行取數）與 `fetch_failed`（已執行後失敗）不混用。**顯示規則鍵只描述畫面資料狀態，不是證據契約的全部**：是否進正式合格完成分析分子，僅依**已核契約**判定（身分、日期、schema、單位、幣別、權利、必要檢查等），不以單一 UI 顯示鍵決定全部合格性；`ok` 也不等於已分析 |
| 證據項欄位缺漏 | `missing`（證據項沒帶該欄）／`invalid`（帶了但型別或格式不合；值不採用、不修復） | 兩者互斥；值為 `None`，≠ 0、≠ 空字串；缺 `source` 或 `as_of` 的支持證據項保留原樣但不撐起 `partial`（`has_usable_support`） |
| 反證搜尋狀態 | `found`／`not_found_in_window`／`not_evaluable`／`not_searched`（`CONTRADICTION_STATES`） | `not_found_in_window`＝「未找到反面證據（不等於無反證）」；`not_evaluable`、`not_searched` 列**反證缺口**，不當作「無反證」 |
| 卡片／主題狀態（單卡層） | `partial`／`insufficient`（`AdmittedCard.card_status`、`CARD_STATUSES`） | 單張卡的證據狀態；無「完整」「正常」「無異常」 |
| 證據包聚合狀態（聚合層，與單卡層分開） | `EvidenceBundle.status`（`partial`／`insufficient`） | 任一獲准卡有可用支持證據即 `partial`，否則 `insufficient`；**只是聚合摘要，不代表全站、全母集或分析完整**，不得冒充完整度 |
| 准入（admission；現有 `EvidenceBundle` 集合，**不是讀取狀態**） | `approved`／`refused`；拒收原因碼 `rights_unverified`（沿既有 `RJ3:rights_unverified`）、`input_inconsistent`；權利值 `ALLOWED`／`UNKNOWN`／`DENY` | R2∧R3∧R4 三軸皆 `ALLOWED` 才准入；合成、推論、過期、撤銷、讀取例外一律折成 `UNKNOWN` 並拒收（fail-closed）；被拒卡只留原因碼與缺口碼，**不含證據內容** |
| 讀取（read；**候選語意，現無正式列舉**） | `unread`（應分析但尚未讀／未分析） | 已准入≠已讀、已讀≠已分析；母集未定前無法計「未讀」數，維持 NV；列舉與 schema 依原 Gate，不在此新增 |
| 有效期（validity；**候選語意，現無正式列舉與欄位**） | `expired`（已核准證據的效期過期） | **≠ `stale`（新鮮度，門檻未裁示）、≠ `RightGrant.expired`（權利過期）**，三者獨立維度，同一證據可同時成立並各自揭露；證據效期欄位現不存在（見第 4 點） |
| 功能降級（r06 §4，非狀態列舉） | L0～L4 | L3 必要證據不足＝停止受影響正式結論；L4 權利／身分／安全未通過＝禁止受影響操作／讀取；不以百分比決定放行 |
| 分析輸出（AI 層，與證據狀態分開） | `disabled`／`no_evidence`／`ok`／`failed`／`error`（`ExplainStatus`） | AI 關閉或失敗時證據欄位逐位不變；Provider 錯誤不寫回 canonical data（`docs/v2/75` 第 12 節） |
| 批次續接（r06 §6） | `PARTIAL`／`NV` 與接續點 | 漏讀、截斷、逾預算須明示；接續點 schema 未核（BL-0581） |

負控情境（皆**不得**顯示正式 100% 或安全結論；缺母集維持 NV）：(1) 已准入但未讀；(2) 已讀但被拒收或已過期；(3) 同時權利未核且過期（兩維度各列一次，不重複計數）；(4) 真 0 與缺值並存（真 0 須有證據，缺值不補 0）；(5) 來源或日期欠證但已取得（列取得、另列證據缺漏及不可用）；(6) 必要原始資料缺、但合格母集全讀。未核列舉、schema、Digest、真 caller、Phase 7 仍依原 Gate，不因本節放行。

**4. 版本、有效期限與失效條件**

| 項 | 條文要求 | 現行承載 | 現況 |
|---|---|---|---|
| 版本 | 快取依證據／規則／模型／輸出版本隔離（r06 §6）；指紋納入 source data version、Digest schema version、prompt version、policy version、rule version（`docs/v2/75` 第 6.2 節） | 指紋演算法版本 `FINGERPRINT_VERSION`（欄位集合改變必升版）；`onebrain_bundle.REAL_VERSION="none"`（沒有合法 producer＝沒有證據版本）；session 記錄鍵 `(mode, state_id, version)` 與內容鍵 | 缺：證據版本、Digest schema／prompt／policy／rule version 皆不存在 |
| 有效期限 | 證據、批次版本與有效期分列（r06 §3）；失效明示（r06 §6） | 僅 `RightGrant.expired`（權利）；`credibility_boundary.window_hours`（卡自宣告的窗，見第 5 點） | 缺：證據項無 `valid_until`／TTL；**不得**以 render 時間或 `fetched_at` 推算有效期（第 8.5 節 global timestamp 規則） |
| 失效條件（事件） | 新合法證據／資料發布時重估並記錄舊判斷→新判斷與原因（r06 §6）；正式風控狀態改變；關鍵資料健康失效／恢復；累積變動觸發（百分比為校準候選，不生效） | 指紋內容變動即視為新輸入（`bundle_canonical_form`→`evidence_key`）；讀取時內容鍵不符→丟棄重建（`session_bundle`）；權利撤銷／過期／推論→拒收 | 部分：差額記錄 schema 未核（BL-0527、BL-0579） |
| 不構成失效 | UI 展開／收合、session id、顯示順序、reload timestamp、cosmetic copy（`docs/v2/75` 第 6.3 節） | 指紋輸入不含上列項目 | 已承載 |
| 失效後行為 | 明示、不靜默截斷；缺額度則 `PARTIAL`／`NV`；受影響結論不產生（L3）；確定性正式風控不等 AI | `real_ai_view` 非空包即 Fail Loud | 依 r06 §6 |

**5. 窗內反證**
1. 每個結論的證據項須同時回報**支持**與**反證**兩側，各自要求同一套 provenance（`evidence_provenance`／`counter_evidence_provenance` 分開，不借用另一側欄位）。
2. 反證以「窗」為界：`credibility_boundary.window_hours`（卡自宣告的整數；彙總取各卡最小值；缺則 `None`，不補 0）。**搜尋窗長度、反證的正式定義與搜尋方法未核**（r06 §10；BL-0527；現況無合法 producer），本節不訂。
3. `not_found_in_window` 只代表窗內未找到，**不等於無反證**；`not_searched`／`not_evaluable` 列反證缺口，不得呈現為「無風險」「無異常」；缺口對功能降級層級（r06 §4）的影響依原條文，本節不另定。
4. 正式風控與確定性規則優先於任何 AI 文字。符號、指標身分、單位、期間、來源、比較基準與方向須對應同一合格證據／Rule Result；未能支持整段拒收／無法判定；黑名單（`_AI_TEXT_FORBIDDEN`）及數字比對僅離線防線，不證完整驗證（GPT c7583969272；`services/onebrain/evidence_input.py` 離線切片，正式 caller 仍 HOLD）。

**6. 結論要素 → 需要的證據項**（r06 §6 白話分析五要素擴展；缺時行為皆為原條文，不新增）

| 結論要素 | 需要的證據項（類別） | 缺時 |
|---|---|---|
| 目前變化 | 已核確定性指標值，含 as_of、來源、單位 | 無法判定，列缺什麼 |
| 為何 | 至少一筆具 `source`＋`as_of` 的支持證據 | `insufficient`；不產生受影響結論 |
| 短中長展望 | 已合法可用的領先／同步、資金輪動、產業需求／訂單等前瞻證據；視窗為候選、不是金融門檻 | 來源缺漏明示揭露，不臆造、不延後基本前瞻 |
| 支持／反證 | 第 5 點 | 反證缺口桶 |
| 本人影響 | 持有證據（同身分私人隔離，未核 caller 前不讀） | 明示「尚無持有證據」或「確證無持有」；缺基金穿透資料時未知曝險不當零風險 |
| 替代與風險 | 反方風險域證據；正式 Risk Cap | Risk Cap 未定義＝Missing（第 5.4 節） |
| 下一步 | 已核確定性規則（唯一正式 Action／Risk Cap 來源）；OneBrain 只解釋 | 規則未定義＝只能「無法判定」（第 1 節） |
| 重新評估時點與條件 | 失效條件（第 4 點）與差額記錄必要資訊 | schema 未核；不虛構 |

**7. 未核項（皆維持 Missing；不由 AI 或任何一層補值；依各自原 Gate 處理）**：④ 應分析母集內容與去重身份；證據項級 identifier、value／unit／ccy、`release_date`、`frequency`；證據版本、Digest schema／prompt／policy／rule version、`valid_until`／TTL；stale 門檻；反證定義、搜尋窗與方法；Rule ID、`rule_version`、門檻引用格式、Risk Cap；差額記錄與批次接續點 schema；正式 producer／caller（Phase 7、權利、私人資料隔離、費用皆未放行）。登記：BL-0527、BL-0579、BL-0581。

⚠️ 本節屬 AI decision semantics 等級（`DEC-2026-10-16-05`）：由單組整併（P1，未經第二組驗證），須非作者獨立覆核後才視為已驗。

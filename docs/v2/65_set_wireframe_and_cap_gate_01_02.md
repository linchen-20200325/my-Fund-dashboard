# 65｜⚙️ 設定頁最終 Wireframe（客戶已核准方向）＋CAP-GATE-01／CAP-GATE-02 裁示落盤

> 本檔的頁面／IA 描述是當時規格；現行產品頁集合以 r06 §2 為準（`docs/design/new_ui2_current_target_r06_2026_12_07.md`）；某 DEC 是否被逐筆取代一律標 NV。
>
> 原附錄 A（上一版 CAP-GATE-01／02 推薦、兩張請示單、依賴 Gate 元件選項表）與 E.0 已由 `DEC-2026-10-25-02`／`-04` 取代，不得引用為現行；附錄 A＋E.0 全文見 main `09aa6b2e` 的本檔（取代前最後一版），附錄 A 的原始版另見 `3075e313`（兩者皆為 main 祖先，GitHub compare）。`docs/DECISIONS.md` 所稱「移附錄 A」之去向即此。

- **日期與基準**：建立日 2026-10-25。**讀碼基準 SHA**：`3075e313`（2026-10-25 的歷史量測；之後 main 對相關檔的變動：未對現行 main 重驗）；本檔另行讀了舊 UI 與底層 OAuth／Sheet 邏輯，見第 I 節。
- **性質**：⛔ **最終 Wireframe；客戶已於 2026-10-25 核准整體方向，並裁示 J-4、J-6、CAP-SET-10（`DEC-2026-10-25-04`，要點轉述）** —— **不構成 implementation 授權。** 客戶 2026-10-25 已裁示 CAP-GATE-01 的**方向**（新 UI 採 Google 個人 OAuth）與 CAP-GATE-02 的**擁有權與狀態模型**（⚙️ 唯一 Sheet selection owner、一次只有一個 active Sheet、URL／ID 為次要入口、兩入口收斂到同一個 active Sheet SSOT），並同意版面方案 1 與 Q1～Q4（`docs/DECISIONS.md` `DEC-2026-10-25-02`，要點轉述）。**production OAuth 實作、scope／callback／credential storage／secrets／token persistence 變更、任何寫入，一律未授權**，實作前另走 Implementation／Security Gate（第 J 節）。本檔不凌駕 `docs/v2/44_fund_ui_ssot.md`，不解凍 44，不解除 `DEC-2026-10-22-02` G8；落到 44 的部分仍走 44 修正程序（`CLAUDE.md` §-1、§-1.5.4 UI 草稿先行）。
- **現行有效範圍**：CAP-GATE-01 的方向（個人 OAuth）與 CAP-GATE-02 的擁有權與狀態模型由 `DEC-2026-10-25-02` 裁示（第 2 節）；本檔第 0～M 節為現行規格。Old → New 對照（第 K 節）、44 第二節偏離（第 L 節）、護欄 6 落地、Q3 牴觸 `SET-5` 唯一入口，客戶已同意。
- **位置選擇**：沿用 `docs/v2/59_b_line_390_wireframes.md`、`docs/v2/61_bl0250_batch3_wireframe.md` 的「`docs/v2/` 編號 `.md` 文字線框」慣例；不放 `docs/wireframes/`（該目錄 README 定義為客戶拍板原件區）。檔名不改（`tests/test_doc_counters.py::_MD_DOCS` 已登記此路徑）。
- **Sheet Picker 與第一層的 UX 細化（客戶看可視化草稿後裁示，`DEC-2026-10-25-02` 已核准方向內；要點轉述）**：Sheet Picker 為**下拉式選單**；**選中（Pending）≠ 切換（Active）**，須按［使用這一本］並驗證成功才切換，驗證失敗維持舊 active；URL／ID 入口同樣「驗證成功 → 顯示目標 → ［使用這一本］→ 才切換」；［在 Google 開啟］**只指目前使用中（active）那一本**。**第一層只顯示狀態**，沒有［登入］［切換帳號］［選擇試算表］，只保留［看原因］與［在 Google 開啟］（客戶第 11 點＋總管裁定）。適用處：第 A.1／A.2／A.4 節線框、第 B、C、D（D-8）、E、F、G（G-13a／G-13b／G-15）、H 節、第 K.1 節 CAP-SET-06。**可視化 Preview**：`docs/v2/prototype/ui_prototype_set_oauth.html`（單一 HTML、假資料、不連網、頁首標「視覺草稿・假資料・非正式功能」）—— ⛔ **Preview 同樣不構成 implementation 授權**；Preview 與本檔不一致時以本檔為準。
- **誰寫、誰驗過**：架構與前端組（文件任務）單組改寫。**未起 Streamlit、未看畫面、未跑 UI、未打 Google API**；第 I 節的舊 UI／底層邏輯為 `3075e313` 讀碼所得（檔案路徑＋符號名），不是實測。本版尚未經獨立稽核。

---

## 0. 怎麼讀

| 記法 | 意思 |
|---|---|
| `‹n›`、`‹MM-DD›`、`‹名稱›`、`‹帳號（遮蔽）›` | 格式遮罩（示意，非真實資料） |
| ［按鈕］ | 按鈕；類別照 44 第 5.3 節八類（取數／套用／展開／匯出／新增列／清除／導覽／存檔），本檔不新增第九類；Google 登入／登出／切換帳號屬「導覽」（跳到 Google 授權頁或清除本次登入），［使用這一本］屬「套用」（只改本次使用中的那一本，不寫任何試算表） |
| `┄┄` 虛線框＋〔實作前另裁〕 | 方向已裁、但實作細節屬第 J 節 Implementation／Security Gate 的元件：Wireframe 畫出長相，**實作前仍須另裁**，不得當成已授權 |
| 〔文件組擬定〕 | 44 沒有逐字規定、由本組擬的字樣，等客戶定；最終字樣依 44 現行字表 |
| 〔現有字樣〕 | 現行 B 版已在用、出自 44 或客戶裁示的字樣（例：`DEC-2026-10-19-05` 第 2、3 條的「⛔ 尚未設定：〈哪一項〉」） |

- 框寬約 40 欄（等寬字型，全形字算 2 欄），右框線偶有不齊屬正常。
- 狀態符號只用 44 已落字的 ⛔ ◷ ◇ ⬜ ◆（58 U-20 與 44 第七節第三小節之七其三、其四）；本檔不引入 ✓。**燈號一律帶文字**（58 U-21：顏色不是唯一訊號）—— 例：`⛔ 無權限`、`◷ 登入已過期`、`⬜ 無法判定`，不會只有色塊。
- **Missing ≠ 0 ≠ False ≠ safe ≠ HOLD ≠ 未觸發**（`DEC-2026-10-24-02`、`PROJECT_RULES.md` 第 13 節 13.1）：讀不到的一律寫出「讀不到」的那個狀態字樣，不顯示 0 本、空清單、「可讀取」或綠色。
- 一般畫面不出現塊代號、層字樣、原始鍵名、試算表 ID 原值、權杖（58 U-00 範圍、子法 1 §7.5.2 規則 4、`services/v2_tables/masking.py` 遮蔽規則）；本檔框內為了對照才標 `SET-n`、`CAP-SET-n`，畫面上不印。帳號 email 依 ACCEPTANCE 7.2 遮蔽規則顯示。
- 不寫方向詞、目標價、配置答案或任何投資判斷（本頁不負責投資判斷，`ui_v2/set/logic.py::NOT_RESPONSIBLE`）。

## 1. 先講結論（給客戶的一段話）

1. 依您 2026-10-25 的裁示，設定頁改採 **Google 個人登入**：登入 A → 列出 A 能用的試算表 → 選一本 → 驗證 → 設為目前使用中；之後可登出或切換到 B → 重列 B 的試算表 → 再選。舊版的登入與挑帳本**只當功能與邏輯參考**，畫面全部重新設計（第 I 節列出哪些邏輯可沿用、哪些不搬）。
2. **一次只有一本「目前使用中」的試算表**，只能在設定頁選；其他四頁只讀這一本的結果，不放任何選擇器。另保留「已經知道試算表網址？」貼網址／ID 的次要入口，兩個入口最後設的是同一本、同一個狀態。
3. **第一階段只讀**：登入、列清單、讀試算表、切換。不新增、不修改、不刪除您的試算表內容（第 5 節逐項列出不開的寫入路徑）。現行授權範圍比「只讀」大，實作時要先過一道資安／授權範圍關卡（第 J 節）。
4. 版面照您同意的方案 1（三層漸進揭露）與 Q1～Q4：［在 Google 開啟］保留；沒有待處理項目時第二層可預設收起；只多一顆［重新讀取連線狀態］；燈旁［看原因］只捲到「需要處理的項目」。
5. 您已核准整體方向（`DEC-2026-10-25-04`）；核准不等於開工，實作前還要先過第 J 節的實作／資安關卡。

## 2. 客戶 2026-10-25 裁示要點與本檔射程（要點轉述；正式登記 `DEC-2026-10-25-02`）

| # | 客戶要點（轉述） | 本檔怎麼落 |
|---|---|---|
| 1 | CAP-GATE-01 改裁示：新 UI 採 Google 個人 OAuth；原因是多個 Google 帳號需要登入／列 Sheet／選擇／登出／切換；不再做「固定憑證 vs OAuth」二選一 | 第 B～F 節 |
| 2 | 只裁方向，不授權 production OAuth 實作；不得改 `infra/oauth.py`、scope、callback、credential storage、secrets、token persistence；實作前另走 Implementation／Security Gate | 本檔 0 行 `.py` 變更；第 J 節列實作前須另裁項目 |
| 3 | 新 B UI 第一階段唯讀（登入、列 Sheet、讀 Sheet、切換 Sheet）；沿用舊 OAuth 邏輯 ≠ 繼承寫入權限；現行 scope 高於所需 → 只標「實作時需 Security／Scope Decision Gate」 | 第 5 節唯讀原則；第 J 節 J-1（J-6 已裁示：第一階段唯讀含 SET-4 類型，見第 5 節與 J-14） |
| 4 | CAP-GATE-02：⚙️ 是唯一 Sheet selection owner；流程登入 → 顯示帳號 → 讀可存取 Sheet → 清單 → 選一本 → 驗證 → 設為目前使用中；一次只有一個 active Sheet；其他頁不得有 selector；URL／ID 為次要入口，兩入口收斂到同一個 active Sheet SSOT | 第 4、E、F 節 |
| 5 | 版面方案 1（三層漸進揭露）；Q1 保留［在 Google 開啟］；Q2 無待處理項目時第二層可預設收起；Q3 只增加［重新讀取連線狀態］，不得增加其他重複 Refresh；Q4 燈旁［看原因］只捲到「需要處理的項目」，不取數、不改資料 | 第 A、H、L 節 |
| 6 | 舊 UI 只當功能與邏輯來源，不搬畫面（sidebar 排版、expander、舊 Tab、過深設定區、舊按鈕位置、舊資訊架構都不是新規格） | 第 I 節分類 (3)「舊 UI 畫面專用、不搬」 |
| 7 | Missing ≠ 0 ≠ False ≠ safe ≠ HOLD ≠ 未觸發；狀態必須有文字，不得只有顏色 | 第 0 節、第 G 節 |
| 8（客戶要點） | 切換 Google 帳號後，原 active Sheet 必須重新驗證；即使新帳號也能存取，也不得自動沿用，要明確提示並讓使用者確認 | 第 D 節 D-5、D-8 |
| 9（客戶要點） | 登出後不得顯示為仍正常連線；要區分「已有上次選擇紀錄」「目前未驗證權限」「因未登入無法讀取」，cached Sheet 不得當成有效連線 | 第 G 節 G-11、G-13、G-14；第 C 節［登出］ |

**方向與實作授權的界線（寫死，不得混讀）**

- ✅ **已裁示（方向）**：新 UI 採個人 OAuth；⚙️ 唯一擁有 Sheet 選擇；單一 active Sheet；URL／ID 次要入口；第一階段唯讀；版面方案 1＋Q1～Q4；**2026-10-25 另裁：Wireframe／Preview 整體方向核准、J-4（Active Sheet ＝ 持倉／保單那一本）、J-6（新 B UI 第一階段全部唯讀，含 SET-4 類型）、CAP-SET-10（不新增清除按鈕）**（`DEC-2026-10-25-04`）。
- ⛔ **未授權（實作）**：任何 production OAuth 實作；`infra/oauth.py`、`GOOGLE_OAUTH_SCOPES`、callback、權杖存放與保存、secrets 的任何變更；active Sheet 的儲存實作；任何寫入。
- ⚠️ **T6 與 `DEC-2026-10-17-03` 護欄 4**：客戶已裁示 ⚙️ 單一 active Sheet、其他頁只讀其結果；**J-4 已裁示（`DEC-2026-10-25-04`；決策者：客戶）：active 指持倉（保單）那一本，持倉來源改為 active Sheet 即 T6 變更方向已裁**（取代客戶 2026-09-27「保單那一本」＋技術裁定「ui_v2 只讀 secret `POLICY_SHEET_ID`、不退回 session」）；實作仍受護欄 4 約束、須先過 Implementation／Security Gate。**護欄 4 的實作限制（目前不授權改 OAuth scope、Q10、T6 或 production write architecture）在 Implementation／Security Gate 通過前仍然有效**；本檔不把護欄 4 讀成已解除。實作前須另裁的項目見第 J 節。

## 3. 現行 B 版設定頁盤點（`3075e313` 讀碼；未看畫面）

正式模式由上到下（`ui_v2/set/page.py::render`；`SET-2`／`SET-3` 經 `ui_v2/sections.py::RELAYER` 移層）：

| 段 | 內容 | 塊 |
|---|---|---|
| 頁首 | 頁名「設定與診斷」＋提問句 | — |
| ①結論 | 可信度結論燈；燈旁一枚導覽（同頁錨點，捲到 `SET-5`；44 第七節第三小節之八其二 (b-1)）；燈說明補句 `TEXT_LAMP_NOTE`（各頁資料狀態總表不計入本燈） | `SET-0` |
| ②關鍵數字 | 資料新鮮度卡（淨值／配息／市場指標三列）；下方「各頁資料狀態總表」（四頁各一列＋明細選單，文件中亦稱 `SET-8`） | `SET-1`＋總表 |
| ③需要注意 | `SET-1` 已算出超過上限的列；沒有就整段不畫 | — |
| ④詳細資料（預設收合），小標「操作」 | 規則參數卡（卡頭第一行「設定試算表：‹名稱›」）、參數編輯、重新取數 | `SET-3`、`SET-4`、`SET-5` |
| ④詳細資料，小標「證據／來源」 | 來源健康卡、取數紀錄、欄位對照表 | `SET-2`、`SET-6`、`SET-7` |
| 進階診斷（原始訊息） | 原始錯誤、原始鍵名對照、紀錄編號 | — |
| 頁尾 | 一句指路句 | — |
| （載入失敗時） | 整頁改畫錯誤畫面（`health_view.render_load_failure`），下方直接畫進階診斷 | — |

- **現行沒有的**（讀碼，不宣稱窮舉）：Google 個人帳號狀態、登入／登出／切換帳號、可存取 Sheet 清單、Sheet 選擇、active Sheet、持倉／選股池兩本試算表的名稱與狀態。`ui_v2/*/source.py` 讀 `st.session_state["gsheet_tokens"]`／`custom_oauth_cfg` **只用於遮蔽**（`services/v2_tables/masking.py::secret_values`）；`services/v2_tables/exp_universe.py::load_pool_codes` 有 `oauth_client` 注入點，但 `ui_v2/exp/source.py` 恆傳 `None`（註解自陳：取登入者 gspread client 的函式住在舊樹 `ui/`，ui_v2 不得 import）。
- 持倉來源：`repositories/policy_supplement_repository.py::policy_sheet_id`（只讀 secret `POLICY_SHEET_ID`，缺值 fail loud）＝ 現行 T6。設定試算表：`repositories/settings_sheet_repository.py`（`SETTINGS_SHEET_ID`，服務帳戶）。選股池：`repositories/pool_repository.py::_pool_sheet_id`（secret `POOL_SHEET_ID`，無則用檔內 baked 預設那一本）。

## 4. Unique Owner 與 active Sheet SSOT（客戶已裁示方向）

| 能力 | 唯一擁有頁 | 其他四頁（🌍／⚖️／💼／🔍） |
|---|---|---|
| Google login／logout、切換帳號、account status | ⚙️ | 不放任何登入元件；最多顯示一行摘要並指回 ⚙️ |
| Sheet listing（列出目前帳號可存取的試算表） | ⚙️ | 不列清單 |
| Sheet selection（清單選擇＋URL／ID 次要入口） | ⚙️ | **不放 selector**（💼 也不放第二個） |
| active Sheet（目前使用中的那一本；一次只有一本） | ⚙️（唯一寫入者＝使用者在 ⚙️ 的明確操作） | **只讀 active Sheet 的結果**；active 未設定／未驗證時照實顯示「⬜ 尚未選定試算表」類狀態並指回 ⚙️，不自己猜、不自己換、不退回別本 |
| connection diagnostics（連線／權限／新鮮度／原文） | ⚙️ | 只顯示 freshness 標記 |
| connection refresh（［重新讀取連線狀態］） | ⚙️（唯一入口） | 不另放（Q3：不得增加其他重複 Refresh） |

- **active Sheet SSOT 的規則**：(1) 清單選擇與 URL／ID 入口**寫同一個 active 狀態**，不得兩套；(2) 只有使用者在 ⚙️ 的明確操作（［使用這一本］＋確認）才改 active，任何程式路徑不得自動改用其他 Sheet（BL-0381 (6)(7)）；(3) 切換帳號、登出、驗證失敗時 active **不得被默默沿用**（第 D、G 節）。
- **「active Sheet」指哪一本**：本 Wireframe 畫成「**持倉（保單）試算表**」那一本（舊 UI `policy_sheet_id` 所指、使用者自己維護的帳本）；設定試算表與選股池兩本照現行部署設定、本頁只顯示名稱與狀態。**J-4 已裁示（`DEC-2026-10-25-04`；決策者：客戶）**：Active Sheet ＝ 持倉／保單那一本；設定試算表與選股池維持各自既有部署／資料來源設定；設定頁選的 Active Sheet 只控制持倉／保單資料來源；其他頁只讀 Active Sheet 的結果，不得自己猜、不自動切換、不自動 fallback 到其他 Sheet。
- **active 存在哪裡（session／設定試算表／其他）未裁**：屬第 J 節 J-5。若存進設定試算表就是一次寫入，與第一階段唯讀的關係須另裁；本 Wireframe 只畫「目前使用中：‹名稱›」與「上次選擇紀錄（未驗證）」兩種顯示，不預設儲存方式。

## 5. 唯讀原則（第一階段；客戶已裁示）

新 B UI 第一階段只做：**登入、列出可存取 Sheet、讀 Sheet、切換 active Sheet**。沿用舊 OAuth 邏輯 ≠ 繼承寫入權限。下列寫入路徑**第一階段一律不開**（舊 UI 有，見第 I 節出處）：

| 不開的寫入路徑 | 舊 UI／底層出處（讀碼） |
|---|---|
| 修改 Sheet 內容（保單分頁整張寫回） | `repositories/policy/v2.py::write_policy_v2`；`ui/helpers/cloud_io.py::dump_all_to_sheet` |
| 新增／修改持股列 | `repositories/policy/v2.py::upsert_fund_in_policy`；`repositories/policy/v1.py::upsert_policy_row` |
| append rows／整批寫入快照 | `repositories/snapshot_repository.py::save_all_ledgers_snapshot`、`save_holdings_overview`（經 `dump_all_to_sheet`） |
| 新增 worksheet（保單分頁） | `repositories/policy/v2.py::ensure_policy_worksheet` |
| 建立新試算表（寫入使用者 Drive） | `repositories/policy/v2.py::create_dashboard_sheet`（舊 UI「✨ 新增帳本」） |
| 備份複製整本 | `repositories/policy/v2.py::copy_sheet_as_backup`（`ui/helpers/cloud_io.py::fix_and_shrink_v2_sheets` 會先呼叫） |
| 精簡／修正既有分頁 | `ui/helpers/cloud_io.py::fix_and_shrink_v2_sheets` |
| 重新命名試算表 | `repositories/policy/v2.py::rename_sheet` |
| 刪除（分頁、基金列、保單列） | `repositories/policy/v2.py::delete_policy_worksheet`、`delete_fund_in_policy`；`repositories/policy/v1.py::delete_policy_row`（CAP-SET-11，屬 CAP-GATE-03 不可逆 Stop Gate） |
| 選股池寫回 | `repositories/pool_repository.py` 選股池 store 的 `upsert`、`remove`（`get_pool_store` 回傳）與模組函式 `add_or_update`、`set_type_override`、`set_secid`（CAP-GATE-04 寫入邊界） |
| NAV 歷史 append | `services/nav_history_gs.py::append_points` |
| 交易紀錄（`_Ledgers`）寫入／新增分頁 | `repositories/ledger_repository.py::append_ledger_row`、`replace_ledgers_for_policy`、`ensure_ledger_worksheet` |
| T7 帳本雙向同步（`_T7_State`） | `ui/tab3_t7_ledger.py` 內 `_t7_get_gsheet_client_sid` 一族 |

- **J-6 已裁示（`DEC-2026-10-25-04`；決策者：客戶）：新 B UI 第一階段全部唯讀，也包含現行 `SET-4` 類型的設定寫入。** 第一階段不得經新 B UI 寫入設定試算表、持倉／保單試算表、選股池或任何 Google Sheet 資料；舊 UI 行為只作邏輯參考，不代表新 UI 繼承寫入權限；與現行 44／50／其他 SSOT 衝突者依正式修正程序處理，不可偷留例外。現行 `SET-4` 參數編輯（經**服務帳戶**寫**設定試算表**，50 第 8 節既有、已核准的功能）在**舊 UI／現行頁面**的行為本批不動（本批不改 production）；`SET-4` 在新 B UI 第一階段不出現（客戶裁示 (a)，見 J-14）。
- 畫面上第一階段**不出現**任何寫入字樣或寫入控制項（BL-0349 完成條件）；［使用這一本］只改「目前使用中」，不寫入任何一本試算表的內容（儲存位置待 J-5）。

## A. 完整設定頁 Wireframe（方案 1：三層漸進揭露；客戶已同意方向）

結構對照 44 第二節（偏離處見第 L 節）：

| 新版 | 對應 44 層 | 塊 |
|---|---|---|
| 第一層　連線狀態卡 | 層 1（`SET-0` 擴寫：燈句不動，加 Google 帳號／目前試算表兩項摘要；摘要讀第二層卡已算出的值，不自己取數） | 1 |
| 第二層「需要處理的項目」 | ③（不是塊） | 0 |
| 第二層「關鍵數字」：Google 帳號／試算表連線／資料新鮮度 | 層 2 | 3（另含各頁資料狀態總表，非塊，照舊） |
| 第二層「操作」：重新取數／規則參數／參數編輯 | 層 3（④「操作」） | 3 |
| 第三層「證據／來源」：來源健康／取數紀錄／欄位對照 | 層 4（④「證據／來源」） | 3（另含進階診斷，非塊，照舊） |

全頁 10 塊，在 44 第二節上限內。Sheet Picker（第 E 節）與 URL／ID 入口（第 F 節）是「試算表連線」卡內的展開區，不另算塊。

**第一層只顯示狀態**：Google 狀態、目前帳號、active Sheet、資料狀態、是否需要處理。第一層按鈕只保留直接附著在狀態上的［看原因］（Q4，只捲動）與［在 Google 開啟］（Q1，只指 active；沒有有效 active 時不顯示）；［登入 Google］［切換帳號］［登出］、Sheet 下拉、URL／ID 入口、［使用這一本］、［重新讀取連線狀態］一律在第二層。未登入或需要處理時，第一層狀態旁以文字指引「到下方第二層處理」，可配合［看原因］捲動（依客戶 2026-10-25 UX 細化裁示第 11 點＋總管裁定；理由：第一層只回答「現在狀態是什麼」，常用動作在第二層）。**診斷不放第一層。**［登出］放第二層 Google 帳號卡（低頻、會清狀態的動作不放第一層）。

### A.1 390px 第一層（預設展開）——「現在連線狀態是什麼」（已登入、已選定、有一項待處理）

```text
┌──────────────────────────────────────┐
│ 設定                                 │
│ 現在連到哪個帳號、哪一本，正不正常   │〔文件組擬定〕
├──────────────────────────────────────┤
│ 連線狀態                             │
│ Google　已登入 ‹帳號（遮蔽）›        │ ← CAP-SET-03（只顯示）
│ 試算表　目前使用中：‹名稱›           │ ← active Sheet
│ 　　　　可讀取（‹MM-DD hh:mm› 驗證） │
│ 　　　　［在 Google 開啟］           │ ← Q1，只指 active
│ 資料　　‹可信度結論燈原句›           │ ← SET-0（判定不動）
│ 需要處理 ‹n› 項［看原因］            │ ← 導覽類（只捲動，Q4）
│ 　到下方第二層處理                   │ ← 文字指引〔文件組擬定〕
└──────────────────────────────────────┘
```

- **第一層只有這一張卡**：四項內容（Google、試算表、資料、需要處理）＋［在 Google 開啟］［看原因］兩顆；不放任何取數按鈕、不放登入／登出／切換帳號、不放 Sheet 選擇、不放診斷。
- 未登入（B 節五態）時，Google 列只顯示狀態字樣＋「到下方第二層『Google 帳號』處理」〔文件組擬定〕；已登入但尚未選定時，試算表列顯示「⬜ 尚未選定試算表」＋「到下方第二層『試算表連線』選擇」〔文件組擬定〕。
- 「資料」那一行照印 `SET-0` 現行燈句，**判定一字不動**。
- ［看原因］是**導覽類，只捲動**到第二層「需要處理的項目」，不展開、不取數、不寫入（Q4，客戶已同意；正式依據是 G7 對「前往重新取數」只捲動、不展開的裁示）。它取代現行燈旁那一枚導覽（落點由 `SET-5` 改成第二層，屬規格變更，客戶已同意，落 44 時走修正程序）。
- 「需要處理 ‹n› 項」的 ‹n› ＝ 第二層「需要處理的項目」列數；沒有任何項目時這一行改寫「資料截至 ‹MM-DD›」，**不寫「正常」**（沿用 61 第 6.3 節）。
- ［在 Google 開啟］只在 active Sheet 已驗證可讀時出現，開新分頁到該試算表本身（Q1，客戶已同意保留；目的地真實存在，不是 G5(b) 所移除的無目的地按鈕）。**它永遠指向目前使用中（active）那一本，不是下拉中尚未確認（Pending）的那一本**（客戶 2026-10-25 UX 細化裁示）。
- 設定試算表與選股池兩本的狀態不擠在第一層（390 寬會斷行）；任一本有問題時進「需要處理的項目」並計入 ‹n›。

### A.2 390px 第二層——「為什麼／怎麼處理」

```text
┌──────────────────────────────────────┐
│ 需要處理的項目                       │ ← 承接 ③需要注意（有項目才畫）
│ ⛔ 設定試算表：無權限                │
│ 　服務帳戶沒有這本的讀取權限         │〔文件組擬定〕
│ ◷ 配息：超過你設的上限 ‹n› 日        │ ← SET-1「外」列
├──────────────────────────────────────┤
│ 關鍵數字　　　　　　　　　［＋展開］ │ ← 有待處理項目時展開；沒有時可預設收起（Q2）
│ ［＋］Google 帳號                    │ ← CAP-SET-01～03（第 C 節）
│ ［＋］試算表連線                     │ ← CAP-SET-04～10、12（第 E、F 節）
│ ［＋］資料新鮮度                     │ ← SET-1 全表＋各頁資料狀態總表
├──────────────────────────────────────┤
│ 操作　　　　　　　　　　　［＋展開］ │ ← 預設收合
│ ［＋］重新取數                       │ ← SET-5（原樣）
│ ［＋］規則參數                       │ ← SET-3（原樣，卡頭那行移走）
│ ［＋］參數編輯                       │ ← SET-4（原樣）
└──────────────────────────────────────┘
```

展開「試算表連線」（已登入、已選定）：

```text
┌──────────────────────────────────────┐
│ 試算表連線　　　　　　　　［－收合］ │
│ 目前使用中（持倉）                   │ ← Active（唯一 SSOT）
│ 　‹名稱›　可讀取                     │
│ 　‹MM-DD hh:mm› 以 ‹帳號（遮蔽）› 驗證│
│ 　［在 Google 開啟］                 │ ← 只指 active 這一本
│ 選擇 Google Sheet                    │ ← 第 E 節（下拉）
│ 　［▼ ‹名稱›　　　　　　　　　　］  │
│ 　選中的試算表：‹名稱›（尚未切換）   │ ← Pending（有選才出現）
│ 　［使用這一本］                     │ ← 按下才驗證／切換
│ 已經知道試算表網址？                 │
│ 　［貼上 Google Sheet URL 或 ID］［驗證］│ ← 第 F 節（次要入口）
│ ─────────────────────────────────── │
│ 設定試算表　‹名稱›　⛔ 無權限        │ ← 現行 SET-3 卡頭那一行搬來
│ 　部署設定指定，本頁不可改           │〔文件組擬定〕
│ 選股池試算表　‹名稱›　可讀取         │
│ 　部署設定指定，本頁不可改           │
│ ─────────────────────────────────── │
│ ［重新讀取連線狀態］(取數)           │ ← CAP-SET-12 唯一入口（Q3）
│ 刪除試算表／分頁／資料：不提供       │ ← CAP-SET-11
│ 　（待 CAP-GATE-03）                 │
└──────────────────────────────────────┘
```

- 「需要處理的項目」把現行 ③需要注意（`SET-1` 超過上限的列）與 Google／試算表的失敗列放在同一處，每列一句原因、**不放按鈕**；**原因文字只描述狀態，不寫「請…」**（客戶 2026-10-02、2026-10-03 裁示，58 U-32）。
- ［重新讀取連線狀態］：重讀 Google 登入狀態與三本試算表的連線狀態（設定、active 持倉、選股池），**不改 active、不改任何設定**（62 §6.1 第 6 點）；設定試算表冷卻中時停用並沿用現行暫停句「設定試算表暫停重試，約剩 ‹n› 秒」（`ui_v2/set/live.py::TEXT_SHEET_COOLING`）。**這是唯一一顆**；「需要處理的項目」每列不另放［重試］，其他四頁不另放（Q3，客戶已同意）。⚠️ 它牴觸 `DEC-2026-10-17-07` (b-1)、(b-3)（44 第七節第三小節之八其二：`SET-5` 為設定頁唯一的重新取數入口、進階診斷不放取數按鈕）—— **客戶已同意新增這一顆，落 44 時須走 44 修正程序**。
- 「重新取數」＝現行 `SET-5`；「規則參數」「參數編輯」＝現行 `SET-3`／`SET-4`，內容不改，只把 `SET-3` 卡頭那行「設定試算表：‹名稱›」移到「試算表連線」。
- 本卡內以「選擇 Google Sheet」下拉選試算表（第一層不放選擇鈕，見 A.1）；［在 Google 開啟］固定指向「目前使用中」那一本，不跟著下拉中選中但未確認的那一本走。
- Picker 與 URL／ID 輸入放在「試算表連線」卡內（層 2），不放「操作」（層 3）：「操作」已滿 3 塊；這是方案 1 的偏離之一（第 L 節），隨方案 1 經客戶同意。

### A.3 390px 第三層（預設收合）——「證據／來源」

```text
┌──────────────────────────────────────┐
│ 證據／來源　　　　　　　　［＋展開］ │
│ ［＋］來源健康                       │ ← SET-2（原樣）
│ ［＋］取數紀錄                       │ ← SET-6（原樣）
│ ［＋］欄位對照（進階）               │ ← SET-7（原樣，位置依 61 待裁示 (5)）
│ ［＋］進階診斷（原始訊息）           │ ← 原樣；另收 Google 授權／試算表
│ 　　　錯誤原文（遮蔽後）與 HTTP 狀態碼│
└──────────────────────────────────────┘
```

- 第三層四項皆為現行內容原樣下沉；新增的只有「Google 授權與試算表錯誤原文（遮蔽後）」併入進階診斷，不另開一塊；權杖、client secret 一律不顯示。
- 不新增舊 ⑤ 的 API 延遲、FX 四源、金鑰狀態等診斷（BL-0408 方向衝突，屬 CAP-GATE-10，裁示前不加）。

### A.4 桌機（≥1280 寬，固定 3 欄網格）

```text
┌───────────────────────────────────────────────────────────────────────┐
│ 設定　現在連到哪個帳號、哪一本，正不正常                             │
├───────────────────────────────────────────────────────────────────────┤
│ 第一層　連線狀態（一張寬卡，跨 3 欄）                                │
│ Google 已登入 ‹帳號（遮蔽）›                                          │
│ 試算表 目前使用中：‹名稱› 可讀取［在 Google 開啟］                    │
│ 資料　‹可信度結論燈原句›　　需要處理 ‹n› 項［看原因］                 │
├───────────────────────────────────────────────────────────────────────┤
│ 第二層　需要處理的項目（跨 3 欄，同 390 內容）                        │
├───────────────────────┬───────────────────────┬───────────────────────┤
│ Google 帳號      ［＋］│ 試算表連線       ［＋］│ 資料新鮮度       ［＋］│ ← 關鍵數字
├───────────────────────┼───────────────────────┼───────────────────────┤
│ 重新取數         ［＋］│ 規則參數         ［＋］│ 參數編輯         ［＋］│ ← 操作
├───────────────────────┴───────────────────────┴───────────────────────┤
│ 第三層　證據／來源（預設收合）：來源健康｜取數紀錄｜欄位對照｜進階診斷 │
└───────────────────────────────────────────────────────────────────────┘
```

- 桌機與 390 的層次、順序、內容相同，只差排列；「試算表連線」卡展開時跨 3 欄，Sheet Picker 為下拉（第 E 節）。

## B. 登入前畫面（五種，各自分開，不得互相混用）

第一層 Google 列與第二層 Google 帳號卡在登入前的長相：

| 狀態 | 判斷依據（讀碼對應；實作時另驗） | 第一層 Google 列 | 第二層 Google 帳號卡 | 第一層試算表列 | 第三層 |
|---|---|---|---|---|---|
| B-1 OAuth 未設定 | 部署端沒有可用的 OAuth client 設定（舊 UI `ui/helpers/io/oauth_state.py::_resolve_oauth_cfg` 回 None 的情形） | ⛔ 尚未設定：Google 登入〔文件組擬定，沿用「⛔ 尚未設定：〈哪一項〉」句型〕 | 一句：「這個儀表板還沒設定 Google 登入，目前無法登入。」〔文件組擬定〕；**不畫［登入 Google］** | ⬜ 尚未選定試算表 | 缺哪一項設定（鍵名遮蔽） |
| B-2 尚未登入 | OAuth 已設定、本次沒有登入 | ⬜ 未登入＋「到下方第二層『Google 帳號』處理」（第一層不放按鈕，見 A.1） | ［登入 Google］＋一句「登入後可列出你能用的試算表」〔文件組擬定〕 | ⬜ 尚未選定試算表（若有上次紀錄，見 G-13） | — |
| B-3 callback error | 從 Google 授權頁回來時換取權杖失敗，或回傳的驗證碼與本次登入不符而被拒（舊 UI `handle_oauth_callback`、`_should_reject_oauth_code`；舊碼只有換取失敗會出訊息，見 I-5）。分不出取消、被拒、換取失敗時，落 B-5 或 G-12（無法判定） | ⛔ 登入沒有完成 | 一句原因分類（取消／被拒／換取失敗）〔文件組擬定〕＋同一位置［重新登入］ | ⬜ 尚未選定試算表 | 錯誤原文（遮蔽後） |
| B-4 token expired／invalid | 曾登入，但權杖過期且無法續期、或已被撤銷（舊 UI `infra/oauth.py::ensure_fresh_tokens` 丟 `OAuthError` 的情形） | ◷ 登入已過期 | 一句「登入已過期，需要重新登入」〔文件組擬定〕＋［重新登入］ | 照 G-13：上次選擇紀錄＋「⬜ 未驗證（登入已過期）」；**不當成有效連線** | 錯誤原文（遮蔽後） |
| B-5 無法確認登入狀態 | 讀不到登入狀態（例如狀態讀取本身出錯） | ⬜ 無法判定 | 一句「讀不到登入狀態」＋［重新讀取連線狀態］在第二層既有位置 | ⬜ 無法判定 | 原文（若有） |

- **不得預設已登入**（62 §6.1 第 1 點）；B-4 與「未登入」在舊 UI 長得一樣（`ui/tab3_t7_ledger.py::_t7_get_gsheet_client_sid` 的註解自陳：權杖過期或權限被撤在畫面上與「沒登入」一模一樣），新 UI 必須分開。
- 登入、重新登入是同一個位置的同一顆鈕（依狀態換字）；這顆鈕只在第二層 Google 帳號卡，第一層只顯示狀態與文字指引（依客戶 2026-10-25 UX 細化裁示第 11 點）。B 節表中「第二層 Google 帳號卡」欄的［重新登入］同樣只在第二層。
- 未登入時 Sheet Picker 與 URL／ID 入口**停用並寫原因**「需要先登入 Google」〔文件組擬定〕；未登入時是否允許用服務帳戶驗證 URL／ID，屬 J-7。

## C. 登入後畫面

```text
┌──────────────────────────────────────┐
│ Google 帳號　　　　　　　　［－收合］│
│ 已登入 ‹帳號（遮蔽）›                │
│ 登入方式：Google 個人帳號            │〔文件組擬定〕
│ 授權範圍：唯讀（列出與讀取試算表）   │ ← 實作時以 J-1 結果為準
│ ［切換帳號］　［登出］               │
├──────────────────────────────────────┤
│ 目前使用中的試算表                   │
│ ‹名稱›　可讀取（‹MM-DD hh:mm› 驗證） │
│ ［在 Google 開啟］                   │ ← 只指 active
│ 選擇 Google Sheet［▼ ‹名稱›］        │ ← 第 E 節下拉（第二層）
└──────────────────────────────────────┘
```

| 元件 | 規則 |
|---|---|
| 帳號 | 顯示目前登入的帳號（遮蔽規則照 ACCEPTANCE 7.2）；讀不到帳號但權杖有效 → 「已登入（帳號讀不到）」，不留空、不猜 |
| 狀態 | 已登入／◷ 登入已過期／⛔ 授權錯誤／⬜ 無法判定（四態外另加 B 節的「OAuth 未設定」「登入沒有完成」兩種前置狀態） |
| ［切換帳號］ | 進第 D 節流程；只在第二層（依客戶 2026-10-25 UX 細化裁示第 11 點） |
| ［登出］ | 只在第二層；按下後清除本次登入與「目前帳號可存取」的清單；active 改為「上次選擇紀錄（未驗證）」（G-13），不刪任何試算表 |
| 目前 Sheet | 名稱＋狀態＋驗證時間＋驗證所用帳號；未選定 → 「⬜ 尚未選定試算表」＋同卡內的「選擇 Google Sheet」下拉 |
| ［在 Google 開啟］ | 只在已驗證可讀時出現（Q1）；**只指目前使用中那一本**，不指下拉中尚未確認的那一本 |
| 授權範圍一行 | 顯示實際取得的範圍類別（唯讀／含寫入）；⚠️ 現行 `infra/oauth.py::GOOGLE_OAUTH_SCOPES` 含試算表讀寫，且授權網址帶 `include_granted_scopes=true` 會併入先前授予的範圍 —— 實作時若仍拿到寫入範圍，這一行要照實寫「含寫入權限」，不得寫成唯讀（J-1） |

## D. 切換 Google 帳號流程（帳號 A ＋ Sheet A-1 → 帳號 B）

| 步 | 畫面 | 規則 |
|---|---|---|
| D-1 | 已登入 A、目前使用中 A-1 | — |
| D-2 | 按［切換帳號］ | 一句確認「切換後要重新選擇試算表」〔文件組擬定〕；可取消 |
| D-3 | 跳到 Google 帳號選擇頁 | 舊 UI 授權網址已帶 `prompt=select_account consent`（`infra/oauth.py::build_authorize_url`），會強制出現帳號選擇；可沿用此行為（實作時另驗） |
| D-4 | 回來後驗證帳號 B | 顯示「登入中…」〔文件組擬定〕；失敗 → B-3／B-4 對應狀態，**不回退成 A 的已登入** |
| D-5 | **清掉「A 可存取」的假設** | A 的清單、A 的驗證結果、以 A 驗證過的試算表名稱快取、A-1 的「可讀取」標記全部失效；舊 UI 登出只清 `gsheet_tokens`／`gsheet_email`／`_oauth_state`／`active_policy_id`，**沒有清** `policy_sheet_id`、試算表名稱快取（sidebar 用 `_t3_cur_sheet_title:{sid}`；`ui/helpers/portfolio/policy_admin_section.py` 另用無前綴的同名鍵 `_t3_cur_sheet_title`）、`_my_sheets`、`_t3_sa_can_open`、`_last_loaded_sheet_id`（`ui/sidebar.py::render_sidebar`）—— 新 UI 不得照搬這個缺口 |
| D-6 | 重列 B 的試算表 | 進第 E 節 Picker（Loading → Success／Empty／錯誤） |
| D-7 | 要求選新的 active | 第一層試算表列顯示「⬜ 尚未選定試算表（已切換帳號）」〔文件組擬定〕直到使用者選定 |
| D-8 | **A-1 即使 B 也可存取** | 清單中 A-1 標「上一個帳號使用中的那一本」〔文件組擬定〕，**不自動沿用**；使用者在 B 的下拉中選中 A-1（Pending，旁註「按［使用這一本］會以帳號 B 重新驗證，不沿用先前結果」）→ 按［使用這一本］→ 以 B 驗證成功才設為 active（［使用這一本］本身就是明確確認，不另跳確認框；**此「不另跳確認框」是文件組讀法，可被客戶推翻**） |

- 切換過程中 💼 等其他四頁**不讀 A-1**：active 未重新選定前，其他四頁顯示「⬜ 尚未選定試算表」並指回 ⚙️。
- 切換失敗時：A 的登入是否保留取決於權杖保存方式（J-3），本 Wireframe 不畫「失敗自動回到 A」。

## E. Sheet Picker（下拉式；列出目前帳號可存取的試算表）

> 卡片式清單在 Sheet 多時手機太長，Sheet Picker 為**下拉式選單**；**選中不等於切換**（客戶看可視化草稿後裁示，要點轉述；`DEC-2026-10-25-02`）。Preview：`docs/v2/prototype/ui_prototype_set_oauth.html`（假資料，不構成實作授權）。

```text
┌──────────────────────────────────────┐
│ Google 帳號　we***@gmail.com         │ ← 示意值（遮蔽後）
│ 目前使用中的試算表                   │ ← Active
│ 　我的基金持倉　◆ 可讀取             │
│ 　［在 Google 開啟］                 │ ← 只指 Active
│ 選擇 Google Sheet                    │
│ ［▼ 我的基金持倉　　　　　　　　］   │ ← 下拉；預設顯示 Active
│ ┌ 展開 ─────────────────────────┐ │
│ │［搜尋試算表名稱］              │ │ ← 只過濾已取得的清單
│ │ 我的基金持倉　目前使用中       │ │
│ │ 退休規劃基金                   │ │
│ │ 海外基金追蹤                   │ │
│ │ …（其他可存取 Sheet）          │ │
│ │ 共 ‹n› 本（‹MM-DD hh:mm› 讀取）│ │
│ └────────────────────────────────┘ │
│ 選中的試算表：退休規劃基金（尚未切換）│ ← Pending
│ ［使用這一本］［取消選擇］           │
│ 目前使用中仍是：我的基金持倉         │
└──────────────────────────────────────┘
```

按［使用這一本］之後：

```text
│ 正在驗證：退休規劃基金               │
│ 1 確認帳號仍有權限　◆ 通過           │
│ 2 確認試算表可讀　　◆ 通過           │
│ 3 確認必要條件　　　◆ 通過           │
│ ◆ 已切換為：退休規劃基金             │ ← 成功才更新 Active
```

```text
│ 驗證結果：退休規劃基金               │
│ 1 確認帳號仍有權限　◆ 通過           │
│ 2 確認試算表可讀　　⛔ 未通過         │
│ ⛔ 無權限：切換沒有完成。             │
│ 　目前使用中仍是：我的基金持倉（未變更）│ ← 失敗維持舊 Active
```

**Currently Active 與 Pending Selection（寫死）**
- **Active**＝第 4 節的唯一 active Sheet SSOT；只有「［使用這一本］→ 驗證成功」會改它。
- **Pending**＝下拉中選中、尚未確認的那一本；**只是畫面上的暫存選擇，不是 SSOT**。操作下拉、搜尋、選中、取消選擇，**一律不更新 Active**，其他四頁也看不到 Pending。
- 下拉選完**不得**自動切換（避免誤觸）；下拉選到的就是目前使用中那一本時，不出現 Pending 區與［使用這一本］。
- 驗證三步（〔文件組擬定〕）：確認帳號仍有權限 → 確認試算表可讀 → 確認必要條件（必要分頁等，實作時另定）。失敗結果至少分：⛔ 無權限、⛔ 找不到、◷ 登入已過期、⬜ 無法判定、⛔ 驗證失敗；**失敗一律維持舊 Active**，不轉成成功、不轉成空值、不清掉舊 Active（◷ 登入已過期例外：舊 Active 改成「上次使用（未驗證）」，比照 G-13 的處理，因為登入已失效，本來就不能再當有效連線。⚠️ **此例外是文件組讀法，可被客戶推翻**：客戶原話只說「失敗維持舊 active」；G-13 原本講的是登出，套用到驗證中途登入過期是本組的推論）。
- **搜尋**：只在已取得的清單內過濾名稱，**不新增資料源、不另做 search engine、不另打任何 API**；實作時**優先評估 Streamlit 原生 selectbox 的輸入過濾**是否已足夠（本批不實作）。
- 辨識資訊（最後修改、擁有者遮蔽、ID 末碼遮蔽）放在下拉選項的第二行，欄位能取得什麼仍待 J-8。

### E.1 清單各狀態（下拉式適用，Loading／錯誤時下拉停用或不顯示）

| 狀態 | 長相 | 規則 |
|---|---|---|
| E-1 Loading | 「… 正在列出你能用的試算表」〔文件組擬定〕 | 不顯示空清單、不顯示上一個帳號的清單 |
| E-2 Success | 下拉選項每列：名稱、必要辨識資訊、是否目前使用中；［使用這一本］只在 Pending 區出現一顆 | 名稱可能重複 → 必須另有可區分的辨識資訊（候選：最後修改時間、擁有者遮蔽、ID 末幾碼遮蔽；欄位實際能取得什麼待 J-8，舊 `repositories/policy/v2.py::list_user_sheets` 只取 `id`、`name`）；**目前使用中**那一列不放［使用這一本］ |
| E-3 簡單搜尋 | 輸入框（下拉展開時在選項上方）只在已取得的清單內過濾；實作時優先評估 Streamlit 原生 selectbox 的輸入過濾 | **不新增資料源、不另打 API**；搜尋無結果 → 「已列出的試算表中沒有符合的名稱」〔文件組擬定〕，不是 Empty |
| E-4 Empty | ◇ 這個帳號目前沒有可列出的試算表〔文件組擬定〕 | **只在 API 成功回傳且清單為零時**才顯示；舊 UI 把「沒有試算表」與「權杖只看得到 app 建立的檔」混在同一句（`ui/helpers/portfolio/policy_admin_section.py` 的列檔提示），新 UI 分開 |
| E-5 Permission denied | ⛔ 這個帳號沒有列出試算表的權限 | 原文進第三層；不猜成 Empty |
| E-5a 授權範圍不足 | ⛔ 目前授權範圍不足，無法列出試算表〔文件組擬定〕＋［重新登入］ | 權杖缺列清單所需範圍（如 `drive.metadata.readonly`）時與 E-5 分開顯示；舊 UI 只以錯誤字串含 403／insufficient 判斷並提示重新登入（見 I-23）；範圍本身怎麼定屬 J-1 |
| E-6 Auth failure | ◷ 登入已過期／⛔ 授權錯誤 → ［重新登入］ | 要求重新登入；不保留舊清單當成目前帳號的清單 |
| E-7 API error | ⛔ 列出試算表失敗＋［重試］ | 這顆［重試］只重列清單，屬 Picker 內的同一動作，不是第二顆 Refresh；保留上一份成功清單時須標「‹MM-DD hh:mm› 的清單，可能已過期」 |
| E-8 Unknown | ⬜ 無法判定 | 分不出是哪一種失敗時一律落這裡並附原文（遮蔽後）；**不得猜成「沒有試算表」** |

**［使用這一本］之後（驗證 → 設為目前使用中）**

1. 驗證：以目前帳號讀該本（標題＋必要分頁可讀）。狀態沿用第 G 節；驗證失敗**不改 active**，原 active 照舊顯示。
2. 驗證成功即設為 active，並顯示「◆ 已切換為：‹名稱›」；**明確確認的動作是［使用這一本］本身**（下拉選中只是 Pending），不另跳確認框（「不另跳確認框」為文件組讀法，可被客戶推翻）。選擇與載入分開：選中 → ［使用這一本］→ 驗證；舊 UI 選完立即自動整本讀回（`policy_admin_section` 內 `_last_loaded_sheet_id` 自動讀回段），新 UI 不沿用。
3. 設為 active 後，第一層、⚙️ 試算表連線卡、其他四頁同步顯示同一個名稱。

## F. URL／ID 快速入口（次要入口）

```text
┌──────────────────────────────────────┐
│ 已經知道試算表網址？                 │
│ ［‹貼上 Google Sheet URL 或 ID›　］ │
│ ［驗證］                             │ ← 按鈕名稱為［驗證］
│ 網址指向的試算表：‹名稱›　◆ 可存取   │ ← 尚未切換
│ ［使用這一本］                       │ ← 按下才走第 E 節驗證三步並切換
└──────────────────────────────────────┘
```

| 驗證狀態 | 長相 | 規則 |
|---|---|---|
| F-1 格式有效 | （不單獨顯示，直接進下一步） | 舊 UI 以 `/spreadsheets/d/<ID>` 規則抽 ID、否則整串當 ID（`ui/sidebar.py::render_sidebar` 內 inline regex）；新 UI 需把它抽成可測的解析函式（第 I 節分類 2） |
| F-2 格式錯誤 | ⛔ 網址或 ID 格式不對〔文件組擬定〕 | 不打 API；不清空輸入框 |
| F-3 找不到 | ⛔ 找不到這本試算表 | 只有能可靠分出 404 時才用；分不出 → F-7 |
| F-4 無權限 | ⛔ 目前帳號沒有這本的讀取權限 | 只有能可靠分出 403 時才用；分不出 → F-7 |
| F-5 可存取 | ‹名稱›　可存取＋［使用這一本］ | 名稱來自實際讀取，不是使用者輸入 |
| F-6 API failure | ⛔ 檢查失敗＋可再按［驗證］ | 原文進第三層 |
| F-7 無法判定 | ⬜ 無法判定 | 舊 `repositories/policy/v2.py::get_sheet_title` 吞掉例外回空字串、舊 sidebar 失敗時改顯示 ID 前綴 —— 新 UI 不得把「讀不到」顯示成 ID 或空白 |

- **只有驗證成功（F-5）＋使用者確認，才切換 active**；與 Picker 寫同一個 active 狀態（第 4 節），不是第二套。
- ［驗證］成功**不等於切換**：貼上 → ［驗證］→ 顯示目標試算表（尚未切換）→ ［使用這一本］→ 走第 E 節同一套驗證三步 → 成功才切換；失敗維持舊 active。兩入口收斂到同一個 active SSOT。
- 未登入時本入口停用並寫原因（第 B 節；服務帳戶驗證與否待 J-7）。
- 舊 UI 另有兩條會改 active 的入口：JSON 還原（`ui/helpers/io/json_backup.py` 會把備份檔中的 `policy_sheet_id` 寫回 session）與「✨ 新增帳本」建檔後直接設為使用中 —— **新 UI 第一階段都不提供**（後者屬寫入，見第 5 節）。

## G. Error／Missing 狀態總表（設定頁共用）

| # | 狀態 | 第一層字樣〔文件組擬定，最終依 44 字表〕 | 能否當成有效連線 | 第二層 | 第三層 |
|---|---|---|---|---|---|
| G-1 | 已登入 | 已登入 ‹帳號（遮蔽）› | 登入有效；試算表另看 G-6～G-12 | 帳號卡 | — |
| G-2 | 未登入 | 未登入 | 否 | ［登入 Google］ | — |
| G-3 | 登入中 | … 登入中 | 否（不先顯示已登入） | — | — |
| G-4 | auth failure（含 callback error、權杖過期／無效） | ⛔ 登入沒有完成／◷ 登入已過期 | 否 | ［重新登入］ | 原文（遮蔽後） |
| G-5 | permission denied | ⛔ 無權限 | 否 | 一句說明 | 原文 |
| G-6 | Sheet loading | … 讀取中 | 否（不先顯示可讀取） | — | — |
| G-7 | Sheet empty（讀到了，沒有資料列） | ◇ 讀到了，沒有資料列 | 連線有效、資料為空；**不是 0、不是「無法判定」** | 一句說明 | — |
| G-8 | Sheet not found | ⛔ 找不到這本試算表 | 否 | 一句說明 | 原文 |
| G-9 | invalid URL／ID | ⛔ 網址或 ID 格式不對 | 否 | 只在 F 入口出現 | — |
| G-10 | API failure | ⛔ 取數失敗〔現有字樣〕 | 否；可顯示上一份有效資料並標日期 | 一句說明 | 原文 |
| G-11 | stale／未驗證 | ◷ ‹MM-DD hh:mm› 驗證，尚未重新確認 | **不得標「可讀取」**；需［重新讀取連線狀態］或重新登入後才恢復 | 一句說明 | — |
| G-12 | ⬜ 無法判定 | ⬜ 無法判定 | 否 | 一句說明 | 原文（遮蔽後） |
| G-13 | **登出後：有上次選擇紀錄但未驗證權限** | 上次使用：‹名稱›（⬜ 未驗證，需要登入） | **否** —— 不得把 cached Sheet 當有效連線，不得讀它的內容顯示給其他頁 | ［登入 Google］ | — |
| G-14 | **登出後：因未登入無法讀取** | ⬜ 未登入，無法讀取試算表 | 否 | ［登入 Google］ | — |
| G-13a | **驗證中途登入已過期（◷）**（⚠️ **文件組讀法，可被客戶推翻**） | ◷ 登入已過期；試算表列改「上次使用：‹名稱›（⬜ 未驗證）」 | **否** —— 比照 G-13 處理；客戶原話只說「失敗維持舊 active」，G-13 原本只講登出，此套用為本組推論 | ［重新登入］ | 原文（遮蔽後） |
| G-13b | **同一帳號登出後再登入**（⚠️ **文件組讀法，可被客戶推翻**） | ⬜ 尚未選定試算表＋「上次使用：‹名稱›（本次登入尚未驗證，不自動沿用）」 | **否** —— 登入後**不自動沿用**上次使用的那一本，須在下拉選中並按［使用這一本］驗證成功才成為 active；理由同 G-13「cached Sheet 不得當有效連線」，與 D-8（換帳號不沿用）同向 | 第 E 節下拉 | — |
| G-15 | **選中未確認（Pending）** | 不進第一層；第二層「選中的試算表：‹名稱›（尚未切換）」 | **否** —— Pending 不是 active，不更新 SSOT、其他頁看不到；［在 Google 開啟］仍指 active | Pending 區＋［使用這一本］ | — |

- 設定試算表沿用現行 L1 分類（`repositories/settings_sheet_repository.py` 的 `SettingsSheetError.code`：`not_configured`／`no_service_account`／`cooling`／`header_mismatch`／`api`＋`http_status`），故 403／404 分得出來；冷卻中沿用 `TEXT_SHEET_COOLING`。
- 持倉／選股池（以及新的個人 OAuth 路徑）在現行 API 下只交出錯誤原文、不分類（62 §6.1 第 2 點；舊 `repositories/policy/_helpers.py::describe_sheet_exc` 以例外型別名字串判 403／404／429 再組成訊息）—— **分類做出來之前畫面一律照 G-12「無法判定」**，不猜成其中一類；細分屬 L1 技術工作，另派工（J-9）。
- 失敗時保留上一份有效資料並標日期（62 §6.1 第 3 點），例：「⬜ 無法判定（顯示 ‹MM-DD› 讀到的名稱）」；但 G-13／G-14 例外：登出後不得以舊資料冒充目前帳號可讀。

## H. 三層收合後的正常畫面（無待處理項目；Q2 第二層預設收起）

```text
┌──────────────────────────────────────┐
│ 設定                                 │
│ 現在連到哪個帳號、哪一本，正不正常   │
├──────────────────────────────────────┤
│ 連線狀態                             │
│ Google　已登入 ‹帳號（遮蔽）›        │
│ 試算表　目前使用中：‹名稱›           │
│ 　　　　可讀取（‹MM-DD hh:mm› 驗證） │
│ 　　　　［在 Google 開啟］           │ ← 只指 active
│ 資料　　‹可信度結論燈原句›           │
│ 資料截至 ‹MM-DD›                     │ ← 沒有待處理項目時不寫「正常」
├──────────────────────────────────────┤
│ 關鍵數字　　　　　　　　　［＋展開］ │ ← Q2：預設收起
│ 操作　　　　　　　　　　　［＋展開］ │
│ 證據／來源　　　　　　　　［＋展開］ │
└──────────────────────────────────────┘
```

- 有任一項待處理時，「需要處理的項目」出現在第二層最上方、「關鍵數字」自動展開，第一層最後一行改回「需要處理 ‹n› 項［看原因］」＋「到下方第二層處理」。

## I. Old Logic → New UI Capability Mapping（`3075e313` 讀碼；不是實測）

分類：(1) 可直接重用的底層能力；(2) 需抽出／重構但語意不變；(3) 舊 UI 畫面專用、不搬；(4) B 線不存在、未來要接線；(5) 涉及 infra／security／governance。一列可同時屬多類。

| # | 舊邏輯（檔案＋符號） | 做什麼 | 分類 | 新 UI 能力 | 備註 |
|---|---|---|---|---|---|
| I-1 | `infra/oauth.py::build_authorize_url` | 組授權網址；`access_type=offline`、`prompt=select_account consent`、`include_granted_scopes=true`、帶 `state` | (1)(5) | CAP-SET-01、第 D 節帳號選擇 | `select_account` 對多帳號切換有用；`include_granted_scopes=true` 會併入先前授予的範圍，與「唯讀」衝突的可能列 J-1 |
| I-2 | `infra/oauth.py::GOOGLE_OAUTH_SCOPES` | 現值：`spreadsheets`（試算表讀寫）、`drive.file`（建立並管理 app 建立的檔）、`drive.metadata.readonly`（列出 Drive 檔案中繼資料）、`openid`、`userinfo.email` | (5) | 第一階段唯讀 | **高於第一階段所需**（讀試算表＋列清單＋帳號 email 即可）；本批不改，實作時需 Security／Scope Decision Gate（J-1） |
| I-3 | `infra/oauth.py::generate_state`；`ui/helpers/io/oauth_state.py::get_login_state` | 每個 session 一組隨機 state，防跨 session 搶授權碼 | (1)／(2) | CAP-SET-01 | `get_login_state` 讀寫 `st.session_state`，屬舊 UI 層，B 線需另接（ui_v2 不得 import `ui/`） |
| I-4 | `infra/oauth.py::exchange_code_for_tokens`、`decode_id_token_email` | 授權碼換權杖；從 id_token 解出 email | (1)(5) | CAP-SET-01、03 | 帳號顯示來源 |
| I-5 | `ui/helpers/io/oauth_state.py::handle_oauth_callback`、`_should_reject_oauth_code` | 讀 `?code=` 換權杖、寫 `gsheet_tokens`／`gsheet_email`、成功 `st.rerun()`；失敗 `st.error` | (2)(5) | 第 B 節 B-3 | 換取失敗才 `st.error`；state 不符時靜默 return、無任何訊息；使用者取消（`?error=`）未處理。另：session 遺失時放行 state 檢查（v19.305 可用性取捨，docstring 自陳會重開跨分頁搶碼窗口）—— 安全取捨屬 J-2 |
| I-6 | `infra/oauth.py::ensure_fresh_tokens`、`refresh_access_token`、`is_token_expired`、`build_credentials_from_tokens` | 權杖續期、轉 gspread 憑證 | (1)(5) | 第 B 節 B-4 | 權杖只存 `st.session_state["gsheet_tokens"]`（讀碼未見其他持久化）；保存方式屬 J-3 |
| I-7 | `ui/helpers/io/oauth_state.py::_get_oauth_client`；`repositories/policy/_helpers.py::get_gspread_client_from_oauth` | 由 session 權杖建 gspread client | (2)(4) | 第 E、F 節讀取 | 舊 UI 另有至少三處各自重做「續期＋建 client」（`ui/tab3_portfolio.py`、`ui/tab3_t7_ledger.py` 內數個區塊）—— 新 UI 需單一入口；B 線目前無對應物 |
| I-8 | `ui/helpers/io/oauth_state.py::_resolve_oauth_cfg`、`refresh_oauth_state` | OAuth client 設定：secrets 優先，缺則讀 session 的 `custom_oauth_cfg`（舊 UI 精靈讓使用者在頁面輸入 client id／secret） | (3)(5) | 第 B 節 B-1 判斷 | **頁面輸入 client secret 不搬**；設定來源只能是部署 secrets（J-2 一併確認） |
| I-9 | `ui/sidebar.py::render_sidebar`（Google 帳號區、登出鈕、工作中帳本輸入框） | 側欄登入／登出／貼 ID／顯示標題 | (3) | — | 側欄排版、按鈕位置、`st.success`／`st.caption` 呈現不搬；登出清除範圍有缺口（第 D 節 D-5） |
| I-10 | `ui/sidebar.py::render_sidebar` 內 `/spreadsheets/d/<ID>` inline regex | 從 URL 抽 ID | (2)(4) | 第 F 節 F-1 | 需抽成可測函式；B 線無對應物 |
| I-11 | `repositories/policy/v2.py::list_user_sheets` | 打 Drive v3 列出試算表（`trashed=false`、`supportsAllDrives`、分頁），回 `id`／`name` 依名稱排序；失敗丟 `PolicySheetError` | (1)(4)(5) | 第 E 節 E-2 | 需要 `drive.metadata.readonly` 類範圍；只取 `id`、`name`，辨識資訊不足（J-8）；B 線無對應物 |
| I-12 | `repositories/policy/v2.py::list_user_folders` | 列出資料夾，供「限定資料夾」下拉 | (1)／(3) | — | 第一階段 Picker 不畫資料夾篩選（只做名稱搜尋，第 E 節 E-3）；是否保留列為 J-8 |
| I-13 | `repositories/policy/v2.py::get_sheet_title` | 讀試算表標題；**任何例外回空字串** | (2) | 第 E、F 節驗證 | 吞例外使「讀不到」與「沒有標題」無法區分 —— 新 UI 需改回傳可分類的失敗（F-7、G-12）；語意不變、只是不再吞 |
| I-14 | `repositories/policy/_helpers.py::describe_sheet_exc` | 依例外型別名字串判 403／404／429 組訊息 | (2) | 第 G 節分類 | 改成結構化分類碼前，畫面一律「無法判定」（J-9） |
| I-15 | `ui/helpers/portfolio/policy_admin_section.py`（「📂 從 Drive 挑帳本」：載入資料夾清單 → 從 Drive 列出 Sheets → 下拉 → 「✅ 使用此 Sheet 作為投組資料庫」） | 舊 Picker | (3) | 第 E 節 | 流程順序可參考；expander／面板切換按鈕／selectbox 呈現不搬；選完立即整本自動讀回改為「驗證＋確認」兩步 |
| I-16 | `st.session_state["policy_sheet_id"]`（讀碼所見至少 sidebar、Drive 挑帳本、新增帳本、JSON 還原這幾處會寫） | 舊「目前使用中」 | (2)(5) | 第 4 節 active Sheet SSOT | 多入口各自寫同一個鍵、無驗證；新 UI 收斂為單一 active 寫入點（⚙️ 明確操作）；儲存位置 J-5 |
| I-17 | `ui/tab3_portfolio.py` 內 `_t3_sheet_client`（服務帳戶優先、對該本 403／404 時退回個人 OAuth，探測結果快取於 `_t3_sa_can_open`） | 憑證選擇 | (5) | — | 個人 OAuth 成為方向後，服務帳戶與個人憑證如何並存（設定試算表、選股池仍走服務帳戶）屬 J-7 |
| I-18 | `ui/tab3_portfolio.py` 內 v19.302 註解（Streamlit Cloud 上 app 內 OAuth 導回 `*.streamlit.app` 被平台攔截、帳號錯亂） | 已知平台風險 | (5) | 第 B、D 節 | 舊 UI 因此改為服務帳戶優先；新 UI 走 OAuth 前須先確認此風險（J-10） |
| I-19 | `services/v2_tables/settings_store.py::service_account_status`、`sheet_title`；`repositories/settings_sheet_repository.py::load_sheet_title` | 服務帳戶有無設定、設定試算表標題 | (1) | 第 A 節試算表連線卡 | B 線現有，直接沿用 |
| I-20 | `services/v2_tables/exp_universe.py::load_pool_codes`（`oauth_client` 注入點）；`repositories/pool_repository.py::get_pool_store` | 選股池讀取可吃個人 OAuth client | (4) | 其他四頁讀 active 結果的接線參考 | `ui_v2/exp/source.py` 恆傳 `None`；B 線無取得登入者 client 的途徑 |
| I-21 | `repositories/policy_supplement_repository.py::policy_sheet_id`；`services/v2_tables/alo_holdings.py` | 現行 T6：持倉只讀 secret `POLICY_SHEET_ID` | (4)(5) | 第 4 節 active Sheet | 單一 active Sheet 已裁；J-4 已裁示（`DEC-2026-10-25-04`）：改讀 active Sheet 即 T6 變更方向已裁；實作仍受護欄 4 約束（J-11）、須先過 Implementation／Security Gate |
| I-22 | `services/v2_tables/masking.py::secret_values` | 遮蔽權杖與 OAuth 設定 | (1) | 第 0、A 節遮蔽 | B 線現有，沿用 |
| I-23 | `ui/helpers/portfolio/policy_admin_section.py` 列資料夾／列檔的錯誤分支 | 錯誤字串含 `insufficient` 或 `403` 時提示「OAuth token 缺 `drive.metadata.readonly` 權限，登出再登入」 | (2)(5) | 第 E 節 E-5a | 新 UI 加「授權範圍不足」狀態並與 E-5（無權限）分開；字串判斷需改結構化（J-9）；範圍本身屬 J-1 |
| I-24 | `st.session_state["active_policy_id"]` | 同一本試算表內選哪張保單（依總管轉述；讀碼只見 `ui/sidebar.py::render_sidebar` 登出時清除與 `ui/helpers/io/json_backup.py` 備份／還原，未查到讀取端） | (3)／不在 ⚙️ 射程 | — | 屬 💼（持倉事實與操作），不是 active Sheet；⚙️ 不擁有 |

**read／write 混在一起的 helper（記為 Implementation Gate 項目，本批不重構）**

| helper | 混在一起的情形 | 為什麼要記 |
|---|---|---|
| `ui/helpers/cloud_io.py` | 同一模組含讀回（`load_all_from_sheet`）與寫入（`dump_all_to_sheet`、`fix_and_shrink_v2_sheets`，後者會先 `copy_sheet_as_backup`） | 新 UI 若引用整個模組，第一階段唯讀難以由結構保證 |
| `repositories/policy/v2.py` | 同檔含讀（`list_user_sheets`、`get_sheet_title`、`load_all_policies_v2_with_error`）與寫／刪（`write_policy_v2`、`upsert_fund_in_policy`、`ensure_policy_worksheet`、`create_dashboard_sheet`、`rename_sheet`、`delete_policy_worksheet`、`delete_fund_in_policy`、`copy_sheet_as_backup`） | 同上；需決定唯讀介面怎麼隔離（例如只匯出讀函式的窄介面）—— 屬實作設計，不在本批 |
| `ui/helpers/io/oauth_state.py::_get_oauth_client` | 讀權杖的同時把續期後的權杖**寫回** `st.session_state` | 權杖保存方式（J-3）要一起設計 |
| `ui/helpers/portfolio/policy_admin_section.py` | 同一個面板內：挑帳本（改 active）、自動整本讀回、全部寫入、新增帳本、JSON 上下傳 | 舊 UI 畫面專用，不搬；新 UI 選擇與載入、讀與寫全部分開 |
| OAuth 授權範圍本身 | `spreadsheets` 一個範圍同時涵蓋讀與寫 | 唯讀要靠收窄範圍或結構隔離，屬 J-1 |

## J. 實作前須另裁的項目（Implementation／Security Gate；本批不處理、不拍板）

| # | 項目 | 為什麼要停 | 稽核等級 |
|---|---|---|---|
| J-1 | OAuth 授權範圍收窄（第一階段只需讀試算表、列清單、帳號 email）；`include_granted_scopes=true` 是否保留；既有已授予的寫入範圍如何處理 | 現行 scope 高於所需；改 scope ＝ 動 `infra/`（子法 1 §7.4.2 提案單） | 資安 2 組獨立稽核（`DEC-2026-10-16-05`） |
| J-2 | callback 安全取捨（session 遺失時是否放行 state 檢查）；OAuth client 設定只准來自部署 secrets（不搬頁面輸入 client secret） | 授權碼搶奪窗口；secret 處理 | 資安 2 組 |
| J-3 | 權杖存放與保存（只在本次 session，或跨重新整理保存）；登出是否向 Google 撤銷權杖（讀碼未見撤銷呼叫） | credential storage／token persistence 屬客戶明列禁改項 | 資安 2 組 |
| J-4 | **客戶已裁示（`DEC-2026-10-25-04`）：active Sheet ＝ 持倉／保單那一本；設定試算表與選股池維持各自既有部署／資料來源設定；其他頁只讀、不猜、不自動切換、不自動 fallback** | 已裁示；T6 變更方向已定，實作仍待 Gate（J-5、J-7、J-11） | 已確認 |
| J-5 | active Sheet 存在哪裡（session／設定試算表／其他）；若寫設定試算表，與第一階段唯讀的關係 | 資料身分（data identity）規則＋可能新增設定鍵（50／44 修正程序） | 至少 1 組獨立稽核 |
| J-6 | **客戶已裁示（`DEC-2026-10-25-04`）：新 B UI 第一階段全部唯讀，也包含現行 SET-4 類型的設定寫入**；呈現方式見 J-14 | 已裁示；落 44 走修正程序 | 已確認 |
| J-7 | 服務帳戶與個人 OAuth 並存規則：未登入時能否以服務帳戶驗證 URL／ID、讀部署那一本；部署 secret `POLICY_SHEET_ID` 是否保留為後備 | 牽動 T6「不退回 session」技術裁定與 BL-0381 (7)「不得自動改用其他 Sheet」 | 至少 1 組獨立稽核 |
| J-8 | Picker 列表的辨識資訊欄位（最後修改、擁有者等）與是否保留資料夾篩選 | 需新增 Drive API 欄位請求；不得新增資料源 | 依 UI 草稿核准；資料語意至少 1 組 |
| J-9 | 持倉／選股池／個人 OAuth 路徑的錯誤分類（403／404／認證失敗／格式）結構化 | 動 L1；分類前畫面一律「無法判定」 | 至少 1 組獨立稽核 |
| J-10 | Streamlit Cloud 上 app 內 OAuth 與平台登入相撞（I-18）、授權頁導回後 session 重建 | 已知事故；不先驗證可能「永遠登不進去」 | 實作組實測＋資安 2 組 |
| J-11 | `DEC-2026-10-17-03` 護欄 4（OAuth scope、Q10、T6、production write architecture）在實作批的具體放寬範圍 | 方向已裁，實作限制仍有效；放寬要有正式裁示 | 客戶裁示＋資安 2 組 |
| J-12 | ［重新讀取連線狀態］與 Q4 落點的 44 修正程序（`DEC-2026-10-17-07` (b-1)、(b-3)；G7） | 客戶已同意，落 44 須走修正程序 | 依 44 修正程序 |
| J-13 | 其他四頁「⬜ 尚未選定試算表」指回 ⚙️ 的呈現 | 各頁版面屬 UI 草稿先行；本檔只定 ⚙️ | 依各頁 UI 草稿 |
| J-14 | **客戶已裁示 (a)（`DEC-2026-10-25-04`，2026-10-26）：新 B UI 第一階段不出現 SET-4**：不顯示 SET-4 參數編輯塊、不顯示輸入欄、不顯示存檔按鈕、不出現任何暗示可修改的控制項；目前設定值維持既有唯讀方式呈現。現行舊頁面 SET-4 寫入本批不動，留待正式 implementation／舊 UI 退役批處理。| 原題與選項見 `DEC-2026-10-25-04`；推薦 (a) 為文件組擬、經客戶採納 | 客戶裁示（(a)） |

- 上列每一項**都不是本批的授權**；實作批開工前仍須客戶指派（`CLAUDE.md` §-1）並逐項過關。
- **J-14 採 (a) 的理由（文件組擬，經客戶採納；`DEC-2026-10-25-04`，2026-10-26）**：(1) 本檔第 5 節與 BL-0349 完成條件要求第一階段畫面不出現任何寫入字樣或寫入控制項，(b) 的鎖定輸入欄仍帶「可編輯」外觀，容易被讀成壞掉或半成品；(2) `SET-3` 已用唯讀表呈現同一批設定鍵的目前值與最後修改時間，(a) 不損失資訊；(3) 44 第五節「按鈕停用時不隱藏」有 2026-10-17 的前例（永遠按不了的按鈕不畫，`DEC-2026-10-17-03`），(a) 與該前例同向；(4) 44 的 SET-4 塊保留、只標第一階段新 B UI 不出現，塊數與判準行數不動，日後開放寫入時不必重建。**代價**：第一階段使用者在新 UI 改不了門檻，只能在舊 UI 或直接在試算表改；(a) 與「現有能力一項不刪」（第 K 節）的關係，已由客戶 J-6 裁示處理（SET-4 的寫入能力在新 B UI 第一階段不保留）。落 44 仍走修正程序（44 目前凍結，另開一輪）。

### J-INV｜Implementation／Security Gate 現況盤點（2026-10-26；讀碼基準 `0393d03d`，2026-10-26 的歷史量測，未對現行 main 重驗）

> **性質（先讀）**：本小節只盤點「現行程式 FACT」對照「SSOT 已裁到哪」，**不拍板、不授權實作、不新增任何裁示**（`DEC-2026-10-25-02` (6)、`DEC-2026-10-25-04`：production implementation 未授權；`DEC-2026-10-17-03` 護欄 4 的實作限制在 Gate 通過前仍有效）。FACT 欄一律用**檔案路徑＋符號名**（不寫行號）；讀碼基準 `0393d03d`（歷史量測，未對現行 main 重驗），未看畫面、未實測執行。
> **「能否由既有規則直接推進」欄的取值只有四種**，依據只引用本檔第 J 節、`DEC-2026-10-25-02`／`-04`、`DEC-2026-10-17-03`、`PROJECT_RULES.md` 第 4 節：「是（依據：…）」「否—資安 Stop Gate（J-x，需 2 組獨立稽核）」「待規則推導／協作助手判斷」「否—客戶裁示」。第 J 節沒有標資安 2 組、也沒有文件組推薦的項目，本表一律填「待規則推導／協作助手判斷」，**不替它們下結論**。**本表沒有任何一列填「是」**。
> **本盤點由文件組單組讀碼，未經第二組獨立驗證**（`CLAUDE.md` §-2 規則 6）；下列 FACT 皆可用各格所列符號名自行 `git grep` 重驗。

| # | 盤點項 | 現行程式 FACT（檔案路徑＋符號名，不寫行號） | SSOT 狀態（對應 J／DEC／BL） | 能否由既有規則直接推進 | 需要誰裁 |
|---|---|---|---|---|---|
| 1 | OAuth scopes | `infra/oauth.py::GOOGLE_OAUTH_SCOPES` 五項：`spreadsheets`、`drive.file`、`drive.metadata.readonly`、`openid`、`userinfo.email`；`build_authorize_url` 帶 `access_type=offline`、`prompt=select_account consent`、`include_granted_scopes=true` | J-1（收窄；`include_granted_scopes` 是否保留；既有已授予範圍如何處理）；`DEC-2026-10-25-02` (5)（現行 scope 高於所需，只標「實作時需 Security／Scope Decision Gate」）；護欄 4（`DEC-2026-10-17-03`）；BL-0392 | 否—資安 Stop Gate（J-1，需 2 組獨立稽核） | 65 J-1 標資安 2 組；改 scope 另需 J-11 護欄 4 的放寬裁示（客戶裁示＋資安 2 組） |
| 2 | callback／redirect | `ui/helpers/io/oauth_state.py::handle_oauth_callback`；state 存 `st.session_state["_oauth_state"]`（`get_login_state`／`infra/oauth.py::generate_state`）；`_should_reject_oauth_code` 只在本 session 有 expected 且與回傳 state 不符時拒絕，expected 為 `None`（session 於導回時遺失）一律放行（其 docstring 自述為 v19.305 可用性取捨）；`redirect_uri`／client 設定來自 `_resolve_oauth_cfg`：secrets `google_oauth`，缺則 `st.session_state["custom_oauth_cfg"]`（舊 UI in-app 設定；`ui/helpers/portfolio/policy_admin_section.py` 寫入，含 client secret）；非測試程式搜尋 `pkce`、`code_verifier`、`code_challenge` **0 命中** | J-2（session 遺失時是否放行 state 檢查；OAuth client 設定只准來自部署 secrets）；`DEC-2026-10-25-02` (6)（不得改 callback）；護欄 4 | 否—資安 Stop Gate（J-2，需 2 組獨立稽核） | 65 J-2 標資安 2 組 |
| 3 | credential storage | OAuth token 整包（access／refresh／id_token／`expires_at`）存 `st.session_state["gsheet_tokens"]`，email 存 `gsheet_email`；`ui/helpers/io/oauth_state.py::_get_oauth_client` 刷新後回寫同一 key；`ui_v2` 讀 `gsheet_tokens` 只用於遮蔽（`services/v2_tables/masking.py::MASKED_TOKEN_FIELDS`、各頁 `source.py::_secret_values`），`ui_v2` 沒有登入元件；服務帳戶憑證只來自 secret `google_service_account`。以 `refresh_token` 搜尋非測試程式，命中位置為 `infra/oauth.py`（取得、續期、組憑證）、`repositories/policy/_helpers.py`（docstring）、`services/v2_tables/masking.py`（遮蔽欄名），未見寫檔或寫 Sheet 的保存路徑（只以該字串範圍為限，不外推） | J-3（權杖存放）；`DEC-2026-10-25-02` (6)（不得改 credential storage、secrets、token persistence）；J-11 | 否—資安 Stop Gate（J-3，需 2 組獨立稽核） | 65 J-3 標資安 2 組 |
| 4 | token persistence | 權杖只在 session_state，程式內沒有跨 session 保存；`infra/oauth.py::ensure_fresh_tokens` 以 refresh_token 於過期前續期；Streamlit Cloud 整頁導向 Google 再導回會重建 session，`_should_reject_oauth_code` 的 docstring 記載過因此造成的無限登入迴圈事故；`infra/cache.py::_GLOBAL_REFRESH_KEEP_KEYS` 把 `gsheet_tokens`、`policy_sheet_id`、`active_policy_id` 列為全域重整時保留的 session key | J-3（「只在本次 session，或跨重新整理保存」）；J-10；`DEC-2026-10-25-02` (6) | 否—資安 Stop Gate（J-3，需 2 組獨立稽核） | 65 J-3 標資安 2 組 |
| 5 | revoke／logout | 舊 UI 登出：`ui/sidebar.py` 登出鈕只對 session_state 逐一 pop `gsheet_tokens`、`gsheet_email`、`_oauth_state`、`active_policy_id`；`policy_sheet_id` 不在其中。非測試程式搜尋 `revoke`（不分大小寫）**0 命中**（沒有任何向 Google 撤銷權杖的呼叫）；`ui_v2` 無登出元件 | J-3（登出是否向 Google 撤銷）；第 D 節 D-5（清除範圍）；CAP-SET-02；CAP-SET-10（`DEC-2026-10-25-04`：不新增清除 Active 的獨立操作，登出／切換帳號後依「未驗證／尚未選定」規則） | 否—資安 Stop Gate（J-3，需 2 組獨立稽核） | 65 J-3 標資安 2 組 |
| 6 | account switch | `build_authorize_url` 的 `prompt=select_account consent` 會強制出帳號選擇器；`handle_oauth_callback` 只在 session 尚無 `gsheet_tokens` 時換碼；舊 UI 沒有獨立「切換帳號」流程，等同登出再登入；`ui_v2` 無任何 OAuth 或切換元件 | `DEC-2026-10-25-02` (1)(2)（切換帳號是產品方向）；65 第 D 節流程；J 表沒有專屬一列，實作牽涉 J-1、J-2、J-3、J-10 | 待規則推導／協作助手判斷 | 本表不判；J 表無專屬稽核等級，是否分屬 J-1～J-3、J-10 各自的資安 2 組稽核，待協作助手判斷 |
| 7 | Active Sheet state storage | 非測試程式搜尋 `active_sheet` 無命中（`ui_v2` 沒有 Active Sheet 概念）；舊 UI 以 session_state 的 `policy_sheet_id`、`active_policy_id` 承載；`ui_v2` 持倉／保單只讀 secret `POLICY_SHEET_ID`（`repositories/policy_supplement_repository.py::policy_sheet_id`，檔頭明示不退回 session 的 `policy_sheet_id`） | J-5（存放處；若寫設定試算表與第一階段唯讀的關係）；J-4 已裁示（`DEC-2026-10-25-04`：Active ＝ 持倉／保單那一本；設定試算表與選股池維持各自既有設定）；T6 變更方向已裁、實作未授權；65 第 5 節 | 待規則推導／協作助手判斷 | 65 J-5 標至少 1 組獨立稽核（涉 data identity 與可能新增設定鍵）；無文件組推薦 |
| 8 | Sheet Picker metadata | `ui_v2` 沒有 Sheet Picker；舊 UI 的列清單在 `repositories/policy/v2.py`，以 Drive v3 `files` 請求，`fields` 只有 `nextPageToken,files(id,name)`，另有 `list_user_folders` 資料夾清單 | J-8（辨識欄位、資料夾篩選；需新增 Drive API 欄位請求，不得新增資料源）；第 E 節；65 第 L 節末句（個人 OAuth 列清單是否算新 production 來源路徑，隨 J-1／J-8 送 Gate） | 待規則推導／協作助手判斷 | 65 J-8 標「依 UI 草稿核准；資料語意至少 1 組」；是否新增資料源屬 `PROJECT_RULES.md` 第 4 節停下條件，由協作助手判斷 |
| 9 | error classification | 兩套結構化例外：`repositories/settings_sheet_repository.py::SettingsSheetError`、`repositories/policy_supplement_repository.py::PolicySupplementError`，`code` 皆為 `not_configured`／`no_service_account`／`header_mismatch`／`cooling`／`api`；上游失敗（權限、找不到、配額、網路）的 `code` 全落 `api`，僅另帶 `http_status`，`SettingsSheetError` 另有 `_hint_for` 對 404／403 給提示；`infra/gspread_retry.py::kind_for_gspread_error` 另有退避分類；選股池讀取（`services/v2_tables/exp_universe.py`）把例外一律收成讀取失敗。**這些都是服務帳戶路徑**，個人 OAuth 路徑尚不存在 | J-9（403／404／認證失敗／格式的結構化；分類前畫面一律「無法判定」）；第 G 節；CAP-GATE-10 | 待規則推導／協作助手判斷 | 65 J-9 標至少 1 組獨立稽核（動 L1）；無文件組推薦 |
| 10 | Streamlit Cloud 登入碰撞 | 非測試程式搜尋 `st.login`、`st.user` **0 命中**（程式內沒有使用平台登入）；碰撞的唯一程式內證據是 `_should_reject_oauth_code` docstring 自述的 v19.305 事故（導回後 session 重置、state 遺失 → 無限迴圈）；`ui_v2` 沒有 OAuth 元件，故新 UI 路徑尚無可實測對象 | J-10（I-18；授權頁導回後 session 重建）；`DEC-2026-10-25-02` (6) | 否—資安 Stop Gate（J-10，需 2 組獨立稽核） | 65 J-10 標「實作組實測＋資安 2 組」 |
| 11 | service account 與 personal OAuth coexistence／fallback | `ui_v2` 全部走服務帳戶：`settings_sheet_repository`／`policy_supplement_repository` 取 secret `google_service_account`；選股池 `ui_v2/exp/source.py` 呼叫 `exp_universe.load_pool_codes(values, oauth_client=None)`（註解明示登入者 client 取得函式住在舊樹 `ui/`，ui_v2 不得 import）。L1 `repositories/pool_repository.py::get_pool_store` 本身已支援「服務帳戶缺 → 注入的使用者 OAuth」，舊 UI 的 `ui/helpers/fund_grp_health/switch_advisor_section.py::_pool_oauth_client` 會注入。選股池另有寫死預設 `_POOL_SHEET_ID_DEFAULT`（secret `POOL_SHEET_ID` 可覆蓋）；設定試算表讀 `SETTINGS_SHEET_ID`，無預設值 | J-7（未登入時能否以服務帳戶驗證 URL／ID、讀部署那一本；`POLICY_SHEET_ID` 是否保留為後備）；J-4（設定試算表與選股池維持各自既有設定；其他頁不自動 fallback 到其他 Sheet）；BL-0381 (7) | 待規則推導／協作助手判斷 | 65 J-7 標至少 1 組獨立稽核（牽動 T6「不退回 session」技術裁定）；無文件組推薦；`DEC-2026-10-25-04` 的「不自動 fallback」與 J-7 的「部署 secret 作後備」如何並讀，本表不判 |
| 12 | 其他頁未選 Active Sheet 時導向 Settings | `ui_v2` 沒有 Active Sheet 概念，故沒有針對「未選定」的導向；現況是四頁（市場、持倉、配置、標的探索）頁首通用的「前往設定與診斷」（`ui_v2/health_view.py::render_settings_link`）：預覽入口傳入 `settings_page` 時為 `st.page_link`，單頁入口只寫一行說明（`health.SETTINGS_ELSEWHERE_TEXT`）；持倉讀不到保單試算表時，文案是「未設定保單試算表 ID（POLICY_SHEET_ID），不讀取」，畫面再由 `ui_v2/health.py::relabel_unconfigured` 改寫成「尚未設定：<哪一項>」（alo、exp 頁呼叫處；hld 頁有同樣註解） | J-13（「⬜ 尚未選定試算表」指回 ⚙️ 的呈現；各頁版面屬 UI 草稿先行）；`DEC-2026-10-25-04` (1)（其他頁不放 Sheet selector）；CAP-GATE-02 | 待規則推導／協作助手判斷 | 65 J-13 標「依各頁 UI 草稿」；無文件組推薦 |
| 13 | 舊 SET-4 寫入退役時點 | 現行寫入出口：`ui_v2/set/source.py::save_setting` → `services/v2_tables/settings_store.py::save_setting_for_page` → `repositories/settings_sheet_repository.py` 追加 `user_setting_log`（與 mkt、hld、alo、exp 四頁各自的 `source.py::save_setting` 同一出口）；程式與文件**都沒有**退役時點 | `DEC-2026-10-25-04` 影響範圍（「現行 ui_v2 的 SET-4 寫入行為本批不動」，何時改唯讀屬 J-14 與實作批）；J-14 與 `DEC-2026-10-25-04` 2026-10-26 裁示（客戶裁示 (a)；現行舊頁面 SET-4 寫入本批不動，留待正式 implementation／舊 UI 退役批）；J-6 | 否—客戶裁示 | 客戶：退役批的時點與是否開批，文件未定；該批須另經客戶指派（`CLAUDE.md` §-1）；若退役涉及 production write architecture，另見 J-11 |
| 14 | 第一階段所有 write path 是否關閉 | **現況未關閉**：`ui_v2` 五頁（mkt、hld、alo、exp、set）皆有 `save_setting` 入口；`services/v2_tables/settings_store.py` 的 `save_setting_for_page`、`refetch_market_indicator`、`refetch_nav` 經 `repositories/settings_sheet_repository.py` 對設定試算表的 `user_setting_log`、`fetch_log`、`fetch_log_open`、`market_indicator` 四個分頁做 `append_rows`、`add_worksheet`（標頭零列時寫標頭）。保單（`policy_supplement_repository` 檔頭「本檔只讀，不寫」）與選股池（`exp_universe` 只呼叫 `list_pool`）在 `ui_v2` 路徑只讀。以 `append_rows`、`add_worksheet` 搜尋 `ui_v2`、`services/v2_tables`，兩處皆無命中（寫入只在 L1 `settings_sheet_repository`）。舊 UI（`ui/`）另有持倉、選股池等寫入，本表未盤點 | J-6（`DEC-2026-10-25-04`：新 B UI 第一階段全部唯讀，含 SET-4 類型）；J-14；`DEC-2026-10-25-02` (5)；J-11（護欄 4 含 production write architecture） | 否—客戶裁示 | 客戶：J-11 護欄 4 在實作批的放寬範圍（客戶裁示＋資安 2 組）；唯讀化的**方向**已由 J-6 裁示，但尚未在程式實作（見下「J-INV.2」） |

#### J-INV.1 SSOT 內未解的字面衝突

- **`SET-5`「重新取數」與 `DEC-2026-10-25-04`「第一階段全部唯讀、不寫任何 Google Sheet」是否衝突，沒有任何文件裁示。** 兩邊字面：(1) 本檔第 K 節 `SET-5` 列判「**保留**」，另加［重新讀取連線狀態］一顆（Q3）；現行 `SET-5` 取數後會寫 `market_indicator`、`fetch_log`、`fetch_log_open`（`services/v2_tables/settings_store.py::refetch_market_indicator`、`refetch_nav`，見上表第 14 列）。(2) `DEC-2026-10-25-04` (3) 與 J-6：新 B UI 第一階段「不得經新 B UI 寫入設定試算表、持倉／保單試算表、選股池或任何 Google Sheet 資料」，且「與現行 44／50／其他 SSOT 衝突者依正式修正程序處理，不可偷留例外」。
- 兩者是否衝突取決於「`fetch_log`／`market_indicator` 的取數紀錄寫入算不算 Google Sheet 資料寫入」與「`SET-5` 保留是否含其寫入副作用」，**文件沒有任何一處裁示**；J-14 的客戶裁示只處理 `SET-4`，沒有提到 `SET-5` 的寫入。依 `PROJECT_RULES.md` 第 4 節（多個合理方案且結果具有產品意義），本檔不自行判定，標「**客戶裁示**」。
- `DEC-2026-10-25-04` (3) 原文：「若與現行 44／50／其他 SSOT 衝突，依正式修正程序處理，不可偷留例外」。
- 上一點是文件組盤點，不是結論：不得被引用為「`SET-5` 可以保留寫入」或「`SET-5` 必須改唯讀」任一方向的依據。

#### J-INV.2 現況與 J-6 的落差

- **J-6 的唯讀化尚未在程式實作。** 現行 `ui_v2` 五頁都有設定寫入（`save_setting` 追加 `user_setting_log`），設定頁另有取數後的 `market_indicator`／`fetch_log`／`fetch_log_open` 寫入（見上表第 13、14 列）；`DEC-2026-10-25-04` 的客戶裁示針對**新 B UI 第一階段**，而現行頁面就是舊 UI／現行頁面，本批依該筆影響範圍與 J-14 的 2026-10-26 裁示「**現行舊頁面 SET-4 寫入本批不動**」。
- **何時退役沒有時點。** `DEC-2026-10-25-04` 影響範圍寫「何時改成唯讀屬 J-14 與實作批」；J-14 的 2026-10-26 裁示寫成「留待正式 implementation／舊 UI 退役批處理」；兩處都**沒有日期、批次編號或觸發條件**。在該批被客戶指派前，現行寫入行為與「新 B UI 第一階段全部唯讀」的裁示會**同時存在於 main**；本檔不把它讀成矛盾（裁示對象是新 UI），也不把它讀成已解決。
- 護欄 4（`DEC-2026-10-17-03`）的實作限制未解除：不授權改 OAuth scope、Q10、T6 或 production write architecture。

## K. Old → New 八塊對照（現有能力一項不刪；客戶已同意方案 1）

| 現行 | 現在位置 | 新位置 | 處置 |
|---|---|---|---|
| `SET-0` 可信度結論燈 | ① | 第一層連線狀態卡「資料」一行 | **保留**（判定與字樣不動，只換位置） |
| `SET-0` 燈旁導覽（G7；44 第七節第三小節之八其二 (b-1)） | ① | 第一層最後一行［看原因］ | **合併**（照舊只捲動）；落點由 `SET-5` 改到第二層「需要處理的項目」—— **客戶已同意（Q4）**，落 44 走修正程序（J-12） |
| `TEXT_LAMP_NOTE`（總表不計入本燈） | ① 燈下 | 第二層「資料新鮮度」卡內、總表上方 | **保留**（移位；字樣不動） |
| `SET-1` 資料新鮮度卡 | ② | 第二層關鍵數字「資料新鮮度」卡（全表原樣）；超過上限的列進「需要處理的項目」 | **保留** |
| 各頁資料狀態總表（`SET-8`） | ② | 第二層「資料新鮮度」卡內（原樣，非塊） | **保留** |
| ③需要注意 | ③ | 第二層「需要處理的項目」 | **合併**（來源列不變，另加 Google／試算表失敗列） |
| ④ 小標「操作」 | ④ | 第二層「操作」 | **保留**（護欄 6） |
| ④ 小標「證據／來源」 | ④ | 第三層標題「證據／來源」 | **保留**（護欄 6） |
| `SET-3` 規則參數卡 | ④操作 | 第二層「操作」；卡頭「設定試算表：‹名稱›」移到「試算表連線」 | **保留＋拆出一行** |
| `SET-4` 參數編輯 | ④操作 | 第二層「操作」 | **新 B UI 第一階段唯讀、不得寫入，且不出現 SET-4**（J-6、J-14 已裁示，`DEC-2026-10-25-04`，2026-10-26；決策者：客戶）；**現行頁面的 SET-4 本批不動** |
| `SET-5` 重新取數 | ④操作 | 第二層「操作」 | **保留**；另加［重新讀取連線狀態］一顆（Q3，客戶已同意） |
| `SET-2` 來源健康卡 | ④證據／來源 | 第三層 | **移入第三層**（原樣） |
| `SET-6` 取數紀錄 | ④證據／來源 | 第三層 | **移入第三層**（原樣） |
| `SET-7` 欄位對照表 | ④證據／來源 | 第三層 | **移入第三層**（原樣；位置另依 61 待裁示 (5)） |
| 進階診斷（原始訊息） | ④ 之後 | 第三層 | **移入第三層**（原樣，另收 Google／試算表原文） |
| 載入失敗整頁錯誤畫面（`health_view.render_load_failure`）＋其下進階診斷 | 整頁 | 整頁（照舊，不拆三層） | **保留**（原樣） |
| 頁尾指路句 | 頁尾 | 頁尾 | **保留** |
| （新）Google 個人帳號狀態／登入／登出／切換帳號 | — | 第一層只顯示狀態；操作在第二層 Google 帳號卡（客戶 2026-10-25 UX 細化裁示第 11 點） | 方向已裁（`DEC-2026-10-25-02`）；實作待第 J 節 |
| （新）Sheet Picker／URL／ID 入口／active Sheet | — | 第一層摘要＋第二層試算表連線 | 方向已裁；實作待第 J 節 |
| （新）三本試算表名稱與狀態 | — | 第二層試算表連線（設定、選股池；active 另列） | 新增；設定試算表名稱 B 線現有 |
| （新）重新讀取連線狀態 | — | 第二層試算表連線 | 客戶已同意（Q3）；落 44 走修正程序 |
| （新）新建帳本 | — | 不畫 | 第一階段唯讀不提供；另待 CAP-GATE-03 |
| 刪除試算表／分頁／資料（CAP-SET-11） | — | 一行「不提供（待 CAP-GATE-03）」 | **不提供** |

### K.1 CAP-SET-01～13 位置索引（本版）

| CAP | 位置 | 狀態 |
|---|---|---|
| CAP-SET-01 Google 登入 | 只在第二層 Google 帳號卡；第一層只顯示狀態與文字指引（客戶 2026-10-25 UX 細化裁示第 11 點） | 方向已裁；實作待 J-1～J-3、J-10 |
| CAP-SET-02 Google 登出 | 第二層 Google 帳號卡［登出］ | 方向已裁；清除範圍見第 D 節 D-5 |
| CAP-SET-03 帳號狀態 | 第一層 Google 列＋第二層 Google 帳號卡；服務帳戶另列 | 方向已裁 |
| CAP-SET-04 網址／ID 輸入 | 第二層試算表連線「已經知道試算表網址？」（第 F 節） | 方向已裁（次要入口）；J-7 |
| CAP-SET-05 可存取清單 | 第二層 Picker（第 E 節） | 方向已裁；J-1、J-8 |
| CAP-SET-06 選擇 | 下拉選中（Pending）→［使用這一本］→ 驗證成功才切換 | 方向已裁 |
| CAP-SET-07 綁定＋顯示 | 「設為目前使用中」＝ active Sheet；第一層與第二層顯示名稱＋［在 Google 開啟］ | 方向已裁；儲存 J-5 |
| CAP-SET-08 切換 | 同 CAP-SET-06（選另一本）；切換帳號見第 D 節 | 方向已裁 |
| CAP-SET-09 新增／新建 | 不畫（一次只有一個 active；新建屬寫入） | 第一階段不提供；CAP-GATE-03 |
| CAP-SET-10 解除 | 不另設按鈕：登出／切換帳號使 active 變「未驗證」或「尚未選定」 | **客戶已裁示（`DEC-2026-10-25-04`）：不新增「清除目前使用中」按鈕，不提供獨立清除 Active 的操作，登出／切換帳號後依既定「未驗證／尚未選定」規則處理，不得新增多餘按鈕或額外狀態路徑** |
| CAP-SET-11 刪除 | 一行「不提供」 | CAP-GATE-03 |
| CAP-SET-12 重新載入 | ［重新讀取連線狀態］（唯一入口） | 客戶已同意（Q3）；J-12 |
| CAP-SET-13 連線／權限／同步／新鮮度／重試狀態 | 第一層摘要；第二層各卡；第三層原文 | 診斷深度 CAP-GATE-10 |

### K.2 第一層怎麼比現況精簡（回應 BL-0391／BL-0408、CAP-GATE-10）

- **現況第一屏**（讀碼推得，未看畫面）：①結論燈＋燈說明句＋導覽、②三列新鮮度表＋上限句、各頁資料狀態總表（四列＋明細選單＋明細表）、③需要注意清單 —— 三段、兩張表、一個選單。
- **新版第一層**：一張卡、四項內容、只兩顆附著在狀態上的按鈕（在 Google 開啟、看原因），其餘操作在第二層（客戶 2026-10-25 UX 細化裁示第 11 點）；不出現任何表格、選單、來源層級、鍵名或取數紀錄。
- **做法是「下沉」不是「刪除」**：表格整張移到第二層卡內（沒有待處理項目時預設收起，Q2），工程資訊整批移到第三層。診斷要多深仍是 CAP-GATE-10／BL-0408 的客戶題，本 Wireframe 的立場是「現有診斷留著、放第三層、預設收合」。

## L. 版面方案 1、44 第二節偏離、護欄 6、Q1～Q4（客戶已同意）

- **方案 1（三層漸進揭露）**：客戶 2026-10-25 已同意。**偏離 44 第二節五頁共用規範的地方**（客戶同意方案 1 即同意這些偏離，落 44 時須重寫設定頁層表並走 44 修正程序）：四段式（①②③④）改成三層；③ 併入第二層；② 在沒有待處理項目時預設收起（44 現行初次展開是結論燈＋層 2 核心卡）；Picker 與 URL／ID 輸入放在層 2 卡內（44 層 3 才放輸入）；44 第二節層 1 只放一枚結論燈，方案 1 把它擴成連線狀態卡（`SET-0` 加上 Google／試算表摘要與必要按鈕），會改到 `SET-0` 的塊規則 —— **設定頁會和其他四頁結構不同**。
- **護欄 6（`DEC-2026-10-17-03`）在方案 1 的落地**：「操作」（重新取數、規則參數、參數編輯）留在第二層並保留「操作」小標；「證據／來源」整個成為第三層並以「證據／來源」為標題 —— 兩者不混在同一區。唯一例外是 Picker／URL／ID 入口放在「試算表連線」卡（層 2），屬「操作」性質卻不在「操作」小標下，隨方案 1 經客戶同意。

| # | 題目 | 客戶 2026-10-25 裁示 |
|---|---|---|
| Q1 | 試算表名稱旁放［在 Google 開啟］ | **保留** |
| Q2 | 第二層「關鍵數字」在沒有待處理項目時預設收起、有項目時展開 | **可** |
| Q3 | 「試算表連線」卡多一顆［重新讀取連線狀態］ | **只增加這一顆**，不得增加其他重複 Refresh（牴觸 `SET-5` 唯一入口，落 44 走修正程序） |
| Q4 | 第一層［看原因］落點改為第二層「需要處理的項目」 | **可**；只捲動，不取數、不改資料 |

**已自行判定、不送客戶的事項（處理方式寫明）**
- 第一層「資料」一行照印現行結論燈句：判定與字樣不動，只換位置，屬內部自決。
- 第二層六張卡算不算塊：依 44 第二節，關鍵數字 3 張＋操作 3 張即層 2／層 3 各 3 塊，全頁 10 塊在上限內；「需要處理的項目」對應 ③、不是塊；Picker 與 URL／ID 入口是卡內展開區、不是塊。
- 「持倉／選股池讀名稱算不算新資料來源」的判定：不算（同一 Google Sheets API、只讀既有試算表標題）；個人 OAuth 路徑的列清單（Drive API）是否算新 production 來源路徑，隨 J-1／J-8 一併送 Security Gate，本檔不自行判定。

## M. 本檔沒查證的部分

1. 未起 Streamlit、未看畫面、未打 Google API、未跑 UI；第 3 節與第 I 節為 `3075e313` 讀碼（檔案路徑＋符號名），不是實測；「現行 B 版沒有個人帳號狀態」「讀碼未見其他權杖持久化」「讀碼未見撤銷呼叫」等否定句不宣稱窮舉。
2. 第 B 節五種登入前狀態的「判斷依據」是對舊 UI 邏輯的對應，新 UI 實作時能否逐一分辨（尤其 B-3 的取消／被拒／換取失敗、B-5）未驗。
3. `include_granted_scopes=true` 對已授予寫入範圍的實際影響、`prompt=select_account` 在 Streamlit Cloud 上的實際行為、v19.302 平台登入相撞是否仍會發生，皆未實測（J-1、J-10）。
4. 舊 UI 登出清除範圍（第 D 節 D-5）只讀了 `ui/sidebar.py::render_sidebar` 的登出鈕；是否還有其他登出路徑未全 repo 查。
5. 寫入路徑表（第 5 節）列的是本組讀到的舊 UI／底層寫入函式，**不宣稱窮舉**。
6. 「active Sheet 指持倉那一本」（J-4）、「唯讀涵蓋 `SET-4` 類型」（J-6）已由客戶正式裁示（`DEC-2026-10-25-04`）；其餘標「文件組讀法」者仍非客戶原話。
7. 客戶 2026-10-25 裁示經總管派工單轉達，repo 內無逐字存檔；文件組未見客戶對話本身。
8. `docs/v2/44_fund_ui_ssot.md` 本批未逐行讀；設定頁層表與最終字樣以 44 為準。
9. 本版由文件組單組改寫，尚未經獨立稽核。
10. UX 細化（下拉、Pending／Active、［使用這一本］、［在 Google 開啟］只指 active）與 Preview `docs/v2/prototype/ui_prototype_set_oauth.html` 由架構與前端組單組產出；Preview 只在本機無頭瀏覽器以 390 與 1366 寬實跑（第一層只放狀態的版本只重拍 390），未經客戶實機、未經獨立稽核；Preview 的驗證三步、失敗分類與搜尋全是假資料模擬，不代表 Google API 實際能分出這些狀態（J-9）。
11. `DEC-2026-10-25-04`（J-4、J-6、CAP-SET-10 與 Wireframe／Preview 方向核准）：客戶裁示經總管派工單轉達，repo 內無逐字存檔，文件組未見客戶對話本身；J-14 已由客戶裁示 (a)（`DEC-2026-10-25-04`，2026-10-26）；「現行頁面的 SET-4 本批不動」為文件組讀法；Preview `docs/v2/prototype/ui_prototype_set_oauth.html` 本批未改、未重新檢查其與本裁示是否衝突；本段由文件組單組寫成，未經第二組驗證。

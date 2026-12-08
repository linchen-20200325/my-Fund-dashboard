# 55｜B 線五頁預覽驗收前置與已知限制

> 本檔的頁面描述是當時規格；現行產品頁集合以 `docs/design/new_ui2_current_target_r06_2026_12_07.md` §2 為準（市場／標的／持有／我的／資料與設定；無獨立 AI 頁）；某 DEC 是否被逐筆取代一律標 NV（未驗證）。本檔的頁名與分頁（市場總覽、持倉體檢、標的探索、資產配置、設定與診斷）為當時規格。

> 適用範圍：B 線＝`ui_v2` B 線預覽（依 `DEC-2026-11-02-06`，`ui_v2` 為 maintenance-only／rollback candidate；≠ `PROJECT_RULES.md` 第 13.6 節的 `app.py` `[新]` 並行預覽頁）。**本 SOP 與其中的預覽網址只適用 B 線（`ui_v2/app_preview.py`），不適用 `ui_v3` Preview 驗收**；`ui_v3` 的入口是 `ui_v3/app_preview.py`，其 production-like Cloud URL／部署 SHA／Cloud 像素驗收的登記狀態，本檔 NV（未驗證），不得以本檔或 B 線網址代替。

> 本文件給客戶在驗收 B 線五頁預覽（`ui_v2/app_preview.py`）之前讀。它只整理 repo 內已經存在的事實，**不是新規格、不構成動工授權**（`CLAUDE.md` §-1）。
> 對照基準：main `629d08a`（#971 的 merge commit）與 main `498d971`（#976 的 merge commit，含 #975、#976 的行為）；兩者皆為 main 祖先（GitHub compare）。本檔現況描述以該 SHA 為準，未對現行 main 重驗（NV）；程式之後若再改動，以當時的程式為準。

## §00 性質與寫法

- **性質**：純文件、C 級（`docs/handover_2026_09_26_latest.md` §0.6）。由品管與文件組依派工整理，未經獨立稽核。
- **出處標示**：每一條限制附出處（檔案路徑或交接本節次）。本組在 repo 內查不到依據的，就地標「未查證」。
- **待裁示事項**：本檔只把它寫成「待裁示」，不寫成已定。
- **用語**：依交接本第 7 節〈客戶 2026-10-05 接手訊息：禁詞〉。
- **依據範圍**：客戶 2026-10-16 十點裁示已全部合併（#974、#975、#976）。本檔反映 #975（資產配置）、#976（持倉體檢）的行為；依據為讀程式與交接本〈第六十四次更新〉，本組沒有實跑預覽畫面。

## §1 在 Streamlit Cloud 建預覽 app

1. 在 Streamlit Cloud 新增一個 app，指向本 repo，主程式檔填 **`ui_v2/app_preview.py`**。
   - ⚠️ Streamlit Cloud 介面上的按鈕名稱與步驟，本組沒有實際操作，未查證；以當時的介面為準。
   - 本預覽**不是正式入口**：正式站仍是 `app.py`，不改它（`ui_v2/app_preview.py` 檔頭；交接本〈第五十三次更新〉）。
2. 套件依 repo 根目錄的 `requirements.txt`（其中 streamlit 的宣告，2026-10-16 讀到的是 `>=1.59.1,<1.60.0`；此值會漂移，驗收時請現場讀該檔）。Streamlit Cloud 選用的 Python 版本，本組未查證。
3. 在該 app 的 Secrets 填下一節列的設定。
4. 開啟後側欄有五頁，順序為：市場總覽 → 持倉體檢 → 標的探索 → 資產配置 → 設定與診斷（`ui_v2/app_preview.py::PAGES`）。

## §1a 部署行為與實機驗收前置：先 Reboot（2026-10-19，`DEC-2026-10-19-03`）

**部署行為**（兩組獨立重現，結論一致）：Streamlit Cloud 收到 push 時，若 `requirements.txt` 沒變，只換檔案、不重啟程序。主腳本 `ui_v2/app_preview.py` 每次 rerun 都從磁碟重讀（新版），但已 import 的模組（例 `ui_v2.mkt.source`）留在 `sys.modules`（舊版）。新主腳本配舊模組就會出錯。實例：`mask_error` 由 commit `c9c9f3a8`（2026-10-17）同時加進主腳本與 `ui_v2/mkt/source.py`，部署端在 `page_mkt` 丟出 `AttributeError: module 'ui_v2.mkt.source' has no attribute 'mask_error'`；從乾淨程序啟動 `0337abca` 正常。「客戶的 App 從 10-17 以前就沒重啟過」是判讀，不是查證結果。

**CI 為什麼抓不到**：測試每次都在新程序裡、同一份 checkout 一次 import 完，結構上碰不到部署端「新主腳本配舊模組」的狀態。

**驗收 SOP（客戶 2026-10-19 裁示，決策者：客戶）**：

1. 合併涉及 B 線預覽入口或其載入模組的變更後，BL-0250 實機驗收前先 Reboot 預覽 App（Streamlit Cloud 的 Reboot app）。
2. Reboot 後的實機結果才算驗收證據。
3. 不把部署端的舊模組殘留誤判為目前 main 的程式錯誤。
4. Reboot 後若仍重現錯誤，立即視為真正的 blocker，重新追查。

不採的做法：不新增 `sys.modules`／`importlib` 自我修復，不放寬既有守衛，不改資料層、投資語意或其他功能（同一裁示）。

## §2 需要的密鑰（照 `ui_v2/app_preview.py` 檔頭實際列的）

| 鍵 | 必填 | 用途（依檔頭原文整理） |
|---|---|---|
| `SETTINGS_SHEET_ID` | 是 | 設定試算表。持倉體檢、資產配置、設定與診斷讀 `user_setting`；設定與診斷另讀 `fetch_log`、`market_indicator`；資產配置讀 `market_indicator`。存檔與「重新取數」寫回這一本。沒有預設值。 |
| `POLICY_SHEET_ID` | 是 | 保單試算表。持倉體檢、資產配置讀持倉與保單。本預覽只讀。沒有預設值。 |
| `google_service_account` | 是 | 服務帳戶憑證（TOML 表格或 JSON 字串）。上面兩本試算表都只走服務帳戶；設定試算表會被寫入，該帳戶要有**編輯權**。 |
| `FRED_API_KEY` | 市場總覽要用 | 市場總覽的高收益信用利差、期限利差、聯邦基金利率三鍵取自 FRED；沒設時那三鍵照實顯示「取數失敗：未設定 FRED_API_KEY」。 |
| `POOL_SHEET_ID` | 選填 | 選股池試算表；不設則用 `repositories/pool_repository.py` 內建的那一本。標的探索的母體只讀這一本。 |
| `PROXY_URL`（或 `[proxy]` 區段） | 選填 | `infra/proxy.py` 的 NAS 代理。市場總覽（Yahoo）與持倉體檢的淨值（MoneyDJ）經它取數；不設就直連，雲端 IP 被擋時該頁照實顯示取數失敗。 |

- 本機測試時放 `.streamlit/secrets.toml`；沒有 `st.secrets` 時，`infra.config.get_secret` 退讀同名環境變數（`ui_v2/app_preview.py` 檔頭）。
- 預覽的「存檔」會寫入的頁為五頁：市場總覽、持倉體檢、標的探索、資產配置、設定與診斷（市場總覽與標的探索見 `ui_v2/mkt/page.py::render`、`ui_v2/exp/page.py::render` 的 `save_live` 說明；持倉體檢見 `ui_v2/app_preview.py` 檔頭五頁表）。驗收時請以五頁會寫入來理解。檔頭 `SETTINGS_SHEET_ID` 那一句的寫入頁清單仍未列持倉體檢，只差程式註解，已登記於交接本〈登記待辦〉第六十五次更新。

## §3 各試算表需要的分頁

**設定試算表**（`repositories/settings_sheet_repository.py` 的 `TAB_*` 常數）：

| 分頁名 | 誰讀／誰寫 |
|---|---|
| `user_setting_log` | 各頁已存設定的讀取來源；存檔時追加一列 |
| `market_indicator` | 市場總覽的落地值；設定與診斷、資產配置讀；「重新取數」寫入 |
| `fetch_log` | 設定與診斷讀取取數紀錄；「重新取數」寫入 |
| `fetch_log_open` | 同上（未結束的取數紀錄） |

- 分頁不存在時，第一次寫入會自動建立並寫一次標頭；已有資料但標頭與規格不符時**停下不改寫**，畫面照實顯示失敗（`repositories/settings_sheet_repository.py::_worksheet_for_append`、`_check_header`）。
- 讀取時分頁不存在的畫面表現，本組沒有逐頁查證。

**保單試算表**（`repositories/policy_supplement_repository.py`）：

- `_持倉補充`、`_保單資料` 兩個補充分頁（`TAB_HOLDING_SUPPLEMENT`、`TAB_POLICY_PROFILE`）。
- 各保單分頁：名稱不以 `_` 開頭、且不是 `Policies` 的分頁，會被當成保單分頁逐一讀（`_list_policy_tabs`）。

**選股池試算表**：分頁 `_fund_pool`，標的探索只讀它的**代碼欄**（`repositories/pool_repository.py::_WS_POOL`；`ui_v2/app_preview.py` 檔頭）。沒有服務帳戶時不讀本機暫存檔，畫面寫「選股池未設定雲端來源」。

## §4 ⚠️ 預覽會真的寫入設定試算表

- 預覽的「存檔」（市場總覽、持倉體檢、標的探索、資產配置、設定與診斷）與設定與診斷的「重新取數」，**會真的寫進 `SETTINGS_SHEET_ID` 指的那一本**（`ui_v2/app_preview.py` 檔頭；各頁 `render` 的 `save_live`／`refetch_live` 說明）。
- 寫入是在 `user_setting_log` 等分頁**追加列**，不會刪列；但追加後，該鍵在畫面上就以新值為準。
- 持倉體檢（#976 起）：正式模式的「套用」停用，原因寫「正式結果只讀已存設定：請按「存檔」，下一次重新載入時生效」；要讓區間或門檻生效須按「存檔」，存檔成功後緊接的那一次重新載入就以新值計算（`ui_v2/hld/live.py::APPLY_DISABLED_REASON`；交接本〈第六十四次更新〉一之 1）。驗收時同樣先確認設定試算表是複本。
- **客戶 2026-10-16 裁示第 1 點：驗收期間 `SETTINGS_SHEET_ID` 指向複本 —— 是**（決策者：客戶；逐點見交接本第 5 節〈已裁示（2026-10-16）〉）。驗收時先看設定與診斷頁標題「設定試算表：{title}」（`ui_v2/set/live.py` 的 `TEXT_TITLE`），確認那一本是複本再按存檔或重新取數。

## §5 390px 手機驗收要看的點

以 CSS 寬 390 的手機畫面逐頁看：

1. **首屏**：不用往下捲，就看得到該頁的 Data Health 燈（各頁 `*-0`：MKT-0、HLD-0、EXP-0、ALO-0、SET-0）與該頁的核心資訊。
2. **核心區不靠水平捲動**：整頁不得左右捲；寬表只能在自己的框裡左右捲（`docs/v2/44_fund_ui_ssot.md` 2.1「任何一段都不出現橫向捲動」）。
3. **閱讀順序**：結論 → 證據 → 細節（層 1 → 層 2 → 層 3 → 層 4，`44` 2.1 堆疊順序）。
4. **展開深度不超過兩層**：要看到一個細節，點開的層數 ≤2。

**2026-10-16 機器煙霧測試的結果**（`tests/ui_v2/test_live_390_page.py`，Chromium、390×844、正式模式、替身資料、不打網路；只驗下列三件事，**不代替人工驗收**）：

| 頁 | 渲染無例外 | Data Health 燈在首屏 | 整頁不水平捲動 |
|---|---|---|---|
| 市場總覽 | 通過 | 通過 | 通過 |
| 持倉體檢 | 通過 | 通過 | 通過（HLD-6／HLD-7／HLD-8 展開後的寬表在框內捲動） |
| 標的探索 | 通過 | 通過 | 通過（EXP-2 候選表預設就在框內捲動，見 §6 第 8 條；客戶 2026-10-16 裁示第 10 點：先接受，Phase 3 實機看後再決定） |
| 資產配置 | 通過 | 通過 | 通過 |
| 設定與診斷 | 通過 | 通過 | 通過 |

- 機器測試沒有驗：首屏的「核心資訊」是否辨識得出、閱讀順序、展開深度、文字是否讀得懂 —— 這些要客戶人工看。
- 測試用的是替身資料，真實資料下的版面本組未查證。

## §6 已知限制（附出處）

1. **MKT-2 景氣位置卡：領先指標、同時指標恆為來源缺**。國發會景氣指標來源不給公布日，第一階段顯示資料未備。
   出處：`services/v2_tables/market_indicator.py::INDICATOR_SPECS` 的 `leading_index`、`coincident_index`（`phase1` 為 `pending`，原因 `_PENDING_NDC`）。
2. **MKT-3：匯率閘門關閉，資料未備**。美元兌新臺幣的觀測日切日規則待以真實資料驗證，閘門未開前不取數、不寫列。
   出處：`services/v2_tables/market_indicator.py` 的 `FX_OBS_DATE_RULE_VERIFIED = False` 與 `fx_twd_per_usd` 的 `pending_reason`。
3. **資產配置：市值基準下，非新臺幣計價的類別資料未備**。同一個匯率閘門（第 2 條）也管非美元匯率；閘門未開時 ALO-2 那一格寫「⬜ 資料未備：缺換算匯率 <鍵>」（帶鍵名，美元為 `fx_twd_per_usd`）；ALO-4 寫「⬜ 資料未備：缺換算匯率」（不帶鍵名）（本組讀 `ui_v2/alo/logic.py` 的 `TEXT_FX_MISSING_ALO2`、`TEXT_FX_MISSING_ALO4` 與 `fx_missing_text` 確認）。成本基準不受影響。
   出處：`ui_v2/alo/live.py::merge_fx_table`、`fx_ccys_needed`；`services/v2_tables/market_indicator.py::build_fx_indicator_table`。
4. **持倉體檢：配息逐檔資料未備**（客戶 2026-10-16 裁示第 5 點，#976）。配息資料未就緒、代碼對照失敗、或所選區間起點早於該檔最舊除息日的那幾檔，配息值印「⬜ 資料未備」，其他檔照常計算；取數失敗照舊「⛔ 取數失敗」。已知限制：那幾檔在 HLD-6 配息表裡的列不出現，也沒有說明行（HLD-3／HLD-8 該檔照印資料未備；已登記，未修）。
   出處：`ui_v2/hld/live.py::assemble_live_load`、`_gate_dividend_coverage`；`ui_v2/hld/logic.py::dividend_not_ready`；交接本〈登記待辦〉第六十四次更新六那一條。
5. **持倉體檢：成立日用推定**。`fund_profile` 尚未接上，改用「該檔淨值表最早一筆晚於區間起點 ⇒ 區間報酬率／期間波動／最大回撤判資料未備」的推定規則；分不出是成立日晚還是來源只給到那麼舊，所以不寫「成立日晚於區間起點」。
   出處：`ui_v2/hld/logic.py` 的 `nav_starts_late` 與其上方註解。
6. **持倉體檢 HLD-5：配息長條是佔位框**，畫面寫「〔配息長條〕照畫 · 本輪以佔位框代替，不畫真圖」。
   出處：`ui_v2/hld/logic.py` 的 `div_plot_text`；`ui_v2/hld/live.py` 中「HLD-5 佔位框」那一段註解（總管裁定保留）。
7. **標的探索：母體只有選股池**。母體是選股池試算表 `_fund_pool` 分頁的代碼，不是全市場。
   出處：`ui_v2/app_preview.py` 檔頭 `POOL_SHEET_ID` 那一條。
8. **標的探索：EXP-2 候選表在 390 寬預設就要在框內左右捲**（2026-10-16 煙霧測試量到框寬 358、表寬 674）。整頁不捲；客戶 2026-10-16 裁示第 10 點：390 寬外框內水平捲動先接受，Phase 3 實機看後再決定。
   出處：`tests/ui_v2/test_live_390_page.py` 的 `_DEFAULT_VISIBLE_INNER_SCROLL`。
9. **標的探索：部分文案是組內擬定、未經客戶草稿**。例：原因句「配息資料未確認完整，配息比不計算」、使用者可見的原因白話化字面。
   出處：`docs/v2/44_fund_ui_ssot.md` 標的探索 C2 那一節「本組的讀法（待覆核；決策者：架構與前端組，未經客戶裁示）」段。哪些字面屬於這一類，本組沒有逐條清點。
10. **手機觸控看不到 tooltip 全文**。標的探索的來源標示採「短標示＋tooltip」（客戶核准），觸控裝置沒有滑鼠停留，看不到完整出處。
    出處：交接本〈登記待辦〉第五十七次更新「2026-10-14 交接本第 7 節（照錄要點）」。
11. **資產配置：存檔失敗後打的字暫存、輸入欄重新出現時帶回**（客戶 2026-10-16 裁示第 9 點，#975，方案 B）。冷卻那一輪本身不畫輸入欄（不改版面）、不自動存檔；該鍵之後存成功、或讀得到設定而表上值已與暫存當時不同（以表為準）、或預覽換頁，暫存就丟掉。驗收時：存檔失敗後等冷卻結束，確認剛打的字回到欄位上。
    出處：`ui_v2/alo/live.py`「暫存帶回」段；`ui_v2/alo/page.py` 的 `_PENDING_INPUTS_STATE`。
12. **設定與診斷 SET-0：配息說明是暫定文案**。★1 那一句「配息尚未接取數來源；淨值即時取得」照現行文案留著，客戶 2026-10-16 裁示第 4 點：先維持現行文案，Phase 3 看實際畫面再定稿。
    出處：`ui_v2/set/live.py` 的 `TEXT_PENDING_DIVIDEND`；交接本第 5 節〈已裁示（2026-10-16）〉第 4 點。
13. **持倉體檢：正式模式「套用」停用，未存的欄位值不另標「未存檔」**（#976）。計算只讀已存設定，欄位改了沒存時，欄位與計算結果可能不同而畫面沒有提示；存檔三個鍵逐列寫入、沒有交易，前一個鍵成功、後一個鍵失敗時試算表上會是新舊混搭，畫面照實寫出失敗那一個鍵的原文。
    出處：`ui_v2/hld/live.py` 的 `APPLY_DISABLED_REASON`、`run_saves`；交接本〈登記待辦〉第六十四次更新那兩條（只登記、不修）。
14. **持倉體檢：讀不到或解析不了已存設定時，「存檔」停用**（#976），原因寫「已存設定讀取或解析有問題，為避免覆蓋原本的設定，暫不開放存檔；請到設定與診斷頁確認」。欄位當下值不合格（只填一格、門檻列不合格）時「存檔」同樣停用。
    出處：`ui_v2/hld/live.py::SAVE_BLOCKED_READ_FAILED_REASON`；交接本〈第六十四次更新〉五之 3、六之 3。
15. **同鍵多列加總與衝突的錯誤畫面**（#976；客戶裁示第 8 點）。持倉體檢把同一個（保單編號、基金代碼）的多列加總成一列（只加單位數、原幣成本、新臺幣成本；鍵只去前後空白，不以基金名稱比對；顯示名稱取第一列）。同鍵而幣別、類別、持有起始日、最後對帳時間任一不同 → 整頁進錯誤畫面「⛔ 取數失敗：ValueError：…」，不印堆疊；資產配置同鍵而類別或幣別不同時，正式頁同樣只畫頁名、提問句與那一行錯誤。已知限制：這其實是資料內容衝突，不是取數失敗，字樣沿用既有模板（已登記，未修）。
    出處：`ui_v2/hld/logic.py::merge_same_key_holdings`、`HOLDING_SAME_COLUMNS`；`ui_v2/alo/logic.py::aggregated_holdings`；`ui_v2/alo/page.py::render`；交接本〈登記待辦〉第六十四次更新六那兩條。
16. **錯誤行經遮蔽**（#976）。持倉體檢與資產配置的錯誤行先經遮蔽函式再顯示；遮蔽本身失敗時只印錯誤型別。
    出處：`ui_v2/hld/source.py`、`ui_v2/alo/source.py` 的 `mask_error`；`ui_v2/alo/page.py::_error_line`。

## §7 本檔沒有查證的部分

- Streamlit Cloud 的實際操作步驟與 Python 版本。
- 讀取時分頁不存在的畫面表現。
- 真實資料下的 390 寬版面（機器測試只跑替身資料）。
- 市場總覽 390 寬整頁不水平捲動的修正，在真實資料下的畫面（只在替身資料與示範資料上驗過）。
- §6 第 9 條「未經客戶草稿」的文案清單是否完整。
- §6 第 4、11、13～16 條與 §4 持倉體檢那一條：依讀程式與交接本整理，沒有在預覽畫面實際操作；真實試算表上的寫入（測試全用替身）未查證。
- 本檔所列程式出處（檔案、函式、常數）與現行 main 是否一致：NV（以 §00 對照基準為準）。

# 49｜ui_v2 五頁接真資料規劃

**量測日**：2026-09-26　**基底 SHA**：`16eb828`（開工時確認本地 main 與遠端 main 同為此 commit）　**性質**：規劃文件與客戶裁示記錄；標 `16eb828` 的敘述是該 commit 上的量測，之後的實作現況各自釘 SHA。

> ⛔ **本文件是規劃與裁示記錄，不構成動工授權（`CLAUDE.md` §-1）。**
> 第 3 節的架構（方案 A）已由客戶 2026-09-26 裁示 Q11 同意（見 6.1），新增檔與各頁正式入口已實作（現況見 3.3）；仍待裁示或待開閘的項目見第 6、8 節。
> 本文件不改 `docs/v2/44_fund_ui_ssot.md`（已凍結）；遇與 `44` 的新矛盾只登記（第 8 節）。

**讀法約定**

- 引用程式一律寫「路徑＋符號名」，不寫行號（行號每一輪都在漂）。
- 「`44`」指 `docs/v2/44_fund_ui_ssot.md`；「第四節八張表」指該檔第四節的 `holding`／`nav`／`dividend`／`policy`／`market_indicator`／`user_setting`／`fetch_log`／`fund_profile`。
- 「交接檔」指 `docs/handover_2026_09_24.md`。
- 凡是會被一條指令推翻的敘述，旁邊附指令；指令一律把 `16eb828` 寫進去，照跑可重現。
- 「缺口」＝ 在 `16eb828` 上找不到能直接填這一欄的既有實作。「缺口」不等於「做不到」，只表示要新寫東西或要客戶給規則。
- 本文件依交接檔 §12 的體例標示查證狀態：本組查過的寫查過，查不到的寫「查不到」，沒去查的寫「本組沒有查」。
- 標「現行 main 重驗：NV」者，表示該句是舊登記或舊量測，現行 main 上是否仍成立沒有重驗（NV＝未驗證），保留原陳述。

---

## 1. 資料源盤點

### 1.1 總表

| 來源 | 在 repo 裡的取數實作（路徑＋符號名） | 憑證 | TTL／快取 | 發布延遲 | 已知失敗模式 |
|---|---|---|---|---|---|
| **FRED**（美國聖路易聯準銀行 API） | `repositories/macro/fred.py::fetch_fred`（單條序列）、`repositories/macro/fred.py::fetch_fred_batch`（並行預熱，自己不快取）、`repositories/macro/fred.py::fred_get_next_release_date`；序列 ID 常數在 `shared/fred_series.py`（例：`FRED_HY_SPREAD`、`FRED_FED_FUNDS`、`FRED_T10Y2Y`、`FRED_CFNAI`） | `st.secrets["FRED_API_KEY"]`，由 `app.py::_load_keys` 鏡像到環境變數；呼叫時以 `api_key` 參數傳入 | `fetch_fred` 掛 `infra/cache.py::_ttl_cache`（`TTL_30MIN`）；下一次公布日另有磁碟快取目錄 `cache/fred_release`（30 日） | 依序列而定：日頻利差約 T+1；月頻（CPI、就業）月後約 1~2 週且會回溯修正（`CLAUDE.md` §2.3） | 缺 key 回空表且不標失敗；連線失敗走 `infra/proxy.py::mark_fetch_failed_if_retryable`，可重試者不入快取；**404、407、「回 200 但沒有觀測」、「回 200 但 JSON 解析失敗」四種照常快取 30 分鐘**（後兩種是該函式內自註的刻意設計）；失敗與「真的沒資料」兩者都回空 DataFrame，失敗原文不隨回傳值出來（見 1.4） |
| **Yahoo Finance**（chart API） | `repositories/macro/yf.py::fetch_yf_close`（`^VIX`、`USDTWD=X` 等）、`repositories/macro/yf.py::fetch_yf_latest`、`repositories/macro/yf.py::fetch_benchmark_close`；匯率另有 `repositories/hot_money_repository.py::fetch_usdtwd_series`（回 `(DataFrame, 錯誤訊息)`）與 L2 的 `services/fund_service.py::get_fx_rate_by_date` | 不需要金鑰 | `fetch_yf_close` 掛 `_ttl_cache`（`TTL_10MIN`）；`fetch_yf_latest` 掛 `TTL_5MIN`；`fetch_usdtwd_series` 內層 `_cached_usdtwd_series` 掛 `st.cache_data(ttl=TTL_10MIN)` | 收盤資料約美東 16:00 後，換算台灣時間約翌日清晨（`CLAUDE.md` §2.3） | 被限流或網路失敗。`fetch_usdtwd_series` 的失敗分兩支：**上游拋例外那一支回 `(空表, "USDTWD 抓取失敗：<例外字串>")`，這個失敗結果會被 `st.cache_data` 快取 10 分鐘**；Yahoo 回空那一支 raise 內部例外、穿過快取不被存下，對外回 `(空表, "USDTWD 無資料（Yahoo Chart API 失敗或被限流）")` —— **後者是固定字串，不是來源原文**。兩支的處置理由寫在 `_fetch_usdtwd_series_uncached` 的說明表 |
| **MoneyDJ**（主站＋子網域） | 淨值 `repositories/fund/nav_metrics.py::fetch_nav`；配息 `repositories/fund/nav_metrics.py::fetch_div`；績效 `repositories/fund/nav_metrics.py::fetch_performance_wb01`；風險 `repositories/fund/nav_metrics.py::fetch_risk_metrics`；多來源總入口 `repositories/fund/sources.py::fetch_fund_multi_source`；頁型備援序 `repositories/fund/sources.py::get_page_types_to_try`；子網域設定 `fund_fetcher.py` 的 `PORTAL_CFG` | 不需要金鑰；雲端 IP 常被擋，實務上靠 NAS 代理 | 上列四個 `fetch_*` 掛 `infra/cache.py::_daily_cache`（以台灣日曆日為界，隔日零時失效；空結果與失敗結果不入快取，**非空結果一律入快取**） | 淨值 T+1~T+3；配息頁月更或季更 | 子網域 403；HTML 改版。**`fetch_nav` 在所有即時網址都失敗後，退回 `cache/nav/<代碼>.json` 的預存序列**（該處自註為 GitHub Actions 每日預存；`CLAUDE.md` §8.2.A.1 已記載 `fetch_nav_cache.yml` 不存在，本組沒有查那批檔案是否仍在更新），這份序列非空、所以**被 `_daily_cache` 當成成功結果快取到當日結束**；但它**辨識得出來**：`attrs["source"]` 以 `GitHubActions:cache/nav/` 開頭，並帶 `nav_quality`、`cache_updated_at`（見 4.3）。`fetch_div` 以「表格含配息字樣」＋「欄位中第一個介於 0.0001 與 100 的數字」猜金額，解析失敗的列被跳過；**同一個日期只保留一筆、最後只取最近 24 筆**；回傳只有日期與金額，**沒有幣別、沒有入帳日、沒有收益／本金類別** |
| **FundClear**（境外基金） | `repositories/fundclear_offshore.py::get_nav_history`、`list_funds`、`list_classes`、`list_organizes` | 不需要金鑰 | 自帶 md5 磁碟快取 `cache/fundclear`＋節流；`list_organizes` 端點全敗時退回內建已知機構清單 | 境外 NAV 約 T+1 | 端點候選路徑未驗證（檔內自陳）；級別代碼不可傳 `all`；查無資料回欄位齊全的空表。**`get_nav_history` 的回傳帶 `attrs["currency"]`**，是本組找到的少數能交出來源自報幣別的淨值取數 |
| **TDCC**（集保 OpenAPI） | `repositories/fund/sources.py::tdcc_search_fund`（說明寫「搜尋境外基金」）、`tdcc_get_agents`，以及 `fetch_fund_multi_source` 內的境內分流 | 不需要金鑰 | 本組沒有在 `tdcc_search_fund` 上找到快取裝飾器（未逐層追到內部呼叫） | 約 T+1 | 以關鍵字搜尋，不是全量清單；**函式內有 `except Exception: pass`，查詢失敗時回空清單，看不出是失敗還是查無** |
| **Google Sheets**（持倉／保單） | 讀：`repositories/policy/v2.py::load_all_policies_v2`（v2 與 v1 分頁混合相容）、`repositories/policy/v2.py::load_all_policy_worksheets`（⚠️ 名字在 `v2.py` 裡，讀的卻是 **v1 欄位**：它經 `_records_to_policy_df` 對齊到 `repositories/policy/_helpers.py::ALL_COLS`，即 `fund_url`、`policy_tier` 那一套）、`repositories/policy/v1.py::load_policies`；連線：`repositories/policy/_helpers.py::get_gspread_client`、`get_gspread_client_from_oauth`；配額重試 `infra/gspread_retry.py::with_gspread_retry` | 服務帳戶 `google_service_account`，或使用者 OAuth（`[google_oauth]` 區段，讀取點 `ui/helpers/io/oauth_state.py`、流程 `infra/oauth.py`）；試算表 ID 為 `POLICY_SHEET_ID` secret 或使用者在畫面上填的 `policy_sheet_id`（細節見 4.1；ui_v2 讀哪一本見 6.2 T6，客戶已核准（2026-09-27））） | `load_all_policy_worksheets` 有 60 秒手動 TTL（`_LOAD_ALL_WS_CACHE`，`gspread.Client` 不可雜湊，故不走 `_ttl_cache`）；**`load_all_policies_v2` 本身沒有任何快取** | 即時（使用者手動維護） | 配額 429（`repositories/snapshot_repository.py` 的註解記載每使用者每分鐘 60 次讀取，本組沒有對 Google 官方文件查證）；**兩個讀取函式都在單一分頁讀失敗時 `except Exception: continue` 略過該分頁**，那一張保單的基金整批從結果裡消失，回傳值看不出來；`load_all_policy_worksheets` 還會把這個缺了分頁的結果快取 60 秒（見 4.3） |
| **Google Sheets**（交易帳） | `repositories/ledger_repository.py::load_all_ledgers`，讀系統分頁 `_Ledgers`（欄位 `LEDGER_COLS`：`policy_id`、`date`、`code`、`action`、`units`、`nav_at_action`、`twd`、`fee`、`note`） | 同持倉 | 本組沒有找到快取 | 即時 | 打不開試算表或找不到分頁時回空表（不拋）；逐欄正規化用 `_norm_float`，**空白與無法解析的值一律變成 0.0**（見 1.3 出入 7）；`repositories/policy/v2.py` 檔頭註明 v2 schema「不需要 `_Ledgers`」，所以 v2 使用者的這張分頁可能是空的或舊的 |
| **Google Sheets**（持倉快照） | `repositories/snapshot_repository.py::load_all_ledgers_snapshot` 讀 `_T7_State`（欄位 `SNAPSHOT_COLS`，每檔一列 JSON）；`_持倉總覽`（欄位 `HOLDINGS_COLS`：保單號碼、基金代碼、基金名稱、幣別、級別、持有單位數、平均成本淨值、平均含息成本、平均匯率、投資金額(TWD)、現金給付%、累積已領配息(TWD)、更新時間）**只有寫入函式 `save_holdings_overview`，本組找不到讀取函式** | 同持倉 | 本組沒有找到快取 | 由舊分頁寫入時更新 | `_T7_State` 打不開時回空 dict；單列 JSON 解析失敗時 `continue` 略過 |
| **Google Sheets**（淨值累積） | `services/nav_history_gs.py::load_series`、`load_points`、`coverage_status`、`append_points` | 服務帳戶；試算表 ID 為 `NAV_SHEET_ID` secret，**缺時退回檔內寫死的 `_NAV_SHEET_ID_DEFAULT`** | `services/nav_history_gs.py` 模組內**本組沒有找到快取裝飾器**；舊分頁 `ui/tab5_data_guard.py::_cached_nh_coverage` 以 `st.cache_data(ttl=TTL_5MIN)` 包了 `coverage_status`（那是 L3 的快取，不是本模組的） | 由使用者日常使用累積，每日至多一筆 | 該檔 gspread 往返未登錄於 `EXCEPTIONS.md` 例外表，已記在 `tests/test_services_purity_contract.py` 的 `GSPREAD_DEBT`（登記不等於核准） |
| **Google Sheets**（選股池） | `repositories/pool_repository.py::list_pool`（Sheets 或本地 JSON 兩後端）；代碼查表 `_cached_pool_map`、對外入口 `_pool_map_or_empty` | 服務帳戶或注入的使用者 OAuth；試算表 ID 為 `POOL_SHEET_ID` secret，**缺時退回檔內寫死的 `_POOL_SHEET_ID_DEFAULT`** | `list_pool` 本身沒有快取；`_cached_pool_map` 以 `st.cache_data(ttl=TTL_30MIN)` 快取「代碼 → 條目」對照表：讀失敗會拋、不入快取；**真的是空池時，空對照表會被快取 30 分鐘**（空池是合法狀態）；`_pool_map_or_empty` 在冷卻中或讀失敗時回空 dict | 即時 | `get_pool_store` 在「沒有服務帳戶、也沒有注入 OAuth」時退回本地 JSON，雲端檔案系統重開即消失（`pool_backend_status` 會回 `"local"` 供畫面警告）；本地 JSON 檔壞掉或內容不是清單時，`LocalJsonPoolStore._read` 印一行 log 後回空清單 —— **壞檔被當成空池，而空池會被 `_cached_pool_map` 快取 30 分鐘** |
| **FinMind**（台灣總經、外資） | 景氣指標 `repositories/macro_tw_local_repository.py::fetch_ndc_signal_history`（內部呼叫私有函式 `_finmind_business_indicator`）；外資 `repositories/hot_money_repository.py::fetch_foreign_flow_series` | `FINMIND_TOKEN`（可選，未設走匿名額度；讀取點見 4.1） | `fetch_ndc_signal_history` 掛 `_ttl_cache`（`TTL_15MIN`），**失敗結果（帶 `error` 欄的 dict）也會被快取 15 分鐘**（本組在 `EXCEPTIONS.md` 查不到這一點的登記；該檔的 `P-NDCCACHE-1` 登記的是另一件事：`ui/helpers/macro/ndc.py::_cached_ndc_score` 在 UI 層又疊了一層同 TTL 的快取）；外資內層 `st.cache_data(ttl=TTL_30MIN)` | 景氣指標月後約 5~10 天 | 402 額度用盡、401 token 失效；`fetch_ndc_signal_history` 以 `error` 欄位交出失敗原文 |
| **台灣 PMI 九源** | `repositories/tw_pmi_repository.py`＋`repositories/macro_tw_local_repository.py::fetch_tw_pmi_local` | 不需要 | 見該檔 | 月頻 | 與本規劃五頁無直接對應欄位，列出僅供完整 |
| **NAS 代理** | `infra/proxy.py::fetch_url`、`infra/proxy.py::get_proxy_config` | `st.secrets["PROXY_URL"]` 或 `[proxy]` 區段 | — | — | 407 代理驗證失敗；代理失效自動降級直連 |
| **來源退避** | `infra/source_backoff.py::should_skip`、`record_failure`、`get_backoff_state`；冷卻秒數 SSOT 在 `shared/backoff_policy.py`（`BACKOFF_COOLDOWN_SEC`、`NO_COOLDOWN_KINDS`）；Sheets 另有 `infra/gspread_retry.py::should_skip_gspread` | — | 以 host（或 Sheets 的 actor＋試算表）為單位的冷卻狀態，不存任何回傳值；狀態存在行程記憶體裡 | — | 冷卻中 `fetch_url` 直接回 `None`，與「真的打了但失敗」回傳相同 |

### 1.2 TTL 常數與快取裝飾器（本組讀過的）

- `shared/ttls.py`：`TTL_1MIN`、`TTL_5MIN`、`TTL_10MIN`、`TTL_15MIN`、`TTL_30MIN`、`TTL_1HOUR`，另有字串常數 `TTL_TODAY`。
- `infra/cache.py::_ttl_cache`：秒數 TTL，不快取例外；`infra/cache.py::_daily_cache`：台灣日曆日為界，預設空結果與失敗結果不入快取。
- `infra/cache.py::register_cache`、`clear_all_caches`、`get_all_cache_info`、`global_refresh_all`：登記、清除、盤點。
- 上列快取全部住在**單一行程的記憶體**（`st.cache_data` 同樣是每個 Streamlit 行程各自一份）。部署形態對它們的影響見 4.8。

### 1.3 與 `CLAUDE.md` 或既有說明對照時發現的出入（逐條到程式碼核對過）

| # | 既有寫法 | `16eb828` 上的實況 | 對本規劃的影響 |
|---|---|---|---|
| 1 | `CLAUDE.md` §2.1 T1 列仍點名 CBC ms1.json（M1B/M2） | 該列自己已註明實作已刪；`repositories`、`services` 底下查不到 CBC 取數（指令見下） | 若「政策利率」要用台灣央行，屬缺口 |
| 2 | `fetch_fred` 的說明寫 `realtime_start` 約等於真實發布日 | 呼叫時沒有帶任何 vintage 參數；依 FRED 官方文件，未指定時 `realtime_start` 預設為**查詢當天**。本環境不發網路請求，本組沒有實測。本組讀 `224f233` 的 `repositories/macro/fred.py::fetch_fred`，`params` 只有 `series_id`、`api_key`、`file_type`、`sort_order`、`limit` | 若拿它填 `market_indicator.release_date`，可能把每一筆的公布日都寫成今天 —— 那是捏造，見 4.5。處置：#945（merge `2ced92b`）新增 L1 `repositories/macro/fred_vintage.py`（N-3），帶 `realtime_start`＝觀察起日、`realtime_end`＝`9999-12-31`、`output_type`＝`1` 取逐版次，`services/v2_tables/market_indicator.py` 的 FRED 三鍵改用它取首次公布日，不用 `fetch_fred` 的 `realtime_start`。FRED 的實際回應本組未實測（`fred_vintage.py` 檔頭同樣自陳未以真實回應實測） |
| 3 | `_finmind_business_indicator` 說明列出 `leading`／`coincident`／`lagging` 三欄 | 實際只保留 `monitoring`、`monitoring_color`、`leading` 三欄，`coincident` 被丟掉（指令見下）；而且它是私有函式，公開的 `fetch_ndc_signal_history` 只交出對策信號分數 | `coincident_index` 在 L1 取回後就沒了；`leading_index` 雖有取回但沒有公開出口 |
| 4 | `shared/fred_series.py::FRED_LEI`（`USSLIND`） | 同檔註明已停更、僅作舊參照；`services/macro/us_indicators.py` 在 LEI 那一段註明**改用 CFNAI（`FRED_CFNAI`）作為替代**，並註明兩者數值意涵不同、門檻另訂 | 若「領先指標」要用美國版，現有可用的是 CFNAI，而它是「活動指數」，不是同一個指標，屬業務定義題（Q2） |
| 5 | 基金基本資料的幣別 | **預設值不一致**：在 `16eb828` 上，`repositories/fund/sources.py` 的 `_src_fundclear_meta`、`_src_fundclear_div`、`_src_direct_moneydj_url`、`_src_tcb_meta`、`_src_tdcc_meta` 缺幣別時預設 **USD**；`repositories/fund/fund_orchestration.py` 內亦有「計價幣別」缺欄預設 USD 的寫法；**唯獨 `_src_allianzgi_meta` 預設 TWD**。#923（merge `4cd7bf8`，2026-10-10「幣別未知不等於 USD」）之後，本組讀 `224f233` 實查的六個函式（`_src_fundclear_meta`、`_src_fundclear_div`、`_src_direct_moneydj_url`、`_src_tcb_meta`、`_src_tdcc_meta`、`_src_allianzgi_meta`）缺幣別皆改為空字串，`repositories/fund/fund_orchestration.py` 的「計價幣別」缺欄也已改為空字串；其他函式本組未逐一查。`_correct_currency` 仍在（見下一列） | 見下一列與 4.6 |
| 6 | `repositories/fund/fund_orchestration.py::_correct_currency`、`_ensure_currency` 依名稱修正幣別 | 它**只在目前值為空或 USD 時才動手**，依序用「名稱內的幣別字樣 → 選股池登記的幣別 → 名稱含台灣就推定 TWD」修正；目前值已是其他幣別（含 Allianz 預設出來的 TWD）時**原樣回傳** | 所以在 `16eb828` 上 Allianz 的 TWD 預設**修不到**（#923 後該預設已改為空字串）；而修得到的那些，修出來的也是**推測值**。轉換層一律不得把預設或推測出來的幣別當成真值（見 2.8）；現況（2026-12-11，B1 稽核，單組未經第二組驗證）：`_ensure_currency` 現只做格式正規化＋硬編表補空（`_declared_or_table_ccy`），不再用名稱／「台灣」字樣推定（2026-10-10 客戶裁示 C2-1，`repositories/fund/fund_orchestration.py:139-158`；`:175-178` 不再呼叫 `_correct_currency`），本列為 `16eb828` 歷史快照 |
| 7 | `repositories/ledger_repository.py::_norm_float` | 空值、空字串、純空白、無法解析的字串，一律回 `0.0` | 若拿 `_Ledgers` 推單位數或成本，空欄會被算成 0 —— 與 `44` 第四節「不以零補」直接衝突 |

驗證指令（每條都把基底 SHA 寫在指令裡）：

- 出入 1：`git grep -n -E "\bCBC\b|重貼現" 16eb828 -- 'repositories/*.py' 'repositories/**/*.py' 'services/*.py' 'services/**/*.py'` → 無輸出（exit=1）。正控：`git grep -c -E "\bCBC\b" 16eb828 -- shared/api_endpoints.py` → `shared/api_endpoints.py:1`，表示同一個字樣在別處抓得到。
- 出入 3：`git grep -c "coincident" 16eb828 -- repositories/macro_tw_local_repository.py` → 1 行命中，且那一行是說明文字；保留欄位清單那一行用 `git grep -n -E "'leading'\)" 16eb828 -- repositories/macro_tw_local_repository.py` 可看到清單只列三個欄名。
- 出入 5：`git grep -n "計價幣別\", \"TWD\"" 16eb828 -- repositories/fund/sources.py` → 1 行命中（位在 `_src_allianzgi_meta`）；對照組 `git grep -c "計價幣別\", \"USD\"" 16eb828 -- repositories/fund/sources.py` → 3 行命中（`_src_direct_moneydj_url`、`_src_tcb_meta`、`_src_tdcc_meta` 各一；`_src_fundclear_meta`、`_src_fundclear_div` 的 USD 預設寫法不同，這條指令不含它們）。
- 出入 6：`git grep -n -E "def (_correct_currency|_ensure_currency)" 16eb828 -- repositories/fund/fund_orchestration.py` → 2 行命中。

### 1.4 失敗原文拿不拿得到（決定 ⛔ 能不能照 `44` 誠實呈現）

`44` 的 `fetch_log.message` 要求存「來源回傳的原始字串，不改寫也不截斷」，各頁的取數失敗文案也要照印原文。
依交出錯誤的方式，現有取數函式分三類：

| 類 | 交出錯誤的方式 | 代表 |
|---|---|---|
| 甲 | 回傳值裡直接帶錯誤字串 | `fetch_usdtwd_series`、`fetch_foreign_flow_series`（回 tuple 第二個值；但其中有些是固定字串，不是來源原文，見 1.1）；`fetch_ndc_signal_history`（`error` 欄）；`load_all_policies_v2` 在整本打不開時 raise `PolicySheetError` |
| 乙 | 只回空值，原因只寫到 stdout 或標記裡 | `fetch_fred`（空 DataFrame）、`fetch_yf_close`（空 Series）、`fetch_nav`（即時網址與預存檔都失敗時回空 Series；退回預存舊序列那一支不是失敗，可由 `attrs` 辨識，見 4.3）、`fetch_div`（空 list） |
| 丙 | 例外被吞，呼叫端完全看不到 | `load_all_policies_v2`／`load_all_policy_worksheets` 的單一分頁失敗；`tdcc_search_fund`；`load_all_ledgers` 打不開試算表時；既有 L2 門面如 `services/fund_service.py::get_latest_vix`（`except Exception` 回 `None`） |

⚠️ 本表是分類敘述，不是窮舉。未涵蓋：`repositories/fund/sources.py` 內的各 `_src_*` 內部來源（該檔在 `16eb828` 上有 25 個以 `_src_` 開頭的函式，指令：`git grep -c -E "^def _src_" 16eb828 -- repositories/fund/` → `repositories/fund/sources.py:25`，同目錄其他檔 0 命中）、`fundclear_offshore.py` 的錯誤型別、`pool_repository.py` 的兩個後端。
⚠️ 把失敗原文交出來還有一個**金鑰外洩**的問題，另見 4.9 與 Q13。

---

## 2. 每頁接什麼

### 2.0 共通：換資料的接縫在哪裡

五頁的 `page.py` 各自呼叫 `fixtures` 取得資料，再交給 `logic.build_page_model`。**五頁交出去的東西外形不同**（以下是本組在 `16eb828` 上實際呼叫 fixtures 印出的鍵）：

| 頁 | `page.py` 內的呼叫 | fixtures 回傳的外形 |
|---|---|---|
| mkt | `fixtures.all_datasets()`，再以 `?scenario=` 挑一份 | `{rows, errors}`；`rows` 就是 `market_indicator` 的列，設定值不在裡面，由頁面輸入與 `st.session_state` 傳入 |
| hld | `fixtures.scenario(名)`，展開成 `build_page_model(**…)` 的參數 | `{dataset, 部分情境另帶 fields}`；`dataset` 內為 `holding`、`nav`、`dividend`、`policy`、`fund_profile`、`user_setting`、`errors`。**`fields` 是使用者輸入欄的狀態，不是資料** |
| exp | `fixtures.scenario_with(名, save_failed=…)` | `{dataset, compare_checked, watch_checked}`，部分情境另帶 `draft_rules`；`dataset` 內為 `fund_profile`、`nav`、`dividend`、`user_setting`、`div_ratio_pct`、`errors`、`save_errors`。**兩組勾選狀態與 `draft_rules`（條件欄的當下內容）是 UI 狀態，不是資料** |
| alo | `fixtures.scenario_with(名, save_failed=…)` | `holding`、`nav`、`policy`、`market_indicator`、`user_setting`、`errors`、`save_errors` |
| set | `fixtures.scenario_with(名, save_failed=…)` | `nav`、`dividend`、`market_indicator`、`fetch_log`、`user_setting`、`errors`、`save_errors`、`save_inputs`、`now_utc`、`spec` |

所以接真資料**不是只換一行**：資料與 UI 狀態要拆開，「存檔」「重新取數」要接後端，情境機制與示意字樣要處理，而示意字樣有一部分寫在 `logic.py` 裡。逐項清單見 3.4。

現況：示範入口 `ui_v2/app_<頁>.py` 已於 `1cdaaa9e` 退役，`ui_v2/<頁>/fixtures.py` 已於 `75a4e6fc` 搬出 `ui_v2/`；上表是 `16eb828` 的外形量測，保留作為「資料與 UI 狀態要拆開」這條要求的依據。

### 2.1 ① 市場總覽（mkt）→ 指標清單

fixtures 只用 `market_indicator` 一張表（`ui_v2/mkt/fixtures.py::SIX_KEYS` 六鍵＋`EXTRA_KEY`）。

| 假資料欄位（`indicator_key`） | 卡 | 建議真實來源 | 現有 L1／L2 函式 | 狀態 |
|---|---|---|---|---|
| `vol_index` | MKT-1 | Yahoo `^VIX` | `repositories/macro/yf.py::fetch_yf_close` | 有 L1 |
| `credit_spread_pct` | MKT-1 | FRED `BAMLH0A0HYM2` | `fetch_fred` ＋ `FRED_HY_SPREAD` | 有 L1；公布日經 `repositories/macro/fred_vintage.py` 以首次公布日寫列（技術題 T1，已由 #945〔merge `2ced92b`〕實作） |
| `leading_index` | MKT-2 | 待裁示（Q2） | 台灣：`_finmind_business_indicator`（私有，無公開出口）；美國：只有替代的 CFNAI | **缺口**：沒有公開出口、沒有公布日 |
| `coincident_index` | MKT-2 | 待裁示（Q2） | 台灣：該欄被 L1 丟掉；美國：無 | **缺口** |
| `policy_rate_pct` | MKT-3 | 待裁示（Q1） | 美國：`fetch_fred` ＋ `FRED_FED_FUNDS`（月頻）；台灣：無 | 美國已接上（`FRED_FED_FUNDS` 隨 #945 經 `fred_vintage.py` 接上 `policy_rate_pct`；依據：本組讀 `224f233` 的 `services/v2_tables/market_indicator.py`，該鍵的 `source` 為 `("FRED", FRED_FED_FUNDS)`，取數走 `fetch_fred_vintages_with_error`）；台灣為**缺口** |
| `fx_twd_per_usd` | MKT-3 | Yahoo `USDTWD=X` | `repositories/hot_money_repository.py::fetch_usdtwd_series` | 有 L1 |
| `term_spread_pct`（第七鍵） | MKT-5／6／7 | FRED `T10Y2Y` | `fetch_fred` ＋ `FRED_T10Y2Y` | 有 L1；公布日同 `credit_spread_pct`（已隨 #945 經 `fred_vintage.py` 接上；依據：本組讀 `224f233` 的 `services/v2_tables/market_indicator.py`，該鍵的 `source` 為 `("FRED", FRED_T10Y2Y)`） |

`market_indicator` 每一欄怎麼填、第一階段的處置見 2.6（不可空缺口總表）。
⚠️ `ui_v2/mkt/fixtures.py` 目前把 `source_tier` 寫成 `T1`／`T2`（舊五層分級），不在 `44` 值域（`淨值`／`配息`／`市場指標`／`其他`）內；接真資料時照 `44` 寫 `市場指標`。

### 2.2 ② 持倉體檢（hld）→ 持倉、淨值、配息

本頁的報酬、回撤、波動由 `ui_v2/hld/logic.py` 自己算（`return_pct`、`drawdown_pct`、`vol_pct`），只需要原始序列，不需要舊樹的 L2 指標。

**`holding` 的候選來源有三處，各自的欄位覆蓋**（「—」＝該處沒有這一欄）：

| `44` 欄 | 保單分頁（`load_all_policies_v2`，欄名見 `ALL_COLS_V2`） | `_Ledgers`（`load_all_ledgers`） | `_持倉總覽` |
|---|---|---|---|
| `holding_id` | —（可由 `policy_id`＋`fund_code` 組） | — | — |
| `policy_id`／`fund_code` | 有 | 有（`code`） | 有（保單號碼、基金代碼） |
| `fund_name` | 有 | — | 有 |
| `ccy` | 有（`currency`，使用者手填） | — | 有（幣別） |
| `units_shares` | `units`（**選填**） | 可由 `buy`／`sell` 列的 `units` 加總推得 | 有（持有單位數） |
| `cost_orig_ccy` | 可由 `units` × `avg_nav` 推（兩欄都選填） | 可由 `units` × `nav_at_action` 推 | 可由持有單位數 × 平均成本淨值推 |
| `cost_twd` | 有（`invest_twd`） | 可由 `twd` 加總推得 | 有（投資金額(TWD)） |
| `opened_on` | — | 可取最早一筆 `buy` 的 `date` | — |
| `bucket` | `tier`（值域 core／satellite／空） | — | 有（級別） |
| `last_synced_at` | — | — | 有（更新時間） |

三處的共同限制：

- `_Ledgers` 是**唯一**推得出 `opened_on` 的來源，但 v2 schema 已不需要它（`repositories/policy/v2.py` 檔頭），v2 使用者的這張分頁可能是空的或停在舊資料；而且它的 `_norm_float` 會把空欄算成 0（1.3 出入 7）。**本組沒有看過客戶實際試算表，這三處哪一處有資料，查不到。**
- `_持倉總覽` 欄位最齊，但**沒有讀取函式**，要讀它就得新寫 L1。
- 保單分頁的 `invest_twd` 經 `repositories/policy/_helpers.py::parse_invest_twd` 解析，空白會變成 0（業務語意是「這列沒填本金」），與 `44`「不以零補」的讀法要對齊。

`nav`：兩條路。(a) `fetch_nav` 回單一 Series，沒有幣別、沒有推估旗標，失敗時可能退回舊序列（4.3）；(b) FundClear 路徑的 `get_nav_history` 帶 `attrs["currency"]`；(c) `services/nav_history_gs.py::load_series` 為 Sheets 累積序列。
現行：客戶 2026-10-13 裁示 B 線沿用既有多來源淨值鏈；#946（merge `224f233`）起 hld、set 的淨值經 `services/v2_tables/nav_dividend.py::fetch_nav_chain_with_error` 走 A 鏈 `services.moneydj_fetcher.auto_fetch_moneydj`；A 鏈回的幣別一律不採用；累積表出處閘門 `NAV_HISTORY_PROVENANCE_VERIFIED` 關閉中，不讀累積表（`services/v2_tables/nav_dividend.py` 於 `b94068c0` 為 `False`）。上段 (a)(b)(c) 三條是 `16eb828` 的候選盤點。
⚠️ `fetch_nav` 吃的是 MoneyDJ 的 `full_key`；Sheets 的 `fund_code` 能不能直接當 `full_key` 用，本組沒有查（`repositories/fund/sources.py::parse_moneydj_input`、`normalize_domestic_code` 是可能的轉換點）。

`dividend`：`fetch_div` 回 `{date, amount, source, fetched_at}`，`date` 是不是除息日本組沒有查頁面欄位語意；沒有 `pay_date`（可空，照填空）、沒有 `ccy`、沒有 `div_kind`（只能寫 `unknown`）。第一階段處置見 2.6。
hld 的配息不走 `fetch_div`（上一句描述的 `fetch_div` 本身仍為真）：依客戶 2026-10-13 裁示與 commit 756242a8，改走 A 鏈同一次呼叫交出的 `dividends`（合庫 MoneyDJ → FundClear → 鉅亨，`services/v2_tables/nav_dividend.py::build_nav_dividend_tables`）；除息日與每單位配息兩欄的出處逐來源核對，證明不了列 pending、不寫。`pay_date` 寫空值，`div_kind` 寫 `unknown`。

`policy`：Sheets 只有保單分頁名（即 `policy_id`）；`policy_name`、`issuer`、`premium_paid_twd`、`fee_rate_pct`、`opened_on`、`status` 在 v2 欄位裡都沒有，`ccy` 也沒有：v2 的 `currency` 是**每一列基金**的幣別，不是 `44` 4.4 `policy.ccy` 的保單計價幣別，不能拿來填。所以 v2 對 `policy` 實際缺 **7 欄**（`policy_name`、`issuer`、`ccy`、`premium_paid_twd`、`fee_rate_pct`、`opened_on`、`status`）。`DIRECT` 保留列可由轉換層依 `44` 4.4 固定產生（做得到；是否要做見下段 U9）。

**客戶裁示 U9（2026-09-27）**：`DIRECT` 列**暫不開放**。上句講的是「做得到」，不是「要做」（文件組解讀）。第一階段轉換層**不產生** `DIRECT` 保留列（文件組解讀：客戶裁示是「暫不開放」，由此推得轉換層不產生）；Sheets 若已有 `DIRECT` 列，讀入但不計入配置——`DIRECT` 列照讀，但 `issuer`、`ccy`、`opened_on`（保單欄）不寫入（規格組讀法，見 6.1 Q4 末尾 U9），並顯示警告「DIRECT 列暫不支援，該筆不計入配置」（**客戶逐字核准**：此字串是客戶在 U9 裁示中逐字給出的）。「Sheets 已有 `DIRECT` 列」實務上是指兩種：名為 `DIRECT` 的保單分頁，或保單分頁中 `policy_id` 為 `DIRECT` 的持倉。**hld 頁如何顯示 `DIRECT` 未定**，登記為待辦（見第 8 節 (k)）。詳見 6.1 Q4 末尾。

`fund_profile`（本頁只用 `inception_on`）：`_src_allianzgi_meta` 與 `_src_fundclear_meta` 兩條解析路徑有 `inception_date`；其他來源本組沒有逐一查。⚠️ `fund_profile.dividend_policy` 是不可空欄；其轉換規則 Q6 下已裁示（客戶 2026-09-26 同意，對照表定案，見 6.1 Q6 下）：對不上的該格不寫入、顯示 ⬜資料未備（3.2）。

`user_setting`：鍵為 `hld_window_start`／`hld_window_end`／`hld_deviation_rules`，持久化見 2.7。

### 2.3 ③ 標的探索（exp）→ 基金資料

fixtures 以 `ui_v2/exp/fixtures.py::_universe` 程式生成 128 檔示意基金，另有 `nav`、`dividend`、`user_setting`，以及一份預先給定的 `div_ratio_pct` 示意值。

| 假資料欄位 | 建議真實來源 | 現有函式 | 狀態 |
|---|---|---|---|
| 基金母體（有哪些候選） | 已裁示（6.1 Q6 上；客戶 2026-09-26 同意，用選股池 `list_pool`） | 候選：`repositories/pool_repository.py::list_pool`（使用者選股池）、`tdcc_search_fund`（境外基金關鍵字搜尋，吞例外）、`repositories/fundclear_offshore.py::list_funds`（逐機構） | **缺口**：沒有一個函式交出「全量母體＋完整基本資料」 |
| `fund_profile.fund_name`／`ccy` | MoneyDJ／各 `_src_*_meta` | `fetch_fund_multi_source` 回傳 dict 的 `fund_name`、`currency` | 有，但**幣別多半是預設值或推測值**（1.3 出入 5、6） |
| `fund_profile.inception_on` | 同上 | `inception_date`（`_src_allianzgi_meta`、`_src_fundclear_meta`） | 部分 |
| `fund_profile.dividend_policy`（`accum`／`dist`） | 無直接欄位 | 現有只有 `dividend_freq`（配息頻率文字） | 轉換規則已裁示（6.1 Q6 下；客戶 2026-09-26 同意，對照表定案）；實作現況 NV |
| `fund_profile.mgmt_fee_rate_pct` | 同上 | `mgmt_fee` | 部分（可空） |
| `nav.nav_date`／`nav_orig_ccy` | MoneyDJ | `fetch_nav` 取最後一筆 | 有；逐檔抓取，母體大時成本高（4.2） |
| `div_ratio_pct`（近 12 個月配息佔淨值比） | 由 `nav`＋`dividend` 計算 | 無 | **缺口**：`44` 只給欄名、沒給算式（Q7）。⚠️ `fetch_div` 只取最近 24 筆且同日只留一筆，月配基金的 12 個月大致夠，但同日多筆配息會被合併掉 |
| `dividend` 表 | `fetch_div` | 同 2.2 | ⚠️ `ui_v2/exp/fixtures.py` 的配息列用了 `div_amount_orig_ccy` 且少 `fetched_at`，與 `44` 第四節的 `div_per_unit_orig_ccy` 不同名；接真資料時照 `44` |
| `nav` 表 | 同上 | 同上 | ⚠️ `ui_v2/exp/fixtures.py::_navs` 的淨值列**沒有 `fetched_at`**，而 `44` 4.2 宣告該欄不可空；接真資料時照 `44` |

### 2.4 ④ 資產配置（alo）→ 持倉、設定

| 假資料欄位 | 建議真實來源 | 現有函式 | 狀態 |
|---|---|---|---|
| `holding` | Sheets | 同 2.2 | 同 2.2 的缺口。**比重基準選「成本」時只需要 `cost_twd` 與 `bucket`**，但 `44` 規定不可空欄位缺值時整列不寫入，所以即使只用兩欄，`opened_on` 等欄缺值仍會讓整列消失（2.6） |
| `nav`（市值基準用最新一筆） | MoneyDJ | `fetch_nav` 取最後一筆 | 有 |
| `market_indicator`：`fx_twd_per_usd` | Yahoo | `fetch_usdtwd_series` | 有；⚠️ 非美元持倉（例：EUR、JPY）在 `44` 裡沒有對應匯率鍵（Q9） |
| `policy` | Sheets | 同 2.2 | 同 2.2 的缺口 |
| `user_setting`：`alo_basis`、`alo_bucket_names`、`alo_target_weights`、`alo_tolerance_pp`、`alo_scenario_input` | — | 見 2.7 | 見 2.7 |

⚠️ 單位字面值：`ui_v2/alo/fixtures.py` 的匯率列 `value_unit` 寫 `TWD/USD`，`ui_v2/mkt/fixtures.py` 對同一個指標鍵寫 `新臺幣／美元`，而 mkt 的 MKT-3 會拿 `value_unit` 比對本卡宣告的單位、對不上就顯示「單位不符」。兩頁共用同一張表時只能有一個字面值（4.6）。

### 2.5 ⑤ 設定與診斷（set）→ 全部

| 假資料欄位 | 建議真實來源 | 現有函式 | 狀態 |
|---|---|---|---|
| SET-1 各資料類的最新 `fetched_at` | 其他四頁轉換層的輸出 | 依賴 2.1~2.4 | 依賴前序；尚未接上的資料類誠實顯示無資料 |
| SET-2 各來源層的最後一次成敗與原文 | `fetch_log` | 舊樹沒有這張表的實作（指令見下） | **缺口** |
| SET-2 補充：目前被冷卻的 host | `infra/source_backoff.py::get_backoff_state` | 有；但顆粒度是 host，不是 `44` 的四個 `source_tier`；而且狀態只在單一行程內（4.8） | 需訂對照規則（技術題） |
| SET-4 參數讀寫 | `user_setting` | 見 2.7 | 見 2.7 |
| SET-5 重新取數 | 清快取＋寫 `fetch_log` | `infra/cache.py::clear_all_caches` 或 `global_refresh_all`（兩者差異見 3.4） | 有清快取；寫 `fetch_log` 為缺口 |
| SET-6 取數紀錄 | `fetch_log` | 無 | **缺口** |
| `spec` 快照 | 維持現狀（`tests/ui_v2/test_set_logic.py` 保證它跟 `44` 一致） | — | 不需要接資料 |
| `now_utc` | 系統時鐘 | — | 現為固定值；接真資料時改讀時鐘（4.5） |

驗證（`fetch_log` 在舊樹沒有實作）：

- `git grep -l "fetch_log" 16eb828 -- '*.py'` 共 10 檔命中，逐檔路徑皆在 `ui_v2/` 或 `tests/ui_v2/` 之下（此為正控：字樣本身抓得到）。
- 把那兩個目錄濾掉：`git grep -l "fetch_log" 16eb828 -- '*.py' | grep -v -E "^16eb828:(ui_v2|tests/ui_v2)/"` → 無輸出（exit=1）。

### 2.6 第一階段怎麼處理每一個不可空缺口

`44` 第四節開頭：「可空」為「否」的欄位若取不到值，該筆不寫入，不以零或空字串補。下表逐欄寫出第一階段的處置與後果。
處置只有三種：**有真值就寫**；**取不到就不寫該列**；**待裁示**（在裁示前一律按「不寫該列」處理）。

| 表.欄 | 現有資料源有沒有值 | 第一階段處置 | 後果 |
|---|---|---|---|
| `market_indicator.release_date`（日頻行情：VIX、USDTWD） | 行情序列只給交易日，沒有獨立的公布日 | 已由 Q3(a) 裁示（客戶 2026-09-26 同意）：日頻收盤行情的公布日＝觀測日 | VIX 照此寫列；匯率受閘門 `FX_OBS_DATE_RULE_VERIFIED` 管，未開閘前不寫列（見第 8 節 (i)） |
| `market_indicator.release_date`（FRED：HY 利差、期限利差、政策利率） | 有，但要帶 vintage 參數才拿得到真的公布日（出入 2） | 技術題 T1，總管自決：實作 vintage 取數（已由 #945〔merge `2ced92b`〕實作） | `credit_spread_pct`／`term_spread_pct`／`policy_rate_pct` 以首次公布日當 `release_date` 寫列，對不上公布日的觀測整筆不寫（`market_indicator.py::rows_from_fred_vintages`） |
| `market_indicator.release_date`（FinMind 景氣指標） | 無 | 已由 Q3(c) 裁示（客戶 2026-09-26 同意）：第一階段顯示「資料未備」 | MKT-2 兩鍵不寫列，卡片顯示來源缺 |
| `market_indicator.is_revised` | 現有 L1 只取最新版，不保存前一版 | 行情類：Q3(b) 一律寫「否」（行情不回溯修正）；FRED：技術題 T1，以 vintage 比對；其餘：取不到就不寫 | FRED 部分已由 #945 實作：同一觀測期間第一個有值的版次 `is_revised` 為否，之後各修正版次另成一列且為真（`market_indicator.py::rows_from_fred_vintages`） |
| `holding.opened_on` | 保單分頁、`_持倉總覽` 皆無；`_Ledgers` 可推但可能是空的 | 已由 Q4(b)／U1 裁示：取自客戶自己開的 `_持倉補充` 分頁的持有起始日；取不到就不寫該列 | 未補填的持倉不寫 ⇒ 持倉表為空時，只剩 `44` 已訂的「前往 Sheets 維護持倉」空狀態（alo、hld 兩頁） |
| `holding.cost_orig_ccy` | 三處都只能推算，且來源欄是選填 | 已由 Q4(a) 裁示：`units` × `avg_nav`（兩欄改為必填，0 或空白一律當成沒填）；取不到就不寫該列 | 同上 |
| `holding.units_shares` | 保單分頁選填；`_Ledgers`、`_持倉總覽` 可推或有 | 已由 Q4(a) 裁示：取 `units`（0 或空白一律當成沒填）；取不到就不寫該列 | 同上 |
| `holding.last_synced_at` | 只有 `_持倉總覽` 的更新時間，而 `_持倉總覽` **沒有讀取函式**；其他來源只能用讀取時間 | 已由 U5／R1 裁示（2026-09-27）：「什麼算一次對帳」是業務語意；不得以讀取時間冒充 | 客戶已裁示 R1＝B —— 由 `_持倉補充` 客戶手填的最後核對日，換成當日 12:00 台灣時間（當日 04:00Z）填入；時刻為推定值，詳見 6.1 Q4 末尾 R1 |
| `holding.holding_id` | 無，可由 `policy_id`＋`fund_code` 組成 | 技術題 T2，總管自決（組法寫死、可重現） | 無 |
| `policy` 的 `policy_name`／`issuer`／`premium_paid_twd`／`opened_on`／`status`／`ccy` | 無 | 已由 Q4(c)／U3 裁示：取自 `_保單資料` 分頁（7 欄＝6 欄資料＋保單編號主鍵；不含 `fee_rate_pct`，U4）；取不到就不寫該列 | 掛在那些保單下的持倉如何顯示，由 `logic.py` 既有規則決定，本組沒有逐一追。　**客戶裁示 U9（2026-09-27）**：`DIRECT` 列暫不開放，第一階段**不寫** `DIRECT` 保留列（文件組解讀，同 2.2）；Sheets 已有的 `DIRECT` 列讀入但不計入配置——`DIRECT` 列照讀，但 `issuer`、`ccy`、`opened_on`（保單欄）不寫入（規格組讀法，見 6.1 Q4 末尾 U9），並顯示警告「DIRECT 列暫不支援，該筆不計入配置」（客戶逐字核准）；詳見 6.1 Q4 末尾 |
| `nav.ccy` | MoneyDJ 不給；FundClear 路徑有 `attrs["currency"]`；持倉列有使用者在 Sheets 手填的「幣別」 | 技術題 T3：收來源自報的幣別，或持倉列的使用者手填幣別（該欄語意就是這檔基金的計價幣別，與淨值幣別同義）；預設值、名稱推測值一律不收 | 兩者都沒有的基金，淨值不寫列 |
| `dividend.ccy` | `fetch_div` 不給；`_src_fundclear_div` 有這一欄（缺值時在 `16eb828` 預設 USD，#923〔merge `4cd7bf8`〕起改填空字串，本組讀 `224f233` 的 `repositories/fund/sources.py`）。B 線配息已改走 A 鏈同一次呼叫交出的 `dividends`（合庫 MoneyDJ → FundClear → 鉅亨，`services/v2_tables/nav_dividend.py::rows_from_chain_dividends`；依據：客戶 2026-10-13 裁示〔B 線配息沿用 A 鏈、幣別規則與淨值相同〕＋commit 756242a8），不再走 `fetch_div`；合庫配息頁有幣別欄（以表頭第 7 格恰為「幣別」為準），FundClear 取自 `Currency` 欄（解析器也收小寫 `currency` 欄，兩者都算來源自報），鉅亨不回報幣別 | 技術題 T3：來源**必須自報**幣別（沒宣告 → 不寫該列）；自報值（經 L1 `repositories/fund/sources.py::normalize_declared_ccy` 精確對照中文名）與持倉手填意思相同才寫，**標籤用持倉手填值**；不同或認不出 → 該檔配息整檔不寫。同時逐來源核對除息日與每單位配息兩欄的出處（合庫看表頭文字、FundClear／鉅亨看 JSON 欄名），證明不了就列 pending、不寫。配息幣別可能與計價幣別不同，不得拿持倉幣別冒充：持倉幣別只當標籤、而且只在來源自報值與它相同時才用 | 來源自報幣別與持倉相同、且除息日與金額欄出處核對通過的基金，配息照寫；其餘基金不寫。hld 目前只有表層級的「資料未備」畫法，故**只要有一檔持倉的配息不是「已確定」**（不寫、分辨不出不配息還是沒抓到、有丟列、或所選區間起點早於有配息列那幾檔的最舊除息日），整張配息表仍顯示資料未備；`div_kind` 恆為 `unknown`，`HLD-8` 本金類佔比恆為不適用（Q5）。不配息的認定要有「同一輪同一來源認得這個代碼」的證據，沒有就視為未定（GAP-DIV-NONE-EVIDENCE-1） |
| `nav.is_estimated` | 來源不給 | 技術題 T3：即時公布值寫否；**退回舊序列那一支（4.3）不得寫成一般即時值**，須另行標示或不寫 | — |
| `dividend.div_kind` | 無 | 寫 `unknown`（`44` 4.3 已定義此值） | `HLD-8` 的本金類佔比恆為不適用（Q5） |
| `fund_profile.dividend_policy` | 無 | 已裁示（6.1 Q6 下；客戶 2026-09-26 同意，對照表定案） | 對照表對不上時 `dividend_policy` 該格不寫入、顯示 ⬜資料未備（`44` §7.3.2 其二「缺欄照列」），exp 候選清單照列該檔；hld 的 `HLD-2` 也拿不到 `inception_on` |
| `fund_profile.inception_on`、`ccy` | 部分來源有 | 有真值才寫 | 缺的基金不寫列 |
| `fetch_log` 全表 | 無實作 | 待裁示（Q10、Q12） | set 頁 SET-2／SET-6 顯示無紀錄 |

### 2.7 共通：`user_setting` 與 `fetch_log` 的持久化

`44` 5.3 規定「存檔」寫 `user_setting`、「取數」寫取回的列與 `fetch_log`。舊樹的設定落點分類如下（分類敘述，不是窮舉）：

- **行程內**：舊分頁的設定多住在 `st.session_state`（`ui_v2/mkt/page.py::_on_save` 目前也把存檔寫進 `st.session_state["_user_setting"]` 這個替身）。
- **使用者手動匯出匯入**：`ui/helpers/io/json_backup.py`。
- **可持久化的 Sheets 先例**：`repositories/pool_repository.py`、`services/nav_history_gs.py`、`repositories/portfolio_perf_repository.py`、`services/macro/weights_store.py`（總經權重）。
- **本地檔案**：Streamlit Cloud 的檔案系統重開即清空，不是可靠的持久化。

驗證（`44` 的 `user_setting` 鍵名在舊樹沒有被任何程式讀寫）：`git grep -l -E "mkt_window_days|hld_window_start|alo_target_weights" 16eb828 -- '*.py'` → 命中檔全在 `ui_v2/` 或 `tests/ui_v2/` 之下（正控）；加上 `| grep -v -E "^16eb828:(ui_v2|tests/ui_v2)/"` → 無輸出（exit=1）。
⚠️ 這只證明「那幾個鍵名沒被讀寫」，不證明舊樹沒有其他形態的設定表；上面的分類就是為此而寫。

後端選哪裡、分頁怎麼切屬技術題（T4，總管自決）；**會不會在客戶的 Google 帳號裡新建試算表**屬客戶同意事項（Q10）。

### 2.8 接真資料時必須保留的行為

| 行為 | 來源規格 | 接真資料時的具體要求 |
|---|---|---|
| 失敗用 ⛔ 誠實呈現 | `44` 各塊空狀態；`CLAUDE.md` §1 | 轉換層把失敗原文放進 `errors[鍵]`（遮蔽規則待 Q13）；乙類、丙類函式（1.4）要先補出錯誤原文，不能讓頁面只看到空表而誤判成「資料未備」 |
| 缺值不得補值 | `CLAUDE.md` §1；`44` 第四節 | 轉換層不得以 0、空字串、前一筆值、預設幣別、推測幣別、讀取時間補欄；取不到就不寫那一列，並計數被略過的筆數 |
| 舊資料不得冒充新資料 | `CLAUDE.md` §1、§2.4 | 一般情形 `fetched_at` 取 L1 回傳值，L2 不得以當下時間覆寫。**唯一的例外是 `fetch_nav` 退回預存舊序列那一支**：它的 `attrs["fetched_at"]` 是讀檔當下的時間，不是取得時間，轉換層改取 `attrs["cache_updated_at"]`；沒有 `cache_updated_at` 就不寫列。辨識方式：`attrs["source"]` 以 `GitHubActions:cache/nav/` 開頭，或 `attrs` 帶 `nav_quality`。判斷過期看 `nav_quality["stale"]`，不看 `supports_annualized` |
| 新鮮度燈號 | `44` 5.2；`ui_v2/mkt/logic.py::delay_days`（取得日減觀測日，日曆日） | `fetched_at` 必須是真的取得時間（UTC） |
| 不預設任何輸入值 | `44` 1.1 `G3†` | 真資料接上後，觀察窗、門檻、目標比重仍然空白，直到使用者自己填 |
| 頁面只讀四張核心表 | `44` 5.3 | ui_v2 不寫 `holding`／`policy`／`nav`／`dividend`；持倉仍在 Sheets 維護 |
| 修正值不覆蓋原列 | `44` `market_indicator` 主鍵含 `release_date` | 需要持久化才做得到，見 Q12 |

---

## 3. 接的順序與接線架構（客戶 2026-09-26 裁示 Q11 同意方案 A）

> 本節的結論依附於 Q11（放寬舊樹檔案邊界）：客戶 2026-09-26 同意「新增檔可以、既有檔只做 6.3 逐項點名的改動」，附帶條件是 6.3 第二類的 E-1～E-8 要一次做完、一次稽核、一次凍結（見 6.1）。交接檔 §12 的常設規矩是「不碰舊 repo 的 `.py`」，6.3 清單以外的舊樹 `.py` 不得改動。

### 3.1 各頁的量化比較（可驗證）

| 頁 | 用到的第四節表數 | 需要逐檔抓取的表 | 需要的憑證 | 欄位缺口（依第 2 節） | 讀寫使用者資料 |
|---|---|---|---|---|---|
| mkt | 2（`market_indicator`、`user_setting`） | 無 | `FRED_API_KEY`；`FINMIND_TOKEN` 可選 | `leading_index`（無公開出口、無公布日）、`coincident_index`、台灣政策利率、七鍵的 `release_date`／`is_revised` 規則 | 只有設定 |
| set | 5＋`spec` | 依賴其他頁 | 依已接上的來源而定 | `fetch_log` 整張表 | 設定、取數紀錄 |
| alo | 5 | `nav`（僅市值基準） | Sheets 服務帳戶或 OAuth | `holding` 的 `opened_on`、`cost_orig_ccy`、`units_shares`、`last_synced_at`；`policy` 六欄；非美元匯率 | 讀持倉 |
| hld | 6 | `nav`、`dividend` | 同上 | 同 alo，再加 `div_kind`、`nav.ccy`／`dividend.ccy`、`fund_profile.inception_on`（要先有 `dividend_policy`，Q6 下） | 讀持倉 |
| exp | 4 | `fund_profile`、`nav`、`dividend`（母體多少檔就抓多少次） | 視母體來源而定 | 母體定義、`dividend_policy`、`div_ratio_pct` 算式 | 視母體來源而定 |

表數的自驗方式（`16eb828` 上）：alo、hld、exp、set 看 `ui_v2/<頁>/fixtures.py::_dataset` 回傳 dict 裡的表名鍵（fixtures 已於 `75a4e6fc` 搬出 `ui_v2/`）；mkt 的 `ui_v2/mkt/fixtures.py::_dataset` 只帶 `rows`（即 `market_indicator`），`user_setting` 那一張是依 `44` MKT-4 的來源欄計入。

### 3.2 建議順序（依 2.6 重排）

| 順序 | 頁 | 開工前要先裁完的題 | 理由（可驗證） |
|---|---|---|---|
| 0 | 共通基礎 | Q11、Q10、Q13、T4 | 設定存檔後端、欄位契約、隔離守衛改版是四頁共用的前置；沒有存檔後端，任何一頁的「存檔」接上真資料後都會變成假存檔 |
| 1 | mkt（部分鍵） | Q1、Q2、Q3、T1 | 唯一不碰使用者持倉、不需要 Sheets 的一頁。**但它不能整頁一次接完**：依 2.6，七鍵裡只有日頻行情兩鍵在 Q3 裁完後就能寫列，FRED 三鍵要等 T1 的 vintage 取數，MKT-2 兩鍵要等 Q2、Q3。接上的鍵照出數、沒接上的照 `44` 顯示資料未備，頁面不會整頁被擋 |
| 2 | set（只診斷已接上的層） | Q12 | mkt 接上之後，`市場指標` 這一層就有真的取數可以診斷；其他三層誠實顯示無紀錄。放在 alo／hld 之前的理由：那兩頁要等 Q4，而 Q4 會改動客戶的 Sheets 結構，時程不在我方手上 |
| 3 | alo | Q4（含 `last_synced_at` 的對帳定義）、Q8；市值基準另需 Q9 | 依 2.6，Q4 裁示前每一列持倉都寫不進去，**整頁只剩空狀態**。`last_synced_at` 是最容易漏掉的一欄：它唯一的來源 `_持倉總覽` 沒有讀取函式，所以 Q4 必須連同「什麼算一次對帳」一起裁，否則其他欄補齊了仍然寫不進去（已由 U5／R1 裁示（2026-09-27），見 6.1 Q4 末尾 R1）。Q4 裁完後，成本基準只需要 `cost_twd` 與 `bucket`，比 hld 少淨值序列與配息 |
| 4 | hld | Q4、Q5、Q6 下、T3 | 沿用 alo 的持倉轉換，再加淨值序列與配息。**Q6 下也是前提**：`HLD-2` 要用 `fund_profile.inception_on`，而 `fund_profile.dividend_policy` 是不可空欄，其轉換規則已裁示（6.1 Q6 下），對照表對不上的該格不寫入、顯示 ⬜資料未備。`div_kind` 只讓 `HLD-8` 那一欄誠實顯示不適用；`dividend.ccy` 仍須來源自報，與持倉手填意思相同才寫、標籤用持倉手填（2.6）；通過核對的基金照寫，只要有一檔不是「已確定」，hld 整張配息表仍顯示資料未備；所選區間起點早於有配息列那幾檔的最舊除息日時同樣整張顯示資料未備，不配息的認定要有本輪同一來源認得這個代碼的證據（詳 §2.6） |
| 5 | exp | Q6、Q7 | 母體（Q6 上）、配息方式（Q6 下）、配息佔比算式（Q7）三件皆已裁示（客戶 2026-09-26 同意，見 6.1）；實作現況 NV |

### 3.3 接線架構（寫給總管審；`CLAUDE.md` §8.1 六步）

**候選方案比較**

| 方案 | 做法 | 與 `CLAUDE.md` §8.2 的關係 | 與交接檔 §12「不碰舊 repo 的 `.py`」的關係 | 評估 |
|---|---|---|---|---|
| A：經 L2 新轉換層 | 新建一個 L2 模組，呼叫 L1、把結果轉成第四節表列；ui_v2 只經由每頁一個 `source.py` 碰到它 | 合規：L3 → L2 → L1 | **需要放寬**：新建舊樹模組，並需改到幾支既有 L1（見 Q11 清單） | 本組建議；客戶 2026-09-26 裁示 Q11 同意，已採用 |
| B：ui_v2 自建 adapter 直呼 L1 | adapter 放在 `ui_v2/` 底下，直接 import `repositories.*` | 違反「L3 不得直呼 L1」，需擴大 附錄 C 的 `EX-PASSTHRU-1` | 不新建舊樹檔，但錯誤出口與分頁吞例外的問題仍要改既有 L1 | 不建議 |
| C：沿用既有 L2 門面 | 呼叫 `services/fund_service.py::get_latest_vix` 之類 | 合規 | 不必改 | 不足：這類門面只回單一數值或 `None`，吞掉錯誤原文（1.4 丙類），也不給序列 |

既有先例，照實寫：`ui/views/page_02_health.py` 在模組頂端只 import `streamlit` 與 `ui.helpers` 系列，檔頭自陳「本檔禁 import `repositories/**`」；函式內另有延遲 import，對象含 `services.*`、`shared.signal_thresholds`、`ui.components.mutual_exclusion`、`ui.helpers.fund.checkup` 與 `ui.helpers.fund_grp_health.*`。**其中 `ui/helpers/fund_grp_health/ai.py` 內 import `repositories.news_repository`**，所以那一頁是「本檔不直接 import」，不是「整條呼叫鏈不經過 L1」。方案 A 若要比它嚴，隔離守衛就要看整條鏈，見 3.5。

**第 1 步｜單一職責**：把舊樹 L1 取回的資料，轉成 `44` 第四節表格形狀的列（附 `fetched_at` 與失敗原文），交給 ui_v2 各頁既有的 `logic.build_page_model`；轉換層不做任何判定、不算任何指標。

**第 2 步｜模組切分**（名稱皆為暫定）

| 模組 | 層 | 職責 |
|---|---|---|
| `services/v2_tables/`（新） | L2 | 每張表一個轉換函式；回傳 `{"rows": [...], "errors": {...}}`。本身不發請求、不碰檔案，只呼叫 L1 並轉形 |
| `services/v2_tables` 內的欄位契約 | L2 | 第四節八張表的欄名與不可空欄清單，出口前逐列檢查。**真相源是 `44`，不是這份契約**：契約是 `44` 的鏡像，另寫一條測試比照 `tests/ui_v2/test_set_logic.py` 對 `ui_v2/set/fixtures.py::SPEC_TABLES` 的做法，從 `44` 逐欄重抽比對，漂了就紅。L2 不得 import `ui_v2`（上行），所以不能直接共用 `SPEC_TABLES` |
| 設定與取數紀錄的讀寫（新） | L1 | `user_setting`、`fetch_log`（與 Q12 若裁定落地的 `market_indicator`）的持久化；形態比照 附錄 C 的 `EX-CRUD-1`，但 ui_v2 仍經 L2 呼叫 |
| Q4 那兩張 `_` 分頁的讀取（新） | L1 | 讀持倉補充與保單資料兩張分頁；Sheets 讀取的短期快取放在這一層（4.4） |
| `ui_v2/<頁>/source.py`（新，每頁一檔） | L3 | 組出該頁 `build_page_model` 需要的資料參數；接存檔與重新取數的後端。**只由 `app_<頁>_live.py` import，`page.py` 不 import 它**。真正的理由：`source.py` 經 `services.v2_tables` 會連到 `repositories.fund.*`，而 `repositories/fund/sources.py`、`fund_orchestration.py`、`nav_metrics.py` 都在模組頂端 `from bs4 import BeautifulSoup`；交接檔 §2 量測的驗收 venv（stvenv）沒有 `bs4`、也沒有 `pandera`，`page.py` 一旦 import 它，五支 `test_*_page.py` 在那個 venv 裡會在 import 階段就炸。（系統 lane 不受影響：五支 `test_*_page.py` 都有 `pytest.importorskip("streamlit")`，系統直譯器沒有 streamlit，整檔跳過。hld、exp 的字面守衛擋的是 `from services.` 這類字樣，`from . import source` 不會命中，所以那不是理由。）⚠️ 本組這一輪用的驗收 venv 有 `bs4`、`pandera`，與交接檔記載的 stvenv 不同，所以「會炸」是依交接檔推得，本組沒有在 stvenv 實跑 |
| `ui_v2/app_<頁>_live.py`（新，每頁一檔） | L3 | **正式入口**：import 本頁 `source`，把載入函式傳給 `page.render(...)`。原示範入口 `ui_v2/app_<頁>.py`（fixtures ＋ `?scenario=`）已於 `1cdaaa9e` 退役 |
| 既有 `logic.py`／`fixtures.py`／`theme.py` | L3 | `fixtures.py` 不動（現況：已於 `75a4e6fc` 搬出 `ui_v2/`）；`logic.py` **要動**（示意字樣寫在裡面，見 3.4）；`theme.py` 不動 |

**第 3 步｜資料流**

```
外部來源
  → L0 infra/proxy.py::fetch_url（退避 infra/source_backoff.py）
  → L1 repositories/...（既有快取；新的 Sheets 讀取在這一層加 60 秒手動快取）
  → L2 services/v2_tables/...（轉成第四節表列＋失敗原文＋fetched_at；不另疊快取，見 4.4；例外兩處：exp_universe、exp_nav，見本圖下方註記與第 8 節 (t)）
  → L3 ui_v2/<頁>/source.py（組參數；不放快取，見 4.4）
  → ui_v2/<頁>/logic.py::build_page_model
  → ui_v2/<頁>/page.py 渲染
```

⚠️ **上圖 L2 那一行「不另疊快取」有兩處有意識的偏離（exp_universe、exp_nav；見第 8 節 (t)）**（日期 2026-10-13，exp_nav 於 2026-10-14 加入；決策者：AI 總管；依據：標的探索正式模式第一批的稽核 L 回修）。下列各點講的是 exp_universe 那一處；exp_nav 的內容、理由、TTL 與撤銷條件在第 8 節 (t)。
- **偏離內容**：`services/v2_tables/exp_universe.py` 在 L2 快取選股池代碼（只快取成功結果，TTL 取 `shared.ttls.TTL_1HOUR`），失敗冷卻沿用 L1 的同一把冷卻鑰匙（`infra.gspread_retry`）；為此 L2 綁了 L1 的一個私有函式 `repositories/pool_repository.py::_pool_backoff_ident`；另用公開型別 `LocalJsonPoolStore`（列在該檔 `__all__`）判斷「本機暫存檔不當母體」。⚠️ L1 另有一份 30 分鐘的 `_cached_pool_map`（補淨值查表用），與本頁 1 小時的代碼快取各自過期，**兩邊可能短暫看到不同版本的選股池**。
- **理由**：標的探索每一次互動都會重跑載入，L1 `list_pool()` 本身沒有快取（`_cached_pool_map` 是另一支、回的是補淨值查表用的 map），不快取就每次重跑都打一次 Google Sheets、失敗也不退避；而本批的檔案邊界不動 L1。
- **撤銷條件**：日後有任務動到 L1 `repositories/pool_repository.py` 時，把「只快取成功的代碼讀取」與一支**公開**的冷卻鑰匙函式移回 L1，撤掉 L2 這份快取與對私有函式、具體型別的依賴，本註記同時移除。
- **畫面交代**：`EXP-2` 說明行寫出選股池讀取時間（台北時間）與最長更新間隔；B 線目前沒有清除這份快取的入口，只能等過期或重啟程式。
- **快取集中在 L1 是原則**（免得各層各疊一份、清不乾淨）；本批的檔案邊界不動 L1，而 L1 沒有可用的快取，所以才有這處偏離。

**第 4 步｜依賴方向**：`ui_v2.app_<頁>_live` → `ui_v2.<頁>.source` → `services.v2_tables` → `repositories.*` → `infra.*`／`shared.*`；`ui_v2.app_<頁>_live` 另 import `ui_v2.<頁>.page`，把載入函式傳進去。單向，無上行 import。`ui_v2` 各頁之間仍互不 import。

**第 5 步｜失敗降級**

- 一律 fail loud：L2 轉換層在來源失敗時回 `rows=[]` 並把原文放進 `errors`，頁面照 `44` 顯示 ⛔ 與原文。
- **正式路徑不得呼叫 fixtures**。`app_<頁>_live.py` 與 `source.py` 不得 import `fixtures`；fixtures 只經既有的 `app_<頁>.py`（示範入口）與測試進入 `page.py`，示範模式照舊標示示意值。
- 乙類、丙類函式要先補錯誤出口（1.4）；補好之前，轉換層只能寫「來源回傳空值，原因未提供」這種如實但較弱的訊息，不得自行編造原因。
- `fetch_nav` 退回預存舊序列（4.3）：以 `attrs["source"]` 前綴或 `nav_quality` 辨識；`fetched_at` 改用 `cache_updated_at`；`nav_quality["stale"]` 為真時標成舊資料，不得當成當日即時值交出去。
- 來源在冷卻中時，轉換層把冷卻狀態（`infra/source_backoff.py::should_skip`、`infra/gspread_retry.py::should_skip_gspread` 的回傳）寫進錯誤原文，讓使用者看得出是「暫停重試」而不是「來源沒資料」。

**第 6 步｜自評過度設計**

| 項目 | 判定 |
|---|---|
| 通用的「來源外掛註冊表」 | **先不做**。每頁只寫它用得到的轉換函式 |
| 背景預抓、排程 | **先不做**。沿用既有 L1 快取 |
| 修改既有 L1 的回傳型別 | **先不做**。錯誤出口以「新增旁路輸出」（比照 `_finmind_business_indicator` 的 `error_out` 參數）處理，不改既有呼叫端看到的回傳值；逐支列入 Q11 |
| 八張表的落地保存 | **不列在這裡**：它不是過度設計的取捨，是與 `44` 5.3 的矛盾，另送 Q12 |

### 3.4 `page.py`（與 `logic.py`）要改的東西，逐項

| # | 項目 | 現況（`16eb828`） | 要改成 | 屬不屬於 `CLAUDE.md` §-1.5.4 要先出草稿的版面或文案變更 |
|---|---|---|---|---|
| 1 | 資料從哪來 | 五頁 `page.py` 各自呼叫 `fixtures` | `page.render` 加一個選填的載入函式參數；沒傳時照舊用 fixtures（既有示範入口與測試不受影響），`app_<頁>_live.py` 傳入 `source` 的載入函式 | 否（不改畫面） |
| 2 | 資料與 UI 狀態拆開 | hld 的情境帶 `fields`（輸入欄狀態）；exp 的情境帶 `compare_checked`、`watch_checked`，部分情境另帶 `draft_rules`（`EXP-1` 條件欄的當下內容，與 `user_setting` 裡的已存值 `exp_filter_rules` 不同）；hld 的 `open_fund` 另由 `st.session_state` 傳 | 正式路徑的 UI 狀態只來自 `st.session_state` 與 `user_setting`，`source.py` 只交資料 | 否 |
| 3 | 存檔後端 | mkt `_on_save` 寫進 `st.session_state["_user_setting"]`；`ui_v2/set/page.py` 檔頭自陳「存檔」「重新取數」兩種按鈕沒有後端；各頁以 `?savefail=1` 模擬寫入失敗 | 接 `source.save(...)` → L2 → L1 的設定存檔；失敗照現有 `save_errors` 外形回傳 | 否（`44` 已訂存檔失敗的畫面） |
| 4 | 重新取數後端 | 無 | 經 L2 包一層清快取。兩個候選：`infra/cache.py::clear_all_caches` 清 `_CACHE_REGISTRY` 裡登記過的快取 —— **其中包括 `infra/source_backoff.py` 的冷卻狀態**（該模組以 `_BackoffRegistryProxy` 登記進同一張表），按一次就解除所有來源的冷卻；`global_refresh_all` 先做同一件事，再清 `_ST_CACHE_REGISTRY` 裡登記過的 `st.cache_data`（沒登記的不清，本組在 `repositories/pool_repository.py` 沒有看到 `_cached_pool_map` 登記）、清磁碟快取目錄與 `_FUND_SNAPSHOT`，**只有在傳入 `session_state` 時**才刪 `_GLOBAL_REFRESH_SESSION_KEYS` 列名且不在保留清單內的鍵；它明文不清 `data_cache/`。兩者清的都是**整個行程**的快取 | 否；選哪一個列技術題 T5 |
| 5 | 情境機制 | `?scenario=`、各頁 `fixtures.ALL_SCENARIO_NAMES`／`SCENARIO_LABELS`（mkt 為 `all_datasets()` 的鍵），**畫面上印出「情境 …」標籤** | 正式入口不帶；示範入口已退役 | **是**：移除一段畫面上可見的文字。它是示範用的標籤、不在 `44` 裡，本組判為「回到 `44` 規格」，但依 §-1.5.4「分不清時從嚴」，列入草稿審 |
| 6 | 示意字樣 | mkt 頁首「資料為假資料（示意值）」；hld、exp 頁首各有一行假資料說明，且兩頁的 `ui_v2/hld/logic.py::hinted`、`ui_v2/exp/logic.py::hinted` 在數字後加「（示意）」；alo 的 `ui_v2/alo/logic.py::PAGE_HINT_NOTE`／`HINT_NOTE`、set 的同類說明行 | 正式入口不帶示意字樣；需要在 `logic.py` 加一個開關（`logic.py` 因此要動） | **是**：`ui_v2/hld/logic.py` 註明「草稿逐字要求：螢幕上每一個數字後面都帶（示意）」，拿掉等於改動已拍板草稿的文字，須出草稿等客戶拍板 |
| 7 | 新出現的文案 | 無 | 例如「來源冷卻中」「憑證已遮蔽」「舊資料」這類 `44` 沒有逐字訂的說明 | 純 UX 措辭（不改資料語意、投資語意、公式、門檻、來源、寫入範圍）內部自決，不需逐句送客戶核准；仍受 `docs/DECISIONS.md` `DEC-2026-10-19-01` 第 2 項七條限制約束（日期 2026-10-19；決策者：客戶）。文案不能由組內隨意擬定的用意，由那七條限制承接 |

現況：`app_<頁>_live.py` 是正式入口（3.3）；示範入口 `ui_v2/app_<頁>.py` 已於 `1cdaaa9e` 退役，第 5、6 項的情境機制與示意字樣隨之不在正式路徑上（`1cdaaa9e` 變更了 `ui_v2/*/page.py`；各頁畫面細節現行 main 重驗：NV）。

### 3.5 隔離守衛：現況與改法

**`16eb828` 上的現況（本組逐檔讀過；fixtures 與示範入口之後已退役，下表是當時的量測）**

| 頁 | 測試 | 掃哪些檔 | 怎麼掃 | 新增 `source.py` 會不會被掃到 |
|---|---|---|---|---|
| alo | `tests/ui_v2/test_alo_logic.py::test_六個檔都沒有import舊repo或網路或姊妹頁` | 寫死在 `_ALL_SOURCE_FILES` 的六個檔（`__init__.py`、`fixtures.py`、`logic.py`、`theme.py`、`page.py`、`app_alo.py`），並斷言清單長度 ＝ 6 | AST，換算絕對模組名後比對 `_OLD_ROOTS`、`_NET_ROOTS`、`_SISTER_PAGES` | **不會**：清單寫死，新檔不在裡面 |
| set | `tests/ui_v2/test_set_logic.py` 同名測試 | 同上（`app_set.py`） | 同上 | **不會** |
| hld | fast lane：`tests/ui_v2/test_hld_logic.py::test_logic零streamlit與零舊repo_import`、`test_fixtures零網路字表`；slow lane：`tests/ui_v2/test_hld_page.py::test_page沒有import舊repo模組也沒有網路字表`、`test_進入點沒有import舊repo模組` | fast lane：前者只掃 `logic.py`，後者掃 `logic.py`、`fixtures.py`、`theme.py`；slow lane：`page.py` 與 `app_hld.py` | 字面子字串比對（兩條 lane 相同）；slow lane 對 `page.py` 另擋網路套件字樣，對 `app_hld.py` 只擋舊樹前綴 | **不會** |
| exp | fast lane：`tests/ui_v2/test_exp_logic.py::test_logic與fixtures與theme都沒有import_streamlit或舊repo或網路`；slow lane：`tests/ui_v2/test_exp_page.py::test_page沒有import舊repo模組也沒有網路字表`、`test_進入點沒有import舊repo模組` | fast lane：`logic.py`、`fixtures.py`、`theme.py`；slow lane：`page.py` 與 `app_exp.py` | 字面子字串比對（兩條 lane 相同）；slow lane 對 `page.py` 另擋網路套件、`socket` 與姊妹頁字樣 | **不會** |
| mkt | fast lane：`tests/ui_v2/test_mkt_logic.py::test_logic與fixtures都沒有import_streamlit或舊repo模組`；slow lane：`tests/ui_v2/test_mkt_page.py::test_page沒有import舊repo模組` | 前者掃 `logic`／`fixtures`／`theme`；後者掃 `page.py` | 前者只擋 `import streamlit`／`import pandas`／`import numpy`（測試名寫「舊 repo 模組」但字表沒有）；後者以字面比對擋 `from ui.`、`from services.`、`from repositories.`、`from shared.`、`from infra.`、`import fund_fetcher` | **不會**；mkt 的 `logic`／`fixtures`／`theme` 在 fast lane 沒有舊樹 import 守衛，也沒有網路套件守衛 |

結論：五頁的守衛**各自不同、射程不一**，沒有一頁的守衛會自動把新增檔納入；hld、exp、mkt 三頁對 `page.py`（hld、exp 另含進入點）的 import 守衛只在 slow lane。

**改法**（已實作為 `tests/ui_v2/test_ui_v2_live_import_guard.py`，該檔檔頭自陳依本節；是否涵蓋下列白名單全部條目：現行 main 重驗：NV）

- **新增一支測試**（不改既有測試的斷言），放 fast lane：五頁一律用同一支 AST 掃描、fail-closed 的逐檔白名單；掃描母體取「`ui_v2/<頁>/` 底下全部 `.py` ＋ 該頁 `app_*.py`（含 `app_<頁>_live.py`）」，不用寫死的清單；每一檔只能 import 它白名單裡的模組，**不在白名單就紅**。
- 白名單的形狀：只有 `app_<頁>_live.py` 可以 import 本頁的 `source`（`page.py` 不可，理由見 3.3 的 `source.py` 那一列）；只有 `source.py` 可以 import `services.v2_tables`（逐模組列名，不開整個 `services`）；`app_<頁>_live.py` 與 `source.py` 不得 import `fixtures`；網路套件（`_NET_ROOTS` 那一組）在 ui_v2 內一律不在白名單上。

**第 5 節第 9 條的處置**：該條（不刪 fixtures、不改既有 ui_v2 測試的斷言、示範入口沿用既有 `app_<頁>.py`）在第一階段成立的五個條件是 (1) `app_<頁>.py` 與它的 docstring 不動；(2) `page.render` 新增的載入參數選填、預設行為與當時逐字相同；(3) `page.py` 不 import `source`，也不 import 任何在 import 時會連到 `repositories.fund.*` 的模組 —— 否則在缺 `bs4`／`pandera` 的驗收 venv 裡，五支 `test_*_page.py` 會在 import 階段失敗（理由見 3.3 的 `source.py` 那一列）；(4) `logic.py` 的示意字樣開關預設為開；(5) 為正式模式新增的分支與字串，不得寫進會被既有字面掃描命中的字樣。這是讀程式碼推得的，本組沒有實際改一版去跑。示範入口與 fixtures 已於 `1cdaaa9e`、`75a4e6fc` 退役，該條與其五個條件自此不再適用；其中「`page.py` 不得 import `source`」仍由上述 `tests/ui_v2/test_ui_v2_live_import_guard.py` 的白名單執行。正式模式「真的不碰 fixtures」的執行期證據見 4.7 第 4 點。

- 另加一條「整條呼叫鏈」的守衛：`services/v2_tables` 只准 import `repositories.*`、`shared.*`、`infra.*`、標準函式庫與 `pandas`，並納入既有 `tests/test_services_purity_contract.py` 的白名單體系。`pandas` 用於處理 L1 回傳的序列與時間戳（`tests/test_services_purity_contract.py` 的白名單本來就含它，`services/v2_tables/market_indicator.py` 檔頭已寫明；決策者：AI 總管，2026-09-26）；`infra.*` 實際只准純度白名單列名的子模組，冷卻狀態因此改經 6.3 N-5 的 L1 檔讀取。

---

## 4. 風險清單

### 4.1 憑證

| 風險 | 現況（本組讀過的） | 對策方向 |
|---|---|---|
| secrets 鍵名 | `FRED_API_KEY`；`FINMIND_TOKEN`（讀取點分散：`ui/helpers/macro/ndc.py`、`ui/tab1_macro.py`、`ui/tab1_macro_longterm.py`、`ui/tab5_data_guard.py`、`ui/views/page_01_macro.py`，全在 L3）；`google_service_account`（可以是 TOML 表格，也可以是 JSON 字串，`repositories/pool_repository.py::_sa_present` 兩種都收）；`[google_oauth]` 區段（`ui/helpers/io/oauth_state.py` 讀取）；`POLICY_SHEET_ID`、`NAV_SHEET_ID`、`POOL_SHEET_ID`；`PROXY_URL` 或 `[proxy]` 區段 | L2 轉換層統一讀取，不要再增加第六個 `FINMIND_TOKEN` 讀點 |
| 寫死的試算表 ID 預設值 | `services/nav_history_gs.py::_NAV_SHEET_ID_DEFAULT`、`repositories/pool_repository.py::_POOL_SHEET_ID_DEFAULT` —— secret 沒設時會連到檔內寫死的那一本 | ui_v2 的設定頁要能顯示「目前讀的是哪一本、是不是預設值」，否則使用者分不出是讀到自己的還是讀到預設的 |
| 選股池的退回條件 | `get_pool_store`：沒有服務帳戶也沒有注入 OAuth → 退回本地 JSON | 退回時必須大聲顯示（`pool_backend_status` 已提供判斷） |
| 缺 key 的呈現 | `fetch_fred` 缺 key 回空表且不標失敗 | 轉換層先檢查 key，缺 key 直接寫成錯誤原文「未設定 FRED_API_KEY」 |
| 服務帳戶權限 | 服務帳戶必須被加為各試算表的編輯者或檢視者（`repositories/pool_repository.py` 檔頭有記載） | 設定頁要能顯示「讀不到」與「沒權限」的區別 |
| OAuth 與服務帳戶兩條路 | `ui/tab3_portfolio.py` 內有「有服務帳戶就優先用它」的規則 | ui_v2 沿用同一條規則，不另立一套 |
| 多個 app 的 secrets | 五個進入點若在 Streamlit Cloud 各開一個 app，secrets 是分開設定的 | 部署形態查不到，見 4.8 |

### 4.2 速率限制與退避

- 既有機制：`infra/proxy.py::fetch_url`（單次呼叫內 429 退避 2／4／8 秒）＋ `infra/source_backoff.py`（跨呼叫的 host 冷卻）＋ `infra/gspread_retry.py`（Sheets 配額重試與冷卻）＋ `fundclear_offshore.py` 自帶節流。
- **Sheets 配額**：Streamlit 每次互動都會從頭重跑整支腳本，`source.py` 因此每次重跑都會被呼叫。`load_all_policies_v2` 沒有快取，每呼叫一次要讀 2＋N 次（開試算表 1 次、列分頁 1 次、N 張保單分頁各 1 次）。以 `repositories/snapshot_repository.py` 註解記載的每使用者每分鐘 60 次計，五張保單分頁時每次重跑 7 次讀取，一分鐘內重跑約 9 次就會撞到上限；撞到之後 `with_quota_retry` 會在同一次呼叫內等待重試，畫面卡住。
- **連按「重新取數」會繞過退避**：3.4 第 4 項的兩個候選都會清掉 `infra/source_backoff.py` 的冷卻狀態（它以 `_BackoffRegistryProxy` 登記在 `_CACHE_REGISTRY` 裡），使用者連按幾次，就等於連續解除冷卻、連續打同一個已經在限流的來源。對策：來源在冷卻中時，「重新取數」按鈕停用，並以 `44` 5.3 既有的停用原因欄寫出「某來源冷卻中、還剩幾秒」；或讓「重新取數」只清資料快取、不清冷卻狀態（技術題 T5）。停用原因的文字是新文案，依 3.4 第 7 項處理。
- **exp 逐檔抓取**：母體若是上百檔、逐檔呼叫 `fetch_nav` 與 `fetch_div`，一次載入就可能觸發 MoneyDJ 或代理的限流，接著整個 host 被冷卻，連帶讓 hld、alo 也拿不到淨值。**對策不能改變區塊內容**（`44` EXP-2 的「最近淨值」「近 12 個月配息佔淨值比」兩欄一定要有值或誠實的不適用），所以只能從**母體大小**下手，併入 Q6 上半。

### 4.3 失敗處理

- 乙類、丙類函式（1.4）是最大風險：頁面會把「抓失敗」誤判成「資料未備」，違反 `44` 對系統錯誤要顯示紅色與原文的要求。
- **分頁被略過**：`load_all_policies_v2` 與 `load_all_policy_worksheets` 的單一分頁失敗被 `continue` 略過，持倉**少一張保單而沒有任何提示** —— 這是會算錯配置比重的那一種失敗；`load_all_policy_worksheets` 還會把這個缺了分頁的結果快取 60 秒。接 alo 之前必須先讓它把失敗分頁名交出來（列入 Q11 的改動清單）。
- **看起來像成功的舊資料**：`fetch_nav` 即時網址全敗時退回 `cache/nav/<代碼>.json`，這份非空序列被 `_daily_cache` 當成成功結果快取到當日結束。它**辨識得出來**：`repositories/fund/sources.py::_src_cache_files` 在 `attrs` 放 `source`（`GitHubActions:cache/nav/<代碼>.json`）、`cache_updated_at`、`nav_quality`、`supports_annualized`，所以不必改 `fetch_nav`，L2 讀 `attrs` 就能判讀。⚠️ 兩個容易讀錯的地方：(a) `supports_annualized` 只反映筆數不足與序列稀疏（`shared/data_quality.py::assess_nav_cache_quality` 內以 `usable and not sparse` 算出），**與過期無關**；判斷過期要看 `nav_quality["stale"]`（最新資料點距今超過 `MJ_FRESH_DAYS_YELLOW`）。(b) 這一支的 `attrs["fetched_at"]` 是讀檔當下的時間，取得時間要看 `cache_updated_at`（2.8）。
- `services/fund_service.py` 的 `_RF_ANNUAL` 預設 4%：本規劃不走舊樹 L2 指標，不受影響；若日後有人改走 `calc_metrics`，要注意這個預設值。

### 4.4 快取中毒與快取放哪一層

- 既有 L1 多數已改為「只快取成功結果」，但有**照常快取失敗的已知支線**：`fetch_fred` 的 404、407、「回 200 沒有觀測」、「回 200 但 JSON 解析失敗」（30 分鐘）；`fetch_usdtwd_series` 上游拋例外那一支（10 分鐘）；`fetch_ndc_signal_history` 帶 `error` 的結果（15 分鐘，`EXCEPTIONS.md` 查不到登記）；`load_all_policy_worksheets` 缺分頁的結果（60 秒）。轉換層要把這些情形寫成不同的原文，並在 SET 頁可見。
- **快取放哪一層**：
  - 外部 HTTP 取數的快取**只放在 L1**（沿用既有 TTL）。L2 轉換層**不另疊一層**，否則會與 L1 的 TTL 失準，並把 L1 刻意不快取的失敗鎖住。例外兩處（exp_universe、exp_nav；見第 8 節 (t)）：2026-10-13 起 `services/v2_tables/exp_universe.py` 在 L2 快取選股池代碼 —— 只快取成功、讀取時間照實交出、失敗沿用 L1 冷卻鑰匙；L1 `list_pool()` 本身沒有快取，所以沒有 TTL 可失準、也沒有被刻意不快取的失敗會被鎖住。內容、理由與撤銷條件見第 3.3 節第 3 步資料流圖下方的註記；決策者：AI 總管。
  - Sheets 讀取目前沒有可用的快取（`load_all_policies_v2` 無），而 4.2 的配額問題又必須解決：快取放在 **L1**，就加在 `load_all_policies_v2` 本身（6.3 E-1），比照 `repositories/policy/v2.py::load_all_policy_worksheets` 的 60 秒手動快取先例（`gspread.Client` 不可雜湊，所以用模組層 dict），但鍵要改成「登入者＋試算表 ID」，不能只用試算表 ID —— OAuth 模式下不同登入者的讀取權限不同；**只快取成功的結果，有任何一張分頁被略過就算失敗、不快取**；「存檔」或「重新取數」時清掉。⚠️ **不能拿 `load_all_policy_worksheets` 代替**：它雖然已有 60 秒快取，讀的卻是 v1 欄位（`_records_to_policy_df` ＋ `repositories/policy/_helpers.py::ALL_COLS`），v2 分頁的 `fund_code`、`units`、`avg_nav` 等欄不在其內。**不放 L3**：v3 `01` 規定 UI 層不得私自存放原始資料，而 `EX-UICACHE-1` 的射程只到 `ui/**` 的 `@st.cache_data`，ui_v2 不在其內。
- `fetched_at` 必須取自 L1 回傳，不能在 L2 用當下時間覆寫 —— 快取命中時覆寫會讓舊資料看起來是新的。例外見 2.8（`fetch_nav` 退回預存舊序列那一支改取 `cache_updated_at`）。

### 4.5 時區與 T+1

- `44` 規定時間欄存 UTC、日期欄不帶時間；`ui_v2/mkt/logic.py::STORAGE_TIMEZONE` 為 UTC。
- `_daily_cache` 以台灣日曆日為界；FundClear、TDCC、MoneyDJ 的日期是台灣時間。Yahoo 日線以**回應自報的交易所時區**（`meta.exchangeTimezoneName`）切日：匯率（`USDTWD=X` 等）為 `Europe/London`，已收盤的日 K 時間戳＝倫敦當地 00:00（最後一根盤中值例外）；`^VIX` 為 `America/Chicago`，時間戳＝芝加哥當地 02:00。觀測日一律取該交易所時區的當地日期（規則與開閘條件見第 8 節 (i)）。（**有意識的政策變更；日期 2026-10-13；決策者：客戶（觀測日以來源自報交易所時區為準）**。Yahoo 的日期不是台灣時間，不能與 `_daily_cache` 的台灣日曆日混用；它也不是美東時間。依據：探測報告：分支 `probe/fx-obs-date-results` 的 `results/20261013T185433Z_run38450455092/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261013T185433Z_run38450455092_report.json.gz`）（GitHub Actions run `38450455092`，執行 SHA `2488ffa`）；匯率時間戳的修正（已收盤日 K、最後一根盤中值例外）：2026-10-14，決策者：AI 總管，依稽核 N／M。）
- 淨值 T+1~T+3、週末假日無列是正常狀態（`44` `nav` 表「不補列」），轉換層不得補列。⚠️ `services/fund_service.py::get_fx_rate_by_date` 為了查表方便，會把匯率**逐日補值**（週末沿用前一交易日，該處自註為無未來資料）；若 Q9 裁定用它，那是查表用的中間結果，**不得**把補出來的日期寫成 `market_indicator` 的列。
  ⚠️ **已知、待另案（2026-10-14 登記，只登記、不改程式）**：`services/fund_service.py::get_fx_rate_by_date` 以 `str(idx)[:10]` 取時間戳的世界協調時間日期；倫敦夏令期間匯率日 K 時間戳落在世界協調時間前一天 23:00，照此可能前視一天（拿到的是下一個倫敦交易日的值）。⚠️ 這一條只有稽核 M 的機制推演，**沒有實測**；本分支（觀測日改交易所時區）不動該函式。
- **公布日**：若拿 FRED 預設回傳的 `realtime_start` 當 `release_date`，可能整批寫成查詢當天（1.3 出入 2）；FRED 那一半已由 #945 的 `repositories/macro/fred_vintage.py` 處理；FinMind 景氣指標沒有公布日欄位，處置見 2.6。

### 4.6 單位陷阱（`CLAUDE.md` §4.1）

| 陷阱 | 本規劃的具體位置 |
|---|---|
| 百分比與小數 | `alo_target_weights` 用 0~1 比例；`div_cash_pct` 是 0~100；`credit_spread_pct` 以百分點顯示 |
| 原幣與新臺幣 | `cost_orig_ccy` 與 `cost_twd` 不可互換；非美元持倉沒有對應匯率鍵（Q9） |
| 匯率方向 | `fx_twd_per_usd` 是「新臺幣／美元」；FRED 的 `DEXUSEU` 是反向（美元／歐元），若日後補歐元匯率要注意 |
| 單位字面值不一致 | mkt fixtures 寫 `新臺幣／美元`、alo fixtures 寫 `TWD/USD`；轉換層只能輸出一個，以 mkt 的 MKT-3 宣告為準 |
| 預設幣別與推測幣別 | `_correct_currency` 依名稱推測（1.3 出入 5、6）；多數 meta 路徑在 `16eb828` 預設 USD、Allianz 預設 TWD，#923 起這些缺值預設已改為空字串（見 1.3 出入 5）。**轉換層一律不收**預設與推測的幣別，只收來源自報或使用者手填 |
| 沿用持倉幣別 | `nav.ccy` 可收持倉列的使用者手填幣別（該欄語意就是計價幣別）；`dividend.ccy` 仍**不得拿持倉幣別冒充**：來源必須自報；自報值與持倉手填意思相同時，標籤用持倉手填值，不同或認不出 → 該檔配息不寫（配息幣別可能與計價幣別不同，這個風險由「不同就不寫」擋下）；覆蓋期間閘門與「不配息要有認得代碼的證據」兩條詳 §2.6（2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示＋commit 756242a8）。處置見 2.6 |
| 空白變 0 | `_norm_float`（`_Ledgers`）、`parse_invest_twd`（保單分頁） |
| 交易日與日曆日 | mkt 觀察窗是日曆日（`days_calendar`）；舊樹年化用 252 交易日 |

### 4.7 測試策略（CI 不打真網路）

- 現況：`tests/conftest.py` 沒有任何阻斷網路的機制（`git grep -c socket 16eb828 -- tests/conftest.py` → 無輸出；正控 `git grep -c socket 16eb828 -- tests/ui_v2/test_alo_logic.py` → 2 行命中）。CI 目前靠的是「測試沒有去呼叫」，不是「呼叫會被擋」。
- 建議分三層：
  1. **轉換層單元測試**：以錄好的 L1 回傳值（DataFrame、list、錯誤字串、退回舊序列那一支）當輸入，驗證輸出列符合第四節欄位契約、缺值列被略過並計數、錯誤原文照 Q13 的規則保留或遮蔽。
  2. **接縫測試**：`source.py` 的輸出丟進既有 `logic.build_page_model`，與 fixtures 走同一批判準。
  3. **網路阻斷**：新增的測試以 fixture 把對外連線換成立即失敗；**必須放行 loopback**（`127.0.0.1`、`localhost`），因為 `tests/ui_v2/_ui_v2_chromium.py::streamlit_server` 與瀏覽器測試要連本機起的 Streamlit 行程。
  4. **正式模式不碰 fixtures 的執行期測試**：把本頁的 `fixtures` 模組換成一個「任何屬性存取都拋錯」的替身，再以一個 stub 載入函式（回傳一份最小的合法資料）呼叫 `page.render(...)`；只要正式模式的任何一條路徑讀了 fixtures，測試就紅。這一條補的是 import 掃描抓不到的東西：`page.py` 本來就 import `fixtures`（示範模式要用），所以「有沒有 import」不能證明「正式模式有沒有呼叫」。需要 streamlit，歸 slow lane。（fixtures 已於 `75a4e6fc` 退役；各頁 `tests/ui_v2/test_*_live_page.py` 檔頭自陳依本點，現行 main 的測試是否仍以 fixtures 替身實作：現行 main 重驗：NV。）
- 既有 `tests/ui_v2/test_*_logic.py` 與 `test_*_page.py` 繼續吃 fixtures。

### 4.8 部署形態

- `ACCEPTANCE.md` 在 `16eb828` 時記載五頁各以 `streamlit run ui_v2/app_<頁>.py` 啟動 —— 也就是**五個獨立行程**（該示範入口已於 `1cdaaa9e` 退役；現行啟動形態與部署：現行 main 重驗：NV）。1.2 列的快取、`infra/source_backoff.py` 的冷卻狀態、`load_all_policy_worksheets` 的手動快取，全部住在各行程的記憶體裡，**五頁之間不共享**：mkt 剛把 FRED 冷卻起來，alo 那個行程不知道，照打。
- 若日後改成單一 app 多頁，則共享快取，但 3.4 第 4 項的「重新取數」會連帶清掉同行程裡所有頁（含舊 `app.py`，若同行程）的快取。
- Streamlit Cloud 上 ui_v2 是否已經或將要部署、以什麼形態部署，**查不到**（repo 內除 `ACCEPTANCE.md` 與各進入點的說明外，沒有找到 ui_v2 的部署設定）。

### 4.9 失敗原文與金鑰外洩

- `infra/proxy.py::fetch_url` 印 log 時已把網址的查詢字串砍掉（該處自註：FRED `api_key`、FinMind `token` 都走 `params`）。#945（merge `2ced92b`，該段在 `5a94b52`）起，`fetch_url` 印例外的三處（ProxyError、通用 except、降級直連失敗）改印 `infra/proxy.py::_exc_log(e)`，從 `?` 起砍掉查詢字串；在此之前，其他錯誤分支直接印例外物件本身（`16eb828` 的狀態），而 HTTP 套件的連線例外字串通常會帶完整的請求路徑與查詢字串 —— `api_key` 就在查詢字串裡。這一點依套件行為推論，本環境不發網路請求，本組沒有實測。⚠️ `_exc_log` 是啟發式遮罩（以 `_QUERY_IN_TEXT` 這條 regex 比對），只處理查詢字串；下一條的 407 帳密問題不在它的射程內，仍未查。
- 407 代理驗證失敗的例外字串會不會帶出 `PROXY_URL` 裡的帳密，**查不到**（本組沒有實測）。
- `44` 對 `fetch_log.message` 與畫面上的取數失敗文案要求「原文、不改寫、不截斷」；照做就可能把金鑰印到畫面與 Sheets 上。**這是本規劃與 `44` 的矛盾，送 Q13 裁示。**

### 4.10 登記：與既有文件的新矛盾（只登記，不處置）

- `44` 第六節的死碼登記在 `docs/v2/46_fund_live_dead.md`。本規劃提的新模組（`ui_v2/<頁>/source.py`、`ui_v2/app_<頁>_live.py`、`services/v2_tables/`、6.3 清單內的新 L1 檔）建立之後，要不要登進那張表、登在哪一節，本組沒有答案。依交接檔 §12「遇新矛盾只登記，不回頭改規格」，在此登記。
- `44` 5.3「取數寫回資料表」與本規劃第一階段「即時組表」之間的矛盾，已送 Q12。
- `44`「原文不改」與金鑰遮蔽之間的矛盾，已送 Q13。
- `44` 第 4.4 節「`DIRECT` 這一列固定存在」與客戶 2026-09-27 裁示 U9「`DIRECT` 列暫不開放」之間的矛盾，登記在第 8 節 (j)（`44` 下次解凍清單）。

---

## 5. 不做的事（本階段範圍邊界）

| # | 不做 | 依據 |
|---|---|---|
| 1 | **不碰舊 repo 的 `.py`**；Q11 已於 2026-09-26 裁示，只做 6.3 清單內點名的改動 | 交接檔 §12 客戶常設規矩 |
| 2 | 不改 `ui/tab*.py` 任何一個字 | 交接檔 §12；客戶派工 |
| 3 | 不關舊入口（`app.py` 與既有分頁照常運作），ui_v2 與舊樹並存 | 客戶派工 |
| 4 | 不改 `docs/v2/44_fund_ui_ssot.md`；遇新矛盾只登記 | 已凍結；交接檔 §11、§12 |
| 5 | 不刪任何被判定為沒人呼叫的元件，只在登記表上標 | `44` 第六節「不刪，只標」 |
| 6 | ui_v2 不寫入 `holding`／`policy`／`nav`／`dividend`；持倉仍在 Sheets 維護 | `44` 5.3、`G1†` |
| 7 | 不為任何輸入欄提供預設值或候選值 | `44` `G3†` |
| 8 | 不改動畫面版面、不增刪卡片或分頁；3.4 列為「是」的文案變更先出草稿 | `CLAUDE.md` §-1.5.4 草稿先行 |
| 9 | fixtures 與示範入口已由後續批次退役（`75a4e6fc`、`1cdaaa9e`）；原要求（不刪 fixtures、不改既有 ui_v2 測試的斷言、示範入口沿用既有 `app_<頁>.py`）不再適用 | 處置見 3.5；該批次的客戶裁示出處：現行 main 重驗：NV |
| 10 | 第一階段不新增任何外部資料源，只用 `16eb828` 上已有的 L1 取數函式 | `CLAUDE.md` §-1、§8.1 第 6 步；交接檔 §12「不准發明不存在的資料源」 |
| 11 | 不改既有 L1 函式的回傳型別；補錯誤出口以新增旁路輸出處理，逐支列入 Q11 | 避免牽動舊分頁的呼叫端 |
| 12 | 不改 Streamlit Cloud 的部署設定或 secrets | 屬客戶環境 |
| 13 | 不在 ui_v2 內輸出任何方向、排名或配置結論 | `44` 1.2 呈現層禁令 |
| 14 | 不 commit、不 push、不 merge | 交接檔 §12 |

---

## 6. 裁示題

### 6.1 需要客戶裁示的題

「建議」欄是總管建議方案與理由；客戶只需要回「同意」或改寫。

客戶 2026-09-26 已逐題裁示，結果寫在每一題最後一欄的末尾（附帶條件照抄在後面）。第 3 節的提案自此以裁示結果為準；**裁示不等於動工授權**（§-1），6.2 的技術題由總管自決，各題現況見該表。

| 代號 | 問題 | 為什麼要客戶裁 | 建議方案與理由 |
|---|---|---|---|
| Q1 | 市場總覽的「政策利率」看美國聯邦基金利率，還是台灣央行利率？ | 決定指標定義；台灣版目前沒有取數實作 | 我建議**美國聯邦基金利率**，理由：已有 L1（`FRED_FED_FUNDS`），不必新增資料源；台灣版要新寫取數，違反第 5 節第 10 條。　**裁示：客戶 2026-09-26 同意** |
| Q2 | 「領先指標」「同時指標」看台灣國發會，還是美國？ | 美國領先指標序列已停更、現有替代品 CFNAI 是不同的指標；台灣同時指標被 L1 丟掉 | 我建議**台灣國發會**，理由：兩個指標是同一套編製、同一個資料集（FinMind 已在取回），只差把被丟掉的欄位與私有函式開出來（列入 Q11）；改用 CFNAI 等於換掉指標定義。　**裁示：客戶 2026-09-26 同意** |
| Q3 | 三件事請一起同意或否決：(a) 日頻收盤行情（VIX、匯率）的公布日一律＝觀測日；(b) **日頻收盤行情的 `is_revised` 一律寫「否」**；(c) 來源不給公布日的月頻指標（國發會景氣指標），第一階段顯示「資料未備」 | `44` 規定公布日與 `is_revised` 不可空，跨期比較只能用公布日；這三條是資料語意規則 | 我建議**三條都同意**，理由：收盤行情在收盤當下即公開、事後不回溯修正，(a)(b) 不會捏造時點或版次；景氣指標若硬給一個固定延遲天數就是捏造公布日，寧可誠實顯示資料未備。FRED 的公布日與版次屬技術題 T1。　**裁示：客戶 2026-09-26 同意** |
| Q4 | 持倉的「持有起始日」「最後對帳時間」（**什麼算一次對帳**）怎麼補；「單位數」「原幣平均成本」能否在既有欄位補齊並改為必填；保單的名稱、發行單位、已繳保費、生效日、狀態、幣別怎麼補？ | 照 `44` 現行規定，缺任一不可空欄的持倉與保單整列不顯示 ⇒ alo、hld 兩頁只剩空狀態。⚠️ **兩個資料遺失風險，據實揭露**：(1) 新欄若加在既有保單分頁，`repositories/policy/v2.py::load_all_policies_v2` 讀取時只保留 `ALL_COLS_V2` 那 10 欄，新欄會被丟掉；而舊 App「保單管理」裡的「📦 立即全部寫入」按鈕（`ui/helpers/portfolio/policy_admin_section.py` 呼叫 `ui/helpers/cloud_io.py::dump_all_to_sheet`，v2 分頁走 `_dump_all_to_sheet_v2` → `write_policy_v2`）會先 `ws.clear` 整張分頁、再只寫回 10 欄 —— **新欄的資料按一次就被清掉，救不回來**。同檔的 `fix_and_shrink_v2_sheets` 也走 `write_policy_v2`，但本組在 `16eb828` 上只找到測試在呼叫它。`ui/helpers/v2_editor.py` 自 v19.451 起是唯讀顯示，不寫回。(2) `_dump_all_to_sheet_v2` 寫回 `units`、`avg_nav` 時，**以舊 App 行程內的 T7 帳本部位為準、保單資料為後備**，所以客戶在 Sheets 手填的單位數與平均成本，也可能被那一次寫入蓋掉 | 我建議：**(a) 單位數、原幣平均成本 → 填在既有的 `units`（持有單位數）、`avg_nav`（平均買入單位成本）兩欄，並改為必填**。本組查過語意：`repositories/policy/v2.py::compute_units` 的算式是 `units = invest_twd / (avg_nav × avg_fx)`，同檔 `avg_nav_with_div_from_cumul_div_twd` 註明單位是 local currency per unit，所以 `avg_nav` 就是原幣平均買入單位成本，`cost_orig_ccy` ＝ `units` × `avg_nav`。**權威只有一個**：`cost_twd` 取 `invest_twd`、`units_shares` 取 `units`、`cost_orig_ccy` 由 `units` × `avg_nav` 算出，不另存一欄，也不用 `avg_fx` 反推任何一欄；`units` 或 `avg_nav` 為 0 或空白（`_normalize_float` 會把空白讀成 0.0）一律當成沒填。**(b) 持有起始日、最後對帳時間、類別（`bucket`，見 Q8）→ 另開一張 `_持倉補充` 分頁，放這三欄**（欄名見 R1（最後核對日）；決策者：客戶；依據：客戶 2026-09-27 裁示 U1，見本題末尾），以「保單編號＋基金代號」為鍵；以 `_` 開頭的分頁會被三個保單讀取函式跳過、`dump_all_to_sheet` 的 v2 路徑也不寫它。**(c) 保單六欄 → 另開 `_保單資料` 分頁**（實際為 **7 欄** ＝ 上列 6 欄資料＋「保單編號」主鍵（拆法為文件組解讀）；客戶已知悉〔U3〕。不含 `fee_rate_pct`〔U4〕。「六欄」指資料欄數，不含主鍵）。**(d) 請客戶同意：以 Sheets 為權威，補填之後不再使用舊 App 的「📦 立即全部寫入」**，否則 (a) 的兩欄可能被舊 App 的 T7 帳本值蓋掉。理由：10 欄裡本來就有的東西不另開欄，避免同一件事有兩個真相源（`CLAUDE.md` §2.1）；只有 10 欄裡真的沒有的欄才放到清除動作碰不到的分頁。　**裁示：客戶 2026-09-26 同意**；附帶條件：`_持倉補充`、`_保單資料` 兩張分頁由客戶自己開。　**客戶 2026-09-27 再裁示（U1、U2、U3、U4、U9、R1；決策者：客戶）**：**U1**｜`_持倉補充` 由兩欄改為三欄：持有起始日、最後對帳時間、類別（`bucket`）。理由：只有 `ALL_COLS_V2` 那 10 欄裡真的沒有的欄，才放到 `ws.clear` 碰不到的分頁 —— 「類別」同樣不在那 10 欄裡（10 欄裡的 `tier` 是級別，Q8 已裁示不沿用），加在既有保單分頁一樣會被讀取丟掉、被「📦 立即全部寫入」清掉；而它的鍵同樣是「保單編號＋基金代號」，與另兩欄同一張分頁最省（⚠️ 這段理由是文件組依本題既有論證補寫，客戶裁示本身只給結論）。**U2**｜`_持倉補充`、`_保單資料` 兩張分頁都開在**保單那一本試算表**，不另開試算表；讀哪一本試算表見 6.2 T6，客戶已核准（2026-09-27）。兩張 `_` 分頁要與持倉同在 T6 所定的那一本（依據是 U2 要求同一本；放在同一本時，才需要靠 `_` 前綴讓讀取函式跳過、不被清掉）。**U3**｜`_保單資料` 實際 7 欄（6 欄資料＋保單編號主鍵；這個拆法是文件組解讀，客戶已知悉的是「7 欄」），見 (c)。**U4**｜本輪 `_保單資料` **不放** `fee_rate_pct`（`44` 定為可空），畫面顯示 `⬜`（客戶 2026-09-27 裁示）。**U9**｜`DIRECT`（直接持有）列**暫不開放**：若 Sheets 已有 `policy_id` 為 `DIRECT` 的列，照常讀入但**不計入配置**——`DIRECT` 列照讀，但 `issuer`、`ccy`、`opened_on`（保單欄）不寫入（出處：交接本（分支 `docs/handover-latest` @ `fce9176`（保存於 main：`docs/evidence/branch_archive/docs-handover-latest/fce9176_handover_2026_09_26_latest.md`））第 5 節「已裁示（2026-09-27）」U9 原文「程式照樣讀入，但這三欄不寫入」。「這三欄」＝ `44` 4.4 沒有給 `DIRECT` 值的 `issuer`、`ccy`、`opened_on`，**不是** `_持倉補充` 的持有起始日、最後對帳時間、類別三欄：U9 回答的題目是「`DIRECT` 列的 `issuer`、`ccy`、`opened_on` 在 `44` 沒有給值」〔題目原文在總管工作區草稿規格，repo 內無法查證〕，而 `44` 4.4 的 `DIRECT` 保留列只給 `policy_name`、`premium_paid_twd`、`status` 三欄的值。此對應為規格組讀法，非客戶原話。）——並顯示警告「DIRECT 列暫不支援，該筆不計入配置」（客戶逐字核准）；讀入後不得靜默丟棄，也不得靜默計入（`CLAUDE.md` §1）。⚠️ 這與 2.2 末段「`DIRECT` 保留列可由轉換層依 `44` 4.4 固定產生」及 `44` 的 `DIRECT` 保留列規定不同步，見 2.2 該處；`44` 已凍結，本文件不改它，已登記為 `44` 下次解凍的待辦（第 8 節 (j)）。**R1**｜`_持倉補充` 的 D 欄標頭為「**最後核對日**」（格式 `YYYY-MM-DD`，客戶手填），讀取時換算為當日 **12:00 台灣時間＝當日 04:00Z**，寫入 `44` 的 `holding.last_synced_at`（換算規則的依據：客戶 2026-09-27 裁示 R1＝B；U5 客戶原話是「你手填的核對日」，49 內沒有 U5 的題目文字，出處見下）。欄名由 U1 當時原話「最後對帳時間」依 R1＝B 定為「最後核對日」；決策者總管，依客戶 R1 裁示推導，客戶可推翻（U1 的「最後對帳時間」是客戶當時原話，不改）。出處：R1＝B 與 U5 → 交接本（分支 `docs/handover-latest` @ `fce9176`）第 5 節「已裁示（2026-09-27）」；總管依 R1＝B 定欄名 → 同一交接本第 2 節「進行中」；規格原標「暫定、需一併確認」只存在於總管工作區草稿規格，repo 內無法查證。⚠️ **時刻為推定值**：12:00 不是客戶實際核對的時刻，只是把日期換成 `44` 要求的時間型別時取的固定時刻；畫面若顯示到時分，須能看出是推定（文件組推導，非客戶裁示）。ACCEPTANCE 待補「時刻為推定」一條，另案處理（見第 8 節 (l)）。 |
| Q5 | 配息的收益／本金類別沒有來源，`HLD-8` 會一直顯示不適用，可以接受嗎？ | 業務語意；補來源需要新的外部資料 | 我建議**接受**，理由：`44` 4.3 已定義 `unknown` 與它的畫面；補來源違反第 5 節第 10 條。另請客戶知悉：依 2.6，`dividend.ccy` 仍須來源自報；來源自報與持倉相同、除息日與金額欄出處核對通過的基金照寫，其餘不寫；只要有一檔不是「已確定」（含所選區間起點早於有配息列那幾檔的最舊除息日、或不配息卻沒有認得代碼的證據，詳 §2.6），`HLD-3` 期間配息整張顯示資料未備（2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示＋commit 756242a8）。⚠️ 客戶 2026-09-26「同意」時知悉的是「走 MoneyDJ 的基金配息整列不寫，`HLD-3` 期間配息會顯示資料未備」；上述事實更新未重新請客戶知悉，裁示一字未動。　**裁示：客戶 2026-09-26 同意** |
| Q6 上 | 標的探索的基金母體是哪一群？ | 決定整頁的範圍、抓取成本與限流風險（4.2） | 我建議**用選股池**（`list_pool`），理由：量小、是使用者自己維護的名單、已有 Sheets 後端；集保搜尋是關鍵字查詢，不是母體，且會吞例外。　**裁示：客戶 2026-09-26 同意** |
| Q6 下 | 「累積／配息」怎麼從配息頻率文字判定？ | 業務規則 | 我建議**訂一張寫死的對照表，只收對照表裡有的頻率字樣，對不上的整列不寫**（2026-09-26 同意時的原字樣；現行讀法：對不上的該格不寫入、顯示 ⬜資料未備，依客戶 2026-10-13「缺欄照列」裁示，`44` §7.3.2 其二），理由：不猜；對照表可由客戶逐項確認。　**裁示：客戶 2026-09-26 同意**；附帶條件：對照表要讓客戶逐項確認 —— 已確認，見本節表下「配息頻率對照表（客戶 2026-09-26 定案）」 |
| Q7 | 「近 12 個月配息佔淨值比」的算式 | `44` 只給欄名 | 我建議**分子＝除息日落在最新淨值日往前 12 個月內的每單位配息合計（含類別未知者）；分母＝最新一筆淨值；配息幣別與淨值幣別不同時顯示不適用**，理由：只用本頁已有的兩張表、不需要匯率、不捏造換算；並提醒 `fetch_div` 同日只留一筆、最多 24 筆。　**裁示：客戶 2026-09-26 同意** |
| Q8 | 資產配置的「類別」沿用 Sheets 的「級別」（核心／衛星），還是另開一欄讓使用者自訂名稱？ | `44` 的類別是使用者自訂 | 我建議**在 Q4 的 `_持倉補充` 分頁開「類別」一欄**（與持有起始日、最後對帳時間〔欄名見 R1（最後核對日）〕合為三欄；決策者：客戶；依據：客戶 2026-09-27 裁示 U1），理由：沿用「級別」會把類別名稱鎖死成兩種，與 `44` ALO-1「類別名稱一律由使用者新增與命名」不符。　**裁示：客戶 2026-09-26 同意**（方向是「另開一欄」，不鎖死成兩種、符合 ALO-1；位置由 2026-09-27 U1 講定放進 `_持倉補充`，理由見 Q4 末尾 U1：10 欄以外的新欄放在清除動作碰不到的分頁）。 |
| Q9 | 非美元計價的持倉在「市值基準」下怎麼換算？ | `44` 只定義美元匯率鍵 | 我建議**新增對應幣別的匯率鍵，由 L2 轉換層直接呼叫既有的 L1 `repositories/macro/yf.py::fetch_yf_close`（例：`EURTWD=X`）**，理由：已有取數、不新增資料源；不新增的話這些持倉在市值基準下只能顯示不適用。⚠️ `services/fund_service.py::get_fx_rate_by_date` 雖然已有，但它屬 1.4 丙類：失敗時回空 dict、不交原因，回傳的對照表沒有 `fetched_at`，而且會把週末逐日補值（4.5），**不適合直接當 `market_indicator` 的來源**。　**裁示：客戶 2026-09-26 同意** |
| Q10 | 同意由**客戶自己**在 Google 帳號新建一本試算表、分享給服務帳戶（編輯者），用來存放使用者設定與取數紀錄嗎？ | 會在客戶帳號建立新檔案；而且**必須由客戶建檔**：服務帳戶自己建立的檔案會落在服務帳戶自己的雲端硬碟，客戶看不到（這是服務帳戶的一般行為，本組沒有在 repo 內實測；repo 內選股池、淨值累積兩本的說明都要求「服務帳戶須被加為該試算表編輯者」，做法一致） | 我建議**同意，並比照選股池獨立一本**，理由：不與持倉試算表混用，避免動到客戶的持倉資料；分頁怎麼切屬技術題 T4。　**裁示：客戶 2026-09-26 同意**；附帶條件：試算表由客戶自己建，建好後分享給服務帳戶 |
| Q11 | 放寬舊樹檔案邊界：可否依 6.3 的清單新建檔案，並對既有檔做逐項點名的最小改動？ | 交接檔 §12 常設規矩「不碰舊 repo 的 `.py`」 | 我建議**同意「新增檔可以、既有檔只做 6.3 逐項點名的改動」**，理由：不改既有檔，1.4 的乙、丙兩類錯誤就無法誠實呈現，持倉也會無聲少一張保單；逐項點名讓每一處改動都有客戶簽名，不會變成空白授權。6.3 每一項都寫了「不改的話，後果是什麼」，客戶可以逐項否決。　**裁示：客戶 2026-09-26 同意**；附帶條件：6.3 第二類的 8 處改動（E-1~E-8）要一次做完、一次稽核、一次凍結，不准分批 |
| Q12 | `44` 5.3 規定「取數」要把取回的列寫進資料表，而「修正值不覆蓋原列」也只有落地保存才做得到；第一階段要落地哪些表？ | 本規劃與 `44` 的矛盾 | 我建議**`market_indicator` 與 `fetch_log` 在 mkt、set 兩個階段就落地到 Q10 那一本試算表；`nav`、`dividend` 等到 hld 階段再裁**，理由：前兩張量小、是 set 頁診斷的必要輸入；淨值與配息逐檔逐日，量大，應等 hld 的實際需要出來再定。　**裁示：客戶 2026-09-26 同意** |
| Q13 | `44` 要求取數失敗訊息「照原文、不改寫、不截斷」，但原文可能帶 API 金鑰或代理帳密（4.9）。可否在寫入 `fetch_log` 與上畫面之前遮蔽？ | 本規劃與 `44` 的矛盾；洩漏金鑰是不可逆的 | 我建議**只把已知的秘密值（各 secrets 的值）替換成固定記號，其餘字元逐字保留，並在該訊息旁註明「已遮蔽憑證」**，理由：遮蔽只動秘密值本身，錯誤的類型、來源、狀態碼仍逐字可見，除錯資訊不減。　**裁示：客戶 2026-09-26 同意**；附帶條件：遮蔽規則的落點改為「實作時寫進 `ACCEPTANCE.md`」，原因是 `44` 已凍結、不得加附註；「已遮蔽」要寫進 `fetch_log`，也要顯示在畫面上 |

#### 配息頻率對照表（客戶 2026-09-26 定案）

用途：Q6 下的規則 ——「只收對照表裡有的頻率字樣，對不上的該格不寫入、顯示 ⬜資料未備」（2026-09-26 原字樣為「整列不寫」，現行依 `44` §7.3.2 其二）—— 用這張表把來源的配息頻率文字對到 `fund_profile.dividend_policy`。

| 類別 | 來源寫法（左欄，推測） | 寫入 `dividend_policy` |
|---|---|---|
| 配息 | 月配、月配息、季配、季配息、半年配、半年配息、年配、年配息、雙月配、月收 | `dist` |
| 累積 | 不配息、無配息、累積、累積型 | `accum` |
| 不寫入 | 空白、「—」、不定期，以及任何表上沒有的寫法 | 不寫入（2026-09-26 定案原字樣：「該基金的 `fund_profile` 整列不寫」）。現行：依客戶 2026-10-13 裁示「缺欄照列」（`44` §7.3.2 其二：任何一欄缺就在那一格顯示 ⬜資料未備，不得讓整檔消失），改為**該格不寫入、顯示 ⬜資料未備**，該基金其餘欄照列 |

⚠️ **左欄是推測的寫法，沒有實測過。** repo 裡沒有任何一筆 MoneyDJ「配息頻率」欄的真實樣本（該欄只在 `repositories/fund/sources.py`、`repositories/fund/fund_orchestration.py` 以 `rows_map.get("配息頻率", ...)` 讀取，沒有落檔的樣本），本環境也連不到 MoneyDJ。

三條規則：

1. 接上真資料後，遇到表上沒有的寫法，這一格不寫入（⬜，原因寫原字），並應在 `fetch_log` 記 `outcome` ＝ `failed`，`message` 寫「配息頻率寫法不在對照表：<原字樣>」。這符合 `44` 4.5 對 `message` 的定義（失敗訊息原文），也會出現在 `SET-2`（總管 2026-09-26 裁定）。`fetch_log` 的這筆寫入尚未實作，見第 8 節 (w)。
2. 每季回查一次：回查時拿 `fetch_log` 裡「配息頻率寫法不在對照表」這一類失敗訊息，把其中的新寫法補進本表。
3. 在 `ACCEPTANCE.md` 留一行指向本表，讓後人知道它的來源是推測（已於 2026-09-26 加上）。

### 6.2 總管自決題（技術題，不送客戶）

| 代號 | 題目 | 規劃組的建議 |
|---|---|---|
| T1 | FRED 的公布日與修正版次：帶 vintage 參數取真的公布日，並以此判斷 `is_revised` | 已由 #945（merge `2ced92b`）實作，見 2.6 |
| T2 | `holding_id` 的組法 | 組法寫死、可重現（`last_synced_at` 的定義已移到 Q4） |
| T3 | `nav.ccy`、`dividend.ccy`、`is_estimated` 的取值規則 | `nav.ccy`：來源自報或持倉列的使用者手填；`dividend.ccy`：來源必須自報，與持倉手填意思相同才寫、標籤用持倉手填（2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示＋commit 756242a8）；兩者都記錄出處（2.6） |
| T4 | 設定與取數紀錄的試算表分頁結構 | Q10 已同意；分頁結構見 `docs/v2/50_settings_sheet_design.md`（該文件檔頭引用本文件；與現行 main 是否一致：現行 main 重驗：NV） |
| T5 | 「重新取數」用 `clear_all_caches` 還是 `global_refresh_all` | 兩者都會清整個行程、也都會解除來源冷卻（3.4 第 4 項）；須先確認部署形態（4.8）。實作現況：set 頁「重新取數」走 `services/v2_tables/settings_store.py` 自己的清單（見第 8 節 (q)、(v)） |
| T6 | ui_v2 讀哪一本試算表（2026-09-27 由 Q4 U2 移入）**客戶已核准（2026-09-27）** | **總管裁定（2026-09-27，技術裁定，不是客戶裁示；客戶的裁示只寫「保單那一本」）**：ui_v2 的持倉（保單分頁 10 欄）與 `_持倉補充`、`_保單資料` 兩張分頁，**一律讀同一個 secret `POLICY_SHEET_ID`**；**沒有預設值，不退回 session 的 `policy_sheet_id`，也不退回其他 secret**（`macro_weights_sheet_id`、`SHEET_ID` 皆不退）；未設定就明確報錯（`CLAUDE.md` §1 fail loud）。**事實（本組查過）**：舊 App 讀 session 的 `policy_sheet_id`（使用者選的那本；session 沒有時才補 secret `POLICY_SHEET_ID`，見 `ui/helpers/io/oauth_state.py::_sheet_id_secret` 與 `tests/test_tab3_sa_client_preference.py`）；排程腳本 `scripts/weekly_nav_backfill.py`、`scripts/weekly_switch_notify.py` 讀 `POLICY_SHEET_ID`，未設定時退回 `macro_weights_sheet_id`，`scripts/fetch_nav_cache.py` 退回 `SHEET_ID`；所以各處讀到的**可能不是同一本**。**代價**：只用 OAuth 登入、沒設這個 secret 的使用者，alo 與 hld 會一律報錯。**與 4.1「OAuth 與服務帳戶兩條路」那一列的關係**：那一列講的是**憑證**（用誰的身分讀），仍可走 OAuth 或服務帳戶兩條路、有服務帳戶就優先用它；本題講的是**試算表 ID**（讀哪一本），只認 secret。兩件事互不取代 |

### 6.3 Q11 的改動清單

**第一類：新增檔**（舊樹裡新建，不動既有檔）

| # | 檔（暫名） | 用途 | 不做的話，後果是什麼 |
|---|---|---|---|
| N-1 | `services/v2_tables/` | L2 轉換層 | 方案 A 不成立 |
| N-2 | 設定、取數紀錄（與 Q12 裁定落地的 `market_indicator`）的 L1 存取模組 | `user_setting`、`fetch_log`、`market_indicator` 落地 | 「存檔」沒有後端；set 頁沒有取數紀錄；`is_revised` 無從比對 |
| N-3 | FRED vintage 取數的新 L1 檔（**不動 `fetch_fred` 本體**）（已建 `repositories/macro/fred_vintage.py`，#945；依據：該檔存在於 `224f233`，檔頭自陳依本節 N-3） | 取公布日與版次（T1） | FRED 三鍵不寫列 |
| N-4 | Q4 那兩張 `_` 分頁的 L1 讀取模組（含 60 秒手動快取，4.4） | 讀持倉補充與保單資料 | alo、hld 只剩空狀態 |
| N-5 | `repositories/v2_source_status.py`（已新增，首見 `12f8a9a`） | 以唯讀方式讀 `infra/source_backoff.py::get_backoff_state`，交出本頁來源的冷卻狀態，供 mkt 正式入口「重新取數」的停用原因寫出剩餘秒數 | L2 純度白名單不含 `infra.source_backoff`、ui_v2 不得碰舊樹，冷卻秒數沒有合規的讀取路徑 |

**第二類：既有檔的最小改動**（每項只加旁路輸出或開公開出口，不改既有呼叫端看到的回傳值）

| # | 檔與符號 | 改什麼 | 什麼時候才需要 | 不改的話，後果是什麼 |
|---|---|---|---|---|
| E-1 | `repositories/policy/v2.py::load_all_policies_v2`（及 `load_all_policy_worksheets`） | (a) 交出被略過的分頁名；(b) `load_all_policies_v2` 加 60 秒手動快取，鍵為「登入者＋試算表 ID」，只快取成功的結果，有分頁被略過就算失敗、不快取（4.4）。`load_all_policy_worksheets` 讀 v1 欄位，不能拿來代替 | 接 alo、hld 時 | (a) 不改：持倉無聲少一張保單，配置比重算錯；(b) 不改：Streamlit 每次重跑都讀 2＋N 次，撞 Sheets 配額（4.2） |
| E-2 | `repositories/macro_tw_local_repository.py`（`_finmind_business_indicator`） | 保留 `coincident` 欄、開公開出口 | Q2 裁定台灣時 | MKT-2 永遠顯示資料未備 |
| E-3 | `repositories/macro/fred.py::fetch_fred` | 新增錯誤旁路輸出（vintage 不在這裡，見 N-3） | 接 mkt 時 | FRED 失敗只能顯示「來源回傳空值，原因未提供」，分不出缺 key、404 與連線失敗 |
| E-4 | `repositories/macro/yf.py::fetch_yf_close` | 新增錯誤旁路輸出 | 接 mkt 時 | VIX 等序列失敗時同上 |
| E-5 | `repositories/fund/nav_metrics.py::fetch_div` | 新增錯誤旁路輸出 | 觸發條件：hld 的配息已改走 A 鏈的 `dividends`、不再呼叫 `fetch_div`（客戶 2026-10-13 裁示＋commit 756242a8），所以接 hld 時不需要；A 鏈那一支以三個解析器的取數狀態（`div_fetch`）分辨「取數失敗」與「這檔沒有配息」。`fetch_div` 本身的缺口照舊，日後若有頁面改接它再處理 | 配息抓失敗與「這檔沒有配息」分不出來 |
| E-6 | `repositories/fund/sources.py::tdcc_search_fund` | 不再吞例外，或交出失敗 | Q6 上裁定用集保時 | 查詢失敗顯示成「零檔符合」 |
| E-7 | `repositories/ledger_repository.py::load_all_ledgers` | 打不開試算表時交出原因 | 只在日後改採 `_Ledgers` 時 | 讀不到被當成「沒有交易紀錄」 |
| E-8 | `repositories/fund/nav_metrics.py::fetch_nav` | 即時網址與預存檔**都**失敗時，新增錯誤旁路輸出交出原因（退回預存舊序列那一支不必改，4.3） | 接 hld、alo 市值基準時 | 全敗時回空 Series、原因只 `print` 到 stdout，頁面只能寫「來源回傳空值，原因未提供」，分不出子網域 403、代理失效與「這檔真的查無淨值」 |

**刻意不列入的**：`fetch_nav` 的「退回預存舊序列」那一支（已可由 `attrs` 判讀，4.3；全敗那一支列為 E-8）；`ALL_COLS_V2`（Q4 建議不動它，理由見 Q4）；`fetch_usdtwd_series`（已是 1.4 甲類）。

**E-8 為什麼選「補旁路」而不是「接受原因未提供」**：`fetch_nav` 是 hld 淨值序列與 alo 市值基準的唯一即時來源，而它全敗的三個主因（子網域 403、代理失效、查無此基金）對使用者的處置完全不同 —— 前兩者等一下再試，後者要回 Sheets 檢查基金代號。只寫「原因未提供」會讓使用者無從判斷；旁路輸出比照 E-3~E-5，不改既有回傳，舊呼叫端零影響。

實作現況（`b94068c0` 讀碼）：旁路函式 `fetch_fred_with_error`、`fetch_div_with_error`、`fetch_nav_with_error`、`tdcc_search_fund_with_error`、`load_all_ledgers_with_error`、`load_all_policies_v2_with_error` 都已存在於各自的 L1 檔；E-2、E-4 與每一項是否逐字符合本表：現行 main 重驗：NV。

---

## 7. 本文件的方法、查證範圍與稽核狀態

- **本組實際讀過的**：五頁的 `fixtures.py`、`page.py` 的接縫與存檔、情境、示意字樣段落、`logic.py` 的函式清單與示意字樣常數；`44` 第三節五頁總表、MKT-1~3、第四節八張表、5.3 按鈕、第六節；交接檔 §11、§12；上文逐條點名的 L1 函式本體或其說明段落；`infra/source_backoff.py` 檔頭、`shared/backoff_policy.py` 常數、`infra/proxy.py::fetch_url` 的 log 遮罩段落；五頁的 ui_v2 隔離守衛。
- **本組沒有查的，或查不到的**：
  - FRED 預設 `realtime_start` 的實際值、HTTP 例外字串是否帶查詢字串、407 例外是否帶帳密（本環境不發網路請求）；
  - `fetch_div` 的日期欄是不是除息日；
  - Sheets 的 `fund_code` 能否直接當 MoneyDJ `full_key`；
  - 客戶實際試算表裡 `_Ledgers`、`_持倉總覽`、保單分頁哪些有資料（查不到）；
  - `cache/nav/` 預存檔目前是否仍在更新；
  - `tdcc_search_fund`、`list_pool`、`load_series` 的速率細節；
  - ui_v2 的雲端部署形態（查不到）；
  - Sheets 每分鐘 60 次讀取的上限，只引自 repo 內註解，沒有對 Google 官方文件查證。
- **稽核狀態**：本文件已經兩組獨立稽核三輪（架構範圍組、事實證據組；第一輪必修 17 筆、第二輪 11 筆、第三輪 6 筆）；客戶已於 2026-09-26 逐題裁示 Q1~Q13（見 6.1）。

---

## 8. 已登記、不在本輪處理

> 本節只登記，不改任何程式、不改任何規格（交接檔 §12「遇新矛盾只登記」）。各項在現行 main 是否仍成立，除 (i) 的閘門旗標（讀 `b94068c0` 的 `services/v2_tables/market_indicator.py`）與另行寫明的讀碼外，標「現行 main 重驗：NV」。

**舊 bug：`div_freq_n` 算了但沒有交出去**

- `services/fund_service.py::calc_metrics` 以配息間隔算出區域變數 `div_freq_n`（12／4／2／1），**初值為 12**；但它的回傳 `dict(...)` 沒有這個鍵。
- `services/fund_row.py` 讀 `(fd.get("metrics") or {}).get("div_freq_n")`，值在 (12, 4, 2, 1) 時才用自算的頻率，否則退回 MoneyDJ 原文 `dividend_freq`。因為上游從未交出這個鍵，**自算分支在 production 永遠走不到**。
- `ui/helpers/fund_grp_health/columns.py` 的「配息頻率」欄說明寫「優先用本站從實際配息記錄歸納出來的頻率」，與實際行為不符。
- 若將來把它接上：初值 12 在沒有任何配息紀錄時不會被改寫，**不配息的基金會被標成「月配息」**。接上時必須先把「沒有配息紀錄」與「月配」分開。
- 查證方式（2026-09-26，本組實跑）：以 `ast` 解析 `services/fund_service.py`，排除巢狀函式後，`calc_metrics` 自己恰好有 2 個 `return`：一個是交出結果的 `dict(...)`，它的關鍵字參數裡沒有 `div_freq_n`；另一個 return 是函式開頭的 `if s.empty or len(s) < 5: return {}`（空 dict）；另以 `git grep -n "div_freq_n" 16eb828 -- '*.py'` 排除 `tests/` 後，全 repo 沒有任何一處把 `div_freq_n` 當成鍵寫進 dict（命中只有 `calc_metrics` 內的區域變數、該函式說明、`services/fund_row.py` 的讀取，以及 `scripts/diagnose_ret_3y_fallback.py` 的一個鍵名清單）。⚠️ 「沒有任何一處」取決於有沒有漏看，是本組單組判讀；現行 main 重驗：NV。

**上一輪稽核登記的三筆**

- (a) Q4 (a) 的 `invest_twd` 空白時會被讀成 0（`repositories/policy/_helpers.py::parse_invest_twd`），要與 `units`、`avg_nav` 套用同一條「0 或空白視為沒填」的規則；現行 main 重驗：NV。
- (b) 4.7 第 4 點的執行期測試：`page.py` 以 `from . import fixtures` 把模組綁在 page 模組的屬性上，所以替身必須以 monkeypatch 換掉 **page 模組上的 `fixtures` 屬性**；只換 `sys.modules` 裡的 `ui_v2.<頁>.fixtures` 不會影響已綁好的名字，測試會空轉。
- (c) 6.3 E-8 的「三個主因」沒有量測依據；而且「查無此基金」與「MoneyDJ HTML 改版、解析不到」在回傳上分辨不出來。實作 E-8 時，旁路輸出要據實分類，不得把後兩者合併寫成「查無此基金」。
  - **現況（讀 `2cfea07`）**：PR #849 已實作 E-8。`repositories/fund/nav_metrics.py::fetch_nav` 全敗時，逐網址把結果掛到回傳空 Series 的 `attrs["fetch_error"]`，公開讀法 `fetch_nav_with_error`；取數失敗的那一行附 `kind=` 失敗分類（同檔 `_fail_kind_text` 讀 `infra.proxy.pop_last_fail_kind`），所以**子網域 403、代理失效這類連線面的原因已經寫進原文**。**仍然分不出來的**：頁面有取回、解析筆數不足 `NAV_CACHE_MIN_POINTS` 時，原文寫的是「無法分辨查無此基金或頁面改版」—— 據實寫明，沒有合併成「查無此基金」，但兩者**仍分不出來**。「三個主因」沒有量測依據這一點不變。

**2026-09-26 稽核登記的程式小項（只登記，不改程式）**

以下各項都在舊樹的 `.py`（PR #849 新增的錯誤旁路），動它們要客戶另外授權（Q11 的附帶條件是 E-1~E-8 一次做完、一次凍結），本輪只登記。各項本組已在本地 `main` `2cfea07` 讀過程式碼（現行 main 重驗：NV）。

- (d) **E-5：子網域失敗、主站有回應但沒有配息列時，子網域的失敗原文被丟掉。** `repositories/fund/nav_metrics.py::fetch_div` 依序試子網域（`PORTAL_CFG` 那一支，或境內的 `tcbbankfund` 子網域）與主站；任一頁面取回且整頁解析跑完就把 `_div_page_ok` 設為真。結尾只在「沒有配息列 **且** `_div_page_ok` 為假」時才把 `_div_failures` 寫進 `_FETCH_DIV_TLS.error`，所以子網域失敗、主站回應但沒有配息列時，`fetch_div_with_error` 回 `([], None)`，子網域的失敗原文不交出去。
- (e) **`clear_load_all_policies_v2_cache` 沒有呼叫點，也沒有註冊進 `_CACHE_REGISTRY`。** `repositories/policy/v2.py::clear_load_all_policies_v2_cache` 只清模組層的 `_LOAD_ALL_V2_CACHE`；以 `git grep` 查，除定義處與註解外，只有 `tests/test_v2_l1_error_sidecars.py` 呼叫它。它也不是 `infra/cache.py::register_cache` 包過的函式，所以「全域刷新」（`infra/cache.py` 走訪 `_CACHE_REGISTRY`）清不到這層快取。⚠️ 目前 production 沒有任何呼叫端帶 `cache_user`（`load_all_policies_v2_with_error` 的參數），這層快取實際上沒有啟用；接 alo、hld 開始帶 `cache_user` 時，4.4 寫的「存檔或重新取數時清掉」要有人真的呼叫它。
- (f) **E-3、E-4 要細分 404 與 407，得改 `infra/proxy.py::mark_fetch_failed_if_retryable`。** 該函式以 `pop_last_fail_kind()` 取出（並清掉）失敗分類；分類屬 `_NO_COOLDOWN_KINDS`（`not_found`、`proxy_auth`）時直接回傳、不掛標記，分類值也不交出去。`repositories/macro/fred.py::fetch_fred` 與 `repositories/macro/yf.py::fetch_yf_close` 呼叫它之後已拿不到分類，原文只能寫「404 或 407，本層無法細分兩者」。要分開，須讓該函式交出分類（或改讀取順序），這是 `infra/` 的改動，不在 E-3、E-4 的點名範圍內。
- (g) **「來源明確回答沒有」三處語意不一致。** `repositories/macro/fred.py::fetch_fred` 回 200、`observations` 為空時，`fetch_fred_with_error` 交出錯誤原文（`repositories/macro/yf.py::fetch_yf_close` 收盤欄全為 null 時同樣交錯誤）；`repositories/fund/nav_metrics.py::fetch_div_with_error` 頁面取回、沒有配息列時回 `None`（不算失敗）；`repositories/ledger_repository.py::load_all_ledgers_with_error` 在 `_Ledgers` 分頁不存在時回 `None`（不算失敗）。同樣是「來源有回應、答案是沒有」，有的當錯誤、有的不當錯誤；ui_v2 接線時各頁要照各函式的實際語意呈現，不能一律套同一條規則。本組只列讀到的這幾處，**不宣稱只有這幾處**。
- (h) **E-7 跨模組引用私有函式 `_is_worksheet_not_found`。** `repositories/ledger_repository.py` 以 `from repositories.policy._helpers import _is_worksheet_not_found` 引用另一個套件的底線開頭函式（同套件的 `repositories/policy/v2.py` 也引用它，那是套件內部）。改名或改判準時 `ledger_repository` 會跟著受影響；要不要把它改成公開名稱，留待授權時一併處理。

**2026-09-26 第二輪稽核登記：需要連網、留新 session**

- (i) **匯率與 VIX 的觀測日歸屬（Yahoo 日 K）：現行規則、閘門與開閘前條件。**需要連網驗證的部分留待能連 Yahoo 的 session。
  - **現行規則**（有意識的政策變更；日期 2026-10-13；決策者：客戶（觀測日以來源自報交易所時區為準））：觀測日＝把 Yahoo 日線時間戳（L1 以 `pd.to_datetime(秒, unit="s")` 建，不帶時區＝世界協調時間）換成**回應自報的交易所時區**（`meta.exchangeTimezoneName`，L1 `repositories/macro/yf.py::fetch_yf_close` 原字串放進 `attrs["exchange_tz"]`）後的**當地日期**（`services/v2_tables/market_indicator.py::_obs_date`、`rows_from_daily_close`）。來源沒報或 zoneinfo 不認得 → 該鍵整批不寫，不退回世界協調時間、不查寫死的對照表；「未收盤不寫」＝觀測日須嚴格早於「max(取得時刻的世界協調時間日期, 取得時刻的交易所當地日期)」（`market_indicator.py::not_closed_cutoff_day`；AI 總管 2026-10-14 裁決，理由見下方 VIX 那一條）；當地為星期六、日的根跳過並計數。
  - **證據**：探測報告：分支 `probe/fx-obs-date-results` 的 `results/20261013T185433Z_run38450455092/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261013T185433Z_run38450455092_report.json.gz`）（GitHub Actions run `38450455092`，執行 SHA `2488ffa`）。匯率（`USDTWD=X`、`EURTWD=X`、`JPYTWD=X`）已收盤的日 K 時間戳＝倫敦當地 00:00（最後一根盤中值例外）（夏令 UTC 23:00、冬令 UTC 00:00），以世界協調時間取日在夏令時早一天、出現週日觀測日、缺週五；改取倫敦當地日期後無週末、無同日重複 —— ⚠️ 出處：這一句是由探測報告的時刻分布（`subsets.non_null.utc_hhmm` 依倫敦夏冬令分組：夏令全為 23:00、冬令全為 00:00）推得：報告節錄（頭尾各 30 根）逐根重算、全序列由時刻分布推得；新規則的探測統計（`subsets_exchange_tz`）見 2026-11-08 重跑的報告（run `42455423910`；分析見 `docs/evidence/fx_obs_date_winter_probe_2026_11_08.md`）。`^VIX` 實測為**芝加哥當地 02:00**（夏令 UTC 07:00、冬令 UTC 08:00），不是美東開盤時刻；新舊兩規則對 VIX 取出的日期相同。`CNYTWD=X`／`CNHTWD=X` 只回一根盤中值，沒有歷史。
  - **VIX 一併套用新規則**：決策者 **AI 總管**（2026-10-13；同一條規則、探測結果新舊相同，不分流）。⚠️ 行為差異據實寫明：改版前已入 L1 快取（`_ttl_cache`，10 分鐘）的物件沒有 `exchange_tz`，部署後到 TTL 過期或「重新取數」清快取之前，VIX 該鍵不寫。**VIX 不得因本規則產生時效倒退（AI 總管 2026-10-14 裁決，內部自決）**：稽核 M 實測取得於 2026-10-14T02:00Z（台北 10:00），只看芝加哥日期時最後一根是 10-12、先前規則是 10-13 —— 前一個美國交易日已定案的收盤被多扣約 5 小時。觀測日規則（交易所當地日期）不變，只改未收盤界線為 max(世界協調時間日期, 交易所當地日期)：匯率（倫敦日期不早於世界協調時間日期）等同只看倫敦日期；VIX（芝加哥日期不晚於世界協調時間日期）等同取世界協調時間日期。VIX 這一條成立的**前提**：CBOE 收盤 15:15 CT 早於世界協調時間午夜（CDT 19:00、CST 18:00），所以世界協調時間換日時，芝加哥當天那一根必已收盤；**另一半前提**：隔日的延長時段報價不會回頭改到前一天那根 —— 依據是探測所見每根日 K 從芝加哥 02:00 起算（下一根從隔日 02:00 開始），**未以 CBOE 官方時刻表查證**。**這是保留既有 VIX 時效，不是新語意**。測試：`tests/test_v2_tables_market_indicator_exchange_tz.py`（取得於 2026-10-14T02:00Z 最後一根 10-13；2026-10-13T20:00Z 盤中不寫 10-13；匯率 2026-10-12T23:00Z 那根排除）。
  - **「過半數基準」是實作組判準，不是客戶裁示（決策者：AI 總管）**：同一鍵的已收盤根，以過半數相同的交易所當地時刻（時:分:秒）為基準，與基準不同的根不寫並計數。**分母與票分開**：**分母**＝同一鍵內、觀測日早於未收盤界線的全部已收盤根（含週末根、同日重複根；不含未收盤根）；**票**＝只有「不重複、且交易所當地為平日」的已收盤根，才替自己的當地時刻投一票；某時刻票數 > 分母 / 2（嚴格過半）才成為基準；沒有任何時刻達標 → 無法由資料自證日界，已收盤根整批不寫。理由：日界錯位時週一那根落在週日 23:00，週末根天生與錯位根同一時刻，讓它們投票等於替錯位那一邊投票；反例（倫敦冬令 9 根正確 00:00 ＋ 10 根錯位 23:00，其中 8 根平日、2 根週日）下，00:00 得 9 票、23:00 得 8 票、分母 19，都未過半，整鍵不寫。可疑根只能讓基準更難成立（只進分母、不投票），代價是基準更難成立，可接受。匯率在 00:00、VIX 在 02:00，不能一體要求 00:00；若要求「全部相同」，有一根異常時就說不出哪一根才對，故取過半數。程式註解同步登記於 `rows_from_daily_close`。
  - **不收不含「/」的時區名稱（刻意的明確失敗，不是靜默錯值）**：`exchange_zone` 只收 `Area/Location` 形式的 IANA 名稱，`UTC`、`GMT`、`EST5EDT`、`Factory`、`posixrules` 與 `posix/`、`right/` 子樹一律拒收；目錄名或過長名稱（zoneinfo 拋 `OSError`）同樣拒收。拒收時該鍵整批不寫、skipped 寫明「無法辨識」，不讓整張表炸掉。日後若新增回報這類名稱的標的（例如某些加密貨幣報價可能自報 `UTC`），該鍵會整批不寫；要支援須另案決定（決策者：AI 總管，依稽核 M／N；2026-10-14）。
  - **部分略過的可見度（照實寫明）**：該鍵仍有寫入、部分根被略過（未收盤、重複、週末、當地時刻與基準不一致等）時，`services/v2_tables/settings_store.py` 逐鍵列出略過計數；結果為 `failed` 時附在 `fetch_log.message` 失敗原因之後；**結果為 `ok` 時僅保留在 `persist['skipped_summary']`，目前未接畫面**。接畫面需先出線框草稿；要讓 `ok` 時也寫進 `fetch_log.message`，須改 `44` `fetch_log.message`「成功時為空」的定義，需客戶裁示。`row_count` 照 `44` 定義仍是取回列數（過濾前），未改（決策者：AI 總管，依稽核 M／N；2026-10-14）。
  - **日 K 值與時刻的對應（判讀 B、C、D）**：run `38510633247` 的判讀 B 發現當時正式路徑寫入的「10-13」值與 Yahoo 回應自報的價格推得的前收不符：USD 寫入 31.9278、由 `regularMarketPrice − fulldayChange` 推得約 32.124（差 −0.61%），EUR 差 −1.11%、JPY 差 +0.30%，三者都落在 10-14 當日高低區間之外；且上一次探測時 USD 的 10-12 收盤（前收）31.930，幾乎等於當時寫入的「10-13」值（依據：`probe/fx-obs-date-results` 分支 `results/20261014T041819Z_run38510633247/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261014T041819Z_run38510633247_report.json.gz`）；三幣的寫入值、推得前收、差距 % 與「落在當日高低區間之外」本組已以該報告的 `meta` 與 `raw_excerpt` 重算，結果相符；「上一次探測 USD 的 10-12 收盤 31.930」經稽核組 P 以 `results/20261013T185433Z_run38450455092/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261013T185433Z_run38450455092_report.json.gz`）重算成立〔`regularMarketPrice` 32.145 − `fulldayChange` 0.215〕）。判讀 C／D（決策者：AI 總管轉述兩組獨立判讀，本組只重算了下列標明的數字；依據：探測報告 `probe/fx-obs-date-results` 分支 `results/20261014T064729Z_run38524215912/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261014T064729Z_run38524215912_report.json.gz`）（GitHub Actions run `38524215912`，執行 SHA `753d59c`））：Yahoo 外匯日 K 標日期 D（倫敦當地日期）的那一根，已收盤後 close（與 open）≈ 倫敦 D 日剛開始（約 UTC D 日 00:00、台北 08:00；夏令早一小時）的價格，等於 Yahoo 自己的「D−1 收盤／前收」；所以「觀測日＝D」會讓值與日期錯開一個交易日，週一那根實際是上週五收盤（含週末跳空後首小時的微小差異），前一份報告的 −0.611%／−1.108%／+0.296% 可由此逐位重現。本組以該報告的 `raw_daily_full` 與 `meta_snapshot` 重算成立的只有一件：倫敦 10-14 那一根（收盤為 null）的 open 32.124000549316406 ＝ `regularMarketPrice` 32.138 − `fulldayChange` 0.014；其餘結論是兩組判讀的轉述，本組未重算。
  - **客戶裁示（2026-10-14，原文）**：「匯率採『前一交易日收盤』語意與日期。但這只是批准規則，不代表批准立即開閘。美元必須完成後續實證並通過獨立稽核後才能顯示。EUR／JPY／CNY 未驗證完成前維持資料未備，不得推估、替代或自動換來源。」
  - **實作摘要（前一交易日收盤語意；閘門仍關）**：`services/v2_tables/market_indicator.py::rows_from_daily_close` 有必填參數 `obs_date_rule`。外匯（`OBS_DATE_PREV_WEEKDAY`）：觀測日＝日 K 日期 D（交易所當地日期）的前一個平日（`prev_weekday`；週一 → 上週五；不查國定假日，國定假日造成的觀測日錯置見下方開閘前條件 (e)）；^VIX 等非外匯（`OBS_DATE_SAME_DAY`）：觀測日＝D，行為與引入此參數之前相同（本組以 `753d59c` 的同一檔對 3000 組隨機序列逐筆比對，結果全同；這是抽樣，不是窮舉）。外匯與否沿用既有判定，不從代碼或名稱猜：`INDICATOR_SPECS` 中受外匯閘門管的鍵（`phase1 == "write_if_fx_verified"`，目前只有 `fx_twd_per_usd`，量測於 `2b38ac1`）與 `build_fx_indicator_table` 交出的鍵。各規則作用的日期：未收盤、週末、當地時刻基準看位移前的 D（未收盤那根的 close 是即時價，位移後雖早於界線仍不寫）；同一觀測日重複看位移後的觀測日（例如週日根與週一根都映到上週五 → 兩根都不寫、上週五整天不寫，不擇一）；`release_date` 仍＝觀測日（Q3(a)）。判讀 A 的 A1（只有一根盤中值的代碼，已收盤根只有一根時分母為 1、過半數規則必然成立，若那一根是前一天停更的報價、或在週末取數，會被當成收盤寫入）：外匯另加最少根數門檻 `FX_MIN_REFERENCE_VOTES`＝20（基準時刻的票數未達門檻 → 該鍵已收盤根全部不寫；`services/v2_tables/market_indicator.py` 於 `b94068c0` 為 20），依據同一份報告 `range=2y` 下 USD／EUR／JPY 各 517 根已收盤、CNY／CNH 各 1 根（盤中值，倫敦 10-14 07:44；已收盤 0 根；本組已以該報告 `raw_daily_full` 重算確認）；20 約為四週的平日，健康序列不會卡到。⚠️ 門檻只套外匯；^VIX 不套（它已上線、改動會改變現行行為），^VIX 若出現極少根的序列仍會走過半數規則 —— 登記，不處置（決策者：AI 總管）。探測腳本的 `production_rows` 依正式路徑對該代碼的語意跑（`yahoo_ticker_obs_date_rule`），並有 `daily_value_check.fixed_offset_scan`（交易所當地 D 日 00:00＋k 小時，k∈[−6,+26]，逐 k 取小時價與日 K close 相對差的中位數；終點版與起點版各一份）—— 兩組判讀都指出「最接近值」方法分不出時刻。測試：`tests/test_v2_tables_market_indicator_fx_prev_day.py`（含報告片段黃金檔、閘門關閉時逐欄相同的 literal 黃金檔）。
  - **閘門**：`FX_OBS_DATE_RULE_VERIFIED` 仍為 `False`（`services/v2_tables/market_indicator.py` 於 `b94068c0`；匯率仍不取數、不寫列）。以真實回應確認後才可以只改那一格；它是全部匯率共用的閘門，美元先開時須另加逐幣閘門，不得因它打開就連帶顯示其他幣別（`build_fx_indicator_table` 說明已登記）。
  - **開閘前尚需**（決策者：客戶〔美元須實證並通過獨立稽核〕、AI 總管〔條件清單〕）：(a) 在冬令錯位期（倫敦 10-25、紐約 11-01 回冬令）再跑探測，時段 2026-11-02～約 11-24（上限約 11-26，主分布最完整約 11-04～11-21；小時 K 取 `range=1mo`，約 11-26 之後窗口不再含 10-26～10-30），或明年 3 月兩地夏令錯開期：紐約 17:00 與倫敦 22:00 在兩地同為冬令或同為夏令的週次是同一個瞬間，日 K 值對應探測在那些週次**無法區分**「紐約收盤快照」與「倫敦 22:00 快照」，只有兩地夏令切換錯開的週次（今年秋季：倫敦 10-25 已回冬令、紐約 11-01 才回）兩者相差一小時才有判別力；(b) 下一筆標 10-14 的日 K 值落在 Yahoo 前收 ≈ 32.124（新語意下寫成觀測日 10-13；兩份報告兩種算法一致，來源：run `38510633247` 的 `regularMarketPrice` 32.164 − `fulldayChange` 0.04、run `38524215912` 的 32.138 − 0.014，以 `fulldayChangePercent` 回推得同一個值；`chartPreviousClose` 為 32.13；容差未定，開閘稽核時另定並寫明來源）；(c) 小時 K 時間戳慣例（區間起點或終點）以真實回應實證；(d) 09-15～09-17 三天日 K 值與小時 K 對不上的原因查明；(e) **國定假日映射**（決策者：AI 總管）：開閘前必須解決，使觀測日符合客戶裁示的「前一交易日」日期；處理方式另案設計並經獨立稽核，本輪不實作；(a)～(e) 完成後並經獨立稽核。EUR／JPY／CNY／CNH 另需各自的驗證方法，未驗證前一律資料未備。進度：(a) 已於 2026-11-08 執行一次（run `42455423910`），該次證據分析（`docs/evidence/fx_obs_date_winter_probe_2026_11_08.md`）的結論是 (a)～(e) 沒有一項可以寫成「已完成」；登記見 `docs/BACKLOG.md` BL-0217。
  - **登記（稽核 X N1；開閘前條件 (e) 的實測）**：Yahoo 在國定假日（例 01-01、12-25、04-21）給收盤為 null 的根，L1 `.dropna()` 把它丟掉；下一根（例 D＝01-02，值約等於 12-31 收盤）位移後映到 `prev_weekday`＝01-01（假日），真正的前一交易日 12-31 反而沒有列。依探測報告 run `38524215912`（`probe/fx-obs-date-results` 分支 `6dd3e62`（該分支三份報告保存於 main：`docs/evidence/probe_fx_obs_date/`））`range=2y` 的 USD／EUR／JPY 日 K（三幣結果相同），被寫成觀測日的假日：2024-12-25、2025-01-01、2025-04-21、2025-12-25、2026-01-01；因此沒有列的交易日：2024-12-31、2025-04-17、2025-12-24、2025-12-31。⚠️ 本組重算的是「有沒有任何收盤非 null 的根位移後落在該日」，未再套重複、未收盤、時刻基準等其餘判定。處置：列為開閘前條件 (e)。
  - **2026-10-14 登記（稽核 X N2；EUR／JPY 實測不支持外推）**：稽核 X 以真實小時 K 做固定位移掃描（交易所當地 D 日 00:00＋k 小時）：USD 最佳 k＝+1，中位絕對相對差約 0.004%（n＝21）；EUR 各 k 的最佳值約 0.10%；JPY 各 k 約 1%，日 K 與小時 K 看起來是不同序列（例 JPY 10-13 日 K 0.20140，同時段小時價 0.1992）。⇒ **美元的實證不能外推到 EUR／JPY**；`build_fx_indicator_table` 套同一條規則只是規則層面，EUR／JPY 未驗證前維持資料未備。⚠️ 上列數字出自稽核 X，本組未重算。
  - **2026-10-14 登記（稽核 X N4；外匯語意下的延遲，只寫文件、不改程式）**：取數當天那一根是盤中值、不寫，前一天那一根位移成再前一個平日，所以最新一列的觀測日是「取數日往前兩個交易日」。MKT 新鮮度徽章 `delay_days`（`44` MKT-7：取得日期減觀測日，日曆日）因此在週一、週二取數時顯示「延遲 4 日」（週一取 → 最新觀測日上週四；週二取 → 上週五），週三～週五為 2 日。開閘前須向客戶說明。
  - **2026-10-14 登記（#957 延後項）：過半數自證擋不住「錯位根佔多數」**。同一序列若多數根都錯位，錯位的時刻會成為基準、那些根以錯的日期寫入；真正擋得住的是重跑探測、以真實回應檢查。程式註解同步寫在 `rows_from_daily_close`。#957 延後的兩條反例測試（未收盤根只投票不入分母；重複根替錯位時刻投票）已補在上述測試檔。決策者：AI 總管。

**2026-09-27 登記（客戶裁示 U9 帶出，只登記）**

- (j) **`44` 下次解凍清單：`DIRECT` 保留列。** `44` 第 4.4 節（`policy` 表）規定「`DIRECT` 這一列固定存在」，與 U9「`DIRECT` 列暫不開放」牴觸。`44` 已凍結，本輪不改；下次解凍 `44` 時一併處理。**出口**：下次解凍時，落在 `44` 第 4.4 節就地改（照 `44` 體例劃線保留），或登記到 `44` §7.3「待裁決」；兩者擇一，由那一輪的總管決定。4.10 已加一行指向本條。本組查過 repo 內有沒有既有的「`44` 解凍清單」：以 `git grep -nE "下次解凍|解凍清單|待解凍|解凍時" 9203329 -- '*.md'` 掃（釘在開工基底 `9203329`，本文件自己加了這些詞，不能掃工作樹），0 命中，所以登記在這裡。**正控**：同一條指令把 SHA 換成 `c8c2fb0`（加入 (j) 之後的 commit）會命中本文件 2 行（Q4 那一格與本條），證明這條指令找得到這類字，0 命中不是指令本身失效。
- (k) **hld 頁如何顯示 `DIRECT` 未定。** `44` 的「直接持有」是 HLD-5（單檔展開）保單欄的顯示方式，與 U9 所管的 ALO `DIRECT` 列**不是同一件事，不可混用**（出處：交接本（分支 `docs/handover-latest` @ `fce9176`（保存於 main：`docs/evidence/branch_archive/docs-handover-latest/fce9176_handover_2026_09_26_latest.md`））第 5 節「已裁示（2026-09-27）」U9）。hld 頁遇到 `DIRECT` 持倉時怎麼顯示，交接本第 2 節「登記待辦」仍列為未定，本條登記為待辦。另登記（只登記，須另行處理）：HLD-5 的「直接持有」與 `DIRECT` 保留列（`44` 4.4，`policy_name` 為「直接持有」）之間有牽連，而第一階段不產生該保留列（見 2.2 U9 段，文件組依 U9 推得；交接本 R2（@ `fce9176`）未載此句）。決策者：客戶〔U9 原文〕；文件組〔同步寫法〕。
- (l) **ACCEPTANCE 待補「時刻為推定」一條（另案處理）。** 依客戶 2026-09-27 裁示 R1＝B，`holding.last_synced_at` 的時刻固定取當日 12:00 台灣時間（04:00Z），是推定值；驗收條件要能檢查畫面不把它當成實際核對時刻呈現（文件組推導，非客戶裁示）。本輪不改 `ACCEPTANCE.md`。

**2026-10-14 登記（exp 正式模式批 C 的 C1：L1 自報基本資料取數，只登記限制）**

- (m) **新 L1 檔 `repositories/fund/declared_profile.py` 的職責。** 三支函式把既有來源對一檔基金「自己寫了什麼」原樣交出：`fetch_moneydj_basic_fields`（MoneyDJ 基本資料頁 yp011000／yp011001，只收字面完全相同的「基金名稱」「計價幣別」「配息頻率」「成立日期」四個標籤，「最高經理費」不讀）、`fetch_tdcc_listing`（TDCC OpenAPI 3-2 清單的名稱與計價幣別）、`fetch_fundclear_declared_ccy`（FundClear `GetFundBasicInfo` 回應 `Data` 裡的幣別，並記下取自哪個鍵；成立日期不讀）。回傳帶 `status`（`ok`／`not_listed`／`failed`；MoneyDJ 那支目前只會是 `ok` 或 `failed`，見 (n)）、原始字面、出處、取得時間、逐網址嘗試紀錄（含失敗種類）與失敗原文；幣別字面不在 L1 正規化，留給 L2。快取只收 `ok` 與 `not_listed`；`failed` 另記 5 分鐘失敗記憶（期間不發請求，回傳帶 `cooling=True` 與剩餘秒數，原文與嘗試紀錄沿用上一次）。代碼在進快取前先去空白、轉大寫。未新增資料來源或 API。
- (n) **這個檔已知的限制（照實登記，本 PR 不處理）。**
  - `sources._tdcc_get` 把非清單回應**永久**快取成 `[]`，清單本身也永不過期（裸 dict、無 TTL）。前者讓 `fetch_tdcc_listing` 在該行程內恆判 `failed`，直到行程重啟；後者讓它外層的 1 小時快取過期後，拿到的仍是同一份舊清單。本 PR 依派工不改 `_tdcc_get`。
  - 因此 **TDCC 清單的取得時間不可考**：`fetched_at` 固定為 `None`，改記 `observed_at`＝本模組在這個行程內第一次觀察到這份清單（以物件身分判定是不是同一份）的時刻，語意是「清單取得時間**不晚於** `observed_at`」。
  - FundClear 回應的 `Data`／`Currency` 鍵名**仍未以真實回應驗證**（探測 9/9 回應非 JSON，見 (aa)）：判準照 repo 既有解析碼寫成。FundClear 只收大寫 `Data` 鍵，沒有就判 `failed`，鍵名若其實是別的寫法，這支會一直是 `failed`，不會猜。MoneyDJ 基本資料頁與 TDCC 3-2 欄名已由 #961 探測報告驗證，見 (aa)。
  - **MoneyDJ 那支一律不判 `not_listed`**：(a) 只有一個負控樣本、一次探測，「無資料」頁能不能穩定代表「查無此代碼」尚未確定；(b) 維護頁、短暫的空殼頁也可能讓**真代碼的四個網址全部不符**，此時判 `not_listed`（並快取）就會把暫時的異常說成沒有這一檔。分類見 (aa)：全部 404 → `not_found`，頁面回來了但不符判準 → `unrecognized_page`，只有取不到才是 `failed`。（決策者：AI 總管；依據：稽核 M 的實跑反例 —— 四個網址都回空殼頁、或都回含「基金 淨值 績效」字樣的「系統維護中」頁、或 tcb 兩個 404 加 www 兩個空殼，判成 `not_listed` 並快取 1 小時都是錯的；沒有真實樣本時，「正常頁」與 404 都證明不了查無此代碼，404 更像路徑或主機出問題，與 FundClear 那支「404 不當成沒有這一檔」的標準一致。）
  - FundClear 回應的錯誤旗標（`Success`／`IsSuccess` 為 False，或 `Data` 為空而 `Message` 非空 → 判 `failed`、不判 `not_listed`；**旗標值為字串 `"false"`（大小寫不分、去頭尾空白）同樣算 False**，其他非布林值如 `0`、`"0"` 不算）是**保守推定**：repo 內沒有 FundClear 錯誤回應樣本，鍵名照常見慣例寫。
  - TDCC 回 200 但不是 JSON 時，冷卻分類記為 `server_error`（`shared/backoff_policy` 既有分類裡最接近「有回應但內容不可用」的一種），沒有新增分類常數。
- (o) **C1 L1 檔的已知限制（只登記）。**
  - **失敗記憶沒有容量上限**：過期的那一筆只在同一個（函式、代碼）再被查詢時才回收，沒有背景清除；實務上筆數受代碼總數限制。
  - **沒有 single-flight**：同一個（函式、代碼）被並行呼叫時，各自都會出門取數，不會合併成一次。
  - **主機冷卻造成的 `failed` 會被延長**：host 冷卻中的那一次 `failed` 同樣進 5 分鐘失敗記憶，即使冷卻先到期，也要等記憶過期才會重打。
- (p) **舊殼模式（只登記）。** `declared_profile.py` 經由 `fund_fetcher` 取用 `fetch_url_with_retry`；`fund_fetcher` 在 import 時會間接載入 streamlit 與 services，這是既有的舊殼寫法，本 PR 沿用、不處理。
- (q) **（已結案，處理方式見 (v)）** set 頁「重新取數」原本清不到 `declared_profile` 那三支 L1 的快取（成功快取與失敗記憶），改由 `refetch_nav` 清；沒有加進 `settings_store.py::refetch_cached_functions` 的清單（理由見 (v)）。

**2026-10-14 登記（C2 前置：MoneyDJ 基本資料頁真實樣本探測，只登記目的與判讀方式）**

- (r) **MoneyDJ 基本資料頁真實樣本探測（工具與連線路徑；結果見 (aa)）。** 本環境連不到 MoneyDJ，故比照 `scripts/probe_fx_obs_date.py` 的先例，新增 `scripts/probe_moneydj_basic_page.py` 與 `.github/workflows/moneydj_basic_probe.yml`（push 到按鈕分支 `probe/moneydj-basic-trigger` 或手動觸發；執行的一律是 main；報告推到 `probe/moneydj-basic-results` 的 `results/<時間戳>_run<run id>/report.json`）。不新增來源或 API：網址由 `declared_profile._moneydj_urls` 產生（yp011000／yp011001 × tcbbankfund／www 共 4 個網址；於 `753d59c` 讀碼確認），連線照 `declared_profile` 的 `fetch_url_with_retry(url, timeout=20, retries=1)`，冷卻中的主機不發請求。
  - **連線路徑**：`infra.proxy.get_proxy_config()` 只讀 `st.secrets`，Actions 上沒有 `secrets.toml`。本組查過 repo 內先例：`weekly_nav_backfill.yml` 等幾支 workflow 把 `PROXY_URL` 放進環境變數，但經 `infra.proxy` 的取數路徑不讀環境變數；只有 `scripts/fetch_nav_cache.py` 以自建 Session 讀它，不經 `infra.proxy`。沒有先例把環境變數橋接進 `infra.proxy`，故本探測不使用該 secret。⇒ **本報告量到的是 GitHub runner IP 直連的結果，與 production 經 NAS 代理的路徑不同**（報告頂層 `network_path` 同此）。
  - **對象與順序**：派工單指定的 8 個代碼（境內 `ACCP138`；其餘為境外與保單平台代碼），另加一個負控代碼，排在第 2 位。負控字串不寫進本文件（`CLAUDE.md` §-2.A 第 8 款），生成規則是「`NX` ＋ 探測啟動時 Unix 秒的大寫十六進位」。報告內記錄本輪生成的負控值，屬資料產出、不作為掃描用字表（此判斷由 AI 總管作出，未經第二組驗證）。取數先廣後深：第一輪各代碼只取首選頁型的網址，第二輪再取次要頁型。
  - **退避**：主機在冷卻中不發請求；冷卻分類為 `unreachable`／`server_error` 時，在 30 分鐘預算內等它自然到期再續，每個主機最多等一次；`blocked`（403）、`rate_limited`（429）不等。每次等待或不等的理由記在報告 `waits`。sleep 只在確實要發請求前。
  - **報告記什麼**：逐網址記 HTTP 狀態、最終網址、回應長度、原始位元組（gzip 後 base64）、`<title>` 原文、`_parse_label_table` 的四個標籤值、整頁可見文字是否提到代碼（舊判準，欄名 `would_be_ok_old_rule`）。含「基金名稱」的候選表逐張記錄（張數，以及每張是否提到代碼）；被選中的那張（候選中的第一張，即 `_parse_label_table` 對整頁選中的同一張）分兩版記錄是否以詞界提到代碼：**自身版**＝該表文字扣掉其巢狀表的文字（含 `th`、`caption`，不含註解與 `script`），**含巢狀版**＝該表節點全部文字。另各代碼呼叫 `fetch_tdcc_listing`、`fetch_fundclear_declared_ccy` 並照錄完整回傳；`fetch_moneydj_basic_fields` 不另呼叫（腳本分析的是已存下的 HTML）。TDCC 3-2 的比中規則與正式函式相同（只看第一個非空代碼欄），整份清單 gzip＋base64 存進報告（預估超過 2 MB 改存欄名與每列代碼、名稱欄）。報告逐代碼覆寫，最後一次為完整版（`complete=true`）。
  - **已知限制**：退避鍵是主機；`blocked` 不等，被 403 擋下的主機在冷卻期內後面的網址都記為 `cooldown`、沒有樣本（本組在開發環境以真實連線試跑一個代碼時，`www.moneydj.com` 與 `tcbbankfund.moneydj.com` 各失敗一次〔分類 `unreachable`〕後進冷卻）。

**2026-10-14 登記（exp 正式模式批 C 的 C2：資料層）**

> ⚠️ **語意衝突的教訓（2026-10-14 稽核 W 的 BLOCKING）**：C2 第一版把 L1 私有函式 `declared_profile._parse_label_table` 的回傳由兩值改成三值，而平行的 #961 探測腳本以兩值接收 —— **兩邊各自全綠、文字上不衝突，合併後才炸**（文字合併只看得到同一行的衝突，看不到「同一個函式的呼叫端在另一條分支」）。現已恢復兩值介面、另開 `_parse_label_table_with_node`。往後：**改任何被別處呼叫的函式（含底線開頭的私有函式）的簽名或回傳形狀前，先查所有開著的平行分支有沒有呼叫它；寧可另開新函式，也不要改舊介面**；合併前先試算合併樹（`merge-tree --write-tree`）並跑雙方測試。

- (s) **`services/v2_tables/exp_profile.py` 的職責與逐欄規則。** 把 C1 三支 L1 的回傳逐欄判成 `ok`／`not_ready`（⬜資料未備）／`fetch_failed`（⛔ 取數失敗）／`inconsistent`（多來源不一致，畫面以 ⬜ 呈現），每一格附出處（`sources`、`failed_sources`、各來源原字面 `raw`、`fetched_at`、TDCC 的 `observed_at`、`reason`）；原文不遮蔽，遮蔽在 L3 做。輸入是 `fund_keys.resolve_full_keys` 的結果，對照失敗的代碼不取數、各欄 ⬜「代碼無法對照：<原因>」。
  - 名稱：只採 MoneyDJ，且要過 (aa) 的身分判準。
  - 成立日期：只讀 MoneyDJ「成立日期」；去頭尾半形／全形空白後，字面須為「4 位 ASCII 年 ＋ 分隔符 ＋ 1～2 位 ASCII 月 ＋ 同一個分隔符 ＋ 1～2 位 ASCII 日」，分隔符為 `/` 或 `-`；內部空白、全形數字、前後分隔符不同一律拒收；再以 `strptime` 驗日期存在、年份不早於 `MIN_INCEPTION_YEAR`＝1900（`services/v2_tables/exp_profile.py` 於 `b94068c0` 為 1900；`0099/01/01` 這種四位數字不收）、不晚於台灣今天（`build_profiles(..., now=)` 注入，`parse_inception(raw, today=)` 必須給 `date`）；輸出補零的 ISO `YYYY-MM-DD`。不存在的日期（例 2018/02/30）與其他寫法 ⬜，原因寫原字。理由：月日不補零沒有歧義，拒收只增加 ⬜資料未備（稽核 V、W 兩組獨立建議）；MoneyDJ 真實頁面成立日期 8/8 皆補零 `YYYY/MM/DD`（見 (aa)）。決策者：AI 總管。
  - 配息方式：MoneyDJ「配息頻率」去頭尾空白後整欄精確比對 §6.1 對照表（`DIVIDEND_FREQ_TO_POLICY` 逐字照該表，本組對讀過，與派工單摘錄相同）；「不寫入」那一類 ⬜「依對照表不判定配息方式」，表外 ⬜「不在對照表」。
  - 經理費率：恆為空、⬜「來源未提供經理費率（不以「最高經理費」代替）」。
  - 幣別：三來源各自歸類（值／認不出／沒提供／未收錄／取數失敗／身分未核實），值用 L1 `repositories/fund/sources.py::normalize_declared_ccy` 正規化（`_normalize_declared_ccy` 的公開名稱，舊名照留；**L2 對它的依賴登記在此**：幣別認不認得完全由這支決定，改它就會改 exp 的幣別判定；決策者 AI 總管；稽核 V／W）；恰一種 ISO 且沒有「認不出」→ `ok`；兩種以上、或「認不出」與值並存 → `inconsistent`；沒有值時有失敗 → `fetch_failed`、沒有失敗 → ⬜。**有值但另有來源失敗**由常數 `PARTIAL_FAILURE_POLICY` 決定，**客戶 2026-10-14 裁示（有意識的政策變更；決策者：客戶）：預設 `"accept"`**（`services/v2_tables/exp_profile.py` 於 `b94068c0` 為 `"accept"`）—— 其餘已成功的來源若一致且證據充分，可顯示該值；同時保留來源失敗標示與原因；**不得把失敗來源當成一致證據**。「證據充分」＝至少一個成功來源給出可正規化的 ISO 值，且所有成功來源之間沒有不同的 ISO、沒有「認不出」；MoneyDJ 未綁定（身分未核實）不算成功來源。此時該格 `ok`、值為一致的 ISO、`sources` 只列成功且同意的來源、`failed_sources` 列失敗來源、`reason` 寫失敗來源與原因摘要（每個來源取原文第一行、超過 80 字截斷，冷卻中另註明；完整原文在 `source_status`）。`"fail"`（整格 ⛔）保留為可切換的從嚴行為，兩種行為都有測試，正式路徑不用。失敗的來源可能報的是另一種幣別；客戶接受這個風險，換取畫面不因單一來源失敗而整格 ⛔，失敗照樣標示。
  - `declared[代碼]`＝幣別 `ok` 時的 `(ISO, "meta:<來源+來源>")`，出處字串只由 `MoneyDJ`／`TDCC`／`FundClear` 依此順序組成，過得了 `nav_dividend` 的出處白名單。
  - 列層 `fetched_at`：被採用來源中最舊的實際取得時間（只看 MoneyDJ、FundClear）；只有 TDCC 被採用時為空（TDCC 只有 `observed_at`）。三來源對每一檔都失敗 → `table_wide_failed`。
- (t) **`services/v2_tables/exp_nav.py`：§4.4「L2 不另疊快取」的有意偏離（決策者：AI 總管）。** 在 `build_nav_dividend_tables` 外面逐檔記憶：成功 `TTL_15MIN`（本層時鐘從存入本層起算，而存入時拿到的可能已在 L1 快取裡放了將近 15 分鐘，**最壞約 L1 TTL ＋ L2 TTL（約 30 分鐘）才重打**；每列的 `fetched_at` 是實際取得時間、命中時原樣交回，不會把舊資料說成新的；2026-10-14 · 決策者 AI 總管；稽核 V／W）、失敗 300 秒（`TTL_5MIN`，期間內不重打、回上一次的失敗原文並標冷卻與剩餘秒數）。鍵：代碼、`full_key`、`chain_code`、`declared_ccy`、`declared_ccy_source`、`portal`（本組多加，從嚴）、台灣日期。`fetched_at` 沿用 L2 輸出。以 `register_cache` 登記名稱 `exp_nav_memo`，set 頁 `refetch_nav` 會清。
  - **依據：計數測試**（`tests/test_v2_tables_exp_nav.py::TestCountBasis`，以 `753d59c` 為底實跑；用 `tests/_a_chain_stub.py` 把 A 鏈葉節點換成記錄呼叫的替身、走真的 A 鏈）：(1) `build_nav_dividend_tables` 本身沒有記憶，同一份輸入呼叫兩次、注入的 `chain_fetch` 被呼叫兩次；(2) 每個元件都成功的情境（`H.full_success_scenario`），第二次一個葉節點都沒打（L1 十五分鐘快取命中）；(3) 淨值可用但沒有 wb07／wb01／持股的情境（`S1_complete_fundclear`，B 線第一次就寫得出淨值列）與全敗情境（`S3_all_fail`），第二次照樣把 FundClear 淨值來源再打一次。讀碼：L1 `fund_orchestration._moneydj_url_result_cacheable` 只收每一個元件都成功的結果，失敗一律不快取。⇒ L1 **只讓「全部元件成功」的重跑不出門**，B 線可用但元件不全的成功與所有失敗都會重打，所以成功記憶與失敗記憶都做。
  - 「失敗」＝ 該檔 `nav.errors` 或 `dividend.errors` 有原文；淨值取到但被幣別閘扣下不算失敗。只收 meta 模式（`holding_ccy` 不在鍵裡，收了會錯配 → `ValueError`）。
  - **撤銷條件**：A 鏈 L1 改成「B 線可用的結果都快取、失敗另有記憶」時，本檔即可拿掉。已知限制：沒有 single-flight；`chain_fetch`（測試注入）不在鍵裡；記憶沒有容量上限，筆數受代碼總數與存活時間限制（每次呼叫先清掉過期的）。
  - **2026-10-14 稽核 V／W 回修（決策者：AI 總管）**：(1) **依當下時刻判定的扣下不記憶** —— `nav_dividend` 裡唯一一種是 `_fetched_at_check` 的「取得時間晚於當下超過 300 秒」（淨值整段、累積表各段、配息逐筆都走它），過幾分鐘再判可能就過了，該檔結果裡只要出現這一種扣下就不存；依日期判定的（「晚於當下的台灣日期」）因鍵裡有台灣日期，不受影響。(2) **計價幣別未確定（`declared_ccy_source` 為 None）逐檔隔離**：該檔不取數、不記憶，`withheld` 記 `ccy_undetermined`、回傳的 `not_fetched` 寫原因「計價幣別未確定」，其他檔照常（原本整批 ValueError）。(3) **清除與進行中讀取**：`clear_memo()` 把世代計數加一，清除前開始、清除後才完成的那一筆不寫回。(4) set 頁「重新取數」清 exp 三支 L1、記憶與 TDCC 空清單，改在讀持倉**之前**做，持倉讀不到時也清。
  - 計數測試裡 `nav_history.load_points` 的替身每次都記一筆，是因為替身整支換掉了它；真的 `load_points` 在 B 線範圍內（`nav_history_shared_reads(skip_reads=True)`）回空、不打試算表，所以不算出門。
- (v) **(q) 結案。** set 頁「重新取數」（`settings_store.refetch_nav`）在清 A 鏈快取的同一處，一併呼叫三支 L1 公開的 `cache_clear()`（讀碼確認：`declared_profile._public` 的 `cache_clear` 同時清內層成功快取與該函式自己的失敗記憶）、`exp_nav.clear_memo()`、以及新函式 `declared_profile.reset_tdcc_list_cache_if_empty()`。**沒有**加進 `refetch_cached_functions()`（那份是市場指標的清單，加進去會讓市場指標的重新取數也清這三支）。`_tdcc_cache` 的處理：只在 3-2 存的是 `[]` 時丟掉那一筆，非空清單不動、其他端點不動、**不改 `_tdcc_get`**；清單本身永不過期的問題（(n) 第一條）照舊未處理。冷卻（`infra.source_backoff`）照舊不動。
- (w) **§6.1 對照表規則 1 的 `fetch_log` 寫入尚未實作（現行 main 重驗：NV）。** 規則 1 要求遇到表外寫法時在 `fetch_log` 記 `failed`；C2 資料層沒有寫 `fetch_log` 的接點，表外寫法只在該格 ⬜ 的原因寫原字（`exp_profile` 的 `reason`）。
- (y) **2026-10-14 稽核 V／W 登記（只登記，本 PR 不改）。**
  - 單一來源寫任意三個英文字母（例 `XYZ`）會被 L1 `normalize_declared_ccy` 當成 ISO 幣別收下（`shared.data_quality.normalize_iso_ccy` 只看形狀、不查 ISO 4217 清單；既有行為）。只有一個來源有值時，`exp_profile` 會把它判成 `ok`。
  - 幣別部分來源失敗而判 `ok` 時，該格 `reason` 含失敗來源的 L1 錯誤原文第一行（未遮蔽）。**L3 接畫面時，遮蔽範圍必須涵蓋每一格的 `reason`**，不只 `source_status`。
  - `exp_nav` 記憶的大小只受代碼總數與存活時間限制，沒有容量上限；沒有 single-flight（同一檔並行查詢各自出門）。
- (z) **2026-10-14 #963 之後的收尾（稽核 V／W 的可選項；以 `1a15077` 為底；決策者：AI 總管；技術實作，不送客戶）。** 本 PR 不接 UI、不改 `ui_v2/`、不改 `44`、不改 `nav_dividend.py`。
  - **混合配息測試**：一檔兩筆配息，一筆正常、一筆 `fetched_at` 晚於當下超過 300 秒 → 寫一列、`withheld` 為空、`skipped` 帶標記、本次不記憶；時鐘前進 200 秒後重判得兩列。原本只有單筆版，單筆版的配息整段 `withheld` 也會擋下記憶，「`_time_dependent` 不看 `skipped`」的突變在單筆版下存活；新測試把它打紅。
  - **較舊的失敗不蓋掉較新的成功**（`exp_nav`）：每一筆記憶另記取數開始時刻（本檔注入的時鐘）；寫回時若該鍵已有開始時刻較晚的成功記憶就不覆蓋。只保護成功；開始時刻相同時照舊由後完成者寫回。測試以重入模擬交錯（取數期間不持鎖），不靠執行緒時序。
  - **`declared_ccy_source` 鍵不存在仍 `ValueError`**：只有明確給 `None` 才逐檔隔離成 `ccy_undetermined`；鍵不存在屬程式錯誤，照 #963 之前的行為（(t) 稽核回修 (2) 的「`None`」自此只指明確給的 `None`）。
  - **`_time_dependent` 的判法**：讀碼結論 —— `nav_dividend` 的 `skipped` 是純文字串列，沒有原因代碼欄（整段扣下另有 `withheld` 代碼）。因此維持比對 `TIME_DEPENDENT_REASON_MARK` 字面，另加守衛：直接呼叫公開的 `build_nav_dividend_tables` 造出「配息逐筆」與「淨值整段」兩種晚於當下的情境，斷言原因文字含該標記；`nav_dividend` 改這段文案即紅。
  - **(t) 那句的射程補註**：(t) 稽核回修 (1) 寫「`nav_dividend` 裡唯一一種依時刻判定的扣下是 `_fetched_at_check`」—— 射程限 `services/v2_tables/nav_dividend.py`；經兩組獨立讀碼（稽核 V、W）一致。
  - **set 頁「重新取數」持倉讀不到時也清 A 鏈 L1**（`nav_dividend.CHAIN_CACHED_FUNCTIONS`）：清除移到讀持倉之前。理由：客戶語意是「重新取淨值」，持倉讀不到時 exp 記憶已清、A 鏈 15 分鐘 L1 卻還在，下一次 exp 取數會命中舊 L1。讀碼確認這六支的 `cache_clear()` 只動行程內記憶（`_ttl_cache` 清 dict 並歸零命中統計；`_daily_cache` 只清 dict、不歸零命中統計）、不印不寫 log；持倉讀取與代碼解析不經這六支快取；錯誤訊息、回傳值、`fetch_log` 筆數不變（有測試對照）。後果照實寫：A 鏈 L1 是同一行程共用的快取，清掉之後，同一行程裡其他頁面（hld、舊樹頁面）下一次用到時會重新取數。
  - **「只保護成功」的後果**：較晚開始的一輪取數失敗、而較早開始的另一輪成功並在它之後才完成寫回時，較新那一輪當下照實顯示 ⛔ 取數失敗；之後的查詢命中較舊那輪的成功記憶而轉回有值 —— 同一檔在相鄰兩次查詢之間會翻轉一次（⛔ → 有值）。列的 `fetched_at` 是當初實際取得的時間，畫面不會把它說成新的。
  - **存活時間與先後判準各用各的時刻**：存活時間從整次呼叫開始（`tick`）起算；先後比較用每一檔自己的取數開始時刻（`started`）。同一次呼叫裡 `tick ≤ started`，故成功記憶不會活超過 TTL。
- (aa) **MoneyDJ 基本資料頁身分判準、TDCC 代碼無法對照（依 #961 探測報告；以 `17840f3` 為底；決策者：AI 總管；技術判定，不送客戶）。** 依據：`origin/probe/moneydj-basic-results:results/20261014T101710Z_run38548232056/report.json`（保存於 main：`docs/evidence/probe_moneydj_basic/20261014T101710Z_run38548232056_report.json.gz`）（`complete=true`；GitHub runner **直連**，與 production 經 NAS 代理的路徑不同）；18 頁原始 HTML 已逐頁存成 golden fixture（`tests/fixtures/moneydj_basic/`，gzip，真實代碼頁 sha256 與報告逐頁相同；負控頁的代碼換成佔位符、測試內現編代碼代回）。
  - **實測**：8 個真實代碼在 www 首選頁型都回 200、各有恰 1 張含「基金名稱」的表、四欄字面都讀得到（成立日期 8/8 補零 `YYYY/MM/DD`；幣別 8/8「美元」，境外頁尾端帶 `&nbsp;`、L1 去頭尾空白時已去掉；配息頻率月配 6、季配 1、空白 1）。**但頁面可見文字（含那張表）完全沒有出現代碼**：代碼只在 href／onclick 與 `<script>`、照請求網址原樣回顯；回顯次數（不分大小寫）：真實首選頁 25～30 次；**真實境外代碼打到 yp011000 的空殼頁與負控空殼頁都是 19 次、完全相同**，所以回顯分不出真假。⇒ 以「可見文字或那張表自身提到代碼」認定身分的做法 8/8 不成立（結構上不可能成立）：這種判準會對 8 檔真基金全部回 `failed`，把正常取回的頁面錯標 ⛔，且與負控輸出相同；因此身分判準如下一條。
  - **現行身分判準**（`declared_profile._identify_name_table`）：以**請求的代碼**取頁 → 200 → 首選或次要頁型回傳的頁面中**恰有一張**含「基金名稱」標籤的表，且該表「基金名稱」只有一個值、經 `declared_profile.name_is_blank` 判為非空（去除空白、`\xa0`、Unicode Cf 類後非空，且不是佔位字 `N/A`／`NA`／`-`／`--`／`—`／`－`／`無`／`無資料`／`null`／`None`，全半形、大小寫不分；總管裁定；L2 `_fund_name_cell` 共用同一支；浮點 NaN 判空 —— **射程只到 `float` 與其子類**，`np.float32` 的 nan、`pd.NA`、`Decimal("NaN")` 會照 `str()` 判成非空；production 的名稱欄一律是 HTML 文字，碰不到這些型別，只登記不改）；**且回應的最終網址（`.url`）主機是 MoneyDJ 已知主機、代碼參數 `a`（不分大小寫）等於請求代碼**——不符或取不到 `.url` 都不採用（嘗試紀錄另記 `final_url`、`redirect_count`）。兩張以上含該標籤的表（不論幾張非空）→ 不採用。信任模型同 A 鏈淨值取數（「代碼 → MoneyDJ 網址」即身分）。頁型不符時 title 仍帶基金名稱但表內四欄全空 → 不採用，**不改用 title 取值**。ok 結果的 `binding` 為 `{method: "requested_code_populated_name_table", identity_confirmed, name_table_count, populated_name_table_count, name_nonempty, code_in_label_table, code_in_page_text}`；`code_in_label_table`、`code_in_page_text` 兩鍵降為附加資訊、值照實（真實頁面皆 False）。L2 `exp_profile._bound` 看新判準的欄位（`is True`；`name_table_count`、`populated_name_table_count` 皆須為 int 1）。
  - **錯誤分類據實**（L1 status；L2 對應）：頁面 200 但不符判準（空殼、「無資料」、頁型不符的空表、兩張以上名稱表、名稱自相矛盾或佔位字、最終網址不符或取不到）→ `unrecognized_page` → 畫面 ⬜「MoneyDJ 頁面無法確認是本檔：<逐網址原因>」，**不是** ⛔；四個網址全部 404 → `not_found` → ⬜；只有取不到（網路錯誤、逾時、403／407／429、5xx、host 冷卻中、非預期例外，以及 **200 但內文空白**——總管裁定：沒讀到內容不能說不是本檔，與 FundClear 一致）才是 `failed` → ⛔。⛔ 的原因只列**取不到**的那幾筆嘗試（L1 `failure_reason`；404 不是失敗、不列），名稱／成立日期／配息三格與幣別格的失敗摘要都用它。沒有任何網址 ok 時依序判：任一網址取不到 → `failed`（沒讀到的那一頁可能正是本檔）；否則任一網址回來了但不符 → `unrecognized_page`；否則 → `not_found`。後兩者與 `failed` 一樣只進 5 分鐘失敗記憶、不進 1 小時成功快取（維護頁、暫時 404 可能是短暫的）。MoneyDJ 仍不判 `not_listed`。
  - **TDCC**：3-2 清單（5,295 列）用另一套代碼（例 `GLIACU`、`AGIF-FVGM`），探測的代碼在全部欄位 0 命中，所以 TDCC 的代碼體系與 MoneyDJ 的代碼不同。清單取得成功、代碼 0 命中 → status `code_unmapped`，L2 幣別歸類「代碼無法對照（TDCC 清單使用不同代碼體系）」，不叫「未收錄」；幣別格 ⬜ 的標頭為「各來源未取得幣別」（細項逐來源寫）。attempt 的 detail 依清單實際有的代碼欄據實寫（探測報告的欄名清單**沒有**「境外基金代碼」欄，不寫「兩欄 0 命中」）。**不以基金名稱模糊比對去找對應。** TDCC 自此對 MoneyDJ 代碼形同不提供幣別；要讓 TDCC 成為幣別來源，需要一份代碼對照（新資料源或新對照表），屬新需求，本條不做。
  - **待查：FundClear `GetFundBasicInfo` 9/9 `JSONDecodeError`（回應非 JSON）。** 報告沒有存回應本文，原因未知（可能是直連被擋回 HTML、端點改版、或需要特定標頭）；直連路徑，production 經 NAS 代理是否相同未驗。本 PR 不修 FundClear，探測腳本也沒有加存失敗本文（腳本只改了判準欄名，見下方「探測腳本欄名」）；**下一次探測應保存失敗回應的前 2 KB**（狀態碼、Content-Type、本文開頭）再判。
  - **登記：tcbbankfund 子網域兩頁型對本次探測的 9 個代碼（含 8 個真實代碼）都 404。** 只登記，不改取數順序；是否因直連造成未驗。現況每檔多兩個必然 404 的請求。
  - **未驗**：production 經 NAS 代理的回應是否與直連相同；MoneyDJ 對不存在的代碼是否**永遠**不回某一檔的頁面（只有一個負控代碼、一次探測）。最終網址檢查：兩組稽核讀碼結論是 production 經 NAS 代理（CONNECT 隧道）與直連時 `.url` 都等於請求網址，新規則**不會因代理（CONNECT）或直連路徑誤殺**。⚠️ 若 MoneyDJ 日後把基本資料頁轉址到 `MONEYDJ_HOSTS` 以外的主機，據實分三種（requests 會自動跟隨轉址，`infra.proxy.fetch_url` 拿到的是**轉址目標**的最終狀態碼，而 404 在那裡分類成 `not_found`、不是一般失敗）：(1) 目標回 200 → 該筆 `unrecognized_page`（⬜）；(2) 目標回 404 → 該筆 `not_found_404`，其餘網址也 404 時整體 `not_found`（⬜「…皆 404」）；(3) 目標回 403／500 或連不上 → 該筆 `http_failed`，整體 `failed`（⛔）。三種都持續到更新主機清單為止。（確認方式：讀 `fetch_url` 的 `_fail_kind` 分類與 `declared_profile` 對 kind 的處理，另以真 `requests.Session` ＋假 transport 實跑 200／404／403／500／連不上五種目標，結果與上列一致；腳本未進 repo。）**仍未驗的是 NAS 上 Squid 的真實設定**（`ssl_bump`／`url_rewrite` 是否啟用），風險分兩種（requests 的 `Response.url` 只反映**客戶端看得到的轉址**）：(1) Squid 以 302 等轉址狀態回應（`url_rewrite` 回轉址）→ `.url` 會變 → 判不符，**偏保守**；(2) Squid 靜默改寫（`url_rewrite` 的預設方式，搭配 `ssl_bump` 才看得到 HTTPS 網址）→ 客戶端 `.url` 仍是請求網址 → **最終網址檢查看不出來**，取到的可能是別頁，只剩名稱表判準把關，**偏寬鬆**。另據讀碼：代理模式下 `infra/proxy.py::fetch_url` 是 `_verify = not bool(_proxy)`，即**走代理時不驗憑證**（降級直連時才 `verify=True`），所以 `ssl_bump` 不會因憑證不符被擋下 —— 情形 (2) 在技術上不會被客戶端擋住。`_final_url_problem` 不驗路徑與頁型（路徑由名稱表判準把關）；`a` 值只收 ASCII（非 ASCII 一律判不符），前後空白照舊去除。
  - **登記：MoneyDJ L1 已不產出 `not_listed`，L2（`exp_profile._L1_STATUSES`）仍收它。** 若日後收緊成不收，必須同時改 #966 的契約替身，否則它會變成「L1 回傳型別不符」→ ⛔。
  - **探測腳本欄名**：`scripts/probe_moneydj_basic_page.py` 的 `would_be_ok_now` 改名 `would_be_ok_old_rule`（它算的是舊判準，名字說「現在」會誤導），另加 `identity_rule`（`_identify_name_table` 的結果：problem、張數）與 `would_be_ok_identity_rule`；不含最終網址檢查（腳本分析的是已存下的 HTML）。

- (ab) **Q7 實作現況（exp 正式頁，#966；2026-10-14；決策者：AI 總管；本條只追加，6.1 表內 Q7 原句未改）。**
  - 6.1 Q7 的「配息幣別與淨值幣別不同時顯示不適用」已在 exp 正式頁落地，並依總管 2026-10-14 裁定**只看配息比窗口**：
    資料層（`services/v2_tables/nav_dividend.py`，meta 模式）把「配息宣告的幣別認得出、但與標籤不同」分成扣下代碼 `div_ccy_differs`
    （認不出的仍是 `ccy_conflict`），並在該代碼的 provenance 交出衝突各筆的除息日（`conflict_ex_dates`）；
    畫面層在至少一筆落在配息比窗口內時畫 `⬜ 不適用：配息幣別與淨值幣別不同`，只在窗口外或取不到日期時畫 `⬜ 資料未備`。
  - hld（持倉手填）路徑不產生 `div_ccy_differs`、也不附加衝突除息日；黃金檔照過。
  - 本輪不拿窗口內同幣別的配息去算配息比（衝突時整格不算）。
  - **#966 修正輪 2（2026-10-15；稽核 P 必修；決策者：AI 總管）**：`div_ccy_differs` 這一支提早回傳，
    被剔除的配息列（日期格式不對、出處對不上、沒宣告幣別）原本只記在函式內、不交出；日期壞掉的那一筆也進不了 `conflict_ex_dates`
    （所以 `conflict_ex_dates_missing` 在現行程式下恆為 0）。本輪起**只在這一支**另交出 `provenance["conflict_rejected_rows"]`
    （被剔除的筆數），並把逐原因的計數接在 `skipped` 後面（句型同無衝突那條路：「原因 N 筆不寫」）；
    這一支的 `skipped` 首句改用專用句（「……的幣別不同（…）」，不寫「或認不出」，因為這一支每筆幣別都認得出）。
    `ccy_conflict` 那一支與 hld（持倉手填）路徑的輸出不變。畫面層在被剔除筆數大於 0、或沒有交出這個計數時，
    不再說「只出現在近 12 個月以前」，改寫「無法確認幣別不同的配息是否在近 12 個月內」（狀態仍是 `⬜ 資料未備`；
    至少一筆已確認落在窗口內時仍是 `⬜ 不適用`）。完整紀錄見 `docs/v2/44` 7.3.3。

- (ac) **F3 Q4＝O2「只取 MoneyDJ」建構函式（`services/v2_tables/exp_profile.py::build_moneydj_profiles`；離線候選；決策者：AI 總管；本條只追加，上列各條未改）。** 依 `docs/evidence/gate_d_path_b_contract_package_2026_11_18.md` O2 列與 `…min_contract_scope_2026_11_19.md` A6；以下只登記**已實作的事實**，不新增產品定義。
  - **輸出形狀**：`{"rows", "cells", "source_status", "table_wide_failed", "requested_sources"}`，**沒有 `declared`**；`requested_sources == ("MoneyDJ",)`；`source_status[代碼]` 只有 `MoneyDJ` 一鍵（代碼無法對照者為空 dict），不偽造 TDCC／FundClear 狀態。
  - **取數**：`fetcher` 為**單一可呼叫物**（預設 `fetch_moneydj_basic_fields`；傳入 dict／非可呼叫物 → `ValueError`）；每個去重後的可對照代碼只呼叫一次。TDCC／FundClear 的取數函式**零呼叫**（測試以計數 spy 同時置換 `declared_profile` 公開屬性與 `DECLARED_CACHED_FUNCTIONS` 內捕獲的兩個函式，斷言次數＝0，並以三來源版 `build_profiles` 做感度負控）。
  - **三格取自 MoneyDJ**：`MONEYDJ_CELL_FIELDS = (fund_name, dividend_policy, inception_on)`（基金名稱、配息方式、成立日期），重用 `_fund_name_cell`／`_dividend_cell`／`_inception_cell` 與 `_bound` 身分綁定檢查；三格與 `build_profiles` 在同一 MoneyDJ 回傳下**逐位相同**（含 `mgmt_fee_rate_pct` 格與 `source_status["MoneyDJ"]`），有逐格 parity 測試。
  - **不產出幣別**：`ccy` 格恆為缺值（`status = not_ready`、`value = None`、`reason = TEXT_MONEYDJ_ONLY_NO_CCY`＝「此建構函式不產出幣別（O2：只取 MoneyDJ，未請求其他來源）」），列內 `ccy` 為 `None`；即使 MoneyDJ 頁面有「計價幣別」也不採用。`mgmt_fee_rate_pct` 沿用 `TEXT_MGMT_FEE` 恆缺值。
  - **狀態語意**：MoneyDJ 取數失敗 → 三格 `fetch_failed`，且「全部有取數的代碼皆失敗」時 `table_wide_failed = True`；沒有任何代碼被取數（例如全部代碼無法對照）→ `table_wide_failed = False`。頁面無法確認是本檔、查無代碼、身分綁定不符 → `not_ready`（⬜），不填值。`key_results` 條目的 `ok` 必須**嚴格為 `True`**，其他任何值（`1`、`"yes"` 等）一律視為代碼無法對照（`TEXT_KEY_FAILED`），不取數。`ok` 格的 `reason` 為 `None`。
  - **未接線**：本函式未被任何畫面或呼叫端使用；`build_profiles` 與既有呼叫端行為未改。

---

## 9. 獨立需求母集與來源台帳（r06 §3；2026-12-10 B1 普查，基準 origin/main 990a1bba）

> **定位**：本節是 r06（#1296 c7479211156）§2 五頁＋OneBrain 的**資料需求母集（分母）唯一定義處**；§1／§2 的既有章節號與內容不動。OneBrain 證據母集 ①～③層分母以本節為準，67 §8.12 只定第 ④ 層並引用本節（P1 #1616；67 §8.12 本文待 #1616（平台拒推 HOLD）落地，現行 main 無此節，合入及契約 Gate 後才生效；現況④無已核分母）。來源矩陣（供應方／授權研究證據）仍在 `docs/research/source_matrix_r06_section10_gaps_2026_12_07.md`，本節以其 id 引用、不雙寫其內容；各列 file:line 為壓縮後保留之最關鍵者。
> **邊界**：本節只列事實與缺口，不核准任何新來源、不開任何閘門、不改 `44`（凍結 SSOT）；與 `44` 衝突處見 §9.8，待解凍。`NV`＝未驗證（repo 內無證據、不以一般知識補）；「無」＝經 grep 確認 repo 內沒有。
> **分母規則（r06 §3）**：每列「分母」欄＝市場／指標／期數／標的數；寫「未定義」者＝尚無核定母集，**不得以現有列數、已取得數或 5 項顯示範圍充當分母**，缺漏不縮分母。

### 9.0 跨頁契約（step 2：正確性／新鮮度／權利／降級，各只有一處權威條文）

| 面向 | 權威條文位置（單一） | 現況（本普查事實） |
|---|---|---|
| L0～L4 功能級降級 | **僅 r06 §4**（repo 內其他文件無定義） | 全 repo 無任何實作；各表「L0–L4」欄全為「無」。最接近者為四態（ok／資料未備／業務例外／系統錯誤）、選股池四態、提醒 coverage／unverified，皆非 L0～L4 |
| 缺值語意 | 附錄 A §1（Fail Loud、missing≠0）＋r06 §3 | 舊 UI 報酬算法分母不成立回 0.0（HLD）、選股池 status 缺值靜默改 WATCHING（MY）、週報讀失敗與空清單同形（MY）——屬缺口，見各頁表 |
| 新鮮度（as-of／TTL） | 常數單一來源 `shared/signal_thresholds.py`（`MJ_FRESH_DAYS_GREEN=2`／`YELLOW=7`、`NAV_HIST_MAX_GAP_DAYS`、`LOOKTHROUGH_STALE_DAYS=100` 等）、`shared/ffill_bounds.py` | 現行並存多套（`ui_v2/thresholds.py` `NAV_NOT_READY_DAYS=10`、MJ 2／7 日、使用者設定上限），新 UI 首屏只有「取得日－觀測日」且門檻「待裁示」；無逐來源發布日曆（NV） |
| 權利／來源等級 | `config/source_license.json`（六類：open_attrib／own_content 可公開；tos_restricted／third_party_identifier_nv／third_party_licensed／unknown 不可）＋附錄 A §2.1 | 登記簿只在公開落地腳本被查；**ui_v3／services/v2_tables／repositories/macro 的 runtime 取數與頁面不逐單位查登記簿（登記簿查核未做；預設隔離開關已生效：`shared/restricted_sources.py:17-24`；`repositories/macro/yf.py:17`、`fred.py:24`、`fred_vintage.py:61`、`infra/proxy.py:379`；UI 灰 missing；僅 `RESTRICTED_SOURCES_ISOLATION=off` 解除）**；多項實際來源未登記（TDCC、FundClear、鉅亨、合庫等）＝NV，不得視為已證 |
| 正確性（合理範圍） | 待裁（F5 amendment §2②、r06 §3／§10） | 值域／離群規則為候選（P1 提案），未核；旗標只標不改值 |
| 資料層架構與取數模式（客戶永久裁示，#1296 c7311812988；仍有效語意） | 來源（逐來源核准）→合法直連優先或經安全核證之既有 NAS→共用 proxy 連線管理與既有 L1 producer→**雙取數模式**（GitHub Actions 合法排程／批次；Streamlit Cloud 合法單次／session 取數）→清理、身份、來源、日期、品質、權利、安全 Gate→依權利分「合法持久快照」或「限單 session 記憶體暫存」。硬邊界：正式產品僅 Streamlit Cloud，NAS 僅可選中繼；未核保存權利的資料不得入 repo／`data_cache`／`data` 分支；Cloud 暫存不跨 session、不持久、不外傳；私人持倉與憑證不經未核准中繼；NAS 連通≠R2／R3／R4 放行；不採 `verify=False`、明文憑證、開放代理。本裁示非施工／放行令，不得據以啟用排程、真取數或部署 | 現況：持久快照路徑有權利登記簿守門（公開落地腳本）；**Cloud 單 session 取數路徑不查登記簿**（與「取數前核權利／目的／端點」不符＝缺口）；NAS／Cloud 真取數＝NV |
| 官方資料來源優先順序（客戶，#1296 c7353139444；候選排序、**不是來源准入**） | ①原始發布機構／法定權威 ②政府開放資料平台或該機構正式 API／CSV（同源合併為一候選）③其他官方／受託集中揭露或正式授權轉載（核血緣、等義、條款）④明文允許自動化及用途的免費第三方 ⑤其他合法網站（僅明文允許才研究）。無證據＝UNKNOWN／未評估；排名不覆蓋權利、品質或時效；NAS 只是傳輸路徑不是資料來源；FRED API HOLD、H.15／Treasury 熔斷、Yahoo／MoneyDJ 原判斷不變 | 現況：市場頁即時取 Yahoo／FRED（`services/v2_tables/market_view.py:320-338`）而登記簿多為 `tos_restricted`、FRED 另有 HOLD——**與上列判斷是否一致＝列給 AI2／G 裁示，本節不下結論** |

**風險指標口徑：現況 vs GPT 已裁方向 vs P1 候選（不改現行公式；正式算法／門檻仍本人 Gate；「P1 候選」欄為短稿，單人、未經第二組驗證，非核准）**：

| 面向 | 現況（EXP-16／HLD-20／21 各自計算） | GPT 已裁方向（c7581269117） | P1 候選（未裁；單人未驗證） |
|---|---|---|---|
| 輸入序列 | EXP＝配息還原序列；HLD＝原始淨值 | 同序列配息調整總報酬、共享契約；原始 NAV 可獨立顯示，但不參與同口徑排名／正式決策 | 同一基金×級別×計價幣別×截止日×頻率；原始 NAV 風險值標「未還原」；身分鍵含級別＋幣別 |
| 報酬型 | EXP＝對數報酬 ln(Pt/Pt−1)；HLD＝簡單報酬（差額二階，量級≈σ²/2） | （未裁） | 對數報酬 |
| σ 離散度 | EXP＝樣本 ddof=1；HLD＝母體 ddof=0（同序列比值＝√(N/(N−1))，N＝報酬筆數） | （未裁） | 樣本 ddof=1 |
| 最少筆數（報酬筆＝淨值點數−1） | σ：EXP≥20 報酬筆、HLD≥3 淨值筆；MaxDD：EXP≥125 報酬筆、HLD≥2 淨值筆；Sharpe／Sortino≥250、Calmar≥756 | MaxDD 樣本／窗另核 | σ 候選≥20；不得把 20 筆套 MaxDD |
| 年化 | 兩套皆乘√252、皆無頻率判斷（週頻被高估≈√(252/52)） | 252 僅日頻 | 週／月／不規則換對應基數或標「未年化」；頻率由資料判定或輸入宣告 |
| 缺值 | HLD 僅守衛「前值／峰值≈0→None」，NaN 與後續值 0／負值無守衛（BL-0546 子項；P1 PR 承接）；EXP 缺配息事件仍以原始淨值給值、無序列基準欄 | （既有：缺值不轉 0，附錄 A §1） | NaN／≤0／None→Missing（不略過、不補 0、不前值填補）；缺事件或覆蓋不足→未評；輸出帶序列基準（total_return／raw_nav）與事件覆蓋數 |
| 不混入 | — | （未裁） | 持有人現金流、再投入、帳務／XIRR、組合配置風險另按原契約，不混成標的總報酬 |
| 揭露 | 無統一欄 | （未裁） | 每個風險值附（序列基準、有效報酬筆數、窗、頻率、事件覆蓋）；未達下限顯示原因而非數值 |
| 實作錨點（以符號為準，行號隨 main 漂移） | EXP＝`services/fund_service.py` `calc_metrics`（對數報酬、σ ddof=1、≥20 報酬筆、MaxDD≥125 報酬筆且峰值不含起點）；HLD＝`services/v2_domain/nav_metrics.py` `vol_pct`／`drawdown_pct`（簡單報酬、ddof=0、≥2 淨值筆） | 無已核准配息來源則不評估調整序列指標 | 候選＝P1 c7618656754（離線、單人、未驗證） |
| 核准狀態 | Q5／Q7、X1／X2 與 F1 系統本金契約：**本人 12/11 已核**（`DEC-2026-12-11-07`；原件收據 NV），施工／驗收中，前後對拍＋O1／D1／G1＋CI 未過不生效；現行程式公式在切換前維持現況；年化適用守衛（G5）候選 c7610824743 僅 meta 揭露、`enforce` 預設關（Q7-3）；rf 4% 僅明示假設（Q5-3 採 B，案 A／C 不自動切）；上列「GPT 已裁方向」欄與 P1 候選的差異以 `docs/v2/69` §5.5 已核列為準 | — | — |

**列類型欄（最末欄「類型／canonical」；2026-12-10 依 AI2 QA 退修與 C1 映射草稿，B1 審後併入，草稿待核）**：O＝原始需求（有自己的來源／取數）、D＝衍生（由其他列計算，來源與分母引用上游，不另計）、V＝顯示（頁面投影，不另計）、E＝證據引用（OneBrain 或台帳對其他列之引用）。`C-xxx` 為「計一次」的 canonical 候選，其餘列標示併入或引用對象。規則：跨頁同一標的／級別／面向／觀測窗／頻率／必要欄／適用範圍只計一次；級別、幣別、頻率任一不同＝不同 canonical；觀測窗為身分鍵參數（窗不同＝同一 canonical 的不同實例，實例定義 NV），不誤合；無合法來源者保留必要缺口；不把 193 列或八類當分母、不新增 schema／常數／取數。「NV（未入 C1 映射草稿，類型未核）」共 60 列，不推測。標 O（含 O／D）之列共 86；O1 點數的約 37 個 canonical 僅覆蓋其中 45 個 O 列，另 41 個 O 列無 C-id（含 MKT-22～25 建議拆＝14 序列、`C-FX-SPOT[幣對]`＝N 個需求）＝未映射＝NV；37 不得當分母，canonical 身分鍵實例定義 NV。MKT-19、MKT-22～25 多指標混列建議拆列（一指標一序列一需求），拆後列數 N 會變動，現不改列、待核。

### 9.1 📊 市場（MKT；列數 N=29）

| ID | 資料需求 | 來源→欄位 | 分母 | 取數方式／頻率 | 現行實作 | 權利 | L0–L4 | 缺口 | 類型／canonical（草稿，待核） |
|---|---|---|---|---|---|---|---|---|---|
| MKT-01 | TAIEX 日收盤序列，期間 3M／6M／1Y／3Y | Yahoo `^TWII`：timestamp／close→`points[{obs_date,value_num}]`、source、fetched_at | 未定義 | `fetch_yf_close_with_error("^TWII","5y")` | `services/v2_tables/market_view.py:322` | R2 UNKNOWN；LIC `global_index:TWII`＝tos_restricted；Yahoo：維持登記簿 tos_restricted；research 無新證據 | 無 | 即時取數未逐單位查登記簿（登記簿查核未做；隔離開關已生效，見 §9.0 權利列） | O｜C-IDX-TAIEX（期間 3M／6M／1Y／3Y 為窗參數，同一序列） |
| MKT-02 | S&P 500 日收盤序列，期間 3M／6M／1Y／3Y | Yahoo `^GSPC`，欄位同 MKT-01 | 未定義 | `fetch_yf_close_with_error("^GSPC","5y")`；同 MKT-01 | `services/v2_tables/market_view.py:323` | LIC `global_index:SPX`＝tos_restricted；Yahoo：維持登記簿 tos_restricted；research 無新證據 | 無 | 同 MKT-01；Secondary 國際卡已移除 | O｜C-IDX-SPX |
| MKT-03 | VIX 日收盤，兩條獨立取數路徑各自明示 | Yahoo `^VIX`；路徑 A→`domains[vix]`；路徑 B→`vol_index` 列 | 未定義 | A：`("^VIX","5y")`；B：預設 2y；兩個快取鍵 | `services/v2_tables/market_view.py:321`；`services/v2_tables/market_indicator.py:844` | LIC `global_index:VIX`＝tos_restricted；研究候選（分級候選≠授權；非法律意見；research §1.7／1.1）：Cboe 網站條款＝個人非商用、衍生與交叉驗證須書面同意＝tos_restricted 候選；歷史 CSV 專屬條款 NV；FRED VIXCLS 同 FRED legal 條件 | 無 | 路徑 B 依據卡不顯示來源與取得時間 | O｜C-VIX（兩取數路徑＝同一需求的兩個實作路徑，差異列缺口，不計兩個需求） |
| MKT-04 | TAIEX vs S&P 共同基準日＝100 歸一化比較（派生） | 由 MKT-01／02 `points`→`NormalizedComparison` | 固定 2 條序列；指標母集未定義 | 純函式 `normalize_pair`，無取數 | `services/v2_domain/normalization.py:291（`normalize_pair`）` | 無新來源 | 無 | 資產類別趨勢不在範圍 | D｜引用 C-IDX-TAIEX＋C-IDX-SPX，不另計 |
| MKT-05 | 資產類別趨勢（欄位／來源／承接皆 NV） | NV | 未定義 | 無 | 無 | 無 | 無 | 需求身份、來源、權利全 NV | NV（欄位／來源／承接皆未核） |
| MKT-06 | 台股成交量／市場成交與統計 | 無來源（`taiex_volume`、`market_stats`） | 未定義 | 不取數 | `services/v2_tables/market_view.py:157-160` | 無 | 無 | 無合法來源 | O｜canonical 名未定（SET-02 之 E 來源） |
| MKT-07 | NASDAQ 指數序列 | 無來源 | 未定義 | 不取數 | `services/v2_tables/market_view.py:136` | 無 | 無 | 無合法來源 | O｜C-IDX-NDX |
| MKT-08 | MSCI World 指數序列 | 無來源 | 未定義 | 不取數 | `services/v2_tables/market_view.py:137` | 無 | 無 | 無合法來源 | O｜C-IDX-MSCIW |
| MKT-09 | MSCI EM 指數序列 | 無來源 | 未定義 | 不取數 | `services/v2_tables/market_view.py:138` | 無 | 無 | 無合法來源 | O｜C-IDX-MSCIEM |
| MKT-10 | EPS×PE 情境所需 EPS 預估 | 無來源 | 未定義 | 不取數 | `services/v2_tables/market_view.py:139-140` | 無 | 無 | 來源待 Gate（BL-0501） | O｜canonical 名未定（SET-02 之 E 來源） |
| MKT-11 | implied trailing 指數盈餘（研究指標） | 無來源 | 未定義 | 不取數 | `services/v2_tables/market_view.py:141-142` | 無 | 無 | 無市場 trailing PE 官方來源 | O｜canonical 名未定（SET-02 之 E 來源） |
| MKT-12 | 美國公債 10Y 殖利率（日頻） | FRED `DGS10`：date／value→`obs_date`／`value_num` | 未定義 | `fetch_fred_with_error(…,1500)` | `services/v2_tables/market_view.py:328-336` | LIC `DGS10`＝tos_restricted；FRED HOLD；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | 真實回應未驗；1500 筆約 5.8 年；無公布日 | O｜C-UST10Y |
| MKT-13 | 美國公債 2Y 殖利率（日頻） | FRED `DGS2`，欄位同 MKT-12 | 未定義 | 同 MKT-12 | `services/v2_tables/market_view.py:328-336` | LIC `DGS2`＝tos_restricted；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | 同 MKT-12 | O｜C-UST2Y |
| MKT-14 | 期限利差 10Y－2Y（`term_spread_pct`） | FRED `T10Y2Y` vintage：date、value、realtime_start→`value_num`、`release_date` | 未定義 | `fetch_fred_vintages_with_error`；回看 730 日；TTL 1800s | `services/v2_tables/market_indicator.py:178-183` | LIC `fred_macro:T10Y2Y`＝tos_restricted（#1516 登記，G c7552730138；tos_restricted 非法律違約認定、亦非已取得權利）；runtime 已被隔離（#1516 已合 main：灰 missing＋restricted_source_isolated）；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | vintage 未以真實回應實測；僅 2 年 | O｜C-T10Y2Y（若他頁自算 10Y－2Y 則為 D，不另計） |
| MKT-15 | 高收益信用利差 HY OAS（`credit_spread_pct`） | FRED `BAMLH0A0HYM2`，欄位同 MKT-14 | 未定義 | 同 MKT-14 | `services/v2_tables/market_indicator.py:172-177` | LIC＝third_party_licensed；研究維持登記簿 third_party_licensed（research §1.7） | 無 | 權利最嚴與即時取數並存 | O｜C-HYOAS |
| MKT-16 | 政策利率 FEDFUNDS（月頻） | FRED `FEDFUNDS`，欄位同 MKT-14 | 未定義 | 同 MKT-14 | `services/v2_tables/market_indicator.py:184-191` | LIC `fred_macro:FEDFUNDS`＝tos_restricted（#1516 登記，G c7552730138；非法律違約認定、亦非已取得權利）；runtime 已被隔離（#1516 已合 main）；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | 真實 FRED 行為 NV；#1516 隔離＝灰 missing、月頻新鮮度未定 | O｜C-FEDFUNDS（月頻，與日頻序列不併） |
| MKT-17 | USD/TWD 匯率（`fx_twd_per_usd`） | Yahoo `USDTWD=X`；閘門關 | 未定義 | 閘門關→不取數，只記 pending | `market_indicator.py:107,165-171` | LIC `fx_rate:yahoo_chart`＝tos_restricted；Yahoo：維持登記簿 tos_restricted；research 無新證據 | 無 | FX 閘門未驗證 | O｜C-FX-SPOT[<幣對>]：依幣對拆 canonical，每一幣對各自一需求（MKT-17＝USD/TWD；MKT-18＝非美元各幣對各一）；僅同幣對、同觀測日現匯才與 EXP-24／HLD-13 併；實作兩路＝缺口 |
| MKT-18 | 非美元匯率（`fx_twd_per_<iso>`） | Yahoo `<ISO>TWD=X`；同一閘門 | 未定義 | `build_fx_indicator_table`：閘門關→不取數 | `services/v2_tables/market_indicator.py:278-322` | 同 MKT-17；Yahoo：維持登記簿 tos_restricted；research 無新證據 | 無 | 頁面未接線；閘門未驗證 | O｜C-FX-SPOT[<幣對>]：依幣對拆 canonical，每一幣對各自一需求（MKT-17＝USD/TWD；MKT-18＝非美元各幣對各一）；僅同幣對、同觀測日現匯才與 EXP-24／HLD-13 併；實作兩路＝缺口 |
| MKT-19 | 美元指數與備援匯率（DTWEXBGS、DEX*） | FRED；NV | 未定義 | 本頁未取 | 無 | LIC 全 tos_restricted；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | 83 僅 proposal；逐 series 未核 | O｜建議拆 C-USDX（DTWEXBGS）／C-FX-DEX（DEX* 備援匯率）：兩個不同指標，拆後 N 變動（待核） |
| MKT-20 | 景氣領先指標 `leading_index`（NDC） | FinMind `TaiwanBusinessIndicator.leading`；本頁不取 | 未定義 | `phase1=pending`，不取數 | `services/v2_tables/market_indicator.py:192-199` | 無登記（unknown）；研究候選（分級候選≠授權；非法律意見；research §1.7／1.1）：VIX 同 MKT-03；景氣領先／同時（FinMind TaiwanBusinessIndicator）：NDC 官方資料集 31564＝OGDL v1 候選但現用 FinMind 路徑非該資料集＝權利未評估、不得借用 OGDL | 無 | 來源不給公布日；授權 NV | O｜C-NDC-LEAD |
| MKT-21 | 景氣同時指標 `coincident_index` | 同 MKT-20 | 未定義 | 同 MKT-20 | `services/v2_tables/market_indicator.py:200-205` | 同 MKT-20 | 無 | 同 MKT-20 | O｜C-NDC-COIN |
| MKT-22 | 通膨（CPIAUCSL、PPIACO） | FRED；本頁 NV | 未定義 | 本頁不取 | 無（Old UI） | CPIAUCSL、PPIACO（另有 PCOPPUSDM）皆登記 tos_restricted；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | 新 UI 市場頁無資料面 | O｜建議拆 2（CPIAUCSL、PPIACO），一指標一序列一需求（待核） |
| MKT-23 | 成長／景氣循環（UNRATE、PAYEMS、CFNAI、ICSA） | FRED；本頁 NV | 未定義 | 本頁不取 | 無 | UNRATE＝tos_restricted；PAYEMS／CFNAI 無登記；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | 新 UI 無資料面；Old UI 缺值當 0 | O｜建議拆 4（UNRATE、PAYEMS、CFNAI、ICSA），頻率不同不併（待核） |
| MKT-24 | 資金／流動性（M2SL、WALCL、RRPONTSYD、WTREGEN） | FRED；本頁 NV | 未定義 | 本頁不取 | 無（Old UI） | M2SL、WALCL＝tos_restricted；其餘無登記；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | 「資金週期」新 UI 完全無資料面 | O｜建議拆 4（M2SL、WALCL、RRPONTSYD、WTREGEN）（待核） |
| MKT-25 | 台灣本地總經（NDC 對策信號、PMI、出口年增率、外資買賣超日數） | FinMind／data.gov.tw 等；L1 寬表 | 未定義 | L1 TTL 900s；FinMind timeout 15 | 無（本頁） | 無登記（unknown）；研究候選（分級候選≠授權；非法律意見；research §1.7）：NDC 官方資料集 31564＝OGDL v1 候選，現用 FinMind 路徑非該資料集＝權利未評估、不得借用 OGDL；既有 caller 缺口 `macro_tw_local_repository.py:51,81`、`hot_money_repository.py:48` | 無 | 新 UI 市場頁未接；授權 NV | O｜建議拆 4（NDC 對策信號、PMI、出口年增率、外資買賣超）（待核） |
| MKT-26 | 首屏「市場狀態」「是否需注意」兩枚 chip | 無資料來源（無 aggregation rule） | 無 | 無取數 | `ui_v3/pages/mkt.py:303-312` | 無 | 無 | 無綜合判定規則與「需注意」規則 | NV（未入 C1 映射草稿，類型未核） |
| MKT-27 | 首屏資料新鮮度 chip 與逐序列新鮮度規則 | 無（門檻未裁示） | 無 | 無取數 | `ui_v3/pages/mkt.py:328` | 無 | 無 | 無發布日曆與門檻 | V｜C-FRESH 之顯示（權威＝SET-14） |
| MKT-28 | 資料健康覆蓋計數與「尚未取得」群組 | 由 MKT-01～03、12～13 狀態列衍生（`DomainStatus`） | 五條序列（`_STATUS_ROWS`） | 無取數；`shell_status.from_market_model` | `ui_v3/adapters/shell_status.py:43-50`；`ui_v3/adapters/market_page.py:95-100（`_STATUS_ROWS` 在 :102）` | 無 | 無 | 分母是顯示範圍，非獨立需求母集 | V／D｜C-COMPLETENESS 各頁投影，分母引用 SET-01 母集 |
| MKT-29 | OneBrain 前瞻／白話分析證據 ledger | 無 | 無 | 無取數 | `ui_v3/pages/mkt.py:468` | 無 | 無 | 無證據 ledger／producer／caller | E｜OB-01／OB-02／OB-04 之引用 |

#### SSOT 重複（9 項）
1. VIX 多處取數（本頁兩路徑＋5 處以上）：`services/v2_tables/market_view.py:321`、`services/v2_tables/market_indicator.py:844`、`services/risk_radar.py:129`
2. S&P 500 多處取數：`services/v2_tables/market_view.py:323`、`services/risk_radar.py:393`
3. TAIEX 多套 Yahoo 實作：`services/v2_tables/market_view.py:322`、`repositories/macro/yf.py:186-199`
4. 美債 10Y／2Y n 值各異：`services/v2_tables/market_view.py:328-336`、`services/risk_radar.py:333`
5. 信用／期限利差、政策利率兩種讀法：`services/v2_tables/market_indicator.py:852-854`、`services/risk_radar.py:308`
6. USDTWD 多條取得路徑：`services/v2_tables/market_indicator.py:165-171`、`repositories/hot_money_repository.py:678`
7. NDC 景氣指標（缺口，非重複取數）：`services/v2_tables/market_indicator.py` pending、`repositories/macro_tw_local_repository.py:121-151`
8. 兩入口各自編排呼叫：`ui_v3/app_preview.py:46`、`ui_v2/mkt/source.py:62`
9. 離線快取平行路徑：`update_macro_history.yml:3-8`

#### 不一致
1. 資產類別趨勢：需求有、文件無、程式無（`r06.md:24`）
2. 資金或資產週期：新 UI 僅 TAIEX／S&P／VIX／美債，無 M2 等（`liquidity_engine.py:249,309`）
3. 權利登記、Data View 核准、FRED HOLD 範圍不同（`services/v2_tables/market_view.py:327-336`）
4. FRED 行程內快取 vs 登記簿禁快取條文（`repositories/macro/fred.py:234`）
5. 「n／5」是顯示範圍計數，非 r06 完整度（`ui_v3/adapters/market_page.py:95-100（`_STATUS_ROWS` 在 :102）`）
6. 新鮮度只有距今值，門檻＝無（`ui_v3/pages/mkt.py:328`）
7. VIX 路徑 B 依據卡無 source／fetched_at（`ui_v3/viewmodels/market_page.py:130-138`）
8. 歷史深度：Yahoo 5y、FRED 約 5.8 年、B 線 730 日（`services/v2_tables/market_view.py:99-102`）
9. ui_v3 無 MKT-4～7，44 凍結 SSOT 仍定義四塊（`ui_v3/adapters/market_page.py:290-303`）
10. 83 首屏看資料狀態，ui_v3 首屏無總經／匯率（`ui_v3/pages/mkt.py:303-328`）
11. ui_v3 為 Preview，正式市場頁是 Old UI（`ui_v3/app_preview.py:6-12`）
12. 台股 K 線／OHLC 僅取 close（`repositories/macro/yf.py:101`）

#### 頁級 Top5 缺口
1. 無核定的獨立需求母集（D0）；分母一律未定義，現有「n／5」僅為顯示範圍
2. 無 L0～L4 功能級降級實作（L-NONE）
3. 權利與即時取數：登記簿逐單位查核未做（LIC 登記簿未被 ui_v3／repositories/macro 逐單位檢查）；預設隔離開關已生效：`shared/restricted_sources.py:17-24`；`repositories/macro/yf.py:17`、`fred.py:24`、`fred_vintage.py:61`、`infra/proxy.py:379`；UI 灰 missing；僅 `RESTRICTED_SOURCES_ISOLATION=off` 解除，FRED HOLD、third_party_licensed 並存
4. 新鮮度無門檻、無逐源發布日曆；FX 閘門未驗證、NDC 無公布日
5. 資產類別趨勢、資金週期、通膨、成長、台灣本地總經、成交量及 NASDAQ／MSCI 等在新 UI 無來源或未接線
### 9.2 🎯 標的（EXP；列數 N=35）

路徑相對 mainx＝origin/main 990a1bba。P3＝ui_v3 現行頁（unwired，資料流 0）；P2＝ui_v2 舊 live 頁。NV＝未驗證。L0–L4 全 repo 無降級實作，下表一律「無」。

| ID | 資料需求 | 來源→欄位 | 分母 | 取數方式／頻率 | 現行實作 | 權利 | L0–L4 | 缺口 | 類型／canonical（草稿，待核） |
|---|---|---|---|---|---|---|---|---|---|
| EXP-01 | 基金查詢輸入與標的識別（代碼主、ISIN 輔） | 使用者輸入＋L1 `load_fund_code_mapping`→`query_text`→`full_key` | 未定義 | `screen_input` 純函式；`resolve_full_keys` 無 TTL | `ui_v3/adapters/fund_lookup.py:243-253`；`ui_v2/exp/source.py:112` | 無外部來源；`fund_universe:*`＝third_party_identifier_nv | 無 | P3 放行後仍不取數；ISIN 標籤仍寫可輸入 | V｜輸入面，不另計 |
| EXP-02 | 基金唯一識別與級別屬性 | `services/fund_identity.py::resolve_fund_identity`（僅 shadow）→無 production 欄位 | 未定義 | 無 production caller | `shared/fund_identity.py:19`（NV：僅確認 shadow 旗標，級別來源未逐行核）；`services/v2_tables/fund_keys.py:280-284` | 無來源 | 無 | 級別無已接線來源 | O｜C-FUND-ID |
| EXP-03 | 基金名稱（身分綁定證據） | MoneyDJ 基本資料「基金名稱」→`fund_name` | 未定義（池內代碼數） | `fetch_moneydj_basic_fields` 成功 TTL_1HOUR／失敗記憶 300 秒 | `ui_v2/exp/source.py:127`；`repositories/fund/declared_profile.py:445-446` | moneydj＝tos_restricted；執行期未查登記簿 | 無 | P3 無資料流；單一來源 | O｜C-FUND-NAME |
| EXP-04 | 計價幣別（自報，供幣別閘比對） | MoneyDJ＋TDCC openapi＋FundClear 三源→`ccy`、`declared_ccy_source` | 未定義 | 同 EXP-03；各源 1h／300 秒；`PARTIAL_FAILURE_POLICY="accept"` | `ui_v2/exp/source.py:127,129`；`services/v2_tables/exp_profile.py:100` | MoneyDJ tos_restricted；TDCC／FundClear 登記簿無 entry；研究候選（分級候選≠授權；非法律意見；research §1.5／1.7／1.9）：TDCC 無條款連結＋all rights reserved、FundClear 逾時＝權利 NV；TDCC openData 3-4／3-5／3-16~3-30 僅頁面層級候選、授權文字未見、getOD 端點未讀（待本人具名授權）；SITCA 條款 href 未取得＝NV | 無 | P3 不顯示幣別；兩源無權利登記 | O｜C-FUND-CCY（來源自報幣別；≠HLD-12 持有人自報，兩級別不併） |
| EXP-05 | 成立日 | MoneyDJ「成立日期」→`inception_on` | 未定義 | 同 EXP-03 | `services/v2_tables/exp_profile.py:275-297`；`ui_v3/adapters/fund_lookup.py:100` | tos_restricted | 無 | 單一來源 | O｜C-FUND-INCEP |
| EXP-06 | 配息方式（配息型／累積型） | MoneyDJ「配息頻率」→對照表→`dividend_policy` | 未定義 | 同 EXP-03 | `services/v2_tables/exp_profile.py:78-87`；`exp_lookup.py:52,291-292` | tos_restricted | 無 | 對照表寫法 NV（自述未實測） | O｜C-FUND-DIVPOLICY（與 HLD-26 面向不同，不併） |
| EXP-07 | 基金類型／資產類型／投資區域 | L1 已解析、exp L2 不讀：`category／fund_type／fund_region…` | 未定義 | L1 隨 chain，15 分鐘快取 | `repositories/fund/fund_orchestration.py:1630-1640`；`services/v2_tables/exp_profile.py:65-67` | tos_restricted；欄位定義與權利未核 | 無 | L1 有值但 exp 無欄位契約 | O｜各自獨立一個需求 |
| EXP-08 | 風險等級與風險指標欄 | `risk_level`；wb07 σ／Sharpe／Beta→`risk_table／peer_compare／yearly_stats` | 未定義 | `fetch_risk_metrics`＋`@_daily_cache`；retries=2 timeout=25 | `repositories/fund/fund_orchestration.py:1628`；`repositories/fund/nav_metrics.py:1033-1035,1053` | tos_restricted | 無 | exp 無欄位；風險與條件欄全缺 | O｜各自獨立一個需求 |
| EXP-09 | 費用（經理／保管／總費用率／申贖費） | `mgmt_fee_rate_pct` 恆 None；L1 有 `mgmt_fee／custody_fee／total_expense_ratio`；申贖費無來源 | 未定義 | 無 | `services/v2_tables/exp_profile.py:573`；`ui_v2/exp/logic.py:322`；`ui_v3/adapters/fund_lookup.py:206-207` | MoneyDJ tos_restricted；申贖費無來源 | 無 | 費用面無有效來源 | O｜各自獨立一個需求 |
| EXP-10 | 基金基準指數 | 無來源 | 未定義 | 無 | 僅註解 `repositories/fund/fund_orchestration.py:2025` | 無 | 無 | 無欄位、無來源 | O｜各自獨立一個需求 |
| EXP-11 | 最新淨值與淨值日 | chain 瀑布（allianzgi／fundclear／cnyes／tcb／sitca／moneydj／bank_platform／morningstar／yahoo 等）；退回 `cache/nav/{code}.json`→`nav_date／nav_orig_ccy／ccy／fetched_at` | 未定義（池內且 EXP-2 會列出的代碼） | L2NAV 成功 900／失敗 300 秒；L1 日快取；chain 15 分；最壞約 30 分 | `ui_v2/exp/source.py:130`；`services/v2_tables/exp_nav.py:65-66`；`ui_v3/adapters/exp_nav.py:59-73`（無 producer） | moneydj／yahoo_finance:nav tos_restricted；morningstar:nav unknown；TDCC／FundClear／cnyes／sitca／allianz／bank_platform 無 entry；研究候選（分級候選≠授權；非法律意見；research §1.5／1.7／1.9）：TDCC／FundClear／SITCA（IN2106 淨值）同 EXP-04＝權利 NV | 無 | P3 無資料；發布節奏 NV；執行期不查權利 | O｜C-NAV-LATEST（與 HLD-10 同基金同級別合併計一次，僅分母不同） |
| EXP-12 | 歷史 NAV 序列（5 年／成立至今） | chain 短窗；Sheet `nav_history`；`fetch_nav_history_long`；`cache/nav_history`→`nav_date／nav_orig_ccy` | 未定義 | 同 EXP-11；每日 20:00 backfill | `services/v2_tables/nav_dividend.py:97-104`（`NAV_HISTORY_PROVENANCE_VERIFIED=False`）；`repositories/fund/nav_metrics.py:646-733`（無 caller） | 同 EXP-11；Sheet 累積表出處不可考 | 無 | 5 年路徑未核；PIT NV；長歷史為死碼 | O｜C-NAV-HIST（分母以公開 NAV 需求身份計，不含持倉清單；與 HLD-11 合併；窗為參數，建議最長窗取數、短窗為 D 切片） |
| EXP-13 | 淨值幣別核對與換算前提 | EXP-11 序列＋EXP-04 宣告→`nav.ccy`、`provenance.ccy_source` | 未定義 | 純函式 `resolve_nav_ccy`、`_chain_ccy_gate` | `nav_dividend.py:439`（`resolve_nav_ccy`）、`:696`（`_chain_ccy_gate`）；`ui_v2/exp/source.py:51-57` | 同 EXP-04／11 | 無 | `CCY_SAME_ROW_IS_NAV_CCY=False` 只在 `scripts/tdcc_11641_exp_nav_projection.py:26,77`（及對應測試）；`nav_dividend.py` 的 `resolve_nav_ccy`、`_chain_ccy_gate` 不讀它，幣別閘另依 `declared_ccy_source` | D｜EXP-04 與 HLD-12 比對 |
| EXP-14 | 淨值觀測／發布／取得／評估時間分列 | `nav_date`、`fetched_at`、`provenance.latest_from`、`supplier_fetched_at` | 未定義 | 同 EXP-11 | `nav_dividend.py:553-555,670-672`；`ui_v3/pages/exp_lookup.py:199-209` | 同 EXP-11 | 無 | 發布時間無欄無來源 | D｜C-NAV-LATEST 之欄位（觀測／發布／取得／評估時間） |
| EXP-15 | 短／中／長視窗報酬 | 由 NAV 計算；wb01 官方績效→區間報酬 | 未定義 | 純函式；`fetch_performance_wb01` 日快取 | `services/v2_domain/nav_metrics.py:20-27`；`services/v2_domain/periods.py:24-25` | wb01 tos_restricted | 無 | 短中長視窗未定義；ETF 規則無 | D｜C-RET（引用 C-NAV-HIST）；wb01 官方績效另為 C-RET-OFFICIAL，不併 |
| EXP-16 | 最大回撤／波動／Sharpe 等風險指標 | `calc_metrics`→`max_drawdown／std_1y／sharpe／sortino／calmar`；wb07 σ | 未定義 | 純函式 | `services/fund_service.py:445-452、:652-740` | wb07 tos_restricted | 無 | exp 頁無此欄 | D｜衍生（不另計）；EXP 與 HLD 兩套計算各自維持、不併（現況；目標＝共用配息調整總報酬契約，GPT c7581269117）：配息還原序列×對數報酬×樣本標準差 ddof=1×≥20 筆（σ）；MaxDD 還原序列×≥125 筆（以上「筆」＝報酬筆）；HLD 取未還原淨值，配息基金 σ／回撤受除息跳空放大，與 EXP-16 並列必不一致＝方向已答 c7581269117；B1／P1 契約對拍、正式金融本人 Gate |
| EXP-17 | 配息明細（日期／金額／幣別／級別） | 合庫 `_src_tcb_div`、FundClear、鉅亨→`ex_date／div_per_unit_orig_ccy／ccy`；級別無 | 未定義 | L2NAV 同 EXP-11；L1 `fetch_div` 日快取 | `ui_v2/exp/source.py:130`；`services/v2_tables/nav_dividend.py:1298-1327` | tcb／FundClear／cnyes 無 entry；MoneyDJ tos_restricted；研究候選（分級候選≠授權；非法律意見；research §1.8／1.7）：配息來源（合庫／FundClear／鉅亨）無登記＝NV；事件結構僅 {date, amount, yield_pct}、無級別／幣別／事件類型；`calc_metrics` 未吃 `dividends_fetch_outcome`（failed／undetermined 被當無配息，P1 同 PR 修）；無已法律核實之配息事件來源 | 無 | 級別維度無；來源權利未登記 | O｜C-DIV-EVENT（與 HLD-23 合併） |
| EXP-18 | 配息日期辨識（除息／基準／發放） | 同 EXP-17；`pay_date` 恆 None | 未定義 | 同 EXP-17 | `services/v2_tables/nav_dividend.py:1207`；`services/v2_tables/contract.py:106（`pay_date`）` | 同 EXP-17 | 無 | 發放日／基準日／入帳日無欄 | E｜C-DIV-PAYDATE（HLD-24）之引用 |
| EXP-19 | 近 12 個月配息佔淨值比 | EXP-11＋EXP-17 計算→Σ`div_per_unit_orig_ccy`÷最新淨值 | 未定義（逐檔，非母集） | 純函式 | `ui_v2/exp/live.py:611-667`；`ui_v3/viewmodels/exp_browse.py:41-42,98` | 繼承 EXP-11／17；研究候選（分級候選≠授權；非法律意見；research §1.8／1.7）：配息來源（合庫／FundClear／鉅亨）無登記＝NV；事件結構僅 {date, amount, yield_pct}、無級別／幣別／事件類型；`calc_metrics` 未吃 `dividends_fetch_outcome`（failed／undetermined 被當無配息，P1 同 PR 修）；無已法律核實之配息事件來源 | 無 | P3 無列；欄名 `div_yield_12m`≠`div_ratio_pct` | D｜窗與 HLD-27 不同，各為 D 不併 |
| EXP-20 | 確證無配息／未取得之區分 | `DIVIDENDS_OUTCOME_KEY`→`settled`、`withheld` | 未定義 | 同 EXP-17 | `ui_v2/exp/live.py:631-653`；`services/v2_tables/nav_dividend.py:1329-1346` | 繼承 EXP-17 | 無 | P3 無 producer；來源保留期不明 | O｜C-DIV-OUTCOME（與 HLD-23「分不出不配息整檔不寫」併） |
| EXP-21 | 底層持倉（前 N 大） | MoneyDJ yp013000／wq06；鉅亨；晨星→`top_holdings[{name,sector,pct}]` | 未定義 | `@_daily_cache`；orchestrator TTL_1HOUR | `repositories/fund/nav_metrics.py:1186-1230`；`repositories/fund/fund_orchestration.py:1200-1217` | moneydj tos_restricted；cnyes／morningstar 持股無登記 | 無 | exp 路徑不讀；無持倉欄 | O｜C-FUND-HOLD（前 N 大） |
| EXP-22 | 區域／產業／資產類別配置 | 同 EXP-21→`sector_alloc[{name,pct,amount}]`；`fund_region` | 未定義 | 同 EXP-21 | `repositories/fund/nav_metrics.py:1295-1297`；`repositories/fund/fund_orchestration.py:1636` | 同 EXP-21 | 無 | 區域與產業共用同欄、語意混用 | O｜C-FUND-ALLOC（區域／產業／資產類別） |
| EXP-23 | 基金穿透曝險（含未知曝險不當零） | 無標的頁來源；持有頁 `services/v2_domain/allocation_evidence.py` 候選設計 | 未定義 | 無 | `services/v2_domain/allocation_evidence.py:1-22` | 無 | 無 | 標的頁無穿透實作（V1.1） | D｜基金持股×私人持倉；MY-15 為其 V；與 HLD-37 同為 D |
| EXP-24 | 匯率（原幣→TWD 現匯） | Yahoo→FRED DEX*→open.er-api→Frankfurter→`(rate, as_of, source)` | 未定義 | positive-only 快取 300 秒；失敗不快取 | `repositories/fund/fx_and_main.py:224-290`；`ui_v2/exp/live.py:623,649`（exp 不取匯率） | yahoo／FRED tos_restricted；er-api／frankfurter unknown；Yahoo：維持登記簿 tos_restricted；research 無新證據 | 無 | 標的頁無 FX 欄位；`FX_OBS_DATE_RULE_VERIFIED=False` | O｜C-FX-SPOT[<幣對>]（依幣對各自一需求，僅同幣對併 MKT-17／18、HLD-13；NV：與 MKT-17 實作可否收斂為單一路徑） |
| EXP-25 | 歷史匯率（逐日） | `fetch_yf_close("{ccy}TWD=X","5y")`→日期→匯率 dict | 未定義 | L1 快取；ffill limit=5 | `services/fund_service.py:1655-1690` | yahoo tos_restricted；Yahoo：維持登記簿 tos_restricted；research 無新證據 | 無 | 同 EXP-24；exp 無呼叫 | O｜C-FX-HIST（窗與頻率不同，獨立） |
| EXP-26 | 候選池母集（代碼清單） | Google Sheet 選股池→`codes` | 池內代碼數（非 r06 母集） | 成功 TTL_1HOUR；冷卻 2.0 秒 | `services/v2_tables/exp_universe.py:171`；`ui_v3/adapters/exp_pool.py:52-96`（未接線） | `fund_universe:*`＝third_party_identifier_nv；池為私人資料 | 無 | P3 無 loader；持久化與排序未核 | O｜C-POOL（與 MY-01 同 Sheet `_fund_pool`） |
| EXP-27 | 候選池篩選條件欄位 | EXP-03／04／11／19→`FIELD_KEYS` 五欄；`user_setting` | 未定義 | P3 僅 session 暫存 | `ui_v3/viewmodels/exp_browse.py:41,98`；`ui_v2/exp/source.py:152-154` | 繼承來源欄 | 無 | P3 無資料列；欄位缺資產類型等 | O／D｜篩選欄位 O、結果 D；與 MY-02 同面向 |
| EXP-28 | 同類基金比較口徑 | 無專用來源；P2 `COMPARE_ROWS` 四列 | 未定義 | 純函式 | `ui_v2/exp/logic.py:319-324`；`COMPARE_LIMIT=3` `:192` | 繼承 EXP-09／11／19 | 無 | 無同觀測窗與不可比明示規則 | O｜C-PEER-CMP（與 MY-04 合併，MY-04 為 V） |
| EXP-29 | 買賣條件所需資料欄 | `calc_metrics` 買點；申贖費與時差無來源 | 未定義 | 純函式 | `services/fund_service.py:369`；`shared/data_quality.py:34-37` | 申贖費無來源 | 無 | 標的頁無接線；申贖時差無來源 | O｜各自獨立 |
| EXP-30 | 輔助判定（3-3-3、吃本金）輸入 | 1Y 含息報酬、配息率、成立年數→`judgement{…}` | 未定義 | 純函式 | `ui_v3/pages/exp_lookup.py:217-238`；`scripts/tdcc_11641_exp_nav_projection.py:28,35-37` | 繼承 EXP-11／17；研究候選（分級候選≠授權；非法律意見；research §1.8／1.7）：配息來源（合庫／FundClear／鉅亨）無登記＝NV；事件結構僅 {date, amount, yield_pct}、無級別／幣別／事件類型；`calc_metrics` 未吃 `dividends_fetch_outcome`（failed／undetermined 被當無配息，P1 同 PR 修）；無已法律核實之配息事件來源 | 無 | 無真 producer；掛載頁不傳 nav | O｜各自獨立 |
| EXP-31 | 發布節奏／下一應有發布 | 無日曆來源；僅註解 T+1 與 backfill 排程 | 未定義 | 無 | `repositories/fund/nav_metrics.py:160`；`.github/workflows/weekly_nav_backfill.yml:9-13` | 無 | 無 | 發布節奏 NV；恆以 10 日硬門檻 | O｜NV：發布日曆來源無 |
| EXP-32 | 標的頁逐源權利狀態 | `config/source_license.json`＋`shared/source_license.py` | 未定義 | 載入一次；取數路徑不呼叫 | 無（P2／P3 無 `is_public_allowed` 呼叫） | 見 §0；多源 tos_restricted／unknown／無 entry | 無 | 取數與登記簿脫鉤；條款原文 NV | V｜C-LICENSE 之顯示（權威＝SET-17） |
| EXP-33 | OneBrain 標的頁證據欄 | 現為靜態「未啟用」槽；`real_ai_view` 無標的頁證據 | 未定義 | 無 | `ui_v3/pages/exp_lookup.py:267-269,444-445`；`ui_v3/adapters/onebrain_bundle.py:111` | 無 | 無 | 無手動觸發與證據 ledger | E｜OB-01／OB-02／OB-04 之引用 |
| EXP-34 | 本人持有影響欄 | 私人 Sheet 保單分頁（本普查不讀）；欄位 NV | 未定義 | NV | `services/v2_tables/alo_holdings.py:1-40` | 私人資料；NV | 無 | 標的頁無本人持有通道 | NV（未入 C1 映射草稿，類型未核） |
| EXP-35 | 取得完整度／可供分析／證據缺漏統計 | 無專用來源；全站四軸在 `settings_health*.py` | 未定義（零分母不可顯示 0%／100%） | 無 | `ui_v3/viewmodels/exp_browse.py:74-79`；`ui_v3/viewmodels/exp_pool.py:181-200` | 無 | 無 | 各類應有項目清單未定義 | V／D｜C-COMPLETENESS 各頁投影 |

#### SSOT 重複（11 項）

1. 淨值＋配息 chain 四處各自呼叫：`ui_v2/exp/source.py:130`、`ui_v2/hld/source.py:81`、`ui_v2/alo/source.py:238`、`services/v2_tables/settings_store.py:676`
2. 代碼→full_key 解析四處：exp／hld／alo／set（`ui_v2/exp/source.py:112`、`hld/source.py:77`、`alo/source.py:222`、`services/v2_tables/settings_store.py:668`）
3. 最新淨值第二套：`repositories/fund/fx_and_main.py:598-600`
4. MoneyDJ 基本資料三套解析：`repositories/fund/declared_profile.py:274-336`、`repositories/fund/sources.py:3318-3345`、`repositories/fund/fund_orchestration.py:1612-1650`
5. 匯率三路：`repositories/fund/fx_and_main.py:224`、`market_indicator.py:30,70`、`services/fund_service.py:1655-1690`
6. 歷史 NAV 四套儲存：`scripts/fetch_nav_cache.py`、`services/nav_history_store.py:34`、`services/nav_history_gs.py:99-100`、`services/fund_service.py:1235`
7. 配息兩套：`repositories/fund/nav_metrics.py:735`、`services/v2_tables/nav_dividend.py:1401`
8. 持股多處共用：`repositories/fund/nav_metrics.py:1186`、`ui/helpers/holdings.py:351`、`ui/views/page_03_research.py`
9. 報酬口徑三份：`services/fund_total_return.py:254`、`v2_domain/nav_metrics.py:20-27`、`repositories/fund/nav_metrics.py:945`
10. OneBrain 槽／`UNLOADED_TEXT` 各兩份：`ui_v3/pages/onebrain_slot.py`、`ui_v3/pages/exp_lookup.py:267`、`ui_v3/viewmodels/unloaded.py:13`
11. 選股池清單各自決定：`services/v2_tables/exp_universe.py:171`、`scripts/fetch_nav_cache.py:36`、`weekly_nav_backfill.yml:3-6`

#### 不一致

1. 標的主圖／8:4 版面缺：P3 無圖表、單欄 720px（`ui_v3/pages/exp_lookup.py:70`）
2. OneBrain 無手動觸發，掛載頁不渲染（`ui_v3/app_preview.py:153`）
3. 文件稱有真資料／無 source.py，與實況不符（`docs/v2/53_nav_source_plan.md:37`）
4. 頁面註解稱未掛載，實已掛載（`ui_v3/shell/registry.py:62`）
5. 「查無」措辭兩處語意相反（`docs/v2/44_fund_ui_ssot.md:1185-1194`）
6. fund 欄位僅七欄、經理費恆缺卻列比較（`services/v2_tables/exp_profile.py:65-67`）
7. 短中長視窗未實作，僅固定 3M／6M／1Y／3Y（`services/v2_domain/periods.py:24-25`）
8. 歷史 NAV 5 年目標 vs 累積閘門關閉（`services/v2_tables/nav_dividend.py:100`）
9. 比較表無相同觀測窗對齊（`ui_v2/exp/logic.py:319-321`）
10. 取數主來源 MoneyDJ tos_restricted 且執行期未做登記簿逐單位查核（隔離開關已生效，見 §9.0 權利列）（`config/source_license.json:134-140`）
11. ISIN 標籤可輸入但一律攔截（`ui_v3/viewmodels/exp_lookup_wording.py:32`）
12. 近 12 月配息比內部鍵兩名（`ui_v3/viewmodels/exp_browse.py:41`）
13. `forget_all_filters` 無任何呼叫者（`ui_v3/pages/exp_lookup.py:508`）
14. 新鮮度恆以 10 日硬門檻判舊（`ui_v2/thresholds.py:24`）
15. 全 repo 無 L0～L4 功能級降級實作（`services/v2_tables/nav_dividend.py:122-129` 僅資料狀態碼）
16. Preview renderer 有 NAV／判定區塊，掛載頁不傳 nav（`ui_v3/app_preview.py:134-153`）

#### 頁級 Top5 缺口

1. P3 現行頁 unwired，資料流為 0，放行後不查任何來源（EXP-01）
2. 各項目正式獨立母集清單未定義，無取得完整度（EXP-35）
3. 取數來源權利多為 tos_restricted／unknown／無 entry，執行期未做登記簿逐單位查核（隔離開關已生效，見 §9.0 權利列）（EXP-32）
4. 基金類型／風險／費用／基準欄 exp 無契約，申贖費無來源（EXP-07～10）
5. 歷史 NAV 5 年、短中長視窗、發布節奏／新鮮度判準均未實作（EXP-12／15／31）
### 9.3 💼 持有（HLD；列數 N=44）

| ID | 資料需求 | 來源→欄位 | 分母 | 取數方式／頻率 | 現行實作 | 權利 | L0–L4 | 缺口 | 類型／canonical（草稿，待核） |
|---|---|---|---|---|---|---|---|---|---|
| HLD-01 | 持有資料來源狀態 | 個人 Active Sheet→ActiveSourceError／skipped_* | 確證空母集未定義 | load_alo_tables_active；快取60s | ui_v2/hld/source.py:63-67；ui_v3/adapters/assets_source.py:514-522 | 無登記 | 無 | 無「確證空」判定契約 | NV（未入 C1 映射草稿，類型未核） |
| HLD-02 | 每檔身分與單位數 | 保單分頁＋_持倉補充→policy_id/fund_code/ccy/units_shares | 保單分頁各列 | 同HLD-01，整本讀一次 | services/v2_tables/alo_holdings.py:253；ui_v2/hld/logic.py:2279-2300 | 使用者自有 | 無 | 代號大小寫／NBSP未處理；ui_v3欄位集T6未核 | O｜私人原始需求（隔離，不併公開層） |
| HLD-03 | 每檔成本（原幣） | 同HLD-02→avg_nav×units→cost_orig_ccy | 同HLD-02 | 同HLD-02 | services/v2_tables/alo_holdings.py:195；ui_v2/hld/logic.py:2299 | 使用者自有 | 無 | ui_v3禁金額欄；平均成本口徑無契約 | O｜私人原始需求（隔離，不併公開層） |
| HLD-04 | 每檔成本（台幣） | 同HLD-02→invest_twd→cost_twd | 同HLD-02 | 同HLD-02 | services/v2_tables/alo_holdings.py:176-191；ui_v2/hld/logic.py:2300 | 使用者自有 | 無 | 為填寫值非推導 | O｜私人原始需求（隔離，不併公開層） |
| HLD-05 | 保單層資訊 | _保單資料→policy_name/issuer/premium_paid_twd/status | 保單編號數；未定義 | 同HLD-02 | ui_v2/hld/logic.py:2295 | 使用者自有 | 無 | premium_paid_twd無畫面消費者 | O｜私人原始需求（隔離，不併公開層） |
| HLD-06 | 配置分類（bucket） | _持倉補充「類別」→holding.bucket | 類別數使用者定義；未定義 | 同HLD-02；設定TTL 60s | services/v2_domain/holdings.py:117-121；ui_v2/alo/live.py:52-56 | 使用者自有 | 無 | 僅手填，無分類器；ui_v3空白語意不符82 | O｜私人原始需求（隔離，不併公開層） |
| HLD-07 | 持有核對時點 | _持倉補充→last_synced_at／opened_on | 持有列數 | 同HLD-02 | services/v2_tables/alo_holdings.py:104-117；ui_v2/hld/live.py:86-87 | 使用者自有 | 無 | 無過期門檻 | O｜私人原始需求（隔離，不併公開層） |
| HLD-08 | 同鍵多列合併規則 | 衍生→(policy_id,fund_code)加總 | 同鍵組數 | 純函式 | services/v2_domain/holdings.py:54-70；:72-90 | 衍生 | 無 | 兩套合併規則並存，跨頁一致未裁 | O｜私人原始需求（隔離，不併公開層） |
| HLD-09 | DIRECT直接持倉 | 保單分頁policy_id=DIRECT→不產生holding列 | 未定義 | 同HLD-02 | ui_v2/hld/live.py:119-122,178-226 | 使用者自有 | 無 | DIRECT不進報酬／配置／健檢 | O｜私人原始需求（隔離，不併公開層） |
| HLD-10 | 每檔最新淨值與日期 | A鏈MoneyDJ主→nav_date/nav_orig_ccy/fetched_at | 持有不重複基金；K3未核 | build_nav_dividend_tables；L1快取15分 | ui_v2/hld/source.py:81-92；services/v2_tables/nav_dividend.py:1673 | moneydj=tos_restricted；morningstar=unknown | 無 | 個人session權利NV | O｜C-NAV-LATEST（與 EXP-11 合併） |
| HLD-11 | 區間NAV序列 | 同HLD-10；hld_window_start/end | 區間淨值筆數(<2不適用) | 同HLD-10 | ui_v2/hld/logic.py:834 | 同HLD-10 | 無 | 未實作r06短中長三視窗；inception_on未接 | O｜C-NAV-HIST（分母以公開 NAV 需求身份計，不含持倉清單；與 EXP-12 合併；NV：真實取數窗是否達 EXP-12 窗） |
| HLD-12 | 淨值幣別（原幣） | holding.ccy→nav.ccy（不採來源自報） | 持有基金 | 同HLD-10 | services/v2_tables/nav_dividend.py:439 | 同HLD-10 | 無 | 來源自報幣別與手填未對帳 | O｜持有人自報幣別（≠EXP-04 來源自報；二者比對＝EXP-13） |
| HLD-13 | 匯率（原幣→TWD） | market_indicator fx_twd_per_*→obs_date/value_num | 非TWD幣別數 | 取數閘FX_OBS_DATE_RULE_VERIFIED=False不取數 | services/v2_tables/market_indicator.py:107,303-306；ui_v2/alo/source.py:171-216 | Yahoo=tos_restricted；備援=unknown；Yahoo：維持登記簿 tos_restricted；research 無新證據 | 無 | 閘關閉市值不可用；as-of陳舊上限兩路徑分歧：`repositories/fund/fx_and_main.py:217-230` 有 5 天上限（BL-0304 已落地，超過→rate=None），`market_indicator`／Sheet 路徑是否有上限＝NV（BL-0304 剩餘差額） | O｜C-FX-SPOT[<幣對>]（依幣對各自一需求，僅同幣對併） |
| HLD-14 | 每檔／類別市值與總資產 | 衍生HLD-02×10×13→市值 | 現況：有值類別加總（可顯示100%） | 純函式 | ui_v2/alo/logic.py:924；ui_v2/asset/overview.py:27-37 | 衍生 | 無 | 無跨幣別總資產算法；分母口徑與82相反 | D｜私人層衍生 |
| HLD-15 | 未實現損益／價格報酬 | 衍生 市值−成本 | 未定義 | 無（新UI無計算） | models/ledger.py:83-88（舊UI）；ui_v3/adapters/assets_page.py:381 | 衍生 | 無 | 無已核算法 | D｜私人層衍生 |
| HLD-16 | 含息報酬（CHUBB公式／現金流） | 衍生→roi_total_chubb／cashflow | T7 Ledger持有檔；ui_v2無 | 純計算（舊UI） | models/ledger.py:90-106；services/ledger_service.py:97-132 | 使用者輸入＋HLD-10/13 | 無 | 新UI無含息報酬 | D｜引用 HLD-17 CHUBB 欄與 HLD-31 流水帳 |
| HLD-17 | CHUBB 11欄全集 | 保單分頁(1)(2)(3)(4)；(5)(7)取自HLD-10/13；(10)事件推導 | 同HLD-02 | 同HLD-02 | services/v2_tables/contract.py:66-78；repositories/policy/v2.py:548-559 | 使用者自有 | 無 | 11 欄權威定義＝`services/ledger_service.py:4-15`（圖片原件不在 repo＝NV）；與 `HOLDING_FIELDS`（`services/v2_tables/contract.py:66-78`）、保單 v2 10 欄（`repositories/policy/v2.py:548-559`）是三套不同欄集，不互斥；逐欄見下「HLD-17 逐欄核對」；多處缺值補 0（見該表）| O｜私人原始（CHUBB 11 欄） |
| HLD-18 | 現金流與XIRR | 衍生 Transaction流＋終值 | 交易筆數；<2筆無解 | calculate_xirr（舊UI，0 caller） | services/ledger_service.py:473-540 | 使用者輸入 | 無 | 新UI無XIRR | D｜引用 HLD-17 CHUBB 欄與 HLD-31 流水帳 |
| HLD-19 | 區間報酬率（價格，原幣） | 同HLD-10/11→return_pct | 區間≥2筆淨值之檔 | 純函式，每次重算 | services/v2_domain/nav_metrics.py:20-27；ui_v2/hld/logic.py:834-1082 | 同HLD-10 | 無 | 未含配息，非含息報酬 | D｜C-RET（引用 C-NAV-HIST） |
| HLD-20 | 期間波動（年化252） | 同HLD-10/11→vol_pct | 同HLD-19，≥3筆 | 純函式 | services/v2_domain/nav_metrics.py:44-57 | 同HLD-10 | 無 | 252假設未做頻率驗證 | D｜衍生（不另計）；EXP 與 HLD 兩套計算各自維持、不併（現況；目標＝共用配息調整總報酬契約，GPT c7581269117）：窗內原始淨值×簡單報酬×母體 ddof=0×≥3 筆（淨值筆；年化 252）；HLD 取未還原淨值，配息基金 σ／回撤受除息跳空放大，與 EXP-16 並列必不一致＝方向已答 c7581269117；B1／P1 契約對拍、正式金融本人 Gate |
| HLD-21 | 最大回撤 | 同HLD-10/11→drawdown_pct | 同HLD-19 | 純函式 | services/v2_domain/nav_metrics.py:30-41；ui_v2/hld/logic.py:2548 | 同HLD-10 | 無 | 位階(HWM σ)僅舊UI | D｜衍生（不另計）；EXP 與 HLD 兩套計算各自維持（現況；目標＝共用配息調整總報酬契約，GPT c7581269117）：與 EXP-16 MaxDD 同式、異輸入（原始淨值、≥2 筆淨值筆、窗內）；HLD 取未還原淨值，配息基金 σ／回撤受除息跳空放大，與 EXP-16 並列必不一致＝方向已答 c7581269117；B1／P1 契約對拍、正式金融本人 Gate |
| HLD-22 | 摘要四格（總資產／損益／報酬／配息） | 無來源（硬編碼） | 未定義 | 無 | ui_v2/asset/overview.py:27-37；ui_v3/adapters/assets_page.py:381 | 無 | 無 | 首屏四格100%缺，算法皆未核 | V｜摘要四格，無來源 |
| HLD-23 | 每檔配息事件（除息日／金額） | A鏈TCB／FundClear／鉅亨→ex_date/div_per_unit_orig_ccy | 持有基金；分不出「不配息」整檔不寫 | build_nav_dividend_tables同呼叫 | ui_v2/hld/live.py:951-981；services/v2_tables/nav_dividend.py:1298-1303 | 三解析器無登記；研究候選（分級候選≠授權；非法律意見；research §1.8／1.7）：配息來源（合庫／FundClear／鉅亨）無登記＝NV；事件結構僅 {date, amount, yield_pct}、無級別／幣別／事件類型；`calc_metrics` 未吃 `dividends_fetch_outcome`（failed／undetermined 被當無配息，P1 同 PR 修）；無已法律核實之配息事件來源 | 無 | 靠逐來源表頭證據 | O｜C-DIV-EVENT（與 EXP-17 合併） |
| HLD-24 | 發放日／實際入帳日 | 無來源（pay_date恆空） | 未定義 | 無 | services/v2_tables/nav_dividend.py:1207,1294 | 無 | 無 | 新UI無任何來源 | O｜C-DIV-PAYDATE |
| HLD-25 | 配息基準日（與除息日區分） | 無獨立來源 | 未定義 | 同HLD-23 | services/v2_tables/nav_dividend.py:1298 | 無 | 無 | 基準／公告／發放日皆無欄位 | O｜C-DIV-RECDATE |
| HLD-26 | 配息類型與本金類佔比 | 來源不提供（div_kind恆unknown） | 有配息持有檔；期間配息合計 | 無 | ui_v2/hld/logic.py:959；services/v2_tables/nav_dividend.py:84 | 無 | 無 | 本金類佔比現行恆不適用 | O｜獨立（與 EXP-06 面向不同，不併） |
| HLD-27 | 期間配息合計與佔淨值比 | 衍生 HLD-23×單位數×末NAV | 區間內有配息列之檔 | 純函式 | ui_v2/hld/logic.py:1584-1757；:517-523 | 衍生 | 無 | 用目前單位數乘歷史配息，Q14未裁 | D｜窗與 EXP-19 不同，不併 |
| HLD-28 | 實際入帳配息（TWD）與現金／單位比 | 舊UI Ledger手輸；保單分頁div_cash_pct | 帳本交易筆數 | 人工輸入／_Ledgers | ui/tab3_t7_ledger.py:421,716；repositories/ledger_repository.py:113-167 | 使用者輸入 | 無 | ui_v2／ui_v3無來源；div_cash_pct未進holding | NV（未入 C1 映射草稿，類型未核） |
| HLD-29 | 配息再投入 | 使用者手輸（舊UI Ledger） | 帳本筆數 | 無 | services/ledger_service.py:134-157 | 使用者輸入 | 無 | 新UI無再投入流程 | NV（未入 C1 映射草稿，類型未核） |
| HLD-30 | 基金轉換（費、匯率、交叉匯率） | 使用者手輸（舊UI Switch） | 轉換事件數 | 無 | services/ledger_service.py:360-470；models/ledger.py:121-135 | 使用者輸入 | 無 | 新UI無轉換記錄 | NV（未入 C1 映射草稿，類型未核） |
| HLD-31 | 歷史交易流水帳與缺歷史標示 | _Ledgers＋_T7_State→Transaction | 交易筆數；完整度分母未定義 | load_all_ledgers_with_error（舊UI） | repositories/ledger_repository.py:122；ui/helpers/cloud_io.py:362 | 使用者自有 | 無 | 無缺歷史旗標；還原路徑由快照反造subscribe | NV（未入 C1 映射草稿，類型未核） |
| HLD-32 | 費用與申贖成本 | 無來源（fee_rate_pct恆空） | 未定義 | 無 | services/v2_tables/alo_holdings.py:458 | 無 | 無 | 費率全無來源 | NV（未入 C1 映射草稿，類型未核） |
| HLD-33 | 配置現況比重（含差額與容許帶） | HLD-06＋HLD-03/04或14；alo_basis | 現況：有值類別加總 | 同HLD-14；設定TTL 60s | ui_v2/alo/logic.py:924-1100；services/v2_domain/allocation_evidence.py:860 | 衍生 | 無 | 缺類別分母收縮仍顯100% | D｜現況 |
| HLD-34 | 目標配置、容許帶、類別名稱、基準 | user_setting_log→alo_target_weights／alo_tolerance_pp／alo_basis | 類別數使用者定義 | load_user_settings TTL 60s | ui_v2/alo/live.py:205-215；ui_v3/adapters/assets_source.py:179-222 | 使用者自有 | 無 | 設定恆唯讀，UI無法設定目標配置 | O｜目標配置 |
| HLD-35 | 配置歸屬明細（每檔→類別、占比） | 同HLD-33→ALO-6 | 現況：類別內合計＝1；總體合計＝1 | 純函式 | ui_v2/alo/logic.py:1690 | 衍生 | 無 | 缺值排除後合計仍顯1（分母收縮） | D｜HLD-37 與 EXP-23 同為 D |
| HLD-36 | What-If情境試算 | alo_scenario_input→{bucket,amount_twd} | 類別 | 純函式 | ui_v2/alo/logic.py:1381 | 使用者輸入 | 無 | 存檔唯讀不可用；無轉換／下跌／匯率情境 | D｜HLD-37 與 EXP-23 同為 D |
| HLD-37 | 多維曝險與底層穿透 | 舊UI L1底層持股；新UI僅bucket／ccy | 持有基金／底層標的；未定義 | 無（新UI不取） | services/portfolio_service.py:513-690（舊UI） | 無條目（NV）；研究候選（分級候選≠授權；非法律意見；research §1.9）：SITCA IN2629／MR2001 月報候選＝頁面層級、權利 NV；持有人數未找到來源 | 無 | 區域／產業／重疊／相關性／流動性無新UI來源 | D｜HLD-37 與 EXP-23 同為 D |
| HLD-38 | 健檢偏離提示（使用者門檻） | hld_window／hld_deviation_rules＋NAV衍生值 | 持有檔；規則數使用者定義；n/m/j | 同HLD-10＋設定 | ui_v2/hld/logic.py:1271；services/v2_domain/deviation.py:20-44 | 同HLD-10 | 無 | 無內建門檻；門檻UI唯讀 | NV（未入 C1 映射草稿，類型未核） |
| HLD-39 | 持有健檢覆蓋度（四類完整度） | 無合法落地母集 | 未定義 | 無 | ui_v2/sections.py:259；scripts/bl0545_coverage_probe.py | 無 | 無 | 無資料涵蓋率 | V／D｜C-COMPLETENESS 投影；私人四類走隔離（SET-10），不與公開分母合併 |
| HLD-40 | 個人風險期限偏好 | 無來源（user_setting無此鍵） | 未定義 | 無 | 無 | 無 | 無 | 整項無欄位、無schema | O｜C-PREF-RISK（與 MY-11 合併，皆無儲存鍵） |
| HLD-41 | 股票持有與流水帳（移動加權成本） | 無（repo讀不到股票持有模組） | 未定義 | 無 | 無 | 無 | 無 | 整項無實作 | NV（未入 C1 映射草稿，類型未核） |
| HLD-42 | 手動新增修改與CSV／Excel匯入 | 舊UI寫Sheet；portfolio_csv.py（0 caller） | 未定義 | 無 | services/portfolio_csv.py:1-12；repositories/policy/v2.py:870 | 使用者自有 | 無 | 新UI無新增／匯入；CSV欄與契約不一致 | NV（未入 C1 映射草稿，類型未核） |
| HLD-43 | OneBrain持有證據（本人影響） | 無（無holding領域包） | 未定義 | 無 | ui_v3/app_preview.py:76-90 | 無 | 無 | 無持有證據包與「確證無持有」契約 | E｜OB-01／OB-02／OB-04 之引用 |
| HLD-44 | 持有頁來源權利／license狀態 | config/source_license.json（29條；公開面） | 未定義 | 無 | config/source_license.json:2-8 | moneydj／yahoo=tos_restricted；備援／morningstar=unknown；配息解析器無條目 | 無（L4無實作） | 個人session用受限來源之判定與L4皆缺 | V｜C-LICENSE 之顯示 |

#### HLD-17 逐欄核對（BL-0403；GPT F15③：11 欄是產品需求，10_db_inventory 的 v1 14／v2 10 欄是儲存盤點；不增欄、不遷移；衍生公式正確性由 P1 核）

| 欄 | 欄名 | 來源 | 實際 schema（file:line） | 公式所在 | 缺值行為（file:line） |
|---|---|---|---|---|---|---|
| (1) | cost_unit 平均買入單位成本 | 使用者保單分頁 | policy `avg_nav` `repositories/policy/v2.py:557`→ledger `models/ledger.py:65` | `services/ledger_service.py:75-90` | 缺→0.0（`models/ledger.py:65`） |
| (2) | units 持有單位數 | 保單分頁或推導 | policy `units` `v2.py:556`→`ledger.py:64` | `v2.py:610-621` | 分母≤0／型別錯→補 0（`v2.py:617-621`） |
| (3) | fx_avg 平均買入匯率 | 保單分頁 | policy `avg_fx` `v2.py:558`→`ledger.py:66` | `ledger_service.py:75-90` | 缺→0.0；市值端缺今日匯率時以它冒充（`ui/tab3_t7_ledger.py:562-570`，有 log／旗標） |
| (4) | net_investment_twd 淨投資金額 | 保單分頁／推導 | policy `invest_twd` `v2.py:554`；ledger 為 property | `models/ledger.py:70-73` | 輸入缺→`float(x or 0)`（`ui/tab3_t7_ledger.py:653,856`） |
| (5) | nav_current 原幣淨值 | 外部 NAV（呼叫端傳入；MoneyDJ＝`tos_restricted`） | 無欄位 | 無（取數 `ui/tab3_t7_ledger.py:541-547`） | 缺→0.0（`:551,599`）；下游以 `not (_nav and _fx)` 剔除（`:1202-1204`） |
| (6) | value_orig 參考現值 | 推導 | 無欄位 | `models/ledger.py:75-77` | 無守衛；UI 無呼叫 |
| (7) | fx_current 參考匯率 | 外部匯率 | 無欄位 | 無 | 多層 fallback：fund.fx_rate→帳本 fx_avg→寫死 `_FX_FALLBACK`→0.0（`ui/tab3_t7_ledger.py:529,562-599`）；取數閘 `FX_OBS_DATE_RULE_VERIFIED=False` |
| (8) | value_twd 帳戶價值 | 推導 | 無欄位 | `models/ledger.py:79-81` | `ui/tab3_t7_ledger.py:1792` 缺→None（客戶裁示未知≠0）；`:1202` 列 unpriced |
| (9) | roi_price 帳面報酬率 | 推導 | 無欄位 | `models/ledger.py:83-88` | inv≤0／NaN→回 0.0（`:86-87`）＝Missing→0；UI 另用 `ui/tab3_t7_ledger.py:222-236`（缺→None） |
| (10) | cost_unit_with_div 含息單位成本 | 推導（配息事件） | ledger `models/ledger.py:67`；policy 欄 `avg_nav_with_div` 已自 ALL_COLS_V2 移除（`v2.py:543-544`） | `ledger_service.py:120-126,148-150,412-416` | nav_at_div 缺→不下調；`ui/tab3_t7_ledger.py:1047` 仍寫該欄（寫入後讀回丟失＝NV） |
| (11) | roi_total 含息報酬率 | 推導 | 無欄位 | `models/ledger.py:90-106` | denom≤0／NaN→0.0（`:93-94,104-105`）；UI 無呼叫 |

- XIRR／再投入：`services/ledger_service.py:473-540`（單向現金流回 0.0 `:504-507`）、再投入 `:134-150`、年配息現金／再投入拆分 `repositories/policy/v2.py:692-760`；UI 無 `calculate_xirr` 呼叫。
- 欄集差額：11 欄中僅 (1)(2)(3)(4) 有保單欄位對應，(10) 欄已退役，其餘為推導或外部；與 HOLDING_FIELDS 無對應關係；`docs/v2/10_db_inventory.md:216` 的行號已過期。`ui/helpers/io/data_registry.py:69` 把 ledger.net_investment_twd 灌回 `invest_twd`（雙向，來源不唯一）。
- 11 欄公式依據的圖片原件不在 repo＝NV；欄名對應與 r06 L8 產品需求之逐字比對留 C1／P1。

#### SSOT 重複（10項）
- B-1 持倉讀Sheet三套：ui_v2/hld/source.py:63；ui/tab3_portfolio.py:57
- B-2 持倉→淨值三頁各組輸入：ui_v2/hld/source.py:77；ui_v2/alo/source.py:222
- B-3 NAV過期10日與舊UI 2／7：ui_v2/thresholds.py:19-24
- B-4 user_setting五份解析：ui_v2/alo/live.py:205；ui_v3/adapters/assets_source.py:237
- B-5 同鍵合併兩套：services/v2_domain/holdings.py:54-90
- B-6 匯率新舊多路：services/v2_tables/market_indicator.py:232-330
- B-7 回撤新舊兩套：services/v2_domain/nav_metrics.py:20-57；services/portfolio_service.py:690
- B-8 配息三條路徑：services/v2_tables/nav_dividend.py:1673；repositories/fund/nav_metrics.py:846
- B-9 成本／含息成本兩套schema：repositories/policy/v2.py:548-559；models/ledger.py
- B-10 持有檔數n分母口徑多套：ui_v2/sections.py:241

#### 不一致
1. C-1 持有頁首屏無量化結論，ui_v2／ui_v3皆未滿足r06：ui_v3/app_preview.py:79-87
2. C-2 CHUBB／XIRR「保留」僅舊UI成立：services/ledger_service.py:473
3. C-3 hld與alo同鍵合併規則不同，跨頁一致未裁：services/v2_domain/holdings.py:54-90
4. C-4 alo分母收縮可顯100%，與82／r06相反：ui_v2/alo/logic.py:953-955
5. C-5 44條文稱可存檔，實際設定恆唯讀：repositories/settings_sheet_repository.py:165-192
6. C-6 匯率as-of無陳舊上限，與ffill_bounds不一致：services/v2_domain/holdings.py:99-114
7. C-7 inception_on未接，同指標兩種缺值說法：ui_v2/hld/logic.py:857-860
8. C-8 發放／除息／基準／入帳僅除息日有欄：services/v2_tables/nav_dividend.py:1207,1294
9. C-9 舊UI報酬以0.0代缺值，違反Missing≠0：models/ledger.py:86-87
10. C-10 還原路徑由快照反造subscribe，違r06 §5：ui/helpers/cloud_io.py:362
11. C-11 持有頁用tos_restricted／unknown來源，個人使用權無登記：config/source_license.json:134
12. C-12 持有頁無取得完整度分子分母：ui_v2/sections.py:259

#### 頁級 Top5 缺口
1. 首屏摘要四格（總資產／損益／報酬／配息）100%缺，算法皆未核（HLD-22）
2. 匯率閘關閉＋無跨幣別總資產算法，市值基準不可用（HLD-13／14）
3. 使用者設定恆唯讀，目標配置／門檻無法由UI設定（HLD-34）
4. 配息發放日／入帳日／基準日／類型無來源；CHUBB含息、XIRR新UI無承接（HLD-24～26／16／18）
5. 受限來源（moneydj／yahoo／備援）個人session權利判定與L4降級皆缺（HLD-44）
### 9.4 👤 我的（MY；列數 N=31）

| ID | 資料需求 | 來源→欄位 | 分母 | 取數方式／頻率 | 現行實作 | 權利 | L0–L4 | 缺口 | 類型／canonical（草稿，待核） |
|---|---|---|---|---|---|---|---|---|---|
| MY-01 | 候選池本體（代碼＋狀態） | Sheets `_fund_pool`（POOL_SHEET_ID）→10 欄，L2 只取 code | 未定義（使用者清單） | L1 list_pool；L2 TTL 1h、失敗冷卻 | `repositories/pool_repository.py:515`；`ui_v3/adapters/exp_pool.py:109` | NV | 無（PoolState 四態） | 我的頁無 renderer／caller；F5 私人屬性 NV | O｜C-POOL |
| MY-02 | 候選池篩選條件與結果 | `user_setting_log`.`exp_filter_rules`→field,op,value | 未定義（篩選前後 code 數；三態） | 純函式；設定 60s 快取 | `services/v2_domain/rule_filter.py:144`；`ui_v2/exp/live.py:47` | NV | 無 | ui_v3 篩選對象非候選池；保存策略未定 | O／D｜與 EXP-27 同面向 |
| MY-03 | 候選／觀察追蹤狀態 | `_fund_pool.status`；`WATCH_CSV_URL`；`exp_watchlist` | 未定義 | 同 MY-01；CSV HTTP GET 無快取無重試 | `repositories/pool_repository.py:62-64`；`scripts/watchlist_push.py:52` | NV | 無 | 非法 status 靜默改 WATCHING；三套存放 | O｜候選／觀察追蹤狀態（同源 `_fund_pool.status`） |
| MY-04 | 候選池同類比較（口徑不一致→不可直接比較） | EXP-* 資料欄；池內 category／currency 不可信 | 未定義 | 純函式、L3 傳資料 | `services/peer_rank.py:77`；`services/benchmark_compare.py:64` | NV | 無 | 無同類比較組裝與口徑檢查 | V｜C-PEER-CMP |
| MY-05 | 候選標的確定性資訊（NAV、報酬、回撤、費用、配息、風險） | 上游 EXP／AST（MoneyDJ 等） | 依賴上游；未定義 | headless 逐檔抓；ui_v3 無 | `scripts/weekly_switch_notify.py:151` | MoneyDJ=tos_restricted（`config/source_license.json:133-137`） | 無 | 依賴上游；MoneyDJ 公開受限 | NV（未入 C1 映射草稿，類型未核） |
| MY-06 | 觀察清單（可跳標的頁） | 同 MY-03 | 未定義 | 同 MY-03 | 草稿 `docs/design/new_ui2_my_page_wireframe_draft_2026_12_08.md:25`；runtime 無 | NV | 無 | 無 renderer；與候選池是否同集合未定 | V｜MY-03 之顯示 |
| MY-07 | 綜合決策（跨標的確定性結論） | decision_matrix／policy_advisor／switch_advisor（legacy） | 持倉標的數（AST） | 純函式 L2 | `services/decision_matrix.py:137`；`services/switch_advisor.py:347` | NV | 無 | 無跨標的綜合層；缺證據日／規則版欄 | NV（未入 C1 映射草稿，類型未核） |
| MY-08 | 頁底單一 OneBrain 白話分析 | OneBrain 證據包（無 producer） | 待核 | 無（AI 全關） | `ui_v3/pages/onebrain_slot.py:15-18` | NV | 無 | producer／caller／私人隔離皆缺；頁集合不含 my | V｜OB-17 之顯示 |
| MY-09 | 共同決策流銜接證據 | 上游 MKT／EXP／AST | 依賴上游 | 無 | 無 | NV | 無 | 整項缺；無跨頁一致性組裝 | V｜OB-19 之顯示 |
| MY-10 | 帳號：登入與 Active Sheet | Google 個人 OAuth→tokens,account_sub,active_sheet 等 | 不適用 | OAuth 登入、唯讀驗證 | `shared/personal_oauth_keys.py:18-33`；`shared/active_sheet.py:6-8` | NV | 無 | ui_v3 無帳號層；Auth／G1 未裁 | NV（未入 C1 映射草稿，類型未核） |
| MY-11 | 本人風險／期限偏好 | 無來源（無儲存鍵） | 未定義 | 無 | 無（`ui_v2/set/spec.py:168-188` 無此鍵） | 無來源 | 無 | 欄位、儲存、Copy 皆未核 | O｜C-PREF-RISK |
| MY-12 | 跨頁返回保留篩選（同 session） | session_state 影子鍵 | 不適用 | keep／remember | `ui_v3/shell/filter_keep.py:138,202` | 不適用 | 無 | my 鍵未登記；身份切換清除未掛 | NV（未入 C1 映射草稿，類型未核） |
| MY-13 | 導覽跳轉語意 | 無資料 | 不適用 | 無 | `ui_v3/shell/nav.py` | 不適用 | 無 | 我的跳轉未實作；依賴 MY-19 | NV（未入 C1 映射草稿，類型未核） |
| MY-14 | 買進／加碼／續抱／減碼／退出／轉換確定性條件 | switch_advisor／decision_matrix；`shared/signal_thresholds.py:371` | 持倉＋候選數；未定義 | 純函式 L2 | `services/switch_advisor.py:43-47`；`services/decision_matrix.py:137` | NV | 無 | 缺有效期／失效／證據日／規則版；legacy | NV（未入 C1 映射草稿，類型未核） |
| MY-15 | V1.0 基本配置與曝險 | 上游 AST；`services/v2_domain/allocation_evidence.py` | 依賴 AST | 依 AST | `ui_v3/viewmodels/reminder_events.py:39`（allocation 類別，無來源） | NV（F5 隔離） | 無 | 依賴 AST；本頁無落實點 | V｜EXP-23 之顯示 |
| MY-16 | 短中長研究窗標示 | 無來源（常數未定義） | 未定義 | 無 | 無（`shared/signal_thresholds.py:205` 非研究窗） | 無來源 | 無 | 整項缺；候選數值未核 | NV（未入 C1 映射草稿，類型未核） |
| MY-17 | V1.0 滾動前瞻（正反情境、失效條件） | 上游 MKT；產業需求／訂單來源待核 | 未定義 | 無 | 無（`services/macro/turning_points.py:41` 非前瞻） | NV | 無 | 整項缺；綁 OneBrain producer HOLD | NV（未入 C1 映射草稿，類型未核） |
| MY-18 | V1.1 候選與現有配置比較／What-If | 上游 AST／EXP；費稅匯率待核 | 未定義 | 無 | 無 | NV；research：權利 NV | 無 | V1.1；無實作；底層資料待核 | NV（未入 C1 映射草稿，類型未核） |
| MY-19 | 提醒事件識別與生命週期 | 呼叫端注入 Observation；真實規則輸出無 | 未定義 | 純函式 build_events；evaluated_at 注入 | `ui_v3/viewmodels/reminder_events.py:294,348` | NV | 無（coverage_status／unverified 近似） | 未掛載無 caller；觀測保存層無 | NV（未入 C1 映射草稿，類型未核） |
| MY-20 | 遲滯＋連續兩次確認＋冷卻 | 數值無（呼叫端注入） | 不適用 | 純函式 | `ui_v3/viewmodels/reminder_events.py:396` | 不適用 | 無 | 冷卻僅小時單位；T_on／T_off 未設 | NV（未入 C1 映射草稿，類型未核） |
| MY-21 | 提醒類別「一般觀察」來源 | 舊 `daily_key_alerts`／`risk_radar` | 未定義 | 舊站頁內 | `services/macro/daily_key_alerts.py:141`；`services/risk_radar.py:546` | NV | 無 | 無轉成 Observation 的轉接 | NV（未入 C1 映射草稿，類型未核） |
| MY-22 | 提醒類別「機會」 | 無來源 | 未定義 | 無 | `ui_v3/viewmodels/reminder_events.py:366`（僅回未啟用） | 無來源 | 無 | 規則、來源、門檻皆無 | NV（未入 C1 映射草稿，類型未核） |
| MY-23 | 提醒類別「提前警戒」 | 舊 risk_radar／turning_points | 未定義 | 同 MY-21 | 同 MY-21 | NV | 無 | 與事件模型未接；門檻未核 | NV（未入 C1 映射草稿，類型未核） |
| MY-24 | 提醒類別「配置檢討」（私性） | 依賴私人持倉（AST） | 未定義 | 無 | `ui_v3/viewmodels/reminder_events.py:17`（private=True） | NV（F5） | 無 | 無規則無持倉接線 | NV（未入 C1 映射草稿，類型未核） |
| MY-25 | 提醒類別「正式風控」 | 無已核正式來源 | 未定義 | 無 | `ui_v3/viewmodels/reminder_events.py:401-402` | 無來源 | 無 | 來源未指定；無觸發管線 | NV（未入 C1 映射草稿，類型未核） |
| MY-26 | 有效／歷史提醒顯示 | 來自 MY-19 事件集 | 未定義 | 純函式 | `ui_v3/viewmodels/reminder_events.py:348,357` | NV | 無 | 無 renderer；Copy 與保存期未核 | NV（未入 C1 映射草稿，類型未核） |
| MY-27 | 通知偏好（渠道、冷卻） | 無來源（`ui_v2/set/spec.py:168-188` 無鍵） | 不適用 | 無 | 無（`ui_v3/shell/theme_pref.py` 僅外觀） | 無來源 | 無 | 整項缺；設定頁無通知區 | O｜C-PREF-NOTIFY（與 SET-23 合併；NV：是否同儲存） |
| MY-28 | V1.1 LINE 與多管道 | LINE Messaging API；`LINE_CHANNEL_TOKEN`／`LINE_USER_ID` | 不適用 | POST push；週報週日 18:00 TW、除息月報 28 日 | `infra/line_push.py:45`；`scripts/weekly_switch_notify.py:384` | NV（無 LINE 登記） | 無 | 舊站已有 LINE 外送，與事件模型無連結 | O｜獨立（LINE 渠道） |
| MY-29 | 歷史訊號驗證與績效歸因 | 舊離線回測（`services/allocation_backtest.py`）；PIT 資料無 | 未定義 | 離線 | `services/crisis_backtest.py`（NV 未逐讀） | NV | 無 | 無驗證頁、無 PIT、無命中率 | NV（未入 C1 映射草稿，類型未核） |
| MY-30 | 舊→新判斷差額記錄 | 無來源（無 schema） | 未定義 | 無 | 無 | 無來源 | 無 | 整項缺；schema 待 BL-0527 | O｜與 OB-13 同面向併 |
| MY-31 | 屬我的之驗收必要測試母集 | 測試碼 | 未定義 | 無 | `tests/ui_v3/test_ui_v3_reminder_events.py`；`tests/ui_v3/test_ui_v3_filter_keep_wiring_apptest.py` | 不適用 | 無 | 我的 renderer 測試無；瀏覽器／真機 NV | NV（未入 C1 映射草稿，類型未核） |

#### SSOT 重複（9 項）
1. 觀察／追蹤清單三套存放：`repositories/pool_repository.py:32-33`、`scripts/watchlist_push.py:52`、`ui_v2/exp/live.py:41`
2. 選股池讀取兩份快取：`repositories/pool_repository.py:633-639`、`services/v2_tables/exp_universe.py:171`
3. 選股池舊站多入口：`ui/tab_manage.py:74-88`、`ui/helpers/fund_grp_health/switch_advisor_section.py:520`
4. 選股池 Sheet ID 三 secret 並存：`repositories/pool_repository.py:170-183`、`scripts/weekly_switch_notify.py:75-79`
5. 三套警示定義：`ui_v3/viewmodels/reminder_events.py:294`、`services/risk_radar.py:546`、`services/switch_notify.py:31`
6. 四套動作詞彙：`services/switch_advisor.py:43-47`、`services/decision_matrix.py:137`、`services/policy_advisor_service.py:93`、`services/switch_strategy.py:41-44`
7. LINE 憑證檢查另一份：`infra/line_push.py:45`、`ui/tab_manage.py:96-101`
8. 比較零件分散候選池未用：`services/benchmark_compare.py:64`、`services/peer_rank.py:77`、`ui_v2/exp/logic.py:192`
9. forget_all_filters 各頁一份：`ui_v3/pages/mkt.py:503`、`ui_v3/pages/exp_lookup.py:508`

#### 不一致
1. 我的頁 V1.0 必達但 registered=False：`ui_v3/shell/registry.py:64`
2. LINE 定 V1.1 但舊站已外送：`.github/workflows/weekly_switch_notify.yml:10`
3. 冷卻交易日／日曆日 vs 僅小時：`ui_v3/viewmodels/reminder_events.py:396-416`
4. 事件去重需歷次觀測，無保存層：`ui_v3/viewmodels/reminder_events.py:156-158`
5. status 缺值被映成 WATCHING：`repositories/pool_repository.py:62-64`
6. 讀失敗與空清單同形（回 []）：`scripts/weekly_switch_notify.py:135-146`
7. 池 currency 不可信 vs 換股仍用：`services/switch_advisor.py:95-133`
8. 文件稱有預設 Sheet ID，程式已移除：`repositories/pool_repository.py:19-25`
9. theme_pref 檔頭稱未掛載，實已使用：`ui_v3/app_preview.py:188-190`
10. 身份切換清篩選無可掛對象：`ui_v3/pages/mkt.py:503`
11. 候選池本機落地是否違私人隔離 NV：`repositories/pool_repository.py:134-136`
12. OneBrain 投影頁集合不含 my：`services/onebrain/page_slice.py:42-45`
13. 單一 Action 來源 vs 四套 legacy：`services/decision_matrix.py:20-30`
14. VIX 門檻 22／30 vs r06 示例 20／18：`shared/macro_buckets.py:56-57`

#### 頁級 Top5 缺口
1. 我的頁無 renderer、零資料接線（`ui_v3/shell/registry.py:64`）
2. 候選池來源權利與私人隔離／持久化未核（NV）
3. 提醒事件層無真 caller、無真實規則、無觀測保存層
4. 綜合決策／買賣條件缺單一正式來源與規則版／有效期欄
5. 帳號、風險期限偏好、通知偏好、OneBrain 槽皆無實作
### 9.5 ⚙️ 資料與設定（SET；列數 N=28）

**現況與候選分列（SET-01～09 共用讀法；現況行號為 main `b99ed6e1`，以符號名為準）**：
- **現況（實碼）**：`ui_v3/viewmodels/settings_health.py`（約 L67–89）僅 market／rates 共 5 鍵有列，其餘六類（fund／nav／holdings／dividend／fx／macro_cycle）覆蓋態為 `not_evaluated`；`ui_v3/pages/settings_health.py`（約 L201–210）四軸函式存在，但 render（約 L245–264）未呼叫；`ui_v3/app_preview.py`（約 L137）標的頁無快照、持有頁 unwired。下表「現行實作」欄即此現況。
- **候選（非現況）**：GPT 2026-12-11 已核健康中心一般版面＝首屏摘要→四軸獨立卡→八類逐項可篩選→取數與分析紀錄→進階診斷預設收合→偏好；正式掛載、分母、閾值仍具名 HOLD，不因版面已核而視為已實作或已放行。

| ID | 資料需求 | 來源→欄位 | 分母 | 取數方式／頻率 | 現行實作 | 權利 | L0–L4 | 缺口 | 類型／canonical（草稿，待核） |
|---|---|---|---|---|---|---|---|---|---|
| SET-01 | 全站應有資料產品清單（需求母集與來源台帳） | 無來源；`expected_items[category]`→`CategoryCompleteness.expected_keys` | 未定義（市場候選10、B線7鍵，其餘六類無清單） | 無取數；純函式 `build_completeness` | `ui_v3/viewmodels/settings_health_completeness.py:156`；無 production caller（`:2`） | 無 | 無 | 只有「實際取得」有VM；母集與台帳無實體內容 | NV（未入 C1 映射草稿，類型未核） |
| SET-02 | market類應有項（TAIEX、S&P500、VIX、成交量、市場統計、NASDAQ、MSCI×2、EPS-PE、隱含盈餘） | Yahoo；`market_view` domain→`DomainStatus`→`HealthRow` | 10候選；進快照僅3（taiex、sp500、vix） | `adapter.load`；Yahoo TTL 600s；使用者每開市場頁一次，無排程 | `ui_v3/app_preview.py:33-53`；`ui_v3/viewmodels/settings_health.py:69-70` | tos_restricted（`config/source_license.json:43,50,57`）；7 domain 無正式來源；Yahoo：維持登記簿 tos_restricted；research 無新證據 | 無 | 無來源7項不可見、未入分母 | E｜八類候選對應（MKT-01～03＋06～11 之 E，10 候選；us10y／us2y 屬 SET-03）；分類非分母、不新增需求 |
| SET-03 | rates類應有項（10Y、2Y、期限利差、信用利差、政策利率） | FRED；`market_view` us10y／us2y；B線三鍵→`SecondaryCard` | 5候選；進快照僅2（us10y、us2y） | `fetch_fred_vintages` TTL 1800s；同SET-02 | `ui_v3/adapters/market_page.py:124-134`；`ui_v3/viewmodels/preview_wording.py:115` | DGS10／DGS2 tos_restricted；BAMLH0A0HYM2 third_party_licensed；T10Y2Y、FEDFUNDS 已登記 tos_restricted（#1516 `fa1ce352`）；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | B線三鍵有卡片卻不在健康度母集 | E｜八類候選對應（MKT-12～16 之 E）；分類非分母、不新增需求 |
| SET-04 | fund類應有項（識別／級別／類型／風險／費用／基準） | MoneyDJ／TDCC／FundClear；`exp_profile` cell→`FundLookupView` | 未定義 | 標的頁取數 unwired，本頁無取數 | `ui_v3/app_preview.py:128-137`；覆蓋態 `not_evaluated`（`ui_v3/viewmodels/settings_health.py:69-70`） | moneydj tos_restricted；fund_universe code／name third_party_identifier_nv；selection own_content；其餘 NAV 單位未登記；研究候選（分級候選≠授權；非法律意見；research §1.5／1.7／1.9）：TDCC／FundClear／SITCA 同 EXP-04＝權利 NV | 無 | 需求母集、來源、欄位對映全缺 | E｜八類候選對應（EXP-02／03／04／07／08／09／10 之 E）；分類非分母、不新增需求 |
| SET-05 | nav類應有項（歷史NAV／日期／幣別／報酬／回撤） | MoneyDJ等；`nav` 表列、`provenance[fund_code]` | 未定義 | `fetch_nav`；舊UI `refetch_nav`；即時取得；日快取 `_NAV_HISTORY_CACHE_TTL_SEC=86400`、L2NAV 900／300 秒、chain 15 分皆為快取 TTL，不是發布時刻 | `services/v2_tables/nav_dividend.py:503-539`；覆蓋態 `not_evaluated` | moneydj、yahoo_finance:nav tos_restricted；morningstar unknown；其餘未登記；研究候選（分級候選≠授權；非法律意見；research §1.5／1.7／1.9）：TDCC／FundClear／SITCA 同 EXP-04＝權利 NV | 無 | 四種門檻（7／10／14／0.6）並存皆非F5③；本頁無NAV列；NAV 發布日現況 NV（不可硬套每日固定時點；境外 NAV 估值日 T 常於 T+1 後才公開＝候選常識、未核），無已核 producer 與 F5③ 門檻，時間欄位（觀測日／發布可得時點／取得時點／執行日）分立見 F5 §2③；每日回填原因碼互斥分列：純隔離 HOLD（`restricted_source_isolated`，非故障；與 `source_rights_unverified` 分立）／混合失敗／尚未公布（無法判定；`publish_rule_unverified`，日曆未涵蓋另 `calendar_not_covering`）／已齊全無新增／真取數失敗／寫入失敗（契約候選，以 B1 #1638 為準） | E｜八類候選對應（C-NAV-HIST／C-NAV-LATEST／EXP-13／C-RET／C-RISK 之 E）；分類非分母、不新增需求 |
| SET-06 | holdings類應有項（持倉／區域／產業／配置／本人持有） | fund持股外層L1；`alo_holdings`→`allocation_evidence` | 未定義；私人持倉見SET-10 | 💼頁unwired；本頁無取數 | `ui_v3/app_preview.py:72-95`；覆蓋態 `not_evaluated` | 未登記；研究候選（分級候選≠授權；非法律意見；research §1.9）：SITCA IN2629／MR2001 月報候選＝頁面層級、權利 NV；持有人數未找到來源 | 無 | 穿透資料缺→未知曝險不得當零風險，尚無實作 | E｜八類候選對應（EXP-21／22＋HLD-33／37（私人隔離，見 SET-10）之 E）；分類非分母、不新增需求 |
| SET-07 | dividend類應有項（日期／金額／幣別／級別） | `with_dividends` 配息列 | 未定義 | 本頁無取數；舊UI稱配息尚未接來源 | `services/v2_tables/nav_dividend.py:1073-1097`；`ui_v2/set/live.py:32` | 未登記；研究候選（分級候選≠授權；非法律意見；research §1.8／1.7）：配息來源（合庫／FundClear／鉅亨）無登記＝NV；事件結構僅 {date, amount, yield_pct}、無級別／幣別／事件類型；`calc_metrics` 未吃 `dividends_fetch_outcome`（failed／undetermined 被當無配息，P1 同 PR 修）；無已法律核實之配息事件來源 | 無 | 同SET-04；配息來源尚未接 | E｜八類候選對應（C-DIV-EVENT／EXP-18／EXP-20 之 E）；分類非分母、不新增需求 |
| SET-08 | fx類應有項（原幣／計價幣／換算日／匯率） | Yahoo `<ISO>TWD=X`、FRED DEX*；`get_latest_fx_with_meta`；B線 `fx_twd_per_usd` | 未定義 | `get_latest_fx`；B線FX受閘門 `FX_OBS_DATE_RULE_VERIFIED=False` | `repositories/fund/fx_and_main.py:224`；`services/v2_tables/market_indicator.py:107` | Yahoo、FRED DEX* tos_restricted；open.er-api、frankfurter unknown；Yahoo：維持登記簿 tos_restricted；research 無新證據 | 無 | 閘門關＝B線FX不出現；本頁無列無清單 | E｜八類候選對應（C-FX-SPOT／EXP-25／MKT-19 之 E）；分類非分母、不新增需求 |
| SET-09 | macro_cycle類應有項（通膨／成長／循環／領先） | FRED CPIAUCSL等；FinMind；`fetch_all_indicators` | 未定義（28指標權重表是計分母集，非應有項） | 本頁無取數；舊宏觀頁取數 | `services/macro/us_indicators.py:599-600`；`services/v2_tables/market_indicator.py:192-201` | FRED 五序列 tos_restricted；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | 領先／同時指標無公布日來源；本頁無對映 | E｜八類候選對應（MKT-20～25 之 E；OB-21 的 28 指標權重表是 OB 計分母集，不併）；分類非分母、不新增需求 |
| SET-10 | 私人持倉母集（四類取得完整度；限私人隔離session） | 無來源（清單由呼叫端注入）；`HoldingsList`＋`StatusRow`→`PrivateCompleteness` | 清單四態：obtained＝N；confirmed_none＝0；not_obtained／undefined＝None | 無取數；純函式無I/O | `ui_v3/viewmodels/settings_health_private_completeness.py:94,163,183`；隔離未掛載（`:2`） | 無來源；來源權利核准≠母集用途核准（`:4`） | 無 | 無合法讀取路徑；分母0呈現語意無renderer（NV） | NV（未入 C1 映射草稿，類型未核） |
| SET-11 | 八類以外來源是否入分母（Cboe／Stooq、FinMind外資、RSS、AAII／DefiLlama） | 無 | 未定義 | 無 | 無；文件列待裁（`docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md:20`） | 無登記（登記簿29條無一） | 無 | 待裁無實作（NV：精確資料鍵） | NV（未入 C1 映射草稿，類型未核） |
| SET-12 | 軸①取得完整度（五態＋ok缺證據＋缺狀態列＋可供分析數） | 內部派生；`HealthRow.state`→`CompletenessCounts` | 清單項數；無清單＝None | 純函式 | `ui_v3/viewmodels/settings_health_completeness.py:59-84`；①卡 `ui_v3/pages/settings_health.py:170-174` 未掛載 | 不適用 | 無 | 缺「可供分析項目數」；頁面「共n項」非應有項分母 | O｜C-COMPLETENESS（軸①） |
| SET-13 | 軸②正確性（身分、日期、schema、單位、幣別、合理範圍、對帳） | 無來源；僅占位 | 未定義 | 無 | `ui_v3/pages/settings_health.py:201-205`；既有檢查 `shared/data_quality.py:134` | 無 | 無 | 整軸清單、公式、聚合全缺 | NV（未入 C1 映射草稿，類型未核） |
| SET-14 | 軸③新鮮度（資料／發布／取得／評估時間；錯過下一應有發布） | 內部派生；`FreshnessRow` | 有 `as_of` 的ok列；無則None／0 | 純函式 `build_freshness`，`delay_fn` 注入 | `ui_v3/viewmodels/settings_health_freshness.py:142-168`；renderer `ui_v3/pages/settings_health.py:177-198` 未掛載 | 不適用 | 無 | 無門檻、無發布節奏與休市日曆資料（NV） | O｜C-FRESH（唯一權威，§9.0） |
| SET-15 | 軸④OneBrain分析完整度 | 無來源（無producer／caller）；僅占位 | 未定義（`EvidenceBundle` 無「應讀」母集） | 無 | `ui_v3/pages/settings_health.py:201-205`；`services/onebrain/evidence_input.py::EvidenceBundle` | 無 | 無 | 母集與producer皆缺 | D｜OB-04 母集之衍生（軸④） |
| SET-16 | 四軸軸級聚合（不得總分／總綠燈） | 不適用 | 不適用 | 不適用 | `ui_v3/viewmodels/settings_health.py:193-229`（VM刻意無整體欄位） | 不適用 | 無 | 守住；但唯一全站四軸仍只有market／rates | NV（未入 C1 映射草稿，類型未核） |
| SET-17 | 逐源權利／license台帳（供合法可用母集判定） | `config/source_license.json` 29條→`classify／is_public_allowed` | 29條已登記；應登記單位未定義 | 靜態檔；`load_registry`；Fail Loud | 僅作寫入閘：`scripts/fetch_nav_cache.py:547`；`shared/source_license.py:60,85` | tos_restricted 23／unknown 3／third_party_licensed 1／own_content 1／third_party_identifier_nv 1；無open_attrib放行項 | 無 | 權利不在本頁畫面；合法可用母集無實作 | O｜C-LICENSE（台帳） |
| SET-18 | 逐項可篩選完整明細（類別／狀態／來源篩選） | 內部派生；`HealthRow` | 現行5列（市場3＋利率2） | 無取數 | `ui_v3/pages/settings_health.py:259（`render_appearance()`）`（無篩選控件） | 不適用 | 無 | 篩選、完整八類、跨頁彙整全缺 | NV（未入 C1 映射草稿，類型未核） |
| SET-19 | 各頁資料狀態總表（舊UI版） | `_ui_v2_page_health`；`collect_page_items`、`record_page_health` | 四頁 mkt／hld／exp／alo；只收開過的頁 | 各頁開頁時記錄 | `ui_v2/page_health.py:44,70`；`ui_v2/health.py:962` | 不適用 | 無（四類原因非L0–L4） | 與「唯一全站四軸」是兩套模型 | NV（未入 C1 映射草稿，類型未核） |
| SET-20 | 取數紀錄（何時取、列數、結果、原因） | 舊UI `fetch_log`（Sheet＋session `RuntimeFetchStore`） | 無分母概念 | `load_fetch_log`、`refetch`；Sheet零寫入 | `services/v2_tables/settings_store.py:283,490`；`ui_v2/set/page.py:626` | 不適用 | 無 | ui_v3無取數紀錄；refresh為 `REFRESH_NOT_WIRED` | NV（未入 C1 映射草稿，類型未核） |
| SET-21 | 分析紀錄（OneBrain何時、用哪些證據／版本、判斷差額） | 無來源 | 未定義 | 無 | 無；Digest schema未核（`docs/evidence/bl0527_digest_precontract_2026_11_18.md:3-8`） | 無 | 無 | 完全未實作；依賴D2-G2／Digest schema | E｜OB-09＋OB-13 之引用，不另計 |
| SET-22 | 全站資料狀態列（N／M項已取得＋最晚取得時間＋更新CTA） | 內部派生；`ShellStatus`（只讀 `MarketPageModel.statuses`） | `total＝len(statuses)`＝已產生列數5，非需求母集 | 無取數 | `ui_v3/adapters/shell_status.py:43-50`；`ui_v3/pages/chrome.py:69-94` | 不適用 | 無（level只有ok／partial／none） | a／n之n是已有列數；refresh恆不可用 | V｜C-COMPLETENESS 投影 |
| SET-23 | 通知偏好（觀察／機會／警戒／配置檢討／風控開關） | 無來源 | 未定義 | 無 | 無；`ui_v3/viewmodels/reminder_events.py:23` 明言不含偏好儲存 | 無 | 無 | 完全未實作；LINE／多管道屬原Gate | O｜C-PREF-NOTIFY（與 MY-27 合併；NV：是否同儲存） |
| SET-24 | 外觀偏好（明亮／暗色／刷新偏好） | 使用者選擇；`st.radio`→`theme_pref.set_theme` | 2（light／dark） | 無外部取數；回呼 `_on_appearance_change` | `ui_v3/pages/settings_health.py:222-242`；限制句 `ui_v3/viewmodels/preview_wording.py:133` | 不適用 | 無 | 刷新偏好無實作；外觀不持久化 | O｜各自獨立 |
| SET-25 | 使用者設定值（新鮮度上限、規則參數） | 舊UI Sheet `user_setting`；`set_max_age_days` | 不適用 | `load_user_settings`、`save_setting_for_page`；唯讀開關短路 | `services/v2_tables/settings_store.py:106,241`；`ui_v2/set/logic.py:402` | 不適用（本檔未讀Sheet內容） | 無 | ui_v3不讀不寫設定；持久化與儲存未核 | O｜各自獨立 |
| SET-26 | 進階診斷（脫敏、預設收合；NAS診斷、原始紀錄、來源冷卻） | 呼叫端注入；`NasDiagObservation`→六態；`infra/source_backoff.get_backoff_state` | 不適用 | 無取數；`classify()` | `ui_v3/pages/nas_diag.py` 僅被 `poc/nas_diag_preview/app_nas_diag_preview.py:23` 引用；`ui_v2/set/page.py:763` | 不適用 | 無 | NAS診斷未掛設定頁；L1原始錯誤遮蔽無ui_v3實作（NV） | NV（未入 C1 映射草稿，類型未核） |
| SET-27 | 功能級降級 L0～L4 | 不適用 | 不適用 | 不適用 | 無（grep無降級常數；`ui_v3/viewmodels/shell.py:12-15` 非L0–L4） | 不適用 | 無 | 完全未實作；fail-closed散在各處未收成降級 | O｜L0～L4 單一定義（僅 r06 §4）；各頁「L0–L4」欄皆引用、不另計 |
| SET-28 | 空狀態區分（未設定／讀取失敗／確證空／部分缺漏） | 不適用；health／private／assets 三套VM各自一套 | 不適用 | 不適用 | `ui_v3/pages/settings_health.py:213-214`；`ui_v3/viewmodels/unloaded.py:15`（僅標準句；「四分三套」為 NV） | 不適用 | 無 | 四分三套無跨頁共用定義；確證空僅私人VM有 | O｜空狀態單一定義；各頁引用 |

#### SSOT 重複（6項）
1. 市場利率5序列狀態雙模型：`ui_v3/viewmodels/settings_health.py`、`ui_v2/page_health.py`
2. B線7鍵與12 domain同源兩路：`services/v2_tables/market_indicator.py:160`、`services/v2_tables/market_view.py:117`
3. 新鮮度延遲計算三份：`services/v2_domain/freshness.py:25`、`ui_v3/viewmodels/settings_health_freshness.py:129`、`ui_v3/adapters/market_page.py:160（`_elapsed`）`
4. 新鮮度門檻多套並存：`shared/signal_thresholds.py:117-118`、`ui_v2/thresholds.py:24`、`shared/ffill_bounds.py:17`
5. 狀態詞彙三套：`ui_v3/viewmodels/settings_health.py:52-57`、`ui_v2/page_health.py:31-35`、`shared/ui_semantics/rules.py`
6. 權利登記與取數互不知情：`config/source_license.json`、`repositories/macro/yf.py:44`

#### 不一致
1. 唯一全站四軸 vs 實作僅market／rates：`ui_v3/viewmodels/settings_health.py:69-70`
2. 四軸卡已寫未掛載，頁面看不到①③：`ui_v3/pages/settings_health.py:208-210`
3. 畫面a／n是已產生列數，非應有項分母：`ui_v3/adapters/shell_status.py:44-48`
4. 範圍句「未包含」三鍵但已有卡片：`ui_v3/viewmodels/preview_wording.py:115`
5. 私人母集以字面0持有分母，無renderer：`ui_v3/viewmodels/settings_health_private_completeness.py:205`
6. 新鮮度主判準無發布日曆，三套語意並存：`ui_v3/viewmodels/settings_health_freshness.py:8-10`
7. 預設隔離（env 預設開，#1516 `fa1ce352`）；FinMind／TWSE／Cboe／Stooq 等未列主機仍直取＝缺口：`repositories/macro/yf.py:44`
8. 暫行字樣屬待核，非Copy Gate定案：`ui_v3/viewmodels/preview_wording.py:114-165`
9. 新UI無取數及分析紀錄，舊UI有：`ui_v3/adapters/shell_status.py:7-8,49`
10. ffill容忍天數稱AI2裁定，無對應DEC可比對（NV）：`shared/ffill_bounds.py:3-5`
11. 通知偏好無實作，外觀不持久化：`ui_v3/viewmodels/reminder_events.py:23`

#### 頁級 Top5 缺口
1. 獨立需求母集與來源台帳不存在，分母僅為已產生列數（SET-01）
2. 八類中僅market／rates進健康度，其餘六類無清單無取數（SET-04～09）
3. 軸②正確性、軸④分析完整度整軸無來源與公式（SET-13、SET-15）
4. 新鮮度無門檻、無發布節奏與休市日曆，且①③未掛載（SET-14）
5. 功能級降級L0～L4、取數及分析紀錄、通知偏好皆未實作（SET-27、SET-20、SET-21、SET-23）
### 9.6 🧠 OneBrain 證據母集（OB；列數 N=26）

| ID | 資料需求 | 來源→欄位 | 分母 | 取數方式／頻率 | 現行實作 | 權利 | L0–L4 | 缺口 | 類型／canonical（草稿，待核） |
|---|---|---|---|---|---|---|---|---|---|
| OB-01 | 證據 ledger（證據ID、來源、觀測／發布／取得日、正反證、權利、PIT） | 無來源（無 producer）→`AdmittedCard` 之 `support_refs` 自由 dict | 未定義 | 無（輸入由呼叫端注入） | `services/onebrain/evidence_input.py::AdmittedCard` | 無來源；PIT 僅 FRED vintage 有碼未實測（`repositories/macro/fred_vintage.py:74`）；research：權利 NV | 無 | ledger、證據ID、發布日、PIT 全無 | NV（未入 C1 映射草稿，類型未核） |
| OB-02 | 分域包（總經／市場／產業資產／標的／持有／反方風險） | 無來源→無欄位 | 未定義（六域） | 無 | 無；現僅三主題 `services/onebrain/evidence_input.py::LENS_RISK／LENS_CASHFLOW／LENS_TREND`、`services/onebrain/page_slice.py:11-12` | 無來源 | 不適用 | 六域分包未實作；三主題→六域對映待裁 | NV（未入 C1 映射草稿，類型未核） |
| OB-03 | 三主題視圖（風險防禦／現金流／趨勢觀察）共用同一獲准證據 | 無來源→`EvidenceBundle.by_lens`→`LensBrief`→`TopicView` | 3 | 無 | `services/onebrain/evidence_input.py::EvidenceBundle`；`ui_v3/viewmodels/ai_demo.py:59-84` | 無來源 | 無 | card→主題對應為示範暫定、非契約 | NV（未入 C1 映射草稿，類型未核） |
| OB-04 | Required／Optional／Excluded 證據母集（逐域） | 無來源→無欄位（核准欄位數＝0，`DEC-2026-11-11-04`） | 未定義（九域逐列審核；首批僅身份／NAV／績效） | 無 | 無程式實作；僅禁止鍵 `services/onebrain/evidence_input.py::_FORBIDDEN_EVIDENCE_KEYS` | 無來源 | 無 | 逐域 R／O／E 全待客戶 | O｜Required／Optional／Excluded 母集（OB 本體；SET-15 為其 D） |
| OB-05 | 證據權利閘 R2∧R3∧R4；私資料隔離 | `config/source_license.json:37`（R4 deferred）→`RightGrant{state,basis_ref,scope,synthetic,expired,revoked,inferred}` | 3 軸 | 無 | `services/onebrain/evidence_input.py::admit`、`:67-102` | R4 登記簿無實體；29 條單位中 23 tos_restricted／3 unknown（另 third_party_licensed、own_content、third_party_identifier_nv 各 1；見 SET-17） | 無（二元整卡拒收） | `admit()` 只驗宣告非 attestation；R4 欄不存在 | O｜規則（引用 SET-17 台帳，不併） |
| OB-06 | 反證／最大反證，不因 Token 省略 | 無來源→`contradiction_search`、`contradicting_evidence_refs` | 無（反證覆蓋無分母） | 無 | `services/onebrain/evidence_input.py::CONTRADICTION_STATES／brief_for_lens` | 無來源 | 無 | 最大反證／失效條件與窗內反面證據語意已答 c7579910103；搜尋窗、具體方法及正式 schema／producer 仍原 Gate；無生產者 | NV（未入 C1 映射草稿，類型未核） |
| OB-07 | 每結論追溯 ID／版本／日期／限制；來源／觀測／取得日投影 | 無來源→`EvidenceProvenance{ref_index,metric,source,as_of,fetched_at,missing,invalid}` | 每主題證據項數 | 無 | `services/onebrain/evidence_input.py::EvidenceProvenance／evidence_provenance／counter_evidence_provenance`；`ui_v3/pages/ai.py:57-95` | 無來源 | 無 | 無結論→證據ID對映、無規則版本／Rule ID | NV（未入 C1 映射草稿，類型未核） |
| OB-08 | 狀態碼 PARTIAL／NV／證據不足／拒收 | 不適用→`CARD_STATUSES`、`ExplainStatus`、`VIEW_STATES` | 無 | 無 | `services/onebrain/evidence_input.py::CARD_STATUSES／ExplainStatus`；`ui_v3/viewmodels/ai_demo.py:12-16` | 不適用 | 無（與 L0～L4 無對映） | 無「完整」狀態；PARTIAL／NV 與 partial／insufficient 未對映 | NV（未入 C1 映射草稿，類型未核） |
| OB-09 | 版本、規則版本、模型與輸出版本、有效期 | 無來源→`services/onebrain/evidence_input.py::FINGERPRINT_VERSION`（引常數名，不寫字面）、`REAL_VERSION="none"` | 不適用 | 無 | `services/onebrain/evidence_input.py::FINGERPRINT_VERSION`；`ui_v3/adapters/onebrain_bundle.py:26` | 無來源 | 無 | 規則／模型／輸出版本、有效期皆無 | NV（未入 C1 映射草稿，類型未核） |
| OB-10 | 分批／續接（PARTIAL／NV、已完成與未完成範圍、不靜默截斷） | 無來源→無欄位 | 未定義 | 無 | 無（BL-0581 待原 Gate） | 無來源 | 不適用 | 完全未實作；依賴 BL-0527 | NV（未入 C1 映射草稿，類型未核） |
| OB-11 | 分批／快取／增量（依版本指紋、身分隔離、失效明示） | 無來源→無欄位 | 不適用 | 無分析快取；僅 session 單筆 `SessionBundle` | `ui_v3/adapters/onebrain_bundle.py:30-37,68-77` | 無來源 | 無 | 無跨 session、TTL、身分鍵、增量 | NV（未入 C1 映射草稿，類型未核） |
| OB-12 | 統一跨域核對 | 無來源→無欄位 | 未定義 | 無 | 無；僅單卡 `_inconsistent` `services/onebrain/evidence_input.py::_inconsistent` | 無來源 | 無 | 跨域核對完全未實作 | NV（未入 C1 映射草稿，類型未核） |
| OB-13 | 差額記錄（舊判斷→新判斷→原因→版本→評估時點） | 無來源→無欄位 | 不適用 | 無 | 無（BL-0527 依 D2-G2 次序） | 無來源 | 無 | 完全未實作；schema 與存放待 D2／G2 | O｜差額記錄（與 MY-30 同面向併） |
| OB-14 | 觸發：自動／按需分開；新標的手動點擊；翻頁不自動呼叫 | 無來源→無 | 不適用 | 無觸發器；AI 全程關閉 | `ui_v3/adapters/onebrain_bundle.py:89-108`；`ui_v3/pages/onebrain_slot.py:17` | 無來源 | 不適用 | 無手動點擊控件；零呼叫屬無 caller 非 Gate | NV（未入 C1 映射草稿，類型未核） |
| OB-15 | 自動增量觸發（累積變動、候選百分比、每案每日一次） | 無來源→無欄位 | 不適用 | 無 | 無 | 無來源 | 不適用 | 全無；「有效分析基準」不存在 | NV（未入 C1 映射草稿，類型未核） |
| OB-16 | 成本／預算／配額；確定性風控不受 Token 限制 | 無來源→無欄位 | 不適用 | 無預算控制 | `services/onebrain/provider_types.py:7`；`services/onebrain/evidence_input.py::explain`；`docs/v2/75_onebrain_ai_architecture.md:269-303` | 無來源 | 無 | 預算／配額／token 用量完全未實作 | NV（未入 C1 映射草稿，類型未核） |
| OB-17 | 各頁白話輸出（八項）；頁底全寬單一槽 | 無來源→`TopicView{conclusion,evidence_notes,contradiction_text,data_gaps,n_cards,n_sources,window_hours,ai_status,provenance,counter_provenance}` | 不適用 | 無 | `ui_v3/pages/onebrain_slot.py:15-24`；`ui_v3/pages/ai.py:101-190` | 無來源 | 無 | r06 八項輸出無對應欄位；三頁槽各自實作 | O｜各頁白話輸出（MY-08 為 V） |
| OB-18 | 本人影響（持有證據），不捏造 | 無來源（私人持倉，原 Gate／HOLD 不變）→無 | 不適用 | 無 | 無；`ui_v3/viewmodels/settings_health_private_completeness.py:3-4` | 無來源 | 無 | 持有影響分析與 private caller 皆無 | NV（未入 C1 映射草稿，類型未核） |
| OB-19 | 跨頁同證據版本結論一致；正式風控優先 | 無來源→無 | 不適用 | 無 | 無守衛；`ui_v3/viewmodels/action_slot.py:31,55-59` | 無來源 | 不適用 | 僅「全靜態未啟用」的平凡一致 | O｜跨頁一致規則（MY-09 為 V） |
| OB-20 | AI 附帶文字衛生（禁行動／評等詞、不得生成數字） | 無來源→`_AI_TEXT_FORBIDDEN`、`_clean_ai_text` | 不適用 | 無 | `services/onebrain/evidence_input.py::_AI_TEXT_FORBIDDEN／_AI_TEXT_FORBIDDEN_EN／_evidence_numbers／_clean_ai_text` | 無來源 | 無 | 零件完整、無 caller | NV（未入 C1 映射草稿，類型未核） |
| OB-21 | 確定性證據支撐（半套證據可升警不可解除） | 內部（總經指標；FRED 多 tos_restricted，見 SET-09）→`EvidenceSupport{claim,rule,obtained,missing,sufficient,reason,detail}` | 28 指標計分權重表 | 無（純函式） | `shared/evidence_support.py:57-91`；`services/macro/evidence.py:46` | 內部；FRED tos_restricted；研究候選（分級候選≠授權；非法律意見；research §1.1／1.7）：FRED legal 禁快取儲存、商業須書面同意、禁訓練軟體＝tos_restricted 候選；逐序列 Citation 標示 NV | 無 | 限舊總經、未連 OneBrain 證據包 | O｜28 指標權重表＝OB 計分母集，非應有項，不與 SET-09 併 |
| OB-22 | 配置／持有證據 producer（分母、涵蓋、缺口） | 本人帳本 Google Sheet（私人；NV 未讀）→`AllocationEvidence`、`share_of_covered`、`covers_all_holdings` | 持倉數／分母事實（`DenominatorFacts`） | 呼叫端注入，無 I/O | `services/v2_domain/allocation_evidence.py:458-480`；`ui_v3/adapters/assets_source.py:439` | 私人帳本；名稱非核准詞彙 | 無 | 11 個 open gate；無轉 OneBrain 證據卡的轉換器（NV） | NV（未入 C1 映射草稿，類型未核） |
| OB-23 | 頁面投影（同證據→各頁，拒收零洩漏） | 無來源→`PageProjection` | 3 頁 | 無 | `services/onebrain/page_slice.py:11-12,156` | 無來源 | 不適用 | 頁集合與 r06 五頁不同；無 caller | NV（未入 C1 映射草稿，類型未核） |
| OB-24 | 行動欄位／System Action State（六行動詞） | 無來源→`ActionSlot{state,reason,source_ref}` | 6 詞 | 無 | `ui_v3/viewmodels/action_slot.py:31,35-63`；`ui_v3/pages/exp_lookup.py:268` | 無來源 | 無 | Risk Cap／Action State 未定義；規則待核 | NV（未入 C1 映射草稿，類型未核） |
| OB-25 | 舊 AI 白話總體檢（非 OneBrain 並行路徑） | LLM 金鑰（Gemini／Anthropic／OpenAI，env）→prompt 由 snapshot 字串組 | 不適用 | 按鈕觸發；`data_cache/ai_cache.json`，`_MAX_ENTRIES=50` | `ui/helpers/ai_summary.py:96-110`；`repositories/ai_cache.py:19,25`；`infra/llm.py:33,39` | 無 license 登記；NV | 無 | 第二套 AI 路徑，不經權利閘；停用／整併待 Gate（NV） | NV（未入 C1 映射草稿，類型未核） |
| OB-26 | 優雅降級（AI-off／失敗時確定性畫面照常） | 不適用→`ExplainStatus` | 不適用 | 無 | `services/onebrain/evidence_input.py::ExplainStatus／explain`；`ui_v3/pages/ai.py:7` | 不適用 | 無（與 L0～L4 無對映） | 無真 Provider，未經真失敗驗證（NV） | NV（未入 C1 映射草稿，類型未核） |

#### SSOT 重複（5 項）
1. OneBrain 槽 UI 兩份實作：`ui_v3/pages/onebrain_slot.py:15-24`、`ui_v3/pages/exp_lookup.py:267`
2. 三主題常數兩份：`services/onebrain/evidence_input.py::LENS_RISK／LENS_CASHFLOW／LENS_TREND`、`ui_v3/viewmodels/ai_demo.py:11`
3. 證據來源欄位常數兩份：`services/onebrain/evidence_input.py::PROVENANCE_FIELDS`、`ui_v3/viewmodels/ai_demo.py:20`
4. AI 呼叫路徑並行：OneBrain 核心 vs `infra/llm.py:39`、`ui/helpers/ai_summary.py`、`repositories/ai_cache.py:19`
5. 證據充足性三套判斷、狀態詞彙多套：`shared/evidence_support.py`、`services/onebrain/evidence_input.py::has_usable_support`、`services/v2_domain/allocation_evidence.py`；`ui_v3/viewmodels/settings_health.py:52-57`

#### 不一致
1. 「每案唯一核心」vs 兩套 AI 路徑並存（`ui/helpers/ai_summary.py:70-110`）
2. 六域分包 vs 僅三主題（`services/onebrain/evidence_input.py::LENS_RISK／LENS_CASHFLOW／LENS_TREND`）
3. 分析完整度 vs 程式無「完整」狀態（`services/onebrain/evidence_input.py::CARD_STATUSES`）
4. 手動點擊觸發 vs 槽為不可互動 note（`ui_v3/pages/onebrain_slot.py:17`）
5. docs/v2/75 指紋含 schema／prompt／policy 版本 vs 程式僅證據內容（`docs/v2/75_onebrain_ai_architecture.md:160`）
6. `ui_v3/pages/ai.py` 殘留 vs 🤖 已不在頁集（`ui_v3/shell/registry.py:8`）
7. 私人持倉母集不得作 OneBrain 母集，且無轉換器（`ui_v3/viewmodels/settings_health_private_completeness.py:3-4`）
8. 登記簿無 R4 欄 vs `admit()` 吃自帶 rights 宣告（`config/source_license.json:37`）

#### 頁級 Top5 缺口
1. 生產端缺位：全 repo 非測試無任何 `AdmittedCard` 建構、無 caller、無真 Provider
2. 證據 ledger／證據ID／PIT／版本（OB-01、OB-09）全無
3. 權利真值來源不存在：R4 登記簿無實體，`admit()` 非 attestation（OB-05）
4. 六域分包、R／O／E 母集、分批續接、差額記錄、跨域核對皆未實作（OB-02、04、10、12、13）
5. 舊 AI 路徑並行且不經權利閘，寫入 `data_cache/`（OB-25）；預算與手動觸發亦無（OB-14、16）
### 9.7 F5 八類→需求 ID 對照與正確性／新鮮度補述（GPT #1296 c7581269117 F4／F5／F6）

> **八類是分類不是分母**：`HEALTH_CATEGORY_KEYS`（market／rates／fund／nav／holdings／dividend／fx／macro_cycle；F5 amendment §1 第 4 點）只作歸類；本節列ID為需求／顯示／衍生盤點定位；正式分母僅由已核唯一原始必要需求身份集合導出。跨頁同一標的、級別、面向、觀測窗、頻率、必要欄及適用範圍只計一次；各頁/SET/OB以引用映射至同一需求，聚合/顯示/衍生不重複充當原始分母；未核身份或適用範圍列NV，正式分母未定。Phase 1A 現況僅覆蓋 market／rates，其餘六類逐類以獨立需求 ID 列示；多來源者在同一 ID 內去重（來源併列於「來源→欄位」欄）；無合法來源者列為缺口、**不縮分母、不觸發未核取數**。F5 amendment 只引用本表，不另列 ID。

| 類別 | 對應需求 ID（權威＝本節各頁表） | 備註 |
|---|---|---|
| market | MKT-01～11、MKT-26～29 | Phase 1A 覆蓋範圍僅其中已接線者；MKT-05～11 無來源＝缺口 |
| rates | MKT-12～16 | Phase 1A 覆蓋 |
| fx | MKT-17～19、EXP-13／24／25、HLD-12／13／30 | FX 閘門 `FX_OBS_DATE_RULE_VERIFIED=False`，不取數 |
| macro_cycle | MKT-20～25 | MKT-20／21 pending；MKT-22～25 無接線 |
| fund | EXP-01～10、EXP-26～30、HLD-02～09 | 級別／類型／風險／基準／費用無已接線來源（見各列） |
| nav | EXP-11／12／14～16、HLD-10／11／19～21 | 歷史 NAV 累積閘門關閉 |
| dividend | EXP-17～20、HLD-23～29 | 發放日／基準日／類型無欄位（見各列） |
| holdings | HLD-01、14、33～37、EXP-21～23 | NV：`holdings` 類是否含「基金底層持股」（EXP-21～23）或僅「本人持有」，F5 文字未定，待 C1／GPT 釐清；本表兩者並列 |

- **F5 正確性檢查（每項獨立、缺證不 PASS、與權利獨立）**：身分、日期、schema、單位、幣別、合理性、對帳。現況：只有 NAV 幣別閘（`shared/data_quality.py::nav_currency_verdict`）與部分 schema／日期守衛有程式；身分、單位、合理性、對帳無統一實作（合理範圍屬待 GPT 核，見 BL-0546）。未取得證據者一律「無法判定」，不得顯示通過。
- **新鮮度對照（候選，無核准門檻者維持「無法判定」）**：需對每來源補齊「發布周期／資料日／發布日／取得日／效期」。repo 內可佐證者僅：基金淨值 T+1～T+3 公布（`shared/signal_thresholds.py:117-121` 註解，MJ_FRESH 2／7 日）、FRED 日頻／月頻序列（頻率 spec 見 `services/macro/explain.py::INDICATOR_FREQ_MAP`；填補容許天數見 `shared/ffill_bounds.py::FREQ_TOLERANCE_DAYS`）、NDC 景氣指標無公布日欄（MKT-20／21 pending）；其餘發布周期、休市日曆＝NV。
- **OneBrain 准入（F6，與 P1 #1616 對齊）**：`approved`／`refused` 僅表示准入，不是應讀母集；需求身分與來源映射＝本節需求 ID；本次應分析合格證據母集（分母）由 67 §8.12 ④ 定義（67 §8.12 本文待 #1616（平台拒推 HOLD）落地，現行 main 無此節，合入及契約 Gate 後才生效；現況④無已核分母），不在此雙寫。

### 9.8 文件間不一致（本普查發現，未解凍前只登記）

- `docs/v2/49` §1 仍寫選股池有寫死預設 Sheet ID，程式已移除（`repositories/pool_repository.py:19-25`）。
- `docs/v2/53_nav_source_plan.md:37` 稱 exp 只有假資料入口，但 `ui_v2/exp/source.py` 存在。
- `ui_v3/viewmodels/exp_lookup.py:4` 寫「尚未掛載」，但 `ui_v3/shell/registry.py:62`、`ui_v3/app_preview.py:142,176` 已掛載。
- r06 將 LINE 定為 V1.1，舊站已有現役 LINE 週報／月報／追蹤清單推播且無去重或冷卻（MY）。
- 與凍結 SSOT `44` 的衝突（如 ui_v3 無 MKT-4～7、44 仍定義四塊；使用者設定在 UI 內唯讀 vs 44「存檔」條文）：**不改 44，待解凍**；登記 ID 由 C1 補。

### 9.9 本節的方法與未驗證範圍

- 方法：六組唯讀普查（各頁一組）→ 壓縮成上列表格；file:line 以 origin/main 990a1bba 快照用 grep／sed 核過，少數以 `~` 或區間標示者未逐行確認。
- 壓縮說明：持有頁（HLD）壓縮時部分 NV 附註被刪減（如 HLD-04 CHUBB(4) 同口徑、HLD-07 的 12:00 推定值），其判讀一律以「NV」處理；未壓縮原始盤點未入庫，如需追溯由後續普查重做。
- 未驗證（NV）：供應方條款原文、發布節奏與休市日曆、真實外部回應、`source_license.json` 之外的權利狀態、個人 session 的使用權。
- 未做：任何連網取數、任何來源開閘、L0～L4 實作、分母常數化（本節不新增分母常數；正式分母僅由已核唯一原始必要需求身份集合導出，未核身份或適用範圍列 NV、分母未定）。

### 9.10 O 列歷史覆蓋核對（B1 #1296 c7607710371；唯讀離線；基準 wt32 `5081f03a`；只記判定與證據指標）

- 口徑：PASS＝依 repo 取數參數／契約欄位可證（**不含來源實際回應長度，也不含預設隔離開關影響**）；FAIL＝repo 證據顯示覆蓋不足或欄缺；NV＝repo 內無證據；N-A＝非時序屬性。觀測窗參數≠不同需求實例，未合併。本節不計正式分母、不新增門檻；各來源實際回應長度一律 NV；`file:line` 以 B1 回讀確認的關鍵行為準，餘為其子代理讀取（列內自引未讀者列 NV）。
- 行號讀法：本節 `file:line` 為 B1 基準 `5081f03a` 之行號，相對 main 可能漂移（O1 核 2～18 行）；**以符號名為準**——`FX_OBS_DATE_RULE_VERIFIED`（`market_indicator.py`）、`NAV_HISTORY_PROVENANCE_VERIFIED`（`nav_dividend.py`）、`fetch_nav_history_long`（`nav_metrics.py`）、`fetch_div` 的 `out[:24]`（`nav_metrics.py`）、`RESTRICTED_SOURCES_ISOLATION`（`shared/restricted_sources.py`）、`CELL_FIELDS`（`exp_profile.py`）、`_FX_FFILL_LIMIT_DAYS`（`services/fund_service.py`）、`fetch_yf_close_with_error`（`market_view.py` 呼叫）；其餘行號僅供定位、以檢索字串核實。
- 覆蓋範圍：37 個 canonical 與 41 個未映射需求列的判定在 B1 原文；本節只落位下列 FAIL／條件式 PASS，其餘 NV／N-A 見該原文。

| 需求 ID | 判定 | 證據指標 |
|---|---|---|
| MKT-01／02（TAIEX／SPX 3M～3Y） | PASS（參數層） | `market_view.py:85,92,322-323`（5y）；`yf.py:80-83`；`periods.py:74-78` |
| MKT-03（VIX） | 路徑 A PASS；路徑 B 3Y **FAIL**、1Y PASS | A `market_view.py:87,321`（5y）；B `market_indicator.py:844`→`yf.py:45`（預設 2y；僅供 1Y 迷你線 `market_page.py:264-269`） |
| MKT-12／13（UST10Y／2Y） | PASS（參數層） | `market_view.py:94-95,328-336`（n=1500）；`fred.py:283-289`（desc＋limit，日曆長度隨缺值密度浮動，估算僅憑 `market_view.py:99-101` 註解） |
| MKT-14／15／16 | PASS（參數層；MKT-14 無 3Y 宣稱，3Y 不可用） | `market_indicator.py:153,172-191,852-854`（730d）；`fred_vintage.py:74,82-95` |
| MKT-17／18／HLD-13 | NV／HLD-13 **FAIL**（閘關） | `market_indicator.py:107`（`FX_OBS_DATE_RULE_VERIFIED=False`）、`:303-306,327` |
| EXP-12（C-NAV-HIST，5 年／成立至今） | **FAIL** | `fetch_nav_cache.py:176`（回溯 420d≈290 筆）、`:598`（保留 750≈3Y；5Y≈5×252=1260＞750）；`nav_history_store.py:76-80`（無幣別）；`nav_metrics.py:668` `fetch_nav_history_long` 無 production caller；`nav_dividend.py:101` `NAV_HISTORY_PROVENANCE_VERIFIED=False` |
| EXP-17／HLD-23（C-DIV-EVENT） | NV（舊路徑已關） | 舊 `nav_metrics.py:842` `out[:24]`（月配 5Y=60＞24）被 `nav_dividend.py:93,1294` 擋；A 鏈三解析器歷史長度未證 |
| HLD-26（本金類佔比） | **FAIL**（來源不給） | `nav_dividend.py:1236`（`div_kind` 恆 unknown）；`contract.py:113` |
| EXP-24（C-FX-SPOT） | PASS（窗與欄；入表受 `market_indicator.py:107` 閘限制） | `fx_and_main.py:217-231,291`（as_of 逾 5 天→None） |
| EXP-25（C-FX-HIST） | PASS（≤5y）；成立至今 **FAIL**；實際筆數 NV | `fund_service.py:1695`（range 5y）、`:1673,1704`（ffill limit 5） |
| EXP-07／08／09（類型／區域／風險；費用） | 欄 **FAIL** | L1 有值 `fund_orchestration.py:1628,1636-1637`；`exp_profile.py:66,69` CELL_FIELDS 無對應；`mgmt_fee_rate_pct` 恆 None `:573,651` |
| HLD-40／MY-11（C-PREF-RISK）、MY-27／SET-23（C-PREF-NOTIFY） | 必要欄 **FAIL**（無儲存鍵） | `ui_v2/set/spec.py:168-188`（18 鍵無風險／期限／通知偏好） |

缺口索引（B1 G1～G7）：G1 預設隔離 `RESTRICTED_SOURCES_ISOLATION`（`shared/restricted_sources.py:24-26,52-62`；`config/source_license.json:270-278`）使 Yahoo／FRED 取數回空（`yf.py:76-78`、`fred.py:271-274`、`fred_vintage.py:77-78`）——**預設環境下 MKT-01／02／03／12～16 上列 PASS 實得 0 點**（僅陳述執行路徑，權利判定留 G1）；G2 EXP-12 長歷史；G3 配息（舊 `fetch_div` 截 24 筆、契約無級別、`pay_date` 恆 None、`div_kind` 恆 unknown）；G4 FX 閘關與歷史匯率僅 5y；G5 市場頁 B 線僅回看 730d；G6 FRED 日頻「最新 n 筆」；G7 exp 欄位契約缺類型／風險／費用。
- 已知限制（#1435 c7572545233）：隔離預設開、未登記來源仍連時，同頁可能第一檔紅、第二檔灰（冷卻略過）；待 G1 逐主機登記（Q3，本人 Gate）後消除，不在文件層處置。

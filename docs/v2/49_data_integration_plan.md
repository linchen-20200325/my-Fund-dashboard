# 49｜ui_v2 五頁接真資料規劃

**量測日**：2026-09-26　**基底 SHA**：`16eb828`（開工時確認本地 main 與遠端 main 同為此 commit）　**性質**：規劃文件。

> ⛔ **本文件是規劃，不構成動工授權（`CLAUDE.md` §-1）。**
> 第 3 節的架構是**待裁示的提案**，不是既定結論；第 6 節列的客戶裁示題與總管自決題全部裁完之前，任何一頁都不得開工。
> 本文件本身不改任何 `.py`、不改 `docs/v2/44_fund_ui_ssot.md`（已凍結）。
> **與本文件同輪、唯一的另一處改動**：`tests/test_doc_counters.py` 的 `_MD_DOCS` 具名清單加了本文件一行，並把同檔兩處寫著「31 個 `.md`」的註解同步為 32（總管裁定屬測試與 CI 守衛範圍、由總管自決）。基線檔 `tests/doc_counters_baseline.json` 沒有動。

**讀法約定**

- 引用程式一律寫「路徑＋符號名」，不寫行號（行號每一輪都在漂）。
- 「`44`」指 `docs/v2/44_fund_ui_ssot.md`；「第四節八張表」指該檔第四節的 `holding`／`nav`／`dividend`／`policy`／`market_indicator`／`user_setting`／`fetch_log`／`fund_profile`。
- 「交接檔」指 `docs/handover_2026_09_24.md`。
- 凡是會被一條指令推翻的敘述，旁邊附指令；指令一律把 `16eb828` 寫進去，照跑可重現。
- 「缺口」＝ 在 `16eb828` 上找不到能直接填這一欄的既有實作。「缺口」不等於「做不到」，只表示要新寫東西或要客戶給規則。
- 本文件依交接檔 §12 的體例標示查證狀態：本組查過的寫查過，查不到的寫「查不到」，沒去查的寫「本組沒有查」。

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
| **Google Sheets**（持倉／保單） | 讀：`repositories/policy/v2.py::load_all_policies_v2`（v2 與 v1 分頁混合相容）、`repositories/policy/v2.py::load_all_policy_worksheets`（⚠️ 名字在 `v2.py` 裡，讀的卻是 **v1 欄位**：它經 `_records_to_policy_df` 對齊到 `repositories/policy/_helpers.py::ALL_COLS`，即 `fund_url`、`policy_tier` 那一套）、`repositories/policy/v1.py::load_policies`；連線：`repositories/policy/_helpers.py::get_gspread_client`、`get_gspread_client_from_oauth`；配額重試 `infra/gspread_retry.py::with_gspread_retry` | 服務帳戶 `google_service_account`，或使用者 OAuth（`[google_oauth]` 區段，讀取點 `ui/helpers/io/oauth_state.py`、流程 `infra/oauth.py`）；試算表 ID 為 `POLICY_SHEET_ID` secret 或使用者在畫面上填的 `policy_sheet_id`（細節見 4.1；ui_v2 讀哪一本見 6.2 T6（~~待客戶覆核~~ → 客戶已核准（2026-09-27））） | `load_all_policy_worksheets` 有 60 秒手動 TTL（`_LOAD_ALL_WS_CACHE`，`gspread.Client` 不可雜湊，故不走 `_ttl_cache`）；**`load_all_policies_v2` 本身沒有任何快取** | 即時（使用者手動維護） | 配額 429（`repositories/snapshot_repository.py` 的註解記載每使用者每分鐘 60 次讀取，本組沒有對 Google 官方文件查證）；**兩個讀取函式都在單一分頁讀失敗時 `except Exception: continue` 略過該分頁**，那一張保單的基金整批從結果裡消失，回傳值看不出來；`load_all_policy_worksheets` 還會把這個缺了分頁的結果快取 60 秒（見 4.3） |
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
| 2 | `fetch_fred` 的說明寫 `realtime_start` 約等於真實發布日 | 呼叫時沒有帶任何 vintage 參數；依 FRED 官方文件，未指定時 `realtime_start` 預設為**查詢當天**。本環境不發網路請求，本組沒有實測 | 若拿它填 `market_indicator.release_date`，可能把每一筆的公布日都寫成今天 —— 那是捏造，見 4.5。→ **2026-10-13 狀態更新**（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：本列在 `16eb828` 為真；`fetch_fred` 的呼叫參數至今未改（仍不帶 vintage 參數；本組讀 `224f233` 的 `repositories/macro/fred.py::fetch_fred`，`params` 只有 `series_id`、`api_key`、`file_type`、`sort_order`、`limit`）；#945（merge `2ced92b`）新增 L1 `repositories/macro/fred_vintage.py`（N-3），帶 `realtime_start`＝觀察起日、`realtime_end`＝`9999-12-31`、`output_type`＝`1` 取逐版次，`services/v2_tables/market_indicator.py` 的 FRED 三鍵改用它取首次公布日，不再用 `fetch_fred` 的 `realtime_start`。FRED 的實際回應本組未實測（`fred_vintage.py` 檔頭同樣自陳未以真實回應實測） |
| 3 | `_finmind_business_indicator` 說明列出 `leading`／`coincident`／`lagging` 三欄 | 實際只保留 `monitoring`、`monitoring_color`、`leading` 三欄，`coincident` 被丟掉（指令見下）；而且它是私有函式，公開的 `fetch_ndc_signal_history` 只交出對策信號分數 | `coincident_index` 在 L1 取回後就沒了；`leading_index` 雖有取回但沒有公開出口 |
| 4 | `shared/fred_series.py::FRED_LEI`（`USSLIND`） | 同檔註明已停更、僅作舊參照；`services/macro/us_indicators.py` 在 LEI 那一段註明**改用 CFNAI（`FRED_CFNAI`）作為替代**，並註明兩者數值意涵不同、門檻另訂 | 若「領先指標」要用美國版，現有可用的是 CFNAI，而它是「活動指數」，不是同一個指標，屬業務定義題（Q2） |
| 5 | 基金基本資料的幣別 | **預設值不一致**：`repositories/fund/sources.py` 的 `_src_fundclear_meta`、`_src_fundclear_div`、`_src_direct_moneydj_url`、`_src_tcb_meta`、`_src_tdcc_meta` 缺幣別時預設 **USD**；`repositories/fund/fund_orchestration.py` 內亦有「計價幣別」缺欄預設 USD 的寫法；**唯獨 `_src_allianzgi_meta` 預設 TWD** | 見下一列與 4.6。→ **2026-10-13 狀態更新**（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：本列在 `16eb828` 為真；#923（merge `4cd7bf8`，2026-10-10「幣別未知不等於 USD」）之後，本組讀 `224f233` 實查的六個函式（`_src_fundclear_meta`、`_src_fundclear_div`、`_src_direct_moneydj_url`、`_src_tcb_meta`、`_src_tdcc_meta`、`_src_allianzgi_meta`）缺幣別皆改為空字串；`repositories/fund/fund_orchestration.py:1510` 的「計價幣別」缺欄也已改為空字串。其他函式本組未逐一查。`_correct_currency` 仍在（見下一列） |
| 6 | `repositories/fund/fund_orchestration.py::_correct_currency`、`_ensure_currency` 依名稱修正幣別 | 它**只在目前值為空或 USD 時才動手**，依序用「名稱內的幣別字樣 → 選股池登記的幣別 → 名稱含台灣就推定 TWD」修正；目前值已是其他幣別（含 Allianz 預設出來的 TWD）時**原樣回傳** | 所以 Allianz 的 TWD 預設**修不到**；而修得到的那些，修出來的也是**推測值**。轉換層一律不得把預設或推測出來的幣別當成真值（見 2.7） |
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

### 2.1 ① 市場總覽（mkt）→ 指標清單

fixtures 只用 `market_indicator` 一張表（`ui_v2/mkt/fixtures.py::SIX_KEYS` 六鍵＋`EXTRA_KEY`）。

| 假資料欄位（`indicator_key`） | 卡 | 建議真實來源 | 現有 L1／L2 函式 | 狀態 |
|---|---|---|---|---|
| `vol_index` | MKT-1 | Yahoo `^VIX` | `repositories/macro/yf.py::fetch_yf_close` | 有 L1 |
| `credit_spread_pct` | MKT-1 | FRED `BAMLH0A0HYM2` | `fetch_fred` ＋ `FRED_HY_SPREAD` | 有 L1；~~公布日需帶 vintage 參數（技術題 T1）~~ → **2026-10-13 更正**（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：T1 已由 #945（merge `2ced92b`）實作，改經 `repositories/macro/fred_vintage.py` 以首次公布日寫列 |
| `leading_index` | MKT-2 | 待裁示（Q2） | 台灣：`_finmind_business_indicator`（私有，無公開出口）；美國：只有替代的 CFNAI | **缺口**：沒有公開出口、沒有公布日 |
| `coincident_index` | MKT-2 | 待裁示（Q2） | 台灣：該欄被 L1 丟掉；美國：無 | **缺口** |
| `policy_rate_pct` | MKT-3 | 待裁示（Q1） | 美國：`fetch_fred` ＋ `FRED_FED_FUNDS`（月頻）；台灣：無 | 美國有 L1、台灣為**缺口**（2026-10-13 狀態更新（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：美國 `FRED_FED_FUNDS` 已隨 #945 經 `fred_vintage.py` 接上 `policy_rate_pct`；依據：本組讀 `224f233` 的 `services/v2_tables/market_indicator.py`，該鍵的 `source` 為 `("FRED", FRED_FED_FUNDS)`，取數走 `fetch_fred_vintages_with_error`） |
| `fx_twd_per_usd` | MKT-3 | Yahoo `USDTWD=X` | `repositories/hot_money_repository.py::fetch_usdtwd_series` | 有 L1 |
| `term_spread_pct`（第七鍵） | MKT-5／6／7 | FRED `T10Y2Y` | `fetch_fred` ＋ `FRED_T10Y2Y` | 有 L1；公布日同 `credit_spread_pct`（2026-10-13 狀態更新（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：已隨 #945 經 `fred_vintage.py` 接上；依據：本組讀 `224f233` 的 `services/v2_tables/market_indicator.py`，該鍵的 `source` 為 `("FRED", FRED_T10Y2Y)`） |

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
→ 2026-10-13 狀態更新（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：客戶 2026-10-13 裁示 B 線沿用既有多來源淨值鏈，#946（merge `224f233`）起 hld、set 的淨值經 `services/v2_tables/nav_dividend.py::fetch_nav_chain_with_error` 走 A 鏈 `services.moneydj_fetcher.auto_fetch_moneydj`；A 鏈回的幣別一律不採用；累積表出處閘門 `NAV_HISTORY_PROVENANCE_VERIFIED` 關閉中，本次 build 不讀累積表。上段三條候選的敘述未改。
⚠️ `fetch_nav` 吃的是 MoneyDJ 的 `full_key`；Sheets 的 `fund_code` 能不能直接當 `full_key` 用，本組沒有查（`repositories/fund/sources.py::parse_moneydj_input`、`normalize_domestic_code` 是可能的轉換點）。

`dividend`：`fetch_div` 回 `{date, amount, source, fetched_at}`，`date` 是不是除息日本組沒有查頁面欄位語意；沒有 `pay_date`（可空，照填空）、沒有 `ccy`、沒有 `div_kind`（只能寫 `unknown`）。第一階段處置見 2.6。
→ 2026-10-13 狀態更新（有意識的更正，不是漏刪 · 2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示＋commit 756242a8）：上一句描述的 `fetch_div` 本身仍為真，但 **hld 的配息已不走 `fetch_div`**，改走 A 鏈同一次呼叫交出的 `dividends`（合庫 MoneyDJ → FundClear → 鉅亨，`services/v2_tables/nav_dividend.py::build_nav_dividend_tables`）；除息日與每單位配息兩欄的出處逐來源核對，證明不了列 pending、不寫。`pay_date` 照舊寫空值，`div_kind` 照舊寫 `unknown`。

`policy`：Sheets 只有保單分頁名（即 `policy_id`）；`policy_name`、`issuer`、`premium_paid_twd`、`fee_rate_pct`、`opened_on`、`status` 在 v2 欄位裡都沒有。（📌 2026-09-27 補註：上列漏了 `ccy`。v2 的 `currency` 是**每一列基金**的幣別，不是 `44` 4.4 `policy.ccy` 的保單計價幣別，不能拿來填；所以 v2 對 `policy` 實際缺 **7 欄**〔`policy_name`、`issuer`、`ccy`、`premium_paid_twd`、`fee_rate_pct`、`opened_on`、`status`〕。這是本輪之前就有的漏列，不是本輪造成的；原句不劃線，只補。）`DIRECT` 保留列可由轉換層依 `44` 4.4 固定產生。

📌 **2026-09-27 補註（客戶裁示 U9）**：`DIRECT` 列**暫不開放**。上句講的是「做得到」，不是「要做」（文件組解讀）；原句不劃線。第一階段轉換層**不產生** `DIRECT` 保留列（文件組解讀：客戶裁示是「暫不開放」，由此推得轉換層不產生）；Sheets 若已有 `DIRECT` 列，讀入但不計入配置——~~DIRECT 列照讀，但三欄（持有起始日、最後對帳時間〔欄名見 R1：最後核對日〕、類別）不寫入（第 9d 輪補，見 6.1 Q4 末尾 U9）~~ → DIRECT 列照讀，但 `issuer`、`ccy`、`opened_on`（保單欄）不寫入（規格組讀法，見 6.1 Q4 末尾 U9）（第 9e 輪更正，有意識的更正，不是漏刪；9d 的解讀錯誤源自總管派工單，已更正），見 6.1 Q4 末尾 U9——並顯示警告「DIRECT 列暫不支援，該筆不計入配置」（**客戶逐字核准**：此字串是客戶在 U9 裁示中逐字給出的）。「Sheets 已有 `DIRECT` 列」實務上是指兩種：名為 `DIRECT` 的保單分頁，或保單分頁中 `policy_id` 為 `DIRECT` 的持倉。**hld 頁如何顯示 `DIRECT` 未定**，登記為待辦（見第 8 節）。詳見 6.1 Q4 末尾。

`fund_profile`（本頁只用 `inception_on`）：`_src_allianzgi_meta` 與 `_src_fundclear_meta` 兩條解析路徑有 `inception_date`；其他來源本組沒有逐一查。⚠️ `fund_profile.dividend_policy` 是不可空欄，Q6 下裁示前 `fund_profile` 一列都寫不進去，本頁也就拿不到 `inception_on`（3.2）。

`user_setting`：鍵為 `hld_window_start`／`hld_window_end`／`hld_deviation_rules`，持久化見 2.7。

### 2.3 ③ 標的探索（exp）→ 基金資料

fixtures 以 `ui_v2/exp/fixtures.py::_universe` 程式生成 128 檔示意基金，另有 `nav`、`dividend`、`user_setting`，以及一份預先給定的 `div_ratio_pct` 示意值。

| 假資料欄位 | 建議真實來源 | 現有函式 | 狀態 |
|---|---|---|---|
| 基金母體（有哪些候選） | 待裁示（Q6 上半） | 候選：`repositories/pool_repository.py::list_pool`（使用者選股池）、`tdcc_search_fund`（境外基金關鍵字搜尋，吞例外）、`repositories/fundclear_offshore.py::list_funds`（逐機構） | **缺口**：沒有一個函式交出「全量母體＋完整基本資料」 |
| `fund_profile.fund_name`／`ccy` | MoneyDJ／各 `_src_*_meta` | `fetch_fund_multi_source` 回傳 dict 的 `fund_name`、`currency` | 有，但**幣別多半是預設值或推測值**（1.3 出入 5、6） |
| `fund_profile.inception_on` | 同上 | `inception_date`（`_src_allianzgi_meta`、`_src_fundclear_meta`） | 部分 |
| `fund_profile.dividend_policy`（`accum`／`dist`） | 無直接欄位 | 現有只有 `dividend_freq`（配息頻率文字） | **缺口**（Q6 下半） |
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
| `market_indicator.release_date`（日頻行情：VIX、USDTWD） | 行情序列只給交易日，沒有獨立的公布日 | 待裁示（Q3）：建議訂一條「日頻收盤行情的公布日＝觀測日」的來源規則 | 裁示前 MKT-1 的波動度、MKT-3 的匯率不寫列 |
| `market_indicator.release_date`（FRED：HY 利差、期限利差、政策利率） | 有，但要帶 vintage 參數才拿得到真的公布日（出入 2） | 技術題 T1，總管自決：實作 vintage 取數；做好之前不寫 | 做好之前那三鍵不寫列。→ **2026-10-13 狀態更新**（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：T1 已由 #945（merge `2ced92b`）實作 —— `credit_spread_pct`／`term_spread_pct`／`policy_rate_pct` 以首次公布日當 `release_date` 寫列，對不上公布日的觀測整筆不寫（`market_indicator.py::rows_from_fred_vintages`） |
| `market_indicator.release_date`（FinMind 景氣指標） | 無 | 待裁示（Q3） | MKT-2 兩鍵不寫列，卡片顯示來源缺 |
| `market_indicator.is_revised` | 現有 L1 只取最新版，不保存前一版 | 行情類：隨 Q3 的來源規則一起裁（行情不回溯修正）；FRED：技術題 T1，以 vintage 比對；其餘：取不到就不寫 | 依上。2026-10-13 狀態更新（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：FRED 部分已由 #945 實作，同一觀測期間第一個有值的版次 `is_revised` 為否，之後各修正版次另成一列且為真（`market_indicator.py::rows_from_fred_vintages`） |
| `holding.opened_on` | 保單分頁、`_持倉總覽` 皆無；`_Ledgers` 可推但可能是空的 | 待裁示（Q4） | 裁示前**每一列持倉都不寫** ⇒ alo、hld 兩頁的持倉表為空，只剩 `44` 已訂的「前往 Sheets 維護持倉」空狀態 |
| `holding.cost_orig_ccy` | 三處都只能推算，且來源欄是選填 | 待裁示（Q4） | 同上 |
| `holding.units_shares` | 保單分頁選填；`_Ledgers`、`_持倉總覽` 可推或有 | 待裁示（Q4） | 同上 |
| `holding.last_synced_at` | 只有 `_持倉總覽` 的更新時間，而 `_持倉總覽` **沒有讀取函式**；其他來源只能用讀取時間 | ~~待裁示（Q4）~~ → 已由 U5／R1 裁示（2026-09-27）：「什麼算一次對帳」是業務語意；裁示前不得以讀取時間冒充 | 即使 Q4 其他欄都補齊，這一欄沒裁之前**每一列持倉仍寫不進去**。📌 2026-09-27：客戶已裁示 R1＝B —— 由 `_持倉補充` 客戶手填的最後核對日，換成當日 12:00 台灣時間（當日 04:00Z）填入；時刻為推定值。原句不劃線，詳見 6.1 Q4 末尾 R1 |
| `holding.holding_id` | 無，可由 `policy_id`＋`fund_code` 組成 | 技術題 T2，總管自決（組法寫死、可重現） | 無 |
| `policy` 的 `policy_name`／`issuer`／`premium_paid_twd`／`opened_on`／`status`／`ccy` | 無 | 待裁示（Q4） | 除 `DIRECT` 外的保單列不寫；掛在那些保單下的持倉如何顯示，由 `logic.py` 既有規則決定，本組沒有逐一追。　📌 **2026-09-27 補註（客戶裁示 U9）**：「除 `DIRECT` 外」這半句與 U9 牴觸 —— `DIRECT` 列暫不開放，第一階段**也不寫** `DIRECT` 保留列（文件組解讀，同 2.2 補註）；Sheets 已有的 `DIRECT` 列讀入但不計入配置（~~DIRECT 列照讀，但三欄（持有起始日、最後對帳時間〔欄名見 R1：最後核對日〕、類別）不寫入；第 9d 輪補，見 6.1 Q4 末尾 U9~~ → DIRECT 列照讀，但 `issuer`、`ccy`、`opened_on`（保單欄）不寫入（規格組讀法，見 6.1 Q4 末尾 U9）（第 9e 輪更正，有意識的更正，不是漏刪；9d 的解讀錯誤源自總管派工單，已更正），見 6.1 Q4 末尾 U9），並顯示警告「DIRECT 列暫不支援，該筆不計入配置」（客戶逐字核准）。原句不劃線，理由同 2.2：它寫下時 U9 還沒裁；詳見 6.1 Q4 末尾 |
| `nav.ccy` | MoneyDJ 不給；FundClear 路徑有 `attrs["currency"]`；持倉列有使用者在 Sheets 手填的「幣別」 | 技術題 T3：收來源自報的幣別，或持倉列的使用者手填幣別（該欄語意就是這檔基金的計價幣別，與淨值幣別同義）；預設值、名稱推測值一律不收 | 兩者都沒有的基金，淨值不寫列 |
| `dividend.ccy` | `fetch_div` 不給；`_src_fundclear_div` 有這一欄，~~但缺值時預設 USD，轉換層分不出是來源自報還是預設~~ → **2026-10-13 更正**（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：舊句在 `16eb828` 為真；#923（merge `4cd7bf8`）起 `_src_fundclear_div` 缺值改填空字串（本組讀 `224f233` 的 `repositories/fund/sources.py`）。~~B 線配息走的 `fetch_div` 仍不給幣別，本列處置與後果欄未改~~ → **2026-10-13 狀態更新**（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示〔B 線配息沿用 A 鏈、幣別規則與淨值相同〕＋commit 756242a8）：B 線配息已改走 A 鏈同一次呼叫交出的 `dividends`（合庫 MoneyDJ → FundClear → 鉅亨，`services/v2_tables/nav_dividend.py::rows_from_chain_dividends`），不再走 `fetch_div`；合庫配息頁有幣別欄（以表頭第 7 格恰為「幣別」為準），FundClear 取自 `Currency` 欄（解析器也收小寫 `currency` 欄，兩者都算來源自報），鉅亨不回報幣別 | 技術題 T3：~~**只收來源自報的幣別，不沿用持倉列的幣別**（配息幣別可能與計價幣別不同）；分不出是不是預設值的，一律當成沒有~~ → **2026-10-13 改為**：來源**仍必須自報**幣別（沒宣告 → 不寫該列）；自報值（經 L1 `_normalize_declared_ccy` 精確對照中文名）與持倉手填意思相同才寫，**標籤用持倉手填值**；不同或認不出 → 該檔配息整檔不寫。同時逐來源核對除息日與每單位配息兩欄的出處（合庫看表頭文字、FundClear／鉅亨看 JSON 欄名），證明不了就列 pending、不寫。舊句的用意（配息幣別可能與計價幣別不同，不得拿持倉幣別冒充）仍然成立：持倉幣別只當標籤、而且只在來源自報值與它相同時才用 | ~~走 MoneyDJ 的基金，配息一列都寫不進去 ⇒ `HLD-3` 期間配息顯示資料未備（Q5 一併請客戶知悉）~~ → **2026-10-13 改為**：來源自報幣別與持倉相同、且除息日與金額欄出處核對通過的基金，配息照寫；其餘基金不寫。hld 目前只有表層級的「資料未備」畫法，故**只要有一檔持倉的配息不是「已確定」**（不寫、分辨不出不配息還是沒抓到、有丟列、或所選區間起點早於有配息列那幾檔的最舊除息日），整張配息表仍顯示資料未備；`div_kind` 恆為 `unknown`，`HLD-8` 本金類佔比恆為不適用（Q5）。不配息的認定要有「同一輪同一來源認得這個代碼」的證據，沒有就視為未定（GAP-DIV-NONE-EVIDENCE-1） |
| `nav.is_estimated` | 來源不給 | 技術題 T3：即時公布值寫否；**退回舊序列那一支（4.3）不得寫成一般即時值**，須另行標示或不寫 | — |
| `dividend.div_kind` | 無 | 寫 `unknown`（`44` 4.3 已定義此值） | `HLD-8` 的本金類佔比恆為不適用（Q5） |
| `fund_profile.dividend_policy` | 無 | 待裁示（Q6 下半） | 裁示前 `fund_profile` 整列不寫 ⇒ exp 候選清單為空；hld 的 `HLD-2` 也拿不到 `inception_on` |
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

## 3. 接的順序與接線架構（**待裁示的提案**）

> ⛔ 本節的每一個結論都**依附於 Q11（放寬舊樹檔案邊界）**。交接檔 §12 的常設規矩是「不碰舊 repo 的 `.py`」，而本節的方案 A 需要新建舊樹模組、也需要改到幾支既有 L1。Q11 裁示之前，本節只是提案。

### 3.1 各頁的量化比較（可驗證）

| 頁 | 用到的第四節表數 | 需要逐檔抓取的表 | 需要的憑證 | 欄位缺口（依第 2 節） | 讀寫使用者資料 |
|---|---|---|---|---|---|
| mkt | 2（`market_indicator`、`user_setting`） | 無 | `FRED_API_KEY`；`FINMIND_TOKEN` 可選 | `leading_index`（無公開出口、無公布日）、`coincident_index`、台灣政策利率、七鍵的 `release_date`／`is_revised` 規則 | 只有設定 |
| set | 5＋`spec` | 依賴其他頁 | 依已接上的來源而定 | `fetch_log` 整張表 | 設定、取數紀錄 |
| alo | 5 | `nav`（僅市值基準） | Sheets 服務帳戶或 OAuth | `holding` 的 `opened_on`、`cost_orig_ccy`、`units_shares`、`last_synced_at`；`policy` 六欄；非美元匯率 | 讀持倉 |
| hld | 6 | `nav`、`dividend` | 同上 | 同 alo，再加 `div_kind`、`nav.ccy`／`dividend.ccy`、`fund_profile.inception_on`（要先有 `dividend_policy`，Q6 下） | 讀持倉 |
| exp | 4 | `fund_profile`、`nav`、`dividend`（母體多少檔就抓多少次） | 視母體來源而定 | 母體定義、`dividend_policy`、`div_ratio_pct` 算式 | 視母體來源而定 |

表數的自驗方式：alo、hld、exp、set 看 `ui_v2/<頁>/fixtures.py::_dataset` 回傳 dict 裡的表名鍵；mkt 的 `ui_v2/mkt/fixtures.py::_dataset` 只帶 `rows`（即 `market_indicator`），`user_setting` 那一張是依 `44` MKT-4 的來源欄計入。

### 3.2 建議順序（依 2.6 重排）

| 順序 | 頁 | 開工前要先裁完的題 | 理由（可驗證） |
|---|---|---|---|
| 0 | 共通基礎 | Q11、Q10、Q13、T4 | 設定存檔後端、欄位契約、隔離守衛改版是四頁共用的前置；沒有存檔後端，任何一頁的「存檔」接上真資料後都會變成假存檔 |
| 1 | mkt（部分鍵） | Q1、Q2、Q3、T1 | 唯一不碰使用者持倉、不需要 Sheets 的一頁。**但它不能整頁一次接完**：依 2.6，七鍵裡只有日頻行情兩鍵在 Q3 裁完後就能寫列，FRED 三鍵要等 T1 的 vintage 取數，MKT-2 兩鍵要等 Q2、Q3。接上的鍵照出數、沒接上的照 `44` 顯示資料未備，頁面不會整頁被擋 |
| 2 | set（只診斷已接上的層） | Q12 | mkt 接上之後，`市場指標` 這一層就有真的取數可以診斷；其他三層誠實顯示無紀錄。放在 alo／hld 之前的理由：那兩頁要等 Q4，而 Q4 會改動客戶的 Sheets 結構，時程不在我方手上 |
| 3 | alo | Q4（含 `last_synced_at` 的對帳定義）、Q8；市值基準另需 Q9 | 依 2.6，Q4 裁示前每一列持倉都寫不進去，**整頁只剩空狀態**。`last_synced_at` 是最容易漏掉的一欄：它唯一的來源 `_持倉總覽` 沒有讀取函式，所以 Q4 必須連同「什麼算一次對帳」一起裁，否則其他欄補齊了仍然寫不進去（→ 已由 U5／R1 裁示（2026-09-27），見 6.1 Q4 末尾 R1）。Q4 裁完後，成本基準只需要 `cost_twd` 與 `bucket`，比 hld 少淨值序列與配息 |
| 4 | hld | Q4、Q5、Q6 下、T3 | 沿用 alo 的持倉轉換，再加淨值序列與配息。**Q6 下也是前提**：`HLD-2` 要用 `fund_profile.inception_on`，而 `fund_profile.dividend_policy` 是不可空欄，沒裁就一列 `fund_profile` 都寫不進去。`div_kind` 只讓 `HLD-8` 那一欄誠實顯示不適用；~~`dividend.ccy` 只收來源自報（2.6），走 MoneyDJ 的基金配息會顯示資料未備~~ → `dividend.ccy` 仍須來源自報，與持倉手填意思相同才寫、標籤用持倉手填（2.6）；通過核對的基金照寫，只要有一檔不是「已確定」，hld 整張配息表仍顯示資料未備；所選區間起點早於有配息列那幾檔的最舊除息日時同樣整張顯示資料未備，不配息的認定要有本輪同一來源認得這個代碼的證據（詳 §2.6）（有意識的更正，不是漏刪 · 2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示＋commit 756242a8） |
| 5 | exp | Q6、Q7 | 母體、配息方式、配息佔比算式三件未裁之前，`fund_profile` 一列都寫不進去 |

### 3.3 接線架構（寫給總管審；`CLAUDE.md` §8.1 六步）

**候選方案比較**

| 方案 | 做法 | 與 `CLAUDE.md` §8.2 的關係 | 與交接檔 §12「不碰舊 repo 的 `.py`」的關係 | 評估 |
|---|---|---|---|---|
| A：經 L2 新轉換層 | 新建一個 L2 模組，呼叫 L1、把結果轉成第四節表列；ui_v2 只經由每頁一個 `source.py` 碰到它 | 合規：L3 → L2 → L1 | **需要放寬**：新建舊樹模組，並需改到幾支既有 L1（見 Q11 清單） | 本組建議，待 Q11 |
| B：ui_v2 自建 adapter 直呼 L1 | adapter 放在 `ui_v2/` 底下，直接 import `repositories.*` | 違反「L3 不得直呼 L1」，需擴大 `EXCEPTIONS.md` 的 `EX-PASSTHRU-1` | 不新建舊樹檔，但錯誤出口與分頁吞例外的問題仍要改既有 L1 | 不建議 |
| C：沿用既有 L2 門面 | 呼叫 `services/fund_service.py::get_latest_vix` 之類 | 合規 | 不必改 | 不足：這類門面只回單一數值或 `None`，吞掉錯誤原文（1.4 丙類），也不給序列 |

既有先例，照實寫：`ui/views/page_02_health.py` 在模組頂端只 import `streamlit` 與 `ui.helpers` 系列，檔頭自陳「本檔禁 import `repositories/**`」；函式內另有延遲 import，對象含 `services.*`、`shared.signal_thresholds`、`ui.components.mutual_exclusion`、`ui.helpers.fund.checkup` 與 `ui.helpers.fund_grp_health.*`。**其中 `ui/helpers/fund_grp_health/ai.py` 內 import `repositories.news_repository`**，所以那一頁是「本檔不直接 import」，不是「整條呼叫鏈不經過 L1」。方案 A 若要比它嚴，隔離守衛就要看整條鏈，見 3.5。

**第 1 步｜單一職責**：把舊樹 L1 取回的資料，轉成 `44` 第四節表格形狀的列（附 `fetched_at` 與失敗原文），交給 ui_v2 各頁既有的 `logic.build_page_model`；轉換層不做任何判定、不算任何指標。

**第 2 步｜模組切分**（名稱皆為暫定）

| 模組 | 層 | 職責 |
|---|---|---|
| `services/v2_tables/`（新） | L2 | 每張表一個轉換函式；回傳 `{"rows": [...], "errors": {...}}`。本身不發請求、不碰檔案，只呼叫 L1 並轉形 |
| `services/v2_tables` 內的欄位契約 | L2 | 第四節八張表的欄名與不可空欄清單，出口前逐列檢查。**真相源是 `44`，不是這份契約**：契約是 `44` 的鏡像，另寫一條測試比照 `tests/ui_v2/test_set_logic.py` 對 `ui_v2/set/fixtures.py::SPEC_TABLES` 的做法，從 `44` 逐欄重抽比對，漂了就紅。L2 不得 import `ui_v2`（上行），所以不能直接共用 `SPEC_TABLES` |
| 設定與取數紀錄的讀寫（新） | L1 | `user_setting`、`fetch_log`（與 Q12 若裁定落地的 `market_indicator`）的持久化；形態比照 `EXCEPTIONS.md` 的 `EX-CRUD-1`，但 ui_v2 仍經 L2 呼叫 |
| Q4 那兩張 `_` 分頁的讀取（新） | L1 | 讀持倉補充與保單資料兩張分頁；Sheets 讀取的短期快取放在這一層（4.4） |
| `ui_v2/<頁>/source.py`（新，每頁一檔） | L3 | 組出該頁 `build_page_model` 需要的資料參數；接存檔與重新取數的後端。**只由 `app_<頁>_live.py` import，`page.py` 不 import 它**。真正的理由：`source.py` 經 `services.v2_tables` 會連到 `repositories.fund.*`，而 `repositories/fund/sources.py`、`fund_orchestration.py`、`nav_metrics.py` 都在模組頂端 `from bs4 import BeautifulSoup`；交接檔 §2 量測的驗收 venv（stvenv）沒有 `bs4`、也沒有 `pandera`，`page.py` 一旦 import 它，五支 `test_*_page.py` 在那個 venv 裡會在 import 階段就炸。（系統 lane 不受影響：五支 `test_*_page.py` 都有 `pytest.importorskip("streamlit")`，系統直譯器沒有 streamlit，整檔跳過。hld、exp 的字面守衛擋的是 `from services.` 這類字樣，`from . import source` 不會命中，所以那不是理由。）⚠️ 本組這一輪用的驗收 venv 有 `bs4`、`pandera`，與交接檔記載的 stvenv 不同，所以「會炸」是依交接檔推得，本組沒有在 stvenv 實跑 |
| `ui_v2/app_<頁>_live.py`（新，每頁一檔） | L3 | **正式入口**：import 本頁 `source`，把載入函式傳給 `page.render(...)`。既有的 `ui_v2/app_<頁>.py` **維持原樣，當示範入口**（fixtures ＋ `?scenario=`）—— `ACCEPTANCE.md` 與既有測試指向的就是它 |
| 既有 `logic.py`／`fixtures.py`／`theme.py` | L3 | `fixtures.py` 不動；`logic.py` **要動**（示意字樣寫在裡面，見 3.4）；`theme.py` 不動 |

**第 3 步｜資料流**

```
外部來源
  → L0 infra/proxy.py::fetch_url（退避 infra/source_backoff.py）
  → L1 repositories/...（既有快取；新的 Sheets 讀取在這一層加 60 秒手動快取）
  → L2 services/v2_tables/...（轉成第四節表列＋失敗原文＋fetched_at；~~不另疊快取，見 4.4~~ → ~~例外一處：exp_universe，見本圖下方註記~~ → 例外兩處（exp_universe、exp_nav；見第 8 節 (t)）（有意識的更正，不是漏刪 · 2026-10-14 · 決策者 AI 總管）；exp_universe 的內容見本圖下方註記）
  → L3 ui_v2/<頁>/source.py（組參數；不放快取，見 4.4）
  → ui_v2/<頁>/logic.py::build_page_model
  → ui_v2/<頁>/page.py 渲染
```

⚠️ **上圖 L2 那一行「不另疊快取」~~有一處有意識的偏離~~ → 有兩處有意識的偏離（exp_universe、exp_nav；見第 8 節 (t)）（有意識的更正，不是漏刪 · 2026-10-14 · 決策者 AI 總管），不是漏刪**（日期 2026-10-13；決策者：AI 總管；依據：標的探索正式模式第一批的稽核 L 回修）。下列各點講的是 exp_universe 那一處；exp_nav 的內容、理由、TTL 與撤銷條件在第 8 節 (t)。
- **偏離內容**：`services/v2_tables/exp_universe.py` 在 L2 快取選股池代碼（只快取成功結果，TTL 取 `shared.ttls.TTL_1HOUR`），失敗冷卻沿用 L1 的同一把冷卻鑰匙（`infra.gspread_retry`）；為此 L2 綁了 L1 的 ~~兩個內部細節 —— 私有函式 `repositories/pool_repository.py::_pool_backoff_ident` 與型別 `LocalJsonPoolStore`~~ → 一個私有函式 `repositories/pool_repository.py::_pool_backoff_ident`；另用公開型別 `LocalJsonPoolStore`（列在該檔 `__all__`）判斷「本機暫存檔不當母體」（2026-10-13 稽核 K 第三輪更正，有意識的更正，不是漏刪：舊句把公開型別也講成內部細節）。⚠️ L1 另有一份 30 分鐘的 `_cached_pool_map`（補淨值查表用），與本頁 1 小時的代碼快取各自過期，**兩邊可能短暫看到不同版本的選股池**。
- **理由**：標的探索每一次互動都會重跑載入，L1 `list_pool()` 本身沒有快取（`_cached_pool_map` 是另一支、回的是補淨值查表用的 map），不快取就每次重跑都打一次 Google Sheets、失敗也不退避；而本批的檔案邊界不動 L1。
- **撤銷條件**：日後有任務動到 L1 `repositories/pool_repository.py` 時，把「只快取成功的代碼讀取」與一支**公開**的冷卻鑰匙函式移回 L1，撤掉 L2 這份快取與對私有函式、具體型別的依賴，本註記同時劃線。
- **畫面交代**：`EXP-2` 說明行寫出選股池讀取時間（台北時間）與最長更新間隔；B 線目前沒有清除這份快取的入口，只能等過期或重啟程式。
- **舊表述的用意仍然成立**（快取集中在 L1，免得各層各疊一份、清不乾淨）；被權衡掉的是「本批不動 L1」這個邊界下，L1 沒有可用的快取。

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
| 5 | 情境機制 | `?scenario=`、各頁 `fixtures.ALL_SCENARIO_NAMES`／`SCENARIO_LABELS`（mkt 為 `all_datasets()` 的鍵），**畫面上印出「情境 …」標籤** | 正式入口移除；示範入口保留 | **是**：移除一段畫面上可見的文字。它是示範用的標籤、不在 `44` 裡，本組判為「回到 `44` 規格」，但依 §-1.5.4「分不清時從嚴」，列入草稿審 |
| 6 | 示意字樣 | mkt 頁首「資料為假資料（示意值）」；hld、exp 頁首各有一行假資料說明，且兩頁的 `ui_v2/hld/logic.py::hinted`、`ui_v2/exp/logic.py::hinted` 在數字後加「（示意）」；alo 的 `ui_v2/alo/logic.py::PAGE_HINT_NOTE`／`HINT_NOTE`、set 的同類說明行 | 正式入口不帶示意字樣；需要在 `logic.py` 加一個開關（`logic.py` 因此要動） | **是**：`ui_v2/hld/logic.py` 註明「草稿逐字要求：螢幕上每一個數字後面都帶（示意）」，拿掉等於改動已拍板草稿的文字，須出草稿等客戶拍板 |
| 7 | 新出現的文案 | 無 | 例如「來源冷卻中」「憑證已遮蔽」「舊資料」這類 `44` 沒有逐字訂的說明 | ~~**是**：新文案一律先出草稿~~ → 純 UX 措辭（不改資料語意、投資語意、公式、門檻、來源、寫入範圍）內部自決，不需逐句送客戶核准；仍受 `docs/DECISIONS.md` `DEC-2026-10-19-01` 第 2 項七條限制約束（有意識的政策變更，不是漏刪；日期 2026-10-19；決策者：客戶）。舊句的用意（文案不能由組內隨意擬定）仍然成立，改由那七條限制承接；被權衡掉的是「逐句客戶核准」 |

### 3.5 隔離守衛：現況與改法

**現況（本組逐檔讀過）**

| 頁 | 測試 | 掃哪些檔 | 怎麼掃 | 新增 `source.py` 會不會被掃到 |
|---|---|---|---|---|
| alo | `tests/ui_v2/test_alo_logic.py::test_六個檔都沒有import舊repo或網路或姊妹頁` | 寫死在 `_ALL_SOURCE_FILES` 的六個檔（`__init__.py`、`fixtures.py`、`logic.py`、`theme.py`、`page.py`、`app_alo.py`），並斷言清單長度 ＝ 6 | AST，換算絕對模組名後比對 `_OLD_ROOTS`、`_NET_ROOTS`、`_SISTER_PAGES` | **不會**：清單寫死，新檔不在裡面 |
| set | `tests/ui_v2/test_set_logic.py` 同名測試 | 同上（`app_set.py`） | 同上 | **不會** |
| hld | fast lane：`tests/ui_v2/test_hld_logic.py::test_logic零streamlit與零舊repo_import`、`test_fixtures零網路字表`；slow lane：`tests/ui_v2/test_hld_page.py::test_page沒有import舊repo模組也沒有網路字表`、`test_進入點沒有import舊repo模組` | fast lane：前者只掃 `logic.py`，後者掃 `logic.py`、`fixtures.py`、`theme.py`；slow lane：`page.py` 與 `app_hld.py` | 字面子字串比對（兩條 lane 相同）；slow lane 對 `page.py` 另擋網路套件字樣，對 `app_hld.py` 只擋舊樹前綴 | **不會** |
| exp | fast lane：`tests/ui_v2/test_exp_logic.py::test_logic與fixtures與theme都沒有import_streamlit或舊repo或網路`；slow lane：`tests/ui_v2/test_exp_page.py::test_page沒有import舊repo模組也沒有網路字表`、`test_進入點沒有import舊repo模組` | fast lane：`logic.py`、`fixtures.py`、`theme.py`；slow lane：`page.py` 與 `app_exp.py` | 字面子字串比對（兩條 lane 相同）；slow lane 對 `page.py` 另擋網路套件、`socket` 與姊妹頁字樣 | **不會** |
| mkt | fast lane：`tests/ui_v2/test_mkt_logic.py::test_logic與fixtures都沒有import_streamlit或舊repo模組`；slow lane：`tests/ui_v2/test_mkt_page.py::test_page沒有import舊repo模組` | 前者掃 `logic`／`fixtures`／`theme`；後者掃 `page.py` | 前者只擋 `import streamlit`／`import pandas`／`import numpy`（測試名寫「舊 repo 模組」但字表沒有）；後者以字面比對擋 `from ui.`、`from services.`、`from repositories.`、`from shared.`、`from infra.`、`import fund_fetcher` | **不會**；mkt 的 `logic`／`fixtures`／`theme` 在 fast lane 沒有舊樹 import 守衛，也沒有網路套件守衛 |

結論：五頁的守衛**各自不同、射程不一**，沒有一頁的守衛會自動把新增檔納入；hld、exp、mkt 三頁對 `page.py`（hld、exp 另含進入點）的 import 守衛只在 slow lane。

**改法（提案，本輪沒有改任何 ui_v2 測試）**

- **新增一支測試**（不改既有測試的斷言），放 fast lane：五頁一律用同一支 AST 掃描、fail-closed 的逐檔白名單；掃描母體取「`ui_v2/<頁>/` 底下全部 `.py` ＋ 該頁 `app_*.py`（含 `app_<頁>_live.py`）」，不用寫死的清單；每一檔只能 import 它白名單裡的模組，**不在白名單就紅**。
- 白名單的形狀：只有 `app_<頁>_live.py` 可以 import 本頁的 `source`；只有 `source.py` 可以 import `services.v2_tables`（逐模組列名，不開整個 `services`）；`app_<頁>_live.py` 與 `source.py` 不得 import `fixtures`；網路套件（`_NET_ROOTS` 那一組）在 ui_v2 內一律不在白名單上。⚠️ 這與第一輪稽核意見「只有 `page.py` 可以 import `source`」不同，理由見 3.3 的 `source.py` 那一列。
**這樣做之後，第 5 節第 9 條「不改既有 ui_v2 測試的斷言」能不能成立**（本組逐檔讀過引用點）：

- 既有測試以 `_APP` 指向 `ui_v2/app_<頁>.py`：五支 `test_*_page.py` 本組都看到了（mkt 在 `tests/ui_v2/test_mkt_page.py`、set 在 `tests/ui_v2/test_set_page.py`，兩支本輪回填確認）；`tests/ui_v2/test_hld_logic.py` 讀 `app_hld.py` 的 docstring 比對情境清單；`ACCEPTANCE.md` 列的啟動指令也是 `app_<頁>.py`。示範入口留在原檔名，這些引用不必改。
- alo、set 的 `_ALL_SOURCE_FILES` 寫死六個檔，新檔不在其中，清單長度 ＝ 6 的斷言照樣成立 —— 代價是新檔不在那兩支守衛的射程內，靠上面新增的那一支補。
- 成立的條件有五條，缺一不可：(1) `app_<頁>.py` 與它的 docstring 不動；(2) `page.render` 新增的載入參數是選填、預設行為與現在逐字相同；(3) `page.py` 不 import `source`，也不 import 任何在 import 時會連到 `repositories.fund.*` 的模組 —— 否則在缺 `bs4`／`pandera` 的驗收 venv 裡，五支 `test_*_page.py` 會在 import 階段失敗（理由見 3.3 的 `source.py` 那一列）；(4) `logic.py` 的示意字樣開關預設為開；(5) `page.py`、`logic.py`、`fixtures.py`、`theme.py` 與既有進入點裡**為正式模式新增的分支與字串**，不得寫進會被既有字面掃描命中的字樣 —— 這些檔在 alo 的禁詞掃描（`tests/ui_v2/test_alo_logic.py` 以 `_ALL_SOURCE_FILES` 為母體）、exp 的 `_QUOTE_SCAN_FILES`（`tests/ui_v2/test_exp_logic.py`）、hld 與 mkt 的 `_MY_FILES`（`tests/ui_v2/test_hld_logic.py`、`tests/ui_v2/test_mkt_logic.py`）射程內，新增文字一旦命中就是改了斷言的結果。
- 在這五條下，本組判斷第 9 條成立；這是讀程式碼推得的，本組沒有實際改一版去跑。
- 正式模式「真的不碰 fixtures」要有執行期證據，不能只靠 import 掃描：見 4.7 第 4 點。

- 另加一條「整條呼叫鏈」的守衛：`services/v2_tables` 只准 import `repositories.*`、`shared.*`、`infra.*` ~~與標準函式庫~~ → 、標準函式庫與 `pandas`，並納入既有 `tests/test_services_purity_contract.py` 的白名單體系。（2026-09-26 補 `pandas`；有意識的更正，不是漏刪；決策者：AI 總管。劃掉的寫法寫下時為真 —— 當時轉換層尚未實作；實作後需要以 `pandas` 處理 L1 回傳的序列與時間戳，`tests/test_services_purity_contract.py` 的白名單本來就含 `pandas`，`services/v2_tables/market_indicator.py` 檔頭已寫明。被權衡掉的是「只准標準函式庫」這個射程；`infra.*` 實際只准純度白名單列名的子模組，冷卻狀態因此改經下表 N-5 的 L1 檔讀取。）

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
- **連按「重新取數」會繞過退避**：3.4 第 4 項的兩個候選都會清掉 `infra/source_backoff.py` 的冷卻狀態（它以 `_BackoffRegistryProxy` 登記在 `_CACHE_REGISTRY` 裡），使用者連按幾次，就等於連續解除冷卻、連續打同一個已經在限流的來源。對策：來源在冷卻中時，「重新取數」按鈕停用，並以 `44` 5.3 既有的停用原因欄寫出「某來源冷卻中、還剩幾秒」；或讓「重新取數」只清資料快取、不清冷卻狀態（技術題 T5）。停用原因的文字是新文案，依 3.4 第 7 項先出草稿。
- **exp 逐檔抓取**：母體若是上百檔、逐檔呼叫 `fetch_nav` 與 `fetch_div`，一次載入就可能觸發 MoneyDJ 或代理的限流，接著整個 host 被冷卻，連帶讓 hld、alo 也拿不到淨值。**對策不能改變區塊內容**（`44` EXP-2 的「最近淨值」「近 12 個月配息佔淨值比」兩欄一定要有值或誠實的不適用），所以只能從**母體大小**下手，併入 Q6 上半。

### 4.3 失敗處理

- 乙類、丙類函式（1.4）是最大風險：頁面會把「抓失敗」誤判成「資料未備」，違反 `44` 對系統錯誤要顯示紅色與原文的要求。
- **分頁被略過**：`load_all_policies_v2` 與 `load_all_policy_worksheets` 的單一分頁失敗被 `continue` 略過，持倉**少一張保單而沒有任何提示** —— 這是會算錯配置比重的那一種失敗；`load_all_policy_worksheets` 還會把這個缺了分頁的結果快取 60 秒。接 alo 之前必須先讓它把失敗分頁名交出來（列入 Q11 的改動清單）。
- **看起來像成功的舊資料**：`fetch_nav` 即時網址全敗時退回 `cache/nav/<代碼>.json`，這份非空序列被 `_daily_cache` 當成成功結果快取到當日結束。它**辨識得出來**：`repositories/fund/sources.py::_src_cache_files` 在 `attrs` 放 `source`（`GitHubActions:cache/nav/<代碼>.json`）、`cache_updated_at`、`nav_quality`、`supports_annualized`，所以不必改 `fetch_nav`，L2 讀 `attrs` 就能判讀。⚠️ 兩個容易讀錯的地方：(a) `supports_annualized` 只反映筆數不足與序列稀疏（`shared/data_quality.py::assess_nav_cache_quality` 內以 `usable and not sparse` 算出），**與過期無關**；判斷過期要看 `nav_quality["stale"]`（最新資料點距今超過 `MJ_FRESH_DAYS_YELLOW`）。(b) 這一支的 `attrs["fetched_at"]` 是讀檔當下的時間，取得時間要看 `cache_updated_at`（2.8）。
- `services/fund_service.py` 的 `_RF_ANNUAL` 預設 4%：本規劃不走舊樹 L2 指標，不受影響；若日後有人改走 `calc_metrics`，要注意這個預設值。

### 4.4 快取中毒與快取放哪一層

- 既有 L1 多數已改為「只快取成功結果」，但有**照常快取失敗的已知支線**：`fetch_fred` 的 404、407、「回 200 沒有觀測」、「回 200 但 JSON 解析失敗」（30 分鐘）；`fetch_usdtwd_series` 上游拋例外那一支（10 分鐘）；`fetch_ndc_signal_history` 帶 `error` 的結果（15 分鐘，`EXCEPTIONS.md` 查不到登記）；`load_all_policy_worksheets` 缺分頁的結果（60 秒）。轉換層要把這些情形寫成不同的原文，並在 SET 頁可見。
- **快取放哪一層**：
  - 外部 HTTP 取數的快取**只放在 L1**（沿用既有 TTL）。L2 轉換層**不另疊一層**，否則會與 L1 的 TTL 失準，並把 L1 刻意不快取的失敗鎖住。（~~2026-10-13 有一處有意識的偏離~~ → 例外兩處（exp_universe、exp_nav；見第 8 節 (t)）（有意識的更正，不是漏刪 · 2026-10-14 · 決策者 AI 總管）。2026-10-13 那一處，不是漏刪：`services/v2_tables/exp_universe.py` 在 L2 快取選股池代碼 —— 只快取成功、讀取時間照實交出、失敗沿用 L1 冷卻鑰匙；L1 `list_pool()` 本身沒有快取，所以沒有 TTL 可失準、也沒有被刻意不快取的失敗會被鎖住。內容、理由與撤銷條件見第三節第 3 步資料流圖下方的註記；決策者：AI 總管。）
  - Sheets 讀取目前沒有可用的快取（`load_all_policies_v2` 無），而 4.2 的配額問題又必須解決：快取放在 **L1**，就加在 `load_all_policies_v2` 本身（6.3 E-1），比照 `repositories/policy/v2.py::load_all_policy_worksheets` 的 60 秒手動快取先例（`gspread.Client` 不可雜湊，所以用模組層 dict），但鍵要改成「登入者＋試算表 ID」，不能只用試算表 ID —— OAuth 模式下不同登入者的讀取權限不同；**只快取成功的結果，有任何一張分頁被略過就算失敗、不快取**；「存檔」或「重新取數」時清掉。⚠️ **不能拿 `load_all_policy_worksheets` 代替**：它雖然已有 60 秒快取，讀的卻是 v1 欄位（`_records_to_policy_df` ＋ `repositories/policy/_helpers.py::ALL_COLS`），v2 分頁的 `fund_code`、`units`、`avg_nav` 等欄不在其內。**不放 L3**：v3 `01` 規定 UI 層不得私自存放原始資料，而 `EX-UICACHE-1` 的射程只到 `ui/**` 的 `@st.cache_data`，ui_v2 不在其內。
- `fetched_at` 必須取自 L1 回傳，不能在 L2 用當下時間覆寫 —— 快取命中時覆寫會讓舊資料看起來是新的。例外見 2.8（`fetch_nav` 退回預存舊序列那一支改取 `cache_updated_at`）。

### 4.5 時區與 T+1

- `44` 規定時間欄存 UTC、日期欄不帶時間；`ui_v2/mkt/logic.py::STORAGE_TIMEZONE` 為 UTC。
- `_daily_cache` 以台灣日曆日為界；FundClear、TDCC、MoneyDJ 的日期是台灣時間；~~Yahoo 收盤是美東時間。~~
  → Yahoo 日線以**回應自報的交易所時區**（`meta.exchangeTimezoneName`）切日：匯率（`USDTWD=X` 等）為 `Europe/London`、~~時間戳＝倫敦當地 00:00~~ → 已收盤的日 K 時間戳＝倫敦當地 00:00（最後一根盤中值例外）（2026-10-14 合併修正輪更正，有意識的更正，不是漏刪；決策者：AI 總管，依稽核 N／M）；`^VIX` 為 `America/Chicago`、時間戳＝芝加哥當地 02:00。觀測日一律取該交易所時區的當地日期（見第 8 節 (i) 的 2026-10-13 更正）。（**有意識的政策變更，不是漏刪；日期 2026-10-13；決策者：客戶（觀測日以來源自報交易所時區為準）**。舊句的用意〔Yahoo 的日期不是台灣時間，不能與 `_daily_cache` 的台灣日曆日混用〕仍然成立；被推翻的是「美東時間」這個事實面 —— 依據：探測報告：分支 `probe/fx-obs-date-results` 的 `results/20261013T185433Z_run38450455092/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261013T185433Z_run38450455092_report.json.gz`）（GitHub Actions run `38450455092`，執行 SHA `2488ffa`）。）
- 淨值 T+1~T+3、週末假日無列是正常狀態（`44` `nav` 表「不補列」），轉換層不得補列。⚠️ `services/fund_service.py::get_fx_rate_by_date` 為了查表方便，會把匯率**逐日補值**（週末沿用前一交易日，該處自註為無未來資料）；若 Q9 裁定用它，那是查表用的中間結果，**不得**把補出來的日期寫成 `market_indicator` 的列。
  ⚠️ **已知、待另案（2026-10-14 登記，只登記、不改程式）**：`services/fund_service.py::get_fx_rate_by_date` 以 `str(idx)[:10]` 取時間戳的世界協調時間日期；倫敦夏令期間匯率日 K 時間戳落在世界協調時間前一天 23:00，照此可能前視一天（拿到的是下一個倫敦交易日的值）。⚠️ 這一條只有稽核 M 的機制推演，**沒有實測**；本分支（觀測日改交易所時區）不動該函式。
- **公布日**：若拿 FRED 預設回傳的 `realtime_start` 當 `release_date`，可能整批寫成查詢當天（1.3 出入 2）；FinMind 景氣指標沒有公布日欄位。處置見 2.6。→ 2026-10-13 狀態更新（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：FRED 那一半已由 #945 的 `repositories/macro/fred_vintage.py` 處理（見 1.3 出入 2）；FinMind 那一半未變。

### 4.6 單位陷阱（`CLAUDE.md` §4.1）

| 陷阱 | 本規劃的具體位置 |
|---|---|
| 百分比與小數 | `alo_target_weights` 用 0~1 比例；`div_cash_pct` 是 0~100；`credit_spread_pct` 以百分點顯示 |
| 原幣與新臺幣 | `cost_orig_ccy` 與 `cost_twd` 不可互換；非美元持倉沒有對應匯率鍵（Q9） |
| 匯率方向 | `fx_twd_per_usd` 是「新臺幣／美元」；FRED 的 `DEXUSEU` 是反向（美元／歐元），若日後補歐元匯率要注意 |
| 單位字面值不一致 | mkt fixtures 寫 `新臺幣／美元`、alo fixtures 寫 `TWD/USD`；轉換層只能輸出一個，以 mkt 的 MKT-3 宣告為準 |
| 預設幣別與推測幣別 | ~~多數 meta 路徑預設 USD、Allianz 預設 TWD、~~（2026-10-13 更正（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：#923 起這些缺值預設已改為空字串，見 1.3 出入 5 的狀態更新）`_correct_currency` 依名稱推測（1.3 出入 5、6）；**轉換層一律不收**，只收來源自報或使用者手填 |
| 沿用持倉幣別 | `nav.ccy` 可收持倉列的使用者手填幣別（該欄語意就是計價幣別）；~~**`dividend.ccy` 不沿用**，只收來源自報（配息幣別可能與計價幣別不同）~~ → `dividend.ccy` 仍**不得拿持倉幣別冒充**：來源必須自報；自報值與持倉手填意思相同時，標籤用持倉手填值，不同或認不出 → 該檔配息不寫（配息幣別可能與計價幣別不同，這個風險照舊由「不同就不寫」擋下）；覆蓋期間閘門與「不配息要有認得代碼的證據」兩條詳 §2.6（有意識的更正，不是漏刪 · 2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示＋commit 756242a8）。處置見 2.6 |
| 空白變 0 | `_norm_float`（`_Ledgers`）、`parse_invest_twd`（保單分頁） |
| 交易日與日曆日 | mkt 觀察窗是日曆日（`days_calendar`）；舊樹年化用 252 交易日 |

### 4.7 測試策略（CI 不打真網路）

- 現況：`tests/conftest.py` 沒有任何阻斷網路的機制（`git grep -c socket 16eb828 -- tests/conftest.py` → 無輸出；正控 `git grep -c socket 16eb828 -- tests/ui_v2/test_alo_logic.py` → 2 行命中）。CI 目前靠的是「測試沒有去呼叫」，不是「呼叫會被擋」。
- 建議分三層：
  1. **轉換層單元測試**：以錄好的 L1 回傳值（DataFrame、list、錯誤字串、退回舊序列那一支）當輸入，驗證輸出列符合第四節欄位契約、缺值列被略過並計數、錯誤原文照 Q13 的規則保留或遮蔽。
  2. **接縫測試**：`source.py` 的輸出丟進既有 `logic.build_page_model`，與 fixtures 走同一批判準。
  3. **網路阻斷**：新增的測試以 fixture 把對外連線換成立即失敗；**必須放行 loopback**（`127.0.0.1`、`localhost`），因為 `tests/ui_v2/_ui_v2_chromium.py::streamlit_server` 與瀏覽器測試要連本機起的 Streamlit 行程。
  4. **正式模式不碰 fixtures 的執行期測試**：把本頁的 `fixtures` 模組換成一個「任何屬性存取都拋錯」的替身，再以一個 stub 載入函式（回傳一份最小的合法資料）呼叫 `page.render(...)`；只要正式模式的任何一條路徑讀了 fixtures，測試就紅。這一條補的是 import 掃描抓不到的東西：`page.py` 本來就 import `fixtures`（示範模式要用），所以「有沒有 import」不能證明「正式模式有沒有呼叫」。需要 streamlit，歸 slow lane。
- 既有 `tests/ui_v2/test_*_logic.py` 與 `test_*_page.py` 繼續吃 fixtures。

### 4.8 部署形態

- `ACCEPTANCE.md` 記載五頁各以 `streamlit run ui_v2/app_<頁>.py` 啟動 —— 也就是**五個獨立行程**。1.2 列的快取、`infra/source_backoff.py` 的冷卻狀態、`load_all_policy_worksheets` 的手動快取，全部住在各行程的記憶體裡，**五頁之間不共享**：mkt 剛把 FRED 冷卻起來，alo 那個行程不知道，照打。
- 若日後改成單一 app 多頁，則共享快取，但 3.4 第 4 項的「重新取數」會連帶清掉同行程裡所有頁（含舊 `app.py`，若同行程）的快取。
- Streamlit Cloud 上 ui_v2 是否已經或將要部署、以什麼形態部署，**查不到**（repo 內除 `ACCEPTANCE.md` 與各進入點的說明外，沒有找到 ui_v2 的部署設定）。

### 4.9 失敗原文與金鑰外洩

- `infra/proxy.py::fetch_url` 印 log 時已把網址的查詢字串砍掉（該處自註：FRED `api_key`、FinMind `token` 都走 `params`），~~**但同一函式在其他錯誤分支直接印例外物件本身**~~，而 HTTP 套件的連線例外字串通常會帶完整的請求路徑與查詢字串 —— `api_key` 就在查詢字串裡。這一點依套件行為推論，本環境不發網路請求，本組沒有實測。→ **2026-10-13 更正**（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：劃線那半句在 `16eb828` 為真（後半句「連線例外字串通常會帶完整查詢字串」仍成立，未劃）；#945（merge `2ced92b`，該段在 `5a94b52`）起，`fetch_url` 印例外的三處（ProxyError、通用 except、降級直連失敗）改印 `infra/proxy.py::_exc_log(e)`，從 `?` 起砍掉查詢字串。⚠️ `_exc_log` 是啟發式遮罩（以 `_QUERY_IN_TEXT` 這條 regex 比對），只處理查詢字串；下一條的 407 帳密問題不在它的射程內，仍未查。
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
| 1 | **不碰舊 repo 的 `.py`**，直到 Q11 裁示；裁示後也只做 Q11 清單內點名的改動 | 交接檔 §12 客戶常設規矩 |
| 2 | 不改 `ui/tab*.py` 任何一個字 | 交接檔 §12；客戶派工 |
| 3 | 不關舊入口（`app.py` 與既有分頁照常運作），ui_v2 與舊樹並存 | 客戶派工 |
| 4 | 不改 `docs/v2/44_fund_ui_ssot.md`；遇新矛盾只登記 | 已凍結；交接檔 §11、§12 |
| 5 | 不刪任何被判定為沒人呼叫的元件，只在登記表上標 | `44` 第六節「不刪，只標」 |
| 6 | ui_v2 不寫入 `holding`／`policy`／`nav`／`dividend`；持倉仍在 Sheets 維護 | `44` 5.3、`G1†` |
| 7 | 不為任何輸入欄提供預設值或候選值 | `44` `G3†` |
| 8 | 不改動畫面版面、不增刪卡片或分頁；3.4 列為「是」的文案變更先出草稿 | `CLAUDE.md` §-1.5.4 草稿先行 |
| 9 | 不刪 fixtures，不改既有 ui_v2 測試的斷言；示範入口沿用既有 `app_<頁>.py` | 既有測試與示範模式依賴它們；成立的五個條件見 3.5 |
| 10 | 第一階段不新增任何外部資料源，只用 `16eb828` 上已有的 L1 取數函式 | `CLAUDE.md` §-1、§8.1 第 6 步；交接檔 §12「不准發明不存在的資料源」 |
| 11 | 不改既有 L1 函式的回傳型別；補錯誤出口以新增旁路輸出處理，逐支列入 Q11 | 避免牽動舊分頁的呼叫端 |
| 12 | 不改 Streamlit Cloud 的部署設定或 secrets | 屬客戶環境 |
| 13 | 不在 ui_v2 內輸出任何方向、排名或配置結論 | `44` 1.2 呈現層禁令 |
| 14 | 不 commit、不 push、不 merge | 交接檔 §12 |

---

## 6. 裁示題

### 6.1 需要客戶裁示的題

「建議」欄是總管建議方案與理由；客戶只需要回「同意」或改寫。

📌 **2026-09-26 客戶已逐題裁示**，結果寫在每一題最後一欄的末尾（附帶條件照抄在後面）。第 3 節的提案自此以裁示結果為準；**裁示不等於動工授權**（§-1），6.2 的 T1~T5 仍待總管自決。

| 代號 | 問題 | 為什麼要客戶裁 | 建議方案與理由 |
|---|---|---|---|
| Q1 | 市場總覽的「政策利率」看美國聯邦基金利率，還是台灣央行利率？ | 決定指標定義；台灣版目前沒有取數實作 | 我建議**美國聯邦基金利率**，理由：已有 L1（`FRED_FED_FUNDS`），不必新增資料源；台灣版要新寫取數，違反第 5 節第 10 條。　**裁示：客戶 2026-09-26 同意** |
| Q2 | 「領先指標」「同時指標」看台灣國發會，還是美國？ | 美國領先指標序列已停更、現有替代品 CFNAI 是不同的指標；台灣同時指標被 L1 丟掉 | 我建議**台灣國發會**，理由：兩個指標是同一套編製、同一個資料集（FinMind 已在取回），只差把被丟掉的欄位與私有函式開出來（列入 Q11）；改用 CFNAI 等於換掉指標定義。　**裁示：客戶 2026-09-26 同意** |
| Q3 | 三件事請一起同意或否決：(a) 日頻收盤行情（VIX、匯率）的公布日一律＝觀測日；(b) **日頻收盤行情的 `is_revised` 一律寫「否」**；(c) 來源不給公布日的月頻指標（國發會景氣指標），第一階段顯示「資料未備」 | `44` 規定公布日與 `is_revised` 不可空，跨期比較只能用公布日；這三條是資料語意規則 | 我建議**三條都同意**，理由：收盤行情在收盤當下即公開、事後不回溯修正，(a)(b) 不會捏造時點或版次；景氣指標若硬給一個固定延遲天數就是捏造公布日，寧可誠實顯示資料未備。FRED 的公布日與版次屬技術題 T1。　**裁示：客戶 2026-09-26 同意** |
| Q4 | 持倉的「持有起始日」「最後對帳時間」（**什麼算一次對帳**）怎麼補；「單位數」「原幣平均成本」能否在既有欄位補齊並改為必填；保單的名稱、發行單位、已繳保費、生效日、狀態、幣別怎麼補？ | 照 `44` 現行規定，缺任一不可空欄的持倉與保單整列不顯示 ⇒ alo、hld 兩頁只剩空狀態。⚠️ **兩個資料遺失風險，據實揭露**：(1) 新欄若加在既有保單分頁，`repositories/policy/v2.py::load_all_policies_v2` 讀取時只保留 `ALL_COLS_V2` 那 10 欄，新欄會被丟掉；而舊 App「保單管理」裡的「📦 立即全部寫入」按鈕（`ui/helpers/portfolio/policy_admin_section.py` 呼叫 `ui/helpers/cloud_io.py::dump_all_to_sheet`，v2 分頁走 `_dump_all_to_sheet_v2` → `write_policy_v2`）會先 `ws.clear` 整張分頁、再只寫回 10 欄 —— **新欄的資料按一次就被清掉，救不回來**。同檔的 `fix_and_shrink_v2_sheets` 也走 `write_policy_v2`，但本組在 `16eb828` 上只找到測試在呼叫它。`ui/helpers/v2_editor.py` 自 v19.451 起是唯讀顯示，不寫回。(2) `_dump_all_to_sheet_v2` 寫回 `units`、`avg_nav` 時，**以舊 App 行程內的 T7 帳本部位為準、保單資料為後備**，所以客戶在 Sheets 手填的單位數與平均成本，也可能被那一次寫入蓋掉 | 我建議：**(a) 單位數、原幣平均成本 → 填在既有的 `units`（持有單位數）、`avg_nav`（平均買入單位成本）兩欄，並改為必填**。本組查過語意：`repositories/policy/v2.py::compute_units` 的算式是 `units = invest_twd / (avg_nav × avg_fx)`，同檔 `avg_nav_with_div_from_cumul_div_twd` 註明單位是 local currency per unit，所以 `avg_nav` 就是原幣平均買入單位成本，`cost_orig_ccy` ＝ `units` × `avg_nav`。**權威只有一個**：`cost_twd` 取 `invest_twd`、`units_shares` 取 `units`、`cost_orig_ccy` 由 `units` × `avg_nav` 算出，不另存一欄，也不用 `avg_fx` 反推任何一欄；`units` 或 `avg_nav` 為 0 或空白（`_normalize_float` 會把空白讀成 0.0）一律當成沒填。~~**(b) 持有起始日、最後對帳時間 → 另開一張 `_持倉補充` 分頁，只放這兩欄**~~ → **(b) 持有起始日、最後對帳時間、類別（`bucket`，見 Q8）→ 另開一張 `_持倉補充` 分頁，放這三欄**（欄名見 R1（最後核對日））（**2026-09-27 更正，有意識的更正，不是漏刪**；決策者：客戶；依據：客戶 2026-09-27 裁示 U1；見本題末尾），以「保單編號＋基金代號」為鍵；以 `_` 開頭的分頁會被三個保單讀取函式跳過、`dump_all_to_sheet` 的 v2 路徑也不寫它。**(c) 保單六欄 → 另開 `_保單資料` 分頁**（📌 2026-09-27 補註：實際為 **7 欄** ＝ 上列 6 欄資料＋「保單編號」主鍵（拆法為文件組解讀）；客戶已知悉〔U3〕。不含 `fee_rate_pct`〔U4〕。「六欄」指資料欄數，不含主鍵，原句不改）。**(d) 請客戶同意：以 Sheets 為權威，補填之後不再使用舊 App 的「📦 立即全部寫入」**，否則 (a) 的兩欄可能被舊 App 的 T7 帳本值蓋掉。理由：10 欄裡本來就有的東西不另開欄，避免同一件事有兩個真相源（`CLAUDE.md` §2.1）；只有 10 欄裡真的沒有的兩欄才放到清除動作碰不到的分頁。　**裁示：客戶 2026-09-26 同意**；附帶條件：`_持倉補充`、`_保單資料` 兩張分頁由客戶自己開。　📌 **2026-09-27 客戶再裁示（U1、U2、U3、U9；有意識的更正，不是漏刪；決策者：客戶）**：**U1**｜`_持倉補充` 由兩欄改為三欄：持有起始日、最後對帳時間、類別（`bucket`）；(b) 原句已劃線保留於上。舊寫法「只放這兩欄」的理由仍然成立 —— 只有 `ALL_COLS_V2` 那 10 欄裡真的沒有的欄，才放到 `ws.clear` 碰不到的分頁；當時「類別」屬 Q8、放在哪裡尚未定，所以 Q4 只列兩欄。新寫法的理由：「類別」同樣不在那 10 欄裡（10 欄裡的 `tier` 是級別，Q8 已裁示不沿用），加在既有保單分頁一樣會被讀取丟掉、被「📦 立即全部寫入」清掉；而它的鍵同樣是「保單編號＋基金代號」，與另兩欄同一張分頁最省（⚠️ 這段理由是文件組依本題既有論證補寫，客戶裁示本身只給結論）。**U2**｜`_持倉補充`、`_保單資料` 兩張分頁都開在**保單那一本試算表**，不另開試算表；讀哪一本試算表見 6.2 T6（~~待客戶覆核~~ → 客戶已核准（2026-09-27））。 ~~→ **兩張 `_` 分頁必須與持倉同在 `POLICY_SHEET_ID` 那一本**（**2026-09-27 第二次更正，有意識的更正，不是漏刪**；決策者：AI 總管；依據：複驗指出原句是套套邏輯 ——「保單那一本」沒有說是哪一本，等於用自己定義自己。原句的用意〔兩張分頁不另開一本〕仍然成立，改寫後保留；被權衡掉的是它不可驗證的指代）；~~（**2026-09-27 第三次更正：上一輪誤把客戶原文當作套套邏輯句劃掉，決策者 AI 總管；錯在總管派工單**。有意識的更正，不是漏刪。上一輪劃掉的是客戶 U2 裁示原文，本輪恢復為現行文字；上一輪加的劃線與更正說明以刪除線保留。上一輪那句新句「兩張 `_` 分頁必須與持倉同在 `POLICY_SHEET_ID` 那一本」也一併劃掉：它的用意〔把「保單那一本」指到可驗證的一本〕成立，被權衡掉的是它把尚待客戶覆核的 T6 寫成了定論。）；~~上文「以 `_` 開頭的分頁會被三個保單讀取函式跳過」就是以同一本為前提。~~ → 兩張 `_` 分頁要與持倉同在 T6 所定的那一本（T6 ~~待客戶覆核~~ → 客戶已核准（2026-09-27））（**2026-09-27 第三次更正，有意識的更正，不是漏刪**；決策者：AI 總管。這一句才是套套邏輯：它拿「同一本」當前提去證明「同一本」。原句的用意〔依據是 U2 要求同一本；放在同一本時，才需要靠 `_` 前綴讓讀取函式跳過、不被清掉〕仍然成立，改寫後保留；被權衡掉的是它循環的說法。）。~~（即 `load_all_policies_v2` 讀的那一本）~~（**2026-09-27 更正，有意識的更正，不是漏刪**；決策者：AI 總管；依據：稽核指出。舊寫法想把「保單那一本」指到一個具體來源，用意成立；被推翻的是事實面 —— `load_all_policies_v2` 的 `sheet_id` 是參數，不固定是哪一本。）~~**事實**：舊 App 讀 session 的 `policy_sheet_id`（使用者選的那本；session 沒有時才補 secret `POLICY_SHEET_ID`，見 `ui/helpers/io/oauth_state.py::_sheet_id_secret` 與 `tests/test_tab3_sa_client_preference.py`）；排程腳本 `scripts/weekly_nav_backfill.py`、`scripts/weekly_switch_notify.py` 讀 `POLICY_SHEET_ID`，未設定時退回 `macro_weights_sheet_id`（另 `scripts/fetch_nav_cache.py` 是退回 `SHEET_ID`）；所以兩者**可能不是同一本**。**總管裁定（2026-09-27，技術裁定，不是客戶裁示；客戶的裁示只寫「保單那一本」）**：兩張 `_` 分頁的 L1 一律讀 secret `POLICY_SHEET_ID`，**沒有預設值、不退回其他本**，未設定就明確報錯（`CLAUDE.md` §1 fail loud）。~~（**2026-09-27 第二次更正，有意識的更正，不是漏刪**；決策者：AI 總管；依據：複驗組 B-3。舊段的用意〔兩張 `_` 分頁只認 secret、fail loud〕仍然成立；被權衡掉的有兩點：(1) 射程太窄 —— 只管兩張 `_` 分頁，持倉本身〔保單分頁 10 欄〕若照舊 App 讀 session 的 `policy_sheet_id`，兩邊仍可能不是同一本；(2) 這是總管的技術裁定，不是客戶裁示題，不該放在 Q4。）→ **讀哪一本試算表：見 6.2 T6**（~~待客戶覆核~~ → 客戶已核准（2026-09-27））。**U3**｜`_保單資料` 實際 7 欄（6 欄資料＋保單編號主鍵；這個拆法是文件組解讀，客戶已知悉的是「7 欄」），見 (c) 補註。**U4**｜本輪 `_保單資料` **不放** `fee_rate_pct`（`44` 定為可空），畫面顯示 `⬜`（客戶 2026-09-27 裁示）。**U9**｜`DIRECT`（直接持有）列**暫不開放**：若 Sheets 已有 `policy_id` 為 `DIRECT` 的列，照常讀入但**不計入配置**——~~DIRECT 列照讀，但三欄（持有起始日、最後對帳時間〔欄名見 R1：最後核對日〕、類別）不寫入（第 9d 輪補。出處：交接本（分支 `docs/handover-latest`）第 5 節「已裁示（2026-09-27）」U9 原文「程式照樣讀入，但這三欄不寫入」；U9 原文只寫「這三欄」、沒有列欄名，三欄所指取自同一份交接本「已裁示（前一輪的 5-1～5-3）」(1)「該分頁變成三欄：持有起始日、最後對帳時間、類別」，此對應為文件組解讀；欄名照交接本原文寫「最後對帳時間」，R1 已定為「最後核對日」）~~ → DIRECT 列照讀，但 `issuer`、`ccy`、`opened_on`（保單欄）不寫入（出處：交接本（分支 `docs/handover-latest` @ `fce9176`（保存於 main：`docs/evidence/branch_archive/docs-handover-latest/fce9176_handover_2026_09_26_latest.md`））第 5 節「已裁示（2026-09-27）」U9 原文「程式照樣讀入，但這三欄不寫入」。「這三欄」＝ `44` 4.4 沒有給 `DIRECT` 值的 `issuer`、`ccy`、`opened_on`：U9 回答的題目是「`DIRECT` 列的 `issuer`、`ccy`、`opened_on` 在 `44` 沒有給值」〔題目原文在總管工作區草稿規格，repo 內無法查證〕，而 `44` 4.4 的 `DIRECT` 保留列只給 `policy_name`、`premium_paid_twd`、`status` 三欄的值。此對應為規格組讀法，非客戶原話。）（第 9e 輪更正，有意識的更正，不是漏刪；9d 的解讀錯誤源自總管派工單，已更正）——並顯示警告「DIRECT 列暫不支援，該筆不計入配置」（客戶逐字核准）；讀入後不得靜默丟棄，也不得靜默計入（`CLAUDE.md` §1）。⚠️ 這與 2.2 末段「`DIRECT` 保留列可由轉換層依 `44` 4.4 固定產生」及 `44` 的 `DIRECT` 保留列規定不同步，見 2.2 該處補註；`44` 已凍結，本文件不改它，已登記為 `44` 下次解凍的待辦（第 8 節）。**R1**｜~~`_持倉補充` 的「最後對帳時間」一欄，客戶手填的是**日期**（最後核對日），不含時刻。換算規則：該日 **12:00 台灣時間**（UTC+8）換成世界協調時間，即**當日 04:00Z**，填入 `44` 的 `holding.last_synced_at`。~~ → `_持倉補充` 的 D 欄標頭為「**最後核對日**」（格式 `YYYY-MM-DD`，客戶手填），讀取時換算為當日 **12:00 台灣時間＝當日 04:00Z**，寫入 `44` 的 `holding.last_synced_at`（換算規則的依據：客戶 2026-09-27 裁示 R1＝B）。依 R1＝B，欄名由「最後對帳時間」定為「最後核對日」；決策者總管，依客戶 R1 裁示推導，客戶可推翻（U1 的「最後對帳時間」是客戶當時原話，不劃線、不改）。（第 9b 輪更正，有意識的更正，不是漏刪。舊句的換算規則仍然成立，只是沿用了 U1 的欄名；被推翻的是欄名：~~定稿規格寫明採 (A)(B)(C)(E) 時 D 欄標頭用「最後核對日」、只有採 (D) 才改回「最後對帳時間」~~ → 規格原標**暫定**「最後核對日」並註明需一併確認；總管依 R1＝B 定案 ~~（規格目前不在 repo 內（總管工作區草稿），可查的出處是交接本（分支 `docs/handover-latest`）第 5 節「已裁示（2026-09-27）」）~~ → （出處分開寫：R1＝B 與 U5 → 交接本（分支 `docs/handover-latest` @ `fce9176`）第 5 節「已裁示（2026-09-27）」；總管依 R1＝B 定欄名 → 同一交接本第 2 節「進行中」:63；「暫定、需一併確認」→ 只存在於總管工作區草稿規格，repo 內無法查證。第 9e 輪更正：9c 把三件事的出處都寫成第 5 節，但第 5 節只載 R1＝B 與 U5）（第 9c 輪更正：舊寫法把「暫定、需一併確認」引成了「寫明」，是誤引）；客戶選 B；且 U5 客戶原話是「你手填的核對日」（U5 出處：交接本（分支 `docs/handover-latest` @ `fce9176`）第 5 節「已裁示（2026-09-27）」，49 內沒有 U5）。） ~~依據：客戶 2026-09-27 裁示 R1＝B。~~（第 9c 輪：移到換算規則那句之後，免得讀成欄名也是客戶定的）⚠️ **時刻為推定值**：12:00 不是客戶實際核對的時刻，只是把日期換成 `44` 要求的時間型別時取的固定時刻；畫面若顯示到時分，須能看出是推定（文件組推導，非客戶裁示）。ACCEPTANCE 待補「時刻為推定」一條，另案處理（見第 8 節 (l)）。 |
| Q5 | 配息的收益／本金類別沒有來源，`HLD-8` 會一直顯示不適用，可以接受嗎？ | 業務語意；補來源需要新的外部資料 | 我建議**接受**，理由：`44` 4.3 已定義 `unknown` 與它的畫面；補來源違反第 5 節第 10 條。另請客戶知悉：~~依 2.6，`dividend.ccy` 只收來源自報，走 MoneyDJ 的基金配息會整列不寫，`HLD-3` 期間配息會顯示資料未備。~~ → 依 2.6，`dividend.ccy` 仍須來源自報；來源自報與持倉相同、除息日與金額欄出處核對通過的基金照寫，其餘不寫；只要有一檔不是「已確定」（含所選區間起點早於有配息列那幾檔的最舊除息日、或不配息卻沒有認得代碼的證據，詳 §2.6），`HLD-3` 期間配息整張顯示資料未備（有意識的更正，不是漏刪 · 2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示＋commit 756242a8）。⚠️ 客戶 2026-09-26「同意」時知悉的是**被劃線的那一句**（走 MoneyDJ 的基金配息整列不寫）；本更正只更新事實，未重新請客戶知悉，裁示一字未動。　**裁示：客戶 2026-09-26 同意** |
| Q6 上 | 標的探索的基金母體是哪一群？ | 決定整頁的範圍、抓取成本與限流風險（4.2） | 我建議**用選股池**（`list_pool`），理由：量小、是使用者自己維護的名單、已有 Sheets 後端；集保搜尋是關鍵字查詢，不是母體，且會吞例外。　**裁示：客戶 2026-09-26 同意** |
| Q6 下 | 「累積／配息」怎麼從配息頻率文字判定？ | 業務規則 | 我建議**訂一張寫死的對照表，只收對照表裡有的頻率字樣，對不上的整列不寫**，理由：不猜；對照表可由客戶逐項確認。　**裁示：客戶 2026-09-26 同意**；附帶條件：對照表要讓客戶逐項確認 —— 已確認，見本節表下「配息頻率對照表（客戶 2026-09-26 定案）」 |
| Q7 | 「近 12 個月配息佔淨值比」的算式 | `44` 只給欄名 | 我建議**分子＝除息日落在最新淨值日往前 12 個月內的每單位配息合計（含類別未知者）；分母＝最新一筆淨值；配息幣別與淨值幣別不同時顯示不適用**，理由：只用本頁已有的兩張表、不需要匯率、不捏造換算；並提醒 `fetch_div` 同日只留一筆、最多 24 筆。　**裁示：客戶 2026-09-26 同意** |
| Q8 | 資產配置的「類別」沿用 Sheets 的「級別」（核心／衛星），還是另開一欄讓使用者自訂名稱？ | `44` 的類別是使用者自訂 | 我建議 ~~**另開一欄**~~ → **在 Q4 的 `_持倉補充` 分頁開「類別」一欄**（與持有起始日、最後對帳時間〔欄名見 R1（最後核對日）〕合為三欄；**2026-09-27 更正，有意識的更正，不是漏刪**；決策者：客戶；依據：客戶 2026-09-27 裁示 U1），理由：沿用「級別」會把類別名稱鎖死成兩種，與 `44` ALO-1「類別名稱一律由使用者新增與命名」不符。　**裁示：客戶 2026-09-26 同意**。　📌 **2026-09-27 更正說明**：「另開一欄」這個方向不變，只是把欄位的位置講定。舊寫法沒寫位置，理由是 Q8 只在問「沿用級別還是另開」，位置當時不在題目裡；新寫法放進 `_持倉補充`，理由見 Q4 末尾 U1（10 欄以外的新欄放在清除動作碰不到的分頁）。上面「另開一欄」的理由（不鎖死成兩種、符合 ALO-1）一字未改、仍然成立 |
| Q9 | 非美元計價的持倉在「市值基準」下怎麼換算？ | `44` 只定義美元匯率鍵 | 我建議**新增對應幣別的匯率鍵，由 L2 轉換層直接呼叫既有的 L1 `repositories/macro/yf.py::fetch_yf_close`（例：`EURTWD=X`）**，理由：已有取數、不新增資料源；不新增的話這些持倉在市值基準下只能顯示不適用。⚠️ `services/fund_service.py::get_fx_rate_by_date` 雖然已有，但它屬 1.4 丙類：失敗時回空 dict、不交原因，回傳的對照表沒有 `fetched_at`，而且會把週末逐日補值（4.5），**不適合直接當 `market_indicator` 的來源**。　**裁示：客戶 2026-09-26 同意** |
| Q10 | 同意由**客戶自己**在 Google 帳號新建一本試算表、分享給服務帳戶（編輯者），用來存放使用者設定與取數紀錄嗎？ | 會在客戶帳號建立新檔案；而且**必須由客戶建檔**：服務帳戶自己建立的檔案會落在服務帳戶自己的雲端硬碟，客戶看不到（這是服務帳戶的一般行為，本組沒有在 repo 內實測；repo 內選股池、淨值累積兩本的說明都要求「服務帳戶須被加為該試算表編輯者」，做法一致） | 我建議**同意，並比照選股池獨立一本**，理由：不與持倉試算表混用，避免動到客戶的持倉資料；分頁怎麼切屬技術題 T4。　**裁示：客戶 2026-09-26 同意**；附帶條件：試算表由客戶自己建，建好後分享給服務帳戶 |
| Q11 | 放寬舊樹檔案邊界：可否依 6.3 的清單新建檔案，並對既有檔做逐項點名的最小改動？ | 交接檔 §12 常設規矩「不碰舊 repo 的 `.py`」 | 我建議**同意「新增檔可以、既有檔只做 6.3 逐項點名的改動」**，理由：不改既有檔，1.4 的乙、丙兩類錯誤就無法誠實呈現，持倉也會無聲少一張保單；逐項點名讓每一處改動都有客戶簽名，不會變成空白授權。6.3 每一項都寫了「不改的話，後果是什麼」，客戶可以逐項否決。　**裁示：客戶 2026-09-26 同意**；附帶條件：6.3 第二類的 8 處改動（E-1~E-8）要一次做完、一次稽核、一次凍結，不准分批 |
| Q12 | `44` 5.3 規定「取數」要把取回的列寫進資料表，而「修正值不覆蓋原列」也只有落地保存才做得到；第一階段要落地哪些表？ | 本規劃與 `44` 的矛盾 | 我建議**`market_indicator` 與 `fetch_log` 在 mkt、set 兩個階段就落地到 Q10 那一本試算表；`nav`、`dividend` 等到 hld 階段再裁**，理由：前兩張量小、是 set 頁診斷的必要輸入；淨值與配息逐檔逐日，量大，應等 hld 的實際需要出來再定。　**裁示：客戶 2026-09-26 同意** |
| Q13 | `44` 要求取數失敗訊息「照原文、不改寫、不截斷」，但原文可能帶 API 金鑰或代理帳密（4.9）。可否在寫入 `fetch_log` 與上畫面之前遮蔽？ | 本規劃與 `44` 的矛盾；洩漏金鑰是不可逆的 | 我建議**只把已知的秘密值（各 secrets 的值）替換成固定記號，其餘字元逐字保留，並在該訊息旁註明「已遮蔽憑證」**，理由：遮蔽只動秘密值本身，錯誤的類型、來源、狀態碼仍逐字可見，除錯資訊不減。　**裁示：客戶 2026-09-26 同意**；附帶條件：遮蔽規則的落點改為「實作時寫進 `ACCEPTANCE.md`」，原因是 `44` 已凍結、不得加附註；「已遮蔽」要寫進 `fetch_log`，也要顯示在畫面上 |

#### 配息頻率對照表（客戶 2026-09-26 定案）

用途：Q6 下的規則 ——「只收對照表裡有的頻率字樣，對不上的整列不寫」—— 用這張表把來源的配息頻率文字對到 `fund_profile.dividend_policy`。

| 類別 | 來源寫法（左欄，推測） | 寫入 `dividend_policy` |
|---|---|---|
| 配息 | 月配、月配息、季配、季配息、半年配、半年配息、年配、年配息、雙月配、月收 | `dist` |
| 累積 | 不配息、無配息、累積、累積型 | `accum` |
| 不寫入 | 空白、「—」、不定期，以及任何表上沒有的寫法 | 不寫入（該基金的 `fund_profile` 整列不寫） |

⚠️ **左欄是推測的寫法，沒有實測過。** repo 裡沒有任何一筆 MoneyDJ「配息頻率」欄的真實樣本（該欄只在 `repositories/fund/sources.py`、`repositories/fund/fund_orchestration.py` 以 `rows_map.get("配息頻率", ...)` 讀取，沒有落檔的樣本），本環境也連不到 MoneyDJ。

三條規則：

1. 接上真資料後，遇到表上沒有的寫法，這一筆 `fund_profile` 算**寫入失敗**：不寫入，並在 `fetch_log` 記 `outcome` ＝ `failed`，`message` 寫「配息頻率寫法不在對照表：<原字樣>」。這符合 `44` 4.5 對 `message` 的定義（失敗訊息原文），也會出現在 `SET-2`（總管 2026-09-26 裁定）。
2. 每季回查一次：回查時拿 `fetch_log` 裡「配息頻率寫法不在對照表」這一類失敗訊息，把其中的新寫法補進本表；補表時照本文件體例，舊表劃線保留。
3. 在 `ACCEPTANCE.md` 留一行指向本表，讓後人知道它的來源是推測（已於 2026-09-26 加上）。

### 6.2 總管自決題（技術題，不送客戶）

| 代號 | 題目 | 規劃組的建議 |
|---|---|---|
| T1 | FRED 的公布日與修正版次：帶 vintage 參數取真的公布日，並以此判斷 `is_revised` | 實作前三鍵不寫列（2.6）。→ **2026-10-13 狀態更新**（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：已由 #945（merge `2ced92b`）實作，見 2.6 |
| T2 | `holding_id` 的組法 | 組法寫死、可重現（`last_synced_at` 的定義已移到 Q4） |
| T3 | `nav.ccy`、`dividend.ccy`、`is_estimated` 的取值規則 | `nav.ccy`：來源自報或持倉列的使用者手填；~~`dividend.ccy`：只收來源自報~~ → `dividend.ccy`：來源必須自報，與持倉手填意思相同才寫、標籤用持倉手填（有意識的更正，不是漏刪 · 2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示＋commit 756242a8）；兩者都記錄出處（2.6） |
| T4 | 設定與取數紀錄的試算表分頁結構 | 待 Q10 同意後由總管定 |
| T5 | 「重新取數」用 `clear_all_caches` 還是 `global_refresh_all` | 兩者都會清整個行程、也都會解除來源冷卻（3.4 第 4 項）；須先確認部署形態（4.8） |
| T6 | ui_v2 讀哪一本試算表（2026-09-27 由 Q4 U2 移入）~~**待客戶覆核（交接本 5-3）**~~ → **客戶已核准（2026-09-27）**（第 9 輪更正，有意識的更正，不是漏刪；決策者：客戶。舊標註在寫下時為真，T6 當時確實待覆核；被推翻的是它的前提，客戶已裁示同意） | **總管裁定（2026-09-27，技術裁定，不是客戶裁示；客戶的裁示只寫「保單那一本」）**：ui_v2 的持倉（保單分頁 10 欄）與 `_持倉補充`、`_保單資料` 兩張分頁，**一律讀同一個 secret `POLICY_SHEET_ID`**；**沒有預設值，不退回 session 的 `policy_sheet_id`，也不退回其他 secret**（`macro_weights_sheet_id`、`SHEET_ID` 皆不退）；未設定就明確報錯（`CLAUDE.md` §1 fail loud）。**事實（本組查過）**：舊 App 讀 session 的 `policy_sheet_id`（使用者選的那本；session 沒有時才補 secret `POLICY_SHEET_ID`，見 `ui/helpers/io/oauth_state.py::_sheet_id_secret` 與 `tests/test_tab3_sa_client_preference.py`）；排程腳本 `scripts/weekly_nav_backfill.py`、`scripts/weekly_switch_notify.py` 讀 `POLICY_SHEET_ID`，未設定時退回 `macro_weights_sheet_id`，`scripts/fetch_nav_cache.py` 退回 `SHEET_ID`；所以各處讀到的**可能不是同一本**。**代價**：只用 OAuth 登入、沒設這個 secret 的使用者，alo 與 hld 會一律報錯。**與 4.1「OAuth 與服務帳戶兩條路」那一列的關係**：那一列講的是**憑證**（用誰的身分讀），仍可走 OAuth 或服務帳戶兩條路、有服務帳戶就優先用它；本題講的是**試算表 ID**（讀哪一本），只認 secret。兩件事互不取代 |

### 6.3 Q11 的改動清單

**第一類：新增檔**（舊樹裡新建，不動既有檔）

| # | 檔（暫名） | 用途 | 不做的話，後果是什麼 |
|---|---|---|---|
| N-1 | `services/v2_tables/` | L2 轉換層 | 方案 A 不成立 |
| N-2 | 設定、取數紀錄（與 Q12 裁定落地的 `market_indicator`）的 L1 存取模組 | `user_setting`、`fetch_log`、`market_indicator` 落地 | 「存檔」沒有後端；set 頁沒有取數紀錄；`is_revised` 無從比對 |
| N-3 | FRED vintage 取數的新 L1 檔（**不動 `fetch_fred` 本體**）（2026-10-13 狀態更新（有意識的更正，不是漏刪 · 日期 2026-10-13 · 決策者 AI 總管）：已建 `repositories/macro/fred_vintage.py`，#945；依據：該檔存在於 `224f233`，檔頭自陳依本節 N-3） | 取公布日與版次（T1） | FRED 三鍵不寫列 |
| N-4 | Q4 那兩張 `_` 分頁的 L1 讀取模組（含 60 秒手動快取，4.4） | 讀持倉補充與保單資料 | alo、hld 只剩空狀態 |
| N-5 | `repositories/v2_source_status.py`（2026-09-26 補列；已新增於 `wip/mkt-live-data-2026-09-26` 的 `12f8a9a`） | 以唯讀方式讀 `infra/source_backoff.py::get_backoff_state`，交出本頁來源的冷卻狀態，供 mkt 正式入口「重新取數」的停用原因寫出剩餘秒數 | L2 純度白名單不含 `infra.source_backoff`、ui_v2 不得碰舊樹，冷卻秒數沒有合規的讀取路徑 |

**第二類：既有檔的最小改動**（每項只加旁路輸出或開公開出口，不改既有呼叫端看到的回傳值）

| # | 檔與符號 | 改什麼 | 什麼時候才需要 | 不改的話，後果是什麼 |
|---|---|---|---|---|
| E-1 | `repositories/policy/v2.py::load_all_policies_v2`（及 `load_all_policy_worksheets`） | (a) 交出被略過的分頁名；(b) `load_all_policies_v2` 加 60 秒手動快取，鍵為「登入者＋試算表 ID」，只快取成功的結果，有分頁被略過就算失敗、不快取（4.4）。`load_all_policy_worksheets` 讀 v1 欄位，不能拿來代替 | 接 alo、hld 時 | (a) 不改：持倉無聲少一張保單，配置比重算錯；(b) 不改：Streamlit 每次重跑都讀 2＋N 次，撞 Sheets 配額（4.2） |
| E-2 | `repositories/macro_tw_local_repository.py`（`_finmind_business_indicator`） | 保留 `coincident` 欄、開公開出口 | Q2 裁定台灣時 | MKT-2 永遠顯示資料未備 |
| E-3 | `repositories/macro/fred.py::fetch_fred` | 新增錯誤旁路輸出（vintage 不在這裡，見 N-3） | 接 mkt 時 | FRED 失敗只能顯示「來源回傳空值，原因未提供」，分不出缺 key、404 與連線失敗 |
| E-4 | `repositories/macro/yf.py::fetch_yf_close` | 新增錯誤旁路輸出 | 接 mkt 時 | VIX 等序列失敗時同上 |
| E-5 | `repositories/fund/nav_metrics.py::fetch_div` | 新增錯誤旁路輸出 | ~~接 hld 時~~ → **2026-10-13 狀態更新**（有意識的更正，不是漏刪 · 2026-10-13 · 決策者 AI 總管 · 依據 客戶 2026-10-13 裁示＋commit 756242a8）：hld 的配息已改走 A 鏈的 `dividends`、不再呼叫 `fetch_div`，這個觸發條件不再成立；A 鏈那一支以三個解析器的取數狀態（`div_fetch`）分辨「取數失敗」與「這檔沒有配息」。`fetch_div` 本身的缺口照舊，日後若有頁面改接它再處理 | 配息抓失敗與「這檔沒有配息」分不出來 |
| E-6 | `repositories/fund/sources.py::tdcc_search_fund` | 不再吞例外，或交出失敗 | Q6 上裁定用集保時 | 查詢失敗顯示成「零檔符合」 |
| E-7 | `repositories/ledger_repository.py::load_all_ledgers` | 打不開試算表時交出原因 | 只在日後改採 `_Ledgers` 時 | 讀不到被當成「沒有交易紀錄」 |
| E-8 | `repositories/fund/nav_metrics.py::fetch_nav` | 即時網址與預存檔**都**失敗時，新增錯誤旁路輸出交出原因（退回預存舊序列那一支不必改，4.3） | 接 hld、alo 市值基準時 | 全敗時回空 Series、原因只 `print` 到 stdout，頁面只能寫「來源回傳空值，原因未提供」，分不出子網域 403、代理失效與「這檔真的查無淨值」 |

**刻意不列入的**：`fetch_nav` 的「退回預存舊序列」那一支（已可由 `attrs` 判讀，4.3；全敗那一支列為 E-8）；`ALL_COLS_V2`（Q4 建議不動它，理由見 Q4）；`fetch_usdtwd_series`（已是 1.4 甲類）。

**E-8 為什麼選「補旁路」而不是「接受原因未提供」**：`fetch_nav` 是 hld 淨值序列與 alo 市值基準的唯一即時來源，而它全敗的三個主因（子網域 403、代理失效、查無此基金）對使用者的處置完全不同 —— 前兩者等一下再試，後者要回 Sheets 檢查基金代號。只寫「原因未提供」會讓使用者無從判斷；旁路輸出比照 E-3~E-5，不改既有回傳，舊呼叫端零影響。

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
- **稽核狀態**：本文件已經兩組獨立稽核三輪（架構範圍組、事實證據組；第一輪必修 17 筆、第二輪 11 筆、第三輪 6 筆），第三輪回修內容待複驗；客戶已於 2026-09-26 逐題裁示 Q1~Q13（見 6.1）。回修對照見附錄。

---

## 8. 已登記、不在本輪處理

> 本節只登記，不改任何程式、不改任何規格（交接檔 §12「遇新矛盾只登記」）。

**舊 bug：`div_freq_n` 算了但沒有交出去**

- `services/fund_service.py::calc_metrics` 以配息間隔算出區域變數 `div_freq_n`（12／4／2／1），**初值為 12**；但它的回傳 `dict(...)` 沒有這個鍵。
- `services/fund_row.py` 讀 `(fd.get("metrics") or {}).get("div_freq_n")`，值在 (12, 4, 2, 1) 時才用自算的頻率，否則退回 MoneyDJ 原文 `dividend_freq`。因為上游從未交出這個鍵，**自算分支在 production 永遠走不到**。
- `ui/helpers/fund_grp_health/columns.py` 的「配息頻率」欄說明寫「優先用本站從實際配息記錄歸納出來的頻率」，與實際行為不符。
- 若將來把它接上：初值 12 在沒有任何配息紀錄時不會被改寫，**不配息的基金會被標成「月配息」**。接上時必須先把「沒有配息紀錄」與「月配」分開。
- 查證方式（2026-09-26，本組實跑）：以 `ast` 解析 `services/fund_service.py`，排除巢狀函式後，`calc_metrics` 自己恰好有 2 個 `return`：一個是交出結果的 `dict(...)`，它的關鍵字參數裡沒有 `div_freq_n`；另一個 return 是函式開頭的 `if s.empty or len(s) < 5: return {}`（空 dict）；另以 `git grep -n "div_freq_n" 16eb828 -- '*.py'` 排除 `tests/` 後，全 repo 沒有任何一處把 `div_freq_n` 當成鍵寫進 dict（命中只有 `calc_metrics` 內的區域變數、該函式說明、`services/fund_row.py` 的讀取，以及 `scripts/diagnose_ret_3y_fallback.py` 的一個鍵名清單）。⚠️ 「沒有任何一處」取決於有沒有漏看，是本組單組判讀。

**上一輪稽核登記的三筆**

- (a) Q4 (a) 的 `invest_twd` 空白時會被讀成 0（`repositories/policy/_helpers.py::parse_invest_twd`），要與 `units`、`avg_nav` 套用同一條「0 或空白視為沒填」的規則；本輪未改 Q4 的文字。
- (b) 4.7 第 4 點的執行期測試：`page.py` 以 `from . import fixtures` 把模組綁在 page 模組的屬性上，所以替身必須以 monkeypatch 換掉 **page 模組上的 `fixtures` 屬性**；只換 `sys.modules` 裡的 `ui_v2.<頁>.fixtures` 不會影響已綁好的名字，測試會空轉。
- (c) 6.3 E-8 的「三個主因」沒有量測依據；而且「查無此基金」與「MoneyDJ HTML 改版、解析不到」在回傳上分辨不出來。實作 E-8 時，旁路輸出要據實分類，不得把後兩者合併寫成「查無此基金」。
  - **狀態更新（2026-09-26，本地 `main` `2cfea07`）**：PR #849 已實作 E-8。`repositories/fund/nav_metrics.py::fetch_nav` 全敗時，逐網址把結果掛到回傳空 Series 的 `attrs["fetch_error"]`，公開讀法 `fetch_nav_with_error`；取數失敗的那一行附 `kind=` 失敗分類（同檔 `_fail_kind_text` 讀 `infra.proxy.pop_last_fail_kind`），所以**子網域 403、代理失效這類連線面的原因已經寫進原文**。**仍然分不出來的**：頁面有取回、解析筆數不足 `NAV_CACHE_MIN_POINTS` 時，原文寫的是「無法分辨查無此基金或頁面改版」—— 據實寫明，沒有合併成「查無此基金」，但兩者**仍分不出來**。「三個主因」沒有量測依據這一點不變。

**2026-09-26 稽核登記的程式小項（只登記，不改程式）**

以下各項都在舊樹的 `.py`（PR #849 新增的錯誤旁路），動它們要客戶另外授權（Q11 的附帶條件是 E-1~E-8 一次做完、一次凍結），本輪只登記。各項本組已在本地 `main` `2cfea07` 讀過程式碼。

- (d) **E-5：子網域失敗、主站有回應但沒有配息列時，子網域的失敗原文被丟掉。** `repositories/fund/nav_metrics.py::fetch_div` 依序試子網域（`PORTAL_CFG` 那一支，或境內的 `tcbbankfund` 子網域）與主站；任一頁面取回且整頁解析跑完就把 `_div_page_ok` 設為真。結尾只在「沒有配息列 **且** `_div_page_ok` 為假」時才把 `_div_failures` 寫進 `_FETCH_DIV_TLS.error`，所以子網域失敗、主站回應但沒有配息列時，`fetch_div_with_error` 回 `([], None)`，子網域的失敗原文不交出去。
- (e) **`clear_load_all_policies_v2_cache` 沒有呼叫點，也沒有註冊進 `_CACHE_REGISTRY`。** `repositories/policy/v2.py::clear_load_all_policies_v2_cache` 只清模組層的 `_LOAD_ALL_V2_CACHE`；以 `git grep` 查，除定義處與註解外，只有 `tests/test_v2_l1_error_sidecars.py` 呼叫它。它也不是 `infra/cache.py::register_cache` 包過的函式，所以「全域刷新」（`infra/cache.py` 走訪 `_CACHE_REGISTRY`）清不到這層快取。⚠️ 目前 production 沒有任何呼叫端帶 `cache_user`（`load_all_policies_v2_with_error` 的參數），這層快取實際上沒有啟用；接 alo、hld 開始帶 `cache_user` 時，4.4 寫的「存檔或重新取數時清掉」要有人真的呼叫它。
- (f) **E-3、E-4 要細分 404 與 407，得改 `infra/proxy.py::mark_fetch_failed_if_retryable`。** 該函式以 `pop_last_fail_kind()` 取出（並清掉）失敗分類；分類屬 `_NO_COOLDOWN_KINDS`（`not_found`、`proxy_auth`）時直接回傳、不掛標記，分類值也不交出去。`repositories/macro/fred.py::fetch_fred` 與 `repositories/macro/yf.py::fetch_yf_close` 呼叫它之後已拿不到分類，原文只能寫「404 或 407，本層無法細分兩者」。要分開，須讓該函式交出分類（或改讀取順序），這是 `infra/` 的改動，不在 E-3、E-4 的點名範圍內。
- (g) **「來源明確回答沒有」三處語意不一致。** `repositories/macro/fred.py::fetch_fred` 回 200、`observations` 為空時，`fetch_fred_with_error` 交出錯誤原文（`repositories/macro/yf.py::fetch_yf_close` 收盤欄全為 null 時同樣交錯誤）；`repositories/fund/nav_metrics.py::fetch_div_with_error` 頁面取回、沒有配息列時回 `None`（不算失敗）；`repositories/ledger_repository.py::load_all_ledgers_with_error` 在 `_Ledgers` 分頁不存在時回 `None`（不算失敗）。同樣是「來源有回應、答案是沒有」，有的當錯誤、有的不當錯誤；ui_v2 接線時各頁要照各函式的實際語意呈現，不能一律套同一條規則。本組只列讀到的這幾處，**不宣稱只有這幾處**。
- (h) **E-7 跨模組引用私有函式 `_is_worksheet_not_found`。** `repositories/ledger_repository.py` 以 `from repositories.policy._helpers import _is_worksheet_not_found` 引用另一個套件的底線開頭函式（同套件的 `repositories/policy/v2.py` 也引用它，那是套件內部）。改名或改判準時 `ledger_repository` 會跟著受影響；要不要把它改成公開名稱，留待授權時一併處理。

**2026-09-26 第二輪稽核登記：需要連網、留新 session**

- (i) ~~**VIX 的觀測日歸屬要以真實資料驗證。** `services/v2_tables/market_indicator.py::_obs_date` 以世界協調時間取 Yahoo 日線時間戳的日期。VIX 日線時間戳預期落在美東開盤時刻（世界協調時間同一天），照此不會差一天，但**本環境連不到 Yahoo（網路政策擋下），本組沒有實測**。匯率（`USDTWD=X`）同一個問題已由 `FX_OBS_DATE_RULE_VERIFIED = False` 暫停寫列；VIX 照舊寫列。**留新 session，在能連 Yahoo 的環境錄一份真實回應驗證；本輪不動程式。**~~
  → **2026-10-13 更正（有意識的政策變更，不是漏刪；日期 2026-10-13；決策者：客戶（觀測日以來源自報交易所時區為準））**：
  - **現行規則**：觀測日＝把 Yahoo 日線時間戳（L1 以 `pd.to_datetime(秒, unit="s")` 建，不帶時區＝世界協調時間）換成**回應自報的交易所時區**（`meta.exchangeTimezoneName`，L1 `repositories/macro/yf.py::fetch_yf_close` 原字串放進 `attrs["exchange_tz"]`）後的**當地日期**（`services/v2_tables/market_indicator.py::_obs_date`、`rows_from_daily_close`）。來源沒報或 zoneinfo 不認得 → 該鍵整批不寫，不退回世界協調時間、不查寫死的對照表；「未收盤不寫」改為~~觀測日須嚴格早於「取得時間換成同一交易所時區後的日期」~~ → 觀測日須嚴格早於「max(取得時刻的世界協調時間日期, 取得時刻的交易所當地日期)」（`market_indicator.py::not_closed_cutoff_day`；AI 總管 2026-10-14 裁決，理由見下方 VIX 那一條）（2026-10-14 合併修正輪更正，有意識的更正，不是漏刪；決策者：AI 總管，依稽核 N／M）；當地為星期六、日的根跳過並計數。
  - **證據**：探測報告：分支 `probe/fx-obs-date-results` 的 `results/20261013T185433Z_run38450455092/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261013T185433Z_run38450455092_report.json.gz`）（GitHub Actions run `38450455092`，執行 SHA `2488ffa`）。匯率（`USDTWD=X`、`EURTWD=X`、`JPYTWD=X`）~~每根日線時間戳＝倫敦當地 00:00~~ → 已收盤的日 K 時間戳＝倫敦當地 00:00（最後一根盤中值例外）（夏令 UTC 23:00、冬令 UTC 00:00）（2026-10-14 收尾小輪更正，有意識的更正，不是漏刪；決策者：AI 總管，依稽核 M／N），以世界協調時間取日在夏令時早一天、出現週日觀測日、缺週五；改取倫敦當地日期後無週末、無同日重複 —— ⚠️ 出處：這一句是由探測報告的時刻分布（`subsets.non_null.utc_hhmm` 依倫敦夏冬令分組：夏令全為 23:00、冬令全為 00:00）~~推得，並經獨立重算~~ → 推得：報告節錄（頭尾各 30 根）逐根重算、全序列由時刻分布推得（2026-10-14 收尾小輪更正，有意識的更正，不是漏刪；決策者：AI 總管，依稽核 M／N）；**不是**探測對新規則直接量出的統計 —— 新規則的探測統計（`subsets_exchange_tz`）待 probe 重跑後補上（2026-10-14 合併修正輪更正，有意識的更正，不是漏刪；決策者：AI 總管，依稽核 N／M）。`^VIX` 實測為**芝加哥當地 02:00**（夏令 UTC 07:00、冬令 UTC 08:00），不是美東開盤時刻；新舊兩規則對 VIX 取出的日期相同。`CNYTWD=X`／`CNHTWD=X` 只回一根盤中值，沒有歷史。
  - **VIX 一併套用新規則**：決策者 **AI 總管**（2026-10-13；同一條規則、探測結果新舊相同，不分流）。⚠️ 行為差異據實寫明：改版前已入 L1 快取（`_ttl_cache`，10 分鐘）的物件沒有 `exchange_tz`，部署後到 TTL 過期或「重新取數」清快取之前，VIX 該鍵不寫；~~未收盤判斷改以芝加哥日期比，世界協調時間已換日、芝加哥仍是前一天時，當天那根要等芝加哥換日才寫。~~ → **VIX 不得因本規則產生時效倒退（AI 總管 2026-10-14 裁決，內部自決）**：稽核 M 實測取得於 2026-10-14T02:00Z（台北 10:00），只看芝加哥日期時最後一根是 10-12、舊規則是 10-13 —— 前一個美國交易日已定案的收盤被多扣約 5 小時。觀測日規則（交易所當地日期）不變，只改未收盤界線為 max(世界協調時間日期, 交易所當地日期)：匯率（倫敦日期不早於世界協調時間日期）等同只看倫敦日期；VIX（芝加哥日期不晚於世界協調時間日期）等同舊規則（取世界協調時間日期）。VIX 這一條成立的**前提**：CBOE 收盤 15:15 CT 早於世界協調時間午夜（CDT 19:00、CST 18:00），所以世界協調時間換日時，芝加哥當天那一根必已收盤；**另一半前提**：隔日的延長時段報價不會回頭改到前一天那根 —— 依據是探測所見每根日 K 從芝加哥 02:00 起算（下一根從隔日 02:00 開始），**未以 CBOE 官方時刻表查證**（2026-10-14 收尾小輪更正，有意識的更正，不是漏刪；決策者：AI 總管，依稽核 M／N）。**這是保留既有 VIX 時效，不是新語意**。測試：`tests/test_v2_tables_market_indicator_exchange_tz.py`（取得於 2026-10-14T02:00Z 最後一根 10-13；2026-10-13T20:00Z 盤中不寫 10-13；匯率 2026-10-12T23:00Z 那根照舊排除）（2026-10-14 合併修正輪更正，有意識的更正，不是漏刪；決策者：AI 總管，依稽核 N／M）。
  - **「過半數基準」是實作組判準，不是客戶裁示（決策者：AI 總管）**：~~同一鍵的已收盤根，以過半數相同的交易所當地時刻（時:分:秒）為基準，與基準不同的根不寫並計數；沒有任何時刻過半數 → 無法由資料自證日界，已收盤根整批不寫。~~ → **分母與票分開**（2026-10-14 更正，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 M 的反例）：**分母**＝同一鍵內、觀測日早於未收盤界線的全部已收盤根（含週末根、同日重複根；不含未收盤根）；**票**＝只有「不重複、且交易所當地為平日」的已收盤根，才替自己的當地時刻投一票；某時刻票數 > 分母 / 2（嚴格過半）才成為基準，與基準不同的根不寫並計數；沒有任何時刻達標 → 無法由資料自證日界，已收盤根整批不寫。舊做法讓週末根與重複根也替自己的時刻投票；日界錯位時週一那根落在週日 23:00，週末根天生與錯位根同一時刻，等於替錯位那一邊投票 —— 反例（倫敦冬令 9 根正確 00:00 ＋ 10 根錯位 23:00，其中 8 根平日、2 根週日）在舊做法下基準變成 23:00、8 根錯位根以早一天的觀測日寫入；新做法下 00:00 得 9 票、23:00 得 8 票、分母 19，都未過半，整鍵不寫。舊做法的用意（可疑根只能讓基準更難成立）仍然成立，改成「只進分母、不投票」之後這句話才真的成立；代價是基準更難成立，可接受。理由：匯率在 00:00、VIX 在 02:00，不能一體要求 00:00；若要求「全部相同」，有一根異常時就說不出哪一根才對，故取過半數。程式註解同步登記於 `rows_from_daily_close`。
  - **兩邊理由並陳**：舊句在寫下當時為真 —— 本環境連不到 Yahoo，「以世界協調時間取日、VIX 預期在美東開盤時刻」是唯一能推的做法，而且它把驗證留給能連網的 session，用意正確；被推翻的是它的前提（「世界協調時間的日期＝交易日」「VIX 時間戳在美東開盤時刻」），實測兩者都不成立。
  - **不收不含「/」的時區名稱（刻意的明確失敗，不是靜默錯值）**：`exchange_zone` 只收 `Area/Location` 形式的 IANA 名稱，`UTC`、`GMT`、`EST5EDT`、`Factory`、`posixrules` 與 `posix/`、`right/` 子樹一律拒收；目錄名或過長名稱（zoneinfo 拋 `OSError`）同樣拒收。拒收時該鍵整批不寫、skipped 寫明「無法辨識」，不讓整張表炸掉。日後若新增回報這類名稱的標的（例如某些加密貨幣報價可能自報 `UTC`），該鍵會整批不寫；要支援須另案決定（2026-10-14 收尾小輪更正，有意識的更正，不是漏刪；決策者：AI 總管，依稽核 M／N）。
  - **部分略過的可見度（照實寫明）**：該鍵仍有寫入、部分根被略過（未收盤、重複、週末、當地時刻與基準不一致等）時，`services/v2_tables/settings_store.py` 逐鍵列出略過計數；結果為 `failed` 時附在 `fetch_log.message` 失敗原因之後；**結果為 `ok` 時僅保留在 `persist['skipped_summary']`，目前未接畫面**。接畫面需先出線框草稿；要讓 `ok` 時也寫進 `fetch_log.message`，須改 `44` `fetch_log.message`「成功時為空」的定義，需客戶裁示。`row_count` 照 `44` 定義仍是取回列數（過濾前），未改（2026-10-14 收尾小輪更正，有意識的更正，不是漏刪；決策者：AI 總管，依稽核 M／N）。
  - **2026-10-14 登記：寫入的值與 Yahoo 自報的前收對不上，閘門維持關閉，待日 K 值對應探測查明**（登記，不是規則變更；決策者：AI 總管；依據：main 上重跑的探測 `probe/fx-obs-date-results` 分支 `results/20261014T041819Z_run38510633247/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261014T041819Z_run38510633247_report.json.gz`） 經兩組獨立判讀）。~~取日規則在真實資料上成立（週末 0、同日重複 0）~~ → 取日規則在**一份**真實報告（run `38510633247`）上得到週末 0、同日重複 0（2026-10-14 #960 稽核收窄措辭，有意識的更正，不是漏刪；決策者：AI 總管：證據只有這一份報告，且下一條的 A1 單根盤中值情境是已知反例，不能寫成「成立」），但判讀 B 發現正式路徑會寫入的「10-13」值與 Yahoo 回應自報的價格推得的前收不符：USD 寫入 31.9278、由 `regularMarketPrice − fulldayChange` 推得約 32.124（差 −0.61%），EUR 差 −1.11%、JPY 差 +0.30%，三者都落在 10-14 當日高低區間之外；且上一次探測時 USD 的 10-12 收盤（前收）31.930，幾乎等於這次寫入的「10-13」值。⇒「標 D 的日 K 值」是 D 的收盤、前一天的收盤，還是某個固定時刻的快照，目前定不下來。處置：`scripts/probe_fx_obs_date.py` 以**同一個 chart 端點**多取小時 K（60m、1mo），逐根比對日 K close 對應的時刻（報告 `daily_value_check`），並存完整原始日 K 與小時 K；不新增資料來源。查明之前 `FX_OBS_DATE_RULE_VERIFIED` 不得打開。⚠️ 三幣的寫入值、推得前收、差距 % 與「落在當日高低區間之外」本組已以該報告的 `meta` 與 `raw_excerpt` 重算，結果相符；~~「上一次探測 USD 的 10-12 收盤 31.930」出自判讀 B，本組未重算。~~ → 「上一次探測 USD 的 10-12 收盤 31.930」經稽核組 P 以 `results/20261013T185433Z_run38450455092/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261013T185433Z_run38450455092_report.json.gz`） 重算成立（`regularMarketPrice` 32.145 − `fulldayChange` 0.215），本組亦以同一份報告重算相符（2026-10-14 #960 複驗更正，有意識的更正，不是漏刪；決策者：AI 總管）。
  - **2026-10-14 登記（判讀 A 的 A1，開閘 PR 必修，本輪不修）**：只有一根盤中值的代碼（`CNYTWD=X`／`CNHTWD=X` 的形狀）已收盤根只有一根時，分母為 1，過半數規則必然成立；若那一根是前一天停更的報價、或在週末取數，正式程式會把它當成收盤寫入（判讀 A 已用正式函式在假設情境重現，本組未重跑）。開閘 PR 須補上限制，例如基準最少根數；決策者：AI 總管。→ **2026-10-14 狀態更新（不是漏刪）**：已補上外匯最少根數門檻 `FX_MIN_REFERENCE_VOTES`＝20，見下方「前一交易日收盤語意」那一條的實作摘要。
  - **2026-10-14 登記（#960 稽核；日 K 值對應探測的已知盲區）**：紐約 17:00 與倫敦 22:00 在兩地同為冬令或同為夏令的週次是同一個瞬間，日 K 值對應探測在這些週次**無法區分**「紐約收盤快照」與「倫敦 22:00 快照」。只有兩地夏令切換錯開的週次（今年秋季：倫敦 10-25 已回冬令、紐約 11-01 才回）兩者相差一小時。⇒ ~~需在 **2026-11-02 以後**（小時 K 的一個月窗口含 10-26～10-30）或**明年 3 月**兩地錯開期再跑一次，才有判別力；~~ → 需在 **2026-11-02～約 11-26 之間**（小時 K 取 `range=1mo`，約 11-26 之後窗口就不再含 10-26～10-30），或**明年 3 月**兩地錯開期再跑一次，才有判別力（2026-10-14 #960 複驗更正，有意識的更正，不是漏刪；決策者：AI 總管）；決策者：AI 總管。
  - **閘門**：`FX_OBS_DATE_RULE_VERIFIED` 仍為 `False`（匯率仍不取數、不寫列）；新規則合併後要重跑探測（腳本 `scripts/probe_fx_obs_date.py` 已改成新舊兩規則並列），以真實回應確認後才可以只改那一格。
  - **2026-10-14 判讀 C／D 結論（日 K 值對應探測；決策者：AI 總管轉述兩組獨立判讀，本組只重算了下列標明的數字）**：依據探測報告 `probe/fx-obs-date-results` 分支 `results/20261014T064729Z_run38524215912/report.json`（保存於 main：`docs/evidence/probe_fx_obs_date/20261014T064729Z_run38524215912_report.json.gz`）（GitHub Actions run `38524215912`，執行 SHA `753d59c`）。Yahoo 外匯日 K 標日期 D（倫敦當地日期）的那一根，已收盤後 close（與 open）≈ 倫敦 D 日剛開始（約 UTC D 日 00:00、台北 08:00；夏令早一小時）的價格，等於 Yahoo 自己的「D−1 收盤／前收」；正式路徑 `rows_from_daily_close` 原本把它寫成觀測日 D，值與日期錯開一個交易日；週一那根實際是上週五收盤（含週末跳空後首小時的微小差異）。前一份報告（run `38510633247`）的「寫入值與前收不符」（−0.611%／−1.108%／+0.296%）可由此逐位重現。⚠️ 本組以該報告的 `raw_daily_full` 與 `meta_snapshot` 重算成立的只有一件：倫敦 10-14 那一根（收盤為 null）的 open 32.124000549316406 ＝ `regularMarketPrice` 32.138 − `fulldayChange` 0.014；其餘結論是兩組判讀的轉述，本組未重算。
  - **2026-10-14 客戶裁示（原文）**：「匯率採『前一交易日收盤』語意與日期。但這只是批准規則，不代表批准立即開閘。美元必須完成後續實證並通過獨立稽核後才能顯示。EUR／JPY／CNY 未驗證完成前維持資料未備，不得推估、替代或自動換來源。」
  - **2026-10-14 實作摘要（前一交易日收盤語意；閘門仍關）**：`services/v2_tables/market_indicator.py::rows_from_daily_close` 新增必填參數 `obs_date_rule`。外匯（`OBS_DATE_PREV_WEEKDAY`）：觀測日＝日 K 日期 D（交易所當地日期，2026-10-13 的取日規則不變）的前一個平日（`prev_weekday`；週一 → 上週五；不查國定假日，~~碰到時照實記錄、另案處理~~ → 程式沒有任何記錄機制，國定假日造成的觀測日錯置見下方開閘前條件 (e)（2026-10-14 稽核 X N1 更正，有意識的更正，不是漏刪；決策者：AI 總管：舊句承諾的「照實記錄」在程式裡不存在））；^VIX 等非外匯（`OBS_DATE_SAME_DAY`）：觀測日＝D，行為與改動前相同（本組以 origin/main `753d59c` 的同一檔對 3000 組隨機序列逐筆比對，結果全同；這是抽樣，不是窮舉）。外匯與否沿用既有判定，不從代碼或名稱猜：`INDICATOR_SPECS` 中受外匯閘門管的鍵（`phase1 == "write_if_fx_verified"`，目前只有 `fx_twd_per_usd`，量測於 `2b38ac1`）與 `build_fx_indicator_table` 交出的鍵。各規則作用的日期：未收盤、週末、當地時刻基準看位移前的 D（未收盤那根的 close 是即時價，位移後雖早於界線仍不寫）；同一觀測日重複看位移後的觀測日（例如週日根與週一根都映到上週五 → 兩根都不寫、上週五整天不寫，不擇一）；`release_date` 仍＝觀測日（Q3(a)）。判讀 A 的 A1：外匯另加最少根數門檻 `FX_MIN_REFERENCE_VOTES`＝20（基準時刻的票數未達門檻 → 該鍵已收盤根全部不寫），依據同一份報告 `range=2y` 下 USD／EUR／JPY 各 517 根已收盤、~~CNY／CNH 各 1 根~~ → CNY／CNH 各 1 根（盤中值，倫敦 10-14 07:44；已收盤 0 根）（2026-10-14 稽核 Y 更正，有意識的更正，不是漏刪；決策者：AI 總管：舊句會被讀成各有 1 根已收盤根；本組已以該報告 `raw_daily_full` 重算確認）；20 約為四週的平日，健康序列不會卡到。⚠️ 門檻只套外匯；^VIX 不套（它已上線、改動會改變現行行為），^VIX 若出現極少根的序列仍會走舊的過半數規則 —— 登記，不處置（決策者：AI 總管）。探測腳本的 `production_rows` 依正式路徑對該代碼的語意跑（`yahoo_ticker_obs_date_rule`），並新增 `daily_value_check.fixed_offset_scan`（交易所當地 D 日 00:00＋k 小時，k∈[−6,+26]，逐 k 取小時價與日 K close 相對差的中位數；終點版與起點版各一份）—— 兩組判讀都指出「最接近值」方法分不出時刻。測試：`tests/test_v2_tables_market_indicator_fx_prev_day.py`（含報告片段黃金檔、閘門關閉時與 main 逐欄相同的 literal 黃金檔）。
  - **2026-10-14 開閘前尚需（閘門 `FX_OBS_DATE_RULE_VERIFIED` 仍為 `False`；決策者：客戶〔美元須實證並通過獨立稽核〕、AI 總管〔條件清單〕）**：(a) 在冬令錯位期（倫敦 10-25、紐約 11-01 回冬令）再跑探測，時段 2026-11-02～約 11-24（第 11c 輪寫的上限約 11-26，主分布最完整約 11-04～11-21，見 #960 稽核 P 補註）；(b) 下一筆標 10-14 的日 K 值落在 Yahoo 前收 ~~32.124～32.128 附近~~ → ≈ 32.124（兩份報告兩種算法一致；容差未定，開閘稽核時另定並寫明來源）（新語意下寫成觀測日 10-13）（2026-10-14 稽核 Y 更正，有意識的更正，不是漏刪；決策者：AI 總管：上限 32.128 是無出處的數字 —— run `38510633247` 的 `regularMarketPrice` 32.164 − `fulldayChange` 0.04、run `38524215912` 的 32.138 − 0.014、以 `fulldayChangePercent` 回推，三者得到的是同一個 32.124；`chartPreviousClose` 為 32.13；本組在本 repo 的提交紀錄與 `probe/fx-obs-date-results` 分支 `6dd3e62`（該分支三份報告保存於 main：`docs/evidence/probe_fx_obs_date/`） 找不到 32.128 的來源）；(c) 小時 K 時間戳慣例（區間起點或終點）以真實回應實證；(d) 09-15～09-17 三天日 K 值與小時 K 對不上的原因查明；(e) **國定假日映射**（2026-10-14 稽核 X N1 新增；決策者：AI 總管）：開閘前必須解決，使觀測日符合客戶裁示的「前一交易日」日期；處理方式另案設計並經獨立稽核，本輪不實作；(a)～(e) 完成後並經獨立稽核。EUR／JPY／CNY／CNH 另需各自的驗證方法，未驗證前一律資料未備；`FX_OBS_DATE_RULE_VERIFIED` 目前是全部匯率共用的閘門，美元先開時須另加逐幣閘門，不得因它打開就連帶顯示其他幣別（`build_fx_indicator_table` 說明已登記）。
  - **2026-10-14 登記（稽核 X N1；開閘前條件 (e) 的實測）**：Yahoo 在國定假日（例 01-01、12-25、04-21）給收盤為 null 的根，L1 `.dropna()` 把它丟掉；下一根（例 D＝01-02，值約等於 12-31 收盤）位移後映到 `prev_weekday`＝01-01（假日），真正的前一交易日 12-31 反而沒有列。依探測報告 run `38524215912`（`probe/fx-obs-date-results` 分支 `6dd3e62`（該分支三份報告保存於 main：`docs/evidence/probe_fx_obs_date/`））`range=2y` 的 USD／EUR／JPY 日 K（三幣結果相同），被寫成觀測日的假日：2024-12-25、2025-01-01、2025-04-21、2025-12-25、2026-01-01；因此沒有列的交易日：2024-12-31、2025-04-17、2025-12-24、2025-12-31。⚠️ 本組重算的是「有沒有任何收盤非 null 的根位移後落在該日」，未再套重複、未收盤、時刻基準等其餘判定。處置：列為開閘前條件 (e)，本輪不實作映射修正。
  - **2026-10-14 登記（稽核 X N2；EUR／JPY 實測不支持外推）**：稽核 X 以真實小時 K 做固定位移掃描（交易所當地 D 日 00:00＋k 小時）：USD 最佳 k＝+1，中位絕對相對差約 0.004%（n＝21）；EUR 各 k 的最佳值約 0.10%；JPY 各 k 約 1%，日 K 與小時 K 看起來是不同序列（例 JPY 10-13 日 K 0.20140，同時段小時價 0.1992）。⇒ **美元的實證不能外推到 EUR／JPY**；`build_fx_indicator_table` 套同一條規則只是規則層面，EUR／JPY 未驗證前維持資料未備。⚠️ 上列數字出自稽核 X，本組未重算。
  - **2026-10-14 登記（稽核 X N4；外匯語意下的延遲，只寫文件、不改程式）**：取數當天那一根是盤中值、不寫，前一天那一根位移成再前一個平日，所以最新一列的觀測日是「取數日往前兩個交易日」。MKT 新鮮度徽章 `delay_days`（`44` MKT-7：取得日期減觀測日，日曆日）因此在週一、週二取數時顯示「延遲 4 日」（週一取 → 最新觀測日上週四；週二取 → 上週五），週三～週五為 2 日。開閘前須向客戶說明。
  - **2026-10-14 登記（#957 延後項）：過半數自證擋不住「錯位根佔多數」**。同一序列若多數根都錯位，錯位的時刻會成為基準、那些根以錯的日期寫入；真正擋得住的是重跑探測、以真實回應檢查。程式註解同步寫在 `rows_from_daily_close`。#957 延後的兩條反例測試（未收盤根只投票不入分母；重複根替錯位時刻投票）已補在上述測試檔。決策者：AI 總管。

**2026-09-27 登記（客戶裁示 U9 帶出，只登記）**

- (j) **`44` 下次解凍清單：`DIRECT` 保留列。** `44` 第 4.4 節（`policy` 表）規定「`DIRECT` 這一列固定存在」，與 U9「`DIRECT` 列暫不開放」牴觸。`44` 已凍結，本輪不改；下次解凍 `44` 時一併處理。**出口**：下次解凍時，落在 `44` 第 4.4 節就地改（照 `44` 體例劃線保留），或登記到 `44` §7.3「待裁決」；兩者擇一，由那一輪的總管決定。4.10 已加一行指向本條。本組查過 repo 內有沒有既有的「`44` 解凍清單」：以 `git grep -nE "下次解凍|解凍清單|待解凍|解凍時" 9203329 -- '*.md'` 掃（釘在開工基底 `9203329`，本文件自己加了這些詞，不能掃工作樹），0 命中，所以登記在這裡。**正控**：同一條指令把 SHA 換成 `c8c2fb0`（本分支加入 (j) 之後）會命中本文件 2 行（Q4 那一格與本條），證明這條指令找得到這類字，0 命中不是指令本身失效。
- (k) **hld 頁如何顯示 `DIRECT` 未定。** ~~`44` 的 hld 空狀態規定 `DIRECT` 顯示「直接持有」，但 U9 暫不開放；讀入但不計入配置的 `DIRECT` 持倉在 hld 頁要不要列、怎麼列，沒有裁示。~~ → `44` 的「直接持有」是 HLD-5（單檔展開）保單欄的顯示方式，與 U9 所管的 ALO `DIRECT` 列**不是同一件事，不可混用**（出處：交接本（分支 `docs/handover-latest` @ `fce9176`（保存於 main：`docs/evidence/branch_archive/docs-handover-latest/fce9176_handover_2026_09_26_latest.md`））第 5 節「已裁示（2026-09-27）」U9）。hld 頁遇到 `DIRECT` 持倉時怎麼顯示，交接本第 2 節「登記待辦」仍列為未定，本條照舊登記為待辦。另登記（只登記，須另行處理）：HLD-5 的「直接持有」與 `DIRECT` 保留列（`44` 4.4，`policy_name` 為「直接持有」）之間有牽連，而第一階段不產生該保留列（~~見 2.2 補註；總管派工單稱依 R2，R2 原文見交接本第 2 節~~ → 見 2.2 補註（文件組依 U9 推得）；交接本 R2（@ `fce9176` :65）未載此句；第 9f 輪更正）。（第 9d 輪更正，有意識的更正，不是漏刪；決策者：客戶〔U9 原文〕；文件組〔同步寫法〕。舊句的用意——hld 頁的 `DIRECT` 顯示沒有裁示——仍然成立；被推翻的是它拿 U9「暫不開放」去對照 `44` HLD-5 的「直接持有」，把兩件事當成同一件事。）
- (l) **ACCEPTANCE 待補「時刻為推定」一條（另案處理）。** 依客戶 2026-09-27 裁示 R1＝B，`holding.last_synced_at` 的時刻固定取當日 12:00 台灣時間（04:00Z），是推定值；驗收條件要能檢查畫面不把它當成實際核對時刻呈現（文件組推導，非客戶裁示）。本輪不改 `ACCEPTANCE.md`。

**2026-10-14 登記（exp 正式模式批 C 的 C1：L1 自報基本資料取數，只登記限制）**

- (m) **新 L1 檔 `repositories/fund/declared_profile.py` 的職責。** 三支函式把既有來源對一檔基金「自己寫了什麼」原樣交出：`fetch_moneydj_basic_fields`（MoneyDJ 基本資料頁 yp011000／yp011001，只收字面完全相同的「基金名稱」「計價幣別」「配息頻率」「成立日期」四個標籤，「最高經理費」不讀）、`fetch_tdcc_listing`（TDCC OpenAPI 3-2 清單的名稱與計價幣別）、`fetch_fundclear_declared_ccy`（FundClear `GetFundBasicInfo` 回應 `Data` 裡的幣別，並記下取自哪個鍵；成立日期不讀）。回傳帶 `status`（`ok`／`not_listed`／`failed`；MoneyDJ 那支目前只會是 `ok` 或 `failed`，見 (n)）、原始字面、出處、取得時間、逐網址嘗試紀錄（含失敗種類）與失敗原文；幣別字面不在 L1 正規化，留給 L2。快取只收 `ok` 與 `not_listed`；`failed` 另記 5 分鐘失敗記憶（期間不發請求，回傳帶 `cooling=True` 與剩餘秒數，原文與嘗試紀錄沿用上一次）。代碼在進快取前先去空白、轉大寫。未新增資料來源或 API。
- (n) **這個檔已知的限制（照實登記，本 PR 不處理）。**
  - `sources._tdcc_get` 把非清單回應**永久**快取成 `[]`，清單本身也永不過期（裸 dict、無 TTL）。前者讓 `fetch_tdcc_listing` 在該行程內恆判 `failed`，直到行程重啟；後者讓它外層的 1 小時快取過期後，拿到的仍是同一份舊清單。本 PR 依派工不改 `_tdcc_get`。
  - 因此 **TDCC 清單的取得時間不可考**：`fetched_at` 固定為 `None`，改記 `observed_at`＝本模組在這個行程內第一次觀察到這份清單（以物件身分判定是不是同一份）的時刻，語意是「清單取得時間**不晚於** `observed_at`」。
  - ~~MoneyDJ 基本資料表的標籤結構、TDCC 3-2 的欄名、FundClear 的 `Data`／`Currency` 鍵名，**都未以真實回應樣本驗證**（repo 內沒有這三個來源的原始回應，本環境也連不到）；~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（有意識的更正，不是漏刪；決策者：AI 總管；依據：#967 第二修正輪通讀）：舊句在寫下當時為真，被推翻的是它的前提（三個來源都沒有樣本）—— MoneyDJ 基本資料頁與 TDCC 3-2 欄名已由 #961 探測報告驗證（GitHub runner 直連），見 (aa)；**FundClear 仍未驗證**（探測 9/9 回應非 JSON）。以下 FundClear 那半句照舊成立：判準照 repo 既有解析碼寫成。FundClear 只收大寫 `Data` 鍵，沒有就判 `failed`，鍵名若其實是別的寫法，這支會一直是 `failed`，不會猜。
  - ~~MoneyDJ 的 `not_listed` 只在四個網址都是「確定沒有」（404，或是正常頁但既沒有該代碼也沒有表）時成立；查無此基金時 MoneyDJ 實際回什麼頁面同樣未以真實樣本驗證，若它回的頁面會提到該代碼，結果會落在 `failed`（偏保守的那一側）。~~ → **MoneyDJ 那支目前一律不判 `not_listed`**：~~404、空殼頁、無法判讀的頁都算 `failed`，~~ ~~直到拿到真實的「查無此基金」頁面樣本為止。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（#967 第三修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2）：舊句在寫下當時為真，被推翻的是它的前提（缺查無此基金的樣本）—— 負控樣本已有（#961）；~~**現行仍不判的理由**：負控代碼的空殼頁回顯代碼 19 次，與真實境外代碼打到錯頁型（yp011000）的空殼頁**完全相同、分不出來**，判 `not_listed` 會把真基金打錯頁型說成沒有這一檔，見 (aa)。~~ → 上句**推論不成立**（#967 第四修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2 複驗 `8c27f8c`）：L1 對兩種頁型、兩個主機共四個網址都會試，要判也只會在四個網址**全部**不符時才判；真實境外代碼在正確頁型 yp011001 的 www 會回真頁、判 `ok`，根本走不到「全部都是空殼」；負控代碼的 yp011001 回的是「無資料」頁（fixture `moneydj_no_data_page`），與真實代碼的組合不同 —— 「會把真基金說成沒有這一檔」的後果在這條路徑上不會發生。**現行仍不判 `not_listed` 的真正理由**：(a) 只有一個負控樣本、一次探測，「無資料」頁能不能穩定代表「查無此代碼」尚未確定；(b) 稽核 M 已指出維護頁、短暫的空殼頁也可能讓**真代碼的四個網址全部不符**，此時判 `not_listed`（並快取）就會把暫時的異常說成沒有這一檔。見 (aa)。（被劃掉的半句 → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（有意識的更正，不是漏刪；決策者：AI 總管；依據：#967 第二修正輪通讀）：舊句在寫下當時為真，被推翻的是它的前提（不符判準與取不到不分）—— 現行：全部 404 → `not_found`，頁面回來了但不符判準 → `unrecognized_page`，只有取不到才是 `failed`，見 (aa)；「不判 `not_listed`」照舊成立。）（2026-10-14 有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 M 的實跑反例 —— 四個網址都回空殼頁、或都回含「基金 淨值 績效」字樣的「系統維護中」頁、或 tcb 兩個 404 加 www 兩個空殼，舊判準都會判成 `not_listed` 並快取 1 小時。舊句的用意——來源明確說沒有時要能分辨——仍然成立；被推翻的是它的判準：沒有真實樣本時，「正常頁」與 404 都證明不了查無此代碼，404 更像路徑或主機出問題，與 FundClear 那支「404 不當成沒有這一檔」的標準一致。）
  - **MoneyDJ 的表格與代碼仍未綁定**（#967 第三修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2 —— 這個標題描述的是 C1 當時的狀態；現行不以「表格與代碼綁定」認定身分，改以「請求代碼＋最終網址＋唯一非空名稱表」認定，見 (aa)）：~~只確認頁面**可見文字**以完整詞提到該代碼（不看連結等屬性值，前後不得緊接英數字，大小寫不分），以及頁面上有一張含「基金名稱」那一列的表；沒有確認那張表就是該代碼的表 —— 頁面可見文字提到本檔代碼、而表格其實是另一檔時，結果仍會是 `ok`。真實頁面結構未以樣本驗證。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（有意識的更正，不是漏刪；決策者：AI 總管；依據：#967 第二修正輪通讀）：舊句在寫下當時為真，被推翻的是它的前提（ok 判準看可見文字）—— 可見文字已不是門檻，真實頁面結構已以樣本驗證，現行判準見 (aa)。~~**C2 接上畫面前必須解決（把表格與代碼綁定），或先取得真實頁面樣本確認這種情形不會發生。**~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（#967 第三修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2）：舊句在寫下當時為真，被推翻的是它的前提（綁定是唯一出路）—— 真實樣本顯示代碼不在表內，改以「請求代碼＋最終網址＋唯一非空名稱表」認定，見 (aa)。~~→ **C2 已處理，待真實樣本確認**（2026-10-14 狀態更新，不是漏刪；決策者：AI 總管；做法見本節 (u)）。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（有意識的更正，不是漏刪；決策者：AI 總管；依據：#961 探測報告、#967 稽核 G）：舊句在寫下當時為真，被推翻的是它的前提 —— 真實頁面的可見文字與那張表裡**都沒有印代碼**，(u) 的綁定 0/8 成立，「把表格與代碼綁定」這條路走不通；身分改由「以請求代碼取頁 → 恰一張非空名稱表 → 最終網址仍是該代碼」認定，見 (aa)。
  - FundClear 回應的錯誤旗標（`Success`／`IsSuccess` 為 False，或 `Data` 為空而 `Message` 非空 → 判 `failed`、不判 `not_listed`；**旗標值為字串 `"false"`（大小寫不分、去頭尾空白）同樣算 False**，其他非布林值如 `0`、`"0"` 不算）是**保守推定**：repo 內沒有 FundClear 錯誤回應樣本，鍵名照常見慣例寫。
  - TDCC 回 200 但不是 JSON 時，冷卻分類記為 `server_error`（`shared/backoff_policy` 既有分類裡最接近「有回應但內容不可用」的一種），沒有新增分類常數。
- (o) **C1 只是 L1，畫面尚未使用。** 本 PR 不改 `services/v2_tables/`、`ui_v2/`、`ui/`；新函式目前沒有接到 exp 頁或任何畫面，接線是後續 PR 的事。
  - **失敗記憶沒有容量上限**：過期的那一筆只在同一個（函式、代碼）再被查詢時才回收，沒有背景清除；實務上筆數受代碼總數限制。
  - **沒有 single-flight**：同一個（函式、代碼）被並行呼叫時，各自都會出門取數，不會合併成一次。
  - **主機冷卻造成的 `failed` 會被延長**：host 冷卻中的那一次 `failed` 同樣進 5 分鐘失敗記憶，即使冷卻先到期，也要等記憶過期才會重打。
- (p) **舊殼模式（只登記）。** `declared_profile.py` 經由 `fund_fetcher` 取用 `fetch_url_with_retry`；`fund_fetcher` 在 import 時會間接載入 streamlit 與 services，這是既有的舊殼寫法，本 PR 沿用、不處理。
- (q) **set 頁「重新取數」清不到這三支的快取（只登記）。** 三支的成功快取與失敗記憶都已用 `register_cache` 登記，同一行程裡呼叫 `infra.cache.clear_all_caches()` 清得到；但 set 頁「重新取數」走的是 `services/v2_tables/settings_store.py::refetch_cached_functions` 自己的清單（只清市場指標用到的取數函式），清不到這三支。等 C2 接上畫面時再把它們登記進那份清單。另：若改用 `infra.cache.clear_caches_by_names`，名稱要用內層的 `_fetch_moneydj_basic_fields_cached`／`_fetch_tdcc_listing_cached`／`_fetch_fundclear_declared_ccy_cached`，而且這三個名稱只清成功快取、清不到失敗記憶（失敗記憶要另外傳 `declared_profile_failure_memory` 整份清，或用 `clear_failure_memory()`、公開函式自己的 `cache_clear()`）；C2 接線時與本條一併處理。 → **已結案（2026-10-14 C2）**，處理方式見本節 (v)；上句「登記進那份清單」**沒有照做**，改由 `refetch_nav` 清（理由見 (v)）。

**已在本輪直接修正的一筆**：§5 第 9 條原寫「四個條件」，3.5 已是五個條件，本輪改為「五個」；原句見附錄第四輪。

**2026-10-14 登記（C2 前置：MoneyDJ 基本資料頁真實樣本探測，只登記目的與判讀方式）**

- (r) **目的**：~~(n) 第 5 點登記「MoneyDJ 的表格與代碼仍未綁定」；~~（#963 合併後此句已過時：#963 已在 MoneyDJ 的 ok 結果加上 `binding`，見下方 (u)；有意識的更正，不是漏刪；決策者：AI 總管。本探測的用途改為以真實頁面驗證那條綁定規則在實際頁面上是否成立 —— (u) 自陳「仍未以樣本驗證」。）C2 擬以「代碼以詞界出現在含『基金名稱』那張表自身的文字裡」為身分綁定規則。這條規則能否成立要看真實頁面，本環境連不到 MoneyDJ，故比照 `scripts/probe_fx_obs_date.py` 的先例，新增 `scripts/probe_moneydj_basic_page.py` 與 `.github/workflows/moneydj_basic_probe.yml`（push 到按鈕分支 `probe/moneydj-basic-trigger` 或手動觸發；執行的一律是 main；報告推到 `probe/moneydj-basic-results` 的 `results/<時間戳>_run<run id>/report.json`）。不新增來源或 API：網址由 `declared_profile._moneydj_urls` 產生（於本分支基底 `753d59c` 讀碼確認為 yp011000／yp011001 × tcbbankfund／www 共 4 個網址），連線照 `declared_profile` 的 `fetch_url_with_retry(url, timeout=20, retries=1)`，冷卻中的主機不發請求。
  - **連線路徑（判讀前先看）**：`infra.proxy.get_proxy_config()` 只讀 `st.secrets`，Actions 上沒有 `secrets.toml`。本組查過 repo 內先例：`weekly_nav_backfill.yml` 等幾支 workflow 把 `PROXY_URL` 放進環境變數，但經 `infra.proxy` 的取數路徑不讀環境變數；只有 `scripts/fetch_nav_cache.py` 以自建 Session 讀它，不經 `infra.proxy`。沒有先例把環境變數橋接進 `infra.proxy`，故本探測不使用該 secret。⇒ **本報告量到的是 GitHub runner IP 直連的結果，與 production 經 NAS 代理的路徑不同**（報告頂層 `network_path` 同此）。
  - **對象與順序**：派工單指定的 8 個代碼（境內 `ACCP138`；其餘為境外與保單平台代碼），另加一個負控代碼，排在第 2 位。負控字串不寫進本文件（`CLAUDE.md` §-2.A 第 8 款），生成規則是「`NX` ＋ 探測啟動時 Unix 秒的大寫十六進位」。報告內記錄本輪生成的負控值，屬資料產出、不作為掃描用字表（此判斷由 AI 總管作出，未經第二組驗證）。取數先廣後深：第一輪各代碼只取首選頁型的網址，第二輪再取次要頁型。
  - **退避**：主機在冷卻中不發請求；冷卻分類為 `unreachable`／`server_error` 時，在 30 分鐘預算內等它自然到期再續，每個主機最多等一次；`blocked`（403）、`rate_limited`（429）不等。每次等待或不等的理由記在報告 `waits`。sleep 只在確實要發請求前。
  - **報告記什麼**：逐網址記 HTTP 狀態、最終網址、回應長度、原始位元組（gzip 後 base64）、`<title>` 原文、`_parse_label_table` 的四個標籤值、整頁可見文字是否提到代碼（＝現行判準）。含「基金名稱」的候選表逐張記錄（張數，以及每張是否提到代碼）；被選中的那張（候選中的第一張，即 `_parse_label_table` 對整頁選中的同一張）分兩版記錄是否以詞界提到代碼：**自身版**＝該表文字扣掉其巢狀表的文字（含 `th`、`caption`，不含註解與 `script`），**含巢狀版**＝該表節點全部文字。另各代碼呼叫 `fetch_tdcc_listing`、`fetch_fundclear_declared_ccy` 並照錄完整回傳；`fetch_moneydj_basic_fields` 不另呼叫（原始頁那一輪的 `would_be_ok_now` 已涵蓋它的判準）。TDCC 3-2 的比中規則與正式函式相同（只看第一個非空代碼欄），整份清單 gzip＋base64 存進報告（預估超過 2 MB 改存欄名與每列代碼、名稱欄）。報告逐代碼覆寫，最後一次為完整版（`complete=true`）。
  - **判讀方式（本登記不下結論，結論等報告出來另外判定）**：C2 擬採**自身版**（較嚴：巢狀表裡的代碼可能屬於別的基金）。規則要成立，至少要同時看到兩件事 —— 實際代碼取回的頁面上，`would_be_ok_with_table_binding_own` 為真；負控代碼取回的頁面（若有回應）上，候選表不存在，或自身版為假。若實際代碼的頁面只在表外或巢狀表裡提到代碼（`would_be_ok_now` 為真而自身版為假），代表這條規則會把真的基金判成失敗，要改綁定方式。負控頁面的樣子同時就是「查無此基金」的真實樣本，可據以重新評估 (n) 第 4 點「MoneyDJ 一律不判 `not_listed`」。退出碼：實際代碼一頁都沒取到（含只有負控取到頁面）為 1。
  - **已知限制**：退避鍵是主機；`blocked` 不等，被 403 擋下的主機在冷卻期內後面的網址都記為 `cooldown`、沒有樣本（本組在開發環境以真實連線試跑一個代碼時，`www.moneydj.com` 與 `tcbbankfund.moneydj.com` 各失敗一次〔分類 `unreachable`〕後進冷卻）。報告大小未實測，以第一次真跑為準。本 PR 只新增探測工具，未觸發任何一次真實 run。

**2026-10-14 登記（exp 正式模式批 C 的 C2：資料層，畫面尚未使用）**

> 本段編號由 (s) 起：平行的 #961（MoneyDJ 基本資料頁探測）已在本節檔尾新增 (r)，兩邊都在檔尾追加，後合併者以 merge commit 解衝突。
> 本段計數一律綁 SHA：「以 `753d59c` 為底」＝本 PR 分支的起點（`origin/main` 當時的頭）。本 PR 不接 UI、不改 `ui_v2/`、不改 `44`。
> ⚠️ **語意衝突的教訓（2026-10-14 稽核 W 的 BLOCKING）**：C2 第一版把 L1 私有函式 `declared_profile._parse_label_table` 的回傳由兩值改成三值，而平行的 #961 探測腳本以兩值接收 —— **兩邊各自全綠、文字上不衝突，合併後才炸**（文字合併只看得到同一行的衝突，看不到「同一個函式的呼叫端在另一條分支」）。現已恢復兩值介面、另開 `_parse_label_table_with_node`。往後：**改任何被別處呼叫的函式（含底線開頭的私有函式）的簽名或回傳形狀前，先查所有開著的平行分支有沒有呼叫它；寧可另開新函式，也不要改舊介面**；合併前先試算合併樹（`merge-tree --write-tree`）並跑雙方測試。

- (s) **`services/v2_tables/exp_profile.py` 的職責與逐欄規則。** 把 C1 三支 L1 的回傳逐欄判成 `ok`／`not_ready`（⬜資料未備）／`fetch_failed`（⛔ 取數失敗）／`inconsistent`（多來源不一致，畫面以 ⬜ 呈現），每一格附出處（`sources`、`failed_sources`、各來源原字面 `raw`、`fetched_at`、TDCC 的 `observed_at`、`reason`）；原文不遮蔽，遮蔽在 L3 做。輸入是 `fund_keys.resolve_full_keys` 的結果，對照失敗的代碼不取數、各欄 ⬜「代碼無法對照：<原因>」。
  - 名稱：只採 MoneyDJ，且要過 (u) 的綁定閘門。
  - 成立日期：只讀 MoneyDJ「成立日期」，只收 `YYYY/MM/DD` 或 `YYYY-MM-DD`（~~`strptime` 解析，月日可不補零、須為 ASCII~~ → 字面須**恰為** `DDDD/DD/DD` 或 `DDDD-DD-DD`：十個字元、ASCII 數字、兩個分隔符號相同，內部空格與不補零一律不收；再以 `strptime` 驗日期存在；年份不早於 `MIN_INCEPTION_YEAR`＝1900，`0099/01/01` 這種四位數字不收（有意識的更正，不是漏刪 · 2026-10-14 · 決策者 AI 總管；稽核 V／W）），輸出 ISO；不存在的日期（例 2018/02/30）與其他寫法 ⬜，原因寫原字。
  - 配息方式：MoneyDJ「配息頻率」去頭尾空白後整欄精確比對 §6.1 對照表（`DIVIDEND_FREQ_TO_POLICY` 逐字照該表，本組對讀過，與派工單摘錄相同）；「不寫入」那一類 ⬜「依對照表不判定配息方式」，表外 ⬜「不在對照表」。
  - 經理費率：恆為空、⬜「來源未提供經理費率（不以「最高經理費」代替）」。
  - 幣別：三來源各自歸類（值／認不出／沒提供／未收錄／取數失敗／身分未核實），值用 L1 ~~`sources._normalize_declared_ccy`~~ → `sources.normalize_declared_ccy`（同一個函式的公開名稱，2026-10-14 新增於 `repositories/fund/sources.py`，舊名照留；**L2 對它的依賴登記在此**：幣別認不認得完全由這支決定，改它就會改 exp 的幣別判定（有意識的更正，不是漏刪 · 2026-10-14 · 決策者 AI 總管；稽核 V／W））正規化；恰一種 ISO 且沒有「認不出」→ `ok`；兩種以上、或「認不出」與值並存 → `inconsistent`；沒有值時有失敗 → `fetch_failed`、沒有失敗 → ⬜。**有值但另有來源失敗**由常數 `PARTIAL_FAILURE_POLICY` 決定，~~**預設 `"fail"`（從嚴，整格 ⛔），待客戶裁示**；改成 `"accept"` 即照採有值的來源（兩種行為都有測試）。決策者：AI 總管（暫定）。~~ → **客戶 2026-10-14 裁示（有意識的政策變更，不是漏刪；決策者：客戶）：預設改 `"accept"`** —— 其餘已成功的來源若一致且證據充分，可顯示該值；同時保留來源失敗標示與原因；**不得把失敗來源當成一致證據**。「證據充分」＝至少一個成功來源給出可正規化的 ISO 值，且所有成功來源之間沒有不同的 ISO、沒有「認不出」；MoneyDJ 未綁定（身分未核實）不算成功來源。此時該格 `ok`、值為一致的 ISO、`sources` 只列成功且同意的來源、`failed_sources` 列失敗來源、`reason` 寫失敗來源與原因摘要（每個來源取原文第一行、超過 80 字截斷，冷卻中另註明；完整原文在 `source_status`）。`"fail"`（整格 ⛔）保留為可切換的從嚴行為，兩種行為都有測試，正式路徑不用。舊句的從嚴用意（失敗的來源可能報的是另一種幣別）仍成立；被權衡掉的是它的結論 —— 客戶接受這個風險，換取畫面不因單一來源失敗而整格 ⛔，失敗照樣標示。
  - `declared[代碼]`＝幣別 `ok` 時的 `(ISO, "meta:<來源+來源>")`，出處字串只由 `MoneyDJ`／`TDCC`／`FundClear` 依此順序組成，過得了 `nav_dividend` 的出處白名單。
  - 列層 `fetched_at`：被採用來源中最舊的實際取得時間（只看 MoneyDJ、FundClear）；只有 TDCC 被採用時為空（TDCC 只有 `observed_at`）。三來源對每一檔都失敗 → `table_wide_failed`。
- (t) **`services/v2_tables/exp_nav.py`：§4.4「L2 不另疊快取」的有意偏離（決策者：AI 總管）。** 在 `build_nav_dividend_tables` 外面逐檔記憶：成功 `TTL_15MIN`（~~不長於 A 鏈 L1 自己的成功 TTL~~ → 本層時鐘從存入本層起算，而存入時拿到的可能已在 L1 快取裡放了將近 15 分鐘，**最壞約 L1 TTL ＋ L2 TTL（約 30 分鐘）才重打**；每列的 `fetched_at` 是實際取得時間、命中時原樣交回，不會把舊資料說成新的（有意識的更正，不是漏刪 · 2026-10-14 · 決策者 AI 總管；稽核 V／W））、失敗 300 秒（`TTL_5MIN`，期間內不重打、回上一次的失敗原文並標冷卻與剩餘秒數）。鍵：代碼、`full_key`、`chain_code`、`declared_ccy`、`declared_ccy_source`、`portal`（本組多加，從嚴）、台灣日期。`fetched_at` 沿用 L2 輸出。以 `register_cache` 登記名稱 `exp_nav_memo`，set 頁 `refetch_nav` 會清。
  - **依據：計數測試**（`tests/test_v2_tables_exp_nav.py::TestCountBasis`，以 `753d59c` 為底實跑；用 `tests/_a_chain_stub.py` 把 A 鏈葉節點換成記錄呼叫的替身、走真的 A 鏈）：(1) `build_nav_dividend_tables` 本身沒有記憶，同一份輸入呼叫兩次、注入的 `chain_fetch` 被呼叫兩次；(2) 每個元件都成功的情境（`H.full_success_scenario`），第二次一個葉節點都沒打（L1 十五分鐘快取命中）；(3) 淨值可用但沒有 wb07／wb01／持股的情境（`S1_complete_fundclear`，B 線第一次就寫得出淨值列）與全敗情境（`S3_all_fail`），第二次照樣把 FundClear 淨值來源再打一次。讀碼：L1 `fund_orchestration._moneydj_url_result_cacheable` 只收每一個元件都成功的結果，失敗一律不快取。⇒ L1 **只讓「全部元件成功」的重跑不出門**，B 線可用但元件不全的成功與所有失敗都會重打，所以成功記憶與失敗記憶都做。
  - 「失敗」＝ 該檔 `nav.errors` 或 `dividend.errors` 有原文；淨值取到但被幣別閘扣下不算失敗。只收 meta 模式（`holding_ccy` 不在鍵裡，收了會錯配 → `ValueError`）。
  - **撤銷條件**：A 鏈 L1 改成「B 線可用的結果都快取、失敗另有記憶」時，本檔即可拿掉。已知限制：沒有 single-flight；`chain_fetch`（測試注入）不在鍵裡；記憶沒有容量上限，筆數受代碼總數與存活時間限制（每次呼叫先清掉過期的）。
  - **2026-10-14 稽核 V／W 回修（決策者：AI 總管）**：(1) **依當下時刻判定的扣下不記憶** —— `nav_dividend` 裡唯一一種是 `_fetched_at_check` 的「取得時間晚於當下超過 300 秒」（淨值整段、累積表各段、配息逐筆都走它），過幾分鐘再判可能就過了，該檔結果裡只要出現這一種扣下就不存；依日期判定的（「晚於當下的台灣日期」）因鍵裡有台灣日期，不受影響。(2) **計價幣別未確定（`declared_ccy_source` 為 None）逐檔隔離**：該檔不取數、不記憶，`withheld` 記 `ccy_undetermined`、回傳的 `not_fetched` 寫原因「計價幣別未確定」，其他檔照常（原本整批 ValueError）。(3) **清除與進行中讀取**：`clear_memo()` 把世代計數加一，清除前開始、清除後才完成的那一筆不寫回。(4) set 頁「重新取數」清 exp 三支 L1、記憶與 TDCC 空清單，改在讀持倉**之前**做，持倉讀不到時也清。
  - 計數測試裡 `nav_history.load_points` 的替身每次都記一筆，是因為替身整支換掉了它；真的 `load_points` 在 B 線範圍內（`nav_history_shared_reads(skip_reads=True)`）回空、不打試算表，所以不算出門。
- (u) **MoneyDJ 表格與代碼的綁定。** `declared_profile._parse_label_table` 一併交回被採用的那張表；ok 結果新增 `binding = {"code_in_label_table", "code_in_page_text"}`：前者＝代碼是否以完整詞（`_mentions_code` 同一條規則：只看可見文字、前後不得緊接英數字、大小寫不分）出現在**那張含「基金名稱」的表自身**的文字裡，巢狀在裡面的內層表不算；~~後者在 ok 時恆為真。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（有意識的更正，不是漏刪；決策者：AI 總管；依據：#967 第二修正輪稽核）：舊句在寫下當時為真，被推翻的是它的前提（ok 判準要求可見文字提到代碼）—— 新判準下 `code_in_page_text` 只是附加資訊、值照實，真實頁面 8/8 為 False。~~**ok 判準、快取語意不變**。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（有意識的更正，不是漏刪；決策者：AI 總管；依據：#967 第二修正輪稽核）：舊句在寫下當時為真，被推翻的是它的前提（本條只加 binding、不動判準）—— (aa) 已改 ok 判準（身分判準＋最終網址），快取狀態集合也改了（`code_unmapped` 進 1 小時快取；`unrecognized_page`、`not_found` 進失敗記憶）。~~L2 只在前者為真時採用 MoneyDJ 的名稱、成立日期、配息頻率與幣別；否則三欄 ⬜「MoneyDJ 頁面無法確認是本檔（表格內未見代碼）」、MoneyDJ 不參與幣別比對。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（有意識的更正，不是漏刪；決策者：AI 總管；依據：#961 探測報告、#967 稽核 G）：舊句在寫下當時為真，被推翻的是它的前提（「代碼會寫在那張表裡」）—— 真實頁面 0/8，照這條會把 8 檔真基金全判 ⬜。`code_in_label_table` 降為附加資訊，L2 改看 (aa) 的新判準欄位。~~⚠️ 真實頁面上代碼是不是寫在那張表裡**未以樣本驗證**；若真實頁面把代碼放在表外，結果會是三欄一律 ⬜（偏保守）。(n) 那條已標「C2 已處理，待真實樣本確認」。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（有意識的更正，不是漏刪；決策者：AI 總管；依據：#967 第二修正輪稽核）：舊句在寫下當時為真，被推翻的是它的前提（尚無真實樣本）—— 樣本已驗：代碼不在那張表裡（0/8）；(n) 的「C2 已處理，待真實樣本確認」也已劃線並指回 (aa)。
- (v) **(q) 結案。** set 頁「重新取數」（`settings_store.refetch_nav`）在清 A 鏈快取的同一處，一併呼叫三支 L1 公開的 `cache_clear()`（讀碼確認：`declared_profile._public` 的 `cache_clear` 同時清內層成功快取與該函式自己的失敗記憶）、`exp_nav.clear_memo()`、以及新函式 `declared_profile.reset_tdcc_list_cache_if_empty()`。**沒有**加進 `refetch_cached_functions()`（那份是市場指標的清單，加進去會讓市場指標的重新取數也清這三支）。`_tdcc_cache` 的處理：只在 3-2 存的是 `[]` 時丟掉那一筆，非空清單不動、其他端點不動、**不改 `_tdcc_get`**；清單本身永不過期的問題（(n) 第一條）照舊未處理。冷卻（`infra.source_backoff`）照舊不動。
- (w) **§6.1 對照表規則 1 的 `fetch_log` 寫入不實作。** 規則 1 要求遇到表外寫法時在 `fetch_log` 記 `failed`；本 PR 只是資料層，沒有寫 `fetch_log` 的接點，表外寫法只在該格 ⬜ 的原因寫原字（`exp_profile` 的 `reason`）。另：§6.1 表裡「不寫入（該基金的 `fund_profile` 整列不寫）」**已被 2026-10-13 客戶裁示「缺欄照列」取代**（`44` §7.3.2「其二｜缺欄照列」：任何一欄缺就在那一格 ⬜，不得讓整檔消失）；本 PR 照後者做，§6.1 原表不劃線（那是客戶 9/26 定案的原文），只在此登記。
- (x) **~~TDCC 3-2 的代碼與 MoneyDJ 代碼是否相同，未查證。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（#967 第三修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2）：舊句在寫下當時為真，被推翻的是它的前提（尚無 TDCC 樣本）—— #961 探測已實測：兩套代碼不同，見 (aa)。** `fetch_tdcc_listing` 拿 `fund_keys` 給的 `full_key`（MoneyDJ 那一套代碼）去比 TDCC 清單的「基金代碼」／「境外基金代碼」；~~兩套代碼是不是同一套，repo 內沒有證據、本環境也連不到 TDCC。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（#967 第三修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2）：舊句在寫下當時為真，被推翻的是它的前提（沒有證據、連不到）—— 探測報告的 3-2 清單 5,295 列用另一套代碼，見 (aa)。~~若不同，TDCC 會判 `not_listed`（不會冒充別檔，但幣別會少一個來源）。~~ → **2026-10-14 由 (aa) 取代（真實樣本推翻）**（有意識的更正，不是漏刪；決策者：AI 總管；依據：#961 探測報告、#967 稽核 G）：舊句在寫下當時為真，被推翻的是它的前提（「兩套代碼可能相同」）—— 實測確實不同，0 命中改判 `code_unmapped`（代碼無法對照），不再叫 `not_listed`，見 (aa)。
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
  - **成立日期解析放寬月日補零**（(s) 那一條的字面規則自此改寫，原句不動、以本條為準）：去頭尾半形／全形空白後，字面須為「4 位 ASCII 年 ＋ 分隔符 ＋ 1～2 位 ASCII 月 ＋ 同一個分隔符 ＋ 1～2 位 ASCII 日」，分隔符為 `/` 或 `-`；內部空白、全形數字、前後分隔符不同照舊拒收；再以 `strptime` 驗日期存在、年份不早於 1900。**新增上限：不晚於台灣今天**（`build_profiles(..., now=)` 注入，`parse_inception(raw, today=)` 必須給 `date`）。輸出維持補零的 ISO `YYYY-MM-DD`（現行格式，未改成 `YYYY/MM/DD`）。理由：月日不補零沒有歧義，拒收只增加 ⬜資料未備；稽核 V、W 兩組獨立建議。~~⚠️ **MoneyDJ 真實頁面上成立日期的月日補不補零，尚未以真實樣本驗證**（待 #961 探測報告）。~~ → 舊句在寫下當時為真，被推翻的是它的前提（尚無樣本）（#967 第二修正輪，有意識的更正，不是漏刪；決策者：AI 總管）：#961 探測報告 8/8 皆補零 `YYYY/MM/DD`，見 (aa)；放寬規則本身照舊。
  - **set 頁「重新取數」持倉讀不到時也清 A 鏈 L1**（`nav_dividend.CHAIN_CACHED_FUNCTIONS`）：清除移到讀持倉之前。理由：客戶語意是「重新取淨值」，持倉讀不到時 exp 記憶已清、A 鏈 15 分鐘 L1 卻還在，下一次 exp 取數會命中舊 L1。讀碼確認這六支的 `cache_clear()` 只動行程內記憶（`_ttl_cache` 清 dict 並歸零命中統計；`_daily_cache` 只清 dict、不歸零命中統計）、不印不寫 log；持倉讀取與代碼解析不經這六支快取；錯誤訊息、回傳值、`fetch_log` 筆數不變（有測試對照）。後果照實寫：A 鏈 L1 是同一行程共用的快取，清掉之後，同一行程裡其他頁面（hld、舊樹頁面）下一次用到時會重新取數。
  - **「只保護成功」的後果**：較晚開始的一輪取數失敗、而較早開始的另一輪成功並在它之後才完成寫回時，較新那一輪當下照實顯示 ⛔ 取數失敗；之後的查詢命中較舊那輪的成功記憶而轉回有值 —— 同一檔在相鄰兩次查詢之間會翻轉一次（⛔ → 有值）。列的 `fetched_at` 是當初實際取得的時間，畫面不會把它說成新的。
  - **存活時間與先後判準各用各的時刻**：存活時間從整次呼叫開始（`tick`）起算；先後比較用每一檔自己的取數開始時刻（`started`）。同一次呼叫裡 `tick ≤ started`，故成功記憶不會活超過 TTL。
- (aa) **MoneyDJ 基本資料頁身分判準修訂、TDCC 代碼無法對照（依 #961 探測報告；以 `17840f3` 為底；決策者：AI 總管；技術判定，不送客戶）。** 接在 #965 的 (z) 之後（本條起草時 #965 尚未合併，以 merge commit 併入 `0805bcb` 後重排於此）。依據：`origin/probe/moneydj-basic-results:results/20261014T101710Z_run38548232056/report.json`（保存於 main：`docs/evidence/probe_moneydj_basic/20261014T101710Z_run38548232056_report.json.gz`）（`complete=true`；GitHub runner **直連**，與 production 經 NAS 代理的路徑不同）；18 頁原始 HTML 已逐頁存成 golden fixture（`tests/fixtures/moneydj_basic/`，gzip，真實代碼頁 sha256 與報告逐頁相同；負控頁的代碼換成佔位符、測試內現編代碼代回）。
  - **實測**：8 個真實代碼在 www 首選頁型都回 200、各有恰 1 張含「基金名稱」的表、四欄字面都讀得到（成立日期 8/8 補零 `YYYY/MM/DD`；幣別 8/8「美元」，境外頁尾端帶 `&nbsp;`、L1 去頭尾空白時已去掉；配息頻率月配 6、季配 1、空白 1）。**但頁面可見文字（含那張表）完全沒有出現代碼**：代碼只在 href／onclick 與 `<script>`、照請求網址原樣回顯；~~負控代碼的空殼頁回顯數量相同~~ → 回顯次數（不分大小寫）：真實首選頁 25～30 次；**真實境外代碼打到 yp011000 的空殼頁與負控空殼頁都是 19 次、完全相同**（#967 修正輪精確化，有意識的更正，不是漏刪）。回顯分不出真假這個論點不變。⇒ C1 的 ok 判準（可見文字以詞界提到代碼）8/8 失敗、(u) 的 `code_in_label_table` 0/8 成立 —— 兩者結構上都不可能成立，（修訂前的）正式函式對 8 檔全部回 `failed`，畫面會把正常取回的頁面錯標 ⛔，且與負控輸出相同。
  - **現行身分判準**（`declared_profile._identify_name_table`）：以**請求的代碼**取頁 → 200 → 首選或次要頁型回傳的頁面中**恰有一張**含「基金名稱」標籤的表，且該表「基金名稱」只有一個值、~~去除 `\xa0` 與空白後非空~~ → 經 `declared_profile.name_is_blank` 判為非空（去除空白、`\xa0`、Unicode Cf 類後非空，且不是佔位字 `N/A`／`NA`／`-`／`--`／`—`／`－`／`無`／`無資料`／`null`／`None`，全半形、大小寫不分；#967 修正輪總管裁定；L2 `_fund_name_cell` 共用同一支；第二修正輪另把浮點 NaN 判空 —— **射程只到 `float` 與其子類**，`np.float32` 的 nan、`pd.NA`、`Decimal("NaN")` 會照 `str()` 判成非空；production 的名稱欄一律是 HTML 文字，碰不到這些型別，只登記不改（#967 第三修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2））；**且回應的最終網址（`.url`）主機是 MoneyDJ 已知主機、代碼參數 `a`（不分大小寫）等於請求代碼**——不符或取不到 `.url` 都不採用（#967 修正輪，稽核 G-D；嘗試紀錄另記 `final_url`、`redirect_count`）。兩張以上含該標籤的表（不論幾張非空）→ 不採用。信任模型同 A 鏈淨值取數（「代碼 → MoneyDJ 網址」即身分）。頁型不符時 title 仍帶基金名稱但表內四欄全空 → 不採用，**不改用 title 取值**。ok 結果的 `binding` 改為 `{method: "requested_code_populated_name_table", identity_confirmed, name_table_count, populated_name_table_count, name_nonempty, code_in_label_table, code_in_page_text}`；後兩鍵是舊條件，**降為附加資訊、值照實**（真實頁面皆 False）。L2 `exp_profile._bound` 改看新判準的欄位（`is True`；`name_table_count`、`populated_name_table_count` 皆須為 int 1，後者 #967 修正輪補）。~~(u) 的「表格內未見代碼」閘門自此不用（(u) 原文不改，以本條為準）。~~ → (n)、(u)、(x)、(z) 被推翻的句子已就地劃線並指回本條（#967 修正輪起，稽核 G-H、G2；(z) 為第二修正輪補）。
  - **錯誤分類據實**（L1 新增 status；L2 對應）：頁面 200 但不符判準（空殼、「無資料」、頁型不符的空表、兩張以上名稱表、名稱自相矛盾或佔位字、最終網址不符或取不到、~~200 但內文空白~~）→ `unrecognized_page` → 畫面 ⬜「MoneyDJ 頁面無法確認是本檔：<逐網址原因>」，**不是** ⛔；四個網址全部 404 → `not_found` → ⬜；只有取不到（網路錯誤、逾時、403／407／429、5xx、host 冷卻中、非預期例外，以及 **200 但內文空白**——#967 修正輪總管裁定：沒讀到內容不能說不是本檔，與 FundClear 一致）才是 `failed` → ⛔。⛔ 的原因只列**取不到**的那幾筆嘗試（L1 `failure_reason`；404 不是失敗、不列），名稱／成立日期／配息三格與幣別格的失敗摘要都用它（#967 修正輪，稽核 G-C）。沒有任何網址 ok 時依序判：任一網址取不到 → `failed`（沒讀到的那一頁可能正是本檔）；否則任一網址回來了但不符 → `unrecognized_page`；否則 → `not_found`。後兩者與 `failed` 一樣只進 5 分鐘失敗記憶、不進 1 小時成功快取（維護頁、暫時 404 可能是短暫的）。MoneyDJ 仍不判 `not_listed`。
  - **TDCC：(x) 有答案了** —— 3-2 清單（5,295 列）用另一套代碼（例 `GLIACU`、`AGIF-FVGM`），探測的代碼在全部欄位 0 命中。清單取得成功、代碼 0 命中 → 新 status `code_unmapped`，L2 幣別歸類「代碼無法對照（TDCC 清單使用不同代碼體系）」，不再叫「未收錄」；幣別格 ⬜ 的標頭也由 ~~「各來源未提供幣別／未收錄」~~ 改為「各來源未取得幣別」（細項照舊逐來源寫）。attempt 的 detail 依清單實際有的代碼欄據實寫（探測報告的欄名清單**沒有**「境外基金代碼」欄，~~「兩欄 0 命中」~~ 不實）。**不以基金名稱模糊比對去找對應。** TDCC 自此對 MoneyDJ 代碼形同不提供幣別；要讓 TDCC 成為幣別來源，需要一份代碼對照（新資料源或新對照表），屬新需求，本條不做。
  - **待查：FundClear `GetFundBasicInfo` 9/9 `JSONDecodeError`（回應非 JSON）。** 報告沒有存回應本文，原因未知（可能是直連被擋回 HTML、端點改版、或需要特定標頭）；直連路徑，production 經 NAS 代理是否相同未驗。本 PR 不修 FundClear，探測腳本也沒有加存失敗本文（#967 修正輪只改了探測腳本的判準欄名，見下）；**下一次探測應保存失敗回應的前 2 KB**（狀態碼、Content-Type、本文開頭）再判。
  - **登記：tcbbankfund 子網域兩頁型對~~所有代碼~~本次探測的 9 個代碼（含 8 個真實代碼）都 404。** 只登記，不改取數順序；是否因直連造成未驗。現況每檔多兩個必然 404 的請求。
  - **未驗**：production 經 NAS 代理的回應是否與直連相同；MoneyDJ 對不存在的代碼是否**永遠**不回某一檔的頁面（只有一個負控代碼、一次探測）；~~L1 未檢查回應的最終網址（報告各頁 `redirect_history` 皆空，但正式函式沒有據此設防）。~~ → #967 修正輪已設防（見上）；~~仍未驗的是 production 經代理時 `.url` 是否照實反映最終網址（測試替身照 requests 的 `Response.url` 語意寫）。~~ → 兩組稽核讀碼結論：production 經 NAS 代理（CONNECT 隧道）與直連時 `.url` 都等於請求網址，新規則~~不會誤殺~~**不會因代理（CONNECT）或直連路徑誤殺**（#967 第二修正輪，有意識的更正，不是漏刪；決策者：AI 總管；「因路徑」的限定為第三修正輪補，稽核 G2）。⚠️ 若 MoneyDJ 日後把基本資料頁轉址到 `MONEYDJ_HOSTS` 以外的主機，~~**所有基金都會變成 `unrecognized_page`（⬜）**~~ → 補前提（#967 第四修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2 複驗 `8c27f8c`）：**轉址目標回 200、且其餘網址為 404 或不符時**，所有基金都會變成 `unrecognized_page`（⬜）；~~若轉址目標連不上或回非 200，該筆是 `http_failed`，整體判 `failed`（⛔）。兩種情形都持續到更新主機清單為止~~ → 上句不完全正確（#967 第五修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2 N-2）：requests 會自動跟隨轉址，`infra.proxy.fetch_url` 拿到的是**轉址目標**的最終狀態碼，而 404 在那裡分類成 `not_found`、不是一般失敗。據實分三種：(1) 目標回 200 → 該筆 `unrecognized_page`（⬜）；(2) 目標回 404 → 該筆 `not_found_404`，其餘網址也 404 時整體 `not_found`（⬜「…皆 404」）；(3) 目標回 403／500 或連不上 → 該筆 `http_failed`，整體 `failed`（⛔）。三種都持續到更新主機清單為止。（確認方式：讀 `fetch_url` 的 `_fail_kind` 分類與 `declared_profile` 對 kind 的處理，另以真 `requests.Session` ＋假 transport 實跑 200／404／403／500／連不上五種目標，結果與上列一致；腳本未進 repo。）（#967 第三修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2）。**仍未驗的是 NAS 上 Squid 的真實設定**（`ssl_bump`／`url_rewrite` 是否啟用）。~~若啟用，代理可能改寫網址，L1 會判「不符」，偏保守的一側。~~ → 舊句只寫了一個方向，風險其實分兩種（requests 的 `Response.url` 只反映**客戶端看得到的轉址**）（#967 第三修正輪，有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G2）：(1) Squid 以 302 等轉址狀態回應（`url_rewrite` 回轉址）→ `.url` 會變 → 判不符，**偏保守**；(2) Squid 靜默改寫（`url_rewrite` 的預設方式，搭配 `ssl_bump` 才看得到 HTTPS 網址）→ 客戶端 `.url` 仍是請求網址 → **最終網址檢查看不出來**，取到的可能是別頁，只剩名稱表判準把關，**偏寬鬆**。另據讀碼：代理模式下 `infra/proxy.py::fetch_url` 是 `_verify = not bool(_proxy)`，即**走代理時不驗憑證**（降級直連時才 `verify=True`），所以 `ssl_bump` 不會因憑證不符被擋下 —— 情形 (2) 在技術上不會被客戶端擋住。`_final_url_problem` 不驗路徑與頁型（路徑由名稱表判準把關）；`a` 值只收 ASCII（非 ASCII 一律判不符），前後空白照舊去除。
  - ~~**語意衝突（文字上不衝突）**：平行的 #966 有一條契約測試以舊形狀 `binding = {"code_in_label_table": True}` 當 MoneyDJ 替身；本條合併後該替身會被判「身分未核實」，期望值 `meta:MoneyDJ+TDCC` 會變成 `meta:TDCC`。後合併者須把該替身改成新形狀（`binding` 帶 `method`／`identity_confirmed`／`name_table_count`／`populated_name_table_count` 等鍵）；若 #966 有走真 L1 的 MoneyDJ 替身回應，也要補 `.url`（否則判「取不到回應的最終網址」）。~~ → 舊句在寫下當時為真，被推翻的是它的前提（#966 替身仍用舊形狀 binding）（#967 第二修正輪，有意識的更正，不是漏刪；決策者：AI 總管）：#966（`842bffd`）的契約替身已改成回 `not_listed`、不依賴身分判準形狀；本 PR 的 L2 對 MoneyDJ 仍收 `not_listed`，**不衝突**（三方合併樹經稽核實跑通過）。
  - **登記：MoneyDJ L1 已不產出 `not_listed`，L2（`exp_profile._L1_STATUSES`）仍收它。** 若日後收緊成不收，必須同時改 #966 的契約替身，否則它會變成「L1 回傳型別不符」→ ⛔。
  - **探測腳本欄名（#967 修正輪）**：`scripts/probe_moneydj_basic_page.py` 的 `would_be_ok_now` 改名 `would_be_ok_old_rule`（它算的是舊判準，名字說「現在」會誤導），另加 `identity_rule`（`_identify_name_table` 的結果：problem、張數）與 `would_be_ok_identity_rule`；不含最終網址檢查（腳本分析的是已存下的 HTML）。
  - **歷史註記**：本條本體 commit `a106c23` 單獨檢出時 `tests/test_v2_tables_settings_store.py` 會有一條紅（那行修正在其後的 merge commit `682f4a5` 內）；歷史不改寫，只在此登記。

- (ab) **Q7 實作現況（exp 正式頁，#966；2026-10-14；決策者：AI 總管；本條只追加，6.1 表內 Q7 原句未改）。**
  - 6.1 Q7 的「配息幣別與淨值幣別不同時顯示不適用」已在 exp 正式頁落地，並依總管 2026-10-14 裁定**只看配息比窗口**：
    資料層（`services/v2_tables/nav_dividend.py`，meta 模式）把「配息宣告的幣別認得出、但與標籤不同」分成扣下代碼 `div_ccy_differs`
    （認不出的仍是 `ccy_conflict`），並在該代碼的 provenance 交出衝突各筆的除息日（`conflict_ex_dates`）；
    畫面層在至少一筆落在配息比窗口內時畫 `⬜ 不適用：配息幣別與淨值幣別不同`，只在窗口外或取不到日期時畫 `⬜ 資料未備`。
  - hld（持倉手填）路徑不產生 `div_ccy_differs`、也不附加衝突除息日；黃金檔照過。
  - 本輪不拿窗口內同幣別的配息去算配息比（衝突時整格不算）。
  - **2026-10-15 #966 修正輪 2 補註（稽核 P 必修；決策者：AI 總管；上列各句未改）**：`div_ccy_differs` 這一支提早回傳，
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

## 附錄　回修對照（第一版 → 本版）

第一版未曾提交，本附錄保留被改掉的舊表述，供複驗組逐條比對。

⚠️ **本段（第一輪）為轉述**：下表「第一版的舊表述」欄有一部分是概括，不是逐字原句（例：B1、B2、B9、B10 列）；逐字原句可由第一版檔案比對。第二輪、第三輪兩段一律貼逐字原句。

| 稽核編號 | 位置 | 第一版的舊表述 | 本版 |
|---|---|---|---|
| B1 | 前言、3、5、6.1 Q11 | ~~第 3 節寫成既定結論；第 5 節沒有「不碰舊 repo 的 `.py`」~~ | 3 改為待裁示提案；5 第 1 條；Q11 |
| B2 | 2.6、3.1、3.2 | ~~3.2 以「表數最少、七鍵有五鍵已有 L1」為由把 mkt 排第一、alo 排第二~~ | 新增 2.6 逐欄處置；3.1 mkt 列補 `leading_index`；3.2 重排並改寫理由 |
| B3 | 3.3 第 6 步、6.1 Q12 | ~~「本地資料庫鏡像」列在自評過度設計「先不做」~~ | 移出第 6 步，改送 Q12 |
| B4 | 4.2 | ~~「exp 的逐檔資料只在使用者勾選『對照』或展開單檔時才抓」~~ | 改為限縮母體，併入 Q6 上 |
| B5 | 4.2、4.4 | ~~「新增的轉換層不得自己再疊一層快取」~~ | 補 Sheets 配額風險；4.4 寫明快取分層 |
| B6 | 4.9、6.1 Q13 | ~~原文照印，未提金鑰外洩~~ | 新增 4.9 與 Q13 |
| B7、A5 | 3.5 | ~~「網路套件在整個 `ui_v2/` 仍然全擋」~~；~~「mkt 是五頁裡唯一『隔離靠自律』的一頁」~~ | 現況逐頁照實寫；改法改為 AST fail-closed 逐檔白名單 |
| B8 | 2.0、3.4 | ~~「接真資料只需要產出一份與 fixtures 同形的 dataset，`logic.py` 原則上不動」~~ | 3.4 逐項列出並判定是否需草稿 |
| B9 | 1.1、1.3、2.2、Q4 | ~~未列 `_Ledgers`、`_T7_State`、`_持倉總覽`~~ | 補列；出入 7 登記 `_norm_float`；Q4 重寫 |
| B10 | 6.1、6.2 | ~~Q3、Q6、Q7、Q9 沒有寫成「我建議 X，理由 Y」；Q3、Q10 技術半題送客戶~~ | 四題改寫成「我建議 X，理由 Y」；技術半題移入 6.2 |
| B11 | 前言 | ~~「本文件不改任何 `.py`，不改 44（已凍結），不改任何測試或基線」~~；~~「以上改法是規劃，本輪沒有改任何測試」~~ | 照實寫出 `_MD_DOCS` 的改動 |
| B12 | 1.1、2.7 | ~~淨值累積與選股池的 TTL「本組未查」~~；~~「沒有任何現成的持久化實作」~~；~~「沒有一張可讀寫的設定表」~~ | 補上實際快取；兩句全稱句改為分類敘述並附指令 |
| A1 | 1.1、4.4 | ~~`fetch_usdtwd_series`「只快取成功結果」~~ | 寫明拋例外那一支會被快取 10 分鐘 |
| A2 | 1.3、2.3、2.6、4.6 | ~~只提 Allianz 預設 TWD~~ | 補 USD 預設與名稱推測修正，並規定轉換層不收 |
| A3 | 1.1、2.8、3.3、4.3 | ~~未提 `fetch_nav` 退回舊序列~~ | 登記為「看起來像成功的舊資料」 |
| A4 | 1.4 | ~~「`fund_orchestration.py` 內的各 `_src_*` 內部來源」~~ | 改為 `repositories/fund/sources.py`，附計數指令 |
| 建議 | 7 | ~~「本文件未經第二組獨立複驗」~~ | 改寫為稽核狀態 |

### 第二輪回修（第二版 → 本版）

每一條貼第二版的原句（加刪除線），不轉述。沒有舊句可貼的（純新增）不列入；純新增的有：2.6 的 `dividend.ccy` 列、3.3 的 `_` 分頁讀取列、3.5 末段「第 9 條能不能成立」、6.3 整節。

- **A3/N4**｜1.1 MoneyDJ 列｜第二版原句：~~這份序列非空、所以**被 `_daily_cache` 當成成功結果快取到當日結束** —— 見 4.3「看起來像成功的舊資料」。~~
- **建議（選股池壞檔）**｜1.1 選股池列｜第二版原句：~~（`pool_backend_status` 會回 `"local"` 供畫面警告） |~~
- **建議（P-NDCCACHE-1）**｜1.1 FinMind 列｜第二版原句：~~**失敗結果（帶 `error` 欄的 dict）也會被快取 15 分鐘**（已登記為 `EXCEPTIONS.md` 的 `P-NDCCACHE-1`）~~
- **N4**｜1.4 乙類｜第二版原句：~~`fetch_nav`（空 Series；另有退回舊序列那一支，連「失敗」都看不出來，見 4.3）~~
- **建議（draft_rules）**｜2.0 exp 列｜第二版原句：~~`{dataset, compare_checked, watch_checked}`；~~
- **建議（draft_rules）**｜2.0 exp 列｜第二版原句：~~**兩組勾選狀態是 UI 狀態，不是資料**~~
- **建議（inception_date）、N3**｜2.2 fund_profile 段｜第二版原句：~~`fund_profile`（本頁只用 `inception_on`）：Allianz 解析路徑有 `inception_date`；其他來源本組沒有逐一查。~~
- **建議（inception_date）**｜2.3 表｜第二版原句：~~`inception_date`（目前只在 Allianz 解析路徑看到）~~
- **N2**｜2.6 表 `last_synced_at` 列｜第二版原句：~~| `holding.last_synced_at` | 只有 `_持倉總覽` 的更新時間；其他來源只能用讀取時間 | 技術題 T2，總管自決：**不得**以讀取時間冒充對帳時間；讀不到 `_持倉總覽` 時不寫 | 同上 |~~
- **N7**｜2.6 表幣別列｜第二版原句：~~| `nav.ccy`、`dividend.ccy` | MoneyDJ 不給；FundClear 路徑有 `attrs["currency"]`；持倉列有使用者手填幣別 | 技術題 T3，總管自決：只接受來源自報或使用者手填的幣別，並在列上可追溯來自哪一個；**預設值、名稱推測值一律不收** | 兩者都沒有的基金，淨值與配息不寫列 |~~
- **N3**｜2.6 表 dividend_policy 列｜第二版原句：~~裁示前 `fund_profile` 整列不寫 ⇒ exp 候選清單為空 |~~
- **B**｜2.8 表｜第二版原句：~~| 舊資料不得冒充新資料 | `CLAUDE.md` §1、§2.4 | `fetch_nav` 退回舊序列（4.3）、快取命中的舊結果，其 `fetched_at` 必須是原本那次取得的時間，不得以查詢當下覆寫 |~~
- **N2**｜3.1 alo 列｜第二版原句：~~`holding` 的 `opened_on`、`cost_orig_ccy`、`units_shares`；~~
- **N3**｜3.1 hld 列｜第二版原句：~~`fund_profile.inception_on` | 讀持倉 |~~
- **N2**｜3.2 alo 列｜第二版原句：~~| 3 | alo | Q4、Q8；市值基準另需 Q9 | 依 2.6，Q4 裁示前每一列持倉都寫不進去，**整頁只剩空狀態**。Q4 裁完後，成本基準只需要 `cost_twd` 與 `bucket`，比 hld 少淨值序列與配息 |~~
- **N3**｜3.2 hld 列｜第二版原句：~~| 4 | hld | Q4、Q5、T3 | 沿用 alo 的持倉轉換，再加淨值序列與配息；`div_kind` 只讓 `HLD-8` 那一欄誠實顯示不適用 |~~
- **建議（先例）**｜3.3 先例段｜第二版原句：~~既有先例，照實寫：`ui/views/page_02_health.py` 本身只 import `services/**` 與 `ui.helpers`，檔頭自陳「本檔禁 import `repositories/**`」；**但它呼叫的 `ui.helpers` 模組會碰到 `repositories`**（例：`ui/helpers/fund_grp_health/switch_advisor_section.py` 內 import `repositories.pool_repository`、`repositories.portfolio_perf_repository`），所以那一頁是「本檔不直接 import」，不是「整條呼叫鏈不經過 L1」。方案 A 若要比它嚴，隔離守衛就要看整條鏈，見 3.5。~~
- **N6**｜3.3 模組切分表 source.py 列｜第二版原句：~~| `ui_v2/<頁>/source.py`（新，每頁一檔） | L3 | 組出該頁 `build_page_model` 需要的資料參數；接存檔與重新取數的後端 |~~
- **N6**｜3.3 模組切分表示範入口列｜第二版原句：~~| `ui_v2/app_<頁>_demo.py`（新，每頁一檔） | L3 | 示範與測試入口，唯一可以餵 fixtures 給 `page.py` 的地方 |~~
- **N5**｜3.3 第 3 步資料流｜第二版原句：  ~~→ L1 repositories/...（既有快取）~~
- **N5**｜3.3 第 3 步資料流｜第二版原句：  ~~→ L3 ui_v2/<頁>/source.py（組參數；Sheets 讀取的短期快取放這一層，見 4.4）~~
- **N6**｜3.3 第 4 步｜第二版原句：~~**第 4 步｜依賴方向**：`ui_v2.<頁>.page` → `ui_v2.<頁>.source` → `services.v2_tables` → `repositories.*` → `infra.*`／`shared.*`。~~
- **N6**｜3.3 第 5 步｜第二版原句：~~- **正式路徑不得呼叫 fixtures**。fixtures 只能經 `app_<頁>_demo.py` 與測試進入 `page.py`，示範模式照舊標示示意值。~~
- **A、B**｜3.3 第 5 步｜第二版原句：~~- `fetch_nav` 退回舊序列（4.3）：轉換層要能分辨這一支，把它標成舊資料或當成失敗，不得當成當日即時值交出去。~~
- **N6**｜3.4 第 1 項｜第二版原句：~~| 1 | 資料從哪來 | 五頁 `page.py` 各自呼叫 `fixtures` | 正式入口改由 `source.py` 提供；fixtures 只經 `app_<頁>_demo.py` 進來 | 否（不改畫面） |~~
- **建議（draft_rules）**｜3.4 第 2 項｜第二版原句：~~| 2 | 資料與 UI 狀態拆開 | hld 的情境帶 `fields`（輸入欄狀態）；exp 的情境帶 `compare_checked`、`watch_checked`；hld 的 `open_fund` 另由 `st.session_state` 傳 | 正式路徑的 UI 狀態只來自 `st.session_state` 與 `user_setting`，`source.py` 只交資料 | 否 |~~
- **建議（global_refresh_all）**｜3.4 第 4 項｜第二版原句：~~| 4 | 重新取數後端 | 無 | 經 L2 包一層清快取。⚠️ 兩個候選行為差很多：`infra/cache.py::clear_all_caches` 只清已登記的 TTL 快取；`global_refresh_all` 另外清 `st.cache_data`、磁碟快取，**還會刪 `st.session_state` 裡的鍵**。兩者清的都是**整個行程**的快取，若與舊 `app.py` 同行程，會連帶清掉舊分頁的快取 | 否；但選哪一個會影響使用者按下去之後看到什麼，列技術題 T5 |~~
- **C**｜3.5 現況表 hld 列｜第二版原句：~~| hld | `tests/ui_v2/test_hld_logic.py::test_logic零streamlit與零舊repo_import`、`test_fixtures零網路字表` | 前者只掃 `logic.py`；後者掃 `logic.py`、`fixtures.py`、`theme.py` | 字面子字串比對 | **不會**；`page.py`、`app_hld.py` 目前也沒有被任何 import 守衛掃到 |~~
- **C**｜3.5 現況表 exp 列｜第二版原句：~~| exp | `tests/ui_v2/test_exp_logic.py::test_logic與fixtures與theme都沒有import_streamlit或舊repo或網路` | `logic.py`、`fixtures.py`、`theme.py` | 字面子字串比對 | **不會**；`page.py`、`app_exp.py` 同上 |~~
- **C**｜3.5 結論｜第二版原句：~~結論：五頁的守衛**各自不同、射程不一**，沒有一頁的守衛會自動把新增檔納入。~~
- **N6**｜3.5 改法第 1 點｜第二版原句：~~- 五頁一律改成**同一支 AST 掃描、fail-closed 的逐檔白名單**：掃描母體取「`ui_v2/<頁>/` 底下全部 `.py` ＋ 該頁 `app_*.py`」，而不是寫死的清單；每一檔只能 import 它白名單裡的模組，**不在白名單就紅**。~~
- **N6**｜3.5 改法第 2 點｜第二版原句：~~- 白名單的形狀：只有 `page.py` 可以 import 本頁的 `source`；只有 `source.py` 可以 import `services.v2_tables`（逐模組列名，不開整個 `services`）；`page.py` 不得 import `fixtures`，只有 `app_<頁>_demo.py` 與測試可以；網路套件（`_NET_ROOTS` 那一組）在 ui_v2 內一律不在白名單上。~~
- **A、B、N4**｜4.3 看起來像成功的舊資料｜第二版原句：~~- **看起來像成功的舊資料**：`fetch_nav` 即時網址全敗時退回 `cache/nav/<代碼>.json`，這份非空序列被 `_daily_cache` 當成成功結果快取到當日結束。它的 `attrs` 帶 `supports_annualized` 旗標，只在序列稀疏或過期時為否。對 ui_v2 的要求寫在 2.8 與 3.3 第 5 步。~~
- **建議（P-NDCCACHE-1）**｜4.4 第 1 點｜第二版原句：~~（15 分鐘，`P-NDCCACHE-1`）~~
- **N5**｜4.4 快取分層｜第二版原句：  ~~- Sheets 讀取目前沒有可用的快取（`load_all_policies_v2` 無），而 4.2 的配額問題又必須解決：快取放在 **L3 的 `source.py`**，以「目前登入者＋試算表 ID」為鍵、短 TTL、**只快取成功結果**，並在「存檔」或「重新取數」時清掉。放 L3 的理由：`gspread.Client` 不可雜湊（`load_all_policy_worksheets` 自陳），而使用者身分只在 L3 取得到。~~
- **N7**｜4.6 表｜第二版原句：~~| 沿用持倉幣別 | 把 `nav.ccy`、`dividend.ccy` 直接抄持倉列的幣別，是一種預設值：配息幣別可能與計價幣別不同。第一階段處置見 2.6 |~~
- **N6**｜4.10｜第二版原句：~~（`ui_v2/<頁>/source.py`、`ui_v2/app_<頁>_demo.py`、`services/v2_tables/`）~~
- **N6**｜5 第 9 條｜第二版原句：~~| 9 | 不刪 fixtures，不改既有 ui_v2 測試的斷言 | 既有測試與示範模式依賴它們 |~~
- **N8**｜6.1 Q3｜第二版原句：~~| Q3 | 日頻行情（VIX、匯率）的公布日可否訂為「公布日＝觀測日」；來源不給公布日的月頻指標（國發會景氣指標），第一階段是否接受「資料未備」 | `44` 規定公布日不可空，跨期比較只能用它；這兩條是資料語意規則 | 我建議**兩條都同意**，理由：收盤行情在收盤當下即公開、事後不回溯修正，這條規則不會捏造時點；景氣指標若硬給一個固定延遲天數就是捏造公布日，寧可誠實顯示資料未備。FRED 的公布日屬技術題 T1 |~~
- **N1、N2**｜6.1 Q4｜第二版原句：~~| Q4 | 持倉的「持有起始日」「原幣成本」「單位數」與保單的名稱、發行單位、已繳保費、生效日、狀態、幣別，要怎麼補？ | 照 `44` 現行規定，缺任一不可空欄的持倉與保單整列不顯示 ⇒ alo、hld 兩頁只剩空狀態 | 我建議**在客戶的保單試算表每張分頁加「持有起始日」欄、把「持有單位數」「平均買入單位成本」改為必填，另開一張保單資料分頁放保單六欄**，理由：`_Ledgers` 雖然推得出持有起始日，但 v2 schema 已不維護它，且它的空欄會被算成 0；`_持倉總覽` 沒有持有起始日、也沒有讀取函式；只有在來源端補欄，才不必改凍結的 `44`、也不必讓程式去猜 |~~
- **N7**｜6.1 Q5｜第二版原句：~~| 我建議**接受**，理由：`44` 4.3 已定義 `unknown` 與它的畫面；補來源違反第 5 節第 10 條 |~~
- **建議（get_fx_rate_by_date）**｜6.1 Q9｜第二版原句：~~| Q9 | 非美元計價的持倉在「市值基準」下怎麼換算？ | `44` 只定義美元匯率鍵 | 我建議**新增對應幣別的匯率鍵，資料走既有的 `services/fund_service.py::get_fx_rate_by_date`／`get_latest_fx`**，理由：已有取數、不新增資料源；不新增的話這些持倉在市值基準下只能顯示不適用 |~~
- **建議（Q10 建檔）**｜6.1 Q10｜第二版原句：~~| Q10 | 同意在客戶的 Google 帳號新建一本試算表，存放使用者設定與取數紀錄嗎？ | 會在客戶帳號建立新檔案 | 我建議**同意，並比照選股池獨立一本**，理由：不與持倉試算表混用，避免動到客戶的持倉資料；分頁怎麼切屬技術題 T4 |~~
- **N4**｜6.1 Q11｜第二版原句：~~| Q11 | 放寬舊樹檔案邊界：可否新建 `services/v2_tables/` 與設定存檔的 L1 模組，並對以下既有檔做最小改動？（`repositories/policy/v2.py`：兩個讀取函式交出失敗分頁名；`repositories/macro/fred.py`：`fetch_fred` 新增錯誤旁路輸出與 vintage 取數；`repositories/macro_tw_local_repository.py`：公開領先與同時指標；`repositories/fund/nav_metrics.py`：`fetch_nav` 標示退回舊序列那一支） | 交接檔 §12 常設規矩「不碰舊 repo 的 `.py`」 | 我建議**同意「新增檔可以、既有檔只做上列逐項點名的改動」**，理由：不改既有檔，1.4 的乙、丙兩類錯誤就無法誠實呈現，會違反 `44` 對系統錯誤的要求；逐項點名則讓每一處改動都有客戶簽名，不會變成空白授權 |~~
- **N2**｜6.2 T2｜第二版原句：~~| T2 | `holding_id` 的組法；`last_synced_at` 不得以讀取時間冒充 | 組法寫死、可重現 |~~
- **N7**｜6.2 T3｜第二版原句：~~| T3 | `nav.ccy`、`dividend.ccy`、`is_estimated` 的取值規則 | 只收來源自報或使用者手填，並記錄出處 |~~
- **建議（global_refresh_all）**｜6.2 T5｜第二版原句：~~| T5 | 「重新取數」用 `clear_all_caches` 還是 `global_refresh_all` | 兩者都會清整個行程；須先確認部署形態（4.8） |~~
- **建議**｜7 稽核狀態｜第二版原句：~~- **稽核狀態**：本文件第一版已經兩組獨立稽核一輪（架構範圍組、事實證據組，合計必修 17 筆）；本版為回修版，回修內容待複驗。回修對照見附錄。~~

### 第三輪回修（第三版 → 本版）

每一條貼第三版的原句（加刪除線），不轉述。純新增、沒有舊句可貼的：3.5 第 9 條段新增的第 5 點、4.2「連按重新取數會繞過退避」、4.7 第 4 點、6.3 的 E-8 列與「E-8 為什麼選補旁路」段、附錄第一輪的「本段為轉述」標註。

- **R1**｜1.1 Google Sheets（持倉／保單）列｜第三版原句：~~、`repositories/policy/v2.py::load_all_policy_worksheets`、~~
- **R4**｜3.3 模組切分表 source.py 列｜第三版原句：~~| `ui_v2/<頁>/source.py`（新，每頁一檔） | L3 | 組出該頁 `build_page_model` 需要的資料參數；接存檔與重新取數的後端。**只由 `app_<頁>_live.py` import，`page.py` 不 import 它**：`page.py` 若 import 它，會把 `services`→`repositories`→`requests` 整條鏈帶進既有的 `test_*_page.py`，而交接檔 §2 記載系統 lane 的直譯器沒有 `requests` |~~
- **建議（_APP 回填）**｜3.5 第 9 條段第 1 點｜第三版原句：~~- 既有測試以 `_APP` 指向 `ui_v2/app_<頁>.py`（alo、exp、hld 三支 `test_*_page.py` 本組有看到；mkt、set 兩支本組沒有逐一確認），`tests/ui_v2/test_hld_logic.py` 讀 `app_hld.py` 的 docstring 比對情境清單，`ACCEPTANCE.md` 列的啟動指令也是 `app_<頁>.py`。示範入口留在原檔名，這些引用不必改。~~
- **R4、建議（條件 5）**｜3.5 第 9 條段第 3 點｜第三版原句：~~- 成立的條件有四條，缺一不可：(1) `app_<頁>.py` 與它的 docstring 不動；(2) `page.render` 新增的載入參數是選填、預設行為與現在逐字相同；(3) `page.py` 不 import `source` 或 `services`（否則 hld、exp 的字面守衛會紅，系統 lane 也會缺 `requests`）；(4) `logic.py` 的示意字樣開關預設為開。~~
- **R5**｜3.5 第 9 條段（新增一點，無舊句）｜第三版原句：~~- 在這四條下，本組判斷第 9 條成立；這是讀程式碼推得的，本組沒有實際改一版去跑。~~
- **R1**｜4.4 快取分層｜第三版原句：  ~~- Sheets 讀取目前沒有可用的快取（`load_all_policies_v2` 無），而 4.2 的配額問題又必須解決：快取放在 **L1**，比照 `repositories/policy/v2.py::load_all_policy_worksheets` 的 60 秒手動快取先例（`gspread.Client` 不可雜湊，所以用模組層 dict），但鍵要改成「登入者＋試算表 ID」，不能只用試算表 ID —— OAuth 模式下不同登入者的讀取權限不同；**只快取成功結果**，「存檔」或「重新取數」時清掉。**不放 L3**：v3 `01` 規定 UI 層不得私自存放原始資料，而 `EX-UICACHE-1` 的射程只到 `ui/**` 的 `@st.cache_data`，ui_v2 不在其內。~~
- **建議（fetched_at 例外）**｜4.4 最後一點｜第三版原句：~~- `fetched_at` 必須取自 L1 回傳，不能在 L2 用當下時間覆寫 —— 快取命中時覆寫會讓舊資料看起來是新的。~~
- **R3、R6**｜6.1 Q4｜第三版原句：~~| Q4 | 持倉的「持有起始日」「原幣成本」「單位數」「最後對帳時間」（**什麼算一次對帳**），以及保單的名稱、發行單位、已繳保費、生效日、狀態、幣別，要怎麼補？ | 照 `44` 現行規定，缺任一不可空欄的持倉與保單整列不顯示 ⇒ alo、hld 兩頁只剩空狀態。⚠️ **資料遺失風險**：若把新欄加在既有保單分頁，`repositories/policy/v2.py::load_all_policies_v2` 讀取時只保留 `ALL_COLS_V2` 那 10 欄，新欄會被丟掉；更嚴重的是舊分頁的保單編輯器存檔時走 `write_policy_v2`，它先 `ws.clear` 整張分頁、再只寫回 10 欄 —— **客戶填在新欄的資料，舊畫面存一次檔就被清掉，救不回來** | 我建議**客戶在同一本試算表另開一張以 `_` 開頭的分頁（暫名 `_持倉補充`），以「保單編號＋基金代號」為鍵，放持有起始日、原幣成本、單位數、最後對帳時間四欄；保單六欄另開一張 `_保單資料`**。理由：(1) 以 `_` 開頭的分頁會被 `load_all_policies_v2`、`load_all_policy_worksheets`、`list_policy_worksheets` 跳過，舊編輯器不讀它、也不寫它，資料不會被清掉；(2) 不必改 `ALL_COLS_V2` —— 改它等於改舊分頁的存檔行為，而且改好之前任何一次舊畫面存檔都會清資料，風險落在客戶身上；(3) 「最後對帳時間」由客戶每次對帳時自己填，不由程式以讀取時間冒充。把 `ALL_COLS_V2` 擴成 14 欄並列入 Q11 是另一個做法，本組判為較差，理由同 (2)。`_Ledgers` 推得出持有起始日，但 v2 schema 已不維護它、空欄會被算成 0；`_持倉總覽` 沒有持有起始日、也沒有讀取函式 |~~
- **R1**｜6.3 E-1｜第三版原句：~~| E-1 | `repositories/policy/v2.py::load_all_policies_v2`、`load_all_policy_worksheets` | 交出被略過的分頁名 | 接 alo、hld 時 | 持倉無聲少一張保單，配置比重算錯 |~~
- **R2**｜6.3 刻意不列入｜第三版原句：~~**刻意不列入的**：`fetch_nav`（退回預存舊序列那一支已可由 `attrs` 判讀，4.3）；`ALL_COLS_V2`（Q4 建議另開 `_` 分頁，理由見 Q4）；`fetch_usdtwd_series`（已是 1.4 甲類）。~~
- **建議**｜7 稽核狀態｜第三版原句：~~- **稽核狀態**：本文件已經兩組獨立稽核兩輪（架構範圍組、事實證據組；第一輪必修 17 筆、第二輪必修 11 筆）；本版為第二輪回修，回修內容待複驗。回修對照見附錄。~~

### 第四輪（客戶裁示回填）

本輪只回填客戶裁示並新增第 8 節；被改掉的原句逐字貼在下面。純新增、沒有舊句可貼的：6.1 各題末尾的裁示、6.1 前言的裁示說明、配息頻率對照表、第 8 節。

- **回填（直接修正）**｜5 第 9 條｜原句：~~既有測試與示範模式依賴它們；成立的四個條件見 3.5 |~~
- **回填**｜7 稽核狀態｜原句：~~- **稽核狀態**：本文件已經兩組獨立稽核三輪（架構範圍組、事實證據組；第一輪必修 17 筆、第二輪 11 筆、第三輪 6 筆）；本版為第三輪回修，回修內容待複驗。回修對照見附錄。~~

### 第五輪（稽核必修 2 筆）

- 6.1 對照表規則 1｜原句：~~1. 接上真資料後，遇到表上沒有的寫法就不寫入，並登記這個新寫法（寫進 `fetch_log` 的訊息，讓 set 頁看得到）。~~
- 6.1 對照表規則 2｜原句：~~2. 每季回查一次，把實際遇到的寫法補進本表；補表時照本文件體例，舊表劃線保留。~~
- §8 查證方式｜原句：~~走訪 `calc_metrics` 內的全部 `return`，最後那個 `dict(...)` 的關鍵字參數裡沒有 `div_freq_n`，其餘 `return` 屬巢狀函式或非 dict；~~

### 第六輪（§8 稽核登記回填）

本輪只在第 8 節新增「2026-09-26 稽核登記的程式小項」(d)~(h) 與 (c) 的狀態更新，沒有改掉任何原句，所以沒有舊句可貼。上一輪的 (a) 維持原樣。編號接在既有 (a)~(c) 之後，避免同一節出現兩個 (a)。

### 第七輪（客戶 2026-09-27 裁示回填：U1、U2、U3、U9）

本輪改動就地劃線保留在原處 ~~，不另貼原句~~（2026-09-27 更正，有意識的更正，不是漏刪；決策者：AI 總管；照本文件體例補貼原句於下）：6.1 Q4 (b) 的「只放這兩欄」、6.1 Q8 的「另開一欄」、6.1 Q4 末尾 U2 的「即 `load_all_policies_v2` 讀的那一本」。純新增：Q4 (c) 的 7 欄補註、Q4 末尾的 2026-09-27 裁示（U1～U4、U9）、Q8 末尾的更正說明、2.2 `policy` 段的 `DIRECT` 補註、2.6 `policy` 列的 U9 補註、第 8 節 (j)(k)。

- **U1**｜6.1 Q4 (b)｜原句：~~**(b) 持有起始日、最後對帳時間 → 另開一張 `_持倉補充` 分頁，只放這兩欄**，以「保單編號＋基金代號」為鍵；~~
- **U1**｜6.1 Q8｜原句：~~我建議**另開一欄**，理由：沿用「級別」會把類別名稱鎖死成兩種，與 `44` ALO-1「類別名稱一律由使用者新增與命名」不符。~~
- **U2**｜6.1 Q4 末尾｜原句：~~**U2**｜`_持倉補充`、`_保單資料` 兩張分頁都開在**保單那一本試算表**（即 `load_all_policies_v2` 讀的那一本），不另開試算表；~~
- **U2**（第二次更正）｜6.1 Q4 末尾｜原句已就地劃線（兩張分頁「開在保單那一本試算表」、以及「事實／總管裁定」那一段）；裁定移到 6.2 T6。
- 2.2 `policy` 段補註漏列的 `ccy`；4.10 加一行指向第 8 節 (j)；(j) 補出口與正控。
- **U2**（第二次更正）補貼 `c8c2fb0` 原句（含粗體）｜6.1 Q4 末尾｜原句：~~**事實**：舊 App 讀 session 的 `policy_sheet_id`（使用者選的那本；session 沒有時才補 secret `POLICY_SHEET_ID`，見 `ui/helpers/io/oauth_state.py::_sheet_id_secret` 與 `tests/test_tab3_sa_client_preference.py`）；排程腳本 `scripts/weekly_nav_backfill.py`、`scripts/weekly_switch_notify.py` 讀 `POLICY_SHEET_ID`，未設定時退回 `macro_weights_sheet_id`（另 `scripts/fetch_nav_cache.py` 是退回 `SHEET_ID`）；所以兩者**可能不是同一本**。**總管裁定（2026-09-27，技術裁定，不是客戶裁示；客戶的裁示只寫「保單那一本」）**：兩張 `_` 分頁的 L1 一律讀 secret `POLICY_SHEET_ID`，**沒有預設值、不退回其他本**，未設定就明確報錯（`CLAUDE.md` §1 fail loud）。~~
- **U2**（第三次更正，錯在總管派工單）｜6.1 Q4 末尾｜`b79e594` 原句：~~**U2**｜`_持倉補充`、`_保單資料` 兩張分頁都開在**保單那一本試算表**，不另開試算表； → **兩張 `_` 分頁必須與持倉同在 `POLICY_SHEET_ID` 那一本**（**2026-09-27 第二次更正，有意識的更正，不是漏刪**；決策者：AI 總管；依據：複驗指出原句是套套邏輯 ——「保單那一本」沒有說是哪一本，等於用自己定義自己。原句的用意〔兩張分頁不另開一本〕仍然成立，改寫後保留；被權衡掉的是它不可驗證的指代）；上文「以 `_` 開頭的分頁會被三個保單讀取函式跳過」就是以同一本為前提。~~（原句中客戶原文那半句另帶一層刪除線，刪除線不能巢狀，此處省去那一層；原文見 `b79e594`）。本輪：客戶原文恢復為現行文字並接「讀哪一本試算表見 6.2 T6（待客戶覆核）」；第二次更正的新句與說明改以刪除線保留；真正的套套邏輯句「上文……就是以同一本為前提」劃線改寫；上一輪劃線段拿掉的 `**` 粗體補回；6.2 T6 加註「待客戶覆核（交接本 5-3）」；1.1 總表 `:32`「細節見 4.1」後補 T6 指向。
- 1.1 總表 `:32`｜`b79e594` 原句：~~使用者在畫面上填的 `policy_sheet_id`（細節見 4.1）~~
- 6.2 T6｜`b79e594` 原句：~~| T6 | ui_v2 讀哪一本試算表（2026-09-27 由 Q4 U2 移入） |~~（只貼題目欄）
- 第五輪小修（2026-09-27，決策者 AI 總管；有意識的更正，不是漏刪）｜6.1 Q4 末尾：(1) 第三次更正說明裡「原句的用意」因果寫反，`c529837` 原句：~~原句的用意〔`_` 分頁要與保單分頁同一本，才會被讀取函式跳過、不被清掉〕~~，改為「原句的用意〔依據是 U2 要求同一本；放在同一本時，才需要靠 `_` 前綴讓讀取函式跳過、不被清掉〕」；(2) 格尾指向 T6 補「（待客戶覆核）」，選擇補註而不刪，因為它是劃線段之後唯一的現行指向，`c529837` 原句：~~→ **讀哪一本試算表：見 6.2 T6**。~~；(3) 第二次更正那句在 Q4 劃線時拿掉的 4 個 `**` 補回，~~並把前導空格與句尾「；」一併還原~~（第 6 輪更正：前導空格當時被放進刪除線內、緊接在開頭的 `~~` 之後，GFM 不把它認作刪除線開頭，整格配對錯位；第 6 輪已把空格移到 `~~` 外面，句尾「；」仍在刪除線內）並把句尾「；」一併還原、前導空格留在 `~~` 外面，與 `b79e594` 原文逐字一致，`c529837` 原句：~~→ 兩張 `_` 分頁必須與持倉同在 `POLICY_SHEET_ID` 那一本（2026-09-27 第二次更正，有意識的更正，不是漏刪；決策者：AI 總管；依據：複驗指出原句是套套邏輯 ——「保單那一本」沒有說是哪一本，等於用自己定義自己。原句的用意〔兩張分頁不另開一本〕仍然成立，改寫後保留；被權衡掉的是它不可驗證的指代）~~
- 第 6 輪（2026-09-27，決策者 AI 總管；有意識的更正，不是漏刪；依據：稽核 A 必修 E1）｜刪除線配對錯位修正。以 prettier 內建 remark 逐段解析全檔，找出沒有被解析成刪除線的字面 `~~`（正控：`24f61af` 的 Q4 那一格抓到 2 處），修 6 處：(1) 6.1 Q4 末尾第二次更正那句，`24f61af` 的寫法是 `（待客戶覆核）。~~ → **兩張`（刪除線開頭 `~~` 後緊接空格）→ 空格移到 `~~` 外面，刪除線內文字仍逐字等於 `b79e594`；附錄第五輪 (3) 的「前導空格一併還原」劃線照實改寫。(2) 附錄第二輪 N5 兩條（3.3 第 3 步資料流）、N5 一條與第三輪 R1 一條（4.4 快取分層）：原句貼上時保留了行首的兩個空格，同樣緊接在開頭的 `~~` 之後、不成刪除線；兩個空格移到 `~~` 外面，刪除線內文字不變（少了行首縮排）。這四條是本分支之前就有的錯位，不是本分支造成的。(3) 附錄第二輪 N2 的標籤 `last_synced_at` 原為裸字，prettier 內建的舊版 remark 把其中的 `_` 與後面行內程式碼裡的 `_` 配成強調，連帶讓該條刪除線失效；改為行內程式碼。這一條依 GFM 規則（字內 `_` 不起強調）在 GitHub 上本來就正常，只是在稽核工具下錯位；本分支之前就有。（第 7 輪補：prettier 內建的舊版 remark 比 GFM 寬鬆，「`~~` 前緊接一般字元、後緊接標點」這類開不了刪除線的情況它抓不到，本輪漏了 2 處；自第 7 輪起改用 micromark（GFM 擴充）與 markdown-it（CommonMark＋自家刪除線實作，本檔結果與 micromark 一致）驗證。）
- 第 7 輪（2026-09-27，決策者 AI 總管；有意識的更正，不是漏刪；依據：紅隊以 micromark、markdown-it 查出）｜刪除線不生效 2 處：`~~` 前緊接一般字元、後緊接標點，依 GFM 規則開不了刪除線。在 `~~` 前加一個空格，刪除線內文字一字不動：(1) 6.1 Q8，`093e982` 的寫法是 `我建議~~**另開一欄**~~`，改為 `我建議 ~~**另開一欄**~~`；(2) 附錄第七輪前言，`093e982` 的寫法是 `保留在原處~~，不另貼原句~~`，改為 `保留在原處 ~~，不另貼原句~~`；(3) 第 6 輪條目末尾補「第 7 輪補」一段（prettier 內建 remark 比 GFM 寬鬆、改用其他渲染器驗證）。驗證：以 micromark 4.0.3＋micromark-extension-gfm-strikethrough 2.1.0／gfm-table 2.1.2，以及 markdown-it 14.3.2 渲染全檔，數程式碼外殘留的 `~~`；正控 `093e982` 兩個渲染器各抓到 4 處殘留（上列 2 處各 2 個 `~~`）。
- 第 8 輪（2026-09-27，決策者 AI 總管；有意識的更正，不是漏刪；依據：兩組複驗建議）｜(1) 第 7 輪條目的驗證出處原寫 scratchpad 腳本路徑，session 結束後不在、後人無法重現，改寫為渲染器與版本；`3a73c95` 原句：~~驗證：scratchpad `mdtool/whole.mjs` 與 `mdtool/full.mjs`（micromark＋markdown-it）；正控~~；(2) 第 6 輪條目末尾「第 7 輪補」原把 markdown-it 寫成符合 GFM，改為「CommonMark＋自家刪除線實作，本檔結果與 micromark 一致」；`3a73c95` 原句：~~自第 7 輪起改用符合 GFM 的渲染器 micromark 與 markdown-it 驗證。~~；(3) 第 7 輪條目補列 (3)「第 6 輪條目末尾的第 7 輪補」。驗證方法同第 7 輪，改完殘留 `~~` 為 0。
- 第 9 輪（2026-09-27，決策者：~~客戶~~ → 客戶〔T6 同意、R1＝B〕；總管／文件組〔標註寫法、R1 的推定值說明與第 8 節 (l) 的驗收條件，為文件組推導，非客戶裁示〕（第 9c 輪更正）；有意識的更正，不是漏刪）｜客戶裁示 T6 同意、R1 選 B。(1) 指向 T6 的「待客戶覆核」現行標註共 5 處（1.1 總表 `:32`、6.1 Q4 末尾 3 處、6.2 T6 題目欄）一律劃線保留，改為「客戶已核准（2026-09-27）」；劃線段內與附錄沿革裡提到「待客戶覆核」的字句是歷史紀錄，不改。(2) 6.1 Q4 末尾新增 R1：最後核對日由客戶手填日期，換成當日 12:00 台灣時間（04:00Z）填入 `holding.last_synced_at`，時刻為推定值；2.6 表 `holding.last_synced_at` 列加指向；第 8 節新增 (l) 登記 ACCEPTANCE 待補一條。
- 第 9b 輪（2026-09-27，決策者 AI 總管，依客戶 R1＝B 推導，客戶可推翻；有意識的更正，不是漏刪）｜6.1 Q4 末尾 R1 的欄名由「最後對帳時間」定為「最後核對日」，並寫明 D 欄格式 `YYYY-MM-DD`、客戶手填。依據：~~定稿規格 R1 格「附帶影響」寫明採 (A)(B)(C)(E) 時 D 欄標頭用「最後核對日」，只有採 (D) 才改回「最後對帳時間」~~ → 規格原標**暫定**「最後核對日」並註明需一併確認；總管依 R1＝B 定案 ~~（規格目前不在 repo 內（總管工作區草稿），可查的出處是交接本（分支 `docs/handover-latest`）第 5 節「已裁示（2026-09-27）」）~~ → （出處分開寫：R1＝B 與 U5 → 交接本（分支 `docs/handover-latest` @ `fce9176`（保存於 main：`docs/evidence/branch_archive/docs-handover-latest/fce9176_handover_2026_09_26_latest.md`））第 5 節「已裁示（2026-09-27）」；總管依 R1＝B 定欄名 → 同一交接本第 2 節「進行中」:63；「暫定、需一併確認」→ 只存在於總管工作區草稿規格，repo 內無法查證。第 9e 輪更正：9c 把三件事的出處都寫成第 5 節，但第 5 節只載 R1＝B 與 U5）（第 9c 輪更正誤引）；客戶選 B；U5 客戶原話「你手填的核對日」（U5 出處：交接本（分支 `docs/handover-latest` @ `fce9176`）第 5 節「已裁示（2026-09-27）」，49 內沒有 U5）。U1 的「最後對帳時間」是客戶當時原話，不劃線、不改。`b6fc3e1` 原句：~~`_持倉補充` 的「最後對帳時間」一欄，客戶手填的是**日期**（最後核對日），不含時刻。換算規則：該日 **12:00 台灣時間**（UTC+8）換成世界協調時間，即**當日 04:00Z**，填入 `44` 的 `holding.last_synced_at`。~~
- 第 9c 輪（2026-09-27，決策者：AI 總管，依稽核必修 M1 與建議 S1～S4；有意識的更正，不是漏刪）｜(M1) 6.1 Q4 末尾 R1 與附錄第 9b 輪：把規格「暫定『最後核對日』，也要一併確認」誤引成「寫明……用『最後核對日』」，劃線改為「規格原標暫定並註明需一併確認；總管依 R1＝B 定案」，~~並註明規格不在 repo、可查出處為交接本第 5 節，U5 出處同。~~ → 並分開註明出處：R1＝B 與 U5 在交接本第 5 節 @ `fce9176`（保存於 main：`docs/evidence/branch_archive/docs-handover-latest/fce9176_handover_2026_09_26_latest.md`）；總管定欄名在同一交接本第 2 節 :63；「暫定、需一併確認」只在總管工作區草稿，repo 內無法查證（第 9e 輪更正）。(S1) 6.1 Q4 (b) 與 Q8 的「最後對帳時間」原文保留，各補「欄名見 R1（最後核對日）」。(S2) 2.6 表 `holding.last_synced_at` 列第 3 欄「待裁示（Q4）」劃線，指向「已由 U5／R1 裁示（2026-09-27）」；3.2 alo 列「必須連同……一起裁」加註同一指向；2.6 表其餘三列（`opened_on`、`cost_orig_ccy`、`units_shares`）不動。(S3) R1 句尾「依據：客戶 2026-09-27 裁示 R1＝B」劃線，移到換算規則那句之後。(S4) R1「畫面若顯示到時分，須能看出是推定」與第 8 節 (l)「驗收條件要能檢查……」標「文件組推導，非客戶裁示」；附錄第 9 輪決策者改為區分客戶與總管／文件組。`7d6e262` 原句（R1 誤引段）：~~被推翻的是欄名：定稿規格寫明採 (A)(B)(C)(E) 時 D 欄標頭用「最後核對日」、只有採 (D) 才改回「最後對帳時間」，客戶選 B，且 U5 客戶原話是「你手填的核對日」。）~~
- 第 9d 輪（2026-09-27，決策者：~~客戶〔U9 裁示原文〕；文件組〔同步寫法〕~~ → 客戶〔U9 裁示原文〕；總管〔派工單〕與文件組〔同步寫法〕—— 其中「三欄＝持有起始日、最後對帳時間、類別」是總管派工單帶入、文件組照寫的錯誤解讀，第 9e 輪已更正；有意識的更正，不是漏刪）｜依交接本（分支 `docs/handover-latest`）第 5 節「已裁示（2026-09-27）」U9 原文同步兩件 49 原本沒寫的事。(1) 2.2 `policy` 段 U9 補註、2.6 表 `policy` 列 U9 補註、6.1 Q4 末尾 U9，三處補「DIRECT 列照讀，但三欄（持有起始日、最後對帳時間〔欄名見 R1：最後核對日〕、類別）不寫入」；U9 原文只寫「這三欄」，欄名取自同一份交接本「已裁示（前一輪的 5-1～5-3）」(1)，此對應為文件組解讀。(2) 第 8 節 (k) 把 `44` HLD-5 的「直接持有」與 U9 的 ALO `DIRECT` 列當成同一件事對照，劃線改寫為「兩者不同、不可混用」；hld 頁 `DIRECT` 顯示未定這件事照舊登記。`d14cc68` 原句（(k)）：~~`44` 的 hld 空狀態規定 `DIRECT` 顯示「直接持有」，但 U9 暫不開放；讀入但不計入配置的 `DIRECT` 持倉在 hld 頁要不要列、怎麼列，沒有裁示。~~
- 第 9e 輪（2026-09-27，決策者：總管〔更正〕；客戶〔U9 原文〕；有意識的更正，不是漏刪）｜(M2) 9d 的解讀錯誤源自總管派工單，已更正：U9 的「這三欄」是保單欄 `issuer`、`ccy`、`opened_on`（`44` 4.4 沒有給 `DIRECT` 值的三欄；`44` 的 `DIRECT` 保留列只給 `policy_name`、`premium_paid_twd`、`status`），不是 `_持倉補充` 的三欄。2.2 補註、2.6 表 `policy` 列、6.1 Q4 末尾 U9 三處的 9d 錯句劃線保留，改為「DIRECT 列照讀，但 `issuer`、`ccy`、`opened_on`（保單欄）不寫入」；附錄第 9d 輪決策者欄劃線改寫。(M3) 6.1 Q4 末尾 R1 與附錄第 9b、9c 輪：9c 把三件事的出處都寫成交接本第 5 節，但第 5 節只載 R1＝B 與 U5；改為分開寫——R1＝B 與 U5 在第 5 節，總管定欄名在第 2 節 :63，「暫定、需一併確認」只在總管工作區草稿、repo 內無法查證。(S8) 交接本引用一律釘 `fce9176`（保存於 main：`docs/evidence/branch_archive/docs-handover-latest/fce9176_handover_2026_09_26_latest.md`）。(S9) 第 8 節 (k) 登記 HLD-5「直接持有」與 `DIRECT` 保留列的牽連，只登記。`d029688` 原句（6.1 Q4 末尾 U9 的 9d 句，已劃線保留在原處，不重貼）。
- 第 9f 輪（2026-09-27，決策者：總管〔更正〕；有意識的更正，不是漏刪）｜(M4) 第 8 節 (k) 的出處括號原寫「總管派工單稱依 R2，R2 原文見交接本第 2 節」，劃線改為「見 2.2 補註（文件組依 U9 推得）；交接本 R2（@ `fce9176` :65（保存於 main：`docs/evidence/branch_archive/docs-handover-latest/fce9176_handover_2026_09_26_latest.md`））未載此句」。理由：派工單裡的「依 R2」出自總管轉述稽核組的措辭；稽核組當時依據的是總管工作區草稿規格的 R2 推薦 (1)〔「本輪 `DIRECT` 的 `policy` 列暫不產生」，文件組已對草稿實讀確認有此句〕，不是交接本 R2；總管沒有查證就寫進派工單（前兩點為總管自陳，文件組未查證）。(S10) 2.2 補註、2.6 表 `policy` 列兩處的 U9 新句各補「（規格組讀法，見 6.1 Q4 末尾 U9）」。`0cf895e` 原句（(k) 括號）：~~見 2.2 補註；總管派工單稱依 R2，R2 原文見交接本第 2 節~~

- 第 10 輪（2026-10-13，決策者：客戶〔觀測日以來源自報交易所時區為準〕；AI 總管〔VIX 一併套用、過半數基準〕；有意識的政策變更，不是漏刪）｜4.5 第二點「Yahoo 收盤是美東時間」與第 8 節 (i) 劃線保留於原處、不重貼，就地改寫為交易所時區取日，附證據出處（探測報告 run `38450455092`；保存於 main：`docs/evidence/probe_fx_obs_date/20261013T185433Z_run38450455092_report.json.gz`）、VIX 實測芝加哥 02:00、VIX 由總管決定一併套用、「過半數基準」為實作組判準。

- 第 10b 輪（2026-10-14，決策者：AI 總管〔依稽核 N／M 合併修正輪〕；有意識的更正，不是漏刪）｜4.5 第二點的匯率時間戳改為「已收盤的日 K 時間戳＝倫敦當地 00:00（最後一根盤中值例外）」；4.5 第三點登記 `get_fx_rate_by_date` 夏令可能前視一天（已知、待另案）；第 8 節 (i) 的未收盤界線改為max(世界協調時間日期, 交易所當地日期)、VIX 那一條改寫（保留既有時效、寫明 CBOE 收盤前提）、「無週末、無同日重複」註明出處。舊句皆劃線保留於原處、不重貼。

- 第 10c 輪（2026-10-14，決策者：AI 總管〔依稽核 M／N 收尾小輪〕；有意識的更正，不是漏刪）｜第 8 節 (i)：證據段匯率時間戳改「已收盤的日 K（最後一根盤中值例外）」、出處改「節錄逐根重算、全序列由時刻分布推得」、VIX 前提補另一半（隔日延長時段不回頭改前一天那根；未以 CBOE 官方時刻表查證）、新增「不收不含「/」的時區名稱」與「部分略過的可見度」兩條（ok 時僅存 persist、未接畫面）。舊句劃線保留於原處、不重貼。另把「過半數基準」那條的「『全部相同』在有一根異常時說不出哪一根才對」改寫為「若要求『全部相同』，有一根異常時就說不出哪一根才對」—— 語意不變；原句在新插入兩條之後被 `tests/test_doc_counters.py` 判為句首全稱句（往下 8 行內找不到指令），本句本來就不是窮舉斷言。

- 第 10d 輪（2026-10-14，決策者：AI 總管；依據：稽核 M 的反例；有意識的更正，不是漏刪）｜第 8 節 (i)「過半數基準」改為分母與票分開：週末根、同日重複根只進分母、不替任何時刻投票。舊句劃線保留於原處、不重貼。

- 第 11 輪（2026-10-14，決策者：AI 總管；登記，不是規則變更）｜第 8 節 (i) 新增兩條登記：判讀 B 發現寫入值與 Yahoo 自報前收不符、閘門維持關閉、待日 K 值對應探測查明；判讀 A 的 A1（單一根盤中值使過半數規則必然成立）列為開閘 PR 必修。

- 第 11b 輪（2026-10-14，決策者：AI 總管；依據：#960 稽核 P、Q；有意識的更正，不是漏刪）｜第 8 節 (i)：「取日規則在真實資料上成立」收窄為「在一份真實報告上週末 0、同日重複 0」（舊句劃線保留於原處）；新增登記：紐約 17:00 與倫敦 22:00 只有兩地夏令錯開的週次才能區分，需在 2026-11-02 以後或明年 3 月再跑。

- 第 11c 輪（2026-10-14，決策者：AI 總管；依據：#960 複驗 P、Q；有意識的更正，不是漏刪）｜第 8 節 (i)：再跑時段補上限（2026-11-02～約 11-26，或明年 3 月錯開期）；31.930 那句改為已由稽核組 P 重算成立。舊句劃線保留於原處、不重貼。

- 第 12 輪（2026-10-14，決策者：客戶〔匯率採「前一交易日收盤」語意與日期；開閘需實證與獨立稽核〕；AI 總管〔A1 門檻值、條件清單、外匯判定沿用既有閘門標記〕；有意識的政策變更，不是漏刪）｜第 8 節 (i)：新增判讀 C／D 結論、客戶裁示原文、實作摘要（外匯觀測日＝日 K 日期的前一個平日、A1 最少根數門檻 20、^VIX 不變）、開閘前四項條件、#957 延後項登記；A1 那一條補狀態更新指向實作摘要。舊句未改寫，只在 A1 句末加註。

- 第 13 輪（2026-10-14，決策者：AI 總管；依據：#964 稽核 X、Y；有意識的更正，不是漏刪）｜第 8 節 (i)：實作摘要的「碰到時照實記錄、另案處理」與「CNY／CNH 各 1 根」劃線更正、外匯鍵計數補量測 SHA；開閘條件 (b) 上限 32.128 劃線改為 ≈ 32.124、新增條件 (e) 國定假日映射；新增三條登記（國定假日實測、EUR／JPY 實測、延遲）。舊句劃線保留於原處、不重貼。

`docs/v2/44_fund_ui_ssot.md` 已凍結，未動。

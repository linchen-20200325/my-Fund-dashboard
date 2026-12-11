# 69 — Cross-View Data Consistency Gate：audit、Matrix、Gap、test proposal（規格草案）

> **性質**：資料治理規格草案。**本輪只做 audit、matrix、gap、test proposal**；不改 source precedence、不定 canonical contract、不改任何 `.py`、不改 `CLAUDE.md`、不改 `docs/v2/44_fund_ui_ssot.md`、不動 `INDICATOR_SPECS`。
> **客戶原文**：`docs/evidence/decisions/2026-10-28_cross_view_consistency_ruling.md`（逐字）。**決策登記**：`docs/DECISIONS.md` `DEC-2026-10-28-01`（客戶裁示）。**永久原則**：`PROJECT_RULES.md` 13.3。**工作項**：`docs/BACKLOG.md` BL-0519～BL-0524。
> **不取代 BL-0509**：BL-0509 多日 probe 照原計畫繼續（客戶原文）；本件是下一個獨立資料治理 batch。
> **基準**：main `10e4670c`（2026-10-28 `git fetch` 後）。會漂移的數字都附 SHA；引用前請重查。
> ⚠️ **未經第二組獨立驗證**：本文由單一寫作組依四份獨立唯讀審計報告整理，另自行重驗 12 條承重宣稱（附錄 A）。其餘宣稱一律標「引用自審計報告，未重驗」。見第 10 節。

## 1. 規則與正式架構鏈（客戶原文，不改寫）

核心規則：

> Same canonical instrument + same metric + same as-of + same currency/share class = same canonical value across all views.

正式架構鏈：`Raw Sources` → `Source Resolution / Validation` → `Canonical Instrument Data` → `Domain Calculation` → 各 Page Data View → `One AI Brain`。

禁止各頁自行選來源，也禁止各頁平行計算同一個 metric。若同一 as-of 的來源數值衝突，不得靜默選一個；至少留下 selected source／rejected source／difference／reason／freshness。尚無法判斷時顯示「⬜ 資料來源不一致，暫無法判定」。

## 2. 分層歸屬（提案；對齊 `CLAUDE.md` §8.2 四層，不改層級規則）

| 層 | 本件的職責 | 現況缺口（見第 5 節） |
|---|---|---|
| L0 `shared/` | 純常數與 schema：source-conflict record 欄位、reason enum、容差常數、canonical identity 欄位定義 | 無 canonical identity 欄位，無 conflict record schema |
| L1 `repositories/` | 只供應「候選值」（附 source／fetched_at／as-of／currency），**不得自行選來源** | 現行 NAV waterfall 在 L1 內「第一個夠長的來源勝出」，選擇權在 L1 |
| L2 `services/` | Source Resolution／Validation（precedence、freshness、identity validation、conflict 記錄）與 Domain Calculation（報酬、估值、FX 換算）的單一實作 | 報酬與估值有多套實作；沒有 resolver |
| L3 `ui`／`ui_v2` | 只渲染 Data View 與 conflict 記錄或「⬜」文字，不選來源、不算 metric | 數處 UI 層直接組字串餵 AI、直接讀 raw metric |

## 3. 證據標籤與審計範圍

- **FACT**：在 main `10e4670c` 的程式碼中讀到，或本文附錄 A 重跑指令確認。
- **INFERENCE**：由程式碼機制推得，但沒有在有網路的環境執行過。**本輪審計全程無網路，沒有任何一條「兩頁顯示不同數字」被實際觀察到。** 下表與缺口清單中的「不一致」一律是**機制層級**的可能性，不是已發生的數字落差。
- **UNVERIFIED**：全稱句或單次 grep 的結論，沒有第二種方法證明，或審計報告自己標為未驗。
- 審計角度四組：A＝NAV／價格來源、cache、as-of、precedence；B＝報酬公式、FX、benchmark；C＝canonical identity、Sheet 作為資料存放、AI 輸入；D＝股票／ETF／指數價格路徑、現有測試、測試提案。審計 A、B、D 讀 `origin/main`（`10e4670c`），審計 C 讀本機 `b17029d1`（較 main 少兩個 commit，未 diff），見第 10 節。

## 4. Cross-View Data Consistency Matrix

欄位依客戶原文。**「Consistent?」欄一律以文字標示，不靠顏色**：🟢 一致｜🔴 不一致（機制已由程式碼證實，但數值落差未經執行期驗證）｜🟡 機制上可能不一致，未經執行期驗證｜⬜ 無法判定。

「Single View」＝舊版單一基金頁（`ui/tab2_single_fund.py`）與找基金；「Holdings」＝舊版我的持股（`ui/tab3_portfolio.py`、`ui/tab3_t7_ledger.py`）與 vNext 持股（`ui_v2/hld`）；「Allocation」＝vNext 配置（`ui_v2/alo`）與舊版配置／帳本估值；「AI Input」＝目前各分頁自行組裝的 AI 快照（`One AI Brain` 尚未實作）。

### 4.1 基金

| Instrument / Metric | Single View | Holdings | Allocation | AI Input | Source | As-of | Currency | Consistent? | Root Cause / Action |
|---|---|---|---|---|---|---|---|---|---|
| 基金 NAV | tab2：`metrics["nav"]`＝series 最後一筆（含 Google Sheet `nav_history` 合併）；banner 值另取純量 `nav_latest` | 舊版：以裸代碼載入的另一份 series，存在 `st.session_state` 無 TTL；T7 帳本市值另走 `get_latest_nav`；vNext hld：關閉 Sheet 歷史合併 | 舊版帳本：`get_latest_nav`；vNext alo：units × nav 表最新列 | tab2／tab3 以 f-string 讀同頁 in-memory dict | A 鏈 waterfall（L1 `fetch_fund_from_moneydj_url`）；`get_latest_nav` 另走 Yahoo 優先 | 見下列 NAV date | 見下列 currency | 🔴 不一致（機制：同基金存在兩條獨立 NAV 取得路徑與三種呼叫形態，FACT；數值落差未驗）｜**BL-0520 實測（2026-10-28，替身輸入）：已證實不一致，且同一組替身經兩條路徑得到不同數值**（Sheet 有較新累積點：舊版 99.0@2026-03-05 vs vNext 12.99@2026-02-27；另 `get_latest_nav` 11.11 vs A 鏈 12.99 為機制已證實〔來源優先序〕，數值差異＝stub 輸入刻意不同；見附錄 B C5） | 缺口 G-NAV-1～G-NAV-5；需 Decision Gate（source precedence、canonical identity） |
| NAV date | tab2：純量 `nav_date` 優先於 series 最後日期 | 舊版持股 `metrics["nav"]` 本身無日期；vNext hld：每列 `nav_date` | vNext alo：取最新 `nav_date`，超過 10 天（`NAV_NOT_READY_DAYS`）不納入；舊版帳本 `get_latest_nav` 無日期 | 快照多半不含 NAV 日期（tab2 該行未見日期，未驗全文） | 純量 meta（direct-URL／TCB／FundClear／TDCC meta）與 series 為不同來源 | 純量日期與 series 末日之間無 reconcile | n/a | 🔴 不一致（機制：日期語意與新鮮度門檻兩套，舊版 2／7 天只警示、vNext >10 天扣留）｜**BL-0520 實測：NAV 日期已證實不一致**（Sheet 較新累積點使舊版與 vNext 的最新 NAV 日不同，附錄 B C5）；新鮮度門檻本身未量測 | G-NAV-6、G-NAV-7；freshness 規則統一須 Decision Gate |
| Currency | tab2：來源回報幣別 | 舊版：Sheet 幣別優先於來源（2026-10-10 客戶裁示）；vNext：持股列宣告幣別為準，A 鏈幣別刻意忽略 | vNext alo：幣別缺則「⬜」；非 TWD 需 FX 列 | 同 tab2／tab3 | 來源 meta、Sheet、`reconcile_row_currencies` | n/a | 核心欄位 | 🟡 機制上可能不一致，未經執行期驗證（衝突時各頁處理不同：舊版記 log＋計算時 fail-closed，vNext 扣留顯示） | 幣別驗證邏輯已存在但分散；統一須 Decision Gate（canonical identity） |
| Return 1D | 找不到 1D 報酬欄位：舊版 `calc_metrics` 只有 1W／1M／3M／6M／1Y 等 | 同左 | 同左 | 同左 | — | — | — | ⬜ 無法判定（本輪審計未發現任何 view 輸出 1D 基金報酬；「不存在」為單組結論，UNVERIFIED） | 若未來新增，須先走 canonical return 實作；見 G-RET-1 |
| Return 1M／3M | 舊版健診表優先用 MoneyDJ wb01 公告值，缺值才退回自算（列數窗） | 衛星戰情室 `mk_dashboard` 只用自算（22／65 列）；vNext hld 用使用者自選日曆窗價格報酬 | vNext alo 不輸出報酬 | tab2 快照讀原始 `ret_1m`／`ret_3m` | wb01 scrape｜自算列數窗｜vNext 日曆窗 | 窗口語意三種 | 原幣（vNext）｜原幣（舊版） | 🔴 不一致（機制：同名「近 1M」存在三套定義，FACT；數值落差未驗）｜**BL-0520 實測：機制已證實（欄位選擇：健診 wb01 優先 vs 衛星戰情室只用自算；9.99 vs 1.64 為 stub 輸入，非同輸入證據）；週頻序列 22 列窗＝22 週（同輸入證據）**（附錄 B C6）；vNext 日曆窗未與前兩者同輸入比較 | G-RET-1、G-RET-2；公式統一須 Decision Gate（formula） |
| Return 1Y | tab2 KPI：含息 SSOT（`resolve_1y_total_return`，窗口 ≥350 天才有值） | tab3 表欄「1Y含息%」直接讀原始 `ret_1y_total`，未過 SSOT 門檻；vNext hld 為價格報酬 | vNext alo 不輸出 | tab2 快照與 tab3 AI 摘要讀原始值；`ai_service`／健診報告走 SSOT | 還原淨值（reinvest）｜自算列數窗｜wb01｜vNext 價格報酬｜持有期簡單加總 | 252 列 vs 日曆窗 vs 買入日起 | 原幣｜TWD（帳本） | 🔴 不一致（機制：至少四種不同數學的「1Y／含息」，且 AI 與畫面可讀不同門檻，FACT；數值落差未驗）｜**BL-0520 實測：已證實不一致**（同一週頻序列：`ret_1y`＝None、`ret_1y_total`＝74.5%（窗口 1043 天）、vNext `fund_metrics` 測試選定日曆窗 17.5%；短窗序列原始值有值而 SSOT 閘門回 `window_short`；附錄 B C6） | G-RET-2～G-RET-5；需 Decision Gate（formula） |
| Benchmark | tab2／健診：`services/capture_ratio.py::benchmark_for_currency`（TWD→token `"TWII"`、USD→token `"SPX"`，其餘幣別→`None`；token 對應到 Yahoo 符號 ^TWII／^GSPC 的映射為審計 B 所述、本輪未追，UNVERIFIED；365 天共同日期） | 衛星戰情室：使用者選 SPY／QQQ，9 個月窗，不分基金幣別 | vNext 無逐基金 benchmark | 依各頁 | Yahoo 指數｜Yahoo ETF | 365 天 vs 9 個月 | 指數原幣 | 🔴 不一致（機制：同基金在兩頁對應不同 benchmark 與窗口，FACT） | G-BM-1；benchmark 登記表與口徑須 Decision Gate |
| Fund code | tab2：`canonicalize_moneydj_url`＋`parse_moneydj_input`（平台後綴被剝除或保留視輸入形式） | 舊版持股：`_extract_code_from_url`（原樣）；vNext：`fund_keys`（保留平台後綴） | 同 vNext | n/a | Sheet 使用者輸入字串 | n/a | n/a | 🔴 不一致（機制：至少六種金鑰推導規則，且「平台後綴代表不同 NAV 序列」為**斷言（僅註解），未經證據**；見 69-DG-2 例外路徑（`docs/v2/70` 第 12 節；`DEC-2026-10-28-05`，決策者：客戶）；是否已實際誤配未驗）｜**BL-0520 實測：一般輸入下 parse／canonicalize／fund_keys 一致；已證實 policy 抽取器對含 `#fragment` 或 `area=` 參數的網址與其餘推導不一致**（人工構造輸入；真實政策列是否出現未驗；附錄 B C5b） | G-ID-1；canonical identity 須 Decision Gate |
| ISIN／canonical identity | 無 canonical identity 物件（基準 `10e4670c`；現況 2026-12-11：DG-2 Stage-1 shadow 已存在——`shared/fund_identity.py`、`services/fund_identity.py` 的 `CanonicalFundIdentity`／`same_canonical_fund`，flag `DG2_SHADOW_ENABLED=False`，production 行為不變）；ISIN 只是選填的選股池欄位，供 NAV 回補查詢 | 保單 Sheet 無 ISIN 欄 | 同左 | 快照不帶 canonical id | 使用者輸入 | n/a | n/a | ⬜ 無法判定（不存在可比較的鍵） | G-ID-2；須先定義 canonical contract（Decision Gate） |
| Share class | 程式碼中沒有 share class 欄位 | 同左 | 同左 | 同左 | 僅 `docs/v2/54` 的未核准設計備忘 | n/a | n/a | ⬜ 無法判定 | G-ID-3；須 Decision Gate |
| Source | tab2：`source_trace` 記錄；series 屬性 `source` | `finalize_fund_metrics` 不把 series 屬性複製進 `metrics`，舊版下游失去血緣 | vNext：`provenance[code]`（source、cache_fallback、stale、ccy_source、latest_from） | 快照不帶逐數字來源 | 見 6.1 | n/a | n/a | 🔴 不一致（機制：vNext 有逐列血緣，舊版 downstream 沒有）｜**BL-0520 實測：vNext 內部 B 線列亦無來源標籤、🌍 view 有**（附錄 B C1） | G-PROV-1 |
| fetched_at | tab2：`_moneydj_fetched_at`（快取結果內為原始執行時間） | 舊版 session 副本無過期戳；vNext 逐列 `fetched_at` | 同 vNext | 不帶 | A 鏈 | n/a | n/a | 🟡 機制上可能不一致，未經執行期驗證 | G-CACHE-1、G-CACHE-2 |
| as_of（估值基準日） | 純量日期或 series 末日 | 無統一定義 | alo：NAV 日 + FX obs_date ≤ NAV 日；舊版：NAV 任意日 + FX 最新價 | 不帶 | 多 | 多套 | 多 | 🔴 不一致（機制：同一組合兩套估值語意，FACT） | G-VAL-1、G-FX-1 |
| Allocation valuation | 不適用 | 舊版配置權重＝Σ `invest_twd`（成本，非市值） | vNext alo：基準可選成本｜市值；舊版帳本市值＝units × `get_latest_nav` × 最新 FX | 依頁 | Sheet 成本｜NAV｜FX | 見上 | TWD | 🔴 不一致（機制：至少四套 units×NAV×FX 實作，各自夾帶不同護欄，FACT）｜**BL-0520 實測：機制已證實（閘門人為開啟）——alo 31350 vs 舊版 31400 只在測試人為打開 `FX_OBS_DATE_RULE_VERIFIED` 時成立，現況畫面差異＝vNext 缺換算匯率 vs 舊版 TWD 數值（函式層）；`enrich_returns` 有 0.2～5 倍護欄而其餘無（同輸入證據）**（只量到 3 套；`policy_fee_optimizer` 未量；附錄 B C7） | G-VAL-1；估值方法須 Decision Gate（valuation methodology） |
| FX rate／FX date | 舊版 `get_latest_fx`：Yahoo 5 日最後一筆，無日期回傳 | 舊版持股與帳本用最新價；股息換算用逐日 5y ffill；組合報酬用 merge_asof 7 日容忍 | vNext alo：Sheet `market_indicator` 列，obs_date ≤ NAV 日；USD 列因 `FX_OBS_DATE_RULE_VERIFIED=False` 不會被取數寫入 | 部分快照以最新價換算 | Yahoo｜FRED｜open.er-api｜Frankfurter｜Sheet 列 | 最新價 vs 前一週日 vs NAV 日 | USDTWD 等 | 🔴 不一致（機制：FX 日期規則不同，且 vNext 目前在 USD 持股上顯示「⬜ 缺換算匯率」而舊版顯示 TWD 市值，FACT）｜**BL-0520 實測：函式層已證實**（閘門關：B 線不寫 USD 列、舊版回最新價 31.4；閘門人工打開：obs_date 為前一平日；畫面字樣未渲染驗證；附錄 B C7） | G-FX-1～G-FX-3；FX cutoff 須 Decision Gate |

### 4.2 指數與市場指標

| Instrument / Metric | Single View | Holdings | Allocation | AI Input | Source | As-of | Currency | Consistent? | Root Cause / Action |
|---|---|---|---|---|---|---|---|---|---|
| VIX（`^VIX`） | 不適用 | 不適用 | 不適用 | `ai_service` 取 `us_indicators` 字典 | Yahoo；市場頁 5y、B 線 2y、風險雷達 6mo、健診 1y、流動性 5y，各自快取鍵 | vNext 排除未收盤 K 棒；舊版 `iloc[-1]` 原樣 | 指數點 | 🟡 機制上可能不一致，未經執行期驗證（盤中時舊版可能多一根未收盤 K 棒；FACT 為規則不同） | G-IDX-1；as-of／收盤規則統一須 Decision Gate |
| S&P 500（`^GSPC`） | 不適用 | 不適用 | 不適用 | 同上 | Yahoo；市場頁 5y、風險雷達 1y、轉折點變動窗 | 同上 | 指數點 | 🟡 機制上可能不一致，未經執行期驗證 | G-IDX-1 |
| TAIEX（`^TWII`） | 不適用 | 不適用 | 不適用 | 未見 | Yahoo `^TWII`（BL-0518 核准） | vNext 市場頁 | 指數點 | ⬜ 無法判定（審計只見 vNext 市場頁一個消費者，單一消費者無從跨頁比較；「沒有第二處」為 UNVERIFIED） | 新增消費者時納入矩陣 |
| US10Y／US2Y（FRED `DGS10`／`DGS2`） | 不適用 | 不適用 | 不適用 | `us_indicators` 字典 | FRED：市場頁 n=1500、風險雷達 n=120、`us_indicators` 2600、B 線走 vintage | 觀測日 vs 發布日語意 | % | 🟡 機制上可能不一致，未經執行期驗證 | G-IDX-1；FRED 快取 TTL（30 分）與 Yahoo（10 分）不同 |
| USDTWD | 見 4.1 FX 列 | 見 4.1 | 見 4.1 | 見 4.1 | 同 4.1 | 同 4.1 | TWD per USD | 🔴 不一致（同 4.1 FX 列） | G-FX-1～G-FX-3 |

### 4.3 股票／ETF

**本輪審計未發現任何 view 輸出單一股票或 ETF 的價格**（close／adjusted close／price date／ticker 的 view 皆不存在）。基金持股是 MoneyDJ 基金紀錄；SPY／QQQ／指數 ticker 只作 benchmark 或市場指標。Yahoo 的收盤序列為原始 close，未見 adjusted close 路徑（僅 Yahoo 序列；AlphaVantage NAV 備援 `repositories/fund/sources.py` 讀 `5. adjusted close`，該備援是基金 NAV 而非股票價格）。另有一條已知的非 UI 價格路徑：`scripts/export_fund_db.py` 的 `_DEFAULT_US_IDS`（NVDA、AMD、TSM、AAPL、MSFT、SPY、QQQ）由 `write_us_market` 寫入，經 `.github/workflows/export_db.yml` 執行；其產出的下游消費者 **UNVERIFIED**（本輪未追），故上述「沒有 view 輸出個股／ETF 價格」僅限 `ui`／`ui_v2` 的 view。此結論為單組 grep 與讀碼（審計 D），「沒有其他消費者」為 UNVERIFIED。故股票／ETF 的 close、return、currency、ticker／canonical ID 等列在本矩陣中**不出列**；若未來新增，必須先建立 canonical identity 與 as-of 規則，再開 view。

## 5. Gap 清單

標籤：F＝FACT（機制已由程式碼證實）、I＝INFERENCE、U＝UNVERIFIED。「DG」＝是否需要 Decision Gate（客戶 2026-10-28 列舉：source precedence、canonical identity、valuation methodology、FX cutoff、formula）。**每條 gap 的「實際數值落差」皆未經執行期驗證。**

### 5.1 NAV 與來源（審計 A，D1～D11）

| ID | 內容 | 標籤 | DG |
|---|---|---|---|
| G-NAV-1（A-D1） | 呼叫形態不同：tab2／健診／研究／hld 走 URL 形式或 `auto_fetch_moneydj`（先試 yp010000 再 yp010001）；舊版持股批次載入用**裸代碼**並先 `clear_all_caches()`。L1 快取鍵不同、頁型順序不同、略過 direct-URL meta | 機制 F／落差 I | 是（precedence） |
| G-NAV-2（A-D2） | 舊版 series 合併 Google Sheet `nav_history`（live 同日勝出）；vNext 因 `NAV_HISTORY_PROVENANCE_VERIFIED=False` 關閉讀取 | F／I | 是（Sheet 不應為市場資料 SSOT 的判斷） |
| G-NAV-3（A-D3） | `get_latest_nav`：第二條獨立 NAV 路徑（Yahoo 以基金代碼為 ticker 優先 → Yahoo secId → cnyes → Morningstar），回傳裸 float，無日期、無來源；供 T7 市值與 `fee_deduction`；「序列末值當現價」呼叫點：`d_mode.py:83,142`、`tab3_t7_ledger.py:548`、`fee_deduction.py:187`、`fund_position.py:115…284`、`precision_service.py:285`、`ui/views/page_03_research.py:1312`；消費端混用 `is not None`／`or`／只讀 `nav_latest`：`investment.py:30`、`ui/helpers/fund/checkup.py:329`、`tab3_portfolio.py:773,1773`、`health/report.py:468`、`health/dividend.py:437`；`d_mode` 輸出無 `nav_date`（P1 c7573838921 單組人工比對，行號未重驗） | F | 是（precedence、valuation） |
| G-NAV-4（A-D4） | 舊版持股的 series 存 `st.session_state`，無 `loaded_at`／TTL | F（本文已重驗無 `loaded_at`）／I | 否（可作 BL 修正，但屬 freshness 規則，建議併入 DG） |
| G-NAV-5（A-D5／D8） | vNext 拒絕以名稱／代碼搜尋得到的 Morningstar secId，並要求 `full_key` 相等；舊版照舊採用 | F／I | 是（identity validation） |
| G-NAV-6（A-D6） | 舊版純量 `nav_latest`／`nav_date`（meta）與 `series[-1]` 來自不同來源，無 reconcile；純量與序列末值混用之消費端見 G-NAV-3 欄 | 機制 F／落差 I | 是 |
| G-NAV-7（A-D5） | 新鮮度門檻：舊版 `MJ_FRESH_DAYS_GREEN=2`／`YELLOW=7` 警示但仍顯示；vNext `NAV_NOT_READY_DAYS=10` 扣留；判定重複兩處：`ui/helpers/io/freshness.py:22-43` 對 `services/fund_row.py:25-46`（輸出格式不同）；`ui/helpers/io/freshness.py:139` fallback today 為 UTC；`alo/live.py:312` 另傳 `max_age_days`；GPT 候選：NAV 新鮮度以原已核警示／禁止動作分層，2／7 與 10 不可直接合一成同義，逐級別發布週期核門檻（P1 c7573838921 單組人工比對，行號未重驗） | F | 是（freshness requirement） |
| G-NAV-8（A-D7） | hld 與 exp 相差：exp 在 L1 之上再疊 15 分鐘 memo，最壞約 30 分鐘 | F（檔內自述） | 否 |
| G-NAV-9（A-D10） | L1 對不完整結果不快取，每次呼叫重跑 waterfall，可能落在不同來源 | 機制 F | 是（precedence） |
| G-NAV-10（A-§6） | NAV 沒有任何兩來源同 as-of 比對；waterfall 的觸發條件是「前一來源點數不足」，不是新鮮度或數值衝突 | F（讀碼）／全稱 U | 是 |
| G-DOC-1 | 文件與程式不符：`CLAUDE.md` §2.1 寫「FundClear 主、TDCC 主」，程式 waterfall 先走 Allianz 站（部分代碼）→ FundClear → Cnyes → TCB…，TDCC 只用於 meta（`_src_tdcc_meta`），不在 NAV series waterfall 內（附錄 A 已重驗） | F | 是（precedence；**本輪不改 `CLAUDE.md`**，僅記錄） |
| G-NAV-11 | 倉庫內有 GitHub 提交的 fallback `cache/nav/TLZF9.json`（最後一點 2026-04-23），`scripts/fetch_nav_cache.py` 無作用中 workflow；舊版與 vNext 都可能採用（vNext 標示 `cache_fallback`） | F（引用自審計 A，未重驗） | 否 |

### 5.2 報酬、FX、benchmark（審計 B）

| ID | 內容 | 標籤 | DG |
|---|---|---|---|
| G-RET-1（B-D1） | 「近 1M／3M」：健診表優先 wb01 公告值，缺值才自算；境內基金 `_fetch_domestic_perf` 恆回空，故境內只用自算；衛星戰情室只用自算 | F（`_fetch_domestic_perf` 存在已重驗；「恆回空」引用自審計 B，未重驗）／落差 I | 是（formula） |
| G-RET-2（B-D2／D5） | 1Y：SSOT 含息（R4）、自算列數窗（R1）、wb01、持有期簡單加總（R9）、vNext 價格報酬（R11）並存；tab2 AI 快照與 tab3 表欄／AI 摘要讀原始 `ret_1y_total`，繞過 `resolve_1y_total_return` 的 ≥350 天門檻；ADR 365 天窗對 1Y 含息 252 筆窗：`fund_total_return.py:305` 只擋 <350 天、未見上限，800 天週資料序列兩者仍被比較（`health/dividend.py:527-541` `check_eating_principal_1y_mk`）；`ret_1y_div_count` 以 `Date>=起點` 計入而還原起點當日配息不進報酬（P1 c7573838921 單組人工比對，行號未重驗） | F（`RET_1Y_RESTORED_MIN_WINDOW_DAYS=350` 已重驗）／落差 I | 是 |
| G-RET-3（B-D3） | R1 `_ret(n)` 以列數取窗、無日曆跨度護欄；稀疏或合併歷史時「1Y」可能不是一年 | F（引用自審計 B，未重驗） | 是 |
| G-RET-4（B-D4） | vNext hld 的區間報酬為價格報酬、原幣、使用者窗口；舊版含息與 TWD 帳本報酬不同；`ui_v2` 只有各頁 `source.py` 可 import `services.v2_tables`（`docs/v2/49`），不能直接 import 其他 `services` 模組，故 vNext 無法直接共用舊版 `services` 的報酬實作 | F（引用）／I | 是 |
| G-RET-5（B-annualisation） | 年化口徑四種：固定 N 年、rows/252、日曆日/365.25、cum/years 線性；年化波動、Sharpe、Sortino、Calmar、MaxDD、rf 另見 §5.5 G-RISK-1..4 | F（引用） | 是 |
| G-RET-6 | `ytd` 鍵在 tab2 快照被讀取，但全 repo 沒有產生者（死鍵，已重驗：僅一個讀取點） | F | 否 |
| G-RET-7 | `compute_1y_total_return_mk_simple` 已無 production caller 但仍從 `services/health/__init__.py` 匯出（已重驗） | F | 否 |
| G-BM-1（B-§3） | benchmark 三種定義：健診／tab2 指數（依幣別）、衛星 SPY／QQQ 使用者切換、vNext 無逐基金 benchmark（後者 UNVERIFIED 窮舉）；基金同類比較限資產類型／級別／幣別／基準／同觀測窗之已核可比資料，未核基準鍵、匯率／估值日（69-DG-3／69-DG-4）、成本公式照原 Gate，不以幣別自動當基金基準 | F／U | 是 |
| G-FX-1（B-X1／X3） | 舊版估值用最新價 FX（無日期、5 分鐘快取），vNext alo 用 obs_date ≤ NAV 日的 FX 且 USD 閘門關閉；`ui/helpers/io/data_registry.py:851-860` FX 列 `latest_date` 取今日（非觀測日）即判新鮮、source 標籤寫四源與實際（TWD pair 略過 FRED／Frankfurter）不符；`diagnose_fx_sources` 重複一份來源鏈；快取鍵含 `fred_api_key`（P1 c7573838921 單組人工比對，行號未重驗） | F（`FX_OBS_DATE_RULE_VERIFIED=False` 已重驗） | 是（FX cutoff） |
| G-FX-2（B-X2） | 舊版內部三種 FX 基準：最新價、5y 逐日 ffill、10 分鐘 series（merge_asof 7 日容忍）；實為四規則：另含 `get_fx_rate_by_date` 的 ffill（現況 2026-12-11：已修為 `ffill(limit=_FX_FFILL_LIMIT_DAYS)`，常數 `_FX_FFILL_LIMIT_DAYS = 5` 在 `services/fund_service.py:1650`、實呼叫 `:1683`；缺口>5 天不填，走 spot provenance；D1 補三十六；原寫「無上限（`:1601`）」為舊況，`:1601` 現為 import 行）、v2 `services/v2_domain/holdings.py:99-114` 取 `obs_date<=nav_date` 最大者無容忍上限、`dividend_calc._pick_fx_for_date` 精確命中否則 spot；GPT 候選：FX 以 obs_date≤NAV 日、不用未來值、有界最近合法觀測，沿現況常數適用範圍（`BACKTEST_FX_ASOF_TOLERANCE_DAYS=7`，`shared/signal_thresholds.py:329`，僅 backtest 對齊；未見獨立核准來源 DEC），不將 backtest 7 日自動套正式估值，新容忍值需 69-DG-4／69-DG-6 核證（P1 c7573838921 單組人工比對，行號未重驗） | F（引用） | 是 |
| G-FX-3（B-X4／X5） | T7 在 FX 失敗時退回帳本平均匯率或寫死表（USD 32.0 等），僅以 session 旗標標示；組合報酬排除非 USD／TWD 基金，健診卻支援其他幣別；失敗行為實為 6 種：`d_mode.py:39/52/86/169/171` 一律 31.0 無旗標（`:148` 幣別未正規化）、`tab3_portfolio.py:422-425`／`v2_editor.py:196-199` 回 0.0 致 `fx_ratio` 靜默 1.0、tab2 強制手填、`fee_deduction`／`checkup`／`investment` 回 None、`fund_row` error；`fee_deduction.py:165-167` 自承與 T7 分歧（P1 c7573838921 單組人工比對，行號未重驗）；**契約（GPT c7581269117；本人 2026-12-11 核准正式切換，`DEC-2026-12-11-06`；現況與已核待切換分列）**：〔現況〕上列各失敗行為尚未切換，仍有 31.0／32.0／0.0／平均匯率替代路徑（逐 consumer 未重驗）；〔已核待切換〕缺值 None＋原因、bool／非有限／≤0 拒、不以 0／1／32 補匯率、同幣別確證才為 1、平均匯率不冒當期、真正 0 與經公式截零分列、不依賴 FX 的已證 TWD 現金量可獨立保留；切換須完成前後對拍、獨立 QA 與 CI 後才生效，未合前不稱已生效 〔本人 12/11 已核（`DEC-2026-12-11-07`；GPT c7581269117；原件收據 NV；施工／驗收中，前後對拍＋O1／D1／G1＋CI 未過不生效）：Q7-2 FX 取值日上限 5 日曆日為最大容許上界而非已證有效；方向／幣對／觀測及可得時點≤估值／權利／頻率皆驗，>5 或欠證→None；`FX_OBS_DATE_RULE_VERIFIED` 未證不開〕 | F（`_FX_FALLBACK` 存在已重驗；其餘引用） | 是 |

### 5.3 identity、Sheet、AI（審計 C）

| ID | 內容 | 標籤 | DG |
|---|---|---|---|
| G-ID-1（C-F9.3） | 基金代碼推導：`parse_moneydj_input`、`canonicalize_moneydj_url`、`fetch_fund_from_moneydj_url` 內 fallback regex、policy `_extract_code_from_url`、cache key 正規化、`fund_keys` 至少六種規則；`fund_keys` 檔頭自陳其他輸入「本組沒有逐一比對」（已重驗）；「平台後綴＝不同 NAV 序列」為斷言（僅註解），未經證據；見 69-DG-2 例外路徑（`docs/v2/70` 第 12 節，`DEC-2026-10-28-05`） | F／高風險 I | 是（canonical identity） |
| G-ID-2（C-F9.1／F9.2） | 沒有 canonical instrument 物件；ISIN 為選填、手填，持股 Sheet 無 ISIN 欄（`share_class`、`canonical_id` 在 `*.py` 已重驗 0 命中） | F | 是 |
| G-ID-3（C-F9.5） | `_morningstar_search_secid` 取 `results[0]` 且不驗 ISIN／名稱／幣別／級別，結果會被快取並回存選股池（`results[0]` 已重驗；回存引用自審計 C） | F／高風險 I | 是 |
| G-ID-4（C-F9.4） | 鍵形態：裸代碼、(policy_id, code)、holding_id；`alo_holdings` 比對不改大小寫、無補零 | F（引用）／U | 是 |
| G-SHEET-1（C-F11.2） | `nav_history` 為 Sheet 存放的 NAV 序列，並入舊版 series；live 全敗時「rescue」成為唯一 series；僅以 `source_trace` 註記 | F（引用，合併邏輯 `groupby(level=0).last()` 已重驗） | 是 |
| G-SHEET-2（C-F11.3） | vNext 讀使用者 Active Sheet；舊版重取路徑仍用 `POLICY_SHEET_ID`；兩份 Sheet 理論上可給出不同 units／成本 | I／U | 否（屬 ⚙️ 設定 Gate） |
| G-VAL-1（C-F11.2） | units×NAV×FX 至少四套實作：`models/ledger.py::Position.value_twd`、`services/portfolio_csv.py::enrich_returns`（有 0.2～5 倍護欄會把值清空）、`ui_v2/alo/logic.py`、`services/policy_fee_optimizer.py`；「報酬」口徑另有四種：`tab3_t7_ledger.py:3172-3178` 不含息、`portfolio_csv.py:130-161` 含 `cum_div_twd`、`models/ledger.py:83-106 roi_total_*`（單組 grep 無 production 呼叫端）、`tab3_portfolio.py:1151-1167` 純 NAV 首末不看買入日（P1 c7573838921 單組人工比對，行號未重驗） | F（引用） | 是（valuation methodology） |
| G-AI-1（C-F12） | `One AI Brain` 未實作；各分頁自行組裝快照；`ui_v2`／`services/v2_tables` 無 AI 呼叫 | F（引用） | 是（AI 介面屬 BL-0490／0495／0496 範圍） |
| G-AI-2（C-F12.2） | tab3 AI 快照指紋＝code｜invest_twd｜len(series)｜currency｜tier…，不含 NAV 值、NAV 日期、FX 值、fetched_at；`ai_summary.py` 只要 session 內有舊 AI 文字就顯示，不比對 snapshot 變更，只顯示字元數 | F（引用）／落差 I | 否（修補屬 BL-0523；不改公式，但改 AI 行為時依第 5 節 Model Gate 評估） |

### 5.4 as-of 與快取分歧（審計 A、D）

| ID | 內容 | 標籤 | DG |
|---|---|---|---|
| G-CACHE-1（D-A2） | `fetch_yf_close` 的快取鍵隨位置參數／關鍵字參數與預設值而異；同一 ticker（`^VIX`、`^GSPC`、`USDTWD=X`）有多個快取條目，TTL 皆 10 分鐘但獨立填充，`fetched_at` 可差至 10 分鐘 | F（讀碼＋審計 D 的 grep；`^VIX` ≥5 個呼叫點為審計 D 的指令結果，未重驗） | 否 |
| G-CACHE-2（A-§4） | 沒有任何快取以 (canonical instrument, as-of, share class) 為鍵；鍵是呼叫端傳入的原始字串 | F | 是（隨 canonical contract） |
| G-IDX-1（D-A3） | 舊版 `iloc[-1]` 與 vNext 收盤規則不同（vNext 排除未收盤 K 棒、用交易所本地日期；FX 取前一週日） | F（引用）／落差 U | 是（as-of 規則） |
| G-PROV-1（A-§5） | `finalize_fund_metrics` 不把 series 屬性複製進 `metrics`，舊版下游失去 source／fetched_at | F | 否 |

### 5.5 風險指標、總經門檻、配息、幣別、時間與成本（2026-12-10 補登；來源 P1 c7573838921、AI2 派工 c7573303169）

本表每一列皆適用：登記不構成動工授權；數值與公式待 GPT `c7573817743`／客戶裁示。標「候選」者＝GPT `c7574517829` 第 5 項之候選裁定，非正式金融 Gate，不解除原金融／schema Gate。標籤：F＝已由本輪 grep 抽核、U＝引用 P1 單組人工比對、行號未重驗。#8 年化配息率不另立條目（裁示見 `DEC-2026-10-23-02` 1B：近 12 個月實際配息合計 ÷ 最新淨值，wb05 只對帳；不重開、不改寫該裁示；本檔不登記，實作端對照＝vNext 12 日曆月窗、使用者區間窗、`date`／`ex_date` 邊界、同日重複處理；客戶裁示僅「近 12 個月」；「日曆月、不含起日、含截止日」之邊界定義見 `docs/v2/44` 約 :4353（決策者＝AI 總管）與 `ui_v2` D3，屬實作邊界、非客戶裁示；GPT [`c7574800446`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7574800446) 第 3 點確認 D3 之 12 日曆月半開窗 `(start, end]`（anchor＝同級別最新合格 NAV 日、往前一年同月日、2/29→2/28）為本輪統一產品口徑**候選**（非客戶原話、不改凍結 44、不以 365 天冒充 12 個月；沿原 69-DG-5 正式金融 Gate 驗收，原金融 Gate 未解除）；候選（GPT c7574517829；其所引 `DEC-2026-10-23-01` 無此窗口定義，現行有效者為 -02）：同級別最新合格 NAV 為分母，365 天僅舊實作候選、不替代 12 個月，日期依正式除息口徑、實入帳另列，事件 ID 去重、同日不同事件不可丟）；#17 顯示字樣部分見 BL-0384，本檔不重複。

| ID | 內容 | 標籤 | DG |
|---|---|---|---|
| G-RISK-1 | 年化波動 4 套：還原 vs 價格；ddof=1 vs ddof=0；TWD vs 原幣；窗口不足退全序列而標籤不變；tab3 組合績效 σ 與效率前緣 σ 不同；`std_1y` 在 wb07 與自算間混用；GPT 候選：樣本波動 ddof=1（有效收益序列、同窗口／頻率與年化基準），組合 TWD、單檔原幣另標 〔本人 12/11 已核（`DEC-2026-12-11-07`；GPT c7581269117；原件收據 NV；施工／驗收中，前後對拍＋O1／D1／G1＋CI 未過不生效）：Q7-1 完整窗＝須已證日期窗／頻率／有效樣本（非「筆數達 80%」即合格），不足完整窗→未評，短窗僅標實際期間、不入同口徑正式排名；樣本標準差 ddof=1 與簡單總報酬同口徑〕 | U | 是（formula；69-DG-5 風險指標） |
| G-RISK-2 | Sharpe 3 式：日均對數×√252、(CAGR−rf)、算術均值×252；rf：單檔 0.04 或 FEDFUNDS 注入（時機依總經 Tab 是否載入）、組合 0.0；GPT 候選：Sharpe＝年化超額報酬÷年化波動，rf 與報酬幣別、期間、年化口徑匹配，FEDFUNDS 不可直接當 TWD 無風險率，缺合法 rf 不以 0／4% 替代，原正式公式優先、未核僅 characterization 〔本人 12/11 已核（`DEC-2026-12-11-07`；GPT c7581269117；原件收據 NV；施工／驗收中，前後對拍＋O1／D1／G1＋CI 未過不生效）：Sharpe／Sortino＝簡單總報酬逐期超額均值÷同口徑樣本標準差；Sortino 用同頻 MAR、全樣本下行偏差；禁用 σ／2 近似替代公式；rf（Q5-3 採 B）＝4% 僅明示假設旗標，所有 caller 帶來源假設旗標，禁綠燈／加碼／買進或正式正向決策；未核同幣別 rf 維持假設揭露，案 A／C 不自動切；Q7-3／G5 僅 meta 揭露（unevaluated 不可當 ok，不新增依未評的正向決策，enforce off）〕 | U | 是（rf 單一取值、組合是否同單檔定義） |
| G-RISK-3 | Calmar 2 式；GPT 候選：年化報酬÷ 〔本人 12/11 已核（`DEC-2026-12-11-07`；GPT c7581269117；原件收據 NV；施工／驗收中，前後對拍＋O1／D1／G1＋CI 未過不生效）：Calmar 3Y 同窗＝756 間隔必 757 價位，756 NAV 不得用 seed=1 硬湊；固定 3Y 日期／頻率證據未足不得標完整 3Y〕 |MaxDD|，分母 0＝無法判定 | U | 是 |
| G-RISK-4 | MaxDD 5 式：M1 還原全序列、M2 價格原幣、M3 買進持有、M4 日再平衡、M5 區間；GPT 候選：同幣別同回報指數的最大峰谷跌幅，保留符號／百分比契約，同頁同口徑共用函式 〔本人 12/11 已核（`DEC-2026-12-11-07`；GPT c7581269117；原件收據 NV；施工／驗收中，前後對拍＋O1／D1／G1＋CI 未過不生效）：MaxDD 含起點（起點亦計前高；Q5-1／X2）〕 | U | 是（M3／M4 擇一） |
| G-MACRO-1 | HY OAS 門檻同名異值：`shared/macro_buckets.py:64` `_HY_YELLOW=4.0` 對 `services/macro/_helpers.py:85` `_HY_YELLOW`＝stoplight `yellow_below` 6.0（已抽核）；字面另散落 `turning_points`、`us_liquidity_engine`、`beginner_view`、`tab1_macro*`（U）；GPT 候選：4 與 6 可能代表不同意義（警戒／高風險），不得硬選一個或混用，現況常數（`shared/macro_buckets.py:64` 註解稱對齊 `MACRO_THRESHOLDS`；未見核准來源 DEC）按同指標同目的保留，無法確證權威門檻先列 NV，收斂須 69-DG-7 同窗歷史、負控與原核准 | F／U | 是（69-DG-7；門檻數值） |
| G-MACRO-2 | VIX 門檻：快照卡「平靜」綠界 `_VIX_SNAPSHOT_CALM`＝18（客戶 2026-07-23 拍板，僅此範圍，snapshot 層獨立；出處 `PROJECT_RULES.md:2240-2244`、`services/macro/us_indicators.py:116-120`，**明列保留**）；全站 yellow 22／red 30 不在該裁示內；`>` 對 `>=`；GPT 候選：18 保留原語意與比較運算，22／30 若屬不同風險級則分離、同級同一常數，`>=` 僅在原裁明確包含邊界或經原 Gate 核定，不覆寫客裁 | F／U | 是（69-DG-7） |
| G-MACRO-3 | score→位階 8／5／3 重複 4 處 | U | 是（69-DG-7） |
| G-MACRO-4 | z-score ≥6 份，窗口與樣本門檻各異 | U | 是（69-DG-7） |
| G-MACRO-5 | 10Y−2Y 判讀（卡片 0.5 黃帶對拐點無黃帶）；淨流動性兩種判讀 | U | 是（69-DG-7） |
| G-MACRO-6 | DXY 來源不同 | U | 是（69-DG-7） |
| G-MACRO-7 | PMI `<45` 對 `<46` | U | 是（69-DG-7） |
| G-MACRO-8 | 新鮮度頻率表兩份（`data_registry` 對 `explain`）；`MACRO_THRESHOLDS` 疑為死 dict | U | 是（69-DG-7） |
| G-CCY-1 | CNH／CNY 查匯代碼不一致（依 #1565 實測：`fund_invest_calc`〔mode=yf〕查 `CNHTWD=X`；`services/fund_row.py:91` 先經 `normalize_ccy`（iso）再查 `CNYTWD=X`，`get_fx_rate_by_date` 亦查 `CNYTWD=X`，`fx_yahoo_ticker` 亦查 `CNYTWD=X`（僅限 CNY 輸入）；`normalize_ccy` RMB→`RMBTWD=X`、人民幣→`CNHTWD=X`；`tab3_t7_ledger` 內嵌 `"CNY": 4.45` 備援）；GPT 候選：CNH／CNY 不能無條件互換，別名僅同經濟身份，境內外匯率分列，缺匯率＝Missing、不借買入價或寫死值，合法同幣別 1 為身份換算；幣別別名 ≥8 套（`services/currency.py` 為 L2 SSOT，`sources.py:1572-1606` 因分層另存） | F／U | 是（69-DG-2 幣別＋69-DG-4）；G-ID-1 僅涵基金代碼推導 |
| G-DIV-2 | 配息頻率：平均（`fund_service.py:933-947`）對中位數＋帶寬（`dividend_calendar.py:137-142,344-350`） | U | 是（formula） |
| G-DIV-3 | 月／年配息估算基數：最近一筆（一律當月配）、市值、成本本金、×匯率比；Tab2 年配＝月配×12 對季配基金放大；GPT 候選：月／年配估算只依證實頻率及獨立標記，不把季配當月配、推估不當實績 | U | 是（69-DG-3＋69-DG-5） |
| G-DIV-4 | 還原 NAV 前置驗證與失敗語意：`_total_return_nav` 失敗回原始 NAV；`total_return_series`／`fund_position` 失敗回 None 並以同 ex_date／配息≥NAV 判 restore_failed；`ret_1y_total` 無重複／≥NAV 檢查（同簇 `fund_service:318/868/956` 缺值當零）；GPT 候選：1Y 含息沿 `resolve_1y_total_return` 與 ≥350 天門檻、同級別／幣別／日曆窗，優先已核還原 NAV、不得重複加息，價格報酬單列 〔本人 12/11 已核（`DEC-2026-12-11-07`；GPT c7581269117；原件收據 NV；施工／驗收中，前後對拍＋O1／D1／G1＋CI 未過不生效）：X1 除息日為還原時點，事件日／級別／幣別／覆蓋未證或無法對位→未評，缺配息不當 0，價格報酬與總報酬分列〕 | U | 是（公式與失敗語意） |
| G-DIV-5 | 累計配息 TWD 三語意（模擬 100 萬、實際帳務、手填）欄名需區分；`reinvest` 文件與實作不一致；`investment.py:104` help 寫「MoneyDJ wb05 官方」實為 SSOT | U | 否（UI 文案走草稿先行；作者判斷，GPT／AI2 可改） |
| G-COST-1 | 含息成本：乘法式（`ledger_service.py:121-126`）對減法式（`policy/v2.py:645-647`）；`avg_nav` 單位加權對投資額加權；ledger 與 funds 兩份成本並存、缺才補；GPT 候選：含息成本不得改真帳本原始成本，持有成本、現金配息／再投入、費匯、實際現金流與 XIRR 沿 `Ledger.position`／CHUBB 原契約，G-4 保持 〔本人 12/11 已核（`DEC-2026-12-11-07`；GPT c7581269117；原件收據 NV；施工／驗收中，前後對拍＋O1／D1／G1＋CI 未過不生效）：F1 系統本金契約（HLD 本金守恆）＝原交易實付 TWD（費用／退款依已證交易口徑）為權威，不從獨立均值乘積反推；外部淨現金流、持倉剩餘成本、轉換／贖回及配息分列，轉換承接成本不冒新增投入，部位級／保單級分開；純申購 fx*＝TWD 總成本／原幣總成本，贖回／轉換依已核成本分攤契約、原幣與台幣各自守恆、不直接套純申購式；缺歷史交易證據→None、不猜、不改真 Sheet；CHUBB 原圖／定義 NV，保留原抄欄，對帳差額明示、不覆寫、不冒官方定義；F2 休眠零生產 caller，接線前契約先行，現不改休眠程式；正式公式切換須前後對拍，私帳實際改寫另分、不因核准自動遷移〕 | U | 是（69-DG-3） |
| G-ASOF-1 | MM/DD 補年份兩套（`sources.py:371-379` 對 `repositories/fund/nav_metrics.py:76-90`；後者 :104-112 自承待登記；前者有測試鎖）；與 #1544 D7 同案 | U | 是（69-DG-6 as-of） |
| G-TZ-1 | 台北時區物件 20+ 處（固定 offset、`ZoneInfo`、`pd.Timestamp.now(tz=)`）；`shared/tw_time` 已在 main（production 引用 36 處；D1 補三十六）；與 A1 PR-5 同案，僅收斂、無新語意 | U | 否（收斂；作者判斷，GPT／AI2 可改） |
| G-TZ-2 | ISO→台北字串 ≥8 套（無時區／無法解析／格式不同；`ui_v3/pages/mkt.py:490-498` 無 try）；失敗行為需一句裁示；現況 2026-12-11：`ui_v3/pages/mkt.py::_fetched_at_line_html` 經 `chrome.format_taipei`（`ui_v3/pages/chrome.py:30`）回 None 時走「無法判定」、不 raise；其他實作端為並存登記，不宣稱已統一（D1 補三十六） | U | 是（69-DG-6） |
| G-TZ-3 | 「今天」取法：naive `date.today()`／`datetime.now()` 計數＝實碼 25（A 影響語意 10／B 不影響 15／C 死碼 0）＋註解 3（D1 補三十七，單組計數、未獨立複驗；Cloud 為 UTC 差一天，僅依註解）；A 類之 `ui/` 舊 UI 各點（`cloud_io.py:446` 申購交易日、`data_registry.py:232／524／851`、`tab1_macro_ai.py:349`、`mk_clock.py:289`、`tab1_macro.py:2106`、`ui/helpers/io/freshness.py:139`）登記為「舊 UI 停用、不修」；共用層 `fund_orchestration.py:1352`、`snapshot_repository.py:133` 由 D1 另 PR 修正中；與 A1 PR-5 同案 | U | 是（69-DG-6） |
| G-TZ-4 | `delay_days` 預設 `tz=None` 取 UTC 日，呼叫端傳台北；GPT 候選：評估預設台北僅日期語意，UTC 原 timestamp 保留；與 A1 PR-5、#1545 D6 同案 | U | 是（69-DG-6） |

## 6. 多來源政策表（資料層定義，頁面不得自行決定）

### 6.1 欄位定義（提案，待 Decision Gate）

每個 (canonical instrument, metric) 在資料層必須有一筆政策紀錄，欄位：`primary`、`fallback`（有序清單）、`fallback_trigger`（以明確條件列舉：失敗、空、點數不足、過期、identity 驗證失敗）、`freshness_requirement`（最大可接受 as-of 落後與超過時的行為：警示｜扣留）、`identity_validation`（以何鍵比對：canonical id、ISIN、幣別、級別）、`conflict_behaviour`（同 as-of 兩來源超過容差時：記錄並選定｜扣留顯示「⬜ 資料來源不一致，暫無法判定」）。

### 6.2 現況（引用審計 A §6，並以附錄 A 重驗其中標註者）

| 路徑 | primary → fallback（程式碼中的順序） | fallback trigger | freshness requirement | identity validation | conflict behaviour |
|---|---|---|---|---|---|
| A 鏈基金 NAV series | Allianz 站（部分代碼）→ FundClear（≥20 點）→ Cnyes（≥20）→ TCB（≥10）→ 保險子網域 → www MoneyDJ → SITCA → … → Morningstar → Yahoo(secId.F) → AlphaVantage → 公司站 → 救援（引用審計 A） | 前一來源點數不足 | 無 | 代碼字串原樣送各來源；僅對非原生來源事後做幣別 swap 檢查 | 第一個夠長的來源勝出，不比對 |
| Sheet `nav_history` 合併 | 在 A 鏈之後 | Sheet 可讀 | 無 | 僅 `reconcile_row_currencies` | live 同日勝出，靜默；只記錄 `added` 筆數 |
| `get_latest_nav` | Yahoo（基金代碼當 ticker）→ Yahoo(secId) → cnyes → Morningstar | 第一個非空且 >0 | 無 | 非原生來源有幣別檢查；代碼恰巧等於無關 Yahoo 符號時無名稱／價格健檢（I） | 第一個勝出；完全不含 TDCC／FundClear／MoneyDJ |
| vNext（經 A 鏈，關閉歷史） | 同 A 鏈 | 同 | >10 天扣留 | 加 `full_key` 相等、禁 secId 名稱搜尋來源、持股幣別 gate | 扣留或標示，仍不做兩來源比對 |
| 舊版 FX `get_latest_fx` | Yahoo 5d → FRED DEX* → open.er-api → Frankfurter | 第一個成功 | 無 | 不適用 | 第一個勝出 |
| vNext FX | Sheet `market_indicator`／session 列；Yahoo 路徑閘門關閉 | — | obs_date ≤ NAV 日 | — | 主鍵衝突不採用並顯示錯誤文字 |

**文件與程式差異（僅記錄，不改 `CLAUDE.md`）**：`CLAUDE.md` §2.1 的衝突裁決寫「FundClear（境外）主、TDCC（境內）主、MoneyDJ 補強」。程式碼中 TDCC 只供 meta（`_src_tdcc_meta`，附錄 A 重驗），不在 NAV series waterfall 內；Allianz 站對部分代碼排在最前。實際 precedence 是否需要與文件對齊，是 Decision Gate 項目（source precedence）。

## 7. Source conflict record（提案，審計 D(d)）

同 canonical instrument、同 metric、同 as-of 的兩來源數值超過容差時，不得靜默選一個，必須產出一筆紀錄（扁平欄位）：

`canonical_id`（過渡期＝fund_code 或 ticker）、`metric`、`as_of`（營業日 ISO）、`currency`、`share_class`（可為 None）、`selected_source`、`selected_value`、`rejected_source`、`rejected_value`、`difference`（絕對與相對）、`reason`（precedence｜freshness｜identity_mismatch｜unit_mismatch｜undeterminable）、`freshness`（選用與被拒絕來源各自的 `fetched_at` 與使用的 max_age 規則）、`resolution`（`selected` 或「⬜ 資料來源不一致，暫無法判定」）、`detected_at`。

- 無法判斷（`reason=undeterminable`）時，各頁一律顯示「⬜ 資料來源不一致，暫無法判定」，不顯示任何一個來源的值。
- 放置：欄位名稱、reason enum、容差常數放 L0 `shared/`；紀錄建構與 resolution 政策放 L2 `services/`（純函式）；L1 只供候選值與屬性；L3 只渲染紀錄或「⬜」文字。
- 容差值、是否持久化（例如寫入 Sheet 紀錄）皆為 Decision Gate 項目，本輪不提案數值。

## 8. 自動化一致性測試（**C1–C9、X1–X4（`xfail(strict=True)`）、C10–C15 已實作為特徵化測試**：`tests/test_xview_characterization.py`、`…_c10_c14.py`、`…_c12_c13_c15.py`；**X5／X6 仍無測試**；以下為原提案文字）

原則：同 canonical ID＋同 metric＋同 as-of 的單一基金／持股／配置／AI input 必須一致。檔名建議 `tests/test_cross_view_consistency_*.py`，共用 stub 放 `tests/_xview_fixtures.py`（yf Series 含 `source`／`fetched_at`／`exchange_tz` 屬性、FRED frame、A 鏈結果、FX series、凍結 `now`）。同來源同 as-of 的比較用 `math.isclose(rel_tol=1e-9, abs_tol=1e-12)`；`services/reconcile.py` 的容差（abs 0.005／rel 0.05）只用於跨來源對帳，不得拿來掩蓋 view 漂移。每個案例同時斷言值、as-of、source 標籤相等，且沒有任何 view 悄悄丟棄衝突紀錄。

**特徵化測試（現在可寫，斷言目前行為並記錄分歧，不是 xfail）**

| ID | 內容 |
|---|---|
| C1 | vNext 內部：B 線 `vol_index` 列與 `build_market_view` 的 VIX，用同一 stub 經 monkeypatch 的 `fetch_yf_close_with_error`，斷言 obs_date／值／source 相等 |
| C2 | 同上，對 ^TWII／^GSPC／US10Y／US2Y 兩處重疊者 |
| C3 | 舊版與 vNext 的 VIX：stub 最後一根為「今日 UTC」未收盤 K 棒；斷言 `get_latest_vix` 取最後一根而 market_view 排除（記錄已知分歧，canonical 層完成後改為相等） |
| C4 | 快取鍵：`fetch_yf_close("^VIX")`、`("^VIX","5y")`、`("^VIX", range_="5y")` 以計數 transport stub，斷言產生 N 次不同取數（固定目前分歧；有人靜默合併會紅燈） |
| C5 | 基金 NAV／NAV date／currency：同一 `chain_fetch` stub，經 hld 與 exp 入口對同一代碼，斷言 nav、nav_date、currency、source 相等 |
| C6 | 1M／3M／1Y 報酬：同一 NAV series 經 `fund_service`、`fund_row.process_one_fund` 與所有輸出報酬的 consumer；另加 AST 守衛（仿 `tests/test_ssot_2c_fund_position.py`）禁止第二套報酬實作。**需先做報酬實作盤點，目前數量未知（UNVERIFIED）** |
| C7 | FX：`get_fx_rate_by_date`／`fx_and_main` 對 `build_fx_indicator_table(["USD"])` 同 stub，比對匯率並斷言 obs_date 關係（vNext 前一週日、舊版原始）。⚠️ `FX_OBS_DATE_RULE_VERIFIED=False` 時 vNext 不取數，此案需在測試中顯式處理閘門，未驗證可行性 |
| C8 | AI 輸入：以同 stub 建 `ai_service` 的 key_inds 與 market_view，斷言 VIX／SP500 值與日期；預期目前不同，作為特徵化 |
| C9 | AST 守衛：禁止在 allow-list 外新增直接 `fetch_yf_close("^VIX"…)` |

**C10～C15 characterization 具名對映（只鎖現況，非核准語意）**：C10 σ／Sharpe／Sortino／rf（G-RISK-1、G-RISK-2）、C11 Calmar／MaxDD（G-RISK-3、G-RISK-4）、C14 HY／VIX 門檻（G-MACRO-1、G-MACRO-2；VIX 18 保留值入斷言）＝#1560（已合併）`tests/test_xview_characterization_c10_c14.py`；C12 配息率窗口（對 69-DG-5〔#8 年化配息率窗口〕之窗口邊界）、C13 配息頻率（G-DIV-2）、C15 CNH／CNY 查匯代碼（G-CCY-1）＝#1565（已合併）`tests/test_xview_characterization_c12_c13_c15.py`。這些測試只是 characterization：以 `test_char_agreement_*`／`test_char_divergence_*` 鎖現況，「缺值當零」或「以不完整資料冒充完整」者不鎖成預期值、改以 `xfail(strict=True)` 表達；實測差異不代表核准語意，測試已合併也不代表公式成立或任何金融 Gate 解除。**尚無 characterization、仍屬提案（不構成施工授權）**：G-DIV-3（月／年配息估算基數）與 G-TZ-1..4（時區物件、ISO→台北字串、「今天」取法、`delay_days` 預設）。

**阻塞中的測試（`xfail(strict=True)`，reason 寫「需 canonical instrument 層／Decision Gate」；strict 的用意是有人未計畫地修好時 CI 變紅，逼人移除標記）**

| ID | 內容 |
|---|---|
| X1 | 舊版風險雷達 VIX＝🌍 VIX（值＋as-of） |
| X2 | AI input 的 VIX／SP500／FX＝頁面值 |
| X3 | 持股估值 NAV＝單一基金 NAV（同 ISIN＋級別＋幣別；需 canonical id） |
| X4 | alo 配置估值＝持股估值（同 as-of 與 FX cutoff） |
| X5 | 兩來源同 as-of 不一致時必須產出 conflict record（需 resolver） |
| X6 | Sheet 內的 NAV／價格不得被當市場資料 SSOT |

審計 C 另提五個測試點（identity 金鑰一致性對照、Morningstar `results[0]` 拒收錯級別、single/hld/alo 同鍵同日 NAV 相等、四套 units×NAV×FX 同輸入比較、AI 快照指紋隨 NAV 變動而變），可併入 C5、X3、X4 與 BL-0523；**以上全部是提案，本批沒有新增任何測試檔。**（2026-10-28 後續：客戶 `DEC-2026-10-28-03` 裁示先做 C1～C9，測試已落地於 `tests/test_xview_characterization.py`，結果見附錄 B。）

審計 D 另列現有可借鑑的測試：`tests/test_mk_ssot_unification.py`（同 fund dict 跨 caller 同 verdict）、`tests/test_ssot_2c_fund_position.py`（AST 守衛）、`tests/test_cross_site_cutoffs.py`（VIX 22／30 門檻）、`tests/test_reconcile.py`、golden 檔 `tests/test_nav_table_golden_c3a.py`（引用自審計 D，未重驗）。

## 9. Decision Gate 清單（DG 編號一律帶來源前綴 69-DG-n，避免與 BL-0428／BL-0438 的 DG 編號混用；客戶 2026-10-28：下列任一項需變更時，走 Decision Gate）

| Gate | 內容 | 本輪是否變更 |
|---|---|---|
| 69-DG-1 source precedence | 基金 NAV 的 primary／fallback 次序；`get_latest_nav` 是否併入 A 鏈；TDCC 角色；文件與程式次序對齊 | 否 |
| 69-DG-2 canonical identity | canonical 基金識別（代碼、ISIN、share class、幣別、平台後綴）與推導單一實作；幣別代碼與別名（G-CCY-1） | 否 |
| 69-DG-3 valuation methodology | units×NAV×FX 單一實作、成本 vs 市值、護欄 | 否 |
| 69-DG-4 FX cutoff | FX 日期規則（最新價｜前一週日｜≤NAV 日）、`FX_OBS_DATE_RULE_VERIFIED` 開閘條件 | 否 |
| 69-DG-5 formula | 報酬窗口（列數｜日曆）、含息｜價格、年化口徑、benchmark 對應；風險指標（G-RISK-1..4）、配息公式（G-DIV-2..4） | 否 |
| 69-DG-6（延伸） | freshness 門檻統一（警示｜扣留）、as-of／收盤規則、source conflict 容差；時區與時間格式（G-ASOF-1、G-TZ-1..4） | 否 |
| 69-DG-7 總經燈號／門檻 SSOT | 總經門檻與燈號判讀的單一來源（G-MACRO-1..8）；VIX 18 僅指快照卡「平靜」綠界 `_VIX_SNAPSHOT_CALM`（客戶 2026-07-23 拍板、須保留；全站 22／30 不在該裁示內） | 否 |

**第一個排序步驟的選項（以下只是總管 RECOMMENDATION，不是已決定、不是核准）**

| 方案 | 內容 | 優點 | 缺點 | 風險 |
|---|---|---|---|---|
| A | 先定 canonical identity contract（69-DG-2）：單一 `resolve_instrument` 推導 + 級別／幣別欄位，其餘稍後 | 其他 Gate（NAV precedence、估值、AI）都要靠它當鍵；缺它則任何一致性測試沒有可比較的鍵 | 範圍動到持股 Sheet 欄位與 `fund_keys`、舊版金鑰推導，波及面最大 | 平台後綴語意（不同 NAV 序列）處理錯誤會讓現有持股對錯序列 |
| B | 先做 characterization 測試（BL-0520 的 C1～C9）固定現況，不動行為 | 零行為變更；讓分歧變成會紅燈的紀錄；可平行於 BL-0509 | 不能解決任何不一致，只是量測 | 測試固定了「錯但穩定」的行為，後人可能誤當規格 |
| C | 先收斂單點：`get_latest_nav` 併入 A 鏈（69-DG-1／69-DG-3） | 去掉一條獨立 NAV 路徑，影響 T7 市值與費用扣除 | 改變 T7 估值數字；舊版 Yahoo 優先的行為會變 | 數字改變須客戶確認，且 precedence 變更屬 Gate |

**總管推薦（RECOMMENDATION，可被客戶推翻）：先做方案 B**（characterization 測試），再依其結果請客戶就方案 A 簽 69-DG-2。理由：不改任何 precedence／identity／formula，符合本輪範圍；測試能把本文「機制層級」的 INFERENCE 轉成可重跑的證據，讓客戶簽 Gate 時有據。canonical contract 實作啟動時，依 Model Gate 評估升 Opus（客戶原文：「若進入 canonical data contract／source precedence 實作，再依 Model Gate 評估升 Opus」）。

## 10. 揭露：這份文件是怎麼來的、哪裡沒有驗

- **單一寫作組**依四份獨立唯讀審計報告寫成，**未經第二組獨立驗證**；依 `CLAUDE.md` §-2 規則 6，本文所有全稱句只能當待驗事項。涉及治理規則與 data semantics，**合併前需要至少一組真正獨立的稽核**（`DEC-2026-10-16-05` 風險分級）。
- 四份審計**全程無網路**，只用 `git grep`、`git show` 與讀碼；**沒有任何一條數值落差被實際觀察到**。本文所有「不一致」是機制層級；落差大小、是否已在使用者畫面發生，皆 UNVERIFIED。客戶曾實際遇過同基金在不同頁顯示不同值，但本輪審計不能指出是哪一條機制造成的。
- 各審計自己標為 UNVERIFIED 的事項，忠實帶入：A——「沒有其他路徑做兩來源 NAV 比對」只在指定路徑成立；Sheet 內容、`market_indicator` 是否有 USD 列、`ui/tab5_data_guard.py` 的快取、`fund_keys` 與 `normalize_domestic_code` 是否對每個代碼解出同一檔基金，均未查；B——`portfolio_tracking`／`portfolio_frontier` 未讀、`_BENCH_TTL_SEC` 值未讀、「vNext 沒有 benchmark」為 UNVERIFIED、FX 單位慣例未窮舉；C——tab2／tab3 render 碼未全讀、「沒有其他 canonical id 函式」為 UNVERIFIED、舊版 UI 是否顯示 latest-from 未讀；D——盤中分歧幅度未知、「沒有其他股票／ETF 價格消費者」為 UNVERIFIED、快取鍵相等測試的缺席僅由檔名推得。
- **審計報告之間與對 repo 的差異（不抹平）**：(1) 審計 C 讀本機 `b17029d1` 並**未**與 `10e4670c` 對 diff（較 main 少兩個 commit，標題顯示為 ui_v2 市場圖表與文件同步）；審計 A 稱兩者在其讀的目錄下 diff 為空；審計 B 自述 `git diff --stat` 輸出「看起來是空的」。本文引用 C 的 FACT 時，重驗過的條目已改在 `10e4670c` 上跑（附錄 A），其餘為「引用自審計報告，未重驗」。(2) 審計 C 指出選股池幣別在資料類別註解寫「空＝未知，抓取時退 USD」而程式碼路徑寫「幣別未知則不以 USD 猜測」，審計自己標為「mixed, flag」，本文不裁決。(3) 審計 D 的 C7 提案（比對 `build_fx_indicator_table(["USD"])`）與審計 B 的 X3（FX 閘門關閉時 vNext 不取數）存在張力，本文已在 C7 註明。(4) `CLAUDE.md` §2.1 與程式的 TDCC 角色不符（G-DOC-1）。
- **本文使用的主觀判斷**：把四個審計的 D／X／R 系列合併成 G 系列編號並重新歸類，歸類、Consistent? 欄的燈號文字與 DG 欄的「是／否」皆為寫作組判讀，可被推翻。
- **登記不構成動工授權**（`CLAUDE.md` §-1）。本文不授權任何 source precedence、canonical identity、FX、公式或估值的變更；也不授權新增 view。

## 附錄 A　重驗指令與結果（main `10e4670c`，2026-10-28 實跑）

指令在 repo 根目錄、以 `10e4670c` 為讀取基準。每列結論只對該列的範圍成立。

| # | 宣稱 | 指令（基準 `10e4670c`） | 實際輸出摘要 | 判定 |
|---|---|---|---|---|
| 1 | `FX_OBS_DATE_RULE_VERIFIED` 為 False | `git grep -nE "FX_OBS_DATE_RULE_VERIFIED\s*=" 10e4670c -- . ':!docs' ':!tests'` | `services/v2_tables/market_indicator.py` 的賦值為 `False`，該範圍 1 處 | 重驗成立 |
| 2 | `NAV_HISTORY_PROVENANCE_VERIFIED` 為 False | `git grep -nE "NAV_HISTORY_PROVENANCE_VERIFIED\s*=" 10e4670c -- . ':!docs' ':!tests'` | `services/v2_tables/nav_dividend.py` 的賦值為 `False`，該範圍 1 處 | 重驗成立 |
| 3 | `get_latest_nav` 回傳裸 float、無日期無來源，且有兩個定義處 | `git grep -n "def get_latest_nav" 10e4670c -- repositories services` 再讀 `repositories/fund/fx_and_main.py` 該函式開頭 | 兩處：`repositories/fund/fx_and_main.py` 本體與 `services/fund_service.py` 門面；簽名回傳 `"float \| None"`，docstring「回傳：最新淨值 (float)，全部失敗回 None」 | 重驗成立（回傳型別；「無日期無來源」由簽名推得） |
| 4 | TDCC 只供 meta、不在 NAV series waterfall | `git grep -n "_src_tdcc" 10e4670c -- repositories/fund` | 僅見 `_src_tdcc_meta`（`sources.py` 定義，`fund_orchestration.py` 兩處呼叫）與 `declared_profile.py` 引用；未見 `_src_tdcc_nav` 之類的 NAV 取數函式 | 重驗成立（指令範圍 `repositories/fund`；全 repo 窮舉為 UNVERIFIED） |
| 5 | `share_class`／`canonical_id` 在 `.py` 中不存在 | `git grep -ciE "share_class\|ShareClass" 10e4670c -- '*.py' ':!tests'`；`git grep -ciE "canonical_id\|canonical_instrument" 10e4670c -- '*.py'` | 兩條皆無任何檔案有命中（每檔計數皆 0） | 重驗成立（`*.py` 範圍；基準 `10e4670c`；現況 2026-12-11：`shared/fund_identity.py`、`services/fund_identity.py` 已含 canonical 物件，此列命中數已不為 0） |
| 6 | `_morningstar_search_secid` 取 `results[0]` | `git grep -n "results\[0\]" 10e4670c -- repositories/fund/sources.py` | `sources.py` 內 `sec_id = results[0].get("i", "")` 與 `results[0].get("n", "")` | 重驗成立（「不驗 ISIN／名稱」由審計 C 讀碼得，未逐行重驗） |
| 7 | 1Y 含息 SSOT 窗口門檻 350 天 | `git grep -nE "RET_1Y_RESTORED_MIN_WINDOW_DAYS\s*[:=]" 10e4670c -- shared services` | `shared/signal_thresholds.py` 定義為 `350`；`services/fund_total_return.py` 與 `services/fund_service.py` 以 `<` 比較使用 | 重驗成立 |
| 8 | `fund_keys` 檔頭自陳其他輸入未逐一比對 | `git show 10e4670c:services/v2_tables/fund_keys.py` 並檢視檔頭 | 檔頭寫「其他輸入兩邊是否一致，本組沒有逐一比對。」 | 重驗成立 |
| 9 | 新鮮度門檻常數 | `git grep -nE "NAV_NOT_READY_DAYS\s*[:=]\|MJ_FRESH_DAYS_(GREEN\|YELLOW)\s*[:=]" 10e4670c -- shared ui_v2` | `MJ_FRESH_DAYS_GREEN=2`、`MJ_FRESH_DAYS_YELLOW=7`（`shared/signal_thresholds.py`）；`NAV_NOT_READY_DAYS=10`（`ui_v2/thresholds.py`） | 重驗成立 |
| 10 | `ytd` 只有讀取點、無產生者 | `git grep -nE "\"ytd\"\|'ytd'" 10e4670c -- '*.py' ':!tests'` | 僅 `ui/tab2_single_fund.py` 的鍵列表中出現一次 | 重驗成立（字面鍵；以其他方式產生的 `ytd` 變數為 UNVERIFIED） |
| 11 | 舊版持股 session 副本無 `loaded_at` | `git grep -nE "loaded_at" 10e4670c -- ui` | 無輸出 | 重驗成立（`ui` 範圍） |
| 12 | `_merge_nav_history_series` 以 live 同日勝出；`get_latest_fx` 快取 300 秒；持股批次載入先清全部快取 | `git grep -nE "groupby\(level=0\)\.last" 10e4670c -- services/fund_service.py`；`git grep -nE "_FX_CACHE_TTL\s*=" 10e4670c -- repositories`；`git grep -n "clear_all_caches" 10e4670c -- ui/helpers/portfolio/load.py` | 合併式為 `pd.concat([s_hist, s_live]).groupby(level=0).last()`（live 在後，故同日 live 勝出）；`_FX_CACHE_TTL = 300.0`；`load.py` 內有 `clear_all_caches` 呼叫 | 重驗成立 |
| 13 | `compute_1y_total_return_mk_simple` 無 production caller 但仍匯出 | `git grep -n "compute_1y_total_return_mk_simple" 10e4670c -- '*.py' ':!tests'` | 命中為定義、`services/health/__init__.py` 匯出與 `shared/schemas.py` docstring 提及 | 重驗成立（無 import 之外的呼叫點；非窮舉保證） |
| 14 | 未重驗項 | — | 其餘審計報告宣稱（含各表的 TTL 數值、`_BENCH_TTL_SEC`、`^VIX` 呼叫點數量、wb01 域內恆為空、T7 `_FX_FALLBACK` 之外的細節）皆為「引用自審計報告，未重驗」 | 未重驗 |

本附錄沒有跑負控（刻意壞掉的對照組）；各指令的「無輸出」結論只代表該指令在該範圍沒有命中，不證明指令本身有效。


## 附錄 B　BL-0520 實測結果（2026-10-28；`DEC-2026-10-28-03`）

> **描述現況，不代表核准現況語意。** 本附錄整理 `tests/test_xview_characterization.py`（+ `tests/_xview_fixtures.py`）的量測，不是規格。
> 量測一律使用替身輸入（不打網路、不讀試算表）；沒有改任何 production 行為。「會造成使用者看到不同數值」只在**同一組替身輸入經兩條程式路徑得到不同值**時才標「是」；
> 其餘標「機制」（路徑確實分歧，但本測試沒有展示出不同的數值）。替身的數值是刻意設定的，**不代表真實來源會回這些值**。
> **執行結果**：2026-10-28 本機實跑 41 passed、4 xfailed（C4 當時以環境外外掛把 `shared.schemas` 換成空操作，因為該本機沒有 pandera）；2026-12-08 於 main `912db1df` 重跑同為 41 passed、4 xfailed；CI 結果未驗。
> **獨立稽核**：本附錄由實作組單組寫成，**尚未經第二組獨立稽核**（客戶 `DEC-2026-10-28-03` 要求 C1～C9 完成後做獨立稽核）。

| Case | 量測內容 | 已證實一致 | 已證實不一致 | 會造成使用者看到不同數值？ | 尚無法驗證 |
|---|---|---|---|---|---|
| C1 | B 線 `vol_index` vs 🌍 view VIX（同替身） | 最新 obs_date 2026-10-26、值 19.25、取得時間相同（僅證明下游轉換在共用同一替身時一致，不是來源一致；替身 `exchange_tz`＝`Etc/UTC`，時區規則未施測） | 取數形式（`("^VIX",)` vs `("^VIX","5y")`）；B 線列無來源標籤、view 有 `Yahoo:^VIX` | 否（同值）；機制：兩份獨立取數，各自快取 | 兩次取數落在不同時間點內容不同時的偏差（未模擬） |
| C2 | `^TWII`／`^GSPC`／US10Y／US2Y 的第二條路徑 | view 內 `^TWII`／`^GSPC` 以 `"5y"` 取數、最新值＝替身末根已收盤 K 棒（轉換對替身的反應；`Etc/UTC` 替身，台北／紐約時區未施測，非來源一致證據） | — | 否 | B 線沒有這四個鍵（結構上無可比對），故「vNext 內部一致」無法驗證；US10Y／US2Y 的 FRED 路徑本測試未打（無金鑰、不連線） |
| C3 | 舊版 `get_latest_vix` vs vNext VIX | 最後一根已收盤時兩者相等（19.25） | 最後一根為取得當日（UTC）未收盤 K 棒：舊版 25.0、vNext 19.25（2026-10-26） | **是**（替身；前提：Yahoo 收盤前就回該根） | 真實 Yahoo 在各時段是否回未收盤根（未連線） |
| C4 | `fetch_yf_close` 快取鍵 | 完全相同的呼叫形式共用一個條目；`fetch_yf_close_with_error("^VIX","5y")` 命中 `("^VIX","5y","1d")` | 六種形式 `("^VIX")`×2、`("^VIX","5y")`、`range_="5y"`、`("^VIX","5y","1d")`、`("^VIX","2y")` → 取數 5 次（預設 2y 與明寫 `"2y"` 也是兩條目） | 否（機制；`fetched_at` 可差至 10 分鐘） | 真實 TTL 到期行為 |
| C5 | 基金 NAV：呼叫形式、入口、Sheet、`get_latest_nav` | 裸碼／小寫／兩種網址／`auto_fetch_moneydj` 的序列末筆（2026-02-27／12.99／`FundClear:GetFundNAV`）相同；`auto_fetch_moneydj` 先試的 yp010000 網址與使用者貼的逐字相同時共用快取；無 Sheet 累積點時 vNext hld 列與 alo `latest_nav` ＝ 舊版末筆；Sheet 累積點較舊時最新 NAV 相同 | 裸碼／小寫／yp010001／yp010000 各自一個 L1 快取條目（來源瀑布各跑一次）；純碼先 yp010000 再 yp010001、網址形式不重試；meta 純量 `nav_latest`（10.24）與序列末值（12.99）無核對；Sheet 有較新累積點：舊版 99.0@2026-03-05（`metrics["nav"]` 99.0）vs vNext 12.99@2026-02-27（閘門 `gate_closed`）；Sheet 較舊點使舊版序列多一列（301 vs 300）；`get_latest_nav` 回裸 float 11.11（Yahoo 優先）vs A 鏈 12.99 | **是**：僅 Sheet 較新累積點（99.0 vs 12.99，同一組輸入）。`get_latest_nav` 11.11 vs A 鏈 12.99：機制已證實（來源優先序），數值差異＝stub 輸入刻意不同，非同輸入證據。其餘為機制 | tab2 banner 實際讀純量或序列（未渲染）；Morningstar `results[0]` 不驗 ISIN（G-ID-3，未測）；exp 頁 15 分鐘 memo（G-NAV-8，未測）；舊版持股 session 無 TTL（G-NAV-4，未測）；真實來源給不同值的頻率 |
| C5b | 識別鍵推導（9 種輸入 × parse／canonicalize／policy 抽取／fund_keys／build URL） | 一般輸入（裸碼、大小寫、平台後綴、三種網址）下 parse、canonicalize→parse、fund_keys 代碼相同；平台後綴一致被保留（`ACDD01` ≠ `ACDD01-EQTAL005`） | policy `_extract_code_from_url`：含 `#frag` 得 `ACDD01#FRAG`、`?area=TW&a=…` 得 `TW`（其餘推導得 `ACDD01`）；`build_moneydj_url` 對網址輸入保留大小寫、對裸碼轉大寫；production `.py` 無 `canonical_id`／`share_class` 符號 | 機制（人工構造輸入；真實政策列是否含 fragment／decoy 參數未驗；未端到端展示誤配） | `_ttl_cache` 鍵正規化（原樣字串，已於 C5 量到）；`fetch_fund_from_moneydj_url` 內 fallback regex（實務上被 parse 擋在前面，未獨立量測）；ISIN／幣別／級別（無欄位可比較） |
| C6 | 報酬公式 | 300 營業日無配息：`ret_1y`＝`ret_1y_total`＝23.95、窗口 351 天、SSOT 閘門 ok；週頻序列窗口 1043 天不被閘門擋（SSOT 回 ok／74.5） | 週頻 150 點：`ret_1y`＝None、`ret_1y_total`＝74.5%（窗口 1043 天）、vNext `fund_metrics` 以測試選定的「最後 365 日曆日」窗 17.5%（production 窗口為使用者所選，非固定 365 天）、`ret_1m` 取 22 列＝22 週；短窗（120 營業日）原始 `ret_1y_total` 有值而 `resolve_1y_total_return` 回 `window_short`；同一 fund dict 的「近 1M」：健診 `_period_ret` 9.99（wb01 優先）vs 衛星戰情室 1.64（自算） | **是**：週頻 150 點三口徑、短窗 `ret_1y_total` vs SSOT 閘門（同輸入；週頻稀疏度為替身假設）。近 1M 9.99 vs 1.64：機制已證實（欄位選擇：wb01 優先 vs 自算），數值差異＝stub 輸入，非同輸入證據 | 報酬實作總數盤點（規格要求，未做全稱掃描）；tab2 AI 快照／tab3 表欄實際讀哪個鍵（未渲染）；R9／R11 的實際輸入 |
| C7 | FX 與估值 | `FundPosition.value_twd` 與 `enrich_returns` 同輸入同值（31400）；閘門關閉時 B 線不寫 USD 列（pending `fx_obs_date_rule`）而舊版 `get_latest_fx` 回 31.4 | 閘門人工打開：K 棒日 2026-10-26 → obs_date 2026-10-23（前一平日）、值 31.4，舊版同值無日期；（閘門人為開啟下）NAV 日 2026-10-22：alo 取 obs_date≤NAV 日 31.35＝31350 vs 舊版最新價 31.4＝31400；`enrich_returns` 有 0.2～5 倍護欄（`cost_nav`＝1 時清空市值）而 `FundPosition`／alo 無 | **機制已證實（閘門人為開啟）**：31350 只在測試人為打開 `FX_OBS_DATE_RULE_VERIFIED` 時存在，production 閘門關閉，現況畫面差異＝vNext 缺換算匯率 vs 舊版 TWD 數值（函式層，畫面未渲染）；護欄案例（清空 vs 31400）為同輸入不同輸出的函式層證據 | `policy_fee_optimizer` 第四套實作未量；T7 FX 退回帳本平均／寫死表（G-FX-3）；組合報酬 merge_asof 7 日容忍；畫面「⬜ 缺換算匯率」字樣（未渲染）；`FX_OBS_DATE_RULE_VERIFIED` 為 False 時的真實畫面 |
| C8 | AI 輸入與快取 | — | `render_ai_summary_widget`：session 內已有 AI 文字時，快照改變仍顯示舊文字、磁碟快取查詢未被呼叫；tab3 AI 快照指紋與健檢快取指紋不含 NAV 值、匯率（序列長度才算）；`analyze_portfolio_mk_advisor` 指標行只輸出 `- VIX: <value>`，無 as-of、無來源 | 機制（函式層；真實頁面 session 生命週期未驗證） | 規格原 C8（`ai_service` key_inds vs `market_view` 值與日期）：`indicators` 是呼叫端傳入的 dict，呼叫端組裝（總經分頁）本批未執行，故「AI 輸入值是否等於 🌍 頁值」**尚無法驗證**；G-AI-1（One AI Brain 未實作）屬結構事實 |
| C9 | 直接 `fetch_yf_close*("^VIX")` 呼叫點 | AST 字面第一參數 `"^VIX"`：`services/fund_service.py`（1）、`liquidity_engine.py`（1）、`risk_radar.py`（2）、`services/macro/us_indicators.py`（1，經包裝 `_yf_iso("^VIX","5y")`），共 5 處（現況棘輪，不是核准） | — | 不適用 | 名稱集合只含 `fetch_yf_close*`／`_yf_close`／`_yf_iso`／`_yf_s`；以常數（`market_view.VIX_TICKER`）、變數或其他包裝傳入的呼叫點掃不到，故非全站窮舉 |
| X1～X4 | 期望不變量（`xfail(strict=True)`，不是核准語意） | — | X1 舊版 VIX＝view VIX、X2 快照變更不顯示舊 AI 文字、X3 `get_latest_nav`＝A 鏈 NAV、X4 alo 市值＝舊版市值：目前皆不成立 | 見 C3／C8／C5／C7 | X5（兩來源同 as-of 不一致須產生 conflict record，需 resolver）、X6（Sheet 內 NAV 不得被當市場資料 SSOT）**未寫測試**：現況沒有可量測的入口 |

**本附錄沒有跑負控**；上列「一致」只代表在該替身與該呼叫形式下相同，不證明真實來源下一致。

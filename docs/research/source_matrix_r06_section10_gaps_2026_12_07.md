# r06 §10 尚缺資料：官方／免費替代來源矩陣（研究；**不接入、不取數、不新增來源**）

| 項目 | 內容 |
|---|---|
| 角色／性質 | B（資料層）研究底稿；依 AI2 派工（前置解阻 B/D/G）與客戶 A5／A8（c7480646034：合法替代、最小差額、恢復條件；研究不接真 caller）。**研究≠接入、研究≠正式使用、矩陣≠授權** |
| 基準 | main `f7494e79`；r06 §10 `docs/design/new_ui2_current_target_r06_2026_12_07.md`；本檔為 `docs/research/` 單檔，不改任何程式、測試、SSOT、規格 |
| 標記 | **FACT**＝讀 repo／#1296 留言所得（附出處）；**候選**＝只列研究線索、不定值；**NV**＝本檔未驗證、無證據 |
| 誠實揭露（最重要） | **2026-12-10 更新（B1，單人、未經第二組驗證）：** 已離線讀 `probe/twse-eps-results` 61 份跨 run 報告（2026-10-27～12-09；零取數）與以唯讀網頁研究工具讀官方說明／條款頁（§1.5 表列 16 列，逐列標示已讀／未讀；NDC 主機 DNS 解析失敗，未重試）；其餘仍 NV。**頁面文字為第三方內容，摘述不等於授權判定（條款判定留 G1、金融語意留 P1）。** 以下為 2026-12-07 原稿揭露（部分已被 §1.4／§1.5 取代）：**本檔原稿沒有讀到任何供應方條款原文。** 容器出站代理對各供應方主機回 403，G 於 c7478810655 §0／c7431824642 §0 已記同況；本回另有一次主機可達性掃描被平台自動分類器拒絕，**未重試、未改道**（見末節）。因此**所有「授權條款」「歷史深度」「PIT」「發布節奏」等供應方事實一律 NV**，不以一般知識代替；下表「FACT」欄只含 repo 內可驗的程式／探測／裁示事實。 |
| 不變 | 無新增來源、無取數程式、無門檻／公式變更；白名單仍為空；FRED／H.15／Treasury 的 HOLD 與熔斷、`LIVE_ENABLED=False`、R2 UNKNOWN／R3 R4 False 照舊。 |

## 0. 查重（不重做）

| 既有成果 | 出處 | 本檔與其關係 |
|---|---|---|
| 國際市場 61 列來源矩陣（來源存在／取數驗證／日期驗證／核准四概念分開） | `docs/evidence/international_market_source_inventory_2026_11_09.md` | 沿用其四概念；**不重列 61 列**；本檔只就 r06 §10 的缺口補「替代來源研究線索」 |
| 逐「來源×指標」權利台帳（白名單初始空、條款原文 NV） | #1296 c7431824642；G 補 F5 權利欄 c7478810655 | 權利欄全部沿用 G；本檔不下權利判定 |
| TWSE／MOPS 公開端點探測（BL-0509，shadow） | `docs/v2/68_bl0509_eps_probe_result.md`、`docs/evidence/probe_twse_eps/README.md` | 台股官方來源的**唯一既有取數證據**；條款頁只記「出現次數」，**不下授權結論** |
| FRED 逐版次（vintage）L1 | `repositories/macro/fred_vintage.py`、`tests/test_fred_vintage_l1.py` | PIT 機制已有碼；**未以真實回應實測**（檔內自述） |
| VIX 無備援 | BL-0380（deferred）、`DEC-2026-10-19-02` 第 4 項 | 本檔列研究線索，**新增 `VIXCLS` 取數仍須客戶裁示** |

## 1. 缺口 → 候選替代來源（研究線索）

欄位意義：**可研究**＝在現行已核授權範圍內，離線讀既有證據即可；**可正式使用**＝須另有權利核定（G）＋客戶 Gate＋獨立驗收；本表全部「可正式使用＝否（未核）」。

### 1.1 VIX 備援（BL-0380）

| 候選 | repo FACT | 授權條款 | 欄位／頻率 | 歷史深度 | PIT／修正 | 缺漏處理／對帳 | 可研究 | 可正式使用 | 需要的證據（誰） |
|---|---|---|---|---|---|---|---|---|---|
| Yahoo `^VIX`（現行唯一源） | 只有此一源；`docs/evidence/fx_obs_date_winter_probe_2026_11_08.md` §0／§2（E1174）有探測：回應自報 `America/Chicago`、觀測日規則另文 | NV（Yahoo 條款頁讀取失敗；`DEC-2026-10-27-41` 僅市場頁 Data View） | 日、指數點數（FACT：`mi.INDICATOR_SPECS` 的 `vol_index`） | NV | NV | 現行：失敗→系統錯誤；無對帳源 | 是（既有） | 僅 Data View | — |
| FRED `VIXCLS`（舊文字曾稱備援，已更正） | **未實作**；僅 `ui/tab6_manual.py:196` 舊說明字串與測試 meta 字串提到；`CLAUDE.md` §2.1 已更正為「只有 Yahoo 一源」 | 序列頁讀到（§1.5-4）：標「Copyrighted: Citation Required」，來源 Cboe（"Reprinted with permission"）；FRED 條款頁已讀（§1.5-10：禁儲存／快取／ML 訓練；第三方資料須向擁有者取得許可）；FRED 整體 **HOLD**（c7347609192／c7351092081） | 日收盤、指數點（頁面） | 頁面未載起始日（NV） | NV（頁面無修正版次說明；`VIXCLS` 是否有修正版次＝NV） | 無 | 否（HOLD 不因研究解除） | 否 | G1 判 §1.5-4／10 關係；HOLD 解除前不取數 |
| Cboe 官方歷史 CSV（`cdn.cboe.com/api/global/us_indices/daily_prices/{短名}_History.csv`） | `repositories/external_market_repository.py:133 fetch_cboe_csv` docstring 稱其為 `^VIX3M`／`^CPC`／`^CPCE` 等 Yahoo 已停供 ticker 的「官方替代源」；**`VIX` 本身是否有同型 CSV＝NV**；是否真的可達、格式是否如 docstring＝**NV（本回與 G 皆無一手回應）** | 歷史資料頁讀到（§1.5-5）：免責「accuracy is not guaranteed」；Use of Content 讀到：須簽授權合約才可使用（§1.5-8、9）；（G 標 Cboe＝Q-F1-01 優先候選但**待條款原文**） | 頁面：VIX「daily closing values」；連結檔名 `VIX_History.csv`；頁面未載 OHLC／格式 | 頁面稱 VIX「1990 to present (Updated Daily)」 | NV | 無 | 是（僅讀既有碼、頁面） | 否（未核） | Cboe 一手條款頁＋實際檔頭／欄位樣本（需客戶授權的受控探測，先例 DEC-2026-11-09-08；G／D） |
| Stooq `^vix` | `risk_radar` 對 VIX3M／PCR 有 Stooq 階（c7431824642 §1 第 2、9 列）；**VIX 本身是否走 Stooq＝NV** | NV | NV | NV | NV | 無 | 是（讀碼） | 否 | 同上 |

**研究結論（FACT／INFERENCE 分開）**：FACT——現行只有一源、無對帳；INFERENCE——任何備援都需要「對帳期」（同日雙源比對）才能證明可替代，而對帳需要至少一次受控取數，屬需客戶授權的探測；**本檔不提出取數**。

### 1.2 歷史可得性目標（r06 §8：股票日行情 5 年以上、基金 NAV 5 年或成立至今、總經 10 年以上、財報 20 季或合法可得範圍）

| 資料 | repo 現有取數／證據（FACT） | 候選官方／免費線索（僅 repo 內已出現者） | 歷史深度 | 授權 | PIT／發布時點 | 缺漏／對帳 | 可正式使用 |
|---|---|---|---|---|---|---|---|
| 股票日行情（台） | 無個股行情的已核來源；TAIEX 僅 Yahoo `^TWII`（`DEC-2026-10-27-43` 限 Data View） | TWSE OpenAPI／rwd：`docs/v2/68` 第 4 節列 `MI_INDEX`、`FMTQIK`、`BWIBBU_ALL`（個股 `PEratio`）、`MI_5MINS_HIST`（O／H／L／C）等端點，**由 Actions 探測證實可達、有欄位**；TPEX＝repo 內無探測證據（NV） | **每次回應只有「最新一日」或「當月」**，不是多年歷史（§1.4）；5 年日行情需逐日累積或另有歷史端點（NV） | 條款頁讀到（§1.5-2）：第 6 點禁自動化下載、第 8 點對重製／散布需書面同意但「已授權政府資料開放平臺提供之資料」不在此限；OpenAPI 與開放平臺資料集是否同一＝NV；**判定留 G1** | NV（無發布時點欄；`出表日期` 為出表日而非各公司公告日，§1.4） | 報告有 `missing_by_field` 計數，不補 0；openapi 與 rwd 日期差有序列分析腳本 `scripts/analyze_twse_probe_series.py` | 否（未核） |
| 基金 NAV（5 年／成立至今；TDCC 開放資料專區列有境外基金淨值 3-4，但頁面未載頻率／格式／授權／深度，§1.5-13） | FACT：`repositories/fund/nav_metrics.py:563` 內有 FundClear 公告站 NAV API 路徑字串；FundClear／TDCC／MoneyDJ／Cnyes／Morningstar 五源的權利皆「未評估」（G c7478810655 §1）；「真實三源基金取數」HOLD；TDCC 11641 僅最小 R2 契約（`DEC-2026-11-27-03`，首次真取數前須重核公開權利依據與每次 `consent_ref`，目前不存在） | FundClear、TDCC | NV | NV | NV（NAV 的「公告日 vs 淨值日」語意＝NV；`NAV_HISTORY_PROVENANCE_VERIFIED=False`、`DEC-2026-11-05-03` PIT 取欄未核） | NV | 否 |
| 總經（10 年以上） | FACT：FRED 系列 HOLD；台灣 PMI 走 9 源賽跑（`repositories/macro_tw_local_repository.py:232`），**命中 `data.gov.tw` 時 CSV 天然含全月度歷史，其餘 8 源為單點**（該檔 docstring 自述） | `data.gov.tw`（政府開放資料）、NDC（`leading_index`／`coincident_index`＝`phase1="pending"`；NDC 頁因主機 DNS 失敗**未讀到**） | `data.gov.tw` PMI：docstring 稱含全月度歷史，**實際年數 NV** | 授權條款第 1 版讀到（§1.5-1）：免費、可商用、須依「顯名聲明」標示，未標示視為未取得授權；**特定資料集是否套用此條款＝NV**；判定留 G1 | NV | docstring：單點源「⬜ 資料不足」誠實顯示 | 否 |
| 財報（20 季） | FACT：`openapi_t187ap14_L`、`openapi_t187ap06_L_ci` 有**已公布 actual 單季 EPS／損益欄位**（`docs/v2/68` 第 3 項）；**MOPS 財報明細只驗首頁可達**；歷史季數＝NV | TWSE OpenAPI（個股）、MOPS | **兩端點每次只回「當前申報季」**（61 份報告顯示 11/02 起由第 2 季切換為第 3 季、筆數 47→1088 逐日累積；§1.4），20 季不可得，除非逐日累積（儲存授權＝NV） | NV | 無各公司公告日欄（`出表日期`＝出表日）；PIT＝NV | universe 未對齊（`docs/v2/68` 第 5 項 ⬜） | 否 |

### 1.3 PIT／發布時點（r06 §8：正式規則必要）

| 面向 | FACT | 候選機制 | NV／缺口 |
|---|---|---|---|
| FRED 系 | `fetch_fred` **未帶任何 real-time 參數**，其 `realtime_start` 是「查詢當天」而非首次公布日（`fred_vintage.py` 檔頭）；`fetch_fred_vintages_with_error` 以 `realtime_start`／`realtime_end`／`output_type=1` 取逐版次，**最早一列的 `realtime_start`＝首次有這個值的日子** | 逐版次 L1 已存在（`repositories/macro/fred_vintage.py`、`tests/test_fred_vintage_l1.py`） | 檔內自述「本環境無法連到 FRED，未以真實回應實測」；版次數上限是否套用 `output_type=1`＝NV；`realtime_floor` 截斷邊界需 L2 判斷；FRED 整體 HOLD，**取數須先解 HOLD** |
| Yahoo 日 K | E1174：時間戳樣態、時區已探（VIX、USD/TWD 少數代號）；**不是發布時點**，且事後修正行為無證據 | — | PIT＝NV；回測用 Yahoo 序列需明示「事後修正風險」 |
| TWSE／MOPS | 61 份跨 run 報告（§1.4）：openapi 同一來源日 0／32 次本文雜湊改變；rwd 同來源日有 2 次（MI_INDEX_IND、FMTQIK）與 1 次（BWIBBU_d）改變——**只知雜湊變、不知哪個值變**；月營收 `資料年月` 11/11 起切換、列數 1076→1091 | 跨 run 序列分析腳本（只讀） | 修正的內容與性質＝NV（報告只存雜湊與 3 筆樣本）；樣本涵蓋 6 週、單一季度切換，**不足以判定修正行為規律** |
| 基金 NAV | `DEC-2026-11-05-03`：PIT 取欄、10 日規則、「今天」定義**未核** | — | NV |
| **規則** | r06 §8 要求正式規則必要的 PIT／發布時點不得延後、不使用未來資料、不事後改寫（以下為 B 的保守讀法，非原文）：無 PIT 者不得作正式規則回測證據 | **無 PIT 的序列**一律標「僅探索研究、不可作正式規則證據」 | 逐規則標示由 D／O 驗 |

### 1.4 TWSE 端點時序與深度（61 份跨 run 報告；2026-10-27～12-09；FACT，零取數；B1 單人）

> 方法：只讀 `probe/twse-eps-results` 分支報告（`direct` 傳輸；欄位、筆數、`freshness.latest_source_date`、`body_sha256`、3 筆樣本）；**不存任何值**。「落差」＝報告產生日（UTC）減 `latest_source_date`，含週末。內容修正以「同一來源日出現不同 `body_sha256`」為證據（不知哪個值變）。

| 端點 | 每次回應涵蓋 | 欄位（摘要） | 來源日與落差 | 同來源日本文變動 |
|---|---|---|---|---|
| `openapi_MI_INDEX` | 最新 1 日、266～267 列（全部指數） | 日期、指數、收盤指數、漲跌、漲跌點數、漲跌百分比、特殊處理註記 | 32 個來源日；落差中位 1、最大 5 日 | 0／32 |
| `rwd_MI_INDEX_IND` | 最新 1 日 | 價格指數表（頂層 `date`） | 落差中位 0、最大 1 | 2／32（2026-11-24、12-08） |
| `openapi_MI_5MINS_HIST` | 當月（1～21 列；`row_date` 自當月 1 日起） | Date、OpeningIndex、HighestIndex、LowestIndex、ClosingIndex | 同 openapi：中位 1、最大 5 | 0／32 |
| `openapi_FMTQIK` | 當月（1～21 列） | Date、TradeVolume、TradeValue、Transaction、TAIEX、Change | 同上 | 0／32 |
| `rwd_FMTQIK` | 當月 | 日期、成交股數、成交金額、成交筆數、發行量加權股價指數、漲跌點數 | 中位 0、最大 1 | 2／32（2026-12-02、12-08） |
| `openapi_BWIBBU_ALL` | 最新 1 日、1086～1088 檔 | Date、Code、Name、PEratio、DividendYield、PBratio | 中位 1、最大 5 | 0／32 |
| `rwd_BWIBBU_d` | 最新 1 日 | 證券代號、證券名稱、收盤價、殖利率(%)、股利年度、本益比、股價淨值比、財報年/季 | 中位 0、最大 1 | 1／31（2026-11-23） |
| `openapi_t187ap14_L` | **當前申報季**（47→1088 列逐日累積；2026-11-02 由 115 年第 2 季切換為第 3 季） | 出表日期、年度、季別、公司代號、公司名稱、產業別、基本每股盈餘(元)、普通股每股面額、營業收入、營業利益、營業外收入及支出、稅後淨利 | `出表日期`＝報告當日（落差 -1～0）；**非各公司公告日** | 0／34（但筆數增加＝補申報或更新，值是否被改＝NV） |
| `openapi_t187ap06_L_ci` | 同上（47→1053 列） | 出表日期、年度、季別、公司代號、公司名稱與損益多欄 | 同上 | 0／35 |
| `openapi_t187ap05_L` | **當月營收**（`資料年月` 11509→11510，2026-11-11 起；1076→1091 列） | 出表日期、資料年月、公司代號、公司名稱、產業別、當月／上月／去年同月營收與增減 | `出表日期` 10/17、11/11～11/17 共 7 個值；落差中位 13、最大 25 | 0／7 |
| `openapi_t187ap06_L`（無尾碼）、`mops_index` | 302 未跟隨（61／61 次） | — | — | — |
| `openapi_swagger` | 59／61 為 JSON、2 次 `not_json` | 143 個 path | — | — |

**對規則的含義（INFERENCE，B1 讀法，可推翻）**：①以上端點**沒有一個**單次回應含多年歷史；5 年日行情、20 季財報只能靠逐日累積（儲存／再散布授權＝NV，見 §1.5）。②`出表日期` 是出表日，不是公告日，故這些端點**不提供 PIT 發布時點**。③同一來源日雜湊改變只在 rwd 系列出現，openapi 系列 0 次；原因（時間戳、欄位或值）NV。④週末與假日使落差上限至 5，與探測 `stale_after_days=7` 的啟發式一致，但正式新鮮度規則仍以 SET-14 為準。

### 1.5 官方說明／條款頁讀取（2026-12-10；唯讀；B1 單人，頁面文字為第三方內容）

| # | 頁面 | 讀到的事實（摘述；不是授權判定） | 未載／未讀 |
|---|---|---|---|
| 1 | `data.gov.tw/license` | 「政府資料開放授權條款－第1版」（104 年 7 月 27 日訂定）；第 2.1 條不限目的、免授權金，含重製、散布、改作與衍生物；第 3.2 條須依「顯名聲明」標示機關，未標示「視為自始未取得開放資料之授權」；第 2.2 條可再轉授權；第 4.2 條稱與 CC BY 4.0 相容；第 5 條機關得停止提供、使用者不得請求賠償；第 6 條免責 | 最後更新日頁面未載；各資料集是否套用此條款＝NV |
| 2 | `www.twse.com.tw/zh/page/terms/use.html` | 第 6 點：非依證交所同意的方式，禁止以自動化裝置、指令碼、爬蟲等下載本網站軟體或資料；第 8 點：未經書面同意不得使用、修改、重製、散布等，「已授權『政府資料開放平臺』提供公眾使用之本網站資料，不在此限」，引用須註明來源並確保完整、不得增刪；第 5 點可不經通知變更或停止服務 | 商業使用、快取／資料庫建置條文頁面未載；「AI 服務條款」連結**未讀**；OpenAPI 是否即「政府資料開放平臺」授權範圍＝NV |
| 3 | `openapi.twse.com.tw/` | 只得 Swagger UI 殼（JavaScript 前端） | 使用方式、更新頻率、限制皆頁面未載 |
| 4 | `fred.stlouisfed.org/series/VIXCLS` | 來源 Chicago Board Options Exchange；Daily, Close；Index；頁面稱「Data in this graph are copyrighted」，註記「Copyright, 2016, Chicago Board Options Exchange, Inc. Reprinted with permission」，標籤 Copyrighted: Citation Required | 起始日頁面未載；FRED 法律條款頁見第 10 列 |
| 5 | `cboe.com/…/vix_historical_data/` | VIX「1990 to present (Updated Daily)」，daily closing values；檔名 `VIX_History.csv`、`vixarchive.xls`；資料「furnished without responsibility for accuracy」、accuracy is not guaranteed | OHLC／格式頁面未載；Terms & Conditions、Use of Content**未讀** |
| 6 | `index.ndc.gov.tw/n/zh_tw/data/eco` | **未讀到**：DNS 解析失敗（平台網路設定未開此主機）；未重試、未改道 | 景氣指標頻率、起始年、授權皆 NV |
| 7 | `www.twse.com.tw/zh/terms/aiuse.html`（AI 服務條款） | 第 4 條第 1 項第 7 款：未經事前書面同意，禁以自動化裝置、機器人、爬蟲、擷取程式、批次查詢、指令碼等方式「存取、下載、擷取、監控、複製、建立資料庫」AI 服務、生成內容或網站資料；第 3 條：正式資訊以公司網站、公開資訊觀測站等為準 | 更新日頁面未載；「訓練模型」專條頁面未載；是否適用於 OpenAPI 端點＝NV |
| 8 | `www.cboe.com/use-of-content` | 使用任何 Cboe 內容（含資料）須事先核准並簽署授權合約：「not approved to use Cboe Content until a license agreement has been signed by both you and Cboe」；申請 permissions@cboe.com | 更新日頁面未載 |
| 9 | `www.cboe.com/terms`（Last Updated: November 16, 2022） | 第 2 條：個人非商業用途可檢視、列印、下載一份；未經書面同意不得複製、重製、儲存於電子檢索系統、製作衍生物（含金融商品／指數）；第 4 條資料僅供一般資訊與教育用途 | 爬蟲／自動下載專條頁面未載（僅第 1 條(d) 禁干擾網站）；CSV 端點與 DataShop 未讀 |
| 10 | `fred.stlouisfed.org/legal/` | 禁止：開發或訓練軟體／機器學習、以腳本／爬蟲抓取、「Store, cache, or archive」FRED 內容或納入資料庫、未經書面同意的商業使用；第三方版權資料須向資料擁有者取得許可（Fed 無法代為許可）；版權標示三類（Pre-approval required／Citation required／Public Domain）。API 與 MCP 條款段為工具摘要非逐字 | 頁面未提 Cboe 專條；`VIXCLS` 屬哪一類以序列頁標籤為準（§1.5-4 標 Citation Required，**與條款頁關係＝NV**，G1 判） |
| 11 | `www.tpex.org.tw/` | **未讀到**：DNS 解析失敗（需網路設定允許該主機）；未重試 | TPEX 條款、資料深度皆 NV |
| 12 | `www.fundclear.com.tw/`、`www.tdcc.com.tw/` | 首頁無頁尾條款連結（FundClear 首頁僅標題文字；TDCC 頁尾無使用條款，有隱私／資安／個資 PDF） | 兩者使用條款＝NV |
| 13 | `www.tdcc.com.tw/portal/zh/stats/openData`（開放資料專區） | 列出「期信基金資訊」（約 16 項，含期貨信託基金淨值 id=5-4）與「境外基金」（約 40 項，含境外基金淨值 id=3-4、配息資訊、基金總覽）；**未見境內基金淨值**（境內基金淨值只以外部連結指向 fundclear.com.tw，該連結不在開放資料專區內，是否為開放資料頁面未說明）；另有集中保管類月／週統計表 | 更新頻率、格式、授權說明頁面未載；各資料集歷史深度＝NV |
| 14 | `data.gov.tw/`、`/datasets/search`（B1 以網頁工具讀） | 回 200 但搜尋結果由 JavaScript 渲染、頁面顯示「無資料」，B1 **未能**讀到資料集說明頁（基金淨值、PMI、上市公司月營收資料集 metadata 仍 NV）；**資料集頁由 G1 以資料集編號讀到，見 §1.7** | B 不猜網址 |
| 15 | TDCC 開放資料專區細目（`…/stats/openData`）與 `…/front/sitemap` | 「境外基金資訊」區列有「境外基金淨值」(3-4)、「境外基金配息資訊」(3-5)，以及依幣別／類型的「基金總覽」(3-16～3-30)；各項連結**直接指向 `opendata.tdcc.com.tw/getOD.ashx?id=…` 資料端點**（依規定未讀）；頁面**無獨立資料集說明**，欄位／頻率／歷史深度／格式／授權／是否分級別幣別／配息欄位（除息日、基準日、發放日、金額、幣別、級別）皆頁面未載；頁尾僅「Copyright © 2024 … All rights reserved」，無資料使用／著作權／網站使用聲明連結；另列外部連結 `fundclear.com.tw/offshore/nav-profit/fund-nav`（未讀） | 境外基金淨值與配息資料集存在（以名稱判斷），其授權與欄位＝NV；**境內基金淨值不在專區內**（§1.5-13） |
| 16 | SITCA `www.sitca.org.tw`（含 `index_pc.aspx`、境外基金統計頁 IN3001） | 首頁僅版權句；頁尾有「網站條款」文字但擷取未得 href → **條款內容未讀**；首頁連結清單未見基金淨值／配息公告頁；境外基金統計頁稱資料「由集保提供」、與基金資訊觀測站同步公布、「一檔基金發行 N 種股別仍以一檔計算」（＝**該統計不分級別**）；月份選單約 2006/03～2026/10 | 淨值／配息逐日資料＝非該站已證內容；條款 NV |

**交 G1／P1 的點（B1 不判）**：TWSE 使用條款第 6 點與 AI 服務條款第 4 條第 1 項第 7 款（禁自動化存取、建立資料庫）與現行 probe／任何排程取數的關係、第 8 點「政府資料開放平臺」例外是否涵蓋 OpenAPI 端點、FRED 條款禁儲存／快取／訓練 ML 與 Cboe「須簽署授權合約」對「免費官方替代 VIX」的影響（G1）；`openapi` 與 `rwd` 同日雜湊不一致時哪一個為準、`出表日期` 能否作 as-of（P1）。

### 1.6 金融語意差額（P1 短表併入；P1 單人未經第二組驗證；FACT＝repo 可驗、INF＝金融推論、NV＝供應方事實未證；不構成取數／授權／門檻）

| 類 | 要點 |
|---|---|
| A VIX 備援 | 只取「日收盤指數」（點；無幣別／還原／配息），不與 VIX 期貨結算價／SOQ／盤中價混用（INF）。現行規則 same_day、自報時區 America/Chicago（FACT：`docs/evidence/fx_obs_date_winter_probe_2026_11_08.md` §1）；美國假日空 close＝缺值非 0；當日未收盤那根排除。各候選的「日」是否＝芝加哥交易日、含不含未收盤值＝NV，替代前逐源驗。對帳鍵＝obs_date、逐日比 close、先對齊假日。**需幾日**不訂門檻，只給關係：N 個同日全一致時不一致率 95% 上界≈3/N（rule of three；N=20→15%、60→5%、250→1.2%）；窗須含≥1 美國假日、≥1 週一、DST 轉換週、高波動日 |
| B 基金 NAV 5 年 | NAV 未還原（配息型除息日下跳；FACT：`services/fund_service.py:288-292`）；總報酬／σ／MaxDD 須配息還原（EXP-16）→ 只有 NAV 無同窗配息事件＝只得「價格」不是「總報酬」；EXP-16 3Y／5Y σ 需≥756／1260 報酬筆（FACT）＝深度前提是 NAV＋配息雙滿。`nav_orig_ccy`＝級別計價幣別；同基金不同級別（USD／TWD／避險）是不同序列，身分鍵含級別＋幣別；轉 TWD 需同日匯率（FX 閘門 `FX_OBS_DATE_RULE_VERIFIED=False`）。NAV 日≠公告日（約 T+1～T+3，`shared/signal_thresholds.py:117-121`）；`NAV_HISTORY_PROVENANCE_VERIFIED=False`→不得當 PIT 回測證據。暫估 vs 正式（`is_estimated`）；更正行為＝NV。對帳：同基金×同級別×同日逐日 NAV，先排除公告日偏移再判價差 |
| C 總經 10 年 | 序列型態不可互替：水準／變動率／利率／利差（pp）；季調 vs 未季調；日月季頻（FACT：`INDICATOR_FREQ_MAP`）。觀測期間≠發布日（景氣指標約月後 5～10 日，FACT：49 表；FinMind 無公布日欄）；FRED `realtime_start` 預設＝查詢日≠首次公布日。總經多數會修（INF；逐序列＝NV）→無 vintage／首次公布值者不得作正式規則回測證據。10 年月頻＝120 點，YoY 另需 +12。對帳鍵＝期間（同月、同單位、同季調旗標），窗≥12 個月並含≥1 次已知修正事件 |
| D TWSE 個股行情／財報 | 收盤價未還原（除權息日參考價調整，算報酬須另還原；INF）；`PEratio` 空字串／「-」＝缺值，不補 0 不聚合（FACT：`docs/v2/68` 第 9 項）；民國年字串。**更正（B1，§1.4）**：openapi 與 rwd 最新日落差 61 次觀察中位 1 日、最大 5 日（含週末），不是固定 5 日。財報：t187ap14_L／06_ci 為已公布 actual 單季（FACT：68 第 3 項）；**須驗欄位是單季或年初累計**（Q2／Q3 常累計揭露，Q4 單季＝全年−前三季；INF，欄位說明＝NV；報告僅存 3 筆樣本，無法判）；EPS 單位「元」，損益金額單位（仟元？）＝NV，不得混算；合併 vs 個別、IFRS 追溯重編＝事後修正，NV；`出表日期`＝出表日不是法定公布日（INF，與 §1.4 一致）。TTM EPS＝連續 4 個單季加總，缺任一季→Missing，不外插；20 季＝5 年。對帳：同公司×年度×季別 EPS 與隱含 EPS＝收盤價／PEratio（rwd_BWIBBU_d 有「財報年／季」）交叉，基準日不同先對齊 |

### 1.7 權利欄（G1 `#1296 c7478810655`「補充 2026-12-10」；B1 只轉述，**分級候選≠授權**：R2 UNKNOWN、R3／R4 False、`LIVE_ENABLED=False`、allowlist 空；非法律意見）

| 範圍 | 權利欄（G1 一句） |
|---|---|
| MKT／EXP：TWSE 日行情（`MI_INDEX`／`FMTQIK`／`BWIBBU_ALL` 等） | 網站直取為 tos_restricted 候選；僅「已上架 data.gov.tw 且授權欄為 OGDL v1」之資料集為 open_attrib 候選，需逐端點對照；OpenAPI 專屬條款 NV；白名單仍空 |
| TPEx 三大法人等 | data.gov.tw 資料集 11856＝OGDL v1（open_attrib 候選，須顯名聲明、可被停供）；TPEx 網站／OpenAPI 條款 NV |
| 財報／MOPS | 條款原文 NV（主機不可達），不得標已核 |
| 景氣指標 `leading_index`／`coincident_index` | NDC 官方資料集 31564＝OGDL v1（候選；月更、metadata 更新 2025-03-20），**但現用 FinMind 路徑不是該資料集，仍未評估** |
| VIX／Cboe | Cboe 網站條款＝個人非商用、衍生與交叉驗證需書面同意（tos_restricted 候選）；歷史 CSV 專屬條款 NV |
| FRED 各序列 | tos_restricted（一手原文：禁快取／儲存、商業須書面同意、禁訓練軟體）；個別序列 Citation 標示未逐核 NV |
| TDCC／FundClear | 權利 NV（TDCC 無條款連結＋all rights reserved；FundClear 逾時） |

**共通提醒（G1）**：①OGDL「顯名聲明」未盡＝視為自始未取得授權，採用需顯名機制（UI／資料落地兩處）；②提供機關可停供，需退場（缺≠0）；③授權在**資料集層**，不可由「網站條款有 data.gov.tw 例外」反推整個 OpenAPI 皆開放。TWSE probe 的權利風險判定與請示 A／B／C 屬 G1 `c7478810655`「補充（二）」，本檔不複寫。

**TWSE probe（BL-0509）恢復前提（AI2 裁維持停用；B1 只列、不改碼、不動 workflow、不動公開分支 `probe/twse-eps-results`——分支處置屬原本人 Gate）**：排程已於 2026-12-09 停用；恢復前須同時具備 ①逐端點對照 data.gov.tw OGDL 資料集（含 `openapi` 端點與 rwd 查詢形式是否落入該資料集）、②顯名聲明格式（UI／資料落地兩處）、③報告樣本改存欄位名／筆數／hash、不存原始資料列。

**既有 caller 權利缺口（B1 列，不改碼；處置等 G1 一級判定）**：景氣對策信號與景氣指標現由 `repositories/macro_tw_local_repository.py:51`（docstring 稱「國發會景氣指標官方鏡像」）、`:81`（`'dataset': 'TaiwanBusinessIndicator'`）取自 **FinMind**——G1 判其為第三方轉載、非 NDC 官方資料集，不得借用 OGDL 授權＝權利未評估；`hot_money_repository.py:48` 亦引用同一查詢。

### 1.8 NAV／配息事件契約對帳（GPT c7581269117「EXP-16／HLD-20／21 風險口徑」交辦 B1：核 NAV／配息事件與合法權利；B1 讀既有碼，零取數，單人未經第二組驗證）

> GPT 要求：風險序列調整須核**同級別、事件日、金額、幣別、拆併**與來源權利；缺事件或覆蓋不足**不假補**，該共同指標未評／缺資料。以下逐條對照 repo 現況（FACT＝可驗的程式／註解），只列差額。

| GPT 要求 | repo 現況（FACT） | 差額／缺口 |
|---|---|---|
| 同級別 | 配息事件結構僅 `[{date, amount, yield_pct}]`（`repositories/fund/fund_orchestration.py:1324` docstring；`services/fund_service.py:286` `_total_return_nav` 只讀 `date`、`amount`） | **無級別欄**：事件是否屬該 NAV 序列的同一級別無法在計算層核（NV；取決於來源頁是否逐級別） |
| 幣別 | 事件**已有** `currency` 欄（MoneyDJ 第 7 格、FundClear `Currency`；B1 實證，#1296 c7618270591 §三.5，原「事件無幣別欄」已過時）；基金層另有 `currency`（`fund_orchestration.py:1322`） | 事件幣別與 NAV 計價幣別是否一致＝**無法核**；兩者不一致時還原會混幣（缺口） |
| 事件日 | `date` 斜線正規化後以日期 left-join 到淨值日；**落在非淨值日者不被加回**（`fund_service.py:306-309` docstring）；不區分除息日／基準日／發放日 | 事件日語意（哪一種日期）未標；落非淨值日的事件被丟、無對外旗標（只有 `_info["restored_div_dates"]` 內部計數） |
| 金額 | `amount<=0` 不還原；金額／日期無法解析者略過並印 stderr 計數（`fund_service.py:323-338`，D10） | 略過筆數不進回傳值，下游看不到「有 N 筆事件沒納入」 |
| 拆併／重複 | 同日重複配息使 left-merge 膨脹 → **回退原始 `s`**（`fund_service.py:314-315`） | 回退只印 stderr，**無旗標**表示「此指標是原始 NAV 基準、非總報酬基準」 |
| **缺事件不假補** | `divs` 空／全 ≤0／不可解析 → 「無配息事件 → 逐點等於 `s`」（`fund_service.py:312-313`）；fetch 層已有 `dividends_fetch_outcome`：`rows`／`none_confirmed`／`failed`／`undetermined`（`fund_orchestration.py:505-510`） | **`calc_metrics` 不讀 outcome**（`services/fund_service.py` 無 `dividends_fetch_outcome` 引用）：`failed`／`undetermined`（未取得配息）與 `none_confirmed`（確證無配息）在風險計算被同樣當成「無配息」，**配息型基金會以未還原 NAV 算 σ／MaxDD 而無標記**——與 GPT「缺事件不假補、共同指標未評」直接衝突（B 線差額；**不改碼，列為待 P1 契約／A1 共用 domain 承接**） |
| 窗口 | σ：≥20 報酬筆；3Y／5Y 窗不足不給值；1Y／2Y 短資料以全序列計並另揭露（`fund_service.py:445-452` 註解） | 與 GPT「資料不足不冒完整窗口」一致處：3Y／5Y；**1Y／2Y 以全序列計**與該句張力＝待 P1 對拍（B 不改） |
| 來源權利 | 配息／NAV 來源瀑布含 MoneyDJ 等；登記簿 `moneydj:*`＝tos_restricted、`yahoo_finance:nav`＝tos_restricted、`morningstar:nav`＝unknown；FundClear／TDCC／Cnyes 無登記（G c7478810655 §1：未評估）；wb07（MoneyDJ 風險表）屬未核權利覆寫（GPT：不作正式來源） | 能提供「同級別、事件日、金額、幣別」逐欄的**合法**來源＝**目前沒有已核者**（缺口，不縮分母、不接 caller）；TDCC 開放資料專區列有境外基金「配息資訊」(3-5)「淨值」(3-4) 資料集但頁面未載頻率／格式／授權／級別與配息欄位（§1.5-13、15，NV）；SITCA 境外基金統計不分級別（§1.5-16）；FundClear 首頁無連結、條款讀不到 |

**B1 結論**：①事件資料契約缺「級別、幣別、事件類型、拆併」欄＋回退／略過無對外旗標＋`calc_metrics` 不消費 outcome，三者使「同級別、缺事件不假補」目前**無法由 repo 證明成立**；②合法事件來源無已核者；③以上不構成算法／門檻核准，正式金融算法／Copy／真 caller 仍依原本人 Gate；建議 P1 契約對拍時以 `none_confirmed` vs `failed／undetermined` 為必要案例，C1 在 49 §9 記為現況差額（B 不直接改現行公式）。

### 1.9 官方免費候選：投信投顧公會（SITCA）境內基金公開查詢頁（2026-12-10 唯讀；只讀頁面靜態文字，未送查詢、未下載；B1 單人，頁面文字為第三方內容）

> 讀取範圍：`www.sitca.org.tw` 之 `index_pc.aspx`、`ROC/Industry/IN2001／IN2002` 及下列子頁；**結果表欄位標題在擷取文字中不可見**（查詢條件與結果由 JavaScript 載入），故欄位／級別／幣別／持股明細是否存在＝**頁面未載（NV）**，不以頁名推定。各頁「資料來源」欄為空，頁面無版權／使用限制句；頁尾「網站條款」未取得 href、**條款未讀**。

| 頁（`/ROC/Industry/…`） | 頁面標示更新 | 可選期間（下拉；＝歷史深度上限） | 查詢維度 | 與需求對照（候選，不是接入） |
|---|---|---|---|---|
| `IN2106.aspx?pid=IN2213_02` 基金淨值(日) | 每個營業日 | 頁面未載 | 日期、公司 | EXP-11／12（境內 NAV）：深度 NV；是否逐級別 NV（維度只有日期＋公司） |
| `IN2213.aspx?pid=IN2222_03` 基金配息資料 | 每月第 10 個營業日 | 2022/06～2026/10（「以除息日為準」） | 年月、公司、類型 | EXP-17／HLD-23：期間約 4 年多（<5 年）；除息日／基準日／發放日／金額／幣別／級別欄＝頁面未載 |
| `IN2629.aspx?pid=IN22601_04` 基金投資明細－月前十大 | 每月第 10 個營業日 | 2021/10～2026/10 | 年月、公司、類型 | EXP-21：約 5 年；是否含名稱與比重欄＝頁面未載；註 1 稱標的種類含股票、債券、基金受益憑證、資產證券化商品 |
| `IN2614.aspx?pid=IN22604_01` 基金持有類股比率(週) | 未標示 | 2021/12～2026/12（下拉）；週日期選項未載 | 年月、公司、基金 | EXP-22（產業配置）：頻率為週；欄位未載 |
| `IN2105.aspx?pid=IN2212_02` 基金基本資料表 | 每月第 10 個營業日 | 2021/10～2026/10 | 年月、表現欄位、公司、基金 | EXP-02／04／09：下拉基金名稱含**級別與計價幣別後綴**（如「(新台幣)-累積型」「(美元)-配息型」），顯示級別在名稱層；欄位未載 |
| `IN2624.aspx?pid=IN22607_03` 基金其他資訊揭露(固定收益型及貨幣市場型) | 未標示 | 2021/10～2026/10 | 年月、公司、基金 | 僅固收／貨幣型；欄位未載 |
| 未讀：`IN2615`（國內股票型持股比重月）、`IN2616`（週）、`IN2104`（成立／更名／合併／消滅）、`IN2107`（非營業日）、`IN2604`（投資債券比率）、週轉率、持有人數＝**首頁與已讀頁面未見** | — | — | — | EXP 拆併／事件日與持有人數：頁面未載 |
| `MonthRpt/MR2001.aspx` 基金統計月報 | 月檔 | 2011～2026 年份列 | 年份 | 為 .zip 下載檔列表（未下載，欄位未知），範圍（境內／境外）頁面未載 |

**B1 對照（INFERENCE，可推翻）**：①這是目前讀到**唯一**同時有「官方機構、免費、境內、逐月更新、含配息／月前十大／基本資料／淨值」頁名的來源，但**僅能證明頁面存在**，不能證明欄位、逐級別、授權；②境外基金不在其中（SITCA 境外頁為統計，資料由集保提供）；③配息頁深度 4 年多、月前十大約 5 年，與 r06 §8 的 NAV 5 年／事件完整度仍需逐欄核；④是否可作程式化取得／儲存／展示＝**條款未讀、權利 NV**，交 G1（需先取得「網站條款」頁網址，或另有人工提供路徑）；⑤此為頁面層證據，**不是**取數驗證（B 不查詢、不探測）。

## 2. 可立即解阻／缺證／本人裁示（供 GPT 整理；B 不代裁）

| 類 | 項目 | 說明 |
|---|---|---|
| **已完成（2026-12-10）** | ① 讀 `probe/twse-eps-results` 61 份跨 run 報告，回填「發布延遲、修正行為」 | 結果＝§1.4；零取數 |
| | ② TWSE 可用欄位／期別深度精確清單 | 結果＝§1.4 表 |
| | ③-部分 官方說明／條款頁唯讀 | 結果＝§1.5；NDC、TPEX 主機 DNS 失敗未讀到；MOPS 條款、FundClear 條款、data.gov.tw 各資料集說明頁（需人工取得網址，§1.5-14）**未讀**（§1.5-11、12） |
| **缺證據（需合法取得條款原文）** | ③ 其餘各供應方一手條款頁（FRED、Cboe、TWSE／MOPS、data.gov.tw、FundClear、TDCC） | 容器代理 403；需人工提供或客戶另行授權的合法讀取路徑（G 已列為 NV） |
| | ④ 各候選的實際欄位／深度／修正行為樣本 | 需受控探測；先例 DEC-2026-11-09-08；**需客戶授權**；本檔不提出取數 |
| **唯一本人（若要往下）** | ⑤ 是否授權一次**受控、限量、唯讀**的備援對帳探測（VIX 備援候選、TWSE 歷史深度）並登記 DEC | 沒有此授權前，BL-0380 維持 deferred、新增來源須客戶裁示（BL-0380 原文） |

## 3. 不做／邊界

- 不寫取數程式、不新增來源、不改 `repositories/**`、不啟用 FRED／Cboe／Stooq／TWSE 任何新呼叫；不把 `docs/v2/68` 的「端點可達」寫成「可正式使用」。
- 不推定任何供應方條款內容；不把 repo 註解（例如 `fetch_cboe_csv` docstring 的「官方替代源」）當成已驗證事實——它是程式作者的陳述，**NV**。
- 權利判定屬 G／客戶；本表「可正式使用」欄全為「否（未核）」，不代表被拒絕，只代表**沒有核准證據**。

## 4. 平台限制紀錄（誠實揭露，非繞道）

- 容器出站：`fred.stlouisfed.org`、`www.cboe.com`、`www.twse.com.tw`、`openapi.twse.com.tw`、`api.finmindtrade.com`、`stooq.com`、`www.tpex.org.tw`、`alfred.stlouisfed.org`、`query1.finance.yahoo.com` 皆回 `connect_rejected`／HTTP 403（`data.gov.tw` 回 200，**僅為可達性，未讀其授權頁**）。
- 其後一次對更多公開機關／機構主機的可達性掃描被平台自動分類器拒絕（`[Unauthorized Access]`）；**B 未重試、未以其他工具或路徑改道**。
- 2026-12-10 增補：以唯讀網頁研究工具讀官方頁時，`index.ndc.gov.tw` 回 DNS 解析失敗（ENOTFOUND，工具稱需於工作階段網路設定允許該主機）；**未重試、未改道**，NDC 頁事實維持 NV；`www.tpex.org.tw` 同樣 DNS 失敗（TPEX 事實維持 NV）。
- 2026-12-10 台幣匯率與台灣總體統計的官方說明／條款頁：`www.cbc.gov.tw`（中央銀行）、`www.dgbas.gov.tw`（主計總處）、`rate.bot.com.tw`（臺灣銀行牌告匯率）三主機皆 DNS 解析失敗（ENOTFOUND；工具稱不在本工作階段允許網域），**零頁面取得**，未重試、未改道、不擴白名單；日頻 TWD 匯率與總經（CPI、失業率、GDP）的「官方免費合法替代」說明／授權事實維持 NV（環境變更屬本人，不為研究提出）。持有人數：SITCA 首頁與已讀頁面未見，來源 NV。
- 因此除 §1.4（repo 報告）與 §1.5（表列 16 列，已讀／未讀逐列標示）外，供應方事實仍為 NV；恢復條件＝人工提供條款原文／客戶授權受控讀取。

問題：r06 §10 缺口（歷史可得性、PIT、VIX 備援）的官方／免費替代來源研究矩陣。
證據：repo 讀碼與既有證據檔（出處見各列）；零取數、零新增來源。
結論：repo 內已有 FRED vintage（未實測）、TWSE 探測證據、台灣總經 data.gov.tw 路徑；**所有供應方條款／深度／PIT 皆 NV**；無可立即正式使用者。
下一步：G 驗權利欄不越界、D 驗證據出處；GPT 整理可立即解阻／缺證／本人裁示（§2）。

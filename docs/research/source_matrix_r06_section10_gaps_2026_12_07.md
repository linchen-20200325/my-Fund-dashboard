# r06 §10 尚缺資料：官方／免費替代來源矩陣（研究；**不接入、不取數、不新增來源**）

| 項目 | 內容 |
|---|---|
| 角色／性質 | B（資料層）研究底稿；依 AI2 派工（前置解阻 B/D/G）與客戶 A5／A8（c7480646034：合法替代、最小差額、恢復條件；研究不接真 caller）。**研究≠接入、研究≠正式使用、矩陣≠授權** |
| 基準 | main `f7494e79`；r06 §10 `docs/design/new_ui2_current_target_r06_2026_12_07.md`；本檔為 `docs/research/` 單檔，不改任何程式、測試、SSOT、規格 |
| 標記 | **FACT**＝讀 repo／#1296 留言所得（附出處）；**候選**＝只列研究線索、不定值；**NV**＝本檔未驗證、無證據 |
| 誠實揭露（最重要） | **本檔沒有讀到任何供應方條款原文。** 容器出站代理對各供應方主機回 403，G 於 c7478810655 §0／c7431824642 §0 已記同況；本回另有一次主機可達性掃描被平台自動分類器拒絕，**未重試、未改道**（見末節）。因此**所有「授權條款」「歷史深度」「PIT」「發布節奏」等供應方事實一律 NV**，不以一般知識代替；下表「FACT」欄只含 repo 內可驗的程式／探測／裁示事實。 |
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
| FRED `VIXCLS`（舊文字曾稱備援，已更正） | **未實作**；僅 `ui/tab6_manual.py:196` 舊說明字串與測試 meta 字串提到；`CLAUDE.md` §2.1 已更正為「只有 Yahoo 一源」 | NV；FRED 整體 **HOLD**（c7347609192／c7351092081） | NV | NV | NV（FRED 有 vintage 機制，`fred_vintage.py`；`VIXCLS` 是否有修正版次＝NV） | 無 | 否（HOLD 不因研究解除） | 否 | FRED 一手條款頁與該序列說明頁（G）；HOLD 解除前不取數 |
| Cboe 官方歷史 CSV（`cdn.cboe.com/api/global/us_indices/daily_prices/{短名}_History.csv`） | `repositories/external_market_repository.py:133 fetch_cboe_csv` docstring 稱其為 `^VIX3M`／`^CPC`／`^CPCE` 等 Yahoo 已停供 ticker 的「官方替代源」；**`VIX` 本身是否有同型 CSV＝NV**；是否真的可達、格式是否如 docstring＝**NV（本回與 G 皆無一手回應）** | NV（Cboe 條款頁 ENOTFOUND／403，c7431824642 §0；G 標 Cboe＝Q-F1-01 優先候選但**待條款原文**） | NV | NV | NV | 無 | 是（僅讀既有碼與註解） | 否（未核） | Cboe 一手條款頁＋實際檔頭／欄位樣本（需客戶授權的受控探測，先例 DEC-2026-11-09-08；G／D） |
| Stooq `^vix` | `risk_radar` 對 VIX3M／PCR 有 Stooq 階（c7431824642 §1 第 2、9 列）；**VIX 本身是否走 Stooq＝NV** | NV | NV | NV | NV | 無 | 是（讀碼） | 否 | 同上 |

**研究結論（FACT／INFERENCE 分開）**：FACT——現行只有一源、無對帳；INFERENCE——任何備援都需要「對帳期」（同日雙源比對）才能證明可替代，而對帳需要至少一次受控取數，屬需客戶授權的探測；**本檔不提出取數**。

### 1.2 歷史可得性目標（r06 §8：股票日行情 5 年以上、基金 NAV 5 年或成立至今、總經 10 年以上、財報 20 季或合法可得範圍）

| 資料 | repo 現有取數／證據（FACT） | 候選官方／免費線索（僅 repo 內已出現者） | 歷史深度 | 授權 | PIT／發布時點 | 缺漏／對帳 | 可正式使用 |
|---|---|---|---|---|---|---|---|
| 股票日行情（台） | 無個股行情的已核來源；TAIEX 僅 Yahoo `^TWII`（`DEC-2026-10-27-43` 限 Data View） | TWSE OpenAPI／rwd：`docs/v2/68` 第 4 節列 `MI_INDEX`、`FMTQIK`、`BWIBBU_ALL`（個股 `PEratio`）、`MI_5MINS_HIST`（O／H／L／C）等端點，**由 Actions 探測證實可達、有欄位**；TPEX＝repo 內無探測證據（NV） | NV（單次快照；`docs/v2/68` 第 6／7／8 項明列「更新頻率／發布延遲／修正行為＝⬜ 未驗證」） | NV（探測只記條款頁關鍵詞出現次數，報告恆標「⬜ 授權條款尚未完成驗證」） | NV（無發布時點欄的驗證） | 報告有 `missing_by_field` 計數，不補 0；openapi 與 rwd 日期差有序列分析腳本 `scripts/analyze_twse_probe_series.py` | 否（未核） |
| 基金 NAV（5 年／成立至今） | FACT：`repositories/fund/nav_metrics.py:563` 內有 FundClear 公告站 NAV API 路徑字串；FundClear／TDCC／MoneyDJ／Cnyes／Morningstar 五源的權利皆「未評估」（G c7478810655 §1）；「真實三源基金取數」HOLD；TDCC 11641 僅最小 R2 契約（`DEC-2026-11-27-03`，首次真取數前須重核公開權利依據與每次 `consent_ref`，目前不存在） | FundClear、TDCC | NV | NV | NV（NAV 的「公告日 vs 淨值日」語意＝NV；`NAV_HISTORY_PROVENANCE_VERIFIED=False`、`DEC-2026-11-05-03` PIT 取欄未核） | NV | 否 |
| 總經（10 年以上） | FACT：FRED 系列 HOLD；台灣 PMI 走 9 源賽跑（`repositories/macro_tw_local_repository.py:232`），**命中 `data.gov.tw` 時 CSV 天然含全月度歷史，其餘 8 源為單點**（該檔 docstring 自述） | `data.gov.tw`（政府開放資料）、NDC（`leading_index`／`coincident_index`＝`phase1="pending"`） | `data.gov.tw` PMI：docstring 稱含全月度歷史，**實際年數 NV** | NV（政府資料開放授權條款是否適用於該資料集＝NV，未讀） | NV | docstring：單點源「⬜ 資料不足」誠實顯示 | 否 |
| 財報（20 季） | FACT：`openapi_t187ap14_L`、`openapi_t187ap06_L_ci` 有**已公布 actual 單季 EPS／損益欄位**（`docs/v2/68` 第 3 項）；**MOPS 財報明細只驗首頁可達**；歷史季數＝NV | TWSE OpenAPI（個股）、MOPS | NV（端點多為最新一期；20 季是否可得＝NV） | NV | NV（公布日欄是否存在＝NV） | universe 未對齊（`docs/v2/68` 第 5 項 ⬜） | 否 |

### 1.3 PIT／發布時點（r06 §8：正式規則必要）

| 面向 | FACT | 候選機制 | NV／缺口 |
|---|---|---|---|
| FRED 系 | `fetch_fred` **未帶任何 real-time 參數**，其 `realtime_start` 是「查詢當天」而非首次公布日（`fred_vintage.py` 檔頭）；`fetch_fred_vintages_with_error` 以 `realtime_start`／`realtime_end`／`output_type=1` 取逐版次，**最早一列的 `realtime_start`＝首次有這個值的日子** | 逐版次 L1 已存在（`repositories/macro/fred_vintage.py`、`tests/test_fred_vintage_l1.py`） | 檔內自述「本環境無法連到 FRED，未以真實回應實測」；版次數上限是否套用 `output_type=1`＝NV；`realtime_floor` 截斷邊界需 L2 判斷；FRED 整體 HOLD，**取數須先解 HOLD** |
| Yahoo 日 K | E1174：時間戳樣態、時區已探（VIX、USD/TWD 少數代號）；**不是發布時點**，且事後修正行為無證據 | — | PIT＝NV；回測用 Yahoo 序列需明示「事後修正風險」 |
| TWSE／MOPS | `docs/v2/68`：修正行為＝⬜（需跨日比對 `body_sha256` 與值）；排程探測每日 2 次已存跨 run 報告於 `probe/twse-eps-results` 分支 | 跨 run 序列分析腳本（只讀） | 目前已累積樣本是否足夠判修正行為＝NV（本檔未讀該分支報告） |
| 基金 NAV | `DEC-2026-11-05-03`：PIT 取欄、10 日規則、「今天」定義**未核** | — | NV |
| **規則** | r06 §8 要求正式規則必要的 PIT／發布時點不得延後、不使用未來資料、不事後改寫（以下為 B 的保守讀法，非原文）：無 PIT 者不得作正式規則回測證據 | **無 PIT 的序列**一律標「僅探索研究、不可作正式規則證據」 | 逐規則標示由 D／O 驗 |

## 2. 可立即解阻／缺證／本人裁示（供 GPT 整理；B 不代裁）

| 類 | 項目 | 說明 |
|---|---|---|
| **可立即做（不需新授權）** | ① 讀既有 `probe/twse-eps-results` 跨 run 報告，回填 §1.2 股票／財報的「發布延遲、修正行為」（只讀、零取數） | 目前本檔未讀該分支＝NV；屬既有證據的離線分析（A8） |
| | ② 讀 `docs/v2/68`＋既有報告，列「TWSE 可用欄位／期別深度」精確清單 | 同上 |
| **缺證據（需合法取得條款原文）** | ③ 各供應方一手條款頁（FRED、Cboe、TWSE／MOPS、data.gov.tw、FundClear、TDCC） | 容器代理 403；需人工提供或客戶另行授權的合法讀取路徑（G 已列為 NV） |
| | ④ 各候選的實際欄位／深度／修正行為樣本 | 需受控探測；先例 DEC-2026-11-09-08；**需客戶授權**；本檔不提出取數 |
| **唯一本人（若要往下）** | ⑤ 是否授權一次**受控、限量、唯讀**的備援對帳探測（VIX 備援候選、TWSE 歷史深度）並登記 DEC | 沒有此授權前，BL-0380 維持 deferred、新增來源須客戶裁示（BL-0380 原文） |

## 3. 不做／邊界

- 不寫取數程式、不新增來源、不改 `repositories/**`、不啟用 FRED／Cboe／Stooq／TWSE 任何新呼叫；不把 `docs/v2/68` 的「端點可達」寫成「可正式使用」。
- 不推定任何供應方條款內容；不把 repo 註解（例如 `fetch_cboe_csv` docstring 的「官方替代源」）當成已驗證事實——它是程式作者的陳述，**NV**。
- 權利判定屬 G／客戶；本表「可正式使用」欄全為「否（未核）」，不代表被拒絕，只代表**沒有核准證據**。

## 4. 平台限制紀錄（誠實揭露，非繞道）

- 容器出站：`fred.stlouisfed.org`、`www.cboe.com`、`www.twse.com.tw`、`openapi.twse.com.tw`、`api.finmindtrade.com`、`stooq.com`、`www.tpex.org.tw`、`alfred.stlouisfed.org`、`query1.finance.yahoo.com` 皆回 `connect_rejected`／HTTP 403（`data.gov.tw` 回 200，**僅為可達性，未讀其授權頁**）。
- 其後一次對更多公開機關／機構主機的可達性掃描被平台自動分類器拒絕（`[Unauthorized Access]`）；**B 未重試、未以其他工具或路徑改道**。
- 因此本檔所有供應方事實為 NV；恢復條件＝人工提供條款原文／客戶授權受控讀取。

問題：r06 §10 缺口（歷史可得性、PIT、VIX 備援）的官方／免費替代來源研究矩陣。
證據：repo 讀碼與既有證據檔（出處見各列）；零取數、零新增來源。
結論：repo 內已有 FRED vintage（未實測）、TWSE 探測證據、台灣總經 data.gov.tw 路徑；**所有供應方條款／深度／PIT 皆 NV**；無可立即正式使用者。
下一步：G 驗權利欄不越界、D 驗證據出處；GPT 整理可立即解阻／缺證／本人裁示（§2）。

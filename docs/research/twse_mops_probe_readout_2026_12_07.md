# TWSE／MOPS 既有 probe 報告離線 readout（BL-0509；#1423 §2「可立即做」）

> 研究性彙整；**非 Data Source Decision Gate 裁示、非授權結論**。零對外連線：只讀 repo 既有報告
> （`probe/twse-eps-results` 分支 `results/*/report.json.gz` 共 57 份，加 `docs/evidence/probe_twse_eps`），
> 經 `scripts/analyze_twse_probe_series.py` 離線彙整。引用程式以穩定符號名，不用行號。
> 樣本：58 份報告（含 2 份 schema_version 1，無 timeseries）、30 個台北日（2026-10-27～2026-12-05）。

## 0. 先讀這三條

1. **HTTP 200／reachable／頁面存在 ≠ 授權或可用來源。** 條款狀態維持「⬜ 授權條款尚未完成驗證」；本文無任何商用／可用結論。
2. 台北日 lag 是日曆日（不是交易日曆）；「首次被觀察到」只是發布時點的**上界**，解析度＝兩次 run 間隔（約半日）。
3. 3～5 個交易日、每日約 2 次的樣本，涵蓋不到財報季、假期與補班日；下列範圍皆為**本樣本觀察區間**，不是 SLA。

## 1. 發布延遲（lag_days＝run_date_taipei − latest_source_date）

| 端點 | 內容 | lag 最小／中位／最大（日曆日） | 判讀（觀察，非保證） |
|---|---|---|---|
| openapi_MI_INDEX | 大盤／類股指數 | 1／1／5 | 凌晨 run 常落後 1～2 日；跨週末 3～5 日（含樣本首批 5 日） |
| openapi_FMTQIK | 市場成交資訊 | 1／1／5 | 同上 |
| openapi_MI_5MINS_HIST | 加權指數歷史 | 1／1／5 | 同上 |
| openapi_BWIBBU_ALL | 個股本益比／淨值比／殖利率 | 1／1／5 | 同上 |
| rwd_MI_INDEX_IND、rwd_FMTQIK、rwd_BWIBBU_d | rwd 對應端點 | 0／1／1 | rwd 的來源日期取回應頂層日期（查詢日），**不等於資料列日期**（rwd_MI_INDEX_IND、rwd_BWIBBU_d 列內日期為 None），不可與 openapi 的 lag 直接比較 |
| openapi_t187ap14_L | 綜合損益相關（出表日期） | 0／0／1 | 日期是**出表日期**（發布日），不是財報期間 |
| openapi_t187ap06_L_ci | 綜合損益表－一般業（出表日期） | 0／0／1 | 同上 |
| openapi_t187ap05_L | 每月營業收入彙總（出表日期） | 1／12／26 | 月頻資料，來源日期長期停在月初附近，lag 隨月內日期遞增、換月後回落；不是每日更新 |
| openapi_t187ap06_L | 綜合損益表 | — | probe 回 302、無本文；樣本不足，**不判讀** |
| mops_index | MOPS 入口 | — | 302、無本文；樣本不足 |
| mopsov_index | MOPS 海外入口 | — | 有本文（57/58）但為入口頁，無可量測的來源日期 |

## 2. 期別深度與可用欄位（以最新報告 `20261205T035012Z_run47475305883`、schema_version 2 為準）

| 端點 | 列數 | 列內日期範圍 | 列序 | 判讀 |
|---|---|---|---|---|
| openapi_MI_INDEX | 266 | 2026-12-04～2026-12-04 | same_or_mixed | 單日快照（各類指數），非時間序列 |
| rwd_MI_INDEX_IND | 266 | 列內日期 None | unknown | 頂層日期 2026-12-04；深度 NV |
| openapi_MI_5MINS_HIST、openapi_FMTQIK、rwd_FMTQIK | 4 | 2026-12-01～2026-12-04 | ascending | **僅約當月至今**，不是長歷史；深度＝當月已發布交易日 |
| openapi_BWIBBU_ALL | 1087 | 2026-12-04（單日） | same_or_mixed | 全市場個股單日快照 |
| rwd_BWIBBU_d | 1087 | 列內日期 None | unknown | 頂層日期 2026-12-04 |
| openapi_t187ap14_L | 1088 | 2026-12-05 | same_or_mixed | 單期（出表日）快照 |
| openapi_t187ap05_L | 1091 | 2026-11-17 | same_or_mixed | 單月快照 |
| openapi_t187ap06_L_ci | 1053 | 2026-12-05 | same_or_mixed | 單期快照 |

- **歷史深度（多季／多年）：NV。** 本樣本的所有端點都只回「最新一期／當月」，沒有任何證據顯示可由這些端點回補多期歷史；要歷史須另案證據。
- **欄位：** 個股 PE／PB／殖利率欄名（openapi：`PEratio`／`PBratio`／`DividendYield`；rwd：`本益比`／`股價淨值比`／`殖利率(%)`）存在於 BWIBBU 兩端點；**市場層級 trailing PE 欄位：端點未提供**（`research_metric` 記錄為 false），口徑待驗，不得由個股 PE 自行合成。EPS 期別欄與是否可還原當期財報期間：NV。
- schema_hash 在整個觀察期各端點皆為單一值（欄位清單未漂移）；列數會變動（如 t187ap14_L 47～1088、t187ap06_L_ci 47～1053，推測為發布批次逐步增加，**為推論**）。

## 3. Missing 比例（空字串／`-`／null 格數 ÷ 全部格數；只計數，不補 0）

| 端點 | 範圍（最小～最大） | 備註 |
|---|---|---|
| openapi_MI_INDEX | 14.6%～28.4% | 隨 run 變動；缺值格＝缺值，不可當 0 |
| rwd_MI_INDEX_IND | 16.7%～18.9% | |
| openapi_MI_5MINS_HIST／FMTQIK／rwd_FMTQIK | 0%～0% | |
| openapi_BWIBBU_ALL | 6.8%～7.0% | 含 PE 類欄位缺值（無盈餘或不適用的真實語意與資料缺漏**無法由本報告區分**） |
| rwd_BWIBBU_d | 2.4%～2.5% | 與 openapi 同日缺值比例不同，原因 NV |
| openapi_t187ap14_L | 0%～0.45% | |
| openapi_t187ap05_L | 5.0%～5.2% | |
| openapi_t187ap06_L_ci | 31.8%～32.8% | 高缺值比例；欄位語意未驗，不得直接用於任何指標 |

## 4. 疑似修正（revision）

可比較的（端點，來源日期）組合 232，sha 不一致 3：rwd_MI_INDEX_IND（2026-11-24）、rwd_FMTQIK（2026-12-02）、rwd_BWIBBU_d（2026-11-23），皆為 rwd 端點。
**sha 不同 ≠ 已確認 revision**（可能是頂層查詢日、盤中盤後更新、列數或欄位順序變動）。報告不存全表，做不到「同日同代號欄位值」比對；**修正行為：NV**。

## 5. openapi vs rwd 來源日期差

- 同一 run 內，凌晨 run 常見 rwd 比 openapi 新 1 日（跨週末 3 日），日間 run 兩者多為 0；解讀為 rwd 頂層日期反映查詢日、openapi 反映最新已發布日，**為推論**，不代表 rwd 資料較新。
- 樣本內曾有一次 rwd_MI_INDEX_IND 不可達（2026-11-07 10:21 run，openapi 正常）；單次事件，不足以推穩定性。
- direct 與 nas_proxy 本文 sha 相同：793/803。**不能證明流量經過 NAS**（報告無出口 IP）。

## 6. 條款頁狀態（只記存在與否，不構成授權）

- swagger `info.description` 連結指向 TWSE 使用條款頁與 `data.gov.tw/license`（後者不在 probe 白名單，未跟隨）。
- 條款頁可取得（302→200），含「使用條款」「授權」關鍵詞（各 7／1 次），**未被人讀判定**；`twse_terms_candidate` 路徑落到 page-not-found（200），這正是「HTTP 200 不代表有效內容」的例證。
- swagger 無 `termsOfService` 欄位。
- **⬜ 授權條款尚未完成驗證**：再散佈、快取、商用、AI 推論使用權，全部 NV，須 G（權利）人讀條款後判定。

## 7. 本 readout 不能得出的結論

- 授權／可否商用；正式更新頻率或 SLA；精確發布時點（僅上界）；真正的修正；多期歷史深度；市場整體 trailing PE／implied earnings；任何可接正式 signal／AI Brain／資料層的結論。
- 與 PIT（point-in-time）相關：本批報告只有 `latest_source_date` 與 sha，**沒有 as-of 版本證據**，不能當 PIT 來源。

## 8. NOT RUN／NV 清單

NOT RUN：任何對外連線、探測、補抽樣。NV：條款全文判讀、期別深度、修正行為、rwd 與 openapi 缺值差異原因、MOPS 端點可用性。
要補的證據需另案（先經正式授權）；本文件不啟動任何採購、來源切換或公式變更。

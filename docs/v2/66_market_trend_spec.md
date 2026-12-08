# 66｜🌍 市場與趨勢 正式規格（骨架）

> 本檔的頁面描述是當時規格；現行產品頁集合以 `docs/design/new_ui2_current_target_r06_2026_12_07.md` §2 為準；某 DEC 是否被逐筆取代一律標 NV（未驗證）。

> 「🌍 市場與趨勢」對映 r06 §2「市場」頁。原第二～六次更新標題已移除，現行內容併入區段 C 資料來源列（BL-0517／`DEC-2026-10-27-44` 等）；取代前全文見 main `e3d774a676f2d6b494fe86629585a1df38baebf2`（GitHub compare：為 main 祖先）的本檔。

> ⛔ **狀態：規格骨架（SPEC SKELETON）／不構成任何實作授權。**
> 本檔是客戶 2026-10-27 裁示「新內容先做正式規格、公式、資料來源、欄位、更新頻率、Missing 規則落盤；不得靠聊天記憶實作」（`docs/DECISIONS.md` `DEC-2026-10-27-04`）的落點。
> 本檔**只填 repo 內已存在、可追溯的 SSOT**，每一格附出處；repo 內沒有的一律寫「⬜ 待客戶資料／待裁示」，**不自創任何數字、公式、門檻、倍數或資料來源**。

- **建立日**：2026-10-27。**量測基準**：`origin/main` `22fcf724`（GitHub compare：為 main 祖先）。本檔內「現況」描述一律以該 SHA 為準，未對現行 main 重驗；引用前請現場重查。程式位置寫「檔案::符號」，不寫行號。
- **位階**：受 `CLAUDE.md` §-2 ＋ §-1.5 ＋ §-1 與 `PROJECT_RULES.md` 管轄；**不凌駕** `docs/v2/44_fund_ui_ssot.md`（凍結 SSOT；2026-10-27 僅頁序、頁名有限解凍，見 44 第七節第三小節之十七）與子法 1（併讀 `docs/v2/57`）。本檔的內容要進 44 任何一塊，須另開 44 解凍輪並經客戶裁示。
- **決策出處**：`DEC-2026-10-27-03`（🌍 後續規劃：市場總覽／台股大盤・台股趨勢／國際趨勢；台股大盤含 EPS × 本益比 → 加權指數情境分析方向；需納入客戶提供的投資教學參考資料）、`DEC-2026-10-27-04`（先落規格、舊 UI 只參考已驗證邏輯／資料 mapping、不沿用舊視覺）、`DEC-2026-10-27-02`（正式頁名「🌍 市場與趨勢」、正式頁序第 1）。區段 B／C 與 3.1 另依 `DEC-2026-10-27-41`、`-42`、`-43`（逐字存檔 `docs/evidence/decisions/2026-10-27_a_c_parallel_rulings.md`、`docs/evidence/decisions/2026-10-27_bl0518_twii_ruling.md`）；區段 D 另依 `DEC-2026-10-27-21`、`-31`、`-35`、`-37`（逐字存檔 `docs/evidence/decisions/2026-10-27_vnext_gate_rulings.md`、`docs/evidence/decisions/2026-10-27_g44_amendment_rulings.md`）。44 之十八為本檔與 44 的接合點。
- **前置研究（不是規格、未核准）**：`docs/v2/63_market_trend_research_baseline.md`（Research Baseline／NOT APPROVED SPEC）、`docs/v2/64_v2_ssot_convergence.md` §2（資訊擁有權）。
- **待辦登記**：`docs/BACKLOG.md` BL-0480（本檔補完，blocked：待客戶資料）、BL-0481（EPS × 本益比情境分析）。登記不構成動工授權。
- **命名規則**：正式產品的 UI、卡片、功能、指標名稱、Tooltip、通知、AI 文案**不得出現參考資料作者或老師姓名**，只用中性名稱（`DEC-2026-10-22-05` (5)）。本檔一律稱「客戶提供的投資教學參考資料（作者）」——客戶 2026-10-27 裁示中指名作者，依 63／64／66 文件慣例與公開 repo 不寫真實姓名（`PROJECT_RULES.md` 12.3；逐字存檔 `docs/evidence/decisions/2026-10-27_d1_44_unfreeze_rulings.md` 該處已遮蔽）。

---

## 0. 共通規則（四個區段都適用；以下各列是既有規則的指標，本檔不新增規則）

| 項目 | 規則 | 出處 |
|---|---|---|
| Missing 語意 | Missing ≠ 0／False／中性／HOLD／正常／安全／未觸發；資料不足顯示「⬜ 資料未取得／無法判定」或 44 的既有空狀態字型；新來源給不出同語意時顯示 Missing／Unavailable，不用近似值替代；顏色不得是唯一語意載體 | `PROJECT_RULES.md` 第 13 節第 2～4 條、13.2 第 3 條；`DEC-2026-10-24-02`；44 第五節第五小節 |
| 舊資料 | 舊資料不冒充最新；新鮮度與取得時間要能看到 | 44 `MKT-7`；`CLAUDE.md` §2.4；`docs/v2/63` §1 永久資料原則 (3) |
| 資料流 | Raw → Validate → Normalize → Domain／Rule → AI interpretation → UI；Raw 不直接當投資結論 | `PROJECT_RULES.md` 13.2 第 6 條 |
| Data vs AI | AI 只讀已存在且可追溯的資料、做解釋；不補缺值、不猜數字、不改寫 deterministic 結果 | `PROJECT_RULES.md` 第 13 節第 1 條、13.2 第 7 條 |
| 投資動作 | 🌍 不產生投資動作（買、賣、加碼、減碼、停扣、Switch、Cash Parking、自動再平衡、推薦標的）；不畫 composite 單一總分；不以舊 regime／verdict 作 SSOT；不給建議資產水位 | `DEC-2026-10-23-01`（未被 `DEC-2026-10-27-03` 取代的部分）；`docs/v2/64` §2 第一列；`DEC-2026-10-27-05` |
| 方向性判斷 | B 線 v1 不輸出正式方向性判斷；Phase 7 准入前資料不足時「⬜ 無法判定」 | `DEC-2026-10-16-08`、`DEC-2026-10-16-14`；`docs/v2/57` |
| 新資料來源 | 任何新外部資料源（含新 API、新網頁抓取）一律走 v1.0 Stop／Decision Gate；Research ≠ production authorization | `PROJECT_RULES.md` 第 4 節；`DEC-2026-10-16-03` |
| 舊 UI | 只參考已驗證公式、deterministic logic、已證實資料 mapping；不沿用舊視覺、導覽、文案 | `DEC-2026-10-27-04` (2)；`PROJECT_RULES.md` 13.2「舊 UI 退役原則」 |
| UI 層 | UI 不承載核心投資邏輯；判讀邏輯住 domain／service／rule layer | `PROJECT_RULES.md` 13.2 第 5 條 |
| 單位與時序 | 單位編碼、PIT 用 `release_date` 對齊、不 ffill 偽造 | `CLAUDE.md` §2.3、§4.1、§4.5；44 第四節 `market_indicator` 表判準 |

---


## 1. 區段 A｜市場總覽

**狀態**：✅ **已有正式規格**（44 第三節第一小節）。**對映讀法（文件組讀法，可被客戶推翻）**：客戶裁示的「市場總覽」區段 ＝ 現行 44 第三節第一小節的內容（`MKT-0`～`MKT-7`），本區段**不另立規格**，以下只做指標。G-44 6A（`DEC-2026-10-27-31`，客戶裁示）：`MKT-1`～`MKT-3` 三張卡不刪邏輯、保留資料與規則，畫面位置在較下層的依據／脈絡區（44 之十八其七）；藍圖的新摘要卡（台股／國際／利率／風險）要等本檔對應區段的規格與資料來源成立後才正式啟用，不得以假資料、0 或佔位字樣湊卡，資料不足寧可少卡。

⚠️ **「市場總覽」一詞有兩種用法，不要混讀**：(1) **舊頁名** —— 44 第三節第一小節的小節標題與五頁總表第一欄；2026-10-27 起該頁正式頁名是「🌍 市場與趨勢」（`DEC-2026-10-27-02`；44 之十七其二第 2 條「舊頁名讀作正式頁名」指的是這一種）。(2) **🌍 頁內的區段名** —— `DEC-2026-10-27-03` 第 2 點「🌍 市場與趨勢後續正式規劃納入：市場總覽……」指的是這一種，與台股大盤／台股趨勢、國際趨勢並列。本區段 A 是第 (2) 種。這段澄清只寫在本檔，44 不另改（44 解凍射程只到頁序、頁名與 D1 殼層直接需要的條文）。

| 欄 | 內容 | 出處 |
|---|---|---|
| 目的 | 現在的市場環境，和我上次看的時候比，變了哪裡 | 44 第三節第零小節、第一小節 |
| 公式／規則 | `MKT-0`～`MKT-7` 各塊「規則」欄 | 44 第三節第一小節 |
| 資料來源 | 44 層級：`market_indicator` 表；程式現況（B 線，量測 `22fcf724`，未對現行 main 重驗）：`services/v2_tables/market_indicator.py::INDICATOR_SPECS` —— `vol_index`（Yahoo `^VIX`）、`credit_spread_pct`／`term_spread_pct`／`policy_rate_pct`（FRED）取數寫列；`leading_index`／`coincident_index`（FinMind TaiwanBusinessIndicator）與 `fx_twd_per_usd`（Yahoo `USDTWD=X`）為 pending、不取數 | 44 第四節 `market_indicator`；該檔 `INDICATOR_SPECS` 與檔頭 |
| 欄位 | `indicator_key`、`obs_date`、`release_date`、`value_num`、`value_unit`、`source_tier`、`is_revised`、`fetched_at`；主鍵（`indicator_key`, `obs_date`, `release_date`） | 44 第四節 `market_indicator` |
| 更新頻率 | 依各鍵來源；新鮮度徽章與門檻依 44 第二節與 `CLAUDE.md` §2.4（Daily／Monthly 分級）。**各鍵的正式更新頻率表 ⬜ 待裁示**（repo 內無逐鍵正式表） | 44 第二節；`CLAUDE.md` §2.4 |
| Missing | 各塊「空狀態」欄；pending 鍵顯示資料未備（國發會兩鍵：來源不給公布日，客戶 2026-09-26 Q3(c)） | 44 `MKT-1`～`MKT-3`；`INDICATOR_SPECS` 的 `pending_reason` |
| provenance | `MKT-7` 新鮮度與來源清單；`fetched_at`／`release_date` | 44 `MKT-7` |
| Data vs AI | 燈色只描述資料狀態，不描述市場好壞 | 44 `MKT-0` 規則欄 |

---

## 2. 區段 B｜台股大盤／台股趨勢

**狀態**：⬜ **待客戶資料／待裁示**（`DEC-2026-10-27-03` 裁示納入；**客戶提供的投資教學參考資料尚未進 repo**）。「不依賴 EPS／g」的部分可先做（`DEC-2026-10-27-41`；BL-0516、BL-0518）；方法依據、公式與 EPS 相關內容仍 ⬜ 待客戶資料／待裁示。

| 欄 | 內容 | 出處／狀態 |
|---|---|---|
| 目的 | ⬜ 待客戶資料（裁示只寫「納入台股大盤／台股趨勢」；回答什麼問題、誰在什麼時候看、不負責什麼，待客戶資料到位後依 44 第三節第零小節體例定稿） | `DEC-2026-10-27-03` |
| 方法依據 | ⬜ 待客戶提供的投資教學參考資料（台股部分） | `DEC-2026-10-27-03` (3) |
| 公式 | ⬜ 待客戶資料／待裁示。repo 內無任何台股趨勢公式規格 | — |
| 資料來源 | **TAIEX 價格／歷史的唯一來源＝Yahoo `^TWII`（客戶已核准方案 A，`DEC-2026-10-27-43`）**；來源標示固定為「Yahoo Finance (^TWII)」，**不得標成 TWSE 官方**；重用既有 Yahoo 取數（與 VIX 同一支 L1），不新增 `INDICATOR_SPECS` 鍵；僅限指數價格／歷史與可直接由價格計算的漲跌。**不得延伸為**市場成交量官方來源、市場 PE、EPS、forward EPS、`g`、市場廣度、TWSE 官方市場統計——這些維持 Data Gap／Missing。BL-0509 probe 只證明 TWSE 端點可取（`docs/v2/68`），那是 shadow research、不是 production 授權；TWSE 官方端點若日後升格為正式來源，另走 Data Source Decision Gate（BL-0501）。成交量維持 Data Gap（`DEC-2026-10-27-42` (b)，執行組讀法，可推翻）。`leading_index`／`coincident_index`（國發會）已在 `INDICATOR_SPECS` 但為 pending，不是本區段的已核准來源 | `DEC-2026-10-27-04` (2)；`PROJECT_RULES.md` 第 4 節；`DEC-2026-10-27-43` |
| 欄位 | 資料日期、指數值（期間走勢用收盤）、`source`、`fetched_at`；期間切換 3M／6M／1Y／3Y（客戶裁示）；其餘欄位 ⬜ 待裁示；Data View 另建 L2、唯讀（`DEC-2026-10-27-42` (c)，執行組讀法，可推翻） | `DEC-2026-10-27-41`、`-42` |
| 更新頻率 | TAIEX 為日頻資料；實際更新頻率、發布延遲與修正行為 ⬜ 待 BL-0509 多日 probe（只涵蓋 TWSE 端點，不涵蓋 Yahoo）；新鮮度門檻值 ⬜ 門檻待裁示，不自創 | `DEC-2026-10-27-41`、`-42` |
| Missing | TAIEX 價格序列已有真資料（Yahoo `^TWII`）：取數失敗＝「⛔ 取數失敗」（原文走原始訊息通道）、窗口資料不足＝「資料不足以呈現此期間」、窗口內有值點少於 2 個＝期間漲跌「⬜ 無法判定」；缺的交易日就是沒有點，不補值、不用 0。日 K 成交量全為 0 或全 NaN 的序列一律隱藏該欄，不畫假地平線；同一序列歷史上單位曾改變 → 強制加註「資料疑義」，不靜默換算。市場成交／市場統計目前沒有已核准來源，標 Data Gap；「已驗證的 trailing／actual 指標」目前沒有任何一項通過驗證——BL-0509 第一次 probe 只見到官方未提供市場整體 trailing PE（`docs/v2/68` 第 2 節第 2 項），個股本益比不得簡單平均代替市場 PE | `CLAUDE.md` §-1.5.1c 判定 4（取其原則登記的兩條硬要求）；`DEC-2026-10-27-41`、`-42`、`-43` |
| provenance | 每個數值帶來源與取得時間（共通規則） | `CLAUDE.md` §2.2 |
| Data vs AI | 共通規則；台股內容是 🌍 的獨立區段，**不建成全球市場 SSOT** | `DEC-2026-10-23-10` (4) 後半 |
| 已知不在範圍 | 融資、外資籌碼、週 KD 是否回到台股區段：**本次裁示未提，⬜ 待裁示**（`DEC-2026-10-23-01` 移除的台股專屬軸中，本次只有「台股趨勢」與 EPS × 本益比方向被明文恢復） | 文件組讀法，可被客戶推翻 |

---

## 3. 區段 C｜國際趨勢

**狀態**：⬜ **待客戶資料／待裁示**（`DEC-2026-10-27-03` 裁示納入；需納入客戶提供的投資教學參考資料，**尚未進 repo**）。只使用 repo 已存在且有可靠來源的序列的部分可先做（`DEC-2026-10-27-41`；BL-0517）；方法依據與公式仍 ⬜ 待客戶資料／待裁示。

| 欄 | 內容 | 出處／狀態 |
|---|---|---|
| 目的 | ⬜ 待客戶資料。64 §2 第一列已列 🌍 擁有的主題（全球景氣、Fed／貨幣政策、利率／信用／流動性、企業獲利／估值、長期產業資本循環、資產環境、市場風險補充區） | `docs/v2/64` §2 第一列 |
| 方法依據 | ⬜ 待客戶提供的投資教學參考資料（國際部分） | `DEC-2026-10-27-03` (3) |
| 公式 | ⬜ 待客戶資料／待裁示。**repo 現況只作參考、不預設為 SSOT**：`services/macro/us_indicators.py::calc_macro_phase` 等五套 regime、`services/macro/composite_score.py::calculate_composite_score`（缺指標當 0，檔內自承違 `CLAUDE.md` §1）、`services/risk_radar.py`、`services/liquidity_engine.py` | `docs/v2/63` §2、§3（不得預設為新版 SSOT） |
| 資料來源 | 客戶裁示只使用「repo 已存在且有可靠來源」的資料，可盤點並接入新的 Data View：S&P 500（Yahoo `^GSPC`，既有 `repositories/macro/yf.py::fetch_yf_close` 通道；來源標示 `Yahoo Finance (^GSPC)`）、美國 10 年期與 2 年期公債殖利率（FRED `DGS10`／`DGS2`，`shared/fred_series.py`；來源標示 `FRED (DGS10)`／`FRED (DGS2)`；經 `fetch_fred_with_error` 讀觀測日資料；單位為百分比、期間指標為百分點變動）、VIX（Yahoo `^VIX`；本頁取 5y，3Y 按鈕為真）、其他已在 B 線取數的正式序列（`INDICATOR_SPECS` 的 `credit_spread_pct`、`term_spread_pct`、`policy_rate_pct`）。上列歸屬為執行組讀碼；客戶原文為條件式，BL-0517 盤點確認各序列確屬既有通道後才接入（`DEC-2026-10-27-42` (a)，執行組讀法，可被客戶推翻）。`INDICATOR_SPECS`、44、B 線 `vol_index` 取數不動。**NASDAQ／MSCI World／MSCI EM 目前沒有正式來源：Missing／Data Gap**，不新增未核准 API。上述接入的實作現況（BL-0517；執行組讀法 `DEC-2026-10-27-44`，可被客戶推翻，不是新的客戶裁示）：未對現行 main 重驗（基準 `22fcf724`，為 main 祖先，早於該實作）；FRED 真實回應未經驗證（NV），首次部署須先看畫面是否為「⛔ 取數失敗」 | `CLAUDE.md` §2.1；`PROJECT_RULES.md` 第 4 節 |
| 欄位 | Data View 欄位只列可追溯者：序列代號、資料日期、數值、單位、`source`、`fetched_at`；是否帶 `release_date`（PIT 對齊）⬜ 待 Data View 規格，不自創；Data View 另建 L2、唯讀、不寫 `market_indicator` 表，也不改 `INDICATOR_SPECS`（`DEC-2026-10-27-42` (c)，執行組讀法，可推翻），故不觸發 44 資料契約變更。若沿 `market_indicator` 表新增 `indicator_key`，屬 44 資料契約變更，須另開 44 解凍輪 | 44 第四節 |
| 更新頻率 | 各序列沿其既有來源的頻率（日頻或更低）；各序列的正式更新頻率表與新鮮度門檻值 ⬜ 門檻待裁示，不自創；既有的 `CLAUDE.md` §2.4 Daily／Monthly 分級是否適用於這些序列 ⬜ 待裁示 | `DEC-2026-10-27-41`、`-42` |
| Missing | 共通規則（第 0 節）；國際序列依客戶裁示：NASDAQ／MSCI World／MSCI EM 目前沒有正式來源，維持 Missing／Data Gap；不新增未核准 API，不為了符合藍圖而補假資料；任一序列缺值顯示「⬜ 資料未取得」並標來源，不用 0、不 ffill 偽造；freshness／source／Missing 一併顯示 | `DEC-2026-10-27-41`、`-42` |
| provenance | 共通規則 | — |
| Data vs AI | 共通規則；不畫 composite 單一總分 | `docs/v2/64` §2 |

### 3.1 區段 B／C 共通：市場結論（局部狀態；`DEC-2026-10-27-41`）

> 客戶逐字要點：市場結論「目前只能顯示 deterministic / rule-supported 的局部狀態」；若完整「中性偏多／中性偏空」尚缺正式 aggregation rule：「不要讓 AI 自行判斷」；可以顯示「各 domain 狀態；資料不足；暫無完整市場綜合判定」。

| 欄 | 內容 | 出處／狀態 |
|---|---|---|
| 可顯示 | 各 domain 的局部狀態（僅限已有 deterministic／規則支持者）；資料不足；「暫無完整市場綜合判定（缺 aggregation rule）」 | `DEC-2026-10-27-41` |
| 不可顯示 | 完整的「中性偏多／中性偏空」之類綜合結論、composite 單一總分；由 AI 判斷的結論 | `DEC-2026-10-27-41`；本檔第 0 節「投資動作」列 |
| aggregation rule | ⬜ 尚未訂定（涉及正式市場綜合判斷公式，屬 Model／Effort Change Gate 與 Decision Gate 範圍） | `DEC-2026-10-27-41` |
| 局部狀態的門檻值 | ⬜ 門檻待裁示（本檔不自創任何新 threshold） | — |

---

## 4. 區段 D｜EPS × 本益比 → 加權指數情境分析（台股大盤的一部分）

**狀態**：✅ **正式產品計算公式已定**（客戶 2026-10-27 裁示，`DEC-2026-10-27-21`；逐字存檔 `docs/evidence/decisions/2026-10-27_vnext_gate_rulings.md` 第五、六節）。客戶原話：「請正式落盤，不再標示「等待客戶提供公式」。」
**仍未定**：4.2a 待決問題（第 1 點已部分裁示）；`EPS_base` 與 `g` 的資料來源 ⬜（走 Data Source Decision Gate，`DEC-2026-10-27-23`；登記 BL-0501）。資料來源未裁示前，本區段在產品上顯示 Missing 文字（見 4.3），不得以任何預設值或教材案例數值代替。

`DEC-2026-10-22-05` (7) 明列「EPS × PE 固定倍數」**未核准**：`PE_target` 是情境軸，不是固定倍數。

### 4.1 公式（Product Calculation SSOT）

```text
Index_target = EPS_scenario × PE_target
EPS_scenario = EPS_base × (1 + g)
Index_target(g, PE) = EPS_base × (1 + g) × PE
```

### 4.2 變數定義與規則

| 變數 | 定義（客戶原話） | 規則（客戶原話） | 本檔補充（文件組讀法，可被客戶推翻） |
|---|---|---|---|
| `EPS_base` | 台股加權指數對應之基準年度整體 EPS／指數盈餘 | 必須來自可追溯資料來源；必須有年度與 as-of date；不得從教材案例反推後永久寫死 | 單位：**指數層級盈餘，以指數點數（index points）表示**，不是新臺幣元、也不是每股（避免拿成分股每股盈餘的新臺幣加總直接乘本益比造成量綱錯誤）；任何以新臺幣每股表示的整體盈餘，須另立明確的換算規格才能代入；帶 `source`、`fiscal_year`、`as_of`、`fetched_at`（`CLAUDE.md` §2.2）。PIT：以資料可得日對齊（`CLAUDE.md` §2.3），不得用事後修正值回填過去 |
| `g` | 指定年度台股整體 EPS／獲利成長率 | 必須有來源或正式估算模型；Missing 不得自行猜測 | 單位：小數比率（例：0.10＝10%），命名編碼單位（`CLAUDE.md` §4.1，避免 % 與小數混用造成 100 倍誤差）；需標明對應年度與來源或模型版本 |
| `PE_target` | 情境本益比 | 教材案例使用約「15x ～ 21x」，但這只是 scenario axis，不代表 15～21 倍永久等於合理本益比；未來若要建立 dynamic PE regime，需另案正式規格化 | 情境軸，不是合理本益比、不是門檻、不是買賣訊號。產品上的情境軸取值方式（取哪些倍數、是否可由使用者調整）**本次未裁**，另案；教材案例的區間不得寫成產品常數 |
| `Index_target` | 情境指數值 | 依當期 `EPS_base`、當期 EPS 成長情境 `g`、PE scenario 重新計算 | 情境試算，不是預測、不是買賣訊號（`DEC-2026-10-27-05` 情境試算邊界）；呈現（矩陣或圖表）屬 44 解凍範圍（規格 `SH-7`，`DEC-2026-10-27-13`）。G-44 10A（`DEC-2026-10-27-35`，客戶）：公式符號 `Index_target` 保留（變數歷史命名，產品語意不是目標價）；**畫面顯示名稱＝「情境指數」或「情境點位」**，不得用「目標價」「目標點位」「預測高點」；六項必顯示資訊見 4.6 |

### 4.2a 待決問題（登記，不裁決；裁示前不得自行選定）

1. **`EPS_base` 口徑**：trailing（已實現年度）還是 forward（預估）？客戶定義只寫「基準年度整體 EPS／指數盈餘」。`DEC-2026-10-27-37` 部分裁示（客戶）：Phase 1 只研究官方 actual／trailing 資料，不得把「TAIEX／市場 PE」命名為正式的 forward `EPS_base`；正式 forward `EPS_base` 的來源仍未核准，見 4.7。
2. **`g` 的期間**：目前公式只定義**一步**——基準年度 → 情境年度；多年複合（例：跨兩個年度）**未定義**，不得自行連乘。
3. **`PE_target` 對應哪一年的盈餘**：公式中 `PE_target` 乘的是情境年度盈餘（`EPS_scenario`，等同 forward 口徑）；教材案例約 15～21 倍是 trailing 還是 forward 基準**未知**，不得假設兩者同口徑。

4. **`Index_target` 能否顯示**：客戶已裁示可以「情境指數／情境點位」名稱連同六項必顯示資訊顯示，見 4.6；本檔仍不授權實作。

### 4.3 Missing 與禁止

- **沒有正式 forward EPS 時，畫面顯示（客戶逐字，`DEC-2026-10-27-37`）**：`⬜ EPS 預估資料未取得，無法計算正式指數情境`；不得假裝畫出正式預測
- **正式 forward `g` 未經 Data Source Gate 核准前（客戶逐字）**：`⬜ forward EPS growth source not available`
- **禁止**：`EPS = 0`（客戶逐字）；以預設倍數或預設成長率代替缺值；從教材案例反推 `EPS_base` 後永久寫死；把教材案例數值當產品常數。
- `g` 缺值時不出數（Missing 不得自行猜測）。
- 共通 Missing 規則見第 0 節。

### 4.4 欄位、更新頻率、provenance、Data vs AI

| 欄 | 內容 | 出處／狀態 |
|---|---|---|
| 資料來源 | ⬜ 待 Data Source Decision Gate（`EPS_base`、`g`）。Phase 1 研究候選＝TWSE（TAIEX、市場 trailing P/E、市場統計）與 MOPS／TWSE（上市公司實際財報 EPS、EPS YoY），只做 Data Source Probe／Shadow Research（BL-0509），不接正式 signal、不接 AI Brain（`DEC-2026-10-27-37`）；付費／授權預估來源另回 Data Source Decision Gate，見 4.7。repo 內查不到台股 EPS 或成長率的取數實作（文件組單組查找，不宣稱窮舉；未對現行 main 重驗，基準 `22fcf724`，為 main 祖先）。新來源先交 ChatGPT 協作助手評估，再走 Data Source Decision Gate | `DEC-2026-10-27-23`；`PROJECT_RULES.md` 第 4 節；規格 `docs/design/vnext_visual_blueprint.md` 第 8.11 節 |
| 欄位 | ⬜ 待裁示（候選：`EPS_base`、`fiscal_year`、`g`、`g_source_or_model`、`as_of`、`source`、`fetched_at`；若進 `market_indicator` 表或新表，屬 44 資料契約變更，須另開 44 解凍輪，且 `DEC-2026-10-27-13` 禁止藉 G-44 解凍改資料契約） | 44 第四節 |
| 更新頻率 | ⬜ 待裁示（隨來源） | — |
| provenance | 每個輸入帶來源、口徑、年度、as-of 與取得時間 | `CLAUDE.md` §2.2 |
| Data vs AI | 情境數字由 deterministic 公式算；AI 只解釋，不補 EPS、不猜 `g`、不改 PE 軸 | `PROJECT_RULES.md` 13.2 第 7 條；`DEC-2026-10-27-18` |

### 4.5 Source Evidence／教材案例（**不是產品常數**）

> 以下只保存為 Source Evidence／教材案例（客戶原話：「不能直接變成產品永久常數。」）。來源稱「外部投資教材」（`PROJECT_RULES.md` 12.3；不寫作者姓名）。

| 教材案例項目 | 教材案例值（客戶轉述，約略值） |
|---|---|
| 樂觀獲利年增 | 約 35% 以上 |
| PE 情境 | 約 15～21 倍 |
| 教材案例加權指數高點區間 | 約 39,856～56,862 |
| 教材資料時間 | 約 2026/8/11 |

- **不得**作為 `EPS_base`、`g` 或 PE 軸的產品預設值，也**不得**用來反推或校準任何參數；教材案例不能用來驗證公式，理由見下一點。
- **教材案例區間無法由單一 `EPS_scenario` 乘 15～21 倍重現**：39,856 ÷ 15 ≈ 2,657，56,862 ÷ 21 ≈ 2,708，兩端隱含的盈餘不同；可能是不同情境、不同口徑或四捨五入，原件未進 repo 前無法判斷。故本節只保存原值，不作任何推算。
- 教材原件尚未進 repo（BL-0480）；教材頁面／章節位置待原件到位後補記。

### 4.6 `Index_target` 與 44「目標價」禁令（情境指數不是目標價）

客戶逐字補充確認（`DEC-2026-10-27-35`）：「10A 的「情境指數」視為正式裁示，請同步關閉 #1082 對 "Index_target" 是否屬目標價的待決項」。全文見逐字存檔 10A 段。

- `Index_target(g, PE)` 雖然變數歷史命名用了 target，產品語意不是目標價；它的含義只是在指定 EPS 情境與本益比情境下，依透明公式得到的假設性指數水準（hypothetical index level）。
- **畫面名稱**：優先「情境指數」或「情境點位」；不得顯示「目標價」「目標點位」「預測高點」。
- **六項必顯示資訊（同時出現）**：EPS 情境（EPS scenario）、本益比情境（PE scenario）、資料時間（as-of）、資料來源（data source）、Missing 狀態（Missing state）、「情境分析，非目標價／投資建議」這一句。
- 44 第一節第二小節「禁輸出」的目標價禁令與 44 第七節第三小節之四其五第 4 點（「目前沒有可靠模型支持的目標價、預期報酬、配置類輸出不得亂猜」）**不必解除、照舊有效**；照上列三點呈現的情境指數不落在那條禁令裡（44 之十八其十）。
- 本節不構成實作授權：情境指數進 44 哪一頁、哪一塊，隨市場與趨勢頁內容批次（BL-0485）另開 44 一輪；守衛隨實作批（BL-0508）。

### 4.7 `EPS_base`／`g` 的 Phase 1 研究範圍（`DEC-2026-10-27-37`）

> 客戶逐字全文見逐字存檔「EPS_base / g 資料來源 Decision」至「Data Source Probe 要求」各段；本節只寫要點與落點，不是新規則。

1. **Phase 1 只研究官方 actual／trailing 資料**：TWSE（TAIEX、市場 trailing P/E、市場統計）；MOPS／TWSE（上市公司實際財報、EPS、EPS YoY、earnings actuals）。可以做 Data Source Probe／Shadow Research。這些是 actual／trailing，不是 forward consensus forecast。
2. **不得把「TAIEX／市場 PE」命名為正式的 forward `EPS_base`。** 可以研究 `implied_trailing_index_earnings = TAIEX / trailing_market_PE`，但在完成 universe alignment、PE methodology、denominator consistency、historical validation 之前，它只是 research metric，不得升格為 Product SSOT 的 forward EPS；驗證不成立就不用。
3. **歷史 EPS 成長 ≠ 未來 EPS 成長預估。** Phase 1 不得用過去一年成長率、AI 自己預測、線性外推、新聞數字冒充正式 `g`；正式 forward `g` 維持 `⬜ forward EPS growth source not available`，直到 Data Source Gate 核准正式預估來源。
4. **沒有正式 forward EPS 時**：顯示 `⬜ EPS 預估資料未取得，無法計算正式指數情境`（4.3），不假裝畫出正式預測。
5. **「EPS 成長假設」模式**（使用者選 +10%／+20%／+30% 等）：若日後另經 Decision Gate 核准，只能稱「EPS 成長假設」並標「假設情境」，不能稱「EPS 預估」或「市場預估」；**目前不啟用**（BL-0510）。
6. **Probe 研究十項**（只做 probe／spec；不得接正式 signal、不得接 AI Brain、不得用 actual data 冒充 forward forecast；BL-0509）：(1) TWSE TAIEX；(2) TWSE 市場 trailing P/E；(3) MOPS earnings／EPS 實際值；(4) 能否建立一致且可重現的 `implied_trailing_index_earnings`；(5) universe 是否一致；(6) 更新頻率；(7) 發布延遲；(8) 修正行為；(9) Missing／stale 政策；(10) 授權／使用限制。
7. **付費／授權預估來源**（FactSet、Bloomberg、LSEG、券商 consensus 等）：另回 Data Source Decision Gate，不得自行接入（BL-0501）。
8. Probe 是獨立後續批次，不阻塞殼層（BL-0484）。

## 5. 待補清單（補完本檔需要的輸入；登記於 BL-0480／BL-0481）

1. 客戶提供的投資教學參考資料（台股大盤與國際趨勢兩部分）進 repo（形式、存放位置由客戶提供時一併決定；不得含 secret）。
2. 區段 B／C／D 各自的「回答什麼問題、誰在什麼時候看、不負責什麼」。
3. 每個新指標的資料來源（逐項 Decision Gate）、欄位與單位、更新頻率、`release_date` 可否取得（PIT）。
4. 區段 D 仍缺：`EPS_base`／`g` 的資料來源（BL-0501）、產品 PE 情境軸取值方式（另案）。
5. 新內容進 44 的方式（新塊或新頁內區段）—— 須另開 44 解凍輪；D1 導覽第二層是否為這些區段開入口，待規格與實作後另裁（D1 草稿第 8.3 節 ⑥ 第二層字面由客戶定字）。

---

## 6. 本檔沒有查證的部分（誠實揭露）

1. 本檔由文件組單組寫成，**未經第二組獨立驗證**（`CLAUDE.md` §-2 規則 6）；合併前須至少 1 組真正獨立稽核（formula／data source／data semantics 等級）。
2. 「repo 內查不到台股趨勢公式／EPS／本益比資料來源」是文件組 `git grep` 單組查找，取決於有沒有漏看，**不宣稱窮舉**。
3. 區段 A 的程式現況只讀了 `services/v2_tables/market_indicator.py::INDICATOR_SPECS` 與其檔頭，未實跑取數、未讀任何 Sheet。
4. 客戶裁示經總管派工單轉達，文件組未見客戶對話本身。
5. 區段 D：公式、變數定義、Missing 文字與教材案例值取自逐字存檔 `docs/evidence/decisions/2026-10-27_vnext_gate_rulings.md`；「本檔補充」欄（單位、PIT、欄位候選、`g` 缺值字面）為文件組讀法，未經第二組驗證。
6. 4.2、4.2a、4.3、4.4、4.6、4.7 與第 1 節狀態列取自逐字存檔 `docs/evidence/decisions/2026-10-27_g44_amendment_rulings.md`；由執行組單組寫成，未經第二組驗證。
7. 區段 B／C 與 3.1 取自逐字存檔 `docs/evidence/decisions/2026-10-27_a_c_parallel_rulings.md` 與 `docs/v2/68`；標「執行組讀法」處（既有通道歸屬、Data View 不動 `INDICATOR_SPECS`）可被客戶推翻；Yahoo／FRED 通道歸屬為執行組單次讀碼，不宣稱窮舉；未經第二組驗證。

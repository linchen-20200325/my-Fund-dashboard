# New UI2 F5｜四軸資料健康契約 amendment｜2026-12-07｜已驗收範圍＝#1398 merge 版（O c7471997647、G c7471998026；4870d658）；本檔其後新增或修訂段（§2 契約草案、私人持倉母集、2026-12-07 取代整合）狀態＝已核未驗，待 O／G 非作者驗收

> **性質**：契約 amendment，docs-only。只寫契約，**不冒充已接線**、**不列未實測的覆蓋數字**、**不自創門檻**；凡新定義一律標「**待裁**」。不修改 frozen `docs/v2/44_fund_ui_ssot.md`／`57`／任何 `docs/v2/` 檔，亦不修改 `docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md`（S0 只定版位；本檔承接其「全站四軸健康集中」目標）。
> **依據**：B 的 S7 覆蓋分母提案 [`7471468418`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471468418)（O 驗收 PASS [`7471737062`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471737062)，內容來源）；S7a [`7469262765`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469262765)；A-DRAFT-3 [`7467445959`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7467445959)；r05 [`7454800534`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7454800534)「資料健康核心要求」；客戶核准 D3 [`7471411671`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471411671)（四軸健康集中為已核准目標）。
> **權利軸不變**：R2 UNKNOWN、R3／R4 False、`LIVE_ENABLED=False`、白名單空；權利狀態**不在四軸內**（逐來源權利值本版不顯示）。本檔不授權施工、取數、掛載或 Provider。

## 1. 共同契約（現況 FACT，B 實讀、O 重核；本檔未重驗程式）

1. 四軸各自獨立，**不加權、不合成**；**刻意無整體健康欄位**。取數成功≠可用≠已分析（r06 §3；r05 為歷史證據）。
2. 狀態五態＝`ok／missing／failed／not_configured／undetermined`（`ui_v3/viewmodels/settings_health.py::HEALTH_STATES`）；`tally is None`＝無從計數，**不是 0**。
3. 缺值語意沿規則表 `shared/ui_semantics/rules.py`，**不新增字樣**：`missing`「◇ 資料未備」≠0≠中性；`undetermined`「⬜ 無法判定」；`fetch_failed`「⛔ 取數失敗」；`threshold_pending`「⬜ 門檻待裁示」；`not_configured`「⛔ 尚未設定」≠取數失敗。
4. 現行類別分母＝八個類別鍵（`HEALTH_CATEGORY_KEYS`）；覆蓋態四種（`covered／not_wired／not_evaluated／pending_ruling`）；`PHASE_1A_COVERAGE` 僅 market、rates 為 `covered`。**八類是類別數，不是「應有資料項」分母。**
5. 現行唯一較細的「應有項」清單＝`services/v2_tables/market_view.py::DOMAIN_ORDER`（12 個 domain；其中 7 個固定為資料未備）與 B 線 `INDICATOR_SPECS`（7 鍵）。其餘六類（fund／nav／holdings／dividend／fx／macro_cycle）**沒有任何應有項清單**。

## 2. 四軸契約（契約草案：除標「待裁」者外，仍屬 amendment 待驗收；〔2026-12-07 文字校正，O c7471997647 nit 1〕）

| 軸 | 契約（本檔採用的最小定義） | 缺值／不可定義時 | 待裁（本檔不自定） |
|---|---|---|---|
| ① 取得完整度 | 分兩層：(a) 類別層＝既有八類；(b) 項目層＝每類「應有項」＝獨立需求母集（〔r06 §3〕：已定義但無合法來源仍列需求缺口、不縮分母、不因此觸發未核取數）；L1／L2 已登記 domain／series 鍵（market／rates 取 `DOMAIN_ORDER` 與 `INDICATOR_SPECS` 去重後；去重規則 NV）只作來源台帳對照。分子＝`status==ok` 的項目數；「ok 但證據缺口」（`GAP_FIELDS`＝source／as_of／fetched_at）**另列**，現碼維持「算 ok、另列缺口」 | 無清單的類別，分母暫記「◇ 資料未備」（字樣與數值口徑為暫記，正式 VM／Copy 映射屬〔r06 §10〕待查證，本檔不定義），**不得寫成 0／0、0% 或 100%**；`failed`／`not_configured`／`undetermined` 各自獨立，不合併成單一「未取得」 | ① 六類應有項清單內容；② 〔r06 §3 已定〕已定義但無合法來源仍列需求缺口、不縮分母、不因此觸發取數；③ 八類以外來源（Cboe／Stooq、FinMind 外資、新聞 RSS、AAII／DefiLlama）是否入分母；④〔r06 §3 已定〕ok 缺來源／日期等證據者可列取得但另列證據缺漏及不可用；⑤〔r06 §3 已定〕缺狀態列獨立揭露，非 0 亦非成功；VM 字樣與數值口徑先維持、仍依 Copy／公式 Gate（實作暫記 `no_row`）（2026-12-07 登記，O c7473234027／#1400；只登記待裁，不定義） |
| ② 正確性 | **產品要求已核（〔r06 §3〕：身分唯一、日期、schema、單位、幣別、既有核准合理範圍與適用對帳，全部必要檢查通過才算通過，區分未通過／尚無法判定／不適用）；正式檢查清單、公式與軸聚合待裁**。本檔只登記「可作未來輸入的既有確定性檢查類別」（schema 驗證、單位／幣別欄位、雙演算法對帳、範圍表、單位陷阱），**不是定義、不設門檻**。NAV 證據快照 `checks` 屬 #1344 Draft／HOLD，**不得引為現行** | 該軸無資料時顯示「⬜ 無法判定」或「軸名＋待裁」，**不顯示成「◇ 資料未備」**（原因是軸尚未裁示，不是缺資料）；**不得以取數成功推定「已驗」** | 整軸定義（F5 amendment／公式級 Gate）；哪些既有檢查算正確性；合理範圍是否為正確性判定的一部分。資料權利屬另軸、不入此軸分子 |
| ③ 新鮮度 | 分母＝有 `as_of`（資料日）的 ok 列；無 `as_of` 者不判新鮮度。現行僅有 `services/v2_domain/freshness.py::delay_days`（取得日−資料日；**延遲，不是距今**），且現行**新鮮度判定**不讀現在時間（〔文字校正，O nit 2〕：`ui_v3/pages/chrome.py` 另有 `datetime.now` 僅用於顯示日期、非新鮮度判定） | 無 `as_of`＝暫記「◇ 資料未備」；有 `as_of` 無門檻＝只顯示天數與「⬜ 門檻待裁示」（字樣為暫記，正式 VM／Copy 映射屬〔r06 §10〕待查證，本檔不定義），**不判新舊、不寫「正常」** | 新鮮度門檻整組（Q-05）待裁；主判準候選＝是否錯過下一應有正式發布（r06 §3，候選；不改現行 VM 的 `delay_days`，無週期／門檻不判新舊）；發布至取得延遲、距今、交易日與 TTL 分列顯示待核；既有數字（CLAUDE §2.4 三／七日、四五／七五日等）**不被本檔修改或取代**（`CLAUDE.md` §2.4 為現行正式表，受保護，本檔只引用；r06 §3「已核門檻照舊」）；本欄所稱**候選**僅指「是否另設新發布週期門檻」待裁（Q-05），不得自動採用新數字，亦不得與快取 TTL（`shared/ttls.py`）混用；實作暫記原因碼 `fetched_at_missing`／`delay_unreadable` 與異常 `negative_delay` 是否成立及字樣；已評估但無可判列（分母 0）如何呈現（不得 0／0、不得「0 項新鮮」）（2026-12-07 登記，O c7473327467／#1401；只登記待裁，不定義） |
| ④ OneBrain 分析完整度 | **目標分母**＝本次應分析合格證據的獨立母集（r06 §3；非 UI Top-N、非已讀清單倒推）；**現況無分母**：`EvidenceBundle` 只有 approved／refused；real＝`admit([])`；無「應讀」母集、無版本、無有效期。分母須待 OneBrain 證據母集與 Digest／版本契約（BL-0527）定義後才成立 | producer 前＝「◇ 資料未備」；`card_status` 只有 partial／insufficient，**沒有「完整」**；反證覆蓋無分母 | 整軸分母與「未讀」狀態待裁；依賴 D2-G2／Digest schema HOLD 與權利核定；**不得先於它們宣稱可顯示完整度** |

- **〔2026-12-07 補句，G c7471998026 W1〕** ①「取得完整度」高≠可用≠已授權；任何完整度數字旁不得暗示權利已核；逐來源權利值本版不顯示，不代表已放行。`ok`／`covered` 與權利核定無關。

## 3. 呈現與集中規則（承 r06／D3 已核准目標；r05 為歷史證據）

- 目標位置：資料與設定頁為唯一全站總覽＋逐來源明細，進階診斷預設收合；各頁僅保留數值旁必要來源／日期／缺值與判讀限制及健康中心入口，不重複整張診斷牆，也不因集中刪必要證據。
- 本檔**不改** Phase 1A 現況範圍（僅 market／rates），**不改**任何現行程式、守衛或頁面；上表是未來實作批的契約輸入，不是已接線聲明。

## 4. 限制與未驗（NV）

- 六類應有項清單內容；`DOMAIN_ORDER`↔`INDICATOR_SPECS` 重疊與去重；各 fetcher 回傳是否含 `as_of`；舊 `ui/helpers/io/data_registry.py` lag 表逐項；Q-05 客戶裁示狀態以 BACKLOG／DECISIONS 現況為準。以上本檔未驗，亦未列任何覆蓋百分比或筆數。
## 私人持倉作完整度母集（客戶 [`7479863480`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7479863480)；`DEC-2026-12-07-07`）

- **已核範圍**：僅用於基金基本資料、淨值、基金持股明細、配息資料四類「取得完整度」計算母集；限同一身分私人隔離 session。
- **禁止**：進公開 repo、`data_cache`／data 分支、URL、log、共用快取、跨案、OneBrain 母集或任何外送；不新增持久化或讀取／寫入授權；實際私人持倉／Sheets／NAS 讀取原 Gate／HOLD 不變。
- **語意**：未能合法取得或未定義清單＝無法判定；零分母不顯示 0／0、0%、100%；確證無持倉與未取得分開；母集不等於來源權利核准，不觸發取數、不解除 R2／R3／R4／`LIVE_ENABLED`。
- **仍待裁（不因本核准而定）**：其餘 F5 計算口徑、去重、來源、門檻與權利；上列「待裁」欄其餘項照舊。

- 登記：私人持倉母集核准為 `DEC-2026-12-07-07`；其餘各「待裁」項尚無新的客戶裁示，須依原 Gate 由客戶／GPT 裁定後才可落為正式契約。
- **產出者聲明**：單一 writer（C）依 B 的提案整理，未經第二組驗證；契約／data semantics 文件，須非作者獨立稽核（O）與權利邊界稽核（G）後才可進 main。

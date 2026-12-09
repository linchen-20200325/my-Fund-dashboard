# New UI2 F5｜四軸資料健康契約

> **性質**：現行契約文件（docs-only）。只寫契約：**不冒充已接線**、**不列未實測的覆蓋數字**、**不自創門檻**；凡新定義一律標「**待裁**」。本檔不授權施工、取數、掛載或 Provider。
> **不改凍結文件**：`docs/v2/44_fund_ui_ssot.md`、`docs/v2/57_amendment_8_directional_judgment.md` 及其他凍結 `docs/v2/` 檔不因本檔而變。四軸集中的版位與呈現規則見 `docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md`（其 §5 為四軸集中），本檔不複寫其內容；本檔只定四軸資料契約。
> **依據**：B 的 S7 覆蓋分母提案 [`7471468418`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471468418)（O 驗收 PASS [`7471737062`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471737062)）；S7a [`7469262765`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469262765)；A-DRAFT-3 [`7467445959`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7467445959)；客戶核准 D3 [`7471411671`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471411671)（四軸健康集中為已核准目標）；CURRENT_TARGET r06 §3（`docs/design/new_ui2_current_target_r06_2026_12_07.md`）；私人持倉母集 [`7479863480`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7479863480)（`DEC-2026-12-07-07`）。
> **權利軸不變**：R2 UNKNOWN、R3／R4 False、`LIVE_ENABLED=False`、白名單空；權利狀態**不在四軸內**（逐來源權利值本版不顯示）。

## 1. 共同契約（現況事實；已對 main 實碼核對 §1 各項）

1. 四軸各自獨立，**不加權、不合成**；刻意無整體健康欄位。取數成功≠可用≠已分析（r06 §3）。
2. 狀態五態＝`ok／missing／failed／not_configured／undetermined`（`ui_v3/viewmodels/settings_health.py::HEALTH_STATES`）；`tally is None`＝無從計數，**不是 0**。
3. 缺值語意沿規則表 `shared/ui_semantics/rules.py`，**不新增字樣**：`missing`「◇ 資料未備」≠0≠中性；`undetermined`「⬜ 無法判定」；`fetch_failed`「⛔ 取數失敗」；`threshold_pending`「⬜ 門檻待裁示」；`not_configured`「⛔ 尚未設定」≠取數失敗。
4. 現行Phase 1A類別覆蓋統計使用八個類別鍵（非四軸應有資料項分母）（`HEALTH_CATEGORY_KEYS`：market／rates／fund／nav／holdings／dividend／fx／macro_cycle）；覆蓋態四種（`covered／not_wired／not_evaluated／pending_ruling`）；`PHASE_1A_COVERAGE` 僅 market、rates 為 `covered`，其餘六類為 `not_evaluated`。**八類是類別數，不是「應有資料項」分母。**
5. 現行唯一較細的「應有項」清單＝`services/v2_tables/market_view.py::DOMAIN_ORDER`（12 個 domain）與 B 線 `INDICATOR_SPECS`（7 鍵，`services/v2_tables/market_indicator.py`）。其餘六類（fund／nav／holdings／dividend／fx／macro_cycle）沒有任何應有項清單。

## 2. 四軸契約

| 軸 | 契約 | 缺值／不可定義時 | 待裁（本檔不自定） |
|---|---|---|---|
| ① 取得完整度 | 分兩層：(a) 類別層＝既有八類；(b) 項目層＝每類「應有項」＝獨立需求母集（r06 §3：已定義但無合法來源仍列需求缺口、不縮分母、不因此觸發未核取數）；L1／L2 已登記 domain／series 鍵（market／rates 取 `DOMAIN_ORDER` 與 `INDICATOR_SPECS` 去重後；去重規則未驗）只作來源台帳對照。分子＝`status==ok` 的項目數；「ok 但證據缺口」（`GAP_FIELDS`＝source／as_of／fetched_at）另列，現碼維持「算 ok、另列缺口」 | 無清單或零分母的類別，分母不可計，呈現語意為「無法判定」（字樣與數值口徑為暫記，正式 VM／Copy 映射屬 r06 §10 待查證），**不得寫成 0／0、0% 或 100%**；`failed`／`not_configured`／`undetermined` 各自獨立，不合併成單一「未取得」 | 六類應有項清單內容；八類以外來源（Cboe／Stooq、FinMind 外資、新聞 RSS、AAII／DefiLlama）是否入分母；ok 缺來源／日期等證據者可列取得但另列證據缺漏及不可用（r06 §3 已定方向，VM 字樣與數值口徑仍依 Copy／公式 Gate）；缺狀態列獨立揭露，非 0 亦非成功；VM 字樣與數值口徑先維持、仍依 Copy／公式 Gate（實作暫記 `no_row`） |
| ② 正確性 | 產品要求已核（r06 §3）：身分唯一、日期、schema、單位、幣別、既有核准合理範圍與適用對帳，全部必要檢查通過才算通過，區分未通過／尚無法判定／不適用。**正式檢查清單、公式與軸聚合待裁。** 本檔只登記可作未來輸入的既有確定性檢查類別（schema 驗證、單位／幣別欄位、雙演算法對帳、範圍表、單位陷阱），不是定義、不設門檻。NAV 證據快照 `checks` 屬 #1344 Draft／HOLD，不得引為現行 | 該軸無資料時顯示「⬜ 無法判定」或「軸名＋待裁」，**不顯示成「◇ 資料未備」**（原因是軸尚未裁示，不是缺資料）；**不得以取數成功推定「已驗」** | 整軸定義（公式級 Gate）；哪些既有檢查算正確性；合理範圍是否為正確性判定的一部分。資料權利逐源獨立，不屬四軸，不計入正確性分子，不推定已核（r06 §3） |
| ③ 新鮮度 | 分母＝有 `as_of`（資料日）的 ok 列；無 `as_of` 者不判新鮮度。現行新UI2隔離新鮮度VM可呈現取得日−資料日的延遲（`services/v2_domain/freshness.py::delay_days`原為MKT-7），不是距今或正式新舊判定；NAV尚無核准專屬producer／適用新鮮度判準，舊Preview的10日規則不得升格為全站或NAV正式判準（`chrome.py` 的 `datetime.now` 僅用於顯示日期） | 無 `as_of`＝資料日缺漏，沿既有 Missing 字樣，該項新鮮度無法判定；有 `as_of` 無門檻＝只顯示天數與「⬜ 門檻待裁示」（字樣為暫記，正式映射屬 r06 §10 待查證），**不判新舊、不寫「正常」** | 新鮮度門檻整組（Q-05）；主判準候選＝是否錯過下一應有正式發布（r06 §3，候選；不改現行 VM 的 `delay_days`，無週期／門檻不判新舊）；發布至取得延遲、距今、交易日與 TTL 分列顯示待核；既有數字（`CLAUDE.md` §2.4 三／七日、四五／七五日等）**不被本檔修改或取代**（受保護現行正式表，本檔只引用；r06 §3「已核門檻照舊」）；「候選」僅指是否另設新發布週期門檻，不得自動採用新數字，亦不得與快取 TTL（`shared/ttls.py`）混用；實作暫記原因碼 `fetched_at_missing`／`delay_unreadable` 與異常 `negative_delay` 是否成立及字樣；已評估但無可判列（分母 0）如何呈現（不得 0／0、不得「0 項新鮮」；無法判定，正式Copy依原Gate） |
| ④ OneBrain 分析完整度 | **目標分母**＝本次應分析合格證據的獨立母集（r06 §3；非 UI Top-N、非已讀清單倒推）。**現況無分母**：`EvidenceBundle` 只有 approved／refused；real＝`admit([])`；無「應讀」母集、無版本、無有效期。分母須待 OneBrain 證據母集與 Digest／版本契約（BL-0527）定義後才成立 | 母集／producer 未核＝分析完整度無法判定；`card_status` 只有 partial／insufficient，**沒有「完整」**；反證覆蓋無分母 | 整軸分母與「未讀」狀態；依賴 D2-G2／Digest schema HOLD 與權利核定；**不得先於它們宣稱可顯示完整度** |

- **待裁總聲明**：上表「待裁」欄各項，未經客戶或 GPT 依原 Gate 裁示前，一律不得視為已定、不得據以實作或顯示。
- **VIX 需求身份（GPT c7500617473）**：需求身份已定＝1 個需求 ID、1 個來源 `Yahoo:^VIX`；MKT-1 的最新值是投影（projection），不是母集。總母集與資料權利仍為 NV，不得當作全母集已完成。
- 「取得完整度」高≠可用≠已授權；任何完整度數字旁不得暗示權利已核；逐來源權利值本版不顯示，不代表已放行。`ok`／`covered` 與權利核定無關。

## 3. 呈現與集中規則

- 目標位置：資料與設定頁為唯一全站總覽＋逐來源明細，進階診斷預設收合；各頁僅保留數值旁必要來源／日期／缺值與判讀限制及健康中心入口，不重複整張診斷牆，也不因集中刪必要證據。
- 本檔不改 Phase 1A 現況範圍（僅 market／rates）、不改任何現行程式、守衛或頁面；上表是未來實作批的契約輸入，不是已接線聲明。

### 3.1 設定頁①③版位文字線框草稿（待客戶拍板；非施工授權；未經客戶核准）

> **性質**：草稿先行（附錄 A §-1.5.4）。只畫版位與缺值語意；**僅用變數占位表示已核計數關係，不填實際覆蓋數值、百分比、整體燈號；無合法獨立分母或零分母不得顯示比例**；狀態與缺值字樣沿 `shared/ui_semantics/rules.py`、不新增；計數句式（已取得／應有、缺、延遲 d 日）與卡標題、卡尾句為暫擬字樣，待 Copy Gate；拍板前 `ui_v3/pages/settings_health.py` 不寫任何呈現碼。依據＝§2 ①③、已在 main 的 `settings_health_completeness.py`／`settings_health_freshness.py`（隔離、未掛載）。②正確性、④OneBrain 分析完整度保留獨立軸名及無法判定的占位方向（清單／分母與 producer 未核；非正式 Copy、非掛載），本切片只細化①③內容，不以兩軸冒全站四軸完成。

```
資料與設定頁（現有：範圍說明 → 各類別覆蓋卡 → 逐來源明細 → 外觀 → 返回市場）
 在「各類別覆蓋卡」之後、「逐來源明細」之前，四軸各自獨立呈現：本草稿細化①③兩張卡，②④只保留未核占位，不合成總分：

┌ ① 取得完整度（標題字樣暫擬）───────────────┐
│ 八類固定順序，每類一列，符號＋文字（不只靠色彩）：  │
│  已評估、獨立需求母集已定且 n>0：已取得 a／應有 n 項（僅變數占位；未核公式／Copy 不施工；n 含權利未核項，不縮分母）；缺 m、   │
│    取數失敗 f、尚未設定 u、無法判定 d（依序沿規則表 `missing`／`fetch_failed`／`not_configured`／`undetermined`）；證據欄位缺口  │
│    g 項另列（現碼行為，口徑待裁）                    │
│  母集未定或零分母：無法判定（呈現語意，正式 Copy 按原 Gate；不顯示 0／0、0%、100%）   │
│  有清單但類別未評估：⬜ 無法判定（暫記；無從計數≠0 項）    │
│ 卡尾語意候選（待 Copy Gate）：取得完整度高≠可用≠已授權                │
└──────────────────────────────────────────┘
┌ ③ 新鮮度（標題字樣暫擬）──────────────────┐
│ 八類固定順序，每類一列：                            │
│  有合法有效資料日及取得日且延遲可計：逐項顯示延遲 d 日   │
│    （取得日−資料日，僅變數占位；非距今）；無適用已核門檻時不判新舊，   │
│    既有已核門檻依原契約；取得日缺漏、解析失敗、負延遲均不補數或稱正常，   │
│    正式原因碼／字樣按原 Gate                         │
│  ok 但無資料日：資料日缺漏，沿既有 Missing 字樣；該項新鮮度無法判定   │
│  類別未評估：⬜ 無法判定                             │
│ 卡尾語意候選（待 Copy Gate）：延遲≠距今；新鮮度資訊≠可用≠已授權       │
└──────────────────────────────────────────┘
┌ ② 正確性（軸名占位；非真值、非掛載）：無法判定（清單／分母未核）┐
┌ ④ OneBrain 分析完整度（軸名占位；非真值、非掛載）：無法判定（母集與 producer 未核）┐

完整逐項明細：全站單一集中清單，可按類別／狀態／來源篩選，保留已核覆蓋與必要缺漏／風險；
各軸引用同一清單，不重複診斷牆。進階脫敏工程診斷另區、預設收合；窄螢幕單欄、不橫捲，鍵盤可達。
未核具體欄位／交互不施工。
```

- **不畫／不顯示**：覆蓋百分比、「已取得／應有」以外的比例、整體或加權燈號、「正常」、無適用已核門檻時的新鮮／過期標籤（既有已核門檻依原契約）、逐來源權利值；零分母（類別已評估但無可判列）**不得**顯示 0／0、0%、100% 或「0 項新鮮」，呈現語意為無法判定，正式 Copy 仍按原 Gate。
- **八類是類別數、不是分母**（§1 第 4 點）：分母只來自呼叫端注入的各類「應有項」清單；無清單＝無法判定；正式缺值字樣映射依原 Copy Gate。實際來源缺值仍用既有 missing 字樣，不與此混淆。
- **待裁（草稿不自定、不上畫面）**：清單內無任何狀態列者（`no_row`）的畫面表達；`fetched_at_missing`／`delay_unreadable`／`negative_delay` 的字樣、顏色與燈號；①③兩卡標題、卡尾句與計數句式的正式用字；證據欄位缺口（`GAP_FIELDS`＝source／as_of／fetched_at）「算已取得、另列」為現碼行為、口徑待裁；新鮮度門檻（Q-05）與「延遲」或「距今」口徑。
- **設計推薦（請客戶拍板精確版位）**：四軸獨立卡，本切片細化①③，②④占位；全站完整逐項明細集中且可篩選，進階脫敏診斷預設收合（r06 §2／§3 已核方向，不重問）。仍需本人拍板的是本稿精確版位及適用文案／介面；不是重新選擇已核四軸獨立與診斷收合方向。完整逐項明細不等同進階診斷，不以收合隱藏重要風險。
- **A-2 前置**：本草稿經 GPT 核差額並由客戶拍板前，A-2（renderer 純函式＋fixture 單測）維持 BLOCKED。

## 4. 私人持倉作完整度母集（客戶 `7479863480`；`DEC-2026-12-07-07`）

- **已核範圍**：僅用於基金基本資料、淨值、基金持股明細、配息資料四類「取得完整度」計算母集；限同一身分私人隔離 session。
- **禁止**：進公開 repo、`data_cache`／data 分支、URL、log、共用快取、跨案、OneBrain 母集或任何外送；不新增持久化或讀取／寫入授權；實際私人持倉／Sheets／NAS 讀取原 Gate／HOLD 不變。
- **語意**：未能合法取得或未定義清單＝無法判定；零分母不顯示 0／0、0%、100%；確證無持倉與未取得分開；母集不等於來源權利核准，不觸發取數、不解除 R2／R3／R4／`LIVE_ENABLED`。
- **L1 原始錯誤（GPT c7544606878 指定句）**：ui_v3 接入真實資料前，原始 L1 錯誤不得直接顯示、外送或入 Digest／公開 repo；沿既有寫出點遮蔽規則，非秘密私人識別、原站文字亦依適用安全／權利契約處理；未核可見內容使用已核原因碼或不輸出原文；不新增狀態、不改遮蔽函式或開閘。
- **仍待裁**：其餘 F5 計算口徑、去重、來源、門檻與權利；§2 各「待裁」項尚無客戶裁示，須依原 Gate 由客戶／GPT 裁定後才可落為正式契約。

## 5. 限制與未驗（NV）

- 六類應有項清單內容；`DOMAIN_ORDER`↔`INDICATOR_SPECS` 重疊與去重；各 fetcher 回傳是否含 `as_of`；舊 `ui/helpers/io/data_registry.py` lag 表逐項；Q-05 客戶裁示狀態以 BACKLOG／DECISIONS 現況為準；§2 內實作暫記碼（`no_row`、`fetched_at_missing`、`delay_unreadable`、`negative_delay`）本次未逐一對碼。
- 本檔未列任何覆蓋百分比或筆數。

# New UI2 F5｜四軸資料健康契約

> **性質**：現行契約文件（docs-only）。只寫契約：**不冒充已接線**、**不列未實測的覆蓋數字**、**不自創門檻**；凡新定義一律標「**待裁**」。本檔不授權施工、取數、掛載或 Provider。
> **不改凍結文件**：`docs/v2/44_fund_ui_ssot.md`、`docs/v2/57_amendment_8_directional_judgment.md` 及其他凍結 `docs/v2/` 檔不因本檔而變。四軸集中的版位與呈現規則見 `docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md`（其 §5 為四軸集中），本檔不複寫其內容；本檔只定四軸資料契約。
> **依據**：B 的 S7 覆蓋分母提案 [`7471468418`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471468418)（O 驗收 PASS [`7471737062`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471737062)）；S7a [`7469262765`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469262765)；A-DRAFT-3 [`7467445959`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7467445959)；客戶核准 D3 [`7471411671`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471411671)（四軸健康集中為已核准目標）；CURRENT_TARGET r06 §3（`docs/design/new_ui2_current_target_r06_2026_12_07.md`）；私人持倉母集 [`7479863480`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7479863480)（`DEC-2026-12-07-07`）。
> **權利軸不變**：R2 UNKNOWN、R3／R4 False、`LIVE_ENABLED=False`、白名單空；權利狀態**不在四軸內**（逐來源權利值本版不顯示）。

## 1. 共同契約（現況事實；已對 main 實碼核對 §1 各項）

1. 四軸各自獨立，**不加權、不合成**；刻意無整體健康欄位。取數成功≠可用≠已分析（r06 §3）。
2. 狀態五態＝`ok／missing／failed／not_configured／undetermined`（`ui_v3/viewmodels/settings_health.py::HEALTH_STATES`）；`tally is None`＝無從計數，**不是 0**。
3. 缺值語意沿規則表 `shared/ui_semantics/rules.py`，**不新增字樣**：`missing`「◇ 資料未備」≠0≠中性；`undetermined`「⬜ 無法判定」；`fetch_failed`「⛔ 取數失敗」；`threshold_pending`「⬜ 門檻待裁示」；`not_configured`「⛔ 尚未設定」≠取數失敗。
4. 現行Phase 1A類別覆蓋統計使用八個類別鍵（非四軸應有資料項分母）（`HEALTH_CATEGORY_KEYS`：market／rates／fund／nav／holdings／dividend／fx／macro_cycle）；覆蓋態四種（`covered／not_wired／not_evaluated／pending_ruling`）；`PHASE_1A_COVERAGE` 僅 market、rates 為 `covered`，其餘六類為 `not_evaluated`。**八類是分類，不是「應有資料項」分母。** 各類獨立需求 ID 候選按標的／級別／面向／觀測窗／頻率／必要欄逐項建立（對照 `docs/v2/49` §9 普查；多源去重；定義但無合法來源者列需求缺口，不縮分母；候選＝待核，非已定）。
5. 現行唯一較細的「應有項」清單＝`services/v2_tables/market_view.py::DOMAIN_ORDER`（12 個 domain）與 B 線 `INDICATOR_SPECS`（7 鍵，`services/v2_tables/market_indicator.py`）。其餘六類（fund／nav／holdings／dividend／fx／macro_cycle）沒有任何應有項清單。

## 2. 四軸契約

| 軸 | 契約 | 缺值／不可定義時 | 待裁（本檔不自定） |
|---|---|---|---|
| ① 取得完整度 | 分兩層：(a) 類別層＝既有八類；(b) 項目層＝每類「應有項」＝獨立需求母集（r06 §3：已定義但無合法來源仍列需求缺口、不縮分母、不因此觸發未核取數）；L1／L2 已登記 domain／series 鍵（market／rates 取 `DOMAIN_ORDER` 與 `INDICATOR_SPECS` 去重後；去重規則未驗）只作來源台帳對照。分子＝`status==ok` 的項目數（現碼局部計數；正式取得按獨立需求去重）；「ok 但證據缺口」（`GAP_FIELDS`＝source／as_of／fetched_at）另列，現碼維持「算 ok、另列缺口」 | 無清單或零分母的類別，分母不可計，呈現語意為「無法判定」（字樣與數值口徑為暫記，正式 VM／Copy 映射屬 r06 §10 待查證），**不得寫成 0／0、0% 或 100%**；`failed`／`not_configured`／`undetermined` 各自獨立，不合併成單一「未取得」 | 六類應有項清單內容；八類以外來源（Cboe／Stooq、FinMind 外資、新聞 RSS、AAII／DefiLlama）是否入分母；ok 缺來源／日期等證據者可列取得但另列證據缺漏及不可用（r06 §3 已定方向，VM 字樣與數值口徑仍依 Copy／公式 Gate）；缺狀態列獨立揭露，非 0 亦非成功；VM 字樣與數值口徑先維持、仍依 Copy／公式 Gate（實作暫記 `no_row`） |
| ② 正確性 | 產品要求已核（r06 §3）：身分唯一、日期、schema、單位、幣別、既有核准合理範圍與適用對帳，全部必要檢查通過才算通過，區分未通過／尚無法判定／不適用。**已核適用合理範圍屬必要檢查；具體檢查清單、公式與軸聚合待核。** 本檔只登記可作未來輸入的既有確定性檢查類別（schema 驗證、單位／幣別欄位、雙演算法對帳、範圍表、單位陷阱），不是定義、不設門檻。NAV 證據快照 `checks` 屬 #1344 Draft／HOLD，不得引為現行 | 該軸尚無可評資料或檢查清單／公式未核時顯示「⬜ 無法判定」，**不顯示成「◇ 資料未備」**（原因是具體檢查清單、公式與聚合尚未核，不是缺資料；軸與產品方向已核，不寫成整軸待裁）；**不得以取數成功推定「已驗」** | 軸與方向已核；公式級 Gate 待核項：哪些既有檢查算正確性；已核且適用的合理範圍檢查屬必要項；待核的是各資料項的具體適用範圍、核准門檻、檢查清單、對帳與軸聚合，不再待裁是否屬正確性。資料權利逐源獨立，不屬四軸，不計入正確性分子，不推定已核（r06 §3） |
| ③ 新鮮度 | 分母＝有 `as_of`（資料日）的 ok 列（僅現行可評子集；缺日期／週期／門檻 NV，保留 `delay_days` 及既有頁級規則）；無 `as_of` 者不判新鮮度。時間欄位分立（B1 契約候選，#1296 c7612110717；方向已核、正式門檻與取數預算另核）：觀測日 `obs_date`／發布可得時點 `published_at`（未證不得以取得時點回填，缺＝`publish_time_unverified`）／取得時點 `fetched_at`／執行日 `run_date`；新鮮度以「下一應有發布時點」判，發布規則、日曆、時區任一未核＝「無法判定」（`publish_rule_unverified`；日曆未涵蓋另以 `calendar_not_covering` 表示，二者獨立）；無已核門檻者維持「無法判定」。現行新UI2隔離新鮮度VM可呈現取得日−資料日的延遲（`services/v2_domain/freshness.py::delay_days`原為MKT-7），不是距今或正式新舊判定；NAV尚無核准專屬producer／適用新鮮度判準，舊Preview的10日規則為資產配置、持倉體檢、標的探索既有頁級可用性規則（超過10日不參與適用計算，剛好10日照原契約），不是F5③新鮮度判定；NAV無適用已核新鮮度門檻，不判新舊。持倉體檢、標的探索已確認即時取數失敗後退回超過10日預存淨值者依凍結44及DEC-2026-10-18-02標取數失敗及舊資料日期；不推定此徽章規則擴及配置頁，不改原Gate或接線。（`chrome.py` 的 `datetime.now` 僅用於顯示日期） | 無 `as_of`＝資料日缺漏，沿既有 Missing 字樣，該項新鮮度無法判定；有 `as_of` 無門檻＝只顯示天數與「⬜ 門檻待裁示」（字樣為暫記，正式映射屬 r06 §10 待查證），**不判新舊、不寫「正常」** | 新鮮度門檻整組（Q-05）；主判準候選＝是否錯過下一應有正式發布（r06 §3，候選；不改現行 VM 的 `delay_days`，無週期／門檻不判新舊）；發布至取得延遲、距今、交易日與 TTL 分列顯示待核；既有數字（`CLAUDE.md` §2.4 三／七日、四五／七五日等）**不被本檔修改或取代**（受保護現行正式表，本檔只引用；r06 §3「已核門檻照舊」）；「候選」僅指是否另設新發布週期門檻，不得自動採用新數字，亦不得與快取 TTL（`shared/ttls.py`）混用；實作暫記原因碼 `fetched_at_missing`／`delay_unreadable` 與異常 `negative_delay` 是否成立及字樣；已評估但無可判列（分母 0）如何呈現（不得 0／0、不得「0 項新鮮」；無法判定，正式Copy依原Gate） |
| ④ OneBrain 分析完整度 | **目標分母**＝本次應分析合格證據的獨立母集（r06 §3；非 UI Top-N、非已讀清單倒推）。**現況無分母**（證據母集分母定義見 #1616 §8.12：本文待 #1616（平台拒推 HOLD）落地，現行 main 無此節，合入後生效；空包／無分母維持）：`EvidenceBundle` 只有 approved／refused；real＝`admit([])`；無「應讀」母集、無版本、無有效期。分母須待 OneBrain 證據母集與 Digest／版本契約（BL-0527）定義後才成立。語意映射候選（僅語意，不碰 schema；待核）：應讀身份、未讀／拒收／過期、反證、版本／有效期、接續點 | 母集／producer 未核＝分析完整度無法判定；`card_status` 只有 partial／insufficient，**沒有「完整」**；反證覆蓋無分母 | 軸與方向已核；待核＝分母（證據母集與 producer）與「未讀」狀態；依賴 D2-G2／Digest schema HOLD 與權利核定；**不得先於它們宣稱可顯示完整度** |

- **待裁總聲明**：上表「待裁」欄各項＝具名未核項（不是整軸待裁、不推翻已核方向）；未經 GPT（一般設計）或本人（保留範圍）依原 Gate 裁示前，一律不得視為已定、不得據以實作或顯示。
- **VIX 需求身份（GPT c7500617473）**：需求身份已定＝1 個需求 ID、1 個來源 `Yahoo:^VIX`；MKT-1 的最新值是投影（projection），不是母集。總母集與資料權利仍為 NV，不得當作全母集已完成。
- 「取得完整度」高≠可用≠已授權；任何完整度數字旁不得暗示權利已核；逐來源權利值本版不顯示，不代表已放行。`ok`／`covered` 與權利核定無關。

## 3. 呈現與集中規則

- 目標位置：資料與設定頁為唯一全站總覽＋逐來源明細，進階診斷預設收合；各頁僅保留數值旁必要來源／日期／缺值與判讀限制及健康中心入口，不重複整張診斷牆，也不因集中刪必要證據。
- 本檔不改 Phase 1A 現況範圍（僅 market／rates）、不改任何現行程式、守衛或頁面；上表是未來實作批的契約輸入，不是已接線聲明。

### 3.1 設定頁①③版位文字線框草稿（GPT 已核一般版面；原正式掛載與資料門檻仍具名 HOLD；非施工授權）

> **性質**：草稿先行（附錄 A §-1.5.4）。只畫版位與缺值語意；**僅用變數占位表示已核計數關係，不填實際覆蓋數值、百分比、整體燈號；無合法獨立分母或零分母不得顯示比例**；狀態與缺值字樣沿 `shared/ui_semantics/rules.py`、不新增；計數句式（已取得／應有、缺、延遲 d 日）與卡標題、卡尾句為暫擬字樣，待 Copy Gate；拍板前 `ui_v3/pages/settings_health.py` 不寫任何呈現碼。依據＝§2 ①③、已在 main 的 `settings_health_completeness.py`／`settings_health_freshness.py`（隔離、未掛載）。②正確性、④OneBrain 分析完整度保留獨立軸名及無法判定的占位方向（清單／分母與 producer 未核；非正式 Copy、非掛載），本切片只細化①③內容，不以兩軸冒全站四軸完成。

```
資料與設定頁（現有：範圍說明 → 各類別覆蓋卡 → 逐來源明細 → 外觀 → 返回市場）
 在「各類別覆蓋卡」之後、「逐來源明細」之前，四軸各自獨立呈現：本草稿細化①③兩張卡，②④只保留未核占位，不合成總分：

┌ ① 取得完整度（標題字樣暫擬）───────────────┐
│ 八類固定順序，每類一列，符號＋文字（不只靠色彩）：  │
│  已評估、獨立需求母集已定且 n>0：已取得 a／應有 n 項（僅變數占位；未核公式／Copy 不施工；n 含權利未核項，不縮分母）；缺 m、   │
│    取數失敗 f、尚未設定 u、無法判定 d（依序沿規則表 `missing`／`fetch_failed`／`not_configured`／`undetermined`；缺 m 只對應 `missing`，不併 `no_row`）；證據欄位缺口  │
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
- **待裁（草稿不自定、不上畫面）**：`no_row`＝清單內無狀態列的獨立內部計數，現碼六項互斥加總為分母；不併入缺 m（missing），不冒來源缺值、成功或0；目前線框五項可見候選計數不宣稱能加總為分母，no_row正式畫面表達／計數呈現及公式映射依原Gate，未核不施工；`fetched_at_missing`／`delay_unreadable`／`negative_delay` 的字樣、顏色與燈號；①③兩卡標題、卡尾句與計數句式的正式用字；證據欄位缺口（`GAP_FIELDS`＝source／as_of／fetched_at）「算已取得、另列」為現碼行為、口徑待裁；新鮮度門檻（Q-05）與「延遲」或「距今」口徑。
- **設計推薦（一般版面由 GPT 核；原正式掛載與資料門檻仍具名 HOLD）**：四軸獨立卡，本切片細化①③，②④占位；全站完整逐項明細集中且可篩選，進階脫敏診斷預設收合（r06 §2／§3 已核方向，不重問）。仍屬本人保留的是超出已核範圍或新風險之版位、文案／介面及正式啟用；一般版面由 GPT 核，不是重新選擇已核四軸獨立與診斷收合方向。完整逐項明細不等同進階診斷，不以收合隱藏重要風險。
- **A-2 前置**：A-2（renderer 純函式＋fixture 單測）依既有授權＋獨立 QA 可施工；正式掛載、母集、門檻、權利維持原 Gate。

## 4. 私人持倉作完整度母集（客戶 `7479863480`；`DEC-2026-12-07-07`）

- **已核範圍**：僅用於基金基本資料、淨值、基金持股明細、配息資料四類「取得完整度」計算母集；限同一身分私人隔離 session。
- **禁止**：進公開 repo、`data_cache`／data 分支、URL、log、共用快取、跨案、OneBrain 母集或任何外送；不新增持久化或讀取／寫入授權；實際私人持倉／Sheets／NAS 讀取原 Gate／HOLD 不變。
- **語意**：未能合法取得或未定義清單＝無法判定；零分母不顯示 0／0、0%、100%；確證無持倉與未取得分開；母集不等於來源權利核准，不觸發取數、不解除 R2／R3／R4／`LIVE_ENABLED`。
- **L1 原始錯誤（GPT c7544606878 指定句）**：ui_v3 接入真實資料前，原始 L1 錯誤不得直接顯示、外送或入 Digest／公開 repo；沿既有寫出點遮蔽規則，非秘密私人識別、原站文字亦依適用安全／權利契約處理；未核可見內容使用已核原因碼或不輸出原文；不新增狀態、不改遮蔽函式或開閘。
- **仍待裁**：其餘 F5 計算口徑、去重、來源、門檻與權利；§2 各「待裁」項尚無核准，須依原 Gate 由 GPT（一般設計）或本人（保留範圍）裁定後才可落為正式契約。

## 5. 限制與未驗（NV）

- 六類應有項清單內容；`DOMAIN_ORDER`↔`INDICATOR_SPECS` 重疊與去重；各 fetcher 回傳是否含 `as_of`；舊 `ui/helpers/io/data_registry.py` lag 表逐項；Q-05 客戶裁示狀態以 BACKLOG／DECISIONS 現況為準；§2 內實作暫記碼（`no_row`、`fetched_at_missing`、`delay_unreadable`、`negative_delay`）本次未逐一對碼。
- 本檔未列任何覆蓋百分比或筆數。

## 附：F4／F5 候選對照（B1 依 repo 登記與已核證據；候選、待核；零取數；分級候選≠授權；無核門檻者一律「無法判定」，不補 0／正常）

**F4｜八類獨立需求 ID 候選**（身分鍵＝標的＋級別＋幣別＋頻率，觀測窗為身分鍵參數；多來源只是同一需求的來源候選；定義存在而無合法來源者列需求缺口，不縮分母；八類是分類非分母；對照 `docs/v2/49` §9）：

| 類 | 候選（頻率；必要欄） |
|---|---|
| market | `C-IDX-TAIEX`／`SPX`／`NDX`／`MSCIW`／`MSCIEM`（日；obs_date、value_num、source、fetched_at）、`C-VIX`（日；Yahoo 與 FRED VIXCLS 為同一需求之來源候選）；台股成交量／市場統計、EPS 預估與 implied 盈餘＝canonical 未定、來源缺口；合計 10 候選（SET-02） |
| rates | `C-UST10Y`、`C-UST2Y`、`C-T10Y2Y`（日；他頁自算＝D）、`C-HYOAS`（日）、`C-FEDFUNDS`（月，不與日頻併）；必要欄 obs_date、value_num、release_date（vintage）；5 候選 |
| fund | `C-FUND-ID`（識別＋級別）、`-NAME`、`-CCY`（來源自報，≠HLD-12 持有人自報）、`-INCEP`、`-DIVPOLICY`、基金／資產類型、投資區域、風險等級與風險指標欄、費用（經理／保管／總費用率／申贖各自獨立）、基準指數（EXP-02～10）；級別以 ISO 4217 幣別＋級別字尾為必要欄，來源無則缺口 |
| nav | `C-NAV-LATEST`（同基金同級別；併 HLD-10）、`C-NAV-HIST`（日；窗為參數；併 HLD-11）；報酬（含息還原 vs 原始淨值為不同口徑，不併）；回撤＝D；合法長期來源＝缺口（SITCA IN2106 頁面層級候選；SITCA 網站條款＝著作權保留、無開放授權，候選 tos_restricted（#1296 c7483063806 §1.10 G 補記）） |
| holdings | `C-FUND-HOLD`（前 N 大；月）、`C-FUND-ALLOC`（區域／產業／資產類別各一維）、持有人數（來源未找到＝缺口）；私人持倉（HLD-02～09、17）屬隔離私人層，不併公開母集；SITCA IN2629／IN2614＝頁面層級；網站條款＝著作權保留、無開放授權，候選 tos_restricted（c7483063806 §1.10） |
| dividend | `C-DIV-EVENT`（標的＋級別＋幣別）、`-PAYDATE`、`-RECDATE`、`C-DIV-OUTCOME`（確證無配息／未取得）、配息類型與本金類佔比；契約缺口：事件結構僅 {date, amount, yield_pct}，缺級別／幣別／事件類型（research §1.8）；SITCA IN2213；網站條款＝著作權保留、無開放授權，候選 tos_restricted（c7483063806 §1.10） |
| fx | `C-FX-SPOT[幣對]`（每幣對一需求；USD/TWD＝MKT-17 同 EXP-24／HLD-13）、`C-FX-HIST`（窗與頻率不同獨立）、`C-USDX`（DTWEXBGS）、`C-FX-DEX`（DEX* 備援）；官方源（臺銀、央行）主機不可達＝NV |
| macro_cycle | `C-NDC-LEAD`、`C-NDC-COIN`（月；現用 FinMind＝unknown（條款原文未讀＝NV；拒用登記稿見 #1296 權利帳補充 5））、CPIAUCSL、PPIACO、UNRATE、PAYEMS、CFNAI、ICSA（頻率不同不併）、M2SL、WALCL、RRPONTSYD、WTREGEN、NDC 對策信號、PMI、出口年增率、外資買賣超（皆「建議拆、待核」，與 49 MKT-22～25 一致）；OB 28 指標權重表是計分母集，不併 |

**F5｜來源發布週期／資料日／發布日／取得日／效期對照**（效期欄的 TTL 皆為快取，不是新鮮度門檻；`delay_days`＝取得日−資料日，為唯一已存在計算；既有頁級規則如舊 Preview 10 日、四種門檻 7／10／14／0.6 並存皆非 F5③，不升格）：

| 來源 | 週期 | 資料日 | 發布日 | 取得日／效期 |
|---|---|---|---|---|
| Yahoo chart（TAIEX／SPX／VIX／FX） | 交易日 | bar 時間戳（字面） | NV（無來源欄） | `fetched_at`；TTL 600s |
| FRED vintage（DGS10／2、T10Y2Y、FEDFUNDS、BAML 等） | 日／月（FEDFUNDS 月） | `date` | `realtime_start`→`release_date`（唯一有發布日之來源；真實回應未實測＝NV） | `fetched_at`；TTL 1800s |
| TWSE openapi／rwd（若採用；採用前須先過權利閘：TWSE 使用條款第 6 點＋AI 服務條款第 4 條第 1 項第 7 款限制自動化取用，rwd 高風險、OpenAPI 範圍 NV；見 #1296 權利帳補充 1–3） | 日／月／季（隨端點） | 回應內日期欄 | 無（`出表日期`≠公告日→無 PIT，research §1.4） | `fetched_at`；效期無；探測樣本 openapi 落後中位 1／最大 5 日（非門檻） |
| TWSE t187ap14／06_ci（財報） | 季 | 當季累積；季切換 11-02（觀察） | 無公告日 | — |
| NDC 景氣指標（現用 FinMind；NDC 31564 實為月刊檔案索引，非數值序列） | 月 | 月份 | NV | 效期 NV |
| 基金 NAV chain（moneydj／cnyes／tcb／sitca…） | NV（SITCA IN2106「每營業日」僅為候選說法，未核；不得硬套每日固定時點） | `nav_date` | NV | `fetched_at`；L2NAV 成功 900／失敗 300 秒、L1 日快取、chain 15 分（皆快取 TTL）；權利見 F4／附錄 A §1.10（SITCA 候選 tos_restricted，不推定可採用） |
| 配息（tcb／FundClear／鉅亨） | 事件制 | `ex_date` | NV | 效期 NV；SITCA IN2213 月度頁面候選；權利見 F4／附錄 A §1.10（SITCA 候選 tos_restricted，不推定可採用） |
| 月報持股（SITCA IN2629／MR2001） | 月 | 月底 | NV | 效期 NV；權利見 F4／附錄 A §1.10（SITCA 候選 tos_restricted，不推定可採用） |
| 匯率備援（open.er-api／frankfurter） | 日 | — | NV | 效期 NV（unknown） |
| NAV 專屬 producer | — | — | — | 無核准適用新鮮度判準（§2 ③）；NAV 發布日現況 NV、無已核 producer 與 F5③ 門檻。每日 NAV 回填原因碼互斥分列（契約候選，以 B1 #1638 為準）：純隔離 HOLD（`restricted_source_isolated`，明示 HOLD 非故障；與 `source_rights_unverified` 權利未核分立）／混合失敗／尚未公布（無法判定）／已齊全無新增／真取數失敗（`fetch_failed`）／寫入失敗 |

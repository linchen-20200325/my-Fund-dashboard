# P0 批 D：r06／F5／S0 取代前原文（逐字搬移；NOT CURRENT）

來源：各檔 @ `95ec88d8`（main＋#1418 head）。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行見原位；依據 `DEC-2026-12-07-12`。


<!-- BLOCK-BEGIN id=D23-R06-L23 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@95ec88d8 lines=23-23 sha256=a46855a1f54c56348160e2b5f97982c3c1e3f791a939e0f993c3edd91a58429b bytes=1062 -->
五頁市場／標的／持有／我的／資料與設定；桌機左導覽、核心圖表8欄＋重點4欄、頁底兩欄之後全寬單一 OneBrain 槽；手機上方五格、320px自然折行無橫捲、內容單欄。明亮預設、暗色與刷新偏好分列，兩案沿各自已核色票及安全限制，不強制同碼。每投資頁首屏摘要、核心圖表、詳細資料、頁底白話分析；資料與設定無投資AI。現行ID不因改名而遷移。標的同類比較按產業/可比商業模式（股票）或資產類型、級別、幣別、基準（基金）。市場/持有/我的的標的可跳標的頁；提醒跳對應分析，健康警示跳資料與設定明細。**V1.0 必達返回原頁保留原篩選條件；捲動位置非 V1.0 必達，有餘裕再做**。不把私人資料/帳號/交易放網址，導航、持久化仍依原 Gate。三層資訊：首屏摘要固定、完整明細按需展開、進階脫敏診斷預設收合；重要缺漏/風險不藏第三層。雙版/viewport/可及性及非色彩辨識依原驗收。
<!-- BLOCK-END id=D23-R06-L23 -->

<!-- BLOCK-BEGIN id=D23-R06-L27 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@95ec88d8 lines=27-27 sha256=9e6216a552019d439063a1598b236c7167c37e024bd9601a4862a0fde0a66609 bytes=787 -->
應有資料產品清單按各案下列分類；獨立需求母集與來源台帳、合法可用母集、實際取得、分析合格證據四者不可混用。逐項唯一識別（標的/級別/資料面向/觀測窗/頻率及必要欄），同需求多來源只計一次，來源健康分列。已定義但無合法來源仍列需求缺口，不因缺漏縮分母；不得因此觸發未核取數。未定母集/分母0不可計比例、不可顯示0/0或100%；真0須有證據。取得完整度=實際取得的必要項目/已定義的應有項目；ok缺來源/日期等證據者可列取得但另列證據缺漏及不可用，缺狀態列獨立揭露，非0或成功；可供分析項目數另列。既有未裁定VM數值口徑先維持，不以本目標越過公式/文案 Gate。
<!-- BLOCK-END id=D23-R06-L27 -->

<!-- BLOCK-BEGIN id=D23-R06-L28 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@95ec88d8 lines=28-28 sha256=5f517c25122532e0f9135389731323688f472232cc2de7d5bcafbec4e40473ab bytes=278 -->
正確性：身分唯一、日期、schema、單位、幣別、既有核准合理範圍與適用對帳；全部必要檢查通過才算通過，區分未通過/尚無法判定/不適用，結構通過不等同完整正確。權利逐源獨立，不入四軸、不推定已核。
<!-- BLOCK-END id=D23-R06-L28 -->

<!-- BLOCK-BEGIN id=D23-R06-L40 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@95ec88d8 lines=40-40 sha256=76cd9c6ef61fb97de5fdd94ad0ae4b1b0a575a8780e1c6c2ffc0137dd78cdc65 bytes=680 -->
每案唯一核心，資料層提供合法證據ledger→分域包（總經、市場、產業/資產、標的、持有、反方風險）→分批/快取/增量→統一跨域核對→各頁輸出；不自行上網/取數/寫資料或改規則。每投資頁白話：目前變化、為何、短中長展望、支持/反證、本人影響、替代與風險、下一步、重新評估時點及條件。摘要預設最多五項、每項1–2句（不覆寫原更嚴的適用文字契約），明細與證據可展開；每結論追溯ID、版本、日期/限制。跨頁同證據版本結論一致；不同時間窗/條件造成差異須說明，正式風控優先，不以AI覆寫。
<!-- BLOCK-END id=D23-R06-L40 -->

<!-- BLOCK-BEGIN id=D23-R06-L53 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@95ec88d8 lines=53-53 sha256=4f29398302755ca8744a1ed6dbe982e7988a0e0ebe65c8d387cda803ded60356 bytes=878 -->
歷史蒐集目標股票日行情5年以上、基金NAV5年或成立至今、總經10年以上、財報20季或合法可得範圍，非硬湊資料或新取數權利。正式規則必要的PIT/發布時點、樣本外與滾動驗證不得延後；保留原判斷及資料版本、不使用未來資料、不事後改寫。逐規則方向正確率、漏報/誤報、預警提前時間、報酬/回撤/成本/適用基準/跨景氣穩定性；未核金融門檻、績效標準及樣本量不自造。完整回測介面V1.1、進階V2.0。必要測試：缺漏/空狀態/權利fail-closed、UI Top-N不截證據、跨頁一致/篩選返回、新標的未點擊零AI呼叫、快取隔離/失效、累積變動、提醒遲滯/升級、帳務對帳與事件、兩主題/適用viewport/非色彩/真機NV、原非作者O/D/P/G及exact-head CI、main後驗、正式上線獨立驗收。
<!-- BLOCK-END id=D23-R06-L53 -->

<!-- BLOCK-BEGIN id=D23-F5-L1 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@95ec88d8 lines=1-1 sha256=42293db5df0606894701506dc3196a599bcc34583b33769314e726aa4ca4e9de bytes=132 -->
# New UI2 F5｜四軸資料健康契約 amendment｜2026-12-07｜已驗收（O c7471997647、G c7471998026；#1398 merge 4870d658）
<!-- BLOCK-END id=D23-F5-L1 -->

<!-- BLOCK-BEGIN id=D23-F5-L9 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@95ec88d8 lines=9-9 sha256=9cab880770fae0642052112ec13fe203c86a5c63d39b23b8d25d44d25c2b93d8 bytes=131 -->
1. 四軸各自獨立，**不加權、不合成**；**刻意無整體健康欄位**。取數成功≠可用≠已分析（r05）。
<!-- BLOCK-END id=D23-F5-L9 -->

<!-- BLOCK-BEGIN id=D23-F5-L26 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@95ec88d8 lines=26-26 sha256=a216527abd4ab13cb552a803ead1fba34166c444e8e04228e24744168bdc15bb bytes=61 -->
## 3. 呈現與集中規則（承 r05／D3 已核准目標）
<!-- BLOCK-END id=D23-F5-L26 -->

<!-- BLOCK-BEGIN id=D23-F5-L19 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@95ec88d8 lines=19-19 sha256=4745f9be8ccefda3f3c960e4742cd0a142b5175f1d90b487bfeb02de2b494605 bytes=1207 -->
| ① 取得完整度 | 分兩層：(a) 類別層＝既有八類；(b) 項目層＝每類「應有項」清單，以該類 L1／L2 已登記 domain／series 鍵為母集（market／rates 取 `DOMAIN_ORDER` 與 `INDICATOR_SPECS` 去重後；去重規則 NV）。分子＝`status==ok` 的項目數；「ok 但證據缺口」（`GAP_FIELDS`＝source／as_of／fetched_at）**另列**，現碼維持「算 ok、另列缺口」 | 無清單的類別，分母顯示「◇ 資料未備」，**不得寫成 0／0 或 100%**；`failed`／`not_configured`／`undetermined` 各自獨立，不合併成單一「未取得」 | ① 六類應有項清單內容；② 〔r06 §3 已定〕已定義但無合法來源仍列需求缺口、不縮分母、不因此觸發取數；③ 八類以外來源（Cboe／Stooq、FinMind 外資、新聞 RSS、AAII／DefiLlama）是否入分母；④〔r06 §3 已定〕ok 缺來源／日期等證據者可列取得但另列證據缺漏及不可用；⑤〔r06 §3 已定〕缺狀態列獨立揭露，非 0 亦非成功；VM 字樣與數值口徑先維持、仍依 Copy／公式 Gate（實作暫記 `no_row`）（2026-12-07 登記，O c7473234027／#1400；只登記待裁，不定義） |
<!-- BLOCK-END id=D23-F5-L19 -->

<!-- BLOCK-BEGIN id=D23-F5-L20 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@95ec88d8 lines=20-20 sha256=a2b453b1ff67aa2a2ef29b1d5dc9597deed3c5f9e828ea7589165bbc344dfe43 bytes=702 -->
| ② 正確性 | **整軸定義待裁**。本檔只登記「可作未來輸入的既有確定性檢查類別」（schema 驗證、單位／幣別欄位、雙演算法對帳、範圍表、單位陷阱），**不是定義、不設門檻**。NAV 證據快照 `checks` 屬 #1344 Draft／HOLD，**不得引為現行** | 該軸無資料時顯示「⬜ 無法判定」或「軸名＋待裁」，**不顯示成「◇ 資料未備」**（原因是軸尚未裁示，不是缺資料）；**不得以取數成功推定「已驗」** | 整軸定義（F5 amendment／公式級 Gate）；哪些既有檢查算正確性；合理範圍是否為正確性判定的一部分。資料權利屬另軸、不入此軸分子 |
<!-- BLOCK-END id=D23-F5-L20 -->

<!-- BLOCK-BEGIN id=D23-F5-L21 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@95ec88d8 lines=21-21 sha256=218ff235743e638121f7853661cef0b6a327e4b015fcad1d2eba70bca04b8afe bytes=1244 -->
| ③ 新鮮度 | 分母＝有 `as_of`（資料日）的 ok 列；無 `as_of` 者不判新鮮度。現行僅有 `services/v2_domain/freshness.py::delay_days`（取得日−資料日；**延遲，不是距今**），且現行**新鮮度判定**不讀現在時間（〔文字校正，O nit 2〕：`ui_v3/pages/chrome.py` 另有 `datetime.now` 僅用於顯示日期、非新鮮度判定） | 無 `as_of`＝「◇ 資料未備」；有 `as_of` 無門檻＝只顯示天數與「⬜ 門檻待裁示」，**不判新舊、不寫「正常」** | 新鮮度門檻整組（Q-05）待裁；主判準候選＝是否錯過下一應有正式發布（r06 §3，候選；不改現行 VM 的 `delay_days`，無週期／門檻不判新舊）；發布至取得延遲、距今、交易日與 TTL 分列顯示待核；既有數字（CLAUDE §2.4 三／七日、四五／七五日等）僅為**候選**，不得自動採用，亦不得與快取 TTL（`shared/ttls.py`）混用；實作暫記原因碼 `fetched_at_missing`／`delay_unreadable` 與異常 `negative_delay` 是否成立及字樣；已評估但無可判列（分母 0）如何呈現（不得 0／0、不得「0 項新鮮」）（2026-12-07 登記，O c7473327467／#1401；只登記待裁，不定義） |
<!-- BLOCK-END id=D23-F5-L21 -->

<!-- BLOCK-BEGIN id=D23-F5-L38 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@95ec88d8 lines=38-38 sha256=2bdf39568f9662308a901dd3c2b3f6d6f3d6a19f47baea8715a17453a83e4d52 bytes=232 -->
- **語意**：未能合法取得或未定義清單＝無法判定；零分母不顯示 0%／100%；確證無持倉與未取得分開；母集不等於來源權利核准，不觸發取數、不解除 R2／R3／R4／`LIVE_ENABLED`。
<!-- BLOCK-END id=D23-F5-L38 -->

<!-- BLOCK-BEGIN id=D23-S0-L1 source=docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md@95ec88d8 lines=1-1 sha256=f71f007a939a2418568bae848d2f9718a61cec2bc017cbfd9ff540146a23e07e bytes=172 -->
# New UI2 S0｜視覺／導航契約 amendment（D3 八項）｜2026-12-07｜已驗收（O c7471737062／c7471762965、G c7471731737／c7471763650；#1397 merge e6a1af64）
<!-- BLOCK-END id=D23-S0-L1 -->

<!-- BLOCK-BEGIN id=D23-S0-L46 source=docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md@95ec88d8 lines=46-46 sha256=bb682e66db40f4bb9f44d31f2df087a1b3d16e1ad9db0b14623d84e4392ee1a1 bytes=67 -->
## 全站四軸健康集中（r05 已核准目標，非已接線）
<!-- BLOCK-END id=D23-S0-L46 -->

<!-- BLOCK-BEGIN id=D23-S0-L48 source=docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md@95ec88d8 lines=48-48 sha256=224d0b09df73e755471cd76f8ce5f948e603602eab0227421e154196701c7e22 bytes=235 -->
r05 與客戶核准 `7471411671` 載明：全站四軸健康集中、完整明細、缺漏與診斷收合為**已核准目標，不削減**；各頁僅保留數值旁必要來源／日期／缺值與判讀限制及健康中心入口。
<!-- BLOCK-END id=D23-S0-L48 -->

<!-- BLOCK-BEGIN id=D23-S0-L50 source=docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md@95ec88d8 lines=50-50 sha256=c47c4baebad4bb1e104659bc15e605476f8d729a1bc675d3e950916d6c2bbbc1 bytes=187 -->
- **現況（FACT，依 r05）**：基金設定頁目前僅市場／利率兩類 Phase 1A，非全站；根因為較舊階段性限制與較新 F5 完整產品目標未完成 amendment。
<!-- BLOCK-END id=D23-S0-L50 -->

<!-- BLOCK-BEGIN id=D23-S0-L64 source=docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md@95ec88d8 lines=64-64 sha256=3d7688ef73ff8c65b8b40155abb475b2bba9b4b79d823aaf44e8b53aa8d559fc bytes=216 -->
- **已一致**：市場主圖 8 欄＋重點 4 欄、頁底兩欄之後全寬單一 OneBrain 槽與 #1410／#1411 一致；其餘投資頁（標的／持有）尚無此結構，屬 r06 §2 目標，不改 runtime。
<!-- BLOCK-END id=D23-S0-L64 -->

<!-- BLOCK-BEGIN id=D23-S0-L68 source=docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md@95ec88d8 lines=68-68 sha256=3e44f77edcdac83eb139f9ff67a4abffd832cb4dcd44fd28e43cb65a08e29c45 bytes=134 -->
- 歷史年限、摘要上限（最多五項）、同類比較口徑等仍為候選／待核，見 r06 §10；本檔不改其語意。
<!-- BLOCK-END id=D23-S0-L68 -->

<!-- BLOCK-BEGIN id=D24-BL0575 source=docs/BACKLOG.md@95ec88d8 lines=895-895 sha256=82826d591d2e39468a22b8d2de25bbe46cc48cb69dfbf702d0330cff53690f33 bytes=1303 -->
| BL-0575 | open（追蹤登記；登記不構成動工授權） | governance／產品定義 | 2026-12-07 | **r06 待查證清單索引（不複製全文）**：現行唯一產品目標＝CURRENT_TARGET r06（`docs/design/new_ui2_current_target_r06_2026_12_07.md`）；待查證項以其 §10 為準。章節對映：客戶所稱第 6.2 節（跨頁返回）→ r06 §2、第 4.2 節（新標的按需分析）→ r06 §6（客戶 [`7479211156`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7479211156)）。O [`7479316815`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7479316815) 另指 r06 §10 尚未列入、待 GPT 補入者：同類比較口徑與資料來源、歷史蒐集年限／可得性、摘要上限與 OneBrain 頁面輸出欄位集對映、提醒事件 ID／去重鍵／保存期間、快取同案／身分隔離的儲存位置與機制、「我的」各項與可見不可進現況的上線順序及 G1／Auth 邊界（GPT 未補入前僅此登記，不改語意）。 | r06；O [`7479316815`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7479316815) | 否（登記不擋任何既有工作） | 各項依原 Gate；不放行原 HOLD | 待 GPT 補入 r06 §10；C 唯一 writer | 否 |
<!-- BLOCK-END id=D24-BL0575 -->

<!-- BLOCK-BEGIN id=D24-BL0565 source=docs/BACKLOG.md@95ec88d8 lines=887-887 sha256=1a20d3aba5c4c271b03638151be1fc5ac1204bb4c08a01deea285c3a136269c1 bytes=1583 -->
| BL-0565 | open（結論登記；登記不構成動工授權） | governance（New UI2；F4 AI 總結／F6 OneBrain） | 2026-12-05 | **F4／F6 目前沒有合法實作切片**：C 唯讀盤點（main `b80cf655`）——🤖 三主題簡報畫面已隨 #1361 在 main，現為誠實「證據不足」空態（AI 未啟用、無假資料、無補 0）；`ai_off_briefs` 不能接到既有 bundle（它只收 `AdmittedCard` 序列，接了等於再 admit）；一行整潔化（`view_from_bundle` 改用 `briefs_for_all_lenses`）零產品價值，**總管2 不採用**。要有真簡報內容須先有可信、獲准的證據 producer，以及 Digest／Provider／Runtime／Phase 7（皆 HOLD）。 | #1296 [`7426896379`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7426896379)（C 盤點）、#1296 [`7426943538`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7426943538)（總管2 判定） | 是（F4／F6 實作） | 合法 producer 與其契約（Digest／D2-G2）通過 Gate；Provider／Runtime／Phase 7 各自具名授權；G 權利結論與 BL-0551 | 暫無；producer 與 HOLD 解除後再重算 READY 池 | 否（既有 HOLD 照舊）<br>**→ 2026-12-06 r05 取代式更新（上列一字未刪）**：F4／F6 併入「各投資頁頁級分析」與「我的」綜合決策區（不再是獨立 AI 總結頁）；原阻塞理由（須先有可信證據 producer 與 Digest／Provider／Runtime／Phase 7 各自具名授權）**仍有效**；重評實作切片屬 [A]（導航、Copy），尚未開始 |
<!-- BLOCK-END id=D24-BL0565 -->

<!-- BLOCK-BEGIN id=D24-BL0573 source=docs/BACKLOG.md@95ec88d8 lines=893-893 sha256=221cd38c2b8dbf517269d74f8e50d05792287dd9fead025e0c9a0de344173203 bytes=2609 -->
| BL-0573 | open（追蹤登記；登記不構成動工授權） | governance／產品定義 | 2026-12-06 | **F1–F7、M1–M3 編號與 r05 歸屬（原僅存於 #1296；本列為 repo 內單一指標，不是新規則）**：定義原文＝r03 [`7216130499`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7216130499)（M1 可操作預覽 P0／M2 首筆合法真 NAV P0／M3 正式五頁＋單核心＋接線部署 P1）、r04 [`7248782736`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7248782736) §2、r110 `7235681602`、r127 `7248588699`；r05 沿用編號並**取代頁歸屬**（P R05-MAP-1 #16）：**F1** 市場（總經、大盤、產業／資產類別；10 燈雷達／今日關鍵異常；F1-S3 Q1 仍有效；F1 各燈來源權利一律未評估（G 台帳 [`7431824642`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7431824642)），沿 S1 側車標示，不因頁歸屬改變而放行）；**F2** 我的資產→拆為「持有」（持有基金異動卡、配置穿透、重疊、What-If）與「我的」（候選池、條件提醒、綜合決策）（持倉資料〔NAS／Sheets／private holdings〕與實際通知〔LINE 等〕沿原 HOLD／S4 登記；歸屬頁改變不改權利狀態）；**F3** 找基金→「標的」（個股／基金查詢、精選、同類比較）；**F4／F6** AI 投資總結→各投資頁頁級分析＋「我的」綜合決策（見 BL-0565）；**F5** 設定→「資料與設定」全站四軸資料健康中心（見 BL-0540）；**F7** 既有獨立 Gate（390／1280、缺值／過期／撤回／衝突／重啟／兩 session、AI-off、去重與證據來源；實際 Cloud 才是交付）。**r05 完成定義更新**：現行狀態、收件與驗收實證未具不得標完成；整理及適用契約驗收達成後直接恢復產品交付優先（AI2 依具名合法差額五線動態平行、單 writer）；先合法真資料與健康、可操作 UI／確定性運算，再 OneBrain 完整覆蓋與滾動前瞻，最後一次整體驗收。**保全未結義務**：F1–F7、M1–M3（基金）在途義務、原 Gate、資料權利、私人資料隔離、AI-off、不增費用不變。 | r05 `7454800534`；r04；r03；P `7455120848`；G [`7455098127`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7455098127) | 否（登記不擋任何既有工作） | 各 F／M 具名切片依原 Gate；導航／視覺／Copy／公式／權利屬 [A] | 由 AI2 依具名合法差額排序；C 為唯一文件 writer | 否 |
<!-- BLOCK-END id=D24-BL0573 -->

<!-- BLOCK-BEGIN id=D24-HO10 source=docs/HANDOFF.md@95ec88d8 lines=10-10 sha256=9bcfd8f9d0aa8625da31908e5aa075c62a0d929869f0dfd713041745ee99e9f7 bytes=1506 -->
> - **已完成**：見 §1 與 `docs/BACKLOG.md` 檔尾索引；近期新增 B1-1（#1221，merge `7893eabf`）、B1-2／B1-3（#1222，merge `195de856`），範圍見 §3「GATE」列。**未完成**：BL-0545 等合法輸入（§2）；其餘待決項見 §3。 **2026-11-21 補（登記，不新增授權；導航快照，須重查 GitHub）**：本批 8 支已合併 PR——#1309 `c5c54c3b`（🌍 標題錨點 Tab 17→10，Preview-only）、#1308 `4f7dc4b6`（⚙️／🔍 就緒度矩陣，docs-only 設計文件）、#1311 `4b1329a0`／#1312 `c3698a53`（單碼入口對照與不觸發真實三源，離線測試）、#1307 `8eecf313`／#1310 `0b9ea2ba`／#1313 `8a77c452`（資產離線反控制、Complete Evidence 不變性、配息不得誤推；測試）、#1314 `41647fdb`（市場來源分離負控＋`LOCAL_PREVIEW_VERIFIED`，合成 fixture）；main 觀測基準 `41647fdb`。**不得升格**：docs-only／測試合併 ≠ 已核准／已掛載／驗收完成；C-13 **未修**（known-gap／strict xfail）；Cloud／真機 NOT VERIFIED；#1309–#1314 的 main push CI 未逐一讀取，不得當 PASS。**仍 HOLD**：雙線色票、⚙️ 分階段、💼 掛載 Q1、D2 S7 四項客戶 Gate；BL-0545（BLOCKED）／BL-0527／D2 Gate 不變。**待確認**：OneBrain 邊界回歸測試在本機 held 分支 `held/onebrain-regression-8a61cbef`（未推送），授權邊界待確認、未納入。殘留 Nit 清單與逐 PR 細目見 `docs/BACKLOG.md` 檔尾 2026-11-21 索引。
<!-- BLOCK-END id=D24-HO10 -->

<!-- BLOCK-BEGIN id=D24-HO11 source=docs/HANDOFF.md@95ec88d8 lines=11-11 sha256=4f7c4e88ae7a5d4c9701b26d48f0f63d246f49660f6174907e03f005b9fdee13 bytes=1997 -->
> - **Decision Gate**：§3 各列所列 Gate 未裁示者待客戶裁示（BL-0545 待外部輸入；D8 客戶已裁維持關閉；BL-0530 research-only），登記不構成動工授權。另依客戶本批授權單（未另立 DEC，repo 內無逐字存檔）：BL-0538 不延伸授權修改 `CLAUDE.md`；本批只核准 B1；B2、B3、`CLAUDE.md` 封存或瘦身、Digest、OneBrain、Phase 7、FX Gate 均未授權、不得擅自開始（見 §3「GATE」列）。**Stop Gate**：BL-0545 為外部輸入驅動（使用者暫不提供輸入）；遇上位明文衝突即停止、不擅改；本檔未登記其他進行中的 Stop Gate（以即時 GitHub 與 BACKLOG 為準）。 **BL-0549 六項已由 `DEC-2026-11-13-05`（要點轉述）裁示**：(i)(iv)(v)(vi)＝採 A／維持現狀；(iii)＝不授權測試、本 session 唯讀確認為 `auto`，其餘 NOT VERIFIED；~~(ii)＝有條件授權，**`.claude/settings.json` 施工尚未發生**（另案獨立 PR）。~~ → 已被下句取代。**Batch 3 結論維持原樣**：Agent 定義已完成但有限度、A/B 無節省證據、零記憶驗收 FAIL，不得宣稱六項品質補強全部完成。~~`.claude/settings.json` deny 已進入獨立 PR 施工，尚未 merge~~ → ~~現況：settings.json deny 已進入獨立 PR #1234（Draft→待 CI／QA），尚未 merge~~ → 已被取代：(ii) 已由 #1234 合併（`df099db7`）；仍須 main CI 後驗；效力邊界如下：`.claude/settings.json` 僅 `permissions.deny` 8 條 Read 規則，只降低 Claude 檔案工具誤讀風險，不宣稱完整資安隔離（Bash `grep -r` 與 python `open` 可繞過）；Project／多 repo cloud session 官方文件載明不套用，本專案實際生效 NOT VERIFIED；`~/.streamlit` 規則效果 NOT VERIFIED；可能過擋 `.env.example`（現 repo 無此檔）（evidence：`docs/evidence/quality_batch3_settings_deny_2026_11_13.md`）。BL-0545 仍是唯一全域 NEXT。本段為單組作者同步，尚待非作者獨立 QA。
<!-- BLOCK-END id=D24-HO11 -->

<!-- BLOCK-BEGIN id=D25-S0-L53 source=docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md@9be9d102 lines=53-53 sha256=e949914ea2b30c30b9da9d190adfaacbc51be7fb9a4dea730c592f23e8f2410c bytes=226 -->
## D1–D5 暗色切換與刷新後偏好記憶（客戶核准 [`7477770308`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7477770308)；`DEC-2026-12-07-05`；非已施工／驗收／上線）
<!-- BLOCK-END id=D25-S0-L53 -->

<!-- BLOCK-BEGIN id=D26-HO10-MAIN source=docs/HANDOFF.md@041536b9 lines=10-10 sha256=9bcfd8f9d0aa8625da31908e5aa075c62a0d929869f0dfd713041745ee99e9f7 bytes=1506 -->
> - **已完成**：見 §1 與 `docs/BACKLOG.md` 檔尾索引；近期新增 B1-1（#1221，merge `7893eabf`）、B1-2／B1-3（#1222，merge `195de856`），範圍見 §3「GATE」列。**未完成**：BL-0545 等合法輸入（§2）；其餘待決項見 §3。 **2026-11-21 補（登記，不新增授權；導航快照，須重查 GitHub）**：本批 8 支已合併 PR——#1309 `c5c54c3b`（🌍 標題錨點 Tab 17→10，Preview-only）、#1308 `4f7dc4b6`（⚙️／🔍 就緒度矩陣，docs-only 設計文件）、#1311 `4b1329a0`／#1312 `c3698a53`（單碼入口對照與不觸發真實三源，離線測試）、#1307 `8eecf313`／#1310 `0b9ea2ba`／#1313 `8a77c452`（資產離線反控制、Complete Evidence 不變性、配息不得誤推；測試）、#1314 `41647fdb`（市場來源分離負控＋`LOCAL_PREVIEW_VERIFIED`，合成 fixture）；main 觀測基準 `41647fdb`。**不得升格**：docs-only／測試合併 ≠ 已核准／已掛載／驗收完成；C-13 **未修**（known-gap／strict xfail）；Cloud／真機 NOT VERIFIED；#1309–#1314 的 main push CI 未逐一讀取，不得當 PASS。**仍 HOLD**：雙線色票、⚙️ 分階段、💼 掛載 Q1、D2 S7 四項客戶 Gate；BL-0545（BLOCKED）／BL-0527／D2 Gate 不變。**待確認**：OneBrain 邊界回歸測試在本機 held 分支 `held/onebrain-regression-8a61cbef`（未推送），授權邊界待確認、未納入。殘留 Nit 清單與逐 PR 細目見 `docs/BACKLOG.md` 檔尾 2026-11-21 索引。
<!-- BLOCK-END id=D26-HO10-MAIN -->

<!-- BLOCK-BEGIN id=D26-HO11-MAIN source=docs/HANDOFF.md@041536b9 lines=11-11 sha256=4e8192092c4e6914ce4b771c01cadd122b472572b454c2c96133832033866c36 bytes=2048 -->
> - **Decision Gate**：§3 各列所列 Gate 未裁示者待客戶裁示（BL-0545 待外部輸入；D8 客戶已裁維持關閉；BL-0530 research-only），登記不構成動工授權。另依客戶本批授權單（未另立 DEC，repo 內無逐字存檔）：BL-0538 不延伸授權修改 `CLAUDE.md`；本批只核准 B1；B2、B3、`CLAUDE.md` 封存或瘦身、Digest、OneBrain、Phase 7、FX Gate 均未授權、不得擅自開始（見 §3「GATE」列）。**Stop Gate**：BL-0545 為外部輸入驅動（使用者暫不提供輸入）；遇上位明文衝突即停止、不擅改；本檔未登記其他進行中的 Stop Gate（以即時 GitHub 與 BACKLOG 為準）。 **BL-0549 六項已由 `DEC-2026-11-13-05`（要點轉述）裁示**：(i)(iv)(v)(vi)＝採 A／維持現狀；(iii)＝不授權測試、本 session 唯讀確認為 `auto`，其餘 NOT VERIFIED；~~(ii)＝有條件授權，**`.claude/settings.json` 施工尚未發生**（另案獨立 PR）。~~ → 已被下句取代。**Batch 3 結論維持原樣**：Agent 定義已完成但有限度、A/B 無節省證據、零記憶驗收 FAIL，不得宣稱六項品質補強全部完成。~~`.claude/settings.json` deny 已進入獨立 PR 施工，尚未 merge~~ → ~~現況：settings.json deny 已進入獨立 PR #1234（Draft→待 CI／QA），尚未 merge~~ → 已被取代：(ii) 已由 #1234 合併（`df099db7`）；仍須 main CI 後驗；效力邊界如下：`.claude/settings.json` 僅 `permissions.deny` 8 條 Read 規則，只降低 Claude 檔案工具誤讀風險，不宣稱完整資安隔離（Bash `grep -r` 與 python `open` 可繞過）；Project／多 repo cloud session 官方文件載明不套用，本專案實際生效 NOT VERIFIED；`~/.streamlit` 規則效果 NOT VERIFIED；可能過擋 `.env.example`（現 repo 無此檔）（evidence：`docs/evidence/quality_batch3_settings_deny_2026_11_13.md`）。BL-0545 只是該具名任務的區域 blocker，不使其他已授權工作停工。本段為單組作者同步，尚待非作者獨立 QA。
<!-- BLOCK-END id=D26-HO11-MAIN -->

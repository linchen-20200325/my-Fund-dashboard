# 2026-12-07 P0 批 H 被取代舊文（逐字搬移；NOT CURRENT）

<!-- BLOCK-BEGIN id=H1-PR-L132 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=132-132 sha256=5f017c3975f2031aab96242c1ab93b73e5c559bc29703299f3c5705990371626 bytes=1474 -->
**Supersession hygiene（客戶 2026-11-03 Latest-Rule-Only 指示改寫；`DEC-2026-11-03-08`；總管讀法，待客戶確認，BL-0538）**：(1) 現行區只留 CURRENT 規則；被取代的舊句**逐字搬到** `docs/evidence/history/`（檔頭標 NOT CURRENT／Historical evidence only），原位置只留 `superseded: <DEC-ID>` 指標；(2) 搬出必須無遺失：每段記 sha256 與基準 commit，由 `tests/test_canonical_rule_consistency.py` 機械比對（基準 commit `82ba783f` 若因 squash 而不可得，逐位元組比對會 skip、僅剩 sha256 自洽檢查；因此本專案合併一律用一般 merge commit、保留 SHA）；(3) 現行入口（本表、`docs/HANDOFF.md` 等）只指向最新有效條文；(4) 不允許兩個看似同時有效的版本並存（第一階段範圍；其餘舊劃線句見 BL-0541）；(5) 不新增第五份治理 SSOT（索引不是 SSOT，見 0.4 現行規則索引）；(6) 不適用本改寫：`docs/DECISIONS.md`（追加式，以 supersedes／superseded-by 欄查）、`docs/evidence/decisions/*`（客戶裁示逐字存檔，不改）、凍結文件（`docs/v2/CONSTITUTION.md`、57、44 等，只能走合法 amendment）、`CLAUDE.md`／`PROCESS.md`／`EXCEPTIONS.md`（位階在本檔之上，本批不動）、Git 歷史（不改寫）。（舊 (1)(2)「舊內容保留、就地標示」原文逐字見 history 區塊 P2；本檔其餘章節內尚存的劃線舊句屬第二階段，登記 BL-0541。）
<!-- BLOCK-END id=H1-PR-L132 -->

<!-- BLOCK-BEGIN id=H1-PR-L170 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=170-170 sha256=1a0dab554c8d7f1a479614183687ba2a0718a35c895df122c59dc0e64c1ada12 bytes=235 -->
**既有錨點**：`CLAUDE.md` §-2.A 第 6 款（約 :345）、第 7 款（約 :352）；交接本第 7 節〈開 PR 後必做：讀回線上那一份再掃〉（約 :4232 起）；`PROCESS.md` §1「防幻覺機制」（約 :70）。
<!-- BLOCK-END id=H1-PR-L170 -->

<!-- BLOCK-BEGIN id=H1-PR-L192 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=192-192 sha256=d0c46cae92e5c1cbdbe4840e452d92907936e301953931bca7d1c51ce778a852 bytes=258 -->
> **位階**：本條受 `CLAUDE.md` `§-2`＋`§-1.5`＋`§-1` 管轄（第 0.1 節），不凌駕 `CLAUDE.md`、`PROCESS.md`、`EXCEPTIONS.md`、子法 1（併讀 57）與凍結 SSOT 的任何一條；與它們牴觸時以它們為準並登記第 14 節。
<!-- BLOCK-END id=H1-PR-L192 -->

<!-- BLOCK-BEGIN id=H1-PR-L205 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=205-205 sha256=ad2d4cfd1a32d79f95711e7b09c4597b1af97e81ddca67ddbd3d20c9258ebc4a bytes=1008 -->
- **舊六類（`DEC-2026-10-16-04`）的去處**（文件組判讀，可被客戶推翻；未經第二組驗證）：完整 milestone／batch 完成 → ①；真正 blocker → ②；客戶裁示 → ③；GitHub 實況重大不一致 → ②（高風險異常）；無法安全自行修復的錯誤 → ②（blocker）；需要客戶手動切換 model 或 Effort → ④；需要客戶手動切換 mode（模式），以及其他只有客戶做得到、做完才能繼續的操作（`PROCESS.md` 開頭三分法「請客戶操作」，例：手動 Reboot app）→ ③（讀作「必須由客戶裁示或操作才能繼續」；該類操作若只是附帶提醒、不擋工作，例如 `/compact` 提醒，~~則併入 ① 那一則，不另外出聲~~〔→ 2026-12-06：①（完整階段完成通知）在客戶聊天已由 3.3 CURRENT 取代，本句改依 3.3 CURRENT（完成證據寫 PR／SSOT，不在聊天出聲）；原字保留供追溯。〕）。依此對照，六類每一類都有落點。
<!-- BLOCK-END id=H1-PR-L205 -->

<!-- BLOCK-BEGIN id=H1-PR-L215 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=215-215 sha256=28b105b68f8e4f2380045c4c3429536eae1e926d23ee83d5641c6aaca7c656f7 bytes=1074 -->
- harness 或系統的自動回饋，本身不構成回報理由。包括 stop hook 提示未追蹤檔或要求 commit／push、「使用者一段時間沒收到訊息」的提醒、背景任務完成通知、PR 的 CI 或 subscription 事件。照事件做該做的事，例如各 check-run（現行 4 job：Fast／Schema 為阻擋；Slow／Visual 為 `continue-on-error`，GitHub 仍可能顯示 clean，須逐條看 `conclusion`、紅燈照樣處置，不放寬；以 `pr-check.yml` 實際為準）的 `conclusion` 皆 success、且 `CLAUDE.md` §-2.A 第 6 款 (a)～(d) 都滿足時才 merge；此外不另對客戶出聲。但事件內容若命中第 1 點 ②／③／④，例如 CI 紅燈且無法安全自修、`PROCESS.md` §5 停機門檻、GitHub 實況重大不一致，照該款立即回報；本條只說明「事件到達」這件事本身不是回報理由。（2026-10-17 增補；決策者：AI 總管，依客戶 2026-10-17 治理整理指示；總管讀法，可被客戶推翻；只把既有第 2 點的射程寫明白，沒有新增出聲情形。）
<!-- BLOCK-END id=H1-PR-L215 -->

<!-- BLOCK-BEGIN id=H1-PR-L221 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=221-221 sha256=e58775b316bfa56b4c0ff242c036108079d8b7c5868788e9ca5306f5ea22b3a7 bytes=384 -->
- 同一報錯連續重試 2 次未果（`PROCESS.md` §5 停機門檻；**停機範圍唯一定義**：停該任務／該線並上報 AI2，其他線繼續，局部阻塞不得擴大為全案停止）、同檔回修超過 2 輪（第 4 節客觀停手門檻）、GitHub 實況與交接紀錄重大不一致、發現資料可能被寫壞 → ②，立即回報，不等階段結束。
<!-- BLOCK-END id=H1-PR-L221 -->

<!-- BLOCK-BEGIN id=H1-PR-L236 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=236-236 sha256=c8c05bafaa6480795fc678dbcba53250349abdea5c432a8597f028b01d2b907e bytes=239 -->
- **`PROCESS.md` §5 停機門檻**（同一報錯連 2 次即停該任務／該線，範圍見第 3 節「同一報錯連續重試 2 次未果」條；由 AI2 具名安排他組驗證）：相容，屬 ②。停機求救照舊要回報。
<!-- BLOCK-END id=H1-PR-L236 -->

<!-- BLOCK-BEGIN id=H1-PR-L237 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=237-237 sha256=09733e178edd0329bfff0c6e8d3e4921ca44eff0b0073eb7caedd063236166bc bytes=287 -->
- **`PROCESS.md` §1（`/compact` 提醒歸入 milestone）、§4（合併後驗證）、§7（中斷問客戶的情形、交付報告內容）**：相容。`/compact` 提醒不對客戶出聲（依 3.3 CURRENT）；§7 的中斷情形屬 ③；交付報告內容寫進 PR description。
<!-- BLOCK-END id=H1-PR-L237 -->

<!-- BLOCK-BEGIN id=H1-PR-L238 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=238-238 sha256=6aeb6a97fb5e5034621742d772ecd1f0cee7099e747cf8667a8b110dedbc702a bytes=105 -->
- **`EXCEPTIONS.md`**：無交集（該檔是分層例外與待判定登記簿，沒有回報條款）。
<!-- BLOCK-END id=H1-PR-L238 -->

<!-- BLOCK-BEGIN id=H1-PR-L255 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=255-255 sha256=a5af9c273a1a5b52ad20f390b52871a12b982378adecef900d96d2c0ee73534b bytes=233 -->
> **位階**：同 3.1（受 `CLAUDE.md` `§-2`＋`§-1.5`＋`§-1` 管轄，第 0.1 節；不凌駕 `CLAUDE.md`、`PROCESS.md`、`EXCEPTIONS.md`、子法 1 與凍結 SSOT 的任何一條）。本節未改動 `CLAUDE.md` 一個字。
<!-- BLOCK-END id=H1-PR-L255 -->

<!-- BLOCK-BEGIN id=H1-PR-L298 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=298-298 sha256=a5af9c273a1a5b52ad20f390b52871a12b982378adecef900d96d2c0ee73534b bytes=233 -->
> **位階**：同 3.1（受 `CLAUDE.md` `§-2`＋`§-1.5`＋`§-1` 管轄，第 0.1 節；不凌駕 `CLAUDE.md`、`PROCESS.md`、`EXCEPTIONS.md`、子法 1 與凍結 SSOT 的任何一條）。本節未改動 `CLAUDE.md` 一個字。
<!-- BLOCK-END id=H1-PR-L298 -->

<!-- BLOCK-BEGIN id=H1-PR-L352 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=352-352 sha256=759a335694f55021af79a6356b7e6a8bc3cad1ba6a701a71966bff8d5c97a20b bytes=344 -->
- 同檔回修超過 2 輪 → 停手（停止盲修），向 AI2 回存「問題 ID／已修 N 輪／卡在 X」，由 AI2 具名安排診斷或他組驗證；僅真需客戶本人決策或操作才上拋（2026-12-05 取代原「停手問客戶、請客戶決定」；客戶 c7439062930；與 `PROCESS.md` §5 對齊，2 輪門檻保留）。
<!-- BLOCK-END id=H1-PR-L352 -->

<!-- BLOCK-BEGIN id=H1-PR-L360 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=360-360 sha256=a2a66f891a636ab399be1eda5407e80d89f54a0815a9387f3f6a22ae28dc178b bytes=8791 -->
📌 **自主裁決（本節唯一權威入口；GOV-NOTE-1；即他處指標所稱「第 4 節末『2026-12-05 補註』」；2026-12-07 取代式整合；總管讀法，可被客戶推翻；登記 `DEC-2026-12-05-01`、`DEC-2026-12-07-04`）**：依據客戶常設自主授權 #1296 [`7416317693`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7416317693)、[`7430840348`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7430840348)、[`7431817777`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7431817777)「落地」段（均為 #1296 留言原文；客戶原話以該三則所載為準，本檔未親見對話本身）及 [`7477618770`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7477618770)（雙案有限自主裁決；客戶原文逐字見 (7)）。（1）**自主裁決範圍**：原核准藍圖／契約內、可逆、且不改金融語意、門檻、資料權利或已核准強制視覺的呈現與工程細節，不含本節十項 Stop 所列之產品意義方案（技術映射、缺值／狀態呈現、既有 UI 細節、架構／介面、工程優先序、施工／測試／驗收方案），由 Claude 總管 AI2 核完整適用原件與最新版本後自主裁決、具名派工、驗收並回存讀回；不需 GPT 或客戶再批一般事項（閉環解阻責任、不重複上拋、客戶非傳話員，見 [`7439062930`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7439062930)；登記 `DEC-2026-12-05-04`）。（2）**與 `CLAUDE.md` §-1 的關係**：上列客戶常設自主授權視為 §-1 所稱「明確指派」之藍圖內工作；§-1 擋的仍是**無任何授權的自己找事**，不擋原授權內的接續施工。（3）**GPT 保留**：重大藍圖、跨域契約、重大方向及超工程授權之問題。（4）**具名 Gate 一字不降**：UI 草稿先行（`CLAUDE.md` §-1.5.4）、`CLAUDE.md` §7 第 4 點（客戶要的那個數字的**定義**）、Model／Effort Change Gate（第 5.1 節）、本節十項 Stop、Auto-Ship 邊界（`PROCESS.md` §4）、資料權利／Auth／Provider／PIT／金融語意／安全／隱私／正式部署、非作者 QA、merge；**範圍（scope）超出原核准藍圖／契約或要擴大時，仍依 `CLAUDE.md` §8.4 步驟 4、§-1.5.1b 裁決二、`PROCESS.md` §6／§7 (e) 送客戶定範圍並附總管推薦方案；本補註只涵蓋原契約內為完成已核准項所需的可逆技術拆分與優先序**；費用／外寄、Secrets、Git 歷史改寫與不可替代本人權限者仍請客戶。（5）**先查答覆再問**：請示前先沿問題 ID 與別名定點查 #1296 最新有效裁示，已答且適用者直接接續；舊 GPT_NEEDED／CUSTOMER_NEEDED 標籤僅供定位，不是現行授權。（6）本入口**不新增授權、不取代任何具名 Gate、不改任何既有 DEC**；他處（`CLAUDE.md` §-1、§8.4 步驟 4、§-1.5.1b 裁決二；`PROCESS.md` 檔頭、§6、§7 (e)；本檔第 6.1.3 節第 4 點、第 16 節第 8 點）僅引用本入口，不另立自主裁決正文。本入口為治理文件變更，須非作者獨立稽核。（7）**純安全守衛補強常設有限授權**（客戶 [`7477618770`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7477618770)；客戶逐字：「核准股票 A 方案，並核准雙案有限自主裁決授權：經獨立核證的純安全守衛補強可由總管自主處理，保留原安全、權利、平台限制及驗收 Gate。以取代式更新現行權限規則，不增加重複條文。」）。**範圍**：原已核准安全契約內，僅恢復或單調增強既有安全檢查、補漏檢負控、增加覆蓋率的最小可逆測試／守衛差額，由 AI2 自主裁決、具名派工，無需每次再請 GPT 或客戶批准；本授權只取代現行權限規則中「純安全守衛補強仍逐次請示」的讀法，不取消其他保留裁示、不放行任何既有平台 HOLD。**前置**：須有非作者實證原缺口及修正方向，不得以作者自評代獨立核證。**保留**：原禁止項、斷言強度、fail-closed 及安全邊界全部保留。**驗收**：逐項 old→new、原失敗／新通過與負控／變異、原保護案例不退化、O＋D 等原要求的獨立驗收、適用權利審查、exact-head CI 與 main 後驗；未完成不得合併；main 後驗於合併後完成，完成前不得報完成。**不擴張**到：修改產品安全政策／認證授權／資料存取範圍／金融語意／權利或正式門檻；移除、弱化或跳過守衛；增加豁免／白名單；變更 CI 流程或權限設定；凍結受保護原文／契約；部署或不可逆操作；具名原保留 Gate 若不是純補強仍照原程序。**停止條件**：等價性不確定、有新增漏檢／放行、原具名限制與本授權衝突或平台拒絕，停受影響項由原 Gate 處置；不得改權限、換工具／角色／分支或重試繞拒絕；本人平台操作不代核。**範圍外**：D1～D5（暗色切換、具名色票、新控制項、刷新後偏好記憶對 G2 的部分取代）已由客戶 [`7477770308`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7477770308) 另案核准，不屬本授權範圍，其施工依該核准及原安全、權利、驗收 Gate；#1389／#1344 原 HOLD 不動。基金僅適用本常設有限授權，不把股票 FIX1 當基金改碼授權或新任務。（8）**A1–A8 限定常設授權與前置解阻**（客戶 [`7480646034`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7480646034)，2026-12-07，逐字：「核准 A1～A8，保留原安全、金融、權利、平台及驗收 Gate，採取代式更新」；與歷史 Gate-D 同名 A1–A8 無關，以日期與本裁示 ID 消歧）。目的＝減少已核事項重複請示、合法產品解阻與 Token 消耗，**非全面放行**。**A1 UI 版面**：依已核正式藍圖 R7／r06 施工，已核相同設計不重問；原具名草稿、凍結契約、平台與實測 Gate 保留，未核新增動線／布局不自動放行。**A2 OneBrain 位置**：四投資頁統一頁底全寬唯一槽（8:4 適用時位於兩欄後），取代舊位置規格；設定頁無投資 AI；靜態槽不等於 AI 接線。**A3 UI 文案**：核准已審查的四軸、空狀態、返回與跳轉文案，依各案具名已審原稿及 GPT 差額逐列映射；未審新文案不在範圍；保留機器語意、非作者複核與其他原 Gate。**A4 舊版取數引擎**：合法重用既有程式與已授權資料，不擴來源／用途／權利／頻率／呼叫者，不繞平台拒絕、不重啟真取數 HOLD。**A5 長期阻塞**：主動查合法替代、最小差額與恢復條件，不被動等待、不重試拒絕、不重做已驗證工作；原 owner 續行可獨立切片。**A6 Token**：自主優化讀取、合規既有快取、增量分析及交接，保全版本指紋／游標／有效規則／證據／未結義務；不新增未核持久化或外送。**A7 跨案共用**：非私性技術、測試方法、設計經驗；不跨案套用資料權利、帳號、私人資料、色票或具名授權，不新增共享儲存／服務。**A8 OneBrain 與提醒**：以合成資料及合法已授權歷史資料離線研究、校準、驗證；不接真 caller、不將候選公式／門檻／研究輸出升格正式買賣、風控或配置訊號，不開新付費或真通知／交易／帳務寫入。**六項前置解阻（GPT 安排，非新增放行；依原 owner 分工，不另建專項）**：免費資料來源與取數解阻研究（B／D／G：官方／免費替代、授權、欄位／頻率／歷史／PIT／缺漏／對帳，區分可研究與可正式使用）；金融候選公式與買賣／風控／配置門檻僅離線回測（B／D／O：含樣本外、時間序、成本、偏差、缺資料、反證與失效條件，無證不造數）；平台拒絕僅研究合規替代（AI2／G／D：不重試拒絕、不改權限）；私人資料以合成資料驗證最小權限、隔離、清除、防外送、防 log 與負控（G／D，真讀寫仍 HOLD）；真交易維持禁止未授權操作，僅研究唯讀決策提示、離線模擬與人工確認（B／G／D，無下單接線）；費用以免費或既有合法資源優先（AI2／G，不購買／註冊付費／升級）。研究與合成測試不是真實可用或上線證明。原安全、金融、權利、平台、驗收 Gate 及未解除 HOLD 照舊；O／D／P／G 依責任、最新 head CI、main 後驗不變；不新增排程／WAKE；登記 `DEC-2026-12-07-06`。
<!-- BLOCK-END id=H1-PR-L360 -->

<!-- BLOCK-BEGIN id=H1-PR-L474 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=474-474 sha256=0be687d05a5739680e450e9331619592b3d0005ac1b174e0e29e889d1ed1cf73 bytes=203 -->
- **`CLAUDE.md` §-2、§-1、`PROCESS.md` §5／§7、`EXCEPTIONS.md`**：本組未發現牴觸（未經第二組驗證）。`PROCESS.md` §5 停機門檻是 blocker（3.1 ②），不是強度調整。
<!-- BLOCK-END id=H1-PR-L474 -->

<!-- BLOCK-BEGIN id=H1-PR-L484 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=484-484 sha256=f230fdb096ca7baff3e65890e74dc1faad5ca51b7bff6379d6cfd0ebb634e0da bytes=242 -->
**既有錨點**：交接本 §0.1 五個觸發點（約 :11-19）、§0.5 第 2～5 條（約 :43-56；第 5 條「每完成一輪稽核就寫一次，容器隨時重啟」）；`PROCESS.md` §4「合併後驗證與存檔」（約 :186）。
<!-- BLOCK-END id=H1-PR-L484 -->

<!-- BLOCK-BEGIN id=H1-PR-L518 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=518-518 sha256=3093223edf40f19c90e6bfca30b6ee400a60a8d8d62aa96767ef08d865aa16e9 bytes=923 -->
4. **Git 保存原則**：可保存＝已完成且自驗通過的安全修改、feature branch commit、Draft PR、HANDOFF checkpoint。**不得為了 checkpoint**：把未驗證程式推進 main、繞過 CI／audit、降低 security gate、把 secret／token／credential 寫入文件或 commit（同 6.1 第 4 點）、拿 checkpoint 當完成證據（同第 1 節 1.3）。未完成但需保存 → 留在 feature branch、commit message 標示 WIP／checkpoint、PR 維持 Draft、HANDOFF 寫明「未完成、不可視為驗收」，最終仍走正常 review／CI／Auto-Ship（第 10 節）。既有規則若禁止 WIP commit 則以既有規則為準；**2026-10-26 文件組查 `CLAUDE.md`、`PROCESS.md`、`EXCEPTIONS.md`、本檔、`docs/DECISIONS.md`、`docs/HANDOFF.md`，未見禁止 WIP commit 的條文**（單組 grep，未經第二組驗證）；commit message 識別碼規則（第 10 節）照舊適用。
<!-- BLOCK-END id=H1-PR-L518 -->

<!-- BLOCK-BEGIN id=H1-PR-L542 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=542-542 sha256=61ede66d7b8476441d168c522494d6fa8c46ee6a48ca1cdbac84fe2e01b385b5 bytes=206 -->
**既有錨點**：交接本 2026-10-08〈七、完成的定義〉（約 :4465-4466）；`PROCESS.md` §4（約 :92 起）、§7「交付報告內容」（約 :220）；`CLAUDE.md` v3 `04`（約 :1275）。
<!-- BLOCK-END id=H1-PR-L542 -->

<!-- BLOCK-BEGIN id=H1-PR-L565 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=565-565 sha256=791d02942330993bc430000ed07b97a945c45f83ec50ecd99bd1708bb0a3a04e bytes=286 -->
**既有錨點**：`CLAUDE.md` §-2 規則 3／4（約 :38-39）、§-2.A 第 5 款「派工單本身納入稽核範圍」（約 :340）；`CLAUDE.md` v1 第一條第 3 點（約 :756 起）；交接本 §0.6（約 :58-99）；`PROCESS.md` §8 角色鏈與獨立性（約 :228-230）。
<!-- BLOCK-END id=H1-PR-L565 -->

<!-- BLOCK-BEGIN id=H1-PR-L571 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=571-571 sha256=950400186f59f1520196e7b6b8760233b63a23e853415a5aeafd0654de65df2f bytes=382 -->
**既有錨點**：`CLAUDE.md` v2 內部自決原則「最小改動」（§-1.5.1a 對照表第 9 列，約 :907 起）、§8.4 步驟 4「禁止自作主張大重構」（約 :2779）；交接本 2026-10-08〈四、防程式碼膨脹〉六條 Gate（約 :4431-4443）、〈客戶 2026-10-15 指示〉第 7 點（約 :4580）；`PROCESS.md` §6「一次一單元」（約 :205）。
<!-- BLOCK-END id=H1-PR-L571 -->

<!-- BLOCK-BEGIN id=H1-PR-L657 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=657-657 sha256=253f1457c125ec3afc1851f5e02b4a7475cd545a467260e83600fa5d8195e809 bytes=670 -->
**既有錨點**：`PROCESS.md` §1「冷熱資料分離，嚴禁要求使用者重複解釋」（約 :69）、「主動壓縮」（約 :71）；交接本 §0.6〈交接讀取 · 省額度〉（約 :92-96；該處所稱「HANDOFF 第一節」自本批起讀作 `docs/HANDOFF.md`，~~由總管設計基準第 4 點決定~~ 由客戶治理第 5、10 項確認（`DEC-2026-10-16-07`、`-12`）（有意識的政策變更，不是漏刪；2026-10-16；決策者：客戶（治理第 10 項，`DEC-2026-10-16-12`）），交接本就地加註由同批另組負責）。開工必讀順序見 `docs/HANDOFF.md` §0 第 4 點（客戶治理第 11 項，`DEC-2026-10-16-13`）。
<!-- BLOCK-END id=H1-PR-L657 -->

<!-- BLOCK-BEGIN id=H1-PR-L701 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=701-701 sha256=4f946017a35e0ebcec33cb09a1bfc3d813a70526928757f8c5e11c7b9a9a842e bytes=109 -->
- 架構豁免與待判定項依 `EXCEPTIONS.md` 原有程序登記，`docs/BACKLOG.md` 只索引不複製。
<!-- BLOCK-END id=H1-PR-L701 -->

<!-- BLOCK-BEGIN id=H1-PR-L898 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=898-898 sha256=6fbd23ca80cf0700767b48ddf3bcaa5cd081475533b5c3d6b5b7527016ade19c bytes=373 -->
- ✅ **2026-10-16 客戶治理第 5 項裁示（`DEC-2026-10-16-07`）**：`docs/HANDOFF.md` 是唯一現行熱交接文件；`STATE.md` 保留歷史、不再作為現行熱資料來源、不再要求持續更新、不刪除（除非未來另有正式裁示）；舊大型交接本永久作歷史紀錄、不再續寫；`PROCESS.md` 等字面衝突由同批另組修正。
<!-- BLOCK-END id=H1-PR-L898 -->

<!-- BLOCK-BEGIN id=H1-PR-L929 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=929-929 sha256=cb1ae78609fac5325acf05bbdddd5a1503fc4adc819e89a1e20dc87f0da7e032 bytes=108 -->
### 之 11｜開工讀取：`PROCESS.md` §1 vs `docs/HANDOFF.md` 必讀順序（✅ 2026-10-16 已裁示）
<!-- BLOCK-END id=H1-PR-L929 -->

<!-- BLOCK-BEGIN id=H1-PR-L932 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=932-932 sha256=89b7059eeecd3b65cc57744aea1c44fb5b0d48b26231b658162a831d458b08b5 bytes=489 -->
- ✅ **2026-10-16 客戶治理第 11 項裁示（`DEC-2026-10-16-13`）**：必讀順序正式統一為 `CLAUDE.md` → `PROJECT_RULES.md` → `docs/HANDOFF.md` → `docs/BACKLOG.md` → `docs/DECISIONS.md` → 本階段對應的正式 Constitution／SSOT／spec；`STATE.md` 不再作為現行熱資料入口；`PROCESS.md` §1 字面由同批另組修正。（2026-12-05：Claude 的必讀順序唯一原文在 `CLAUDE.md` 檔頭「開工必讀順序」，本處僅留歷史裁示。）
<!-- BLOCK-END id=H1-PR-L932 -->

<!-- BLOCK-BEGIN id=H1-BL-L12 source=docs/BACKLOG.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=12-12 sha256=54a73d979ae0d3fcb9b34ededde58b5ebb97cf7a9685a9d89755eb33aa9bd982 bytes=118 -->
- **本檔不碰的東西**：`EXCEPTIONS.md` §8.3.P 是憲法的一部分，條目不複製到本檔（見 §1）。
<!-- BLOCK-END id=H1-BL-L12 -->

<!-- BLOCK-BEGIN id=H1-BL-L18 source=docs/BACKLOG.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=18-18 sha256=574ab63fe9f58b556c3070b23799baff2f40d1d1c5f33fd4d0c5fd9eb18d87bb bytes=616 -->
| `EXCEPTIONS.md` §8.3.P（〈8.3.P 尚未判定（待派工查證）〉及其後〈本篇搬入之後新增的待判定項〉） | 憲法的一部分（受 `CLAUDE.md` §-2、§-1.5、§-1 管轄）；每列強制寫「待答問題／由誰查／觸發點」 | **子帳本，只索引、不複製**。ID 一律為 `P-` 開頭（例 `P-NAVCACHE-1`、`P-WHERECONTENT-1`）或 `GAP-` 開頭（`GAP-SEARCH-CACHE-1`）；射程是架構分層與守衛射程的待判定項。新的同類項目照該節自己的規則登記在該節，本檔不另開 BL 號。列數會隨登記變動，要用請在該節現場數。 |
<!-- BLOCK-END id=H1-BL-L18 -->

<!-- BLOCK-BEGIN id=H1-BL-L32 source=docs/BACKLOG.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=32-32 sha256=e48d6ab26774e868f3a4edc70b7ed7c99820fe8a5491fea38ac8b9b4c4b4c6b7 bytes=344 -->
6. **新發現的去處**：bug／data gap／tech debt／research → 本檔；客戶裁示 → `docs/DECISIONS.md`；位置／下一步／blocker → `docs/HANDOFF.md`；正式產品規格 → 對應 SSOT（例 44）；evidence → `docs/evidence/` 等可追溯位置；架構分層待判定 → `EXCEPTIONS.md` §8.3.P（依憲法程序）。
<!-- BLOCK-END id=H1-BL-L32 -->

<!-- BLOCK-BEGIN id=H1-BL-L49 source=docs/BACKLOG.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=49-49 sha256=e7eae48f1a9f33eaefce4c9fc64dfb85113a937167c1d5809989e6e75e385960 bytes=132 -->
- **刻意不逐條編入**：`EXCEPTIONS.md` §8.3.P 各列（子帳本，只索引）、`docs/v2/54` 各節（Non-production）。
<!-- BLOCK-END id=H1-BL-L49 -->

<!-- BLOCK-BEGIN id=H1-BL-L108 source=docs/BACKLOG.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=108-108 sha256=308c48fcee2b6a26eb18316cfd8028c5be0d1b76f8ae08a9c94815e5d62dfa12 bytes=255 -->
| BL-0033 | open | governance | 未記載 | `EXCEPTIONS.md` 8.3.P 下表計數明細「本段 14」早已過期。 | 交接本〈登記待辦〉:3051 | 未記載 | 動 `EXCEPTIONS.md` 須依憲法程序 | 待派工（下次動到該處時處理） | 否 |
<!-- BLOCK-END id=H1-BL-L108 -->

<!-- BLOCK-BEGIN id=H1-BL-L128 source=docs/BACKLOG.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=128-128 sha256=4648c7d23bbaa12d720cf7fe4fd4d709561ed9a153706efd2e6ac052f5b5d2f4 bytes=211 -->
| BL-0048 | open | governance | 2026-10-01 | 51 的出處應改為 `EXCEPTIONS.md` §8.3.P。 | 交接本〈登記待辦〉:3081 | 未記載 | 下次動到 51 | 待派工（下次動到該處時處理） | 否 |
<!-- BLOCK-END id=H1-BL-L128 -->

<!-- BLOCK-BEGIN id=H1-BL-L908 source=docs/BACKLOG.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=908-908 sha256=cee146b8ea393f9f092992a653d9b8a5f452c623ec8fffe36960bdc5b7dcd1b1 bytes=77 -->
- `EXCEPTIONS.md` §8.3.P 各列的開關狀態：未盤點（子帳本）。
<!-- BLOCK-END id=H1-BL-L908 -->

<!-- BLOCK-BEGIN id=H2-PR-L304 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=304-304 sha256=a267d27134ce857f7a377c6c91604871a55ec73531fd54e1d6f1defc4c50f0d6 bytes=830 -->
**適用關係**：3.3 是操作入口，收緊而不取代 3.1／3.2；3.1 的已授權範圍、每批最多 3 項（批內項數，與並行線數無關；唯一定義見第 16 節第 10 點）、揭露、固定行處置（依本段「固定行處置」）與 3.2 的批次格式仍按各條適用。Effort 切換只走 5.1 CURRENT 入口；3.1／5.1 舊文中「調低只標示、不停工」已非現行（先 `DEC-2026-10-25-03`，現由 `DEC-2026-12-07-01` 取代）；「Gate 送出後安全工作照常進行」不再適用；Gate 送出後只停受影響角色／任務，無依賴的合法角色照行（`DEC-2026-11-02-04`、`DEC-2026-12-07-01`）。其餘原文與裁示證據保留，不把整節標成失效。BL-0538／BL-0541 歷史搬移仍為 PENDING-GATE，本次沒有搬移、刪除或更改 hash 保全鏈。
<!-- BLOCK-END id=H2-PR-L304 -->

<!-- BLOCK-BEGIN id=H2-PR-L379 source=PROJECT_RULES.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=379-379 sha256=28410019a679b7fc34a8f26c9da4230bbf153ce263dbfc03b43dc3ddf28b21c2 bytes=798 -->
**正確性與適用界線**：第 8 點 Gate 定義、同批修正／CI 等待不觸發切換、第 9 點風險分級、第 10 點矩陣與選用規則仍有效；正確性優先於省 token，必要 High correctness 驗證不得降級。舊第 3／7／8／10 點範本與舊恢復用語只作歷史對照，唯一現行範本為第 11 點；舊第 9 點「調低只標示、不停工」曾被 `DEC-2026-10-25-03` 取代，現由 `DEC-2026-12-07-01`（能力足夠靜默續行）取代，不作現行；第 4／7／10 點「等待期間安全工作照常進行」不得用於 Gate 送出後的受影響角色／任務（`DEC-2026-11-02-04`；無依賴的合法角色照行見上）。客戶原文、既有逐字 evidence／sha256 不搬不刪；BL-0538／BL-0541 的歷史搬移仍 PENDING-GATE。
<!-- BLOCK-END id=H2-PR-L379 -->

<!-- BLOCK-BEGIN id=H3-20-L1341 source=docs/v2/20_ui_spec.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=1341-1341 sha256=6e86e7f902db28b83656a00988a15f0898274d1c1969c03b578481f559874c5d bytes=93 -->
> **本文件不凌駕母法，也不凌駕 repo 既有的 `CLAUDE.md` / `EXCEPTIONS.md`**；
<!-- BLOCK-END id=H3-20-L1341 -->

<!-- BLOCK-BEGIN id=H3-49-L290 source=docs/v2/49_data_integration_plan.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=290-290 sha256=b0ae26acddcb54a47678ee5085d9e99d60f1776a48db7b48930bd9845bb96fe7 bytes=281 -->
| B：ui_v2 自建 adapter 直呼 L1 | adapter 放在 `ui_v2/` 底下，直接 import `repositories.*` | 違反「L3 不得直呼 L1」，需擴大 `EXCEPTIONS.md` 的 `EX-PASSTHRU-1` | 不新建舊樹檔，但錯誤出口與分頁吞例外的問題仍要改既有 L1 | 不建議 |
<!-- BLOCK-END id=H3-49-L290 -->

<!-- BLOCK-BEGIN id=H3-49-L303 source=docs/v2/49_data_integration_plan.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=303-303 sha256=bdfe65a3f2befda212073c1334eef6f40fd2bb97e58fdb6816fd74e0f8efe248 bytes=218 -->
| 設定與取數紀錄的讀寫（新） | L1 | `user_setting`、`fetch_log`（與 Q12 若裁定落地的 `market_indicator`）的持久化；形態比照 `EXCEPTIONS.md` 的 `EX-CRUD-1`，但 ui_v2 仍經 L2 呼叫 |
<!-- BLOCK-END id=H3-49-L303 -->

<!-- BLOCK-BEGIN id=H3-50-L40 source=docs/v2/50_settings_sheet_design.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=40-40 sha256=b7150de5ac3955c77f308dc0598eaac4b79345956de81c3798c934f9abc68988 bytes=200 -->
- **層次**：讀寫模組放 L1，形態比照 `EXCEPTIONS.md` 的 `EX-CRUD-1`，ui_v2 經 L2 呼叫（`49` §3.3 第 2 步的「設定與取數紀錄的讀寫（新）」；`49` §6.3 的 N-2）。
<!-- BLOCK-END id=H3-50-L40 -->

<!-- BLOCK-BEGIN id=H3-71-L116 source=docs/v2/71_presentation_contract_migration.md@11048108c6d147a83bc029a3f62c497010e31e5e lines=116-116 sha256=bb51392fe27571798a86228fd9992bded22bcbf8bcc5f315510109e31c031e6a bytes=111 -->
| K-04 | §6.6 M3＋`EXCEPTIONS.md` `P-WHERECONTENT-1` | 去哪補內容的正確性 | A | 不動 | 【文】 |
<!-- BLOCK-END id=H3-71-L116 -->

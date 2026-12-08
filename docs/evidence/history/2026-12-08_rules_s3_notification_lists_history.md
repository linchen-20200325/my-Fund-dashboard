# PROJECT_RULES 3.1／3.2／3.3 與引用處通知清單去重前原文（逐字搬移；NOT CURRENT）

來源：`PROJECT_RULES.md` @ 分支 `609909a2`。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行唯一正文為 `PROJECT_RULES.md` 3.3 CURRENT；本檔僅作無損追溯（c7519579165 §3.1–3.3 去重）。

<!-- BLOCK-BEGIN id=S51-L513 source=PROJECT_RULES.md@609909a2 lines=513-513 sha256=508d0161dadabb3814de6058247fa42b3dd8fb623136f7bf0a511664990619d7 bytes=182 -->
- **`CLAUDE.md` §-2、§-1、附錄 B §5／§7、附錄 C**：未發現牴觸（未經第二組驗證）。附錄 B §5 停機門檻是 blocker（3.1 ②），不是強度調整。
<!-- BLOCK-END id=S51-L513 -->

<!-- BLOCK-BEGIN id=S51-L445 source=PROJECT_RULES.md@609909a2 lines=445-445 sha256=96026859c245f2d7b6986c84f27ed1d39624c7bb8936d762b5de2ca1785ed466 bytes=147 -->
   - **與 3.1 的關係**：Effort Gate 是靜默自主巡航的合法例外（3.1 第 1 點 ④），只有真的需要改 Effort 時才出聲。
<!-- BLOCK-END id=S51-L445 -->

<!-- BLOCK-BEGIN id=S51-L446 source=PROJECT_RULES.md@609909a2 lines=446-446 sha256=2b7b0b01f6f1261bbe57a41df18ee78d6e5002cb38537db62832dee0f9ae922b bytes=475 -->
   - **來歷**：客戶指出把前一批之後的下一批當成同一條工作鏈延續，漏掉重新評估與切換提醒；本點只補執行缺口，未新增出聲情形（出聲情形仍只有 3.1 第 1 點 ④）。三級分級原未逐字寫在本節，客戶稱「維持原規則」，由文件組寫明於此（可被客戶推翻；未經第二組驗證）。存檔見 `docs/evidence/decisions/2026-10-17_effort_management_rule.md` 末尾追記（非逐字）。
<!-- BLOCK-END id=S51-L446 -->

<!-- BLOCK-BEGIN id=S51-L424 source=PROJECT_RULES.md@609909a2 lines=424-424 sha256=34cdb04a2a1f791c158d78f98e6e3eaed3b59ca6f50401ec6a7b4a362d9dbd78 bytes=186 -->
> **與 3.1 的關係**：兩條同時生效。推理強度不需要變更＝靜默（3.1 第 2 點）；確實需要變更＝允許主動回報的第 ④ 種情形（3.1 第 1 點）。
<!-- BLOCK-END id=S51-L424 -->

<!-- BLOCK-BEGIN id=S5-L352 source=PROJECT_RULES.md@609909a2 lines=352-352 sha256=258372da51c99798f5b6852c32f847933f00dc42be00e93962e28589b140773c bytes=387 -->
- 交接本 2026-10-08 停手九條與〈交接本自主執行模式〉停手 11 條與本清單的逐條對應未逐條裁定；文件組判讀其多數條目落在本清單或第 3 節 3.1 四種可主動回報情形的「真正 blocker／無法安全自行修復的錯誤」之內（未經第二組驗證）。六類回報的去處見 3.1 第 1 點（`DEC-2026-10-17-04`／`-05`）。
<!-- BLOCK-END id=S5-L352 -->

<!-- BLOCK-BEGIN id=S14-2 source=PROJECT_RULES.md@609909a2 lines=908-908 sha256=daddd3fdd5c74ed6030556dbf4e00fc67971fa82d775564d65d2d50b95c367eb bytes=199 -->
- 可主動回報的情形與推理強度條款見第 3 節 3.1、第 5 節 5.1（`DEC-2026-10-17-04`、`DEC-2026-10-17-05`）；其前身六類出聲裁示（`DEC-2026-10-16-04`）已由此收斂。
<!-- BLOCK-END id=S14-2 -->

<!-- BLOCK-BEGIN id=S33-P1 source=PROJECT_RULES.md@609909a2 lines=301-306 sha256=176e221e59ae839b7a27e2df84ab6f011b2cb400ed479018fda0553dfb6470bf bytes=489 -->
**1. 只在三類情況對客戶發訊息（見上方 CURRENT）**

1. 🔴 真正需要客戶裁示的 Decision Gate（第 4 節）。
2. 🔴 真 blocker／CI 真錯誤，而且無法自行繼續：先向 AI2（總管2）上報、由其自主閉環解阻；只有需客戶本人決策或平台操作時才進客戶聊天（3.3 CURRENT）。
3. 🟡 Model／Effort Change Gate，需要客戶知道或切換（第 5 節 5.1；`DEC-2026-11-02-04`，切換依 5.1 第 11 點 Hard-Stop）。

<!-- BLOCK-END id=S33-P1 -->

<!-- BLOCK-BEGIN id=S33-L323 source=PROJECT_RULES.md@609909a2 lines=323-323 sha256=d87f81a97e17bfdeae41d17471a6c432d3583fc8cb9f87d0b7509995efe8090a bytes=345 -->
- 收緊 3.1／3.2，不取代：3.2 第 1 點與本節第 1 點的 Decision Gate、blocker、Model／Effort 三類內容對得上；本節新增的是把「不得出現的內容」逐項點名為 internal execution telemetry，並把完成證據定為一次講完。3.2 第 3 點的格式與固定行處置見上方 CURRENT（唯一本文）。
<!-- BLOCK-END id=S33-L323 -->

<!-- BLOCK-BEGIN id=S32-P4 source=PROJECT_RULES.md@609909a2 lines=281-281 sha256=f01589206726263e32db223f7dc8466d5ae24f4e0215209abd36e684c8b06b64 bytes=636 -->
- 與 3.1 同向、本節恢復並收緊執行：3.1 第 1 點與第 6 點的出聲情形與本節對得上（真正 Stop Gate → ③；Model／Effort → ④；真正 blocker → ②；完整 batch 完成的對客戶出聲已由 3.3 CURRENT 取代）。本節沒有新增任何主動出聲情形；差別在客戶明示嚴格執行、永久，並把靜默清單逐項寫明。兩節字句有出入時，Stop Gate、Decision Gate、3.1 ② 高風險異常報告、Model／Effort Change Gate，以及所有揭露義務（`CLAUDE.md` §-2 規則 6）永遠不被本節壓掉；「取較靜默者」只適用於進度／狀態類閒聊。
<!-- BLOCK-END id=S32-P4 -->

<!-- BLOCK-BEGIN id=S32-P2 source=PROJECT_RULES.md@609909a2 lines=262-262 sha256=a1dc29239b9074ec66a9235b4fc41831af8dade5a4daa9c83223ddd51dfebdc6 bytes=342 -->
PR 正在寫；PR 已開但 CI 還在跑；audit 已派出；agent 還在工作；正在跑測試；等 workflow；等 reviewer；等 mergeability 更新；正在同步 BACKLOG／HANDOFF；「這則只是通知」；「不需要你回覆」；重複確認 merged／ready-for-review／subscribed／unsubscribed；沒有新決策的新狀態。
<!-- BLOCK-END id=S32-P2 -->

<!-- BLOCK-BEGIN id=S32-P1 source=PROJECT_RULES.md@609909a2 lines=253-259 sha256=eff0a003e11aadace12900e0e0b12fea233c972f6a4326ff1860cdde3d1e9e6d bytes=530 -->
**1. 主動回報只有三種情況**

1. （完整 batch／stage 完成：已由 3.3 CURRENT 取代，不再對客戶出聲，證據寫 PR／SSOT。）
2. **真正 Stop Gate**：必須客戶裁示才能繼續（第 4 節）。
3. **Model／Effort Change Gate**：必須客戶切換模型或 effort（第 5 節 5.1）。
4. **真正 blocker**：無法安全自行解決，且會實際阻止下一步；先向 AI2（總管2）上報由其解阻，只有需客戶本人決策或平台操作時才進客戶聊天（3.3 CURRENT）。

<!-- BLOCK-END id=S32-P1 -->

<!-- BLOCK-BEGIN id=S31-P6 source=PROJECT_RULES.md@609909a2 lines=243-244 sha256=a9f212a1432b133713cae61fec03106bddb1aa9621eced85a9b18bbd9fb6810a bytes=743 -->
- 對客戶主動出聲只有三種：(1) 需要客戶裁示；(2) 觸發 Stop Gate（第 4 節）；(3) 模型／模式／Effort 確須升級或必要手動切換（第 5 節 5.1 CURRENT 與 5.1 第 11 點）。其餘全部靜默；沒有需要客戶採取行動就不傳訊息。整個 Batch 完成不再出聲（3.3 CURRENT）。
- 與第 1 點的對照（文件組判讀，可被客戶推翻；未經第二組驗證）：(1) → ③；(2) → ③（Stop Gate 本即須客戶裁示）；(3) → ④；資料可能被寫壞、GitHub 實況重大不一致等高風險異常屬 Stop Gate，落在 (2)。其餘第 1 點 ② 的 blocker，讀作「需客戶採取行動才能繼續」時落入 (1)，否則不出聲、寫進 `docs/HANDOFF.md`。
<!-- BLOCK-END id=S31-P6 -->

<!-- BLOCK-BEGIN id=S31-P5a source=PROJECT_RULES.md@609909a2 lines=235-235 sha256=1c4366b84c8eb6535d5d47bd8bc59315a24aa5ea3907a3874ffc4b6e0b627c76 bytes=141 -->
- 附錄 B §5 停機門檻：相容，屬 ②，範圍見本節第 3 點；停機求救照舊要回報，由 AI2 具名安排他組驗證。
<!-- BLOCK-END id=S31-P5a -->

<!-- BLOCK-BEGIN id=S31-P5b source=PROJECT_RULES.md@609909a2 lines=236-236 sha256=6c43b193ad490f03b59ee2473573490ddb3f52e15d5ba6308de4d507ab6e2ebd bytes=242 -->
- 附錄 B §1（`/compact` 提醒）、§4（合併後驗證）、§7（中斷問客戶的情形、交付報告內容）：相容。`/compact` 提醒不對客戶出聲；§7 的中斷情形屬 ③；交付報告內容寫進 PR description。
<!-- BLOCK-END id=S31-P5b -->

<!-- BLOCK-BEGIN id=S31-P5c source=PROJECT_RULES.md@609909a2 lines=238-238 sha256=01db09e19f7bb10fe9006a188858b4d872306c4934b46c24067e35973392a709 bytes=283 -->
- `DEC-2026-10-16-04`（治理第 2 項，六類）：同位階，由本裁示收斂為三種加推理強度一種，對照見第 1 點。`DEC-2026-10-16-11`（治理第 9 項，≤5 行）：同向；完成回報不再對客戶聊天出聲（3.3 CURRENT，客戶 `c7439170692`）。
<!-- BLOCK-END id=S31-P5c -->

<!-- BLOCK-BEGIN id=S31-P5d source=PROJECT_RULES.md@609909a2 lines=239-239 sha256=b0b592570afcd4063e4887ec0bb2344b7b004eca5db5ca4f9d26f1e2184a1515 bytes=118 -->
- subagent 交回報告：agent 交回給總管的最終報告屬該 agent 的 ①；不得再另外送進度訊息。
<!-- BLOCK-END id=S31-P5d -->

<!-- BLOCK-BEGIN id=S31-P3a source=PROJECT_RULES.md@609909a2 lines=219-219 sha256=b6fa719ed5fd085af824a8f590fecd58f08e6aa05fdba1f67e8db6817a9f89dd bytes=233 -->
- 一個 batch 的 PR 已合併、CI 各 check-run 的 `conclusion` 都看過（規則見本節第 2 點 harness 條）、必要稽核已完成 → ①：完成證據寫入 PR／SSOT，不對客戶聊天出聲（依 3.3 CURRENT）。
<!-- BLOCK-END id=S31-P3a -->

<!-- BLOCK-BEGIN id=S31-P3b source=PROJECT_RULES.md@609909a2 lines=220-220 sha256=debbb1385a03186bdf61e7ac953c3d325bc67767e8cd88dfdb5ff1214efbf73c bytes=447 -->
- 同一報錯連續重試 2 次未果（附錄 B §5 停機門檻）→ ②。**停機範圍唯一定義**：停該任務／該線並上報 AI2，其他線繼續，局部阻塞不得擴大為全案停止；真正全域 Stop 不變（`DEC-2026-12-07-14`／`-15`）。同檔回修超過 2 輪（第 4 節客觀停手門檻）、GitHub 實況與交接紀錄重大不一致、發現資料可能被寫壞 → ②，立即處置，不等階段結束。
<!-- BLOCK-END id=S31-P3b -->

<!-- BLOCK-BEGIN id=S31-P3c source=PROJECT_RULES.md@609909a2 lines=221-221 sha256=4fa977346b48d9e67f8d2aec12d876429fdb3d9a51f9ebc8042cce65053e8c40 bytes=99 -->
- 命中第 4 節 Stop／Decision Gate 任一項、或 UI 草稿先行需要客戶拍板 → ③。
<!-- BLOCK-END id=S31-P3c -->

<!-- BLOCK-BEGIN id=S31-P3d source=PROJECT_RULES.md@609909a2 lines=222-222 sha256=9edd18941af9ba77c7dbb59d34946d71bc7f2f893c951bbb3b0acefcbd90813b bytes=200 -->
- 下一項工作開始前判斷推理強度：確須升級或其他必要手動調整 → ④；能力足夠（含降低或維持）＝靜默續行（第 5 節 5.1 CURRENT；`DEC-2026-12-07-01`）。
<!-- BLOCK-END id=S31-P3d -->

<!-- BLOCK-BEGIN id=S31-P2e source=PROJECT_RULES.md@609909a2 lines=215-215 sha256=2592a0f7efc3db49abf3183980a8aeb9017a1b966776f43c1654eba1298e6017 bytes=717 -->
- 客戶 2026-10-18 要點（派工單轉述，非逐字；存檔見 `docs/evidence/decisions/2026-10-17_silent_cruise_rule.md` 末尾）：不得主動回報 commit／push 完成；audit 開始、進行中、等待複驗；CI 開始、running、等待結果；PR 等待 merge；下一批等待前一批完成；agent／worktree 的一般執行狀態。只有三項可報：完整工作階段已全部完成並驗證 → ①；真正 blocker 或需要客戶裁示 → ②／③；下一完整階段確實需要切換 Effort → ④。第 1 點 ② 的「高風險異常」（例：GitHub 實況重大不一致、資料可能被寫壞）不因客戶沒逐字提到而移除（文件組判讀，可被客戶推翻）。
<!-- BLOCK-END id=S31-P2e -->

<!-- BLOCK-BEGIN id=S31-P2d source=PROJECT_RULES.md@609909a2 lines=212-212 sha256=6db7d7f8e8ce462341c09f17b6d86ae57c39d79eb8433a4d937ecd15f068a9b3 bytes=75 -->
- 推理強度不需要變更：靜默，直接工作（第 5 節 5.1）。
<!-- BLOCK-END id=S31-P2d -->

<!-- BLOCK-BEGIN id=S31-P2c source=PROJECT_RULES.md@609909a2 lines=211-211 sha256=66dbcfec059be4d08770862bc60acb9117f3054eb7f2afd2a6504041b16505dd bytes=213 -->
- agent／CI／audit 的普通狀態變化（某條 check 由 pending 變 success、某組稽核交回、某個 agent 開工或結束）；它們只是完整階段的一部分，依 3.3 CURRENT 寫入 PR／SSOT。
<!-- BLOCK-END id=S31-P2c -->

<!-- BLOCK-BEGIN id=S31-P2b source=PROJECT_RULES.md@609909a2 lines=210-210 sha256=9185c3ad89a24e8aed82f9882e1178a1348de747f34822c31aaa483ffe405d17 bytes=141 -->
- 「沒有新資訊」「仍在等待」「正在執行」這類訊息；重複上一則狀態；timestamps／流水帳；純事件回聲。
<!-- BLOCK-END id=S31-P2b -->

<!-- BLOCK-BEGIN id=S31-P2a source=PROJECT_RULES.md@609909a2 lines=209-209 sha256=5f64de932f8e22ca8e28530535f7c81032bf9d2096a3d6958f6695ceefb288fc bytes=141 -->
- CI running／waiting、agent 執行中、push、commit、開 PR、建立或切換 worktree、一般 QA 或稽核進行中等中間狀態。
<!-- BLOCK-END id=S31-P2a -->

<!-- BLOCK-BEGIN id=S31-P2h source=PROJECT_RULES.md@609909a2 lines=213-213 sha256=3fbb836ab4f2765f97a462b503d5a59a11af3a9b32cd9ebc5fbf2ad3e260c882 bytes=815 -->
- harness 或系統的自動回饋，本身不構成回報理由：stop hook 提示未追蹤檔或要求 commit／push、「使用者一段時間沒收到訊息」的提醒、背景任務完成通知、PR 的 CI 或 subscription 事件。照事件做該做的事：各 check-run（CI job 組成與 `continue-on-error` 的讀法見第 10 節 10.2 首條）的 `conclusion` 皆 success、且 `CLAUDE.md` §-2.A 第 6 款 (a)～(d) 都滿足時才 merge；此外不另對客戶出聲。事件內容若命中第 1 點 ②／③／④（例如 CI 紅燈且無法安全自修、附錄 B §5 停機門檻、GitHub 實況重大不一致），照該款立即回報；「事件到達」本身不是回報理由（總管讀法，可被客戶推翻；只把射程寫明白，沒有新增出聲情形；`DEC-2026-10-17-04`）。
<!-- BLOCK-END id=S31-P2h -->

<!-- BLOCK-BEGIN id=S31-P2t source=PROJECT_RULES.md@609909a2 lines=207-207 sha256=615f0573366a0ab1472ad12ab3aa4ca2abbea615e7c9a1ed1642f5a8ea9aa103 bytes=52 -->
**2. 一律靜默（下列都不是回報理由）**
<!-- BLOCK-END id=S31-P2t -->

<!-- BLOCK-BEGIN id=S31-P1 source=PROJECT_RULES.md@609909a2 lines=194-206 sha256=e3fa35060ad57226a92d500c4989b92d2588bc3ed590d57aab758c6332461b64 bytes=2064 -->
**1. 允許主動回報的情形（只有這些）**

| # | 情形 | 出處 |
|---|---|---|
| ① | 完整階段完成（證據寫 PR／SSOT，不對客戶聊天出聲；依 3.3 CURRENT） | 本裁示 |
| ② | blocker／高風險異常（先向 AI2 上報；對客戶只限需本人決策者；依 3.3 CURRENT） | 本裁示 |
| ③ | 必須由客戶裁示才能繼續 | 本裁示 |
| ④ | 模型／推理強度確須升級，或需要客戶手動切換模型／模式：在開始該工作前依第 5 節 5.1 CURRENT 與 5.1 第 11 點通知，只停受影響角色／任務；能力足夠的降低或維持＝靜默續行，可建議降級。「開始該工作前」以 5.1 第 8 點的五種 Effort Gate 為準 | `DEC-2026-10-17-05` 第 8 點；`DEC-2026-12-07-01` |

- ④ 另列、不歸入 ③：④ 是模型／模式／Effort 變更通知，不是裁示題，也不是全線停工；只停受影響角色／任務，無依賴的合法角色照行。「含手動切換模型」為文件組判讀，可被客戶推翻。
- 舊六類（`DEC-2026-10-16-04`）的去處（文件組判讀，可被客戶推翻）：完整 milestone／batch 完成 → ①；真正 blocker → ②；客戶裁示 → ③；GitHub 實況重大不一致 → ②（高風險異常）；無法安全自行修復的錯誤 → ②（blocker）；需要客戶手動切換 model 或 Effort → ④；需要客戶手動切換 mode，以及其他只有客戶做得到、做完才能繼續的操作（附錄 B 開頭三分法「請客戶操作」，例：手動 Reboot app）→ ③（讀作「必須由客戶裁示或操作才能繼續」）；只是附帶提醒、不擋工作的操作（例：`/compact` 提醒）不對客戶出聲，依 3.3 CURRENT。
- 「完整階段」的讀法（文件組判讀，可被客戶推翻）：一個已指派的 Phase、milestone 或 batch，連同它的 CI 與必要稽核都完成（或判定無法完成）才算；其中任何一步做完都不算（前例：`DEC-2026-10-17-03`「完成 P0 第一批、CI 與獨立稽核後再回報一次」）。

<!-- BLOCK-END id=S31-P1 -->

<!-- BLOCK-BEGIN id=S51-L442 source=PROJECT_RULES.md@aaa3516c lines=442-442 sha256=3ea731cea04449e893e7a77a7b7d85b9ee587bd1100df3690058757231e1f1b1 bytes=363 -->
   - **與第 1、3、4 點併讀**：Gate 上一律用第 11 點範本。工作途中複雜度改變（第 1 點末句）只重新判斷並記下，到安全停點（第 6 節）再當作 Gate (5) 處理。第 4 點「無依賴的合法角色照行」不及於受影響的下一完整工作階段本身：收到「已切換／可以開始」之前不得開始。
<!-- BLOCK-END id=S51-L442 -->

<!-- BLOCK-BEGIN id=S15-L963 source=PROJECT_RULES.md@aaa3516c lines=963-963 sha256=1cf36c6fbe9a2cee3cd413a7fa02e19a7a30f1118d32c8e46bb42c8f3c346308 bytes=625 -->
   - 分工（`DEC-2026-11-07-04`）：專案 AI（Claude Code）負責施工、測試、組織並執行非作者獨立 QA、PR 修復、最新 head CI 查核、符合既有 Auto-Ship Gate 後的 merge、post-merge 驗證與 SSOT／HANDOFF 更新；作者不可自任獨立稽核者。ChatGPT 負責產品與架構、UI／UX、金融語意、資料契約、需求規劃、提示語與必要唯讀 GitHub 交叉核查，不主導 QA 或 merge，除非客戶重新指派。這是責任調整，不降低任何 QA／review／branch protection／change gate／Auto-Ship／frozen／Stop Gate，也不新增無條件合併授權。
<!-- BLOCK-END id=S15-L963 -->

<!-- BLOCK-BEGIN id=S16-L981 source=PROJECT_RULES.md@aaa3516c lines=981-981 sha256=d5613a85f276795489f916808fa98852a08ec1e18bf8123897cb6e2b102b8eb0 bytes=222 -->
   - **READY**＝當前階段允許、權限、依賴、Gate、容量五項同時成立。階段門檻只管整體階段驗收，不暫緩已具原授權的合法產品切片、備料與解阻，不撤永久自主原則。
<!-- BLOCK-END id=S16-L981 -->

<!-- BLOCK-BEGIN id=S16-L999 source=PROJECT_RULES.md@aaa3516c lines=999-999 sha256=e872b9e76b53cc3ab7d25c877f7df11e05fec1b0f880cc28563528fbca209aa1 bytes=1643 -->
11. **永久持續施工與 Token 節流暨防空轉（客戶 2026-12-03 指令；出處待核：#1296／#1435 內未找到客戶原文留言 id，HANDOFF 曾引述；只登錄工作方式，不新增授權、不降 Gate、不改 HOLD；授權以 #1296 現行總管裁示為準；控制器正式切換前沿用原 SSOT 與既有授權，不得雙重寫入）**：最高目標＝New UI2 五頁＋全站唯一 OneBrain＋Real Data First＋Streamlit Cloud 正式交付。每次啟動先 LIVE 讀 #1296 與最新裁示、依第 2 節重核 GitHub；自主取得合法未完成任務；UI／Data／OneBrain 在權限與依賴允許下平行施工；完成一項即接續下一項，等待 CI／Work 驗收／局部 HOLD 時改做其他合法施工，不無故停工；同根因連續兩輪無實質改善即熔斷（保存證據、回存 GitHub、切換任務；跨 Agent／跨對話視窗皆不重新計次），無新證據／新解法／依賴變更不得重啟；子 Agent 以最低必要數量、範圍明確且不重疊；只讀必要規格、現役任務與最新差額；優先用確定性腳本與自動化測試、先跑最小差額，正式 Gate 所需全量測試仍須完成；等待時不密集輪詢、不無意義重驗，同一事件去重、重試有限次；簡單任務用較低成本模型；只有全部合法任務皆阻塞、需要必要授權、受環境或額度限制，或產品已正式交付時才結束，結束前保存 checkpoint，不製造任務；成果、證據、阻塞與恢復資訊一律回存 GitHub；禁止重工、假資料、降 Gate、越權、管理工具無限開發，不另建平行管理系統。
<!-- BLOCK-END id=S16-L999 -->

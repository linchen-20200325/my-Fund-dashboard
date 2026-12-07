# P0 批 C：PROJECT_RULES 巡航／固定行取代前原文（逐字搬移；NOT CURRENT）

來源：`PROJECT_RULES.md` @ main `c99abd4c`。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行見原位；依據 `DEC-2026-12-07-10`。


<!-- BLOCK-BEGIN id=C19-L179 source=PROJECT_RULES.md@c99abd4c lines=179-179 sha256=8938655d4f9def1950ac98d1856e44c0b3d9e76e12351aec1e0ed0bfd4058ece bytes=320 -->
1. **巡航只在已指派或已核准的範圍內**。沒有指派就停手等指令（附錄 A §-1）；可自行進入的下一批須同時符合交接本 2026-10-08〈有限自主巡航〉的條件（第五條，約 :4445-4450），每批最多 3 項，不得自行新增 roadmap、功能、重構或改善項目。
<!-- BLOCK-END id=C19-L179 -->

<!-- BLOCK-BEGIN id=C19-L235 source=PROJECT_RULES.md@c99abd4c lines=235-235 sha256=4b46d12c5c6ceae62b6a64d181a99e339ad6fa112d423a54c94ba1d62332922b bytes=142 -->
- **`CLAUDE.md` §-1（停手等指令）**：相容。「直接繼續」只限已指派或已核准範圍；本條不授權主動找事做。
<!-- BLOCK-END id=C19-L235 -->

<!-- BLOCK-BEGIN id=C19-L292 source=PROJECT_RULES.md@c99abd4c lines=292-292 sha256=7ea91180d52c798776240b3a87355a1bfc8ca8d9ebf51cbe9ebe6ede80247786 bytes=124 -->
- **`CLAUDE.md` §-1**：相容。本節只規範出聲時機，不授權主動找事做；沒有指派仍停手等指令。
<!-- BLOCK-END id=C19-L292 -->

<!-- BLOCK-BEGIN id=C19-L331 source=PROJECT_RULES.md@c99abd4c lines=331-331 sha256=9c80fafe224c10249cd3214da51ccfeab8ad916ea83f345933676cab358ebe28 bytes=67 -->
- **`CLAUDE.md` §-1**：相容。沒有指派仍停手等指令。
<!-- BLOCK-END id=C19-L331 -->

<!-- BLOCK-BEGIN id=C19-L217 source=PROJECT_RULES.md@c99abd4c lines=217-217 sha256=511b613a521e2b8851f8250dd7f2bad9b50b72a9d5545042cf624b3adeda9a26 bytes=2658 -->
- ~~**回合必須結束、harness 要求可見文字，但沒有命中第 1 點時，只輸出固定一行「靜默巡航中。」**。這一行之外不寫任何 SHA、PR、CI、audit、agent、worktree 狀態，也不寫「下一步等待…」「下一批等前一批」這類句子；中間狀態寫進 PR description、tests／audit evidence 或 `docs/HANDOFF.md`，不寫進聊天。這一行不是回報，不屬上方禁止的「仍在等待／正在執行」類訊息；harness 不要求可見文字時，連這一行也不輸出。未命中第 1 點時，「使用者一段時間沒收到訊息」的提醒、背景任務完成通知之後的回合，同樣只輸出這一行。~~〔→ 2026-12-06 取代：固定行處置改以 3.3 CURRENT 為唯一本文（只在平台強制非空輸出時、僅一行；提醒或通知後的回合不因此輸出；字樣不改）；上列劃線句（含其中「這一行之外不寫任何 SHA…」等限制）已由 3.3 CURRENT 的固定行處置與「進度…一律不在客戶聊天出聲」承接，原字保留供追溯；以下「射程」起照舊。〕射程：只管「總管主動出聲」的回合；客戶在對話中提問或下指示時照常回答，只回答所問，不藉此附帶中間狀態（文件組判讀，可被客戶推翻）。客戶 2026-10-18 原話要點（派工單轉述的要點，非逐字對話；存檔 `docs/evidence/decisions/2026-10-17_silent_cruise_rule.md` 末尾）：「以下事件不得主動向我回報：commit / push 完成；audit 開始、進行中、等待複驗；CI 開始、running、等待結果；PR 等待 merge；下一批等待前一批完成；agent / worktree 的一般執行狀態」；「只有：一個完整工作階段已全部完成並驗證；真正 blocker 或需要客戶裁示；下一完整階段確實需要切換 Effort」。三項與第 1 點的對應（只做註明，第 1 點不改）：「完整工作階段已全部完成並驗證」→ ①；「真正 blocker 或需要客戶裁示」→ ②／③；「下一完整階段確實需要切換 Effort」→ ④。第 1 點 ② 的「高風險異常」（例：GitHub 實況重大不一致、資料可能被寫壞）不因客戶這次沒逐字提到而移除（文件組判讀，可被客戶推翻；未經第二組驗證）。（2026-10-18 增補，`DEC-2026-10-17-04` 該筆下方指標；起因：客戶 2026-10-18 指出總管把回合結束時的可見輸出寫成中間狀態回報；決策者：客戶（要點，經總管轉述，非逐字）／AI 總管（條文化措辭，可被客戶推翻）；只把既有第 2 點的射程寫明白，沒有新增出聲情形。）
<!-- BLOCK-END id=C19-L217 -->

<!-- BLOCK-BEGIN id=C19-L290 source=PROJECT_RULES.md@c99abd4c lines=290-290 sha256=51926518f28034df0235839b58e423223b71d8b063eeddb6e124430e84ae5faa bytes=479 -->
- ~~**3.1 第 2 點「回合必須結束、harness 要求可見文字、但沒有命中回報情形時，只輸出固定一行『靜默巡航中。』」照舊有效。** 本節「不發訊息」指的是**主動**發訊息；回合結束時 harness 強制要求可見文字，是被動輸出，不屬主動回報，仍只輸出那一行。~~〔→ 2026-12-06：固定行處置改依 3.3 CURRENT（整條含「被動輸出」說明已由其承接；原字保留供追溯）。〕
<!-- BLOCK-END id=C19-L290 -->

<!-- BLOCK-BEGIN id=C19-L329 source=PROJECT_RULES.md@c99abd4c lines=329-329 sha256=c850f9f1a2b0a8a91dde35ce02107fa523543464246c35eddeb1983413efc043 bytes=499 -->
- **收緊 3.1／3.2，不取代**：3.2 第 1 點與本節第 1 點的 Decision Gate、blocker、Model／Effort 三類內容對得上（第四類〔完整 batch 完成〕之出聲已由上方 CURRENT 取代）；本節新增的是把「不得出現的內容」逐項點名為 internal execution telemetry，並把完成回報定為一次講完。3.2 第 3 點的格式、~~3.1 第 2 點固定一行「靜默巡航中。」照舊有效。~~〔→ 2026-12-06：固定行處置改依 3.3 CURRENT。〕
<!-- BLOCK-END id=C19-L329 -->

<!-- BLOCK-BEGIN id=C19-HO74 source=docs/HANDOFF.md@c99abd4c lines=74-74 sha256=8c37fd02f6b2661714729085c08aa7bc0b4bec381e736ac1d534882d0b082fbd bytes=744 -->
- 唯一下一個全域 NEXT 仍為 BL-0545（BLOCKED，不要求客戶提供真實資料）。**五頁現況（2026-12-07；快照，使用前重查 GitHub）**：目標頁集合＝📊 市場／🎯 標的／💼 持有／👤 我的／🗂 資料與設定（客戶 [`7471691818`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471691818)）；main `IA_PAGES` 已為此五頁（#1404；「我的」可見不可進、🤖 頁已移除）；市場頁 8:4＋頁底靜態 OneBrain 槽（#1410／#1411，不是 AI 接線）；theme_pref 純邏輯未掛載（#1413）；[A] 未完成，不宣稱五頁完整交付；2026-11-17 舊逐頁快照見 `docs/evidence/new_ui2_five_page_status_2026_11_17.md`（歷史）。
<!-- BLOCK-END id=C19-HO74 -->

# NOT CURRENT — PROCESS.md §4 Auto-Ship historical lines (moved 2026-12-05, RULE-FIX-1)

> Original source: `PROCESS.md §4 (four-repo comparison, duplicated three boundaries, closed 2026-08-27 provisional registers)` at main `26c147aab1fa1e268abb5f31bb29e516f5e26264`. The text after the `---` line is an exact, unmodified copy of the moved lines (struck-through `~~` text is superseded text kept verbatim). All assertions are historical observations, never current instructions. Current rule: `PROCESS.md` §4 Auto-Ship (sole original text) and `PROJECT_RULES.md`.

---

## A. Four-repo comparison, duplicated three-boundary text, same-session note (moved lines)

  - ~~⚠️ **三個 repo 刻意不同，不是漏改**：~~
    **現行（2026-08-27）：⚠️ 四個 repo 已統一為「直接 merge（常設授權）」。**
    **這是有意識的政策變更，不是漏刪**（日期 **2026-08-27**，決策者 **user**）——
    user 後續明示「**規矩 都修改 直接 merge（常設授權）**」，語意涵蓋所有 repo。
    - **`my-stock-dashboard`**：`PROCESS.md §4`「**請直接 merge PR**」（實測命中該檔第 42 行；同節另有第 43 行「跳 PR 直推例外 Skip-PR Whitelist」）→ **直接 merge，常設授權**。
    - **`my-Fund-dashboard`（本檔）**：**直接 merge，常設授權** ← 2026-08-27 本次裁示，與 stock 一致。
    - ~~**`mynews`**：`CLAUDE.md §4` 明文「**嚴禁自動 Merge**」（隨附一鍵指令、由 user 執行；同檔 §0.5 另明訂 `gh pr merge` 一律由客戶執行或明示核准）→ **維持嚴禁自動 Merge，本次裁示沒有覆蓋 `mynews` 那條。**~~
      **現行（2026-08-27）**：**`mynews` 已改為「直接 merge，常設授權」** —— 其 `CLAUDE.md §4`「嚴禁自動 Merge」與 §0.5.4(4)「`gh pr merge` 一律由客戶執行或明示核准」**已由 user 本人裁示推翻**，該檔已就地加刪除線保留不刪。**查證**：`mynews` commit `ab39f8b`「憲法：merge 改為『直接 merge』常設授權（user 2026-08-27 裁示）」，實測 diff 確認 §4／§0.5.4(2)／§0.5.4(4) 三處均已改。
    - **`2026_strategy_0719`**：**直接 merge，常設授權**（2026-08-27 事後補登；該 repo 另有一道本 repo 沒有的邊界 —— 會改動推播排程的 PR 須先過它自己的排程 gate）。
    - ~~**三個結論不同是有意的，不是漏改。** 看到三檔說法不同時**先確認自己在哪個 repo**，**禁止**拿本條去「統一」`mynews`，也不得反過來拿 `mynews` 來否定本條。~~
      **現行（2026-08-27）：四個結論相同，而且是 user 本人裁示統一的，不是誰去「統一」誰。**
      **兩邊理由並陳（舊條的理由仍然成立，只是被權衡掉 —— 不是「當初寫錯」）**：
      **舊條為什麼是對的** —— (a) 當時 `mynews` 憲法**確實**明文嚴禁自動 Merge，拿本 repo 的裁示去覆蓋 user 在該 repo 親自立的條文，本身就是越權；(b) 更重要的是它擋的那種失效模式：**「幾個 repo 應該要一致」這種整齊感，最常被拿來當放寬的藉口** —— 誰都可以宣稱「別的 repo 都放寬了，這個一定是漏改」，然後把最嚴的那條抹平。**這個防線今天依然需要**，只是它防的對象在本例已不存在。
      **新條為什麼勝出** —— 統一出自 **user 本人**就四個 repo 一起裁示（不是 AI 類推、不是別組推定），且**同一個人在用這四個 repo**，規矩分歧本身就是持續的認知負擔與誤用來源。
      ⚠️ **「先確認自己在哪個 repo」這個習慣不因統一而作廢** —— 四 repo 的**其他**條文仍有刻意的差異（例如 `2026_strategy_0719` 的推播排程 gate），**只有 merge 這一條現在一致**。
  - ⛔ **統一的只有「merge 這個動作免請示」——上面三道邊界一條都沒鬆，而且同樣適用於 `mynews`**：
    (1) **範圍限定不外溢** —— 只涵蓋 merge 本身 + 其相應的分支刪除（`--delete-branch`）；**`git push --force`／重寫已推送的歷史／直接 push 主線（繞過 PR）／刪除生產資料／正式下架既有功能／改動或停用正式排程**，**四個 repo 一律仍須逐案請示**。
    (2) **前置條件不得省** —— **CI 綠 + 獨立稽核通過**是硬前提（實作者不得自己驗收自己）；授權的是「不必再問一次」，**不是**「不必先驗」，跳過任一道即不在授權範圍內。
    (3) **merge 完不算完** —— 合併後驗證與存檔 + 線上驗收三步照跑。
    ⚠️ 上列 (2) 的 QA 分級與自驗適用範圍，見 [CLAUDE.md](CLAUDE.md)「接合 A1」首則 2026-10-16 指標及 DEC-2026-10-16-05／06。低風險自驗滿足 merge 前提屬可被客戶推翻的總管讀法；治理變更須獨立稽核，缺任一必要條件即停。
    ⚠️ **禁止把「四 repo 已統一」讀成「統一之後就都鬆了」** —— 統一的是**同一套授權**，連同**同一套邊界**；`mynews` 換掉的是「嚴禁自動 Merge」那一句，**不是**它的前置驗證與外溢禁令。
  - ⚠️ **本次同步只動本 repo 的 `CLAUDE.md` / `PROCESS.md`，未動任何姊妹 repo 一個字**；上面四列是 2026-08-27 的現況快照，日後**一律以各該 repo 自己的憲法為準**。

## B. Closed provisional registers (struck-through gap, provisional handling, closure note) (moved lines)

  - ~~⚠️ **2026-08-27 未結案缺口（上面兩條 Auto-Ship / 合併後驗證一字未刪未改，刻意不劃線）**：`CLAUDE.md §-1.5` 第二條把「**不可逆的毀滅性操作**」列為**必須請示客戶**的唯一允許區（原文舉例：刪除重要生產資料庫、正式下架舊功能）。**`gh pr merge` 併入 main ＝ 直接上線到客戶的 production app**（本節「線上驗收」條自陳 main 即線上），是否落入該類 —— **本組判定傾向「是」，但這是業務規則層級的語意歧義，且本條是 2026-07-23 user 核准的條文，不由編修組單方推翻**。依 §-1.5 第二條，語意歧義本身正是該問客戶的事。~~
  - ~~**在客戶裁示前，從嚴暫行**：`gh pr create` 照做（開 PR 可逆，且是**揭露**不是請示）；**`gh pr merge` 與 `--delete-branch` 先請示客戶**，並附總管推薦方案（§-1.5 第二條請示規範）。⚠️ 這是**暫行處置，不是本條已被改掉** —— 本條原文仍然有效，只有其中一個動作暫緩，待客戶一句話定案。~~
  - ~~**兩邊理由並陳**：舊條（自動 merge）的理由**仍然成立** —— 全自動閉環的價值就在不必為技術收尾中斷客戶，卡在 merge 等於把閉環切成兩半。**新條的理由**：merge 是整條流程裡唯一一個「錯了會被客戶先看到、而且已經在線上」的動作，把它留給客戶，代價最小。~~
  - ✅ **2026-08-27 結案註（上面三個 bullet 為裁示前的暫行登記；user 裁示後其結論已不成立，原文加刪除線保留不刪 —— 有意識的政策變更，不是漏刪）**：
    - **被推翻的是什麼**：「`gh pr merge` 先請示客戶」的暫行辦法**作廢**；「本組判定傾向『是』（merge 落入不可逆請示區）」由 user 裁示為**否**（就 Auto-Ship 這條流程而言）。**§4 Auto-Ship 原條文自始有效、從未被改掉**，本次確認為常設授權。
    - **兩邊理由並陳（舊登記的理由仍然成立，只是被權衡掉）**：暫行辦法的理由 —— **merge ＝ 上線，是整條流程裡唯一一個「錯了會被客戶先看到、而且已經在線上」的動作** —— **這個事實沒有改變**，它只是被權衡掉了。**user 的權衡**：本條是他自己核准的條文，逐次請示等於把全自動閉環切成兩半；風險改由**客觀前置條件**（CI 綠 + 稽核過，見上方邊界 2）承接，而不是靠每次多問一句。**授權的是「不必再問一次」，不是「不必先驗」** —— 前置條件一旦跳過，暫行辦法的理由立刻復活，該停就要停。

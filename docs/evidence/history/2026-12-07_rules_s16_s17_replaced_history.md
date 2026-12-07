# PROJECT_RULES 第 16／17 節取代前原文（逐字搬移；NOT CURRENT）

來源：`PROJECT_RULES.md` @ main `9275f49d`（§0–17 取代批）。逐字搬移；各區塊 sha256／bytes 見區塊標記。**NOT CURRENT**：均為已被取代的疊加註與劃線舊句，不得當現行規則；現行條文見 `PROJECT_RULES.md` 第 16／17 節原位，依據 `DEC-2026-12-07-01`（客戶核准 7469103945）與各點所引客戶原話。


<!-- BLOCK-BEGIN id=S16-P1 source=PROJECT_RULES.md@9275f49d lines=1002-1002 sha256=87ca89eb7250cf87062453ec55a0154555640e0bbe50c4021af386d0b46bcf01 bytes=1552 -->
1. ~~固定採 **A 線資料安全、B 線資料契約、C 線 UI 開發**，三線平行推進。~~ 現行（GPT 讀法 [`7453235222`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7453235222)，依客戶 [`7439336251`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7439336251)；可被客戶推翻）：最多五條獨立實作線，READY 有容量即補位，非固定 A／B／C 分線、非強制填滿；唯讀／QA／CI 不占線；寫入納入容量並維持單一 writer；已完成或收口的任務立即釋放該線容量（客戶原話 [`7459424491`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459424491)〈二〉；取代註，2026-12-06）；A／B／C／P／O／D／G 具名責任及既有授權不因此消失；每批三項的批次限制保留。具名分配僅為指標：見 #1296 最新「PARALLEL-5 五線重算」留言（目前 [`7453289639`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7453289639)），不構成本條效力的一部分。**2026-12-06 起，下列 12-05 補註所稱「其餘條件不變」中的「固定 A／B／C 分線」一項，依上述讀法視為被取代；其餘條件不變。**〔2026-12-05 數字上限取代：並行實作線上限已由 PARALLEL-5-20261205（[`7439336251`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7439336251)）改為每專案最多五條，其餘條件不變；登記見 `DEC-2026-12-05-04` (e)。〕
<!-- BLOCK-END id=S16-P1 -->

<!-- BLOCK-BEGIN id=S16-P7 source=PROJECT_RULES.md@9275f49d lines=1010-1011 sha256=c233773913017bfdbb8c73717eb59e264c9f68eba4da50fa762d57f23173812f bytes=1329 -->
7. 某一線遇 Decision Gate 時，其他無衝突且已授權的工作照常；仍須遵守明定的全域 Stop Gate（第 4 節）。**Change Gate Hard-Stop（第 5.1 節）與第 4 節 Stop Gate 都使全線停下，「其他線照常」不適用於這兩者。** （2026-11-18 補註，執行組讀法，可被客戶推翻：第 7 點前半〔其他線照常〕適用於『僅送出 Decision Gate 卡、而未觸發 Stop Gate 或 Change Gate Hard-Stop 的情形』。）〔2026-12-06 取代註（客戶原話 [`7459424491`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459424491)〈二〉）：阻塞或 HOLD 解除後，恢復原任務於原恢復點，不重派、不另立新任務；解除一律依原 Gate／原裁示者判定，**本句不解除任何 Gate**。〕
〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)；以下為核准方案的執行口徑，非客戶逐字原文；可被客戶推翻）：第 7 點「全線停下」讀法改為**只阻依賴線**：Decision Gate／WAIT 與 Change Gate Hard-Stop（5.1）只停受影響角色／任務，無依賴的合法線照常；**第 4 節真正全域 Stop 與平台強制全域限制照舊使全線停下**。不降任何 Gate。〕
<!-- BLOCK-END id=S16-P7 -->

<!-- BLOCK-BEGIN id=S16-P8 source=PROJECT_RULES.md@9275f49d lines=1011-1012 sha256=30ecc2a27ac271b1ee8e40d3483823100147d54f3dc01bc83edb83a2218bf4ab bytes=863 -->
8. 所有 UI／UX 設計由 ChatGPT 負責；正式資料契約、資安與上位規則變更仍由客戶核准。**與 `CLAUDE.md` §-1.5.4（UI 線框須客戶拍板）並存取嚴，不自行廢除。** 📌 **2026-12-05 指標（GOV-NOTE-1；總管讀法，可被客戶推翻；本行原文不刪、不劃線）**：見 `PROJECT_RULES.md` 第 4 節末「2026-12-05 補註」。
   〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)；以下為核准方案的執行口徑，非客戶逐字原文；可被客戶推翻）：GPT 對 UI 設計的責任＝**產品方向與必要拍板前的審查**；**不是**禁止 AI2／A 在已授權藍圖內自主細化草稿。原客戶具名的視覺與契約 amendment 保留；與 `CLAUDE.md` §-1.5.4 並存取嚴不變。〕
<!-- BLOCK-END id=S16-P8 -->

<!-- BLOCK-BEGIN id=S16-P9 source=PROJECT_RULES.md@9275f49d lines=1012-1013 sha256=e83b287c3a74bd3df673c82fa983320f4804ee662300b3ce8fd9e9a7b494c453 bytes=1544 -->
9. GitHub 為唯一事實來源；每批完成後核對 QA、exact-head CI、合併及 main CI，交接未完成事項。〔2026-12-06 取代註，沿原 ID（客戶原話 [`7459424491`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459424491)〈三〉；GPT 釐清 [`7459722211`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459722211)）：AI2 於每次提交後親自複查該 exact head 對 base 的實際 diff 與 CI；PASS 只對該 head 有效，新 head 依原差額重驗、不繼承舊 head 的 PASS；**AI2 親核不等於獨立驗收**；自驗只限第 8 節風險分級的普通低風險文字／說明／交接同步，治理規則等至少 1 組真正獨立稽核、資安／重大合規 2 組、跨級取最高，且不低於 `DEC-2026-10-16-05`、不取代原具名 QA／CI；原 Gate 不放寬。〕
   〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)；以下為核准方案的執行口徑，非客戶逐字原文；可被客戶推翻）：**問題路由**：一般工程／CI／測試／派工／原授權內修正→AI2；規範矛盾、產品方向／驗收及原保留裁決→GPT；G 只做權利證據核證，不自行放行；具名本人 Gate 或不可替代操作由 AI2→GPT 集中最小差額交本人；已答事項查原文直接承接，不得再問。GPT 只在原保留範圍裁決，不成為逐 PR 必等的批准。不降任何 Gate。〕
<!-- BLOCK-END id=S16-P9 -->

<!-- BLOCK-BEGIN id=S16-P10 source=PROJECT_RULES.md@9275f49d lines=1013-1014 sha256=bd06fccbe69be65ee46a6d43ddb60d696953717027eb65ca9ea20f734be1786a bytes=590 -->
10. 維持每批最多三項工作（批內項數，與並行線數〔PARALLEL-5〕無關）及禁止碎碎念（第 3.1、13.4 第 5 點〔每批最多 3 項〕及第 3.3 節〔禁止碎碎念〕）。
   〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)；以下為核准方案的執行口徑，非客戶逐字原文；可被客戶推翻）：本批治理修正可與合法產品施工並行，不因而退回階段 1 或停止無依賴工作；每批最多三項與禁止碎碎念照舊。〕
<!-- BLOCK-END id=S16-P10 -->

<!-- BLOCK-BEGIN id=S17-P3 source=PROJECT_RULES.md@9275f49d lines=1023-1023 sha256=f5bb254127a8923287e9efddb30e5729865ab92b2f6c7f548f759310bcf57c6e bytes=552 -->
3. 總管自主派工、不重複派工；不得以等待、維持 HOLD 或重複計畫取代產品推進。〔2026-12-06 取代註（僅引用；定義見第 16 節第 1 點）：階段驗收成立即自主進入下一階段，不等客戶再次啟動；需客戶本人者仍依第 4 節／5.1 Gate。〕〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)）：已答事項查原文承接、不再重問；動態池與重算時點見第 16 節第 1 點。〕
<!-- BLOCK-END id=S17-P3 -->

<!-- BLOCK-BEGIN id=S17-P5 source=PROJECT_RULES.md@9275f49d lines=1025-1025 sha256=92b34ff090a6dbc88f8c27a3918c9610916384afb26d55fe60349ec7f1e81584 bytes=325 -->
5. 各角色「接續」＝永久靜默自主執行已授權未完成任務；停派角色不自行啟動。〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)）：問題路由見第 16 節第 9 點；不新增角色與台帳。〕
<!-- BLOCK-END id=S17-P5 -->

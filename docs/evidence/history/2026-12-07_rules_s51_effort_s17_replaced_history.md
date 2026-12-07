# PROJECT_RULES 5.1 CURRENT-EFFORT／第 10／11 點與第 17 節第 2／6 點取代前原文（逐字搬移；NOT CURRENT）

來源：`PROJECT_RULES.md` @ `3a1a7c08`（#1408 head）。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：已被取代的舊語意（降級亦停手、送出後全面停手、劃線舊句），不得當現行規則；現行條文見 `PROJECT_RULES.md` 原位，依據 `DEC-2026-12-07-01`（客戶核准 7469103945）。


<!-- BLOCK-BEGIN id=E12-CUR1 source=PROJECT_RULES.md@3a1a7c08 lines=381-381 sha256=c727a909642bfae59329d9664f274066a434b0ae80a4e921373b0aecfaef448b bytes=1144 -->
**CURRENT｜Model／Mode／Effort 單一操作入口（2026-11-15 引用收斂，不是新政策）**：先依第 8 點判斷完整階段／風險變化 Gate，依第 9 點及第 10 點矩陣評估最低足夠配置；第 10 點為 Model × Effort 本體，第 11 點 Hard-Stop 同向收緊、不取代。Model／Mode／Effort 均不變 → 靜默繼續；任一需變更，升級或降級皆在下一完整階段開始前回報第 11 點範本。正常下一階段切換時，只可先完成目前配置足以安全處理的本批收尾，再送 Change Gate（此「收尾先於 Gate」為執行組讀法，可被客戶推翻，見 `DEC-2026-11-02-04` 執行組讀法 (b)、本檔第 5.1 節第 11 點「收尾先於 Gate」bullet 與第 4／7／10 點之張力指標；客戶原文僅要求送出 Gate 後立即停下；「目前配置足以安全處理」為本入口對該讀法的限定，非 DEC 原文）；途中能力不足依第 9 點立即停止，真 Stop Gate 依第 4 節立即停止，不得以收尾名義續作。送出後全面停手，收到「已切換／可以開始」後才繼續，不自行切換或先施工再補問。
<!-- BLOCK-END id=E12-CUR1 -->

<!-- BLOCK-BEGIN id=E12-CUR2 source=PROJECT_RULES.md@3a1a7c08 lines=383-383 sha256=f3117efccb470d06e30ccee52a67c2583e4099b35c960c8b7e0086a0de5ae1cd bytes=651 -->
**正確性與適用界線**：第 8 點 Gate 定義、同批修正／CI 等待不觸發切換、第 9 點風險分級、第 10 點矩陣與選用規則仍有效；正確性優先於省 token，必要 High correctness 驗證不得降級。舊第 3／7／8／10 點範本與舊恢復用語只作歷史對照，唯一現行範本為第 11 點；第 9 點「調低只標示、不停工」已 superseded: `DEC-2026-10-25-03`；第 4／7／10 點「等待期間安全工作照常進行」不得用於 Gate 送出後（`DEC-2026-11-02-04`）。客戶原文、既有逐字 evidence／sha256 不搬不刪；BL-0538／BL-0541 的歷史搬移仍 PENDING-GATE。
<!-- BLOCK-END id=E12-CUR2 -->

<!-- BLOCK-BEGIN id=E12-NOTE386 source=PROJECT_RULES.md@3a1a7c08 lines=386-386 sha256=7a49c1e472788f498a9f70b9de4a5fbe1b5ccb1299f00b14cc0cce5e44ba4f69 bytes=1391 -->
〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)；以下為核准方案的執行口徑，非客戶逐字原文；可被客戶推翻）：**模型預設**＝一般專案 AI Sonnet 5.5／Medium、Claude AI2 Opus 5.5／High（實際可選型號以客戶介面為準）；GPT 按風險採足夠高推理強度。**能力足夠＝靜默續行**，不因高於最低需求而強制降級停工；仍可建議降級，但不因此停工或反覆通知；最低能力風險評估與高風險必要 High／完整 QA 保留，不得以不足配置硬做。**確須升級或其他必要手動模式／模型調整時**，只有受影響角色／任務於安全停點依第 11 點原通知格式停手，等本人實際切換確認；其他無依賴的合法角色照行；不自行切換、不中斷安全在途批次、不繞 Gate。**取代對象**：第 10 點「升降完全對稱、降級亦停手」與省額度主動降級停手的舊雙向強制讀法，以及第 11 點與上方 CURRENT「任一需變更即立即停下」被讀成『單一角色的 Change 使全線停止』的讀法；舊句原文不刪。**不變**：第 4 節真正全域 Stop、平台強制全域限制、金融／真資料／權利／資安／部署／視覺具名 Gate、獨立 QA 與作者隔離。不降任何 Gate。〕
<!-- BLOCK-END id=E12-NOTE386 -->

<!-- BLOCK-BEGIN id=E12-PTR3 source=PROJECT_RULES.md@3a1a7c08 lines=431-431 sha256=7f62f5196923bbbb70f10dd9f94fad48b6deab3c4c2968c8c581298a63b51fd2 bytes=569 -->
   - 〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)；以下為核准方案的執行口徑，非客戶逐字原文；可被客戶推翻）：舊雙向強制降級與單角色 Change 使全線停止之讀法，於核准範圍內由 5.1 CURRENT 後之 2026-12-07 取代註取代（只阻受影響角色／任務；能力足夠靜默續行）；本點其餘（風險分級、矩陣、Hard-Stop 範本與回覆用語）與第 4 節全域 Stop 不變；不降任何 Gate。〕
<!-- BLOCK-END id=E12-PTR3 -->

<!-- BLOCK-BEGIN id=E12-PTR2 source=PROJECT_RULES.md@3a1a7c08 lines=439-439 sha256=7f62f5196923bbbb70f10dd9f94fad48b6deab3c4c2968c8c581298a63b51fd2 bytes=569 -->
   - 〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)；以下為核准方案的執行口徑，非客戶逐字原文；可被客戶推翻）：舊雙向強制降級與單角色 Change 使全線停止之讀法，於核准範圍內由 5.1 CURRENT 後之 2026-12-07 取代註取代（只阻受影響角色／任務；能力足夠靜默續行）；本點其餘（風險分級、矩陣、Hard-Stop 範本與回覆用語）與第 4 節全域 Stop 不變；不降任何 Gate。〕
<!-- BLOCK-END id=E12-PTR2 -->

<!-- BLOCK-BEGIN id=E12-PTR1 source=PROJECT_RULES.md@3a1a7c08 lines=495-495 sha256=7f62f5196923bbbb70f10dd9f94fad48b6deab3c4c2968c8c581298a63b51fd2 bytes=569 -->
   - 〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)；以下為核准方案的執行口徑，非客戶逐字原文；可被客戶推翻）：舊雙向強制降級與單角色 Change 使全線停止之讀法，於核准範圍內由 5.1 CURRENT 後之 2026-12-07 取代註取代（只阻受影響角色／任務；能力足夠靜默續行）；本點其餘（風險分級、矩陣、Hard-Stop 範本與回覆用語）與第 4 節全域 Stop 不變；不降任何 Gate。〕
<!-- BLOCK-END id=E12-PTR1 -->

<!-- BLOCK-BEGIN id=E12-P10A source=PROJECT_RULES.md@3a1a7c08 lines=442-442 sha256=2a5803aefa69914e5e1094e03970202c06ba7314ef7d9d3aa36a3d17bd6f82ff bytes=367 -->
   - **Model 或 Effort 任一項與目前不同 → 不論升級或降級，都在開始該完整工作階段前停手**，依下列格式通知客戶，~~等客戶手動調整並回覆「改好了」後才開始~~ → 回覆用語與停手範圍改依第 11 點（有意識的政策變更，不是漏刪；2026-11-02；決策者：客戶，`DEC-2026-11-02-04`）：
<!-- BLOCK-END id=E12-P10A -->

<!-- BLOCK-BEGIN id=E12-P10B source=PROJECT_RULES.md@3a1a7c08 lines=458-458 sha256=cd79c1b30d6bca47e364c6c5415844e0fc3faed199b631864e4ea5edd79594af bytes=193 -->
   - **升降完全對稱**：較省 → 較強、Low → Medium、Medium → High 停手請客戶升級；較強 → 較省、High → Medium、Medium → Low 停手並主動提醒可降級。
<!-- BLOCK-END id=E12-P10B -->

<!-- BLOCK-BEGIN id=E12-P10C source=PROJECT_RULES.md@3a1a7c08 lines=459-459 sha256=1d4a86964f38cebef5cb9c50eaeea91100ffc72eeaa2a8843201fa2aaeed36e9 bytes=363 -->
   - **不得自行切換 Model／Effort；不得先施工再補問；不得自行提高後繼續。** Gate 觸發後，該完整工作階段尚未開始，~~收到「改好了」才可進入~~ → 收到「已切換／可以開始」才可進入（第 11 點；有意識的政策變更，不是漏刪；2026-11-02；決策者：客戶，`DEC-2026-11-02-04`）。
<!-- BLOCK-END id=E12-P10C -->

<!-- BLOCK-BEGIN id=E12-P10D source=PROJECT_RULES.md@3a1a7c08 lines=460-460 sha256=368ba93f7c754ddd41fdf58645476fa9e05e7f7c3c396426e4c219563a0aff3c bytes=228 -->
   - **省額度優先**：若較低 Model 或較低 Effort 已足以安全完成下一完整工作階段，必須主動建議降級（同樣停手等客戶切換），不得因「較強比較好」而長期維持較高設定。
<!-- BLOCK-END id=E12-P10D -->

<!-- BLOCK-BEGIN id=E12-P10E source=PROJECT_RULES.md@3a1a7c08 lines=461-461 sha256=e938e9bfc28d1899c06b4697645ba14f96dabce36be08aa918ac09884763d6df bytes=143 -->
   - 等待期間，不受影響且不屬於下一完整工作階段的既有安全收尾可依原規則完成，不得藉此偷跑新階段。
<!-- BLOCK-END id=E12-P10E -->

<!-- BLOCK-BEGIN id=E12-P10F source=PROJECT_RULES.md@3a1a7c08 lines=462-462 sha256=2543ed5dcb63acf3f91c3d11778e6ac28a14f5ae5c9253809b9b4470acde88e2 bytes=376 -->
     ⚠️ **2026-11-02 張力指標（本 bullet 原字保留）**：客戶要求送出 Gate 後「立即停下」（`DEC-2026-11-02-04`）。執行組讀法（可被客戶推翻）：本批安全收尾（merge、post-merge verification、SSOT 同步）須在送出 Gate 訊息**之前**做完；Gate 訊息送出後到客戶回覆前，不做任何工作。見第 11 點。
<!-- BLOCK-END id=E12-P10F -->

<!-- BLOCK-BEGIN id=E12-P11A source=PROJECT_RULES.md@3a1a7c08 lines=496-496 sha256=585b5f52bb0ab56ed1442319bac60062d55cd5c1de90ccb340e394c23d82736e bytes=442 -->
   - **規則**：下一階段建議切換 **Model、模式或 Effort**（任一項）→ 先回報 Change Gate，明確寫出建議切成什麼，然後**立即停下**。不得先開始下一階段、不得先做下一批任何實作、不得邊提醒邊繼續；必須等客戶明確回覆「已切換／可以開始」後才進入下一階段。逐字見 `docs/evidence/decisions/2026-11-02_model_effort_hard_stop_and_silent_cruise.md`。
<!-- BLOCK-END id=E12-P11A -->

<!-- BLOCK-BEGIN id=E12-P11B source=PROJECT_RULES.md@3a1a7c08 lines=511-511 sha256=74be73a4d98fc9e72f064de3a14b885cc04b8d26122ece3035af70e6ea5ffca8 bytes=339 -->
   - **收尾先於 Gate（執行組讀法，可被客戶推翻）**：本批安全收尾（merge、post-merge verification、SSOT 同步）在送出 Gate 訊息之前完成；Gate 訊息送出後，到客戶回覆前不做任何工作（與第 10 點「等待期間……既有安全收尾」bullet 的張力，已在該處加指標）。
<!-- BLOCK-END id=E12-P11B -->

<!-- BLOCK-BEGIN id=E12-S17P2 source=PROJECT_RULES.md@3a1a7c08 lines=1022-1022 sha256=1066967f100db4bedb1b960cbd202a4293dcd0cdfa98a2d44d2c60be0eff2950 bytes=386 -->
2. 「接續」／「接續＋讀取版本」：先 LIVE 讀 `CURRENT`，~~**回應開頭明示讀取版本與 `main`／PR `head_sha`**~~〔→ 2026-12-06 取代：讀取版本與 `main`／PR `head_sha` 寫入 #1296、PR 或 `docs/HANDOFF.md`，不在客戶聊天輸出（3.3 CURRENT）；「先 LIVE 讀 `CURRENT`」的讀取義務不變〕；禁憑記憶；基準落後須先對齊。
<!-- BLOCK-END id=E12-S17P2 -->

<!-- BLOCK-BEGIN id=E12-S17P6 source=PROJECT_RULES.md@3a1a7c08 lines=1026-1026 sha256=213e271c9ca5a5f4548fb24a8bb364f067ca6d90551aefdba8eea31c9ac779e0 bytes=789 -->
6. 總管每輪必列**立即／條件式／暫不接續**角色；~~固定極簡回報格式（首行燈號＋讀取版本＋`main` SHA；①～⑤＋接續通知）~~〔→ 2026-12-06 取代：角色分配與接續通知寫入 #1296／PR／`docs/HANDOFF.md`，不在客戶聊天輸出（3.3 CURRENT）〕。〔2026-12-06 指標：無法安排合法工作時須寫原因、責任人、恢復條件，見第 16 節第 1 點。〕〔2026-12-07 取代註（客戶核准 [`7469103945`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7469103945)）：等待須區分 AI2／GPT／本人／QA·CI·依賴／平台·證據；每筆保留原 ID、真正責任人、精確問題或證據、可獨立續行範圍與恢復點；切片驗收見第 16 節第 1 點。〕
<!-- BLOCK-END id=E12-S17P6 -->

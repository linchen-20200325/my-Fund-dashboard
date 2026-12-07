# P0 批 C：PROJECT_RULES 第 5 節 Model／Mode／Effort 與 3.1 ④ 取代前原文＋HANDOFF 三行（逐字搬移；NOT CURRENT）

來源：`PROJECT_RULES.md`／`docs/HANDOFF.md` @ 分支 `1a664d1c`。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行見原位（第 5 節 5.1 CURRENT 與第 11 點）；依據 `DEC-2026-12-07-01`、`DEC-2026-12-07-11`。


<!-- BLOCK-BEGIN id=R20-S31-T4 source=PROJECT_RULES.md@1a664d1c lines=202-202 sha256=97f8756c38ee6995501781ab550deaaf429eca94f5df66bf24ac7dd292646110 bytes=799 -->
| ④ | 模型／推理強度確實需要變更（含需要客戶手動切換模型；在開始該工作前通知，~~降低在安全停點提出，格式見第 5 節 5.1~~ → 調高照 5.1 通知；~~調低依 3.1 第 6 點／5.1 第 9 點，附在 Batch 完成那一則標示，不單獨出聲~~（⛔ 2026-10-25 supersede：升降皆停手，見 5.1 第 10 點；`DEC-2026-10-25-03`；有意識的政策變更，不是漏刪）（有意識的政策變更，不是漏刪；2026-10-23；決策者：客戶，`DEC-2026-10-23-04`））。**何時算「開始該工作前」**：以第 5 節 5.1 第 8 點的五種 Effort Gate 為準（2026-10-18 指標） | 客戶 2026-10-17 推理強度條款第 8 點（`DEC-2026-10-17-05`）；「含手動切換模型」＝文件組判讀，可被客戶推翻 |
<!-- BLOCK-END id=R20-S31-T4 -->

<!-- BLOCK-BEGIN id=R20-S31-L224 source=PROJECT_RULES.md@1a664d1c lines=224-224 sha256=81d818dd55926f0e86efc738d822d254f231af09c071701d99a6dfb8bea2543b bytes=434 -->
- 下一項工作開始前判斷推理強度需要~~調高或調低 → ④~~ → 調高 → ④；~~調低依 3.1 第 6 點／5.1 第 9 點，附在 Batch 完成那一則標示，不單獨出聲~~（⛔ 2026-10-25 supersede：升降皆停手，見 5.1 第 10 點；`DEC-2026-10-25-03`；有意識的政策變更，不是漏刪）（有意識的政策變更，不是漏刪；2026-10-23；決策者：客戶，`DEC-2026-10-23-04`）。
<!-- BLOCK-END id=R20-S31-L224 -->

<!-- BLOCK-BEGIN id=R20-S31-L246 source=PROJECT_RULES.md@1a664d1c lines=246-246 sha256=f555bbb7ba6934b17a2e5f53d3f3ddbef92016765204ff23f600b116f56c5c41 bytes=428 -->
- **主動出聲只有三種**：(1) 需要客戶裁示；(2) 觸發 Stop Gate（第 4 節）；(3) 模型／Effort 與目前不同（升或降皆然）、需客戶切換（第 5 節 5.1 第 10 點；~~必須提高~~ 2026-10-25 supersede）；(4) 〔已取代 2026-12-05：整個 Batch 完成不再對客戶出聲，證據寫 PR／SSOT，依 3.3 CURRENT〕。其餘全部靜默；沒有需要客戶採取行動就不傳訊息。
<!-- BLOCK-END id=R20-S31-L246 -->

<!-- BLOCK-BEGIN id=R20-S31-L247 source=PROJECT_RULES.md@1a664d1c lines=247-247 sha256=9a85f2d418cc32cbe16301c5fe0c75e68666d7c8f394fea684ee9ce199d569a5 bytes=743 -->
- **與第 1 點的對照（併讀；第 1 點 ④ 的「降低」半句與第 3 點正例末條已就地劃線改指標，其餘原文不動）**：(4) → ①；(1) → ③；(2) → ③（Stop Gate 本即須客戶裁示）；(3) → ④；~~但**只限提高**，降低改依 5.1 第 9 點以「標示可降」附在 (4) 那一則，不單獨出聲。~~（⛔ 2026-10-25 supersede：升降皆停手，依 5.1 第 10 點）資料可能被寫壞、GitHub 實況重大不一致等高風險異常屬 Stop Gate，落在 (2) 主動回報。其餘第 1 點 ② 的 blocker，讀作「需客戶採取行動才能繼續」時落入 (1)，否則不出聲、寫進 `docs/HANDOFF.md`（文件組判讀，可被客戶推翻；未經第二組驗證）。
<!-- BLOCK-END id=R20-S31-L247 -->

<!-- BLOCK-BEGIN id=R20-S5-INTRO source=PROJECT_RULES.md@1a664d1c lines=367-369 sha256=37ea91d136a1f791f80dea04a3cd5ef33e05d7ed9e66564813dee6c22b424224 bytes=1314 -->
**規則**：模型、模式、Effort 由總管依下一階段風險自主判斷，不問客戶；~~只有需要客戶手動切換時才通知，程序是：安全停點並存 checkpoint → 停止高成本工作 → 通知最多 3 行 → 等客戶回覆後從 checkpoint 繼續。降級建議只在完整 milestone 結束時提。~~ → 需要變更時的通知時機、格式與等待期間的做法，2026-10-17 起改依下方 **5.1**（`DEC-2026-10-17-05`）。產品、資料、投資語意的裁示不得包裝成模式切換。

（有意識的政策變更，不是漏刪；2026-10-17；決策者：客戶（2026-10-17 推理強度條款）。舊程序的用意 —— 不浪費高成本工作、在安全停點交接 —— 仍成立，已併入 5.1 第 4 點；被權衡掉的三處：(a)「通知最多 3 行」改為條款第 3 點的固定格式（標題一行＋四項）；(b)「降級建議只在完整 milestone 結束時提」改為：調高或調低都在開始該工作前通知（條款第 3 點），降低建議在安全停點提出（同日補充；安全停點比 milestone 結束更細，milestone 結束是安全停點之一）；(c)「停止高成本工作、等客戶回覆」只限需要調整強度的那項工作，不受影響的安全工作照常進行（條款第 7 點）。）
<!-- BLOCK-END id=R20-S5-INTRO -->

<!-- BLOCK-BEGIN id=R20-S5-P3 source=PROJECT_RULES.md@1a664d1c lines=388-398 sha256=f3a645eeb9c5d30856e1ddf80b2be9c7139b6081f2c82419097755944599e3ab bytes=427 -->
3. **需要調高或調低**：在開始該工作前主動通知客戶，固定格式：

   ```text
   🟡 建議調整推理強度
   - 目前：<目前強度>
   - 建議：<建議強度>
   - 原因：<一句話>
   - 調整後再開始：是／否
   ```

   ⚠️ **2026-10-18 狀態更新（不是漏刪）**：上方 🟡 格式為 2026-10-17 原格式，Gate 上由第 8 點取代；不再有獨立的適用情形。
<!-- BLOCK-END id=R20-S5-P3 -->

<!-- BLOCK-BEGIN id=R20-S5-P4 source=PROJECT_RULES.md@1a664d1c lines=400-401 sha256=58d848db2fb277bd9d556dfe0485116f2635ab64d238eada9983ae09b2919d17 bytes=728 -->
4. **等待期間**：只有需要調整強度的那項工作等客戶調整（必要時先在安全停點存 checkpoint，第 6 節）；其他不受影響的安全工作照常進行，不得因等待而全部停下。
   ⚠️ **2026-11-02 張力指標（本點原字保留；有意識的政策變更，不是漏刪；決策者：客戶，`DEC-2026-11-02-04`）**：客戶要求送出 Gate 後立即停下（客戶原字與「收尾先於 Gate」見 5.1 第 11 點）。執行組讀法（可被客戶推翻）：本點「安全工作照常進行」自此不再適用於 Gate 送出之後。舊表述的用意 —— 不因等待而浪費可安全完成的工作 —— 由「收尾先於 Gate」承接。見 5.1 第 11 點。
<!-- BLOCK-END id=R20-S5-P4 -->

<!-- BLOCK-BEGIN id=R20-S5-P8-GATE source=PROJECT_RULES.md@1a664d1c lines=408-419 sha256=f38f10a5bff76f7d4ccf9f30329fe545f0fba3143e0447e6645d6aaeaed9866b bytes=1086 -->
   - **Gate 上的處理**：先判斷下一完整工作階段需要 Low、Medium 還是 High。建議等於目前 → 靜默繼續，不回報、不停工。建議不等於目前（**調高或調低都算**）→ 開始下一階段前停下，不得先施工，只回覆下列格式；~~收到「改好了」後才開始下一完整工作階段~~ → 收到「已切換／可以開始」後才開始（第 11 點；有意識的政策變更，不是漏刪；2026-11-02；決策者：客戶，`DEC-2026-11-02-04`）：

     ```text
     ⏸️ 建議切換推理強度
     下一階段：___
     目前 Effort：___
     建議 Effort：Low / Medium / High
     原因：___
     ~~切換完成後請回覆「改好了」。~~
     ```

     ⚠️ 範本末行自 2026-11-02 改為「切換完成後請回覆「已切換／可以開始」。」，完整範本見第 11 點（有意識的政策變更，不是漏刪；2026-11-02；決策者：客戶，`DEC-2026-11-02-04`；舊用語的用意與取捨理由見 5.1 第 7 點範本下方的 2026-11-02 指標；可被客戶推翻）。
<!-- BLOCK-END id=R20-S5-P8-GATE -->

<!-- BLOCK-BEGIN id=R20-S5-P8-READ source=PROJECT_RULES.md@1a664d1c lines=421-421 sha256=ddc1b365238521b5ea151795a9b431a3995bf243fa03024fb1fef1ff7dd24073 bytes=561 -->
   - **與第 1、3、4、7 點併讀**：Gate 上一律用本點格式。工作途中如果複雜度改變（第 1 點末句），只重新判斷並記下；等到下一個安全停點（第 6 節），再當作 Gate (5) 用本點格式提出。第 4 點「其他不受影響的安全工作照常進行」不及於下一完整工作階段本身：該階段在~~收到「改好了」~~ → 收到「已切換／可以開始」（第 11 點；有意識的政策變更，不是漏刪；2026-11-02；決策者：客戶，`DEC-2026-11-02-04`）之前不得開始。
<!-- BLOCK-END id=R20-S5-P8-READ -->

<!-- BLOCK-BEGIN id=R20-S5-P8-MSE source=PROJECT_RULES.md@1a664d1c lines=425-425 sha256=40d0d16e704ebbc2ebe6d858d82def58a3d630a8ee9fa02cc10820048e1e5198 bytes=828 -->
   - ~~**Minimum Sufficient Effort（分級，沿用第 6 點反例的原意寫明）**：**Low** —— GitHub 狀態確認、文件同步、機械性修正、小型低風險且規格明確的工作；**Medium** —— 一般 UI/UX、單模組 bug fix、一般測試、低風險 wiring，以及不涉及核心投資語意的推理工作；**High** —— 只用於核心投資語意、公式／門檻、Risk Cap、資料層重大修改、Point-in-Time／look-ahead correctness、重大跨模組架構，或其他高風險 correctness。不得因為「High 比較強」就預設 High。~~ → 分級改以第 9 點為唯一版本（有意識的政策變更，不是漏刪；2026-10-23；決策者：客戶，`DEC-2026-10-23-04`；第 8 點獨有的 Risk Cap、Point-in-Time／look-ahead correctness 已併入第 9 點 High）。
<!-- BLOCK-END id=R20-S5-P8-MSE -->

<!-- BLOCK-BEGIN id=R20-S5-P9-LV source=PROJECT_RULES.md@1a664d1c lines=430-430 sha256=ff4b5a8dc15f2022386c879b3363b500f89b68f45d0c0d1038f0ddfcfc57b46b bytes=822 -->
   - **分級（唯一版本；第 8 點分級已劃線指向本點）**：**Low** ＝ GitHub 狀態確認、HANDOFF／BACKLOG／DECISIONS 同步、純文件、機械式修正、小型低風險、規格完全明確；**Medium** ＝ 一般 UI/UX 實作、單模組 bug fix、一般測試、低風險 wiring、有推理需求但不改核心投資語意；**High（僅必要時）** ＝ 核心投資計算／投資語意、跨模組高風險修改、L3 data layer（客戶用語；本 repo 分層（`CLAUDE.md` §8.2）資料層為 L1 Repository，讀作 L1；UI（L3）不因此升 High。總管讀法，可被客戶推翻）、Risk Cap、Point-in-Time／look-ahead correctness（以上兩項沿用第 8 點原列）、新資料來源、新金融公式、不可逆變更、大規模刪除／遷移、高風險 SSOT 收斂。
<!-- BLOCK-END id=R20-S5-P9-LV -->

<!-- BLOCK-BEGIN id=R20-S5-P9-DOWN source=PROJECT_RULES.md@1a664d1c lines=432-432 sha256=59486455271155ca7335ea70a57ef05b832f48c092d7c737572425b98a994291 bytes=379 -->
   - ~~**主動降級義務**：High 工作完成後，下一批若只是 docs sync、HANDOFF、GitHub verification、小型測試、機械式 cleanup，應在 Batch 完成那一則主動標示可降到 Medium 或 Low；禁止無必要長期維持 High。~~ ⛔ 2026-10-25 supersede：降級亦停手等客戶調整，見第 10 點（有意識的政策變更，不是漏刪）。
<!-- BLOCK-END id=R20-S5-P9-DOWN -->

<!-- BLOCK-BEGIN id=R20-S5-P9-REL source=PROJECT_RULES.md@1a664d1c lines=433-433 sha256=4159f66d152bca9aa8ffdaf328df04fb1f4e926ba89175af563c3202634628b8 bytes=653 -->
   - **與第 7、8 點的關係**：~~第 8 點「建議不等於目前（調高或調低都算）→ 開始下一階段前停下……收到『改好了』後才開始」~~ → **調高**照舊停下等客戶確認（與上方強制升級通知同向）；**調低**改為標示建議、不停工（有意識的政策變更，不是漏刪；日期 2026-10-23；決策者：客戶。舊表述的用意 —— 讓客戶掌握 Effort 不一致 —— 仍成立；被權衡掉的是「調低也要停工等回覆」，客戶改要求靜默巡航、降級只需標示）。第 8 點其餘（Gate 定義、不得在施工途中要求切換）照舊有效。
<!-- BLOCK-END id=R20-S5-P9-REL -->

<!-- BLOCK-BEGIN id=R20-S5-P10-H source=PROJECT_RULES.md@1a664d1c lines=435-435 sha256=a27c3e0eef0eb7e91254cc5f8fa3e0a4f9b1b0b4e618f59f00c618ca0cccc084 bytes=169 -->
10. **Model × Effort Change Gate（客戶 2026-10-25 永久裁示，`DEC-2026-10-25-03`；supersede 第 8 點與第 9 點的「調低只標示、不停工」讀法）**
<!-- BLOCK-END id=R20-S5-P10-H -->

<!-- BLOCK-BEGIN id=R20-S5-P10-UP source=PROJECT_RULES.md@1a664d1c lines=438-451 sha256=a1d786b5218f352dfab045e9f9eb55ea9706552cb14ee0553886e5ccceca6cc9 bytes=960 -->
    - **Model 或 Effort 需要升級（或其他必要手動調整）→ 受影響角色／任務在開始該完整工作階段前停手**，依下列格式通知客戶，回覆用語與停手範圍依第 11 點（`DEC-2026-11-02-04`；2026-12-07 起以能力足夠靜默續行取代降級亦停手，`DEC-2026-12-07-01`）：

     ```text
     ⏸️ 建議切換 Model／推理強度
     下一階段：<工作名稱>
     目前 Model：<目前>
     建議 Model：<建議>
     目前 Effort：<目前>
     建議 Effort：<建議>
     原因：<一句話>
     ~~切換完成後請回覆「改好了」。~~
     ```

     ⚠️ 範本末行自 2026-11-02 改為「切換完成後請回覆「已切換／可以開始」。」，完整範本見第 11 點（有意識的政策變更，不是漏刪；決策者：客戶，`DEC-2026-11-02-04`；舊行的用意與取捨理由見 5.1 第 7 點範本下方的 2026-11-02 指標；可被客戶推翻）。
<!-- BLOCK-END id=R20-S5-P10-UP -->

<!-- BLOCK-BEGIN id=R20-S5-P10-MX source=PROJECT_RULES.md@1a664d1c lines=461-461 sha256=e20509aee3dee6d57d1a0d43b199ab33ab32c6185d68ecd0145cece9178dcd2d bytes=255 -->
   - **工作類型矩陣是預設基準，不是硬綁**：每個完整工作階段仍必須依實際內容、風險與複雜度重新判斷；現場判斷與矩陣不同時，以現場最低足夠判斷為準，並依上方 Gate 停手請客戶切換。
<!-- BLOCK-END id=R20-S5-P10-MX -->

<!-- BLOCK-BEGIN id=R20-S5-P10-OLDROW source=PROJECT_RULES.md@1a664d1c lines=477-477 sha256=0f581d94db15bdb55cb248c04d45e65a13c83a42b063f6ca4a2eae73796dc161 bytes=779 -->
     ~~舊列「OAuth／Google Sheet／跨模組架構、複雜 correctness、重要資料流 ｜ Opus 5.5 ｜ Medium ｜ 涉及安全、跨模組或複雜狀態時才升 Opus」~~ → 由上方「一般 OAuth／Google Sheet 實作…」（Sonnet 5.5／Medium）與「複雜 OAuth／資安決策…」（Opus 5.5／Medium）兩列取代（有意識的政策變更，不是漏刪；2026-10-26；決策者：客戶，`DEC-2026-10-25-03` 補記）。舊列的用意（安全相關工作不輕忽）仍成立，已由「複雜 OAuth／資安決策」列與下方第 2 條承接；被權衡掉的是「看到 OAuth／Google Sheet／跨模組關鍵字就預設升 Opus」。舊列全文保留於 `docs/evidence/decisions/2026-10-25_effort_change_gate_both_directions.md`（劃線）。
<!-- BLOCK-END id=R20-S5-P10-OLDROW -->

<!-- BLOCK-BEGIN id=R20-S5-P10-R4 source=PROJECT_RULES.md@1a664d1c lines=484-484 sha256=ad46539242df864abdf894ccbb87f8c3317f7ae86a8253ef92d3bfafff970d7c bytes=201 -->
     4. **只有工作「性質改變」才重判**；CI／push／PR 狀態、等待、merge 不算（同上方「不觸發 Gate」）。配置有變（升或降）一律依上方 Change Gate 停手。
<!-- BLOCK-END id=R20-S5-P10-R4 -->

<!-- BLOCK-BEGIN id=R20-S5-P10-SAVE source=PROJECT_RULES.md@1a664d1c lines=488-488 sha256=2683acf0b86e7aa052f0d66d695da51cce3286b89ce91286dffe032d8e4f33ca bytes=309 -->
     **節省策略**：平常不以 Opus 為日常預設（一般開發用 Sonnet，機械工作用 Haiku）；Effort 採最低足夠值；工作變簡單時重新判斷並停手提醒降級；不為 CI 等短暫狀態頻繁切換；目標是降低不必要的 token／使用量，不是犧牲 correctness。
<!-- BLOCK-END id=R20-S5-P10-SAVE -->

<!-- BLOCK-BEGIN id=R20-HO42 source=docs/HANDOFF.md@1a664d1c lines=42-42 sha256=5c8e23b395178f2b95b5add4e407f98fe25ccc7605771eb950ca4ba3ebeb8bad bytes=159 -->
## 2. 唯一 NEXT：BL-0545 真實覆蓋率合法輸入 Gate（BLOCKED：等使用者合法輸入；`DEC-2026-11-12-02` 維持暫停，不要求提供輸入）
<!-- BLOCK-END id=R20-HO42 -->

<!-- BLOCK-BEGIN id=R20-HO71 source=docs/HANDOFF.md@1a664d1c lines=71-71 sha256=b0def2752c9c087ced42d849c7df194c94a4af4d9053a6c29f62979fb74ec016 bytes=315 -->
- 狀態詞：CI_SUCCESS（有跑且成功）／CI_FAILED（有跑且測試失敗）／CI_BLOCKED_BILLING（Billing 拒絕啟動，需某 exact head 證據）／CI_NOT_VERIFIED（證據不足）。不得用舊 SHA 綠燈抵充新 head、不得放寬 CI 或改 runner／帳務預算；BL-0545 仍唯一全域 NEXT。
<!-- BLOCK-END id=R20-HO71 -->

<!-- BLOCK-BEGIN id=R20-HO87 source=docs/HANDOFF.md@1a664d1c lines=87-87 sha256=265e5dba2160670ce9d1837907b7253924fb22d21afd258e9b423986f6c1daaf bytes=303 -->
- **本文不是新全域 NEXT：** BL-0545 仍是既有唯一全域 NEXT；本段只保存本次客戶對 P0 工作優先序和有限唯讀稽核的指示。資料庫／UI 正式施工須沿正式授權；不可由本段推導已核准新 Schema、provider、來源、金融計算或新 UI 頁接線。
<!-- BLOCK-END id=R20-HO87 -->

<!-- BLOCK-BEGIN id=R20-HO74 source=docs/HANDOFF.md@1a664d1c lines=74-74 sha256=3bff9ac8b3512708c7fb4c2a8f769e68c71dc360baf9b63ea1843ec33efacde1 bytes=1484 -->
- BL-0545（BLOCKED，不要求客戶提供真實資料）仍是該具名任務的全域 NEXT，**只限制該任務**；其他已授權的合法 READY 工作由 AI2 依五線動態分配，不因它等待，也不因此新增授權（客戶 [`7483545862`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7483545862)）。**進度分類（2026-12-07 快照，使用前重查 GitHub）**：已合併＝#1417 與先前 P0 批；在途（皆 Draft，待 O／D／G 與 CI）＝文件 #1418／#1419／#1425；程式／測試 #1420（F5 ① 私人母集純函式，未掛載）、#1421（暗色切片）、#1422（純守衛批）；研究 #1423／#1424（r06 §10 替代來源矩陣與 TWSE／MOPS probe readout，不接入）；待裁／未放行＝原 HOLD（#1344／#1389／F1-S2／D2）與各具名 Gate。**五頁現況（2026-12-07；快照，使用前重查 GitHub）**：目標頁集合＝📊 市場／🎯 標的／💼 持有／👤 我的／🗂 資料與設定（客戶 [`7471691818`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471691818)）；main `IA_PAGES` 已為此五頁（#1404；「我的」可見不可進、🤖 頁已移除）；市場頁 8:4＋頁底靜態 OneBrain 槽（#1410／#1411，不是 AI 接線）；theme_pref 純邏輯未掛載（#1413）；[A] 未完成，不宣稱五頁完整交付；2026-11-17 舊逐頁快照見 `docs/evidence/new_ui2_five_page_status_2026_11_17.md`（歷史）。
<!-- BLOCK-END id=R20-HO74 -->

<!-- BLOCK-BEGIN id=R21-L204 source=PROJECT_RULES.md@69a3b6ed lines=204-204 sha256=a07317883f3b8cc7d1151955b95f3236ac0bf7c8639f5f01ad7e93fce2d685fa bytes=371 -->
- **④ 為什麼另列、不歸入 ③**：推理強度條款第 7 點寫明等待調整期間不受影響的安全工作照常進行，也就是它**不一定**擋住工作繼續；歸入 ③ 會被讀成「發了就要停下等」。故依該條款第 8 點（「屬於允許主動回報的情況」）另列為第四種。（文件組判讀，可被客戶推翻。）
<!-- BLOCK-END id=R21-L204 -->

<!-- BLOCK-BEGIN id=R21-L205 source=PROJECT_RULES.md@69a3b6ed lines=205-205 sha256=b0898b4c357342077eb591274032c9946ad0a8536607a38ac31cb9b7d5e907c5 bytes=507 -->
  ⚠️ **2026-11-02 張力指標（本段原字保留；有意識的政策變更，不是漏刪；決策者：客戶，`DEC-2026-11-02-04`）**：客戶要求送出 Gate 後立即停下（客戶原字與「收尾先於 Gate」見 5.1 第 11 點）。執行組讀法（可被客戶推翻）：本段「安全工作照常進行」自此不再適用於 Gate 送出之後。舊表述的用意 —— 不因等待而浪費可安全完成的工作 —— 由「收尾先於 Gate」承接。見 5.1 第 11 點。
<!-- BLOCK-END id=R21-L205 -->

<!-- BLOCK-BEGIN id=R21-L305 source=PROJECT_RULES.md@69a3b6ed lines=305-305 sha256=145041004108a197b2e842d03dc3f6c6803ea65db0b40e8115519c200cc4181c bytes=638 -->
**適用關係**：3.3 是操作入口，收緊而不取代 3.1／3.2；3.1 的已授權範圍、每批最多 3 項、揭露、~~固定一行~~（→ 2026-12-06：依本段「固定行處置」）與 3.2 的批次格式仍按各條適用。Effort 切換只走 5.1 CURRENT 入口；3.1／5.1 舊文中「調低只標示、不停工」已 superseded: `DEC-2026-10-25-03`；「Gate 送出後安全工作照常進行」不再適用，依 `DEC-2026-11-02-04` 立即停下。其餘原文與裁示證據保留，不把整節標成失效。BL-0538／BL-0541 歷史搬移仍為 PENDING-GATE，本次沒有搬移、刪除或更改 hash 保全鏈。
<!-- BLOCK-END id=R21-L305 -->

<!-- BLOCK-BEGIN id=R21-L530 source=PROJECT_RULES.md@69a3b6ed lines=530-530 sha256=24767098c6ae34f3bf8116e372a4814efdec35156c24b76122fba435a752d7cd bytes=513 -->
3. **Model／Effort Change Gate**：回「🟡 需要客戶操作：是」＋建議切換到 <Model>／建議 Effort <Low／Medium／High>／原因一句話／~~切換完成後請回覆「改好了」~~ → 切換完成後請回覆「已切換／可以開始」，送出後立即停下（5.1 第 11 點；有意識的政策變更，不是漏刪；2026-11-02；決策者：客戶，`DEC-2026-11-02-04`；舊用語的用意與取捨理由見 5.1 第 7 點範本下方的 2026-11-02 指標；可被客戶推翻）。
<!-- BLOCK-END id=R21-L530 -->

<!-- BLOCK-BEGIN id=R21-L108 source=PROJECT_RULES.md@69a3b6ed lines=108-108 sha256=dbe212c91c98b7e43122c6c3d2d408414fe7433fca26f99e5990539b8f816c23 bytes=276 -->
| Model／Minimum Sufficient Effort | 第 5 節 5.1（`DEC-2026-10-17-05`）；Change Gate 現行：5.1 第 10 點（`DEC-2026-10-25-03`）＋第 11 點 Hard-Stop（`DEC-2026-11-02-04`：含模式、送出 Gate 後立即停下、回覆「已切換／可以開始」才續） |
<!-- BLOCK-END id=R21-L108 -->


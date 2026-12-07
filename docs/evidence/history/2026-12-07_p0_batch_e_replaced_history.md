# P0 批 E：PROJECT_RULES／HANDOFF 取代前原文（逐字搬移；NOT CURRENT）

來源：各檔 @ `041536b9`（main）。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行見原位；依據 `DEC-2026-12-07-13`。


<!-- BLOCK-BEGIN id=E26-PR-L179 source=PROJECT_RULES.md@041536b9 lines=179-179 sha256=b5621936c00c7d6bf2f4b6b3a330f67472c640ed620d0fc4b3ffc172b885c57c bytes=619 -->
1. **巡航只在已指派或已核准的範圍內**。〔取代 `DEC-2026-12-07-10`〕已核範圍內的下一批由總管自主派工，派工本身即指派，不再逐批等客戶指令（第 4 節自主裁決入口 (8)、`DEC-2026-12-07-06`；`CLAUDE.md` §-1 保護區原文不動，此為本檔現行讀法，總管讀法，可被客戶推翻）；範圍外或未核項仍不得自行開新工作；可自行進入的下一批須同時符合交接本 2026-10-08〈有限自主巡航〉的條件（第五條，約 :4445-4450），每批最多 3 項，不得自行新增 roadmap、功能、重構或改善項目。
<!-- BLOCK-END id=E26-PR-L179 -->

<!-- BLOCK-BEGIN id=E26-PR-L227 source=PROJECT_RULES.md@041536b9 lines=227-227 sha256=6aac09d7c2271fc2cc4108c3e9e7008355a0162372dd2d977fe52b605c6098b7 bytes=165 -->
- 可自行處理的安全工作直接繼續，每批最多 3 項；巡航只在已指派或已核准範圍內（本節「限定」第 1 條、`CLAUDE.md` §-1）。
<!-- BLOCK-END id=E26-PR-L227 -->

<!-- BLOCK-BEGIN id=E26-PR-L304 source=PROJECT_RULES.md@041536b9 lines=304-304 sha256=43c9a5620392b088171b4d3d3b61f623a92ddff71d1f6bca553d23a1582743ae bytes=750 -->
**適用關係**：3.3 是操作入口，收緊而不取代 3.1／3.2；3.1 的已授權範圍、每批最多 3 項、揭露、固定行處置（依本段「固定行處置」）與 3.2 的批次格式仍按各條適用。Effort 切換只走 5.1 CURRENT 入口；3.1／5.1 舊文中「調低只標示、不停工」已非現行（先 `DEC-2026-10-25-03`，現由 `DEC-2026-12-07-01` 取代）；「Gate 送出後安全工作照常進行」不再適用；Gate 送出後只停受影響角色／任務，無依賴的合法角色照行（`DEC-2026-11-02-04`、`DEC-2026-12-07-01`）。其餘原文與裁示證據保留，不把整節標成失效。BL-0538／BL-0541 歷史搬移仍為 PENDING-GATE，本次沒有搬移、刪除或更改 hash 保全鏈。
<!-- BLOCK-END id=E26-PR-L304 -->

<!-- BLOCK-BEGIN id=E26-PR-L215 source=PROJECT_RULES.md@041536b9 lines=215-215 sha256=d5e942d65ea12745bd71f125fd56ffc57c66266e0851bf05bc0bb2f81fbe4155 bytes=868 -->
- harness 或系統的自動回饋，本身不構成回報理由。包括 stop hook 提示未追蹤檔或要求 commit／push、「使用者一段時間沒收到訊息」的提醒、背景任務完成通知、PR 的 CI 或 subscription 事件。照事件做該做的事，例如三條 check-run 的 `conclusion` 皆 success、且 `CLAUDE.md` §-2.A 第 6 款 (a)～(d) 都滿足時才 merge；此外不另對客戶出聲。但事件內容若命中第 1 點 ②／③／④，例如 CI 紅燈且無法安全自修、`PROCESS.md` §5 停機門檻、GitHub 實況重大不一致，照該款立即回報；本條只說明「事件到達」這件事本身不是回報理由。（2026-10-17 增補；決策者：AI 總管，依客戶 2026-10-17 治理整理指示；總管讀法，可被客戶推翻；只把既有第 2 點的射程寫明白，沒有新增出聲情形。）
<!-- BLOCK-END id=E26-PR-L215 -->

<!-- BLOCK-BEGIN id=E26-PR-L643 source=PROJECT_RULES.md@041536b9 lines=643-643 sha256=05e34b5fb6c48388c30b26cd01f8999bf06c71802bb2f6c399fbf3fd9137f1ef bytes=897 -->
  2. **前置條件不得省**：「**四條件**」＝本節「PR 與 merge」首條所列（稽核過必修 0、CI 三條 check-run 逐條 `conclusion` 為綠〔不看 `mergeable_state`；逐項清單見附錄 A §-2.A 第 6 款〕、改動範圍與派工單相符、PR 說明無 session 網址），任一不成立不得 merge；另須：強制驗證機制、接線驗證（Wiring Test）、測試自身可執行性（Test Liveness）照跑（附錄 B §4）；稽核依風險分級（`DEC-2026-10-16-05`／`-06`；低風險由總管自驗屬總管讀法，可被客戶推翻；治理規則、data semantics、investment meaning 等級以上須真正獨立稽核）；**跳過任一前置條件＝屬未經授權的不可逆操作，必須停下請示**；**實作者不得自己驗收自己，QA／UAT 為獨立 subagent**（附錄 A §-1.5.1、附錄 B §8）；測試只被 skip 不算過。
<!-- BLOCK-END id=E26-PR-L643 -->

<!-- BLOCK-BEGIN id=E26-PR-L527 source=PROJECT_RULES.md@041536b9 lines=527-527 sha256=c91ca81eb19063ab3b3099363b3c144a8ed7d65a4c0279e03bec6f6216882de3 bytes=345 -->
1. **停止必報**：因任何原因停止工作，立即回覆「🔴 需要客戶回覆：是」＋停止原因（一句話，觸發哪個 Stop Gate）／目前停在哪裡（PR／branch／task／batch／commit）／需要客戶決定什麼（只列真正需裁示者）／建議選項（A／B 附推薦）／收到什麼回覆後可繼續。
<!-- BLOCK-END id=E26-PR-L527 -->

<!-- BLOCK-BEGIN id=E26-PR-L530 source=PROJECT_RULES.md@041536b9 lines=530-530 sha256=3b6a8e2edc30a8c27cdaf4c4523fb662823da06b0b8e4e9d45919121a9e42a3d bytes=444 -->
4. **禁止**：突然停止無訊息；只說「等待回覆」不說等什麼；把 CI 等待誤當客戶 Stop Gate；已有既定規則可自行判斷卻丟回客戶；一般問題未先依 GitHub SSOT／本檔／`docs/DECISIONS.md`／ChatGPT 協作助手處理就停下。核心：能自行繼續就繼續；真的要停就一定明講。 📌 自主裁決見 `PROJECT_RULES.md` 第 4 節自主裁決入口（GOV-NOTE-1；唯一權威）。
<!-- BLOCK-END id=E26-PR-L530 -->

<!-- BLOCK-BEGIN id=E26-PR-L831 source=PROJECT_RULES.md@041536b9 lines=831-831 sha256=07c6313ade944110a1c4afb0d0abd3976efe83cff92bc9cfecbae5b08e1d2823 bytes=663 -->
1. **最小充分 audit**：文件、小修、純 UI、metadata、低風險 deterministic change 最多 1 組獨立 audit；一般跨模組但不涉及核心投資語意，1 組即可。只有下列高風險項才考慮第 2 組：Risk Cap、投資核心判定、source precedence、canonical data contract、canonical identity migration、valuation methodology、FX cutoff、公式／門檻、credential／security、不可逆資料遷移、frozen SSOT amendment。禁止因「多驗比較安心」固定派 3～5 組。audit 發現問題：原實作組修正後，原 audit 或 1 組獨立複驗即可；除非出現新的高風險範圍，不得無限追加。
<!-- BLOCK-END id=E26-PR-L831 -->

<!-- BLOCK-BEGIN id=E26-PR-L957 source=PROJECT_RULES.md@041536b9 lines=957-957 sha256=aa028eba668265dd8b5b1b90130edb772c7c8fc8774cc220dea719ce41ac7713 bytes=2607 -->
   〔2026-12-06 取代註（沿原 ID，不新增章節；GPT 釐清 [`7459722211`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459722211)；AI2 分配 [`7459831636`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459831636)）：**階段定義與 READY 條件的唯一落點在本點。**來源身份如實標明：下列五階段順序為 GPT 擬稿、經客戶轉交（存檔 [`7459424491`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459424491)），**不是客戶親筆原話**；r05 核准引原錨 [`7454800534`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7454800534)；階段 5 延後引客戶原話 [`7459078780`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459078780)。**階段 1**＝治理／適用契約整理，以及 O／G／D 適用驗收、AI2 親核、GPT 內容核對成立 → **階段 2**＝合法產品切片 → 切片完成且適用工程證據成立 → **階段 3**＝產品整體驗收 → 原真資料／真 UI／OneBrain／金融／安全／Cloud 等適用驗收及正式授權 → **階段 4**＝交付上線驗收 → 正式交付完成後才進 **階段 5**＝非必要歷史清理（仍須原刪除 Gate；不是刪除授權）。階段不取消在途安全收口、必要維護或獨立研究，也不禁止各切片同步完成適用 QA；不得跳過具名 Gate、全域 Stop 或 Change Hard-Stop；無須重複啟動令，不等無關 HOLD。**READY**＝當前階段允許、權限、依賴、Gate、容量五項同時成立；階段 1 期間產品實作線暫緩（出處 GPT [`7456716409`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7456716409)）〔直接出處為 GPT [`7459722211`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459722211)；[`7456716409`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7456716409) 為客戶追加驗收要求，字面未寫「暫緩」〕，恢復條件＝階段驗收成立，不撤永久自主原則。**無法安排合法工作時**（含「暫不接續／暫不補位」）須同列實際原因、責任人、恢復條件，寫入 #1296／PR／`docs/HANDOFF.md`，不得只宣告等待（客戶原話 [`7459424491`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459424491)〈二〉）。當前階段屬動態事實，只在 `docs/HANDOFF.md` 寫一行並附證據。本註不新增授權、不降任何 Gate。〕
<!-- BLOCK-END id=E26-PR-L957 -->

<!-- BLOCK-BEGIN id=E26-PR-L313 source=PROJECT_RULES.md@041536b9 lines=312-312 sha256=ae82801db4fa9f404d70ee6b788c38c5e0e974c35c837b1ff240e258549a70d3 bytes=49 -->
2. 🔴 真 blocker，而且無法自行繼續。
<!-- BLOCK-END id=E26-PR-L313 -->

<!-- BLOCK-BEGIN id=E26-PR-L262 source=PROJECT_RULES.md@041536b9 lines=263-263 sha256=27d167b895602d1dea8b607bfe339153f24baa46f7c0e8a37e8fcf07ee38c29e bytes=81 -->
4. **真正 blocker**：無法安全自行解決，且會實際阻止下一步。
<!-- BLOCK-END id=E26-PR-L262 -->

<!-- BLOCK-BEGIN id=E26-HO52 source=docs/HANDOFF.md@041536b9 lines=52-52 sha256=984a3cb7332888d684894b6582a4c6387964620844a23fca2a56d1e735f024fd bytes=638 -->
- **分工**（`DEC-2026-11-07-04`；舊分工句已 superseded，原文見 history 快照）：專案 AI／Claude Code 承接施工、測試、非作者獨立 QA、PR 修復、最新 head CI 查核、符合既有 Auto-Ship Gate 後的 merge、post-merge 驗證與 HANDOFF 更新，作者不可自任獨立稽核者；ChatGPT 負責產品／架構／UI／金融語意／資料契約／需求與提示語，不再主導 QA 或 merge；所有 Gate 照舊，非降低標準。每批最多三項安全工作；不得為消除待辦擅改 frozen 44／57／CONSTITUTION、金融 Grade、資料來源、OAuth、Risk Cap、OneBrain 或 Phase 7。
<!-- BLOCK-END id=E26-HO52 -->

<!-- BLOCK-BEGIN id=E26-HO77 source=docs/HANDOFF.md@041536b9 lines=77-77 sha256=031842ce2bf58a06bfad36a5d5c978730edbb43010681fb97500670dc7a2fa45 bytes=549 -->
- 其餘候選（BL-0532 殘餘、BL-0548 ②～⑦、BL-0542 G-1～G-5、BL-0547、~~D2 R-ID-1／R-NAV-1~~（2026-11-13 契約文字已核，`DEC-2026-11-13-06`）、~~R-NAV-2／R-NAV-5~~（2026-11-14 契約文字已核，`DEC-2026-11-14-07`；R-NAV-3 採 B 暫緩；其餘 13 列仍待〔2026-11-18：R-NAV-4 已核准 `DEC-2026-11-17-06`，其餘 12 列〕）、🔍 線框 Q1～Q9（Q1／Q7／Q8／Q9 方向已裁，其餘仍待）、找基金／設定／AI 頁）全部需客戶裁示，不列為可施工；每批最多三項，不為湊數。
<!-- BLOCK-END id=E26-HO77 -->

<!-- BLOCK-BEGIN id=E26-HO74 source=docs/HANDOFF.md@041536b9 lines=74-74 sha256=00f935780cbd4652a2b4b7301f07ac76d4915ebfe46168bb6996004366f1d4cb bytes=1856 -->
- BL-0545（BLOCKED，不要求客戶提供真實資料）只是該具名任務（真實覆蓋率）的區域 blocker，**只限制該任務**，不使其他已授權工作停工；其他已授權的合法 READY 工作由 AI2 依五線動態分配，不因它等待，也不因此新增授權（客戶 [`7483545862`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7483545862)）。**進度分類（2026-12-07 快照，使用前重查 GitHub）**：已合併＝#1417、#1418（r06 取代整合）、#1419（D-F3 取代）、#1420（F5 ① 私人母集純函式，未掛載）、#1421（暗色切片）、#1422（純守衛批）、#1423／#1424（研究：r06 §10 替代來源矩陣與 TWSE／MOPS probe readout，不接入）、#1426（提醒事件層×F5 私人完整度整合測試）、#1427（appearance_note 暫時字樣替換）與先前 P0 批；在途（Draft，待 O／D／G 與 CI）＝文件 #1425；程式 #1428（filter_keep 接線，D-F3）；待裁／未放行＝原 HOLD（#1344／#1389／F1-S2／D2）與各具名 Gate。**五頁現況（2026-12-07；快照，使用前重查 GitHub）**：目標頁集合＝📊 市場／🎯 標的／💼 持有／👤 我的／🗂 資料與設定（現行唯一產品目標 r06 [`7479211156`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7479211156)；客戶 [`7471691818`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471691818)）；main `IA_PAGES` 已為此五頁（#1404；「我的」可見不可進、🤖 頁已移除）；市場頁 8:4＋頁底靜態 OneBrain 槽（#1410／#1411，不是 AI 接線）；theme_pref 純邏輯未掛載（#1413）；[A] 未完成，不宣稱五頁完整交付；2026-11-17 舊逐頁快照見 `docs/evidence/new_ui2_five_page_status_2026_11_17.md`（歷史）。
<!-- BLOCK-END id=E26-HO74 -->

<!-- BLOCK-BEGIN id=E26-PR-L108 source=PROJECT_RULES.md@71f1eee0 lines=108-108 sha256=4fdb12746ca7ad1ab1c06c188499e1a2df1484a1429706f80a0b4eebb78e74d8 bytes=294 -->
| Model／Minimum Sufficient Effort | 第 5 節 5.1（`DEC-2026-10-17-05`）；Change Gate 現行：5.1 第 10 點（`DEC-2026-10-25-03`）＋第 11 點 Hard-Stop（`DEC-2026-11-02-04`：含模式、送出 Gate 後受影響角色／任務停下、回覆「已切換／可以開始」才續） |
<!-- BLOCK-END id=E26-PR-L108 -->

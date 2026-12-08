# BACKLOG BL-0538／0541／0486／0487／0560／0565／0552 取代前原文（逐字搬移；NOT CURRENT）

來源：`docs/BACKLOG.md` @ main `aaa3516c`。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行見原列；僅作無損追溯（c7519579165／c7519815223）。

<!-- BLOCK-BEGIN id=BL0538-STATUS source=docs/BACKLOG.md@aaa3516c lines=502-502 sha256=23284336593a856df4d6d85615214f866ff3e74b7bc59c16114f3cd9306482a3 bytes=688 -->
待客戶裁示（登記不構成動工授權）〔2026-12-06 取代註（原文不改）：方案 B 已核准（客戶 [`7459745552`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7459745552)），限原範圍；附錄 A／B／C 不延伸，仍待裁示或保留原位（GPT [`7466712611`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7466712611)）；BL-0541 (c) 不自動放行〕〔2026-12-07 措辭校正（O P1，追加；原註不改）：附錄 A／B／C 依 GPT 原文＝保留原位、暫不搬；日後須具名安全方案與原必要核准才評估，上註「仍待裁示」讀作此義，不改變效力〕
<!-- BLOCK-END id=BL0538-STATUS -->

<!-- BLOCK-BEGIN id=BL0538-NEEDS source=docs/BACKLOG.md@aaa3516c lines=502-502 sha256=48f9f627e137c24e7f78c585bc4652c5720cbf5497082641e138c098d4ab362a bytes=187 -->
| 客戶確認讀法；若否決，history 檔與 0.5 舊文可由 `docs/evidence/history/` 逐字還原 | 待客戶確認；否決時依 history 逐字還原 | 是（確認讀法） <br>
<!-- BLOCK-END id=BL0538-NEEDS -->

<!-- BLOCK-BEGIN id=BL0541-A source=docs/BACKLOG.md@aaa3516c lines=504-504 sha256=0f43d0c965dd0c6c27d3d93d8c7996b254ff1099171aa3d77d4e7f547307cd71 bytes=105 -->
(a) `PROJECT_RULES.md` 3.1／3.2／3.3 三份「允許主動回報」清單合併為單一現行規則、
<!-- BLOCK-END id=BL0541-A -->

<!-- BLOCK-BEGIN id=BL0541-GATE source=docs/BACKLOG.md@aaa3516c lines=504-504 sha256=4f474f0671ad8fe6b20e6f28435cc1c3f45bbbba94da71b6d5c980f7f2206c37 bytes=134 -->
| 客戶確認 BL-0538 讀法後再做 (a)(b)(f)(g)；(c) 需客戶 amendment 同意 | 待 BL-0538 裁示；不得夾帶進其他批 |
<!-- BLOCK-END id=BL0541-GATE -->

<!-- BLOCK-BEGIN id=BL-0486-STATUS source=docs/BACKLOG.md@aaa3516c lines=456-456 sha256=2809ea6da32bbb794970c1f84c6d80816b8e896afb5993cad2e040dab71e9c94 bytes=189 -->
open（`superseded:` 舊頁名工作項——⚖️ 資產配置／💼 我的持股已併入 💼 我的資產，`DEC-2026-10-29-06`；是否關閉或改寫待客戶決定，見 BL-0541）
<!-- BLOCK-END id=BL-0486-STATUS -->

<!-- BLOCK-BEGIN id=BL-0487-STATUS source=docs/BACKLOG.md@aaa3516c lines=457-457 sha256=2809ea6da32bbb794970c1f84c6d80816b8e896afb5993cad2e040dab71e9c94 bytes=189 -->
open（`superseded:` 舊頁名工作項——⚖️ 資產配置／💼 我的持股已併入 💼 我的資產，`DEC-2026-10-29-06`；是否關閉或改寫待客戶決定，見 BL-0541）
<!-- BLOCK-END id=BL-0487-STATUS -->

<!-- BLOCK-BEGIN id=BL0560-A source=docs/BACKLOG.md@aaa3516c lines=523-523 sha256=bde589bb2054b703982c2a73459df581cb466b2705d7cdf282adc3b89b7aba7c bytes=491 -->
**(a) ⚙️ 設定的 OneBrain 說明與 `docs/v2/67` §6.1 local summary 差額**：§6.1 只批准 🌍／💼／🔍 每頁至多一個，⚙️ 若要顯示獨立 OneBrain 說明須先做契約差額／Gate；未授權前只顯示 deterministic 健康度說明。（【2026-12-08 精確化】此指 67 舊 §6.1（入口形式已由 r06 §2／§6 取代）；現行承接見 67 §6.1 新標題「OneBrain 輸出的頁面承接」；本註記不改狀態、不改裁示、不刪原文）
<!-- BLOCK-END id=BL0560-A -->

<!-- BLOCK-BEGIN id=BL0565-MAIN source=docs/BACKLOG.md@aaa3516c lines=528-528 sha256=7669db6faf012f7208ef1e9a4d74e4c1f1d5603a0e0e91ecd060a155470c7a51 bytes=705 -->
**F4／F6 目前沒有合法實作切片**：C 唯讀盤點（main `b80cf655`）——〔歷史事實，2026-12-05〕🤖 三主題簡報畫面當時隨 #1361 在 main，現已隨五頁目標（#1404）自頁集合移除（見 `PROJECT_RULES.md` 0.4、`docs/HANDOFF.md`）；當時為誠實「證據不足」空態（AI 未啟用、無假資料、無補 0）；`ai_off_briefs` 不能接到既有 bundle（它只收 `AdmittedCard` 序列，接了等於再 admit）；一行整潔化（`view_from_bundle` 改用 `briefs_for_all_lenses`）零產品價值，**總管2 不採用**。要有真簡報內容須先有可信、獲准的證據 producer，以及 Digest／Provider／Runtime／Phase 7（皆 HOLD）。
<!-- BLOCK-END id=BL0565-MAIN -->

<!-- BLOCK-BEGIN id=BL0552-MAIN source=docs/BACKLOG.md@aaa3516c lines=515-515 sha256=bfad5acbeedb440e35cbdbaf3694879d2de02e166a5b7d098765fc4c888839af bytes=457 -->
**2026-11-17 狀態更新**：#1259 S1（A50 出處斷言）、S2（holding_id 測試不依賴 ui_v2 的斷言拆出）、S3（A50 結構判定共用函式）與 #1254 S1（PROJECT_RULES.md 張力指標指稱精確化，治理文件文字修改，需獨立稽核）、S2（evidence 補單組實測註記）已修復待合併（本批 should-fixes；**2026-11-17 補：已隨 #1265 合併 main `0ac6c086`**，合併前是否經獨立稽核 NOT VERIFIED）；
<!-- BLOCK-END id=BL0552-MAIN -->

<!-- BLOCK-BEGIN id=BL0565-R05 source=docs/BACKLOG.md@aaa3516c lines=528-528 sha256=d9f14c2ac73496da7c7bc8e3ab9f1edc855436ef20f3026ae4f1b17205b8a89f bytes=367 -->
<br>**→ 2026-12-06 r05 取代式更新（上列一字未刪）**：F4／F6 併入「各投資頁頁級分析」與「我的」綜合決策區（不再是獨立 AI 總結頁）；原阻塞理由（須先有可信證據 producer 與 Digest／Provider／Runtime／Phase 7 各自具名授權）**仍有效**；重評實作切片屬 [A]（導航、Copy），尚未開始
<!-- BLOCK-END id=BL0565-R05 -->

<!-- BLOCK-BEGIN id=BL0552-OLDPENDING source=docs/BACKLOG.md@aaa3516c lines=515-515 sha256=b5e439489f150e3eb652598a320e2c270c03c40aaa35fea1759aeff62d48ecd7 bytes=646 -->
以下為更新前的原登記文字（保留）：(1) #1259（A50，merged `f75e07a5`）**四個 SHOULD 仍 Pending**；(2) #1254（merged `b5e79605`）**兩個 SHOULD 仍 Pending**。上兩項的逐字內容**無法從 PR 描述取得**（#1259 描述僅載一輪 SHOULD 已於 `eec34058` 處理，與本處『仍 Pending』的四項是否同一批 NOT VERIFIED），**見 PR 審查紀錄**，標 **NOT VERIFIED**，不編造；(3) **BL-0545 仍 BLOCKED**（外部輸入驅動，不變）；(4) → 2026-11-18：R-NAV-4 已由 `DEC-2026-11-17-06` 核准（僅 `T-NAV4`；經對話提示語轉達自稱客戶，待核），R-NAV-6 仍 Pending；
<!-- BLOCK-END id=BL0552-OLDPENDING -->

<!-- BLOCK-BEGIN id=BL0538-G5NOTE source=docs/BACKLOG.md@aaa3516c lines=502-502 sha256=7e418efc2a380c16f50d125fee0a61b3452526dfc038cf6d95f98647c6b758d3 bytes=458 -->
<br>**→ 2026-12-06 標註（BLOCK-INV-1 G5）：仍有效。** 依本列自身文字：狀態＝待客戶裁示、`DEC-2026-11-03-08`、2026-11-12 客戶授權單「不延伸授權修改 `CLAUDE.md`」；客戶確認讀法前，映射表 B1（RULES 劃線舊文搬移；非 HANDOFF 的 B1-1／B1-2）不做（C 映射表 [`7452059926`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7452059926) 為輔證）。Gate 不降。
<!-- BLOCK-END id=BL0538-G5NOTE -->

<!-- BLOCK-BEGIN id=BL0541-G5NOTE source=docs/BACKLOG.md@aaa3516c lines=504-504 sha256=aa278b5347252fdaf9a9b55d1b4783cfdf41900de365f506af9bd6af57e88c25 bytes=283 -->
<br>**→ 2026-12-06 標註（BLOCK-INV-1 G5）：仍有效。** 依本列自身文字：狀態＝open；(a)(b)(f)(g) 待 BL-0538 裁示、(c) 需客戶 amendment；(j) 本列已註明不再列為待改；本標註不逐項重判 (a)～(k)。與 BL-0538 同受管制，Gate 不降。
<!-- BLOCK-END id=BL0541-G5NOTE -->

<!-- BLOCK-BEGIN id=BL0552-S4RNAV source=docs/BACKLOG.md@aaa3516c lines=515-515 sha256=ba8fcaf90fb3abb5e7013d4edfab94deedd6a71d2bfca65e648cfa9540ddf153 bytes=321 -->
#1259 S4（A50 標題出處前綴 `_SRC_WIRE`）已核對、暫不修（`docs/v2/82 §11.9.4` 有『完整持倉』字面，前提不成立）；R-NAV-4／R-NAV-6 與 BL-0545 維持不變（2026-11-18 註：R-NAV-4 已由 `DEC-2026-11-17-06` 核准〔僅 `source_tier` 契約文字 `T-NAV4`〕，R-NAV-6 仍 Pending）。
<!-- BLOCK-END id=BL0552-S4RNAV -->


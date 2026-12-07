# D-F3：換頁返回保留篩選取代前原文（逐字搬移；NOT CURRENT）

來源：各檔 @ main `b4e95f29`。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行見原位；依據 `DEC-2026-12-07-09`。


<!-- BLOCK-BEGIN id=DF3-L7 source=docs/evidence/exp_wireframe_approval_draft_and_slice_request_2026_11_14.md@b4e95f29 lines=50-50 sha256=a89b43fe81c89a0073033ad9f29246b40d340290a9a8da1e2d10f81759e15404 bytes=341 -->
| L7 | **離開本頁清除**：切換頁面、重新載入、新瀏覽階段後，EXP-1／EXP-4 回初始；不清除雲端資料；不影響其他頁的持久化設定；歷史 `user_setting` 不讀作初值、不修改、不刪除 | 〔已決〕Q-A＝A、Q-B＝A；Streamlit 實際切頁／重載行為 NOT VERIFIED（見第四部分） |
<!-- BLOCK-END id=DF3-L7 -->

<!-- BLOCK-BEGIN id=DF3-L8 source=docs/evidence/exp_wireframe_approval_draft_and_slice_request_2026_11_14.md@b4e95f29 lines=51-51 sha256=9fda6b13b8203e4ee7343c114ef5aabb2b1688692900e9506765f66ec4bd0044 bytes=242 -->
| L8 | 暫時狀態提示句採 W19 擬字：「這些條件與欄位設定只在本次瀏覽生效，離開本頁後會清除」；字樣不得含「存檔、儲存、保存、已存、未存檔」 | 〔已決〕W19＝採 Q-A＝A 提示句 |
<!-- BLOCK-END id=DF3-L8 -->

<!-- BLOCK-BEGIN id=DF3-EXQA source=docs/evidence/open_decisions_ledger_2026_11_18.md@b4e95f29 lines=236-236 sha256=61d8655a8178b86a76acc80578843161a580367277537a7ed474334439641890 bytes=207 -->
| EX-QA | Q-A：切頁／重新載入是否清除暫時設定 | exp_decision_card §二；`DEC-2026-11-14-02` (2) | 客戶 | 已有正式 DEC | `-14-02` (2) Q-A＝A（離開本頁清除） | UI | 不重問 |
<!-- BLOCK-END id=DF3-EXQA -->

<!-- BLOCK-BEGIN id=DF3-EXW19 source=docs/evidence/open_decisions_ledger_2026_11_18.md@b4e95f29 lines=267-267 sha256=517f3769143d083db21fb6e969d8437c9b26ac34c23b61b8a0187d3038b191af bytes=120 -->
| EX-W19 | W19 暫時狀態提示句 | 同上 | 客戶 | 已有正式 DEC | `-14-02` (12) 依 Q-A＝A | UI | 不重問 |
<!-- BLOCK-END id=DF3-EXW19 -->

<!-- BLOCK-BEGIN id=DF3-DEC02 source=docs/DECISIONS.md@b4e95f29 lines=3104-3104 sha256=0d3919cabb20c96ea6b706a61b7d909ebbc1bdbac64520dc353188d9e98345f3 bytes=3510 -->
| 決策內容摘要 | (1) **EXP-0**：採 frozen 44 之二 其三口徑。N＝明確符合條件的基金數；M＝資料不足而無法判定的基金數；`EXP-2` 保留 N＋M 檔、明確不符合者排除；`EXP-7` 最後一列符合數＝N；文案「目前條件下有 N 檔符合；另有 M 檔無法判定」，M＝0 不顯示尾句；「無法判定」不得當成符合、0、中性或安全。此為「採用 44 既有較新規則的正式讀法」，**不直接授權修改 frozen 44**；原規則欄與後續規則的文字衝突須保留明確指標；若正式治理要求 amendment，另走 Gate。(2) **Q-A＝A**：離開本頁清除 `EXP-1`／`EXP-4` 暫時設定（切換頁面、重新載入、新瀏覽階段皆回初始）；只管 New UI2 暫時狀態，不清除雲端資料、不擴大到其他頁的持久化設定。(3) **Q-B＝A**：不載入歷史 `user_setting` 當初始值；`EXP-1` 初始無已套用條件，`EXP-4` 用既有安全預設可見欄位與順序；歷史資料不讀作初值、不修改、不刪除。(4) **Q-C＝A**：同值以 `fund_code` 字面值升冪為 deterministic tie-break，不代表排名；缺值與無法判定的排序值不得轉 0，**暫採排序末端作為待驗證線框候選**，不創新資料語意、不擴大排序方向。(5) **Q2＝A**：單一輸入框標示維持「MoneyDJ 基金代碼或 ISIN」；ISIN 未啟用說明常駐、無狀態符號；結果卡不設 ISIN 列；不啟用 ISIN 查詢。(6) **Q3＝A**：結果卡列標「輸入代碼」、原值保留；基金身份維持 `◇ 尚未確認`，不以頁面查詢成功替代 canonical identity resolution。(7) **Q4＝A，附限制**：「N 檔符合」與少量核心篩選條件放下區標題之下，上區維持找單檔基金；這是採用既有 IA P 的線框配置方向，**不授權直接覆寫 frozen 44 對第一屏內容的要求（之十九：第一屏放搜尋、少量核心條件、結果數）**；須明列差異與適用範圍，若在正式線框核准前確定有不可同時滿足的正式規則，先送最小 Decision／Amendment Gate，不得暗改。(8) **C9／C10／C17＝A**：不得顯示未核准的報酬、績效、風險、同類排名數值；歸一化淨值圖不宣稱含息報酬、不依漲幅排序、不標領先／落後；圖例依加入比較順序，順序不當排名。(9) **Q6＝6a**：核准純展示欄位的選取與位置，資料值維持占位；6b（依賴 R-NAV-2／R-NAV-5 等未核准欄位）不核准數值接線；無來源欄位不捏造；ISIN 結果列不設。(10) **Q5**：繼續 Formula Gate，不核准歸一化 NAV 新公式、不寫正式計算程式，保留 D2 R-NAV-2／5 逐列審核與公式級獨立 QA。(11) **EXP-6**：維持待定，不宣稱查無基金、不改 frozen 44、不提前啟動 amendment。(12) **W 文案分層生效**：採推薦者 W1、W4、W13、W14、W15、W17；W2＝「查詢」；W7＝「輸入代碼」；W9＝「淨值走勢（歸一化）」（只作線框標題，不核准公式）；W12 依 Q-A＝A 採離開本頁即清除的 session-only 比較說明；W16 採 (2) 引用現行頁名「💼 我的資產」；W18 採 (3) 只顯示輸入框標示、不放像真代碼範例；W19 採 Q-A＝A 的暫時狀態提示句；W3、W5、W6、W8 等僅依已核准 Q 題與正式字樣表可安全確定的部分採推薦；凡涉及未核准來源、資料身份、Formula Gate 或驗證條件者仍 Pending；W10／W11 保留候選，不得宣稱完成核准。 |
<!-- BLOCK-END id=DF3-DEC02 -->

<!-- BLOCK-BEGIN id=DF3-AC10 source=docs/evidence/exp_batch3_direction_and_ruling_candidates_2026_11_14.md@b4e95f29 lines=116-116 sha256=839c332a81ff80a9ff01677dd447ae0802136d81bae5612fa2f7019bdd234c28 bytes=262 -->
| AC-10 | **頁面無任何存檔語意**：不出現「存檔」「儲存」「保存」「已存」「未存檔」字樣與對應按鈕、勾選或提示；不出現「記住我的設定」「預設值」保存控制項；不得有任何隱性寫入路徑。 |
<!-- BLOCK-END id=DF3-AC10 -->

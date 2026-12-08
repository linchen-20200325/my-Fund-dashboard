# PR-Y 原位換句前原文（r06／81／PROJECT_RULES／67／71／.claude/agents；逐字搬移；NOT CURRENT）

來源：各檔 @ main `0fb6d673`。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行見原位；僅作無損追溯（GPT c7527876281／c7528216488）。

<!-- BLOCK-BEGIN id=R06-L23 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@0fb6d673 lines=23-23 sha256=1e8771b9dd70a6f839fb31570a5ca6d4145b184a4c0c8d2ad7e28b5974e04aa8 bytes=133 -->
三層資訊：首屏摘要固定、完整明細按需展開、進階脫敏診斷預設收合；重要缺漏/風險不藏第三層。
<!-- BLOCK-END id=R06-L23 -->

<!-- BLOCK-BEGIN id=R06-L24 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@0fb6d673 lines=24-24 sha256=c0b7d7f3ee6bac51e9392f5759de730a110e69e36e3975c3185cd2e58936610f bytes=462 -->
原件 r05（[`c7454800534`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7454800534)）所列市場主圖內容（台股 K 線／趨勢、基金市場基準比較、資產類別趨勢）與標的「精選」：是否已有唯一現行契約逐項承載＝NV（未核，不作已缺失結論）；「精選」字樣另受 `docs/v2/44` 排序不冠「精選」「推薦」「最佳」之既有 Copy 約束，不因本句升格。
<!-- BLOCK-END id=R06-L24 -->

<!-- BLOCK-BEGIN id=R06-L40 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@0fb6d673 lines=40-40 sha256=97a7b1a4b2525bd77beed200a70e09d7db8e4335d691d055ff759983c3c5ab5c bytes=108 -->
→分域包（總經、市場、產業/資產、標的、持有、反方風險）→分批/快取/增量→
<!-- BLOCK-END id=R06-L40 -->

<!-- BLOCK-BEGIN id=R06-L41 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@0fb6d673 lines=41-41 sha256=262829aba5281aa87202c648700d216a9c85e473aa2edbb28b479f9dbb76c5b3 bytes=40 -->
自動/按需分開。每次有效取數
<!-- BLOCK-END id=R06-L41 -->

<!-- BLOCK-BEGIN id=W81-L3 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=3-3 sha256=60c46a2328262e0807466bc01aeb6250c94098722084effe023125e562fddf34 bytes=212 -->
本檔早期 §3.1、§4.1、§7 的「市場狀態與是否需注意共用一枚 chip」保留為 **2026-11-03 Q1＝A 當時的歷史設計／裁示選項**，**不再是目前 New UI2 首屏的執行判準**。
<!-- BLOCK-END id=W81-L3 -->

<!-- BLOCK-BEGIN id=W81-L101 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=101-101 sha256=3c64c1050a89ce491359dbff5bc1c1d8fac79555611c32d830b1f8620ef0b442 bytes=57 -->
線框原字保留，以本指標與第 10.2 節為準。
<!-- BLOCK-END id=W81-L101 -->

<!-- BLOCK-BEGIN id=W81-L107 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=107-107 sha256=65554585c887be10ad977336de3dbf4deb489c725a153e3889f9eb14a63505ef bytes=47 -->
[提] 一枚 chip，兼答下一行（見 Q1）
<!-- BLOCK-END id=W81-L107 -->

<!-- BLOCK-BEGIN id=W81-L110 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=110-110 sha256=7b3ffcca8bc6cfc2a64b70c8c3257a1f5023092bb29071eca587aaee38fd2d92 bytes=65 -->
[已裁示 Q1 A]（有規則時＝◆ 需要注意 ‹n› 項）
<!-- BLOCK-END id=W81-L110 -->

<!-- BLOCK-BEGIN id=W81-L158 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=158-158 sha256=011b9aabd6d796f6c623f1548f557ca10e407cf3afbe93cf4a08294e72efe66d bytes=239 -->
市場狀態與是否需注意兩列在無規則時都是同一個 `⬜ 無法判定`，**本檔合併為一枚 chip（兩列共用）**，不並排兩枚同字 chip；有正式規則時才另出 `◆ 需要注意 ‹n› 項` chip（Q1）
<!-- BLOCK-END id=W81-L158 -->

<!-- BLOCK-BEGIN id=W81-L160 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=160-160 sha256=d8b60020ac231b576fb385ad35096e17b9917e4321d3d11facc1b308510262d2 bytes=72 -->
Q1 A：照樣顯示，與市場狀態共用一枚 chip，不得省略。
<!-- BLOCK-END id=W81-L160 -->

<!-- BLOCK-BEGIN id=W81-BUDGET source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=174-184 sha256=edff4f122bbb4e22b2a7eebbb001057b647959e99452d4b8abedbfb225f8c621 bytes=741 -->
**2026-11-03 重算（Q1 A＋Q3 A＋Q4 A＋Q5 B；`DEC-2026-11-03-01`）**

| 首屏項目（常態） | chips | 核心數字 |
|---|---|---|
| 市場狀態／是否需注意（共用一枚 `⬜ 無法判定` chip） | 1 | — |
| Primary 基準 chip | 1 | — |
| 資料新鮮度 chip `⬜ 門檻待裁示`（Q5 B：僅此一枚，無延遲天數） | 1 | — |
| 重要依據：兩序列期間漲跌（Q4 A） | — | 2 |
| 合計 | 3 | 2 → 5 |

（→ **2026-11-03 客戶採 C（`DEC-2026-11-03-09`）後此表改算如第 10.2 節：市場狀態 chip、是否需注意 chip、資料新鮮度 chip 各一，基準日移出 chip 清單，合計仍是 3 chip＋2 數字＝5**；狀態更新，不是漏刪；以下為採 C 前原文。）
<!-- BLOCK-END id=W81-BUDGET -->

<!-- BLOCK-BEGIN id=W81-L263 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=263-263 sha256=c28d84118f5bc5463ad7d2178831b76feb2a69dac727948fd546e668f36699c8 bytes=59 -->
狀態／注意共用一枚 `⬜ 無法判定`（Q1 A）；
<!-- BLOCK-END id=W81-L263 -->

<!-- BLOCK-BEGIN id=W81-L280 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=280-280 sha256=8dc31024f3bd34d966952ff0cf165d1b5df30689a74de677a4f03b4f781d229c bytes=91 -->
狀態與是否需注意共用一枚 `⬜ 無法判定` chip，取代 `conclusion_light`；
<!-- BLOCK-END id=W81-L280 -->

<!-- BLOCK-BEGIN id=W81-Q1 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=315-326 sha256=2b9bee22ab4ee4064423137315388a46be965088f82b66ef45bc86c3f544a2e9 bytes=963 -->
**已裁示：A**（2026-11-03，`DEC-2026-11-03-01`）。客戶補充：不得因沒有規則而省略，避免被誤讀為「沒有風險」；市場狀態與是否需注意可共用一枚 chip。

| 選項 | 內容 |
|---|---|
| **A** | 這一行**照樣顯示**，內容為 `⬜ 無法判定`，與「市場狀態」共用同一枚 chip（不並排兩枚同字 chip）；將來有正式規則判出時，另出 `◆ 需要注意 ‹n› 項` |
| B | 沒有正式規則時**整行不顯示**（`docs/v2/80` 第 7.1 節現行提案） |
| C | 首屏不放此行，只在展開層顯示 `⬜ 無法判定` |

- **總管推薦：A。** 整行消失會被讀成「沒事」，但實際是「系統沒有規則可判」；Missing ≠ 安全（79 第 11 節）。`⬜ 無法判定` 是規則表已有字樣。
- **影響**：A 畫面長期有灰色一行，直到客戶裁示正式規則；B 較乾淨但有誤讀風險。
- **可回復性**：高（純版面）。

<!-- BLOCK-END id=W81-Q1 -->

<!-- BLOCK-BEGIN id=PR-L276a source=PROJECT_RULES.md@0fb6d673 lines=276-276 sha256=7936c7b24b38e6f103a94dc9a27a3c048c4144b85f587fca0bbdd8a7ef4e951e bytes=36 -->
對客戶聊天只輸出三類：(1)
<!-- BLOCK-END id=PR-L276a -->

<!-- BLOCK-BEGIN id=PR-L276b source=PROJECT_RULES.md@0fb6d673 lines=276-276 sha256=3c978d49f5870e248787afe7f1f7c010f60427a0280ec55ccc2442721156e172 bytes=297 -->
（一般進度與完成只回存 PR／SSOT；首次具備實質產品驗收切片的一次通知僅按原有效通知條件〔[`c7506187123`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1435#issuecomment-7506187123) 第 6 點〕，不重問已核事項；非該條件仍靜默）
<!-- BLOCK-END id=PR-L276b -->

<!-- BLOCK-BEGIN id=PR-L276c source=PROJECT_RULES.md@0fb6d673 lines=276-276 sha256=4538afdfbe31df6b18dafc3da665e1c44b96a198bb0be6f26cd23283b2c27d12 bytes=36 -->
客戶主動查詢進度時簡答。
<!-- BLOCK-END id=PR-L276c -->

<!-- BLOCK-BEGIN id=PR-L278 source=PROJECT_RULES.md@0fb6d673 lines=278-278 sha256=e5aed2c7a2959e93fc6561f33981b068a87bf933a4cce50d6fe349cff31dcbf6 bytes=106 -->
BL-0538／BL-0541 歷史搬移仍為 PENDING-GATE，本次沒有搬移、刪除或更改 hash 保全鏈。
<!-- BLOCK-END id=PR-L278 -->

<!-- BLOCK-BEGIN id=PR-S16P8 source=PROJECT_RULES.md@0fb6d673 lines=970-970 sha256=1857842b110ad2f6347335a253c0f00ac6c45c57c13daa6acce4cdb6758ca688 bytes=214 -->
（GPT 草擬／審查）；正式資料契約、資安、上位規則與原具名本人視覺／Copy／amendment 仍按原 Gate，本人核准範圍不下放；原客戶具名的視覺與契約 amendment 保留。
<!-- BLOCK-END id=PR-S16P8 -->

<!-- BLOCK-BEGIN id=V67-L225 source=docs/v2/67_ai_action_vocabulary.md@0fb6d673 lines=225-225 sha256=3d0ae95e31dcd977146d3836fbabd1820adb0bf9c822552a734618a5a3c1dcc3 bytes=128 -->
runtime 現況維持 G1（頁面可見不可進、既有「開發中」），OneBrain 槽尚未接線，不得宣稱已實作。
<!-- BLOCK-END id=V67-L225 -->

<!-- BLOCK-BEGIN id=V71-L296 source=docs/v2/71_presentation_contract_migration.md@0fb6d673 lines=296-296 sha256=b780d0efe7226c4adcee37cd1aca22ecafbdd9639c97a761d8e73a1e57f87568 bytes=138 -->
現行藍圖以 r06 §2 為準（`DEC-2026-10-29-07` 是否逐筆被取代，NV），見 r06 §2、`docs/v2/67_ai_action_vocabulary.md`；
<!-- BLOCK-END id=V71-L296 -->

<!-- BLOCK-BEGIN id=V71-L298 source=docs/v2/71_presentation_contract_migration.md@0fb6d673 lines=298-298 sha256=0b2747398cc010ede20b3b1bf311c3e3f284fb93b6ab8dd29aa065ea14bf13ed bytes=73 -->
現行頁集合以 r06 §2 為準（該 DEC 是否逐筆被取代，NV）
<!-- BLOCK-END id=V71-L298 -->

<!-- BLOCK-BEGIN id=V71-L323 source=docs/v2/71_presentation_contract_migration.md@0fb6d673 lines=323-323 sha256=a5e59d4dbef7f778378ba48bc03e570801616938abfb1e3f2e3b2751e6444a6d bytes=116 -->
現行藍圖以 r06 §2 為準（`DEC-2026-10-29-07` 是否逐筆被取代，NV），不在此寫涉及 AI 的頁數
<!-- BLOCK-END id=V71-L323 -->

<!-- BLOCK-BEGIN id=V71-L357 source=docs/v2/71_presentation_contract_migration.md@0fb6d673 lines=357-357 sha256=a25a4182e8a4ac9b50d7bba864f6bd726966a569da7a72b405369aa33491bd4f bytes=99 -->
現行藍圖以 r06 為準；`DEC-2026-10-29-07` 的入口形式裁示是否逐筆被取代，NV。
<!-- BLOCK-END id=V71-L357 -->

<!-- BLOCK-BEGIN id=V71-L361 source=docs/v2/71_presentation_contract_migration.md@0fb6d673 lines=361-361 sha256=735815c61c10d73d15193727afca9932fbb22aedfdd7bdbaf1ff05dda9d5508f bytes=81 -->
現行目標為 r06 的五頁，`DEC-2026-10-29-07` 是否逐筆被取代，NV）
<!-- BLOCK-END id=V71-L361 -->

<!-- BLOCK-BEGIN id=AG-fund-governance-auditor-ESC source=.claude/agents/fund-governance-auditor.md@0fb6d673 lines=50-50 sha256=e5f48f233853c11aa91cb9f8f84240ff4fd83d42ed7e52aac6d05699cd02cdb3 bytes=267 -->
遇到 Decision Gate、金融或資料語意歧義、需要寫入或執行、要求越權、證據不足時，輸出一行 `ESCALATE: <原因>` 並停止。由主 session 依 Decision Gate 方案表（優缺點、風險、推薦）轉客戶；我不自行選方案。
<!-- BLOCK-END id=AG-fund-governance-auditor-ESC -->

<!-- BLOCK-BEGIN id=AG-fund-independent-qa-ESC source=.claude/agents/fund-independent-qa.md@0fb6d673 lines=49-49 sha256=e5f48f233853c11aa91cb9f8f84240ff4fd83d42ed7e52aac6d05699cd02cdb3 bytes=267 -->
遇到 Decision Gate、金融或資料語意歧義、需要寫入或執行、要求越權、證據不足時，輸出一行 `ESCALATE: <原因>` 並停止。由主 session 依 Decision Gate 方案表（優缺點、風險、推薦）轉客戶；我不自行選方案。
<!-- BLOCK-END id=AG-fund-independent-qa-ESC -->

<!-- BLOCK-BEGIN id=AG-fund-nav-data-ESC source=.claude/agents/fund-nav-data.md@0fb6d673 lines=52-52 sha256=e5f48f233853c11aa91cb9f8f84240ff4fd83d42ed7e52aac6d05699cd02cdb3 bytes=267 -->
遇到 Decision Gate、金融或資料語意歧義、需要寫入或執行、要求越權、證據不足時，輸出一行 `ESCALATE: <原因>` 並停止。由主 session 依 Decision Gate 方案表（優缺點、風險、推薦）轉客戶；我不自行選方案。
<!-- BLOCK-END id=AG-fund-nav-data-ESC -->

<!-- BLOCK-BEGIN id=AG-QA-INPUTS source=.claude/agents/fund-independent-qa.md@0fb6d673 lines=23-23 sha256=eea1600249f391ecd595b90eb2dd9fdf8370c14e6eb167e977dbb3a9e726b509 bytes=63 -->
未提供者一律回報 `NOT VERIFIED`，不得憑記憶補。
<!-- BLOCK-END id=AG-QA-INPUTS -->

<!-- BLOCK-BEGIN id=W81-T7-MERGE source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=422-422 sha256=762ebe435dc009c717e794984b5bae18c8219de80bc0b250424d949f7ebcf4ef bytes=39 -->
狀態與是否需注意合併為一枚
<!-- BLOCK-END id=W81-T7-MERGE -->

<!-- BLOCK-BEGIN id=W81-SEC101-ROWLABEL source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=490-490 sha256=5287151fbbcef3a551cdaf98118f0066f04b91fd0d49267e21b02efd2f08a9e1 bytes=122 -->
「市場狀態」「是否需注意」共用一列的列標籤（`status_row_label`）見下方 Gate，仍為暫時字樣
<!-- BLOCK-END id=W81-SEC101-ROWLABEL -->

<!-- BLOCK-BEGIN id=W81-L95 source=docs/v2/81_new_ui2_wireframe_01_market.md@0fb6d673 lines=95-95 sha256=dabd854815c824a49a46c92d8605e114c31139564f3ccb51b8f1446c8f1ce174 bytes=42 -->
、兩枚欄位共用一列時的列標籤
<!-- BLOCK-END id=W81-L95 -->

<!-- BLOCK-BEGIN id=W81-L41-D5 source=docs/v2/81_new_ui2_wireframe_01_market.md@0c66e7e7 lines=41-41 sha256=cfa32d25a47ca87e3d0dd458e4f5eec6d9fd0c05011df41f77f160357a0ce08e bytes=74 -->
D5（一行 chip）在 🌍 改為一枚 `⬜ 無法判定` 共用 chip、
<!-- BLOCK-END id=W81-L41-D5 -->

<!-- BLOCK-BEGIN id=W81-L146-BASE source=docs/v2/81_new_ui2_wireframe_01_market.md@0c66e7e7 lines=146-146 sha256=59dab7b9e50ccdb1a2b7050274f39e05e05a903b575126629e1efe30d7eb2a1e bytes=22 -->
Primary 的基準 chip
<!-- BLOCK-END id=W81-L146-BASE -->

<!-- BLOCK-BEGIN id=W81-L160-LABEL source=docs/v2/81_new_ui2_wireframe_01_market.md@0c66e7e7 lines=160-160 sha256=79d2d5d0ec7db12d8b52362823c9cac3752cf1b93a3fd1bae0fa9cbf82cbd89b bytes=18 -->
`[已裁示 Q1 A]`
<!-- BLOCK-END id=W81-L160-LABEL -->

<!-- BLOCK-BEGIN id=W81-T7-TAIL source=docs/v2/81_new_ui2_wireframe_01_market.md@0c66e7e7 lines=422-422 sha256=0ab788b46789aff78b2b2e26fae51b53bd0f04fc93a9f316286e5e54b2b83a68 bytes=33 -->
，皆總管讀法，可推翻。
<!-- BLOCK-END id=W81-T7-TAIL -->

<!-- BLOCK-BEGIN id=W71-L443-ENTRY source=docs/v2/71_presentation_contract_migration.md@0c66e7e7 lines=443-443 sha256=3f9e11ae66f9e4f2d36b1122c5a7daea03d976b2ac36f6cfec3eb2dc11076537 bytes=163 -->
BL-0526 入口形式當時裁示方案 C（`DEC-2026-10-29-07`；當時規劃；現行藍圖以 r06 §2 為準，入口形式裁示是否逐筆被取代，NV）；
<!-- BLOCK-END id=W71-L443-ENTRY -->

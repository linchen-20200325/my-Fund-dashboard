# PR-Z 具名五項取代前原文（逐字搬移；NOT CURRENT）

來源：`PROJECT_RULES.md` @ main `c6005c00`。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行見原位；僅作無損追溯（客戶 c7499110887 第一部分）。

<!-- BLOCK-BEGIN id=Z1-CI source=PROJECT_RULES.md@c6005c00 lines=1101-1101 sha256=9c4b36d0eb98c01303403c7afd18c7fde9b36d1240a02baaad98e67ef3dd53fb bytes=43 -->
**三條 check-run 逐條看 `conclusion`**
<!-- BLOCK-END id=Z1-CI -->

<!-- BLOCK-BEGIN id=Z2-STOP source=PROJECT_RULES.md@c6005c00 lines=2390-2390 sha256=d574abc008197ec2fe2040225a4d90d13f193f2c0312ec2c64ca7380bd25fc71 bytes=75 -->
- 針對同一個報錯，若連續重試 2 次未果，**立即停機**。
<!-- BLOCK-END id=Z2-STOP -->

<!-- BLOCK-BEGIN id=Z3-SERIAL-B3 source=PROJECT_RULES.md@c6005c00 lines=2340-2340 sha256=fae860a3249dec414f00d3cc054d4978336c19de7c41a662de437634dead37c2 bytes=255 -->
**寫入端仍受 §6「一次一單元 + 每個邏輯單元獨立 commit」約束**；有共用副作用、需歸因的改動一律**序列化、一次一個、每步驗證**。平行的是**調查／稽核／互不相干的模組**，兩條**取嚴**。
<!-- BLOCK-END id=Z3-SERIAL-B3 -->

<!-- BLOCK-BEGIN id=Z3-SERIAL-A source=PROJECT_RULES.md@c6005c00 lines=1236-1236 sha256=aca34667581caadd14a23dfa30fe9c7dc2d58c2c65b3efc226e01805ef9c8da1 bytes=64 -->
**寫入端序列化**（同一批檔案不得多手同時改）
<!-- BLOCK-END id=Z3-SERIAL-A -->

<!-- BLOCK-BEGIN id=Z5-QA source=PROJECT_RULES.md@c6005c00 lines=2418-2418 sha256=e72163fa524cbc36a84554d9c25d6b3ed946ea951542ffb3a0df10bb68151d0b bytes=83 -->
QA / UAT 必須是**獨立 subagent**（非 Coder 自評），確保審查中立；
<!-- BLOCK-END id=Z5-QA -->

<!-- BLOCK-BEGIN id=Z5-REF source=PROJECT_RULES.md@c6005c00 lines=2418-2418 sha256=30d0ff951da30e65508a037af665785eec2d1451d7e2d090b0b8b91181c96f35 bytes=42 -->
§5「連 2 次無進展即停機回報」
<!-- BLOCK-END id=Z5-REF -->

<!-- BLOCK-BEGIN id=Z5-L649 source=PROJECT_RULES.md@c6005c00 lines=649-649 sha256=8e0d81da894addbd42b81e86816750e5037866ae2c30f7a4431b4b4184eace86 bytes=27 -->
QA／UAT 為獨立 subagent
<!-- BLOCK-END id=Z5-L649 -->

<!-- BLOCK-BEGIN id=Z1-MERGEABLE source=PROJECT_RULES.md@81fd5d4b lines=1101-1101 sha256=58aa5fc9cc755ae039cc8cb5df1fd2601f66530330e68f8ef0bbbebbf326c5ee bytes=38 -->
—— **不看 `mergeable_state`**。
<!-- BLOCK-END id=Z1-MERGEABLE -->

<!-- BLOCK-BEGIN id=Z4-L650 source=PROJECT_RULES.md@81fd5d4b lines=650-650 sha256=2309dc4e0bdf9ab38900267bb942e8dd481316a0268018ca18fe6c23e598f271 bytes=255 -->
＋線上驗收（附錄 B §4(4)「線上驗收 Deployment Verification」三步：commit 對得上 → 手動 Reboot → log 找得到本批診斷訊息）照跑。PR CI、main 後驗、正式部署後驗收三者分開，不以 CI 取代線上驗收。
<!-- BLOCK-END id=Z4-L650 -->

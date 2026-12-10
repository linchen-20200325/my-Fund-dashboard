# NOT CURRENT — BACKLOG BL-0412／BL-0606 結案前原列（逐字搬移，2026-12-10）

> Original source: `docs/BACKLOG.md` at origin/main `0f05b760`; moved verbatim. `ROW-BEGIN/END` wrap one full table row (LF-terminated; bytes and sha256 are of the row line + LF). All statuses in them are historical observations, never current instructions and never proof of completion. 兩列均已結案並移出 `docs/BACKLOG.md`。結案證據：BL-0412＝`ui_v2/set/logic.py:618`（`SET4_ORDER_PAIRS`＝`hld_window_start` 先於 `hld_window_end`）、`:621-633`（`setting_rows(input_order=True)`）、`:1009`（SET-4 輸入欄呼叫端）；測試 `tests/ui_v2/test_set4_input_order.py:30-44`（起日在迄日前、鍵集合不變、SET-3 字母序）；PR #1599 已合併（main `216ef16e`）；BL-0606＝`tests/screen_text_guard/test_screen_text_rendered.py:40-52`（`_mkt` 腳本以 `try/finally` 還原 `market_page.load`）、`:145-157`（守衛：🌍 腳本結束後 `adapter.load is original`、腳本丟例外後仍還原）；PR #1608 已合併（main `2e02da72`；PR 本文載修前 1 failed→修後 48 passed，突變拿掉 `finally` 轉紅）。

| id | original line | bytes | sha256 |
|---|---|---|---|
| BL-0412 | L392 | 351 | `7b86b08bad20db4f26b79af7468b05902b2da0187fdcc5d2058afdbdf3b48c4f` |
| BL-0606 | L557 | 759 | `a3d3541acdbbfb3e4dded597a74ad367589ca098cc22d58aa5be3792ab3f5de3` |

## 區塊 BL-0412｜原 L392

<!-- ROW-BEGIN id=BL-0412 source=docs/BACKLOG.md@0f05b760 line=392 sha256=7b86b08bad20db4f26b79af7468b05902b2da0187fdcc5d2058afdbdf3b48c4f bytes=351 -->
| BL-0412 | open | bug | 2026-10-22 | SET-4 參數欄依鍵名字母序排列（`ui_v2/set/logic.py` `sorted()`），「檢視區間迄日」排在「起日」之上，誘發客戶首次填反（2026-10-22 實機） | G1 重驗 2026-10-22，客戶實機回報經總管轉達；repo 內無逐字存檔 | 否 | — | 改依規格順序；一處 | 否 |
<!-- ROW-END id=BL-0412 -->

## 區塊 BL-0606｜原 L557

<!-- ROW-BEGIN id=BL-0606 source=docs/BACKLOG.md@0f05b760 line=557 sha256=a3d3541acdbbfb3e4dded597a74ad367589ca098cc22d58aa5be3792ab3f5de3 bytes=759 -->
| BL-0606 | open（登記；登記不構成動工授權） | tech debt（測試） | 2026-12-10 | **順序相依測試偶發失敗**：`tests/ui_v3/test_ui_v3_market_page_adapter.py::test_load_orders_b_line_before_market_view_and_passes_the_key_only_to_l2` 在約 200 檔合跑時偶發失敗，單跑與 main 皆綠（疑為跨測試共享狀態汙染，未查證）；與 BL-0070（另一個測試：`test_readonly_query_paths.py`）不同 | O1 [`7580951232`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1435#issuecomment-7580951232) 第 10 點 | 否 | 找出被汙染的全域／快取狀態並隔離；不得以 skip 或重跑掩蓋 | owner＝P1（重現與根因）→ B1（修）；恢復點＝下次動到該測試所在批次 | 否 |
<!-- ROW-END id=BL-0606 -->

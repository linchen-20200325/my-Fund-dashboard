# NOT CURRENT — BACKLOG BL-0005／BL-0007／BL-0090／BL-0016 結案前原列（逐字搬移，2026-12-10）

> Original source: `docs/BACKLOG.md` at origin/main `ca8ccf8c`; moved verbatim. `ROW-BEGIN/END` wrap one full table row (LF-terminated; bytes and sha256 are of the row line + LF). All statuses in them are historical observations, never current instructions and never proof of completion. 四列均已結案並移出 `docs/BACKLOG.md`（合併證據：#1584、#1591 已在 main）。結案證據：BL-0005＝`repositories/settings_sheet_repository.py:464` 空標題改拋 `SettingsSheetError(code="title_empty")`、不再走通用 `except Exception` 登記冷卻（commit `71ada867`，PR #1584）；測試 `tests/test_settings_sheet_title_gate.py:94-125`（連續三次空標題仍不冷卻、退避鍵未登記失敗）；BL-0007＝`ui_v2/set/page.py:372-381`（存檔）、`:414-425`（重新取數）注入函式拋例外時改畫既有失敗行、log 只記型別（commits `0c12872f`、`5238d87b`，PR #1584）；測試 `tests/ui_v2/test_set_live_page.py:266-390`（含控制流例外原樣外拋、log 不含全文）；BL-0090＝持倉零列又設定讀取失敗時錯誤原文可見——行為已存在，commit `b10d629c`（PR #1591）補鎖定測試 `tests/ui_v2/test_hld_live_assemble.py:1584`（僅測試）；BL-0016＝`tests/ui_v2/test_ui_v2_live_import_guard.py:326`（`test_ui_v2全部檔案_import都合規`）涵蓋 ui_v2 內任何檔不得 import fixtures／測試樹（commit `b784e4bd`，PR #1591）。

| id | original line | bytes | sha256 |
|---|---|---|---|
| BL-0005 | L28 | 174 | `4789573222214eac6d2fbe57ef1004ada89229457080264cbfb96873b69baac1` |
| BL-0007 | L30 | 214 | `c01ffe5c3be98fc16ef2f5d057a25400b3af2db11f12da06e8022f7d6e394cc8` |
| BL-0090 | L106 | 221 | `ad8fdc6ee4ce406eb812cc0bdd9176bf1fb4836f45702a40ee8203cd97d44d6e` |
| BL-0016 | L37 | 285 | `d7034aac76c32eebe4fb3afe4fad26a1f5951d3cebc97518ffd3543f171bb061` |

## 區塊 BL-0005｜原 L28

<!-- ROW-BEGIN id=BL-0005 source=docs/BACKLOG.md@ca8ccf8c line=28 sha256=4789573222214eac6d2fbe57ef1004ada89229457080264cbfb96873b69baac1 bytes=174 -->
| BL-0005 | open | bug | 未記載 | 標題為空時會進冷卻。 | 交接本〈登記待辦〉:3023 | 未記載 | — | 待派工（下次動到該處時處理） | 否 |
<!-- ROW-END id=BL-0005 -->

## 區塊 BL-0007｜原 L30

<!-- ROW-BEGIN id=BL-0007 source=docs/BACKLOG.md@ca8ccf8c line=30 sha256=c01ffe5c3be98fc16ef2f5d057a25400b3af2db11f12da06e8022f7d6e394cc8 bytes=214 -->
| BL-0007 | open | bug | 未記載 | 非 SettingsSheetError 的例外會顯示為 Streamlit 錯誤畫面。 | 交接本〈登記待辦〉:3025 | 未記載 | — | 待派工（下次動到該處時處理） | 否 |
<!-- ROW-END id=BL-0007 -->

## 區塊 BL-0090｜原 L106

<!-- ROW-BEGIN id=BL-0090 source=docs/BACKLOG.md@ca8ccf8c line=106 sha256=ad8fdc6ee4ce406eb812cc0bdd9176bf1fb4836f45702a40ee8203cd97d44d6e bytes=221 -->
| BL-0090 | open | bug | 2026-10-02 | S4：持倉為空時 policy、user_setting 的錯誤在畫面上看不到。 | 交接本〈登記待辦〉:3181 | 未記載 | — | 待派工（下次動到該處時處理） | 否 |
<!-- ROW-END id=BL-0090 -->

## 區塊 BL-0016｜原 L37

<!-- ROW-BEGIN id=BL-0016 source=docs/BACKLOG.md@ca8ccf8c line=37 sha256=d7034aac76c32eebe4fb3afe4fad26a1f5951d3cebc97518ffd3543f171bb061 bytes=285 -->
| BL-0016 | open | tech debt | 未記載 | import 守衛只管 app_live 與 source；page 頂層 import fixtures、live.py 若讀 fixtures 擋不下（突變 X1、X2 重現）。 | 交接本〈登記待辦〉:3034 | 未記載 | — | 待派工（下次動到該處時處理） | 否 |
<!-- ROW-END id=BL-0016 -->

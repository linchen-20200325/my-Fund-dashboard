# NOT CURRENT — BACKLOG BL-0188／BL-0148／BL-0238 結案前原列（逐字搬移，2026-12-10）

> Original source: `docs/BACKLOG.md` at origin/main `37e65ec3`; moved verbatim. `ROW-BEGIN/END` wrap one full table row (LF-terminated; bytes and sha256 are of the row line + LF). All statuses in them are historical observations, never current instructions and never proof of completion. 三列均已結案並移出 `docs/BACKLOG.md`（合併證據：#1597、#1578 已在 main）。結案證據：BL-0188＝`ui_v2/hld/live.py:349-355`（`_check_provenance` 例外訊息不再印 entry 原文，只留位置、鍵名與型別名；commit `a7b6d2de` 合併的 PR #1597）；測試 `tests/ui_v2/test_hld_live_freshness.py:379`（`test_BL0188_provenance契約破壞的訊息_不含entry原文_只留位置與鍵名型別名`）；BL-0148＝`tests/ui_v2/test_hld4_summary_order.py:36-66`（壞區間先於設定讀取失敗等次序釘住；PR #1597）；BL-0238＝`ui_v2/alo/page.py:584`（`_error_line`：遮蔽函式回傳非字串或拋例外時只印型別、不往外拋）；測試 `tests/ui_v2/test_alo_error_line_mask_guard.py:28-66`（含 mask 回傳非字串、回傳例外實例、拋例外、回傳 None；PR #1578，commit `11b00228`）。

| id | original line | bytes | sha256 |
|---|---|---|---|
| BL-0188 | L196 | 282 | `01b04927da47f7d2b8451ef818888965638a62085d028c52c6dd1a1206146b21` |
| BL-0148 | L158 | 250 | `e26de764d509789489313cf9efafd421406dd1b380c362b97ee91277c06f6297` |
| BL-0238 | L239 | 280 | `01e5e928d2589ba57f3e8f5aa6a4d57a1b4fb1c3ef5cf0db865e64484880e049` |

## 區塊 BL-0188｜原 L196

<!-- ROW-BEGIN id=BL-0188 source=docs/BACKLOG.md@37e65ec3 line=196 sha256=01b04927da47f7d2b8451ef818888965638a62085d028c52c6dd1a1206146b21 bytes=282 -->
| BL-0188 | open | bug | 2026-10-09 | M-1 後：hld `_check_provenance` 的例外訊息含整份 provenance（含未遮蔽的 `live_error`），只有 L2 契約破壞時才走到。 | 交接本〈登記待辦〉:3431 | 否 | — | 待派工（下次動到該處時處理） | 否 |
<!-- ROW-END id=BL-0188 -->

## 區塊 BL-0148｜原 L158

<!-- ROW-BEGIN id=BL-0148 source=docs/BACKLOG.md@37e65ec3 line=158 sha256=e26de764d509789489313cf9efafd421406dd1b380c362b97ee91277c06f6297 bytes=250 -->
| BL-0148 | open | tech debt | 2026-10-05 | HLD-4 摘要「壞區間那一句」排在設定讀取失敗之前的次序，沒有測試釘住。 | 交接本〈登記待辦〉:3327 | 未記載 | — | 待派工（下次動到該處時處理） | 否 |
<!-- ROW-END id=BL-0148 -->

## 區塊 BL-0238｜原 L239

<!-- ROW-BEGIN id=BL-0238 source=docs/BACKLOG.md@37e65ec3 line=239 sha256=01e5e928d2589ba57f3e8f5aa6a4d57a1b4fb1c3ef5cf0db865e64484880e049 bytes=280 -->
| BL-0238 | open | tech debt | 2026-10-16 | #976 (a)：`ui_v2/alo/page.py::_error_line` 遮蔽函式回傳非字串就 raise 的那一步拿掉後測試全綠（無測試守）。 | 交接本〈登記待辦〉:3555 | 否 | — | 待派工（下次動到該處時處理） | 否 |
<!-- ROW-END id=BL-0238 -->

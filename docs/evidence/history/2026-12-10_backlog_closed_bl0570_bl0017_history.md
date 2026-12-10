# NOT CURRENT — BACKLOG BL-0570／BL-0017 結案前原列（逐字搬移，2026-12-10）

> Original source: `docs/BACKLOG.md` at origin/main `48a84a0b`; moved verbatim. `ROW-BEGIN/END` wrap one full table row (LF-terminated; bytes and sha256 are of the row line + LF). All statuses in them are historical observations, never current instructions and never proof of completion. 現行列見 `docs/BACKLOG.md` 同 BL 編號（已結案，結案證據在現行列）。

| id | original line | bytes | sha256 |
|---|---|---|---|
| BL-0570 | L534 | 1266 | `f305d6481209fd8baef3d96b8f8b098be5444a149a6ae5a5ebec3cbd31c6fc10` |
| BL-0017 | L38 | 254 | `798a26a10201b28f2c1989b5b2be037e7b34b4618314450f00929e6b39c35e45` |

## 區塊 BL-0570｜原 L534

<!-- ROW-BEGIN id=BL-0570 source=docs/BACKLOG.md@48a84a0b line=534 sha256=f305d6481209fd8baef3d96b8f8b098be5444a149a6ae5a5ebec3cbd31c6fc10 bytes=1266 -->
| BL-0570 | open（追蹤登記；潛在缺陷；登記不構成動工授權） | 缺陷（資料轉換） | 2026-12-06 | **超大整數會使數值轉換拋 `OverflowError`（潛在缺陷）**：P 回報輸入 `10**400` 時，`shared/converters.py::safe_float`、`ui_v3/adapters/market_page.py::to_float`（兩者皆只捕捉 `TypeError`／`ValueError`，C 讀碼確認；`float(10**400)` 實測拋 `OverflowError`）與 `ui_v2/alo/live.py::_finite_number`（`math.isfinite` 對超大整數會拋，P 回報；C 僅讀碼、未實跑）會直接拋出，而非回缺口（None）。對照：`fund_fetcher.py::safe_float`（捕捉 `Exception`）與 `ui_v3/adapters/assets_source.py::_finite_number`（已捕捉 `OverflowError`）已處理。是否會被真實資料觸發＝NV（目前資料源通常為有限浮點／字串；未見真實案例）。**修法須維持 missing≠0**：捕捉後回 None／缺口，不得補 0。**機會性處理**：日後切片本來就要動到上述檔案時一併修並補測試；**不為此單獨開動**。 | P [`7448274491`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7448274491) | 否 | 切片觸及上述檔案時；補 `10**400` 邊界測試 | 由 AI2 決定；機會性修復 | 否 |
<!-- ROW-END id=BL-0570 -->

## 區塊 BL-0017｜原 L38

<!-- ROW-BEGIN id=BL-0017 source=docs/BACKLOG.md@48a84a0b line=38 sha256=798a26a10201b28f2c1989b5b2be037e7b34b4618314450f00929e6b39c35e45 bytes=254 -->
| BL-0017 | open | bug | 未記載 | hld 的 `_build_hld5` 直接截 UTC 字串前 10 字當日期，+08:00 早上 8 點前會顯示成前一天。 | 交接本〈登記待辦〉:3035 | 未記載 | — | 待派工（下次動到該處時處理） | 否 |
<!-- ROW-END id=BL-0017 -->

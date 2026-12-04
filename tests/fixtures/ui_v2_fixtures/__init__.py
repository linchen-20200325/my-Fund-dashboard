# -*- coding: utf-8 -*-
"""ui_v2 五頁的測試夾具（假資料；僅供 tests/ 使用）。

No-Fake 硬規則（#7368586709）：這些假資料原住 `ui_v2/<頁>/fixtures.py`（產品樹），
隨「ui_v2 五頁示範模式退役」搬到 `tests/fixtures/ui_v2_fixtures/`。產品程式**不得** import 本套件；
測試以 `from ui_v2_fixtures import mkt as fixtures` 取用（`tests/fixtures` 由各測試目錄的 conftest 放進 `sys.path`）。
內容逐位元組沿用原檔（僅 `set` 的 `.spec` 相對 import 改為絕對 `ui_v2.set.spec`）。
"""

# -*- coding: utf-8 -*-
"""New UI2 Preview 的**冷啟動安全入口**（SF-O-1；總管 #7300434521；隔離候選，**不是正式入口**、不改 app.py／registry）。

為什麼需要它：`ui_v3/app_preview.py` 旁邊有 `ui_v3/pages/`。Streamlit 在**進程的第一個請求**會把「旁邊有 `pages/` 的入口」當成舊式多頁 app（`_mpa_v1`），
此時 URL 路徑 `/mkt`、`/ai` 恰好等於 `pages/mkt.py`、`pages/ai.py` 的檔名 → 直接把那個檔案當頁面腳本執行（`ModuleNotFoundError: shared`＋露出內部模組檔名清單）；
`/`、`/ast`、`/exp`、`/set` 不撞名所以正常。第一次跑過 `app_preview.main()`（呼叫 `st.navigation`）之後旗標就被關掉，同進程後續請求才正常——所以是**冷啟動專屬**。
入口放在**沒有 `pages/` 的目錄**即可根除（實測見 `test_ui_v3_cold_start_routes_browser.py`）。本檔只做兩件事：補 repo 根目錄到 `sys.path`、呼叫既有 `app_preview.main()`。

⚠️ 不是 `ui_v3/` 內的檔（`ui_v3` 守衛禁止任何檔 import 入口 `app_*`，且新增目錄屬未知層）；放在 `tests/ui_v3/`，正式入口守衛
（`test_ui_v3_preview_not_formal_guard.py`：根目錄 `*.py`、`ui`／`ui_v2`／`services`／`repositories`／`shared`／`infra`／`scripts`／`mcp_server`／`models`、`.streamlit`／`.github`／`.devcontainer` 不得引用 ui_v3）全部不變。
執行：repo 根目錄 `streamlit run tests/ui_v3/preview_cold_entry.py`。
"""
import pathlib
import sys

_ROOT = str(pathlib.Path(__file__).resolve().parents[2])
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from ui_v3 import app_preview  # noqa: E402

app_preview.main()

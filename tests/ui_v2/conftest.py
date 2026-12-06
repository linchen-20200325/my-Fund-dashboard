# -*- coding: utf-8 -*-
"""`tests/ui_v2` 共用 fixture。

`_dormant_write_path`：原本在 12 個測試檔各抄一份逐字相同的 autouse fixture（去重 DEDUP-CODE-A1）。
**不是全目錄 autouse**：唯讀寫入面守衛（`test_readonly_write_surface_guard.py` 等）要驗的正是「第一階段唯讀」，
不能被打開；所以只有檔案頂層宣告 `DORMANT_WRITE_PATH = True` 的測試檔才會套用（等同原本「該檔 autouse」）。
`pytestmark` 不動（`test_ui_v2_lane_guards.py` 逐檔鎖 `pytest.mark.slow` 的字面）。
"""
import pathlib
import sys

import pytest


@pytest.fixture(autouse=True)
def _dormant_write_path(request, monkeypatch):
    """本檔驗的是**休眠中的寫入路徑**（存檔怎麼寫、結果怎麼顯示、或以 L2 存檔佈置測試資料）。第一階段唯讀
    （客戶 2026-10-26 裁示第 7 節；`DEC-2026-10-25-04` J-6、2026-10-26 J-14 補記）下 `is_read_only()` 恆為 True、
    五頁正式模式不畫「存檔」與 `SET-4`；這裡把兩道開關同時打開再驗，**不是**宣稱 production 可寫。
    第一階段的真實行為（不畫、短路、零呼叫）見 `tests/ui_v2/test_readonly_write_surface_guard.py`。

    只對頂層有 `DORMANT_WRITE_PATH = True` 的測試檔生效；其餘檔（含唯讀守衛）完全不碰。"""
    if not getattr(request.module, "DORMANT_WRITE_PATH", False):
        return
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import _dormant_writes

    _dormant_writes.enable(monkeypatch)

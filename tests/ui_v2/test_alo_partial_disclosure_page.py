# -*- coding: utf-8 -*-
"""ALO-2 部分缺值占比揭露：渲染層（卡尾那一行）真的畫出「僅含已確認 N／M 類，占比不代表全部；其餘金額無法計算（不是 0）」。

直接渲染 `ui_v2.alo.page._render_alo2`（以 fixtures 的 `nofx`／`full` 模型的 ALO-2 卡），不依賴 `app_alo.py`（已不存在）。
需要 streamlit；整檔 slow（畫面測試不進 fast lane，同 `test_alo_page.py`）。
"""
import pathlib
import sys

import pytest

pytestmark = pytest.mark.slow
_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "tests" / "fixtures"))
pytest.importorskip("streamlit", reason="本環境匯入不到 streamlit")


def _script(scenario: str, quiet_view: bool = False):
    import pathlib as _p
    import sys as _s

    root = _p.Path(__file__).resolve().parents[2] if "__file__" in globals() else _p.Path.cwd()
    _s.path.insert(0, str(root))
    _s.path.insert(0, str(root / "tests" / "fixtures"))
    from ui_v2.alo import logic, page
    from ui_v2_fixtures import alo as fixtures

    model = logic.build_page_model(fixtures.scenario_with(scenario))
    card = logic.find_block(model, "ALO-2")
    quiet = {"mark": "（暫時收起）", "lines": [], "unconfigured": [], "missing": False, "fetch": False} if quiet_view else None
    page._render_alo2(card, scenario, quiet=quiet)


def _rendered(scenario: str, quiet_view: bool = False) -> str:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_script, kwargs={"scenario": scenario, "quiet_view": quiet_view}, default_timeout=60).run()
    assert not at.exception, at.exception
    return " ".join(m.value for m in at.markdown)


def test_nofx部分缺值_畫面出現已證1比3類揭露():
    shown = _rendered("nofx")
    assert "合計未涵蓋" in shown
    assert "僅含已確認 1／3 類，占比不代表全部；其餘金額無法計算（不是 0）" in shown


def test_nofx收起路徑_畫面也出現已證1比3類揭露():
    """quiet（收起）分支是獨立程式路徑：把它改回 block["tail_lines"] 此測必紅（突變已驗）。"""
    shown = _rendered("nofx", quiet_view=True)
    assert "暫時收起" in shown
    assert "合計未涵蓋" in shown
    assert "僅含已確認 1／3 類，占比不代表全部；其餘金額無法計算（不是 0）" in shown


def test_full全有值_畫面沒有部分揭露句():
    shown = _rendered("full")
    assert "<td>核心（示意）</td>" in shown and "<td>66.0%</td>" in shown   # 前提：資料列真的畫出（卡頭／欄頭不算；否則下面「不含」恆為真）
    assert "占比不代表全部" not in shown and "僅含已確認" not in shown   # 新字樣；舊字樣「占比非全體」已不存在，不可再當斷言


def test_突變_頁面改回直接畫原卡尾_揭露消失():
    """變異：把頁面對 `alo2_tail_lines` 的呼叫拿掉（等同回到只畫模型卡尾），揭露句就不會出現 → 上面第一個測試必紅。"""
    from ui_v2.alo import logic

    assert logic.alo2_tail_lines.__name__ == "alo2_tail_lines"
    src = (_ROOT / "ui_v2" / "alo" / "page.py").read_text(encoding="utf-8")
    assert src.count("logic.alo2_tail_lines(block)") == 2          # 一般與收起兩條路徑都經由顯示層補揭露

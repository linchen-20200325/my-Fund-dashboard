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


def _script(scenario: str, quiet_view: bool = False, skipped: bool = False):
    import pathlib as _p
    import sys as _s

    root = _p.Path(__file__).resolve().parents[2] if "__file__" in globals() else _p.Path.cwd()
    _s.path.insert(0, str(root))
    _s.path.insert(0, str(root / "tests" / "fixtures"))
    from ui_v2.alo import logic, page
    from ui_v2_fixtures import alo as fixtures

    dataset = fixtures.scenario_with(scenario)
    if skipped:
        dataset["skipped_tabs"] = [{"tab": "保單甲", "error": "標頭格式有誤"}]
    model = logic.build_page_model(dataset)
    card = logic.find_block(model, "ALO-2")
    quiet = {"mark": "（暫時收起）", "lines": [], "unconfigured": [], "missing": False, "fetch": False} if quiet_view else None
    page._render_alo2(card, scenario, quiet=quiet)


def _rendered(scenario: str, quiet_view: bool = False, skipped: bool = False) -> str:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_script, kwargs={"scenario": scenario, "quiet_view": quiet_view, "skipped": skipped}, default_timeout=60).run()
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


_UNKNOWN_SENTENCE = "僅含已確認的類別，占比不代表全部（部分持倉未納入，總類別數未知）；其餘金額無法計算（不是 0）"


def test_退修_full全有值但保單分頁被略過_一般畫面揭露非全體_不給NM():
    """#1539 退修（GPT c7577349231）：已識別類別全有值、沒有「合計未涵蓋」行，母集仍未知 → 卡尾另成一行揭露。"""
    shown = _rendered("full", skipped=True)
    assert "<td>66.0%</td>" in shown and "合計未涵蓋" not in shown      # 前提：有占比列、沒有合計未涵蓋行
    assert _UNKNOWN_SENTENCE in shown
    assert "已確認 3／3" not in shown and "／" not in _UNKNOWN_SENTENCE


def test_退修_full全有值但保單分頁被略過_收起路徑也揭露非全體():
    shown = _rendered("full", quiet_view=True, skipped=True)
    assert "暫時收起" in shown and _UNKNOWN_SENTENCE in shown


def test_退修_full母集已知_兩條路徑都沒有揭露句():
    for quiet in (False, True):
        shown = _rendered("full", quiet_view=quiet)
        assert "占比不代表全部" not in shown


def test_退修_nofx部分缺且母集未知_畫面只有一句揭露_接在合計未涵蓋行():
    shown = _rendered("nofx", skipped=True)
    assert shown.count("占比不代表全部") == 1 and "合計未涵蓋" in shown

# -*- coding: utf-8 -*-
"""市場總覽渲染層測試。

需要 streamlit；本環境的系統 python3 匯入不到 streamlit，故缺 streamlit 時整檔 skip。
要跑起來：PYTHONPATH=<裝有 streamlit 的目錄> pytest tests/ui_v2/ -q --noconftest
"""

import pathlib
import sys

import pytest

# 整檔標 slow（客戶 2026-09-25 裁示）：畫面測試（AppTest 與真瀏覽器）不進 fast lane
# （pre-commit 的 `pytest -m "not slow"`），改由 CI slow lane 跑。
# 守衛：`tests/ui_v2/test_ui_v2_lane_guards.py` —— 拿掉這一行會紅。
pytestmark = pytest.mark.slow

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

from ui_v2.mkt import logic, page, theme  # noqa: E402
from ui_v2_fixtures import mkt as fixtures  # noqa: E402

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_APP = _ROOT / "ui_v2" / "app_mkt.py"


def _run(scenario="all_ok"):
    """把整頁真的跑起來（AppTest）。

    ⚠️ **本檔在 2026-09-24 之前沒有這支** —— 它只做原始碼層的檢查
    （「`page.py` 有沒有 import 到不該 import 的東西」那一類），
    **一次也沒有把這一頁真的渲染起來過**。
    稽核指出本輪往 `fixtures.all_datasets()` 加了兩個情境
    ＝ 替頁面新增了兩個對外可選的畫面，卻沒有任何測試渲染過它們 —— 本輪補上。
    """
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(_APP), default_timeout=60)
    at.query_params["scenario"] = scenario
    at.run()
    return at


def _rendered(at):
    """渲染出來的畫面字串。**寧可多抓，不可漏抓**（同 `hld` 那一份的教訓：
    展開區的標題列也是畫面文字，第一版漏收會讓字表掃描瞎掉一半）。"""
    out = []
    for element in at.markdown:
        out.append(element.value)
    for element in at.caption:
        out.append(element.value)
    for element in at.button:
        out.append(element.label)
    for element in at.expander:
        out.append(element.label)
    for element in at.text_input:
        out.append(element.label)
        if element.placeholder:
            out.append(element.placeholder)
        if element.value:
            out.append(str(element.value))
    for group in (at.title, at.text, at.error, at.warning, at.info, at.success):
        for element in group:
            out.append(element.value)
    return out


def test_page只呼叫logic與fixtures與theme_自己不做判定():
    """page.py 不得自己算四狀態、不得自己算欄數 —— 那些住在 logic。"""
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    for banned in ("STATE_OK =", "def columns_for_width", "def main_value_state", "def conclusion_light"):
        assert banned not in source


def test_page沒有import舊repo模組():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    for banned in ("from ui.", "from services.", "from repositories.", "from shared.", "from infra.", "import fund_fetcher"):
        assert banned not in source


def test_theme色票_青色兩值是客戶指定_底色已依2026_10_27裁示改淺色():
    # ~~assert theme.APP_BG == "#0e1117"~~ → 2026-10-27 殼層批（BL-0484；`DEC-2026-10-27-09`，決策者：客戶；有意識的政策變更，不是漏刪）：
    # 客戶裁示主內容區改淺色、深色只在側欄，「深色 app 底色 #0e1117」這一項的主內容區部分被取代；
    # 舊斷言在寫下當時為真，被權衡掉的是「主內容區也深色」。青色兩值仍是客戶逐字指定、仍鎖。
    assert theme.APP_BG == "#f6f8fa"
    assert theme.TEAL_DARK == "#0f6b6c"
    assert theme.TEAL_BRIGHT == "#5fd3d0"


def test_層三層四用expander且預設收合():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    assert "st.expander" in source
    model = logic.build_page_model(fixtures.dataset_all_ok())
    for code in ("MKT-4", "MKT-5", "MKT-6", "MKT-7"):
        assert logic.find_block(model, code)["_default_open"] is False


# ═══════ 情境註冊表：新加的 fixture 等於替頁面新增了對外可選的情境 ═══════



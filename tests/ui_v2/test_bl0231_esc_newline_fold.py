# -*- coding: utf-8 -*-
"""BL-0231：mkt／alo／set 的 `_esc` 要把含換行的空白段折掉（hld／exp 早已如此，總管 2026-10-02 M1）。

機制：這些頁把 `_esc(上游錯誤原文)` 放進 `<div>…</div>` 交給 `st.markdown(unsafe_allow_html=True)`；
CommonMark 的 HTML 區塊遇到空白行即結束，其後的字被當 Markdown 解析（標題、表格、版面截斷）。
重現（動手前，set 頁「重新取數」失敗行；AppTest 取 `at.markdown`）：
    '<div class="set-line"><span …>⛔ 取數失敗：RuntimeError：壞了\\n\\n## 偽標題\\n| a | b |</span></div>'
＝ 一個 `<div>` 裡有空白行。修法只動 `_esc`：含換行的空白段 → 一個空格；可見字不變（HTML 本來就把換行當空白顯示），
一般空白（含連續空格）、HTML escape 行為不變。

負控：把任一頁 `_esc` 改回 `html.escape(str(value), quote=True)` → 該頁的 parametrize 案轉紅。
"""
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

from ui_v2.alo import page as alo_page  # noqa: E402
from ui_v2.mkt import page as mkt_page  # noqa: E402
from ui_v2.set import page as set_page  # noqa: E402

PAGES = pytest.mark.parametrize("page", [set_page, mkt_page, alo_page], ids=["set", "mkt", "alo"])


@PAGES
@pytest.mark.parametrize("text", [
    "壞了\n\n## 偽標題\n| a | b |",
    "a\r\n\r\nb",
    "a\n \n \nb",
    "a\n\n\n\nb",
    "a\fb\vc",
    "a  \n  b",
])
def test_換行與空白行折成一個空格_輸出不含任何換行(page, text):
    out = page._esc(text)
    assert not any(ch in out for ch in "\r\n\f\v"), repr(out)
    assert "  " not in out.replace("&", "")   # 折出來的是單一空格


@PAGES
def test_空行折掉後_可見字不變(page):
    assert page._esc("壞了\n\n## 偽標題") == "壞了 ## 偽標題"
    assert page._esc("a\r\n\r\nb") == "a b"


@PAGES
def test_一般文字不受影響_連續空格與跳脫照舊(page):
    assert page._esc("A  B") == "A  B"                       # 沒有換行的連續空格原樣（行為不變）
    assert page._esc("<b>&\"'") == "&lt;b&gt;&amp;&quot;&#x27;"
    assert page._esc("無換行") == "無換行"
    assert page._esc(12.5) == "12.5" and page._esc(None) == "None"


def test_set頁附加行_上游原文帶空行時_交給markdown的字串裡沒有空白行(monkeypatch):
    seen = []
    monkeypatch.setattr(set_page, "_html", lambda markup, *a, **k: seen.append(markup))
    set_page._tone_lines([{"text": "⛔ 壞了\n\n## 偽標題\n| a | b |", "_tone": "紅"},
                          {"text": "灰字\n\n更多", "_tone": "灰"},
                          {"text": "中性\n\n字", "_tone": "中性"}])
    assert len(seen) == 3
    for markup in seen:
        assert "\n" not in markup, repr(markup)

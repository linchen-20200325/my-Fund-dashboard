# -*- coding: utf-8 -*-
"""ui_v2 五頁共用空態：函式本體只准呼叫 `st.markdown`；字樣不含數字（缺值不補 0）；輸出恆含 `data-block="ui-v2-unloaded"`。"""
from __future__ import annotations

import ast
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ui_v2 import unloaded  # noqa: E402


def test_render_unloaded_only_calls_st_markdown():
    tree = ast.parse((ROOT / "ui_v2" / "unloaded.py").read_text(encoding="utf-8"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "render_unloaded")
    calls = {f"{getattr(c.func.value, 'id', '?')}.{c.func.attr}" for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)}
    assert {c for c in calls if c.startswith("st.")} == {"st.markdown"}, calls
    imports = {(n.module or "") if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    assert not any("fixtures" in m for m in imports)


def test_unloaded_wording_has_no_digits_and_does_not_claim_failure():
    text = unloaded.UNLOADED_TEXT + unloaded.UNLOADED_NOTE
    assert not re.search(r"\d", text) and "尚未載入" in text and "不是取數失敗" in text


def test_render_unloaded_emits_title_answers_and_one_status_block():
    out: list = []
    import streamlit as st
    orig = st.markdown
    st.markdown = lambda body, **kw: out.append(body)  # type: ignore[assignment]
    try:
        unloaded.render_unloaded(title="T<x>", answers="A", title_class="tc", sub_class="sc")
    finally:
        st.markdown = orig  # type: ignore[assignment]
    html_ = "".join(out)
    assert "T&lt;x&gt;" in html_ and 'class="tc"' in html_ and 'class="sc"' in html_
    assert html_.count('data-block="ui-v2-unloaded"') == 1 and 'role="status"' in html_

# -*- coding: utf-8 -*-
"""`ui_v2/app_preview.py::_page_links()` 的逐 slug url_path 靜態守衛（#1364 後補測；純測試、不改產品碼）。

要跑：`pytest tests/ui_v2/test_preview_page_links_static.py -q --noconftest`（**不需要 streamlit**，fast lane 不會因缺 streamlit 而 skip）。

與既有守衛的分工（已先去重）：
- `test_preview_page.py` 的 `{mkt, ast, exp, hld, alo}` url_path 斷言要 AppTest（需 streamlit，slow lane）；
- `test_shell_logic.py::test_PAGES之外沒有其他導覽來源` 只數 `st.Page(` 出現次數（3）；
- 本檔：把 `_page_links` 的原始碼用 AST 取出、以假的 `st.Page` 在**不載入 streamlit** 的情況下執行，逐 slug 斷言 url_path，
  並鎖「沒有 `set` 鍵」「`hld`／`alo` 都指向合併頁 `ast`」。每條附負控（改壞原始碼的副本，守衛必紅）。
"""

import ast
import pathlib
import types

import pytest

_SRC_PATH = pathlib.Path(__file__).resolve().parents[2] / "ui_v2" / "app_preview.py"

EXPECTED = {"mkt": "mkt", "ast": "ast", "exp": "exp", "hld": "ast", "alo": "ast"}


def _pages_literal(tree):
    """`PAGES = ((slug, title, func_name), ...)` → [(slug, title, func_name)]（不執行、不 import）。"""
    node = next(n for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "PAGES" for t in n.targets))
    rows = []
    for elt in node.value.elts:
        slug, title = ast.literal_eval(elt.elts[0]), ast.literal_eval(elt.elts[1])
        rows.append((slug, title, elt.elts[2].id))
    return rows


def _run_page_links(src: str):
    tree = ast.parse(src)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_page_links")
    code = ast.get_source_segment(src, fn)
    calls = []

    def fake_page(func, title, url_path):
        calls.append((func, title, url_path))
        return types.SimpleNamespace(func=func, title=title, url_path=url_path)

    ns = {"st": types.SimpleNamespace(Page=fake_page),
          "PAGES": tuple((s, t, f"<func:{f}>") for s, t, f in _pages_literal(tree))}
    exec(compile(code, "<_page_links>", "exec"), ns)  # noqa: S102  只執行本 repo 自己的一個函式原始碼
    return ns["_page_links"](), calls


def _check(src: str):
    links, calls = _run_page_links(src)
    assert set(links) == set(EXPECTED), sorted(links)
    assert {s: p.url_path for s, p in links.items()} == EXPECTED
    assert "set" not in links, "設定頁自己不在總表的『前往該頁』清單裡"
    assert links["hld"] is links["alo"] is links["ast"], "hld／alo 都指向合併後的 ast 那一頁（同一物件）"
    assert all(url == slug for slug, (_f, _t, url) in zip(["mkt", "ast", "exp"], calls)), calls
    assert len(calls) == 3, calls


def test_page_links_逐slug_url_path與PAGES一致():
    _check(_SRC_PATH.read_text(encoding="utf-8"))


def test_page_links_頁名逐字取自PAGES():
    src = _SRC_PATH.read_text(encoding="utf-8")
    links, _ = _run_page_links(src)
    titles = {s: t for s, t, _f in _pages_literal(ast.parse(src))}
    for slug in ("mkt", "ast", "exp"):
        assert links[slug].title == titles[slug], slug


@pytest.mark.parametrize("old,new", [
    ('if slug != "set"}', 'if slug != "mkt"}'),                       # 排除錯頁（set 鍵混進來、mkt 消失）
    ("url_path=slug", 'url_path="mkt"'),                                # url_path 不再逐 slug
    ('links["hld"] = links["alo"] = links["ast"]', 'links["hld"] = links["alo"] = links["mkt"]'),  # 合併頁指錯
    ('links["hld"] = links["alo"] = links["ast"]', 'links["hld"] = links["ast"]'),                  # alo 列漏接
])
def test_負控_改壞_page_links_原始碼副本_守衛必紅(old, new):
    src = _SRC_PATH.read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "_page_links")
    seg = ast.get_source_segment(src, fn)
    assert seg.count(old) == 1, f"負控前提：`_page_links` 內該片段必須恰好出現一次（{old!r}）"
    with pytest.raises((AssertionError, KeyError)):
        _check(src.replace(seg, seg.replace(old, new)))

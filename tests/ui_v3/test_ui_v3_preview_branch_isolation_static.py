# -*- coding: utf-8 -*-
"""`ui_v3/app_preview.py` 各頁渲染分支的靜態隔離守衛（#1364 後補測；純測試、不改產品碼）。

要跑：`pytest tests/ui_v3/test_ui_v3_preview_branch_isolation_static.py -q`（**不 import streamlit、不 import ui_v3.app_preview**，
只讀原始碼的 AST；因此缺 streamlit 的環境也不會 skip）。

與既有守衛的分工（已先去重）：
- `test_ui_v3_assets_unwired_apptest.py::test_the_unwired_branch_source_has_no_data_calls_…` 只鎖 `_render_ast_unwired`，且與 AppTest 同檔
  （缺 streamlit 時整檔 skip）。本檔把同一條斷言搬到不依賴 streamlit 的檔，並補上 `_render_ast`（分派器）、`_render_ai`／`_render_ai_unwired`、
  `_render_exp`／`_render_exp_unwired`、`_render_set` 的隔離斷言，以及 `render_status` 的**名稱層**靜態檢查。
- 未動、不重複：`test_ui_v3_settings_health_page.py` 對 `_render_mkt` 快照寫入的突變測試。

各分支隔離規則（來源＝總管 #7375300320 A3／A4、No-Fake #7368586709）：
- 💼／🤖／🔍 的 unwired 分支：不得有任何取數／示範／環境／Secrets 痕跡，不得碰 ⚙️ 快照鍵，不得畫 Status Bar（`render_status`）。
- ⚙️：只讀同 session 已有快照、不取數（不 `load`、不碰 Secrets／環境）；`render_status` 只能餵 `snapshot.shell_status`。
"""

import ast
import pathlib

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_APP = _ROOT / "ui_v3" / "app_preview.py"
_PAGES = _ROOT / "ui_v3" / "pages"

#: 這些名稱出現在 unwired／唯讀分支內＝取數、示範資料、環境讀取或快照寫入的跡象。
_DATA_PATH_NAMES = frozenset({
    "load", "l2_reads", "demo_envelope", "_onebrain_slice", "fixtures", "secrets", "environ", "os", "getenv",
    "assets_source", "render_demo_banner", "render_demo_footer", "market_page", "shell_status", "adapter",
})
_SNAPSHOT_NAMES = frozenset({"SNAPSHOT_KEY", "HealthSnapshot"})


def _tree(src: str = None):
    return ast.parse(src if src is not None else _APP.read_text(encoding="utf-8"))


def _fn(tree, name):
    return next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)


def _facts(fn):
    imports = sorted(ast.unparse(n) for n in ast.walk(fn) if isinstance(n, (ast.Import, ast.ImportFrom)))
    calls = {ast.unparse(c.func) for c in ast.walk(fn) if isinstance(c, ast.Call)}
    names = ({n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
             | {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute)}
             | {a.name.split(".")[-1] for n in ast.walk(fn) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
             | {a.asname for n in ast.walk(fn) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names if a.asname})
    return imports, calls, names


def _check_all(src: str = None):
    tree = _tree(src)

    # 💼 分派器：只准呼叫 `_render_ast_unwired`，不 import 任何東西
    imports, calls, names = _facts(_fn(tree, "_render_ast"))
    assert imports == [], imports
    assert calls == {"_render_ast_unwired", "ValueError"}, calls
    assert not (_DATA_PATH_NAMES | _SNAPSHOT_NAMES | {"render_status", "session_state"}) & names, names

    # 💼 unwired：純常數封包 → build_assets_page → assets.render；OneBrain 槽走靜態預設
    imports, calls, names = _facts(_fn(tree, "_render_ast_unwired"))
    assert imports == ["from ui_v3.adapters.assets_page import build_assets_page, unwired_envelope",
                       "from ui_v3.pages import assets, onebrain_slot"], imports
    assert calls == {"assets.render", "build_assets_page", "unwired_envelope", "onebrain_slot.render"}, calls
    assert not (_DATA_PATH_NAMES | _SNAPSHOT_NAMES | {"render_status", "session_state", "render_header_unwired"}) & names, names

    # 🤖 分派器
    imports, calls, names = _facts(_fn(tree, "_render_ai"))
    assert imports == [] and calls == {"_render_ai_unwired", "ValueError"}, (imports, calls)
    assert not (_DATA_PATH_NAMES | _SNAPSHOT_NAMES | {"render_status", "session_state"}) & names, names

    # 🤖 unwired：唯一 session bundle 的 real 模式；session_state 只作為 `real_ai_view` 的引數
    fn = _fn(tree, "_render_ai_unwired")
    imports, calls, names = _facts(fn)
    assert imports == ["from ui_v3.adapters.onebrain_bundle import real_ai_view", "from ui_v3.pages import ai", "import streamlit as st"], imports
    assert calls == {"ai.render_header_unwired", "ai.render_body", "real_ai_view"}, calls
    assert not (_DATA_PATH_NAMES | _SNAPSHOT_NAMES | {"render_status"}) & names, names
    uses = [ast.unparse(a) for c in ast.walk(fn) if isinstance(c, ast.Call) and ast.unparse(c.func) == "real_ai_view" for a in c.args]
    assert uses == ["st.session_state"], uses
    assert sum(1 for n in ast.walk(fn) if isinstance(n, ast.Attribute) and n.attr == "session_state") == 1

    # 🔍 分派器
    imports, calls, names = _facts(_fn(tree, "_render_exp"))
    assert imports == [] and calls == {"_render_exp_unwired", "ValueError"}, (imports, calls)
    assert not (_DATA_PATH_NAMES | _SNAPSHOT_NAMES | {"render_status", "session_state"}) & names, names

    # 🔍 unwired：不取數、不碰 ⚙️ 快照鍵、不畫 Status Bar
    imports, calls, names = _facts(_fn(tree, "_render_exp_unwired"))
    assert not (_DATA_PATH_NAMES | _SNAPSHOT_NAMES | {"render_status", "settings_health"}) & names, names
    assert "lookup_unwired" in calls and "page.render_card" in calls, calls
    assert not any("adapters" in i and "load" in i for i in imports), imports
    assert all(i.split(" import ")[0] in {"from ui_v3.adapters.fund_lookup", "from ui_v3.pages", "from ui_v3.viewmodels.fund_lookup"}
               or i == "import streamlit as st" for i in imports), imports

    # ⚙️ 唯讀：同 session 快照 → 渲染；不取數、不碰 Secrets／環境
    fn = _fn(tree, "_render_set")
    imports, calls, names = _facts(fn)
    assert not {"load", "secrets", "environ", "os", "getenv", "fixtures", "adapter"} & names, names
    assert "adapter.load" not in calls and not any(c.endswith(".load") or c == "load" for c in calls), calls
    # 健康中心集中化（客戶 2026-12-11 糾偏）：⚙️ 在無快照時也要顯示同一架構，改由純組裝 adapter `settings_health_center.build_center(snapshot)` 產生 CenterModel。
    # 該 adapter 沒有 loader／網路／環境（純函式；見 test_ui_v3_health_center）。只放行這一個精確 import，其餘 adapters（尤其 market_page.load）仍禁止。
    assert [i for i in imports if "adapters" in i] == ["from ui_v3.adapters import settings_health_center as center_adapter"], imports
    assert "center_adapter.build_center" in calls, calls


def _render_status_sites(tree):
    """回傳 module 內所有 `render_status` 的出現處：(所在函式, 呼叫的 dotted 名稱, 引數文字)。"""
    sites = []
    for top in ast.walk(tree):
        if not isinstance(top, ast.FunctionDef):
            continue
        for c in ast.walk(top):
            if isinstance(c, ast.Call) and ast.unparse(c.func).split(".")[-1] == "render_status":
                sites.append((top.name, ast.unparse(c.func), [ast.unparse(a) for a in c.args]))
    return sites


def _check_render_status(src: str = None):
    tree = _tree(src)
    # 名稱層：模組層級不得有裸 `render_status`（from … import render_status 之後直接呼叫會繞過 `chrome.` 這個來源）
    bare = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "render_status"]
    assert bare == [], "app_preview 內不得有裸名 render_status（只准 chrome.render_status）"
    imported = [a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names if a.name == "render_status"]
    assert imported == [], "不得 from … import render_status"
    sites = _render_status_sites(tree)
    # 恰好兩處：⚙️ 讀快照、🌍 剛取到數；其餘頁（💼／🤖／🔍）一律不畫 Status Bar
    assert sorted(sites) == sorted([
        ("_render_mkt", "chrome.render_status", ["status"]),
        ("_render_set", "chrome.render_status", ["snapshot.shell_status"]),
    ]), sites
    # `chrome` 必須來自 `ui_v3.pages`
    for fname in ("_render_mkt", "_render_set"):
        imps = [ast.unparse(n) for n in ast.walk(_fn(tree, fname)) if isinstance(n, ast.ImportFrom)]
        assert any(i.startswith("from ui_v3.pages import") and "chrome" in i.split("import")[1] for i in imps), (fname, imps)


def test_各頁分支_靜態隔離():
    _check_all()


def test_render_status_名稱層只有兩個合法呼叫點():
    _check_render_status()


def test_pages層沒有第二份render_status():
    """只有 `ui_v3/pages/chrome.py` 定義／呼叫過 `render_status` 這個名稱；其他頁模組不得自畫（會繞過 app_preview 的來源規則）。"""
    hits = []
    for path in sorted(_PAGES.glob("*.py")):
        t = ast.parse(path.read_text(encoding="utf-8"))
        for n in ast.walk(t):
            nm = (n.name if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else
                  n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute) else None)
            if nm == "render_status":
                hits.append(path.name)
    assert set(hits) == {"chrome.py"}, hits


def _mutated(old: str, new: str) -> str:
    src = _APP.read_text(encoding="utf-8")
    assert src.count(old) == 1, f"負控前提：片段必須恰好出現一次（{old!r}）"
    return src.replace(old, new)


@pytest.mark.parametrize("old,new", [
    # 💼 unwired 偷接取數
    ("    assets.render(build_assets_page(unwired_envelope()))\n",
     "    import streamlit as st\n    st.secrets\n    assets.render(build_assets_page(unwired_envelope()))\n"),
    # 💼 分派器退回示範路徑
    ("    return _render_ast_unwired()", "    return _render_ast_demo()"),
    # 🤖 unwired 偷讀環境
    ("    ai.render_header_unwired()\n", "    import os\n    os.environ\n    ai.render_header_unwired()\n"),
    # 🔍 unwired 偷畫 Status Bar
    ("    page.render_css()\n", "    page.render_css()\n    from ui_v3.pages import chrome\n    chrome.render_status(None)\n"),
    # ⚙️ 偷偷取數
    ("    snapshot = st.session_state.get(settings_health.SNAPSHOT_KEY)\n",
     "    from ui_v3.adapters import market_page as adapter\n    adapter.load([])\n    snapshot = st.session_state.get(settings_health.SNAPSHOT_KEY)\n"),
])
def test_負控_隔離規則被破壞_守衛必紅(old, new):
    with pytest.raises(AssertionError):
        _check_all(_mutated(old, new))


@pytest.mark.parametrize("old,new", [
    ("        chrome.render_status(snapshot.shell_status)\n", "        chrome.render_status(snapshot)\n"),   # 餵錯物件
    ("    chrome.render_status(status)   # Status Bar", "    render_status(status)   # Status Bar"),        # 裸名繞過 chrome.
    ("    chrome.render_status(status)   # Status Bar", "    pass   # Status Bar"),                          # 🌍 漏畫
])
def test_負控_render_status_名稱層被改壞_守衛必紅(old, new):
    with pytest.raises(AssertionError):
        _check_render_status(_mutated(old, new))

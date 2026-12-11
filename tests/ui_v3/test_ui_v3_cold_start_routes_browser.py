# -*- coding: utf-8 -*-
"""冷啟動深連結（SF-O-1；O #7299730341、總管 #7300434521）：**每個路徑都用全新 Streamlit 進程、第一個請求就直達**，390／1280，再重整一次。

根因（FACT，同環境對照）：`ui_v3/app_preview.py` 旁邊有 `ui_v3/pages/`；Streamlit 進程第一個請求把它當舊式多頁 app，路徑 `/mkt`、`/ai` 與 `pages/mkt.py`、`pages/ai.py`
同名 → 直接執行頁檔（`ModuleNotFoundError: shared`、錯誤頁列出內部模組檔名）。入口搬到沒有 `pages/` 的目錄即消失（`tests/ui_v3/preview_cold_entry.py`）。
本檔鎖定：①新入口六個路徑冷啟全對；②舊入口 `/mkt`、`/ai` 的缺陷仍在（strict xfail——被修好會翻紅提醒移除標記，而不是悄悄消失）；③新入口檔的結構約束（只補路徑＋呼叫既有 `main()`、旁邊沒有 `pages/`）。
慢速測試（真伺服器＋Chromium；每個組合一個新進程）。`routes`：市場頁離線時如實顯示取數失敗，本檔不斷言資料，只斷言頁、無例外、無內部名、導覽正確。
"""
from __future__ import annotations

import ast
import pathlib
import re
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_ROOT / "tests" / "ui_v2"))
import _ui_v2_chromium  # noqa: E402  瀏覽器解析（CI 找不到要 fail）

ENTRY_NEW = _HERE / "preview_cold_entry.py"
ENTRY_OLD = _ROOT / "ui_v3" / "app_preview.py"
# S0（客戶 c7471691818；契約錨點 docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md＝C 的 #1397）：
# 舊 ROUTES 六條（/ /mkt /ast /exp /ai /set；h1 市場與趨勢／我的資產／找一檔基金／AI 投資總結／設定）→ 新 ROUTES 五條（/ai 隨頁集移除；`my` 停用不可進、無路由）。
# （/exp 的 h1：GPT 12/11 07:41Z 核准改為「🎯 標的」，與他頁同級；舊「找一檔基金」降為 h2。）
# 舊 NAV_HREFS ("", ast, exp, ai, set) → 新 ("", exp, ast, set)（可進的導覽目標；`my` 為停用項、無 href）。
ROUTES = (("/", "市場"), ("/mkt", "市場"), ("/ast", "持有"), ("/exp", "🎯 標的"), ("/set", "資料與設定"))
NAV_HREFS = ("", "exp", "ast", "set")
INTERNAL_NAMES = ("chart svg", "nas diag", "onebrain slot", "settings health", "exp lookup", "ModuleNotFoundError", "Traceback")


# ───────────── 入口檔的結構約束（快速、不需瀏覽器） ─────────────
def test_new_entry_only_fixes_the_path_and_calls_the_existing_main_and_has_no_pages_dir_beside_it():
    tree = ast.parse(ENTRY_NEW.read_text(encoding="utf-8"))
    imports = sorted({(n.module or "") if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in getattr(n, "names", [])})
    assert imports == ["pathlib", "sys", "ui_v3"], imports                    # `from ui_v3 import app_preview`（node.module == "ui_v3"）
    calls = [ast.unparse(c) for c in ast.walk(tree) if isinstance(c, ast.Call)]
    assert "app_preview.main()" in calls and not any("st." in c or "streamlit" in c for c in calls)
    assert not (ENTRY_NEW.parent / "pages").exists()                          # 旁邊沒有 pages/：根因的解
    assert (ENTRY_OLD.parent / "pages").is_dir()                              # 舊入口旁邊有（對照）；若哪天搬走，本檔 xfail 會翻紅提醒


def test_formal_entry_guard_scope_is_untouched_the_new_entry_is_not_in_any_formal_candidate_directory():
    rel = ENTRY_NEW.relative_to(_ROOT).as_posix()
    assert rel.startswith("tests/") and not any(rel.startswith(d + "/") for d in ("ui", "ui_v2", "services", "repositories", "shared", "infra", "scripts", "mcp_server", "models", ".streamlit", ".github", ".devcontainer"))
    assert "/" in rel                                                         # 不是根目錄 `*.py`


# ───────────── 真伺服器：每個組合一個新進程、第一個請求直達 ─────────────
def _first_request(entry: pathlib.Path, route: str, width: int, reload_once: bool = True) -> dict:
    api = _ui_v2_chromium.import_sync_api()
    out: dict = {}
    with _ui_v2_chromium.streamlit_server(entry) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            ctx = browser.new_context(viewport={"width": width, "height": 844}, locale="zh-TW", has_touch=width <= 768)
            page = ctx.new_page()
            page.set_default_timeout(60000)
            external, errors = [], []
            page.on("request", lambda r: external.append(r.url) if not re.match(r"^(http://127\.0\.0\.1|http://localhost|data:|blob:|about:)", r.url) else None)
            page.on("pageerror", lambda e: errors.append(str(e)))

            def snap(tag):
                page.wait_for_timeout(2500)
                body = re.sub(r"\s+", " ", page.inner_text("body"))
                h1 = page.locator("h1").first.inner_text() if page.locator("h1").count() else None
                hrefs = sorted({(a.get_attribute("href") or "") for a in page.locator("a:visible").all()} & set(NAV_HREFS + ("assets", "chrome", "chart_svg", "exp_lookup", "nas_diag", "onebrain_slot", "settings_health")))
                out[tag] = dict(h1=h1, body=body, exc=page.locator('[data-testid="stException"]').count(), hrefs=hrefs,
                                ovf=page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))

            page.goto(base + route)
            try:
                page.wait_for_selector("h1", timeout=45000)
            except Exception:  # noqa: BLE001 — 沒有 h1 本身就是要回報的缺陷（舊入口 /mkt、/ai）
                pass
            snap("first")
            if reload_once:
                page.reload()
                try:
                    page.wait_for_selector("h1", timeout=45000)
                except Exception:  # noqa: BLE001
                    pass
                snap("reload")
            out["external"], out["pageerrors"] = external, errors
        finally:
            browser.close()
    return out


def _assert_correct(snapshot: dict, expect_title: str) -> None:
    assert snapshot["h1"] and expect_title in snapshot["h1"], snapshot["h1"]
    assert snapshot["exc"] == 0 and snapshot["ovf"] <= 0, snapshot
    low = snapshot["body"]
    assert not any(n in low for n in INTERNAL_NAMES), [n for n in INTERNAL_NAMES if n in low]
    assert set(snapshot["hrefs"]) == set(NAV_HREFS), snapshot["hrefs"]          # 恰好五個導覽目標：沒有重複導覽、沒有內部頁名


@pytest.mark.slow
@pytest.mark.parametrize("width", [390, 1280])
@pytest.mark.parametrize("route,title", ROUTES)
def test_new_entry_every_route_is_correct_on_a_fresh_process_first_request_and_after_reload(route, title, width):
    out = _first_request(ENTRY_NEW, route, width)
    for tag in ("first", "reload"):
        _assert_correct(out[tag], title)
    assert out["external"] == [] and out["pageerrors"] == []


@pytest.mark.slow
@pytest.mark.parametrize("route", ["/mkt", "/ai"])
@pytest.mark.xfail(strict=True, reason="SF-O-1：舊入口 ui_v3/app_preview.py 旁邊有 pages/，冷啟動首請求 /mkt、/ai 會執行頁檔（修好或搬走 pages/ 即翻紅，請移除此標記）")
def test_known_defect_old_entry_cold_deep_links_to_mkt_and_ai_are_wrong(route):
    out = _first_request(ENTRY_OLD, route, 1280, reload_once=False)
    _assert_correct(out["first"], "市場與趨勢" if route == "/mkt" else "AI 投資總結")


@pytest.mark.slow
@pytest.mark.parametrize("route,title", [("/", "市場"), ("/ast", "持有"), ("/exp", "🎯 標的"), ("/set", "資料與設定")])
def test_old_entry_routes_that_do_not_collide_with_page_file_names_are_fine(route, title):
    out = _first_request(ENTRY_OLD, route, 1280, reload_once=False)
    snap = out["first"]
    assert snap["h1"] and title in snap["h1"] and snap["exc"] == 0 and not any(n in snap["body"] for n in INTERNAL_NAMES)   # 對照：harness 本身可達、問題只在撞名的兩條

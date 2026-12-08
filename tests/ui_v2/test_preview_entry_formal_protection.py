# -*- coding: utf-8 -*-
"""預覽入口（真的 `st.navigation`）換頁寫入保護與跨頁原文：正式路徑覆蓋。slow lane；需要 streamlit。

補回已退役示範測試（`test_preview_page.py`／`test_p15_load_failure_page.py` 中仍有產品行為對應者；
退役原因只是它們的 `biting` 夾具要 monkeypatch 已不存在的 `page.fixtures`）。產品行為仍在：

- 換頁（含「前往設定與診斷」）只換頁：save／refetch 呼叫 0 次、假試算表一列未動；
- 「前往設定與診斷」是頁面連結（`st.page_link`），不是同名按鈕；
- 載入失敗頁的原文經換頁後在設定與診斷的進階診斷照印；先失敗後成功，進階診斷那一筆拿掉；
- 沒有任何憑證時，各頁照實顯示缺失，沒有 Traceback、沒有示意字樣。

接頭沿用 `test_preview_page.py` 的 helper（`_go`／`_app_test`／`_recorders`／`settings_book`／`no_secrets`），
資料全是測試替身（假 gspread、無憑證替身）；`biting`（page.fixtures 替身）不再使用 ——
產品碼已沒有 `fixtures` 這條路，改以「各頁模組沒有 fixtures 屬性」直接斷言。
"""

import html
import pathlib
import sys

import pytest

# 整檔標 slow：畫面測試不進 fast lane（守衛：tests/ui_v2/test_ui_v2_lane_guards.py）。
pytestmark = pytest.mark.slow

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "tests"))
sys.path.insert(0, str(_HERE))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")
PV = pytest.importorskip("test_preview_page")  # 沿用預覽入口的接頭與 fixture

from ui_v2 import health, plain  # noqa: E402

no_secrets = PV.no_secrets
settings_book = PV.settings_book
DORMANT_WRITE_PATH = True   # 套用 tests/ui_v2/conftest.py 的 `_dormant_write_path`：模擬唯讀解除，讓「存檔」正控真的寫得進去

_SECRET = "zz-fake-secret-entry-guard"
_MASK = "‹已遮蔽›"
_MESSAGE = f"上游讀取失敗 token={_SECRET} /srv/app/secret_path.py"


# ═══════════════════════ 整個入口 ═══════════════════════


def test_整個入口跑得起來_預設頁是市場總覽_側邊欄寫明非正式站(no_secrets):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(PV._PREVIEW_PATH), default_timeout=120)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert [e.value for e in at.sidebar.info] == [PV.preview.PREVIEW_NOTE]
    assert "B 線 UI 預覽（非正式站）" in PV.preview.PREVIEW_NOTE
    assert "示意資料" not in at.sidebar.info[0].value
    assert PV._TITLE["mkt"] in [e.value for e in at.main.markdown]
    assert not at.main.warning


# ═══════════════════════ 無憑證：各頁照實顯示缺失 ═══════════════════════


@pytest.mark.parametrize("slug", sorted(PV._LIVE_PAGES))
def test_無憑證_四頁照實顯示缺失_沒有Traceback_沒有示意字樣(no_secrets, slug):
    # 產品碼已沒有 fixtures 這條路（不是只有 helper 沒了）：頁模組上不存在 `fixtures` 屬性。
    for page in PV._LIVE_PAGES.values():
        assert not hasattr(page, "fixtures"), page.__name__
    at = PV._go(PV._app_test(), slug)
    text = PV._main_text(at)
    where = text if slug == "set" else PV._raw_text(at, slug)
    for needle in PV._MISSING[slug]:
        assert needle in where, (slug, needle)
        if slug != "set":
            assert needle not in text, (slug, needle)
    if slug == "ast":
        from ui_v2 import active_gate

        assert text.count(active_gate.TEXT_NO_ACTIVE) == 1
        assert "取數失敗" not in text and "HOLD" not in text
        # A-DEMO-RETIRE-COVERAGE-3 第 9 項：(a) 持倉補充表的「沒設定」原文不上一般畫面（只進進階診斷）；
        # (c) 預覽入口有真的 `st.navigation`，「前往設定」是頁面連結，不該退成單頁入口才有的說明行。
        # 負控：把 `ui_v2/active_gate.py` 放行分支的 `st.caption(LINK_ELSEWHERE_TEXT)` 改成無條件印、或讓
        # 一般畫面印出 `POL.NOT_CONFIGURED_MESSAGE` → 本段轉紅。
        assert PV.POL.NOT_CONFIGURED_MESSAGE not in text
        assert active_gate.LINK_ELSEWHERE_TEXT not in text
        assert not any(active_gate.LINK_ELSEWHERE_TEXT in c.value for c in at.caption)
    assert "Traceback" not in text and "示意" not in text and "示範" not in text, slug
    assert not at.exception and not at.main.warning, slug


# ═══════════════════════ 「前往設定與診斷」只換頁 ═══════════════════════


@pytest.mark.parametrize("slug", ["mkt", "ast", "exp"])
def test_前往設定與診斷是頁面連結_指向設定_沒有同名按鈕(no_secrets, slug):
    from streamlit.util import calc_hash

    from ui_v2 import active_gate

    at = PV._go(PV._app_test(), slug)
    # 合併頁沒有 Active Sheet 時，連結是「尚未選定持倉資料來源」旁那一枚（同樣只換頁、指向設定頁）。
    label = active_gate.LINK_LABEL if slug == "ast" else health.SETTINGS_LINK_LABEL
    links = [e for e in at.get("page_link") if e.proto.label == label]
    assert len(links) == 1, [e.proto for e in at.get("page_link")]
    assert links[0].proto.page == "set" and links[0].proto.page_script_hash == calc_hash("set")
    assert health.SETTINGS_LINK_LABEL not in [b.label for b in at.button]
    assert health.SETTINGS_ELSEWHERE_TEXT not in [c.value for c in at.main.caption]


@pytest.mark.parametrize("slug", ["mkt", "ast", "exp"])
def test_畫頁面連結與換到設定與診斷_save與refetch都是0次_試算表一列未動(settings_book, monkeypatch, slug):
    calls = PV._recorders(monkeypatch)
    at = PV._go(PV._app_test(), slug)
    assert calls["load"], "正控：替身確實接在預覽的呼叫路徑上"
    assert calls["save"] == [] and calls["refetch"] == [], calls
    PV._go(at, "set")
    PV._go(at, slug)
    before = PV._book_state(settings_book)
    PV._go(at, "set")      # 等同按下連結：連結的目的地就是這一頁（上一條已驗 page 與雜湊）
    assert any(s == "set" for s, _a in calls["load"]), calls["load"]
    assert calls["save"] == [] and calls["refetch"] == [], calls
    assert PV._book_state(settings_book) == before


def test_P0_2_正控_同一組替身之下真的按存檔就記得到_試算表也真的多一列(settings_book, monkeypatch):
    """上面「0 次、一列未動」不是空掃：同一組替身與同一本假試算表，在設定與診斷真的按存檔，替身記到呼叫、試算表多一列。"""
    calls = PV._recorders(monkeypatch)
    at = PV._go(PV._app_test(), "set")
    before = PV._book_state(settings_book)
    at.text_input(key="live_alo_tolerance_pp").input("99").run()
    PV._save_set(at)
    assert calls["save"], calls
    assert PV._book_state(settings_book) != before
    assert PV._tolerance_rows(settings_book) == [["alo_tolerance_pp", "99", "float"]]


# ═══════════════════════ 載入失敗頁：原文跨頁照印、導覽只換頁 ═══════════════════════


def _boom_load(monkeypatch, slug, calls=None):
    # 預覽的 `alo` 併入合併頁 `ast`，合併頁一次載入配置與持股兩側：`alo` 讓兩個 source 的載入一起拋同一個例外。
    for name in ((slug, "hld") if slug == "alo" else (slug,)):
        source = PV._RECORDED_SOURCES[name]

        def boom(_name=name):
            if calls is not None:
                calls.append(_name)
            raise RuntimeError(_MESSAGE)

        boom.__module__ = source.__name__
        monkeypatch.setattr(source, "load_live", boom)
        monkeypatch.setattr(source, "mask_error", lambda s: s.replace(_SECRET, _MASK))


def _diag_body(at):
    diag = [e for e in at.main.expander if e.label == plain.ADVANCED_DIAG_TITLE]
    assert len(diag) == 1
    return "\n".join(html.unescape(m.value) for m in diag[0].markdown)


@pytest.mark.parametrize("slug", ("mkt", "exp", "alo"))
def test_載入失敗頁的前往設定與診斷是頁面連結_換過去看得到原文(no_secrets, monkeypatch, slug):
    _boom_load(monkeypatch, slug)
    at = PV._go(PV._app_test(), slug)
    links = [e for e in at.get("page_link") if e.proto.label == health.SETTINGS_LINK_LABEL]
    assert len(links) == 1 and links[0].proto.page == "set", [e.proto for e in at.get("page_link")]
    assert health.SETTINGS_LINK_LABEL not in [b.label for b in at.button]
    shown = PV._main_text(at)
    assert "RuntimeError" not in shown and _SECRET not in shown and "Traceback" not in shown
    PV._go(at, "set")
    body = _diag_body(at)
    assert f"⛔ 取數失敗：RuntimeError：{_MESSAGE.replace(_SECRET, _MASK)}" in body, body
    assert _SECRET not in body


@pytest.mark.parametrize("slug", ("mkt", "exp", "alo"))
def test_載入失敗頁換到設定與診斷_save與refetch都是0次_試算表一列未動(settings_book, monkeypatch, slug):
    calls = PV._recorders(monkeypatch)
    _boom_load(monkeypatch, slug)
    at = PV._go(PV._app_test(), slug)
    PV._go(at, "set")
    PV._go(at, slug)
    before = PV._book_state(settings_book)
    PV._go(at, "set")
    assert calls["save"] == [] and calls["refetch"] == [], calls
    assert PV._book_state(settings_book) == before


def test_開過市場總覽再到設定與診斷_進階診斷照印那一頁移出的原文(no_secrets):
    needle = PV._MISSING["mkt"][0]
    at = PV._go(PV._app_test(), "mkt")
    assert needle not in PV._main_text(at)          # 一般畫面不印原文
    assert needle in PV._raw_text(at, "mkt")
    PV._go(at, "set")
    body = _diag_body(at)
    assert needle in body and plain.PAGE_NAMES["mkt"] in body
    assert f"{plain.PAGE_NAMES['exp']}（" not in body      # 沒開過的頁不在「已記錄的頁」裡


def test_寫入用的原文經換頁後在設定與診斷的進階診斷照印(no_secrets):
    """`NOT_CONFIGURED_MESSAGE`（設定試算表那一句）：一般畫面 0 次、進階診斷 ≥1 次。"""
    at = PV._go(PV._app_test(), "mkt")
    assert PV.SET_REPO.NOT_CONFIGURED_MESSAGE not in PV._main_text(at)
    PV._go(at, "set")
    assert _diag_body(at).count(PV.SET_REPO.NOT_CONFIGURED_MESSAGE) >= 1


def test_設定與診斷先失敗後成功_進階診斷裡那一筆跟著拿掉(no_secrets, monkeypatch):
    source = PV._SOURCES["set"]
    real = source.load_live
    state = {"fail": True}

    def flaky():
        if state["fail"]:
            raise RuntimeError(_MESSAGE)
        return real()

    flaky.__module__ = source.__name__
    monkeypatch.setattr(source, "load_live", flaky)
    monkeypatch.setattr(source, "mask_error", lambda s: s.replace(_SECRET, _MASK))
    at = PV._go(PV._app_test(), "set")
    assert "set" in at.session_state[plain.RAW_STATE]
    assert [b.label for b in at.main.button] == []          # 錯誤畫面：沒有存檔、沒有重新取數
    state["fail"] = False
    PV._go(at, "set")
    assert "set" not in (at.session_state[plain.RAW_STATE] if plain.RAW_STATE in at.session_state else {})
    assert at.main.button, "正控：載入成功時整頁照常畫（有按鈕）"
    assert "RuntimeError" not in _diag_body(at)

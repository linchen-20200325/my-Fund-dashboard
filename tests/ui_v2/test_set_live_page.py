# -*- coding: utf-8 -*-
"""設定與診斷正式模式的執行期測試（slow lane；需要 streamlit）。

依據 docs/v2/49_data_integration_plan.md §4.7 第 4 點（同 test_mkt_live_page.py）：
把 `page` 模組上的 `fixtures` 換成「一存取就拋錯」的替身，再以正式模式呼叫 `page.render(...)`。
正式模式的任何一條路徑讀了 fixtures，這裡就紅；正控：同一個替身之下示範模式必須炸。

另走一條「真 L2 ＋ 真 L1 ＋ 假 gspread」的整合路徑（`ui_v2/set/source.py` 的三個函式），
驗草稿的存檔、重新取數與遮蔽在畫面上的樣子（M11 的 SET-2／SET-6 版）。
"""

import html as _htmlmod
import pathlib
import re
import secrets as _rnd
import sys
import types

import pytest

# 整檔標 slow：畫面測試不進 fast lane（守衛：tests/ui_v2/test_ui_v2_lane_guards.py）。
pytestmark = pytest.mark.slow

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "tests"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

import _set_live_harness as harness  # noqa: E402
from ui_v2.set import live, page  # noqa: E402

source = pytest.importorskip("ui_v2.set.source")

_MARK = "正式路徑碰到 fixtures"

_SCRIPT_LIVE = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
sys.path.insert(0, {str(pathlib.Path(__file__).resolve().parent)!r})
import _set_live_harness as h
from ui_v2.set import page
page.render(**h.LOADERS)
"""

_SCRIPT_DEMO = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
from ui_v2.set import page
page.render()
"""


def _run(script=_SCRIPT_LIVE):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_string(script, default_timeout=60)
    at.run()
    return at


def _rendered(at):
    out = [_htmlmod.unescape(e.value) for e in at.markdown] + [e.value for e in at.caption]
    for b in at.button:
        out.append(b.label)
        if b.help:
            out.append(b.help)
    out += [e.label for e in at.expander]
    return out


# ═══════════════════════ 整合環境：真 L2 ＋ 真 L1 ＋ 假 gspread ═══════════════════════

KEY = "k" + _rnd.token_hex(12)
SHEET = "sheet" + _rnd.token_hex(8)


@pytest.fixture
def real(monkeypatch):
    from _fake_settings_sheet import FakeClient, FakeSpreadsheet
    from infra import gspread_retry as GR
    from infra import source_backoff as SB
    from repositories import settings_sheet_repository as R

    class Book(FakeSpreadsheet):
        title = "客戶的設定本"

    book = Book()
    cfg = {"SETTINGS_SHEET_ID": SHEET, "FRED_API_KEY": KEY,
           "google_service_account": {"client_email": "sa@example.iam.gserviceaccount.com"}}
    monkeypatch.setattr(R, "get_secret", lambda key, default=None: cfg.get(key, default))
    monkeypatch.setattr(R, "_make_client", lambda creds: FakeClient(book))
    monkeypatch.setattr(R, "_TITLES", {})
    # 只換掉 gspread_retry 看到的 `time`（該檔只用 `time.sleep`），不動全域 `time.sleep`：
    # 全域換成空函式時，AppTest 主執行緒每 1ms 一次的輪詢（`require_widgets_deltas`）會變成不睡的忙迴圈、
    # 一直搶 GIL，腳本執行緒首次元素輸出時 streamlit 走 `inspect.stack()` 的大量 lstat 就被拖到 20～50 秒。
    monkeypatch.setattr(GR, "time", types.SimpleNamespace(sleep=lambda _s: None))
    monkeypatch.setattr(source, "st", types.SimpleNamespace(secrets=cfg, session_state={}))
    monkeypatch.setattr(source.market_indicator, "source_cooldowns", lambda: [])
    assert not hasattr(page, "fixtures")   # No-Fake：產品頁已無 fixtures 屬性（比原「碰到就炸」更強）
    # 2026-10-13：FRED 三鍵接上後，cfg 裡的 FRED_API_KEY 會被「重新取數」交下去、真的去打 FRED
    # （slow lane 另設 FRED_API_KEY 環境變數）。本檔驗 VIX 那一條的畫面，FRED 三鍵在本檔改回 pending（只在測試內）。
    _mi = source.market_indicator
    _specs = dict(_mi.INDICATOR_SPECS)
    for _key in ("credit_spread_pct", "term_spread_pct", "policy_rate_pct"):
        _specs[_key] = {**_specs[_key], "phase1": "pending", "pending_reason": "測試：本檔以 VIX 為樣本",
                        "pending_code": _mi.PENDING_FRED_RELEASE_DATE}
    monkeypatch.setattr(_mi, "INDICATOR_SPECS", _specs)
    R.clear_cache()
    SB.reset_all()
    harness.LOADERS.clear()
    harness.LOADERS.update(load_live=source.load_live, save_live=source.save_setting,
                           refetch_live=source.refetch)
    book.cfg = cfg
    yield book
    harness.LOADERS.clear()
    R.clear_cache()
    SB.reset_all()


def _stub_fetch(monkeypatch, series=None, error=None):
    from services.v2_tables import market_indicator as mi
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", lambda ticker, *a, **k: (series, error))


def _vix():
    import pandas as pd
    s = pd.Series([17.0, 18.5], index=pd.to_datetime(["2026-09-22", "2026-09-23"]), dtype=float, name="^VIX")
    s.attrs["fetched_at"] = "2026-09-25T06:00:00+00:00"
    # 2026-10-13：L1 改帶來源自報的交易所時區（客戶裁示；缺時區整鍵不寫）。本檔測畫面，替身寫 `Etc/UTC`（`exchange_zone` 不收不含 `/` 的 `UTC`），
    # 讓以世界協調時間午夜表示的既有例子觀測日不變。
    s.attrs["exchange_tz"] = "Etc/UTC"
    return s


# ═══════════════════════ 正式模式不碰 fixtures ═══════════════════════


def test_正式模式_fixtures一碰就炸的情況下照樣渲染完成(real):
    at = _run()
    assert not at.exception, [e.value for e in at.exception]
    text = "\n".join(_rendered(at))
    assert "設定試算表：客戶的設定本" in text and _MARK not in text


def test_正控_不傳載入函式只畫標準空態_不碰夾具(real):
    """正控（No-Fake 重寫）：原「同一個替身之下示範模式一定會炸」的前提（page 有 fixtures、不傳載入函式走示範）已不存在。
    現在不傳載入函式只畫標準空態：不例外、不讀任何夾具、沒有示意字樣、沒有數字。"""
    at = _run(_SCRIPT_DEMO)
    assert not at.exception, [e.value for e in at.exception]
    blocks = [e.value for e in at.markdown]
    assert any('data-block="ui-v2-unloaded"' in b for b in blocks), blocks
    text = "\n".join(blocks)
    assert "尚未載入合法真資料" in text and "示意" not in text and _MARK not in text
    assert not hasattr(page, "fixtures")


def test_只傳一部分注入函式_當場炸(real):
    harness.LOADERS.pop("refetch_live")
    at = _run()
    assert at.exception and "refetch_live" in at.exception[0].value


# ═══════════════════════ 草稿逐項 ═══════════════════════


def test_草稿剪1_頁首只留提問句_示意字樣全拿掉(real):
    at = _run()
    sub = [e.value for e in at.markdown if e.value.startswith('<div class="set-sub">')]
    assert sub == ['<div class="set-sub">畫面上的數字現在可不可信，不可信是卡在哪一段</div>']
    text = "\n".join(_rendered(at))
    # ~~for demo in ("情境", "示意值", "本頁沒有後端"):~~ → Phase 3 P0-①（有意識的更正，不是漏刪）：
    # `SET-4`「改這個鍵會影響：…」的塊代號換成塊名之後，`ALO-3` 的塊名逐字就是「情境試算卡」，只掃「情境」兩個字必誤報。
    # 要擋的是示範模式那一段標籤，所以改成逐字比對 fixtures 的那一份（同 `test_alo_live_page.py` 的做法）。
    for demo in ("示意值", "本頁沒有後端", "\u3000·\u3000情境 "):
        assert demo not in text, demo
    from ui_v2_fixtures import set as _demo
    for label in _demo.SCENARIO_LABELS.values():
        assert label not in text, label


def test_星1至星4星8星10_正常狀態都畫出來(real, monkeypatch):
    _stub_fetch(monkeypatch, _vix())
    source.refetch("市場指標")
    at = _run()
    text = "\n".join(_rendered(at))
    # ~~live.TEXT_PENDING_NAV_DIVIDEND~~ → 2026-10-09 ★1 換成 B 句（53 §7 第 1 列；有意識的更正，不是漏刪）。
    for line in (live.TEXT_PENDING_DIVIDEND, live.TEXT_LOG_SCOPE, live.TEXT_REASON_KIND_PENDING,
                 live.TEXT_REASON_TIER_PENDING, live.TEXT_MI_TIME_SCOPE, live.TEXT_SET5_NOTE,
                 "設定試算表：客戶的設定本", "資料未備"):
        assert line in text, line
    assert text.count(live.TEXT_LOG_SCOPE) == 1                     # ★3 ~~三處~~ → 只留 SET-6 一處（BL-0250 批次 1，`DEC-2026-10-19-04`）
    assert SHEET not in text and KEY not in text


def test_ID未設_存檔與重新取數都停用_燈照44外框(real):
    real.cfg.pop("SETTINGS_SHEET_ID")
    at = _run()
    assert not at.exception
    text = "\n".join(_rendered(at))
    # ~~燈照 44 外框「⛔ 取數失敗：未設定試算表 ID，暫停寫入」~~ → Phase 3 P1-⑥（44 SET-0 空狀態欄第三句，之八其三 (c-1)）：
    # 正式模式燈改灰、文案「⬜ 無法判定：尚未設定設定試算表」；其餘位置照舊那一句「⛔ 未設定試算表 ID，暫停寫入」。
    lamp = [m.value for m in at.markdown if 'class="set-lamp"' in m.value]
    assert len(lamp) == 1 and "⬜ 無法判定：尚未設定設定試算表" in lamp[0], lamp
    assert "⛔ 取數失敗：未設定試算表 ID，暫停寫入" not in text
    assert "⛔ 未設定試算表 ID，暫停寫入" in text
    save = [b for b in at.button if b.label == "存檔"][0]
    assert save.disabled and save.help == "未設定試算表 ID，暫停寫入"


def test_存檔_按下後寫進試算表_下一輪畫已存檔_再下一輪消失(real):
    at = _run()
    at.text_input(key="live_set_max_age_days").set_value("21")
    [b for b in at.button if b.label == "存檔"][0].click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert "已存檔" in "\n".join(_rendered(at))
    assert real.data("user_setting_log")[-1][:3] == ["set_max_age_days", "21", "int"]
    at.run()
    assert "已存檔" not in "\n".join(_rendered(at))


def test_存檔_型別不符_不寫_畫型別說明(real):
    at = _run()
    at.text_input(key="live_set_max_age_days").set_value("ninety")
    [b for b in at.button if b.label == "存檔"][0].click()
    at.run()
    text = "\n".join(_rendered(at))
    assert "型別說明：" in text and "已存檔" not in text
    assert "user_setting_log" not in real.tabs


def test_重新取數_配息停用_市場指標按下後寫紀錄並畫結果行(real, monkeypatch):
    # ~~淨值停用~~ → 2026-10-09 淨值層接上（客戶裁示 Q2～Q4）；「尚未接上」改以仍未接上的配息驗（有意識的更正，不是漏刪）。
    _stub_fetch(monkeypatch, _vix())
    at = _run()
    at.radio(key="live_set5_tier").set_value("配息").run()
    btn = [b for b in at.button if b.label == "重新取數"][0]
    assert btn.disabled and btn.help == "這一層級的取數尚未接上"
    at.radio(key="live_set5_tier").set_value("市場指標").run()
    btn = [b for b in at.button if b.label == "重新取數"][0]
    assert not btn.disabled
    btn.click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    text = "\n".join(_rendered(at))
    assert "取數完成：市場指標，取回 2 列；結果記在取數紀錄（層 4）" in text
    # ~~real.data("fetch_log")~~ → 2026-10-26 客戶裁示第 6 節（有意識的行為變更，不是漏刪）：取數紀錄記在本次工作階段，
    # 試算表零寫入。
    from services.v2_tables import settings_store as S
    runtime = S.session_runtime(source.st.session_state)
    assert [r["outcome"] for r in runtime.load_fetch_log()["rows"]] == ["ok"]
    assert real.writes() == []


_BOOM_SECRET = "tok" + _rnd.token_hex(8)


def _raising_refetch(exc):
    def _refetch(_tier):
        raise exc
    return _refetch


def test_BL0007_重新取數拋出非SettingsSheetError_不顯示Streamlit錯誤畫面_走既有失敗行(real):
    """BL-0007：「重新取數」注入函式拋出寫表以外的例外（L2 約定「照樣往上拋」）時，頁面不得露出 Streamlit 例外框／堆疊，
    改畫既有「⛔ 取數失敗：<型別>：<遮蔽後訊息>」失敗行（不新增字樣）；訊息經 `mask_error` 遮蔽。
    負控：`ui_v2/set/page.py::_live_refetch` 拿掉 try／except → 轉紅（at.exception 非空）。"""
    harness.LOADERS["refetch_live"] = _raising_refetch(RuntimeError(f"上游壞了 {_BOOM_SECRET}"))
    harness.LOADERS["mask_error"] = lambda text: text.replace(_BOOM_SECRET, "***")
    at = _run()
    at.radio(key="live_set5_tier").set_value("市場指標").run()
    [b for b in at.button if b.label == "重新取數"][0].click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    text = "\n".join(_rendered(at))
    assert "⛔ 取數失敗：RuntimeError：上游壞了 ***" in text, text[-600:]
    assert _BOOM_SECRET not in text


def test_BL0007_重新取數拋例外_遮蔽函式壞掉或沒給_只寫型別不帶訊息(real):
    for mask in (None, lambda text: 1 / 0):
        harness.LOADERS["refetch_live"] = _raising_refetch(ValueError(f"內含 {_BOOM_SECRET}"))
        harness.LOADERS["mask_error"] = mask
        at = _run()
        at.radio(key="live_set5_tier").set_value("市場指標").run()
        [b for b in at.button if b.label == "重新取數"][0].click()
        at.run()
        assert not at.exception, [e.value for e in at.exception]
        text = "\n".join(_rendered(at))
        assert "⛔ 取數失敗：ValueError" in text and _BOOM_SECRET not in text


def test_BL0007_存檔拋出非SettingsSheetError_轉成failed結果_不外拋(monkeypatch):
    """`_live_save`（SET-4 目前第一階段不畫，但寫入開放後會走到）：注入的 save_live 拋例外 → 該鍵記為 failed、訊息遮蔽，不外拋。
    不經 AppTest（SET-4 整塊被 `readonly` 拿掉，畫面上按不到）：以替身 `st` 直接驅動。
    負控：`_live_save` 拿掉 try／except → 例外外拋 → 轉紅。"""
    state = {}
    fake_st = types.SimpleNamespace(button=lambda *a, **k: True, session_state=state, rerun=lambda: None)
    monkeypatch.setattr(page, "st", fake_st)
    monkeypatch.setattr(live, "changed_settings", lambda inputs, values: [("set_max_age_days", "9", "int")])

    def _save(_key, _value, _kind):
        raise RuntimeError(f"寫壞了 {_BOOM_SECRET}")

    block = {"buttons": [{"label": "存檔", "_enabled": True, "disabled_reason": ""}], "inputs": []}
    ctx = {"save_live": _save, "mask_error": lambda text: text.replace(_BOOM_SECRET, "***")}
    page._live_save(block, "live", ctx)
    result = state["_set_live_save_results"]["set_max_age_days"]
    assert result["status"] == "failed" and result["attempted"] == "9"
    assert result["message"] == "RuntimeError：寫壞了 ***" and _BOOM_SECRET not in result["message"]


def _control_flow_excs():
    from streamlit.runtime.scriptrunner import RerunException, StopException
    return [KeyboardInterrupt(), SystemExit(1), StopException(), RerunException(None)]


@pytest.mark.parametrize("exc", _control_flow_excs(), ids=lambda e: type(e).__name__)
def test_BL0007_存檔_控制流例外原樣外拋_不產生失敗行(monkeypatch, exc):
    """`except Exception` 不得被擴成 `BaseException`：KeyboardInterrupt／SystemExit／Streamlit 的 StopException／
    RerunException 是控制流，必須原樣外拋，且不得寫入任何「failed」結果。負控：except 改 BaseException → 轉紅。"""
    state = {}
    monkeypatch.setattr(page, "st", types.SimpleNamespace(button=lambda *a, **k: True, session_state=state,
                                                          rerun=lambda: None))
    monkeypatch.setattr(live, "changed_settings", lambda inputs, values: [("set_max_age_days", "9", "int")])

    def _save(_key, _value, _kind):
        raise exc

    block = {"buttons": [{"label": "存檔", "_enabled": True, "disabled_reason": ""}], "inputs": []}
    with pytest.raises(type(exc)):
        page._live_save(block, "live", {"save_live": _save})
    assert "_set_live_save_results" not in state


@pytest.mark.parametrize("exc", _control_flow_excs(), ids=lambda e: type(e).__name__)
def test_BL0007_重新取數_控制流例外原樣外拋_不產生失敗行(monkeypatch, exc):
    state = {}

    class _Slot:
        def button(self, *a, **k):
            return True

        def container(self):
            import contextlib
            return contextlib.nullcontext()

    monkeypatch.setattr(page, "st", types.SimpleNamespace(empty=lambda: _Slot(), button=lambda *a, **k: True,
                                                          session_state=state, rerun=lambda: None))
    monkeypatch.setattr(page, "_html", lambda *a, **k: None)
    monkeypatch.setattr(live, "refetch_button",
                        lambda picked, notes, running=False: {"label": "x", "_enabled": True, "disabled_reason": ""})

    def _refetch(_tier):
        raise exc

    with pytest.raises(type(exc)):
        page._live_refetch("市場指標", "live", {"notes": {}, "refetch_live": _refetch})
    assert "_set_live_refetch_result" not in state


def test_BL0007_log只記例外型別_不含例外全文(monkeypatch, caplog):
    """log 只記型別（避免 URL／憑證／試算表 ID 進 log）。負控：`_LOG.warning(..., exc)` 印全文 → 轉紅。"""
    import logging
    state = {}
    monkeypatch.setattr(page, "st", types.SimpleNamespace(button=lambda *a, **k: True, session_state=state,
                                                          rerun=lambda: None))
    monkeypatch.setattr(live, "changed_settings", lambda inputs, values: [("set_max_age_days", "9", "int")])

    def _save(_key, _value, _kind):
        raise RuntimeError(f"寫壞了 {_BOOM_SECRET}")

    block = {"buttons": [{"label": "存檔", "_enabled": True, "disabled_reason": ""}], "inputs": []}
    with caplog.at_level(logging.WARNING, logger=page.__name__):
        page._live_save(block, "live", {"save_live": _save})
    logged = "\n".join(r.getMessage() for r in caplog.records)
    assert "RuntimeError" in logged and _BOOM_SECRET not in logged and "寫壞了" not in logged


def test_BL0007_重新取數_log只記例外型別_不含例外全文(monkeypatch, caplog):
    import contextlib
    import logging

    class _Slot:
        def button(self, *a, **k):
            return True

        def container(self):
            return contextlib.nullcontext()

    state = {}
    monkeypatch.setattr(page, "st", types.SimpleNamespace(empty=lambda: _Slot(), button=lambda *a, **k: True,
                                                          session_state=state, rerun=lambda: None))
    monkeypatch.setattr(page, "_html", lambda *a, **k: None)
    monkeypatch.setattr(live, "refetch_button",
                        lambda picked, notes, running=False: {"label": "x", "_enabled": True, "disabled_reason": ""})

    def _refetch(_tier):
        raise ValueError(f"內含 {_BOOM_SECRET}")

    with caplog.at_level(logging.WARNING, logger=page.__name__):
        page._live_refetch("市場指標", "live", {"notes": {}, "refetch_live": _refetch,
                                              "mask_error": lambda t: t.replace(_BOOM_SECRET, "***")})
    logged = "\n".join(r.getMessage() for r in caplog.records)
    assert "ValueError" in logged and _BOOM_SECRET not in logged and "內含" not in logged
    assert state["_set_live_refetch_result"]["fetched"] == 0


def test_重新取數_淨值層按下後只記一筆fetch_log_SET1淨值列印時間與新句(real, monkeypatch):
    """客戶 2026-10-09 裁示 Q2～Q4 ＋ 53 §7 第 4 列：淨值層可按；按下後只記一筆 `淨值` 層 `fetch_log`、
    不寫任何其他分頁；重新整理後 SET-1 淨值列印時間並在下一行印新句。"""
    import pandas as pd
    from services.v2_tables import nav_dividend as ND
    from services.v2_tables import settings_store as S

    series = pd.Series([10.0, 10.5], index=pd.to_datetime(["2026-09-23", "2026-09-24"]), dtype=float)
    series.attrs["fetched_at"] = "2026-09-25T06:00:00+00:00"
    monkeypatch.setattr(S.alo_holdings, "load_alo_tables",
                        lambda values: {"holding": [{"fund_code": "ZZNAVTESTA1", "ccy": "USD"}]})
    # 2026-10-13：淨值改走 A 鏈，替身換成 `fetch_nav_chain_with_error`（有意識的更正，不是漏刪）
    monkeypatch.setattr(ND, "fetch_nav_chain_with_error", lambda chain_code, full_key: (series, None))
    at = _run()
    at.radio(key="live_set5_tier").set_value("淨值").run()
    btn = [b for b in at.button if b.label == "重新取數"][0]
    assert not btn.disabled
    btn.click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    text = "\n".join(_rendered(at))
    assert "取數完成：淨值，取回 2 列；結果記在取數紀錄（層 4）" in text
    # ~~real.data("fetch_log")／set(real.tabs) <= {"fetch_log", "fetch_log_open"}~~ → 2026-10-26 客戶裁示第 6 節
    # （有意識的行為變更，不是漏刪）：取數紀錄記在本次工作階段，連取數紀錄分頁都不寫。
    runtime = S.session_runtime(source.st.session_state)
    assert [r["source_tier"] for r in runtime.load_fetch_log()["rows"]] == ["淨值"]
    assert real.writes() == []                                       # 不寫 nav、不寫任何分頁
    assert live.TEXT_NAV_TIME_SCOPE in "\n".join(_rendered(_run()))

def test_M11_SET版_取數失敗訊息與fetch_log逐字相同_SET2與SET6下一行加註(real, monkeypatch):
    from services.v2_tables import settings_store as S
    _stub_fetch(monkeypatch, None, f"HTTPSConnectionPool(host='127.0.0.1'): /x?api_key={KEY} refused")
    source.refetch("市場指標")
    # ~~S.load_fetch_log([])~~ → 2026-10-26 裁示第 6 節：讀本次工作階段那一份（`source.st.session_state`，下面 `_run` 共用）
    stored = S.session_runtime(source.st.session_state).load_fetch_log()["rows"][-1]["message"]
    assert KEY not in stored and "‹已遮蔽›" in stored
    at = _run()
    escaped = _htmlmod.escape(stored, quote=True)
    tables = [e.value for e in at.markdown if escaped in e.value]
    assert len(tables) == 2                                          # SET-2 與 SET-6 各一處
    for markup in tables:
        after = markup.split(escaped, 1)[1].removeprefix("</span>")   # SET-2 的訊息格帶紅色 span
        assert after.startswith('<span class="set-raw">已遮蔽憑證</span>')
    assert KEY not in "\n".join(_rendered(at))


# ═══════════════════════ 示範模式回歸 ═══════════════════════


# ───────── 新 B UI 第一階段唯讀下的休眠寫入路徑（2026-10-26） ─────────
DORMANT_WRITE_PATH = True   # 套用 tests/ui_v2/conftest.py 的 `_dormant_write_path`（原本此處逐字重複一份 autouse fixture）


# ═══════════════ 紅線掃描（No-Fake 重寫：原示範入口 `app_set.py` 路徑已退役，改掃正式畫面）═══════════════
# 原 `test_set_page.py` 的兩條紅線（現況守衛：渲染文字零方向詞零箭頭；按鈕標籤零禁詞）跑的是示範入口，
# 入口退役後那兩條只剩「紅」或「空掃」兩種結局；紅線本身是產品要守的，所以改掃**正式畫面**（本檔的 `_SCRIPT_LIVE` 路徑）。
# 有意識的搬移，不是漏刪：原兩條在 `test_set_page.py` 退役，本檔新增對應兩條。

def test_現況守衛_正式畫面零方向詞零箭頭(real):
    import _live_redline as rl
    from ui_v2.set import logic as set_logic

    at = _run()
    assert not at.exception, [e.value for e in at.exception]
    strings = rl.rendered_strings(at)
    assert strings, "一句畫面文字也沒收到 —— 這一條會變成空掃"
    assert set_logic.scan_forbidden(strings) == {}


def test_正式畫面按鈕標籤零禁詞(real):
    import _live_redline as rl
    from ui_v2.set import logic as set_logic

    at = _run()
    labels = rl.button_labels(at)
    assert labels, "一顆按鈕也沒有 —— 這一條會變成空掃"
    for label in labels:
        for word in set_logic.FORBIDDEN_BUTTON_WORDS:
            assert word not in label, (label, word)


# ═══════ 補回示範入口退役後失去覆蓋的現行頁面行為（A-DEMO-RETIRE-COVERAGE-3 第 18～21 項）═══════


def _lamp_text(at) -> str:
    lamp = [m.value for m in at.markdown if 'class="set-lamp"' in m.value]
    assert len(lamp) == 1, len(lamp)
    return " ".join(_htmlmod.unescape(re.sub(r"<[^>]+>", " ", lamp[0])).split())


def test_SET0灰燈_沒有逾期也沒有失敗來源_圖示與狀態字都在(real, monkeypatch):
    """P 表第 18 項：新鮮度上限設得夠大、市場指標有取回資料 → 無逾期、無失敗來源：⬜＋「狀態：無逾期、無失敗來源」。

    不靠顏色單獨辨識：圖示與文字同時出現。負控：把 `ui_v2/set/logic.py::_LAMP_LOOK["灰"]` 的狀態字改掉 → 轉紅；
    把上限改成 1 日（資料已逾期）→ 燈變「有逾期」，本斷言轉紅（證明這一條不是不論狀態都綠）。
    """
    _stub_fetch(monkeypatch, _vix())
    source.refetch("市場指標")
    at = _run()
    at.text_input(key="live_set_max_age_days").set_value("9999")
    [b for b in at.button if b.label == "存檔"][0].click()
    at.run()
    at = _run()
    assert not at.exception, [e.value for e in at.exception]
    lamp = _lamp_text(at)
    assert "⬜" in lamp and "狀態：無逾期、無失敗來源" in lamp, lamp
    assert "有逾期" not in lamp


def test_SET5初始狀態_重新取數停用並寫原因_層級單選的選項是四個來源層級(real):
    """P 表第 19 項：尚未選定來源層級 → 「重新取數」停用、help 為「尚未選定來源層級」；單選的選項照 44 那四個層級，起始沒有選中。

    負控：把 `ui_v2/set/live.py::refetch_button` 未選層級的停用原因拿掉（變成可按）→ 轉紅；把選項清單少一個層級 → 轉紅。
    """
    at = _run()
    assert not at.exception, [e.value for e in at.exception]
    refetch = [b for b in at.button if b.label == "重新取數"]
    assert len(refetch) == 1 and refetch[0].disabled is True
    assert refetch[0].help == "尚未選定來源層級"
    tier = [r for r in at.radio if r.key == "live_set5_tier"]
    assert len(tier) == 1 and list(tier[0].options) == ["淨值", "配息", "市場指標", "其他"], [t.options for t in tier]
    assert tier[0].value is None
    tier[0].set_value("市場指標")
    at.run()
    again = [b for b in at.button if b.label == "重新取數"][0]
    assert again.disabled is False, "選定層級之後應該可以按（正控：停用是因為沒選，不是永遠停用）"


def test_SET7_規格快照之外的欄位_單獨列出並掛未定義徽章_摘要說出來(real):
    """P 表第 20 項（SET-7）：某一塊「來源」欄用到規格快照沒有的欄位 → 該欄位單獨列出、掛「未定義」徽章，展開區標題摘要寫「另有 1 個未定義」。

    做法：包住真的 `source.load_live`，只在交給頁面的 spec 上多加一個塊來源（`nav.no_such_column`）。
    負控：把 `ui_v2/set/logic.py::_build_set7` 的 `badges: [status_badge("未定義")]` 改成空清單 → 徽章消失 → 轉紅。
    """
    original = harness.LOADERS["load_live"]

    def wrapped():
        out = original()
        spec = out["dataset"]["spec"]
        out["dataset"]["spec"] = dict(
            spec, block_sources=tuple(spec["block_sources"]) + (("HLD-1", ("nav.no_such_column",)),))
        return out

    harness.LOADERS["load_live"] = wrapped
    at = _run()
    assert not at.exception, [e.value for e in at.exception]
    box = [e for e in at.expander if e.label.startswith("欄位對照")]
    assert len(box) == 1 and "另有 1 個未定義" in box[0].label, [e.label for e in at.expander]
    body = " ".join(_htmlmod.unescape(re.sub(r"<[^>]+>", " ", m.value)) for m in box[0].markdown)
    assert "nav.no_such_column" in body and body.count("未定義") == 1, body[-400:]


def test_SET6_保留筆數上限_超出的最舊列被移除_表尾寫已移除N筆(real, monkeypatch):
    """P 表第 20 項（SET-6）：取數紀錄保留筆數＝1、本次工作階段取數 3 次 → 表上只留最新 1 列，表尾「已移除 2 筆」。

    NV：取數紀錄在這個測試環境是 runtime-store（本次工作階段、未存入試算表），不是試算表那一份。
    負控：把 `ui_v2/set/logic.py` 表尾那句 `已移除 {len(logs) - len(shown)} 筆` 的數字改成寫死 0 → 轉紅。
    """
    _stub_fetch(monkeypatch, _vix())
    at = _run()
    at.text_input(key="live_set_log_keep_rows").set_value("1")
    [b for b in at.button if b.label == "存檔"][0].click()
    at.run()
    for _ in range(3):
        source.refetch("市場指標")
    at = _run()
    assert not at.exception, [e.value for e in at.exception]
    box = [e for e in at.expander if e.label.startswith("取數紀錄")]
    assert len(box) == 1
    text = "\n".join(_htmlmod.unescape(m.value) for m in box[0].markdown) + "\n".join(c.value for c in box[0].caption)
    assert "保留筆數上限 1" in text and "已移除 2 筆" in text, text[-300:]
    assert text.count("取數完成") == 1, "表上應只留最新一列"


def test_取數失敗頁_每個資料區塊的失敗行恰好一行_不重複不缺(real):
    """P 表第 21 項：沒有服務帳戶（取數失敗的整頁情境）→ 規則參數卡、來源健康卡、取數紀錄三個資料區塊，
    各自「⛔ 尚未設定」的失敗標題掛在展開區標題上、區塊內文只再印一次失敗行 —— 每塊恰好一行，不是 0 也不是 2。

    情境腳本同一般畫面掃描那一份（`_plain_scan.SCRIPTS["set"]["取數失敗"]`）。
    負控：在 `ui_v2/set/page.py` 其中一個區塊的失敗行多印一次 → 該區塊 2 行 → 轉紅；拿掉一次 → 0 行 → 轉紅。
    """
    import _plain_scan as SCAN
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_string(SCAN.SCRIPTS["set"]["取數失敗"], default_timeout=90)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    names = ("規則參數卡", "來源健康卡", "取數紀錄")
    boxes = [e for e in at.expander if e.label.startswith(names) and "⛔" in e.label]
    assert [e.label.split("\u3000")[0] for e in boxes] == list(names), [e.label for e in at.expander]
    for box in boxes:
        body = "\n".join(_htmlmod.unescape(m.value) for m in box.markdown) + "\n".join(c.value for c in box.caption)
        assert body.count("⛔") == 1, (box.label, body.count("⛔"))

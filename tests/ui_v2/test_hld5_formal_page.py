# -*- coding: utf-8 -*-
"""持倉體檢 HLD-5 展開鈕與系統錯誤原文：正式路徑（live model）覆蓋。slow lane；需要 streamlit。

補回已退役示範測試 `tests/ui_v2/test_hld_page.py` 中仍有產品行為對應的幾條
（退役原因只是它們的 helper 經 `page.fixtures` 走示範入口；產品行為 `ui_v2/hld/page.py::_render_hld5`
與正式整頁錯誤畫面仍在）。這裡改用正式路徑：`live.build_live_model(...)` ＋ `page._render_hld5(...)`，
以及 `page.render(load_live=..., mask_error=..., save_live=...)`。

資料全部是測試內組出的**合成替身**（沿用 `tests/fixtures/ui_v2_fixtures` 的測試夾具，只在測試裡用），不進產品碼。
"""

import html
import pathlib
import sys

import pytest

# 整檔標 slow：畫面測試不進 fast lane（守衛：tests/ui_v2/test_ui_v2_lane_guards.py）。
pytestmark = pytest.mark.slow

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

_KV_OPEN_TAG = '<div class="hld-kv">'
_SECRET = "zz-fake-secret-hld5"
_MASK = "‹已遮蔽›"
_MESSAGE = f"系統層級取數失敗 token={_SECRET}"


def _holdings_ids(extra):
    """測試端用：同一份合成資料裡 BBBB 的 holding_id（與 app 內組法一致）。"""
    from ui_v2_fixtures import hld as fixtures

    ids = [h["holding_id"] for h in fixtures.scenario("full")["dataset"]["holding"] if h["fund_code"] == "BBBB"]
    return ids + (["H-BBBB-2"] if extra else [])


def _hld5_app(extra_policy_same_fund):
    from datetime import date

    from ui_v2.hld import live, logic, page
    from ui_v2_fixtures import hld as fixtures

    args = fixtures.scenario("full")
    for holding in args["dataset"]["holding"]:     # 正式模式遇 DIRECT 持倉會 raise：改掛既有保單
        if holding["policy_id"] == "DIRECT":
            holding["policy_id"] = "P-001"
    if extra_policy_same_fund:                      # 同一檔 BBBB 再掛一列（不同 holding_id）
        base = next(h for h in args["dataset"]["holding"] if h["fund_code"] == "BBBB")
        second = dict(base)
        second.update(holding_id="H-BBBB-2", policy_id="P-002", units_shares=10.0)
        args["dataset"]["holding"].append(second)
        args["dataset"]["policy"].append({**next(p for p in args["dataset"]["policy"] if p["policy_id"] == "P-001"),
                                          "policy_id": "P-002"})
    kw = {
        "direct_policy_id": "DIRECT",
        "nav_provenance": {row["fund_code"]: {"cache_fallback": False, "stale": None} for row in args["dataset"]["nav"]},
    }
    import streamlit as st

    opened = st.session_state.get(logic.HLD5_OPEN_KEY)     # 與 `page.render` 一樣：展開中是哪一列由 session 帶進模型
    model = live.build_live_model(**args, today=date(2026, 9, 28), open_fund=opened, **kw)
    page._render_hld5(logic.find_block(model, "HLD-5"))


def _run(extra=False):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_hld5_app, args=(extra,), default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _open_keys(at):
    return [b.key for b in at.button if (b.key or "").startswith("hld5_open_")]


def _opened_blocks(at):
    """畫面上展開的明細區塊（以開標籤認，不認樣式表裡的類別名）。"""
    body = "\n".join(e.value for e in at.markdown if "<style>" not in e.value)
    return body.split(_KV_OPEN_TAG)[1:]


def test_HLD5展開鈕是活的_按下去真的展開一檔_同時最多一檔():
    from ui_v2.hld import logic

    at = _run()
    hids = [k[len("hld5_open_"):] for k in _open_keys(at)]
    assert len(hids) >= 2, hids   # 少於兩檔就驗不到「展開第二檔時第一檔自動收合」
    assert _opened_blocks(at) == [], "初次載入就有一檔展開"
    assert all(at.button(key=f"hld5_open_{h}").disabled is False for h in hids)

    at.button(key=f"hld5_open_{hids[0]}").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state[logic.HLD5_OPEN_KEY] == hids[0]
    assert len(_opened_blocks(at)) == 1
    assert at.button(key=f"hld5_open_{hids[0]}").disabled is True      # 展開中的那一檔：停用、不隱藏

    at.button(key=f"hld5_open_{hids[1]}").click().run()
    assert at.session_state[logic.HLD5_OPEN_KEY] == hids[1]
    assert len(_opened_blocks(at)) == 1, "同時展開的檔數必須為 1"
    assert at.button(key=f"hld5_open_{hids[0]}").disabled is False
    assert at.button(key=f"hld5_open_{hids[1]}").disabled is True


def test_HLD5展開鈕提示_沒展開時不帶提示_展開中那一檔停用且帶原因句():
    """補回退役 S6a_展開鈕_沒展開時不帶提示（`ui_v2/hld/page.py::_render_hld5` 的 `help=`）。

    啟用中的鈕若帶「這一檔已經展開」，滑過去讀到一句假話；只有停用（已展開）那一檔才帶原因句。
    負控：把 page.py 的 `if not button["_enabled"] else None` 拿掉 → 啟用鈕也帶 help → 本測試轉紅。
    """
    from ui_v2.hld import logic

    at = _run()
    hids = [k[len("hld5_open_"):] for k in _open_keys(at)]
    assert len(hids) >= 2, hids
    for h in hids:                                     # 初次載入：全部啟用，一枚都不帶提示
        btn = at.button(key=f"hld5_open_{h}")
        assert btn.disabled is False
        assert not btn.help, (h, btn.help)
    at.button(key=f"hld5_open_{hids[0]}").click().run()
    assert not at.exception, [e.value for e in at.exception]
    opened = at.button(key=f"hld5_open_{hids[0]}")
    assert opened.disabled is True
    assert opened.help == logic.HLD5_OPEN_DISABLED_REASON == "這一檔已經展開"
    for h in hids[1:]:                                 # 其餘仍啟用的鈕：不帶提示
        other = at.button(key=f"hld5_open_{h}")
        assert other.disabled is False
        assert not other.help, (h, other.help)


def test_HLD5展開之後仍然不巢狀第二層():
    at = _run()
    before = len(at.expander)
    hid = _open_keys(at)[0][len("hld5_open_"):]
    at.button(key=f"hld5_open_{hid}").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(_opened_blocks(at)) == 1, "正控：確實展開了"
    assert len(at.expander) == before, [e.label for e in at.expander]


def test_HLD5展開之後同一個session內回不到零檔_現況釘住():
    """退役測試 A11 的現況釘樁：展開之後重跑（含查詢參數改變），展開狀態仍在，鈕仍停用。"""
    from ui_v2.hld import logic

    at = _run()
    hid = _open_keys(at)[0][len("hld5_open_"):]
    at.button(key=f"hld5_open_{hid}").click().run()
    at.query_params["noise"] = "1"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state[logic.HLD5_OPEN_KEY] == hid
    assert at.button(key=f"hld5_open_{hid}").disabled is True
    assert len(_opened_blocks(at)) == 1


def test_HLD5同基金兩張保單_頁面不崩潰_展開一列只開那一列():
    """展開鈕鍵是 `hld5_open_<holding_id>`；若改回 `fund_code`，兩列 BBBB 撞號 → DuplicateElementKey。"""
    from ui_v2.hld import logic

    at = _run(extra=True)
    keys = _open_keys(at)
    assert len(keys) == len(set(keys)) and "hld5_open_H-BBBB-2" in keys, keys
    bbbb = _holdings_ids(True)
    assert len(bbbb) == 2, bbbb
    for hid in bbbb:
        at.button(key=f"hld5_open_{hid}").click().run()
        assert not at.exception, [e.value for e in at.exception]
        assert at.session_state[logic.HLD5_OPEN_KEY] == hid
        assert len(_opened_blocks(at)) == 1
        assert at.button(key=f"hld5_open_{hid}").disabled is True
        other = next(x for x in bbbb if x != hid)
        assert at.button(key=f"hld5_open_{other}").disabled is False


# ═══════ 系統錯誤的訊息原文：正式整頁 ═══════


def _failing_page_app(secret, mask_arg, message):
    from ui_v2.hld import page

    def boom():
        raise RuntimeError(message)

    def save(*a, **k):
        return {}

    page.render(load_live=boom, mask_error=(lambda s: s.replace(secret, mask_arg)), save_live=save)


def test_系統錯誤_原文經遮蔽收進進階診斷_一般畫面只有一行狀態_沒有Traceback():
    from streamlit.testing.v1 import AppTest

    from ui_v2 import plain

    at = AppTest.from_function(_failing_page_app, args=(_SECRET, _MASK, _MESSAGE), default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    raw = [e["text"] for e in at.session_state[plain.RAW_STATE]["hld"]["entries"]]
    assert raw == [f"⛔ 取數失敗：RuntimeError：{_MESSAGE.replace(_SECRET, _MASK)}"], raw
    screen = "\n".join(html.unescape(m.value) for m in at.markdown) + "\n".join(c.value for c in at.caption)
    assert _SECRET not in screen and "Traceback" not in screen and "RuntimeError" not in screen
    alerts = [m.value for m in at.markdown if 'class="hld-line"' in m.value and "⛔" in m.value]
    assert len(alerts) == 1, alerts


def _dataset_error_app(message):
    from datetime import date

    from ui_v2.hld import page
    from ui_v2_fixtures import hld as fixtures

    args = fixtures.scenario("full")
    for holding in args["dataset"]["holding"]:
        if holding["policy_id"] == "DIRECT":
            holding["policy_id"] = "P-001"
    args["dataset"]["errors"] = {"dividend": message}
    live_args = {
        "direct_policy_id": "DIRECT",
        "today": date(2026, 9, 28),
        "nav_provenance": {row["fund_code"]: {"cache_fallback": False, "stale": None} for row in args["dataset"]["nav"]},
    }
    page.render(load_live=lambda: {"dataset": args["dataset"], "live_args": live_args},
                mask_error=lambda s: s, save_live=lambda *a, **k: {})


def test_系統錯誤_表層級取數失敗訊息原文有被記下來_不被吞():
    """正式畫面遇到某張表取數失敗（dataset['errors']）：頁面不崩潰，失敗行畫在螢幕上，訊息原文進原始訊息（進階診斷）。"""
    from streamlit.testing.v1 import AppTest

    from ui_v2 import plain

    message = "ConnectionError: 來源未回應（合成替身）"
    at = AppTest.from_function(_dataset_error_app, args=(message,), default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    screen = "\n".join(html.unescape(m.value) for m in at.markdown) + "\n".join(c.value for c in at.caption)
    assert "⛔" in screen, "取數失敗那一行沒有畫到螢幕上"
    raw = at.session_state[plain.RAW_STATE]["hld"]["entries"] if plain.RAW_STATE in at.session_state else []
    assert any(message in e["text"] for e in raw), raw

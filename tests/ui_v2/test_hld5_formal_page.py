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


# ═══════ 補回示範入口退役後失去覆蓋的現行頁面行為（A-DEMO-RETIRE-COVERAGE-3 第 1～5 項）═══════
#
# 正式整頁（`page.render(load_live=…)`）跑 `tests/fixtures/ui_v2_fixtures/hld.py` 的合成情境；
# 資料全是測試內替身，只在測試裡用。


def _scenario_page_app(name):
    from datetime import date

    from ui_v2.hld import page
    from ui_v2_fixtures import hld as fixtures

    args = fixtures.scenario(name)
    dataset = args["dataset"]
    for holding in dataset.get("holding") or []:     # 正式模式遇 DIRECT 持倉會 raise：改掛既有保單
        if holding.get("policy_id") == "DIRECT":
            holding["policy_id"] = "P-001"
    live_args = {
        "direct_policy_id": "DIRECT",
        "today": date(2026, 9, 28),
        "nav_provenance": {row["fund_code"]: {"cache_fallback": False, "stale": None}
                           for row in dataset.get("nav") or []},
    }
    page.render(load_live=lambda: {"dataset": dataset, "live_args": live_args},
                mask_error=lambda s: s, save_live=lambda *a, **k: {})


def _scenario_page(name):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_scenario_page_app, args=(name,), default_timeout=60)
    at.run()
    return at


def _screen(at) -> str:
    """畫面上讀得到的全部文字（markdown 去掉 `<style>`、說明列、展開區標題）。"""
    parts = [html.unescape(m.value) for m in at.markdown if "<style>" not in m.value]
    parts += [c.value for c in at.caption]
    parts += [e.label for e in at.expander]
    return "\n".join(parts)


def _visible(at) -> str:
    """去掉 HTML 標籤之後使用者實際看得到的字。"""
    import re

    return re.sub(r"<[^>]+>", " ", _screen(at))


def test_HLD九塊逐塊畫出_含HLD6_標題各在畫面上():
    """P 表第 1 項：九個塊碼的標題都在畫面（HLD-0～3、8 在卡頭，HLD-4～7 在展開區標題；HLD-6 原本沒有「存在」斷言）。

    負控：把 `ui_v2/hld/page.py` 的渲染表 `"HLD-6": _render_hld6` 那一格拿掉 → HLD-6 標題消失 → 本測試轉紅。
    """
    from ui_v2.hld import logic

    at = _scenario_page("full")
    assert not at.exception, [e.value for e in at.exception]
    screen = _screen(at)
    assert len(logic.BLOCK_TITLES) == 9, logic.BLOCK_TITLES
    missing = [(code, title) for code, title in logic.BLOCK_TITLES.items() if title not in screen]
    assert missing == [], missing
    hld6_label = next(e.label for e in at.expander if e.label.startswith(logic.BLOCK_TITLES["HLD-6"]))
    assert "淨值" in hld6_label and "配息" in hld6_label, hld6_label     # 展開區標題帶列數，不是空殼


def test_HLD十七個情境正式畫面_不崩潰_沒有None與nan洩漏():
    """P 表第 2 項：`ALL_SCENARIO_NAMES` 每個情境各跑一次正式整頁，畫面上看得到的字不得有 None／nan／NaN。

    NV：`badrange` 的壞區間欄位是經 `scenario()["fields"]` 注入，這個入口只送 `dataset`，所以它在這裡
    走的是「資料有、欄位沒壞」的路；壞區間本身由 hld 的 logic 測試守。
    負控：在 `_render_hld5` 的 `st.caption(block["answers"])` 後多印一句 `st.caption("None")` → 17 個情境全紅。
    """
    import re

    from ui_v2_fixtures import hld as fixtures

    bad = []
    for name in fixtures.ALL_SCENARIO_NAMES:
        at = _scenario_page(name)
        if at.exception:
            bad.append((name, "exception", [e.value[:80] for e in at.exception]))
            continue
        leak = re.findall(r"\bNone\b|\bnan\b|\bNaN\b", _visible(at))
        if leak:
            bad.append((name, "洩漏", leak[:3]))
    assert bad == [], bad


def test_HLD燈色_全空而且取數失敗是紅_全空是灰_燈的字面跟著出現():
    """P 表第 3 項：`emptyfail` 的結論燈是紅（`⛔`＋「狀態：取數失敗」），`empty` 是灰（`⬜`＋「狀態：中性」）。

    色碼讀 `.hld-lamp` 的 `--hld-tone`，與 `theme.tone_hex` 的紅／灰比，不抄十六進位字面值；
    同時斷言紅≠灰，免得兩個都被改成同一色還綠。
    負控：把 `ui_v2/hld/page.py::_render_lamp` 的 `tone = _tone(block["_tone"])` 改成固定 `_tone("灰")`
    → emptyfail 的燈變灰 → 本測試轉紅。
    """
    import re

    from ui_v2.hld import theme

    red, gray = theme.tone_hex("紅"), theme.tone_hex("灰")
    assert red != gray

    def lamp(name):
        at = _scenario_page(name)
        assert not at.exception, [e.value for e in at.exception]
        tags = [m.value for m in at.markdown if 'class="hld-lamp"' in m.value]
        assert len(tags) == 1, (name, len(tags))
        tone = re.search(r'class="hld-lamp" style="--hld-tone:([^"]+?)"', tags[0])
        assert tone, tags[0][:120]
        return tone.group(1), html.unescape(re.sub(r"<[^>]+>", " ", tags[0]))

    tone, text = lamp("emptyfail")
    assert tone == red, (tone, red)
    assert "⛔" in text and "狀態：取數失敗" in text, text
    tone, text = lamp("empty")
    assert tone == gray, (tone, gray)
    assert "⬜" in text and "狀態：中性" in text, text


def test_HLD5每一檔的標頭文字畫在畫面上():
    """P 表第 4 項：HLD-5 逐檔一行標頭（`基金名 · 基金代碼`）都畫出來，不只是展開鈕存在。

    期望的代碼 AAAA／BBBB／CCCC 是夾具寫死的三檔，不是反讀頁面自己的 `head_text`。
    負控：把 `ui_v2/hld/page.py::_render_hld5` 內 `<div class="hld-fh">{_esc(item["head_text"])}</div>` 那個
    `st.markdown` 拿掉 → 標頭消失 → 本測試轉紅。
    """
    import re

    at = _scenario_page("full")
    assert not at.exception, [e.value for e in at.exception]
    heads = []
    for m in at.markdown:
        heads += [html.unescape(t) for t in re.findall(r'<div class="hld-fh">([^<]*)</div>', m.value)]
    for code in ("AAAA", "BBBB", "CCCC"):
        assert any(h.endswith(f" · {code}") for h in heads), (code, heads)
    assert len([h for h in heads if h.rsplit(" · ", 1)[-1] in ("AAAA", "BBBB", "CCCC")]) == 3, heads


def test_HLD6說明句_畫的是現行那句_不再寫上面三張卡():
    """P 表第 5 項（低）：HLD-6 的說明句是「本頁那四塊用到的原始數字，逐筆是什麼」，舊句「上面三張卡」不得留在畫面。

    負控：把 `ui_v2/hld/logic.py` 的 `ANSWERS["HLD-6"]` 改回含「上面三張卡」的舊句 → 本測試轉紅。
    """
    at = _scenario_page("full")
    assert not at.exception, [e.value for e in at.exception]
    screen = _screen(at)
    assert "本頁那四塊用到的原始數字" in screen
    assert "上面三張卡" not in screen

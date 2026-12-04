# -*- coding: utf-8 -*-
"""持倉體檢正式模式 HLD-5 卡尾的渲染測試（S4，裁示 3-B (ii)）。slow lane；需要 streamlit。

本頁正式入口（`ui_v2/app_hld_live.py`）是 S6 的工作，尚未建；這裡以 `AppTest.from_function`
直接呼叫 `page._render_hld5`，餵正式模式組出的 HLD-5 塊（展開區預設收合，AppTest 照樣收得到內容）。
"""

# ~~本檔固定的 today `date(2026, 10, 2)`~~ → 2026-10-13 客戶裁示（狀態更新，不是漏刪）：淨值日距今**大於** 10 天 → 資料未備、不再照算。
# 假資料最後一筆淨值是 2026-09-18，10-02 已是 14 天 ⇒ 正式模式整頁資料未備，本檔要驗的「套用重算」「展開」等會變空掃。
# 一律改用恰 10 天（照用）的 9/28（5 處）；資料未備本身的驗證在 `test_hld_live_freshness.py`。

import pathlib
import sys

import pytest

# 整檔標 slow：畫面測試不進 fast lane（守衛：tests/ui_v2/test_ui_v2_lane_guards.py）。
pytestmark = pytest.mark.slow

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

from ui_v2.hld import theme  # noqa: E402


def _app(with_direct, empty):
    from datetime import date

    from ui_v2.hld import live, logic, page
    from ui_v2_fixtures import hld as fixtures

    args = fixtures.scenario("full")
    # 正式模式拿到 DIRECT 持倉會 raise（S4 第二輪 M2）：假資料裡掛 DIRECT 的持倉改掛既有保單。
    for holding in args["dataset"]["holding"]:
        if holding["policy_id"] == "DIRECT":
            holding["policy_id"] = "P-001"
    if empty:
        args["dataset"]["holding"] = []
    kw = {
        "direct_policy_id": "DIRECT",
        # S5：L2 `provenance` 形狀；全部即時取回（新鮮度另有專測，見檔尾）。
        "nav_provenance": {
            row["fund_code"]: {"cache_fallback": False, "stale": None}
            for row in args["dataset"]["nav"]
        },
    }
    if with_direct:
        kw.update(
            direct=[
                {"source": "_保單資料", "tab": "_保單資料", "row": 7},
                {"source": "保單分頁", "tab": "DIRECT", "row": 3},
                {"source": "保單分頁", "tab": "DIRECT", "row": 5},
            ],
            policy_tab_source="保單分頁",
            direct_sources={"保單分頁", "_保單資料", "_持倉補充"},
        )
    model = live.build_live_model(**args, today=date(2026, 9, 28), **kw)
    page._render_hld5(logic.find_block(model, "HLD-5"))


def _run(with_direct, empty=False):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_app, args=(with_direct, empty), default_timeout=60)
    at.run()
    assert not at.exception
    return at


def _markdown(at):
    return [m.value for m in at.markdown]


def test_卡尾黃字一行_逐筆位置灰字_排在逐檔清單之後():
    at = _run(True)
    md = _markdown(at)
    warn = f'<div class="hld-line" style="color:{theme.tone_hex("黃")}">⚠ DIRECT 列暫不支援，該筆不計入體檢（2 筆）</div>'
    gray3 = f'<div class="hld-line" style="color:{theme.tone_hex("灰")}">DIRECT 第 3 列</div>'
    gray5 = f'<div class="hld-line" style="color:{theme.tone_hex("灰")}">DIRECT 第 5 列</div>'
    assert md[-3:] == [warn, gray3, gray5]
    last_fund = max(i for i, v in enumerate(md) if 'class="hld-fh"' in v)
    assert md.index(warn) > last_fund
    assert at.expander[0].label.endswith(" · DIRECT 2 筆未列入")


def test_沒有DIRECT時_卡尾一行都不畫():
    md = _markdown(_run(False))
    assert not [v for v in md if "DIRECT" in v]


def test_持倉全空_HLD5標題只剩筆數_卡尾照畫():
    at = _run(True, empty=True)
    md = _markdown(at)
    assert at.expander[0].label.endswith("—　DIRECT 2 筆未列入")
    assert not [v for v in md + [at.expander[0].label] if "尚未建立任何持倉" in v]
    assert md[-3].endswith(">⚠ DIRECT 列暫不支援，該筆不計入體檢（2 筆）</div>")


def test_示範常數與L2一致():
    """`_app` 裡寫死的三個字面（script 跑在隔離環境、拿不到模組常數）要與 L1／L2 原始檔一致。"""
    import ast

    def const(rel, name):
        for node in ast.parse((_ROOT / rel).read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
                return ast.literal_eval(node.value)
        raise AssertionError(name)

    l1 = "repositories/policy_supplement_repository.py"
    assert const("services/v2_tables/contract.py", "DIRECT_POLICY_ID") == "DIRECT"
    assert const(l1, "POLICY_TAB_SOURCE") == "保單分頁"
    assert {const(l1, "TAB_POLICY_PROFILE"), const(l1, "TAB_HOLDING_SUPPLEMENT")} == {"_保單資料", "_持倉補充"}


# ───────────────────────── S5：舊淨值的新鮮度標示（裁示 1-A＋1-C） ─────────────────────────
# 假資料每一檔最後一筆 `nav_date` 是 2026-09-18；`days` 是台灣今天減它。AAAA 走預存那一支。


def _fresh_app(days, live_mode, name):
    from datetime import date, timedelta

    from ui_v2.hld import live, logic, page
    from ui_v2_fixtures import hld as fixtures

    args = fixtures.scenario(name)
    for holding in args["dataset"]["holding"]:
        if holding["policy_id"] == "DIRECT":
            holding["policy_id"] = "P-001"
    if live_mode:
        prov = {
            row["fund_code"]: {"cache_fallback": row["fund_code"] == "AAAA", "stale": None}
            for row in args["dataset"]["nav"]
        }
        model = live.build_live_model(
            **args, today=date(2026, 9, 18) + timedelta(days=days), direct_policy_id="DIRECT", nav_provenance=prov
        )
    else:
        model = logic.build_page_model(**args)
    for code in ("HLD-1", "HLD-2", "HLD-3", "HLD-5", "HLD-6", "HLD-8"):
        page._RENDERERS[code](logic.find_block(model, code))


def _run_fresh(days, live_mode=True, name="full"):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_fresh_app, args=(days, live_mode, name), default_timeout=60)
    at.run()
    assert not at.exception
    return "\n".join(m.value for m in at.markdown)


def _badge(text, tone):
    return f'<span class="hld-badge" style="--hld-tone:{theme.tone_hex(tone)}">{text}</span>'


# ~~`(11, "延遲 11 日", "黃")`~~ → 客戶 2026-10-13 裁示（狀態更新，不是漏刪）：11 天 ＝ 灰色「⬜ 資料未備」，
# 且 HLD-6 不再列那幾檔的淨值列（沒有分組標頭可掛）⇒ 只剩 HLD-2／HLD-3／HLD-8 的 9 枚。
@pytest.mark.parametrize("days, text, tone", [(0, "當日", "中性"), (10, "延遲 10 日", "中性"), (11, "⬜ 資料未備", "灰")])
def test_S5_徽章畫在HLD2_HLD3標頭旁_HLD8每一列_HLD6分組標頭(days, text, tone):
    md = _run_fresh(days)
    badge = _badge(text, tone)
    # HLD-2／HLD-3 每檔標頭旁（3 檔 × 2 塊）＋ HLD-8 每一列（3）＋ HLD-6 分組標頭（3，資料未備時 0）
    # 客戶 2026-10-18 裁示 BL-0375（`DEC-2026-10-18-02`；有意識的更正，不是漏刪）：11 天時預存的 AAAA ＝ 取數失敗後退回
    # 又過期 → ⛔、不掛徽章；~~9 枚~~ → 只剩 BBBB／CCCC 的 6 枚，基金 A 一枚都不掛。
    assert md.count(badge) == (12 if days <= 10 else 6)
    assert md.count(f'<div class="hld-fh">基金 A（示意） · 幣別 USD {badge}</div>') == (2 if days <= 10 else 0)
    assert md.count(f"<td>基金 A（示意） {badge}") == (1 if days <= 10 else 0)
    # ~~`colspan="6"`~~（BL-0250 批次 3-C：正式模式淨值表拿掉「來源層級」欄，分組標頭跨欄由 6 改 5；本檔直接呼叫各塊畫法、不經頁面那一串，表上逐檔延遲徽章的拿掉在頁面那一層，見 test_bl0250_batch3c_logic；有意識的更正，不是漏刪）
    assert md.count(f'<tr><td colspan="5"><b>AAAA</b> {badge}</td></tr>') == (1 if days <= 10 else 0)
    assert _badge(f"延遲 {days} 日", "黃") not in md   # 徽章不再有黃色


# ~~`(11, "⚠ 淨值取自預存序列…已超過 10 日", "黃")`~~ → 客戶 2026-10-13 裁示（狀態更新，不是漏刪）：灰、不帶 ⚠；
# HLD-6 不再列那一檔的淨值列（沒有分組可掛副標）⇒ 11 天時只剩 HLD-2／HLD-3／HLD-8／HLD-5 的 4 處。
@pytest.mark.parametrize("days, text, tone", [
    (11, "淨值取自預存序列，不是本次取得；最近一筆 2026-09-18，已超過 10 日", "灰"),
    (10, "淨值取自預存序列，不是本次取得；最近一筆 2026-09-18", "中性"),
])
def test_S5_副標畫在HLD2_HLD3_HLD8_HLD5_HLD6_只有預存那一檔(days, text, tone):
    md = _run_fresh(days)
    color = theme.tone_hex(tone)
    # S5 第二輪（紅隊建議 3）：日期整段包在不斷行的一段裡，字面不變。
    day = "2026-09-18"
    text = text.replace(day, f'<span style="white-space:nowrap">{day}</span>')
    note = f'style="color:{color}">{text}</div>'
    # HLD-2、HLD-3、HLD-8（儲存格內）、HLD-6（分組標頭下一列）各 1；HLD-5 該檔展開標頭下 1
    # 客戶 2026-10-18 裁示 BL-0375（有意識的更正，不是漏刪）：11 天時那一檔改為 ⛔ 取數失敗並寫出日期，~~4 處副標~~ → 0 處。
    if days > 10:
        assert md.count(note) == 0 and "改用 2026-09-18 的預存淨值" in md and "⛔ 取數失敗" in md
        return
    assert md.count(note) == 5
    assert f'<div class="hld-line" style="color:{color}">{text}</div>' in md          # HLD-5
    # ~~`colspan="6"`~~（BL-0250 批次 3-C：正式模式淨值表拿掉「來源層級」欄，分組標頭跨欄由 6 改 5；本檔直接呼叫各塊畫法、不經頁面那一串，表上逐檔延遲徽章的拿掉在頁面那一層，見 test_bl0250_batch3c_logic；有意識的更正，不是漏刪）
    hld6 = f'<tr><td colspan="5"><div class="hld-note" style="color:{color}">{text}</div></td></tr>'
    assert (hld6 in md) is (days <= 10)                                                # HLD-6
    assert "⚠ 淨值取自預存序列" not in md


def test_S5_HLD1卡尾第3句排在既有卡尾之後():
    # ~~`(11, "黃")` 那一組~~ → 客戶 2026-10-13 裁示（狀態更新，不是漏刪）：11 天時三檔都資料未備、沒有用到淨值，
    # 不算「取自預存序列」，卡尾第 3 句不出現（見下一條）；10 天那一組一字未改。
    md = _run_fresh(10, name="srcmiss")   # 這一組卡尾有「未列入的檔不進上表…」那兩行
    tail = f'<div class="hld-note" style="color:{theme.tone_hex("中性")}">本卡所列的檔中，1 檔的淨值取自預存序列，逐檔見 HLD-6</div>'
    assert tail in md
    assert md.index("未列入的檔不進上表") < md.index(tail)


def test_S5_HLD1卡尾第3句_11天資料未備時不出現_也不畫黃():
    md = _run_fresh(11, name="srcmiss")
    assert "本卡所列的檔中" not in md
    assert f'style="color:{theme.tone_hex("黃")}">本卡所列的檔中' not in md


def test_S5_示範模式_一個新鮮度字樣都不畫():
    md = _run_fresh(30, live_mode=False)
    for word in ("延遲", "當日", "預存序列", "colspan"):
        assert word not in md


# ───────────────────────── S6a：上線前的呈現層清理 ─────────────────────────


def _bad_sync_app(raw):
    from datetime import date

    import streamlit as st

    from ui_v2.hld import live, logic, page
    from ui_v2_fixtures import hld as fixtures

    args = fixtures.scenario("full")
    for holding in args["dataset"]["holding"]:
        if holding["policy_id"] == "DIRECT":
            holding["policy_id"] = "P-001"
    target = args["dataset"]["holding"][0]
    target["last_synced_at"] = raw
    kw = {
        "direct_policy_id": "DIRECT",
        "nav_provenance": {
            row["fund_code"]: {"cache_fallback": False, "stale": None} for row in args["dataset"]["nav"]
        },
    }
    st.session_state[logic.HLD5_OPEN_KEY] = target["holding_id"]
    model = live.build_live_model(**args, today=date(2026, 9, 28), open_fund=target["holding_id"], **kw)
    page._render_hld5(logic.find_block(model, "HLD-5"))


def _run_bad_sync(raw):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_bad_sync_app, args=(raw,), default_timeout=60)
    at.run()
    assert not at.exception
    return "\n".join(m.value for m in at.markdown)


def test_S6a_最後核對日不合格那一格_印值節點的字_顏色照狀態():
    """S3 讓那一格變成值節點，`_render_hld5` 原本把它當字串 `_esc(dict)` 印出來。"""
    from ui_v2.hld import logic

    md = _run_bad_sync("2026/09/19")
    cell = f'<span>最後核對日（只記日期）</span><b style="color:{theme.tone_hex("紅")}">{logic.ERR_TEXT}</b>'
    assert cell in md
    # dict 的字樣一個都不能上畫面（`_esc(dict)` 會印出 `&#123;&#39;_value_node&#39;…`）。
    for leak in ("_value_node", "value_text", "reason_text", "&#123;"):
        assert leak not in md, leak


def test_S6a_最後核對日合格時_照舊印字串_不帶顏色():
    md = _run_bad_sync("2026-09-19")
    assert "<span>最後核對日（只記日期）</span><b>2026-09-19</b>" in md


def _demo_full_app():
    import streamlit as st

    from ui_v2.hld import page

    st.query_params["scenario"] = "full"
    page.render()


def _render_app(live_mode):
    from ui_v2.hld import logic, page
    from ui_v2_fixtures import hld as fixtures

    if not live_mode:
        page.render()
        return

    def scrub(node):
        if isinstance(node, str):
            return node.replace(logic.HINT, "")
        if isinstance(node, dict):
            return {k: scrub(v) for k, v in node.items()}
        if isinstance(node, list):
            return [scrub(v) for v in node]
        return node

    dataset = scrub(fixtures.scenario("full")["dataset"])
    for holding in dataset["holding"]:
        if holding["policy_id"] == "DIRECT":
            holding["policy_id"] = "P-001"
    live_args = {
        "direct_policy_id": "DIRECT",
        # 2026-10-13：固定 today（原本沒給，走當下時鐘；假資料最後一筆 9/18，日期一過 9/28 就整頁資料未備）。
        "today": __import__("datetime").date(2026, 9, 28),
        "nav_provenance": {
            row["fund_code"]: {"cache_fallback": False, "stale": None} for row in dataset["nav"]
        },
    }
    page.render(load_live=lambda: {"dataset": dataset, "live_args": live_args}, mask_error=str,
                save_live=lambda *_a: {"status": "saved"})  # 2026-10-16 第 2 點：正式模式三個一起傳


def _run_render(live_mode):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_render_app, args=(live_mode,), default_timeout=60)
    at.run()
    assert not at.exception
    return [m.value for m in at.markdown]


def test_S6a_正式模式頁首副標只印提問句():
    from ui_v2.hld import logic
    from ui_v2_fixtures import hld as fixtures

    md = _run_render(True)
    answers = logic.build_page_model(**fixtures.scenario("full"))["answers"]
    assert [m for m in md if 'class="hld-sub"' in m] == [f'<div class="hld-sub">{answers}</div>']
    blob = "\n".join(md)
    for word in ("假資料", "示意", "情境 "):
        assert word not in blob, word


# ───────────────────────── S6a 第三輪：「套用」真的生效（紅隊 M1） ─────────────────────────
# `44` HLD-4：「套用」只讀欄位的當下值、重算 HLD-1、HLD-2、HLD-3、HLD-5、HLD-7、HLD-8 六塊，
# 不寫任何資料表、不改欄位的內容。原本 `page.render` 從來沒把欄位值交給 logic，按了什麼都不變。

_NEW_START = "2026-06-01"
_SAVED_END = "2026-09-19"   # 假資料 `full` 存過的迄日


def _apply_app(live_mode):
    from ui_v2.hld import logic, page
    from ui_v2_fixtures import hld as fixtures

    if not live_mode:
        import streamlit as st

        st.query_params["scenario"] = "full"
        page.render()
        return

    def scrub(node):
        if isinstance(node, str):
            return node.replace(logic.HINT, "")
        if isinstance(node, dict):
            return {k: scrub(v) for k, v in node.items()}
        if isinstance(node, list):
            return [scrub(v) for v in node]
        return node

    dataset = scrub(fixtures.scenario("full")["dataset"])
    for holding in dataset["holding"]:
        if holding["policy_id"] == "DIRECT":
            holding["policy_id"] = "P-001"
    live_args = {
        "direct_policy_id": "DIRECT",
        "today": __import__("datetime").date(2026, 9, 28),
        "nav_provenance": {
            row["fund_code"]: {"cache_fallback": False, "stale": None} for row in dataset["nav"]
        },
    }
    page.render(load_live=lambda: {"dataset": dataset, "live_args": live_args}, mask_error=str,
                save_live=lambda *_a: {"status": "saved"})  # 2026-10-16 第 2 點：正式模式三個一起傳


def _apply_run(live_mode):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_apply_app, args=(live_mode,), default_timeout=60)
    at.run()
    assert not at.exception
    return at


def _block_blob(at, code) -> str:
    """一塊在畫面上的全部文字。層 2 的卡是一整段 markdown；層 3、層 4 是一枚 expander（含標題列）。
    Phase 3 P0-①：正式模式卡頭不印塊代號，改讀 `data-block` 屬性；展開區標題以塊名起頭（示範模式照舊）。"""
    from ui_v2 import plain

    for m in at.markdown:
        if f'<span class="hld-card-code">{code}</span>' in m.value or f'data-block="{code}"' in m.value:
            return m.value
    for exp in at.expander:
        if exp.label.startswith(f"{code}　") or exp.label.startswith(f"{plain.BLOCK_NAMES[code]}　—　"):
            parts = [exp.label] + [m.value for m in exp.markdown] + [c.value for c in exp.caption]
            return "\n".join(parts)
    raise AssertionError(f"畫面上找不到 {code}")


def _models(live_mode):
    """沒按「套用」與以新區間按過「套用」的兩份模型（同一支 logic 算的，當對照）。"""
    from datetime import date

    from ui_v2.hld import live, logic
    from ui_v2_fixtures import hld as fixtures

    args = fixtures.scenario("full")
    if live_mode:
        for holding in args["dataset"]["holding"]:
            if holding["policy_id"] == "DIRECT":
                holding["policy_id"] = "P-001"
        kw = {
            "direct_policy_id": "DIRECT",
            "today": date(2026, 9, 28),
            "nav_provenance": {
                row["fund_code"]: {"cache_fallback": False, "stale": None} for row in args["dataset"]["nav"]
            },
        }
        old = live.build_live_model(**args, **kw)
        new = live.build_live_model(**args, **kw, applied_window=(_NEW_START, _SAVED_END))
    else:
        old = logic.build_page_model(**args)
        new = logic.build_page_model(**args, applied_window=(_NEW_START, _SAVED_END))
    return old, new


def _shown_strings(node, skip=()) -> set:
    """塊裡會上畫面的字。底線開頭的鍵直接掛著的字串是機器用的（例如 `_fund_code`），不收；
    底線開頭的鍵底下若是清單或 dict（例如 `_rows`），裡面的列照樣會畫出來，照收。`skip`：這一塊不畫的鍵。"""
    out = set()
    if isinstance(node, str):
        out.add(node)
    elif isinstance(node, dict):
        for key, value in node.items():
            if key in skip or (str(key).startswith("_") and not isinstance(value, (dict, list, tuple))):
                continue
            out |= _shown_strings(value)
    elif isinstance(node, (list, tuple)):
        for value in node:
            out |= _shown_strings(value)
    return out


def _diff_texts(old_block, new_block):
    # 層 2 的卡沒有收合列，`summary_text` 不上畫面。
    skip = ("summary_text",) if old_block.get("_layer") == 2 else ()
    a, b = _shown_strings(old_block, skip), _shown_strings(new_block, skip)
    return a - b, b - a


# ───────────────────────── S6a 第四輪 ─────────────────────────


def _apply_key(live_mode):
    from ui_v2.hld import logic

    hld4 = logic.find_block(_models(live_mode)[0], "HLD-4")
    return next(f"hld4_btn_{i}" for i, b in enumerate(hld4["buttons"]) if b["_action_kind"] == "套用")


def _hld4_expander(at):
    # Phase 3 P0-①：正式模式展開區標題以塊名起頭（不帶塊代號）；示範模式照舊以代號起頭。
    from ui_v2 import plain

    return next(e for e in at.expander
                if e.label.startswith("HLD-4　") or e.label.startswith(f"{plain.BLOCK_NAMES['HLD-4']}　—　"))


sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # 同目錄的共用模組


# ───────────────────────── S6a-2（客戶 2026-10-03 範圍裁示第 2～5 項） ─────────────────────────


def _key_of(live_mode, kind):
    from ui_v2.hld import logic

    hld4 = logic.find_block(_models(live_mode)[0], "HLD-4")
    return next(f"hld4_btn_{i}" for i, b in enumerate(hld4["buttons"]) if b["_action_kind"] == kind)


def _rule_values(at, index):
    return tuple(at.text_input(key=f"hld4_rule_{index}_{part}").value for part in ("indicator", "direction", "value"))


def _rule_count(at):
    return sum(1 for t in at.text_input if t.key and t.key.startswith("hld4_rule_") and t.key.endswith("_indicator"))


def _lamp(at):
    return next(m.value for m in at.markdown if 'class="hld-lamp"' in m.value)


# ───────────────────────── S6a-2 追加（客戶 2026-10-03）：刪「N 與列數相等」子句 ─────────────────────────


def _srcmiss_app():
    import streamlit as st

    from ui_v2.hld import page

    st.query_params["scenario"] = "srcmiss"
    page.render()


# ═══════════════ 紅線掃描（No-Fake 重寫：原示範入口 `app_hld.py` 路徑已退役，改掃正式畫面）═══════════════
# 原 `test_hld_page.py` 的兩條紅線（現況守衛：渲染文字零方向詞零箭頭；按鈕標籤零禁詞）跑的是示範入口 `?scenario=`，
# 入口退役後改掃**正式畫面**：同一批情境資料（tests-only 夾具）經正式入口的 `load_live` 注入。
# 有意識的搬移，不是漏刪：原兩條在 `test_hld_page.py` 退役，本檔新增對應兩條。

_REDLINE_SCENARIOS = ("full", "srcmiss", "bizexc", "fetchfail", "nothr", "empty")


def _scenario_live_app(name):
    from ui_v2.hld import page
    from ui_v2_fixtures import hld as fixtures

    dataset = fixtures.scenario(name)["dataset"]
    for holding in dataset["holding"]:
        if holding["policy_id"] == "DIRECT":
            holding["policy_id"] = "P-001"
    live_args = {
        "direct_policy_id": "DIRECT",
        "today": __import__("datetime").date(2026, 9, 28),
        "nav_provenance": {
            row["fund_code"]: {"cache_fallback": False, "stale": None} for row in dataset["nav"]
        },
    }
    page.render(load_live=lambda: {"dataset": dataset, "live_args": live_args}, mask_error=str,
                save_live=lambda *_a: {"status": "saved"})


def _run_scenario_live(name):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_scenario_live_app, args=(name,), default_timeout=60)
    at.run()
    return at


def test_現況守衛_正式畫面零方向詞零箭頭_每一個情境():
    import _live_redline as rl
    from ui_v2.hld import logic

    for scenario in _REDLINE_SCENARIOS:
        at = _run_scenario_live(scenario)
        assert not at.exception, (scenario, [e.value for e in at.exception])
        strings = rl.rendered_strings(at)
        assert strings, (scenario, "一句畫面文字也沒收到 —— 這一條會變成空掃")
        assert logic.scan_forbidden(strings) == {}, scenario


def test_正式畫面按鈕標籤零禁詞_每一個情境():
    import _live_redline as rl
    from ui_v2.hld import logic

    for scenario in _REDLINE_SCENARIOS:
        at = _run_scenario_live(scenario)
        assert not at.exception, (scenario, [e.value for e in at.exception])
        labels = rl.button_labels(at)
        assert labels or scenario in ("empty", "fetchfail"), (scenario, "一顆按鈕也沒有")
        for label in labels:
            for word in logic.FORBIDDEN_BUTTON_WORDS:
                assert word not in label, (scenario, label)


def _hostile_live_app():
    from ui_v2.hld import page
    from ui_v2_fixtures import hld as fixtures

    dataset = fixtures.scenario("full")["dataset"]
    for holding in dataset["holding"]:
        if holding["policy_id"] == "DIRECT":
            holding["policy_id"] = "P-001"
    dataset["fund_errors"] = {"nav": {"AAAA": "HTTPError 503 [點我](https://evil.example) $5"}}
    live_args = {
        "direct_policy_id": "DIRECT",
        "today": __import__("datetime").date(2026, 9, 28),
        "nav_provenance": {
            row["fund_code"]: {"cache_fallback": False, "stale": None} for row in dataset["nav"]
        },
    }
    page.render(load_live=lambda: {"dataset": dataset, "live_args": live_args}, mask_error=str,
                save_live=lambda *_a: {"status": "saved"})


def test_上游錯誤訊息原文不上一般畫面_但被收進原始訊息():
    """`test_hld_page.py::test_S2_M1_瀏覽器…` 的搭檔（No-Fake 重寫）：正式畫面不印原文，原文也沒有被吞掉。"""
    from streamlit.testing.v1 import AppTest

    from ui_v2 import plain

    at = AppTest.from_function(_hostile_live_app, default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    shown = "\n".join(e.value for e in at.markdown) + "\n".join(e.value for e in at.caption)
    assert "evil.example" not in shown and "點我" not in shown
    raw = "\n".join(e["text"] for e in at.session_state[plain.RAW_STATE]["hld"]["entries"])
    assert "evil.example" in raw and "HTTPError 503" in raw, raw

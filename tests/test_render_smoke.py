"""v19.138 — render smoke test(AppTest 實際 render,擋 production runtime bug)

背景:這輪改動有兩個 bug 是線上才現形(v19.137 UnboundLocalError 物理重排、
v18.282 key 名臆測錯),純 compile + 單元測試擋不住。本檔用 streamlit.testing.v1.AppTest
把改動的 render 函式真的跑一遍,catch uncaught exception。

涵蓋(全改動 render 路徑):
- render_macro_tab(tab1_macro 四桶 + sparkline + Z-Score 矩陣)
- render_data_guard_tab(tab5 資料診斷 + API Key 遮罩)
- render_manual_tab(tab6 系統說明書 + 原理教室)

策略:
- monkeypatch 掉所有網路 fetcher(detect_turning_points / detect_risk_radar / fetch_market_news)
- 灌入真實 shape 的 session_state(indicators / phase_info / alloc dict)
- 容忍 secrets.toml 缺失造成的 st.error(環境性,production 有)
- 失敗即印出 traceback 方便定位

§3.3 SSOT — 測資 shape 對齊 production(alloc 為 dict / indicators 各 key 真實名)
§1 Fail Loud — 任何 uncaught exception 直接 fail
"""
from __future__ import annotations

import pytest

pytestmark = pytest.mark.usefixtures("offline_http")   # 密閉：順帶的取數一律走顯式失敗替身（0 次對外嘗試）

# 真實 indicators(對齊 services/macro_service 回傳 shape)
_REAL_INDICATORS = {
    # 拐點桶 War Room
    "SAHM": {"value": 0.3, "series": [0.1, 0.2, 0.3]},
    "SLOOS": {"value": 15.0},
    # ADL shape 對齊 services/macro/us_indicators.py:R["ADL"]:
    #   value = RSP÷SPY **比值**(無因次,量級 ~0.29)、prev = **月變動 %**、unit = ""
    # 原 fixture 只給 `value: -1.5`,同時錯在兩件事:比值不可能為負,且 UI 的
    # 廣度儀表 / 情境警報吃的是月變動 % 不是比值 —— 測資自己就複製了 production 的量綱錯。
    "ADL": {"value": 0.2914, "prev": -1.5, "unit": ""},
    # 中期 / 情境
    "PMI": {"value": 48.0, "prev": 49.0},
    "CPI": {"value": 3.2},
    "CPI_YOY": {"value": 3.2},
    "UNRATE": {"value": 4.1},
    # 短線雷達
    "VIX": {"value": 22.0},
    "HY_SPREAD": {"value": 5.5, "prev": 5.3},
    "MOVE": {"value": 105.0},
    "PCR": {"value": 1.1},
    # 拐點
    "YIELD_10Y2Y": {"value": -0.3},
    "YIELD_10Y3M": {"value": -0.5},
    "CFNAI": {"value": -0.4},
    # 長期
    "M2": {"value": 3.5},
    "FED_BS": {"value": -2.0},
    "DXY": {"value": 104.0},
    "COPPER": {"value": 1.5},
    # Z-Score 矩陣其餘(避免空表)
    "PPI": {"value": 2.0},
    "FED_RATE": {"value": 4.5},
    "INFL_EXP_5Y": {"value": 2.3},
    "UNEMPLOYMENT": {"value": 4.1},
    "CONT_CLAIMS": {"value": 180},
    "CONSUMER_CONF": {"value": 100},
    "JOBLESS": {"value": 22},
    "M2_WEEKLY": {"value": 3.4},
    "PERMIT_HOUSING": {"value": 1400},
}

# 真實 phase(alloc 為 dict,對齊 services.macro_service:1085 等)
_REAL_PHASE = {
    "phase": "高峰",
    "score": 4.5,
    "alloc": {"股票": 40, "債券": 40, "現金": 20},
    "advice": "謹慎",
}


def _stub_radar():
    """產生 10 燈 stub(對齊 services.risk_radar 回傳 shape)"""
    return {k: {"signal": "🟢 平靜", "color": "#3fb950", "value": 1.0,
                "note": "stub", "label": "stub",
                "trend": [1.0, 1.2, 1.1, 1.3, 1.0, 1.2, 1.1, 1.0]}
            for k in ["vix_level", "vix_term_struct", "hy_oas_delta",
                      "yield_10y_shock", "move_level", "spx_trend_break",
                      "sox_drop", "sector_rotation", "put_call_ratio",
                      "asia_overnight"]}


def _stub_tp():
    """產生拐點偵測 stub"""
    return {k: {"signal": "🟢", "color": "#3fb950", "value": 0.1, "prev": 0.0,
                "trend": [0.1, 0.2, 0.1, 0.0, 0.1, 0.2, 0.1],
                "note": "stub", "label": "stub"}
            for k in ["pmi_diff", "yield_curve", "hy_spread",
                      "sahm_rule", "lei_cfnai"]}


def _build_driver(body: str) -> str:
    """共用 driver:sys.path + stub 網路 fetcher + 灌 session_state"""
    return f'''
import sys, os
sys.path.insert(0, os.getcwd())
os.environ["FRED_API_KEY"] = "x" * 32

# stub 所有網路 fetcher(避免 CI 卡住、避免本機環境差異)
import services.risk_radar as _rr
import services.macro as _ms
import fund_fetcher as _ff
_rr.detect_risk_radar = lambda *a, **k: {_stub_radar()!r}
_rr.summarize_radar = lambda *a, **k: {{"level": "平靜", "color": "#3fb950",
                                         "red": 0, "yellow": 0, "green": 10, "gray": 0}}
_ms.detect_turning_points = lambda *a, **k: {_stub_tp()!r}
_ms.detect_systemic_risk = lambda *a, **k: {{"score": 0, "level": "低", "factors": []}}
_ff.fetch_market_news = lambda *a, **k: []

import streamlit as st
{body}
'''


def _assert_no_uncaught(at, label: str):
    """確認 AppTest run 後無 uncaught exception。
    容忍 st.error / st.warning(降級展示,§1 Fail Loud 該行為)。
    """
    if at.exception:
        msgs = []
        for e in at.exception:
            msgs.append(f"{e.type}: {str(e.value)[:300]}")
        pytest.fail(f"{label} 有 uncaught exception:\n" + "\n".join(msgs))


@pytest.fixture(autouse=False)
def _restore_polluted_module_attrs():
    """v19.175:_build_driver 產生的 AppTest 腳本會在 process module-level
    覆寫 services.risk_radar / services.macro_service / fund_fetcher 的函式,
    且**不會自動還原** — 導致後續 test 拿到 stub lambda(例如 summarize_radar
    被換成 `lambda: {"color": "#3fb950"}`,污染 test_risk_radar)。

    此 fixture 在 test 前 snapshot 原始函式,test 結束後還原,杜絕跨檔污染。
    """
    import fund_fetcher as _ff
    import services.macro as _ms
    import services.risk_radar as _rr
    _snapshot = {
        (_rr, "detect_risk_radar"): _rr.detect_risk_radar,
        (_rr, "summarize_radar"):   _rr.summarize_radar,
        (_ms, "detect_turning_points"): _ms.detect_turning_points,
        (_ms, "detect_systemic_risk"):  _ms.detect_systemic_risk,
        (_ff, "fetch_market_news"):     _ff.fetch_market_news,
    }
    yield
    for (mod, name), val in _snapshot.items():
        setattr(mod, name, val)


@pytest.mark.slow
class TestRenderSmoke:
    """v19.138 — 改動 render 路徑 smoke test"""

    @classmethod
    def setup_class(cls):
        # streamlit.testing.v1 在 streamlit 1.30+ 才有,缺則 skip
        try:
            from streamlit.testing.v1 import AppTest  # noqa: F401
        except ImportError:
            pytest.skip("streamlit.testing.v1.AppTest 不可用(streamlit < 1.30)")

    # v19.175:autouse 還原被 _build_driver 污染的 module attrs
    @pytest.fixture(autouse=True)
    def _auto_restore(self, _restore_polluted_module_attrs):
        yield

    def test_render_macro_tab_four_horizons(self):
        """tab1_macro:v19.134 物理重排後 4 桶完整 render"""
        from streamlit.testing.v1 import AppTest
        drv = _build_driver(f'''
st.session_state["macro_done"] = True
st.session_state["indicators"] = {_REAL_INDICATORS!r}
st.session_state["phase_info"] = {_REAL_PHASE!r}
st.session_state["macro_last_update"] = None
st.session_state["portfolio_funds"] = []
from ui.tab1_macro import render_macro_tab
render_macro_tab()
''')
        at = AppTest.from_string(drv, default_timeout=90)
        at.run()
        _assert_no_uncaught(at, "render_macro_tab")
        # 應該有相當量的 markdown 元素(4 桶 + Z-Score + 雷達)
        assert len(at.markdown) > 10, "render 元素數量太少,可能短路"

    def test_render_data_guard_tab(self):
        """tab5:v19.135 API Key 遮罩 + Section ⓪ 覆蓋率表"""
        from streamlit.testing.v1 import AppTest
        drv = _build_driver(f'''
st.session_state["indicators"] = {_REAL_INDICATORS!r}
from ui.tab5_data_guard import render_data_guard_tab
render_data_guard_tab()
''')
        at = AppTest.from_string(drv, default_timeout=60)
        at.run()
        _assert_no_uncaught(at, "render_data_guard_tab")

    def test_render_manual_tab(self):
        """tab6:v19.136 系統說明書 + 原理教室 ~~sub-tab~~ **單頁 + 錨點目錄**。

        ⚠️ **2026-09-01 就地更正「sub-tab」三個字。有意識的更正，不是漏刪**
        （日期 **2026-09-01** · 決策者：**AI 總管** · 依據：**實測**
        `git grep -c -F ".tabs(" ffad4ca -- ui/tab6_manual.py` → **無輸出（0）**；
        同一指令對 `origin/main` → **1**）。
        **舊表述在它寫下的當天是對的**：說明書那時確實是 10 個 `st.tabs` 子分頁。
        **被權衡掉的是它的時態** —— 那個載體**就是本 PR 拆掉的**
        （commit `10a8433`），現況為單頁 + 錨點目錄（`_CHAPTERS` + `_render_toc()`）。

        ⛔ **「原理教室」四個字刻意不動 —— 它不是本 PR 打壞的。**
        它在 **base 上就已經是假的**：總經原理教室已於 **v19.317** 說明書瘦身時
        整段砍除（同源殘留至少還有三處：**本檔的 module docstring**、`conftest.py`
        提到 `test_manual_classroom.py` 退役的那行、`tests/test_macro_thresholds_v2.py`
        講「v19.317 說明書瘦身」的那段 —— **刻意不寫行號**，行號會被下一次編輯弄假，
        用 `grep -rn 原理教室` 找即可）。
        那是**既有債**，依 **§-1**「沒實際 bug／沒具體需求 → 不要動」**不夾帶**；
        本次只改「是我打壞的」那一半。
        """
        from streamlit.testing.v1 import AppTest
        drv = _build_driver('''
from ui.tab6_manual import render_manual_tab
render_manual_tab()
''')
        at = AppTest.from_string(drv, default_timeout=60)
        at.run()
        _assert_no_uncaught(at, "render_manual_tab")
        # ⚠️ 2026-08-06:移除「台股 TPI」幽靈章節(三個權重常數存在,但全站零計算
        # 零渲染,說明書描述了一個不存在的功能)後 sub-tab 11 → 10,原本釘死的
        # 30 會誤紅。本條的用意是「render 沒有早期爆掉只剩零星元素」,精確章節
        # ~~清單由 tests/test_tab6_manual.py 的 sub-tab 斷言守~~ —— 兩條分工,
        # 不要在這裡釘章節數。
        #
        # ⚠️ **2026-09-01 就地更正上面那條劃線：它指的東西已被本 PR 拆掉。**
        #    **有意識的更正,不是漏刪**(日期 **2026-09-01** · 決策者:**AI 總管**
        #    · 依據:**實測**)。
        #    **舊表述在它寫下的當天是對的**:`tests/test_tab6_manual.py` 那時確實有
        #    `test_render_calls_streamlit_tabs_with_10_subtabs`,斷言
        #    `len(captured_labels) == 10`,「精確章節清單」確實由它守。
        #    **被權衡掉的是它的指涉對象** —— 本 PR 把該測試改名為
        #    `test_render_draws_10_chapters_as_a_single_page`,斷言反轉為
        #    `captured_labels == []`(「說明書不得再開 sub-tab」)。
        #    **它現在守的是「不准有 sub-tab」,不再是「精確章節清單」。**
        #    **現行的精確章節清單守衛 = `tests/test_manual_anchor_toc.py`**
        #    (`test_toc_and_sections_agree` / `test_chapter_titles_are_rendered_verbatim`
        #    / `test_every_chapter_key_is_called_once_in_order`),
        #    外加 `tests/test_tab6_manual.py::test_manual_has_no_phantom_chapters`。
        #    「兩條分工、不要在這裡釘章節數」的**分工原則本身未變**,換的是另一條是誰。
        #
        # 📌 **上面 2026-08-06 那段「後 sub-tab 11 → 10」刻意不劃線** ——
        #    它是**當日的歷史紀錄**,2026-08-06 當天說明書確實是 sub-tab、確實 11 → 10,
        #    **這句話沒有變成假的**(劃掉一句為真的歷史紀錄,本身才是竄改)。
        #    但它講的那個**載體**已隨本 PR 消失,故在此點名,免得讀者反推出
        #    「說明書現在還有 sub-tab」。
        #
        # ⚠️ **2026-08-31 就地更正：只數 `at.markdown` 是把「總量代理」寫成了
        # 「單一元素型別代理」。有意識的更正,不是漏刪**(決策者:AI 總管)。
        # ~~assert len(at.markdown) > 20~~
        # **舊寫法的理由仍然成立**:本條要驗的是「render 沒有早期爆掉只剩零星元素」,
        # 拿一個總量門檻當代理是對的。**被權衡掉的是它的分母** —— 說明書把 11 個
        # 章節標題從 `st.markdown("### …")` 改成 `st.subheader(anchor=…)` 之後,
        # 那 11 個元素**換了型別而不是消失**(實測 base:markdown 26 / subheader 0;
        # head:markdown 16 / subheader 11,26 − 11 + 1 = 16,+1 是新增的目錄那行)。
        # 也就是說舊寫法會因為**一次純渲染型別的搬遷**而誤紅,它數的東西一開始就選窄了。
        # ⛔ **刻意不把門檻從 20 調到 15** —— 那是把「數多少」改小(舊門檻在 26 上留
        #    6 個餘裕 ≈ 23%,`>15` 在 16 上只留 1 個 ≈ 6%,從門檻退化成絆線),
        #    而且元素型別耦合一點都沒解決,下次再搬一個標題還是會紅。
        #    這裡改的是「**數什麼**」:把說明書實際用到的四種靜態元素全部算進來。
        # **三判準複驗(2026-08-31 實測)**:① 本寫法在 base `cc37709` 上也綠
        #    (33 > 30,證明不是為新版量身訂做);② 突變「`render_manual_tab()` 在
        #    caption 之後就 `return`」→ 本條轉紅(門檻沒被抽空);③ 意圖保留
        #    (仍是總量代理,精確章節清單仍由 tests/test_manual_anchor_toc.py 守)。
        # ⚠️ **誠實揭露(這條修不掉,也不打算在這裡修)**:`len(...)` 這種**計數**門檻
        #    **抓不到「內容被刪」** —— 本組實測把某一章 534 字元的教學表換成空字串
        #    (語法合法、AST 驗過),本條與 tests/test_manual_anchor_toc.py +
        #    tests/test_tab6_manual.py 全套**全綠**,`markdown` 仍 16、四元素總量仍 36。
        #    這是計數代理的
        #    **既有性質**,不是本批造成的;**別把「門檻修好了」讀成「內容守住了」**。
        _n = (len(at.markdown) + len(at.subheader)
              + len(at.caption) + len(at.dataframe))
        assert _n > 30, (
            f"說明書 render 元素太少({_n}；markdown={len(at.markdown)} "
            f"subheader={len(at.subheader)} caption={len(at.caption)} "
            f"dataframe={len(at.dataframe)})")

    def test_render_macro_tab_unbound_regression(self):
        """v19.137 回歸:物理重排不該再出現 UnboundLocalError"""
        from streamlit.testing.v1 import AppTest
        # 用最小 indicators(只給 ADL 觸發 < -2 走入情境判斷區)
        # ADL 的觸發量是**月變動 %**(`prev`),不是 `value` 的 RSP÷SPY 比值 —— 原 fixture
        # 把 -3.0 放在 `value`,修正接線後就走不進 Situation B,本回歸等於空跑。
        _min_ind = {"ADL": {"value": 0.2814, "prev": -3.0, "unit": ""},
                    "PMI": {"value": 45.0}, "SAHM": {"value": 0.2}}
        drv = _build_driver(f'''
st.session_state["macro_done"] = True
st.session_state["indicators"] = {_min_ind!r}
st.session_state["phase_info"] = {_REAL_PHASE!r}
st.session_state["macro_last_update"] = None
st.session_state["portfolio_funds"] = []
from ui.tab1_macro import render_macro_tab
render_macro_tab()
''')
        at = AppTest.from_string(drv, default_timeout=90)
        at.run()
        _assert_no_uncaught(at, "render_macro_tab(UnboundLocal 回歸)")


# ════════════════════════════════════════════════════════════════
# v19.143 P0 — Streamlit 不准 nested st.expander
# v19.139 把「其餘 N 則」做成 inner expander → 線上炸:
#   StreamlitAPIException: "Expanders may not be nested inside other expanders."
# 用 AST 靜態守衛防回歸(無需 AppTest,fast lane 跑得到)。
# ════════════════════════════════════════════════════════════════
def test_no_nested_expanders_in_tab1_macro():
    """靜態 AST 守衛:ui/tab1_macro.py 不得有 `with st.expander(...)` 巢狀 —
    Streamlit 1.x 禁止 nested expanders,會在 render 時拋 StreamlitAPIException。
    v19.139 e2354f1 → 線上炸,v19.143 修復後加此守衛。"""
    import ast
    src = open("ui/tab1_macro.py", encoding="utf-8").read()
    tree = ast.parse(src)

    def _is_expander_call(node):
        if not isinstance(node, ast.Call):
            return False
        f = node.func
        return (isinstance(f, ast.Attribute) and f.attr == "expander"
                and isinstance(f.value, ast.Name) and f.value.id == "st")

    def _stmt_opens_expander(stmt):
        if isinstance(stmt, ast.With):
            for item in stmt.items:
                if _is_expander_call(item.context_expr):
                    return True
        return False

    violations: list[str] = []

    def _walk(stmt, in_expander_depth=0):
        opens = _stmt_opens_expander(stmt)
        if opens and in_expander_depth > 0:
            violations.append(f"line {stmt.lineno}")
        new_depth = in_expander_depth + (1 if opens else 0)
        for child in ast.iter_child_nodes(stmt):
            _walk(child, new_depth)

    for stmt in ast.walk(tree):
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for body_stmt in stmt.body:
                _walk(body_stmt, 0)

    assert not violations, (
        "ui/tab1_macro.py 內偵測到 nested st.expander:" + ", ".join(violations) +
        " — Streamlit 不准 nested expander,會在 render 時炸 StreamlitAPIException。"
        " v19.143 P0 修復後此檢查應永遠通過。"
    )

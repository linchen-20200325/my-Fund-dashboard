# -*- coding: utf-8 -*-
"""ui_v2/hld/source.py 的接縫測試（hld S6b-3；體例同 tests/ui_v2/test_alo_source.py）。

L2 的讀表函式與 `st` 以替身注入（monkeypatch `source` 模組上的引用）；`build_nav_table` 用真的 L2，
只把它呼叫的 L1 `fetch_nav_with_error` 換成替身。不打網路。
"""

from __future__ import annotations

import ast
import copy
import pathlib
import sys
import types

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

from ui_v2.hld import live, logic  # noqa: E402
from ui_v2_fixtures import hld as fixtures  # noqa: E402

source = pytest.importorskip("ui_v2.hld.source")  # 需要 L1 的相依（streamlit、gspread 等）
pd = pytest.importorskip("pandas")
_REAL_FETCH_CHAIN = source.nav_dividend.fetch_chain_with_error   # fixture `wired` 會換掉；隔離端到端測試要真的那支

_SECRET = "zz-fake-secret-5c1e"


def _module_constant(rel, name):
    """用 AST 從原始檔讀出一個常數（`alo_holdings` 的三個分頁名是 `repo.xxx` 轉指派，AST 讀不到，改讀 L1）。"""
    for node in ast.parse((_ROOT / rel).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} 不在 {rel}")


_L1 = "repositories/policy_supplement_repository.py"
_ND = "services/v2_tables/nav_dividend.py"
# D1 補三十五：第五碼 `restricted_source_isolated`（來源被受限來源隔離擋下 → 灰態，不是取數失敗）；變數名沿用 _FOUR_WITHHELD 以免動到引用處。
_FOUR_WITHHELD = frozenset(_module_constant(_ND, n) for n in (
    "WITHHELD_CCY_MISSING", "WITHHELD_CCY_CONFLICT", "WITHHELD_FETCHED_AT_MISSING", "WITHHELD_FETCHED_AT_FUTURE",
    "WITHHELD_RESTRICTED_ISOLATED",
))
_INPUT_CONFLICT = _module_constant(_ND, "WITHHELD_INPUT_CONFLICT")


def _holdings():
    """fixtures `full` 的持倉；DIRECT 持倉改掛既有保單（L2 不為 DIRECT 產生 holding 列）。"""
    rows = copy.deepcopy(fixtures.scenario("full")["dataset"]["holding"])
    for row in rows:
        if row["policy_id"] == "DIRECT":
            row["policy_id"] = "P-001"
    return rows


def _tables(holding=None):
    policy = [copy.deepcopy(p) for p in fixtures.scenario("full")["dataset"]["policy"] if p["policy_id"] != "DIRECT"]
    return {"holding": _holdings() if holding is None else holding, "policy": policy, "direct": [],
            "skipped_tabs": []}


def _settings():
    return {"rows": {}, "broken_keys": [], "tab_missing": False, "bad_rows": []}


def _key_results(codes, fail=()):
    return [{"input": c, "ok": c not in fail, "full_key": None if c in fail else "FK-" + c,
             "portal": None if c in fail else "", "parsed_code": c, "mapping_hit": c not in fail,
             "error": "查不到" if c in fail else None} for c in codes]


@pytest.fixture
def wired(monkeypatch):
    monkeypatch.setattr(source, "st", types.SimpleNamespace(secrets={"SETTINGS_SHEET_ID": _SECRET}, session_state={}))
    state = {"tables": _tables(), "settings": _settings(), "fail": (), "series": {}, "secret_values": {},
             "funds": None, "nav_table": None, "key_inputs": None}

    def _load(name, key):
        def fn(values):
            state["secret_values"][name] = values
            got = state[key]
            if isinstance(got, Exception):
                raise got
            return got
        return fn

    def _resolve(codes, **_kw):
        state["key_inputs"] = list(codes)
        if isinstance(state["fail"], Exception):
            raise state["fail"]
        return {"results": _key_results(codes, state["fail"]), "provenance": {}}

    # ~~real_build = source.nav_dividend.build_nav_table~~ → 2026-10-13（有意識的更正，不是漏刪）：
    # hld 改呼叫 `build_nav_dividend_tables`（同一次 A 鏈呼叫交出淨值與配息；淨值那一半與 `build_nav_table` 逐鍵相同）。
    real_build = source.nav_dividend.build_nav_dividend_tables

    def _build(funds, **kw):
        state["funds"] = [dict(f) for f in funds]
        both = real_build(state["funds"], **kw)
        state["nav_table"], state["dividend_table"] = both["nav"], both["dividend"]
        return both

    # 2026-10-13：淨值改走 A 鏈，替身換成 `fetch_nav_chain_with_error(chain_code, full_key)`（有意識的更正，不是漏刪）
    # → 同日再改成 `fetch_chain_with_error`（多交出配息；配息部分給「分辨不出」，畫面照舊列為尚未接上）。
    def _fetch(chain_code, full_key):
        state.setdefault("chain_codes", []).append((chain_code, full_key))
        if full_key in state["series"]:
            return state["series"][full_key], None, {"items": [], "outcome": None, "error": None}
        text = f"上游逾時 token={_SECRET}"
        return None, text, {"items": None, "outcome": None, "error": text}

    # 批 3b-4：持倉改走 Active Sheet 路徑 `load_alo_tables_active(state, values)`（有意識的更正，不是漏刪）；其餘斷言不變。
    _load_tables = _load("load_alo_tables", "tables")
    monkeypatch.setattr(source.alo_holdings, "load_alo_tables_active", lambda _state, values: _load_tables(values))
    monkeypatch.setattr(source.settings_store, "load_user_settings", _load("load_user_settings", "settings"))
    monkeypatch.setattr(source.fund_keys, "resolve_full_keys", _resolve)
    monkeypatch.setattr(source.nav_dividend, "build_nav_dividend_tables", _build)
    monkeypatch.setattr(source.nav_dividend, "fetch_chain_with_error", _fetch)
    monkeypatch.setattr(source.nav_dividend, "fetch_nav_chain_with_error",
                        lambda *a, **k: pytest.fail("hld 不得另走只取淨值的那一支（會多打一次 A 鏈）"))
    return state


def _series():
    s = pd.Series([10.0], index=[pd.Timestamp("2026-09-30")])
    s.attrs = {"source": "MoneyDJ:x"}
    return s


# ═══════════════════════ 組 L2 輸入（funds） ═══════════════════════


def test_每一筆持倉列對應一筆fund_帶holding_ccy_不去重(wired):
    holding = _holdings()
    dup = dict(holding[0], policy_id="P-002", ccy="EUR" if holding[0]["ccy"] != "EUR" else "USD")
    holding.insert(1, dup)
    wired["tables"] = _tables(holding)
    source.load_live()
    assert [(f["fund_code"], f["holding_ccy"]) for f in wired["funds"]] == [(h["fund_code"], h["ccy"]) for h in holding]
    assert all(f["full_key"] == "FK-" + f["fund_code"] for f in wired["funds"])
    # 2026-10-13：交給 A 鏈的是 `fund_keys` 的 parsed_code（查表前的代碼），不是 full_key
    assert all(f["chain_code"] == f["fund_code"] for f in wired["funds"])


def test_同檔兩列幣別不同_L2判成ccy_conflict(wired):
    """不去重、帶 holding_ccy 兩件事一起成立，L2 才看得到兩種幣別（去重會變 fetched_at_missing、漏傳會變 ccy_missing）。"""
    holding = _holdings()
    code = holding[0]["fund_code"]
    holding.insert(1, dict(holding[0], policy_id="P-002", ccy="EUR" if holding[0]["ccy"] != "EUR" else "USD"))
    wired["tables"] = _tables(holding)
    wired["series"] = {"FK-" + code: _series()}
    out = source.load_live()
    assert wired["nav_table"]["withheld"] == {code: _module_constant(_ND, "WITHHELD_CCY_CONFLICT")}
    assert code not in out["dataset"]["fund_errors"].get("nav", {})


def test_代碼對照ok為False的檔不交給L2_不以full_key_None交出(wired):
    codes = [h["fund_code"] for h in _holdings()]
    wired["fail"] = (codes[0],)
    out = source.load_live()
    assert wired["key_inputs"] == codes
    assert codes[0] not in {f["fund_code"] for f in wired["funds"]}
    assert all(f["full_key"] is not None for f in wired["funds"])
    assert codes[0] not in out["dataset"]["fund_errors"].get("nav", {})


# ═══════════════════════ L2 常數以參數注入 ═══════════════════════


def test_常數注入_扣下清單恰為五碼_不含input_conflict_其餘照L2(monkeypatch, wired):
    seen = {}
    sentinel = object()

    def spy(**kw):
        seen.update(kw)
        return sentinel

    monkeypatch.setattr(source.live, "assemble_live_load", spy)
    assert source.load_live() is sentinel   # 回傳原樣交出，source 不另組 pending_tables 等
    assert set(seen["nav_unavailable_withheld"]) == _FOUR_WITHHELD
    assert _INPUT_CONFLICT not in seen["nav_unavailable_withheld"]
    assert seen["empty_without_reason"] == _module_constant(
        "services/v2_tables/market_indicator.py", "EMPTY_WITHOUT_REASON")
    assert seen["dividend_gate_open"] is _module_constant(_ND, "DIV_DATE_IS_EX_DATE_VERIFIED")
    assert seen["direct_policy_id"] == _module_constant("services/v2_tables/contract.py", "DIRECT_POLICY_ID")
    assert seen["policy_tab_source"] == _module_constant(_L1, "POLICY_TAB_SOURCE")
    assert set(seen["direct_sources"]) == {_module_constant(_L1, n) for n in (
        "POLICY_TAB_SOURCE", "TAB_POLICY_PROFILE", "TAB_HOLDING_SUPPLEMENT")}


def test_組出的回傳值build_live_model吃得下(wired):
    out = source.load_live()
    model = live.build_live_model(out["dataset"], **out["live_args"])
    assert model["title"] == logic.PAGE_TITLE


# ═══════════════════════ 秘密值與遮蔽 ═══════════════════════


def test_秘密值在L3讀好再傳進L2(wired):
    source.load_live()
    assert set(wired["secret_values"]) == {"load_alo_tables", "load_user_settings"}
    for call, values in wired["secret_values"].items():
        assert _SECRET in values, call


def test_持倉與設定讀取失敗_各進對應錯誤_訊息經遮蔽(wired):
    # 批 3b-4：持倉（Active 路徑）失敗只帶 code，畫面字是固定句，不含任何原文；設定讀取失敗照舊遮蔽原文。
    wired["tables"] = source.alo_holdings.ActiveSourceError("UPSTREAM_ERROR")
    wired["settings"] = source.settings_store.SettingsSheetError(f"讀不到設定 {_SECRET}", code="api")
    errors = source.load_live()["dataset"]["errors"]
    assert set(errors) == {"holding", "user_setting"}
    assert errors["holding"] == source.active_gate.failure_text("UPSTREAM_ERROR")
    for value in errors.values():
        assert _SECRET not in value
    assert source.masking.MASK in errors["user_setting"]


def test_淨值取數失敗訊息經遮蔽(wired):
    failures = source.load_live()["dataset"]["fund_errors"]["nav"]
    assert failures and all(_SECRET not in v and source.masking.MASK in v for v in failures.values())


def test_mask_error遮掉秘密值(wired):
    assert source.mask_error(f"x {_SECRET} y") == f"x {source.masking.MASK} y"


def test_代碼對照拋L1例外_往上拋給page的try(wired):
    wired["fail"] = RuntimeError(f"對照表讀不到 {_SECRET}")
    with pytest.raises(RuntimeError):
        source.load_live()


@pytest.mark.slow
def _raw(at) -> str:
    from ui_v2 import plain

    return "\n".join(e["text"] for e in at.session_state[plain.RAW_STATE]["hld"]["entries"])


def test_代碼對照拋L1例外_正式入口畫錯誤畫面_不印Traceback_不帶秘密值_沒有按鈕(wired):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    wired["fail"] = RuntimeError(f"對照表讀不到 {_SECRET}")

    def _app():
        from ui_v2.hld import page, source

        page.render(load_live=source.load_live, mask_error=source.mask_error, save_live=source.save_setting)

    at = AppTest.from_function(_app, default_timeout=60)
    at.run()
    assert len(at.exception) == 0
    md = "\n".join(m.value for m in at.markdown)
    assert "Traceback" not in md and _SECRET not in md
    # Phase 3 P0-①：型別與遮蔽後的原文移到跨頁的原始訊息（設定與診斷頁的進階診斷）；一般畫面一句狀態。
    raw = _raw(at)
    assert "RuntimeError：對照表讀不到 " + source.masking.MASK in raw and _SECRET not in raw
    assert "RuntimeError" not in md
    assert [b.label for b in at.button] == []


# ═══════════════════════ 正式入口 `ui_v2/app_hld_live.py`（S6b-3 稽核②必修 1） ═══════════════════════
# 上一條用 `AppTest.from_function` 自己組 `page.render(...)`，沒有跑到入口檔本身；
# 入口若改成不遮蔽（`mask_error=lambda s: s`）或改走示範模式（`page.render()`），上一條照綠。


@pytest.mark.slow
@pytest.mark.parametrize("where", ["resolve_full_keys", "load_alo_tables"])
def test_正式入口_讀取拋例外_畫錯誤畫面_秘密值經遮蔽_不是示範模式(wired, where):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    exc = RuntimeError(f"讀不到 {_SECRET}")
    if where == "resolve_full_keys":
        wired["fail"] = exc
    else:
        wired["tables"] = exc   # 非 PolicySupplementError：source 不攔，交給 page 的 try
    at = AppTest.from_file(str(_ROOT / "ui_v2" / "app_hld_live.py"), default_timeout=60)
    at.run()
    assert len(at.exception) == 0
    md = "\n".join(m.value for m in at.markdown)
    raw = _raw(at)
    assert "RuntimeError：讀不到 " + source.masking.MASK in raw and _SECRET not in raw
    assert "RuntimeError" not in md
    assert _SECRET not in md and "Traceback" not in md
    assert "資料為假資料" not in md and "示意" not in md   # 示範模式的頁首副標與假資料字樣
    assert [b.label for b in at.button] == []


# ═══════════════════════ 稽核②建議 3 的測試缺口 ═══════════════════════


@pytest.mark.slow
def test_空持倉_仍交出nav_table_畫面印尚未建立任何持倉_不是整頁錯誤(wired):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    wired["tables"] = _tables(holding=[])
    at = AppTest.from_file(str(_ROOT / "ui_v2" / "app_hld_live.py"), default_timeout=60)
    at.run()
    assert len(at.exception) == 0
    assert wired["funds"] == [] and wired["nav_table"] is not None
    md = "\n".join(m.value for m in at.markdown)
    assert logic.TEXT_NO_HOLDING in md
    assert "⛔ 取數失敗" not in md


@pytest.mark.parametrize("where", ["tables", "settings"])
@pytest.mark.parametrize("make", [
    lambda: source.alo_holdings.HoldingIdCollision(f"holding_id 撞號 {_SECRET}"),
    lambda: RuntimeError(f"非預期 {_SECRET}"),
], ids=["HoldingIdCollision", "RuntimeError"])
def test_撞號與非預期例外_source不攔_整頁上拋(wired, where, make):
    exc = make()
    wired[where] = exc
    with pytest.raises(type(exc)) as got:
        source.load_live()
    assert got.value is exc


_OTHER_SOURCES = {
    "os.environ": "env-fake-secret-71aa",
    "gsheet_tokens": "tok-fake-secret-82bb",
    "custom_oauth_cfg": "cfg-fake-secret-93cc",
}


@pytest.mark.parametrize("where", list(_OTHER_SOURCES))
def test_秘密值來源_st_secrets以外三處也收進遮蔽(monkeypatch, wired, where):
    value = _OTHER_SOURCES[where]
    if where == "os.environ":
        monkeypatch.setenv("FINMIND_TOKEN", value)
    elif where == "gsheet_tokens":
        source.st.session_state["gsheet_tokens"] = {"access_token": value}
    else:
        source.st.session_state["custom_oauth_cfg"] = {"client_secret": value}
    assert source.mask_error(f"x {value} y") == f"x {source.masking.MASK} y"
    source.load_live()
    for call, values in wired["secret_values"].items():
        assert value in values, call


# 稽核 D：端到端 —— `source.load_live`（L2 真的跑，只換 L1 替身）→ `build_live_model`；淨值日 2026-09-30。
def test_端到端_source到build_淨值超過10日_資料未備_10日照用(wired):
    from datetime import date

    def dated():
        s = _series()
        s.attrs["fetched_at"] = "2026-09-30T01:00:00+00:00"   # L2 要取得時間才寫列
        return s

    wired["series"] = {"FK-" + h["fund_code"]: dated() for h in _holdings()}
    out = source.load_live()
    assert out["dataset"]["nav"], "前提：L2 有寫淨值列"
    codes = {r["fund_code"] for r in out["dataset"]["nav"]}

    def badges(model):
        return {g["_fund_code"]: g["freshness_badge"] for g in logic.find_block(model, "HLD-2")["fund_groups"]
                if g["_fund_code"] in codes}

    ok = live.build_live_model(out["dataset"], today=date(2026, 10, 10), **out["live_args"])
    stale = live.build_live_model(out["dataset"], today=date(2026, 10, 11), **out["live_args"])
    assert {b["text"] for b in badges(ok).values()} == {"延遲 10 日"}
    assert {(b["text"], b["_tone"]) for b in badges(stale).values()} == {("⬜ 資料未備", "灰")}
    assert {r["_fund_code"] for r in logic.find_block(ok, "HLD-6")["nav_rows"]} == codes
    assert not [r for r in logic.find_block(stale, "HLD-6")["nav_rows"] if r["_fund_code"] in codes]
    texts = {i["_fund_code"]: i["nav_plot_text"] for i in logic.find_block(stale, "HLD-5")["_items"]}
    assert all(texts[c] == "⬜ 資料未備：最近淨值已超過 10 日" for c in codes)


# ═══════════════════════ D1 補三十八：隔離來源 → hld 畫面資料「不出紅 ⛔ 取數失敗」（端到端：L2→live.assemble_live_load） ═══════════════════════


def _isolated_chain(monkeypatch, wired, *, also_pass_url=None, isolation="on"):
    from shared import restricted_sources as RS
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", isolation)
    monkeypatch.setattr(source.nav_dividend, "fetch_chain_with_error", _REAL_FETCH_CHAIN)

    def fake(chain_code, return_page_type=False):
        if also_pass_url:
            RS.check_url(also_pass_url)
        try:
            RS.check_url("https://www.moneydj.com/funddj/ya/yp010001.djhtm?a=" + chain_code)
        except OSError:
            pass                                    # 各來源函式吞例外（病灶）
        res = {"series": pd.Series(dtype=float), "full_key": "FK-" + chain_code, "dividends": []}
        return (res, "yp010001") if return_page_type else res
    monkeypatch.setattr(source.nav_dividend, "auto_fetch_moneydj", fake)


def test_隔離開_純隔離_淨值與配息都不進fund_errors_紅歸零(monkeypatch, wired):
    pytest.importorskip("shared.restricted_sources")
    _isolated_chain(monkeypatch, wired)
    out = source.load_live()
    fe = out["dataset"]["fund_errors"]
    assert not fe.get("nav") and not fe.get("dividend"), fe     # 紅「⛔ 取數失敗」（淨值／配息）歸零
    codes = {h["fund_code"] for h in out["dataset"]["holding"]}
    assert set(out["dataset"]["dividend_not_ready"]) >= codes - set()    # 配息走既有「資料未備」灰態


def test_隔離關_真失敗照舊全紅(monkeypatch, wired):
    _isolated_chain(monkeypatch, wired, isolation="off")
    out = source.load_live()
    fe = out["dataset"]["fund_errors"]
    assert fe.get("nav"), fe                                     # 隔離關：A 鏈空結果＝取數失敗（紅），行為不變


def test_隔離開_混合原因_仍紅(monkeypatch, wired):
    _isolated_chain(monkeypatch, wired, also_pass_url="https://example.org/x")
    out = source.load_live()
    assert out["dataset"]["fund_errors"].get("nav")

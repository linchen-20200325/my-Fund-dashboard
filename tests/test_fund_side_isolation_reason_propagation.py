# -*- coding: utf-8 -*-
"""D1 補三十五：基金面來源被受限來源隔離擋下時，原因碼沿 A 鏈→L2 上傳，走既有灰態（⬜ 資料未備），不再被各來源函式
吞成「回傳 0 筆」而顯示紅色 ⛔ 取數失敗。離線：A 鏈以替身注入，替身內走真的 `check_url`（登記簿隔離）並吞例外（重現病灶）。"""
from __future__ import annotations

import pandas as pd
import pytest

from services.v2_tables import nav_dividend as ND
from shared import restricted_sources as RS
from ui_v2.hld import source as HS

_URL = "https://www.moneydj.com/funddj/ya/yp010001.djhtm?a=ZZ9999"


def _fake_chain(*, swallow_isolation: bool, series=None, also_pass_url=None):
    def fake(chain_code, return_page_type=False):
        if also_pass_url:
            RS.check_url(also_pass_url)     # 另一個來源（未被隔離）真的連出去、但沒取到序列（真失敗）
        try:
            RS.check_url(_URL)              # 真的隔離守衛（預設隔離開啟；moneydj.com 在登記簿隔離清單）
        except OSError:
            if not swallow_isolation:
                raise                       # pragma: no cover
        res = {"series": series if series is not None else pd.Series(dtype=float), "full_key": "ZZ9999",
               "dividends": [], ND.NAV_ATTEMPTS_KEY: []}
        return (res, "yp010001") if return_page_type else res
    return fake


@pytest.fixture()
def isolation_on(monkeypatch):
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "on")
    assert RS.host_status("www.moneydj.com"), "前提：登記簿須把 moneydj.com 列入隔離"


def _fund():
    return {"fund_code": "ZZ9999", "full_key": "ZZ9999", "chain_code": "ZZ9999", "holding_ccy": "USD"}


def test_withheld_code_equals_registry_reason():
    assert ND.WITHHELD_RESTRICTED_ISOLATED == RS.REASON


def test_collector_records_and_is_noop_outside_scope(isolation_on):
    with pytest.raises(RS.RestrictedSourceIsolated):
        RS.check_url(_URL)                  # 範圍外：不記、照樣擋
    with RS.collect_isolation_events() as ev:
        with pytest.raises(RS.RestrictedSourceIsolated):
            RS.check_url(_URL)
    assert len(ev) == 1 and RS.REASON in ev[0]


def test_nav_isolated_chain_is_withheld_grey_not_error(monkeypatch, isolation_on):
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True))
    out = ND.build_nav_table([_fund()])
    assert out["errors"] == {}                                           # 不是取數失敗
    assert out["withheld"] == {"ZZ9999": ND.WITHHELD_RESTRICTED_ISOLATED}
    assert RS.REASON in out["skipped"]["ZZ9999"][0]                      # 原因碼可稽核
    assert ND.WITHHELD_RESTRICTED_ISOLATED in HS._NAV_UNAVAILABLE_WITHHELD   # hld 灰態白名單


def test_dividend_isolated_chain_is_not_ready_not_error(monkeypatch, isolation_on):
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True))
    out = ND.build_nav_dividend_tables([_fund()])
    div = out["dividend"]
    assert div["errors"] == {} and div["settled"]["ZZ9999"] is False     # 非 settled 且非 error → hld「資料未備」灰態
    assert div["withheld"].get("ZZ9999") == ND.WITHHELD_RESTRICTED_ISOLATED


def test_genuine_failure_without_isolation_stays_red_error(monkeypatch):
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True))
    out = ND.build_nav_table([_fund()])
    assert "ZZ9999" in out["errors"] and out["withheld"] == {}           # 真失敗不得被洗成灰態


def test_isolation_does_not_hide_usable_series(monkeypatch, isolation_on):
    s = pd.Series([10.0, 10.1], index=pd.to_datetime(["2026-09-01", "2026-09-02"]))
    s.attrs = {"source": "MoneyDJ:x", "fetched_at": "2026-09-25T06:00:00+00:00", "currency": "USD"}
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True, series=s))
    out = ND.build_nav_table([_fund()])
    assert ND.WITHHELD_RESTRICTED_ISOLATED not in out["withheld"].values()   # 有可用序列＝不扣下


_OPEN_URL = "https://example.org/nav"


def test_mixed_isolated_plus_real_failure_stays_red_error_with_isolation_listed(monkeypatch, isolation_on):
    """P1 c7606251831 退修：一來源隔離＋另一來源真失敗 → 不得整體降灰；紅 error 保留，隔離原因並列揭露。"""
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True, also_pass_url=_OPEN_URL))
    out = ND.build_nav_table([_fund()])
    assert "ZZ9999" in out["errors"] and out["withheld"] == {}
    assert RS.REASON in out["errors"]["ZZ9999"]               # 隔離原因並列揭露，不被吞
    assert not out["errors"]["ZZ9999"].startswith(RS.REASON)


def test_mixed_dividend_stays_error_not_grey(monkeypatch, isolation_on):
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True, also_pass_url=_OPEN_URL))
    div = ND.build_nav_dividend_tables([_fund()])["dividend"]
    assert "ZZ9999" in div["errors"] and RS.REASON in div["errors"]["ZZ9999"]
    assert div["withheld"].get("ZZ9999") != ND.WITHHELD_RESTRICTED_ISOLATED


def test_pure_flag_semantics(isolation_on):
    with RS.collect_isolation_events() as ev:
        with pytest.raises(RS.RestrictedSourceIsolated):
            RS.check_url(_URL)
    assert ev.pure and ev.passed == 0
    with RS.collect_isolation_events() as ev2:
        RS.check_url(_OPEN_URL)
        with pytest.raises(RS.RestrictedSourceIsolated):
            RS.check_url(_URL)
    assert not ev2.pure and ev2.passed == 1


def _usable_series():
    s = pd.Series([10.0, 10.1], index=pd.to_datetime(["2026-09-01", "2026-09-02"]))
    s.attrs = {"source": "MoneyDJ:x", "fetched_at": "2026-09-25T06:00:00+00:00", "currency": "USD"}
    return s


def test_dividend_pure_isolation_with_usable_nav_is_grey(monkeypatch, isolation_on):
    """D1 補三十八：淨值有可用序列（例如預存檔）、配息來源全被隔離 → 配息不得是紅 error（走灰 withheld／未備）。"""
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True, series=_usable_series()))
    div = ND.build_nav_dividend_tables([_fund()])["dividend"]
    assert div["errors"] == {} and div["settled"]["ZZ9999"] is False
    assert div["withheld"].get("ZZ9999") == ND.WITHHELD_RESTRICTED_ISOLATED


def test_dividend_mixed_with_usable_nav_stays_red(monkeypatch, isolation_on):
    monkeypatch.setattr(ND, "auto_fetch_moneydj",
                        _fake_chain(swallow_isolation=True, series=_usable_series(), also_pass_url=_OPEN_URL))
    div = ND.build_nav_dividend_tables([_fund()])["dividend"]
    assert "ZZ9999" in div["errors"] and RS.REASON in div["errors"]["ZZ9999"]


def test_isolation_off_dividend_failure_stays_red(monkeypatch):
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True, series=_usable_series()))
    div = ND.build_nav_dividend_tables([_fund()])["dividend"]
    assert div["withheld"].get("ZZ9999") != ND.WITHHELD_RESTRICTED_ISOLATED


# ───────── D1 補四十二／O1：backoff 不記隔離、proxy 不算放行、pure 要求無真失敗行 ─────────

def test_isolated_host_is_not_recorded_into_backoff_and_connectable_right_after_off(monkeypatch, isolation_on):
    from infra import source_backoff as SB
    SB._STATE.clear()
    assert SB.record_failure("www.moneydj.com", "unreachable") == 0           # 隔離中的主機：不進冷卻
    assert SB.should_skip("www.moneydj.com")[0] is False
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")                 # 關閉隔離後立即可連（沒有 60s 殘留）
    assert SB.should_skip("www.moneydj.com")[0] is False
    assert SB.record_failure("www.moneydj.com", "unreachable") > 0           # 隔離關：真失敗照常退避
    SB._STATE.clear()


def test_two_funds_on_one_page_both_grey_not_second_red(monkeypatch, isolation_on):
    """D1 可重現情境：同頁第 2 檔起不得因 backoff 先擋而變紅。"""
    from infra import source_backoff as SB
    SB._STATE.clear()

    def fake(chain_code, return_page_type=False):
        skip, _, _ = SB.should_skip("www.moneydj.com")
        if not skip:
            try:
                RS.check_url(_URL)
            except OSError as e:
                SB.record_failure("www.moneydj.com", "unreachable")           # 各來源函式的既有行為：把例外記成 unreachable
        res = {"series": pd.Series(dtype=float), "full_key": chain_code, "dividends": []}
        return (res, "yp010001") if return_page_type else res
    monkeypatch.setattr(ND, "auto_fetch_moneydj", fake)
    funds = [dict(_fund(), fund_code=c, full_key=c, chain_code=c) for c in ("AAAA1", "BBBB2")]
    out = ND.build_nav_table(funds)
    assert out["errors"] == {} and set(out["withheld"]) == {"AAAA1", "BBBB2"}
    SB._STATE.clear()


@pytest.mark.parametrize("proxy", ["http://127.0.0.1:3128", "http://proxy.corp.example:8080"])
def test_connecting_to_loopback_or_configured_proxy_is_not_counted_as_pass(monkeypatch, isolation_on, proxy):
    monkeypatch.setenv("HTTPS_PROXY", proxy)
    from urllib.parse import urlparse
    with RS.collect_isolation_events() as ev:
        RS.check_host(urlparse(proxy).hostname)            # urllib3 連線池層連的是 proxy 本身
        with pytest.raises(RS.RestrictedSourceIsolated):
            RS.check_url(_URL)
    assert ev.passed == 0 and ev.pure


def test_pure_isolation_with_legacy_fallback_fetch_error_line_is_grey(monkeypatch, isolation_on):
    """D1 補四十三：A 鏈 legacy 備援行固定含「fetch_error: fetch_nav(...) 即時網址與預存檔皆失敗」，純隔離仍須走灰態。"""
    def fake(chain_code, return_page_type=False):
        try:
            RS.check_url(_URL)
        except OSError:
            pass
        res = {"series": pd.Series(dtype=float), "full_key": "ZZ9999", "dividends": [],
               "error": "fetch_error: fetch_nav('ZZ9999') 即時網址與預存檔皆失敗:\n  moneydj: unreachable"}
        return (res, "yp010001") if return_page_type else res
    monkeypatch.setattr(ND, "auto_fetch_moneydj", fake)
    out = ND.build_nav_table([_fund()])
    assert out["errors"] == {} and out["withheld"].get("ZZ9999") == ND.WITHHELD_RESTRICTED_ISOLATED


def test_mixed_with_legacy_fallback_line_stays_red(monkeypatch, isolation_on):
    """另一來源真的連出去（passed>0）又失敗＋legacy 備援行 → 混合→紅。"""
    def fake(chain_code, return_page_type=False):
        RS.check_url(_OPEN_URL)
        try:
            RS.check_url(_URL)
        except OSError:
            pass
        res = {"series": pd.Series(dtype=float), "full_key": "ZZ9999", "dividends": [],
               "error": "fetch_error: fetch_nav('ZZ9999') 即時網址與預存檔皆失敗"}
        return (res, "yp010001") if return_page_type else res
    monkeypatch.setattr(ND, "auto_fetch_moneydj", fake)
    out = ND.build_nav_table([_fund()])
    assert "ZZ9999" in out["errors"] and out["withheld"] == {}


# ───────── AI2 退回：registry_unreadable 不得停用退避；O1：loopback 排除與配息 _isolation_pure 測試鎖 ─────────

def test_registry_unreadable_still_records_cooldown_for_all_hosts(monkeypatch, isolation_on):
    """登記簿讀不到 → host_status 回 registry_unreadable；這不是「該主機被隔離」，退避須照常（含 gspread 類非受限主機）。"""
    from infra import source_backoff as SB
    SB._STATE.clear()
    monkeypatch.setattr(RS, "blocked_hosts", lambda: (_ for _ in ()).throw(OSError("registry broken")))
    assert RS.host_status("sheets.googleapis.com") == "registry_unreadable"
    assert SB.record_failure("sheets.googleapis.com", "unreachable") > 0
    assert SB.should_skip("sheets.googleapis.com")[0] is True
    SB._STATE.clear()


def test_actually_isolated_host_still_skipped_negative_control(monkeypatch, isolation_on):
    """負控：實際隔離（登記簿命中）仍不進冷卻——避免修正過頭。"""
    from infra import source_backoff as SB
    SB._STATE.clear()
    assert RS.host_status("www.moneydj.com") not in (None, "registry_unreadable")
    assert SB.record_failure("www.moneydj.com", "unreachable") == 0
    SB._STATE.clear()


def test_loopback_host_is_not_counted_as_pass(isolation_on):
    for h in ("localhost", "127.0.0.1", "::1"):
        with RS.collect_isolation_events() as ev:
            RS.check_host(h)
            with pytest.raises(RS.RestrictedSourceIsolated):
                RS.check_url(_URL)
        assert ev.passed == 0 and ev.pure, h


def test_isolation_pure_helper_directly(isolation_on):
    """配息路徑用的 _isolation_pure：純事件 → True（不看訊息字串）；混合事件／空 → False。"""
    with RS.collect_isolation_events() as pure_ev:
        with pytest.raises(RS.RestrictedSourceIsolated):
            RS.check_url(_URL)
    with RS.collect_isolation_events() as mixed_ev:
        RS.check_url(_OPEN_URL)
        with pytest.raises(RS.RestrictedSourceIsolated):
            RS.check_url(_URL)
    assert ND._isolation_pure(pure_ev, ["來源 A 無資料"]) is True
    assert ND._isolation_pure(pure_ev, ["fetch_error: fetch_nav('X') 即時網址與預存檔皆失敗"]) is True   # 彙總標籤不影響
    assert ND._isolation_pure(mixed_ev, []) is False
    assert ND._isolation_pure((), []) is False


# ───────── O1 M-2／G1 S1・S2：灰態不吞本地失敗、守衛冪等安裝、urllib3 池層放行計數負控 ─────────

_LOCAL_FAIL = "預存檔損毀：cache/nav/ZZ9999.json JSONDecodeError"


def _fake_with_local_failure(series=None):
    def fake(chain_code, return_page_type=False):
        try:
            RS.check_url(_URL)
        except OSError:
            pass
        res = {"series": series if series is not None else pd.Series(dtype=float), "full_key": "ZZ9999",
               "dividends": [], "error": _LOCAL_FAIL}
        return (res, "yp010001") if return_page_type else res
    return fake


def test_nav_grey_state_keeps_local_failure_line_in_skipped(monkeypatch, isolation_on):
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_with_local_failure())
    out = ND.build_nav_table([_fund()])
    assert out["errors"] == {} and out["withheld"].get("ZZ9999") == ND.WITHHELD_RESTRICTED_ISOLATED   # 燈號不變
    assert any(_LOCAL_FAIL in x for x in out["skipped"].get("ZZ9999", []))                             # 本地失敗行不丟


def test_dividend_grey_state_keeps_local_failure_line_in_skipped(monkeypatch, isolation_on):
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_with_local_failure(_usable_series()))
    div = ND.build_nav_dividend_tables([_fund()])["dividend"]
    assert div["errors"] == {} and div["withheld"].get("ZZ9999") == ND.WITHHELD_RESTRICTED_ISOLATED
    assert any(_LOCAL_FAIL in x for x in div["skipped"].get("ZZ9999", []))


def test_collect_isolation_events_installs_egress_guard_on_entry_and_is_idempotent(monkeypatch):
    """S1：進入收集範圍即呼叫 install_egress_guard（冪等）；三層包裝裝好且重複安裝不疊包。"""
    import urllib.request as ur
    import requests
    from urllib3.connectionpool import HTTPConnectionPool as Pool
    calls = []
    real = RS.install_egress_guard
    monkeypatch.setattr(RS, "install_egress_guard", lambda: (calls.append(1), real())[1])
    with RS.collect_isolation_events():
        pass
    assert calls == [1]
    send_before = requests.Session.send
    with RS.collect_isolation_events():
        pass
    assert calls == [1, 1] and requests.Session.send is send_before        # 冪等：不重複包裝
    for fn in (requests.Session.send, ur.OpenerDirector.open, Pool.urlopen):
        assert getattr(fn, RS._GUARD_FLAG, False), fn


def test_urllib3_pool_layer_counts_passed_for_open_host(monkeypatch, isolation_on):
    """S2 負控：連線池層放行（非隔離主機）必須計入 passed；拿掉 `check_host`→`_note_passed` 即轉紅。"""
    from urllib3.connectionpool import HTTPConnectionPool
    RS.install_egress_guard()
    pool = HTTPConnectionPool("open-host.invalid", port=9, timeout=0.2, retries=False)
    with RS.collect_isolation_events() as ev:
        try:
            pool.urlopen("GET", "/")
        except Exception:
            pass                                          # .invalid 連不上；只關心守衛已放行並計數
    assert ev.passed == 1 and not ev.pure
    with RS.collect_isolation_events() as ev2:
        with pytest.raises(RS.RestrictedSourceIsolated):
            HTTPConnectionPool("www.moneydj.com", timeout=0.2, retries=False).urlopen("GET", "/")
    assert ev2.passed == 0 and ev2.pure


# ───────── 非阻擋彙整（O1／P1）：_div_from_chain→_isolation_pure 接線、_merge_one append-not-overwrite ─────────

def _div_res(error=None):
    res = {"full_key": "ZZ9999", "dividends": [], ND.NAV_ATTEMPTS_KEY: []}
    if error:
        res["error"] = error
    return res


def test_div_from_chain_is_wired_to_isolation_pure(monkeypatch, isolation_on):
    """配息路徑確實經 `_isolation_pure` 決定純／混合（拿掉接線＝兩個分支互換或固定一邊 → 轉紅）。"""
    seen = []
    with RS.collect_isolation_events() as ev:
        with pytest.raises(RS.RestrictedSourceIsolated):
            RS.check_url(_URL)
    real = ND._isolation_pure
    monkeypatch.setattr(ND, "_isolation_pure", lambda i, l=(): (seen.append(i), real(i, l))[1])
    out = ND._div_from_chain(_div_res(_LOCAL_FAIL), "ZZ9999", ev)
    assert seen and seen[0] is ev
    assert out["items"] is None and RS.REASON in out["error"] and _LOCAL_FAIL in out["error"]     # 純：隔離碼＋本地失敗行
    monkeypatch.setattr(ND, "_isolation_pure", lambda i, l=(): False)                              # 強制判混合
    mixed = ND._div_from_chain(_div_res(), "ZZ9999", ev)
    assert mixed["error"].startswith("部分來源被隔離") and RS.REASON in mixed["error"]


def test_div_from_chain_real_mixed_events_do_not_become_pure(isolation_on):
    with RS.collect_isolation_events() as ev:
        RS.check_url(_OPEN_URL)
        with pytest.raises(RS.RestrictedSourceIsolated):
            RS.check_url(_URL)
    out = ND._div_from_chain(_div_res(), "ZZ9999", ev)
    assert out["error"].startswith("部分來源被隔離")


def test_merge_one_appends_skipped_and_keeps_isolation_text(isolation_on):
    """append-not-overwrite：隔離原文先進 skipped，同檔既有／本次 skipped 皆保留，不互相覆蓋。"""
    iso_err = f"{RS.REASON}: www.moneydj.com［tos_restricted］\n{_LOCAL_FAIL}"
    one = {"rows": [], "fetched": 0, "skipped_rows": [], "error": iso_err, "withheld": None,
           "skipped": ["逐列理由 A"], "provenance": None}
    acc = {"rows": [], "fetched": {}, "skipped_rows": {}, "errors": {}, "withheld": {}, "skipped": {}, "provenance": {}}
    ND._merge_one("ZZ9999", one, acc)
    assert acc["withheld"]["ZZ9999"] == ND.WITHHELD_RESTRICTED_ISOLATED and acc["errors"] == {}
    sk = acc["skipped"]["ZZ9999"]
    assert sk[0] == iso_err and "逐列理由 A" in sk and _LOCAL_FAIL in sk[0]
    acc2 = {"rows": [], "fetched": {}, "skipped_rows": {}, "errors": {}, "withheld": {}, "skipped": {"ZZ9999": ["既有"]}, "provenance": {}}
    one2 = dict(one, error=None, skipped=["本次"])
    ND._merge_one("ZZ9999", one2, acc2)
    assert acc2["skipped"]["ZZ9999"] == ["既有", "本次"]

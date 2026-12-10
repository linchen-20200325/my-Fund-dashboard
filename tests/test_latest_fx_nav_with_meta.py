"""get_latest_fx／get_latest_nav 資料層回 (值, as_of, source)；舊函式為相容包裝（值恆等）。不打網路。"""
from __future__ import annotations

import pandas as pd
import pytest

import repositories.fund as RF
from repositories.fund import fx_and_main as FM


class _Resp:
    def __init__(self, payload, status_code=200):
        self._p, self.status_code = payload, status_code

    def json(self):
        return self._p


@pytest.fixture(autouse=True)
def _clean():
    RF._clear_fx_cache()
    for f in (RF.get_latest_nav, RF.get_latest_nav_with_meta):
        getattr(f, "cache_clear", lambda: None)()
    yield


@pytest.fixture(autouse=True)
def _frozen_today(monkeypatch):
    import datetime as _d
    monkeypatch.setattr(FM, "_fx_today", lambda: _d.date(2026, 12, 10))   # 固定時鐘：fixture 日期不隨真實時間過期
    yield


@pytest.fixture(autouse=True)
def _fallback_sources_offline_by_default(monkeypatch):
    """密閉：fallback 來源（open.er-api／Frankfurter 走 requests.get）預設顯式失敗，結果不依賴網路有無。
    要驗 fallback 採用的測試在測試體內自行 stub requests.get（後設者覆蓋）。"""
    import requests

    def _down(*a, **k):
        raise requests.exceptions.ConnectionError("測試離線：fallback 來源顯式失敗")

    monkeypatch.setattr(requests, "get", _down)
    yield


def _yf(series):
    return lambda pair, range_="5d", interval="1d": series


# ── FX ────────────────────────────────────────────────────
def test_fx_yahoo_meta_and_wrapper_identity(monkeypatch):
    s = pd.Series([31.5, 32.0, 32.1], index=pd.date_range("2026-12-07", periods=3))
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close", _yf(s))
    assert RF.get_latest_fx_with_meta("USDTWD=X") == (pytest.approx(32.1), "2026-12-09", "yahoo_chart")
    assert RF.get_latest_fx("USDTWD=X") == pytest.approx(32.1)           # 相容包裝＝meta[0]
    # 快取命中仍帶 meta
    assert RF.get_latest_fx_with_meta("USDTWD=X")[1:] == ("2026-12-09", "yahoo_chart")


def test_fx_erapi_asof_from_declared_utc_and_failure_keeps_value(monkeypatch):
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close", _yf(pd.Series(dtype=float)))
    good = {"result": "success", "rates": {"TWD": 31.5}, "time_last_update_utc": "Wed, 09 Dec 2026 00:00:01 +0000"}
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp(good))
    v, a, s = RF.get_latest_fx_with_meta("USDTWD=X")
    assert (v, a, s) == (pytest.approx(31.5), "2026-12-09", "open.er-api")
    RF._clear_fx_cache()
    bad = {"result": "success", "rates": {"TWD": 31.5}, "time_last_update_utc": "垃圾"}
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp(bad))
    v, a, s = RF.get_latest_fx_with_meta("USDTWD=X")
    assert v == pytest.approx(31.5) and a is None and s == "open.er-api"      # 數值照回、不猜日期


def test_fx_fred_and_frankfurter_sources(monkeypatch):
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close", _yf(pd.Series(dtype=float)))
    monkeypatch.setattr("repositories.macro_repository.fetch_fred",
                        lambda sid, key, n=10: pd.DataFrame({"date": ["2026-12-08"], "value": [150.0]}))
    v, a, s = RF.get_latest_fx_with_meta("JPYUSD=X", "k")
    assert a == "2026-12-08" and s.startswith("fred:")
    RF._clear_fx_cache()
    monkeypatch.setattr("repositories.macro_repository.fetch_fred", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr("requests.get", lambda url, *a, **k: _Resp({"result": "fail"}) if "er-api" in url
                        else _Resp({"rates": {"USD": 0.9}, "date": "2026-12-09"}))
    v, a, s = RF.get_latest_fx_with_meta("CHFUSD=X", "")
    assert (a, s) == ("2026-12-09", "frankfurter")


def test_fx_all_fail_and_bad_input_are_triple_none(monkeypatch):
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close", _yf(pd.Series(dtype=float)))
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp({}, 503))
    assert RF.get_latest_fx_with_meta("USDTWD=X") == (None, None, None)
    assert RF.get_latest_fx("USDTWD=X") is None
    assert RF.get_latest_fx_with_meta("") == (None, None, None)
    assert RF.get_latest_fx_with_meta("TWD") == (None, None, None)           # 幣別不完整 fail closed


def test_fx_cache_tuple_is_four_elements_with_stable_prefix(monkeypatch):
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close",
                        _yf(pd.Series([32.0], index=pd.date_range("2026-12-09", periods=1))))
    RF.get_latest_fx("USDTWD=X")
    ent = list(RF._FX_CACHE.values())[0]
    assert len(ent) == 4 and ent[1] == pytest.approx(32.0) and ent[2:] == ("2026-12-09", "yahoo_chart")


# ── NAV ───────────────────────────────────────────────────
def _patch_nav(monkeypatch, *, yf=None, yh=None, cn=None, ms=None):
    e = pd.Series(dtype=float)
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close", lambda *a, **k: yf if yf is not None else e)
    monkeypatch.setattr(FM, "_src_yahoo_finance_nav", lambda c: yh if yh is not None else e)
    monkeypatch.setattr(FM, "_src_cnyes_nav", lambda c: cn if cn is not None else e)
    monkeypatch.setattr(FM, "_src_morningstar_nav", lambda c: ms if ms is not None else e)
    monkeypatch.setattr(FM, "_latest_nav_ccy_ok", lambda *a, **k: True)


def test_nav_each_source_layer_meta(monkeypatch):
    idx = pd.date_range("2026-12-08", periods=2)
    for kw, name in (({"yf": pd.Series([1.0, 2.0], index=idx)}, "yahoo_chart"),
                     ({"yh": pd.Series([1.0, 2.0], index=idx)}, "yahoo_finance"),
                     ({"cn": pd.Series([1.0, 2.0], index=idx)}, "cnyes"),
                     ({"ms": pd.Series([1.0, 2.0], index=idx)}, "morningstar")):
        RF.get_latest_nav_with_meta.cache_clear() if hasattr(RF.get_latest_nav_with_meta, "cache_clear") else None
        _patch_nav(monkeypatch, **kw)
        assert RF.get_latest_nav_with_meta(f"T_{name}", "USD") == (2.0, "2026-12-09", name)
        assert RF.get_latest_nav(f"T_{name}", "USD") == 2.0                  # 包裝＝meta[0]


def test_nav_all_fail_triple_none(monkeypatch):
    _patch_nav(monkeypatch)
    assert RF.get_latest_nav_with_meta("ZZ_NONE", "USD") == (None, None, None)
    assert RF.get_latest_nav("ZZ_NONE", "USD") is None
    assert RF.get_latest_nav_with_meta("", "USD") == (None, None, None)


def test_nav_asof_unparseable_index_keeps_value(monkeypatch):
    _patch_nav(monkeypatch, cn=pd.Series([1.0, 3.0], index=["a", "b"]))
    assert RF.get_latest_nav_with_meta("ZZ_BADIDX", "USD") == (3.0, None, "cnyes")


def test_l2_facades_delegate(monkeypatch):
    from services import fund_service as FS
    monkeypatch.setattr(RF, "get_latest_fx_with_meta", lambda p, k="": (1.0, "2026-12-09", "x"))
    monkeypatch.setattr(RF, "get_latest_nav_with_meta", lambda t, expected_ccy=None: (2.0, "2026-12-09", "y"))
    assert FS.get_latest_fx_with_meta("USDTWD=X") == (1.0, "2026-12-09", "x")
    assert FS.get_latest_nav_with_meta("T") == (2.0, "2026-12-09", "y")


# ── D1 QA 退修 ─────────────────────────────────────────────
def test_iso_date_non_dates_are_none_not_string():
    assert FM._iso_date(pd.NaT) is None
    assert FM._iso_date(float("nan")) is None
    assert FM._iso_date(pd.NA) is None
    assert FM._iso_date("not-a-date") is None
    assert FM._iso_date(pd.Timestamp("2026-12-09")) == "2026-12-09"


def test_fx_yahoo_last_index_nat_gives_none_asof_and_cache_none(monkeypatch):
    s = pd.Series([4.0, 4.5], index=pd.DatetimeIndex([pd.Timestamp("2026-12-08"), pd.NaT]))
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close", _yf(s))
    assert RF.get_latest_fx_with_meta("USDTWD=X") == (pytest.approx(4.5), None, "yahoo_chart")
    ent = list(RF._FX_CACHE.values())[0]
    assert ent[2] is None and ent[3] == "yahoo_chart"          # 快取存的是 None，不是 "NaT"


def test_nav_wrapper_has_no_second_cache_layer(monkeypatch):
    """同一標的只有一份快取值：wrapper 不另設 TTL 快取；cache_clear 轉清 meta 層。"""
    idx = pd.date_range("2026-12-08", periods=2)
    _patch_nav(monkeypatch, cn=pd.Series([1.0, 2.0], index=idx))
    assert RF.get_latest_nav("ZZ_ONE", "USD") == 2.0
    # wrapper 本身不持快取（無獨立 cache_info／__wrapped__ 快取層）
    assert not hasattr(RF.get_latest_nav, "cache_info")
    # 清 wrapper 的 cache_clear 要讓下一次重取（不會讀到舊值）
    _patch_nav(monkeypatch, cn=pd.Series([1.0, 9.0], index=idx))
    assert RF.get_latest_nav("ZZ_ONE", "USD") == 2.0           # 仍在 meta 快取內
    RF.get_latest_nav.cache_clear()
    assert RF.get_latest_nav("ZZ_ONE", "USD") == 9.0


# ── BL-0304：FX 新鮮度上限（沿用 ffill_bounds 日頻容忍 5 天）──────────────
def _yahoo_last(monkeypatch, last_day: str):
    idx = pd.date_range(end=last_day, periods=3)
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close",
                        _yf(pd.Series([31.5, 32.0, 32.1], index=idx)))


def test_fx_freshness_within_tolerance_is_current(monkeypatch):
    _yahoo_last(monkeypatch, "2026-12-05")                    # 距今 5 天＝容忍邊界，仍視為現值
    assert RF.get_latest_fx_with_meta("USDTWD=X") == (pytest.approx(32.1), "2026-12-05", "yahoo_chart")


def test_fx_freshness_beyond_tolerance_is_stale_none_keeps_meta(monkeypatch):
    _yahoo_last(monkeypatch, "2026-12-04")                    # 距今 6 天 → stale
    assert RF.get_latest_fx_with_meta("USDTWD=X") == (None, "2026-12-04", "yahoo_chart")
    assert RF.get_latest_fx("USDTWD=X") is None               # 相容包裝同步 None（不當現值）
    assert RF.get_latest_fx_with_meta("USDTWD=X") == (None, "2026-12-04", "yahoo_chart")   # 快取命中同樣 stale


def test_fx_freshness_unknown_asof_keeps_value(monkeypatch):
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close", _yf(pd.Series(dtype=float)))
    bad = {"result": "success", "rates": {"TWD": 31.5}, "time_last_update_utc": "垃圾"}
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp(bad))
    v, a, _ = RF.get_latest_fx_with_meta("USDTWD=X")
    assert v == pytest.approx(31.5) and a is None             # 無從判斷 → 不推翻來源數值


def test_fx_freshness_uses_ffill_bounds_daily_constant(monkeypatch):
    from shared import ffill_bounds as FB
    monkeypatch.setitem(FB.FREQ_TOLERANCE_DAYS, "daily", 1)   # 常數單一來源：改它即連動
    _yahoo_last(monkeypatch, "2026-12-08")                    # 距今 2 天 > 1
    assert RF.get_latest_fx_with_meta("USDTWD=X")[0] is None


def test_fx_stale_high_priority_source_falls_through_to_fresher_source(monkeypatch):
    """Yahoo 6 天前（stale）→ 不直接回 None，續試 FRED（新鮮）→ 回 FRED 值。"""
    _yahoo_last(monkeypatch, "2026-12-04")
    monkeypatch.setattr("repositories.macro_repository.fetch_fred",
                        lambda sid, key, n=10: pd.DataFrame({"date": ["2026-12-09"], "value": [150.0]}))
    v, a, s = RF.get_latest_fx_with_meta("JPYUSD=X", "k")
    assert v == pytest.approx(150.0) and a == "2026-12-09" and s.startswith("fred:")


def test_fx_stale_fred_then_fresh_erapi(monkeypatch):
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close", _yf(pd.Series(dtype=float)))
    monkeypatch.setattr("repositories.macro_repository.fetch_fred",
                        lambda sid, key, n=10: pd.DataFrame({"date": ["2026-12-02"], "value": [150.0]}))
    good = {"result": "success", "rates": {"USD": 0.0066}, "time_last_update_utc": "Wed, 09 Dec 2026 00:00:01 +0000"}
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp(good))
    v, a, s = RF.get_latest_fx_with_meta("JPYUSD=X", "k")
    assert v == pytest.approx(0.0066) and s == "open.er-api" and a == "2026-12-09"


def test_fx_all_candidates_stale_returns_latest_stale_meta_none_rate_not_cached(monkeypatch):
    _yahoo_last(monkeypatch, "2026-12-01")
    monkeypatch.setattr("repositories.macro_repository.fetch_fred",
                        lambda sid, key, n=10: pd.DataFrame({"date": ["2026-12-02"], "value": [150.0]}))
    old = {"result": "success", "rates": {"USD": 0.0066}, "date": "2026-11-30", "time_last_update_utc": "Mon, 30 Nov 2026 00:00:01 +0000"}
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp(old))
    v, a, src = RF.get_latest_fx_with_meta("JPYUSD=X", "k")
    assert v is None and a == "2026-12-02" and src.startswith("fred:")   # 最新的 stale 報價日
    assert not FM._FX_CACHE                                  # stale 不入快取


def test_fx_future_asof_keeps_value(monkeypatch):
    _yahoo_last(monkeypatch, "2026-12-12")                   # 報價日在未來（時區／來源宣告差異）→ 不視為過期
    assert RF.get_latest_fx_with_meta("USDTWD=X")[0] == pytest.approx(32.1)


def test_fx_unparseable_nonempty_asof_keeps_value():
    assert FM._apply_fx_freshness_cap(31.5, "垃圾", "x") == (31.5, "垃圾", "x")


def test_fx_fred_inv_branch_fresh_and_stale(monkeypatch):
    """EURUSD 走 FRED 反向（1/x）：新鮮回 1/x；stale 不得誤落入原值分支。"""
    monkeypatch.setattr("repositories.macro_repository.fetch_yf_close", _yf(pd.Series(dtype=float)))
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp({}, 500))      # 離線：不打網路
    monkeypatch.setattr("repositories.macro_repository.fetch_fred",
                        lambda sid, key, n=10: pd.DataFrame({"date": ["2026-12-09"], "value": [1.25]}))
    v, a, s = RF.get_latest_fx_with_meta("EURUSD=X", "k")
    assert v == pytest.approx(0.8) and s.startswith("fred:") and a == "2026-12-09"
    RF._clear_fx_cache()
    monkeypatch.setattr("repositories.macro_repository.fetch_fred",
                        lambda sid, key, n=10: pd.DataFrame({"date": ["2026-12-01"], "value": [1.25]}))
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp({}, 500))
    v, a, s = RF.get_latest_fx_with_meta("EURUSD=X", "k")
    assert v is None and a == "2026-12-01" and s.startswith("fred:")


def test_fx_cache_hit_applies_cap_when_entry_ages_past_tolerance(monkeypatch):
    import datetime as _d
    _yahoo_last(monkeypatch, "2026-12-08")
    assert RF.get_latest_fx_with_meta("USDTWD=X")[0] == pytest.approx(32.1)       # 當下新鮮 → 入快取
    monkeypatch.setattr(FM, "_fx_today", lambda: _d.date(2026, 12, 20))           # 快取項目跨界老化
    assert RF.get_latest_fx_with_meta("USDTWD=X") == (None, "2026-12-08", "yahoo_chart")


def test_fx_twd_all_candidates_stale_is_none_regardless_of_network(monkeypatch):
    """TWD pair：Yahoo 過期＋er-api 亦過期 → rate=None（有網路／無網路結果相同，因 fallback 已 stub）。"""
    _yahoo_last(monkeypatch, "2026-12-01")
    old = {"result": "success", "rates": {"TWD": 33.03}, "time_last_update_utc": "Tue, 01 Dec 2026 00:00:01 +0000"}
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp(old))
    v, a, s = RF.get_latest_fx_with_meta("USDTWD=X")
    assert v is None and a == "2026-12-01"


def test_fx_twd_stale_yahoo_adopts_fresher_erapi(monkeypatch):
    _yahoo_last(monkeypatch, "2026-12-01")
    fresh = {"result": "success", "rates": {"TWD": 33.03}, "time_last_update_utc": "Wed, 09 Dec 2026 00:00:01 +0000"}
    monkeypatch.setattr("requests.get", lambda *a, **k: _Resp(fresh))
    assert RF.get_latest_fx_with_meta("USDTWD=X") == (pytest.approx(33.03), "2026-12-09", "open.er-api")


def test_fx_stale_yahoo_with_all_fallbacks_down_is_none(monkeypatch):
    """Yahoo 過期、fallback 全不可用（預設 stub 為連線失敗）→ None（不用過期值），as_of／source 保留。"""
    _yahoo_last(monkeypatch, "2026-12-01")
    assert RF.get_latest_fx_with_meta("USDTWD=X") == (None, "2026-12-01", "yahoo_chart")

# -*- coding: utf-8 -*-
"""F04：data.gov.tw 11755（加權指數最新月份 OHLC，OGDL v1）接入。合成 fixture、全離線、不真取數。
守：精確 URL 白名單、啟用旗標預設關（零封包）、每日至多 1 次且失敗不快取、空／非 CSV／欄位改變＝缺（不補 0）、
新鮮度以回應最後資料日判、顯名字串、不落地（不寫檔）。"""
from __future__ import annotations

import datetime as dt

import pandas as pd
import pytest

import repositories.external_market_repository as M
from shared import source_license as SL

HEAD = "日期,開盤指數,最高指數,最低指數,收盤指數"


def _today():
    from shared.tw_time import taipei_today
    return pd.Timestamp(taipei_today()).normalize()


def _csv(days_ago=(3, 2, 1), roc=True, head=HEAD, extra=""):
    rows = []
    for k, d in enumerate(days_ago):
        t = _today() - pd.Timedelta(days=d)
        ds = f"{t.year - 1911}/{t.month:02d}/{t.day:02d}" if roc else t.strftime("%Y/%m/%d")
        rows.append(f'{ds},"23,000.10","23,100.20","22,900.30","23,{k}50.40"')
    return head + "\n" + "\n".join(rows) + "\n" + extra


class _Resp:
    def __init__(self, text="", status=200, raw=None, url=None, history=()):
        self.url = url if url is not None else M.OGD_11755_URL
        self.history = list(history)
        self.status_code = status
        self.content = raw if raw is not None else text.encode("utf-8")
        self.text = text


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv(M.OGD_11755_ENABLED_ENV, "1")
    M._ogd_11755_fetch_cached.cache_clear()
    yield
    M._ogd_11755_fetch_cached.cache_clear()


@pytest.fixture
def calls(monkeypatch):
    import infra.proxy as P
    log = []

    def fake(url, *a, **k):
        log.append(url)
        return fake.resp
    fake.resp = _Resp(_csv())
    monkeypatch.setattr(P, "fetch_url", fake)
    return log, fake


def test_disabled_by_default_sends_zero_packets(monkeypatch, calls):
    log, _ = calls
    monkeypatch.delenv(M.OGD_11755_ENABLED_ENV)
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "disabled" and r["series"].empty and log == []


def test_ok_path_parses_roc_dates_commas_and_uses_exact_url(calls):
    log, _ = calls
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "ok" and r["fresh"] is True and len(r["series"]) == 3
    assert log == [M.OGD_11755_URL] and M.OGD_11755_URL.endswith("MI_5MINS_HIST?response=open_data")
    assert r["ohlc"].columns.tolist() == ["open", "high", "low", "close"]
    assert r["series"].iloc[0] == pytest.approx(23050.40)
    assert r["as_of"] == str((_today() - pd.Timedelta(days=1)).date())


@pytest.mark.parametrize("url", [
    "https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=json",
    "https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=open_data&x=1",
    "https://www.twse.com.tw/exchangeReport/MI_INDEX?response=open_data",
    "http://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=open_data",
    "https://openapi.twse.com.tw/v1/swagger.json",
    "https://www.twse.com.tw/", "",
])
def test_non_whitelisted_urls_are_rejected(url):
    assert M._ogd_url_allowed(url) is False
    assert M._ogd_url_allowed(M.OGD_11755_URL) is True


EXPECTED_URL = "https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=open_data"   # 測試端獨立硬寫


def test_constant_and_frozen_literal_and_expected_are_all_equal():
    assert M.OGD_11755_URL == M._OGD_11755_URL_FROZEN == EXPECTED_URL


@pytest.mark.parametrize("bad", [
    "https://www.twse.com.tw/indicesReport/OTHER?response=open_data",      # 同主機他路徑
    "http://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=open_data",   # http
    "https://www.twse.com.tw.evil.example/indicesReport/MI_5MINS_HIST?response=open_data",   # 相似網域
    "https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=json",
    EXPECTED_URL + "&x=1",
])
def test_changed_url_constant_is_refused_without_fetch(monkeypatch, calls, bad):
    """常數被改（同主機他路徑／http／相似網域…）→ not_whitelisted、零封包（自檢比對獨立凍結字面值，不同源）。"""
    log, _ = calls
    monkeypatch.setattr(M, "OGD_11755_URL", bad)
    assert M.fetch_ogd_taiex_latest_month()["status"] == "not_whitelisted" and log == []


def test_at_most_one_fetch_per_day_when_successful(calls):
    log, _ = calls
    for _ in range(5):
        M.fetch_ogd_taiex_latest_month()
    assert len(log) == 1


@pytest.mark.parametrize("resp,status", [
    (_Resp("", 503), "fetch_failed"),
    (_Resp("", 200), "empty"),
    (_Resp(HEAD + "\n"), "empty"),
    (_Resp("<html>blocked</html>"), "schema_changed"),
    (_Resp('{"a":1}'), "schema_changed"),
    (_Resp("日期,收盤\n2024/01/02,1\n"), "schema_changed"),
    (_Resp(HEAD + "\nbad,x,y,z,w\n"), "empty"),
])
def test_failures_are_missing_not_zero_and_never_cached(calls, resp, status):
    log, fake = calls
    fake.resp = resp
    r1 = M.fetch_ogd_taiex_latest_month()
    assert r1["status"] == status and r1["series"].empty and r1["fresh"] is False
    M.fetch_ogd_taiex_latest_month()
    assert len(log) == 2                    # 失敗不快取：下一次呼叫會再試（退避由 fetch_url 的 source_backoff 控制）


def test_none_response_is_missing(calls):
    log, fake = calls
    fake.resp = None
    assert M.fetch_ogd_taiex_latest_month()["status"] == "fetch_failed"


def test_stale_uses_last_data_date_not_fetch_date(calls):
    _, fake = calls
    fake.resp = _Resp(_csv(days_ago=(40, 39, 38)))
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "stale" and r["fresh"] is False and r["age_days"] == 38 and "未更新" in r["note"]
    assert r["as_of"] == str((_today() - pd.Timedelta(days=38)).date())


def test_cp950_encoded_csv_is_decoded(calls):
    _, fake = calls
    text = _csv()
    fake.resp = _Resp(text, raw=text.encode("cp950"))
    assert M.fetch_ogd_taiex_latest_month()["status"] == "ok"


def test_western_and_compact_dates_and_nonpositive_rows(calls):
    _, fake = calls
    t = _today() - pd.Timedelta(days=1)
    body = (HEAD + f"\n{t.strftime('%Y%m%d')},1,2,3,100\n{(t - pd.Timedelta(days=1)).strftime('%Y-%m-%d')},1,2,3,0\n"
            f"{(t - pd.Timedelta(days=2)).strftime('%Y/%m/%d')},1,2,3,-5\n")
    fake.resp = _Resp(body)
    r = M.fetch_ogd_taiex_latest_month()
    assert len(r["series"]) == 1 and r["series"].iloc[0] == 100.0     # 0／負值＝缺，不入


def test_attribution_is_verbatim_and_attached():
    assert M.OGD_11755_ATTRIBUTION == (
        "金融監督管理委員會證券期貨局（臺灣證券交易所）｜發行量加權股價指數歷史資料（data.gov.tw 資料集 11755）｜"
        "上架 2017-05-23；詮釋資料更新日 2024-12-05（官方未載版本號）｜"
        "依政府資料開放授權條款－第1版釋出：https://data.gov.tw/license")
    assert M._ogd_result("disabled")["attribution"] == M.OGD_11755_ATTRIBUTION


def test_registry_unit_is_unknown_and_not_public_allowed():
    assert SL.classify("ogd_index:11755")[0] == "unknown" and not SL.is_public_allowed("ogd_index:11755")
    assert SL.classify("global_index:TWII")[0] != "open_attrib"      # 不借用 TWII 單元


def test_no_files_are_written(tmp_path, monkeypatch, calls):
    monkeypatch.chdir(tmp_path)
    M.fetch_ogd_taiex_latest_month()
    assert list(tmp_path.iterdir()) == []                            # 不落地


def test_fetch_exception_becomes_missing_not_raise(monkeypatch):
    import infra.proxy as P
    monkeypatch.setattr(P, "fetch_url", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "fetch_failed" and r["series"].empty


# ── G1 should-fix：retries=1、轉址拒、單 process 註記 ─────────────────────────────────────
def test_fetch_url_is_called_with_retries_one(monkeypatch):
    import infra.proxy as P
    seen = {}

    def fake(url, *a, **k):
        seen.update(k)
        return _Resp(_csv())
    monkeypatch.setattr(P, "fetch_url", fake)
    M.fetch_ogd_taiex_latest_month()
    assert seen.get("retries") == 1


@pytest.mark.parametrize("kind", ["status503", "timeout", "conn"])
def test_failure_makes_at_most_one_get_without_proxy(monkeypatch, kind):
    """不經假 fetch_url：走真 fetch_url＋假 Session，數 get 次數（無 proxy 設定＝無降級直連）。"""
    import requests
    import infra.proxy as P
    import infra.source_backoff as SB
    SB.reset_all()
    n = {"get": 0}

    class Sess:
        def get(self, *a, **k):
            n["get"] += 1
            if kind == "timeout":
                raise requests.exceptions.Timeout()
            if kind == "conn":
                raise requests.exceptions.ConnectionError()
            return _Resp("", 503)
    monkeypatch.setattr(P, "_get_thread_session", lambda: Sess())
    monkeypatch.setattr(P, "get_proxy_config", lambda: None)
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "fetch_failed" and n["get"] == 1
    SB.reset_all()


@pytest.mark.parametrize("resp", [
    _Resp(_csv(), url="https://www.twse.com.tw/other?response=open_data"),
    _Resp(_csv(), history=[object()]),
    _Resp(_csv(), url="https://evil.example.invalid/x"),
])
def test_redirect_away_from_exact_url_is_missing(calls, resp):
    _, fake = calls
    fake.resp = resp
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "redirected" and r["series"].empty and r["ohlc"].empty
    M.fetch_ogd_taiex_latest_month()
    assert len(calls[0]) == 2          # 轉址結果不快取


def test_single_process_ttl_limit_is_documented():
    from pathlib import Path
    src = Path(M.__file__).read_text(encoding="utf-8")
    assert "單 process 限制" in src and "多 process" in src


# ── O1：TTL 長度（<24h 不重打、>24h 重打）；ttl_sec 改小須轉紅 ────────────────────────────────
def test_ttl_is_24h_not_shorter(monkeypatch, calls):
    import infra.cache as C
    log, _ = calls
    t = {"now": 1_000_000.0}
    monkeypatch.setattr(C._time, "time", lambda: t["now"])
    M._ogd_11755_fetch_cached.cache_clear()
    M.fetch_ogd_taiex_latest_month()
    assert len(log) == 1
    t["now"] += 23 * 3600 + 59 * 60            # < 24h：命中快取
    M.fetch_ogd_taiex_latest_month()
    assert len(log) == 1
    t["now"] += 2 * 60                          # 累計 > 24h：重打
    M.fetch_ogd_taiex_latest_month()
    assert len(log) == 2


def test_ttl_declared_value_is_86400():
    assert M._ogd_11755_fetch_cached.cache_info()["ttl_sec"] == 86400


# ── D1 補七十八：未來日＝資料疑義 ────────────────────────────────────────────────────────
@pytest.mark.parametrize("ahead", [1, 5])
def test_future_last_data_date_is_doubtful_not_fresh_and_not_cached(calls, ahead):
    log, fake = calls
    fake.resp = _Resp(_csv(days_ago=(2, 1, -ahead)))
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "data_doubtful" and r["fresh"] is False
    assert r["series"].empty and r["ohlc"].empty and "資料疑義" in r["note"]
    assert r["as_of"] == str((_today() + pd.Timedelta(days=ahead)).date())
    M.fetch_ogd_taiex_latest_month()
    assert len(log) == 2                        # 不快取為 ok


def test_today_as_last_data_date_is_fine(calls):
    _, fake = calls
    fake.resp = _Resp(_csv(days_ago=(2, 1, 0)))
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "ok" and r["fresh"] is True and r["age_days"] == 0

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
def _env(monkeypatch, tmp_path):
    monkeypatch.setenv(M.OGD_11755_ENABLED_ENV, "1")
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)      # 本機／CI 皆須可跑；CI 閘另有專測
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(M, "_OGD_BUDGET_DIR", str(tmp_path / "budget"))      # 預算 token 目錄隔離
    _set_now(monkeypatch, 15, 0)                                              # 預設在收盤後時間窗內
    M._ogd_11755_fetch_cached.cache_clear()
    yield
    M._ogd_11755_fetch_cached.cache_clear()


def _set_now(monkeypatch, h, m):
    import shared.tw_time as T
    real_today = T.taipei_today()
    fixed = dt.datetime.combine(real_today, dt.time(h, m), tzinfo=T.TAIPEI_TZ)
    monkeypatch.setattr(T, "taipei_now", lambda now=None: fixed if now is None else now.astimezone(T.TAIPEI_TZ))


@pytest.fixture
def calls(monkeypatch):
    log = []

    def fake(url):
        log.append(url)
        r = fake.resp
        if r is None:
            return None, None, "fetch_failed"
        c = r.status_code
        if 300 <= c < 400:
            return r, None, "redirected"
        if c != 200:
            return r, None, f"http_{c}"
        return r, r.content, "ok"
    fake.resp = _Resp(_csv())
    monkeypatch.setattr(M, "_ogd_http_get", fake)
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
    r2 = M.fetch_ogd_taiex_latest_month()
    assert len(log) == 1 and r2["status"] == "budget_used"   # 失敗不快取、也不重試：當日預算已耗用 ⇒ 缺（fail-closed）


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


def test_registry_unit_is_open_attrib_with_scope_and_verbatim_attribution():
    cls, basis = SL.classify("ogd_index:11755")
    assert cls == "open_attrib"
    for kw in ("單一已核 CSV URL", "每日收盤後至多 1 次", "不重試", "完整顯名", "不落地", "不進公開資料庫"):
        assert kw.replace("單一已核 CSV URL", "單一已核 CSV URL") in basis or kw in basis
    att = SL.attribution_for("ogd_index:11755")
    assert att["attribution_text"] == M.OGD_11755_ATTRIBUTION and att["dataset_url"].endswith("/11755")
    assert SL.classify("global_index:TWII")[0] != "open_attrib"      # 不借用 TWII 單元


def test_only_this_one_unit_was_upgraded():
    import json
    from pathlib import Path
    reg = json.loads((Path(__file__).resolve().parents[1] / "config" / "source_license.json").read_text(encoding="utf-8"))
    ups = [e["unit"] for e in reg["entries"] if e.get("class") == "open_attrib"]
    assert ups == ["ogd_index:11755"]


def test_no_other_module_calls_it_so_nothing_reaches_public_db():
    """零 caller：除本模組與測試外，無任何 .py 引用 fetch_ogd_taiex_latest_month／ogd_index:11755（不進公開庫路徑）。"""
    import subprocess
    root = __import__("pathlib").Path(__file__).resolve().parents[1]
    out = subprocess.run(["git", "grep", "-lE", "fetch_ogd_taiex_latest_month|ogd_index:11755", "--", "*.py"],
                         cwd=root, capture_output=True, text=True).stdout.split()
    assert set(out) <= {"repositories/external_market_repository.py", "tests/test_ogd_index_11755.py"}


def test_no_files_are_written(tmp_path, monkeypatch, calls):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    M.fetch_ogd_taiex_latest_month()
    assert list(cwd.iterdir()) == []                                 # 不落地（僅預算 token 在其專屬目錄）


def test_fetch_exception_becomes_missing_not_raise(monkeypatch):
    monkeypatch.setattr(M, "_ogd_http_get", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "fetch_failed" and r["series"].empty


# ── 本人核准後收口：不重試、不轉址、封包上限、跨 process 預算、時間窗 ───────────────────────────
class _Net:
    """假 requests.Session.get：記錄 kwargs／次數與 adapter 重試設定。"""
    def __init__(self, monkeypatch, resp=None, exc=None):
        import requests
        self.n, self.kw, self.url, self.retries = 0, {}, None, None
        outer = self

        def get(sess, url, **kw):
            outer.n += 1
            outer.url, outer.kw = url, kw
            outer.retries = sess.get_adapter(url).max_retries.total
            if exc:
                raise exc
            return resp
        monkeypatch.setattr(requests.Session, "get", get)


class _StreamResp:
    def __init__(self, status=200, body=b"x", headers=None, chunks=None):
        self.status_code, self.headers = status, headers or {}
        self._chunks = chunks if chunks is not None else [body]
        self.closed = False

    def iter_content(self, chunk_size=0):
        yield from self._chunks

    def close(self):
        self.closed = True


def test_http_get_is_single_no_redirect_no_retry_exact_url(monkeypatch):
    import infra.proxy as P
    monkeypatch.setattr(P, "fetch_url", lambda *a, **k: (_ for _ in ()).throw(AssertionError("不得走 fetch_url")))
    monkeypatch.setattr(P, "get_proxy_config", lambda: None)
    net = _Net(monkeypatch, _StreamResp(body=_csv().encode()))
    r, body, st = M._ogd_http_get(M.OGD_11755_URL)
    assert st == "ok" and body and net.n == 1 and net.url == EXPECTED_URL
    assert net.kw["allow_redirects"] is False and net.kw["stream"] is True and net.retries == 0
    assert net.kw["timeout"] == M.OGD_11755_TIMEOUT and r.closed
    assert net.kw["verify"] is True and net.kw["headers"]["User-Agent"] == M.OGD_11755_USER_AGENT


@pytest.mark.parametrize("exc", [__import__("requests").exceptions.Timeout(), __import__("requests").exceptions.ConnectionError(),
                                 __import__("requests").exceptions.ProxyError()])
def test_failure_makes_exactly_one_get_and_no_direct_fallback(monkeypatch, exc):
    import infra.proxy as P
    monkeypatch.setattr(P, "get_proxy_config", lambda: {"https": "http://proxy.invalid:3128"})
    net = _Net(monkeypatch, exc=exc)
    assert M._ogd_http_get(M.OGD_11755_URL) == (None, None, "fetch_failed") and net.n == 1


@pytest.mark.parametrize("code", [301, 302, 307, 308])
def test_3xx_is_missing_without_following(monkeypatch, code):
    import infra.proxy as P
    monkeypatch.setattr(P, "get_proxy_config", lambda: None)
    net = _Net(monkeypatch, _StreamResp(status=code, headers={"Location": "https://evil.example.invalid/x"}))
    r, body, st = M._ogd_http_get(M.OGD_11755_URL)
    assert st == "redirected" and body is None and net.n == 1 and net.kw["allow_redirects"] is False


@pytest.mark.parametrize("resp", [
    _StreamResp(headers={"Content-Length": str(M.OGD_11755_MAX_BYTES + 1)}),
    _StreamResp(chunks=[b"a" * (M.OGD_11755_MAX_BYTES // 2 + 1)] * 2),
])
def test_oversize_aborts_as_missing(monkeypatch, resp):
    import infra.proxy as P
    monkeypatch.setattr(P, "get_proxy_config", lambda: None)
    _Net(monkeypatch, resp)
    r, body, st = M._ogd_http_get(M.OGD_11755_URL)
    assert st == "oversize" and body is None and resp.closed


def test_oversize_surfaces_as_status_and_nonzero_http_is_fetch_failed(calls):
    _, fake = calls
    fake.resp = _Resp("", 404)
    assert M.fetch_ogd_taiex_latest_month()["status"] == "fetch_failed"


def test_redirected_status_is_surfaced_not_cached(calls):
    log, fake = calls
    fake.resp = _Resp("", 302)
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "redirected" and r["series"].empty and len(log) == 1
    assert M.fetch_ogd_taiex_latest_month()["status"] == "budget_used" and len(log) == 1


def test_budget_already_used_sends_zero_packets(calls):
    import pathlib
    log, _ = calls
    d = pathlib.Path(M._OGD_BUDGET_DIR); d.mkdir(parents=True)
    from shared.tw_time import taipei_now
    (d / f"ogd11755_{taipei_now().date():%Y%m%d}.token").write_text("ok\n")
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "budget_used" and r["series"].empty and log == []


def test_budget_lock_unavailable_is_fail_closed(monkeypatch, calls):
    import os
    log, _ = calls

    def deny(*a, **k):
        raise PermissionError("no")
    monkeypatch.setattr(os, "open", deny)
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "budget_unavailable" and r["series"].empty and log == []


@pytest.mark.parametrize("h,m,allowed", [(0, 0, False), (13, 59, False), (14, 0, True), (23, 59, True)])
def test_time_window_after_close_taipei(monkeypatch, calls, h, m, allowed):
    log, _ = calls
    _set_now(monkeypatch, h, m)
    r = M.fetch_ogd_taiex_latest_month()
    assert (len(log) == 1) is allowed
    if not allowed:
        import pathlib
        assert r["status"] == "outside_window" and not pathlib.Path(M._OGD_BUDGET_DIR).exists()   # 不耗預算、不建檔


def test_token_holds_only_status_word_and_old_tokens_are_cleaned(calls):
    import pathlib
    log, _ = calls
    d = pathlib.Path(M._OGD_BUDGET_DIR); d.mkdir(parents=True)
    (d / "ogd11755_20200101.token").write_text("ok\n")
    (d / "unrelated.txt").write_text("keep")
    M.fetch_ogd_taiex_latest_month()
    files = sorted(p.name for p in d.iterdir())
    assert "ogd11755_20200101.token" not in files and "unrelated.txt" in files and len(files) == 2
    tok = [p for p in d.iterdir() if p.name.startswith("ogd11755_")][0]
    assert tok.read_text().strip() == "ok" and len(tok.read_bytes()) < 16     # 只有狀態字樣，無資料內容


def test_cross_process_race_makes_exactly_one_get(tmp_path):
    """四個 process 同時搶同日預算：實際 GET 只 1 次（O_EXCL 原子建立）。全 mock，零真封包。"""
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    script = tmp_path / "w.py"
    script.write_text(
        "import sys, os, datetime as dt, time\n"
        f"sys.path.insert(0, {str(root)!r})\n"
        "import repositories.external_market_repository as M\n"
        "import shared.tw_time as T\n"
        "fixed = dt.datetime.combine(T.taipei_today(), dt.time(15, 0), tzinfo=T.TAIPEI_TZ)\n"
        "T.taipei_now = lambda now=None: fixed\n"
        "M._OGD_BUDGET_DIR = sys.argv[1]\n"
        "os.environ[M.OGD_11755_ENABLED_ENV] = '1'\n"
        "def fake(url):\n"
        "    open(sys.argv[2], 'a').write('x')\n"
        "    return None, None, 'fetch_failed'\n"
        "M._ogd_http_get = fake\n"
        "while time.time() < float(sys.argv[3]): pass\n"
        "M.fetch_ogd_taiex_latest_month()\n", encoding="utf-8")
    import time
    counter = tmp_path / "count.txt"
    go = time.time() + 6
    procs = [subprocess.Popen([sys.executable, "-I", str(script), str(tmp_path / "b"), str(counter), str(go)])
             for _ in range(4)]
    for p in procs:
        assert p.wait(timeout=100) == 0
    assert counter.read_text() == "x"


def test_threads_race_makes_exactly_one_token(tmp_path, monkeypatch):
    import threading
    from shared.tw_time import taipei_today
    monkeypatch.setattr(M, "_OGD_BUDGET_DIR", str(tmp_path / "t"))
    got = []
    ts = [threading.Thread(target=lambda: got.append(M._ogd_budget_acquire(taipei_today())[0])) for _ in range(16)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len([g for g in got if g]) == 1


def test_cross_process_budget_is_documented_with_honest_limit():
    from pathlib import Path
    src = Path(M.__file__).read_text(encoding="utf-8")
    assert "跨 process 預算" in src and "跨機器" in src


def test_result_meta_carries_full_attribution_on_every_status(calls):
    r = M.fetch_ogd_taiex_latest_month()
    assert r["attribution"] == M.OGD_11755_ATTRIBUTION and r["series"].attrs["attribution"] == M.OGD_11755_ATTRIBUTION
    assert M.fetch_ogd_taiex_latest_month()["attribution"] == M.OGD_11755_ATTRIBUTION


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
    t["now"] += 2 * 60                          # 累計 > 24h：快取過期；隔日預算 token 為新檔（模擬翌日）
    import shutil
    shutil.rmtree(M._OGD_BUDGET_DIR)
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
    assert M.fetch_ogd_taiex_latest_month()["status"] == "budget_used"
    assert len(log) == 1                        # 不快取為 ok（且當日預算已耗用，不再取）


def test_today_as_last_data_date_is_fine(calls):
    _, fake = calls
    fake.resp = _Resp(_csv(days_ago=(2, 1, 0)))
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "ok" and r["fresh"] is True and r["age_days"] == 0


# ── AI2 裁定：CI／Actions 環境即使旗標 on 也零封包 ─────────────────────────────────────────
@pytest.mark.parametrize("var,val", [("GITHUB_ACTIONS", "true"), ("CI", "true"), ("CI", "1"), ("GITHUB_ACTIONS", "TRUE")])
def test_ci_environment_sends_zero_packets_even_when_enabled(monkeypatch, calls, var, val):
    import pathlib
    log, _ = calls
    monkeypatch.setenv(var, val)
    r = M.fetch_ogd_taiex_latest_month()
    assert r["status"] == "ci_blocked" and r["series"].empty and r["fresh"] is False and log == []
    assert not pathlib.Path(M._OGD_BUDGET_DIR).exists()              # 不耗預算、不建檔
    assert r["attribution"] == M.OGD_11755_ATTRIBUTION


@pytest.mark.parametrize("var,val", [("CI", ""), ("CI", "0"), ("CI", "false"), ("GITHUB_ACTIONS", "false")])
def test_non_ci_values_do_not_block(monkeypatch, calls, var, val):
    log, _ = calls
    monkeypatch.setenv(var, val)
    assert M.fetch_ogd_taiex_latest_month()["status"] == "ok" and len(log) == 1


# ── AI2 補：誠實 UA、TLS 一律驗證、匯出／落地不含本單元 ───────────────────────────────────────
@pytest.mark.parametrize("proxy", [None, {"https": "http://proxy.invalid:3128"}])
def test_tls_always_verified_even_with_proxy(monkeypatch, proxy):
    import infra.proxy as P
    monkeypatch.setattr(P, "get_proxy_config", lambda: proxy)
    net = _Net(monkeypatch, _StreamResp(body=_csv().encode()))
    M._ogd_http_get(M.OGD_11755_URL)
    assert net.kw["verify"] is True            # 有 proxy 也不得 verify=False


def test_user_agent_is_honest_generic_client_name():
    ua = M.OGD_11755_USER_AGENT
    assert ua == "FundDashboard-OpenDataClient/1.0"
    for bad in ("Mozilla", "Chrome", "Safari", "Windows", "@", "http", "linchen", "gmail"):
        assert bad.lower() not in ua.lower()


def test_no_verify_false_in_dedicated_path():
    import inspect
    src = inspect.getsource(M._ogd_http_get)
    assert "verify=False" not in src and "verify=not" not in src and "Mozilla" not in src


def test_export_and_local_units_never_reference_this_unit():
    """匯出／落地對應不含 ogd_index:11755：即使 is_public_allowed 為真，也沒有任何匯出單位可指向它（拔掉防線即紅）。"""
    import importlib
    import pathlib
    assert SL.is_public_allowed("ogd_index:11755")                       # 登記上可公開，故防線必須在匯出端
    root = pathlib.Path(__file__).resolve().parents[1]
    ex = importlib.import_module("scripts.export_fund_db")

    def strings(o, depth=0):
        if depth > 4:
            return
        if isinstance(o, str):
            yield o
        elif isinstance(o, dict):
            for k, v in o.items():
                yield from strings(k, depth + 1)
                yield from strings(v, depth + 1)
        elif isinstance(o, (list, tuple, set, frozenset)):
            for v in o:
                yield from strings(v, depth + 1)
    hits = [s for name, v in vars(ex).items() if not name.startswith("__") and not callable(v)
            for s in strings(v) if "ogd_index" in s or "11755" in s]
    assert hits == []
    for rel in ("scripts/export_fund_db.py", "shared/source_license.py", "infra/asset_publish.py"):
        p = root / rel
        if p.exists():
            assert "ogd_index" not in p.read_text(encoding="utf-8"), rel
    # 匯出單位清單（實際列舉）：以合成 DB 表名走一遍 _unit_ok 的呼叫者不會產生本單元
    assert not any(u.startswith("ogd_index") for u in getattr(ex, "_LIVE_UNITS", {}).values())

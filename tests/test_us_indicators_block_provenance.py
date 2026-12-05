# -*- coding: utf-8 -*-
"""F1-S1:`fetch_all_indicators` 的區塊級 provenance 側車(opt-in、加性)。

只用合成輸入(fake `_fred`／`_yf_s`／`fetch_ism_pmi`),不連網、不讀 secrets。鎖五件事:
1. 不傳 `provenance_out` → 與原函式(`__wrapped__`)輸出逐項相同,且 R 沒有多出任何鍵。
2. 傳 `provenance_out` → R 逐項與不傳時相同(側車不改任何分數／值／燈號／權重)。
3. 三態形狀:有源(ok)／缺源(missing)／部分缺(partial);缺值一律 None,不補成今天、不轉 0。
4. 對映雙向:每個 R 內的非 meta 區塊都有對映(`unmapped_blocks == []`);對映序列確實被取用(全 fake 下皆 ok);
   被取用的序列都在對映內(沒有漏掛的成分)。
5. 區塊級 obs_date／fetched_at ＝各成分最早者,且只在每個成分都有值時才給。
"""
from __future__ import annotations

import pandas as pd
import pytest

import services.macro.us_indicators as us

_FIXED_FETCHED_AT = "2026-07-10T00:00:00+00:00"


def _fred_df(sid, n=200, *, source="auto", fetched_at=_FIXED_FETCHED_AT, start="2008-01-01", freq="MS"):
    dates = pd.date_range(start, periods=n, freq=freq)
    df = pd.DataFrame({
        "date": dates,
        "value": pd.array([100.0 + i * 0.3 for i in range(n)], dtype="float64"),
        "realtime_start": dates,
    })
    if source is not None:
        df["source"] = f"FRED:{sid}" if source == "auto" else source
    if fetched_at is not None:
        df["fetched_at"] = fetched_at
    return df


def _yf_series(ticker, n=400, *, with_attrs=True, fetched_at=_FIXED_FETCHED_AT):
    idx = pd.bdate_range("2025-01-01", periods=n)
    s = pd.Series([100.0 + i * 0.05 for i in range(n)], index=idx, dtype="float64")
    if with_attrs:
        s.attrs["source"] = f"Yahoo:{ticker}"
        if fetched_at is not None:
            s.attrs["fetched_at"] = fetched_at
    return s


def _pmi(_key):
    """真實 L1 形狀(`repositories/macro/alternate.py::fetch_ism_pmi`,前三個成功分支:MacroMicro 等):
    只回 `date`(YYYY-MM-01)、不回 `dates`,但**有** `fetched_at`(F-PROV-1 v19.156)。"""
    return {"value": 52.0, "date": "2026-06-01", "label": "MacroMicro ISM PMI",
            "source": "MacroMicro:us-ism-mfg-pmi", "is_proxy": False, "series_id": "950",
            "fetched_at": _FIXED_FETCHED_AT}


def _pmi_phil_fed(_key):
    """真實 L1 形狀(Phil Fed 代理分支):帶 `dates`／`values` 序列、`fetched_at`、`is_proxy=True`。"""
    return {"value": 52.0, "date": "2026-06-01", "label": "Phil Fed 製造業擴散（轉 PMI 刻度）",
            "source": "FRED:GACDFSA066MSFRBPHI:proxy", "is_proxy": True, "series_id": "GACDFSA066MSFRBPHI",
            "fetched_at": _FIXED_FETCHED_AT, "dates": ["2026-05-01", "2026-06-01"], "values": [51.0, 52.0],
            "proxy_note": "代理值"}


def _pmi_edge_no_fetched_at(_key):
    """**邊界情境(非 main L1 實際產出)**:帶 `dates`、不帶 `fetched_at`。只用來驗證『L1 沒給就記 None』。"""
    return {"value": 52.0, "dates": ["2026-05-01", "2026-06-01"], "values": [51.0, 52.0],
            "source": "MacroMicro", "is_proxy": False, "label": "ISM", "date": "2026-06"}


def _pmi_fail_token(_key):
    """真實 L1 全敗 token:`value=None`,仍帶 source／fetched_at(不得被側車採用)。"""
    return {"value": None, "_err": "all sources failed", "source": "ISM:all-failed",
            "fetched_at": _FIXED_FETCHED_AT}


def _run(fred_fake=None, yf_fake=None, pmi_fake=_pmi, *, provenance_out=None, fn=None):
    orig = {"_fred": us._fred, "_yf_s": us._yf_s, "fetch_ism_pmi": us.fetch_ism_pmi,
            "fetch_fred_batch": us.fetch_fred_batch}
    try:
        us._fred = fred_fake or (lambda sid, key, n=250: _fred_df(sid))
        us._yf_s = yf_fake or (lambda t, p="2y": _yf_series(t))
        us.fetch_ism_pmi = pmi_fake
        us.fetch_fred_batch = lambda pairs, key, max_workers=8: None
        fn = fn or us.fetch_all_indicators
        if provenance_out is None:
            return fn("dummy-key")
        return fn("dummy-key", provenance_out=provenance_out)
    finally:
        for k, v in orig.items():
            setattr(us, k, v)


def _same(a, b, path="R"):
    """逐項深比較(DataFrame/Series 用 equals;NaN 視為相同)。回傳第一個差異路徑或 None。"""
    if isinstance(a, (pd.DataFrame, pd.Series)) or isinstance(b, (pd.DataFrame, pd.Series)):
        return None if (type(a) is type(b) and a.equals(b)) else path
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return f"{path}.keys:{sorted(set(a) ^ set(b))}"
        for k in a:
            d = _same(a[k], b[k], f"{path}[{k!r}]")
            if d:
                return d
        return None
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _same(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if isinstance(a, float) and isinstance(b, float) and a != a and b != b:
        return None
    return None if a == b else path


# ───────────────────────── 1. 不傳參數:零差異 ─────────────────────────
def test_不傳側車參數_輸出與原函式逐項相同且沒有新鍵():
    wrapped = _run()
    original = _run(fn=us.fetch_all_indicators.__wrapped__)
    assert _same(wrapped, original) is None
    assert not any(str(k).startswith("_prov") for k in wrapped), "R 不得多出任何 provenance 鍵"
    assert "_fred_sources" in wrapped, "既有 meta 鍵仍在(對照組:確認不是整包被換掉)"


# ───────────────────────── 2. 傳側車:不改分數／值 ─────────────────────────
def test_傳側車_R逐項與不傳時相同_不改任何分數():
    base = _run()
    prov = {}
    with_side = _run(provenance_out=prov)
    assert _same(with_side, base) is None
    scored = [k for k, v in base.items() if isinstance(v, dict) and "score" in v]
    assert len(scored) >= 15, "對照組要夠大,才有意義(實際 %d)" % len(scored)
    for k in scored:
        assert with_side[k]["score"] == base[k]["score"], k
        assert with_side[k]["weight"] == base[k]["weight"], k
        assert with_side[k]["signal"] == base[k]["signal"], k
    assert prov["schema"] == us.PROV_SCHEMA


def test_側車啟動後不殘留_下一次不傳參數時sink為空():
    _run(provenance_out={})
    assert us._prov_sink_get() is None


# ───────────────────────── 3. 三態:有源／缺源／部分缺 ─────────────────────────
def test_有源_全fake下每個區塊ok_obs日與取得時間不是今天():
    prov = {}
    R = _run(provenance_out=prov)
    blocks = prov["blocks"]
    assert set(blocks) == {k for k in R if k in us._BLOCK_COMPONENTS}
    assert prov["unmapped_blocks"] == [], "R 內有區塊沒進對映表:%s" % prov["unmapped_blocks"]
    for k, b in blocks.items():
        assert b["status"] == "ok", (k, b)
        assert b["source"] and b["obs_date"] and b["fetched_at"] == _FIXED_FETCHED_AT, (k, b)
    cpi = blocks["CPI"]
    assert cpi["source"] == "FRED:CPIAUCSL" and len(cpi["obs_date"]) == 10
    assert blocks["VIX"]["source"] == "Yahoo:^VIX"
    assert blocks["PMI"]["source"] == "MacroMicro:us-ism-mfg-pmi" and blocks["PMI"]["obs_date"] == "2026-06-01"
    assert blocks["PMI"]["fetched_at"] == _FIXED_FETCHED_AT and blocks["PMI"]["status"] == "ok"


def test_PMI_真實L1形狀_MacroMicro與PhilFed_皆為ok():
    for fake, src in ((_pmi, "MacroMicro:us-ism-mfg-pmi"), (_pmi_phil_fed, "FRED:GACDFSA066MSFRBPHI:proxy")):
        prov = {}
        _run(pmi_fake=fake, provenance_out=prov)
        pmi = prov["blocks"]["PMI"]
        assert pmi["status"] == "ok", pmi
        assert (pmi["source"], pmi["obs_date"], pmi["fetched_at"]) == (src, "2026-06-01", _FIXED_FETCHED_AT)


def test_PMI_邊界情境_L1沒給fetched_at_記None不補值():
    prov = {}
    _run(pmi_fake=_pmi_edge_no_fetched_at, provenance_out=prov)
    pmi = prov["blocks"]["PMI"]
    assert pmi["fetched_at"] is None and pmi["status"] == "partial"
    assert pmi["components"][0]["fetched_at"] is None and pmi["obs_date"] == "2026-06-01"


def test_PMI_全敗token_不採其source與fetched_at_記missing():
    prov = {}
    R = _run(pmi_fake=_pmi_fail_token, provenance_out=prov)
    assert "PMI" not in R
    rec = prov["series"]["PMI"]
    assert (rec["source"], rec["obs_date"], rec["fetched_at"], rec["status"]) == (None, None, None, "missing")


def test_缺源_L1沒source欄_記None且status為partial不補值():
    from shared.fred_series import FRED_CPI

    def fred(sid, key, n=250):
        return _fred_df(sid, source=None) if sid == FRED_CPI else _fred_df(sid)

    prov = {}
    _run(fred_fake=fred, provenance_out=prov)
    cpi = prov["blocks"]["CPI"]
    assert cpi["source"] is None
    assert cpi["obs_date"] is not None and cpi["fetched_at"] == _FIXED_FETCHED_AT
    assert cpi["status"] == "partial"


def test_缺資料_序列整個空_區塊不在R內也不在側車blocks內():
    from shared.fred_series import FRED_CPI

    def fred(sid, key, n=250):
        return pd.DataFrame() if sid == FRED_CPI else _fred_df(sid)

    prov = {}
    R = _run(fred_fake=fred, provenance_out=prov)
    assert "CPI" not in R and "CPI" not in prov["blocks"]
    assert prov["series"][FRED_CPI]["status"] == "missing"
    assert prov["series"][FRED_CPI]["obs_date"] is None, "缺資料不得補成今天"


def test_部分缺_成分之一取數炸掉_區塊partial_obs與fetched_at為None():
    from shared.fred_series import FRED_RRP

    def fred(sid, key, n=250):
        if sid == FRED_RRP:
            raise RuntimeError("simulated upstream failure")
        return _fred_df(sid)

    prov = {}
    R = _run(fred_fake=fred, provenance_out=prov)
    assert "FED_BS" in R, "淨流動性失敗 → fallback 毛額 WALCL,指標不消失(既有行為)"
    b = prov["blocks"]["FED_BS"]
    rrp = next(c for c in b["components"] if c["series"] == FRED_RRP)
    assert rrp["status"] == "missing" and rrp["obs_date"] is None
    assert b["status"] == "partial"
    assert b["obs_date"] is None and b["fetched_at"] is None, "有成分缺值 → 區塊級不給日期(不用其餘成分冒充)"


def test_缺值不轉0_缺欄位的區塊_obs_date為None_不是今天():
    def yf(t, p="2y"):
        return _yf_series(t, with_attrs=False)      # L1 沒給 source／fetched_at

    prov = {}
    _run(yf_fake=yf, provenance_out=prov)
    vix = prov["blocks"]["VIX"]
    assert vix["source"] is None and vix["fetched_at"] is None
    assert vix["obs_date"] is not None                      # index 末點是 L1 給的真資料日
    assert vix["status"] == "partial"
    today = pd.Timestamp.now("UTC").strftime("%Y-%m-%d")
    assert vix["fetched_at"] != today and vix["obs_date"] != today


# ───────────────────────── 4. 對映雙向 ─────────────────────────
def test_對映雙向_被取用的序列都在對映內():
    prov = {}
    _run(provenance_out=prov)
    mapped = {sid for comps in us._BLOCK_COMPONENTS.values() for sid in comps}
    fetched = set(prov["series"])
    assert fetched <= mapped, "被取用卻沒進對映表:%s" % sorted(fetched - mapped)
    for k, comps in us._BLOCK_COMPONENTS.items():
        for sid in comps:
            assert sid in fetched, f"{k} 對映的序列 {sid} 在全 fake 下沒被取用(對映可能指錯)"


# ───────────────────────── 5. 區塊級日期＝最早成分 ─────────────────────────
def test_區塊級obs_date為各成分最早者():
    from shared.fred_series import FRED_DGS2, FRED_DGS10

    def fred(sid, key, n=250):
        if sid == FRED_DGS10:
            return _fred_df(sid, n=2600, start="2015-01-01", freq="D")        # 末日較晚
        if sid == FRED_DGS2:
            return _fred_df(sid, n=2500, start="2015-01-01", freq="D")        # 末日較早
        return _fred_df(sid)

    prov = {}
    _run(fred_fake=fred, provenance_out=prov)
    comps = {c["series"]: c for c in prov["blocks"]["YIELD_10Y2Y"]["components"]}
    assert comps[FRED_DGS2]["obs_date"] < comps[FRED_DGS10]["obs_date"]
    assert prov["blocks"]["YIELD_10Y2Y"]["obs_date"] == comps[FRED_DGS2]["obs_date"]


# ───────────────────────── 純函式 ─────────────────────────
@pytest.mark.parametrize("obj", [None, pd.DataFrame(), pd.Series(dtype=float), 123, "x"])
def test_series_record_不認得或空_全None且missing(obj):
    r = us._prov_series_record(obj)
    assert (r["source"], r["obs_date"], r["fetched_at"], r["status"]) == (None, None, None, "missing")


def test_prov_clean_空白與NaN都是None():
    for v in (None, "", "   ", float("nan")):
        assert us._prov_clean(v) is None
    assert us._prov_clean(" a ") == "a"


# ═══════════════════════ turning_points.detect_turning_points ═══════════════════════
import services.macro.turning_points as tp  # noqa: E402


def _run_tp(fred_fake=None, key="dummy-key", *, provenance_out=None):
    orig = tp.fetch_fred
    try:
        tp.fetch_fred = fred_fake or (lambda sid, k, n=250: _fred_df(sid))
        if provenance_out is None:
            return tp.detect_turning_points(key)
        return tp.detect_turning_points(key, provenance_out=provenance_out)
    finally:
        tp.fetch_fred = orig


def test_拐點_不傳參數與傳參數_結果逐項相同():
    base = _run_tp()
    prov = {}
    with_side = _run_tp(provenance_out=prov)
    assert _same(with_side, base) is None
    assert set(base) == {"pmi_diff", "yield_curve", "hy_spread", "sahm_rule", "lei_cfnai"}
    assert any(v.get("source_ok") for v in base.values()), "對照組要真的算出東西,否則比較沒意義"
    assert not any(str(k).startswith("_prov") for k in base)


def test_拐點_全fake_五個區塊ok_對映雙向():
    prov = {}
    _run_tp(provenance_out=prov)
    assert set(prov["blocks"]) == set(tp._TP_COMPONENTS)
    for k, b in prov["blocks"].items():
        assert b["status"] == "ok", (k, b)
        assert b["fetched_at"] == _FIXED_FETCHED_AT and b["obs_date"] and b["source"]
    mapped = {sid for c in tp._TP_COMPONENTS.values() for sid in c}
    assert set(prov["series"]) == mapped, "取用的序列與對映必須完全一致"


def test_拐點_缺源欄位_partial_不補值_且結果不變():
    from shared.fred_series import FRED_SAHM

    def fred(sid, k, n=250):
        return _fred_df(sid, source=None) if sid == FRED_SAHM else _fred_df(sid)

    base = _run_tp(fred_fake=fred)
    prov = {}
    with_side = _run_tp(fred_fake=fred, provenance_out=prov)
    assert _same(with_side, base) is None
    sahm = prov["blocks"]["sahm_rule"]
    assert sahm["source"] is None and sahm["status"] == "partial" and sahm["obs_date"]


def test_拐點_取數炸掉_區塊missing_例外處理與原本相同():
    from shared.fred_series import FRED_T10Y2Y

    def fred(sid, k, n=250):
        if sid == FRED_T10Y2Y:
            raise RuntimeError("simulated upstream failure")
        return _fred_df(sid)

    base = _run_tp(fred_fake=fred)
    prov = {}
    with_side = _run_tp(fred_fake=fred, provenance_out=prov)
    assert _same(with_side, base) is None, "例外照原本被內層 except 吃成 note,側車不得改變它"
    yc = prov["blocks"]["yield_curve"]
    assert yc["status"] == "missing" and yc["obs_date"] is None and yc["fetched_at"] is None


def test_拐點_沒有金鑰_回傳不變_區塊全missing_不取數():
    calls = []

    def fred(sid, k, n=250):
        calls.append(sid)
        return _fred_df(sid)

    base = _run_tp(fred_fake=fred, key="")
    prov = {}
    with_side = _run_tp(fred_fake=fred, key="", provenance_out=prov)
    assert calls == [], "沒有金鑰 → 不得取數(側車不新增任何取數)"
    assert _same(with_side, base) is None
    assert set(prov["blocks"]) == set(tp._TP_COMPONENTS)
    assert all(b["status"] == "missing" for b in prov["blocks"].values())


# ═══════════════════ SF2:「缺日期不得補今天」三個分支各自鎖定 ═══════════════════
_TODAY = pd.Timestamp.now("UTC").strftime("%Y-%m-%d")


@pytest.mark.parametrize("make", [
    lambda: _fred_df("X").drop(columns=["date"]),                                   # 缺 date 欄
    lambda: _fred_df("X").assign(date=pd.NaT),                                      # date 全 NaT
    lambda: _fred_df("X").assign(date=""),                                          # date 空字串
], ids=["缺date欄", "date為NaT", "date為空字串"])
def test_DataFrame分支_缺日期_obs_date為None_不是今天(make):
    r = us._prov_series_record(make())
    assert r["obs_date"] is None and r["obs_date"] != _TODAY
    assert r["source"] == "FRED:X" and r["fetched_at"] == _FIXED_FETCHED_AT      # 其餘欄位照 L1 給的
    assert r["status"] == "partial"


def test_Series分支_末點日期為NaT_obs_date為None_不是今天():
    s = _yf_series("X", n=30)
    s.index = pd.DatetimeIndex(list(s.index[:-1]) + [pd.NaT])
    s.attrs["source"] = "Yahoo:X"
    s.attrs["fetched_at"] = _FIXED_FETCHED_AT
    r = us._prov_series_record(s)
    assert r["obs_date"] is None and r["obs_date"] != _TODAY
    assert r["status"] == "partial"


@pytest.mark.parametrize("pmi", [
    {"value": 52.0, "source": "MacroMicro:us-ism-mfg-pmi", "fetched_at": _FIXED_FETCHED_AT},                 # 無 date／dates
    {"value": 52.0, "source": "S", "fetched_at": _FIXED_FETCHED_AT, "date": ""},                                # date 空
    {"value": 52.0, "source": "S", "fetched_at": _FIXED_FETCHED_AT, "dates": [], "date": None},                 # dates 空
], ids=["無日期鍵", "date空字串", "dates空list"])
def test_PMI分支_缺日期_obs_date為None_不是今天(pmi):
    prov = {}
    _run(pmi_fake=lambda _k: pmi, provenance_out=prov)
    rec = prov["series"]["PMI"]
    assert rec["obs_date"] is None and rec["obs_date"] != _TODAY
    assert rec["status"] == "partial"
    assert prov["blocks"]["PMI"]["obs_date"] is None


# ═══════════════════ SF3:側車自身失效不得改變主輸出 ═══════════════════
def _boom(*_a, **_k):
    raise RuntimeError("simulated sidecar failure")


def test_側車記錄函式出錯_fetch_all_indicators主輸出逐項等於不傳參數(monkeypatch):
    base = _run()
    monkeypatch.setattr(us, "_prov_series_record", _boom)
    prov = {}
    with_side = _run(provenance_out=prov)
    assert _same(with_side, base) is None
    assert prov["series"], "側車仍要有紀錄(status=error),不是整個消失"
    assert all(r["status"] == "error" and r["reason"] == "RuntimeError"
               for k, r in prov["series"].items() if k != "PMI")
    assert all(b["status"] == "error" for b in prov["blocks"].values()
               if any(c["status"] == "error" for c in b["components"]))
    assert not any(str(k).startswith("_prov") for k in with_side)


def test_側車區塊建構出錯_fetch_all_indicators主輸出不變_側車記錄error(monkeypatch):
    base = _run()
    monkeypatch.setattr(us, "_prov_block", _boom)
    prov = {}
    with_side = _run(provenance_out=prov)
    assert _same(with_side, base) is None
    assert prov["blocks"] == {} and prov["error"] == {"status": "error", "reason": "RuntimeError"}


def test_側車PMI記錄出錯_主輸出不變(monkeypatch):
    base = _run()
    monkeypatch.setattr(us, "_prov_status", _boom)
    prov = {}
    with_side = _run(provenance_out=prov)
    assert _same(with_side, base) is None


def test_側車記錄函式出錯_拐點五項主輸出逐項等於不傳參數(monkeypatch):
    base = _run_tp()
    assert all(v.get("source_ok") for v in base.values()), "對照組:五項都要算得出來,否則看不出被誤判成取數失敗"
    monkeypatch.setattr(us, "_prov_series_record", _boom)
    prov = {}
    with_side = _run_tp(provenance_out=prov)
    assert _same(with_side, base) is None
    assert all(r["status"] == "error" for r in prov["series"].values())
    assert set(prov["blocks"]) == set(tp._TP_COMPONENTS)
    assert all(b["status"] == "error" for b in prov["blocks"].values())


def test_側車區塊建構出錯_拐點主輸出不變_側車記錄error(monkeypatch):
    base = _run_tp()
    monkeypatch.setattr(us, "_prov_block", _boom)
    prov = {}
    with_side = _run_tp(provenance_out=prov)
    assert _same(with_side, base) is None
    assert prov["blocks"] == {} and prov["error"]["status"] == "error"


def test_拐點_側車隔離函式本身也出錯_主輸出不變_記error(monkeypatch):
    """連 `_prov_safe_record` 都壞掉(或匯入失敗)時,拐點端自己的 `_pv_record` 仍要隔離。"""
    base = _run_tp()
    monkeypatch.setattr(us, "_prov_safe_record", _boom)
    prov = {}
    with_side = _run_tp(provenance_out=prov)
    assert _same(with_side, base) is None
    assert all(r["status"] == "error" and r["reason"] == "RuntimeError" for r in prov["series"].values())

# -*- coding: utf-8 -*-
"""services/v2_tables/market_indicator.py 的單元測試（fast lane；不打任何網路）。

依據：docs/v2/49_data_integration_plan.md §2.1、§2.6、§2.8、§3.3、§4.4、§4.7 第 1 點，
      §6.1 Q1／Q2／Q3（客戶 2026-09-26 裁示）。
欄位契約的唯一真相來源是 docs/v2/44_fund_ui_ssot.md 第四節 `market_indicator` 表；
`services/v2_tables/contract.py` 只是它的鏡像，本檔第一段逐欄從 44 重抽比對。

L1 一律以替身函式注入（monkeypatch 模組屬性），不打真網路。
"""

from __future__ import annotations

import math
import pathlib
import re

import pandas as pd
import pytest

from services.v2_tables import contract
from services.v2_tables import market_indicator as mi

_ROOT = pathlib.Path(__file__).resolve().parents[1]
_D44 = _ROOT / "docs" / "v2" / "44_fund_ui_ssot.md"

_FETCHED = "2026-09-25T06:00:00.123456+00:00"


# ═══════════════════════ 契約：44 是唯一真相來源 ═══════════════════════


def _strip_struck(text: str) -> str:
    return re.sub(r"~~.*?~~", "", text)


def _market_indicator_table_from_44():
    text = _D44.read_text(encoding="utf-8")
    sec4 = text[text.index("## 4. 資料庫結構"): text.index("## 5. 元件清單")]
    head = re.search(r"(?m)^#{3,4} 表 `market_indicator`", sec4)
    assert head, "44 第四節找不到 market_indicator 表"
    rest = sec4[head.end():]
    nxt = re.search(r"(?m)^#{3,4} ", rest)
    body = rest[: nxt.start()] if nxt else rest
    fields = []
    tier_cell = None
    for line in body.split("\n"):
        m = re.match(r"^\| `([a-z_]+)` \| ([^|]+) \| ([^|]+) \| ([^|]+) \| (.*) \|\s*$", line)
        if not m:
            continue
        name, typ, _unit, nullable, meaning = (g.strip() for g in m.groups())
        fields.append((name, typ, nullable == "是"))
        if name == "source_tier":
            tier_cell = _strip_struck(meaning)
    return tuple(fields), tier_cell


def test_契約欄位_型別_可空與44逐欄相同():
    fields, _tier = _market_indicator_table_from_44()
    assert len(fields) == 8, fields  # 空掃防呆
    assert contract.MARKET_INDICATOR_FIELDS == fields


def test_契約的source_tier值域與44相同():
    _fields, tier_cell = _market_indicator_table_from_44()
    assert tier_cell, "44 的 source_tier 語意欄沒抽到"
    domain = tuple(re.findall(r"`([^`]+)`", tier_cell.split("四個之一")[1].split("（")[0]))
    assert len(domain) == 4, domain
    assert contract.SOURCE_TIER_VALUES == domain


def test_契約檢查_好列零問題_每一欄的壞值都被點名():
    good = {
        "indicator_key": "vol_index", "obs_date": "2026-09-24", "release_date": "2026-09-24",
        "value_num": 16.5, "value_unit": "index", "source_tier": "市場指標",
        "is_revised": False, "fetched_at": _FETCHED,
    }
    assert contract.market_indicator_row_problems(good) == []
    bad_values = {
        "indicator_key": "", "obs_date": "2026/09/24", "release_date": None,
        "value_num": float("nan"), "value_unit": "", "source_tier": "T1",
        "is_revised": 0, "fetched_at": "2026-09-25T06:00:00",  # 無時區
    }
    for column, bad in bad_values.items():
        row = dict(good, **{column: bad})
        problems = contract.market_indicator_row_problems(row)
        assert problems and column in problems[0], (column, problems)
    missing = dict(good)
    del missing["value_num"]
    assert contract.market_indicator_row_problems(missing)
    extra = dict(good, note="x")
    assert contract.market_indicator_row_problems(extra)
    assert contract.market_indicator_row_problems(dict(good, value_num=True))  # bool 不是浮點


# ═══════════════════════ 替身 L1 ═══════════════════════


def _series(values, dates, *, fetched_at=_FETCHED, ticker="^VIX", exchange_tz="Etc/UTC"):
    """L1 回傳的替身。2026-10-13 起 L1 另帶來源自報的交易所時區（`attrs["exchange_tz"]`）；
    本檔預設寫 `Etc/UTC`（2026-10-14 起 `exchange_zone` 不收不含 `/` 的 `UTC`），讓以世界協調時間午夜表示的既有例子觀測日不變（真實時區的取日規則另見
    tests/test_v2_tables_market_indicator_exchange_tz.py）。傳 None 表示 L1 沒交出時區。"""
    s = pd.Series(values, index=pd.to_datetime(dates), dtype=float, name=ticker)
    if fetched_at is not None:
        s.attrs["fetched_at"] = fetched_at
    s.attrs["source"] = f"Yahoo:{ticker}"
    if exchange_tz is not None:
        s.attrs["exchange_tz"] = exchange_tz
    return s


def _stub_yf(table):
    """table: {ticker: (Series, error)}；記錄被呼叫的 ticker。"""
    calls = []

    def fake(ticker, *args, **kwargs):
        calls.append(ticker)
        value = table[ticker]
        if isinstance(value, BaseException):
            raise value
        return value

    fake.calls = calls
    return fake


def _forbid(name):
    def boom(*args, **kwargs):
        raise AssertionError(f"第一階段不得呼叫 {name}")
    return boom


@pytest.fixture
def fx_verified(monkeypatch):
    """把匯率切日規則的開關打開（模擬「驗證完改一處」之後的狀態）。"""
    monkeypatch.setattr(mi, "FX_OBS_DATE_RULE_VERIFIED", True)


@pytest.fixture
def no_other_l1(monkeypatch):
    """~~FRED 與國發會第一階段不取數（49 §2.6 T1、Q3(c)）；被呼叫就紅。~~
    → 2026-10-13 狀態更新（不是漏刪）：FRED 三鍵改走逐版次 L1（`fetch_fred_vintages_with_error`，
    轉換另見 tests/test_v2_tables_market_indicator_fred.py）；本檔的測試不傳 FRED 金鑰，故那一支照樣不會被打，
    這裡改成被呼叫就紅以釘住這一點。**只拿得到目前版本 `realtime_start` 的 `fetch_fred`／`fetch_fred_with_error`
    照舊被呼叫就紅**（拿它填公布日會把修正後的版本日當成首次公布日，49 §1.3 出入 2）；國發會照舊不取數（Q3(c)）。"""
    import repositories.macro.fred as fred
    import repositories.macro_tw_local_repository as tw

    monkeypatch.setattr(mi, "fetch_fred_vintages_with_error", _forbid("fetch_fred_vintages_with_error"))
    for module, name in ((fred, "fetch_fred"), (fred, "fetch_fred_with_error"),
                         (tw, "fetch_tw_business_indicator_with_error"),
                         (tw, "_finmind_business_indicator"),
                         (tw, "fetch_ndc_signal_history")):
        monkeypatch.setattr(module, name, _forbid(name))


# 2026-10-14：匯率走「前一交易日收盤」語意（客戶裁示），且有最少根數門檻（`FX_MIN_REFERENCE_VOTES`，判讀 A 的 A1）。
# ~~`USDTWD=X` 兩根（09-23、09-24）~~ 在門檻下整鍵不寫，替身改為 25 個平日（世界協調時間午夜，時區 `Etc/UTC`），
# 最後一根 09-24（有意識的更正，不是漏刪）。
_USD_DAYS = [d.date().isoformat() for d in pd.bdate_range(end="2026-09-24", periods=25)]


def _ok_table():
    return {
        "^VIX": (_series([16.0, 17.5], ["2026-09-23", "2026-09-24"]), None),
        "USDTWD=X": (_series([31.0 + i * 0.01 for i in range(len(_USD_DAYS))], _USD_DAYS, ticker="USDTWD=X"),
                     None),
    }


# ═══════════════════════ 日頻收盤行情（Q3 a/b） ═══════════════════════


def test_日頻收盤_公布日等於觀測日_is_revised為否_fetched_at取L1值(monkeypatch, no_other_l1, fx_verified):
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(_ok_table()))
    out = mi.build_market_indicator_table()
    vix = [r for r in out["rows"] if r["indicator_key"] == "vol_index"]
    assert [r["obs_date"] for r in vix] == ["2026-09-23", "2026-09-24"]
    for row in out["rows"]:
        assert row["release_date"] == row["obs_date"]
        assert row["is_revised"] is False
        assert row["fetched_at"] == _FETCHED  # 不以當下時間覆寫（49 §2.8、§4.4）
        assert row["source_tier"] == "市場指標"
        assert contract.market_indicator_row_problems(row) == []
        assert list(row) == [name for name, _t, _n in contract.MARKET_INDICATOR_FIELDS]
    assert [r["value_num"] for r in vix] == [16.0, 17.5]
    fx = [r for r in out["rows"] if r["indicator_key"] == "fx_twd_per_usd"]
    assert {r["value_unit"] for r in fx} == {"新臺幣／美元"}  # 49 §4.6：以 MKT-3 宣告為準
    assert {r["value_unit"] for r in vix} == {"index"}
    # ~~assert out["errors"] == {}~~ → 2026-10-13：FRED 三鍵接上後，沒傳金鑰的呼叫在那三鍵寫「未設定 FRED_API_KEY」
    # （49 §4.1；狀態更新，不是漏刪）。Yahoo 兩鍵照舊沒有錯誤。
    assert out["errors"] == {k: mi.MISSING_FRED_API_KEY
                             for k in ("credit_spread_pct", "term_spread_pct", "policy_rate_pct")}


def test_開關打開時_呼叫的L1就是49點名的兩個ticker(monkeypatch, no_other_l1, fx_verified):
    fake = _stub_yf(_ok_table())
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", fake)
    mi.build_market_indicator_table()
    assert sorted(fake.calls) == ["USDTWD=X", "^VIX"]


def test_失敗原文逐字保留_該鍵不寫列(monkeypatch, no_other_l1, fx_verified):
    raw = "fetch_url returned None: ^VIX (kind=timeout)  全形　與\n換行都要留"
    table = _ok_table()
    table["^VIX"] = (pd.Series(dtype=float, name="^VIX"), raw)
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    out = mi.build_market_indicator_table()
    assert out["errors"]["vol_index"] == raw
    assert not [r for r in out["rows"] if r["indicator_key"] == "vol_index"]
    assert [r for r in out["rows"] if r["indicator_key"] == "fx_twd_per_usd"]  # 另一個鍵照寫


def test_L1拋例外_轉成原文放進errors_不吞(monkeypatch, no_other_l1, fx_verified):
    table = _ok_table()
    table["USDTWD=X"] = ValueError("validate_yf_close: attrs.source 必須以 'Yahoo:' 開頭")
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    out = mi.build_market_indicator_table()
    assert out["errors"]["fx_twd_per_usd"] == (
        "ValueError: validate_yf_close: attrs.source 必須以 'Yahoo:' 開頭")
    assert not [r for r in out["rows"] if r["indicator_key"] == "fx_twd_per_usd"]


def test_空序列但沒有原因_寫49訂的弱訊息而不是當成資料未備(monkeypatch, no_other_l1):
    table = _ok_table()
    table["^VIX"] = (pd.Series(dtype=float, name="^VIX"), None)
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    out = mi.build_market_indicator_table()
    assert out["errors"]["vol_index"] == "來源回傳空值，原因未提供"


def test_fetched_at取不到_整鍵不寫列_不以當下時間補(monkeypatch, no_other_l1):
    table = _ok_table()
    table["^VIX"] = (_series([16.0], ["2026-09-24"], fetched_at=None), None)
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    out = mi.build_market_indicator_table()
    assert not [r for r in out["rows"] if r["indicator_key"] == "vol_index"]
    assert out["skipped"]["vol_index"]
    assert "vol_index" not in out["errors"]


@pytest.mark.parametrize("bad", ["2026-09-25T06:00:00", "not-a-time", ""])
def test_fetched_at沒有時區或解析不了_不寫列(monkeypatch, no_other_l1, bad):
    table = _ok_table()
    table["^VIX"] = (_series([16.0], ["2026-09-24"], fetched_at=bad), None)
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    out = mi.build_market_indicator_table()
    assert not [r for r in out["rows"] if r["indicator_key"] == "vol_index"]


def test_fetched_at非UTC_換算成UTC同一瞬間(monkeypatch, no_other_l1):
    table = _ok_table()
    table["^VIX"] = (_series([16.0], ["2026-09-23"], fetched_at="2026-09-25T08:00:00+08:00"), None)
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    out = mi.build_market_indicator_table()
    (row,) = [r for r in out["rows"] if r["indicator_key"] == "vol_index"]
    assert row["fetched_at"] == "2026-09-25T00:00:00+00:00"


def test_非有限值的列略過並計數_不補值(monkeypatch, no_other_l1):
    table = _ok_table()
    table["^VIX"] = (_series([16.0, float("nan"), float("inf"), 18.0],
                             ["2026-09-21", "2026-09-22", "2026-09-23", "2026-09-24"]), None)
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    out = mi.build_market_indicator_table()
    vix = [r for r in out["rows"] if r["indicator_key"] == "vol_index"]
    assert [r["obs_date"] for r in vix] == ["2026-09-21", "2026-09-24"]
    assert all(math.isfinite(r["value_num"]) for r in vix)
    # 理由要歸對類：非有限值是「數值非有限值」，不是被契約檢查順手擋下（突變 M9 抓到的鬆綁）
    assert out["skipped"]["vol_index"] == ["數值非有限值 2 筆不寫"]


def test_觀測日不早於取得日_當成未收盤值不寫(monkeypatch, no_other_l1):
    """取得當天（UTC）與之後的觀測可能是盤中值，Q3 的「收盤行情」前提不成立 → 不寫。"""
    table = _ok_table()
    table["^VIX"] = (_series([16.0, 17.0, 18.0], ["2026-09-24", "2026-09-25", "2026-09-26"]), None)
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    out = mi.build_market_indicator_table()
    vix = [r for r in out["rows"] if r["indicator_key"] == "vol_index"]
    assert [r["obs_date"] for r in vix] == ["2026-09-24"]
    assert out["skipped"]["vol_index"]


def test_同一觀測日重複_主鍵會撞_該日全部不寫(monkeypatch, no_other_l1):
    table = _ok_table()
    table["^VIX"] = (_series([16.0, 16.1, 17.0], ["2026-09-23", "2026-09-23", "2026-09-24"]), None)
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    out = mi.build_market_indicator_table()
    vix = [r for r in out["rows"] if r["indicator_key"] == "vol_index"]
    # ~~`== ["2026-09-24"]`~~ → 2026-10-14（AI 總管裁決「可疑根只進分母、不投票」，依稽核 M 反例；有意識的更正，不是漏刪）：
    # 已收盤 3 根（09-23 兩根重複、09-24 一根），分母 3；只有不重複的平日根投票 ⇒ 00:00 得 1 票，1 > 3/2 不成立
    # ⇒ 沒有基準，整鍵不寫。舊期望在舊規則（重複根也替自己的時刻投票，00:00 得 3 票）下為真；
    # 新規則下 2/3 的已收盤根是重複根，資料無法自證日界，整鍵不寫才是正確結果。
    assert vix == []
    assert out["skipped"]["vol_index"][0] == "同一觀測日重複 2 筆不寫"
    assert "沒有過半數一致的值" in out["skipped"]["vol_index"][1]
    # 本條原本要驗的事（重複那一天整天不寫、其他天照寫）改用乾淨根較多的序列驗：
    # 已收盤 5 根、分母 5，00:00 得 3 票（09-21、09-22、09-24）> 5/2 ⇒ 基準成立。
    table["^VIX"] = (_series([15.0, 15.5, 16.0, 16.1, 17.0],
                             ["2026-09-21", "2026-09-22", "2026-09-23", "2026-09-23", "2026-09-24"]), None)
    out = mi.build_market_indicator_table()
    vix = [r for r in out["rows"] if r["indicator_key"] == "vol_index"]
    assert [r["obs_date"] for r in vix] == ["2026-09-21", "2026-09-22", "2026-09-24"]


# ═══════════════════════ Q1／Q2／Q3(c)／T1：第一階段不寫列的鍵 ═══════════════════════


def test_第一階段不寫列的三個鍵_不寫列_不取數_原因代碼各自登記(monkeypatch, no_other_l1):
    """~~六個鍵~~ → 2026-10-13 起三個（FRED 三鍵接上；狀態更新，不是漏刪）：匯率（規則未驗證）與國發會兩鍵（Q3(c)）。"""
    fake = _stub_yf(_ok_table())
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", fake)
    out = mi.build_market_indicator_table()
    written = {r["indicator_key"] for r in out["rows"]}
    assert written == {"vol_index"}   # 本條沒傳 FRED 金鑰 → FRED 三鍵是取數失敗，不是 pending
    assert fake.calls == ["^VIX"]  # 匯率在驗證前不取數
    assert out["pending"] == {
        "fx_twd_per_usd": mi.PENDING_FX_OBS_DATE_RULE,
        "leading_index": mi.PENDING_NDC_NO_RELEASE_DATE,
        "coincident_index": mi.PENDING_NDC_NO_RELEASE_DATE,
    }
    for key in ("credit_spread_pct", "term_spread_pct", "policy_rate_pct"):
        assert out["errors"][key] == mi.MISSING_FRED_API_KEY
    for key in out["pending"]:
        assert key not in out["errors"]  # 不是失敗，是資料未備
        assert out["skipped"][key], key


def test_匯率開關_預設關_只改一處就恢復寫列(monkeypatch, no_other_l1):
    assert mi.FX_OBS_DATE_RULE_VERIFIED is False
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(_ok_table()))
    monkeypatch.setattr(mi, "FX_OBS_DATE_RULE_VERIFIED", True)
    out = mi.build_market_indicator_table()
    assert {r["indicator_key"] for r in out["rows"]} == {"vol_index", "fx_twd_per_usd"}
    assert "fx_twd_per_usd" not in out["pending"]


def test_時間戳落在23點UTC_以交易所時區取當地日期(monkeypatch, no_other_l1, fx_verified):
    """稽核必修 1 要的那一條，2026-10-13 依客戶裁示改釘新規則（有意識的變更，不是漏刪）。

    ~~現行規則取世界協調時間的日期 → `2026-09-23`；本條釘的是現行行為，不是正確行為。~~
    → 探測報告證實 Yahoo 匯率日線以倫敦午夜為界：`2026-09-23 23:00 UTC` ＝ 倫敦（夏令）09-24 00:00，
    這一根代表 09-24。新規則取**來源自報的交易所時區**（`Europe/London`）的當地日期 → `2026-09-24`。
    閘門 `FX_OBS_DATE_RULE_VERIFIED` 仍為 False（待重跑探測確認），本條以 fixture 打開它來測規則本身。
    → 2026-10-14（客戶裁示「匯率採『前一交易日收盤』語意與日期」；有意識的更正，不是漏刪）：
    ~~這一根的觀測日是 `2026-09-24`~~ —— 09-24 是**日 K 日期**（交易所時區取日，規則不變）；外匯的觀測日再取
    它的前一個平日 ⇒ `2026-09-23`。另因最少根數門檻（A1），單根不寫，改以 25 根同形狀的倫敦 00:00 平日根驗。
    """
    table = _ok_table()
    stamps = [pd.Timestamp(d) - pd.Timedelta(hours=1)
              for d in pd.bdate_range(end="2026-09-24", periods=25)]   # 夏令：倫敦 00:00 ＝ UTC 前一天 23:00
    assert stamps[-1] == pd.Timestamp("2026-09-23 23:00:00")
    table["USDTWD=X"] = (_series([31.2 + i * 0.01 for i in range(25)], stamps,
                                 ticker="USDTWD=X", exchange_tz="Europe/London"), None)
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(table))
    fx = [r for r in mi.build_market_indicator_table()["rows"] if r["indicator_key"] == "fx_twd_per_usd"]
    row = fx[-1]
    assert len(fx) == 25
    assert row["obs_date"] == "2026-09-23"
    assert row["release_date"] == "2026-09-23"
    # 有時區的時間戳直接換成交易所時區再取日期（台北 07:00 ＝ UTC 前一天 23:00 ＝ 倫敦 00:00）
    assert mi._obs_date(pd.Timestamp("2026-09-24 07:00", tz="Asia/Taipei"), "Europe/London") == "2026-09-24"
    # 不帶時區視為世界協調時間（與 L1 `unit="s"` 一致）
    assert mi._obs_date(pd.Timestamp("2026-09-23 23:00"), "Etc/UTC") == "2026-09-23"


def test_冷卻狀態_只看第一階段真的會打的主機(monkeypatch):
    import repositories.v2_source_status as status

    seen = {}

    def fake_cooling(hosts):
        seen["hosts"] = list(hosts)
        return [{"source": "query1.finance.yahoo.com", "remaining_sec": 44.2}]

    monkeypatch.setattr(mi, "cooling_sources", fake_cooling)
    assert mi.source_cooldowns() == [{"source": "query1.finance.yahoo.com", "remaining_sec": 44.2}]
    # ~~["query1.finance.yahoo.com"]~~ → 2026-10-13 FRED 三鍵接上，FRED 主機一併列入（狀態更新，不是漏刪）
    assert seen["hosts"] == ["query1.finance.yahoo.com", "api.stlouisfed.org"]
    assert status.host_of("https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX") == \
        "query1.finance.yahoo.com"


def test_冷卻狀態_L1出口只讀不改(monkeypatch):
    import infra.source_backoff as sb
    import repositories.v2_source_status as status

    sb.reset_all()
    try:
        sb.record_failure("query1.finance.yahoo.com", "rate_limited")
        sb.record_failure("other.example.test", "rate_limited")
        got = status.cooling_sources(["query1.finance.yahoo.com"])
        assert [g["source"] for g in got] == ["query1.finance.yahoo.com"]
        assert got[0]["remaining_sec"] > 0
        assert len(sb.get_backoff_state()) == 2  # 讀完狀態還在
    finally:
        sb.reset_all()


def test_指標對照_Q1美國聯邦基金利率_Q2台灣國發會():
    spec = mi.INDICATOR_SPECS
    assert spec["policy_rate_pct"]["source"] == ("FRED", "FEDFUNDS")
    assert spec["leading_index"]["source"] == ("FinMind:TaiwanBusinessIndicator", "leading")
    assert spec["coincident_index"]["source"] == ("FinMind:TaiwanBusinessIndicator", "coincident")
    assert spec["credit_spread_pct"]["source"] == ("FRED", "BAMLH0A0HYM2")
    assert spec["term_spread_pct"]["source"] == ("FRED", "T10Y2Y")
    assert spec["vol_index"]["source"] == ("Yahoo", "^VIX")
    assert spec["fx_twd_per_usd"]["source"] == ("Yahoo", "USDTWD=X")
    assert set(spec) == {"vol_index", "credit_spread_pct", "leading_index", "coincident_index",
                         "policy_rate_pct", "fx_twd_per_usd", "term_spread_pct"}
    for key, s in spec.items():
        if s["phase1"] != "write":
            assert s["pending_reason"], key


def test_指標對照與ui_v2假資料的鍵集合相同():
    """鍵名以 mkt fixtures 的六鍵＋第七鍵為準（49 §2.1）；L2 不得 import ui_v2，所以在測試裡比。"""
    from ui_v2_fixtures import mkt as fixtures
    assert set(mi.INDICATOR_SPECS) == set(fixtures.SIX_KEYS) | {fixtures.EXTRA_KEY}


# ═══════════════════════ Q12 接縫 ═══════════════════════


def test_落地接縫_預設不寫_傳入時收到同一份結果(monkeypatch, no_other_l1):
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(_ok_table()))
    got = []
    out = mi.build_market_indicator_table(sink=got.append)
    assert set(out) == {"rows", "errors", "pending", "skipped", "fetched"}
    assert got == [out]
    assert mi.build_market_indicator_table()["rows"] == out["rows"]


def test_落地接縫拋錯_不吞(monkeypatch, no_other_l1):
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", _stub_yf(_ok_table()))

    def sink(_table):
        raise RuntimeError("寫入失敗")

    with pytest.raises(RuntimeError):
        mi.build_market_indicator_table(sink=sink)


# ═══════════════════════ 層級：v2_tables 只准往下 import ═══════════════════════


# L2→L2 的逐檔、逐名放行（fail-closed）。
# 2026-10-13：客戶裁示 4「B 線復用既有多來源淨值鏈」（`services.moneydj_fetcher.auto_fetch_moneydj`）；
# L2→L2 符合 `CLAUDE.md` §8.2；**只開這一個檔、這一個名字**（總管同日技術裁定第 1 條）。
# 理由：A 鏈判「complete」要 L2 `calc_metrics` 算出的指標，只用 L1 重寫頁型迴圈與停止條件會與 A 鏈不同。
# ⚠️ 這個名字會把 `services.fund_service` → `services.nav_history_gs`（gspread，`GSPREAD_DEBT` 已登記）
#    帶進 B 線的呼叫鏈；登記 ≠ 核准，本批不處理那筆債。
# → 2026-10-28 DG-2 Stage-1（客戶裁示 `DEC-2026-10-28-05`：C+ resolver 先 Shadow Mode、feature flag 預設關；
#   總管派工規格指定「單一 vNext identity 入口一個 gated hook」）：加開 `fund_keys.py` → `services.fund_identity_shadow`
#   這一個名字。該 import 只在 `shared.fund_identity.DG2_SHADOW_ENABLED` 為真時於函式內執行（預設不執行），
#   hook 只寫 log、不改回傳值（`tests/test_fund_identity_dg2.py` 的 flag-off／flag-on 測試釘住）。
_L2_TO_L2_ALLOWED = {"nav_dividend.py": ("services.moneydj_fetcher",),
                     "fund_keys.py": ("services.fund_identity_shadow",)}

# 逐檔額外放行（2026-10-13 標的探索稽核 L 回修；總管技術裁定：選股池讀取要「只快取成功、失敗冷卻」，
# 放在 L2 `exp_universe.py`）：
# - `infra.cache`：`register_cache`（全域刷新清得掉這份快取）；`infra.gspread_retry`：與 L1 選股池讀取同一把冷卻鑰匙。
#   兩者都在 `tests/test_services_purity_contract.py::ALLOWED_IMPORTS` 的 infra 子模組清單上（不開整個 infra）。
# - `time`（monotonic 時鐘算 TTL）、`threading`（鎖住模組層快取 dict）：純標準庫、無 I/O。
# ~~只開這一個檔、這幾個名字；開了卻沒人用也紅。~~
# → 2026-10-14 C2（有意識的更正，不是漏刪；決策者：AI 總管）：照 `exp_universe.py` 先例加開 `exp_nav.py`
#   （exp 淨值逐檔記憶，`49` 第 8 節 (t)）：`infra.cache`（`register_cache`）、`time`（monotonic 時鐘）、
#   `threading`（鎖住模組層記憶 dict）、`copy`（存入與交出都用深拷貝，下游就地改寫碰不到記憶裡那一份）。
#   `copy` 是純標準庫、無 I/O，且在 `tests/test_services_purity_contract.py::ALLOWED_IMPORTS` 上。
# 只開這兩個檔、這幾個名字；開了卻沒人用也紅。
# → 2026-10-26 新 B UI Batch 3b（總管裁定，照 `exp_universe.py`／`exp_nav.py` 先例；決策者：AI 總管）：
#   加開 `personal_session.py`，只准 `infra.personal_oauth` 這一個名字。理由：它是 Personal OAuth 的 session 橋接層，
#   token 的 HTTP（換 token／續期／revoke／userinfo）由 `infra.personal_oauth` 負責，L2 本身不 import requests；
#   Drive／Sheets 唯讀讀取走 L1 `repositories.personal_drive_repository`（`repositories` 本來就在 allowed_top）。
#   不開整個 infra、不給其他檔；開了卻沒人用也紅。
_EXTRA_ALLOWED = {"exp_universe.py": ("infra.cache", "infra.gspread_retry", "time", "threading"),
                  "exp_nav.py": ("infra.cache", "time", "threading", "copy"),
                  "personal_session.py": ("infra.personal_oauth",),
                  # 2026-10-28 DG-2 Stage-1 獨立稽核 SHOULD a：`fund_keys.py` 的 shadow hook 失敗只記 log（純標準庫、無 I/O）。
                  "fund_keys.py": ("logging",)}


def _is_v2_tables(name: str) -> bool:
    """本目錄的模組名：恰為 `services.v2_tables`，或以 `services.v2_tables.` 開頭。
    ~~`name.startswith("services.v2_tables")`~~ → 2026-10-13 稽核 6 N4（有意識的更正，不是漏刪）：
    舊寫法會放行 `services.v2_tables_evil` 這種同前綴的別的模組。"""
    return name == "services.v2_tables" or name.startswith("services.v2_tables.")


def test_v2_tables模組名判定_不放行同前綴的別的模組():
    assert _is_v2_tables("services.v2_tables") and _is_v2_tables("services.v2_tables.contract")
    assert not _is_v2_tables("services.v2_tables_evil") and not _is_v2_tables("services.v2_tablesx.a")


def test_v2_tables只import標準庫與L0_L1():
    import ast

    l2_seen = set()
    extra_seen = set()

    # 2026-10-13 +`zoneinfo`（標準庫）：觀測日改以來源自報的交易所時區取日（客戶裁示），
    # 認不認得該時區要以 zoneinfo 判定（`market_indicator.exchange_zone`）；檔頭的白名單本來就是「標準庫」。
    allowed_top = {"__future__", "datetime", "json", "math", "typing", "zoneinfo", "pandas",
                   "repositories", "shared", "services"}
    files = sorted((_ROOT / "services" / "v2_tables").glob("*.py"))
    assert len(files) >= 3, files
    seen = 0
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0, (path.name, "相對 import 不在 L2 白名單")
                names = [node.module]
            for name in names:
                seen += 1
                top = name.split(".")[0]
                if name in _EXTRA_ALLOWED.get(path.name, ()):
                    extra_seen.add((path.name, name))
                    continue
                assert top in allowed_top, (path.name, name)
                if top == "services" and not _is_v2_tables(name):
                    assert name in _L2_TO_L2_ALLOWED.get(path.name, ()), (path.name, name)
                    l2_seen.add((path.name, name))
                assert not name.startswith("ui"), (path.name, name)
    assert seen >= 5
    # 放行清單恰好是這一組：多開一個檔或一個名字就紅；開了卻沒人用也紅（不留沒人用的口子）。
    assert {(f, n) for f, names in _L2_TO_L2_ALLOWED.items() for n in names} == {
        ("nav_dividend.py", "services.moneydj_fetcher"), ("fund_keys.py", "services.fund_identity_shadow")}
    assert l2_seen == {("nav_dividend.py", "services.moneydj_fetcher"),
                       ("fund_keys.py", "services.fund_identity_shadow")}, l2_seen
    # 放行清單恰好是這一組（字面值自我釘死，比照 `_L2_TO_L2_ALLOWED`）：多開一個檔或一個名字就紅。
    assert {(f, n) for f, names in _EXTRA_ALLOWED.items() for n in names} == {
        ("exp_universe.py", "infra.cache"), ("exp_universe.py", "infra.gspread_retry"),
        ("exp_universe.py", "time"), ("exp_universe.py", "threading"),
        ("exp_nav.py", "infra.cache"), ("exp_nav.py", "time"), ("exp_nav.py", "threading"), ("exp_nav.py", "copy"),
        ("personal_session.py", "infra.personal_oauth"), ("fund_keys.py", "logging")}
    assert extra_seen == {(f, n) for f, names in _EXTRA_ALLOWED.items() for n in names}, extra_seen

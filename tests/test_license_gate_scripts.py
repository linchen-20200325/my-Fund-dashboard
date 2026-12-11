"""公開路徑落地閘（G1 §3／§4）：update_macro_history／fetch_nav_cache 寫檔前讀 source_license.json（fail-closed）。

不打網路、不寫 repo 內檔案（CACHE_DIR 指向 tmp）。突變：拔閘 → 紅。
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pandas as pd

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "scripts"))

from shared import license_units as LU  # noqa: E402


def _reg(entries, allowed=("open_attrib", "own_content")):
    return {"public_allowed_classes": list(allowed),
            "entry_required_for_allowed": ["basis", "review_by"],
            "entry_required_for_open_attrib": ["attribution_text", "required_in"],
            "entries": entries}


_OPEN = {"class": "own_content", "basis": "t", "review_by": "2999-01-01", "columns_allowed": ["date", "close"]}


# ── 單位對應表 ────────────────────────────────────────────────
def test_unit_mapping_single_source():
    assert LU.macro_units("vix_history") == ["global_index:VIX"]
    assert LU.macro_units("fred_indicators", ["DGS10", "PPIACO"]) == ["fred_macro:DGS10", "fred_macro:PPIACO"]
    assert LU.macro_units("zzz")[0].startswith("unknown_dataset:")
    assert LU.nav_unit("moneydj") == LU.nav_unit("moneydj_30d") == "moneydj:nav"
    assert LU.nav_unit("cache_only").startswith("unlisted_source:")
    assert LU.nav_unit("").startswith("unlisted_source:")


def test_real_registry_blocks_all_current_sources():
    v = LU.check_units(LU.macro_units("vix_history") + LU.macro_units("fred_indicators", ["DGS10", "BAMLH0A0HYM2", "PPIACO"]))
    assert not any(ok for ok, _ in v.values())          # tos_restricted／third_party_licensed／未登記皆擋
    n = LU.check_units(sorted(set(LU.NAV_SOURCE_UNITS.values())))
    assert not any(ok for ok, _ in n.values())


def test_registry_failure_is_fail_loud(monkeypatch):
    import pytest
    monkeypatch.setattr(LU, "load_registry", lambda *a, **k: (_ for _ in ()).throw(ValueError("壞")))
    with pytest.raises(ValueError):
        LU.check_units(["global_index:VIX"])


# ── update_macro_history ─────────────────────────────────────
def test_macro_restricted_dataset_not_fetched_not_written(monkeypatch, tmp_path):
    import scripts.update_macro_history as umh
    umh.CACHE_DIR = tmp_path
    calls = {"n": 0}

    def _fetch(s, e, k=""):
        calls["n"] += 1
        return pd.DataFrame({"date": [dt.date.today()], "close": [1.0]})
    monkeypatch.setitem(umh.FETCHERS, "vix_history", (_fetch, False, ["date"]))
    meta = umh.update_one("vix_history", dt.date.today(), False, 15, "")
    assert calls["n"] == 0 and not list(tmp_path.glob("*.parquet"))
    assert "global_index:VIX" in meta["skipped_by_license"]


def test_macro_registered_open_dataset_written(monkeypatch, tmp_path):
    import scripts.update_macro_history as umh
    umh.CACHE_DIR = tmp_path
    reg = _reg([dict(_OPEN, unit="global_index:VIX")])
    monkeypatch.setattr(umh._LC, "load_registry", lambda *a, **k: reg)
    monkeypatch.setitem(umh.FETCHERS, "vix_history",
                        (lambda s, e, k="": pd.DataFrame({"date": [dt.date.today()], "close": [1.0]}), False, ["date"]))
    meta = umh.update_one("vix_history", dt.date.today(), False, 15, "")
    assert (tmp_path / "vix_history.parquet").exists() and meta["row_count"] == 1


def test_macro_fred_only_registered_series_fetched(monkeypatch, tmp_path):
    import scripts.update_macro_history as umh
    umh.CACHE_DIR = tmp_path
    reg = _reg([dict(_OPEN, unit="fred_macro:DGS10")])
    monkeypatch.setattr(umh._LC, "load_registry", lambda *a, **k: reg)
    seen = {}

    def _fred(start, end, key, series_ids=None):
        seen["ids"] = tuple(series_ids)
        return pd.DataFrame({"date": [dt.date.today()], "series_id": ["DGS10"], "value": [4.0]})
    monkeypatch.setitem(umh.FETCHERS, "fred_indicators", (_fred, True, ["date", "series_id"]))
    meta = umh.update_one("fred_indicators", dt.date.today(), False, 15, "k")
    assert seen["ids"] == ("DGS10",)
    assert "fred_macro:BAMLH0A0HYM2" in meta["skipped_by_license"] and "fred_macro:DGS10" not in meta["skipped_by_license"]


# ── fetch_nav_cache ──────────────────────────────────────────
def test_nav_save_cache_blocks_restricted_and_unlisted(monkeypatch, tmp_path, capsys):
    import fetch_nav_cache as F
    monkeypatch.setattr(F, "CACHE_DIR", tmp_path)
    for src in ("moneydj", "moneydj_30d", "tdcc", "cache_only", ""):
        assert F.save_cache("XXX1", [{"date": "2026-01-01", "nav": 1.0}], src) is False
    assert not list(tmp_path.glob("*.json"))
    assert "權利閘 fail-closed" in capsys.readouterr().out


def test_nav_save_cache_existing_file_untouched(monkeypatch, tmp_path):
    import fetch_nav_cache as F
    monkeypatch.setattr(F, "CACHE_DIR", tmp_path)
    (tmp_path / "XXX1.json").write_text("舊內容\n", encoding="utf-8")
    F.save_cache("XXX1", [{"date": "2026-01-01", "nav": 1.0}], "moneydj")
    assert (tmp_path / "XXX1.json").read_text(encoding="utf-8") == "舊內容\n"


def test_nav_save_cache_registered_source_written(monkeypatch, tmp_path):
    import fetch_nav_cache as F
    from shared import license_units as _LC
    monkeypatch.setattr(F, "CACHE_DIR", tmp_path)
    reg = _reg([dict(_OPEN, unit="moneydj:nav")])
    monkeypatch.setattr(_LC, "load_registry", lambda *a, **k: reg)
    assert F.save_cache("XXX1", [{"date": "2026-01-01", "nav": 1.0}], "moneydj") is True
    assert (tmp_path / "XXX1.json").exists()


def test_nav_main_exits_before_any_fetch_when_all_sources_blocked(monkeypatch):
    import fetch_nav_cache as F

    def _boom(*a, **k):
        raise AssertionError("受限來源不得取數")
    for name in ("fetch_tdcc_all", "fetch_tdcc_basic", "_discover_fund_codes"):
        monkeypatch.setattr(F, name, _boom)
    assert F.main() == 0


def test_mutant_gate_removed_would_write(monkeypatch, tmp_path):
    """負控：若閘被拿掉（_license_ok 恆 True）→ 受限來源會寫檔（證明上面測試真的在擋）。"""
    import fetch_nav_cache as F
    monkeypatch.setattr(F, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(F, "_license_ok", lambda s: (True, "mutant"))
    assert F.save_cache("XXX1", [{"date": "2026-01-01", "nav": 1.0}], "moneydj") is True


# ── #1551 退修 O1 F-1：逐來源判定、被擋來源不呼叫 fetcher、合併含受限列整檔不寫 ─────────────
def _nav_main_env(monkeypatch, tmp_path, reg, calls, existing=None):
    import fetch_nav_cache as F
    from shared import license_units as _LC
    monkeypatch.setattr(F, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(_LC, "load_registry", lambda *a, **k: reg)
    monkeypatch.setattr(F.time, "sleep", lambda *_a, **_k: None)
    monkeypatch.setattr(F, "_discover_fund_codes", lambda: ["XXX1"])
    monkeypatch.setattr(F, "is_domestic_code", lambda c: False)
    monkeypatch.setattr(F, "_emit_coverage_alert", lambda s: None)
    monkeypatch.setattr(F, "MORNINGSTAR_SECID_MAP", {"XXX1": "secid"})
    rows = [{"date": f"2026-01-{d:02d}", "nav": 10.0 + d} for d in range(1, 6)]

    def _mk(name, ret):
        def f(*a, **k):
            calls.append(name)
            return ret
        return f
    monkeypatch.setattr(F, "fetch_tdcc_all", _mk("tdcc_all", {}))
    monkeypatch.setattr(F, "fetch_tdcc_basic", _mk("tdcc_basic", {}))
    monkeypatch.setattr(F, "fetch_cnyes_history", _mk("cnyes", rows))
    monkeypatch.setattr(F, "fetch_moneydj_history", _mk("moneydj", rows))
    monkeypatch.setattr(F, "fetch_moneydj_30day", _mk("moneydj_30d", rows))
    monkeypatch.setattr(F, "fetch_yahoo_finance_history", _mk("yahoo_finance", rows))
    monkeypatch.setattr(F, "fetch_allianzgi_history", _mk("allianzgi", rows))
    monkeypatch.setattr(F, "fetch_bank_platform_history", _mk("bank_platform", rows))
    if existing is not None:
        (tmp_path / "XXX1.json").write_text(existing, encoding="utf-8")
    return F


def test_nav_blocked_sources_never_fetched_allowed_source_written(monkeypatch, tmp_path):
    reg = _reg([dict(_OPEN, unit="cnyes:nav")])          # 只放行 cnyes
    calls: list = []
    F = _nav_main_env(monkeypatch, tmp_path, reg, calls)
    F.main()
    assert calls == ["cnyes"]                            # tdcc／moneydj／yahoo… 全未被呼叫
    import json
    d = json.loads((tmp_path / "XXX1.json").read_text(encoding="utf-8"))
    assert d["source"] == "cnyes" and d["count"] == 5


def test_nav_existing_cache_from_blocked_source_not_relabelled(monkeypatch, tmp_path):
    """既有快取標示來源 moneydj（被擋）→ 合併 cnyes 新列後也不得以 cnyes 名義整檔寫出（防洗標）。"""
    import json
    reg = _reg([dict(_OPEN, unit="cnyes:nav")])
    old = json.dumps({"code": "XXX1", "source": "moneydj", "history": [{"date": "2025-12-01", "nav": 9.0}]}) + "\n"
    calls: list = []
    F = _nav_main_env(monkeypatch, tmp_path, reg, calls, existing=old)
    F.main()
    assert (tmp_path / "XXX1.json").read_text(encoding="utf-8") == old     # 整檔不動


def test_nav_save_cache_multi_source_any_blocked_refuses(monkeypatch, tmp_path):
    import fetch_nav_cache as F
    from shared import license_units as _LC
    reg = _reg([dict(_OPEN, unit="cnyes:nav")])
    monkeypatch.setattr(F, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(_LC, "load_registry", lambda *a, **k: reg)
    h = [{"date": "2026-01-01", "nav": 1.0}]
    assert F.save_cache("XXX1", h, "cnyes", sources=["cnyes", "moneydj"]) is False
    assert F.save_cache("XXX1", h, "cnyes", sources=["cnyes"]) is True


# ── O1 F-2：全擋時不把 row_count:0／last_updated:None 寫進 metadata.json ───────────────────
def test_macro_all_blocked_metadata_preserves_previous(monkeypatch, tmp_path):
    import json
    import scripts.update_macro_history as umh
    umh.CACHE_DIR = tmp_path
    umh.META_PATH = tmp_path / "metadata.json"
    umh.META_PATH.write_text(json.dumps({"datasets": {"vix_history": {
        "name": "vix_history", "last_updated": "2026-12-01", "row_count": 999, "last_error": None}}}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", "--only", "vix_history"])
    umh.main()
    m = json.loads(umh.META_PATH.read_text(encoding="utf-8"))["datasets"]["vix_history"]
    assert m["last_updated"] == "2026-12-01" and m["row_count"] == 999
    assert m["metadata_source"] == "preserved_from_previous" and "global_index:VIX" in m["skipped_by_license"]


def test_macro_all_blocked_no_previous_marks_unknown_not_zero(monkeypatch, tmp_path):
    import json
    import scripts.update_macro_history as umh
    umh.CACHE_DIR = tmp_path
    umh.META_PATH = tmp_path / "metadata.json"
    monkeypatch.setattr(sys, "argv", ["x", "--only", "vix_history"])
    umh.main()
    m = json.loads(umh.META_PATH.read_text(encoding="utf-8"))["datasets"]["vix_history"]
    assert m["last_updated"] == "unknown" and m["row_count"] == "unknown"
    assert m["row_count"] != 0 and m["last_updated"] is not None


# ── #1551 退修第 2 次：O1 F-3（本次錯誤不得被前版蓋掉）＋逐來源參數化 ─────────────────────
def test_macro_partial_allowed_fetch_error_not_overwritten_by_previous(monkeypatch, tmp_path):
    """FRED 部分放行、本次抓取失敗 → last_error 保留本次錯誤，err_count 不得歸 0；前版 metadata 不介入。"""
    import json
    import scripts.update_macro_history as umh
    umh.CACHE_DIR = tmp_path
    umh.META_PATH = tmp_path / "metadata.json"
    umh.META_PATH.write_text(json.dumps({"datasets": {"fred_indicators": {
        "name": "fred_indicators", "last_updated": "2026-12-01", "row_count": 5, "last_error": None}}}), encoding="utf-8")
    reg = _reg([dict(_OPEN, unit="fred_macro:DGS10")])
    monkeypatch.setattr(umh._LC, "load_registry", lambda *a, **k: reg)

    def _boom(start, end, key, series_ids=None):
        raise RuntimeError("fred down")
    monkeypatch.setitem(umh.FETCHERS, "fred_indicators", (_boom, True, ["date", "series_id"]))
    monkeypatch.setenv("FRED_API_KEY", "k")
    monkeypatch.setattr(sys, "argv", ["x", "--only", "fred_indicators"])
    umh.main()
    m = json.loads(umh.META_PATH.read_text(encoding="utf-8"))["datasets"]["fred_indicators"]
    assert m["last_error"] and "fred down" in m["last_error"]       # 本次錯誤保留
    assert "metadata_source" not in m                              # 部分放行不走保留前版分支


def test_macro_all_blocked_last_error_not_taken_from_previous(monkeypatch, tmp_path):
    import json
    import scripts.update_macro_history as umh
    umh.CACHE_DIR = tmp_path
    umh.META_PATH = tmp_path / "metadata.json"
    umh.META_PATH.write_text(json.dumps({"datasets": {"vix_history": {
        "name": "vix_history", "last_updated": "2026-12-01", "row_count": 9, "last_error": "舊錯誤"}}}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", "--only", "vix_history"])
    umh.main()
    m = json.loads(umh.META_PATH.read_text(encoding="utf-8"))["datasets"]["vix_history"]
    assert m["last_updated"] == "2026-12-01" and m["row_count"] == 9
    assert m["last_error"] is None                                  # 本次沒有錯誤，不沿用前版舊錯誤


import pytest  # noqa: E402

_FETCH_NAMES = {   # 來源鍵 → 對應 fetcher 呼叫名（_nav_all_env 記錄用）
    "tdcc": {"tdcc_all", "tdcc_basic"}, "cnyes": {"cnyes"}, "allianzgi": {"allianzgi"},
    "yahoo_finance": {"yahoo_finance"}, "moneydj": {"moneydj"}, "moneydj_30d": {"moneydj_30d"},
    "bank_platform": {"bank_platform"}, "sitca": {"sitca"},
}
# 封鎖某來源單位時，哪些 fetcher 必須不被呼叫（moneydj 與 moneydj_30d 同單位 moneydj:nav；bank_platform 內部走 MoneyDJ）
_BLOCK_EXPECT = {s: set(n) for s, n in _FETCH_NAMES.items()}
_BLOCK_EXPECT["moneydj"] = _FETCH_NAMES["moneydj"] | _FETCH_NAMES["moneydj_30d"] | _FETCH_NAMES["bank_platform"]
_BLOCK_EXPECT["moneydj_30d"] = _BLOCK_EXPECT["moneydj"]


def _nav_all_env(monkeypatch, tmp_path, reg, calls):
    """兩檔：X1 境外（走 tdcc／cnyes／allianzgi／yahoo／moneydj／bank_platform／30d）、D1 境內（allianzgi 失敗 → sitca）。"""
    import fetch_nav_cache as F
    from shared import license_units as _LC
    monkeypatch.setattr(F, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(_LC, "load_registry", lambda *a, **k: reg)
    monkeypatch.setattr(F.time, "sleep", lambda *_a, **_k: None)
    monkeypatch.setattr(F, "_discover_fund_codes", lambda: ["XXX1", "DDD1"])
    monkeypatch.setattr(F, "is_domestic_code", lambda c: c == "DDD1")
    monkeypatch.setattr(F, "_emit_coverage_alert", lambda s: None)
    monkeypatch.setattr(F, "MORNINGSTAR_SECID_MAP", {"XXX1": "secid"})
    monkeypatch.setattr(F, "_ALLIANZ_OFFSHORE_CODES", {"XXX1"})
    monkeypatch.setattr(F, "BANK_PLATFORM_CODES", {"XXX1": []})

    def _mk(name):
        def f(*a, **k):
            calls.append(name)
            return {} if name.startswith("tdcc") else []
        return f
    for attr, name in (("fetch_tdcc_all", "tdcc_all"), ("fetch_tdcc_basic", "tdcc_basic"),
                       ("fetch_cnyes_history", "cnyes"), ("fetch_moneydj_history", "moneydj"),
                       ("fetch_moneydj_30day", "moneydj_30d"), ("fetch_yahoo_finance_history", "yahoo_finance"),
                       ("fetch_allianzgi_history", "allianzgi"), ("fetch_bank_platform_history", "bank_platform"),
                       ("fetch_sitca_history", "sitca")):
        monkeypatch.setattr(F, attr, _mk(name))
    return F


def _reg_all_except(blocked: set):
    from shared import license_units as LU
    units = sorted(set(LU.NAV_SOURCE_UNITS.values()))
    blocked_units = {LU.NAV_SOURCE_UNITS[s] for s in blocked}
    return _reg([dict(_OPEN, unit=u) for u in units if u not in blocked_units])


def test_nav_all_allowed_every_fetcher_reachable(monkeypatch, tmp_path):
    """正向對照：全放行時每個 fetcher 都會被呼叫（確認下面逐來源測試的「不呼叫」不是因為路徑到不了）。"""
    calls: list = []
    F = _nav_all_env(monkeypatch, tmp_path, _reg_all_except(set()), calls)
    F.main()
    assert set(calls) == set().union(*_FETCH_NAMES.values())


@pytest.mark.parametrize("src", sorted(_FETCH_NAMES))
def test_nav_each_source_gate_blocks_only_its_fetchers(monkeypatch, tmp_path, src):
    """每個來源單獨被擋：其 fetcher 不得被呼叫，其餘照常被呼叫。拿掉任一來源閘 → 對應參數化案例轉紅。"""
    calls: list = []
    F = _nav_all_env(monkeypatch, tmp_path, _reg_all_except({src}), calls)
    F.main()
    blocked_names = _BLOCK_EXPECT[src]
    assert not (set(calls) & blocked_names), (src, sorted(set(calls) & blocked_names))
    expected_called = set().union(*_FETCH_NAMES.values()) - blocked_names
    if src == "allianzgi":
        expected_called -= {"sitca"}   # 境內路徑的 sitca 只在 allianzgi 無資料時才被呼叫；allianzgi 被擋＝路徑不進入
    assert expected_called <= set(calls), (src, sorted(expected_called - set(calls)))


def test_nav_bank_platform_needs_moneydj_too(monkeypatch, tmp_path):
    """bank_platform 單位放行、moneydj 被擋 → bank_platform fetcher 仍不得呼叫（其內部走 MoneyDJ）。"""
    calls: list = []
    F = _nav_all_env(monkeypatch, tmp_path, _reg_all_except({"moneydj"}), calls)
    F.main()
    assert "bank_platform" not in calls and "moneydj" not in calls and "moneydj_30d" not in calls

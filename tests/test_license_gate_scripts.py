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
        assert F.save_cache("X1", [{"date": "2026-01-01", "nav": 1.0}], src) is False
    assert not list(tmp_path.glob("*.json"))
    assert "權利閘 fail-closed" in capsys.readouterr().out


def test_nav_save_cache_existing_file_untouched(monkeypatch, tmp_path):
    import fetch_nav_cache as F
    monkeypatch.setattr(F, "CACHE_DIR", tmp_path)
    (tmp_path / "X1.json").write_text("舊內容\n", encoding="utf-8")
    F.save_cache("X1", [{"date": "2026-01-01", "nav": 1.0}], "moneydj")
    assert (tmp_path / "X1.json").read_text(encoding="utf-8") == "舊內容\n"


def test_nav_save_cache_registered_source_written(monkeypatch, tmp_path):
    import fetch_nav_cache as F
    from shared import license_units as _LC
    monkeypatch.setattr(F, "CACHE_DIR", tmp_path)
    reg = _reg([dict(_OPEN, unit="moneydj:nav")])
    monkeypatch.setattr(_LC, "load_registry", lambda *a, **k: reg)
    assert F.save_cache("X1", [{"date": "2026-01-01", "nav": 1.0}], "moneydj") is True
    assert (tmp_path / "X1.json").exists()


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
    assert F.save_cache("X1", [{"date": "2026-01-01", "nav": 1.0}], "moneydj") is True

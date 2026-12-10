"""受限／NV 來源的可逆 fail-closed 隔離（GPT c7553554243）：預設 on，各入口不擷取／不更新／不保存／不作依賴運算。

驗：入口不出門（fetch_url／fetcher 被呼叫即炸）、缺值明示（原因碼）、缺≠0（空形狀，不填補）、
不誤傷未受限來源、回滾開關 off 可還原舊行為（亦即各隔離的 mutant）、登記簿涵蓋腳本宣告的全部受限序列。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.isolation_default          # 不套用 conftest 的 off（驗預設 on）

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "scripts"))

from shared import restricted_sources as RS  # noqa: E402


def _boom(*a, **k):
    raise AssertionError("隔離未生效：不得出門／不得讀寫受限存量")


# ── 開關本身 ────────────────────────────────────────────────────────────────
def test_default_on_and_only_explicit_off_disables(monkeypatch):
    monkeypatch.delenv(RS.ENV_SWITCH, raising=False)
    assert RS.isolation_on()
    for v in ("on", "1", "true", "", "garbage"):
        monkeypatch.setenv(RS.ENV_SWITCH, v)
        assert RS.isolation_on(), v                 # 只有明確 off 才解除（防誤設成放行）
    monkeypatch.setenv(RS.ENV_SWITCH, " OFF ")
    assert not RS.isolation_on()


def test_registry_covers_every_series_declared_by_update_script():
    """腳本宣告的每條 FRED 序列與 Yahoo ticker 皆在隔離集合內（新增序列未登記＝紅）。"""
    import update_macro_history as U
    assert set(U.FRED_SERIES_IDS) <= set(RS.restricted_fred_series())
    assert {"^GSPC", "^VIX", "^TWII"} <= set(RS.restricted_yahoo_tickers())


# ── FRED ──────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("sid", ["DGS10", "BAMLH0A0HYM2", "PPIACO", "dgs2", "T10Y2Y", "FEDFUNDS"])
def test_fetch_fred_restricted_series_is_isolated(monkeypatch, sid):
    import repositories.macro.fred as F
    monkeypatch.setattr(F, "fetch_url", _boom)
    F.fetch_fred.cache_clear()
    df = F.fetch_fred(sid, "KEY", 10)
    assert df.empty and any(RS.REASON in str(v) for v in df.attrs.values())   # 原因碼可機讀；缺≠0（空，非 0）


def test_fetch_fred_unregistered_series_also_isolated_host_level(monkeypatch):
    """O 殘留：liquidity_engine 等未登記序列也不得出門（FRED 主機層整體隔離，G c7551814231）。"""
    import repositories.macro.fred as F
    calls = []
    monkeypatch.setattr(F, "fetch_url", lambda *a, **k: calls.append(1))
    F.fetch_fred.cache_clear()
    df = F.fetch_fred("T10Y2Y", "KEY", 10)
    assert calls == [] and df.empty


def test_mutant_switch_off_restores_fred_fetch(monkeypatch):
    import repositories.macro.fred as F
    calls = []
    monkeypatch.setenv(RS.ENV_SWITCH, "off")
    monkeypatch.setattr(F, "fetch_url", lambda *a, **k: calls.append(1))
    F.fetch_fred.cache_clear()
    F.fetch_fred("DGS10", "KEY", 10)
    assert calls                                        # 回滾可逆；亦證明上方測試對「拔隔離」會紅


def test_fred_release_date_and_vintages_isolated(monkeypatch):
    import repositories.macro.fred as F
    import repositories.macro.fred_vintage as V
    monkeypatch.setattr(F, "fetch_url", _boom)
    monkeypatch.setattr(V, "fetch_url", _boom)
    monkeypatch.setattr(F, "_fred_release_cache_load", _boom)      # 連本地 release cache 都不讀
    assert F.fred_get_next_release_date("CPIAUCSL", "KEY") is None
    V.fetch_fred_vintages.cache_clear()
    out = V.fetch_fred_vintages("CPIAUCSL", "KEY", "2020-01-01")
    assert out.empty and any(RS.REASON in str(v) for v in out.attrs.values())


# ── Yahoo ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("t", ["^VIX", "^GSPC", "^TWII", "%5EVIX"])
def test_fetch_yf_close_restricted_tickers_isolated(monkeypatch, t):
    import repositories.macro.yf as Y
    monkeypatch.setattr(Y, "fetch_url", _boom)
    Y.fetch_yf_close.cache_clear()
    s = Y.fetch_yf_close(t, "1y")
    assert s.empty and any(RS.REASON in str(v) for v in s.attrs.values())


def test_fetch_yf_close_other_ticker_isolated_host_level_and_mutant_off(monkeypatch):
    import repositories.macro.yf as Y
    calls = []
    monkeypatch.setattr(Y, "fetch_url", lambda *a, **k: calls.append(1))
    Y.fetch_yf_close.cache_clear()
    Y.fetch_yf_close("HG=F", "1y")                     # Yahoo 主機層整體隔離（含 USDTWD=X／個股）
    assert calls == []
    monkeypatch.setenv(RS.ENV_SWITCH, "off")
    Y.fetch_yf_close.cache_clear()
    Y.fetch_yf_close("^VIX", "1y")                     # mutant：開關 off → 出門
    assert len(calls) == 1


# ── update_macro_history（寫 parquet）──────────────────────────────────────
def test_update_macro_history_writes_nothing_when_isolated(monkeypatch, tmp_path):
    import update_macro_history as U
    meta_sentinel = tmp_path / "metadata.json"
    meta_sentinel.write_text("SENTINEL", encoding="utf-8")
    monkeypatch.setattr(U, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(U, "META_PATH", meta_sentinel)
    monkeypatch.setattr(U, "_write_parquet", _boom)
    monkeypatch.setattr(U, "FETCHERS", {k: (_boom, v[1], v[2]) for k, v in U.FETCHERS.items()})
    monkeypatch.setattr(sys, "argv", ["update_macro_history.py"])
    assert U.main() == 0
    assert meta_sentinel.read_text(encoding="utf-8") == "SENTINEL"      # 不覆蓋既有 metadata
    m = U.update_one("vix_history", pd.Timestamp("2026-12-09").date(), False, 1, "")
    assert m["last_error"] == RS.REASON


def test_update_macro_history_off_still_blocked_by_license_gate(monkeypatch, tmp_path):
    """合併 main 後：main 的權利閘（fail-closed）獨立於隔離開關；env off 不得重開取數（不以 env off 作權利例外，DEC-2026-12-09-03）。"""
    import update_macro_history as U
    monkeypatch.setenv(RS.ENV_SWITCH, "off")
    monkeypatch.setattr(U, "CACHE_DIR", tmp_path)
    called = []
    monkeypatch.setattr(U, "_load_existing", lambda n: None)
    monkeypatch.setitem(U.FETCHERS, "vix_history", (lambda *a, **k: called.append(1) or pd.DataFrame(), False, ["date"]))
    U.update_one("vix_history", pd.Timestamp("2026-12-09").date(), True, 1, "")
    assert not called


# ── 讀存檔（依賴運算輸入）─────────────────────────────────────────────────
def test_validation_loader_returns_missing_when_isolated_and_data_when_off(monkeypatch):
    from services.macro import validation as VAL
    assert VAL.load_indicators_from_parquet() == {}                  # 缺≠0：key 不存在，不是 0／空序列
    monkeypatch.setenv(RS.ENV_SWITCH, "off")
    assert VAL.load_indicators_from_parquet()                        # mutant：off → 讀得到（證明隔離才是原因）


def test_src_cache_files_isolated(monkeypatch):
    """隔離時完全不碰 cache/nav（連 exists 都不查）；off 時走舊路徑（會查）。"""
    from repositories.fund import sources as S
    orig = Path.exists

    def _spy(self):
        if "cache/nav" in self.as_posix():
            raise AssertionError("碰了 cache/nav")
        return orig(self)
    monkeypatch.setattr(Path, "exists", _spy)
    assert S._src_cache_files("TLZF9").empty                         # 隔離：不碰檔、缺≠0
    monkeypatch.setenv(RS.ENV_SWITCH, "off")
    with pytest.raises(AssertionError, match="碰了 cache/nav"):      # mutant：off → 走舊路徑
        S._src_cache_files("TLZF9")


def test_fetch_nav_cache_main_noop_when_isolated(monkeypatch):
    import fetch_nav_cache as N
    monkeypatch.setattr(N, "fetch_tdcc_all", _boom)
    monkeypatch.setattr(N, "save_cache", _boom)
    assert N.main() == 0


def test_backfill_and_incremental_update_isolated(monkeypatch):
    import services.moneydj_fetcher as MF
    import services.nav_history_store as NS
    monkeypatch.setattr(MF, "auto_fetch_moneydj", _boom)
    monkeypatch.setattr(NS, "_save_cache_series", _boom)
    res = NS.backfill_to_gs(["tlzf9", "ACDD01", "tlzf9"])
    assert [r["code"] for r in res["results"]] == ["TLZF9", "ACDD01"]
    assert res["n_ok"] == 0 and res["n_fail"] == 2 and res["gs_written"] == 0
    assert all(RS.REASON in r["error"] and r["fetched"] == 0 for r in res["results"])   # 缺≠0
    inc = NS.incremental_update("TLZF9")
    assert inc["fetched"] == 0 and inc["new_rows"] == 0 and any(RS.REASON in e for e in inc["errors"])


# ── 匯出（scope=local 舊預設不是合法豁免）────────────────────────────────────
def test_export_local_scope_is_also_isolated(tmp_path, monkeypatch):
    import export_fund_db as E
    db = tmp_path / "fund.db"
    res = E.export_all(db, live=False, scope="local")
    assert res["global_index"] == 0 and res["fred_macro"] == 0 and res["fund_universe"] == 0   # main 權利閘：fund_universe 亦 NV 排除
    monkeypatch.setattr(E, "write_us_market", _boom)
    monkeypatch.setattr(E, "write_fx", lambda conn, days=180: -1)      # fx 非本批隔離對象；環境無 streamlit，替身
    res2 = E.export_all(tmp_path / "b.db", live=True, scope="local")
    assert res2["us_market"] == -2
    monkeypatch.setenv(RS.ENV_SWITCH, "off")                          # env off 不得成為權利例外：本機匯出仍 fail-closed
    res3 = E.export_all(tmp_path / "c.db", live=False, scope="local")
    assert res3["global_index"] == 0 and res3["fred_macro"] == 0 and res3["fund_universe"] == 0


def test_user_csv_import_is_not_isolated():
    """使用者自行匯入的 CSV 不是受限來源，不得被隔離誤傷。"""
    import services.nav_history_store as NS
    out = NS.import_nav_csv("", b"date,nav\n2026-01-01,10\n")
    assert out["errors"] and all(RS.REASON not in e for e in out["errors"])      # 只因代號空而拒，非隔離


def test_calibrate_spx_loader_isolated(tmp_path, monkeypatch):
    """SPX 月線衍生自 Yahoo ^GSPC：隔離時不讀存量；off 開關復原（mutant）。"""
    import pandas as pd
    from scripts import calibrate_macro_score as cal
    pd.DataFrame({"date": pd.date_range("2020-01-31", periods=3, freq="ME"),
                  "close": [1.0, 2.0, 3.0]}).to_parquet(tmp_path / "spx_history.parquet")
    assert cal.load_spx_from_parquet(tmp_path).empty
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    assert not cal.load_spx_from_parquet(tmp_path).empty

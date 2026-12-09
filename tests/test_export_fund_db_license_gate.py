"""公開閘（fail-closed）：公開 fund.db 只含 `config/source_license.json` 登記為可公開的單位。

涵蓋：Yahoo 三 symbol／FRED 九序列／MoneyDJ 衍生不得公開；未登記＝排除；證據欄缺＝回落 unknown；
被排除項 Fail Loud（export_meta／metadata.json）；表結構相容（零列表仍在）；live 層不抓；
登記簿完整性（真 parquet 內每個 series／symbol 皆已明確登記）；mutant 拔閘必紅。不打網路。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "scripts"))
import export_fund_db as E  # noqa: E402
from shared import source_license as SL  # noqa: E402

YAHOO = {"SPX", "VIX", "TWII"}
FRED9 = {"BAMLH0A0HYM2", "CPIAUCSL", "DGS10", "DGS2", "DGS3MO", "DTWEXBGS", "M2SL", "UNRATE", "WALCL"}


def _export(tmp_path, scope, **kw):
    db = tmp_path / "fund.db"
    res = E.export_all(db, live=kw.pop("live", False), scope=scope, **kw)
    return db, res


def _leaks(db: Path) -> list[str]:
    """公開 DB 內所有 (table, key) 單位中，不被登記簿允許者。"""
    conn = sqlite3.connect(str(db))
    bad = []
    for tbl, col in (("global_index", "symbol"), ("fred_macro", "series_id")):
        for (k,) in conn.execute(f"SELECT DISTINCT {col} FROM {tbl}"):
            if not SL.is_public_allowed(f"{tbl}:{k}"):
                bad.append(f"{tbl}:{k}")
    conn.close()
    return bad


def test_public_export_excludes_restricted_sources(tmp_path):
    db, res = _export(tmp_path, "public")
    assert res["global_index"] == 0 and res["fred_macro"] == 0     # 全為受限／未判定 → 零列
    assert res["fund_universe"] > 0                                 # 自有設定檔可公開
    assert _leaks(db) == []
    conn = sqlite3.connect(str(db))
    # 表結構相容：零列表仍在、欄位不變（下游 SELECT 不因缺表而炸）
    assert [d[1] for d in conn.execute("PRAGMA table_info(global_index)")] == ["date", "symbol", "close"]
    assert [d[1] for d in conn.execute("PRAGMA table_info(fred_macro)")] == ["date", "series_id", "value"]
    meta = {k: json.loads(v) for k, v in conn.execute("SELECT key,value FROM export_meta")}
    conn.close()
    units = {e["unit"] for e in meta["excluded_by_license"]}
    assert {f"global_index:{s}" for s in YAHOO} <= units
    assert {f"fred_macro:{s}" for s in FRED9} <= units
    assert sorted(meta["empty_by_license"]) == ["fred_macro", "global_index"]   # 「空」被明示，不是缺 0
    side = json.loads((tmp_path / "metadata.json").read_text(encoding="utf-8"))
    assert side["excluded_by_license"] == meta["excluded_by_license"]
    assert all(e["rows_excluded"] > 0 for e in side["excluded_by_license"])


def test_local_scope_unchanged_full_export(tmp_path):
    db, res = _export(tmp_path, "local")
    assert res["global_index"] > 0 and res["fred_macro"] > 0
    conn = sqlite3.connect(str(db))
    assert {r[0] for r in conn.execute("SELECT DISTINCT symbol FROM global_index")} == YAHOO
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "export_meta" not in tables                              # 本機輸出與舊版一致
    conn.close()


def test_unregistered_new_symbol_is_excluded_in_public():
    df = pd.DataFrame({"date": ["2026-01-01"], "symbol": ["NEWSRC"], "close": [1.0]})
    ex: list = []
    out = E._gate(df, "global_index", "symbol", "public", ex)
    assert out.empty and ex[0]["unit"] == "global_index:NEWSRC" and ex[0]["class"] == "unknown"
    assert len(E._gate(df, "global_index", "symbol", "local", None)) == 1


def test_allowed_class_without_evidence_falls_back_to_unknown():
    reg = {"default_class": "unknown", "public_allowed_classes": ["open_attrib", "own_content"],
           "entry_required_for_allowed": ["evidence_url", "reviewed_by", "review_by"],
           "entry_required_for_open_attrib": ["attribution_text", "required_in"],
           "entries": [{"unit": "t:a", "class": "own_content"},
                       {"unit": "t:b", "class": "open_attrib", "evidence_url": "u", "reviewed_by": "G",
                        "review_by": "2027-01-01"},
                       {"unit": "t:c", "class": "open_attrib", "evidence_url": "u", "reviewed_by": "G",
                        "review_by": "2027-01-01", "attribution_text": "x", "required_in": "UI"}]}
    assert SL.classify("t:a", reg)[0] == "unknown"                  # 缺證據欄
    assert SL.classify("t:b", reg)[0] == "unknown"                  # open_attrib 缺顯名欄
    assert SL.is_public_allowed("t:c", reg)
    assert not SL.is_public_allowed("t:zzz", reg)                   # 未登記


def test_live_tables_not_fetched_in_public_scope(tmp_path, monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("public 閘未擋：不得抓取 live 層")
    monkeypatch.setattr(E, "write_us_market", _boom)
    monkeypatch.setattr(E, "write_fx", _boom)
    db, res = _export(tmp_path, "public", live=True)
    assert res["us_market"] == -2 and res["fx"] == -2
    conn = sqlite3.connect(str(db))
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert "us_market" not in tables and "fx" not in tables


def test_registry_covers_every_real_parquet_key():
    """新來源／新序列進 parquet 卻未登記 → 紅（逼人走登記＋G 判定）。"""
    reg = SL.load_registry()
    units = {e["unit"] for e in reg["entries"]}
    sym = {f"global_index:{s}" for s in YAHOO}
    fred = pd.read_parquet(_ROOT / "data_cache" / "fred_indicators.parquet", columns=["series_id"])
    real_fred = {f"fred_macro:{s}" for s in fred["series_id"].unique()}
    assert sym <= units
    assert real_fred <= units, f"未登記：{sorted(real_fred - units)}"


def test_scope_default_follows_github_actions(tmp_path, monkeypatch):
    out = tmp_path / "fund.db"
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert E.main(["--no-live", "--output", str(out)]) == 0
    assert {r[0] for r in sqlite3.connect(str(out)).execute("SELECT name FROM sqlite_master")} >= {"export_meta"}
    out2 = tmp_path / "local.db"
    monkeypatch.delenv("GITHUB_ACTIONS")
    assert E.main(["--no-live", "--output", str(out2)]) == 0
    assert "export_meta" not in {r[0] for r in sqlite3.connect(str(out2)).execute("SELECT name FROM sqlite_master")}
    with pytest.raises(ValueError):
        E.export_all(tmp_path / "x.db", live=False, scope="bogus")


def test_workflow_publish_step_runs_without_scope_override():
    """publish workflow 不得以 --scope local 覆寫公開閘（CI 預設即 public）。"""
    wf = (_ROOT / ".github" / "workflows" / "export_db.yml").read_text(encoding="utf-8")
    assert "export_fund_db.py" in wf and "--scope local" not in wf


def test_mutant_removing_gate_is_caught(tmp_path, monkeypatch):
    """拔掉白名單（一律放行）→ 公開輸出含受限單位 → 守衛必紅。"""
    monkeypatch.setattr(E, "is_public_allowed", lambda unit, reg=None: True)
    db, _ = _export(tmp_path, "public")
    monkeypatch.undo()                                              # 以真登記簿判定洩漏
    assert _leaks(db) != []

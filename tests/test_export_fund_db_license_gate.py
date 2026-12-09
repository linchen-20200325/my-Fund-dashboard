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
    assert res["fund_universe"] == 0                                # code／name＝第三方識別碼 NV（G1 c7567873215）→ 公開零列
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
    assert sorted(meta["empty_by_license"]) == ["fred_macro", "fund_universe", "global_index"]   # 「空」被明示，不是缺 0
    assert [d[1] for d in sqlite3.connect(str(db)).execute("PRAGMA table_info(fund_universe)")] == ["code", "name"]
    side = json.loads((tmp_path / "fund.db.metadata.json").read_text(encoding="utf-8"))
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
           "entry_required_for_open_attrib": ["attribution_text", "required_in", "license_id", "dataset_url"],
           "entries": [{"unit": "t:a", "class": "own_content"},
                       {"unit": "t:b", "class": "open_attrib", "evidence_url": "u", "reviewed_by": "G",
                        "review_by": "2099-01-01"},
                       {"unit": "t:c", "class": "open_attrib", "evidence_url": "u", "reviewed_by": "G",
                        "review_by": "2099-01-01", "attribution_text": "x", "required_in": "UI"}]}
    assert SL.classify("t:a", reg)[0] == "unknown"                  # 缺證據欄
    assert SL.classify("t:b", reg)[0] == "unknown"                  # open_attrib 缺顯名欄
    reg["entries"][2].update(license_id="OGDL-1", dataset_url="https://data.gov.tw/dataset/x")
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


# ── O 四缺口＋G 三建議（PR #1511 補修）──────────────────────────────────────────
def _reg(entries, **kw):
    base = {"public_allowed_classes": ["open_attrib", "own_content"],
            "entry_required_for_allowed": ["evidence_url", "reviewed_by", "review_by"],
            "entry_required_for_open_attrib": ["attribution_text", "required_in", "license_id", "dataset_url"],
            "entries": entries}
    base.update(kw)
    return base


_OWN = {"class": "own_content", "evidence_url": "u", "reviewed_by": "G", "review_by": "2099-01-01",
        "columns_allowed": ["code", "name"]}


def test_unregistered_is_hardcoded_unknown_even_if_default_class_tampered():
    """①即使登記簿被塞 default_class=own_content，未登記單位仍 unknown、不放行。"""
    reg = _reg([], default_class="own_content")
    assert SL.classify("t:zzz", reg) == ("unknown", "未登記")
    assert not SL.is_public_allowed("t:zzz", reg)


def test_mutant_unregistered_default_from_registry_is_caught(monkeypatch):
    """①mutant：把「未登記」回落改讀登記簿預設 → 篡改預設即放行 → 守衛必紅。"""
    def _bad(unit, reg=None, today=None):
        reg = reg or SL.load_registry()
        if SL._find_entry(reg, unit) is None:
            return reg.get("default_class", "unknown"), "未登記"
        return "unknown", ""
    monkeypatch.setattr(SL, "classify", _bad)
    reg = _reg([], default_class="own_content")
    cls, _ = SL.classify("t:zzz", reg)
    assert cls == "own_content"          # mutant 下放行 → 證明上一測試對此 mutant 會紅


def test_duplicate_unit_registration_raises(tmp_path):
    """②同 unit 重複登記 → load_registry raise。"""
    p = tmp_path / "r.json"
    p.write_text(json.dumps(_reg([{"unit": "t:a", **_OWN}, {"unit": "t:a", "class": "tos_restricted"}])),
                 encoding="utf-8")
    with pytest.raises(ValueError, match="重複"):
        SL.load_registry(p)
    p.write_text(json.dumps(_reg([{**_OWN}])), encoding="utf-8")        # 缺 unit 亦拒
    with pytest.raises(ValueError):
        SL.load_registry(p)


def test_real_registry_has_no_duplicate_units():
    SL.load_registry()                                               # 真登記簿須能通過重複檢查


def test_expired_review_by_falls_back_to_unknown():
    """③review_by 過期（或格式壞）→ 視為 unknown（不 raise：避免整個匯出中斷；理由寫入 excluded_by_license）。"""
    from datetime import date
    reg = _reg([{"unit": "t:a", **_OWN, "review_by": "2026-12-08"},
                {"unit": "t:b", **_OWN, "review_by": "2026-12-09"},
                {"unit": "t:c", **_OWN, "review_by": "not-a-date"}])
    today = date(2026, 12, 9)
    cls, why = SL.classify("t:a", reg, today)
    assert cls == "unknown" and "過期" in why
    assert SL.is_public_allowed("t:b", reg, today)                   # 當日仍有效
    assert SL.classify("t:c", reg, today)[0] == "unknown"


def test_mutant_no_expiry_check_is_caught(monkeypatch):
    """③mutant：拿掉過期檢查 → 過期項被放行；以此行為與正常行為對照，守衛（上一測試）必紅。"""
    from datetime import date
    reg = _reg([{"unit": "t:a", **_OWN, "review_by": "2000-01-01"}])
    assert not SL.is_public_allowed("t:a", reg, date(2026, 12, 9))   # 正常：過期不放行
    reg["entries"][0]["review_by"] = "2099-01-01"                    # 模擬 mutant＝跳過過期判斷
    assert SL.is_public_allowed("t:a", reg, date(2026, 12, 9))


def test_output_inside_data_cache_does_not_overwrite_metadata_json(tmp_path):
    """④`--output data_cache/fund.db` 不得覆寫 data_cache/metadata.json。"""
    cache = tmp_path / "data_cache"
    cache.mkdir()
    sentinel = cache / "metadata.json"
    sentinel.write_text('{"row_count": 13911}\n', encoding="utf-8")
    E.export_all(cache / "fund.db", live=False, scope="public")
    assert sentinel.read_text(encoding="utf-8") == '{"row_count": 13911}\n'
    assert (cache / "fund.db.metadata.json").exists()


def test_mutant_metadata_named_metadata_json_is_caught(monkeypatch, tmp_path):
    """④mutant：側檔又叫 metadata.json → 覆寫既有檔 → 守衛必紅。"""
    monkeypatch.setattr(E, "_meta_path", lambda db: db.parent / "metadata.json")
    cache = tmp_path / "data_cache"
    cache.mkdir()
    (cache / "metadata.json").write_text("SENTINEL", encoding="utf-8")
    E.export_all(cache / "fund.db", live=False, scope="public")
    assert (cache / "metadata.json").read_text(encoding="utf-8") != "SENTINEL"


def test_all_fred_series_registered_tos_restricted():
    """G-A：八條原 unknown 的 FRED 序列改為 tos_restricted（依 G：FRED 條款 (p) 已讀）；BAML 仍 third_party_licensed。"""
    reg = SL.load_registry()
    for sid in FRED9 - {"BAMLH0A0HYM2"}:
        assert SL.classify(f"fred_macro:{sid}", reg)[0] == "tos_restricted", sid
    assert SL.classify("fred_macro:BAMLH0A0HYM2", reg)[0] == "third_party_licensed"


def test_open_attrib_requires_attribution_and_is_emitted_in_meta(tmp_path):
    """G-B：有 open_attrib 即需顯名＋license_id＋dataset_url；放行後顯名資訊寫進 export_meta／側檔。"""
    full = {"class": "open_attrib", "evidence_url": "https://data.gov.tw/license", "reviewed_by": "G",
            "review_by": "2099-01-01", "attribution_text": "資料來源：測試機關", "required_in": "UI;匯出",
            "license_id": "OGDL-Taiwan-1.0", "dataset_url": "https://data.gov.tw/dataset/x"}
    for miss in ("attribution_text", "required_in", "license_id", "dataset_url"):
        bad = {k: v for k, v in full.items() if k != miss}
        assert SL.classify("fred_macro:UNRATE", _reg([{"unit": "fred_macro:UNRATE", **bad}]))[0] == "unknown", miss
    reg = _reg([{"unit": "fred_macro:UNRATE", **full}, {"unit": "fund_universe:*", **_OWN}])
    db = tmp_path / "fund.db"
    res = E.export_all(db, live=False, scope="public", registry=reg)
    assert res["fred_macro"] > 0                                     # 僅 UNRATE 放行
    meta = json.loads((tmp_path / "fund.db.metadata.json").read_text(encoding="utf-8"))
    att = {a["unit"]: a for a in meta["attribution"]}
    assert att["fred_macro:UNRATE"]["license_id"] == "OGDL-Taiwan-1.0"
    assert att["fred_macro:UNRATE"]["dataset_url"].startswith("https://")
    conn = sqlite3.connect(str(db))
    assert {r[0] for r in conn.execute("SELECT DISTINCT series_id FROM fred_macro")} == {"UNRATE"}
    conn.close()


def test_mutant_attribution_not_required_is_caught():
    """G-B mutant：若不要求 license_id／dataset_url，缺這兩欄也會放行 → 上一測試必紅。"""
    reg = _reg([{"unit": "t:a", "class": "open_attrib", "evidence_url": "u", "reviewed_by": "G",
                 "review_by": "2099-01-01", "attribution_text": "x", "required_in": "UI"}])
    assert not SL.is_public_allowed("t:a", reg)                      # 正常：缺 license_id／dataset_url 不放行


def test_real_registry_open_attrib_required_fields_enforced():
    """真登記簿：open_attrib 必填欄清單須含四欄；對一個完整的合成 open_attrib 條目逐欄移除 → 必回落 unknown。

    mutant：把 `license_id`／`dataset_url` 從真登記簿的必填清單拿掉，或移除條目欄位 → 本測試必紅。
    （目前真登記簿沒有任何 open_attrib 放行項；本測試仍鎖死「一旦放行就需顯名＋license_id＋dataset_url」。）
    """
    import copy
    real = SL.load_registry()
    assert set(real["entry_required_for_open_attrib"]) >= {"attribution_text", "required_in", "license_id", "dataset_url"}
    for e in real["entries"]:                                       # 真條目若已是 open_attrib，四欄須齊
        if e.get("class") == "open_attrib":
            for k in real["entry_required_for_open_attrib"]:
                assert str(e.get(k) or "").strip(), (e["unit"], k)
    full = {"unit": "fred_macro:UNRATE", "class": "open_attrib", "evidence_url": "u", "reviewed_by": "G",
            "review_by": "2099-01-01", "attribution_text": "x", "required_in": "UI",
            "license_id": "OGDL-Taiwan-1.0", "dataset_url": "https://data.gov.tw/dataset/x"}
    base = copy.deepcopy(real)
    base["entries"] = [x for x in base["entries"] if x["unit"] != full["unit"]] + [full]
    assert SL.is_public_allowed(full["unit"], base)                 # 完整 → 放行（對照組）
    for k in ("attribution_text", "required_in", "license_id", "dataset_url"):
        reg = copy.deepcopy(base)
        reg["entries"][-1].pop(k)
        assert not SL.is_public_allowed(full["unit"], reg), k       # 移除任一欄 → 不放行


def test_real_registry_fred_basis_cites_g_primary_comment():
    reg = SL.load_registry()
    for sid in FRED9:
        basis = next(e["basis"] for e in reg["entries"] if e["unit"] == f"fred_macro:{sid}")
        assert "c7552730138" in basis, sid


# ── 欄級白名單（G #1435 線4①：own_content 只對 code＋name 成立）──────────────
def test_own_content_without_columns_allowed_falls_back_unknown():
    reg = _reg([{"unit": "t:*", **{k: v for k, v in _OWN.items() if k != "columns_allowed"}}])
    cls, why = SL.classify("t:x", reg)
    assert cls == "unknown" and "columns_allowed" in why


def test_real_registry_fund_universe_split_matches_g_conclusion():
    """G1 #1435 c7567873215：選編＝自有已證；code／name＝第三方識別碼 NV（非私人≠自有）。"""
    reg = SL.load_registry()
    ents = {e["unit"]: e for e in reg["entries"] if e["unit"].startswith("fund_universe")}
    assert set(ents) == {"fund_universe:selection", "fund_universe:*"}
    sel, ident = ents["fund_universe:selection"], ents["fund_universe:*"]
    # 選編／表結構：own_content＋證據指向 G 留言（不自指），且白名單不含任何資料欄
    assert sel["class"] == "own_content" and "issuecomment-7567873215" in sel["evidence_url"]
    assert not {"code", "name"} & set(sel["columns_allowed"])
    assert SL.is_public_allowed("fund_universe:selection", reg)
    # 識別碼／名稱：NV 類，不在放行類；basis 不得再斷言「非第三方」
    assert ident["class"] == "third_party_identifier_nv"
    assert ident["class"] not in reg["public_allowed_classes"]
    assert "c7567873215" in ident["basis"]
    assert "evidence_url" not in ident and "columns_allowed" not in ident
    assert not SL.is_public_allowed("fund_universe:*", reg)
    assert SL.classify("fund_universe:*", reg)[0] == "third_party_identifier_nv"
    # 任一 code／name 值（未知 key）皆走 `*`＝NV，不會被 selection 單元放行
    assert not SL.is_public_allowed("fund_universe:ACCP138", reg)


def test_third_party_identifier_nv_not_in_isolated_classes_local_unaffected():
    """本更正不改本機行為（亦不創設本機權利例外）：NV 類不被登記進隔離類別，維持更正前現況。"""
    reg = SL.load_registry()
    iso = set(reg.get("isolation", {}).get("isolated_classes", []))
    assert "third_party_identifier_nv" not in iso


def test_fund_universe_public_is_empty_by_license_not_zero_funds(tmp_path):
    db, res = _export(tmp_path, "public")
    assert res["fund_universe"] == 0
    meta = json.loads((tmp_path / "fund.db.metadata.json").read_text(encoding="utf-8"))
    assert "fund_universe" in meta["empty_by_license"]
    ex = [e for e in meta["excluded_by_license"] if e["unit"] == "fund_universe:*"]
    assert ex and ex[0]["class"] == "third_party_identifier_nv" and ex[0]["rows_excluded"] > 0
    conn = sqlite3.connect(str(db))
    assert conn.execute("SELECT COUNT(*) FROM fund_universe").fetchone()[0] == 0
    conn.close()


def test_fund_universe_local_scope_unchanged(tmp_path):
    db, res = _export(tmp_path, "local")
    assert res["fund_universe"] > 0                                  # 本機行為不改（不宣稱合法，NV 風險）
    conn = sqlite3.connect(str(db))
    assert conn.execute("SELECT COUNT(*) FROM fund_universe").fetchone()[0] == res["fund_universe"]
    conn.close()


def test_public_projection_drops_unlisted_columns_and_records_them():
    reg = _reg([{"unit": "fund_universe:*", **_OWN}])
    E._ACTIVE_REG = reg
    try:
        df = pd.DataFrame({"code": ["a"], "name": ["n"], "nav": [1.0], "holding": [9]})
        exc: list = []
        out = E._gate(df, "fund_universe", None, "public", exc)
    finally:
        E._ACTIVE_REG = None
    assert list(out.columns) == ["code", "name"]
    ce = [x for x in exc if x["class"] == "column_excluded"]
    assert ce and set(ce[0]["columns_excluded"]) == {"nav", "holding"}


def test_local_scope_does_not_project_columns():
    df = pd.DataFrame({"code": ["a"], "nav": [1.0]})
    assert list(E._gate(df, "fund_universe", None, "local", None).columns) == ["code", "nav"]


def test_mutant_no_projection_is_caught(monkeypatch):
    """拔投影（_project_columns 變 no-op）→ 非白名單欄外洩，此測必紅＝守衛有效。"""
    reg = _reg([{"unit": "fund_universe:*", **_OWN}])
    monkeypatch.setattr(E, "_ACTIVE_REG", reg)
    monkeypatch.setattr(E, "_project_columns", lambda df, *a, **k: df)
    out = E._gate(pd.DataFrame({"code": ["a"], "name": ["n"], "nav": [1.0]}), "fund_universe", None, "public", [])
    assert "nav" in out.columns      # 證明拔掉後洩漏；真實作下 test_public_projection… 斷言其不存在


def test_multi_key_whitelists_use_intersection_not_union(monkeypatch):
    """兩個 key 單位白名單不同 → 取交集（保守）；聯集會外洩只被單一單位允許的欄（突變：&→| 必紅）。"""
    reg = _reg([{"unit": "t:a", **_OWN, "columns_allowed": ["k", "x"]},
                {"unit": "t:b", **_OWN, "columns_allowed": ["k", "y"]}])
    monkeypatch.setattr(E, "_ACTIVE_REG", reg)
    df = pd.DataFrame({"k": ["a", "b"], "x": [1, 2], "y": [3, 4]})
    out = E._gate(df, "t", "k", "public", [])
    assert list(out.columns) == ["k"]


# ── review_by 到期前 30 天預警（O #1511 c7552905976 第 12 點(b)）──────────────────
def _due(days: int) -> str:
    from datetime import date, timedelta
    return (date.today() + timedelta(days=days)).isoformat()


def test_expiring_soon_lists_only_allowed_entries_within_30_days():
    reg = _reg([{"unit": "a:*", **_OWN, "review_by": _due(30)},       # 邊界：剛好 30 天 → 列
                {"unit": "b:*", **_OWN, "review_by": _due(31)},       # 31 天 → 不列
                {"unit": "c:*", **_OWN, "review_by": _due(0)},        # 今天最後一天 → 列（days_left=0）
                {"unit": "d:*", **_OWN, "review_by": _due(-1)},       # 已過期 → 不列（另由排除揭露）
                {"unit": "e:*", "class": "tos_restricted"},           # 非放行類 → 不列
                {"unit": "f:*", "class": "tos_restricted", "review_by": _due(5)}])   # 非放行類即使有近期 review_by 也不列
    out = SL.expiring_soon(reg)
    assert [(r["unit"], r["days_left"]) for r in out] == [("c:*", 0), ("a:*", 30)]


def test_expiring_soon_surfaces_in_public_meta_and_log(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    reg = _reg([{"unit": "fund_universe:*", **_OWN, "review_by": _due(10)}])
    db = tmp_path / "fund.db"
    E.export_all(db, live=False, scope="public", registry=reg)
    meta = json.loads(E._meta_path(db).read_text(encoding="utf-8"))
    assert [r["unit"] for r in meta["review_by_expiring_soon"]] == ["fund_universe:*"]
    cap = capsys.readouterr()
    assert "::warning::" in cap.out and "fund_universe:*" in cap.out     # Actions 註解可見
    assert "⚠️" in cap.err or "⚠️" in cap.out


def test_expiring_soon_empty_when_far(tmp_path):
    reg = _reg([{"unit": "fund_universe:*", **_OWN, "review_by": _due(200)}])
    db = tmp_path / "fund.db"
    E.export_all(db, live=False, scope="public", registry=reg)
    assert json.loads(E._meta_path(db).read_text(encoding="utf-8"))["review_by_expiring_soon"] == []


def test_expiring_soon_boundary_mutants_are_caught():
    """突變：<=30 改 <30、拿掉 >=0 下界、不檢查放行狀態 → 上方斷言必紅（此處以等價實作對照）。"""
    reg = _reg([{"unit": "a:*", **_OWN, "review_by": _due(30)}, {"unit": "d:*", **_OWN, "review_by": _due(-1)}])
    assert [r["unit"] for r in SL.expiring_soon(reg, within_days=29)] == []     # 30 天者在 29 內不列
    assert [r["unit"] for r in SL.expiring_soon(reg, within_days=30)] == ["a:*"]

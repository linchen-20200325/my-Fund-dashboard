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
    assert all(e["rows_excluded"] > 0 for e in side["excluded_by_license"] if e["unit"].split(":")[0] not in ("us_market", "fx"))


def test_local_scope_is_fail_closed_like_public(tmp_path):
    """GPT c7553554243：本機預設舊行為不是合法豁免 → local 同為 fail-closed，受限單位不落地。"""
    db, res = _export(tmp_path, "local")
    assert res["global_index"] == 0 and res["fred_macro"] == 0
    conn = sqlite3.connect(str(db))
    assert conn.execute("SELECT COUNT(*) FROM global_index").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM fred_macro").fetchone()[0] == 0
    meta = {k: json.loads(v) for k, v in conn.execute("SELECT key,value FROM export_meta")}
    conn.close()
    assert meta["scope"] == "local"                                  # local 亦有 metadata（缺≠0，明示排除）
    assert {f"global_index:{s}" for s in YAHOO} <= {e["unit"] for e in meta["excluded_by_license"]}


def test_unregistered_new_symbol_is_excluded_in_public():
    df = pd.DataFrame({"date": ["2026-01-01"], "symbol": ["NEWSRC"], "close": [1.0]})
    ex: list = []
    out = E._gate(df, "global_index", "symbol", "public", ex)
    assert out.empty and ex[0]["unit"] == "global_index:NEWSRC" and ex[0]["class"] == "unknown"
    assert E._gate(df, "global_index", "symbol", "local", []).empty      # local 亦 fail-closed（未登記＝排除）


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
    assert E.main(["--no-live", "--output", str(out)]) in (0, E.EXIT_ALL_EMPTY)   # 全空時 3（取決於登記簿；見 all-empty 專測）
    assert json.loads(E._meta_path(out).read_text(encoding="utf-8"))["scope"] == "public"
    out2 = tmp_path / "local.db"
    monkeypatch.delenv("GITHUB_ACTIONS")
    assert E.main(["--no-live", "--output", str(out2)]) in (0, E.EXIT_ALL_EMPTY)
    assert json.loads(E._meta_path(out2).read_text(encoding="utf-8"))["scope"] == "local"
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


def test_nv_class_not_in_isolated_classes_and_local_also_fails_closed_via_status_quo_exclusion():
    """NV 類不被登記進隔離類別（isolated_classes）；本機亦 fail-closed 由 #1531 的 status_quo 清單排除 *_nv 達成，不創設本機權利例外。"""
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


def test_fund_universe_local_is_also_fail_closed_with_explicit_empty(tmp_path):
    """#1531 後：fund_universe（NV）在 local 亦零列，且以 empty_by_license 明示（缺≠0，不推定無基金）。"""
    db, res = _export(tmp_path, "local")
    assert res["fund_universe"] == 0
    conn = sqlite3.connect(str(db))
    assert conn.execute("SELECT COUNT(*) FROM fund_universe").fetchone()[0] == 0
    assert [(r[1], r[2]) for r in conn.execute("PRAGMA table_info(fund_universe)")] == [("code", "TEXT"), ("name", "TEXT")]
    meta = {k: json.loads(v) for k, v in conn.execute("SELECT key,value FROM export_meta")}
    conn.close()
    assert meta["scope"] == "local" and "fund_universe" in meta["empty_by_license"]
    ex = [e for e in meta["excluded_by_license"] if e["unit"] == "fund_universe:*"]
    assert ex and ex[0]["class"] == "third_party_identifier_nv" and ex[0]["rows_excluded"] > 0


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


# ── export 端 metadata（P 核：exported_at／各表最後資料日／schema_version bump）────
def test_public_meta_has_exported_at_schema_version_and_last_data_dates(tmp_path):
    db, _ = _export(tmp_path, "public")
    meta = json.loads(E._meta_path(db).read_text(encoding="utf-8"))
    assert meta["schema_version"] == E.SCHEMA_VERSION and E.SCHEMA_VERSION >= 2
    from datetime import datetime
    datetime.strptime(meta["exported_at"], "%Y-%m-%dT%H:%M:%SZ")
    d = meta["tables_last_data_date"]
    assert set(d) == {"global_index", "fred_macro", "us_market", "fx"}
    # 公開閘下這些表被排除/零列 → 最後資料日為 None（缺≠0，不得補日期）
    assert d["global_index"] is None and d["fred_macro"] is None
    # export_meta 表同步（下游可從 DB 內讀）
    conn = sqlite3.connect(str(db))
    keys = {k for (k,) in conn.execute("SELECT key FROM export_meta")}
    conn.close()
    assert {"schema_version", "exported_at", "tables_last_data_date"} <= keys


def test_last_data_dates_real_max_and_missing_is_none():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE fx(date TEXT, close REAL)")
    conn.executemany("INSERT INTO fx VALUES(?,?)", [("2026-12-01 00:00:00", 1.0), ("2026-12-08", 2.0)])
    conn.execute("CREATE TABLE fred_macro(date TEXT, series_id TEXT, value REAL)")  # 零列
    d = E._last_data_dates(conn)
    assert d["fx"] == "2026-12-08" and d["fred_macro"] is None and d["us_market"] is None
def test_multi_key_whitelists_use_intersection_not_union(monkeypatch):
    """兩個 key 單位白名單不同 → 取交集（保守）；聯集會外洩只被單一單位允許的欄（突變：&→| 必紅）。"""
    reg = _reg([{"unit": "t:a", **_OWN, "columns_allowed": ["k", "x"]},
                {"unit": "t:b", **_OWN, "columns_allowed": ["k", "y"]}])
    monkeypatch.setattr(E, "_ACTIVE_REG", reg)
    df = pd.DataFrame({"k": ["a", "b"], "x": [1, 2], "y": [3, 4]})
    out = E._gate(df, "t", "k", "public", [])
    assert list(out.columns) == ["k"]


@pytest.mark.parametrize("bad", ["NaT", "nat", "1970-01-01", "1970-01-01 00:00:00", "0", "", "abc",
                                 "2026-13-40", "12/08/2026", None])
def test_last_data_date_bad_values_are_null(bad):
    assert E._iso_or_none(bad) is None


@pytest.mark.parametrize("ok,exp", [("2026-12-08", "2026-12-08"), ("2026-12-08 00:00:00", "2026-12-08"),
                                    ("2026-12-08T10:00:00", "2026-12-08")])
def test_last_data_date_good_values(ok, exp):
    assert E._iso_or_none(ok) == exp


def test_last_data_dates_nat_epoch_rows_become_null():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE fx(date TEXT, close REAL)")
    conn.executemany("INSERT INTO fx VALUES(?,?)", [("NaT", 1.0)])
    conn.execute("CREATE TABLE fred_macro(date TEXT, series_id TEXT, value REAL)")
    conn.execute("INSERT INTO fred_macro VALUES('1970-01-01 00:00:00','x',1)")
    d = E._last_data_dates(conn)
    assert d["fx"] is None and d["fred_macro"] is None


def test_last_data_dates_nat_does_not_mask_real_date_and_future_is_null():
    from datetime import datetime, timezone
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE fx(date TEXT, close REAL)")
    conn.executemany("INSERT INTO fx VALUES(?,?)",
                     [("NaT", 1.0), ("2026-12-08", 1.0), ("2026-12-07", 1.0), ("2099-01-01", 9.0)])
    conn.execute("CREATE TABLE fred_macro(date TEXT, series_id TEXT, value REAL)")
    conn.execute("INSERT INTO fred_macro VALUES('2099-05-05','x',1)")        # 只有未來日 → null
    now = datetime(2026, 12, 9, 8, 0, tzinfo=timezone.utc)
    d = E._last_data_dates(conn, now)
    assert d["fx"] == "2026-12-08"                        # 'NaT' 不遮蔽；未來日 2099 不採
    assert d["fred_macro"] is None


# ── review_by 到期前 30 天預警（O #1511 c7552905976 第 12 點(b)）──────────────────
def _due(days: int, now=None) -> str:
    """距「台北今日」days 天的日期。與被測碼同一 SSOT（`shared.tw_time.taipei_today`）；
    不用 `date.today()`（CI 為 UTC，UTC 16:00–24:00 與台北差一天 → 邊界測試誤紅）。`now` 供測試注入固定時刻。"""
    from datetime import timedelta
    from shared.tw_time import taipei_today
    return (taipei_today(now) + timedelta(days=days)).isoformat()


def test_due_helper_uses_taipei_date_not_utc_date():
    """UTC 2026-12-10 16:30＝台北 12-11 00:30：_due(0) 必為台北日 2026-12-11，不得是 UTC 日 12-10。
    突變（改回 date.today() 或忽略 now）→ 此測試轉紅；且在 TZ=UTC 的 16:00–24:00 窗口真時鐘下也會讓 expiring_soon 測試轉紅。"""
    from datetime import datetime, timezone
    at = datetime(2026, 12, 10, 16, 30, tzinfo=timezone.utc)
    assert _due(0, at) == "2026-12-11"
    assert _due(30, at) == "2027-01-10"
    assert _due(-1, at) == "2026-12-10"


def test_expiring_soon_uses_taipei_day_at_utc_late_window(monkeypatch):
    """UTC 16:30（台北次日 00:30）：review_by＝台北今日 → days_left 0 且列入；review_by＝台北昨日（＝UTC 今日）→ 已過期不列。"""
    from datetime import datetime, timezone
    import shared.source_license as _SL
    from shared.tw_time import taipei_today
    at = datetime(2026, 12, 10, 16, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(_SL, "_taipei_today", lambda: taipei_today(at))
    reg = _reg([{"unit": "a:*", **_OWN, "review_by": _due(0, at)},
                {"unit": "b:*", **_OWN, "review_by": _due(-1, at)}])
    assert [(r["unit"], r["days_left"]) for r in SL.expiring_soon(reg)] == [("a:*", 0)]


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


def _stub_durable(rows: dict):
    """替身離線寫入器：建立同名空表（_attributions 需要表存在），回傳指定列數。"""
    def mk(name, n):
        def w(conn, scope="local", excluded=None):
            conn.execute(f"CREATE TABLE IF NOT EXISTS {name} (code TEXT, symbol TEXT, series_id TEXT)")
            return n
        return w
    return [(k, mk(k, v)) for k, v in rows.items()]


# ── S1 先閘後讀／S2 local fail-closed／下游缺口（AI2 c7567899845 後續）──────────────────
def _fred_read_columns(tmp_path, monkeypatch, durable=None) -> list:
    """跑 public／local 匯出，回傳對 fred_indicators.parquet 的每次讀取所指定的 columns。"""
    seen: list = []
    real = pd.read_parquet

    def spy(path, *a, **k):
        if Path(str(path)).name == "fred_indicators.parquet":
            seen.append(tuple(k.get("columns") or ()))
        return real(path, *a, **k)

    monkeypatch.setattr(E.pd, "read_parquet", spy)
    if durable is not None:
        monkeypatch.setattr(E, "_DURABLE", durable)
    for scope in ("public", "local"):
        E.export_all(tmp_path / f"{scope}.db", live=False, scope=scope)
    return seen


def test_s1_excluded_parquet_content_is_never_read(tmp_path, monkeypatch):
    """受限單位內容不得被讀：FRED 只讀 `series_id` 欄；Yahoo 三 parquet 完全不讀（`_read_parquet` 零呼叫）。"""
    monkeypatch.setattr(E, "_read_parquet", lambda name, cols: (_ for _ in ()).throw(
        AssertionError(f"S1 破：讀取了被排除單位內容 {name}")) if name != "preset" else None)
    seen = _fred_read_columns(tmp_path, monkeypatch)
    assert seen and all(c == ("series_id",) for c in seen)


def test_s1_rows_excluded_matches_real_row_counts(tmp_path):
    """不讀內容仍須給出正確 rows_excluded（footer／series_id 計數），不退化為 0 或 None。"""
    import pyarrow.parquet as pq
    db, _ = _export(tmp_path, "public")
    meta = json.loads((tmp_path / "fund.db.metadata.json").read_text(encoding="utf-8"))
    ex = {e["unit"]: e["rows_excluded"] for e in meta["excluded_by_license"]}
    dc = _ROOT / "data_cache"
    assert ex["global_index:SPX"] == pq.ParquetFile(dc / "spx_history.parquet").metadata.num_rows
    fred = pd.read_parquet(dc / "fred_indicators.parquet", columns=["series_id"])["series_id"].value_counts()
    for sid in FRED9:
        assert ex[f"fred_macro:{sid}"] == int(fred[sid])


def test_s1_mutant_read_before_gate_is_caught(tmp_path, monkeypatch):
    """突變：write_fred_macro 改回先整檔讀（含 value）→ 與上測同一判準 `all(c==("series_id",))` 必為 False。"""
    def old_style(conn, scope="local", excluded=None):
        df = E.pd.read_parquet(E._parquet_path("fred_indicators"))      # 突變：先讀全欄
        out = E._gate(df, "fred_macro", "series_id", scope, excluded)
        out.to_sql("fred_macro", conn, if_exists="replace", index=False)
        return len(out)

    seen = _fred_read_columns(tmp_path, monkeypatch,
                              durable=[("fred_macro", old_style)] + _stub_durable({"global_index": 0, "fund_universe": 0}))
    assert not all(c == ("series_id",) for c in seen)                   # 突變確實全欄讀 → 上測判準會紅


def test_local_status_quo_matches_public_classes_and_excludes_nv(tmp_path):
    """維持現況清單只含 open_attrib／own_content；NV 類即使被登記簿列入也不落地（不創設本機例外）。"""
    reg = _reg([{"unit": "fund_universe:*", "class": "third_party_identifier_nv"},
                {"unit": "global_index:*", "class": "tos_restricted"},
                {"unit": "t:*", **_OWN}],
               local_export_status_quo_classes=["own_content", "third_party_identifier_nv"])
    assert not SL.is_local_exportable("fund_universe:ACCP138", reg)      # NV 本機亦不落地
    assert not SL.is_public_allowed("fund_universe:ACCP138", reg)
    assert not SL.is_local_exportable("global_index:SPX", reg)           # tos_restricted 本機亦不落地
    assert not SL.is_local_exportable("t2:unregistered", reg)            # 未登記＝排除
    assert SL.is_local_exportable("t:x", reg)
    assert SL.local_status_quo_classes(_reg([])) == ["open_attrib", "own_content"]   # 缺 key → 回落 public 集合


def test_all_core_empty_flag_exit_code_and_summary(tmp_path, capsys):
    reg = _reg([])                                                       # 全未登記 → 全空
    db = tmp_path / "e.db"
    E.export_all(db, live=False, scope="public", registry=reg)
    meta = json.loads(E._meta_path(db).read_text(encoding="utf-8"))
    assert meta["all_core_tables_empty"] is True
    assert sorted(meta["empty_by_license"]) == ["fred_macro", "fund_universe", "global_index"]


def test_main_exits_3_with_explicit_summary_when_all_core_empty(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(E, "_DURABLE", _stub_durable({"global_index": 0, "fred_macro": 0, "fund_universe": 0}))
    rc = E.main(["--no-live", "--scope", "public", "--output", str(tmp_path / "x.db")])
    out = capsys.readouterr().out
    assert rc == E.EXIT_ALL_EMPTY == 3 and "全部核心表" in out and "不是「資料為 0」" in out


def test_main_exit_0_when_some_core_table_has_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "_DURABLE", _stub_durable({"global_index": 0, "fred_macro": 0, "fund_universe": 8}))
    assert E.main(["--no-live", "--scope", "public", "--output", str(tmp_path / "x.db")]) == 0


def test_mutant_all_empty_silent_exit_zero_is_caught(tmp_path, monkeypatch):
    """突變：_all_core_empty 恆 False（靜默 exit 0）→ 上方 exit-3 測試必紅。"""
    monkeypatch.setattr(E, "_DURABLE", _stub_durable({"global_index": 0, "fred_macro": 0, "fund_universe": 0}))
    monkeypatch.setattr(E, "_all_core_empty", lambda r: False)
    assert E.main(["--no-live", "--scope", "public", "--output", str(tmp_path / "x.db")]) == 0   # 突變後確實靜默 0


@pytest.mark.parametrize("scope", ["public", "local"])
def test_no_live_still_lists_us_market_and_fx_in_excluded(tmp_path, scope):
    db, res = _export(tmp_path, scope)                                   # live=False
    meta = json.loads((tmp_path / "fund.db.metadata.json").read_text(encoding="utf-8"))
    units = {e["unit"]: e for e in meta["excluded_by_license"]}
    assert "us_market:*" in units and "fx:*" in units
    assert "--no-live" in units["us_market:*"]["reason"]
    assert res["us_market"] == -2 and res["fx"] == -2
    assert meta["tables"]["us_market"] == -2


def test_live_local_does_not_fetch_when_not_allowed(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(E, "write_us_market", lambda *a, **k: called.append("us") or 5)
    monkeypatch.setattr(E, "write_fx", lambda *a, **k: called.append("fx") or 5)
    res = E.export_all(tmp_path / "l.db", live=True, scope="local")
    assert called == [] and res["us_market"] == -2 and res["fx"] == -2


# ── 「本機維持現況」清單守衛（G #1531：key 不得被讀成授權；受限類永不得列入）──────────
_RESTRICTED_CLASSES = ("tos_restricted", "third_party_licensed", "unknown", "third_party_identifier_nv", "any_new_nv")


def test_real_registry_status_quo_classes_never_contain_restricted():
    reg = SL.load_registry()
    listed = set(reg["local_export_status_quo_classes"])
    iso = set(reg.get("isolation", {}).get("isolated_classes", []))
    assert not listed & set(_RESTRICTED_CLASSES)
    assert not any(c.endswith("_nv") for c in listed)                              # *_nv 類永不得列入
    assert not listed & iso
    assert listed <= {"open_attrib", "own_content"}   # 白名單：新增任何類須改本測並重審
    assert "非權利授予" in reg["local_export_status_quo_note"]
    assert "local_export_allowed_classes" not in reg                                # 舊名（易讀成授權）不得殘留


@pytest.mark.parametrize("bad", _RESTRICTED_CLASSES)
def test_mutant_adding_restricted_class_is_neutralised_and_guard_goes_red(bad):
    """突變：把受限類加進登記簿清單 → ① 程式硬編濾除（仍不落地）② 守衛判準（上測）對該登記簿為紅。"""
    reg = _reg([{"unit": "t:*", "class": bad}], local_export_status_quo_classes=["own_content", bad])
    assert bad not in SL.local_status_quo_classes(reg)
    assert not SL.is_local_exportable("t:x", reg)                                   # 縱深防禦：仍不落地
    assert set(reg["local_export_status_quo_classes"]) & set(_RESTRICTED_CLASSES)   # 守衛判準會因此為真→上測 assert not … 紅


# ── O F-1：全排除時零列表欄名＋型別不變（pandas 3 空欄會推成 REAL）──────────────────
_EXPECT = {"global_index": [("date", "DATE"), ("symbol", "TEXT"), ("close", "REAL")],
           "fred_macro": [("date", "DATE"), ("series_id", "TEXT"), ("value", "REAL")],
           "fund_universe": [("code", "TEXT"), ("name", "TEXT")]}


def _table_types(db, t):
    conn = sqlite3.connect(str(db))
    try:
        return [(r[1], r[2]) for r in conn.execute(f"PRAGMA table_info({t})")]
    finally:
        conn.close()


@pytest.mark.parametrize("scope", ["public", "local"])
def test_fully_excluded_tables_keep_column_names_and_types(tmp_path, scope):
    db = tmp_path / "e.db"
    E.export_all(db, live=False, scope=scope, registry=_reg([]))        # 全未登記 → 全排除
    for t, exp in _EXPECT.items():
        assert _table_types(db, t) == exp, t


def test_allowed_tables_keep_same_types_as_excluded(tmp_path):
    reg = _reg([{"unit": u, **_OWN, "columns_allowed": ["date", "symbol", "close", "series_id", "value", "code", "name"]}
                for u in ("global_index:*", "fred_macro:*", "fund_universe:*")])
    db = tmp_path / "a.db"
    E.export_all(db, live=False, scope="public", registry=reg)
    for t, exp in _EXPECT.items():
        assert _table_types(db, t) == exp, t


def test_mutant_plain_to_sql_empty_columns_become_real(tmp_path, monkeypatch):
    """突變：拿掉固定 dtype → 全排除表欄型別變 REAL，上方不變測試必紅（此處證明突變確有差異）。"""
    monkeypatch.setattr(E, "_TABLE_DTYPES", {})
    db = tmp_path / "m.db"
    E.export_all(db, live=False, scope="public", registry=_reg([]))
    assert _table_types(db, "global_index") != _EXPECT["global_index"]


# ── O M2：FRED 放行分支不得整檔讀，只讀放行序列 ─────────────────────────────────
def test_fred_allowed_branch_reads_only_allowed_series_via_filters(tmp_path, monkeypatch):
    reg = _reg([{"unit": "fred_macro:UNRATE", **_OWN, "columns_allowed": ["date", "series_id", "value"]}])
    calls: list = []
    real = pd.read_parquet

    def spy(path, *a, **k):
        if Path(str(path)).name == "fred_indicators.parquet":
            calls.append((tuple(k.get("columns") or ()), k.get("filters")))
        return real(path, *a, **k)

    monkeypatch.setattr(E.pd, "read_parquet", spy)
    db = tmp_path / "f.db"
    res = E.export_all(db, live=False, scope="public", registry=reg)
    assert res["fred_macro"] > 0
    assert calls[0] == (("series_id",), None)
    assert calls[1][1] == [("series_id", "in", ["UNRATE"])]                # 第二次讀必帶放行序列 filter
    conn = sqlite3.connect(str(db))
    assert {r[0] for r in conn.execute("SELECT DISTINCT series_id FROM fred_macro")} == {"UNRATE"}
    conn.close()


def test_mutant_fred_allowed_branch_full_read_is_detected(tmp_path, monkeypatch):
    """突變：放行分支改整檔讀（不帶 filters）→ 上測的 filters 斷言必紅（此處證明突變可被偵測）。"""
    reg = _reg([{"unit": "fred_macro:UNRATE", **_OWN, "columns_allowed": ["date", "series_id", "value"]}])
    calls: list = []
    real = pd.read_parquet

    def spy(path, *a, **k):
        if Path(str(path)).name == "fred_indicators.parquet":
            k = dict(k); k.pop("filters", None)                          # 突變：吃掉 filters
            calls.append((tuple(k.get("columns") or ()), k.get("filters")))
        return real(path, *a, **k)

    monkeypatch.setattr(E.pd, "read_parquet", spy)
    E.export_all(tmp_path / "g.db", live=False, scope="public", registry=reg)
    assert calls[1][1] != [("series_id", "in", ["UNRATE"])]


@pytest.mark.parametrize("scope", ["public", "local"])
def test_real_registry_main_exits_3_all_core_empty_both_scopes(tmp_path, scope, capsys):
    """真登記簿（#1530＋#1531 後）：local／public 三核心表皆零列 → exit 3＋明示 summary（預期 Fail Loud）。"""
    out = tmp_path / f"{scope}.db"
    rc = E.main(["--no-live", "--scope", scope, "--output", str(out)])
    assert rc == E.EXIT_ALL_EMPTY
    meta = json.loads(E._meta_path(out).read_text(encoding="utf-8"))
    assert meta["scope"] == scope and meta["all_core_tables_empty"] is True
    assert sorted(meta["empty_by_license"]) == ["fred_macro", "fund_universe", "global_index"]
    assert "全部核心表" in capsys.readouterr().out


# ── export_meta 鍵集 pin（docs/v2/10_db_inventory.md §2.18.1）──────────────────────
_META_KEYS = {"scope", "tables", "all_core_tables_empty", "empty_by_license", "excluded_by_license",
              "attribution", "registry", "review_by_expiring_soon",
              "schema_version", "exported_at", "tables_last_data_date"}      # #1517：schema v2 新增三鍵（合併後鍵集釘同步）


def _meta_keysets(tmp_path, scope):
    db = tmp_path / f"{scope}.db"
    E.export_all(db, live=False, scope=scope)
    conn = sqlite3.connect(str(db))
    table_keys = {r[0] for r in conn.execute("SELECT key FROM export_meta")}
    conn.close()
    return table_keys, set(json.loads(E._meta_path(db).read_text(encoding="utf-8")))


@pytest.mark.parametrize("scope", ["public", "local"])
def test_export_meta_keyset_is_pinned_table_and_sidecar(tmp_path, scope):
    table_keys, side_keys = _meta_keysets(tmp_path, scope)
    assert table_keys == _META_KEYS and side_keys == _META_KEYS


@pytest.mark.parametrize("mutation", ["add", "drop"])
def test_mutant_export_meta_keyset_change_is_caught(tmp_path, monkeypatch, mutation):
    """突變：多一鍵／少一鍵（包 `_write_meta` 改 meta 字典）→ 鍵集 pin 必紅。"""
    real = E._write_meta

    def mutated(conn, db_path, scope, result, excluded):
        meta = real(conn, db_path, scope, result, excluded)
        if mutation == "add":
            conn.execute("INSERT INTO export_meta(key,value) VALUES('extra_key','1')")
            side = E._meta_path(db_path)
            d = json.loads(side.read_text(encoding="utf-8")); d["extra_key"] = 1
            side.write_text(json.dumps(d), encoding="utf-8")
        else:
            conn.execute("DELETE FROM export_meta WHERE key='registry'")
            side = E._meta_path(db_path)
            d = json.loads(side.read_text(encoding="utf-8")); d.pop("registry"); side.write_text(json.dumps(d), encoding="utf-8")
        return meta

    monkeypatch.setattr(E, "_write_meta", mutated)
    table_keys, side_keys = _meta_keysets(tmp_path, "public")
    assert not (table_keys == _META_KEYS and side_keys == _META_KEYS)    # 突變確使鍵集偏離 → 上測必紅


def _meta_for(tmp_path, result, excluded):
    conn = sqlite3.connect(str(tmp_path / "m.db"))
    for tbl in ("global_index", "fred_macro", "fund_universe"):
        conn.execute(f"CREATE TABLE IF NOT EXISTS {tbl} (code TEXT, symbol TEXT, series_id TEXT)")
    try:
        return E._write_meta(conn, tmp_path / "m.db", "public", result, excluded)
    finally:
        conn.close()


def test_empty_by_license_requires_zero_rows_not_just_exclusion_record(tmp_path):
    """部分排除（列數>0＋有排除紀錄）不進 empty_by_license；0 列＋有紀錄才進；0 列無紀錄不進（原因不明不推定授權）。"""
    excluded = [{"unit": "global_index:SPX", "class": "tos_restricted"},
                {"unit": "fred_macro:DGS10", "class": "tos_restricted"}]
    meta = _meta_for(tmp_path, {"global_index": 5, "fred_macro": 0, "fund_universe": 0}, excluded)
    assert meta["empty_by_license"] == ["fred_macro"]          # global_index 列>0 不進；fund_universe 無紀錄不進


def test_last_data_dates_table_without_date_column_is_none_not_crash():
    """合併 #1517 後守衛：表存在但無 date 欄（空表／他種 schema）→ None（缺≠0），不拋 OperationalError；有效日仍取最大。"""
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE global_index (symbol TEXT, close REAL)")           # 無 date 欄
    conn.execute("CREATE TABLE fred_macro (date TEXT, series_id TEXT, value REAL)")
    conn.executemany("INSERT INTO fred_macro VALUES (?,?,?)", [("2026-01-02", "X", 1.0), ("NaT", "X", 2.0)])
    out = E._last_data_dates(conn)
    assert out["global_index"] is None and out["fred_macro"] == "2026-01-02" and out["us_market"] is None

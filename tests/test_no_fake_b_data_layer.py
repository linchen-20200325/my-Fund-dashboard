"""No-Fake Hard Rule（2026-12-03）B 資料層：產品樹不得自帶假資料／假 fallback。

本檔只守 B 域三件事（共同守衛由 G 另管）：
1. 合成資料產生器不得住在產品樹（只能在 tests/fixtures/）。
2. 預設基金清單讀不到／壞檔／空檔 → 如實回 []，不得硬編碼基金冒充已載入清單。
3. templates/ 使用者範本只允許空白表頭／空 schema，不得含可被當真匯入的金融列。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_synthetic_generator_not_in_product_tree():
    from services.calibration import macro_score as msc

    assert not hasattr(msc, "generate_synthetic_demo")
    assert (ROOT / "tests" / "fixtures" / "macro_score_synthetic.py").is_file()


def test_product_tree_does_not_reference_test_fixture_module():
    needle = "macro_score_synthetic"
    for top in ("services", "repositories", "infra", "shared", "ui", "ui_v2", "ui_v3"):
        d = ROOT / top
        if not d.is_dir():
            continue
        for p in d.rglob("*.py"):
            assert needle not in p.read_text(encoding="utf-8"), f"{p} 引用了測試夾具"


@pytest.mark.parametrize("case", ["missing", "corrupt", "empty_funds", "not_dict"])
def test_preset_funds_unavailable_returns_empty_not_fake(tmp_path, monkeypatch, case, capsys):
    from services import fund_history as fh

    p = tmp_path / "preset_funds.json"
    if case == "corrupt":
        p.write_text("{not json", encoding="utf-8")
    elif case == "empty_funds":
        p.write_text(json.dumps({"funds": []}), encoding="utf-8")
    elif case == "not_dict":
        p.write_text(json.dumps([1, 2]), encoding="utf-8")
    monkeypatch.setattr(fh, "_PRESET_FUNDS_JSON", p)
    assert fh._load_default_funds() == []
    assert fh._FALLBACK_DEFAULT_FUNDS == []


def test_preset_funds_valid_file_still_loaded(tmp_path, monkeypatch):
    from services import fund_history as fh

    p = tmp_path / "preset_funds.json"
    p.write_text(json.dumps({"funds": [{"code": "abc1", "name": "x"}]}), encoding="utf-8")
    monkeypatch.setattr(fh, "_PRESET_FUNDS_JSON", p)
    assert fh._load_default_funds() == [{"code": "ABC1", "name": "x"}]


@pytest.mark.parametrize("name", ["nav_history_sample.csv", "nav_history_sample_roc.csv", "fund_history_sample.csv"])
def test_csv_templates_header_only(name):
    text = (ROOT / "templates" / name).read_text(encoding="utf-8-sig")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    assert len(lines) == 1, f"{name} 只允許表頭，不得含示範資料列"


def test_portfolio_backup_template_is_empty_schema():
    d = json.loads((ROOT / "templates" / "portfolio_backup_sample.json").read_text(encoding="utf-8"))
    assert d["portfolio_funds"] == [] and d["t7_ledgers"] == {} and d["t7_scenarios"] == []
    assert d["exported_at"] == "" and d["active_policy_id"] == "" and d["policy_sheet_id"] == ""

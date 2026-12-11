# -*- coding: utf-8 -*-
"""F09：FinMind 與具名 cache_only／MoneyDJ 衍生預存檔登記為 unknown（帳面標示）；不保存、不放行、不改行為。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared import source_license as SL

UNITS = ["finmind:api", "cache:nav:cache_only"]


@pytest.mark.parametrize("unit", UNITS)
def test_units_are_registered_unknown_and_never_public_allowed(unit):
    cls, why = SL.classify(unit)
    assert cls == "unknown" and not SL.is_public_allowed(unit)
    assert why and "不得寫成已授權" in why or "不放行" in why


def test_entries_carry_decision_date_and_citation():
    reg = json.loads((Path(__file__).resolve().parents[1] / "config" / "source_license.json").read_text(encoding="utf-8"))
    by = {e["unit"]: e for e in reg["entries"]}
    for u in UNITS:
        assert by[u]["class"] == "unknown" and by[u]["decided"] == "2026-12-11" and by[u]["basis"].strip()


def test_snap_json_and_fixtures_are_out_of_f09_scope():
    assert SL.classify("cache:snap.json")[1] == "未登記"


def test_no_unit_is_in_public_allowed_classes():
    reg = SL.load_registry()
    assert "unknown" not in reg["public_allowed_classes"]


@pytest.mark.isolation_default
def test_persist_gate_still_never_allows_these_labels():
    """登記 unknown 不得讓任何保存路徑放行：未列入鏈的標籤仍 fail-closed＝source_rights_unverified。"""
    from shared import restricted_sources as RS
    for label in ("finmind", "cache_only"):
        assert RS.persist_gate(label)[0] is False

"""FX 來源權利登記（G1 c7574327209）：每個 FX 來源標籤都有單位、登記簿讀得出擋的原因；沒有任何一個被放行。純登記簿讀取，不連網。"""
from __future__ import annotations

import pytest

from shared.license_units import FX_SOURCE_UNITS, NAV_SOURCE_UNITS, check_units, fx_unit
from shared.source_license import classify, is_public_allowed, load_registry

_FRED_FX = ("DEXJPUS", "DEXSZUS", "DEXCHUS", "DEXUSEU")


def test_fx_unit_mapping_covers_every_source_tag_the_fetcher_can_emit():
    assert fx_unit("yahoo_chart") == "fx_rate:yahoo_chart"
    assert fx_unit("open.er-api") == "fx_rate:open.er-api"
    assert fx_unit("frankfurter") == "fx_rate:frankfurter"
    assert fx_unit("fred:DEXJPUS") == "fred_macro:DEXJPUS"
    assert fx_unit("") .startswith("unlisted_source:") and fx_unit("fred:").startswith("unlisted_source:")
    assert fx_unit("something_else").startswith("unlisted_source:")


def test_fred_fx_series_ids_match_the_fetcher_constants():
    """登記的 FRED FX series 必須就是程式實際取的那四條（不得登錯／漏登）。"""
    from shared.fred_series import FRED_CHF_USD, FRED_CNH_USD, FRED_EUR_USD, FRED_JPY_USD
    assert {FRED_JPY_USD, FRED_CHF_USD, FRED_CNH_USD, FRED_EUR_USD} == set(_FRED_FX)


@pytest.mark.parametrize("unit,expected_class", [
    ("fx_rate:yahoo_chart", "tos_restricted"),
    ("yahoo_finance:nav", "tos_restricted"),
    *[(f"fred_macro:{s}", "tos_restricted") for s in _FRED_FX],
    ("fx_rate:open.er-api", "unknown"),
    ("fx_rate:frankfurter", "unknown"),
    ("morningstar:nav", "unknown"),
])
def test_registered_class_is_exactly_what_g1_found_and_never_public(unit, expected_class):
    reg = load_registry()
    cls, why = classify(unit, reg)
    assert cls == expected_class
    assert is_public_allowed(unit, reg) is False
    assert why or cls == "tos_restricted"


def test_no_terms_evidence_sources_are_never_written_as_authorised():
    """無條款證據者（open.er-api／Frankfurter／Morningstar）不得有任何放行 class，basis 必須寫明 NV。"""
    reg = load_registry()
    by = {e["unit"]: e for e in reg["entries"]}
    for u in ("fx_rate:open.er-api", "fx_rate:frankfurter", "morningstar:nav"):
        assert by[u]["class"] == "unknown" and "NV" in by[u]["basis"] and "不得寫成已授權" in by[u]["basis"]


def test_every_mapped_unit_is_blocked_by_the_gate():
    reg = load_registry()
    units = list(FX_SOURCE_UNITS.values()) + [fx_unit(f"fred:{s}") for s in _FRED_FX] + [NAV_SOURCE_UNITS["morningstar"]]
    for u, (ok, _why) in check_units(units, reg).items():
        assert ok is False, u


def test_nav_yahoo_chart_label_maps_to_the_restricted_yahoo_nav_unit_and_stays_blocked():
    """O1 N-2：NAV 路徑的 `yahoo_chart` 標籤不得落到 unlisted；映射到 yahoo_finance:nav（tos_restricted）＝只會擋，不放行。"""
    from shared.license_units import nav_unit
    assert nav_unit("yahoo_chart") == "yahoo_finance:nav"
    ok, why = check_units([nav_unit("yahoo_chart")])["yahoo_finance:nav"]
    assert ok is False and "tos_restricted" in why

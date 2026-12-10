"""BL-0211／BL-0061：幣別碼須在 ISO 4217 白名單（單一來源 shared/iso4217.py）；XYZ／小寫／空白／None 一律未知。"""
import pytest

from shared.iso4217 import ISO_4217_CODES, is_valid_ccy, known_or_empty
from shared.data_quality import normalize_iso_ccy


def test_whitelist_basics_and_pins():
    for c in ("TWD", "USD", "EUR", "JPY", "CNY", "HKD", "GBP", "AUD", "SGD", "CHF", "ZAR", "BRL", "INR"):
        assert is_valid_ccy(c), c
    assert len(ISO_4217_CODES) == len(set(ISO_4217_CODES)) and all(len(c) == 3 and c.isupper() for c in ISO_4217_CODES)
    assert 150 <= len(ISO_4217_CODES) <= 190      # 計數釘：增刪須同步改本檔


@pytest.mark.parametrize("bad", ["XYZ", "ABC", "RMB", "NTD", "usd", " USD", "US", "USDD", "", None, 840, "美元"])
def test_is_valid_ccy_rejects(bad):
    assert not is_valid_ccy(bad)


@pytest.mark.parametrize("raw,expect", [("usd", "USD"), (" twd ", "TWD"), ("XYZ", ""), ("ABC", ""), ("", ""), (None, ""),
                                        ("RMB", ""), ("CNH", "CNH"), ("美元", "")])
def test_known_or_empty_and_normalize_iso_ccy(raw, expect):
    assert known_or_empty(raw) == expect
    assert normalize_iso_ccy(raw) == expect


def test_all_validation_sites_share_the_same_whitelist():
    from services.v2_tables.contract import _is_iso_4217
    from services.v2_tables.nav_dividend import _iso_ccy
    from services.v2_tables.market_indicator import _require_iso_ccy
    assert _is_iso_4217("USD") and not _is_iso_4217("XYZ")
    assert _iso_ccy("USD") == "USD" and _iso_ccy("XYZ") is None and _iso_ccy("usd") is None
    assert _require_iso_ccy("EUR") == "EUR"
    with pytest.raises(ValueError):
        _require_iso_ccy("XYZ")

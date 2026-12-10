"""BL-0211／BL-0061：幣別碼須在 ISO 4217 白名單（單一來源 shared/iso4217.py）；XYZ／小寫／空白／None 一律未知。

範圍（GPT #1296 c7576682714 拆片）：本檔只驗**純模組**（第 1 層：合法代碼辨識）與 ccy_relation／diagnose_ccy 的負控；
舊 UI／nav store／FX／正式金融與 schema 的 consumer 改接在 `claude/ccy-whitelist-consumers`（離線備料，待原 Gate）。
"""
import pytest

from shared.iso4217 import (ISO_4217_CODES, ccy_relation, diagnose_ccy, is_valid_ccy, known_or_empty)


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
def test_known_or_empty(raw, expect):
    assert known_or_empty(raw) == expect


@pytest.mark.parametrize("a,b", [("RMB", "RMB"), ("XYZ", "XYZ"), ("NTD", "NTD"), ("RMB", "CNY"), ("NTD", "TWD"),
                                 ("USD", "XYZ"), (None, "USD"), ("", ""), ("美元", "美元")])
def test_unknown_never_matches_even_when_strings_equal(a, b):
    """未知同碼負控：RMB/RMB、XYZ/XYZ 不證明同幣別；單邊未知不宣稱確定衝突（皆 unknown）。"""
    assert ccy_relation(a, b) == "unknown"


def test_relation_known_pairs_and_cnh_not_collapsed_into_cny():
    assert ccy_relation("USD", "usd") == "match" and ccy_relation("TWD", "TWD") == "match"   # 真同幣別 = match
    assert ccy_relation("USD", "TWD") == "mismatch"
    assert ccy_relation("CNH", "CNH") == "match"
    assert ccy_relation("CNH", "CNY") == "mismatch"           # 不得收斂、不共用匯率
    assert known_or_empty("CNH") == "CNH" and known_or_empty("CNY") == "CNY"


def test_diagnose_keeps_raw_and_does_not_map_aliases():
    d = diagnose_ccy("RMB")
    assert d["raw"] == "RMB" and d["code"] == "" and d["status"] == "unknown" and "不映射" in d["reason"]
    assert diagnose_ccy(" usd ")["code"] == "USD" and diagnose_ccy(" usd ")["status"] == "known"
    c = diagnose_ccy("cnh")
    assert c["code"] == "CNH" and c["status"] == "offshore_extra" and "CNY" in c["reason"]
    assert diagnose_ccy(None)["status"] == "unknown" and diagnose_ccy(None)["raw"] is None


@pytest.mark.parametrize("sneaky", ["ſEK", "ıDR", "ＵＳＤ", "US\u0130", "ſek", "usd\u200b"])
def test_non_ascii_lookalikes_are_unknown_not_folded_by_upper(sneaky):
    """"ſEK".upper()＝"SEK"、"ıDR".upper()＝"IDR"：須先對原字串判 ASCII，非 ASCII 一律 unknown（不得被判為 known／match）。"""
    assert known_or_empty(sneaky) == ""
    d = diagnose_ccy(sneaky)
    assert d["code"] == "" and d["status"] == "unknown" and d["raw"] == sneaky
    assert ccy_relation(sneaky, "SEK") == "unknown" and ccy_relation("IDR", sneaky) == "unknown"

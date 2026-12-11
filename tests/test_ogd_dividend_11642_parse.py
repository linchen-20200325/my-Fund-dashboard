"""11642 配息資料集離線解析候選：合成 CSV fixture；零取數。"""
from __future__ import annotations

import ast
import math
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from repositories.fund import ogd_dividend_11642 as m

TODAY = date(2026, 12, 11)
NOW = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)
HEAD = "資料日期,基金總代理名稱,境外基金機構,基金代碼,基金名稱,基金幣別,配息基準日,除息日,單位數,配息發放日,配息頻率,可分配淨利益/配息,本金/配息"


def csv_of(*rows: str, head: str = HEAD) -> str:
    return "\n".join([head, *rows]) + "\n"


def row(code="X001", ccy="USD", ex="2026-11-30", pay="2026-12-05", inc="0.5", pri="0", units="1000"):
    return f"2026-12-01,代理甲,機構乙,{code},合成基金,{ccy},2026-11-28,{ex},{units},{pay},月,{inc},{pri}"


def parse(text):
    return m.parse_dividend_csv(text, today=TODAY, fetched_at=NOW)


def test_happy_path_maps_schema_and_class_unknown():
    r = parse(csv_of(row()))
    assert r.fatal is None and not r.rejects and not r.notes
    (e,) = r.events
    assert e["fund_code"] == "X001" and e["ex_date"] == "2026-11-30" and e["pay_date"] == "2026-12-05"
    assert e["amount"] == 0.5 and e["currency"] == "USD" and e["div_kind"] == "income"
    assert e["share_class"] is None and e["share_class_status"] == "class_unknown"
    assert e["class_reason"] == "share_class_unknown"
    assert e["amount_basis"] == "unverified"
    assert e["fetched_at"] == NOW


def test_class_never_guessed_from_name():
    r = parse(csv_of(row().replace("合成基金", "合成基金A類型(月配)")))
    assert r.events[0]["share_class"] is None


@pytest.mark.parametrize("raw,exp", [
    ("2026-11-30", date(2026, 11, 30)), ("2026/1/5", date(2026, 1, 5)), ("20261130", date(2026, 11, 30)),
    ("115/11/30", date(2026, 11, 30)), ("1151130", date(2026, 11, 30)),
])
def test_parse_date_accepted(raw, exp):
    assert m.parse_date(raw) == exp


@pytest.mark.parametrize("raw", ["", "  ", "2026-02-30", "2026-13-01", "abc", "26-11-30", None, 20261130, "0000-00-00"])
def test_parse_date_rejected(raw):
    assert m.parse_date(raw) is None


def test_invalid_ex_date_rejected_with_reason():
    r = parse(csv_of(row(ex="2026-02-30"), row(code="X002", ex="")))
    assert not r.events
    assert r.rejects == [(2, "dividend_ex_date_missing"), (3, "dividend_ex_date_missing")]


def test_ex_date_future_and_ancient_rejected_today_accepted():
    r = parse(csv_of(row(ex="2026-12-12"), row(code="B", ex="1899-12-31"), row(code="C", ex="2026-12-11"),
                     row(code="D", ex="1900-01-01")))
    assert [e["fund_code"] for e in r.events] == ["C", "D"]
    assert r.rejects == [(2, "dividend_ex_date_out_of_range"), (3, "dividend_ex_date_out_of_range")]


def test_invalid_pay_date_is_missing_with_note_not_zero_or_ex():
    r = parse(csv_of(row(pay="待定")))
    assert r.events[0]["pay_date"] is None
    assert r.notes == [(2, "dividend_pay_date_missing")]


@pytest.mark.parametrize("inc,pri", [
    ("nan", "0"), ("inf", "0"), ("-inf", "0"), ("-0.1", "0"), ("0", "-1"), ("abc", "0"),
    ("0", "0"), ("", ""), ("", "0"), ("0", ""), ("1e999", "0"), ("-0.1", "0.5"), ("0.5", "-0.1"),
])
def test_bad_amount_rejected(inc, pri):
    r = parse(csv_of(row(inc=inc, pri=pri)))
    assert not r.events and r.rejects == [(2, "dividend_amount_invalid")]


def test_blank_one_side_is_missing_not_zero_but_other_positive_ok():
    r = parse(csv_of(row(inc="", pri="0.3")))
    (e,) = r.events
    assert e["income_amount"] is None and e["principal_amount"] == 0.3 and e["div_kind"] == "principal"


def test_mixed_income_and_principal_is_unknown_kind_and_sum():
    (e,) = parse(csv_of(row(inc="0.2", pri="0.3"))).events
    assert e["div_kind"] == "unknown" and math.isclose(e["amount"], 0.5)


def test_thousands_separator_accepted():
    (e,) = parse(csv_of('2026-12-01,a,b,X001,n,USD,2026-11-28,2026-11-30,1,2026-12-05,月,"1,234.5",0')).events
    assert e["amount"] == 1234.5


@pytest.mark.parametrize("ccy", ["", "美元", "US", "USDX", "12A", "$"])
def test_currency_not_iso_rejected_not_defaulted(ccy):
    r = parse(csv_of(row(ccy=ccy)))
    assert not r.events and r.rejects == [(2, "dividend_currency_unknown")]


def test_currency_lowercase_normalised():
    assert parse(csv_of(row(ccy=" usd "))).events[0]["currency"] == "USD"


def test_fund_code_missing_rejected():
    r = parse(csv_of(row(code="  ")))
    assert r.rejects == [(2, "dividend_fund_code_missing")]


def test_header_missing_required_column_is_fatal():
    for col in m.REQUIRED_COLUMNS:
        head = ",".join(c for c in HEAD.split(",") if c != col)
        r = parse(head + "\n1,2\n")
        assert r.fatal == "dividend_header_missing" and not r.events


@pytest.mark.parametrize("bad", [None, "", "   ", 123, b"abc"])
def test_input_invalid_fatal(bad):
    assert parse(bad).fatal == "dividend_input_invalid"


@pytest.mark.parametrize("fa", [None, "2026-12-11", datetime(2026, 12, 11)])
def test_fetched_at_must_be_tz_aware(fa):
    r = m.parse_dividend_csv(csv_of(row()), today=TODAY, fetched_at=fa)
    assert r.fatal == "dividend_fetched_at_invalid" and not r.events


def test_today_must_be_date_not_datetime():
    r = m.parse_dividend_csv(csv_of(row()), today=datetime(2026, 12, 11), fetched_at=NOW)
    assert r.fatal == "dividend_input_invalid"


def test_bom_and_short_rows_and_blank_lines():
    text = "﻿" + csv_of("", row(), "X002,USD")
    r = parse(text)
    assert [e["fund_code"] for e in r.events] == ["X001"]
    assert r.rejects  # 短列缺欄 ⇒ 拒（不補 0）


def test_duplicate_identical_deduped_conflict_rejected():
    r = parse(csv_of(row(), row()))
    assert len(r.events) == 1 and not r.rejects
    r2 = parse(csv_of(row(inc="0.5"), row(inc="0.6")))
    assert not r2.events and r2.rejects == [(2, "dividend_duplicate_conflict"), (3, "dividend_duplicate_conflict")]


def test_same_code_other_currency_not_conflict():
    r = parse(csv_of(row(ccy="USD"), row(ccy="EUR", inc="0.6")))
    assert len(r.events) == 2


def test_row_cap_fatal(monkeypatch):
    monkeypatch.setattr(m, "MAX_ROWS", 2)
    assert parse(csv_of(row(code="A"), row(code="B"), row(code="C"))).fatal == "dividend_too_many_rows"


def test_events_sorted_deterministic():
    r = parse(csv_of(row(code="B"), row(code="A")))
    assert [e["fund_code"] for e in r.events] == ["A", "B"]


def test_min_valid_date_matches_v2_table_ssot():
    from services.v2_tables import nav_dividend
    assert m.MIN_VALID_DATE == nav_dividend.MIN_VALID_DATE


def test_reason_codes_match_p1_vocabulary():
    assert m.R_CLASS_UNKNOWN == "share_class_unknown"
    assert m.R_CCY_UNKNOWN == "dividend_currency_unknown"
    assert m.R_AMOUNT_INVALID == "dividend_amount_invalid"
    assert m.R_EX_DATE_MISSING == "dividend_ex_date_missing"


def test_module_is_pure_no_network_io_clock_imports_and_zero_callers():
    src = Path(m.__file__).read_text(encoding="utf-8")
    mods = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    assert not mods & {"requests", "urllib", "http", "socket", "subprocess", "os", "pathlib", "time", "shutil"}
    assert "now(" not in src and "today(" not in src
    root = Path(__file__).resolve().parent.parent
    for p in root.rglob("*.py"):
        if "tests" in p.parts or p.name == "ogd_dividend_11642.py" or ".git" in p.parts:
            continue
        assert "ogd_dividend_11642" not in p.read_text(encoding="utf-8", errors="ignore"), p
    reg = (root / "config" / "source_license.json").read_text(encoding="utf-8")
    assert "11642" not in reg

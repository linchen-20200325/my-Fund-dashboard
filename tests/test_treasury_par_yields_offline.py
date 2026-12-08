"""`repositories/macro/treasury.py` 純解析的離線測試（B｜r128／r07 下一產品垂直切片；隔離 scratch 候選）。

只用**內嵌全合成**的 Atom／OData fixture（數值刻意取 1.11／2.22 起的假值，不像真行情，也不是任何真值）；零網路、零檔案 I/O（只讀 repo 內被測原始碼文字做 AST 守衛）。
下游對拍用**真的** `services.v2_tables.market_view.fred_yield_domain_from_l1`（純函式，不改它）：驗證本檔輸出能被既有 FRED 殖利率 domain 契約原樣消費。
"""
from __future__ import annotations

import ast
import datetime as dt
import importlib.util
import math
import pathlib
import socket
import sys
import types
from collections.abc import Mapping

import pytest

from repositories.macro import treasury as T
from services.v2_tables import market_view as MV

SRC = pathlib.Path(T.__file__)
UTC = dt.timezone.utc
FETCHED = dt.datetime(2026, 11, 30, 14, 40, 0, tzinfo=UTC)
NAIVE = dt.datetime(2026, 11, 30, 14, 40)  # noqa: DTZ001  刻意不帶時區的負控輸入
NS = ('xmlns="http://www.w3.org/2005/Atom" xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices" '
      'xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata"')


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network attempted")

    monkeypatch.setattr(socket.socket, "connect", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    monkeypatch.setattr(socket, "getaddrinfo", boom)


def entry(date="2026-11-02T00:00:00", y2="1.11", y10="2.22", *, y2_null=False, y10_null=False, extra=""):
    parts = []
    if date is not None:
        parts.append(f'<d:NEW_DATE m:type="Edm.DateTime">{date}</d:NEW_DATE>')
    if y2_null:
        parts.append('<d:BC_2YEAR m:type="Edm.Double" m:null="true" />')
    elif y2 is not None:
        parts.append(f'<d:BC_2YEAR m:type="Edm.Double">{y2}</d:BC_2YEAR>')
    if y10_null:
        parts.append('<d:BC_10YEAR m:type="Edm.Double" m:null="true" />')
    elif y10 is not None:
        parts.append(f'<d:BC_10YEAR m:type="Edm.Double">{y10}</d:BC_10YEAR>')
    return f'<entry><content type="application/xml"><m:properties><d:Id m:type="Edm.Int32">1</d:Id>{"".join(parts)}{extra}</m:properties></content></entry>'


def feed(*entries, head='<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n'):
    return f"{head}<feed {NS}>{''.join(entries)}</feed>"


def good3():
    return feed(entry("2026-11-02T00:00:00", "1.11", "2.22"), entry("2026-11-03T00:00:00", "1.12", "2.23"), entry("2026-11-04T00:00:00", "1.13", "2.24"))


def parse(x, at=FETCHED):
    return T.parse_treasury_par_yields(x, fetched_at=at)


def domain_of(col, result, label="Treasury(test)"):
    frame, err = result[col]
    return MV.fred_yield_domain_from_l1("us10y" if col == "BC_10YEAR" else "us2y", frame, err, source_label=label)


# ───────────────────────── 正控：兩個獨立序列、欄位契約、來源標籤 ─────────────────────────
def test_two_independent_series_with_the_l1_frame_contract():
    r = parse(good3())
    assert set(r) == {"BC_2YEAR", "BC_10YEAR"}
    f2, e2 = r["BC_2YEAR"]
    f10, e10 = r["BC_10YEAR"]
    assert e2 is None and e10 is None
    assert list(f2.columns) == ["date", "value", "source", "fetched_at"] == list(f10.columns)
    assert f2["value"].tolist() == [1.11, 1.12, 1.13] and f10["value"].tolist() == [2.22, 2.23, 2.24]
    assert str(f2["value"].dtype) == "float64" and str(f2["date"].dtype).startswith("datetime64")
    assert [d.date().isoformat() for d in f2["date"]] == ["2026-11-02", "2026-11-03", "2026-11-04"]
    assert set(f2["fetched_at"]) == {"2026-11-30T14:40:00+00:00"}                     # 明示取得時間（UTC、有時區），整欄同值
    assert set(f2["source"]) == {"U.S. Treasury Daily Par Yield Curve:BC_2YEAR"} and set(f10["source"]) == {"U.S. Treasury Daily Par Yield Curve:BC_10YEAR"}


def test_source_label_never_impersonates_fred():
    for bad in ("FRED", "fred", "DGS", "stlouisfed"):
        assert bad.lower() not in T.TREASURY_SOURCE.lower()
    r = parse(good3())
    assert all("fred" not in s.lower() for s in r["BC_2YEAR"][0]["source"])


def test_a_series_failing_does_not_affect_the_other():
    x = feed(entry("2026-11-02T00:00:00", "1.11", "x"), entry("2026-11-03T00:00:00", "1.12", "2.23"))
    r = parse(x)
    assert r["BC_2YEAR"][0]["value"].tolist() == [1.11, 1.12]
    assert math.isnan(r["BC_10YEAR"][0]["value"].iloc[0]) and r["BC_10YEAR"][0]["value"].iloc[1] == 2.23


def test_fetched_at_in_another_timezone_is_normalised_to_utc():
    at = dt.datetime(2026, 11, 30, 22, 40, tzinfo=dt.timezone(dt.timedelta(hours=8)))
    assert set(parse(good3(), at)["BC_2YEAR"][0]["fetched_at"]) == {"2026-11-30T14:40:00+00:00"}


# ───────────────────────── 與既有 FRED 殖利率 domain 契約對拍（真函式，不改它） ─────────────────────────
def test_consumer_contract_accepts_the_parser_output_unchanged():
    d = domain_of("BC_10YEAR", parse(good3()))
    assert d["status"] == MV.STATE_OK and d["reason"] is None
    assert [p["value_num"] for p in d["points"]] == [2.22, 2.23, 2.24] and d["points"][0]["obs_date"] == "2026-11-02"
    assert d["source"] == "Treasury(test)" and d["fetched_at"] == "2026-11-30T14:40:00+00:00"


def test_zero_and_negative_are_valid_observations_and_kept():
    r = parse(feed(entry("2026-11-02T00:00:00", "0.00", "-0.25"), entry("2026-11-03T00:00:00", "-1.50", "0")))
    d2, d10 = domain_of("BC_2YEAR", r), domain_of("BC_10YEAR", r)
    assert [p["value_num"] for p in d2["points"]] == [0.0, -1.5] and [p["value_num"] for p in d10["points"]] == [-0.25, 0.0]
    assert d2["status"] == MV.STATE_OK and d2["reason"] is None


@pytest.mark.parametrize("bad", ["", "   ", "N/A", "nan", "NaN", "inf", "-inf", "Infinity", "1,234", "1e3", "+1.1", "1.", ".5", "4.69%", "４.６", "abc", "--1", "0x10"])
def test_non_decimal_or_non_finite_values_are_missing_never_zero(bad):
    r = parse(feed(entry("2026-11-02T00:00:00", "1.11", "2.22"), entry("2026-11-03T00:00:00", bad, "2.23")))
    f2, _ = r["BC_2YEAR"]
    assert f2["value"].iloc[0] == 1.11 and math.isnan(f2["value"].iloc[1])
    d = domain_of("BC_2YEAR", r)
    assert [p["value_num"] for p in d["points"]] == [1.11] and d["reason"]                  # 下游計入略過數（有說明）、不寫入、不補 0
    assert all(p["value_num"] != 0 for p in d["points"])


def test_null_marker_and_missing_element_are_missing_not_zero():
    x = feed(entry("2026-11-02T00:00:00", "1.11", "2.22"), entry("2026-11-03T00:00:00", y2_null=True, y10="2.23"), entry("2026-11-04T00:00:00", y2=None, y10="2.24"))
    f2, e2 = parse(x)["BC_2YEAR"]
    assert e2 is None and f2["value"].iloc[0] == 1.11 and f2["value"].iloc[1:].isna().all()
    d = domain_of("BC_2YEAR", parse(x))
    assert [p["value_num"] for p in d["points"]] == [1.11] and d["reason"]                 # 兩筆缺值被略過且有說明


def test_duplicate_observation_days_are_kept_raw_and_dropped_together_downstream():
    x = feed(entry("2026-11-02T00:00:00", "1.11", "2.22"), entry("2026-11-03T00:00:00", "1.12", "2.23"), entry("2026-11-03T00:00:00", "9.99", "8.88"))
    f2, _ = parse(x)["BC_2YEAR"]
    assert f2["value"].tolist() == [1.11, 1.12, 9.99]                                      # 不隨便挑一列：全部原樣保留
    d = domain_of("BC_2YEAR", parse(x))
    assert [p["obs_date"] for p in d["points"]] == ["2026-11-02"] and d["reason"]           # 重複日整日不寫、計入略過


def test_future_observation_after_fetch_day_is_dropped_downstream():
    x = feed(entry("2026-11-27T00:00:00", "1.11", "2.22"), entry("2026-12-01T00:00:00", "1.12", "2.23"))
    d = domain_of("BC_2YEAR", parse(x))
    assert [p["obs_date"] for p in d["points"]] == ["2026-11-27"] and d["reason"]


@pytest.mark.parametrize("bad", [None, "", "not-a-date", "2026-13-01T00:00:00", "2026-02-30T00:00:00", "2026-11-02T12:00:00", "20261102", "2026-11-02T00:00:00Z", "11/02/2026", "２０２６-11-02T00:00:00"])
def test_bad_or_missing_dates_become_undated_rows_and_are_skipped_downstream(bad):
    x = feed(entry("2026-11-02T00:00:00", "1.11", "2.22"), entry(bad, "1.12", "2.23"))
    f2, e2 = parse(x)["BC_2YEAR"]
    assert e2 is None and len(f2) == 2 and f2["date"].isna().sum() == 1 and f2["date"].iloc[-1] is pd_nat()   # 缺日列放最後
    d = domain_of("BC_2YEAR", parse(x))
    assert [p["obs_date"] for p in d["points"]] == ["2026-11-02"] and d["reason"]


def pd_nat():
    import pandas as pd
    return pd.NaT


def test_rows_are_sorted_oldest_first_and_stably():
    x = feed(entry("2026-11-04T00:00:00", "1.13", "2.24"), entry("2026-11-02T00:00:00", "1.11", "2.22"), entry("2026-11-03T00:00:00", "1.12", "2.23"))
    assert parse(x)["BC_2YEAR"][0]["value"].tolist() == [1.11, 1.12, 1.13]


def test_holiday_gaps_are_just_absent_rows_never_filled():
    x = feed(entry("2026-11-10T00:00:00", "1.11", "2.22"), entry("2026-11-12T00:00:00", "1.12", "2.23"))      # 11/11 無列
    f2, _ = parse(x)["BC_2YEAR"]
    assert [d.date().isoformat() for d in f2["date"]] == ["2026-11-10", "2026-11-12"]
    assert [p["obs_date"] for p in domain_of("BC_2YEAR", parse(x))["points"]] == ["2026-11-10", "2026-11-12"]


# ───────────────────────── 文件層：明確 error、空表、不補值 ─────────────────────────
@pytest.mark.parametrize("doc,why", [
    ("", T.ERR_NOT_XML), ("not xml at all", T.ERR_NOT_XML), ("<feed><entry></feed>", T.ERR_NOT_XML), (None, T.ERR_NOT_XML), (123, T.ERR_NOT_XML),
    ("<rss></rss>", T.ERR_BAD_ROOT), (f"<feed {NS}></feed>", T.ERR_NO_ENTRIES), (f"<feed {NS}><title>x</title></feed>", T.ERR_NO_ENTRIES),
    (feed(entry(None, "1.11", "2.22")), T.ERR_NO_DATE_COLUMN)])
def test_document_level_problems_return_named_errors_with_empty_frames(doc, why):
    r = parse(doc)
    for col in T.SERIES_COLUMNS:
        frame, err = r[col]
        assert err == why and len(frame) == 0 and list(frame.columns) == ["date", "value", "source", "fetched_at"]
        d = domain_of(col, r)
        assert d["status"] == MV.STATE_ERROR and d["points"] == []                         # 下游＝系統錯誤、沒有任何點、沒有 0


def test_a_series_column_absent_from_every_entry_is_a_named_error_only_for_that_series():
    r = parse(feed(entry("2026-11-02T00:00:00", "1.11", None), entry("2026-11-03T00:00:00", "1.12", None)))
    assert r["BC_2YEAR"][1] is None and r["BC_10YEAR"][1] == f"{T.ERR_SERIES_MISSING}:BC_10YEAR" and len(r["BC_10YEAR"][0]) == 0
    assert domain_of("BC_10YEAR", r)["status"] == MV.STATE_ERROR and domain_of("BC_2YEAR", r)["status"] == MV.STATE_OK


def test_size_and_entry_limits():
    big = "<!-- " + "x" * (T.MAX_XML_BYTES + 1) + " -->"
    assert parse(feed(entry()) + big)["BC_2YEAR"][1] == T.ERR_TOO_LARGE
    many = feed(*[entry(f"2026-01-{(i % 28) + 1:02d}T00:00:00", "1.11", "2.22") for i in range(T.MAX_ENTRIES + 1)])
    assert len(many.encode()) < T.MAX_XML_BYTES and parse(many)["BC_2YEAR"][1] == T.ERR_TOO_MANY
    ok = feed(*[entry(f"2026-01-{(i % 28) + 1:02d}T00:00:00", "1.11", "2.22") for i in range(T.MAX_ENTRIES)])
    assert parse(ok)["BC_2YEAR"][1] is None


# ───────────────────────── 安全：禁止 DTD／實體 ─────────────────────────
@pytest.mark.parametrize("payload", [
    '<!DOCTYPE feed [<!ENTITY a "x">]>', '<!doctype feed SYSTEM "file:///etc/passwd">', '<!DocType  feed>', '< !DOCTYPE feed>',
    '<!ENTITY x "y">', '<!ELEMENT feed ANY>', '<!ATTLIST feed a CDATA #IMPLIED>', '<!\nDOCTYPE feed>'])
def test_dtd_and_entity_declarations_are_rejected_before_parsing(payload):
    x = f'<?xml version="1.0"?>\n{payload}\n<feed {NS}>{entry()}</feed>'
    for col in T.SERIES_COLUMNS:
        assert parse(x)[col][1] == T.ERR_DTD and len(parse(x)[col][0]) == 0
    assert parse(x.encode("utf-8"))["BC_2YEAR"][1] == T.ERR_DTD


def test_billion_laughs_and_external_entity_never_expand_or_read_files(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("SECRET-MARKER-123", encoding="utf-8")
    laughs = ('<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">'
              '<!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;">]>' f'<feed {NS}>{entry(extra="<d:X>&lol3;</d:X>")}</feed>')
    external = f'<?xml version="1.0"?><!DOCTYPE f [<!ENTITY x SYSTEM "file://{secret}">]><feed {NS}>{entry(extra="<d:X>&x;</d:X>")}</feed>'
    for doc in (laughs, external):
        r = parse(doc)
        assert r["BC_2YEAR"][1] == T.ERR_DTD and "SECRET-MARKER-123" not in repr(r)


def test_undeclared_entity_reference_is_a_parse_error_not_an_expansion():
    r = parse(feed(entry(extra="<d:X>&undefined;</d:X>")))
    assert r["BC_2YEAR"][1] == T.ERR_NOT_XML


# ───────────────────────── fetched_at：無時區 fail-closed，不補現在時間 ─────────────────────────
@pytest.mark.parametrize("bad,exc", [(NAIVE, ValueError), ("2026-11-30T14:40:00Z", TypeError), (None, TypeError), (dt.date(2026, 11, 30), TypeError),
                                      (1.7e9, TypeError)])
def test_fetched_at_must_be_a_timezone_aware_datetime(bad, exc):
    with pytest.raises(exc):
        parse(good3(), bad)


def test_fetched_at_is_a_required_keyword_argument():
    with pytest.raises(TypeError):
        T.parse_treasury_par_yields(good3())                                                # type: ignore[call-arg]
    with pytest.raises(TypeError):
        T.parse_treasury_par_yields(good3(), FETCHED)                                       # type: ignore[misc]


# ───────────────────────── 輸入形態與決定性 ─────────────────────────
def test_str_with_encoding_declaration_bytes_and_bytearray_are_all_accepted_and_equal():
    s = good3()
    a, b, c = parse(s), parse(s.encode("utf-8")), parse(bytearray(s.encode("utf-8")))
    for col in T.SERIES_COLUMNS:
        assert a[col][0].equals(b[col][0]) and a[col][0].equals(c[col][0]) and a[col][1] is None


def test_non_utf8_bytes_are_a_named_error_and_input_is_not_mutated():
    assert parse(b'<?xml version="1.0" encoding="utf-8"?><feed>\xff\xfe</feed>')["BC_2YEAR"][1] == T.ERR_NOT_XML
    raw = bytearray(good3().encode())
    before = bytes(raw)
    parse(raw)
    assert bytes(raw) == before


def test_deterministic_and_no_shared_state_between_calls():
    r1, r2 = parse(good3()), parse(good3())
    assert all(r1[c][0].equals(r2[c][0]) for c in T.SERIES_COLUMNS)
    r1["BC_2YEAR"][0].loc[0, "value"] = 99.0
    assert parse(good3())["BC_2YEAR"][0]["value"].iloc[0] == 1.11


# ───────────────────────── 靜態守衛：純解析、無 I/O、無 URL、不冒 FRED ─────────────────────────
def test_module_has_no_io_network_urls_or_assert():
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert imported <= {"__future__", "datetime", "math", "re", "xml", "typing", "pandas"}, imported
    calls = {getattr(n.func, "attr", getattr(n.func, "id", "")) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert not calls & {"open", "read", "write", "urlopen", "fetch_url", "connect", "system", "popen", "getenv", "now", "utcnow", "today", "sleep"}, calls
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and ("http://" in n.value or "https://" in n.value)]
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in ("environ", "getenv")]
    for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        assert not any(isinstance(x, ast.Assert) for x in ast.walk(fn)), fn.name
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith(("infra", "shared", "services", "ui", "streamlit"))]


# ───────────────────────── 變異（拿掉守衛即放行；來源字串現編，不落盤）─────────────────────────
def _mutant(pairs, name):
    src = SRC.read_text(encoding="utf-8")
    for old, new in pairs:
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    mod = types.ModuleType(name)
    mod.__dict__["__file__"] = str(SRC)
    sys.modules[name] = mod
    try:
        exec(compile(src, name, "exec"), mod.__dict__)                # noqa: S102
    finally:
        sys.modules.pop(name, None)
    return mod


def test_mutation_without_the_dtd_guard_lets_a_declared_entity_expand():
    mut = _mutant([("    if _DTD_RE.search(text):\n        return _document_error(ERR_DTD)", "    if False:\n        return _document_error(ERR_DTD)")], "mut_tr_dtd")
    x = f'<?xml version="1.0"?><!DOCTYPE f [<!ENTITY lol "EXPANDED">]><feed {NS}>{entry(extra="<d:X>&lol;</d:X>")}</feed>'
    assert mut.parse_treasury_par_yields(x, fetched_at=FETCHED)["BC_2YEAR"][1] is None            # 變異版：實體被接受並展開
    assert parse(x)["BC_2YEAR"][1] == T.ERR_DTD


def test_mutation_without_the_finite_check_turns_inf_into_a_number():
    mut = _mutant([("    return v if math.isfinite(v) else math.nan", "    return v")], "mut_tr_fin")
    big = "9" * 400                                                                         # 十進位字串可溢位成 inf
    r = mut.parse_treasury_par_yields(feed(entry("2026-11-02T00:00:00", big, "2.22")), fetched_at=FETCHED)
    assert math.isinf(r["BC_2YEAR"][0]["value"].iloc[0])
    assert math.isnan(parse(feed(entry("2026-11-02T00:00:00", big, "2.22")))["BC_2YEAR"][0]["value"].iloc[0])


def test_mutation_without_the_tz_check_accepts_a_naive_fetch_time():
    mut = _mutant([("    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:\n        raise ValueError(\"fetched_at 必須帶時區；不以現在時間補\")\n", "")], "mut_tr_tz")
    mut.parse_treasury_par_yields(good3(), fetched_at=NAIVE)                                      # 變異版不拒
    with pytest.raises(ValueError):
        parse(good3(), NAIVE)


def test_mutation_filling_missing_values_with_zero_is_caught():
    mut = _mutant([("        return math.nan\n    s = text.strip()", "        return 0.0\n    s = text.strip()")], "mut_tr_zero")
    x = feed(entry("2026-11-02T00:00:00", "1.11", "2.22"), entry("2026-11-03T00:00:00", y2=None, y10="2.23"))      # 第二列沒有 BC_2YEAR 元素
    assert mut.parse_treasury_par_yields(x, fetched_at=FETCHED)["BC_2YEAR"][0]["value"].tolist() == [1.11, 0.0]     # 變異版：缺值被補成 0
    assert math.isnan(parse(x)["BC_2YEAR"][0]["value"].iloc[1])


def test_mutation_with_unicode_digit_regex_accepts_fullwidth_numbers():
    mut = _mutant([('_NUM_RE = re.compile(r"^-?[0-9]+(?:\\.[0-9]+)?$")', '_NUM_RE = re.compile(r"^-?\\d+(?:\\.\\d+)?$")')], "mut_tr_digit")
    r = mut.parse_treasury_par_yields(feed(entry("2026-11-02T00:00:00", "４.６", "2.22")), fetched_at=FETCHED)
    assert r["BC_2YEAR"][0]["value"].iloc[0] == 4.6                                         # 變異版：全形數字被當成 4.6
    assert math.isnan(parse(feed(entry("2026-11-02T00:00:00", "４.６", "2.22")))["BC_2YEAR"][0]["value"].iloc[0])


# ───────────────────────── MF-P-TSY-1：非 UTF-8 編碼不得繞過 DTD／實體守衛 ─────────────────────────
ENTITY_DOC = f'<?xml version="1.0" encoding="{{enc}}"?><!DOCTYPE feed [<!ENTITY a "4.9">]><feed {NS}>{{body}}</feed>'
BODY_ENTITY = entry("2026-11-02T00:00:00", "&a;", "2.22")


def _enc(text, codec):
    return text.encode(codec)


@pytest.mark.parametrize("codec,declared", [("utf-16", "utf-16"), ("utf-16-le", "utf-16"), ("utf-16-be", "utf-16"), ("utf-16", "UTF-16"), ("utf-32", "utf-32"), ("utf-32-le", "utf-32"),
                                            ("utf-32-be", "utf-32"), ("utf-16-le", "utf-8"), ("utf-16-be", "utf-8"), ("utf-32-le", "utf-8"), ("cp037", "cp037"), ("cp037", "utf-8"),
                                            ("cp500", "cp500")])
def test_non_utf8_encodings_with_entities_are_rejected_not_expanded(codec, declared):
    doc = ENTITY_DOC.format(enc=declared, body=BODY_ENTITY)
    r = parse(_enc(doc, codec))
    for col in T.SERIES_COLUMNS:
        frame, err = r[col]
        assert err in (T.ERR_NOT_XML, T.ERR_DTD) and len(frame) == 0, (codec, declared, err)
    assert "4.9" not in repr(r)                                                              # 實體內容（4.9）從未成為取用值


@pytest.mark.parametrize("codec", ["utf-16", "utf-16-le", "utf-16-be", "utf-32", "utf-32-le", "utf-32-be", "cp037"])
def test_a_clean_document_in_a_non_utf8_encoding_is_also_refused_not_silently_parsed(codec):
    for body in (good3(), good3().replace("utf-8", codec.replace("_", "-"))):
        r = parse(_enc(body, codec))
        assert r["BC_2YEAR"][1] == T.ERR_NOT_XML and len(r["BC_2YEAR"][0]) == 0


@pytest.mark.parametrize("declared", ["ISO-8859-1", "latin-1", "windows-1252", "ascii", "utf-16", "UTF-7", "gb2312"])
def test_a_declared_non_utf8_encoding_is_refused_even_on_utf8_bytes(declared):
    x = good3().replace('encoding="utf-8"', f'encoding="{declared}"')
    assert parse(x)["BC_2YEAR"][1] == T.ERR_NOT_XML


@pytest.mark.parametrize("declared", ["utf-8", "UTF-8", "utf8", "Utf-8"])
def test_utf8_in_any_case_and_a_utf8_bom_are_accepted(declared):
    x = good3().replace('encoding="utf-8"', f'encoding="{declared}"')
    assert parse(x)["BC_2YEAR"][1] is None
    assert parse(b"\xef\xbb\xbf" + x.encode("utf-8"))["BC_2YEAR"][1] is None                 # UTF-8 BOM 照常接受
    assert parse(feed(entry("2026-11-02T00:00:00", "1.11", "2.22"), head=""))["BC_2YEAR"][1] is None      # 沒有 XML 宣告也接受


def test_entities_in_utf8_with_unicode_whitespace_or_case_variants_are_still_rejected():
    for decl in ('<!DOCTYPE feed [<!ENTITY a "4.9">]>', '<!doctype feed [<!entity a "4.9">]>', '<\u00a0!DOCTYPE feed>'):
        x = f'<?xml version="1.0"?>{decl}<feed {NS}>{BODY_ENTITY}</feed>'
        r = parse(x)
        assert r["BC_2YEAR"][1] in (T.ERR_DTD, T.ERR_NOT_XML) and "4.9" not in repr(r)


def test_nul_bytes_anywhere_are_refused():
    assert parse(good3().encode() + b"\x00")["BC_2YEAR"][1] == T.ERR_NOT_XML
    assert parse(good3().replace("1.11", "1.1\x001").encode())["BC_2YEAR"][1] == T.ERR_NOT_XML


def test_mutation_byte_level_ascii_guard_is_bypassed_by_utf16_and_the_fix_blocks_it():
    """舊版（MF-P-TSY-1）：對原始位元組做 ASCII 正規式——把守衛改回位元組版並拿掉 UTF-8／NUL／宣告檢查，UTF-16 即繞過並展開實體。"""
    mut = _mutant([('        text = raw.decode("utf-8")', '        text = raw.decode("latin-1")'),
                   ('    if "\\x00" in text:\n        return _document_error(ERR_NOT_XML)', "    pass"),
                   ("    if decl is not None and decl.group(1).strip().lower() not in _UTF8_NAMES:\n        return _document_error(ERR_NOT_XML)", "    pass")], "mut_tr_utf16")
    doc = _enc(ENTITY_DOC.format(enc="utf-16", body=BODY_ENTITY), "utf-16-le")
    r = mut.parse_treasury_par_yields(doc, fetched_at=FETCHED)
    assert r["BC_2YEAR"][1] is None and r["BC_2YEAR"][0]["value"].tolist() == [4.9]               # 變異版：實體被展開成取用值 4.9（P 的重現）
    assert parse(doc)["BC_2YEAR"][1] == T.ERR_NOT_XML


def test_mutation_without_the_nul_check_alone_still_lets_utf16le_through_the_text_guard():
    mut = _mutant([('    if "\\x00" in text:\n        return _document_error(ERR_NOT_XML)', "    pass"),
                   ("    if decl is not None and decl.group(1).strip().lower() not in _UTF8_NAMES:\n        return _document_error(ERR_NOT_XML)", "    pass")], "mut_tr_nul")
    doc = _enc(ENTITY_DOC.format(enc="utf-8", body=BODY_ENTITY), "utf-16-le")
    r = mut.parse_treasury_par_yields(doc, fetched_at=FETCHED)
    assert r["BC_2YEAR"][1] != T.ERR_DTD                                                         # 變異版：文字層守衛看不到被 NUL 隔開的 DOCTYPE
    assert parse(doc)["BC_2YEAR"][1] == T.ERR_NOT_XML


# ═════════════ 垂直切片：解析器 → 既有市場 adapter → 同 session 設定快照（合成替身；零網路；不改任何既有檔） ═════════════
# 目的（r07 #7301831758）：證明 2Y／10Y 各自的來源、觀測日、取得日、缺值與失敗被原樣帶到市場頁與設定頁的快照；0 不補、AI 不啟動、不同 session 不串。
# 接線事實（B 實測）：既有 `build_market_view` 的 US10Y／US2Y 兩個 domain **固定**是 FRED 路徑（要 FRED 金鑰、固定 FRED 來源標籤、`fetch_fred(series_id, key, n)` 縫），
# 所以「解析器輸出」不能直接走這條縫而不被標成 FRED——下方兩個 strict xfail 是**精確的最小接線缺口**，不是本檔的缺陷。
_spec = importlib.util.spec_from_file_location("treasury_chain_market_stubs", pathlib.Path(__file__).resolve().parent / "ui_v3" / "market_stubs.py")
ms = importlib.util.module_from_spec(_spec)                                                                              # 以路徑載入既有測試替身：不改 sys.path，不污染其他測試
_spec.loader.exec_module(ms)

from ui_v3.adapters import market_page as MP
from ui_v3.adapters import shell_status as SS
from ui_v3.viewmodels import market_page as MPV
from ui_v3.viewmodels import settings_health as SH

TSY_FETCHED = "2026-11-30T14:40:00+00:00"
TSY_LABEL = {"BC_2YEAR": "U.S. Treasury 2Y par yield", "BC_10YEAR": "U.S. Treasury 10Y par yield"}


def _tsy_doc(rows):
    return feed(*[entry(d, y2, y10) for d, y2, y10 in rows])


GOOD_ROWS = [("2026-11-25T00:00:00", "1.11", "2.22"), ("2026-11-27T00:00:00", "1.13", "2.24")]      # 11/26 休市無列


def _tsy_sources(xml, *, label=TSY_LABEL, requires_key=False, calls=None):
    """解析器輸出 → 兩個顯式注入的 `YieldSource`（取數端只回已解析結果；測試自己呼叫，不從環境選）。"""
    r = parse(xml)

    def mk(col):
        def fetch():
            if calls is not None:
                calls.append(col)
            return r[col]
        return MV.YieldSource(fetch, label[col], requires_key)

    return {"us10y": mk("BC_10YEAR"), "us2y": mk("BC_2YEAR")}


def _base_kwargs():
    """與 `market_stubs.view()` 同形的 VIX／TAIEX／S&P 替身（不含 FRED 縫）。"""
    t, u = ms.long_tw_dates(), ms.long_us_dates()
    pick = lambda s: ms.Fetch((s, None))
    return {"fetch_taiex": pick(ms.taiex(t, ms.wave(len(t), 15000, 3.0, 400))), "fetch_sp500": pick(ms.sp500(u, ms.wave(len(u), 4000, 1.5, 150))),
            "fetch_vix": pick(ms.vix(u, ms.wave(len(u), 18, 0.0, 4)))}


def _no_fred(*_a):
    return None, "stub_fred_not_available"                                                                               # FRED 縫替身：永遠失敗（不讓任何測試碰到真 L1／網路）


def _view_with_treasury(xml, *, label=TSY_LABEL, key=None, calls=None, sources=None):
    """**真** `build_market_view` ＋顯式注入的 Treasury 讀取端；預設不給 FRED 金鑰（Treasury 不需要）。未注入的 domain 走（被替身擋住的）FRED 縫。"""
    return MV.build_market_view(**_base_kwargs(), fetch_fred=_no_fred, fred_api_key=key,
                                yield_sources=sources if sources is not None else _tsy_sources(xml, label=label, calls=calls))


def _chain(xml, **kw):
    view = _view_with_treasury(xml)
    model = MP.build_market_page(view, ms.table(), period="1Y", **kw)
    status = SS.from_market_model(model)
    snap = SH.HealthSnapshot(tuple(model.statuses), status)
    return model, snap, SH.build_from_snapshot(snap)


def _row(health, key):
    return next(r for r in health.rows if r.key == key)


def test_chain_two_series_keep_their_own_source_observation_and_fetch_dates_into_the_settings_snapshot():
    model, snap, health = _chain(_tsy_doc(GOOD_ROWS))
    r10, r2 = _row(health, "us10y"), _row(health, "us2y")
    assert (r10.state, r2.state) == ("ok", "ok") and r10.category_key == r2.category_key == "rates"
    assert r10.source == TSY_LABEL["BC_10YEAR"] and r2.source == TSY_LABEL["BC_2YEAR"] and r10.source != r2.source        # 各自來源，不共用、不冒 FRED
    assert "FRED" not in (r10.source + r2.source)
    assert r10.as_of == r2.as_of == "2026-11-27"                                                                         # 觀測日＝最後一筆（11/26 休市不補）
    assert r10.fetched_at == r2.fetched_at == TSY_FETCHED and r10.gaps == () == r2.gaps                                  # 取得時間照實；證據無缺口
    assert snap.statuses == tuple(model.statuses)                                                                        # 快照＝頁面已產生的狀態，設定頁不另算


def test_chain_holiday_gap_is_not_filled_in_the_page_series():
    view = _view_with_treasury(_tsy_doc(GOOD_ROWS))
    d = next(x for x in view["domains"] if x["domain"] == "us10y")
    assert [p["obs_date"] for p in d["points"]] == ["2026-11-25", "2026-11-27"]


def test_chain_one_series_failing_is_kept_separate_from_the_other():
    doc = feed(*[entry(d, y2, None, y10_null=True) for d, y2, _ in GOOD_ROWS])                                            # 10Y 全 null
    _, _, health = _chain(doc)
    assert _row(health, "us2y").state == "ok" and _row(health, "us10y").state != "ok"                                    # 10Y 失敗／缺值不拖累 2Y
    assert _row(health, "us10y").source is None or _row(health, "us10y").source == TSY_LABEL["BC_10YEAR"]
    tally = next(c.tally for c in health.categories if c.category_key == "rates")
    assert tally.ok == 1 and tally.total == 2                                                                            # 五態計數不把失敗算成 ok、也不丟列


def _weekdays(start, end):
    out, d = [], start
    while d <= end:
        if d.weekday() < 5:
            out.append(d.isoformat() + "T00:00:00")
        d += dt.timedelta(days=1)
    return out


def test_chain_missing_values_stay_missing_and_zero_is_a_real_observation():
    days = _weekdays(dt.date(2026, 7, 1), dt.date(2026, 11, 27))                                                          # 約 5 個月（3M 視窗要有起點前的觀測）
    n = len(days)
    y2 = [f"{1 + 0.001 * i:.3f}" for i in range(n)]
    zero_i, blank_i = n - 30, n - 20
    y2[zero_i], y2[blank_i] = "0.00", ""                                                                                  # 2Y：一個真 0、一個空白
    y10 = ["2.24"] * n
    y10[0] = "-0.25"
    view = _view_with_treasury(_tsy_doc(list(zip(days, y2, y10))))
    d2 = next(x for x in view["domains"] if x["domain"] == "us2y")
    obs = [p["obs_date"] for p in d2["points"]]
    assert 0.0 in [p["value_num"] for p in d2["points"]] and len(obs) == n - 1 and d2["reason"]                             # 空白被略過並說明；0 保留
    assert days[blank_i][:10] not in obs and days[zero_i][:10] in obs                                                     # 缺值日沒有點（不補前值、不補 0）
    assert next(x for x in view["domains"] if x["domain"] == "us10y")["points"][0]["value_num"] == -0.25                   # 負值是有效觀測
    model = MP.build_market_page(view, ms.table(), period="3M", primary_view=MPV.VIEW_US2Y)
    pts = [p for s in model.primary_card.series for p in s.points]
    assert model.primary_card.series[0].meta.status == "ok" and any(p.value == 0.0 for p in pts)                            # 0.0 進到頁面卡片
    assert days[blank_i][:10] not in [p.date for p in pts]                                                                # 缺值日不在頁面序列


def test_chain_document_level_failure_becomes_a_failed_row_not_a_zero_or_a_blank_ok():
    for bad in (feed(), "not xml", f'<?xml version="1.0"?><!DOCTYPE f [<!ENTITY a "x">]><feed {NS}>{entry()}</feed>'):
        _, _, health = _chain(bad)
        for key in ("us10y", "us2y"):
            row = _row(health, key)
            assert row.state in ("failed", "missing", "undetermined") and row.state != "ok", (key, row.state)
            assert row.as_of is None                                                                                    # 沒有觀測日就沒有觀測日（不補）


def test_chain_two_sessions_do_not_share_snapshots():
    s_a, s_b = {}, {}                                                                                                     # st.session_state 的替身（每個 session 各自一份）
    s_a[SH.SNAPSHOT_KEY] = _chain(_tsy_doc(GOOD_ROWS))[1]
    s_b[SH.SNAPSHOT_KEY] = _chain(feed())[1]                                                                              # B 的來源失效
    ha, hb = SH.build_from_snapshot(s_a[SH.SNAPSHOT_KEY]), SH.build_from_snapshot(s_b[SH.SNAPSHOT_KEY])
    assert _row(ha, "us10y").state == "ok" and _row(hb, "us10y").state != "ok"
    assert _row(ha, "us10y").as_of == "2026-11-27" and _row(hb, "us10y").as_of is None                                  # A 的值不會出現在 B
    assert s_a[SH.SNAPSHOT_KEY] is not s_b[SH.SNAPSHOT_KEY]


def test_chain_runs_with_ai_off_and_never_imports_an_ai_provider_or_the_network_stack():
    before = set(sys.modules)
    _chain(_tsy_doc(GOOD_ROWS))
    new = set(sys.modules) - before
    assert not [m for m in new if m.startswith(("services.ai_service", "google.generativeai", "google.genai", "services.onebrain", "requests", "httpx", "urllib3", "streamlit"))], sorted(new)[:10]


def test_chain_is_deterministic():
    a, b = _chain(_tsy_doc(GOOD_ROWS)), _chain(_tsy_doc(GOOD_ROWS))
    assert repr(a[0]) == repr(b[0]) and a[2] == b[2]


# ───────── G1／G2：顯式注入讀取端（原 strict xfail 轉真 PASS）；預設 FRED 路徑完全不變 ─────────
def _dom(view, key):
    return next(d for d in view["domains"] if d["domain"] == key)


def _fred_stub_view(**kw):
    """未注入時的既有 FRED 路徑（`market_stubs` 的 FRED 縫替身），供「預設不變」對照。"""
    return ms.view(**kw)


def test_g1_injected_labels_never_say_fred_and_each_series_keeps_its_own_label():
    v = _view_with_treasury(_tsy_doc(GOOD_ROWS))
    d10, d2 = _dom(v, "us10y"), _dom(v, "us2y")
    assert d10["source"] == TSY_LABEL["BC_10YEAR"] and d2["source"] == TSY_LABEL["BC_2YEAR"] and d10["source"] != d2["source"]
    assert "FRED" not in d10["source"] + d2["source"] and d10["status"] == d2["status"] == MV.STATE_OK
    assert [p["value_num"] for p in d10["points"]] == [2.22, 2.24] and d10["fetched_at"] == TSY_FETCHED and d10["obs_date"] == "2026-11-27"


def test_g2_injected_treasury_needs_no_fred_key_and_never_touches_the_fred_seam():
    seam = []
    calls = []
    v = MV.build_market_view(**_base_kwargs(), fetch_fred=lambda *a: seam.append(a), fred_api_key=None,
                             yield_sources=_tsy_sources(_tsy_doc(GOOD_ROWS), calls=calls))
    assert _dom(v, "us10y")["status"] == _dom(v, "us2y")["status"] == MV.STATE_OK and sorted(calls) == ["BC_10YEAR", "BC_2YEAR"] and seam == []


def test_an_injected_source_that_requires_a_fred_key_still_fails_without_one_and_is_not_called():
    calls = []
    v = _view_with_treasury(None, sources=_tsy_sources(_tsy_doc(GOOD_ROWS), requires_key=True, calls=calls))
    for key in ("us10y", "us2y"):
        d = _dom(v, key)
        assert d["status"] == MV.STATE_ERROR and mv_missing_key_text() in (d["reason"] or "") and d["points"] == []
    assert calls == []
    ok = _view_with_treasury(None, key="stub", sources=_tsy_sources(_tsy_doc(GOOD_ROWS), requires_key=True, calls=calls))
    assert _dom(ok, "us10y")["status"] == MV.STATE_OK and calls


def mv_missing_key_text():
    return MV.MISSING_FRED_API_KEY


def test_default_path_is_byte_for_byte_unchanged_and_none_equals_missing_argument():
    base = _fred_stub_view()
    u = ms.long_us_dates()
    again = MV.build_market_view(**_base_kwargs(), fetch_fred=ms.Fetch_FRED({"DGS10": (ms.fred_frame(u[-1500:], ms.wave(len(u[-1500:]), 3.5, 0.0005, 0.3), series="DGS10"), None),
                                                                              "DGS2": (ms.fred_frame(u[-1500:], ms.wave(len(u[-1500:]), 3.0, 0.0005, 0.4), series="DGS2"), None)}),
                                 fred_api_key=ms.KEY, yield_sources=None)
    assert base == again and _dom(base, "us10y")["source"] == "FRED (DGS10)" and _dom(base, "us2y")["source"] == "FRED (DGS2)"
    nokey = MV.build_market_view(**_base_kwargs(), fred_api_key=None)
    assert _dom(nokey, "us10y")["reason"] == MV.MISSING_FRED_API_KEY and nokey == MV.build_market_view(**_base_kwargs(), fred_api_key=None, yield_sources={})
    assert base["provenance"]["note"].count("FRED 觀測日資料") == 1 and "顯式注入" not in base["provenance"]["note"]


def test_only_the_injected_domains_change_and_every_other_domain_is_identical():
    default = MV.build_market_view(**_base_kwargs(), fetch_fred=_no_fred, fred_api_key=None)
    both = _view_with_treasury(_tsy_doc(GOOD_ROWS))
    for k in ("vix", "taiex", "sp500"):
        assert _dom(default, k) == _dom(both, k)
    one = _view_with_treasury(None, key="stub", sources={"us2y": _tsy_sources(_tsy_doc(GOOD_ROWS))["us2y"]},)
    assert _dom(one, "us2y")["source"] == TSY_LABEL["BC_2YEAR"]                                                          # 只注入 2Y：10Y 仍走既有 FRED 路徑（此處無 FRED 縫替身→系統錯誤）
    assert _dom(one, "us10y")["source"] == "FRED (DGS10)" and _dom(one, "us10y")["status"] == MV.STATE_ERROR and _dom(one, "us10y")["reason"] == "stub_fred_not_available"


def test_provenance_note_matches_the_actual_sources():
    both = _view_with_treasury(_tsy_doc(GOOD_ROWS))["provenance"]["note"]
    assert TSY_LABEL["BC_10YEAR"] in both and TSY_LABEL["BC_2YEAR"] in both and "顯式注入" in both
    assert "美債殖利率取 FRED 觀測日資料（`fetch_fred`）；其餘" not in both                                                    # 不再宣稱殖利率全取 FRED
    one = _view_with_treasury(None, key="stub", sources={"us2y": _tsy_sources(_tsy_doc(GOOD_ROWS))["us2y"]})["provenance"]["note"]
    assert TSY_LABEL["BC_2YEAR"] in one and "未注入者取 FRED" in one                                                       # 只注入一個：總述仍交代另一個走 FRED


def test_failures_in_an_injected_source_are_visible_and_isolated():
    def boom():
        raise RuntimeError("secret-token-xyz")

    good = _tsy_sources(_tsy_doc(GOOD_ROWS))
    v = _view_with_treasury(None, sources={"us10y": MV.YieldSource(boom, "Treasury(test)"), "us2y": good["us2y"]})
    d10, d2 = _dom(v, "us10y"), _dom(v, "us2y")
    assert d10["status"] == MV.STATE_ERROR and d10["points"] == [] and "RuntimeError" in d10["reason"] and d2["status"] == MV.STATE_OK
    v2 = _view_with_treasury(None, sources={"us10y": MV.YieldSource(lambda: (None, "named_error"), "Treasury(test)"), "us2y": good["us2y"]})
    assert _dom(v2, "us10y")["status"] == MV.STATE_ERROR and _dom(v2, "us10y")["reason"] == "named_error"
    v3 = _view_with_treasury(feed())                                                                                       # 文件層錯誤
    assert _dom(v3, "us10y")["status"] == MV.STATE_ERROR and _dom(v3, "us10y")["points"] == []


@pytest.mark.parametrize("bad", [{"vix": None}, {"taiex": None}, {"us30y": None}, ["us10y"], "us10y", 5, {"us10y": object()}, {"us10y": (lambda: None)}, {"us10y": ("a", "b")}])
def test_invalid_injection_is_rejected_loudly(bad):
    with pytest.raises((TypeError, ValueError)):
        MV.build_market_view(**_base_kwargs(), fred_api_key=None, yield_sources=bad)


def test_only_the_two_yield_domains_accept_injection_even_with_a_valid_source():
    ok = MV.YieldSource(lambda: (None, "e"), "X")
    for key in ("vix", "taiex", "sp500", "nasdaq", "us30y", ""):
        with pytest.raises(ValueError):
            MV.build_market_view(**_base_kwargs(), fred_api_key=None, yield_sources={key: ok})


def test_yield_source_validation_and_immutability():
    ok = MV.YieldSource(lambda: (None, "e"), "X")
    for args in ((None, "X"), ("notcallable", "X"), (lambda: 1, ""), (lambda: 1, "   "), (lambda: 1, None), (lambda: 1, 5)):
        with pytest.raises((TypeError, ValueError)):
            MV.YieldSource(*args)
    for flag in (1, "yes", None, 0):
        with pytest.raises(TypeError):
            MV.YieldSource(lambda: 1, "X", flag)
    with pytest.raises(AttributeError):
        ok.source_label = "Y"
    with pytest.raises(AttributeError):
        del ok.fetch
    assert "secret" not in repr(MV.YieldSource(lambda: "secret", "L")) and "L" in repr(ok.__class__.__name__ and MV.YieldSource(lambda: 1, "L"))


def test_injection_is_explicit_only_environment_cannot_select_a_source(monkeypatch):
    import inspect

    sig = inspect.signature(MV.build_market_view).parameters["yield_sources"]
    assert sig.default is None and sig.kind is inspect.Parameter.KEYWORD_ONLY
    for k in ("TREASURY", "YIELD_SOURCE", "US10Y_SOURCE", "FRED_API_KEY"):
        monkeypatch.setenv(k, "1")
    assert MV.build_market_view(**_base_kwargs(), fred_api_key=None) == MV.build_market_view(**_base_kwargs(), fred_api_key=None, yield_sources=None)


# ───────── 整鏈（真注入）：Treasury → build_market_view → build_market_page → 設定快照 ─────────
def test_full_chain_through_the_real_injection_without_any_fred_key():
    view = _view_with_treasury(_tsy_doc(GOOD_ROWS))
    model = MP.build_market_page(view, ms.table(), period="1Y")
    status = SS.from_market_model(model)
    health = SH.build_from_snapshot(SH.HealthSnapshot(tuple(model.statuses), status))
    r10, r2 = _row(health, "us10y"), _row(health, "us2y")
    assert (r10.state, r2.state) == ("ok", "ok") and r10.source == TSY_LABEL["BC_10YEAR"] and r2.source == TSY_LABEL["BC_2YEAR"]
    assert r10.as_of == r2.as_of == "2026-11-27" and r10.fetched_at == TSY_FETCHED and "FRED" not in (r10.source + r2.source)


def test_full_chain_with_a_failing_series_keeps_the_other_and_never_shows_zero():
    doc = feed(*[entry(d, y2, None, y10_null=True) for d, y2, _ in GOOD_ROWS])
    view = _view_with_treasury(doc)
    model = MP.build_market_page(view, ms.table(), period="1Y")
    health = SH.build_from_snapshot(SH.HealthSnapshot(tuple(model.statuses), SS.from_market_model(model)))
    assert _row(health, "us2y").state == "ok" and _row(health, "us10y").state != "ok" and _row(health, "us10y").as_of is None


# ───────── SF-P-WIRE-1 第 1／2 項：信任邊界（單次讀取快照＋精確型別）─────────
class _DuckSource:
    """像 YieldSource 的 duck-typed 物件（含 FRED 標籤）：不得被採用。"""

    source_label = "FRED (DGS10)"
    requires_fred_key = False

    @staticmethod
    def fetch():
        return None, "duck"


class _FlipMapping(Mapping):
    """第一次讀取給合法 YieldSource、之後每次都換成別的物件（模擬驗證後被替換）。"""

    def __init__(self, first, later):
        self._first, self._later, self.reads = first, later, 0

    def __iter__(self):
        return iter(("us10y",))

    def __len__(self):
        return 1

    def __getitem__(self, key):
        self.reads += 1
        return self._first if self.reads == 1 else self._later


def test_toctou_the_mapping_is_read_exactly_once_and_a_later_swap_is_ignored():
    good = _tsy_sources(_tsy_doc(GOOD_ROWS))["us10y"]
    m = _FlipMapping(good, _DuckSource())
    v = MV.build_market_view(**_base_kwargs(), fetch_fred=_no_fred, fred_api_key=None, yield_sources=m)
    d = _dom(v, "us10y")
    assert m.reads == 1                                                                                                   # 只讀一次
    assert d["source"] == TSY_LABEL["BC_10YEAR"] and "FRED" not in d["source"] and d["status"] == MV.STATE_OK            # 採用的是第一次讀到的合法物件


def test_toctou_an_invalid_first_read_is_rejected_whatever_a_later_read_would_return():
    good = _tsy_sources(_tsy_doc(GOOD_ROWS))["us10y"]
    with pytest.raises(TypeError):
        MV.build_market_view(**_base_kwargs(), fetch_fred=_no_fred, fred_api_key=None, yield_sources=_FlipMapping(_DuckSource(), good))


class _SubSource(MV.YieldSource):
    __slots__ = ()


@pytest.mark.parametrize("bad", [_DuckSource(), _SubSource(lambda: (None, "e"), "Sub"), object(), (lambda: (None, "e"), "X", False), {"fetch": lambda: 1, "source_label": "X"}])
def test_only_the_exact_yield_source_type_is_accepted(bad):
    with pytest.raises(TypeError):
        MV.build_market_view(**_base_kwargs(), fetch_fred=_no_fred, fred_api_key=None, yield_sources={"us10y": bad})


def test_str_subclass_keys_are_rejected():
    class K(str):
        def __eq__(self, other):
            return other == "us10y" or str.__eq__(self, other)

        __hash__ = str.__hash__

    ok = MV.YieldSource(lambda: (None, "e"), "X")
    with pytest.raises(ValueError):
        MV.build_market_view(**_base_kwargs(), fetch_fred=_no_fred, fred_api_key=None, yield_sources={K("us10y"): ok})


def test_legitimate_mappings_and_single_or_double_injection_are_unchanged():
    from types import MappingProxyType

    both = _tsy_sources(_tsy_doc(GOOD_ROWS))
    for m in (dict(both), MappingProxyType(dict(both))):
        d = _view_with_treasury(None, sources=m)
        assert [_dom(d, k)["source"] for k in ("us10y", "us2y")] == [TSY_LABEL["BC_10YEAR"], TSY_LABEL["BC_2YEAR"]]
    one = _view_with_treasury(None, sources={"us2y": both["us2y"]})
    assert _dom(one, "us2y")["source"] == TSY_LABEL["BC_2YEAR"] and _dom(one, "us10y")["source"] == "FRED (DGS10)"
    assert _view_with_treasury(None, sources={}) == MV.build_market_view(**_base_kwargs(), fetch_fred=_no_fred, fred_api_key=None)


def _mutated_market_view(name, old, new):
    path = pathlib.Path(MV.__file__)
    text = path.read_text(encoding="utf-8")
    assert old in text
    mod = types.ModuleType(name)
    mod.__dict__["__file__"] = str(path)
    sys.modules[name] = mod
    try:
        exec(compile(text.replace(old, new), name, "exec"), mod.__dict__)                # noqa: S102
    finally:
        sys.modules.pop(name, None)
    return mod


def test_mutation_double_read_reopens_the_toctou_bypass():
    mod = _mutated_market_view("mut_mv_double", "        snapshot[key] = src\n    return snapshot", "        snapshot[key] = src\n    return dict(yield_sources)")
    good = mod.YieldSource(lambda: (None, "e"), "Treasury(test)")
    got = mod._checked_yield_sources(_FlipMapping(good, _DuckSource()))                  # 變異版：驗證後再讀一次，拿到被換上的 duck-typed 物件
    assert isinstance(got["us10y"], _DuckSource)
    with pytest.raises(TypeError):
        mod_ok = _mutated_market_view("mut_mv_ok", "        snapshot[key] = src\n    return snapshot", "        snapshot[key] = src\n    return snapshot")
        mod_ok._checked_yield_sources(_FlipMapping(_DuckSource(), mod_ok.YieldSource(lambda: (None, "e"), "X")))   # 對照：未改動版對首讀非法者仍拒


def test_mutation_isinstance_instead_of_exact_type_lets_a_subclass_through():
    mod = _mutated_market_view("mut_mv_sub", "        if type(src) is not YieldSource:", "        if not isinstance(src, YieldSource):")
    sub = type("Sub", (mod.YieldSource,), {"__slots__": ()})
    assert mod._checked_yield_sources({"us10y": sub(lambda: (None, "e"), "Sub")})        # 變異版：子類別通過

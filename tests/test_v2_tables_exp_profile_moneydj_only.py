# -*- coding: utf-8 -*-
"""`services/v2_tables/exp_profile.py::build_moneydj_profiles`（F3 Q4＝O2「只取 MoneyDJ」；離線候選）守衛。

契約依據：`docs/evidence/gate_d_path_b_contract_package_2026_11_18.md` O2 列（重用 `_fund_name_cell`／`_inception_cell`／
`_dividend_cell`／`_bound`；**不產出 `ccy`／`declared`**；`fetcher` 單一可呼叫物）與 `…min_contract_scope_2026_11_19.md` A6（三格）。
全部合成資料（形狀照 `repositories/fund/declared_profile.py` 的真實回傳）；全程零網路（socket 一律禁止）。
TDCC／FundClear **以計數 spy 證明零呼叫**：同時置換 `dp` 公開屬性與 `EP.DECLARED_CACHED_FUNCTIONS` 內捕獲的兩個函式，
斷言呼叫次數＝0（不靠例外被 `_call` 吞掉）；對照負控證明三來源版確實會讓計數 > 0（spy 有感度）。
"""
from __future__ import annotations

import datetime as _dt
import socket

import pytest

import repositories.fund.declared_profile as dp
from services.v2_tables import exp_profile as EP
from services.v2_tables import fund_keys

CODE = "TLZF9"
MDJ_AT = "2026-10-14T01:00:00+00:00"
NOW = _dt.datetime(2026, 12, 4, 3, 0, tzinfo=_dt.timezone.utc)


def _not_listed_result():
    return {"status": dp.STATUS_NOT_LISTED, "fields": {}, "fetched_at": None, "error": None, "cooling": False,
            "cooling_remaining_sec": None}


class _Spies:
    """TDCC／FundClear 的呼叫計數。`expect_untouched` 為真時，每個測試收尾都斷言兩者皆為 0。"""

    def __init__(self):
        self.tdcc = 0
        self.fundclear = 0
        self.expect_untouched = True

    def tdcc_fn(self, *a, **k):
        self.tdcc += 1
        return _not_listed_result()

    def fundclear_fn(self, *a, **k):
        self.fundclear += 1
        return _not_listed_result()


@pytest.fixture(autouse=True)
def spies(monkeypatch):
    def deny(*a, **k):
        raise AssertionError("network attempted")

    monkeypatch.setattr(socket, "socket", deny)
    monkeypatch.setattr(socket, "create_connection", deny)
    monkeypatch.setattr(socket, "getaddrinfo", deny)
    sp = _Spies()
    # 兩條路徑都置換：模組公開屬性（`dp.*`）＋ `DECLARED_CACHED_FUNCTIONS` 在 import 時已捕獲的 tuple 內容
    monkeypatch.setattr(dp, "fetch_tdcc_listing", sp.tdcc_fn)
    monkeypatch.setattr(dp, "fetch_fundclear_declared_ccy", sp.fundclear_fn)
    # 私有未包裝函式（SF-5）：直呼它們同樣繞過公開屬性與 DECLARED_CACHED_FUNCTIONS，故一併置換並計數
    monkeypatch.setattr(dp, "_fetch_tdcc_listing_cached", sp.tdcc_fn)
    monkeypatch.setattr(dp, "_fetch_fundclear_declared_ccy_cached", sp.fundclear_fn)
    monkeypatch.setattr(EP, "DECLARED_CACHED_FUNCTIONS", (EP.DECLARED_CACHED_FUNCTIONS[0], sp.tdcc_fn, sp.fundclear_fn))
    yield sp
    if sp.expect_untouched:
        assert (sp.tdcc, sp.fundclear) == (0, 0), f"TDCC／FundClear 不得被呼叫（TDCC={sp.tdcc}、FundClear={sp.fundclear}）"


# ───────────────────────── 合成 L1 回傳（形狀照 declared_profile）─────────────────────────

def binding(confirmed=True):
    return {"method": dp.MONEYDJ_BINDING_METHOD, "identity_confirmed": confirmed, "name_table_count": 1,
            "populated_name_table_count": 1, "name_nonempty": True,
            "code_in_label_table": False, "code_in_page_text": False}


def mdj_ok(name="合成基金甲", ccy="美元", freq="月配", inception="2012/03/23", *, bound=True, conflicts=(), at=MDJ_AT):
    return {"status": dp.STATUS_OK, "source": "MoneyDJ:www.moneydj.com:yp011001", "full_key": CODE,
            "fields": {"基金名稱": name, "計價幣別": ccy, "配息頻率": freq, "成立日期": inception},
            "label_conflicts": list(conflicts), "binding": binding(bound), "fetched_at": at, "error": None,
            "cooling": False, "cooling_remaining_sec": None}


def mdj_unrecognized(reason="頁面沒有含「基金名稱」標籤的表"):
    return {"status": dp.STATUS_UNRECOGNIZED, "source": "MoneyDJ", "full_key": CODE,
            "fields": {lb: None for lb in dp.MONEYDJ_LABELS}, "label_conflicts": [], "fetched_at": None,
            "error": "（逐網址原文）", "reason": reason, "cooling": False, "cooling_remaining_sec": None}


def mdj_not_found():
    return {"status": dp.STATUS_NOT_FOUND, "source": "MoneyDJ", "full_key": CODE,
            "fields": {lb: None for lb in dp.MONEYDJ_LABELS}, "label_conflicts": [], "fetched_at": None,
            "error": "（逐網址原文）", "reason": "全部 404", "cooling": False, "cooling_remaining_sec": None}


def failed(err="boom"):
    return {"status": dp.STATUS_FAILED, "fields": {}, "fetched_at": None, "error": err, "cooling": False,
            "cooling_remaining_sec": None}


def not_listed():
    return {"status": dp.STATUS_NOT_LISTED, "fields": {}, "fetched_at": None, "error": None, "cooling": False,
            "cooling_remaining_sec": None}


def _spy(res, calls):
    def f(full_key):
        calls.append(full_key)
        return res
    return f


def _keys(*codes):
    return fund_keys.resolve_full_keys(list(codes), mapping={})


def _one(res, code=CODE):
    calls: list = []
    out = EP.build_moneydj_profiles(_keys(code), fetcher=_spy(res, calls), now=NOW)
    return out, out["cells"][code], calls


# ═══════════════════════ 只取 MoneyDJ：不觸及 TDCC／FundClear ═══════════════════════

def test_calls_the_moneydj_fetcher_exactly_once_per_unique_ok_code_and_nothing_else():
    calls: list = []
    keys = _keys(CODE, CODE, "ACDD01")["results"]
    out = EP.build_moneydj_profiles(keys, fetcher=_spy(mdj_ok(), calls), now=NOW)
    assert calls == [keys[0]["full_key"], keys[2]["full_key"]]                   # 重複代碼只取一次、順序不變
    assert [r["fund_code"] for r in out["rows"]] == [CODE, "ACDD01"]


def test_default_fetcher_is_the_public_moneydj_l1_and_the_other_two_l1_are_never_touched(monkeypatch):
    seen: list = []
    monkeypatch.setattr(dp, "fetch_moneydj_basic_fields", lambda k: seen.append(k) or mdj_ok())
    out = EP.build_moneydj_profiles(_keys(CODE), now=NOW)                         # 預設 fetcher；TDCC／FundClear 陷阱在 autouse
    assert seen == [CODE] and out["cells"][CODE]["fund_name"]["status"] == "ok"


def test_output_lists_only_moneydj_as_source_and_says_the_others_were_not_requested():
    out, cells, _ = _one(mdj_ok())
    assert out["requested_sources"] == ("MoneyDJ",) == EP.MONEYDJ_ONLY_SOURCES
    assert set(out["source_status"][CODE]) == {"MoneyDJ"}                         # 不偽造 TDCC／FundClear 狀態
    assert set(out) == {"rows", "cells", "source_status", "table_wide_failed", "requested_sources"}
    assert "declared" not in out                                                  # O2 不產出 declared（契約：無 ccy／declared）
    for c in cells.values():
        assert set(c["sources"]) <= {"MoneyDJ"} and set(c["failed_sources"]) <= {"MoneyDJ"}
        assert set(c["raw"]) <= {"MoneyDJ"} and set(c["fetched_at"]) <= {"MoneyDJ"} and c["observed_at"] == {}
    blob = repr(out)
    assert "TDCC" not in blob and "FundClear" not in blob


def test_spies_are_wired_where_an_implementation_would_look_and_the_three_source_builder_does_fire_them(spies, monkeypatch):
    # 感度負控：(a) 兩條路徑的 spy 確實會計數；(b) 三來源版 build_profiles 預設走 DECLARED_CACHED_FUNCTIONS → 兩者各 +1。
    dp.fetch_tdcc_listing("k")
    dp.fetch_fundclear_declared_ccy("k")
    EP.DECLARED_CACHED_FUNCTIONS[1]("k")
    EP.DECLARED_CACHED_FUNCTIONS[2]("k")
    assert (spies.tdcc, spies.fundclear) == (2, 2)
    dp._fetch_tdcc_listing_cached("k")                                            # 私有路徑的感度：直呼也會計數
    dp._fetch_fundclear_declared_ccy_cached("k")
    assert (spies.tdcc, spies.fundclear) == (3, 3)
    spies.tdcc = spies.fundclear = 0
    monkeypatch.setattr(EP, "DECLARED_CACHED_FUNCTIONS", (lambda k: mdj_ok(),) + tuple(EP.DECLARED_CACHED_FUNCTIONS[1:]))
    EP.build_profiles(_keys(CODE), now=NOW)
    assert (spies.tdcc, spies.fundclear) == (1, 1)                                # 對照：三來源版會碰到另兩源
    spies.tdcc = spies.fundclear = 0
    only: list = []
    EP.build_moneydj_profiles(_keys(CODE), fetcher=_spy(mdj_ok(), only), now=NOW)
    assert len(only) == 1 and (spies.tdcc, spies.fundclear) == (0, 0)             # 本函式：另兩源零呼叫（計數，不靠例外）


def test_zero_calls_to_tdcc_and_fundclear_on_every_path_including_failures_and_default_fetcher(spies, monkeypatch):
    monkeypatch.setattr(dp, "fetch_moneydj_basic_fields", lambda k: mdj_ok())
    keys = _keys(CODE, "ACDD01", "壞 代碼")
    EP.build_moneydj_profiles(keys, now=NOW)
    for res in (mdj_ok(), mdj_ok(bound=False), mdj_unrecognized(), mdj_not_found(), failed(), not_listed()):
        EP.build_moneydj_profiles(_keys(CODE), fetcher=_spy(res, []), now=NOW)
    EP.build_moneydj_profiles(_keys(CODE), fetcher=lambda k: (_ for _ in ()).throw(RuntimeError("x")), now=NOW)
    assert (spies.tdcc, spies.fundclear) == (0, 0)


# ═══════════════════════ 三格（fund_name／dividend_policy／inception_on）；ccy 恆缺值；無 declared ═══════════════════════

def test_the_three_moneydj_cells_are_exactly_the_l1_labels_and_ccy_and_fee_are_never_produced():
    assert EP.MONEYDJ_CELL_FIELDS == ("fund_name", "dividend_policy", "inception_on")
    assert tuple(EP._MDJ_LABEL[f] for f in EP.MONEYDJ_CELL_FIELDS) == ("基金名稱", "配息頻率", "成立日期")
    out, cells, _ = _one(mdj_ok())
    assert set(cells) == set(EP.CELL_FIELDS)
    ccy = cells["ccy"]
    assert ccy["value"] is None and ccy["status"] == "not_ready" and ccy["reason"] == EP.TEXT_MONEYDJ_ONLY_NO_CCY
    assert EP.TEXT_MONEYDJ_ONLY_NO_CCY == "此建構函式不產出幣別（O2：只取 MoneyDJ，未請求其他來源）"
    assert ccy["sources"] == () and ccy["failed_sources"] == () and ccy["raw"] == {} and ccy["fetched_at"] == {}
    fee = cells["mgmt_fee_rate_pct"]
    assert fee["value"] is None and fee["status"] == "not_ready" and fee["reason"] == EP.TEXT_MGMT_FEE
    assert out["rows"][0]["mgmt_fee_rate_pct"] is None and out["rows"][0]["ccy"] is None


def test_ccy_is_missing_even_when_moneydj_reports_a_currency_and_no_ccy_producer_remains():
    out, cells, _ = _one(mdj_ok(ccy="美元"))                                      # 頁面有「計價幣別」也不採用（契約：不產出 ccy）
    assert cells["ccy"]["value"] is None and cells["ccy"]["status"] == "not_ready"
    assert out["rows"][0]["ccy"] is None
    assert not hasattr(EP, "_ccy_cell_moneydj")


def test_happy_path_values_and_traceability():
    out, cells, _ = _one(mdj_ok(name="合成基金甲", freq="月配", inception="2012/3/5"))
    assert cells["fund_name"]["value"] == "合成基金甲" and cells["fund_name"]["sources"] == ("MoneyDJ",)
    assert cells["dividend_policy"]["value"] == "dist" and cells["inception_on"]["value"] == "2012-03-05"
    assert out["rows"][0]["fetched_at"] == MDJ_AT and out["table_wide_failed"] is False
    assert out["rows"][0]["fund_name"] == "合成基金甲" and out["rows"][0]["inception_on"] == "2012-03-05"


# ═══════════════════════ 與三來源版的 MoneyDJ 三格逐位相同（parity）═══════════════════════

def _three(mdj, code=CODE):
    f = {"MoneyDJ": lambda k: mdj, "TDCC": lambda k: not_listed(), "FundClear": lambda k: not_listed()}
    return EP.build_profiles(_keys(code), fetchers=f, now=NOW)


@pytest.mark.parametrize("label,res", [
    ("ok", mdj_ok()),
    ("ok_other_freq", mdj_ok(freq="不配息", inception="2018-02-28", ccy="USD")),
    ("ok_dividend_not_in_table", mdj_ok(freq="每週配")),
    ("ok_inception_future", mdj_ok(inception="2099/01/01")),
    ("ok_inception_bad", mdj_ok(inception="2018/02/30")),
    ("ok_name_placeholder", mdj_ok(name="N/A")),
    ("unbound", mdj_ok(bound=False)),
    ("unrecognized", mdj_unrecognized()),
    ("not_found", mdj_not_found()),
    ("failed", failed("連線逾時")),
    ("not_listed", not_listed()),
])
def test_three_cells_and_fee_cell_equal_the_three_source_builder_bitwise_and_moneydj_status_matches(label, res):
    mine, mc, _ = _one(res)
    theirs = _three(res)
    tc = theirs["cells"][CODE]
    for f in EP.MONEYDJ_CELL_FIELDS + ("mgmt_fee_rate_pct",):
        assert mc[f] == tc[f], (label, f)
    assert mine["source_status"][CODE]["MoneyDJ"] == theirs["source_status"][CODE]["MoneyDJ"], label
    assert mc["ccy"]["value"] is None and mc["ccy"]["reason"] == EP.TEXT_MONEYDJ_ONLY_NO_CCY, label


# ═══════════════════════ 狀態語意：ok／⬜／⛔ ═══════════════════════

def test_failed_moneydj_is_x_fetch_failed_for_the_three_cells_and_table_wide_failed_is_true():
    out, cells, _ = _one(failed("連線逾時"))
    for f in EP.MONEYDJ_CELL_FIELDS:
        assert cells[f]["status"] == "fetch_failed" and cells[f]["failed_sources"] == ("MoneyDJ",) and "連線逾時" in cells[f]["reason"]
    assert cells["ccy"]["status"] == "not_ready" and cells["ccy"]["reason"] == EP.TEXT_MONEYDJ_ONLY_NO_CCY
    assert out["table_wide_failed"] is True
    assert out["rows"][0]["fund_name"] is None and out["rows"][0]["ccy"] is None


def test_unrecognized_page_and_not_found_are_blank_not_x_and_never_invent_a_value():
    for res, text in ((mdj_unrecognized(), "MoneyDJ 頁面無法確認是本檔"), (mdj_not_found(), "查無此代碼")):
        out, cells, _ = _one(res)
        assert all(cells[f]["status"] == "not_ready" and cells[f]["value"] is None and text in cells[f]["reason"]
                   for f in EP.MONEYDJ_CELL_FIELDS)
        assert out["table_wide_failed"] is False


def test_binding_mismatch_blanks_all_three_cells_even_if_the_values_look_fine():
    out, cells, _ = _one(mdj_ok(bound=False))
    assert all(cells[f]["status"] == "not_ready" and cells[f]["reason"] == EP.TEXT_UNBOUND for f in EP.MONEYDJ_CELL_FIELDS)
    assert out["rows"][0]["fund_name"] is None and out["rows"][0]["fetched_at"] is None


@pytest.mark.parametrize("breaker", [
    {"method": "something_else"}, {"identity_confirmed": 1}, {"name_nonempty": False}, {"name_table_count": 2},
    {"populated_name_table_count": True}, {"populated_name_table_count": 0},
])
def test_each_binding_field_is_strict(breaker):
    res = mdj_ok()
    res["binding"] = {**res["binding"], **breaker}
    _, cells, _ = _one(res)
    assert all(cells[f]["status"] == "not_ready" for f in EP.MONEYDJ_CELL_FIELDS)


def test_missing_binding_record_entirely_is_unbound():
    res = mdj_ok()
    res.pop("binding")
    _, cells, _ = _one(res)
    assert all(cells[f]["reason"] == EP.TEXT_UNBOUND for f in EP.MONEYDJ_CELL_FIELDS)


def test_inception_future_and_too_early_are_not_adopted():
    _, c1, _ = _one(mdj_ok(inception="2027/01/01"))
    _, c2, _ = _one(mdj_ok(inception="1899/12/31"))
    assert c1["inception_on"]["status"] == "not_ready" and "晚於台灣今天" in c1["inception_on"]["reason"]
    assert c2["inception_on"]["status"] == "not_ready" and "早於" in c2["inception_on"]["reason"]


# ═══════════════════════ 輸入處理 ═══════════════════════

def test_unresolvable_code_is_blank_everywhere_and_never_fetches():
    calls: list = []
    out = EP.build_moneydj_profiles(_keys("壞 代碼"), fetcher=_spy(mdj_ok(), calls), now=NOW)
    cells = out["cells"]["壞 代碼"]
    assert calls == [] and all(c["status"] == "not_ready" and c["reason"].startswith("代碼無法對照：") for c in cells.values())
    assert out["source_status"]["壞 代碼"] == {}
    assert out["table_wide_failed"] is False and out["requested_sources"] == ("MoneyDJ",)


def test_empty_population_and_results_list_input():
    assert EP.build_moneydj_profiles(_keys(), fetcher=_spy(mdj_ok(), []), now=NOW) == {
        "rows": [], "cells": {}, "source_status": {}, "table_wide_failed": False, "requested_sources": ("MoneyDJ",)}
    calls: list = []
    out = EP.build_moneydj_profiles(_keys(CODE)["results"], fetcher=_spy(mdj_ok(), calls), now=NOW)
    assert len(out["rows"]) == 1 and len(calls) == 1


@pytest.mark.parametrize("bad", [None, "x", 3, {"results": "no"}, {}])
def test_bad_key_results_type_raises(bad):
    with pytest.raises(TypeError):
        EP.build_moneydj_profiles(bad, fetcher=_spy(mdj_ok(), []), now=NOW)


def test_non_string_code_and_non_dict_entry_raise():
    with pytest.raises(TypeError):
        EP.build_moneydj_profiles([{"input": 5, "ok": True, "full_key": "X"}], fetcher=_spy(mdj_ok(), []), now=NOW)
    with pytest.raises(TypeError):
        EP.build_moneydj_profiles(["TLZF9"], fetcher=_spy(mdj_ok(), []), now=NOW)


@pytest.mark.parametrize("bad", [5, "TLZF9", {"MoneyDJ": lambda k: None}, [lambda k: None]])
def test_fetcher_must_be_a_single_callable_not_a_three_source_dict(bad):
    with pytest.raises(ValueError):
        EP.build_moneydj_profiles(_keys(CODE), fetcher=bad, now=NOW)


def test_naive_now_is_rejected_and_now_only_affects_the_inception_cap():
    with pytest.raises(ValueError):
        EP.build_moneydj_profiles(_keys(CODE), fetcher=_spy(mdj_ok(), []), now=_dt.datetime(2026, 12, 4))
    early = _dt.datetime(2012, 3, 1, tzinfo=_dt.timezone.utc)                      # 成立日 2012/03/23 晚於當時的「今天」
    out = EP.build_moneydj_profiles(_keys(CODE), fetcher=_spy(mdj_ok(), []), now=early)
    assert out["cells"][CODE]["inception_on"]["status"] == "not_ready"


def test_fetcher_exception_or_bad_return_becomes_a_visible_failure_not_a_raise():
    def boom(k):
        raise RuntimeError("down")

    out = EP.build_moneydj_profiles(_keys(CODE), fetcher=boom, now=NOW)
    assert out["cells"][CODE]["fund_name"]["status"] == "fetch_failed" and "RuntimeError: down" in out["cells"][CODE]["fund_name"]["reason"]
    out2 = EP.build_moneydj_profiles(_keys(CODE), fetcher=lambda k: {"status": "weird"}, now=NOW)
    assert out2["cells"][CODE]["fund_name"]["status"] == "fetch_failed" and "型別不符" in out2["cells"][CODE]["fund_name"]["reason"]
    assert out2["table_wide_failed"] is True


def test_table_wide_failed_only_when_every_fetched_code_failed():
    keys = _keys("ACDD01", "TLZF9")
    seq = iter([failed(), mdj_ok()])
    out = EP.build_moneydj_profiles(keys, fetcher=lambda k: next(seq), now=NOW)
    assert out["table_wide_failed"] is False
    out = EP.build_moneydj_profiles(keys, fetcher=lambda k: failed(), now=NOW)
    assert out["table_wide_failed"] is True


# ═══════════════════════ SF-1／SF-2／SF-3 ═══════════════════════

def test_sf1_all_keys_failed_means_nothing_was_fetched_so_table_wide_failed_is_false():
    calls: list = []
    out = EP.build_moneydj_profiles(_keys("壞 代碼", "又 壞"), fetcher=_spy(mdj_ok(), calls), now=NOW)
    assert calls == [] and len(out["rows"]) == 2 and out["table_wide_failed"] is False


@pytest.mark.parametrize("okval", [1, "yes", "True", 1.0, [1], {"a": 1}, None, 0])
def test_sf2_ok_flag_must_be_strictly_true(okval):
    calls: list = []
    entry = {"input": CODE, "ok": okval, "full_key": CODE}
    out = EP.build_moneydj_profiles([entry], fetcher=_spy(mdj_ok(), calls), now=NOW)
    cells = out["cells"][CODE]
    assert calls == []                                                            # 非嚴格 True 不得被取數
    assert all(c["status"] == "not_ready" and c["reason"].startswith("代碼無法對照：") for c in cells.values())


def test_sf2_strict_true_is_fetched():
    calls: list = []
    out = EP.build_moneydj_profiles([{"input": CODE, "ok": True, "full_key": CODE}], fetcher=_spy(mdj_ok(), calls), now=NOW)
    assert calls == [CODE] and out["cells"][CODE]["fund_name"]["status"] == "ok"


def test_sf3_ok_cells_carry_no_reason_and_missing_cells_always_carry_one():
    _, cells, _ = _one(mdj_ok())
    for f in EP.MONEYDJ_CELL_FIELDS:
        if cells[f]["status"] == "ok":
            assert cells[f]["reason"] is None, f
    assert all(cells[f]["status"] == "ok" for f in EP.MONEYDJ_CELL_FIELDS)
    for f in ("ccy", "mgmt_fee_rate_pct"):
        assert cells[f]["reason"]
    _, bad, _ = _one(mdj_ok(bound=False))
    assert all(bad[f]["reason"] for f in bad)


def test_existing_build_profiles_behaviour_is_untouched_and_default_fetchers_unchanged(monkeypatch):
    import importlib
    fresh = importlib.import_module("services.v2_tables.exp_profile")
    names = [getattr(f, "__name__", "") for f in fresh.DECLARED_CACHED_FUNCTIONS]
    assert names[0] == "fetch_moneydj_basic_fields"
    assert EP.SOURCES == ("MoneyDJ", "TDCC", "FundClear")
    assert EP.CELL_FIELDS == ("fund_name", "ccy", "inception_on", "dividend_policy", "mgmt_fee_rate_pct")

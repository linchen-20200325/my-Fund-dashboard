# -*- coding: utf-8 -*-
"""S7 ③「新鮮度」資料層 view model（`ui_v3/viewmodels/settings_health_freshness.py`）的離線契約與負控。

依據：F5 amendment（`docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md`）§2 ③。
範圍（刻意窄）：只測純 view model；沒有 renderer、registry／app_preview 變更、取數或真實資料。
`delay_fn` 由測試注入：正向用現行算式 `services.v2_domain.freshness.delay_days`（證明可與 SSOT 銜接），其餘用替身。

固定的事實：
1. 分母＝ok 且有 as_of 的列；ok 但無 as_of → no_as_of_keys（缺值），非 ok 列不在本軸；
2. 有 as_of 的列只承載延遲日數與恆為 undetermined 的 freshness_state；不判新舊、不寫「正常」；
3. 延遲算不出來（沒有 fetched_at／算式拒絕）→ delay_days None＋原因碼（不補 0、不以 as_of 代替）；負延遲如實承載並標 negative_delay；
4. 類別未評估 → 分母 None（無從計數≠0）；已評估但沒有可判列 → 真的 0（兩者可區分）；
5. 模組內只有 0／1 兩個整數常數（沒有任何門檻天數）、沒有時間 import、沒有除法、沒有比例／整體／可用／授權欄位；
6. 同輸入同輸出；fail-closed。

本機執行（只需標準函式庫與 repo 內 `shared`／`services.v2_domain.freshness`）：
    pytest tests/ui_v3/test_ui_v3_settings_health_freshness.py -q --noconftest -p no:cacheprovider
"""
from __future__ import annotations

import ast
import dataclasses
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from services.v2_domain.freshness import delay_days as real_delay_days
from ui_v3.viewmodels import settings_health as sh
from ui_v3.viewmodels import settings_health_freshness as sf
from ui_v3.viewmodels.common import FRESH_UNDETERMINED, STATUS_FAILED, STATUS_MISSING, STATUS_OK
from ui_v3.viewmodels.market_page import DomainStatus

MODULE = ROOT / "ui_v3" / "viewmodels" / "settings_health_freshness.py"
D_OK = DomainStatus("taiex", "series_taiex", STATUS_OK, None, "Yahoo FAKE", "2026-11-02", "2026-11-03T06:00:00+00:00")
D_SAME = DomainStatus("sp500", "series_sp500", STATUS_OK, None, "Yahoo FAKE", "2026-11-03", "2026-11-03T06:00:00+00:00")
D_NO_ASOF = DomainStatus("vix", "series_vix", STATUS_OK, None, "Yahoo FAKE", None, "2026-11-03T06:00:00+00:00")
D_NO_FETCH = DomainStatus("us10y", "series_us10y", STATUS_OK, None, "FRED FAKE", "2026-11-02", None)
D_FAILED = DomainStatus("us2y", "series_us2y", STATUS_FAILED, "fetch_failed", None, None, None)
D_MISSING = DomainStatus("extra", "series_x", STATUS_MISSING, "missing", None, None, None)
D_FAILED_WITH_DATE = DomainStatus("us2y", "series_us2y", STATUS_FAILED, "fetch_failed", None, "2026-11-02", "2026-11-03T06:00:00+00:00")
D_FUTURE = DomainStatus("nasdaq", "series_n", STATUS_OK, None, "FAKE", "2026-11-05", "2026-11-03T06:00:00+00:00")
D_BAD_DATE = DomainStatus("msci", "series_m", STATUS_OK, None, "FAKE", "not-a-date", "2026-11-03T06:00:00+00:00")

CATEGORY = {"taiex": "market", "sp500": "market", "vix": "market", "extra": "market", "nasdaq": "market", "msci": "market",
            "us10y": "rates", "us2y": "rates"}


def health(rows, coverage=None):
    if coverage is None:
        used = {CATEGORY[r.key] for r in rows}
        coverage = {k: (sh.COVERAGE_COVERED if k in used else sh.COVERAGE_NOT_EVALUATED) for k in sh.HEALTH_CATEGORY_KEYS}
    return sh.build_settings_health(rows, row_category=CATEGORY, coverage=coverage)


def cat(model, key):
    return next(c for c in model.categories if c.category_key == key)


def fn_const(n):
    return lambda a, f: n


# ───────── 正向 ─────────

def test_carries_delay_days_from_the_injected_ssot_function_and_never_judges_old_or_new():
    m = sf.build_freshness(health([D_OK, D_SAME]), delay_fn=real_delay_days)
    market = cat(m, "market")
    by = {r.key: r for r in market.rows}
    assert by["taiex"].delay_days == 1 and by["sp500"].delay_days == 0
    assert market.denominator == 2 and market.basis == sf.BASIS_JUDGEABLE
    assert all(r.freshness_state == FRESH_UNDETERMINED and r.reason_code is None and r.anomaly is None for r in market.rows)


def test_ok_without_as_of_is_listed_as_missing_and_not_in_the_denominator():
    m = sf.build_freshness(health([D_OK, D_NO_ASOF]), delay_fn=real_delay_days)
    market = cat(m, "market")
    assert market.denominator == 1 and market.no_as_of_keys == ("vix",)
    assert [r.key for r in market.rows] == ["taiex"]


def test_non_ok_rows_are_not_judged_on_this_axis():
    m = sf.build_freshness(health([D_OK, D_FAILED, D_MISSING]), delay_fn=real_delay_days)
    assert cat(m, "market").denominator == 1 and [r.key for r in cat(m, "market").rows] == ["taiex"]
    rates = cat(m, "rates")
    assert rates.basis == sf.BASIS_NONE_JUDGEABLE and rates.denominator == 0 and rates.rows == ()
    assert cat(m, "market").no_as_of_keys == () and rates.no_as_of_keys == ()      # 非 ok 且沒有 as_of 的列也不得混進「缺 as_of」清單


def test_non_ok_row_that_carries_a_date_is_still_not_judged_here():
    m = sf.build_freshness(health([D_OK, D_FAILED_WITH_DATE]), delay_fn=real_delay_days)
    rates = cat(m, "rates")
    assert rates.denominator == 0 and rates.rows == () and rates.no_as_of_keys == ()


# ───────── 缺值：不補 0、不以他欄代替 ─────────

def test_missing_fetched_at_gives_no_delay_and_a_reason_code_not_zero():
    m = sf.build_freshness(health([D_NO_FETCH]), delay_fn=real_delay_days)
    row = cat(m, "rates").rows[0]
    assert row.delay_days is None and row.reason_code == sf.REASON_FETCHED_AT_MISSING and row.fetched_at is None


def test_delay_function_rejecting_the_input_gives_a_reason_code_and_never_a_value():
    m = sf.build_freshness(health([D_BAD_DATE]), delay_fn=real_delay_days)
    row = cat(m, "market").rows[0]
    assert row.delay_days is None and row.reason_code == sf.REASON_DELAY_UNREADABLE


def test_negative_delay_is_carried_as_is_and_flagged_not_corrected():
    m = sf.build_freshness(health([D_FUTURE]), delay_fn=real_delay_days)
    row = cat(m, "market").rows[0]
    assert row.delay_days == -2 and row.anomaly == sf.ANOMALY_NEGATIVE_DELAY and row.reason_code is None


def test_uncovered_category_has_no_denominator_but_a_covered_empty_one_has_a_real_zero():
    m = sf.build_freshness(health([D_FAILED]), delay_fn=real_delay_days)
    assert cat(m, "market").basis == sf.BASIS_NOT_EVALUATED and cat(m, "market").denominator is None
    assert cat(m, "rates").basis == sf.BASIS_NONE_JUDGEABLE and cat(m, "rates").denominator == 0


def test_delay_function_returning_a_non_int_is_a_caller_bug_and_fails_loud():
    for bad in (None, "1", 1.0, True):
        with pytest.raises(TypeError):
            sf.build_freshness(health([D_OK]), delay_fn=fn_const(bad))


@pytest.mark.parametrize("bad", [None, "x", 5])
def test_delay_fn_must_be_callable(bad):
    with pytest.raises(TypeError):
        sf.build_freshness(health([D_OK]), delay_fn=bad)


def test_model_must_be_a_settings_health_model():
    with pytest.raises(TypeError):
        sf.build_freshness({"categories": []}, delay_fn=real_delay_days)


# ───────── 不變式直接建構（變異負控）─────────

def _row(**over):
    base = dict(key="taiex", category_key="market", as_of="2026-11-02", fetched_at="2026-11-03T06:00:00+00:00", delay_days=1)
    base.update(over)
    return sf.FreshnessRow(**base)


@pytest.mark.parametrize("build", [
    lambda: _row(delay_days=None),                                                  # 算不出卻沒原因碼（缺值被吞）
    lambda: _row(delay_days=None, reason_code=sf.REASON_FETCHED_AT_MISSING),        # 有取得時間卻說缺
    lambda: _row(delay_days=None, fetched_at=None, reason_code=sf.REASON_DELAY_UNREADABLE),  # 沒取得時間卻說算式拒絕
    lambda: _row(delay_days=None, fetched_at=None, reason_code=sf.REASON_FETCHED_AT_MISSING, anomaly="negative_delay"),
    lambda: _row(delay_days=1, reason_code=sf.REASON_DELAY_UNREADABLE),             # 有值又帶原因
    lambda: _row(delay_days=1, fetched_at=None),                                    # 有值卻沒有取得時間
    lambda: _row(delay_days=-1),                                                    # 負值沒標記
    lambda: _row(delay_days=1, anomaly="negative_delay"),                           # 非負卻標負
    lambda: _row(delay_days=True),
    lambda: _row(as_of=None),
    lambda: _row(freshness_state="fresh"),                                          # 判新鮮
    lambda: _row(freshness_state="stale"),                                          # 判過期
    lambda: _row(category_key="nope"),
    lambda: sf.CategoryFreshness("market", sh.COVERAGE_NOT_WIRED, 0),               # 未評估卻有 0（把缺值變 0）
    lambda: sf.CategoryFreshness("market", sh.COVERAGE_NOT_WIRED, None, no_as_of_keys=("a",)),
    lambda: sf.CategoryFreshness("market", sh.COVERAGE_COVERED, None),              # 已評估卻無分母
    lambda: sf.CategoryFreshness("market", sh.COVERAGE_COVERED, 1, rows=()),        # 分母≠列數
    lambda: sf.CategoryFreshness("market", sh.COVERAGE_COVERED, 1, rows=(_row(category_key="rates"),)),
    lambda: sf.CategoryFreshness("market", sh.COVERAGE_COVERED, 1, rows=(_row(),), no_as_of_keys=("taiex",)),
    lambda: sf.FreshnessModel(()),
])
def test_invariant_violations_are_rejected_at_construction(build):
    with pytest.raises((ValueError, TypeError)):
        build()


# ───────── 結構鎖：沒有門檻數字、沒有時間、沒有除法、沒有判定／可用欄位 ─────────

def _tree():
    return ast.parse(MODULE.read_text(encoding="utf-8"))


def test_module_has_only_zero_and_one_as_integer_constants_so_no_threshold_days_can_exist():
    ints = {n.value for n in ast.walk(_tree()) if isinstance(n, ast.Constant) and isinstance(n.value, int) and not isinstance(n.value, bool)}
    assert ints <= {0, 1}, ints


def test_module_imports_no_time_source_and_nothing_but_stdlib_and_ui_v3():
    mods = set()
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add((n.module or "").split(".")[0])
    assert mods <= {"__future__", "dataclasses", "typing", "ui_v3"}, mods


def test_module_has_no_division_and_no_clock_calls():
    for n in ast.walk(_tree()):
        assert not (isinstance(n, (ast.BinOp, ast.AugAssign)) and isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod)))
        if isinstance(n, ast.Attribute):
            assert n.attr not in {"now", "today", "utcnow", "time", "monotonic", "perf_counter"}


def test_no_judgement_ratio_overall_usable_or_authorized_identifier_in_the_module():
    banned = ("fresh_", "stale", "expired", "overdue", "normal", "ratio", "percent", "pct", "overall", "score", "grade", "weight",
              "usable", "allowed", "authorized", "permitted", "health")
    names = set()
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Name):
            names.add(n.id)
        elif isinstance(n, ast.Attribute):
            names.add(n.attr)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.keyword) and n.arg:
            names.add(n.arg)
    hits = sorted(i for i in names if any(b in i.lower() for b in banned) and i not in {"settings_health", "SettingsHealthModel", "HEALTH_CATEGORY_KEYS", "FRESH_UNDETERMINED"})
    assert hits == [], hits


def test_dataclass_fields_have_no_threshold_judgement_or_ratio_names():
    banned = ("threshold", "stale", "expired", "overdue", "normal", "ratio", "percent", "overall", "score", "usable", "allowed", "authorized")
    for cls in (sf.FreshnessRow, sf.CategoryFreshness, sf.FreshnessModel):
        names = [f.name for f in dataclasses.fields(cls)] + [n for n in dir(cls) if not n.startswith("_")]
        assert not [n for n in names if any(b in n for b in banned)], (cls.__name__, names)


def test_negative_controls_the_structural_scans_turn_red_on_violations():
    tree = ast.parse("def f(a):\n    return a > 7 or a / 2 or datetime.now()\n")
    assert 7 in {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)}
    assert any(isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) for n in ast.walk(tree))
    assert any(isinstance(n, ast.Attribute) and n.attr == "now" for n in ast.walk(tree))


def test_docstring_states_the_pending_rulings_and_not_usable_not_authorized():
    src = MODULE.read_text(encoding="utf-8")
    for needle in ("待裁", "不讀現在時間", "不是距今", "Q-05", "新鮮度資訊≠可用≠已授權", "不判新舊", "不得配畫面字樣", "不得為「0／0」"):
        assert needle in src, needle


# ───────── 確定性 ─────────

def test_same_input_same_output_and_category_order_is_fixed():
    rows = [D_OK, D_NO_ASOF, D_NO_FETCH]
    one = sf.build_freshness(health(rows), delay_fn=real_delay_days)
    two = sf.build_freshness(health(rows), delay_fn=real_delay_days)
    assert one == two and tuple(c.category_key for c in one.categories) == sh.HEALTH_CATEGORY_KEYS


def test_module_has_no_screen_wording_in_runtime_string_constants():
    """模組內可執行的字串常數（不含 docstring 與註解）不得出現畫面字樣：正常／百分比／0/0／「N 項新鮮」。"""
    import ast
    import inspect
    tree = ast.parse(inspect.getsource(sf))
    doc_ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                doc_ids.add(id(first.value))
    consts = [n.value for n in ast.walk(tree)
              if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc_ids]
    for c in consts:
        for banned in ("正常", "%", "0/0", "0／0", "項新鮮", "項正常"):
            assert banned not in c, (banned, c)

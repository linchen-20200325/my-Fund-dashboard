# -*- coding: utf-8 -*-
import ast, dataclasses, pathlib
import pytest
from ui_v3.viewmodels import settings_health_axes as ax

SRC = pathlib.Path(ax.__file__)
REQ = ("schema", "unit", "ccy")
def good(key="a", **kw):
    d = dict(key=key, required_checks=REQ, results={c: "pass" for c in REQ}); d.update(kw); return ax.CorrectnessInput(**d)

# ── ②正確性 ──
def test_all_required_pass_is_passed():
    r = ax.build_correctness(["a"], [good()])
    assert (r.basis, r.denominator, r.passed) == (ax.BASIS_EVALUABLE, 1, 1)

def test_fetch_success_is_not_verified_no_checks_run():
    r = ax.build_correctness(["a"], [ax.CorrectnessInput(key="a", required_checks=REQ, results={})])
    assert r.undetermined == 1 and r.item_results[0].reason_code == ax.REASON_CHECK_NOT_RUN and r.passed == 0

def test_unapproved_check_list_is_undetermined_not_passed_not_missing():
    for rc in (None, ()):
        r = ax.build_correctness(["a"], [ax.CorrectnessInput(key="a", required_checks=rc, results={"x": "pass"})])
        assert r.item_results[0].state == ax.ITEM_UNDETERMINED and r.item_results[0].reason_code == ax.REASON_REQUIRED_CHECKS_UNAPPROVED

def test_fail_beats_undetermined():
    r = ax.build_correctness(["a"], [ax.CorrectnessInput(key="a", required_checks=REQ, results={"schema": "fail", "unit": "undetermined"})])
    assert r.item_results[0].state == ax.ITEM_FAILED and r.item_results[0].failed_checks == ("schema",)

@pytest.mark.parametrize("bad", ["ok", "PASS", "", None, 1, True])
def test_unknown_result_value_is_not_pass(bad):
    r = ax.build_correctness(["a"], [ax.CorrectnessInput(key="a", required_checks=REQ, results={"schema": "pass", "unit": "pass", "ccy": bad})])
    assert r.item_results[0].state == ax.ITEM_UNDETERMINED

def test_extra_passing_checks_do_not_pad_required():
    r = ax.build_correctness(["a"], [ax.CorrectnessInput(key="a", required_checks=("schema", "unit"), results={"schema": "pass", "extra1": "pass", "extra2": "pass"})])
    assert r.item_results[0].state == ax.ITEM_UNDETERMINED and r.item_results[0].unrun_checks == ("unit",)

def test_not_applicable_requires_proof_reference():
    r = ax.build_correctness(["a", "b"], [good("a", applicable=False, na_basis_ref="rule.fx_na_twd"), ax.CorrectnessInput(key="b", required_checks=REQ, results={})])
    assert r.not_applicable == 1 and r.undetermined == 1 and r.passed == 0
    with pytest.raises(TypeError): ax.CorrectnessInput(key="a", applicable=None)

def test_not_applicable_without_basis_is_undetermined_not_na():
    r = ax.build_correctness(["a"], [good("a", applicable=False)])                  # 無依據引用
    assert r.not_applicable == 0 and r.item_results[0].state == ax.ITEM_UNDETERMINED and r.item_results[0].reason_code == ax.REASON_NA_UNPROVEN

def test_na_basis_on_applicable_item_rejected_and_blank_ref_rejected():
    with pytest.raises(ValueError): good("a", applicable=True, na_basis_ref="rule.x")
    with pytest.raises(ValueError): good("a", applicable=False, na_basis_ref="  ")

def test_no_applicable_denominator_or_ratio_provided():
    names = {f.name for f in dataclasses.fields(ax.CorrectnessAxis)}
    assert not (names & {"applicable_denominator", "applicable_total", "ratio", "percent"})

def test_population_undefined_has_no_counts():
    r = ax.build_correctness(None, [good()])
    assert r.basis == ax.BASIS_POPULATION_UNDEFINED and r.denominator is None and r.passed is None and r.item_results == ()

def test_zero_denominator_is_not_zero_over_zero_or_full():
    r = ax.build_correctness([], [good()])
    assert r.basis == ax.BASIS_ZERO_DENOMINATOR and r.denominator == 0

def test_population_item_without_row_is_undetermined_not_passed():
    r = ax.build_correctness(["a", "b"], [good("a")])
    assert r.passed == 1 and r.undetermined == 1 and r.item_results[1].reason_code == ax.REASON_NO_RESULT_ROW

def test_outside_population_rows_not_counted():
    r = ax.build_correctness(["a"], [good("a"), good("z")])
    assert r.denominator == 1 and r.passed == 1 and r.outside_population == ("z",)

def test_counts_mutually_exclusive_and_sum_to_denominator():
    ins = [good("a"), ax.CorrectnessInput(key="b", required_checks=REQ, results={"schema": "fail"}), good("c", applicable=False, na_basis_ref="rule.na")]
    r = ax.build_correctness(["a", "b", "c", "d"], ins)
    assert r.passed + r.failed + r.undetermined + r.not_applicable == r.denominator == 4

def test_duplicate_population_or_input_keys_rejected():
    with pytest.raises(ValueError): ax.build_correctness(["a", "a"], [])
    with pytest.raises(ValueError): ax.build_correctness(["a"], [good("a"), good("a")])

def test_str_population_rejected():
    with pytest.raises(TypeError): ax.build_correctness("abc", [])

def test_deterministic():
    a = ax.build_correctness(["a", "b"], [good("a")]); b = ax.build_correctness(["a", "b"], [good("a")])
    assert a == b

# ── ④OneBrain 分析完整度（兩層母集：全需求 demand／已證合法合格 qualified）──
OB = ax.build_onebrain_completeness

def test_onebrain_demand_undefined_no_counts():
    r = OB(None, None, ["e1"])
    assert r.basis == ax.BASIS_POPULATION_UNDEFINED and all(getattr(r, n) is None for n in ("demand_total", "qualified_total", "analyzed", "not_qualified", "unread", "rights_unverified"))

def test_onebrain_qualified_undefined_numerator_not_computable():
    r = OB(["e1", "e2"], None, ["e1"], ax.OneBrainDims(unread=("e2",)))
    assert r.basis == ax.BASIS_QUALIFIED_UNDEFINED and r.demand_total == 2 and r.analyzed is None and r.qualified_total is None and r.unread == 1

def test_onebrain_zero_demand_is_not_complete_or_100_percent():
    r = OB([], [], [])
    assert r.basis == ax.BASIS_ZERO_DENOMINATOR and (r.demand_total, r.qualified_total, r.analyzed) == (0, 0, 0)

def test_onebrain_qualified_must_be_subset_of_demand():
    with pytest.raises(ValueError): OB(["e1"], ["e1", "ghost"], [])
    with pytest.raises(ValueError): OB([], ["e1"], [])

def test_onebrain_unproven_lawful_never_in_qualified_denominator_or_numerator():
    """e2 未證合法（不在 qualified）：即使「已分析」也不灌分子，另列 analyzed_not_qualified；合格分母不含它。"""
    r = OB(["e1", "e2", "e3"], ["e1"], ["e1", "e2"])
    assert (r.demand_total, r.qualified_total, r.analyzed, r.not_qualified) == (3, 1, 1, 2)
    assert r.analyzed_not_qualified == ("e2",)

def test_onebrain_isolation_does_not_shrink_demand_or_claim_complete():
    """權利隔離的來源：需求項仍在 demand、計入 rights_unverified；全部合格項都已分析≠完整。"""
    d = ax.OneBrainDims(rights_unverified=("e2", "e3"))
    r = OB(["e1", "e2", "e3"], ["e1"], ["e1"], d)
    assert r.analyzed == r.qualified_total == 1 and r.demand_total == 3 and r.rights_unverified == 2 and r.not_qualified == 2
    assert not any(n in {f.name for f in dataclasses.fields(r)} for n in ("complete", "is_complete", "ratio", "percent", "overall", "status"))

def test_onebrain_dims_counted_over_demand_independent_none_unknown():
    d = ax.OneBrainDims(unread=("e1",), expired=("e1", "e2"), rights_unverified=("e2", "ghost"))
    r = OB(["e1", "e2", "e3"], ["e3"], ["e3"], d)
    assert (r.unread, r.expired, r.rights_unverified) == (1, 2, 1)       # ghost 不在 demand → 不計
    assert r.refused is None and r.counter_gap is None                    # 未提供≠0
    assert not hasattr(r, "incomplete") and not hasattr(r, "unfinished")

def test_onebrain_dims_do_not_enter_numerator():
    d = ax.OneBrainDims(rights_unverified=("e1",), refused=("e1",), expired=("e1",), counter_gap=("e1",))
    r = OB(["e1"], ["e1"], ["e1"], d)
    assert r.analyzed == 1 and r.rights_unverified == r.refused == r.expired == r.counter_gap == 1   # 單列、不扣分子、不併

def test_onebrain_outside_demand_listed_not_counted():
    r = OB(["e1"], ["e1"], ["e1", "zzz"])
    assert r.analyzed == 1 and r.outside_demand == ("zzz",)

def test_onebrain_independent_of_data_health_inputs():
    import inspect
    assert set(inspect.signature(OB).parameters) == {"demand", "qualified", "analyzed", "dims"}   # 沒有①②③任何輸入

def test_onebrain_duplicate_keys_rejected():
    with pytest.raises(ValueError): OB(["e1", "e1"], [], [])
    with pytest.raises(ValueError): OB(["e1"], ["e1"], ["e1", "e1"])

def test_onebrain_axis_validates_invariants_on_direct_construction():
    with pytest.raises(ValueError): ax.OneBrainAxis(ax.BASIS_EVALUABLE, 2, 1, 2, 1, None, None, None, None, None)      # 分子>合格
    with pytest.raises(ValueError): ax.OneBrainAxis(ax.BASIS_EVALUABLE, 3, 1, 1, 1, None, None, None, None, None)      # 未合格數不符
    with pytest.raises(ValueError): ax.OneBrainAxis(ax.BASIS_POPULATION_UNDEFINED, 0, None, None, None, None, None, None, None, None)
    with pytest.raises(ValueError): ax.OneBrainAxis(ax.BASIS_QUALIFIED_UNDEFINED, 2, 1, None, None, None, None, None, None, None)
    with pytest.raises(ValueError): ax.CorrectnessAxis(ax.BASIS_EVALUABLE, 2, 1, 0, 0, 0, ())

# ── 四軸並列：不合成、無燈號、無權利、無時間 ──
def test_four_axes_has_only_four_fields_no_overall():
    names = [f.name for f in dataclasses.fields(ax.FourAxes)]
    assert names == ["completeness", "correctness", "freshness", "onebrain"]

def test_four_axes_requires_inputs_no_default_fill():
    c = ax.build_correctness(None, []); o = ax.build_onebrain_completeness(None, None, [])
    with pytest.raises(ValueError): ax.FourAxes(None, c, object(), o)
    with pytest.raises(TypeError): ax.FourAxes(object(), object(), object(), o)
    assert ax.FourAxes(object(), c, object(), o).correctness is c

def _tree(): return ast.parse(SRC.read_text(encoding="utf-8"))

def test_module_has_no_time_or_signal_or_rights_imports():
    mods = set()
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Import): mods |= {a.name.split(".")[0] for a in n.names}
        if isinstance(n, ast.ImportFrom): mods.add((n.module or "").split(".")[0])
    assert not (mods & {"datetime", "time", "pandas", "numpy", "requests", "streamlit"})
    src = SRC.read_text(encoding="utf-8")
    for bad in ("signal_thresholds", "policy_tier", "restricted_sources", "ttls"):
        assert f"import {bad}" not in src and f"from shared.{bad}" not in src

def test_dataclass_fields_have_no_rights_light_ttl_names():
    banned = ("right", "light", "ttl", "verdict", "conclusion", "action", "score", "rating", "overall", "total_health", "percent", "ratio", "fetch_ok", "now")
    for cls in (ax.CorrectnessInput, ax.CorrectnessAxis, ax.OneBrainAxis, ax.OneBrainDims, ax.FourAxes, ax.ItemResult):
        for f in dataclasses.fields(cls):
            if f.name == "rights_unverified" and cls in (ax.OneBrainAxis, ax.OneBrainDims):
                continue                                     # ④ 唯一允許：權利未核「維度」單獨計數（67 §8.12 第 3 點），不進分子、不併軸
            assert not any(b in f.name.lower() for b in banned), (cls.__name__, f.name)

def test_no_float_fields_or_division():
    for n in ast.walk(_tree()):
        assert not (isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod))), "不得有除法（不造比例）"
        assert not (isinstance(n, ast.Constant) and isinstance(n.value, float))

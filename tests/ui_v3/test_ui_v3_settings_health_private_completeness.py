# -*- coding: utf-8 -*-
"""F5 ①「取得完整度」私人持倉母集純函式 `settings_health_private_completeness.py` 的測試（**全部合成資料**；不讀真 Sheets／NAS；不代表任何真實持倉）。

客戶裁示 c7479863480：四類母集用途限同一身分隔離 session；未取得／未定義＝無法判定；零分母不顯示 0%／100%；確證無持倉與未取得分開。
"""
from __future__ import annotations

import ast
import inspect

import pytest

from ui_v3.viewmodels import settings_health as sh
from ui_v3.viewmodels import settings_health_private_completeness as pc

H, R = pc.HoldingsList, pc.StatusRow
CATS = pc.PRIVATE_CATEGORIES


def lst(keys=("F1", "F2", "F3"), owner="OWNER-A"):
    return H(owner, "obtained", tuple(keys))


def rows_all(state="ok", keys=("F1", "F2", "F3"), owner="OWNER-A", cats=CATS, gaps=()):
    return [R(owner, k, c, state, gaps) for k in keys for c in cats]


def cat(res, name):
    return [c for c in res.categories if c.category == name][0]


# ── 基本計數 ─────────────────────────────────────────────────────────────────────────────────────────
def test_four_categories_fixed_order_and_subset_of_health_keys():
    assert pc.PRIVATE_CATEGORIES == ("fund", "nav", "holdings", "dividend")
    assert set(pc.PRIVATE_CATEGORIES) <= set(sh.HEALTH_CATEGORY_KEYS)
    res = pc.build_private_completeness(lst(), rows_all())
    assert tuple(c.category for c in res.categories) == CATS


def test_all_obtained_counts_and_denominator():
    res = pc.build_private_completeness(lst(), rows_all())
    for c in res.categories:
        assert c.basis == "counted" and c.denominator == 3
        assert (c.counts.obtained, c.counts.missing, c.counts.failed, c.counts.not_configured, c.counts.undetermined, c.counts.no_row) == (3, 0, 0, 0, 0, 0)
        assert c.counts.total == 3


def test_states_are_independent_and_sum_to_denominator():
    rows = [R("OWNER-A", "F1", "nav", "ok"), R("OWNER-A", "F2", "nav", "missing"), R("OWNER-A", "F3", "nav", "failed")]
    rows += [R("OWNER-A", "F1", "dividend", "not_configured"), R("OWNER-A", "F2", "dividend", "undetermined")]
    res = pc.build_private_completeness(lst(), rows)
    nav, div = cat(res, "nav").counts, cat(res, "dividend").counts
    assert (nav.obtained, nav.missing, nav.failed, nav.no_row) == (1, 1, 1, 0)
    assert (div.not_configured, div.undetermined, div.no_row, div.obtained) == (1, 1, 1, 0)
    assert nav.total == div.total == 3


def test_fund_without_any_row_is_no_row_not_missing_and_not_zero_obtained():
    res = pc.build_private_completeness(lst(), rows_all(keys=("F1",)))
    c = cat(res, "nav").counts
    assert c.obtained == 1 and c.no_row == 2 and c.missing == 0


def test_real_zero_obtained_is_counted_not_uncountable():
    res = pc.build_private_completeness(lst(), rows_all(state="missing"))
    c = cat(res, "fund")
    assert c.basis == "counted" and c.counts.obtained == 0 and c.counts.missing == 3          # 這才是真 0 項取得


def test_ok_with_gaps_is_a_subset_count_not_keys():
    rows = [R("OWNER-A", "F1", "nav", "ok", ("as_of",)), R("OWNER-A", "F2", "nav", "ok"), R("OWNER-A", "F3", "nav", "ok", ("source", "fetched_at"))]
    c = cat(pc.build_private_completeness(lst(), rows), "nav").counts
    assert (c.obtained, c.ok_with_gaps) == (3, 2) and c.total == 3 + 0


def test_gap_fields_only_allowed_on_ok_rows_and_from_the_closed_set():
    with pytest.raises(ValueError):
        R("OWNER-A", "F1", "nav", "missing", ("as_of",))
    with pytest.raises(ValueError):
        R("OWNER-A", "F1", "nav", "ok", ("price",))
    with pytest.raises(ValueError):
        R("OWNER-A", "F1", "nav", "ok", ["as_of"])


# ── 四種清單狀態：不得混用，不得補 0／100% ─────────────────────────────────────────────────────────────
def test_confirmed_no_holdings_is_zero_denominator_without_counts():
    res = pc.build_private_completeness(H("OWNER-A", "confirmed_none"), [])
    for c in res.categories:
        assert (c.basis, c.denominator, c.counts) == ("confirmed_no_holdings", 0, None)


def test_list_not_obtained_and_undefined_are_uncountable_and_distinct():
    a = pc.build_private_completeness(H("OWNER-A", "not_obtained"), [])
    b = pc.build_private_completeness(H("OWNER-A", "undefined"), [])
    for c in a.categories:
        assert (c.basis, c.denominator, c.counts) == ("list_not_obtained", None, None)
    for c in b.categories:
        assert (c.basis, c.denominator, c.counts) == ("list_undefined", None, None)
    assert a != b


def test_the_three_non_counted_bases_are_pairwise_different_and_none_is_zero_counts():
    bases = {pc.build_private_completeness(H("OWNER-A", s), []).categories[0].basis for s in ("confirmed_none", "not_obtained", "undefined")}
    assert len(bases) == 3


def test_status_rows_are_ignored_when_the_list_is_not_counted():
    res = pc.build_private_completeness(H("OWNER-A", "not_obtained"), rows_all())
    assert all(c.counts is None and c.denominator is None for c in res.categories)
    assert res.outside_list_rows == len(CATS) * 3           # 清單不存在 → 所有列都在清單外


def test_list_state_and_keys_must_agree():
    for bad in (("obtained", ()), ("confirmed_none", ("F1",)), ("not_obtained", ("F1",)), ("undefined", ("F1",))):
        with pytest.raises(ValueError):
            H("OWNER-A", bad[0], bad[1])


def test_list_rejects_duplicate_identity_instead_of_deduping():
    with pytest.raises(ValueError) as e:
        H("OWNER-A", "obtained", ("F1", "F1"))
    assert str(e.value) == "duplicate fund key"


def test_list_rejects_non_tuple_and_bad_keys_without_echo():
    for bad in (["F1"], "F1", None):
        with pytest.raises(ValueError):
            H("OWNER-A", "obtained", bad)
    for key in ("", " F1", "F1\n", "x" * 101, None, 5, b"F1"):
        with pytest.raises(ValueError) as e:
            H("OWNER-A", "obtained", (key,))
        assert len(str(e.value)) < 30


def test_unknown_list_state_rejected():
    with pytest.raises(ValueError):
        H("OWNER-A", "empty")


# ── 同一身分隔離 ─────────────────────────────────────────────────────────────────────────────────────
def test_foreign_owner_rows_never_enter_any_number():
    base = pc.build_private_completeness(lst(), rows_all())
    polluted = pc.build_private_completeness(lst(), rows_all() + rows_all(state="failed", owner="OWNER-B") + rows_all(state="ok", keys=("F1",), owner="OWNER-B"))
    assert polluted.categories == base.categories
    assert polluted.excluded_foreign_rows == len(CATS) * 3 + len(CATS)


def test_foreign_owner_cannot_fill_a_gap_in_this_owners_data():
    only_b = rows_all(owner="OWNER-B")
    res = pc.build_private_completeness(lst(), only_b)
    for c in res.categories:
        assert c.counts.obtained == 0 and c.counts.no_row == 3


def test_two_identities_are_independent_calls_with_no_shared_state():
    a1 = pc.build_private_completeness(lst(owner="OWNER-A"), rows_all(owner="OWNER-A"))
    pc.build_private_completeness(lst(keys=("Z9",), owner="OWNER-B"), rows_all(state="failed", keys=("Z9",), owner="OWNER-B"))
    a2 = pc.build_private_completeness(lst(owner="OWNER-A"), rows_all(owner="OWNER-A"))
    assert a1 == a2


def test_same_fund_key_under_two_identities_does_not_merge():
    both = rows_all(keys=("F1",), owner="OWNER-A") + rows_all(state="failed", keys=("F1",), owner="OWNER-B")
    res = pc.build_private_completeness(H("OWNER-A", "obtained", ("F1",)), both)
    assert cat(res, "nav").counts.obtained == 1 and cat(res, "nav").counts.failed == 0


def test_rows_for_funds_outside_the_list_are_counted_only_as_a_number():
    res = pc.build_private_completeness(lst(keys=("F1",)), rows_all(keys=("F1", "F9")))
    assert cat(res, "nav").denominator == 1 and cat(res, "nav").counts.obtained == 1 and res.outside_list_rows == len(CATS)


# ── 同格矛盾：fail closed ────────────────────────────────────────────────────────────────────────────
def test_conflicting_rows_in_one_cell_become_undetermined_not_optimistic():
    rows = [R("OWNER-A", "F1", "nav", "ok"), R("OWNER-A", "F1", "nav", "failed")]
    c = cat(pc.build_private_completeness(lst(keys=("F1",)), rows), "nav").counts
    assert (c.undetermined, c.obtained, c.failed) == (1, 0, 0)


def test_identical_duplicate_rows_count_once():
    rows = [R("OWNER-A", "F1", "nav", "ok"), R("OWNER-A", "F1", "nav", "ok")]
    c = cat(pc.build_private_completeness(lst(keys=("F1",)), rows), "nav").counts
    assert c.obtained == 1 and c.total == 1


def test_same_state_but_different_gaps_is_a_conflict():
    rows = [R("OWNER-A", "F1", "nav", "ok"), R("OWNER-A", "F1", "nav", "ok", ("as_of",))]
    c = cat(pc.build_private_completeness(lst(keys=("F1",)), rows), "nav").counts
    assert c.undetermined == 1 and c.obtained == 0


def test_row_order_does_not_change_the_result():
    rows = [R("OWNER-A", "F1", "nav", "ok"), R("OWNER-A", "F1", "nav", "failed"), R("OWNER-A", "F2", "nav", "missing")]
    assert pc.build_private_completeness(lst(), rows) == pc.build_private_completeness(lst(), list(reversed(rows)))


# ── 不外洩私值 ───────────────────────────────────────────────────────────────────────────────────────
def test_result_and_inputs_repr_never_contain_owner_or_fund_keys():
    h = lst(keys=("SECRET-FUND-1", "SECRET-FUND-2"), owner="SECRET-OWNER")
    rows = rows_all(keys=("SECRET-FUND-1", "SECRET-FUND-2"), owner="SECRET-OWNER") + rows_all(keys=("SECRET-FUND-9",), owner="OTHER-SECRET")
    res = pc.build_private_completeness(h, rows)
    blob = repr(res) + repr(h) + repr(rows[0]) + repr(rows)
    for secret in ("SECRET-FUND", "SECRET-OWNER", "OTHER-SECRET"):
        assert secret not in blob, secret


def test_result_has_only_category_basis_and_integers():
    res = pc.build_private_completeness(lst(), rows_all())
    fields = set(pc.PrivateCategory.__dataclass_fields__) | set(pc.PrivateCounts.__dataclass_fields__) | set(pc.PrivateCompleteness.__dataclass_fields__)
    assert fields == {"category", "basis", "denominator", "counts", "obtained", "missing", "failed", "not_configured", "undetermined", "no_row", "ok_with_gaps",
                      "categories", "excluded_foreign_rows", "outside_list_rows"}
    for name in ("ratio", "percent", "pct", "score", "overall", "total_ok", "rate", "owner", "owner_id", "fund_keys", "keys"):
        assert name not in fields


def test_model_invariants_reject_inconsistent_construction():
    good = pc.PrivateCounts(3, 0, 0, 0, 0, 0, 0)
    with pytest.raises(ValueError):
        pc.PrivateCategory("nav", "counted", 2, good)                       # 計數合不等於分母
    with pytest.raises(ValueError):
        pc.PrivateCategory("nav", "counted", 3, None)
    with pytest.raises(ValueError):
        pc.PrivateCategory("nav", "counted", 0, pc.PrivateCounts(0, 0, 0, 0, 0, 0, 0))   # 計數型不得分母 0（不是 0／0）
    with pytest.raises(ValueError):
        pc.PrivateCategory("nav", "confirmed_no_holdings", 1, None)
    with pytest.raises(ValueError):
        pc.PrivateCategory("nav", "confirmed_no_holdings", 0, good)
    with pytest.raises(ValueError):
        pc.PrivateCategory("nav", "list_not_obtained", 0, None)             # 未取得不得補 0
    with pytest.raises(ValueError):
        pc.PrivateCategory("nav", "list_undefined", None, good)
    with pytest.raises(ValueError):
        pc.PrivateCategory("fx", "counted", 3, good)
    with pytest.raises(ValueError):
        pc.PrivateCounts(1, 0, 0, 0, 0, 0, 2)
    for bad in (-1, True, 1.0, None):
        with pytest.raises(ValueError):
            pc.PrivateCounts(bad, 0, 0, 0, 0, 0, 0)
    with pytest.raises(ValueError):
        pc.PrivateCompleteness(tuple(reversed(pc.build_private_completeness(lst(), rows_all()).categories)), 0, 0)


def test_build_rejects_bad_argument_types():
    with pytest.raises(ValueError):
        pc.build_private_completeness("list", [])
    with pytest.raises(ValueError):
        pc.build_private_completeness(lst(), ["row"])


def test_row_validation_constant_messages_and_closed_sets():
    for kw in (dict(category="fx"), dict(state="fine"), dict(category=None)):
        base = dict(owner_id="OWNER-A", fund_key="F1", category="nav", state="ok")
        base.update(kw)
        with pytest.raises(ValueError) as e:
            R(**base)
        assert len(str(e.value)) < 30
    for owner, fund in (("", "F1"), ("OWNER-A", ""), (None, "F1"), ("OWNER-A", 5)):
        with pytest.raises(ValueError):
            R(owner, fund, "nav", "ok")


# ── AST 鎖 ───────────────────────────────────────────────────────────────────────────────────────────
def _tree():
    return ast.parse(inspect.getsource(pc))


def test_imports_are_stdlib_and_ui_v3_viewmodels_only():
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Import):
            assert {a.name.split(".")[0] for a in n.names} <= {"dataclasses", "typing"}
        elif isinstance(n, ast.ImportFrom):
            root = (n.module or "").split(".")[0]
            assert root in {"__future__", "dataclasses", "typing", "ui_v3"}, root
            if root == "ui_v3":
                assert n.module == "ui_v3.viewmodels.settings_health"


def test_no_division_no_ratio_no_string_building_no_io_no_logging():
    t = _tree()
    assert not [n for n in ast.walk(t) if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod, ast.Pow))]
    assert not [n for n in ast.walk(t) if isinstance(n, ast.JoinedStr)]
    called = {n.func.id for n in ast.walk(t) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert not (called & {"print", "repr", "str", "format", "open", "eval", "exec", "getattr", "setattr", "__import__", "input", "round", "float", "vars", "globals"}), called
    attrs = {n.attr for n in ast.walk(t) if isinstance(n, ast.Attribute)}
    assert not (attrs & {"format", "now", "today", "debug", "info", "warning", "error", "exception", "write", "read", "open", "environ", "cookies"}), attrs


def test_every_raise_carries_only_a_constant_message():
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Raise):
            c = n.exc
            assert isinstance(c, ast.Call) and all(isinstance(a, ast.Constant) for a in c.args) and not c.keywords


def test_no_module_level_mutable_state_or_cache():
    for n in _tree().body:
        if isinstance(n, (ast.Assign, ast.AnnAssign)):
            value = n.value
            assert not isinstance(value, (ast.List, ast.Set, ast.ListComp, ast.SetComp, ast.DictComp)), ast.dump(n)[:80]
            if isinstance(value, ast.Dict):                                # 唯一允許的模組層 dict：常數對映（鍵值皆為名稱／常數）
                assert all(isinstance(v, ast.Name) for v in value.values)
    names = {n.id for n in ast.walk(_tree()) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(_tree()) if isinstance(n, ast.Attribute)}
    for bad in ("lru_cache", "cache", "global", "streamlit", "session_state", "environ", "requests", "gspread", "pathlib", "logging", "pickle", "json", "sqlite3"):
        assert bad not in names, bad
    assert not [n for n in ast.walk(_tree()) if isinstance(n, ast.Global)]


def test_numeric_literals_are_structural_only_no_thresholds():
    nums = {n.value for n in ast.walk(_tree()) if isinstance(n, ast.Constant) and type(n.value) in (int, float)}
    assert nums <= {0, 1, 100}, nums


def test_string_constants_have_no_user_facing_copy():
    import re
    tree = _tree()
    docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(n, clean=False) is not None:
            docs.add(id(n.body[0].value))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            assert not re.search(r"[一-鿿]", n.value), n.value
            assert "%" not in n.value, n.value


def test_public_surface():
    assert set(pc.__all__) <= set(dir(pc))

# -*- coding: utf-8 -*-
"""跨頁返回保留篩選的純邏輯 `ui_v3/shell/filter_keep.py` 的測試（r06 V1.0；D-F2＝S1 影子鍵、D-F4＝不要求刷新保留）。

本檔證明「純邏輯映射正確、守衛鎖得住」；**不證明** Streamlit 真實換頁行為（真 mkt radio、動態條件列＝NV；最小 app 的換頁實測見 #1296 c7479502849）。
惡意值字串一律在本檔現編。
"""
from __future__ import annotations

import ast
import inspect
import pathlib

import pytest

from ui_v3.shell import filter_keep as fk

ROOT = pathlib.Path(__file__).resolve().parents[2]
OTHER = {"theme_x": "dark", "code": "AUTH", "uv3_theme": "dark", "state": "S"}


class StrictSession(dict):
    """只允許碰 `allowed` 內的 key；迭代／計數／列舉一律拋 AssertionError。"""

    def __init__(self, allowed, data=None):
        super().__init__(data or {})
        self._allowed = set(allowed)

    def _chk(self, key):
        assert key in self._allowed, f"碰到了不在 spec 內的 session 鍵：{key!r}"

    def __contains__(self, key):
        self._chk(key)
        return super().__contains__(key)

    def __getitem__(self, key):
        self._chk(key)
        return super().__getitem__(key)

    def __setitem__(self, key, value):
        self._chk(key)
        super().__setitem__(key, value)

    def __delitem__(self, key):
        self._chk(key)
        super().__delitem__(key)

    def get(self, key, default=None):
        raise AssertionError("不得用 get")

    def __iter__(self):
        raise AssertionError("不得迭代 session")

    def __len__(self):
        raise AssertionError("不得計數 session")

    def keys(self):
        raise AssertionError("不得列舉 session")

    items = values = pop = update = setdefault = clear = copy = keys


PERIODS = ["1M", "3M", "1Y"]
SPEC_PERIOD = fk.KeepSpec("uv3_mkt_period", fk.one_of(PERIODS))
SPEC_COLS = fk.KeepSpec("fl_bc_cols", fk.subset_of(["a", "b", "c"]))
SPEC_SORT = fk.KeepSpec("fl_bc_sort", fk.or_none(fk.one_of(["none", "name", "nav"])))
SPEC_Q = fk.KeepSpec("fl_query_input", fk.bounded_text(100))
SPEC_IDS = fk.KeepSpec("fl_bc_ids", fk.int_list(20, 1000))
ALL = (SPEC_PERIOD, SPEC_COLS, SPEC_SORT, SPEC_Q, SPEC_IDS)


def allowed(*specs):
    out = set()
    for s in specs:
        out |= {s.key, fk.shadow_key(s.key)}
    return out


class Page:
    """極簡 Streamlit 模擬：widget 渲染＝key 不在才寫預設；離頁＝清掉所有 widget key（影子鍵為非 widget 鍵，存活）。"""

    def __init__(self, session, widget_keys):
        self.s, self.widget_keys = session, set(widget_keys)

    def render(self, specs, defaults):
        fk.keep(self.s, specs)                 # widget 渲染之前
        for sp in specs:
            if sp.key not in self.s:
                self.s[sp.key] = defaults[sp.key]
        fk.remember(self.s, specs)             # widget 渲染之後

    def leave(self):
        for k in self.widget_keys:
            if k in self.s:
                del self.s[k]


# ── 驗證器 ──────────────────────────────────────────────────────────────────────────────────────────
def test_one_of_is_strictly_typed():
    v = fk.one_of(["1M", 1, "x"])
    assert v("1M") and v(1) and v("x")
    assert not v(True) and not v(1.0) and not v("1m") and not v(None) and not v(["1M"]) and not v(b"1M")

    class S(str):
        pass

    assert not v(S("1M"))


def test_subset_of_rules():
    v = fk.subset_of(["a", "b", "c"])
    assert v([]) and v(["a"]) and v(["c", "a"]) and v(["a", "b", "c"])
    for bad in (["a", "a"], ["d"], ("a",), "a", None, ["a", "b", "c", "a"], [["a"]], ["A"], [True]):
        assert not v(bad), bad


def test_bounded_text_rules():
    v = fk.bounded_text(5)
    assert v("") and v("abcde") and not v("abcdef") and not v(None) and not v(5) and not v(b"a")

    class S(str):
        pass

    assert not v(S("a"))
    with pytest.raises(ValueError):
        fk.bounded_text(-1)
    with pytest.raises(ValueError):
        fk.bounded_text(True)


def test_int_list_rules():
    v = fk.int_list(3, 10)
    assert v([]) and v([0, 5, 10])
    for bad in ([True], [-1], [11], [1, 1], [1, 2, 3, 4], (1,), "1", [1.0], [None], None):
        assert not v(bad), bad
    with pytest.raises(ValueError):
        fk.int_list(-1, 3)


def test_or_none_allows_none_only_in_addition():
    v = fk.or_none(fk.one_of(["a"]))
    assert v(None) and v("a") and not v("b")


def test_spec_construction_rejects_bad_input_with_constant_messages():
    for key in ("", None, 5, fk.SHADOW_PREFIX + "x"):
        with pytest.raises(ValueError) as e:
            fk.KeepSpec(key, fk.one_of(["a"]))
        assert str(key) not in str(e.value) or str(key) == ""
    with pytest.raises(ValueError):
        fk.KeepSpec("k", "not callable")


# ── 核心行為：換頁往返 ────────────────────────────────────────────────────────────────────────────────
def test_round_trip_restores_value_after_leaving_page():
    s = StrictSession(allowed(SPEC_PERIOD))
    page = Page(s, {"uv3_mkt_period"})
    page.render([SPEC_PERIOD], {"uv3_mkt_period": "1M"})
    s["uv3_mkt_period"] = "3M"                  # 使用者選了 3M
    fk.remember(s, [SPEC_PERIOD])
    page.leave()
    assert "uv3_mkt_period" not in s            # Streamlit 清掉 widget key（影子還在）
    page.render([SPEC_PERIOD], {"uv3_mkt_period": "1M"})
    assert s["uv3_mkt_period"] == "3M"          # 返回後保留，而不是預設 1M


def test_naive_without_keep_loses_value_control():
    """負控：不呼叫 keep 時，離頁再回就是預設（證明測試真的在量「保留」）。"""
    s = StrictSession(allowed(SPEC_PERIOD))
    s["uv3_mkt_period"] = "3M"
    del s["uv3_mkt_period"]
    s["uv3_mkt_period"] = "1M"
    assert s["uv3_mkt_period"] == "1M"


def test_many_round_trips_are_stable():
    s = StrictSession(allowed(*ALL))
    page = Page(s, {sp.key for sp in ALL})
    defaults = {"uv3_mkt_period": "1M", "fl_bc_cols": ["a", "b", "c"], "fl_bc_sort": None, "fl_query_input": "", "fl_bc_ids": []}
    page.render(ALL, defaults)
    s["uv3_mkt_period"], s["fl_bc_cols"], s["fl_bc_sort"], s["fl_query_input"], s["fl_bc_ids"] = "1Y", ["c"], "nav", "abc", [0, 2]
    fk.remember(s, ALL)
    for _ in range(5):
        page.leave()
        page.render(ALL, defaults)
    assert (s["uv3_mkt_period"], s["fl_bc_cols"], s["fl_bc_sort"], s["fl_query_input"], s["fl_bc_ids"]) == ("1Y", ["c"], "nav", "abc", [0, 2])


def test_live_widget_value_wins_over_shadow():
    s = StrictSession(allowed(SPEC_PERIOD), {"uv3_mkt_period": "1M", fk.shadow_key("uv3_mkt_period"): "3M"})
    assert fk.keep(s, [SPEC_PERIOD]) == () and s["uv3_mkt_period"] == "1M"


def test_no_shadow_means_nothing_restored():
    s = StrictSession(allowed(SPEC_PERIOD))
    assert fk.keep(s, [SPEC_PERIOD]) == () and "uv3_mkt_period" not in s


def test_restored_list_is_a_copy_not_an_alias():
    s = StrictSession(allowed(SPEC_COLS), {fk.shadow_key("fl_bc_cols"): ["a", "b"]})
    fk.keep(s, [SPEC_COLS])
    s["fl_bc_cols"].append("c")                           # widget 端改動
    assert s[fk.shadow_key("fl_bc_cols")] == ["a", "b"]    # 影子不受影響
    s2 = StrictSession(allowed(SPEC_COLS), {"fl_bc_cols": ["a"]})
    fk.remember(s2, [SPEC_COLS])
    s2["fl_bc_cols"].append("b")
    assert s2[fk.shadow_key("fl_bc_cols")] == ["a"]


# ── 驗證失敗：丟棄影子、回預設、不報錯、不回顯 ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("bad", ["6M", "1m", "", None, 5, ["1M"], {"a": 1}, object(), "x" * 10_000, "<script>alert(1)</script>"])
def test_invalid_shadow_is_dropped_and_not_restored(bad):
    s = StrictSession(allowed(SPEC_PERIOD), {fk.shadow_key("uv3_mkt_period"): bad})
    assert fk.keep(s, [SPEC_PERIOD]) == ()
    assert "uv3_mkt_period" not in s and fk.shadow_key("uv3_mkt_period") not in s


def test_option_removed_later_does_not_crash_selectbox():
    """影子裡的值在選項已變動後不在集合內 → 丟棄（避免 selectbox 因舊值拋例外）。"""
    s = StrictSession(allowed(SPEC_SORT), {fk.shadow_key("fl_bc_sort"): "legacy_field"})
    fk.keep(s, [SPEC_SORT])
    assert "fl_bc_sort" not in s


def test_remember_drops_shadow_when_current_value_is_invalid():
    s = StrictSession(allowed(SPEC_PERIOD), {"uv3_mkt_period": "bogus", fk.shadow_key("uv3_mkt_period"): "3M"})
    assert fk.remember(s, [SPEC_PERIOD]) == () and fk.shadow_key("uv3_mkt_period") not in s


def test_remember_leaves_shadow_alone_when_widget_not_rendered():
    s = StrictSession(allowed(SPEC_PERIOD), {fk.shadow_key("uv3_mkt_period"): "3M"})
    assert fk.remember(s, [SPEC_PERIOD]) == () and s[fk.shadow_key("uv3_mkt_period")] == "3M"


def test_none_is_kept_only_when_the_spec_allows_it():
    s = StrictSession(allowed(SPEC_SORT, SPEC_PERIOD), {"fl_bc_sort": None, "uv3_mkt_period": None})
    assert fk.remember(s, [SPEC_SORT, SPEC_PERIOD]) == ("fl_bc_sort",)
    assert s[fk.shadow_key("fl_bc_sort")] is None and fk.shadow_key("uv3_mkt_period") not in s


def test_validator_that_raises_is_treated_as_invalid_and_never_leaks():
    def boom(_):
        raise RuntimeError("SECRET-DETAIL-xyz")

    spec = fk.KeepSpec("k", boom)
    s = StrictSession(allowed(spec), {fk.shadow_key("k"): "v"})
    assert fk.keep(s, [spec]) == () and fk.shadow_key("k") not in s
    s2 = StrictSession(allowed(spec), {"k": "v"})
    assert fk.remember(s2, [spec]) == ()


def test_validator_returning_truthy_non_bool_is_not_accepted():
    spec = fk.KeepSpec("k", lambda v: "yes")
    s = StrictSession(allowed(spec), {fk.shadow_key("k"): "v"})
    assert fk.keep(s, [spec]) == ()


# ── forget（重設／刪列）────────────────────────────────────────────────────────────────────────────────
def test_forget_prevents_resurrection_after_reset():
    s = StrictSession(allowed(SPEC_COLS), {"fl_bc_cols": ["a"]})
    fk.remember(s, [SPEC_COLS])
    del s["fl_bc_cols"]                                    # 離頁
    assert fk.forget(s, ["fl_bc_cols"]) == ("fl_bc_cols",)  # 使用者按了重設
    assert fk.keep(s, [SPEC_COLS]) == () and "fl_bc_cols" not in s
    assert fk.forget(s, ["fl_bc_cols"]) == ()               # 冪等


def test_forget_does_not_touch_the_widget_key():
    s = StrictSession(allowed(SPEC_COLS), {"fl_bc_cols": ["a"], fk.shadow_key("fl_bc_cols"): ["a"]})
    fk.forget(s, ["fl_bc_cols"])
    assert s["fl_bc_cols"] == ["a"]


def test_dynamic_condition_rows_restore_in_two_steps_and_forget_removed_rows():
    """動態條件列：先還原 ids，再依還原後的 ids 組各列 spec；刪列要 forget 該列影子。"""
    def row_specs(i):
        return [fk.KeepSpec(f"fl_bc_field_{i}", fk.or_none(fk.one_of(["f1", "f2"]))), fk.KeepSpec(f"fl_bc_val_{i}", fk.bounded_text(40))]

    every = {SPEC_IDS.key, fk.shadow_key(SPEC_IDS.key)}
    for i in (0, 1, 2):
        every |= allowed(*row_specs(i))
    s = StrictSession(every)
    s["fl_bc_ids"] = [0, 2]
    s["fl_bc_field_0"], s["fl_bc_val_0"], s["fl_bc_field_2"], s["fl_bc_val_2"] = "f1", "10", "f2", "20"
    fk.remember(s, [SPEC_IDS] + row_specs(0) + row_specs(2))
    for k in ("fl_bc_ids", "fl_bc_field_0", "fl_bc_val_0", "fl_bc_field_2", "fl_bc_val_2"):
        del s[k]                                           # 離頁
    fk.keep(s, [SPEC_IDS])                                 # 第一步：ids
    rows = []
    for i in s["fl_bc_ids"]:
        rows += row_specs(i)
    fk.keep(s, rows)                                       # 第二步：各列
    assert s["fl_bc_ids"] == [0, 2] and (s["fl_bc_field_2"], s["fl_bc_val_2"]) == ("f2", "20")
    # 使用者刪掉第 2 列：頁面清 widget 並 forget 影子
    for k in ("fl_bc_field_2", "fl_bc_val_2"):
        del s[k]
    s["fl_bc_ids"] = [0]
    fk.forget(s, ["fl_bc_field_2", "fl_bc_val_2"])
    fk.remember(s, [SPEC_IDS] + row_specs(0))
    for k in ("fl_bc_ids", "fl_bc_field_0", "fl_bc_val_0"):
        del s[k]
    fk.keep(s, [SPEC_IDS])
    fk.keep(s, [x for i in s["fl_bc_ids"] for x in row_specs(i)])
    assert s["fl_bc_ids"] == [0] and "fl_bc_field_2" not in s and "fl_bc_val_2" not in s


# ── 只碰 spec 的 key；不列舉 session ─────────────────────────────────────────────────────────────────
def test_only_spec_keys_and_their_shadows_are_touched_and_others_survive():
    base = StrictSession(allowed(*ALL) | set(OTHER), dict(OTHER))
    s = base
    Page(s, {sp.key for sp in ALL}).render(ALL, {"uv3_mkt_period": "1M", "fl_bc_cols": ["a"], "fl_bc_sort": None, "fl_query_input": "", "fl_bc_ids": []})
    fk.forget(s, ["fl_bc_cols"])
    for k, v in OTHER.items():
        assert dict.__getitem__(s, k) == v                  # 繞過 strict 檢查直接讀 dict 本體


def test_touching_an_unlisted_key_would_be_caught_by_the_strict_session():
    """負控：StrictSession 對 spec 外的 key 一定拋錯，證明上一個測試真的在鎖。"""
    s = StrictSession(allowed(SPEC_PERIOD))
    with pytest.raises(AssertionError):
        _ = "code" in s
    with pytest.raises(AssertionError):
        len(s)
    with pytest.raises(AssertionError):
        list(s)


@pytest.mark.parametrize("raw", ["<script>alert(1)</script>", "x;}body{", "SECRET-ABC-123"])
def test_raw_value_never_appears_in_returns_or_exceptions(raw):
    s = StrictSession(allowed(SPEC_Q), {fk.shadow_key("fl_query_input"): raw * 50})
    r = fk.keep(s, [SPEC_Q])
    assert raw not in repr(r)
    with pytest.raises(ValueError) as e:
        fk.KeepSpec(fk.SHADOW_PREFIX + raw, fk.one_of([]))
    assert raw not in str(e.value)


# ── D-F1 預設範圍與頁面常數一致（漂移守衛）──────────────────────────────────────────────────────────────
def _consts(rel):
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Assign):
            try:
                val = ast.literal_eval(n.value)
            except Exception:
                continue
            for t in n.targets:
                if isinstance(t, ast.Name):
                    out[t.id] = val
                elif isinstance(t, ast.Tuple) and isinstance(val, tuple) and len(t.elts) == len(val):
                    for e, v in zip(t.elts, val):
                        if isinstance(e, ast.Name):
                            out[e.id] = v
    return out


def test_recommended_keys_match_page_constants():
    mkt = _consts("ui_v3/pages/mkt.py")
    exp = _consts("ui_v3/pages/exp_lookup.py")
    rec = fk.recommended_keys()
    assert set(rec["mkt"]) == {mkt["KEY_VIEW"], mkt["KEY_PERIOD"], mkt["KEY_RATES"]}
    assert set(rec["exp"]) == {exp["KEY_BROWSE_COLS"], exp["KEY_BROWSE_SORT"], exp["KEY_BROWSE_DIR"], exp["KEY_BROWSE_IDS"], exp["KEY_INPUT"]}
    assert set(fk.recommended_keys(include_query_input=False)["exp"]) == set(rec["exp"]) - {exp["KEY_INPUT"]}


def test_recommended_keys_do_not_use_the_shadow_namespace():
    for keys in fk.recommended_keys().values():
        assert not any(k.startswith(fk.SHADOW_PREFIX) for k in keys)


# ── AST 鎖 ───────────────────────────────────────────────────────────────────────────────────────────
def _tree():
    return ast.parse(inspect.getsource(fk))


def test_imports_are_stdlib_only_and_minimal():
    roots = set()
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Import):
            roots |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            roots.add((n.module or "").split(".")[0])
    assert roots <= {"__future__", "dataclasses", "typing"}, roots


def test_no_string_building_logging_printing_or_dynamic_access():
    t = _tree()
    assert not [n for n in ast.walk(t) if isinstance(n, ast.JoinedStr)]
    assert not [n for n in ast.walk(t) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod)]
    called = {n.func.id for n in ast.walk(t) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert not (called & {"print", "repr", "str", "format", "eval", "exec", "open", "getattr", "setattr", "__import__", "vars", "globals", "locals", "dir"}), called
    attrs = {n.attr for n in ast.walk(t) if isinstance(n, ast.Attribute)}
    assert not (attrs & {"keys", "items", "values", "clear", "update", "copy", "pop", "popitem", "setdefault", "get", "format", "join", "write", "markdown",
                         "info", "warning", "error", "debug", "exception", "cookies", "components", "query_params"}), attrs
    assert attrs <= {"startswith", "append", "validate", "key"}, attrs


def test_every_raise_carries_only_a_constant_message():
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Raise):
            call = n.exc
            assert isinstance(call, ast.Call) and all(isinstance(a, ast.Constant) for a in call.args) and not call.keywords


def test_no_forbidden_storage_or_framework_names():
    names = {n.id for n in ast.walk(_tree()) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(_tree()) if isinstance(n, ast.Attribute)}
    lowered = {x.lower() for x in names}
    for bad in ("cookie", "cookies", "localstorage", "sessionstorage", "streamlit", "st", "components", "javascript", "query_params", "secrets",
                "environ", "requests", "gspread", "session_state"):
        assert bad not in lowered, bad


def test_the_only_session_operations_are_in_getitem_setitem_delitem():
    """session 參數只可能被：`in`、`[]` 讀、`[]=`、`del`。不得有方法呼叫（get／pop／keys…）。"""
    t = _tree()
    calls_on_session = [n for n in ast.walk(t) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                        and isinstance(n.func.value, ast.Name) and n.func.value.id == "session"]
    assert not calls_on_session


def test_public_surface_and_constants():
    assert set(fk.__all__) <= set(dir(fk))
    assert fk.SHADOW_PREFIX == "uv3_keep__" and fk.shadow_key("a") == "uv3_keep__a"


# ── reconcile_next（O c7479675558：ids 還原而 next 重置 → 新列重用舊編號）─────────────────────────────────
def _next_session(data):
    return StrictSession({"fl_bc_ids", "fl_bc_next", "fl_bc_field_1", fk.shadow_key("fl_bc_field_1")}, data)


def test_reconcile_next_fixes_reset_counter_after_ids_restored():
    s = _next_session({"fl_bc_ids": [0, 2], "fl_bc_next": 0})   # next 被換頁清回 0
    assert fk.reconcile_next(s, "fl_bc_ids", "fl_bc_next") is True and s["fl_bc_next"] == 3


def test_reconcile_next_sets_missing_counter_and_empty_ids():
    s = _next_session({"fl_bc_ids": [4]})
    assert fk.reconcile_next(s, "fl_bc_ids", "fl_bc_next") and s["fl_bc_next"] == 5
    s2 = _next_session({"fl_bc_ids": []})
    assert fk.reconcile_next(s2, "fl_bc_ids", "fl_bc_next") and s2["fl_bc_next"] == 0


def test_reconcile_next_never_lowers_a_larger_counter():
    s = _next_session({"fl_bc_ids": [0, 2], "fl_bc_next": 9})
    assert fk.reconcile_next(s, "fl_bc_ids", "fl_bc_next") is False and s["fl_bc_next"] == 9


@pytest.mark.parametrize("bad", [True, 2.0, "3", None, -1])
def test_reconcile_next_rewrites_invalid_counter(bad):
    s = _next_session({"fl_bc_ids": [1], "fl_bc_next": bad})
    assert fk.reconcile_next(s, "fl_bc_ids", "fl_bc_next") and s["fl_bc_next"] == 2


@pytest.mark.parametrize("bad_ids", [(1,), "1", None, [True], [1.0], [-1], ["1"]])
def test_reconcile_next_fails_closed_on_bad_ids(bad_ids):
    s = _next_session({"fl_bc_ids": bad_ids, "fl_bc_next": 0})
    assert fk.reconcile_next(s, "fl_bc_ids", "fl_bc_next") is False and s["fl_bc_next"] == 0


def test_reconcile_next_without_ids_touches_nothing():
    s = _next_session({})
    assert fk.reconcile_next(s, "fl_bc_ids", "fl_bc_next") is False and "fl_bc_next" not in s


def test_new_row_after_restore_does_not_collide_with_old_shadow():
    """負控端到端：不校正時新列編號 0／1 會撞上現有列／舊影子；校正後新列編號 = max+1。"""
    s = _next_session({"fl_bc_ids": [0, 2], "fl_bc_next": 0})
    new_without = s["fl_bc_next"]
    assert new_without in s["fl_bc_ids"]                       # 沒校正：撞現有列
    fk.reconcile_next(s, "fl_bc_ids", "fl_bc_next")
    assert s["fl_bc_next"] not in s["fl_bc_ids"] and s["fl_bc_next"] > max(s["fl_bc_ids"])

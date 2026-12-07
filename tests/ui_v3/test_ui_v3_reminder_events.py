# -*- coding: utf-8 -*-
"""r06 §8 站內提醒事件層純契約 `ui_v3/viewmodels/reminder_events.py` 的測試（**全部合成資料**；A8：不接真 caller、不代表任何規則的真實輸出）。

數值（確認次數／有效窗／冷卻）只在本檔的測試參數裡出現，**不是**正式值。惡意值字串一律在本檔現編。
"""
from __future__ import annotations

import ast
import inspect
import re
from datetime import date, datetime, timedelta

import pytest

from ui_v3.viewmodels import reminder_events as re_

O, P2 = re_.Observation, re_.Params
BASE = date(2026, 11, 1)
NOW = datetime(2026, 11, 20, 12, 0)


def d(n):
    return (BASE + timedelta(days=n)).isoformat()


def ob(n, *, on=False, cleared=False, sev=None, status="ok", subject="S1", rule="R1", ver="v1", cat="general", private=False, as_of=None):
    sev = (1 if on else 0) if sev is None else sev
    return O(subject, rule, ver, cat, as_of if as_of is not None else d(n), status, on, cleared, sev, private)


W5 = P2(2, 2, 5)      # 有效窗已注入
WNONE = P2(2, 2, None)  # 有效窗未核


def run(obs, params=W5, now=NOW):
    return re_.build_events(obs, params, now)


# ── 確認 ────────────────────────────────────────────────────────────────────────────────────────────
def test_single_breach_is_only_a_candidate_and_creates_no_event():
    assert run([ob(0, on=True)]) == ()


def test_two_consecutive_distinct_valid_breaches_confirm_one_active_event():
    (e,) = run([ob(0, on=True), ob(1, on=True)])
    assert e.state == "active" and e.first_confirmed_asof == d(1) and e.confirming_asofs == (d(0), d(1))
    assert e.last_verified_asof == d(1) and e.released_asof is None and e.supersedes is None


def test_same_as_of_counted_once_even_if_repeated():
    assert run([ob(0, on=True), ob(0, on=True)]) == ()
    (e,) = run([ob(0, on=True), ob(0, on=True), ob(1, on=True)])
    assert e.confirming_asofs == (d(0), d(1))


def test_conflicting_same_day_observations_are_invalid_not_picked():
    assert run([ob(0, on=True), ob(1, on=True), ob(1, on=False)]) == ()


def test_a_valid_non_breach_resets_the_candidate():
    assert run([ob(0, on=True), ob(1), ob(2, on=True)]) == ()


def test_confirm_count_is_injected_not_defaulted():
    assert run([ob(0, on=True), ob(1, on=True)], P2(3, 2, 5)) == ()
    (e,) = run([ob(0, on=True), ob(1, on=True), ob(2, on=True)], P2(3, 2, 5))
    assert e.confirming_asofs == (d(0), d(1), d(2))
    with pytest.raises(TypeError):
        P2()


def test_invalid_observation_holds_the_run_when_window_is_set():
    (e,) = run([ob(0, on=True), ob(1, status="missing"), ob(2, on=True)])
    assert e.confirming_asofs == (d(0), d(2))


def test_unknown_window_never_confirms_across_an_invalid_gap():
    assert run([ob(0, on=True), ob(1, status="missing"), ob(2, on=True)], WNONE) == ()
    (e,) = run([ob(0, on=True), ob(1, status="missing"), ob(2, on=True), ob(3, on=True)], WNONE)
    assert e.confirming_asofs == (d(2), d(3))


def test_gap_longer_than_window_restarts_the_run():
    assert run([ob(0, on=True), ob(7, on=True)]) == ()                 # 7 > 5
    assert run([ob(0, on=True), ob(5, on=True)]) != ()                  # 5 ≤ 5：邊界


def test_holiday_gap_without_observations_is_not_counted_extra():
    (e,) = run([ob(0, on=True), ob(3, on=True)])                         # 週末式間隔：兩個有效觀測仍是「連續兩次」
    assert e.confirming_asofs == (d(0), d(3))


def test_non_ok_status_never_confirms_even_if_flagged_on():
    for st in ("missing", "error", "stale", "proxy", "source_not_approved"):
        assert run([ob(0, on=True, status=st), ob(1, on=True, status=st)]) == (), st


def test_bad_as_of_is_dropped_and_flags_active_events_unverified():
    evs = run([ob(0, on=True), ob(1, on=True), ob(2, as_of="not-a-date"), ob(3, as_of="2026-13-40")])
    (e,) = evs
    assert e.unverified and e.unverified_reason == "bad_as_of"
    assert run([ob(0, on=True, as_of="2026/11/01"), ob(1, on=True, as_of="20261102")]) == ()


# ── 解除／遲滯帶／缺資料 ───────────────────────────────────────────────────────────────────────────────
def active_then(*tail, params=W5, now=NOW):
    return run([ob(0, on=True), ob(1, on=True)] + list(tail), params, now)


def test_release_needs_two_distinct_valid_cleared_observations():
    (e,) = active_then(ob(2, cleared=True))
    assert e.state == "active" and e.released_asof is None
    (e,) = active_then(ob(2, cleared=True), ob(3, cleared=True))
    assert e.state == "released" and e.released_asof == d(3) and not e.unverified


def test_hysteresis_band_observation_resets_the_release_run():
    (e,) = active_then(ob(2, cleared=True), ob(3, sev=1), ob(4, cleared=True))
    assert e.state == "active"                                            # 帶內（非 on 非 cleared）→ 重新數
    (e,) = active_then(ob(2, cleared=True), ob(3, sev=1), ob(4, cleared=True), ob(5, cleared=True))
    assert e.state == "released" and e.released_asof == d(5)


def test_missing_data_is_never_a_release_it_only_marks_unverified():
    (e,) = active_then(ob(2, status="missing"), ob(3, status="error"))
    assert e.state == "active" and e.unverified and e.unverified_reason == "error"
    (e,) = active_then(ob(2, cleared=True), ob(3, status="missing"))
    assert e.state == "active" and e.released_asof is None


def test_unknown_window_cannot_release_across_an_invalid_gap():
    (e,) = active_then(ob(2, cleared=True), ob(3, status="missing"), ob(4, cleared=True), params=WNONE)
    assert e.state == "active"


def test_retrigger_after_release_is_a_new_event_with_a_new_id():
    a, b = run([ob(0, on=True), ob(1, on=True), ob(2, cleared=True), ob(3, cleared=True), ob(4, on=True), ob(5, on=True)])
    assert (a.state, b.state) == ("released", "active") and a.event_id != b.event_id and b.first_confirmed_asof == d(5)
    assert b.supersedes is None


# ── 嚴重度、升級、降級後再升級（E10）──────────────────────────────────────────────────────────────────
def test_escalation_is_recorded_in_the_same_event():
    (e,) = run([ob(0, on=True), ob(1, on=True), ob(2, on=True, sev=2)])
    assert e.severity_current == 2 and e.severity_max == 2
    assert e.escalations == (re_.Escalation(1, 1, 2, d(2)),)


def test_downgrade_then_re_escalate_keeps_the_same_event_id():
    (e0,) = run([ob(0, on=True), ob(1, on=True, sev=2)])
    (e,) = run([ob(0, on=True), ob(1, on=True, sev=2), ob(2, sev=1), ob(3, on=True, sev=2)])
    assert e.event_id == e0.event_id and e.state == "active"
    assert e.escalations == (re_.Escalation(1, 2, 2, d(3)),) or len(e.escalations) == 1
    (e,) = run([ob(0, on=True), ob(1, on=True), ob(2, on=True, sev=2), ob(3, sev=1), ob(4, on=True, sev=2)])
    assert [x.to_severity for x in e.escalations] == [2, 2] and e.escalations[1].from_severity == 1 and e.severity_max == 2


def test_downgrade_alone_updates_current_and_does_not_create_a_row():
    evs = run([ob(0, on=True, sev=2), ob(1, on=True, sev=2), ob(2, on=True, sev=1)])
    assert len(evs) == 1 and evs[0].severity_current == 1 and evs[0].severity_max == 2 and evs[0].escalations == ()


# ── ID ──────────────────────────────────────────────────────────────────────────────────────────────
def test_id_is_stable_fixed_length_and_order_independent():
    s = [ob(0, on=True), ob(1, on=True), ob(2, on=True, sev=2)]
    (a,), (b,) = run(s), run(list(reversed(s)))
    assert a == b and re.fullmatch(r"rem_[0-9a-f]{20}", a.event_id)


def test_id_depends_only_on_subject_rule_version_and_first_confirmed_day():
    base = run([ob(0, on=True), ob(1, on=True)])[0].event_id
    assert run([ob(0, on=True), ob(1, on=True, sev=3), ob(2, on=True, sev=3)])[0].event_id == base          # 嚴重度不進 ID
    assert run([ob(0, on=True, private=True), ob(1, on=True, private=True)])[0].event_id == base            # 私性旗標不進 ID
    for kw in ({"subject": "S2"}, {"rule": "R2"}, {"ver": "v2"}):
        assert run([ob(0, on=True, **kw), ob(1, on=True, **kw)])[0].event_id != base
    assert run([ob(1, on=True), ob(2, on=True)])[0].event_id != base


@pytest.mark.parametrize("bad", ["", "a|b", "x" * 101, None, 5, b"a"])
def test_keys_with_separator_or_bad_shape_are_rejected_without_echo(bad):
    with pytest.raises(ValueError) as e:
        ob(0, subject=bad)
    assert str(bad) not in str(e.value) or bad == ""


def test_observation_validation_uses_constant_messages_only():
    cases = [dict(cat="nope"), dict(status="nope"), dict(sev=-1), dict(sev=True), dict(on=True, cleared=True)]
    for kw in cases:
        with pytest.raises(ValueError) as e:
            ob(0, **kw)
        assert len(str(e.value)) < 40
    with pytest.raises(ValueError):
        O("S", "R", "v", "general", d(0), "ok", 1, False, 1)          # 非 bool
    with pytest.raises(ValueError):
        ob(0, on=True, sev=0)


def test_params_validation_and_bool_is_not_int():
    for kw in (dict(confirm_count=0, release_count=1, max_gap_days=1), dict(confirm_count=True, release_count=1, max_gap_days=1),
               dict(confirm_count=1, release_count=0, max_gap_days=1), dict(confirm_count=1, release_count=1, max_gap_days=-1),
               dict(confirm_count=1, release_count=1, max_gap_days=True), dict(confirm_count=1, release_count=1, max_gap_days=1.0)):
        with pytest.raises(ValueError):
            P2(**kw)
    P2(1, 1, 0)
    P2(1, 1, None)


def test_build_rejects_bad_params_time_and_observation_types():
    with pytest.raises(ValueError):
        re_.build_events([], "x", NOW)
    with pytest.raises(ValueError):
        re_.build_events([], W5, "2026-11-20")
    with pytest.raises(ValueError):
        re_.build_events(["row"], W5, NOW)
    assert re_.build_events([], W5, NOW) == ()


# ── 私性 ────────────────────────────────────────────────────────────────────────────────────────────
def test_private_flag_propagates_and_any_private_makes_the_group_private():
    (e,) = run([ob(0, on=True, private=True), ob(1, on=True, private=True)])
    assert e.private is True
    (e,) = run([ob(0, on=True), ob(1, on=True, private=True)])
    assert e.private is True                                                  # 混合 → fail closed 為私性
    (e,) = run([ob(0, on=True), ob(1, on=True)])
    assert e.private is False


def test_event_repr_never_contains_inputs_other_than_public_keys():
    (e,) = run([ob(0, on=True, subject="PUBLIC-KEY"), ob(1, on=True, subject="PUBLIC-KEY")])
    assert set(re_.Event.__dataclass_fields__).isdisjoint({"amount", "quantity", "cost", "pnl", "weight", "holding", "user", "owner", "account"})
    assert e.subject_key == "PUBLIC-KEY" and "PUBLIC-KEY" not in repr(e)   # 鍵可由欄位取得；repr 一律不含標的鍵（私人持倉鍵不得進日誌）


# ── 未能核證（不是解除）──────────────────────────────────────────────────────────────────────────────
def test_unverified_when_window_not_set_even_with_fresh_data():
    (e,) = run([ob(0, on=True), ob(1, on=True)], WNONE)
    assert e.state == "active" and e.unverified and e.unverified_reason == "validity_window_not_set"


def test_unverified_when_last_verification_is_older_than_the_window_relative_to_evaluated_at():
    (e,) = run([ob(0, on=True), ob(1, on=True)], now=datetime(2026, 11, 6, 9, 0))       # d1=11/02；11/06−11/02=4 ≤ 5
    assert not e.unverified
    (e,) = run([ob(0, on=True), ob(1, on=True)], now=datetime(2026, 11, 8, 9, 0))       # 6 > 5
    assert e.unverified and e.unverified_reason == "stale" and e.state == "active"


def test_evaluated_at_is_injected_changing_it_changes_staleness_only():
    a = run([ob(0, on=True), ob(1, on=True)], now=datetime(2026, 11, 3))[0]
    b = run([ob(0, on=True), ob(1, on=True)], now=datetime(2026, 12, 30))[0]
    assert (a.event_id, a.state) == (b.event_id, b.state) and not a.unverified and b.unverified


def test_unverified_flag_clears_when_a_valid_observation_returns():
    (e,) = run([ob(0, on=True), ob(1, on=True), ob(2, status="missing"), ob(3, on=True)], now=datetime(2026, 11, 5))
    assert not e.unverified and e.last_verified_asof == d(3)


# ── 規則版本（E1）／失效 ────────────────────────────────────────────────────────────────────────────
def test_new_rule_version_supersedes_the_active_old_event_without_deleting_history():
    evs = run([ob(0, on=True, ver="v1"), ob(1, on=True, ver="v1"), ob(2, on=True, ver="v2"), ob(3, on=True, ver="v2")])
    old = [e for e in evs if e.rule_version == "v1"][0]
    new = [e for e in evs if e.rule_version == "v2"][0]
    assert old.state == "invalidated" and old.invalidated_reason == "rule_superseded" and not old.unverified
    assert new.state == "active" and new.supersedes == old.event_id
    cur, hist = re_.current_and_history(evs)
    assert cur == (new,) and hist == (old,)


def test_new_version_without_confirmation_does_not_kill_the_old_event():
    evs = run([ob(0, on=True, ver="v1"), ob(1, on=True, ver="v1"), ob(2, on=True, ver="v2")])
    assert [e.state for e in evs] == ["active"] and evs[0].rule_version == "v1"


def test_released_old_event_is_not_touched_by_a_later_version():
    evs = run([ob(0, on=True), ob(1, on=True), ob(2, cleared=True), ob(3, cleared=True), ob(4, on=True, ver="v2"), ob(5, on=True, ver="v2")])
    old = [e for e in evs if e.rule_version == "v1"][0]
    new = [e for e in evs if e.rule_version == "v2"][0]
    assert old.state == "released" and new.supersedes is None


def test_invalidate_is_terminal_not_a_release_and_uses_a_closed_reason_set():
    (e,) = run([ob(0, on=True), ob(1, on=True)])
    inv = re_.invalidate(e, "source_rights_withdrawn")
    assert inv.state == "invalidated" and inv.released_asof is None and inv.invalidated_reason == "source_rights_withdrawn"
    assert re_.invalidate(inv, "rule_retired") is inv
    for bad in ("because", "", None, "released"):
        with pytest.raises(ValueError):
            re_.invalidate(e, bad)
    with pytest.raises(ValueError):
        re_.invalidate("x", "rule_retired")


# ── 類別覆蓋（無來源／未核來源／缺資料≠安全）──────────────────────────────────────────────────────────
def test_coverage_not_enabled_without_any_approved_source():
    assert re_.coverage_status("opportunity", []) == "not_enabled"
    assert re_.coverage_status("formal_risk", [ob(0, cat="general", on=True)]) == "not_enabled"
    assert re_.coverage_status("opportunity", [ob(0, cat="opportunity", status="source_not_approved")]) == "not_enabled"


def test_coverage_cannot_judge_when_approved_but_no_valid_observation():
    assert re_.coverage_status("early_warning", [ob(0, cat="early_warning", status="missing"), ob(1, cat="early_warning", status="error")]) == "cannot_judge"
    assert re_.coverage_status("early_warning", [ob(0, cat="early_warning", as_of="bad")]) == "cannot_judge"


def test_coverage_ok_only_means_verifiable_data_exists_not_safety():
    assert re_.coverage_status("general", [ob(0, cat="general")]) == "ok"           # 沒有越線也是 ok：資料可核，但不代表「沒有提醒＝安全」
    with pytest.raises(ValueError):
        re_.coverage_status("other", [])


def test_no_event_is_ever_produced_for_a_category_without_approved_observations():
    evs = run([ob(0, cat="opportunity", on=True, status="source_not_approved"), ob(1, cat="opportunity", on=True, status="source_not_approved")])
    assert evs == ()


# ── 顯示決策／冷卻（只限制重複顯示）──────────────────────────────────────────────────────────────────
def mk_event(sev=1, esc=0, cat="general"):
    obs = [ob(0, on=True, cat=cat, sev=1), ob(1, on=True, cat=cat, sev=1)]
    for i in range(esc):
        obs.append(ob(2 + 2 * i, on=True, cat=cat, sev=sev + 1 + i))
        obs.append(ob(3 + 2 * i, cat=cat, sev=1))
    return run(obs)[0]


def test_surface_new_event_always_shows():
    e = mk_event()
    assert re_.surface_decision(e, None, NOW, 24) == re_.SurfaceDecision(True, "new_event")
    other = re_.SurfaceRecord("rem_other", NOW, 1, 0)
    assert re_.surface_decision(e, other, NOW, 24).reason == "new_event"


def test_surface_within_cooldown_hides_only_the_repeat_and_elapsed_shows():
    e = mk_event()
    rec = re_.SurfaceRecord(e.event_id, NOW - timedelta(hours=5), e.severity_current, len(e.escalations))
    assert re_.surface_decision(e, rec, NOW, 24) == re_.SurfaceDecision(False, "within_cooldown")
    assert re_.surface_decision(e, rec, NOW, 5).show and re_.surface_decision(e, rec, NOW, 5).reason == "cooldown_elapsed"
    assert re_.surface_decision(e, rec, NOW, 6).show is False


def test_surface_escalation_ignores_cooldown():
    e = mk_event(esc=1)
    rec = re_.SurfaceRecord(e.event_id, NOW - timedelta(minutes=1), 1, 0)
    assert re_.surface_decision(e, rec, NOW, 10_000) == re_.SurfaceDecision(True, "escalated")


def test_surface_re_escalation_after_downgrade_also_ignores_cooldown():
    e = mk_event(sev=1, esc=2)
    rec = re_.SurfaceRecord(e.event_id, NOW - timedelta(minutes=1), 1, 1)
    assert re_.surface_decision(e, rec, NOW, 10_000).reason == "escalated"


def test_surface_formal_risk_is_never_suppressed():
    e = mk_event(cat="formal_risk")
    rec = re_.SurfaceRecord(e.event_id, NOW, 1, 0)
    assert re_.surface_decision(e, rec, NOW, 10_000) == re_.SurfaceDecision(True, "formal_risk")


def test_surface_unset_cooldown_means_no_cooldown_not_a_default():
    e = mk_event()
    rec = re_.SurfaceRecord(e.event_id, NOW, 1, 0)
    assert re_.surface_decision(e, rec, NOW, None) == re_.SurfaceDecision(True, "no_cooldown")


@pytest.mark.parametrize("cd", [-1, True, 1.5, "24"])
def test_surface_bad_cooldown_fails_open_never_hides(cd):
    e = mk_event()
    rec = re_.SurfaceRecord(e.event_id, NOW, 1, 0)
    assert re_.surface_decision(e, rec, NOW, cd) == re_.SurfaceDecision(True, "input_invalid")


def test_surface_mixed_timezone_inputs_fail_open():
    from datetime import timezone
    e = mk_event()
    rec = re_.SurfaceRecord(e.event_id, NOW.replace(tzinfo=timezone.utc), 1, 0)
    assert re_.surface_decision(e, rec, NOW, 24) == re_.SurfaceDecision(True, "input_invalid")


def test_mixed_category_in_one_group_is_rejected_in_any_order():
    a, b = ob(0, on=True, cat="general"), ob(1, on=True, cat="formal_risk")
    for seq in ([a, b], [b, a]):
        with pytest.raises(ValueError) as e:
            run(seq)
        assert str(e.value) == "inconsistent category"


def test_same_category_across_different_rules_and_subjects_is_fine():
    evs = run([ob(0, on=True, cat="general"), ob(1, on=True, cat="general"), ob(0, on=True, rule="R2", cat="formal_risk"), ob(1, on=True, rule="R2", cat="formal_risk")])
    assert sorted(e.category for e in evs) == ["formal_risk", "general"]


def test_event_fields_do_not_depend_on_input_order_for_mixed_private_and_versions():
    s = [ob(0, on=True, private=True), ob(1, on=True), ob(2, on=True, ver="v2"), ob(3, on=True, ver="v2")]
    assert run(s) == run(list(reversed(s)))


def test_surface_future_surfaced_at_is_not_treated_as_cooldown():
    e = mk_event()
    rec = re_.SurfaceRecord(e.event_id, NOW + timedelta(days=11), e.severity_current, len(e.escalations))
    assert re_.surface_decision(e, rec, NOW, 24) == re_.SurfaceDecision(True, "input_invalid")
    rec0 = re_.SurfaceRecord(e.event_id, NOW, e.severity_current, len(e.escalations))
    assert re_.surface_decision(e, rec0, NOW, 24) == re_.SurfaceDecision(False, "within_cooldown")   # 邊界：elapsed=0 仍是冷卻內


# ── AST 鎖 ───────────────────────────────────────────────────────────────────────────────────────────
def _tree():
    return ast.parse(inspect.getsource(re_))


def test_imports_are_stdlib_only():
    roots = set()
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Import):
            roots |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            roots.add((n.module or "").split(".")[0])
    assert roots <= {"__future__", "hashlib", "dataclasses", "datetime", "typing"}, roots


def test_no_system_clock_no_logging_no_string_building():
    t = _tree()
    attrs = {n.attr for n in ast.walk(t) if isinstance(n, ast.Attribute)}
    assert not (attrs & {"now", "today", "utcnow", "time", "monotonic", "format", "join_", "debug", "info", "warning", "error", "exception", "write"}), attrs
    called = {n.func.id for n in ast.walk(t) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert not (called & {"print", "repr", "str", "format", "eval", "exec", "open", "getattr", "setattr", "__import__", "vars", "globals", "locals", "input"}), called
    assert not [n for n in ast.walk(t) if isinstance(n, ast.JoinedStr)]
    assert not [n for n in ast.walk(t) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod)]


def test_every_raise_carries_only_a_constant_message():
    for n in ast.walk(_tree()):
        if isinstance(n, ast.Raise):
            c = n.exc
            assert isinstance(c, ast.Call) and all(isinstance(a, ast.Constant) for a in c.args) and not c.keywords


def test_no_numeric_threshold_literals_in_the_module():
    """模組裡只准有結構性數字（0／1、ISO 日期長度 10、雜湊長度 20、元組索引 2、鍵長上限 100、秒數換算 3600、事件序號與切片）。不得出現任何天數／小時／門檻值。"""
    nums = {n.value for n in ast.walk(_tree()) if isinstance(n, ast.Constant) and type(n.value) in (int, float) and not isinstance(n.value, bool)}
    assert nums <= {0, 1, 2, 10, 20, 100, 3600}, nums


def test_no_threshold_or_formula_names_and_no_forbidden_storage_names():
    t = _tree()
    names = {n.id.lower() for n in ast.walk(t) if isinstance(n, ast.Name)} | {n.attr.lower() for n in ast.walk(t) if isinstance(n, ast.Attribute)}
    for bad in ("streamlit", "session_state", "query_params", "cookie", "localstorage", "requests", "gspread", "environ", "secrets", "logging", "action_light", "t_on", "t_off"):
        assert bad not in names, bad


def test_string_constants_are_closed_codes_not_user_facing_copy():
    """模組內的字串常數只能是：識別字樣的封閉碼／鍵名／錯誤常數；不得含中文（文案走 Copy Gate）或『正常／安全／建議／買／賣』字樣。"""
    tree = _tree()
    doc_nodes = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(n, clean=False) is not None:
            doc_nodes.add(id(n.body[0].value))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc_nodes:
            assert not re.search(r"[一-鿿]", n.value), n.value
            assert not re.search(r"安全|正常|建議|買進|賣出", n.value)


def test_public_surface():
    assert set(re_.__all__) <= set(dir(re_))

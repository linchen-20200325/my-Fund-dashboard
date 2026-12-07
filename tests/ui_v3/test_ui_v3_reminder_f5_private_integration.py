# -*- coding: utf-8 -*-
"""提醒事件層（reminder_events）×F5 私人持倉完整度（settings_health_private_completeness）跨模組整合測試。

**全部合成資料**；不掛載、不接 caller、不讀真 Sheets／NAS；不代表任何真實持倉或規則輸出。
只驗兩個純函式模組並用時的契約：互不依賴、私有鍵不外洩、缺值不被互相補成 0／安全、兩者的「無法判定」語意各自獨立。
"""
from __future__ import annotations

import ast
import inspect
from datetime import datetime

import pytest

from ui_v3.viewmodels import reminder_events as rem
from ui_v3.viewmodels import settings_health_private_completeness as pc

SECRET_FUND = "SYN-FUND-SECRET-7731"
SECRET_OWNER = "SYN-OWNER-SECRET-4402"
NOW = datetime(2026, 11, 20, 12, 0)


def _events(private=True, subject=SECRET_FUND):
    obs = [
        rem.Observation(subject, "R1", "v1", "formal_risk", "2026-11-01", "ok", True, False, 2, private),
        rem.Observation(subject, "R1", "v1", "formal_risk", "2026-11-02", "ok", True, False, 2, private),
    ]
    return rem.build_events(obs, rem.Params(2, 2, 5), NOW)


def _completeness(state=pc.LIST_OBTAINED):
    keys = (SECRET_FUND,) if state == pc.LIST_OBTAINED else ()
    rows = [pc.StatusRow(SECRET_OWNER, SECRET_FUND, c, "ok") for c in pc.PRIVATE_CATEGORIES] if keys else []
    return pc.build_private_completeness(pc.HoldingsList(SECRET_OWNER, state, keys), rows)


# ── 兩模組互不依賴（層邊界）──────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("mod, other", [(rem, "settings_health_private_completeness"), (pc, "reminder_events")])
def test_modules_do_not_import_each_other(mod, other):
    tree = ast.parse(inspect.getsource(mod))
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            names.add(n.module or "")
            names.update(a.name for a in n.names)
    assert not any(other in x for x in names)


# ── 私有鍵不外洩 ─────────────────────────────────────────────────────────────────────────────────────
def test_completeness_result_carries_no_fund_or_owner_identity():
    res = _completeness()
    text = repr(res)
    assert SECRET_FUND not in text and SECRET_OWNER not in text


def test_event_id_is_hashed_and_does_not_contain_subject_key():
    evs = _events()
    assert len(evs) == 1
    assert SECRET_FUND not in evs[0].event_id
    assert evs[0].event_id.startswith("rem_")


def test_event_marks_private_flag_through_to_event():
    assert _events(private=True)[0].private is True
    assert _events(private=False)[0].private is False


def test_event_repr_does_not_leak_private_subject_key():
    """私人標的的事件 repr 不得含基金鍵（日誌／斷言訊息／例外字串可能 repr 事件）。"""
    assert SECRET_FUND not in repr(_events(private=True)[0])


# ── 缺值互不補洞 ─────────────────────────────────────────────────────────────────────────────────────
def test_completeness_all_ok_does_not_make_reminder_coverage_ok():
    """F5 完整度全數取得，不代表任何提醒類別有可核證資料：沒有觀測就是 not_enabled。"""
    res = _completeness()
    assert all(c.basis == pc.BASIS_COUNTED for c in res.categories)
    for cat in rem.CATEGORIES:
        assert rem.coverage_status(cat, []) == rem.COVERAGE_NOT_ENABLED


def test_reminder_coverage_ok_does_not_make_list_obtained():
    obs = [rem.Observation("S1", "R1", "v1", "general", "2026-11-01", "ok", False, False, 0, True)]
    assert rem.coverage_status("general", obs) == rem.COVERAGE_OK
    res = _completeness(state=pc.LIST_NOT_OBTAINED)
    for c in res.categories:
        assert c.denominator is None and c.counts is None


def test_both_unjudgeable_states_are_not_zero_and_not_safe():
    """兩邊的『無法判定』都不是 0：F5 分母為 None（非 0）；提醒 not_enabled 不是『沒有提醒＝安全』。"""
    res = _completeness(state=pc.LIST_UNDEFINED)
    assert all(c.denominator is None for c in res.categories)
    assert rem.coverage_status("early_warning", []) != rem.COVERAGE_OK


def test_confirmed_no_holdings_is_zero_denominator_distinct_from_not_obtained():
    none_ = pc.build_private_completeness(pc.HoldingsList(SECRET_OWNER, pc.LIST_CONFIRMED_NONE), [])
    unknown = pc.build_private_completeness(pc.HoldingsList(SECRET_OWNER, pc.LIST_NOT_OBTAINED), [])
    assert all(c.denominator == 0 for c in none_.categories)
    assert all(c.denominator is None for c in unknown.categories)


def test_category_vocabularies_are_independent_not_merged():
    """F5 四類（fund／nav／holdings／dividend）與提醒五類語意不同，不得被合併成一個詞表或一顆燈。"""
    assert set(pc.PRIVATE_CATEGORIES).isdisjoint(set(rem.CATEGORIES))


def test_neither_result_exposes_overall_score_or_ratio_fields():
    res = _completeness()
    for obj in (res, res.categories[0], _events()[0]):
        fields = {f for f in getattr(obj, "__dataclass_fields__", {})}
        assert not any(w in f for f in fields for w in ("score", "ratio", "percent", "overall"))


def test_observation_repr_also_masks_subject_key_and_key_stays_accessible():
    priv_obs = rem.Observation(SECRET_FUND, "R1", "v1", "general", "2026-11-01", "ok", False, False, 0, True)
    assert SECRET_FUND not in repr(priv_obs) and priv_obs.subject_key == SECRET_FUND

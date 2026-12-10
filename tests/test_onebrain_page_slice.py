"""C-OB-PAGE-SLICE-1：頁面投影測試（services/onebrain/page_slice.py）。

授權：客戶 #1296 comment 7186798715 第 5 項；前置由總管 r127 核定成立。全部離線、合成；
每個測試前以 autouse 守衛封鎖 socket（零外連）。只用 services.onebrain.evidence_input，不 import ui_v3／真 Provider。
"""

from __future__ import annotations

import copy
import dataclasses
import pathlib
import socket
import sys
import types

import pytest

from _onebrain_fixtures import admit_synthetic
from services.onebrain import evidence_input as ei
from services.onebrain import page_slice as ps


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def deny(*a, **k):
        raise AssertionError("network attempted")

    monkeypatch.setattr(socket, "socket", deny)
    monkeypatch.setattr(socket, "create_connection", deny)
    monkeypatch.setattr(socket, "getaddrinfo", deny)


def grants(**over):
    base = {a: ei.RightGrant(state="ALLOWED", basis_ref="DEC-TEST-1", scope=("R2", "R3", "R4"), synthetic=True)
            for a in ei.RIGHT_AXES}
    base.update(over)
    return base


def card(card_id="C-1", lens=(ei.LENS_RISK,), rights=None, support=None, **kw):
    d = dict(
        card_id=card_id,
        lens=lens,
        support_refs=({"metric": f"m_{card_id}", "status": "computed", "source": "test_src", "as_of": "2026-12-01"},) if support is None else support,
        contradiction_search="not_found_in_window",
        data_gaps=("window_short",),
        credibility_boundary={"n_sources": 1, "window_hours": 24, "not_forecast": True},
        rights=grants() if rights is None else rights,
        card_status="partial",
    )
    d.update(kw)
    return ei.AdmittedCard(**d)


def bad_rights_card(card_id, lens=(ei.LENS_RISK,)):
    """R4 UNKNOWN → 拒收（RJ3）；內容 SECRET_CONTENT 必須永不出現在投影。"""
    r = grants(R4=ei.RightGrant(state="UNKNOWN"))
    return card(card_id, lens=lens, rights=r, support=({"metric": "SECRET_CONTENT", "status": "x"},))


def bundle_of(*cards):
    return admit_synthetic(list(cards))


ALL_CODES = ps.ROUTING_DIAGNOSTIC_CODES


# ───────── 1｜同卡多頁：同一物件，不複製 ─────────
def test_same_card_on_two_pages_is_the_same_object_not_a_copy():
    b = bundle_of(card("C-1", lens=(ei.LENS_RISK, ei.LENS_TREND)))
    p = ps.project_pages(b, {"C-1": (ps.PAGE_MARKET, ps.PAGE_ASSETS)})
    m = p.page(ps.PAGE_MARKET).view(ei.LENS_RISK)
    a = p.page(ps.PAGE_ASSETS).view(ei.LENS_RISK)
    assert len(m) == len(a) == 1
    assert m[0] is a[0] is b.approved[0]
    assert p.page(ps.PAGE_MARKET).view(ei.LENS_TREND)[0] is b.approved[0]
    assert p.page(ps.PAGE_FUND_SEARCH).approved == ()
    assert p.page(ps.PAGE_MARKET).view(ei.LENS_CASHFLOW) == ()  # 該卡不屬現金流主題


# ───────── 2｜獲准卡無對照：不進任何頁，只記診斷 ─────────
def test_approved_card_without_mapping_is_on_no_page_and_only_diagnosed():
    b = bundle_of(card("C-1"), card("C-2"))
    p = ps.project_pages(b, {"C-1": (ps.PAGE_MARKET,)})
    assert all(sl.approved == (b.approved[0],) or sl.approved == () for sl in p.pages)
    assert b.approved[1] not in [x for sl in p.pages for x in sl.approved]
    assert p.routing_diagnostics == ("C-2:page_unassigned",)
    assert p.global_gaps == b.data_gaps


# ───────── 3｜非法配置：Fail Loud，只限投影層 ─────────
class _BadItems(dict):
    def items(self):
        raise RuntimeError("boom")


@pytest.mark.parametrize(
    "bad",
    [
        {"C-1": ("home",)},
        {"C-1": ("settings",)},  # 設定頁無 OneBrain
        {"C-1": ("MARKET",)},
        {"C-1": (1,)},
        {"C-1": ()},
        {"C-1": []},
        {"C-1": "market"},  # 字串不是集合
        {"C-1": {"market": 1}},  # dict 不是允許的容器
        {"": ("market",)},
        {"  ": ("market",)},
        {1: ("market",)},
        ["C-1"],
        None,
        "C-1",
        _BadItems({"C-1": ("market",)}),
    ],
)
def test_illegal_page_map_raises_page_map_error(bad):
    b = bundle_of(card("C-1"))
    with pytest.raises(ps.PageMapError):
        ps.project_pages(b, bad)
    assert issubclass(ps.PageMapError, ValueError)


def test_pages_are_exactly_the_three_fixed_pages_and_settings_is_not_one():
    assert ps.PAGES == ("market", "assets", "fund_search")
    assert "settings" not in ps.PAGES


def test_page_map_accepts_tuple_list_set_frozenset_and_normalises_order_and_duplicates():
    fixed = dict(ps.freeze_page_map({"A": ["fund_search", "market", "market"], "B": {"assets"}, "C": frozenset({"market"})}))
    assert fixed["A"] == ("market", "fund_search")
    assert fixed["B"] == ("assets",)
    assert fixed["C"] == ("market",)


def test_malformed_bundle_raises_type_error_not_silent():
    with pytest.raises(TypeError):
        ps.project_pages("not a bundle", {})
    bad = ei.EvidenceBundle(approved=("x",), refused=())
    with pytest.raises(TypeError):
        ps.project_pages(bad, {})
    bad2 = ei.EvidenceBundle(approved=(), refused=(object(),))
    with pytest.raises(TypeError):
        ps.project_pages(bad2, {})


# ───────── 4｜對照含不存在的 card_id：不影響任何頁 ─────────
def test_unknown_id_in_page_map_is_diagnosed_and_does_not_change_any_page():
    b = bundle_of(card("C-1"))
    base = ps.project_pages(b, {"C-1": (ps.PAGE_MARKET,)})
    p = ps.project_pages(b, {"C-1": (ps.PAGE_MARKET,), "GHOST": (ps.PAGE_ASSETS,)})
    assert p.pages == base.pages
    assert p.global_gaps == base.global_gaps
    assert p.routing_diagnostics == ("GHOST:page_map_unknown_id",)


# ───────── 5｜重複 ID：歸屬歧義，不分配 ─────────
def test_duplicate_id_inside_approved_is_assigned_nowhere():
    b = bundle_of(card("DUP"), card("DUP"), card("OK"))
    p = ps.project_pages(b, {"DUP": (ps.PAGE_MARKET,), "OK": (ps.PAGE_MARKET,)})
    ids = [x.card_id for x in p.page(ps.PAGE_MARKET).approved]
    assert ids == ["OK"]
    assert p.routing_diagnostics == ("DUP:duplicate_id",)  # 每個歧義 ID 只記一次
    assert p.global_gaps == b.data_gaps


def test_same_id_in_approved_and_refused_is_ambiguous_and_neither_is_placed():
    b = bundle_of(card("X"), bad_rights_card("X"))
    assert len(b.approved) == 1 and len(b.refused) == 1
    p = ps.project_pages(b, {"X": (ps.PAGE_MARKET,)})
    assert p.page(ps.PAGE_MARKET).approved == ()
    assert p.page(ps.PAGE_MARKET).reason_gaps(ei.LENS_RISK) == ()
    assert p.routing_diagnostics == ("X:duplicate_id",)
    assert p.global_gaps == b.data_gaps  # 全域缺口不動（含該拒收卡的固定缺口碼）


# ───────── 6｜拒收卡有對照：該頁只見 reasons-only 缺口 ─────────
def test_refused_card_on_page_contributes_only_fixed_gap_codes_and_no_content():
    b = bundle_of(card("OK", lens=(ei.LENS_RISK,)), bad_rights_card("REJ", lens=(ei.LENS_RISK, ei.LENS_TREND)))
    p = ps.project_pages(b, {"OK": (ps.PAGE_MARKET,), "REJ": (ps.PAGE_MARKET,)})
    mk = p.page(ps.PAGE_MARKET)
    assert mk.reason_gaps(ei.LENS_RISK) == ("REJ:rights_unverified",)
    assert mk.reason_gaps(ei.LENS_TREND) == ("REJ:rights_unverified",)
    assert mk.reason_gaps(ei.LENS_CASHFLOW) == ()  # 拒收卡的 lens 不含現金流
    assert [a.card_id for a in mk.view(ei.LENS_RISK)] == ["OK"]  # 拒收卡不進證據、不增 support
    assert "SECRET_CONTENT" not in repr(p)
    assert p.page(ps.PAGE_ASSETS).reason_gaps(ei.LENS_RISK) == ()  # 對照沒指向該頁


def test_refused_card_without_mapping_appears_only_in_global_gaps():
    b = bundle_of(bad_rights_card("REJ"))
    p = ps.project_pages(b, {})
    assert all(g == () for sl in p.pages for _, g in sl.lens_gaps)
    assert p.global_gaps == ("REJ:rights_unverified",)
    assert p.routing_diagnostics == ()  # 無內容可路由，不當成 page_unassigned


# ───────── 7｜拒收卡 lens=()：只在 global_gaps，不丟失 ─────────
def test_refused_card_with_no_fixed_lens_is_only_in_global_gaps():
    r = ei.RefusedEvidence(card_id="NOLENS", reason_codes=(ei.REASON_INCONSISTENT,), rights_detail=(),
                           data_gaps=("input_inconsistent",), lens=())
    b = ei.EvidenceBundle(approved=(), refused=(r,))
    p = ps.project_pages(b, {"NOLENS": (ps.PAGE_MARKET, ps.PAGE_ASSETS, ps.PAGE_FUND_SEARCH)})
    assert all(g == () for sl in p.pages for _, g in sl.lens_gaps)
    assert p.global_gaps == ("NOLENS:input_inconsistent",)
    assert p.global_gaps == b.data_gaps


# ───────── 8｜無獲准 support：視圖＝證據不足，沒有『正常』狀態 ─────────
def test_page_without_support_is_insufficient_and_there_is_no_normal_status():
    b = bundle_of(card("C-1", support=()))  # 無 support
    p = ps.project_pages(b, {"C-1": (ps.PAGE_MARKET,)})
    assert p.page(ps.PAGE_MARKET).status == ps.STATUS_INSUFFICIENT
    assert p.page(ps.PAGE_ASSETS).status == ps.STATUS_INSUFFICIENT  # 空頁也一樣
    assert {sl.status for sl in p.pages} <= {ps.STATUS_PARTIAL, ps.STATUS_INSUFFICIENT}
    b2 = bundle_of(card("C-2"))
    p2 = ps.project_pages(b2, {"C-2": (ps.PAGE_MARKET,)})
    assert p2.page(ps.PAGE_MARKET).status == ps.STATUS_PARTIAL
    assert p2.page(ps.PAGE_ASSETS).status == ps.STATUS_INSUFFICIENT


# ───────── 10｜純函式、決定性、與 dict 順序無關 ─────────
def test_projection_is_deterministic_and_independent_of_page_map_insertion_order():
    b = bundle_of(card("A"), card("B", lens=(ei.LENS_CASHFLOW,)))
    m1 = {"A": (ps.PAGE_MARKET,), "B": (ps.PAGE_ASSETS, ps.PAGE_MARKET), "Z": (ps.PAGE_ASSETS,)}
    m2 = dict(reversed(list(m1.items())))
    assert ps.project_pages(b, m1) == ps.project_pages(b, m1) == ps.project_pages(b, m2)


def test_projection_has_no_provider_and_ai_off_leaves_it_untouched():
    b = bundle_of(card("A"))
    p = ps.project_pages(b, {"A": (ps.PAGE_MARKET,)})
    off = ei.explain(b, ei.LENS_RISK)  # AI 停用
    assert off.status is ei.ExplainStatus.DISABLED
    assert p.page(ps.PAGE_MARKET).view(ei.LENS_RISK)[0] is off.evidence[0]  # 與 AI 路徑共用同一物件
    assert not any(hasattr(ps.PageSlice, name) for name in ("ai_text", "ai_status"))
    assert not any(hasattr(ps.PageProjection, name) for name in ("ai_text", "ai_status"))


# ───────── 11｜輸入事後改動不影響已產出的投影 ─────────
def test_mutating_the_original_inputs_after_projection_does_not_change_the_output():
    cards = [card("A"), card("B")]
    b = admit_synthetic(cards)
    page_map = {"A": [ps.PAGE_MARKET], "B": [ps.PAGE_ASSETS]}
    p = ps.project_pages(b, page_map)
    before = copy.deepcopy(p)
    before_repr = repr(p)
    page_map["A"].append(ps.PAGE_FUND_SEARCH)
    page_map["B"] = ["home"]
    page_map["C"] = ["market"]
    cards.append(card("C"))
    cards.clear()
    assert p == before and repr(p) == before_repr


def test_freeze_page_map_is_independent_of_the_original_containers():
    original = {"A": ["market"]}
    frozen = ps.freeze_page_map(original)
    original["A"].append("assets")
    original["B"] = ["market"]
    assert frozen == (("A", ("market",)),)


def test_output_objects_are_immutable():
    b = bundle_of(card("A"))
    p = ps.project_pages(b, {"A": (ps.PAGE_MARKET,)})
    with pytest.raises(dataclasses.FrozenInstanceError):
        p.global_gaps = ()
    with pytest.raises(dataclasses.FrozenInstanceError):
        p.pages[0].page = "x"
    assert isinstance(p.pages, tuple) and isinstance(p.routing_diagnostics, tuple) and isinstance(p.global_gaps, tuple)


# ───────── 13｜任一路由異常下，global_gaps 仍逐位等於 bundle.data_gaps；診斷碼不外溢 ─────────
def test_global_gaps_equal_bundle_data_gaps_under_every_routing_anomaly():
    b = bundle_of(card("DUP"), card("DUP"), card("UN"), card("OK"), bad_rights_card("REJ"), bad_rights_card("OK2"))
    p = ps.project_pages(b, {"OK": (ps.PAGE_MARKET,), "GHOST": (ps.PAGE_ASSETS,), "REJ": (ps.PAGE_MARKET,)})
    assert p.global_gaps == b.data_gaps
    assert set(d.split(":", 1)[1] for d in p.routing_diagnostics) == set(ALL_CODES)
    assert not any(code in g for g in p.global_gaps for code in ALL_CODES)


def test_routing_diagnostic_codes_never_appear_in_any_page_evidence_support_or_gaps():
    b = bundle_of(card("DUP"), card("DUP"), card("UN"), card("OK"), bad_rights_card("REJ"))
    p = ps.project_pages(b, {"OK": (ps.PAGE_MARKET,), "GHOST": (ps.PAGE_ASSETS,), "REJ": (ps.PAGE_MARKET,)})
    assert p.routing_diagnostics  # 確實有診斷
    for sl in p.pages:
        text = repr(sl.lens_views) + repr(sl.lens_gaps)
        assert not any(code in text for code in ALL_CODES)
        for a in sl.approved:
            assert not any(code in repr(a.support_refs) + repr(a.data_gaps) for code in ALL_CODES)


def test_diagnostic_codes_are_exactly_the_three_authorised_codes():
    assert set(ps.ROUTING_DIAGNOSTIC_CODES) == {"page_unassigned", "page_map_unknown_id", "duplicate_id"}


# ═════════ 變異負控：拿掉任一規則，至少一個案例轉紅 ═════════
_SRC = pathlib.Path(ps.__file__).read_text(encoding="utf-8")


def _mutant(old: str, new: str) -> types.ModuleType:
    assert _SRC.count(old) == 1, old
    mod = types.ModuleType("page_slice_mutant")
    mod.__file__ = "page_slice_mutant.py"
    sys.modules["page_slice_mutant"] = mod  # dataclass 解析註解需要模組已登記
    try:
        exec(compile(_SRC.replace(old, new), "page_slice_mutant.py", "exec"), mod.__dict__)  # noqa: S102 — 僅測試內變異負控
    except BaseException:
        sys.modules.pop("page_slice_mutant", None)
        raise
    return mod


def _scenario_violations(mod) -> list:
    """對任一實作跑同一組合成情境，回傳違反的規則清單（正式實作＝空）。"""
    out = []
    b = bundle_of(card("OK"), card("UN"), card("DUP"), card("DUP"), bad_rights_card("REJ"))
    page_map = {"OK": (ps.PAGE_MARKET,), "DUP": (ps.PAGE_MARKET,), "REJ": (ps.PAGE_MARKET,)}
    p = mod.project_pages(b, page_map)
    on_pages = {x.card_id for sl in p.pages for x in sl.approved}
    if "UN" in on_pages:
        out.append("unassigned-card-placed")
    if "DUP" in on_pages:
        out.append("ambiguous-id-placed")
    if p.global_gaps != b.data_gaps:
        out.append("global_gaps-altered")
    try:
        mod.project_pages(b, {"OK": ("home",)})
        out.append("illegal-page-accepted")
    except ps.PageMapError:
        pass
    except Exception:  # noqa: BLE001
        out.append("illegal-page-wrong-error")
    original = {"A": ["market"]}
    frozen = mod.freeze_page_map(original)
    original["A"].append("assets")
    if frozen != (("A", ("market",)),):
        out.append("page_map-not-frozen")
    if "SECRET_CONTENT" in repr(p):
        out.append("refused-content-leaked")
    if p.page(ps.PAGE_MARKET).reason_gaps(ei.LENS_RISK) != ("REJ:rights_unverified",):
        out.append("refused-gap-missing")
    return out


def test_baseline_implementation_violates_nothing():
    assert _scenario_violations(ps) == []


MUTANTS = {
    "unassigned-card-placed": ("page in mapping.get(a.card_id, ())", "True"),
    "ambiguous-id-placed": ("ambiguous = {cid for cid, n in counts.items() if n > 1}", "ambiguous = set()"),
    "global_gaps-altered": ("global_gaps=global_gaps, routing", "global_gaps=global_gaps + tuple(diagnostics), routing"),
    "illegal-page-accepted": ("if type(name) is not str or name not in PAGES:", "if type(name) is not str:"),
    "page_map-not-frozen": ("frozen.append((key, tuple(p for p in PAGES if p in names)))", "frozen.append((key, value))"),
    "refused-gap-missing": ("if r.card_id not in ambiguous and page in mapping.get(r.card_id, ()) and lens in r.lens", "if False"),
}


@pytest.mark.parametrize("rule", sorted(MUTANTS))
def test_removing_a_rule_turns_the_scenario_red(rule):
    old, new = MUTANTS[rule]
    violations = _scenario_violations(_mutant(old, new))
    assert rule in violations, (rule, violations)


def test_scenario_checker_itself_detects_nothing_when_unmutated_and_something_when_mutated():
    assert _scenario_violations(ps) == []
    assert _scenario_violations(_mutant("page in mapping.get(a.card_id, ())", "True")) != []


def test_copy_of_projection_equals_original():
    b = bundle_of(card("A"))
    p = ps.project_pages(b, {"A": (ps.PAGE_MARKET,)})
    assert copy.deepcopy(p) == p

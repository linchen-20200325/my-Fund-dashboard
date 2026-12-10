"""C-OB-EVIDENCE-OFFLINE-1：離線證據輸入器測試（services/onebrain/evidence_input.py）。

授權：#1296 comment 7132782309。全部離線、合成；每個測試前以 autouse 守衛封鎖 socket（零外連）。
不 import 任何 services.health／ui_v3／真 Provider；只用 tests/fixtures 的 FakeProvider 與測試內自訂 Provider。
"""

from __future__ import annotations

import copy
import socket

import pytest

from services.onebrain import evidence_input as ei
from _onebrain_fixtures import admit_synthetic, effective_right_synthetic, load_fake_provider
from services.onebrain.provider_interface import AnalysisProvider
from services.onebrain.provider_types import ProviderOutcome, ProviderResponse

_fp = load_fake_provider()                     # 以明確檔案路徑載入 tests/fixtures/onebrain/fake_provider.py
FakeProvider, FakeScenario = _fp.FakeProvider, _fp.FakeScenario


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


def card(card_id="C-1", lens=(ei.LENS_RISK, ei.LENS_CASHFLOW), rights=None, **kw):
    d = dict(
        card_id=card_id,
        lens=lens,
        support_refs=({"metric": "check_333_principle", "status": "computed", "result": "not_met", "source": "test_src", "as_of": "2026-12-01"},
                      {"metric": "classify_eating_principal", "status": "no_dividend", "source": "test_src", "as_of": "2026-12-01"}),
        contradicting_evidence_refs=({"type": "source", "idx": 1},),
        contradiction_search="found",
        rejected_metrics=({"metric": "x_metric", "reason_codes": ["RJ4:required_input_missing:a"]},),
        data_gaps=("time_sources_differ_note",),
        credibility_boundary={"n_sources": 2, "window_hours": 72, "not_forecast": True},
        rights=grants() if rights is None else rights,
        card_status="partial",
    )
    d.update(kw)
    return ei.AdmittedCard(**d)


# ───────── 權利軸：任一非 ALLOWED 即整筆拒收，且內容不外洩 ─────────
BAD_GRANTS = {
    "unknown": ei.RightGrant(state="UNKNOWN", basis_ref="D", scope=("R2", "R3", "R4")),
    "deny": ei.RightGrant(state="DENY", basis_ref="D", scope=("R2", "R3", "R4")),
    "deny_signal_legacy": ei.RightGrant(state="DENY-SIGNAL", basis_ref="D", scope=("R2", "R3", "R4")),
    "archived_is_not_a_right": ei.RightGrant(state="archived", basis_ref="D", scope=("R2", "R3", "R4")),
    "unverified_word": ei.RightGrant(state="UNVERIFIED", basis_ref="D", scope=("R2", "R3", "R4")),
    "allowed_no_basis": ei.RightGrant(state="ALLOWED", basis_ref="", scope=("R2", "R3", "R4")),
    "allowed_scope_missing_axis": ei.RightGrant(state="ALLOWED", basis_ref="D", scope=()),
    "allowed_expired": ei.RightGrant(state="ALLOWED", basis_ref="D", scope=("R2", "R3", "R4"), expired=True),
    "allowed_revoked": ei.RightGrant(state="ALLOWED", basis_ref="D", scope=("R2", "R3", "R4"), revoked=True),
    "allowed_inferred": ei.RightGrant(state="ALLOWED", basis_ref="D", scope=("R2", "R3", "R4"), inferred=True),
    "none": None,
    "plain_string": "ALLOWED",
}


@pytest.mark.parametrize("axis", ei.RIGHT_AXES)
@pytest.mark.parametrize("name", sorted(BAD_GRANTS))
def test_any_axis_not_allowed_refuses_whole_card_without_leaking(axis, name):
    c = card(rights=grants(**{axis: BAD_GRANTS[name]}))
    b = admit_synthetic([c])
    assert b.approved == () and len(b.refused) == 1
    r = b.refused[0]
    assert ei.REASON_RJ3 in r.reason_codes and "rights_unverified" in r.data_gaps
    dump = repr(b)
    for secret in ("check_333_principle", "classify_eating_principal", "not_met", "no_dividend", "found"):
        assert secret not in dump, secret                       # 被拒者不夾帶任何證據內容
    assert dict(r.rights_detail)[axis] in ("UNKNOWN", "DENY")


def test_missing_rights_mapping_or_axis_is_refused():
    assert admit_synthetic([card(rights={})]).approved == ()
    only_two = {k: v for k, v in grants().items() if k != "R4"}
    b = admit_synthetic([card(rights=only_two)])
    assert b.approved == () and dict(b.refused[0].rights_detail)["R4"] == "UNKNOWN"


def test_all_axes_allowed_is_approved_and_evidence_preserved_verbatim():
    c = card()
    b = admit_synthetic([c])
    assert len(b.approved) == 1 and b.refused == ()
    a = b.approved[0]
    assert a.support_refs == c.support_refs and type(a.support_refs[0]["metric"]) is str
    assert list(a.contradicting_evidence_refs) == list(c.contradicting_evidence_refs)
    assert a.contradiction_search == "found"
    assert list(a.rejected_metrics) == list(c.rejected_metrics)      # 上游拒絕原因碼只作追溯保留
    assert a.data_gaps == ("time_sources_differ_note",)
    assert a.credibility_boundary == {"n_sources": 2, "window_hours": 72, "not_forecast": True}


def test_synthetic_allowed_is_refused_by_the_product_and_admitted_only_by_the_test_helper():
    c = card()
    assert ei.admit([c]).approved == ()            # 產品：合成 ALLOWED＝UNKNOWN（沒有任何旗標能開）
    assert ei.admit([c]).approved == ()
    assert len(admit_synthetic([c]).approved) == 1                  # 只有 tests/fixtures 的測試輔助能放行
    real = {a: ei.RightGrant(state="ALLOWED", basis_ref="DEC-REAL", scope=ei.RIGHT_AXES) for a in ei.RIGHT_AXES}
    assert len(ei.admit([card(rights=real)]).approved) == 1   # 非合成且依據齊 → 可


def test_evidence_not_aliased_to_input():
    refs = [{"metric": "m1", "status": "computed"}]
    c = card(support_refs=tuple(refs))
    b = admit_synthetic([c])
    refs[0]["status"] = "mutated"
    assert b.approved[0].support_refs[0]["status"] == "computed"


# ───────── 輸入自相矛盾 ─────────
def test_metric_both_supported_and_rejected_is_refused():
    c = card(support_refs=({"metric": "m", "status": "computed"},),
             rejected_metrics=({"metric": "m", "reason_codes": ["RJ1:input_conflict"]},))
    b = admit_synthetic([c])
    assert b.approved == () and ei.REASON_INCONSISTENT in b.refused[0].reason_codes


@pytest.mark.parametrize("key", sorted(ei._FORBIDDEN_EVIDENCE_KEYS))
def test_forbidden_conclusion_keys_in_evidence_are_refused(key):
    c = card(support_refs=({"metric": "m", key: "x"},))
    assert admit_synthetic([c]).approved == ()


def test_non_mapping_evidence_item_is_refused():
    assert admit_synthetic([card(support_refs=("raw string",))]).approved == ()


def test_invalid_card_construction_raises():
    with pytest.raises(ValueError):
        card(lens=())
    with pytest.raises(ValueError):
        card(lens=("unknown_lens",))
    with pytest.raises(ValueError):
        card(contradiction_search="no_contradiction")
    with pytest.raises(ValueError):
        card(card_status="ok")
    with pytest.raises(TypeError):
        ei.admit(["not a card"])


# ───────── 三主題共用同一份證據；缺值／反證保留 ─────────
def test_three_lenses_share_the_same_approved_evidence():
    c = card(lens=(ei.LENS_RISK, ei.LENS_CASHFLOW, ei.LENS_TREND))
    b = admit_synthetic([c])
    views = [b.by_lens(x) for x in ei.LENSES]
    assert all(len(v) == 1 for v in views)
    assert views[0][0] is views[1][0] is views[2][0]                # 同一物件，不複製、不改寫


def test_lens_view_only_contains_cards_tagged_with_that_lens():
    b = admit_synthetic([card("A", lens=(ei.LENS_RISK,)), card("B", lens=(ei.LENS_CASHFLOW,))])
    assert [a.card_id for a in b.by_lens(ei.LENS_RISK)] == ["A"]
    assert [a.card_id for a in b.by_lens(ei.LENS_CASHFLOW)] == ["B"]
    assert b.by_lens(ei.LENS_TREND) == ()
    with pytest.raises(ValueError):
        b.by_lens("settings")


@pytest.mark.parametrize("state", ei.CONTRADICTION_STATES)
def test_contradiction_states_preserved_and_not_normalised(state):
    refs = ({"type": "source", "idx": 2},) if state == "found" else ()
    b = admit_synthetic([card(contradicting_evidence_refs=refs, contradiction_search=state)])
    a = b.approved[0]
    assert a.contradiction_search == state and list(a.contradicting_evidence_refs) == list(refs)


def test_missing_data_is_never_reported_as_ok():
    # 全拒收／無支持證據 → status 只會是 insufficient；沒有 ok／normal 這類值
    assert admit_synthetic([]).status == "insufficient"
    assert admit_synthetic([card(rights=grants(R4=BAD_GRANTS["deny"]))]).status == "insufficient"
    no_support = card(support_refs=(), contradiction_search="not_searched", card_status="insufficient")
    b = admit_synthetic([no_support])
    assert b.status == "insufficient" and len(b.approved) == 1      # 缺口仍可被看見
    assert admit_synthetic([card()]).status == "partial"
    assert {"ok", "normal", "safe"} & {s for s in ("partial", "insufficient")} == set()


def test_data_gaps_aggregate_with_card_scope_and_refused_gaps_visible():
    b = admit_synthetic([card("A", data_gaps=("g1",)), card("B", rights=grants(R3=BAD_GRANTS["unknown"]))])
    assert "A:g1" in b.data_gaps and "B:rights_unverified" in b.data_gaps


# ───────── explain：AI 停用／失敗／逾時／例外 不阻塞 UI、不改證據 ─────────
class SpyProvider(AnalysisProvider):
    def __init__(self, behaviour="ok", text="解釋文字 7.0% 8.0"):
        self.calls, self.behaviour, self.text, self.last = 0, behaviour, text, None

    @property
    def name(self):
        return "SPY"

    def invoke(self, request):
        self.calls += 1
        self.last = request
        if self.behaviour == "raise":
            raise RuntimeError("secret-detail-should-not-leak")
        if self.behaviour == "timeout_exc":
            raise TimeoutError("slow")
        if self.behaviour == "bad_type":
            return "not an outcome"
        return ProviderOutcome(response=ProviderResponse(request_id=request.request_id, provider_name="SPY",
                                                          model=request.model, text=self.text, is_fake=True))


def _bundle():
    return admit_synthetic([card()])


def test_disabled_or_missing_provider_never_calls_provider():
    b, spy = _bundle(), SpyProvider()
    r1 = ei.explain(b, ei.LENS_RISK, spy, enabled=False)
    r2 = ei.explain(b, ei.LENS_RISK, None, enabled=True)
    assert spy.calls == 0 and r1.status is ei.ExplainStatus.DISABLED and r2.status is ei.ExplainStatus.DISABLED
    assert r1.evidence == b.by_lens(ei.LENS_RISK) and r1.text == ""


def test_no_evidence_means_provider_not_called():
    spy = SpyProvider()
    b = admit_synthetic([card(rights=grants(R4=BAD_GRANTS["unknown"]))])   # 全拒收
    r = ei.explain(b, ei.LENS_RISK, spy, enabled=True)
    assert spy.calls == 0 and r.status is ei.ExplainStatus.NO_EVIDENCE and r.evidence == ()
    b2 = admit_synthetic([card(support_refs=(), card_status="insufficient")])  # 有缺口但無支持證據
    assert ei.explain(b2, ei.LENS_RISK, spy, enabled=True).status is ei.ExplainStatus.NO_EVIDENCE and spy.calls == 0


def test_provider_only_receives_approved_evidence_never_refused_content():
    good = card("GOOD", support_refs=({"metric": "m_good", "status": "computed", "source": "test_src", "as_of": "2026-12-01"},))
    bad = card("BAD", rights=grants(R4=BAD_GRANTS["deny"]), support_refs=({"metric": "m_bad", "status": "computed"},))
    spy = SpyProvider()
    ei.explain(admit_synthetic([good, bad]), ei.LENS_RISK, spy, enabled=True)
    assert "m_good" in spy.last.input_text and "m_bad" not in spy.last.input_text and "BAD" not in spy.last.input_text


@pytest.mark.parametrize("scenario,kind", [(FakeScenario.TIMEOUT, "timeout"), (FakeScenario.RATE_LIMIT, "rate_limit"),
                                           (FakeScenario.UNAVAILABLE, "provider_unavailable"),
                                           (FakeScenario.DEGRADED, "degraded")])
def test_provider_failures_return_structured_result_and_keep_evidence(scenario, kind):
    b = _bundle()
    before = repr(b)
    r = ei.explain(b, ei.LENS_CASHFLOW, FakeProvider(scenario), enabled=True)
    assert r.status is ei.ExplainStatus.FAILED and r.failure_kind == kind and r.text == ""
    assert r.evidence == b.by_lens(ei.LENS_CASHFLOW) and repr(b) == before


@pytest.mark.parametrize("behaviour,status,kind", [("raise", ei.ExplainStatus.ERROR, ""),
                                                   ("timeout_exc", ei.ExplainStatus.FAILED, "timeout"),
                                                   ("bad_type", ei.ExplainStatus.ERROR, "")])
def test_provider_exceptions_never_propagate_or_leak(behaviour, status, kind):
    b = _bundle()
    r = ei.explain(b, ei.LENS_RISK, SpyProvider(behaviour), enabled=True)
    assert r.status is status and r.failure_kind == kind and r.text == ""
    assert "secret-detail" not in repr(r) and r.evidence == b.by_lens(ei.LENS_RISK)


def test_explanation_text_never_rewrites_rule_values():
    b = _bundle()
    snap = copy.deepcopy(repr(b.by_lens(ei.LENS_RISK)))
    r = ei.explain(b, ei.LENS_RISK, SpyProvider(text="改成 99.9% 通過"), enabled=True)
    assert r.status is ei.ExplainStatus.OK and r.text == "改成 99.9% 通過"
    assert repr(r.evidence) == snap and "99.9" not in repr(r.evidence)       # 文字與證據分離，數值不被覆寫
    assert r.is_fake is True


def test_fake_provider_success_marks_fake():
    r = ei.explain(_bundle(), ei.LENS_TREND if False else ei.LENS_RISK, FakeProvider(FakeScenario.MARKER), enabled=True)
    assert r.status is ei.ExplainStatus.OK and r.is_fake is True and "FAKE" in r.text


def test_explain_rejects_non_bundle_and_unknown_lens():
    with pytest.raises(TypeError):
        ei.explain("x", ei.LENS_RISK)
    with pytest.raises(ValueError):
        ei.explain(_bundle(), "settings")                          # ⚙️ 設定不設 AI


# ───────── 隔離：模組不依賴公式、不重算 ─────────
def test_module_does_not_import_formulas_or_ui():
    import ast
    import pathlib

    src = pathlib.Path(ei.__file__).read_text(encoding="utf-8")
    mods = {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom)}
    assert not any(m and (m.startswith("services.health") or m.startswith("ui_v3") or m.startswith("ui"))
                   for m in mods)
    assert "check_333_principle(" not in src and "classify_eating_principal(" not in src


# ───────── MF-C1／MF-C2（Work #7161452041）：fail-closed 反例與 test_mode 嚴格布林 ─────────
def _g(**kw):
    base = dict(state="ALLOWED", basis_ref="D", scope=("R2", "R3", "R4"), synthetic=False)
    base.update(kw)
    return ei.RightGrant(**base)


def _real_rights():
    return {a: _g() for a in ei.RIGHT_AXES}


BAD_SCOPES = [None, "R2R3R4", "R4", 5, 1.5, {"R4": 1}, object()]


@pytest.mark.parametrize("scope", BAD_SCOPES)
def test_c1_malformed_scope_folds_to_unknown_without_raising(scope):
    assert ei.effective_right(_g(scope=scope), "R4") is ei.RightState.UNKNOWN
    b = ei.admit([card(rights={**_real_rights(), "R4": _g(scope=scope)})])
    assert b.approved == () and b.refused[0].reason_codes == (ei.REASON_RJ3,)


def test_c1_scope_list_and_set_forms_still_valid_positive_control():
    for scope in (("R4",), ["R4"], frozenset({"R4"}), {"R4"}):
        assert ei.effective_right(_g(scope=scope), "R4") is ei.RightState.ALLOWED


@pytest.mark.parametrize("field,value", [("support_refs", None), ("contradicting_evidence_refs", None),
                                         ("rejected_metrics", None), ("data_gaps", None),
                                         ("support_refs", ({"metric": ["wrong-shape"]},)),
                                         ("support_refs", ({"metric": {"a": 1}},)),
                                         ("contradicting_evidence_refs", ("raw",)),
                                         ("rejected_metrics", ({"metric": ["x"]},)),
                                         ("support_refs", 5)])
def test_c1_malformed_evidence_with_allowed_rights_is_refused_not_raised(field, value):
    b = admit_synthetic([card(**{field: value})])
    assert b.approved == () and len(b.refused) == 1
    assert b.refused[0].reason_codes == (ei.REASON_INCONSISTENT,)
    assert "wrong-shape" not in repr(b)


def test_c1_deny_with_none_support_refs_returns_rj3_only_and_no_leak():
    c = card(rights=grants(R4=BAD_GRANTS["deny"]), support_refs=None, contradicting_evidence_refs=None)
    b = admit_synthetic([c])
    assert b.approved == () and b.refused[0].reason_codes == (ei.REASON_RJ3,)    # 只回固定 RJ3，不夾 input_inconsistent
    assert b.refused[0].data_gaps == ("rights_unverified",)


def test_c1_rights_failure_with_malformed_refs_is_rj3_only():
    c = card(rights=grants(R3=BAD_GRANTS["unknown"]), support_refs=({"metric": ["wrong-shape"]},))
    b = admit_synthetic([c])
    assert b.refused[0].reason_codes == (ei.REASON_RJ3,) and "wrong-shape" not in repr(b)


def test_c1_mixed_valid_and_invalid_cards_do_not_block_each_other():
    good1 = card("G1")
    bad = [card("B1", rights={**_real_rights(), "R4": _g(scope=None)}),
           card("B2", rights=grants(R4=BAD_GRANTS["deny"]), support_refs=None),
           card("B3", support_refs=({"metric": ["wrong-shape"]},)),
           card("B4", data_gaps=None)]
    good2 = card("G2", lens=(ei.LENS_TREND,))
    b = admit_synthetic([good1, *bad, good2])
    assert [a.card_id for a in b.approved] == ["G1", "G2"]
    assert [r.card_id for r in b.refused] == ["B1", "B2", "B3", "B4"]
    assert b.by_lens(ei.LENS_TREND)[0].card_id == "G2"
    assert set(b.refused[0].reason_codes + b.refused[1].reason_codes) == {ei.REASON_RJ3}
    assert b.refused[2].reason_codes == b.refused[3].reason_codes == (ei.REASON_INCONSISTENT,)


@pytest.mark.parametrize("flag", [True, False, "false", "true", "False", "True", "", "0", "1", 0, 1, 2, 1.0, None, [], [1], object()])
def test_c2_product_admit_has_no_mode_parameter_at_all(flag):
    # No-Fake：產品 API 沒有任何合成准入模式／模式參數；`test_mode` 關鍵字已刪，任何值（含 False）一律 TypeError
    with pytest.raises(TypeError):
        ei.admit([card()], test_mode=flag)


def test_c2_product_never_admits_synthetic_and_effective_right_has_no_test_mode():
    assert ei.effective_right(_g(synthetic=True), "R4") is ei.RightState.UNKNOWN
    assert ei.admit([card()]).approved == ()
    assert ei.admit([card()]).approved == ()
    import inspect as _inspect
    assert "test_mode" not in _inspect.signature(ei.effective_right).parameters
    with pytest.raises(TypeError):
        ei.effective_right(_g(synthetic=True), "R4", test_mode=True)           # 已無此參數


def test_c2_test_only_helper_is_the_only_way_to_admit_synthetic_and_it_restores_the_product_afterwards():
    assert effective_right_synthetic(_g(synthetic=True), "R4") is ei.RightState.ALLOWED
    assert len(admit_synthetic([card()]).approved) == 1
    assert ei.effective_right(_g(synthetic=True), "R4") is ei.RightState.UNKNOWN   # 離開輔助即還原
    assert ei.admit([card()]).approved == ()
    original = ei._effective_right
    with pytest.raises(RuntimeError):
        import _onebrain_fixtures as _fx
        with _fx.load_synthetic_admit().synthetic_rights_allowed():
            raise RuntimeError("boom")
    assert ei._effective_right is original                                          # 例外離開也必須還原


def test_c2_non_synthetic_real_grant_is_unaffected_by_the_helper_and_by_default_admit():
    assert len(ei.admit([card(rights=_real_rights())]).approved) == 1
    assert len(admit_synthetic([card(rights=_real_rights())]).approved) == 1


class _ExplodingMapping(dict):
    def keys(self):
        raise RuntimeError("boom-detail-should-not-leak")


def test_c1_unexpected_exception_while_inspecting_evidence_fails_closed_without_leak():
    good = card("OK")
    bad = card("BOOM", support_refs=(_ExplodingMapping(metric="m"),))
    b = admit_synthetic([bad, good])
    assert [a.card_id for a in b.approved] == ["OK"]
    assert b.refused[0].reason_codes == (ei.REASON_INCONSISTENT,) and "boom-detail" not in repr(b)


# ───────── MF-C1 殘餘（Work #7163046730）：scope 完整校驗／容器例外／快照失敗／權利不合不讀證據 ─────────
class _RaisingContainsList(list):
    def __contains__(self, item):
        raise RuntimeError("contains-detail-should-not-leak")


class _RaisingIterList(list):
    def __iter__(self):
        raise RuntimeError("iter-detail-should-not-leak")


class _LyingContainsList(list):
    def __contains__(self, item):
        return True


class _BadStr(str):
    def strip(self, *a, **k):
        raise RuntimeError("strip-detail-should-not-leak")


class _RaisingGetMapping(dict):
    def get(self, key, default=None):
        raise RuntimeError("get-detail-should-not-leak")


class _ExplodingItemsDict(dict):
    def items(self):
        raise RuntimeError("items-detail-should-not-leak")


class _BadStrObj:
    def __str__(self):
        raise RuntimeError("str-detail-should-not-leak")


class _ReadTracker(dict):
    """任何讀取（鍵／值／迭代／取值）都累計；用來證明權利不合時不讀證據。"""
    reads = 0

    def _hit(self):
        type(self).reads += 1

    def keys(self):
        self._hit()
        return super().keys()

    def items(self):
        self._hit()
        return super().items()

    def get(self, *a, **k):
        self._hit()
        return super().get(*a, **k)

    def __getitem__(self, k):
        self._hit()
        return super().__getitem__(k)

    def __iter__(self):
        self._hit()
        return super().__iter__()


@pytest.mark.parametrize("scope", [["R4", None], ("R4", None), ("R4", 5), ["R4", ["R4"]], {"R4", None},
                                   _RaisingContainsList(["R4"]), _RaisingIterList(["R4"]),
                                   _LyingContainsList(["R2"]), _LyingContainsList([None])])
def test_c1b_scope_fully_validated_all_elements_str_and_exceptions_fold_to_unknown(scope):
    assert ei.effective_right(_g(scope=scope), "R4") is ei.RightState.UNKNOWN
    b = admit_synthetic([card("A"), card("B", rights={**_real_rights(), "R4": _g(scope=scope)}), card("C")])
    assert [a.card_id for a in b.approved] == ["A", "C"]
    assert b.refused[0].card_id == "B" and b.refused[0].reason_codes == (ei.REASON_RJ3,)
    assert "detail-should-not-leak" not in repr(b)


def test_c1b_clean_scope_positive_controls_still_allowed():
    for scope in (("R2", "R3", "R4"), ["R4"], {"R4", "R2"}, frozenset({"R4"})):
        assert ei.effective_right(_g(scope=scope), "R4") is ei.RightState.ALLOWED
    assert ei.effective_right(_g(scope=["R4", "R2"]), "R3") is ei.RightState.UNKNOWN      # 範圍不涵蓋該軸


def test_c1b_grant_with_exploding_state_or_rights_get_folds_to_rj3_and_batch_continues():
    bad_state = card("S", rights={**_real_rights(), "R2": _g(state=_BadStr("ALLOWED"))})
    bad_get = card("G", rights=_RaisingGetMapping(_real_rights()))
    b = admit_synthetic([card("A"), bad_state, bad_get, card("Z")])
    assert [a.card_id for a in b.approved] == ["A", "Z"]
    assert [r.reason_codes for r in b.refused] == [(ei.REASON_RJ3,), (ei.REASON_RJ3,)]
    assert "detail-should-not-leak" not in repr(b)


@pytest.mark.parametrize("make", [
    lambda: card("X", support_refs=({"metric": "m", "nested": _ExplodingItemsDict(a=1)},)),
    lambda: card("X", contradicting_evidence_refs=({"type": "source", "nested": _ExplodingItemsDict(a=1)},)),
    lambda: card("X", credibility_boundary=_ExplodingItemsDict(n=1)),
    lambda: card("X", rejected_metrics=({"metric": "m2", "reason_codes": [_ExplodingItemsDict(a=1)]},)),
    lambda: card("X", data_gaps=(_BadStrObj(),)),
])
def test_c1b_snapshot_failure_after_rights_pass_is_per_card_input_inconsistent(make):
    b = admit_synthetic([card("A"), make(), card("Z", lens=(ei.LENS_TREND,))])
    assert [a.card_id for a in b.approved] == ["A", "Z"]                 # 畸形卡前後的合法卡仍獲准
    assert [r.card_id for r in b.refused] == ["X"]
    r = b.refused[0]
    assert r.reason_codes == (ei.REASON_INCONSISTENT,) and r.data_gaps == ("input_inconsistent",)
    assert "detail-should-not-leak" not in repr(b)
    assert b.by_lens(ei.LENS_TREND)[0].card_id == "Z"


@pytest.mark.parametrize("bad_right", ["unknown", "deny"])
def test_c1b_rights_denied_or_unknown_never_reads_evidence_content(bad_right):
    _ReadTracker.reads = 0
    tr = _ReadTracker(metric="m")
    c = card("T", rights=grants(R4=BAD_GRANTS[bad_right]), support_refs=(tr,),
             contradicting_evidence_refs=(_ReadTracker(a=1),), credibility_boundary=_ReadTracker(n=1))
    b = admit_synthetic([c])
    assert b.refused[0].reason_codes == (ei.REASON_RJ3,)                # 既有 RJ3-only 順序
    assert _ReadTracker.reads == 0                                       # 完全沒讀證據內容


def test_c1b_all_cards_malformed_returns_empty_bundle_not_exception():
    cards = [card("B1", rights={**_real_rights(), "R4": _g(scope=None)}),
             card("B2", support_refs=({"metric": "m", "n": _ExplodingItemsDict(a=1)},))]
    b = admit_synthetic(cards)
    assert b.approved == () and len(b.refused) == 2 and b.status == "insufficient"


class _BenignList(list):
    pass


def test_c1b_even_benign_scope_subclass_is_fail_closed_unknown():
    assert ei.effective_right(_g(scope=_BenignList(["R4"])), "R4") is ei.RightState.UNKNOWN


class _BadBasis(str):
    def strip(self, *a, **k):
        raise RuntimeError("basis-detail-should-not-leak")


def test_c1b_effective_right_itself_never_raises_on_exploding_string_fields():
    assert ei.effective_right(_g(state=_BadStr("ALLOWED")), "R2") is ei.RightState.UNKNOWN
    assert ei.effective_right(_g(basis_ref=_BadBasis("D")), "R2") is ei.RightState.UNKNOWN


class _FalseAxis(str):
    def __eq__(self, other):
        return True

    __hash__ = str.__hash__


class _PlainStrSub(str):
    pass


@pytest.mark.parametrize("elem", [_FalseAxis("unrelated"), _FalseAxis("R4"), _PlainStrSub("R4")])
def test_c1c_scope_elements_must_be_exact_builtin_str(elem):
    assert ei.effective_right(_g(scope=(elem,)), "R4") is ei.RightState.UNKNOWN
    assert ei.effective_right(_g(scope=[elem, "R4"]), "R4") is ei.RightState.UNKNOWN
    b = admit_synthetic([card("A"), card("B", rights={**_real_rights(), "R4": _g(scope=(elem,))}), card("C")])
    assert [a.card_id for a in b.approved] == ["A", "C"]
    assert b.refused[0].card_id == "B" and b.refused[0].reason_codes == (ei.REASON_RJ3,)


def test_c1c_exact_str_scope_positive_and_rj3_only_controls_preserved():
    assert ei.effective_right(_g(scope=("R2", "R3", "R4")), "R4") is ei.RightState.ALLOWED
    assert ei.effective_right(_g(scope=("unrelated",)), "R4") is ei.RightState.UNKNOWN
    b = admit_synthetic([card("D", rights=grants(R4=BAD_GRANTS["deny"]), support_refs=None)])
    assert b.refused[0].reason_codes == (ei.REASON_RJ3,)


# ═════════════ 三主題短解釋（brief_for_lens／briefs_for_all_lenses） ═════════════
import re

_FORBIDDEN_CONCLUSION = re.compile(r"無異常|低風險|高風險|安全|正常|買進|賣出|加碼|減碼|持有|建議你|保證|預測")


def _shared_bundle():
    risk_cash = card("RC", lens=(ei.LENS_RISK, ei.LENS_CASHFLOW),
                     contradicting_evidence_refs=({"type": "source", "idx": 1},), contradiction_search="found",
                     data_gaps=("window_too_short",))
    trend = card("T", lens=(ei.LENS_TREND,), contradicting_evidence_refs=(), contradiction_search="not_found_in_window",
                 data_gaps=("no_fund_mapping",), credibility_boundary={"n_sources": 2, "window_hours": 48, "not_forecast": False})
    refused = card("REF", lens=(ei.LENS_RISK,), rights=grants(R4=BAD_GRANTS["deny"]))
    return admit_synthetic([risk_cash, trend, refused])


def test_brief_has_conclusion_evidence_counter_gaps_boundary_for_each_lens_from_same_bundle():
    b = _shared_bundle()
    briefs = ei.briefs_for_all_lenses(b)
    assert set(briefs) == set(ei.LENSES)
    r, c, t = briefs[ei.LENS_RISK], briefs[ei.LENS_CASHFLOW], briefs[ei.LENS_TREND]
    assert r.conclusion == c.conclusion == t.conclusion == ei.CONCLUSION_PARTIAL
    assert r.evidence == c.evidence and r.counter_evidence == c.counter_evidence       # 風險／現金流共用同一張卡的證據
    assert r.counter_evidence == ({"type": "source", "idx": 1},) and t.counter_evidence == ()
    assert r.evidence[0] is b.approved[0].support_refs[0]                              # 同一物件，未複製或改寫
    assert r.contradiction_summary == (ei.CONTRADICTION_TEXT["found"],)
    assert t.contradiction_summary == (ei.CONTRADICTION_TEXT["not_found_in_window"],)
    assert "RC:window_too_short" in r.data_gaps and "T:no_fund_mapping" in t.data_gaps
    assert r.credibility_boundary["not_forecast"] is True and t.credibility_boundary["not_forecast"] is True  # 恆 True，輸入 False 也不可覆寫
    assert t.credibility_boundary["window_hours"] == 48
    assert r.ai_status == "disabled" and r.ai_text == ""


def test_brief_without_any_approved_support_is_insufficient_never_ok():
    b = admit_synthetic([card("X", rights=grants(R3=BAD_GRANTS["unknown"]))])
    for lens in ei.LENSES:
        br = ei.brief_for_lens(b, lens)
        assert br.conclusion == ei.CONCLUSION_INSUFFICIENT and br.evidence == () and br.counter_evidence == ()
    only_gap = admit_synthetic([card("G", support_refs=(), card_status="insufficient", data_gaps=("g1",))])
    br = ei.brief_for_lens(only_gap, ei.LENS_RISK)
    assert br.conclusion == ei.CONCLUSION_INSUFFICIENT and "G:g1" in br.data_gaps          # 缺口仍可見


def test_conclusions_never_contain_assurance_rating_or_action_words():
    for text in (ei.CONCLUSION_INSUFFICIENT, ei.CONCLUSION_PARTIAL, *ei.CONTRADICTION_TEXT.values()):
        assert not _FORBIDDEN_CONCLUSION.search(text.replace("不構成投資判斷或行動建議", "")), text


def test_ai_text_is_separate_and_cannot_change_conclusion_or_evidence():
    b = _shared_bundle()
    before = repr(b)
    br = ei.brief_for_lens(b, ei.LENS_RISK, SpyProvider(text="觀察到市場波動，資料日期見證據"), enabled=True)
    assert br.ai_status == "ok" and br.ai_text.startswith("觀察到") and br.ai_is_fake is True
    assert br.conclusion == ei.CONCLUSION_PARTIAL and repr(b) == before


@pytest.mark.parametrize("bad", ["建議買進", "目前低風險", "一切正常", "預測將上漲", "可以安心持有", "無異常"])
def test_ai_text_with_advice_or_assurance_is_dropped(bad):
    br = ei.brief_for_lens(_shared_bundle(), ei.LENS_RISK, SpyProvider(text=bad), enabled=True)
    assert br.ai_status == "text_rejected" and br.ai_text == "" and br.conclusion == ei.CONCLUSION_PARTIAL


@pytest.mark.parametrize("scenario", [FakeScenario.TIMEOUT, FakeScenario.RATE_LIMIT, FakeScenario.UNAVAILABLE, FakeScenario.DEGRADED])
def test_ai_failure_never_blocks_the_brief(scenario):
    brs = ei.briefs_for_all_lenses(_shared_bundle(), FakeProvider(scenario), enabled=True)
    for lens, br in brs.items():
        assert br.ai_text == "" and br.ai_status in ("failed", "no_evidence")
        assert br.conclusion in (ei.CONCLUSION_PARTIAL, ei.CONCLUSION_INSUFFICIENT)


@pytest.mark.parametrize("behaviour", ["raise", "timeout_exc", "bad_type"])
def test_provider_exceptions_do_not_block_briefs(behaviour):
    brs = ei.briefs_for_all_lenses(_shared_bundle(), SpyProvider(behaviour), enabled=True)
    assert all(b.ai_text == "" for b in brs.values()) and brs[ei.LENS_RISK].evidence


def test_provider_called_at_most_once_per_lens_and_only_with_evidence():
    spy = SpyProvider()
    ei.briefs_for_all_lenses(_shared_bundle(), spy, enabled=True)
    assert spy.calls == 3
    spy2 = SpyProvider()
    ei.briefs_for_all_lenses(admit_synthetic([]), spy2, enabled=True)
    assert spy2.calls == 0


def test_brief_rejects_unknown_lens_and_settings_page_has_no_brief():
    with pytest.raises(ValueError):
        ei.brief_for_lens(_shared_bundle(), "settings")


# ═════════════ MF-C-BRIEF-1：短解釋保留各主題的固定 reasons-only 拒收缺口 ═════════════
def _mixed_bundle():
    good = card("GOOD", lens=(ei.LENS_RISK, ei.LENS_CASHFLOW, ei.LENS_TREND), data_gaps=("time_sources_differ_note",))
    bad_rights = card("BAD", lens=(ei.LENS_RISK, ei.LENS_CASHFLOW), rights=grants(R4=BAD_GRANTS["deny"]),
                      support_refs=({"metric": "secret-metric-name", "status": "computed"},))
    bad_shape = card("SHAPE", lens=(ei.LENS_TREND,), support_refs=({"metric": ["wrong-shape"]},))
    return admit_synthetic([good, bad_rights, bad_shape])


def test_brief_keeps_fixed_refusal_gaps_per_lens_in_mixed_batch():
    b = _mixed_bundle()
    risk, cash, trend = (ei.brief_for_lens(b, x) for x in (ei.LENS_RISK, ei.LENS_CASHFLOW, ei.LENS_TREND))
    assert "GOOD:time_sources_differ_note" in risk.data_gaps and "BAD:rights_unverified" in risk.data_gaps
    assert "BAD:rights_unverified" in cash.data_gaps and "SHAPE:input_inconsistent" not in cash.data_gaps
    assert "SHAPE:input_inconsistent" in trend.data_gaps and "BAD:rights_unverified" not in trend.data_gaps   # 只保留該主題有權取得者
    for br in (risk, cash, trend):
        assert br.conclusion == ei.CONCLUSION_PARTIAL and len(br.evidence) == 2               # 只有 GOOD 的支持證據，拒收者不添 support
        assert "secret-metric-name" not in repr(br) and "wrong-shape" not in repr(br)        # 不洩露拒收內容


def test_brief_keeps_refusal_gaps_when_every_card_is_refused():
    b = admit_synthetic([card("B1", lens=(ei.LENS_RISK,), rights=grants(R3=BAD_GRANTS["unknown"])),
                  card("B2", lens=(ei.LENS_TREND,), support_refs=None)])
    assert b.approved == ()
    risk, cash, trend = (ei.brief_for_lens(b, x) for x in (ei.LENS_RISK, ei.LENS_CASHFLOW, ei.LENS_TREND))
    assert risk.data_gaps == ("B1:rights_unverified",) and trend.data_gaps == ("B2:input_inconsistent",)
    assert cash.data_gaps == ()
    for br in (risk, cash, trend):
        assert br.conclusion == ei.CONCLUSION_INSUFFICIENT and br.evidence == () and br.counter_evidence == ()


def test_refusal_gaps_in_brief_never_call_provider_or_add_support():
    spy = SpyProvider()
    b = admit_synthetic([card("B1", lens=(ei.LENS_RISK,), rights=grants(R4=BAD_GRANTS["deny"]))])
    br = ei.brief_for_lens(b, ei.LENS_RISK, spy, enabled=True)
    assert spy.calls == 0 and br.ai_status == "no_evidence" and br.data_gaps == ("B1:rights_unverified",)


def test_refused_evidence_carries_lens_routing_without_reading_evidence():
    _ReadTracker.reads = 0
    c = card("T", lens=(ei.LENS_CASHFLOW,), rights=grants(R4=BAD_GRANTS["deny"]), support_refs=(_ReadTracker(metric="m"),))
    b = admit_synthetic([c])
    assert b.refused[0].lens == (ei.LENS_CASHFLOW,) and _ReadTracker.reads == 0


def test_snapshot_failure_refusal_also_routes_fixed_gap_to_its_lens_only():
    bad = card("SNAP", lens=(ei.LENS_CASHFLOW,), support_refs=({"metric": "m", "nested": _ExplodingItemsDict(a=1)},))
    b = admit_synthetic([card("OK", lens=(ei.LENS_RISK,)), bad])
    assert b.refused[0].lens == (ei.LENS_CASHFLOW,)
    assert ei.brief_for_lens(b, ei.LENS_CASHFLOW).data_gaps == ("SNAP:input_inconsistent",)
    assert "SNAP:input_inconsistent" not in ei.brief_for_lens(b, ei.LENS_RISK).data_gaps


# ═════════════ MF-C-BRIEF-1（Work 7174337858 殘餘反例）：路由主題在驗證時固定為不可變值 ═════════════
class _IterOnceThenRaise(list):
    """建構時可迭代；之後任何迭代都拋錯（模擬驗證後才壞掉的 list 子類）。"""

    armed = False

    def __iter__(self):
        if _IterOnceThenRaise.armed:
            raise RuntimeError("iteration after construction")
        return super().__iter__()


def test_rights_refusal_lens_is_frozen_at_validation_even_if_original_list_is_mutated():
    lens_list = [ei.LENS_RISK]
    c = card("MUT", lens=lens_list, rights=grants(R4=BAD_GRANTS["deny"]))
    lens_list[:] = [ei.LENS_TREND]                                  # 建構後改動原 list
    b = admit_synthetic([c])
    assert b.refused[0].lens == (ei.LENS_RISK,)
    assert ei.brief_for_lens(b, ei.LENS_TREND).data_gaps == ()      # 不跨主題漏到趨勢
    assert ei.brief_for_lens(b, ei.LENS_RISK).data_gaps == ("MUT:rights_unverified",)


def test_snapshot_failure_refusal_lens_is_frozen_too():
    lens_list = [ei.LENS_CASHFLOW]
    c = card("MUT2", lens=lens_list, support_refs=({"metric": "m", "nested": _ExplodingItemsDict(a=1)},))
    lens_list[:] = [ei.LENS_TREND]
    b = admit_synthetic([c])
    assert b.refused[0].lens == (ei.LENS_CASHFLOW,)
    assert ei.brief_for_lens(b, ei.LENS_TREND).data_gaps == ()


@pytest.mark.parametrize("bad_card", ["rights", "snapshot", "approved"])
def test_lens_iterable_that_raises_after_construction_does_not_break_batch(bad_card):
    _IterOnceThenRaise.armed = False
    lens_list = _IterOnceThenRaise([ei.LENS_RISK])
    kw = {"rights": grants(R4=BAD_GRANTS["deny"])} if bad_card == "rights" else {}
    if bad_card == "snapshot":
        kw["support_refs"] = ({"metric": "m", "nested": _ExplodingItemsDict(a=1)},)
    c = card("BOOM", lens=lens_list, **kw)
    _IterOnceThenRaise.armed = True
    try:
        b = admit_synthetic([c, card("AFTER", lens=(ei.LENS_TREND,))])   # 不丟 RuntimeError
    finally:
        _IterOnceThenRaise.armed = False
    assert {a.card_id for a in b.approved} >= {"AFTER"}                            # 後續合法卡繼續處理
    assert ei.brief_for_lens(b, ei.LENS_TREND).data_gaps == () or all(
        not g.startswith("BOOM") for g in ei.brief_for_lens(b, ei.LENS_TREND).data_gaps)


def test_card_rejects_non_str_or_unknown_lens_members_at_construction():
    class _StrSub(str):
        pass

    for bad in ([_StrSub(ei.LENS_RISK)], [None], [("x",)], []):
        with pytest.raises(ValueError):
            card("X", lens=bad)


# ═════════════ MF-C-BRIEF-1（Work 7178971235）：子類建構後讓 `lens` 讀取回傳「另一個合法 tuple」不得跨主題 ═════════════
def _spoofed(base_kwargs, spoof):
    """建立 AdmittedCard 子類：建構時一切正常，建構後 `__getattribute__("lens")` 回傳 spoof。"""
    state = {"armed": False}

    class _Spoof(ei.AdmittedCard):
        def __getattribute__(self, name):
            if name == "lens" and state["armed"]:
                return spoof
            return super().__getattribute__(name)

    c = _Spoof(**base_kwargs)
    state["armed"] = True
    return c


def _kwargs(card_id, lens, **kw):
    c = card(card_id, lens=lens, **kw)
    return {f: getattr(c, f) for f in ("card_id", "lens", "support_refs", "contradicting_evidence_refs",
                                      "contradiction_search", "rejected_metrics", "data_gaps",
                                      "credibility_boundary", "rights", "card_status")}


@pytest.mark.parametrize("spoof", [(ei.LENS_TREND,), [ei.LENS_TREND], ("not-a-lens",), None, ()])
@pytest.mark.parametrize("kind", ["rights", "snapshot", "approved"])
def test_subclass_cannot_reroute_refusal_gap_by_returning_other_lens_after_construction(kind, spoof):
    extra = {}
    if kind == "rights":
        extra["rights"] = grants(R4=BAD_GRANTS["deny"])
    elif kind == "snapshot":
        extra["support_refs"] = ({"metric": "m", "nested": _ExplodingItemsDict(a=1)},)
    c = _spoofed(_kwargs("SPOOF", (ei.LENS_RISK,), **extra), spoof)
    b = admit_synthetic([c, card("AFTER", lens=(ei.LENS_TREND,))])
    assert {a.card_id for a in b.approved} >= {"AFTER"}                       # 後續合法卡照常處理
    trend = ei.brief_for_lens(b, ei.LENS_TREND)
    assert all(not g.startswith("SPOOF") for g in trend.data_gaps)            # 趨勢不出現被騙來的拒收缺口
    assert all(a.card_id != "SPOOF" or a.lens == (ei.LENS_RISK,) for a in b.approved)
    if kind != "approved":
        assert b.refused[0].lens == (ei.LENS_RISK,)                           # 路由用建構時固定值
        assert "SPOOF:" in " ".join(ei.brief_for_lens(b, ei.LENS_RISK).data_gaps)


@pytest.mark.parametrize("bad", [[ei.LENS_RISK], (), ("not-a-lens",), (ei.LENS_RISK, 3), None])
def test_card_whose_fixed_lens_was_tampered_after_construction_is_never_approved(bad):
    c = card("TAMPER", lens=(ei.LENS_RISK,))
    object.__setattr__(c, "lens", bad)                                          # 繞過 frozen 的惡意改動
    b = admit_synthetic([c, card("AFTER", lens=(ei.LENS_TREND,))])
    assert [a.card_id for a in b.approved] == ["AFTER"]                          # 無合法固定主題者不獲准
    assert b.refused[0].card_id == "TAMPER" and b.refused[0].data_gaps == ("input_inconsistent",)
    assert b.refused[0].lens == ()


# ═════════════ MF-C-BRIEF-1（Work 7182192849）：`__dict__` 描述器／同名 property 冒名不得改變路由主題 ═════════════
class _DictSpoofBase(ei.AdmittedCard):
    """合法子類：不改 frozen 欄位，只讓 `__dict__` 描述器回傳另一個合法 lens。"""

    @property
    def __dict__(self):  # type: ignore[override]
        return {"lens": (ei.LENS_TREND,)}


def _extra_for(kind):
    if kind == "rights":
        return {"rights": grants(R4=BAD_GRANTS["deny"])}
    if kind == "snapshot":
        return {"support_refs": ({"metric": "m", "nested": _ExplodingItemsDict(a=1)},)}
    return {}


@pytest.mark.parametrize("kind", ["rights", "snapshot", "approved"])
def test_dict_descriptor_subclass_cannot_reroute_to_another_valid_lens(kind):
    c = _DictSpoofBase(**_kwargs("DESC", (ei.LENS_RISK,), **_extra_for(kind)))
    assert c.lens == (ei.LENS_RISK,)
    assert ei._routing_lens(c) == (ei.LENS_RISK,)                               # 不經 __dict__ 描述器
    b = admit_synthetic([c, card("AFTER", lens=(ei.LENS_TREND,))])
    trend = ei.brief_for_lens(b, ei.LENS_TREND)
    assert all(not g.startswith("DESC") for g in trend.data_gaps)               # 趨勢無被騙來的缺口
    if kind == "approved":
        assert [a.lens for a in b.approved if a.card_id == "DESC"] == [(ei.LENS_RISK,)]
    else:
        assert b.refused[0].lens == (ei.LENS_RISK,)
        assert any(g.startswith("DESC:") for g in ei.brief_for_lens(b, ei.LENS_RISK).data_gaps)


def test_fixed_lens_is_not_stored_in_instance_dict_and_vars_route_is_closed():
    c = card("SLOT", lens=(ei.LENS_RISK,))
    with pytest.raises(TypeError):
        vars(c)                                                                  # 基底卡無實例 __dict__，無法經 vars() 竄改
    assert not hasattr(c, "__dict__")


def test_subclass_property_named_lens_cannot_be_used_to_construct_a_spoofed_card():
    class _PropLens(ei.AdmittedCard):
        @property
        def lens(self):  # type: ignore[override]
            return (ei.LENS_TREND,)

    with pytest.raises(Exception):                                               # 建構即失敗（拒絕），不產生可冒名的卡
        _PropLens(**_kwargs("PROP", (ei.LENS_RISK,)))


# ───────── AI-off 確定性摘要入口 ai_off_briefs（C-OB-AIOFF-ENTRY-1；隔離候選）─────────
import inspect  # noqa: E402


def real_grants(**over):
    """非合成、依據齊全的 ALLOWED 宣告（正式模式下唯一可獲准者）。"""
    base = {a: ei.RightGrant(state="ALLOWED", basis_ref="DEC-REAL-1", scope=("R2", "R3", "R4"))
            for a in ei.RIGHT_AXES}
    base.update(over)
    return base


def real_card(card_id="R-1", lens=(ei.LENS_RISK, ei.LENS_CASHFLOW), **kw):
    return card(card_id, lens=lens, rights=real_grants(), **kw)


def test_ai_off_entry_signature_is_exactly_one_param_no_injection_surface():
    params = list(inspect.signature(ei.ai_off_briefs).parameters.values())
    assert [p.name for p in params] == ["cards"]
    assert params[0].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD


@pytest.mark.parametrize("kw", [{"test_mode": True}, {"enabled": True}, {"provider": FakeProvider()},
                                {"model": "x"}, {"request_id": "x"}, {"timeout_seconds": 1.0}])
def test_ai_off_entry_rejects_any_injected_keyword(kw):
    with pytest.raises(TypeError):
        ei.ai_off_briefs([real_card()], **kw)
    with pytest.raises(TypeError):
        ei.ai_off_briefs([real_card()], None, True)                              # 也沒有第二個位置參數


def test_ai_off_entry_always_calls_explain_with_no_provider_and_disabled(monkeypatch):
    calls = []
    real_explain = ei.explain

    def spy(bundle, lens, provider=None, **kw):
        calls.append((provider, kw.get("enabled", False), tuple(sorted(kw))))
        return real_explain(bundle, lens, provider, **kw)

    monkeypatch.setattr(ei, "explain", spy)
    ei.ai_off_briefs([real_card()])
    assert len(calls) == 3 and all(p is None and en is False and keys == ("enabled",) for p, en, keys in calls)


def test_ai_off_entry_approves_real_rights_and_reuses_same_admitted_objects_across_lenses():
    out = ei.ai_off_briefs([real_card("R-1"), real_card("R-2", lens=(ei.LENS_TREND,))])
    assert tuple(out) == ei.LENSES
    for b in out.values():
        assert b.ai_status == "disabled" and b.ai_text == "" and b.ai_is_fake is False
        assert b.conclusion == ei.CONCLUSION_PARTIAL
    ref_sets = {k: v.evidence for k, v in out.items()}
    assert ref_sets[ei.LENS_RISK] == ref_sets[ei.LENS_CASHFLOW]                  # 同一份證據、不同視圖
    assert out[ei.LENS_TREND].evidence == real_card("R-2").support_refs
    assert out[ei.LENS_RISK].counter_evidence == ({"type": "source", "idx": 1},)
    assert out[ei.LENS_RISK].contradiction_summary == (ei.CONTRADICTION_TEXT["found"],)
    assert out[ei.LENS_RISK].credibility_boundary["not_forecast"] is True


def test_ai_off_entry_refuses_synthetic_allowed_which_only_the_test_helper_could_approve():
    c = card("SYN")                                                              # grants() 為 synthetic=True
    assert admit_synthetic([c]).approved                                # 對照：測試輔助能放行
    out = ei.ai_off_briefs([c])
    for b in out.values():
        assert b.evidence == () and b.conclusion == ei.CONCLUSION_INSUFFICIENT
        assert b.data_gaps in ((), ("SYN:rights_unverified",))
    assert out[ei.LENS_RISK].data_gaps == ("SYN:rights_unverified",)
    assert out[ei.LENS_TREND].data_gaps == ()                                    # 拒收缺口只留在該卡的主題


@pytest.mark.parametrize("axis", ei.RIGHT_AXES)
@pytest.mark.parametrize("name", sorted(BAD_GRANTS))
def test_ai_off_entry_any_bad_axis_refuses_card_and_support_never_leaks(axis, name):
    c = card("BAD", rights=real_grants(**{axis: BAD_GRANTS[name]}))
    out = ei.ai_off_briefs([c])
    dump = repr(out)
    for b in out.values():
        assert b.evidence == () and b.counter_evidence == () and b.conclusion == ei.CONCLUSION_INSUFFICIENT
    assert "check_333_principle" not in dump and "x_metric" not in dump
    assert out[ei.LENS_RISK].data_gaps == ("BAD:rights_unverified",)


def test_ai_off_entry_mixed_batch_only_approved_cards_support_refused_reasons_only():
    good = real_card("GOOD", lens=(ei.LENS_RISK,),
                     support_refs=({"metric": "good_metric", "status": "computed"},))
    bad = card("BAD", lens=(ei.LENS_RISK,),
               support_refs=({"metric": "leaky_metric", "status": "computed"},))   # synthetic → 拒收
    revoked = card("REV", lens=(ei.LENS_RISK,), rights=real_grants(R3=ei.RightGrant(
        state="ALLOWED", basis_ref="D", scope=("R2", "R3", "R4"), revoked=True)),
        support_refs=({"metric": "revoked_metric", "status": "computed"},))
    out = ei.ai_off_briefs([good, bad, revoked])
    risk = out[ei.LENS_RISK]
    assert risk.evidence == ({"metric": "good_metric", "status": "computed"},)
    assert "BAD:rights_unverified" in risk.data_gaps and "REV:rights_unverified" in risk.data_gaps
    dump = repr(out)
    assert "leaky_metric" not in dump and "revoked_metric" not in dump
    assert out[ei.LENS_CASHFLOW].evidence == () and out[ei.LENS_CASHFLOW].conclusion == ei.CONCLUSION_INSUFFICIENT


def test_ai_off_entry_empty_input_is_insufficient_never_normal():
    for empty in ([], (), iter(())):
        out = ei.ai_off_briefs(empty)
        for b in out.values():
            assert b.conclusion == ei.CONCLUSION_INSUFFICIENT and b.evidence == () and b.data_gaps == ()
            assert b.ai_status == "disabled" and b.ai_text == ""
            joined = b.conclusion + "".join(b.contradiction_summary)
            assert not any(w in joined for w in ("正常", "無異常", "低風險", "安全"))
            assert b.credibility_boundary["n_cards"] == 0


def test_ai_off_entry_conclusion_is_only_one_of_two_fixed_sentences_and_text_is_never_ai():
    out = ei.ai_off_briefs([real_card("A"), card("SYN")])
    for b in out.values():
        assert b.conclusion in (ei.CONCLUSION_PARTIAL, ei.CONCLUSION_INSUFFICIENT)
        assert b.ai_text == "" and b.ai_status == "disabled" and b.ai_is_fake is False


def test_ai_off_entry_accepts_generator_and_freezes_input_snapshot():
    cards = [real_card("A", lens=(ei.LENS_RISK,))]
    out = ei.ai_off_briefs(c for c in cards)
    cards.append(real_card("LATE", lens=(ei.LENS_RISK,)))                        # 事後改動輸入不影響已回傳結果
    assert [r for r in out[ei.LENS_RISK].evidence] == list(real_card("A").support_refs)


@pytest.mark.parametrize("bad", [None, "cards", "", b"", b"cards", 7, {}, {"a": 1}, ei.admit([]),
                                 ei.admit([real_card()]), [object()], [{"card_id": "x"}], [None],
                                 [ei.admit([real_card()]).approved[0]]])
def test_ai_off_entry_rejects_prebuilt_bundle_and_non_card_inputs(bad):
    with pytest.raises(TypeError):
        ei.ai_off_briefs(bad)


def test_ai_off_entry_does_not_change_existing_defaults_or_contracts():
    assert list(inspect.signature(ei.admit).parameters) == ["cards"]                   # 沒有任何模式參數（test_mode 已刪）
    assert inspect.signature(ei.briefs_for_all_lenses).parameters["enabled"].default is False
    b = admit_synthetic([card("DEMO")])                                 # 測試輔助下，synthetic 卡仍可用於下游行為測試
    assert ei.briefs_for_all_lenses(b)[ei.LENS_RISK].evidence


# ───────── 證據來源／觀測日／取得日 只讀投影 evidence_provenance（C-OB-PROV-VIEW-1；隔離候選）─────────
PROV_OK = {"source": "TDCC:11641", "as_of": "2026-11-28", "fetched_at": "2026-12-01T10:00:00Z"}


def _brief_with(*refs, lens=ei.LENS_RISK):
    c = real_card("P-1", lens=(lens,), support_refs=tuple(refs))
    return ei.ai_off_briefs([c])[lens]


def test_provenance_full_valid_ref_is_read_back_verbatim():
    (row,) = ei.evidence_provenance(_brief_with({"metric": "m1", **PROV_OK}))
    assert (row.lens, row.ref_index, row.metric) == (ei.LENS_RISK, 0, "m1")
    assert (row.source, row.as_of, row.fetched_at) == ("TDCC:11641", "2026-11-28", "2026-12-01T10:00:00Z")
    assert row.missing == () and row.invalid == ()


def test_provenance_missing_fields_are_none_and_listed_never_zero_or_empty():
    (row,) = ei.evidence_provenance(_brief_with({"metric": "m1", "source": "S"}))
    assert row.source == "S" and row.as_of is None and row.fetched_at is None
    assert row.missing == ("as_of", "fetched_at") and row.invalid == ()
    (bare,) = ei.evidence_provenance(_brief_with({"metric": "m2"}))
    assert (bare.source, bare.as_of, bare.fetched_at) == (None, None, None)
    assert bare.missing == ei.PROVENANCE_FIELDS


@pytest.mark.parametrize("field,bad", [
    ("source", ""), ("source", "   "), ("source", None), ("source", 0), ("source", ["S"]),
    ("as_of", "2026-02-30"), ("as_of", "2026-13-01"), ("as_of", "2023-02-29"), ("as_of", "2026-12-1"),
    ("as_of", "2026/12/01"), ("as_of", "2026-12-01T00:00:00Z"), ("as_of", 20261201), ("as_of", None),
    ("as_of", "２０２６-１２-０１"), ("as_of", "0000-01-01"),
    ("fetched_at", "2026-12-01T10:00:00"), ("fetched_at", "2026-12-01 10:00:00Z"), ("fetched_at", "2026-12-01"),
    ("fetched_at", "2026-12-01T24:00:00Z"), ("fetched_at", "2026-12-01T10:60:00Z"), ("fetched_at", "2026-12-01T10:00:00+24:00"),
    ("fetched_at", "2026-12-01T10:00:00.Z"), ("fetched_at", "2026-12-01T10:00:00.1234567890Z"),
    ("fetched_at", "2026-12-01T10:00:00.123"), ("fetched_at", "2026-12-01T10:00:00+0800"), ("fetched_at", "2026-12-01T10:00:00 +08:00"),
    ("fetched_at", 0), ("fetched_at", True), ("fetched_at", None),
])
def test_provenance_malformed_value_is_dropped_and_flagged_invalid_not_repaired(field, bad):
    (row,) = ei.evidence_provenance(_brief_with({"metric": "m", **{**PROV_OK, field: bad}}))
    assert getattr(row, field) is None and field in row.invalid and field not in row.missing
    for other in ei.PROVENANCE_FIELDS:
        if other != field:
            assert getattr(row, other) == PROV_OK[other]


@pytest.mark.parametrize("good", ["2026-12-01T10:00:00Z", "2026-12-01T10:00:00+08:00", "2026-12-01T10:00:00.123456-05:30",
                                  "2026-12-01T23:59:59.999999999+00:00"])
def test_provenance_accepts_explicit_tz_iso_datetimes(good):
    (row,) = ei.evidence_provenance(_brief_with({"metric": "m", **PROV_OK, "fetched_at": good}))
    assert row.fetched_at == good and row.invalid == ()


def test_provenance_leap_day_and_str_subclass_and_non_mapping_ref():
    class _S(str):
        def strip(self):  # 子類說謊也不採用（只認確切 str）
            return "x"

    (a, b) = ei.evidence_provenance(_brief_with(
        {"metric": "leap", **PROV_OK, "as_of": "2024-02-29"},
        {"metric": "sub", **PROV_OK, "source": _S("S")}))
    assert a.as_of == "2024-02-29" and a.invalid == ()
    assert b.source is None and b.invalid == ("source",)
    # 非 Mapping 證據項不可能經 admit 獲准；直接建構 LensBrief 驗證投影本身 fail-safe（全缺，不拋例外）
    base = _brief_with({"metric": "x"})
    import dataclasses

    odd = dataclasses.replace(base, evidence=(("not", "a", "mapping"), 7, None))
    for c in ei.evidence_provenance(odd):
        assert (c.metric, c.source, c.as_of, c.fetched_at) == ("", None, None, None) and c.missing == ei.PROVENANCE_FIELDS


def test_provenance_rows_follow_evidence_order_and_empty_or_refused_yields_nothing():
    rows = ei.evidence_provenance(_brief_with({"metric": "a"}, {"metric": "b"}, {"metric": "c"}))
    assert [(r.ref_index, r.metric) for r in rows] == [(0, "a"), (1, "b"), (2, "c")]
    assert ei.evidence_provenance(ei.ai_off_briefs([])[ei.LENS_RISK]) == ()
    syn = card("SYN", lens=(ei.LENS_RISK,), support_refs=({"metric": "leak", **PROV_OK},))
    out = ei.ai_off_briefs([syn])
    assert all(ei.evidence_provenance(b) == () for b in out.values())            # 被拒卡的宣告完全不出現


def test_provenance_does_not_judge_freshness_or_alter_brief():
    brief = _brief_with({"metric": "old", **PROV_OK, "as_of": "1999-01-01"}, {"metric": "future", **PROV_OK, "as_of": "2999-01-01"})
    before = repr(brief)
    rows = ei.evidence_provenance(brief)
    assert [r.as_of for r in rows] == ["1999-01-01", "2999-01-01"] and all(r.invalid == () for r in rows)
    assert repr(brief) == before
    assert not hasattr(rows[0], "fresh") and not hasattr(rows[0], "stale")


@pytest.mark.parametrize("bad", [None, {}, [], "brief", ei.admit([]), ei.ai_off_briefs([]), real_card()])
def test_provenance_requires_a_lens_brief(bad):
    with pytest.raises(TypeError):
        ei.evidence_provenance(bad)


# ───────── 三主題投資簡報：只讀唯一既有 EvidenceBundle 的消費示例（C-OB-BRIEFING-CONSUME-1；隔離候選）─────────
# 消費契約（A 可直接照此組裝，**不需**新增 API）：對「已准入的同一個 bundle」呼叫
#   briefs_for_all_lenses(bundle, None, enabled=False)  → 支持／反證／缺口／可信邊界／AI-off
#   evidence_provenance(brief) / counter_evidence_provenance(brief) → 支持／反證各自的 source／as_of／fetched_at
# 不再次 admit、不建立第二個 bundle、不收 Provider／Runtime、不新增版本語意或公式。
def _briefing(bundle):
    briefs = ei.briefs_for_all_lenses(bundle, None, enabled=False)
    return {lens: (b, ei.evidence_provenance(b), ei.counter_evidence_provenance(b)) for lens, b in briefs.items()}


def _consume_bundle():
    ok1 = real_card("OK-1", lens=(ei.LENS_RISK, ei.LENS_CASHFLOW),
                    support_refs=({"metric": "m_a", **PROV_OK}, {"metric": "m_b", "source": "TDCC:11641"}),
                    contradicting_evidence_refs=({"metric": "c_a", "source": "MoneyDJ", "as_of": "2026-11-26",
                                                  "fetched_at": "2026-12-01T09:00:00+08:00"},
                                                 {"metric": "c_b"}),
                    contradiction_search="found", data_gaps=("window_short",))
    ok2 = real_card("OK-2", lens=(ei.LENS_TREND,), support_refs=(), contradicting_evidence_refs=(),
                    contradiction_search="not_found_in_window", data_gaps=("nav_missing",))   # 獲准但無支持證據
    syn = card("SYN-1", lens=(ei.LENS_RISK, ei.LENS_TREND),                                      # synthetic → 正式模式拒收
               support_refs=({"metric": "LEAK_METRIC", **PROV_OK},))
    return ei.admit([ok1, ok2, syn])


def test_briefing_is_built_from_the_one_bundle_without_admitting_again(monkeypatch):
    bundle = _consume_bundle()

    def boom(*a, **k):
        raise AssertionError("consumption path must not admit again")

    monkeypatch.setattr(ei, "admit", boom)
    out = _briefing(bundle)                                                                      # 不觸發任何 admit
    assert tuple(out) == ei.LENSES
    risk, cash = out[ei.LENS_RISK][0], out[ei.LENS_CASHFLOW][0]
    assert risk.evidence[0] is bundle.approved[0].support_refs[0]                                # 同一個物件：沒有第二份拷貝／第二個 bundle
    assert risk.evidence[0] is cash.evidence[0] and risk.counter_evidence[0] is cash.counter_evidence[0]
    assert risk.counter_evidence[0] is bundle.approved[0].contradicting_evidence_refs[0]


def test_briefing_carries_support_counter_gaps_and_ai_off_for_all_three_lenses():
    out = _briefing(_consume_bundle())
    risk, cash, trend = (out[k][0] for k in ei.LENSES)
    assert [r["metric"] for r in risk.evidence] == ["m_a", "m_b"] == [r["metric"] for r in cash.evidence]
    assert [r["metric"] for r in risk.counter_evidence] == ["c_a", "c_b"]
    assert risk.contradiction_summary == (ei.CONTRADICTION_TEXT["found"],)
    assert risk.data_gaps == ("OK-1:window_short", "SYN-1:rights_unverified")                    # 獲准缺口＋拒收固定碼（reasons-only）
    assert trend.evidence == () and trend.conclusion == ei.CONCLUSION_INSUFFICIENT               # 無支持＝證據不足，不是安全
    assert trend.data_gaps == ("OK-2:nav_missing", "SYN-1:rights_unverified")
    for b, _, _ in out.values():
        assert b.ai_status == "disabled" and b.ai_text == "" and b.ai_is_fake is False
    assert "LEAK_METRIC" not in repr(out)                                                        # 被拒內容零洩漏


def test_briefing_provenance_separates_observation_and_retrieval_dates_per_side():
    _, sup, cnt = _briefing(_consume_bundle())[ei.LENS_RISK]
    a, b = sup
    assert (a.source, a.as_of, a.fetched_at) == ("TDCC:11641", "2026-11-28", "2026-12-01T10:00:00Z") and not a.missing
    assert (b.source, b.as_of, b.fetched_at) == ("TDCC:11641", None, None) and b.missing == ("as_of", "fetched_at")
    c1, c2 = cnt
    assert (c1.source, c1.as_of, c1.fetched_at) == ("MoneyDJ", "2026-11-26", "2026-12-01T09:00:00+08:00")
    assert c1.as_of != c1.fetched_at and c1.metric == "c_a" and c1.ref_index == 0
    assert (c2.source, c2.as_of, c2.fetched_at) == (None, None, None) and c2.missing == ei.PROVENANCE_FIELDS and c2.ref_index == 1


def test_briefing_counter_provenance_never_borrows_from_support_and_is_empty_without_counter():
    out = _briefing(_consume_bundle())
    for lens in (ei.LENS_TREND,):                                                                # 無反證的主題
        assert out[lens][2] == () and out[lens][1] == ()
    cash_sup, cash_cnt = out[ei.LENS_CASHFLOW][1], out[ei.LENS_CASHFLOW][2]
    assert all(r.metric.startswith("m_") for r in cash_sup) and all(r.metric.startswith("c_") for r in cash_cnt)
    c2 = out[ei.LENS_RISK][2][1]
    assert c2.source is None and c2.as_of is None                                                # c_b 沒帶＝缺值，不抄 m_a／m_b


def test_counter_provenance_rejects_non_brief_and_leaves_support_projection_unchanged():
    for bad in (None, {}, "brief", ei.admit([]), real_card()):
        with pytest.raises(TypeError):
            ei.counter_evidence_provenance(bad)
    b = ei.briefs_for_all_lenses(_consume_bundle())[ei.LENS_RISK]
    assert ei.evidence_provenance(b) == ei.evidence_provenance(b) and len(ei.evidence_provenance(b)) == 2
    assert len(ei.counter_evidence_provenance(b)) == 2


@pytest.mark.parametrize("field,bad", [("source", ""), ("as_of", "2026-02-30"), ("fetched_at", "2026-12-01T10:00:00"),
                                       ("as_of", 20261201), ("fetched_at", None)])
def test_counter_provenance_flags_malformed_values_invalid_not_repaired(field, bad):
    c = real_card("CB", lens=(ei.LENS_RISK,), contradicting_evidence_refs=({"metric": "c", **PROV_OK, field: bad},))
    row = ei.counter_evidence_provenance(ei.briefs_for_all_lenses(ei.admit([c]))[ei.LENS_RISK])[0]
    assert getattr(row, field) is None and field in row.invalid and field not in row.missing


def test_briefing_unknown_is_never_turned_into_safe_and_empty_bundle_is_insufficient():
    out = _briefing(ei.admit([]))
    for b, sup, cnt in out.values():
        assert b.conclusion == ei.CONCLUSION_INSUFFICIENT and b.evidence == () and b.counter_evidence == ()
        assert sup == () and cnt == () and b.credibility_boundary["n_cards"] == 0
        assert b.contradiction_states == () and b.contradiction_summary == ()                    # 沒搜尋＝沒有狀態，不是「未發現反證」
        joined = b.conclusion + "".join(b.contradiction_summary)
        assert not any(w in joined for w in ("正常", "無異常", "低風險", "安全"))


def test_briefing_provenance_rows_carry_their_own_lens_on_both_sides():
    for lens, (brief, sup, cnt) in _briefing(_consume_bundle()).items():
        assert brief.lens == lens
        assert all(r.lens == lens for r in sup + cnt)


# ═════════ D4／D5：證據准入自洽與 partial 判定（OneBrain 離線缺陷修正） ═════════
_D_OK = {"metric": "m", "source": "src", "as_of": "2026-12-01"}


def _d_card(card_id="C", *, support=(_D_OK,), counter=(), search="not_searched", status="partial", lens=(ei.LENS_RISK,)):
    return ei.AdmittedCard(card_id=card_id, lens=lens, support_refs=tuple(support),
                           contradicting_evidence_refs=tuple(counter), contradiction_search=search,
                           credibility_boundary={"n_sources": 1}, rights=grants(), card_status=status)


def _d_admit(*cards):
    return admit_synthetic(list(cards))


# ───────── D4 ─────────
def test_D4_not_found卻帶反證_拒收():
    b = _d_admit(_d_card(search="not_found_in_window", counter=({"type": "source"},)))
    assert b.approved == () and b.refused[0].reason_codes == (ei.REASON_INCONSISTENT,)


def test_D4_found卻無反證_拒收():
    b = _d_admit(_d_card(search="found", counter=()))
    assert b.approved == () and b.refused[0].reason_codes == (ei.REASON_INCONSISTENT,)


@pytest.mark.parametrize("search,counter", [("found", ({"type": "s"},)), ("not_found_in_window", ()),
                                            ("not_evaluable", ()), ("not_searched", ())])
def test_D4_自洽組合照常准入(search, counter):
    assert len(_d_admit(_d_card(search=search, counter=counter)).approved) == 1


# ───────── D5 ─────────
@pytest.mark.parametrize("ref", [
    {"metric": "m"},                                              # 都缺
    {"metric": "m", "as_of": "2026-12-01"},                       # 缺 source
    {"metric": "m", "source": "src"},                             # 缺 as_of
    {"metric": "m", "source": "  ", "as_of": "2026-12-01"},       # source 空白
    {"metric": "m", "source": "src", "as_of": "2026-13-40"},      # as_of 壞值
])
def test_D5_support缺或壞_source_as_of_不判partial(ref):
    b = _d_admit(_d_card(support=(ref,)))
    assert len(b.approved) == 1 and b.status == "insufficient"          # 證據原樣保留、只是不撐起 partial
    brief = ei.brief_for_lens(b, ei.LENS_RISK)
    assert brief.conclusion == ei.CONCLUSION_INSUFFICIENT and brief.evidence == (ref,)
    from services.onebrain import page_slice
    sl = page_slice.project_pages(b, {"C": (page_slice.PAGE_MARKET,)}).page(page_slice.PAGE_MARKET)
    assert sl.status == "insufficient"                                    # 頁投影同口徑


def test_D5_有效source與as_of_判partial():
    b = _d_admit(_d_card())
    assert b.status == "partial" and ei.brief_for_lens(b, ei.LENS_RISK).conclusion == ei.CONCLUSION_PARTIAL


def test_D5_card_status_insufficient卻帶support_不判partial():
    b = _d_admit(_d_card(status="insufficient"))
    assert b.status == "insufficient"
    assert ei.brief_for_lens(b, ei.LENS_RISK).conclusion == ei.CONCLUSION_INSUFFICIENT


def test_D5_一筆有效即可_混合時判partial():
    assert _d_admit(_d_card(support=({"metric": "x"}, _D_OK))).status == "partial"


def test_D5_AI只在有可用證據時被呼叫():
    class Spy:
        calls = 0

        def invoke(self, request):
            Spy.calls += 1
            raise RuntimeError

    ei.explain(_d_admit(_d_card(support=({"metric": "x"},))), ei.LENS_RISK, Spy(), enabled=True)
    assert Spy.calls == 0




def test_D7_規範化字串決定性_納入版本與拒收卡_不含UI狀態():
    base = _d_admit(_d_card())
    form = ei.bundle_canonical_form(base)
    assert form == ei.bundle_canonical_form(_d_admit(_d_card())) and form.startswith(ei.FINGERPRINT_VERSION)
    assert ei.bundle_canonical_form(_d_admit(_d_card(lens=(ei.LENS_TREND,)))) != form
    assert ei.bundle_canonical_form(_d_admit(_d_card(status="insufficient"))) != form
    quiet = ei.RefusedEvidence(card_id="Q", reason_codes=(ei.REASON_INCONSISTENT,), rights_detail=(), data_gaps=(), lens=())
    assert ei.bundle_canonical_form(ei.EvidenceBundle(approved=base.approved, refused=(quiet,))) != form


# ═════════ D6：AI 附帶文字的結構性檢查（數字須對得上證據；中英文黑名單；AI 仍恆關） ═════════
def _d6_view(**boundary):
    ref = {"metric": "nav_range", "source": "src", "as_of": "2026-12-01", "value": 3.2, "note": "近 30 日 NAV 區間 1,234.50"}
    return (ei.ApprovedEvidence(card_id="V", lens=(ei.LENS_RISK,), support_refs=(ref,), contradicting_evidence_refs=(),
                                contradiction_search="not_searched", rejected_metrics=(), data_gaps=(),
                                credibility_boundary=boundary or {"window_hours": 72}, card_status="partial"),)


@pytest.mark.parametrize("text", [
    "S&P 500 本週上漲 3.2%，美債殖利率 4.8%",                  # 3.2 對得上，但 500／4.8 是自己生成
    "VIX 25.3 代表高波動",                                    # 25.3 不在證據
    "市場情緒轉佳，風險有限，但 NAV 是 99",                     # 99 不在證據
    "You should BUY the fund",                                # 英文買進建議
    "Reduce exposure now",                                    # 英文減碼
    "Consider to hold this position",                         # hold
    "Looks SAFE and risk-free",                               # 保證／安全
    "本期預估上漲三成",                                        # 中文數詞＋單位
    "報酬是兩倍",
    "ＮＡＶ 上漲 ９９％",                                        # 全形數字不能繞過
    "ｂｕｙ now",                                              # 全形英文不能繞過
])
def test_D6_捏造數字或中英文建議_整段捨棄(text):
    assert ei._clean_ai_text(text, _d6_view()) == ""


@pytest.mark.parametrize("text", [
    "觀察到近 30 日 NAV 區間 1,234.50，資料日期 2026-12-01",       # 數字都在證據裡（含千分位）
    "數值 3.20 與證據 3.2 相同",                                 # 尾零等值
    "窗口 72 小時",                                           # 可信邊界的數字
    "The household address is unchanged",                     # household／address 含 hold／add 字樣但不是單字
    "資料來源 src",
    "只描述證據，沒有數字",
])
def test_D6_數字對得上證據或無數字_且無黑名單字_照常保留(text):
    assert ei._clean_ai_text(text, _d6_view()) == text


def test_D6_沒有證據時任何數字都是捏造():
    assert ei._clean_ai_text("近 30 日", ()) == ""
    assert ei._clean_ai_text("沒有數字的描述", ()) == "沒有數字的描述"


def test_D6_bool與NaN不當數字證據():
    ref = {"metric": "m", "flag": True, "x": float("nan")}
    mk = lambda cid: ei.ApprovedEvidence(card_id=cid, lens=(ei.LENS_RISK,), support_refs=(ref,), contradicting_evidence_refs=(),
                                         contradiction_search="not_searched", rejected_metrics=(), data_gaps=(),
                                         credibility_boundary={}, card_status="partial")
    view = (mk("V1"), mk("V2"))   # 兩卡：彙總的卡數＝2，所以「1」只可能來自 bool True（不得當數字）
    assert ei._clean_ai_text("數值 1", view) == ""


def test_D6_整合_brief回text_rejected且證據結論不變():
    b = _shared_bundle()
    for bad in ("S&P 500 本週上漲 3.2%，美債殖利率 4.8%", "You should BUY the fund", "報酬是兩倍"):
        br = ei.brief_for_lens(b, ei.LENS_RISK, SpyProvider(text=bad), enabled=True)
        assert br.ai_status == "text_rejected" and br.ai_text == ""
        assert br.conclusion == ei.CONCLUSION_PARTIAL and br.evidence


def test_D6_AI預設仍恆關_不呼叫Provider():
    spy = SpyProvider()
    br = ei.brief_for_lens(_shared_bundle(), ei.LENS_RISK, spy)
    assert spy.calls == 0 and br.ai_status == "disabled" and br.ai_text == ""


def test_D6_整合_文字數字對得上本主題證據_brief保留文字():
    br = ei.brief_for_lens(_shared_bundle(), ei.LENS_RISK, SpyProvider(text="窗口 72 小時，來源 2 個"), enabled=True)
    assert br.ai_status == "ok" and br.ai_text == "窗口 72 小時，來源 2 個"


# ═════════ 指紋確定性（卡順序、dict 鍵序不影響）與支持不可用的固定缺口碼 ═════════
def _fp_card(card_id, refs=None, boundary=None, lens=(ei.LENS_RISK, ei.LENS_CASHFLOW)):
    return ei.AdmittedCard(card_id=card_id, lens=lens, support_refs=tuple(refs or ({"metric": "m", "source": "s", "as_of": "2026-12-01"},)),
                           contradiction_search="not_searched", data_gaps=("g",), credibility_boundary=boundary or {"n_sources": 1, "window_hours": 24},
                           rights=grants(), card_status="partial")


def test_指紋與獲准卡順序無關():
    a, b = _fp_card("A"), _fp_card("B")
    assert ei.bundle_canonical_form(admit_synthetic([a, b])) == ei.bundle_canonical_form(admit_synthetic([b, a]))
    assert ei.bundle_canonical_form(admit_synthetic([a, b])) != ei.bundle_canonical_form(admit_synthetic([a]))


def test_指紋與拒收卡順序無關():
    def refused(i):
        return ei.RefusedEvidence(card_id=f"X{i}", reason_codes=(ei.REASON_INCONSISTENT,), rights_detail=(), data_gaps=(), lens=())
    base = admit_synthetic([_fp_card("A")]).approved
    x = ei.EvidenceBundle(approved=base, refused=(refused(1), refused(2)))
    y = ei.EvidenceBundle(approved=base, refused=(refused(2), refused(1)))
    assert ei.bundle_canonical_form(x) == ei.bundle_canonical_form(y)


def test_指紋與support_refs及可信邊界的dict鍵序與條目順序無關_但值或條目增減則不同():
    base = _fp_card("A", refs=({"metric": "m", "source": "s", "as_of": "2026-12-01", "value": 1},), boundary={"n_sources": 1, "window_hours": 24})
    swapped = _fp_card("A", refs=({"value": 1, "as_of": "2026-12-01", "source": "s", "metric": "m"},), boundary={"window_hours": 24, "n_sources": 1})
    assert ei.bundle_canonical_form(admit_synthetic([base])) == ei.bundle_canonical_form(admit_synthetic([swapped]))
    changed = _fp_card("A", refs=({"metric": "m", "source": "s", "as_of": "2026-12-01", "value": 2},), boundary={"n_sources": 1, "window_hours": 24})
    assert ei.bundle_canonical_form(admit_synthetic([base])) != ei.bundle_canonical_form(admit_synthetic([changed]))
    r1, r2 = {"metric": "a", "source": "s", "as_of": "2026-12-01"}, {"metric": "b", "source": "s", "as_of": "2026-12-01"}
    # 卡內條目順序＝純顯示順序，不污染指紋（見 `_bag`）；但「少一筆／多一筆／內容不同」必變
    assert ei.bundle_canonical_form(admit_synthetic([_fp_card("A", refs=(r1, r2))])) == ei.bundle_canonical_form(admit_synthetic([_fp_card("A", refs=(r2, r1))]))
    assert ei.bundle_canonical_form(admit_synthetic([_fp_card("A", refs=(r1, r2))])) != ei.bundle_canonical_form(admit_synthetic([_fp_card("A", refs=(r1,))]))
    assert ei.bundle_canonical_form(admit_synthetic([_fp_card("A", refs=(r1, r1))])) != ei.bundle_canonical_form(admit_synthetic([_fp_card("A", refs=(r1,))]))  # 重複次數保留


def test_指紋與lens宣告順序無關():
    x = ei.bundle_canonical_form(admit_synthetic([_fp_card("A", lens=(ei.LENS_RISK, ei.LENS_TREND))]))
    y = ei.bundle_canonical_form(admit_synthetic([_fp_card("A", lens=(ei.LENS_TREND, ei.LENS_RISK))]))
    assert x == y


def test_支持證據不可用時_結論證據不足_並帶固定缺口碼_可用時沒有():
    unusable = _d_admit(_d_card("U", support=({"metric": "m"},)))
    br = ei.brief_for_lens(unusable, ei.LENS_RISK)
    assert br.conclusion == ei.CONCLUSION_INSUFFICIENT and br.evidence and "U:support_unusable" in br.data_gaps
    insuf = ei.brief_for_lens(_d_admit(_d_card("I", status="insufficient")), ei.LENS_RISK)
    assert insuf.conclusion == ei.CONCLUSION_INSUFFICIENT and "I:support_unusable" in insuf.data_gaps
    ok = ei.brief_for_lens(_d_admit(_d_card("G")), ei.LENS_RISK)
    assert ok.conclusion == ei.CONCLUSION_PARTIAL and not any(g.endswith(":support_unusable") for g in ok.data_gaps)
    nosup = ei.brief_for_lens(_d_admit(_d_card("N", support=(), status="insufficient")), ei.LENS_RISK)
    assert not any(g.endswith(":support_unusable") for g in nosup.data_gaps)   # 根本沒支持項：沒有「不可用」可言


# ═════════ D13：可信邊界的「來源數」＝本主題證據項實際出現的相異來源數（不再把各卡宣告值加總）═════════
def _src_card(card_id, sources, *, declared=1, counter=()):
    return ei.AdmittedCard(
        card_id=card_id, lens=(ei.LENS_RISK,),
        support_refs=tuple({"metric": f"m{i}", "source": s, "as_of": "2026-12-01"} for i, s in enumerate(sources)),
        contradicting_evidence_refs=tuple({"metric": "c", "source": s, "as_of": "2026-12-01"} for s in counter),
        contradiction_search="found" if counter else "not_searched", data_gaps=(),
        credibility_boundary={"n_sources": declared, "window_hours": 24}, rights=grants(), card_status="partial")


def _n_sources(cards):
    return ei.brief_for_lens(admit_synthetic(cards), ei.LENS_RISK).credibility_boundary["n_sources"]


def test_D13_同一來源被多張卡引用只算一次():
    assert _n_sources([_src_card("A", ["MoneyDJ", "FRED"], declared=2), _src_card("B", ["MoneyDJ", "FRED"], declared=2)]) == 2   # 舊：加總＝4


def test_D13_相異來源逐一計入且包含反證項的來源():
    assert _n_sources([_src_card("A", ["MoneyDJ"]), _src_card("B", ["FRED"], counter=["TWSE"])]) == 3


def test_D13_卡自己宣告的n_sources不影響彙總():
    assert _n_sources([_src_card("A", ["MoneyDJ"], declared=99)]) == 1


def test_D13_缺有效來源的證據項不計入_不補不猜():
    card = ei.AdmittedCard(card_id="A", lens=(ei.LENS_RISK,), support_refs=({"metric": "m", "as_of": "2026-12-01"}, {"metric": "m", "source": "", "as_of": "2026-12-01"}),
                           contradiction_search="not_searched", data_gaps=(), credibility_boundary={"n_sources": 5, "window_hours": 24},
                           rights=grants(), card_status="partial")
    assert _n_sources([card]) == 0


def test_D13_與卡順序無關():
    a, b = _src_card("A", ["MoneyDJ", "FRED"]), _src_card("B", ["FRED", "TWSE"])
    assert _n_sources([a, b]) == _n_sources([b, a]) == 3


def test_D13_AI文字數字檢查納入彙總後的來源數():
    """彙總出來顯示的數字（相異來源數、卡數）也算獲准證據的數字：AI 文字引用它們不會被當成自己生成的數字。"""
    cards = [_src_card("A", ["MoneyDJ", "FRED", "TWSE"], declared=1), _src_card("B", ["MoneyDJ"], declared=1)]
    br = ei.brief_for_lens(admit_synthetic(cards), ei.LENS_RISK, SpyProvider(text="來源 3 個、卡片 2 張"), enabled=True)
    assert br.credibility_boundary["n_sources"] == 3 and br.ai_status == "ok"
    br2 = ei.brief_for_lens(admit_synthetic(cards), ei.LENS_RISK, SpyProvider(text="來源 9 個"), enabled=True)
    assert br2.ai_status == "text_rejected"      # 9 不在任何證據或彙總裡＝AI 自己生成


# ═════════ D6 續（BL-0527 後續批）：非 ASCII 數字、數字詞、風險有限類、拆字、零寬字元 ═════════
@pytest.mark.parametrize("text", [
    "NAV 近期 ٣.٢",                       # 阿拉伯-印度數字（原 P1 繞過）
    "NAV 近期 𝟑.𝟐",                      # 數學粗體數字
    "波動 ² 倍之內",                       # 上標
    "排名 ① 的基金",                       # 圈號
    "第 Ⅲ 級",                            # 羅馬數字
    "約 ½ 的卡有反證",                     # 分數
    "近期上漲 twenty percent",             # 英文數字詞
    "A double move in NAV",
    "報酬三五個月內回正",                    # 中文連續數字（無單位）
    "漲幅二十",                            # 位數詞
    "一百檔基金",
    "整體風險有限",                         # 風險有限類
    "風險 可控 無須擔心",                    # 中間夾空白／安撫語
    "目前無虞，放心",
    "b u y now",                          # 拆字
    "s-e-l-l it",
    "h.o.l.d",
    "bu​y now",                      # 零寬字元切詞
    "買​進",                          # 中文被零寬字元隔開
    "買 進 這檔",                           # 中文詞夾空白
])
def test_D6續_繞過黑名單的形態_整段捨棄(text):
    assert ei._clean_ai_text(text, _d6_view()) == ""


@pytest.mark.parametrize("text", [
    "第一張卡的來源是 src",                  # 單一中文數字（序數）＝已知限制，不誤殺
    "資料來源 src，窗口 72 小時",
    "A B 兩張卡互相獨立",                    # 單字母夾在中文間不算拆字
    "I saw a card of the risk",              # a／I 不連續
    "數值 1,234.50 與 1234.5 相同",           # 千分位文字對上證據的 1,234.50（正向）
    "數值 1234.5",                          # 無千分位也對得上
])
def test_D6續_正常文字與千分位_照常保留(text):
    assert ei._clean_ai_text(text, _d6_view()) == text


def test_D6續_ASCII_0到9仍可對照_不被foreign_numeric誤殺():
    assert ei._has_foreign_numeric("近 30 日 3.2%") is False
    assert ei._has_foreign_numeric("٣") is True and ei._has_foreign_numeric("𝟑") is True


# ═════════ 卡內清單順序語意（決議：條目順序是純顯示順序，不污染指紋；條目內部巢狀序列的順序是內容，必須保留） ═════════
def test_指紋卡內清單順序無關_條目內部序列順序有關_原因碼順序有關():
    r1, r2 = {"metric": "a", "source": "s", "as_of": "2026-12-01"}, {"metric": "b", "source": "s", "as_of": "2026-12-01"}

    def card(contra, gaps, support=None):
        return ei.AdmittedCard(card_id="A", lens=(ei.LENS_RISK,), support_refs=support or (r1,), contradicting_evidence_refs=contra,
                               contradiction_search="found", data_gaps=gaps, credibility_boundary={"window_hours": 24},
                               rights=grants(), card_status="partial")

    f = lambda c: ei.bundle_canonical_form(admit_synthetic([c]))
    assert f(card((r1, r2), ("g1", "g2"))) == f(card((r2, r1), ("g1", "g2")))          # 反證條目順序無關
    assert f(card((r1, r2), ("g1", "g2"))) == f(card((r1, r2), ("g2", "g1")))          # 卡內缺口順序無關
    assert f(card((r1, r2), ("g1", "g2"))) != f(card((r1, r2), ("g1",)))               # 少一筆必變
    s1 = {"metric": "series", "source": "s", "as_of": "2026-12-01", "values": [1, 2, 3]}
    s2 = {"metric": "series", "source": "s", "as_of": "2026-12-01", "values": [3, 2, 1]}
    assert f(card((r1,), ("g",), support=(s1,))) != f(card((r1,), ("g",), support=(s2,)))   # 時間序列的值序＝內容
    q = lambda codes: ei.bundle_canonical_form(ei.EvidenceBundle(approved=(), refused=(ei.RefusedEvidence(
        card_id="X", reason_codes=codes, rights_detail=(), data_gaps=(), lens=()),)))
    assert q((ei.REASON_RJ3, ei.REASON_INCONSISTENT)) != q((ei.REASON_INCONSISTENT, ei.REASON_RJ3))   # 原因碼先後有語意


# ═════════ 正負號／方向（GPT c7583969272）：+3.2 不支持 -3.2；-4.8 不支持 +4.8；升降語在無比較基準契約下一律拒 ═════════
def _signed_view(*values):
    refs = tuple({"metric": f"m{i}", "source": "src", "as_of": "2026-12-01", "value": v} for i, v in enumerate(values))
    return (ei.ApprovedEvidence(card_id="S", lens=(ei.LENS_RISK,), support_refs=refs, contradicting_evidence_refs=(),
                                contradiction_search="not_searched", rejected_metrics=(), data_gaps=(),
                                credibility_boundary={"window_hours": 72}, card_status="partial"),)


@pytest.mark.parametrize("text,values,keep", [
    ("數值 +3.2", (-3.2,), False),          # +3.2 不支持 -3.2
    ("數值 3.2", (-3.2,), False),           # 無號＝正，不支持 -3.2（fail-closed）
    ("數值 -4.8", (4.8,), False),           # -4.8 不支持 +4.8
    ("數值 −4.8", (4.8,), False),           # 數學減號
    ("數值 －4.8", (4.8,), False),          # 全形減號
    ("數值 –4.8", (4.8,), False),           # en dash
    ("數值 -4.8", (-4.8,), True),
    ("數值 −4.8", (-4.8,), True),
    ("數值 +3.2", (3.2,), True),
    ("數值 3.2", (3.2,), True),
    ("數值 -3.2 與 3.2", (-3.2, 3.2), True),  # 兩個都有證據才都放行
    ("數值 -3.2 與 3.2", (-3.2,), False),
    ("日期 2026-12-01 與區間 3-5", (3, 5, 2026, 12, 1), True),   # 數字間連字號是分隔不是負號
    ("數值 -0", (0,), True),               # 零沒有正負
    ("數值 -3.20", (-3.2,), True),         # 尾零等值仍成立
])
def test_符號必須與證據一致(text, values, keep):
    assert (ei._clean_ai_text(text, _signed_view(*values)) == text) is keep


def test_證據字串內的負號也帶號比對():
    ref = {"metric": "m", "source": "src", "as_of": "2026-12-01", "note": "區間 -4.8 至 1.5"}
    v = (ei.ApprovedEvidence(card_id="S", lens=(ei.LENS_RISK,), support_refs=(ref,), contradicting_evidence_refs=(),
                             contradiction_search="not_searched", rejected_metrics=(), data_gaps=(),
                             credibility_boundary={"window_hours": 72}, card_status="partial"),)
    assert ei._clean_ai_text("-4.8 與 1.5", v) == "-4.8 與 1.5"
    assert ei._clean_ai_text("4.8", v) == ""


@pytest.mark.parametrize("text", [
    "NAV 上升 4.8", "NAV 上漲", "數值下降", "較前期高於", "比基準低於", "表現優於同類", "NAV rose", "NAV is up", "went DOWN",
    "increase of 3.2", "higher than before", "below the benchmark", "▲ 4.8", "▼ 4.8", "↑", "漲跌", "走高", "反彈", "改善", "惡化",
    "3.2 outperform", "超過 4.8",
])
def test_升降與比較語一律拒_無比較基準契約(text):
    # 證據只有單一數值 -4.8／4.8／3.2：即使數字對得上也不得由單一值推斷升降，更不得拿相同數字冒充「前後值」
    assert ei._clean_ai_text(text, _signed_view(-4.8, 4.8, 3.2)) == ""


def test_單一數值加相同數字不構成比較基準():
    # 同一個 4.8 出現兩次（支持＋另一項）不是「前後值」；方向語仍拒
    assert ei._clean_ai_text("較前一期的 4.8 上升", _signed_view(4.8, 4.8)) == ""


def test_描述性文字不受方向規則誤殺():
    assert ei._clean_ai_text("資料來源 src，窗口 72 小時，區間 -4.8", _signed_view(-4.8)) == "資料來源 src，窗口 72 小時，區間 -4.8"


@pytest.mark.parametrize("word", ["zero", "one", "two", "three", "ten", "twelve", "nineteen", "twenty", "thirty", "ninety",
                                  "hundred", "thousand", "million", "billion", "percent", "half", "triple", "dozen"])
def test_D6續_英文數字詞逐字都攔(word):
    assert ei._clean_ai_text(f"the NAV moved {word} today", _d6_view()) == ""
    assert ei._clean_ai_text(f"the NAV moved {word.upper()}-ish today", _d6_view()) == ""


# ═════════ G1 c7585796781：負號的字／符號／括號形、不可見字元類別、二段拆字 ═════════
_POS = lambda: _signed_view(3.2)          # 證據只有 +3.2；任何「負 3.2」的寫法都不得放行


@pytest.mark.parametrize("text", [
    "數值 負3.2", "數值 负 3.2", "minus 3.2", "MINUS3.2", "negative 3.2", "數值 (3.2)", "數值 (3.2%)", "數值（3.2）",
    "數值 ﹣3.2",              # U+FE63 小型連字號
    "數值 ⁻3.2",              # U+207B 上標減號
    "數值 ₋3.2",              # U+208B 下標減號
    "數值 −3.2",              # U+2212
    "數值 ➖3.2",              # U+2796
    "數值 ˗3.2",              # U+02D7 修飾減號
    "數值 ‐3.2", "數值 ‑3.2", "數值 ‒3.2", "數值 –3.2", "數值 —3.2", "數值 ―3.2", "數值 ⁃3.2",
    "數值 - 3.2", "數值 1 -3.2", "數值 3.2-", "數值 3.2−",      # 空白隔開／帳務尾端負號
    "虧損 3.2", "loss of 3.2", "deficit 3.2", "赤字 3.2", "回撤 3.2", "賠 3.2", "損失 3.2", "減 3.2",
    "數值 ✖3.2", "數值 ∸3.2", "數值 \U0001F4C93.2",              # 未知符號緊鄰數字＝號誌無法判定
])
def test_G1_負號各種寫法_證據只有正3_2_一律拒(text):
    assert ei._clean_ai_text(text, _POS()) == ""


@pytest.mark.parametrize("text,ev,keep", [
    ("數值 ➖3.2", (-3.2,), True),            # 號誌可判定且與證據一致 → 放行（符號形負號對得上負證據）
    ("數值 ﹣3.2", (-3.2,), True),
    ("數值 ⁻3.2", (-3.2,), True),
    ("數值 - 3.2", (-3.2,), True),
    ("數值 +3.2", (3.2,), True), ("數值 ＋3.2", (3.2,), True), ("數值 ➕3.2", (3.2,), True),
    ("數值 3 - 5 之間", (3, 5), True), ("數值 3 -5", (3, 5), False),    # `1 -4.8` 型保守視為負
    ("數值：3.2（資料日 2026-12-01）", (3.2, 2026, 12, 1), True),         # 括號內不是數字緊鄰 → 不誤殺
    ("（資料來源 src）3.2", (3.2,), True),
])
def test_G1_號誌可判定時與證據一致才放行(text, ev, keep):
    assert (ei._clean_ai_text(text, _signed_view(*ev)) == text) is keep


@pytest.mark.parametrize("ch", ["ㅤ", "⠀", "️", "︀", "\U000e0067", "\U000e0100", "᠋", "឴", "⁤",
                                "‮", "​", "﻿", "ᅟ", "ﾠ", "͏", "\U0001d173"])
def test_G1_不可見字元類別_拆字無效(ch):
    assert ei._clean_ai_text(f"bu{ch}y now", _d6_view()) == ""
    assert ei._clean_ai_text(f"買{ch}進", _d6_view()) == ""
    assert ei._clean_ai_text(f"數值 -{ch}3.2", _signed_view(3.2)) == ""      # 號誌與數字之間夾不可見字元也照樣看出是負


def test_G1_各式空白折成一般空白():
    for sp in (" ", "　", " ", " ", " "):
        assert ei._clean_ai_text(f"b{sp}u{sp}y", _d6_view()) == ""
        assert ei._clean_ai_text(f"數值{sp}-{sp}3.2", _signed_view(3.2)) == ""
    assert ei._clean_ai_text("資料 來源 src", _d6_view()) == "資料 來源 src"      # 正常文字不受影響


@pytest.mark.parametrize("text", [
    "bu y now", "b-uy now", "b.u.y", "re duce exposure", "re-duce", "se ll", "s ell", "ho ld", "ho-ld", "ad d", "gu arantee",
    "買.進", "買-進", "買，進", "賣・出", "買 進", "買　進", "停.損", "持/有",
])
def test_G1_二段拆字與標點夾字_擋下(text):
    assert ei._clean_ai_text(text, _d6_view()) == ""


def test_G1_拆字規則不誤殺一般英文():
    t = "The address of the household is src"      # 內含 add／hold 字樣但不是拆字
    assert ei._clean_ai_text(t, _d6_view()) == t


@pytest.mark.parametrize("ch", ["ㅤ", "⠀", "️", "︀", "\U000e0067", "\U000e0100", "\U000e007f", "᠋", "᠏", "឴",
                                "⁤", "‮", "​", "﻿", "ᅟ", "ﾠ", "͏", "\U0001d173", "­", "؜", "⁦"])
def test_G1_fold直接移除不可見字元_各類別獨立驗證(ch):
    assert ei._fold(f"a{ch}b") == "ab"            # 不靠其他防線掩蓋：直接驗正規化結果


@pytest.mark.parametrize("sp", [" ", "　", " ", " ", " ", "\t", " "])
def test_G1_fold各式空白折成一般空白(sp):
    assert ei._fold(f"a{sp}b") == "a b"


def test_G1_fold不吃可見字元():
    assert ei._fold("ＮＡＶ １２,３４.５ 資料-來源 ✓é") == "NAV 12,34.5 資料-來源 ✓é"


@pytest.mark.parametrize("m", ["−", "‐", "‑", "‒", "–", "—", "―", "⁃", "⁻", "₋", "➖",
                               "˗", "֊", "־", "᠆", "⸺", "⸻", "﹘", "﹣", "－"])
def test_G1_負號字元各自被認成負號(m):
    assert ei._numbers_in(f"x{m}3.2") == {"-3.2"} and ei._numbers_in(f"x {m}3.2") == {"-3.2"}


@pytest.mark.parametrize("p", ["+", "⁺", "₊", "➕", "﹢", "＋"])
def test_G1_正號字元不當負號(p):
    assert ei._numbers_in(f"x{p}3.2") == {"3.2"}


# ═════════ P1 c7585868119＋G1：貨幣／修飾字後的負號、比較結構、白名單、數字解析基線 ═════════
@pytest.mark.parametrize("text", [
    "數值 -$3.2", "數值 −$3.2", "數值 -NT$3.2", "數值 －US$ 3.2", "數值 -¥3.2", "數值 -€3.2", "數值 −約3.2", "數值 -約 3.2", "數值 - approx 3.2",
    "數值 -≈3.2", "數值 -~3.2", "數值 ($3.2)", "數值 (NT$3.2)", "數值 (US$ 3.2%)", "數值 (約3.2)", "NT$-3.2", "數值 3.2 負值", "3.2 negative", "3.2 minus",
])
def test_P1_減號跨貨幣或修飾字_括號形_證據只有正3_2_拒(text):
    assert ei._clean_ai_text(text, _signed_view(3.2)) == ""


@pytest.mark.parametrize("text,ev", [
    ("數值 -$3.2", (-3.2,)), ("數值 -NT$3.2", (-3.2,)), ("數值 −約3.2", (-3.2,)), ("數值 -約 3.2", (-3.2,)),
])
def test_P1_減號跨貨幣或修飾字_證據為負時放行(text, ev):
    assert ei._clean_ai_text(text, _signed_view(*ev)) == text


@pytest.mark.parametrize("text", [
    "NAV vs 3.2", "3.2 versus 4.8", "from 3.2 to 4.8", "less than 3.2", "more than 3.2", "fewer cards", "greater risk", "smaller range",
    "compared with 3.2", "relative to 3.2", "previous value 3.2", "last period 3.2", "change of 3.2", "delta 3.2", "difference 3.2",
    "over 3.2", "under 3.2", "baseline 3.2", "since 2026-12-01",
    "從 3.2 到 3.2", "由 3.2 至 3.2", "較前期 3.2", "與前期相比 3.2", "相較 3.2", "比去年 3.2", "同期 3.2", "前值 3.2", "多了 3.2", "少了 3.2",
    "多於 3.2", "少於 3.2", "大於 3.2", "小於 3.2", "變動 3.2", "變化 3.2", "差異 3.2", "差距 3.2", "基準 3.2", "更高", "偏低", "升至 3.2",
])
def test_P1_比較結構與基準語_一律拒(text):
    assert ei._clean_ai_text(text, _signed_view(3.2, 4.8)) == ""


def test_P1_區間描述不是變動結構_照常保留():
    t = "區間 3.2 至 4.8"            # 純區間敘述（無從／由、無比較詞）＝描述性，數字都對得上
    assert ei._clean_ai_text(t, _signed_view(3.2, 4.8)) == t


@pytest.mark.parametrize("text", [
    "數值 а3.2",             # 西里爾 а（同形異字）
    "ΝΑV 3.2",               # 希臘 Ν／Α
    "數值 ٣",                # 阿拉伯數字（也被 foreign numeric 攔，白名單為第二道）
    "數值 \U0001F4C8 3.2",   # 表情符號
    "數值 ← 3.2", "數值 → 3.2", "數值 ★ 3.2", "數值 ◆ 3.2", "數值 ✓ 3.2",
])
def test_P1_可見字元白名單_非白名單字元整段拒(text):
    assert ei._clean_ai_text(text, _signed_view(3.2)) == ""


def test_P1_白名單內的一般字元不誤殺():
    t = "資料來源 src：窗口 72 小時；區間 -4.8（單位：%）、「3.2」"
    assert ei._clean_ai_text(t, _signed_view(-4.8, 3.2, 72)) == t


# ── 數字解析基線（金融正確性）：`.5`＝0.5、`1,2,3` 不得變 123 ──
@pytest.mark.parametrize("raw,expect", [
    (".5", {"0.5"}), ("-.5", {"-0.5"}), ("x .5%", {"0.5"}), ("1,234", {"1234"}), ("1,234,567.89", {"1234567.89"}),
    ("12,345.6", {"12345.6"}), ("3.20", {"3.2"}), ("007", {"7"}), ("5.", {"5"}), ("0.5", {"0.5"}), ("2026-12-01", {"2026", "12", "1"}),
])
def test_P1_數字解析正確(raw, expect):
    assert ei._numbers_in(raw) == expect


@pytest.mark.parametrize("raw", ["1,2,3", "12,34", "3,2", "1.2.3", "3.2,5", "0,123", "1,23,456", "1,2345"])
def test_P1_無法嚴格解析的數字不造值_且AI文字拒收(raw):
    assert ei._numbers_in(raw) == set()                    # 不再把 `1,2,3` 讀成 123
    assert ei._clean_ai_text(f"數值 {raw}", _signed_view(123, 1234, 3.2, 5, 34)) == ""   # 即使證據裡剛好有 123／1234 也不放行


def test_P1_舊版錯誤讀法不再成立_點5不等於5():
    assert ei._clean_ai_text("數值 .5", _signed_view(5)) == ""       # 證據只有 5，`.5` 是 0.5
    assert ei._clean_ai_text("數值 .5", _signed_view(0.5)) == "數值 .5"
    assert ei._clean_ai_text("數值 1,2,3", _signed_view(123)) == ""


# ── 拒收卡 data_gaps：與獲准卡同語意（條目順序不污染指紋），鎖定以防回退成保序 ──
def test_P1_拒收卡data_gaps順序不影響指紋_但增減有影響():
    def form(gaps):
        r = ei.RefusedEvidence(card_id="X", reason_codes=(ei.REASON_INCONSISTENT,), rights_detail=(), data_gaps=gaps, lens=())
        return ei.bundle_canonical_form(ei.EvidenceBundle(approved=(), refused=(r,)))
    assert form(("g1", "g2")) == form(("g2", "g1"))
    assert form(("g1", "g2")) != form(("g1",))
    assert form(("g1", "g1")) != form(("g1",))


@pytest.mark.parametrize("cur", ["$", "NT$", "US$", "€", "£", "¥", "￥", "₩", "₹", "¢", "₿"])
def test_P1_貨幣符號緊鄰正數不被當成未知符號誤殺(cur):
    t = f"數值 {cur}3.2"
    assert ei._clean_ai_text(t, _signed_view(3.2)) == t
    assert ei._clean_ai_text(t, _signed_view(-3.2)) == ""        # 無號＝正，證據只有負值不放行


# ═════════ G1 c7586338262：窗口開口與「零下／以下」類（號誌不明→拒；保持線性）═════════
@pytest.mark.parametrize("text", [
    "數值 -approximately 3.2", "數值 −approximately 3.2", "數值 - about 3.2", "數值 －大約是 3.2", "數值 -roughly speaking 3.2",
    "數值 -" + "x" * 30 + " 3.2", "數值 -abcdefghijklmnopqrstuvwxyz 3.2",
])
@pytest.mark.parametrize("ev", [(3.2,), (-3.2,)])
def test_G1_減號後夾非裝飾詞_號誌不明_無論證據正負都拒(text, ev):
    assert ei._clean_ai_text(text, _signed_view(*ev)) == ""


@pytest.mark.parametrize("text", [
    "零下 3.2", "氣溫零下3.2", "3.2 以下", "3.2 以上", "未滿 3.2", "未達 3.2", "不足 3.2", "不到 3.2", "至少 3.2", "至多 3.2", "最高 3.2", "最低 3.2",
    "below 3.2", "beneath 3.2", "underneath 3.2", "beyond 3.2", "at least 3.2", "at most 3.2", "minimum 3.2", "maximum 3.2", "highest 3.2", "freezing 3.2",
    "跌破 3.2", "低於 3.2", "under 3.2",
])
def test_G1_零下以下類_表負或比較_一律拒(text):
    assert ei._clean_ai_text(text, _signed_view(3.2, -3.2)) == ""


def test_G1_負號窗口內且只夾裝飾仍可判號誌():
    for t in ("數值 -NT$ 3.2", "數值 −約 3.2", "數值 -≈ 3.2", "數值 - US$3.2", "數值 -USD 3.2"):
        assert ei._clean_ai_text(t, _signed_view(-3.2)) == t, t
        assert ei._clean_ai_text(t, _signed_view(3.2)) == "", t


def test_G1_號誌掃描保持線性():
    import time
    def best(s):
        b = 1e9
        for _ in range(3):
            t = time.perf_counter(); ei._clean_ai_text(s, _signed_view(3.2)); b = min(b, time.perf_counter() - t)
        return b
    fams = {"minus_runs": "-1 " * 20_000, "minus_words": "-ab " * 10_000 + "3.2", "digits": "1 " * 20_000, "parens": "(1) " * 10_000,
            "dots": ".5 " * 13_000, "commas": "1,234 " * 7_000}
    for name, base in fams.items():
        half = base[: len(base) // 2]
        t1, t2 = best(half), best(base)
        assert t2 < 3.0, name
        assert t2 <= 3.5 * max(t1, 0.05), f"{name}: {t1:.3f}s -> {t2:.3f}s"


def test_G1_幣別碼最多三個大寫字母_更長的大寫詞不算裝飾():
    assert ei._clean_ai_text("數值 -ABCDEFGH 3.2", _signed_view(-3.2)) == ""
    assert ei._clean_ai_text("數值 -USDT 3.2", _signed_view(-3.2)) == ""
    assert ei._clean_ai_text("數值 -usd 3.2", _signed_view(-3.2)) == ""       # 小寫不當幣別碼（保守）


# ═════════ P1 c7586446954：獨立減號接不到數字、單字「比」、疊號、單點負控 ═════════
@pytest.mark.parametrize("text", [
    "數值 -, 3.2", "數值 -: 3.2", "數值 -:3.2", "數值 -; 3.2", "數值 -! 3.2", "數值 -[3.2]", "數值 -. 3.2", "數值 −， 3.2", "數值 －：3.2",
    "數值 - , 3.2", "數值 -「3.2」",
])
@pytest.mark.parametrize("ev", [(3.2,), (-3.2,)])
def test_P1_獨立減號接不到數字_歧義整段拒_無論證據正負(text, ev):
    assert ei._clean_ai_text(text, _signed_view(*ev)) == ""


@pytest.mark.parametrize("text", ["數值 -+3.2", "數值 +-3.2", "數值 --3.2", "數值 −−3.2", "數值 ++3.2", "數值 −+3.2", "數值 +−3.2"])
@pytest.mark.parametrize("ev", [(3.2,), (-3.2,)])
def test_P1_疊號_號誌互相矛盾_拒(text, ev):
    assert ei._clean_ai_text(text, _signed_view(*ev)) == ""


def test_P1_單字比_比較結構_拒():
    assert ei._clean_ai_text("3.2 比 4.8", _signed_view(3.2, 4.8)) == ""
    assert ei._clean_ai_text("數值 比 3.2", _signed_view(3.2)) == ""


@pytest.mark.parametrize("text", ["數值較 3.2", "較 3.2", "3.2 than 4.8", "than 3.2"])
def test_P1_突變缺口負控_較單字與than(text):
    # 這些字串**只含**該單一比較標記（不含前期／相比／vs 等其他標記），專鎖「較」單字與 than
    assert ei._clean_ai_text(text, _signed_view(3.2, 4.8)) == ""


def test_P1_單一正號與一般連字號不被疊號規則誤殺():
    for t in ("數值 +3.2", "數值 3.2 與 4.8", "日期 2026-12-01 與 3-5"):
        assert ei._clean_ai_text(t, _signed_view(3.2, 4.8, 2026, 12, 1, 3, 5)) == t, t


# ───────────── 極值／比較位置詞：逐詞參數化守衛（每個詞單獨拿掉都必須轉紅）＋指紋版本 ─────────────
_POSITION_AND_EXTREME_WORDS = ("零下", "以下", "以上", "未滿", "未達", "不足", "不到", "至少", "至多", "最多", "最少",
                               "最高", "最低", "最大", "最小")


@pytest.mark.parametrize("word", _POSITION_AND_EXTREME_WORDS)
@pytest.mark.parametrize("ev", [(3.2,), (-3.2,)])
def test_極值與位置詞_逐詞單獨即拒(word, ev):
    # 載體刻意不含其他禁詞：移除該詞於 `_AI_TEXT_FORBIDDEN` 的登錄即轉紅（逐詞負控）。
    assert word in ei._AI_TEXT_FORBIDDEN
    assert ei._clean_ai_text(f"本期數值 {word} 3.2", _signed_view(*ev)) == ""
    assert ei._clean_ai_text(f"本期數值{word}", _signed_view(*ev)) == ""


def test_指紋版本已升為_ob_fp_2_且指紋以版本為前綴():
    assert ei.FINGERPRINT_VERSION == "ob-fp-2"        # 卡內清單改多重集合（順序不影響指紋）＝語意變更 → 升版
    assert ei.bundle_canonical_form(_d_admit(_d_card())).startswith("ob-fp-2")


# ───────────── 英文縮寫黑名單：don't worry 的直／彎撇號與去撇號形（D1 main 後驗 #1435 補十四） ─────────────
@pytest.mark.parametrize("text", [
    "Overall we think you should not fear: don't worry",
    "Overall: dont worry about it",
    "Overall: don’t worry about it",            # U+2019 彎撇號
    "Overall: DON'T WORRY",
    "Overall: don‘t worry",                    # U+2018
    "Overall: don`t worry",
    "Overall: do not worry",                   # 既有行為不變
    "Overall: no worries",
])
def test_dont_worry_all_apostrophe_forms_rejected(text):
    assert ei._clean_ai_text(text) == ""


@pytest.mark.parametrize("text", ["Overall the data are incomplete", "It's not clear whether the source is complete", "We don’t know yet"])
def test_apostrophe_normalisation_does_not_overblock_ordinary_contractions(text):
    assert ei._clean_ai_text(text) == text


def test_apostrophe_set_is_load_bearing():
    assert {"'", "’"} <= ei._APOSTROPHES


# ───────────── G1 #1622：撇號雙形比對（撇號→空白 與 撇號刪除 任一命中即攔）＋撇號兩側空白吸收 ─────────────
@pytest.mark.parametrize("text", [
    "Overall: should've been clear",
    "Overall: must've checked",
    "Overall: buy's momentum",
    "Overall: sell's pressure",
    "Overall: trim's effect",
    "Overall: should’ve been clear",           # 彎撇號
    "Overall: don ' t worry",                  # 撇號兩側空白（D1 觀察）
    "Overall: don ’ t worry",
    "Overall: don  '  t   worry",
    "Overall: don't worry",
    "Overall: don’t worry",
    "Overall: dont worry",
])
def test_apostrophe_dual_form_rejects_main_blocked_and_spaced_forms(text):
    assert ei._clean_ai_text(text) == ""


@pytest.mark.parametrize("text", ["It's okay to say the data are incomplete", "We don't know the source yet", "Today's figure is 3.2 per the cards"])
def test_apostrophe_dual_form_does_not_overblock(text):
    out = ei._clean_ai_text(text)
    assert out == text or out == ""   # 允許既有「數字須對照證據」規則，但不得因撇號雙形新增誤殺
    assert not ei._has_forbidden_english(text.lower())


def test_apostrophe_dual_form_helper_is_both_directions():
    assert ei._has_forbidden_english("should've")      # 只有分割形能命中
    assert ei._has_forbidden_english("dont worry")     # 只有刪除形能命中（條目 don't worry）


@pytest.mark.parametrize("text", ["bu ' y", "bu  ’  y", "s'ell", "tri ` m"])
def test_apostrophe_adjacent_whitespace_is_absorbed_before_deletion_form(text):
    # 撇號當分隔：刪除形須先吸收兩側空白才併成 buy／sell／trim（不吸收則漏）
    assert ei._has_forbidden_english(text)

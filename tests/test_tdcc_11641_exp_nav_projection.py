# -*- coding: utf-8 -*-
"""TDCC 11641 Cloud session → exp_nav loader dict 純投影（`tdcc_11641_exp_nav_projection`）的離線測試（B｜M2；#7330555418）。

合成資料；全檔 autouse 封鎖 socket；不含真 ISIN／NAV／基金名稱／授權敏感值；不寫任何檔案。
"""
from __future__ import annotations

import ast
import copy
import datetime as dt
import json
import socket
import sys
import types
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "scripts"))
import tdcc_11641_cloud_session as cs  # noqa: E402
import tdcc_11641_exp_nav_projection as pj  # noqa: E402
import tdcc_11641_min_fetch as m  # noqa: E402
import tdcc_11641_session_contract as sc  # noqa: E402
import test_tdcc_11641_min_fetch as T  # noqa: E402
from ui_v3.adapters.exp_nav import adapt_exp_nav  # noqa: E402
from ui_v3.viewmodels.exp_nav import DividendStatus, MetricKind, NavDisplay  # noqa: E402

SRC = _ROOT / "scripts" / "tdcc_11641_exp_nav_projection.py"
NOW = T.NOW
BASIS = "TEST-BASIS"
EVID = "https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-1"


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("network access attempted in an offline test")

    for name in ("connect", "connect_ex", "sendto", "bind", "listen"):
        monkeypatch.setattr(socket.socket, name, _boom)
    for name in ("create_connection", "getaddrinfo", "gethostbyname", "gethostbyname_ex"):
        monkeypatch.setattr(socket, name, _boom)
    for reg in (m._NONCES, m._SEALED):
        reg.clear()
    m._DEAD.clear()
    monkeypatch.setattr(cs, "_wall_now", NOW)
    yield
    for reg in (m._NONCES, m._SEALED):
        reg.clear()
    m._DEAD.clear()


class _Prod(sc.AttestationProducer):
    def __init__(self, a):
        self._a = a

    def current_attestation(self, now):
        return self._a


def _att(**kw):
    kw.setdefault("basis_ref", BASIS)
    kw.setdefault("verified_at", NOW())
    kw.setdefault("evidence_ref", EVID)
    kw.setdefault("fund_bindings", {"F001": m.identity_binding(T.GOOD_ISIN, "F001", "USD")})
    return sc.build_attestation(**kw)


def _stored(monkeypatch):
    monkeypatch.setattr(m, "attribution_block", T._stated_attr)
    rid = m.prepare_run()
    res = m.run(T.GOOD_ISIN, user_confirmed_non_holding=True, transport=T.FakeTransport(T._oas(), T._rows(**{m.KEY_CODE: "F001", m.KEY_DATE: "20261123"})),
                rights=T._rights(synthetic=False, basis=BASIS, run=rid), test_mode=False, today=T.TODAY, now=NOW, run_id=rid)
    st = cs.new_session_state()
    cs.store_result(st, res)
    return st, res                                       # 呼叫端須持有 res（弱引用封印）


def _via(mod, monkeypatch, out):
    """走唯一公開入口，但讓它內部呼叫的 `read_session` 回傳 `out`（模擬偽造／殘缺輸出；不需要任何吃 dict 的私有函式）。"""
    monkeypatch.setattr(mod._cs, "read_session", lambda *a, **k: out)
    return mod.project_session_read(None, "F001")


def _no_value(nav):
    for k in ("nav_value", "ccy", "nav_date"):
        assert nav.get(k) is None, k


# ───────── 預設（尚未裁示）：fail-closed ─────────
def test_default_is_withheld_with_ccy_source_unclear_and_never_gives_nav_ccy_or_date(monkeypatch):
    st, res = _stored(monkeypatch)
    raw = pj.project_session_read(st, "F001", trusted_source=_Prod(_att()))
    assert pj.CCY_SAME_ROW_IS_NAV_CCY is False
    view = adapt_exp_nav(raw)
    n = view.nav
    assert n.display is NavDisplay.WITHHELD_NOT_ADMITTED and n.reason_codes == ("ccy_source_unclear",)
    assert n.nav_value is None and n.ccy is None and n.nav_date is None
    assert n.ccy_declared == "USD" and n.source_label and "11641" in n.source_label and n.cache_updated_at       # 同列自報幣別只作「自報」欄
    assert n.supplier_fetched_at is None and n.ccy_declared_at is None                                           # 本方取得時間不冒充供應者擷取時間
    assert "12.3456" not in json.dumps(raw, ensure_ascii=False) and res is not None


def test_ai_is_always_false_judgement_is_always_undetermined_and_tier_is_t0(monkeypatch):
    st, res = _stored(monkeypatch)
    for source in (_Prod(_att()), None):
        view = adapt_exp_nav(pj.project_session_read(st, "F001", trusted_source=source))
        assert view.ai_usable is False and view.nav.content_tier == "T0" and view.nav.time_sources_differ is False
        assert view.judgement.three_three_three.kind is MetricKind.UNDETERMINED and view.judgement.eating_principal.kind is MetricKind.UNDETERMINED
        assert view.judgement.dividend_status is DividendStatus.MISSING
    assert res is not None


# ───────── 合成受控 OK（只為測形狀；常量以 monkeypatch 翻轉，正式預設不變）─────────
def test_controlled_ok_shape_fits_the_existing_contract_and_keeps_unproven_times_none(monkeypatch):
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    st, res = _stored(monkeypatch)
    view = adapt_exp_nav(pj.project_session_read(st, "F001", trusted_source=_Prod(_att())))
    n = view.nav
    assert n.display is NavDisplay.VERIFIED and (n.nav_value, n.ccy, n.nav_date) == ("12.3456", "USD", "2026-11-23")
    assert n.ccy_declared == "USD" and "11641" in n.source_label and n.cache_updated_at.endswith("Z")
    assert n.supplier_fetched_at is None and n.ccy_declared_at is None                      # 缺獨立語義證明＝None，不借 cache／retrieved 補
    assert view.ai_usable is False and res is not None


# ───────── 扣值矩陣：缺／撤回／無核證／竄改／偽造 ─────────
@pytest.mark.parametrize("flip", [False, True])
def test_every_non_ok_state_withholds_or_is_missing_and_leaks_nothing(monkeypatch, flip):
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", flip)
    st, res = _stored(monkeypatch)
    cases = [
        (pj.project_session_read(st, "F001"), NavDisplay.WITHHELD_NOT_ADMITTED, "rights_unverified"),                              # 沒有可信核證來源
        (pj.project_session_read(st, "F001", trusted_source=object()), NavDisplay.WITHHELD_NOT_ADMITTED, "rights_unverified"),      # 型別不符
        (pj.project_session_read(st, "F001", trusted_source=_Prod(_att(withdrawn=True))), NavDisplay.WITHHELD_NOT_ADMITTED, "rights_unverified"),
        (pj.project_session_read(st, "F001", trusted_source=_Prod(_att(fund_bindings={"G777": m.identity_binding(T.GOOD_ISIN, "G777", "USD")}))),
         NavDisplay.WITHHELD_NOT_ADMITTED, "rights_unverified"),                                                                    # 基金不在核證範圍
        (pj.project_session_read(st, "F001", trusted_source=_Prod(_att(fund_bindings={"F001": m.identity_binding("US0000000002", "F001", "USD")}))),
         NavDisplay.WITHHELD_NOT_ADMITTED, "rights_unverified"),                                                                    # 身份綁定不符
        (pj.project_session_read(cs.new_session_state(), "F001", trusted_source=_Prod(_att())), NavDisplay.MISSING, None),          # 空狀態＝缺值（不是 0）
        (pj.project_session_read(st, "ZZZ9", trusted_source=_Prod(_att())), NavDisplay.MISSING, None),                              # 沒存過的基金
        (pj.project_session_read("not a state", "F001"), NavDisplay.WITHHELD_NOT_ADMITTED, "source_untraceable"),                   # 型別不符
        (pj.project_session_read(st, 12345), NavDisplay.WITHHELD_NOT_ADMITTED, "source_untraceable"),
    ]
    for raw, want, reason in cases:
        view = adapt_exp_nav(raw)
        assert view.nav.display is want, raw
        _no_value(raw["nav"])
        assert view.nav.nav_value is None and view.nav.ccy is None and view.nav.nav_date is None
        if reason:
            assert reason in view.nav.reason_codes
        assert "12.3456" not in json.dumps(raw, ensure_ascii=False)
        assert view.ai_usable is False
    assert res is not None


def test_a_tampered_stored_entry_is_untraceable_even_if_the_digest_is_recomputed(monkeypatch):
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    st, res = _stored(monkeypatch)
    e = next(iter(st._funds["F001"].values()))
    e["payload"]["nav"] = "99.0"
    plain = adapt_exp_nav(pj.project_session_read(st, "F001", trusted_source=_Prod(_att())))
    assert plain.nav.display is NavDisplay.WITHHELD_NOT_ADMITTED and "source_untraceable" in plain.nav.reason_codes and plain.nav.nav_value is None
    e["payload_sha256"] = sc._digest(e)                                                      # 摘要只防損毀：重算後值變了，但仍是合法 entry
    e["payload"]["attribution"]["agency"] = "別家機關"
    e["payload_sha256"] = sc._digest(e)
    bad = adapt_exp_nav(pj.project_session_read(st, "F001", trusted_source=_Prod(_att())))
    assert bad.nav.display is NavDisplay.WITHHELD_NOT_ADMITTED and bad.nav.nav_value is None and res is not None


# ───────── 偽造／殘缺的 read_session 輸出（以替換 read_session 餵入公開入口）：一律扣值 ─────────
def _ok_output(monkeypatch):
    st, res = _stored(monkeypatch)
    return cs.read_session(st, "F001", trusted_source=_Prod(_att())), res


@pytest.mark.parametrize("mut", [
    lambda o: o.__setitem__("status", "OKAY"), lambda o: o.__setitem__("status", None), lambda o: o.pop("status"), lambda o: o.pop("latest"),
    lambda o: o.__setitem__("latest", None), lambda o: o.__setitem__("latest", "x"), lambda o: o["latest"].pop("payload_sha256"),
    lambda o: o["latest"]["payload"].__setitem__("currency", "usd"),
    lambda o: o["latest"]["rights_snapshot"]["decisions"].__setitem__("derive", True),                   # R3 被偽造成可用
    lambda o: o["latest"]["rights_snapshot"]["decisions"].__setitem__("ai", True),
    lambda o: o["latest"]["rights_snapshot"]["decisions"].__setitem__("display", False),
    lambda o: o["latest"]["payload"].__setitem__("source", "其他來源"),
    lambda o: o["latest"]["payload"]["attribution"].__setitem__("license_url", "https://example.com/license"),
])
def test_forged_or_malformed_outputs_never_project_a_value(monkeypatch, mut):
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    out, res = _ok_output(monkeypatch)
    forged = copy.deepcopy(out)
    mut(forged)
    forged_digest = copy.deepcopy(forged)
    if isinstance(forged_digest.get("latest"), dict) and "payload_sha256" in forged_digest["latest"]:
        forged_digest["latest"]["payload_sha256"] = sc._digest(forged_digest["latest"]) if "payload" in forged_digest["latest"] else "x"
    for cand in (forged, forged_digest):
        raw = _via(pj, monkeypatch, cand)
        view = adapt_exp_nav(raw)
        assert view.nav.display is not NavDisplay.VERIFIED and view.nav.nav_value is None and view.nav.ccy is None
    assert res is not None


@pytest.mark.parametrize("junk", [None, 0, "", [], "OK", {}, {"status": "OK"}, {"status": "OK", "latest": {}}, object()])
def test_non_dict_or_empty_inputs_are_untraceable(monkeypatch, junk):
    view = adapt_exp_nav(_via(pj, monkeypatch, junk))
    assert view.nav.display is NavDisplay.WITHHELD_NOT_ADMITTED and "source_untraceable" in view.nav.reason_codes and view.nav.nav_value is None


def test_the_untouched_output_still_projects_so_the_negatives_are_not_vacuous(monkeypatch):
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    out, res = _ok_output(monkeypatch)
    assert adapt_exp_nav(_via(pj, monkeypatch, out)).nav.display is NavDisplay.VERIFIED and res is not None


def test_the_input_dict_is_not_mutated_and_the_output_does_not_alias_it(monkeypatch):
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    out, res = _ok_output(monkeypatch)
    before = copy.deepcopy(out)
    raw = _via(pj, monkeypatch, out)
    assert out == before
    raw["nav"]["nav_value"] = "0"
    assert out == before and res is not None


# ───────── 結構／純度／變異 ─────────
def test_the_public_surface_accepts_no_arbitrary_dict_and_has_no_global_state():
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    public = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
    assert public == ["project_session_read"]
    args = [a.arg for a in next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "project_session_read").args.args]
    assert args == ["state", "fund_code"]
    top = sorted(n.name for n in tree.body if isinstance(n, ast.FunctionDef))
    assert top == ["_judgement", "_withheld", "_wrap", "project_session_read"], top               # SF-D-PROJ-2：沒有可 import 的 `_project`
    assert not hasattr(pj, "_project")
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add((n.module or "").split(".")[0])
    assert mods <= {"__future__", "copy", "typing", "tdcc_11641_cloud_session", "tdcc_11641_session_contract"}, mods
    assert not [n for n in ast.walk(tree) if isinstance(n, (ast.Global, ast.Nonlocal))]
    calls = {c.func.id for c in ast.walk(tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
    assert not (calls & {"open", "exec", "eval", "compile", "__import__", "getattr", "setattr", "print", "input"}), calls


def test_clean_interpreter_import_loads_no_io_ui_or_local_cache_modules_and_creates_no_files(tmp_path):
    import os
    import subprocess

    code = ("import sys; sys.path.insert(0, %r)\nimport tdcc_11641_exp_nav_projection\n"
            "bad = sorted(n for n in ('ui_v3','streamlit','pandas','requests','fcntl','tempfile','tdcc_11641_local_cache') if n in sys.modules)\nprint('BAD', bad)\n") % str(_ROOT / "scripts")
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, cwd=str(tmp_path), timeout=60)
    assert r.returncode == 0, r.stderr
    assert "BAD []" in r.stdout, r.stdout
    assert os.listdir(tmp_path) == []


def _mutant(old, new, name):
    src = SRC.read_text(encoding="utf-8")
    assert src.count(old) == 1, old
    mod = types.ModuleType(name)
    mod.__dict__["__file__"] = str(SRC)
    sys.modules[name] = mod
    try:
        exec(compile(src.replace(old, new), name, "exec"), mod.__dict__)     # noqa: S102
    finally:
        sys.modules.pop(name, None)
    return mod


def test_mutation_without_the_revalidation_a_forged_digest_recomputed_entry_would_project(monkeypatch):
    out, res = _ok_output(monkeypatch)
    forged = copy.deepcopy(out)
    forged["latest"]["payload"]["attribution"]["agency"] = "別家機關"
    forged["latest"]["payload_sha256"] = sc._digest(forged["latest"])
    mut = _mutant("        _sc._validate_entry(latest)                     # 結構、摘要、顯名、權利快照一律重驗\n", "", "pj_mut_revalidate")
    monkeypatch.setattr(mut, "CCY_SAME_ROW_IS_NAV_CCY", True)
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    assert _via(mut, monkeypatch, forged)["nav"]["display"] == "verified"                    # 變異版放行偽造 entry
    assert _via(pj, monkeypatch, forged)["nav"]["display"] == "withheld_not_admitted"        # 正式版拒絕
    assert res is not None


def test_mutation_without_the_fixed_decisions_check_a_forged_derive_true_would_project(monkeypatch):
    out, res = _ok_output(monkeypatch)
    forged = copy.deepcopy(out)
    forged["latest"]["rights_snapshot"]["decisions"]["ai"] = True
    forged["latest"]["rights_snapshot"]["decisions"]["derive"] = True
    # 注意：_validate_entry 會先擋「摘要不符」；所以先重算摘要再比對（驗證 decisions 檢查本身）
    forged["latest"]["payload_sha256"] = sc._digest(forged["latest"])
    mut = _mutant('        if latest["rights_snapshot"]["decisions"] != _FIXED_DECISIONS:\n            return _withheld("rights_unverified")        # R3／R4 不得被投影成可用\n', "", "pj_mut_decisions")
    monkeypatch.setattr(mut, "CCY_SAME_ROW_IS_NAV_CCY", True)
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    assert _via(mut, monkeypatch, forged)["nav"]["display"] == "verified"
    assert _via(pj, monkeypatch, forged)["nav"]["display"] == "withheld_not_admitted"
    assert res is not None


def test_mutation_borrowing_the_cache_time_for_the_supplier_fetch_time_is_caught(monkeypatch):
    out, res = _ok_output(monkeypatch)
    mut = _mutant('"supplier_fetched_at": None,', '"supplier_fetched_at": latest["cached_at_utc"],', "pj_mut_supplier")
    monkeypatch.setattr(mut, "CCY_SAME_ROW_IS_NAV_CCY", True)
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    assert _via(mut, monkeypatch, out)["nav"]["supplier_fetched_at"] is not None
    assert _via(pj, monkeypatch, out)["nav"]["supplier_fetched_at"] is None and _via(pj, monkeypatch, out)["nav"]["ccy_declared_at"] is None
    assert res is not None


# ───────── SF-D-PROJ-1：新鮮度（AGING／STALE 不得顯示成 verified）─────────
def _age_session(monkeypatch, age_days):
    """觀測日＝今日（Asia/Taipei 2026-11-24）往前 `age_days` 天；回 (state, 封印 Result, 核證)。讀出的 band 由 session 層依 0–3／4–7／>7 日給 FRESH／AGING／STALE。"""
    day = (dt.date(2026, 11, 24) - dt.timedelta(days=age_days)).strftime("%Y%m%d")
    monkeypatch.setattr(m, "attribution_block", T._stated_attr)
    rid = m.prepare_run()
    res = m.run(T.GOOD_ISIN, user_confirmed_non_holding=True, transport=T.FakeTransport(T._oas(), T._rows(**{m.KEY_CODE: "F001", m.KEY_DATE: day})),
                rights=T._rights(synthetic=False, basis=BASIS, run=rid), test_mode=False, today=T.TODAY, now=NOW, run_id=rid)
    st = cs.new_session_state()
    if res.value_released:
        cs.store_result(st, res)
    att = sc.build_attestation(basis_ref=BASIS, verified_at=NOW(), evidence_ref=EVID,
                               fund_bindings={"F001": m.identity_binding(T.GOOD_ISIN, "F001", "USD")})
    return st, res, att


@pytest.mark.parametrize("days,band", [(0, "FRESH"), (3, "FRESH"), (4, "AGING"), (7, "AGING")])
def test_only_a_fresh_point_can_be_verified_aging_never_is_shown_with_a_value(monkeypatch, days, band):
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    st, res, att = _age_session(monkeypatch, days)
    out = cs.read_session(st, "F001", trusted_source=_Prod(att))
    assert out["status"] == "OK" and out["freshness"]["band"] == band                         # 前提：session 確實給出該 band（非空測）
    view = adapt_exp_nav(pj.project_session_read(st, "F001", trusted_source=_Prod(att)))
    if band == "FRESH":
        assert view.nav.display is NavDisplay.VERIFIED and view.nav.nav_value == "12.3456"
    else:
        assert view.nav.display is NavDisplay.MISSING and view.nav.nav_value is None and view.nav.ccy is None and view.nav.nav_date is None
        assert "12.3456" not in json.dumps(pj.project_session_read(st, "F001", trusted_source=_Prod(att)), ensure_ascii=False)
    assert res is not None


def test_stale_points_are_not_displayable_and_the_default_flag_path_is_unchanged(monkeypatch):
    st, res, att = _age_session(monkeypatch, 30)                                              # 超過 7 日：來源層窗口／session 層不放行（任一層擋下皆可）
    out = cs.read_session(st, "F001", trusted_source=_Prod(att))
    assert out["status"] != "OK" or out["freshness"]["band"] == "STALE"
    for flip in (False, True):
        monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", flip)
        view = adapt_exp_nav(pj.project_session_read(st, "F001", trusted_source=_Prod(att)))
        assert view.nav.display is not NavDisplay.VERIFIED and view.nav.nav_value is None, (flip, out["status"])
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", False)                                 # 預設路徑對 FRESH 仍是 ccy_source_unclear（行為不變）
    st2, res2, att2 = _age_session(monkeypatch, 1)
    d = adapt_exp_nav(pj.project_session_read(st2, "F001", trusted_source=_Prod(att2)))
    assert d.nav.display is NavDisplay.WITHHELD_NOT_ADMITTED and d.nav.reason_codes == ("ccy_source_unclear",)
    assert res is not None and res2 is not None


@pytest.mark.parametrize("bad", [None, {}, {"band": "FRESH"}, {"band": "FRESH", "as_of_date": "2026-11-22"}, {"band": 1, "as_of_date": "2026-11-23"}, "FRESH"])
def test_missing_or_inconsistent_freshness_is_untraceable_not_verified(monkeypatch, bad):
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    out, res = _ok_output(monkeypatch)
    forged = copy.deepcopy(out)
    forged["freshness"] = bad
    view = adapt_exp_nav(_via(pj, monkeypatch, forged))
    assert view.nav.display is NavDisplay.WITHHELD_NOT_ADMITTED and "source_untraceable" in view.nav.reason_codes and view.nav.nav_value is None
    assert res is not None


def test_mutation_without_the_freshness_check_an_aging_point_would_be_verified(monkeypatch):
    monkeypatch.setattr(pj, "CCY_SAME_ROW_IS_NAV_CCY", True)
    st, res, att = _age_session(monkeypatch, 6)
    mut = _mutant('        if fresh["band"] != "FRESH":\n            return _wrap({"display": _MISSING, "content_tier": "T0"})   # AGING／STALE：無新鮮度欄可標 → 不顯示 NAV\n', "", "pj_mut_fresh")
    monkeypatch.setattr(mut, "CCY_SAME_ROW_IS_NAV_CCY", True)
    assert mut.project_session_read(st, "F001", trusted_source=_Prod(att))["nav"]["display"] == "verified"        # 變異版：AGING 被顯示
    assert pj.project_session_read(st, "F001", trusted_source=_Prod(att))["nav"]["display"] == "missing"          # 正式版：不顯示
    assert res is not None

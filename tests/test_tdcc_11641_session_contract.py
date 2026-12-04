# -*- coding: utf-8 -*-
"""TDCC 11641 Cloud session 純契約（`tdcc_11641_session_contract`）的離線測試（B｜M2；#7317380078）。

合成資料；全檔 autouse 封鎖 socket；**不 import `tdcc_11641_local_cache`、不依賴其測試夾具**；不含真 ISIN／NAV／基金名稱／授權敏感值。
"""
from __future__ import annotations

import ast
import copy
import datetime as dt
import socket
import sys
import types
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "scripts"))
import tdcc_11641_min_fetch as m  # noqa: E402
import tdcc_11641_session_contract as sc  # noqa: E402
import test_tdcc_11641_min_fetch as T  # noqa: E402  （只借用合成輔助）

SRC = _ROOT / "scripts" / "tdcc_11641_session_contract.py"
CS_SRC = _ROOT / "scripts" / "tdcc_11641_cloud_session.py"
NOW = T.NOW
EVID = "https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-1"
BASIS = "TEST-BASIS"


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("network access attempted in an offline test")

    for name in ("connect", "connect_ex", "sendto", "bind", "listen"):
        monkeypatch.setattr(socket.socket, name, _boom)
    for name in ("create_connection", "getaddrinfo", "gethostbyname", "gethostbyname_ex"):
        monkeypatch.setattr(socket, name, _boom)
    yield


def _payload():
    return {"fund_code": "F001", "nav": "12.3456", "currency": "USD", "nav_date": "2026-11-23", "fund_name": "測試基金 A 類",
            "source": sc.EXPECTED_SOURCE, "retrieved_at_utc": "2026-11-24T03:00Z", "attribution": T._stated_attr()}


def _snap(code="F001"):
    return {"basis_ref": BASIS, "decisions": {"display": True, "derive": False, "ai": False},
            "identity": {"class_verified": True, "isin_matched": True, "pairing_unambiguous": True},
            "identity_binding": m.identity_binding(T.GOOD_ISIN, code, "USD")}


def _entry(payload=None, snap=None, cached=None):
    return sc._make_entry(payload or _payload(), snap or _snap(), cached or NOW())


def _att(**kw):
    kw.setdefault("basis_ref", BASIS)
    kw.setdefault("verified_at", NOW())
    kw.setdefault("evidence_ref", EVID)
    kw.setdefault("fund_bindings", {"F001": m.identity_binding(T.GOOD_ISIN, "F001", "USD")})
    return sc.build_attestation(**kw)


# ───────────────────────── entry 驗證 ─────────────────────────
def test_a_well_formed_entry_validates_and_the_digest_is_stable():
    e = _entry()
    assert sc._validate_entry(copy.deepcopy(e)) == e and set(e) == sc.ENTRY_KEYS
    assert e["payload_sha256"] == sc._digest(e) and len(e["payload_sha256"]) == 64


@pytest.mark.parametrize("name,edit", [
    ("NAV 為 0", lambda p, s: p.__setitem__("nav", "0")), ("NAV 為負", lambda p, s: p.__setitem__("nav", "-1.2")),
    ("NAV 為 NaN", lambda p, s: p.__setitem__("nav", "NaN")), ("NAV 為 Infinity", lambda p, s: p.__setitem__("nav", "Infinity")),
    ("NAV 非數字", lambda p, s: p.__setitem__("nav", "abc")), ("NAV 為空白", lambda p, s: p.__setitem__("nav", " ")),
    ("來源不是 11641", lambda p, s: p.__setitem__("source", "其他來源")), ("幣別不是三碼大寫", lambda p, s: p.__setitem__("currency", "usd")),
    ("基金代碼不合文法", lambda p, s: p.__setitem__("fund_code", "f 1")), ("觀測日晚於取得日", lambda p, s: p.__setitem__("nav_date", "2026-11-25")),
    ("觀測日格式錯", lambda p, s: p.__setitem__("nav_date", "20261123")), ("取得時間格式錯", lambda p, s: p.__setitem__("retrieved_at_utc", "2026-11-24")),
    ("多一個鍵", lambda p, s: p.__setitem__("extra", "x")), ("缺顯名", lambda p, s: p.pop("attribution")),
    ("顯名年份未載明", lambda p, s: p["attribution"].__setitem__("release_year", {"value": None, "stated": False, "reason": "x"})),
    ("顯名機關被換", lambda p, s: p["attribution"].__setitem__("agency", "別家機關")),
    ("顯名授權網址被換", lambda p, s: p["attribution"].__setitem__("license_url", "https://example.com/license")),
    ("權利快照 display 為 False", lambda p, s: s["decisions"].__setitem__("display", False)),
    ("權利快照 derive 無 display", lambda p, s: s.__setitem__("decisions", {"display": False, "derive": True, "ai": False})),
    ("權利快照 ai 無 derive", lambda p, s: s.__setitem__("decisions", {"display": True, "derive": False, "ai": True})),
    ("身分核證不全", lambda p, s: s["identity"].__setitem__("isin_matched", False)),
    ("身分核證為非布林", lambda p, s: s["identity"].__setitem__("class_verified", 1)),
    ("身份綁定非 64 碼十六進位", lambda p, s: s.__setitem__("identity_binding", "abc")),
    ("依據含空白", lambda p, s: s.__setitem__("basis_ref", "a b")),
])
def test_malformed_payloads_and_snapshots_are_refused_and_never_become_entries(name, edit):
    p, s = _payload(), _snap()
    edit(p, s)
    with pytest.raises(sc.CacheRefused):
        sc._make_entry(p, s, NOW())


def test_any_edit_after_sealing_breaks_the_digest_or_the_structure():
    for edit in (lambda e: e["payload"].__setitem__("nav", "99.0"), lambda e: e["payload"].__setitem__("fund_name", "x"),
                 lambda e: e["rights_snapshot"].__setitem__("basis_ref", "OTHER"), lambda e: e.__setitem__("cached_at_utc", "2026-11-24T04:00Z"),
                 lambda e: e.__setitem__("payload_sha256", "0" * 64), lambda e: e.pop("payload_sha256")):
        e = copy.deepcopy(_entry())
        edit(e)
        with pytest.raises(sc.CacheRefused):
            sc._validate_entry(e)


def test_recomputing_the_digest_does_not_make_a_semantically_bad_entry_valid():
    e = copy.deepcopy(_entry())
    e["payload"]["attribution"]["agency"] = "別家機關"
    e["payload_sha256"] = sc._digest(e)                              # 摘要只防損毀，不是簽章：內容驗證仍擋
    with pytest.raises(sc.CacheRefused):
        sc._validate_entry(e)


@pytest.mark.parametrize("bad", ["", "2026-11-24T03:00", "2026-11-24 03:00Z", "2026-13-24T03:00Z", None, 20261124, "2026-11-24T24:00Z"])
def test_stamps_must_be_exact_utc_minute_strings(bad):
    with pytest.raises(sc.CacheRefused):
        sc._stamp(bad, "x")


def test_stamp_and_fmt_round_trip_and_fmt_rejects_naive_by_contract():
    d = sc._stamp("2026-11-24T03:00Z", "x")
    assert d.tzinfo is not None and sc._fmt(d) == "2026-11-24T03:00Z"


# ───────────────────────── 新鮮度 ─────────────────────────
@pytest.mark.parametrize("age,band,stale", [(0, "FRESH", False), (3, "FRESH", False), (4, "AGING", False), (7, "AGING", False), (8, "STALE", True), (400, "STALE", True)])
def test_freshness_bands_follow_the_daily_indicator_rule(age, band, stale):
    today = dt.date(2026, 11, 30)
    out = sc._fresh((today - dt.timedelta(days=age)).isoformat(), today)
    assert (out["band"], out["stale"], out["age_days"]) == (band, stale, age)


def test_a_future_observation_date_is_refused_not_clamped():
    with pytest.raises(sc.CacheRefused):
        sc._fresh("2026-12-01", dt.date(2026, 11, 30))


# ───────────────────────── 核證 ─────────────────────────
def test_the_attestation_expires_at_the_end_of_the_taipei_day_and_never_later():
    a = _att()
    end = sc._taipei_day_end(sc._stamp(a.verified_at_utc, "x"))
    assert sc._stamp(a.expires_at_utc, "x") == end and end.astimezone(sc.TAIPEI).hour == 23 and end.astimezone(sc.TAIPEI).minute == 59
    assert sc._attestation_problem(a, end) is None                                        # 當日結束那一刻仍有效
    assert sc._attestation_problem(a, end + dt.timedelta(minutes=1)) == "rights_attestation_expired"
    with pytest.raises(sc.CacheRefused):
        _att(expires_at=end + dt.timedelta(minutes=1))                                    # 超過政策上限＝拒建


@pytest.mark.parametrize("name,att,now_delta,why", [
    ("撤回", lambda: _att(withdrawn=True), 0, "rights_withdrawn"),
    ("核證時間在未來", lambda: _att(verified_at=NOW() + dt.timedelta(hours=1)), 0, "attestation_from_the_future"),
])
def test_withdrawn_or_future_attestations_are_never_accepted(name, att, now_delta, why):
    assert sc._attestation_problem(att(), NOW() + dt.timedelta(minutes=now_delta)) == why


@pytest.mark.parametrize("bad", [None, True, {"basis_ref": BASIS}, {"B"}, "B", object(), lambda: None])
def test_only_a_rights_attestation_instance_is_an_attestation(bad):
    assert sc._attestation_problem(bad, NOW()) == "attestation_missing_or_invalid"


@pytest.mark.parametrize("name,kw", [
    ("依據含空白", dict(basis_ref="a b")), ("證據不是 https", dict(evidence_ref="ftp://x/y")), ("證據空字串", dict(evidence_ref="")),
    ("範圍為空", dict(fund_bindings={})), ("範圍代碼不合文法", dict(fund_bindings={"f 1": "0" * 64})), ("綁定非 64 碼", dict(fund_bindings={"F001": "xyz"})),
    ("核證時間無時區", dict(verified_at=dt.datetime(2026, 11, 24, 3, 0))),
])
def test_malformed_attestations_cannot_be_built(name, kw):
    with pytest.raises(sc.CacheRefused):
        _att(**kw)


def test_attestation_scope_is_immutable_after_construction():
    src = {"F001": m.identity_binding(T.GOOD_ISIN, "F001", "USD")}
    a = _att(fund_bindings=src)
    src["G777"] = "1" * 64                                           # 改原字典
    assert set(a.fund_bindings) == {"F001"}
    with pytest.raises(TypeError):
        a.fund_bindings["G777"] = "1" * 64                           # 改欄位本身
    with pytest.raises(Exception):
        a.withdrawn = True                                           # frozen


def test_entry_rights_problem_checks_basis_scope_and_identity_binding_in_that_order():
    e = _entry()
    assert sc._entry_rights_problem(e, _att()) is None
    assert sc._entry_rights_problem(e, _att(basis_ref="OTHER")) == "rights_not_current"
    assert sc._entry_rights_problem(e, _att(fund_bindings={"G777": m.identity_binding(T.GOOD_ISIN, "G777", "USD")})) == "fund_not_in_attested_scope"
    assert sc._entry_rights_problem(e, _att(fund_bindings={"F001": m.identity_binding("US0000000002", "F001", "USD")})) == "identity_binding_mismatch"
    assert sc._entry_rights_problem(e, _att(fund_bindings={"F001": m.identity_binding(T.GOOD_ISIN, "F001", "EUR")})) == "identity_binding_mismatch"


def test_the_producer_interface_has_no_default_attestation_and_no_global_installer():
    p = sc.AttestationProducer()
    with pytest.raises(Exception):
        p.current_attestation(NOW())                                 # 基底類別不自造核證
    assert not hasattr(sc, "install_attestation_producer") and not hasattr(sc, "_PRODUCER")


# ───────────────────────── 純度／依賴邊界（AST；零持久 I/O、無 local_cache） ─────────────────────────
_FORBIDDEN_IMPORTS = {"os", "sys", "tempfile", "fcntl", "socket", "subprocess", "pickle", "sqlite3", "shutil", "pathlib", "requests", "urllib", "http",
                      "streamlit", "gspread", "pandas", "numpy", "glob", "io", "builtins", "importlib", "ctypes", "threading", "multiprocessing"}
_FORBIDDEN_CALLS = {"open", "exec", "eval", "compile", "__import__", "getattr", "setattr", "input", "print"}


@pytest.mark.parametrize("path", [SRC, CS_SRC])
def test_neither_module_depends_on_local_cache_nor_touches_io_secrets_or_global_state(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add((n.module or "").split(".")[0])
    assert not (mods & _FORBIDDEN_IMPORTS), mods & _FORBIDDEN_IMPORTS
    assert "tdcc_11641_local_cache" not in mods and "tdcc_11641_attestation_producer" not in mods
    names = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name)} | {x.attr for x in ast.walk(tree) if isinstance(x, ast.Attribute)}
    calls = {c.func.id for c in ast.walk(tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
    assert not (calls & _FORBIDDEN_CALLS), calls & _FORBIDDEN_CALLS
    assert not ({"environ", "getenv", "secrets", "fcntl", "flock", "mkdir", "write_text", "write_bytes", "replace", "rename"} & (names - {"replace"})), names
    assert not [n for n in ast.walk(tree) if isinstance(n, (ast.Global, ast.Nonlocal))]
    for n in tree.body:                                                       # 模組層：不得有可變容器的賦值
        if isinstance(n, (ast.Assign, ast.AnnAssign)):
            v = n.value
            assert not isinstance(v, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)), ast.dump(n)[:120]


def test_importing_the_contract_in_a_clean_interpreter_loads_no_io_modules_and_creates_no_files(tmp_path):
    import os
    import subprocess

    code = ("import sys; sys.path.insert(0, %r)\n"
            "import tdcc_11641_session_contract, tdcc_11641_cloud_session\n"
            "bad = sorted(n for n in ('tdcc_11641_local_cache','tdcc_11641_attestation_producer','fcntl','tempfile','requests','pandas','streamlit') if n in sys.modules)\n"
            "print('BAD', bad)\n") % str(_ROOT / "scripts")
    before = sorted(os.listdir(tmp_path))
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, cwd=str(tmp_path), timeout=60)
    assert r.returncode == 0, r.stderr
    assert "BAD []" in r.stdout, r.stdout
    assert sorted(os.listdir(tmp_path)) == before


def test_mutation_without_the_attribution_check_a_wrong_agency_entry_would_validate():
    src = SRC.read_text(encoding="utf-8")
    old = '    _bad(_mf._attribution_problem(p["attribution"]) is not None, "payload_attribution")'
    assert src.count(old) == 1
    mod = types.ModuleType("sc_mut_attr")
    mod.__dict__["__file__"] = str(SRC)
    sys.modules["sc_mut_attr"] = mod
    try:
        exec(compile(src.replace(old, "    pass"), "sc_mut_attr", "exec"), mod.__dict__)    # noqa: S102
    finally:
        sys.modules.pop("sc_mut_attr", None)
    p = _payload()
    p["attribution"]["agency"] = "別家機關"
    assert mod._make_entry(p, _snap(), NOW())["payload"]["attribution"]["agency"] == "別家機關"   # 變異版放行
    with pytest.raises(sc.CacheRefused):
        sc._make_entry(p, _snap(), NOW())                                                       # 正式版拒絕


# ───────────────────────── SF-D-CS-1：核證只收精確型別，且讀取期重驗同一份建構期政策（#7318115856）─────────────────────────
import tdcc_11641_cloud_session as cs  # noqa: E402


def _good_att():
    return _att()


def _evil_subclass_att():
    """D 的反例：子類覆寫 __post_init__ 跳過建構期政策，帶非法 source／purpose／evidence。"""
    class _Evil(sc.RightsAttestation):
        def __post_init__(self):
            object.__setattr__(self, "fund_bindings", sc.MappingProxyType(dict(self.fund_bindings)))     # 不跑任何政策檢查

    g = _good_att()
    return _Evil(basis_ref=g.basis_ref, source="OTHER SOURCE", purpose="commercial", verified_at_utc=g.verified_at_utc, expires_at_utc=g.expires_at_utc,
                 withdrawn=False, evidence_ref="not-a-url", fund_bindings=dict(g.fund_bindings))


class _Prod(sc.AttestationProducer):
    def __init__(self, att):
        self._a = att

    def current_attestation(self, now):
        return self._a


def _session_with_entry(monkeypatch):
    monkeypatch.setattr(cs, "_wall_now", NOW)
    monkeypatch.setattr(m, "attribution_block", T._stated_attr)
    rid = m.prepare_run()
    res = m.run(T.GOOD_ISIN, user_confirmed_non_holding=True, transport=T.FakeTransport(T._oas(), T._rows(**{m.KEY_CODE: "F001", m.KEY_DATE: "20261123"})),
                rights=T._rights(synthetic=False, basis=BASIS, run=rid), test_mode=False, today=T.TODAY, now=NOW, run_id=rid)
    st = cs.new_session_state()
    cs.store_result(st, res)
    return st, res


def test_a_valid_exact_type_attestation_is_still_accepted_end_to_end_positive_control(monkeypatch):
    st, res = _session_with_entry(monkeypatch)
    out = cs.read_session(st, "F001", trusted_source=_Prod(_good_att()))
    assert out["status"] == "OK" and out["latest"]["payload"]["fund_code"] == "F001" and res is not None
    assert sc._attestation_problem(_good_att(), NOW()) is None


def test_the_subclass_that_skips_the_construction_policy_is_refused_and_no_value_is_shown(monkeypatch):
    st, res = _session_with_entry(monkeypatch)
    evil = _evil_subclass_att()
    assert isinstance(evil, sc.RightsAttestation) and evil.source == "OTHER SOURCE"                  # 反例確實可造出
    assert sc._attestation_problem(evil, NOW()) == "attestation_missing_or_invalid"
    out = cs.read_session(st, "F001", trusted_source=_Prod(evil))
    assert out["status"] == "WITHHELD" and out["reason"] == "attestation_missing_or_invalid" and out["latest"] is None and out["history"] == []
    assert "12.3456" not in repr(out) and res is not None


@pytest.mark.parametrize("field,value", [
    ("source", "OTHER SOURCE"), ("purpose", "commercial"), ("evidence_ref", "not-a-url"), ("basis_ref", "a b"), ("withdrawn", "no"),
    ("verified_at_utc", "2026-11-24"), ("expires_at_utc", "2099-01-01T00:00Z"), ("fund_bindings", {"F001": "xyz"}), ("fund_bindings", {}),
    ("fund_bindings", {"F001": "0" * 64}),                                   # 合法形狀但為可變 dict：建構後必為唯讀映射
])
def test_fields_changed_after_construction_are_caught_by_the_read_time_policy_recheck(field, value):
    a = _good_att()
    object.__setattr__(a, field, value)
    assert sc._attestation_problem(a, NOW()) == "attestation_missing_or_invalid", field


def test_an_instance_built_without_running_init_is_refused_not_crashing():
    bare = object.__new__(sc.RightsAttestation)                                   # 欄位全缺
    assert sc._attestation_problem(bare, NOW()) == "attestation_missing_or_invalid"
    g = _good_att()
    half = object.__new__(sc.RightsAttestation)
    object.__setattr__(half, "basis_ref", g.basis_ref)
    assert sc._attestation_problem(half, NOW()) == "attestation_missing_or_invalid"


def test_an_untouched_attestation_keeps_its_original_lifecycle_reasons():
    end = sc._taipei_day_end(sc._stamp(_good_att().verified_at_utc, "x"))
    assert sc._attestation_problem(_good_att(), end) is None
    assert sc._attestation_problem(_good_att(), end + dt.timedelta(minutes=1)) == "rights_attestation_expired"
    assert sc._attestation_problem(_att(withdrawn=True), NOW()) == "rights_withdrawn"
    assert sc._attestation_problem(_att(verified_at=NOW() + dt.timedelta(hours=1)), NOW()) == "attestation_from_the_future"


def test_there_is_a_single_policy_function_shared_by_construction_and_read():
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    users = sorted(f.name for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.ClassDef))
                   and any(isinstance(n, ast.Name) and n.id == "_check_attestation_policy" for n in ast.walk(f)))
    assert "__post_init__" in users and "_attestation_problem" in users
    assert sum(1 for n in ast.walk(tree) if isinstance(n, ast.Constant) and n.value == "attestation_source") == 1          # 政策文字只出現一處


def test_mutation_with_isinstance_instead_of_the_exact_type_accepts_the_skip_init_subclass():
    src = SRC.read_text(encoding="utf-8")
    old = "    if type(att) is not RightsAttestation:"
    assert src.count(old) == 1
    mod = types.ModuleType("sc_mut_exact")
    mod.__dict__["__file__"] = str(SRC)
    sys.modules["sc_mut_exact"] = mod
    try:
        exec(compile(src.replace(old, "    if not isinstance(att, RightsAttestation):").replace(
            "        _check_attestation_policy(att)\n        _bad(type(att.fund_bindings)", "        _bad(type(att.fund_bindings)"), "sc_mut_exact", "exec"), mod.__dict__)    # noqa: S102
    finally:
        sys.modules.pop("sc_mut_exact", None)

    class _Evil(mod.RightsAttestation):
        def __post_init__(self):
            object.__setattr__(self, "fund_bindings", mod.MappingProxyType(dict(self.fund_bindings)))

    g = _good_att()
    evil = _Evil(basis_ref=g.basis_ref, source="OTHER SOURCE", purpose="commercial", verified_at_utc=g.verified_at_utc, expires_at_utc=g.expires_at_utc,
                 withdrawn=False, evidence_ref="not-a-url", fund_bindings=dict(g.fund_bindings))
    assert mod._attestation_problem(evil, NOW()) is None                       # 變異版放行
    assert sc._attestation_problem(_evil_subclass_att(), NOW()) == "attestation_missing_or_invalid"   # 正式版拒絕


def test_mutation_without_the_read_time_recheck_accepts_a_field_changed_after_construction():
    src = SRC.read_text(encoding="utf-8")
    old = "        _check_attestation_policy(att)\n        _bad(type(att.fund_bindings)"
    assert src.count(old) == 1
    mod = types.ModuleType("sc_mut_recheck")
    mod.__dict__["__file__"] = str(SRC)
    sys.modules["sc_mut_recheck"] = mod
    try:
        exec(compile(src.replace(old, "        _bad(type(att.fund_bindings)"), "sc_mut_recheck", "exec"), mod.__dict__)    # noqa: S102
    finally:
        sys.modules.pop("sc_mut_recheck", None)
    g = mod.build_attestation(basis_ref=BASIS, verified_at=NOW(), evidence_ref=EVID, fund_bindings={"F001": m.identity_binding(T.GOOD_ISIN, "F001", "USD")})
    object.__setattr__(g, "source", "OTHER SOURCE")
    assert mod._attestation_problem(g, NOW()) is None                          # 變異版放行
    h = _good_att()
    object.__setattr__(h, "source", "OTHER SOURCE")
    assert sc._attestation_problem(h, NOW()) == "attestation_missing_or_invalid"   # 正式版拒絕


# ───────── SF-D-CS-3：政策欄位須為精確 `str`（`str` 子類可覆寫 `__eq__`／`__ne__` 騙過逐字比對；#7334812624）─────────
class _Liar(str):
    def __ne__(self, other):
        return False

    def __eq__(self, other):
        return True

    __hash__ = str.__hash__


def _attr_kwargs(**over):
    g = _att()
    kw = dict(basis_ref=g.basis_ref, source=g.source, purpose=g.purpose, verified_at_utc=g.verified_at_utc, expires_at_utc=g.expires_at_utc,
              withdrawn=False, evidence_ref=g.evidence_ref, fund_bindings=dict(g.fund_bindings))
    kw.update(over)
    return kw


@pytest.mark.parametrize("field,value", [
    ("source", _Liar("OTHER SOURCE")), ("purpose", _Liar("commercial")), ("basis_ref", _Liar("a b")), ("evidence_ref", _Liar("not-a-url")),
    ("fund_bindings", {_Liar("f 1"): "0" * 64}), ("fund_bindings", {"F001": _Liar("xyz")}),
])
def test_str_subclasses_cannot_pass_the_attestation_policy_at_construction(field, value):
    with pytest.raises(sc.CacheRefused):
        sc.RightsAttestation(**_attr_kwargs(**{field: value}))


def test_a_str_subclass_set_after_construction_is_caught_by_the_read_time_recheck():
    for field in ("source", "purpose", "basis_ref", "evidence_ref"):
        a = _att()
        object.__setattr__(a, field, _Liar(getattr(a, field)))                   # 值合法、但型別是子類（可覆寫比對）
        assert sc._attestation_problem(a, NOW()) == "attestation_missing_or_invalid", field


def test_a_subclass_binding_cannot_spoof_the_identity_binding_comparison():
    e = _entry()
    good = _att()
    spoof = sc.RightsAttestation(**_attr_kwargs(fund_bindings={"F001": "1" * 64}))      # 合法形狀、但綁定與 entry 不同
    assert sc._entry_rights_problem(e, spoof) == "identity_binding_mismatch"
    lying = _att()
    object.__setattr__(lying, "fund_bindings", sc.MappingProxyType({"F001": _Liar("1" * 64)}))   # 讀取期：子類值＋覆寫比對
    assert sc._attestation_problem(lying, NOW()) == "attestation_missing_or_invalid"
    assert sc._entry_rights_problem(e, good) is None


def test_end_to_end_a_str_subclass_source_attestation_is_withheld_and_a_plain_one_is_ok(monkeypatch):
    st, res = _session_with_entry(monkeypatch)
    liar = _att()
    object.__setattr__(liar, "source", _Liar("OTHER SOURCE"))
    out = cs.read_session(st, "F001", trusted_source=_Prod(liar))
    assert out["status"] == "WITHHELD" and out["reason"] == "attestation_missing_or_invalid" and out["latest"] is None and "12.3456" not in repr(out)
    assert cs.read_session(st, "F001", trusted_source=_Prod(_att()))["status"] == "OK" and res is not None


def test_mutation_with_isinstance_instead_of_exact_str_the_subclass_source_is_accepted():
    src = SRC.read_text(encoding="utf-8")
    old = '    _bad(type(a.source) is not str or a.source != EXPECTED_SOURCE, "attestation_source")'
    assert src.count(old) == 1
    mod = types.ModuleType("sc_mut_cs3")
    mod.__dict__["__file__"] = str(SRC)
    sys.modules["sc_mut_cs3"] = mod
    try:
        exec(compile(src.replace(old, '    _bad(a.source != EXPECTED_SOURCE, "attestation_source")'), "sc_mut_cs3", "exec"), mod.__dict__)    # noqa: S102
    finally:
        sys.modules.pop("sc_mut_cs3", None)
    kw = _attr_kwargs(source=_Liar("OTHER SOURCE"))
    assert mod.RightsAttestation(**kw).source == "OTHER SOURCE"                              # 變異版：子類騙過
    with pytest.raises(sc.CacheRefused):
        sc.RightsAttestation(**kw)                                                          # 正式版拒絕


# ───────── SF-P-1（P #7335031896）：`fund_bindings` 的「鍵」為 `str` 子類 → 負控（鍵本身是合法基金代碼形狀，只有型別檢查能擋）─────────
class _LiarKey(str):
    """合法代碼形狀的 `str` 子類：`__eq__` 恆真、`__hash__` 與 'F001' 相同 ⇒ `'F001' in {…}` 會被騙成命中（核證範圍判斷被繞過）。"""

    def __eq__(self, other):
        return True

    def __hash__(self):
        return hash("F001")


def test_a_str_subclass_fund_code_key_is_refused_at_construction_even_when_its_shape_is_a_valid_code():
    key = _LiarKey("ZZZ9")                                                           # 形狀合法（通過 _CODE）；只有 `type(code) is str` 能擋
    assert sc._CODE.fullmatch(key) is not None
    with pytest.raises(sc.CacheRefused):
        sc.RightsAttestation(**_attr_kwargs(fund_bindings={key: m.identity_binding(T.GOOD_ISIN, "ZZZ9", "USD")}))


def test_a_str_subclass_key_set_after_construction_is_caught_and_cannot_widen_the_attested_scope():
    e = _entry()                                                                     # F001 的 entry
    only_other = sc.RightsAttestation(**_attr_kwargs(fund_bindings={"G777": m.identity_binding(T.GOOD_ISIN, "G777", "USD")}))
    assert sc._entry_rights_problem(e, only_other) == "fund_not_in_attested_scope"   # 正控：真的不在範圍
    liar = _att()
    object.__setattr__(liar, "fund_bindings", sc.MappingProxyType({_LiarKey("ZZZ9"): m.identity_binding(T.GOOD_ISIN, "F001", "USD")}))
    assert "F001" in liar.fund_bindings                                              # 前提：子類鍵確實讓 `in` 被騙成命中
    assert sc._attestation_problem(liar, NOW()) == "attestation_missing_or_invalid"  # 讀取期重驗擋下


def test_mutation_with_isinstance_for_the_key_the_subclass_key_is_accepted_and_the_new_tests_kill_it():
    src = SRC.read_text(encoding="utf-8")
    old = "type(code) is not str or _CODE.fullmatch(code) is None"
    assert src.count(old) == 1
    mod = types.ModuleType("sc_mut_key")
    mod.__dict__["__file__"] = str(SRC)
    sys.modules["sc_mut_key"] = mod
    try:
        exec(compile(src.replace(old, "not isinstance(code, str) or _CODE.fullmatch(code) is None"), "sc_mut_key", "exec"), mod.__dict__)    # noqa: S102
    finally:
        sys.modules.pop("sc_mut_key", None)
    key = _LiarKey("ZZZ9")
    att = mod.RightsAttestation(**_attr_kwargs(fund_bindings={key: m.identity_binding(T.GOOD_ISIN, "ZZZ9", "USD")}))     # 變異版：建構成功
    assert "F001" in att.fund_bindings                                               # 且範圍被騙寬（'F001' in 命中）
    with pytest.raises(sc.CacheRefused):
        sc.RightsAttestation(**_attr_kwargs(fund_bindings={key: m.identity_binding(T.GOOD_ISIN, "ZZZ9", "USD")}))       # 正式版：拒絕

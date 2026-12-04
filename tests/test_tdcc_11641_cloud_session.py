# -*- coding: utf-8 -*-
"""TDCC 11641 Cloud 單一 session 記憶體暫存候選的離線測試（B｜M2；r127）。

合成資料；全檔 autouse 封鎖 socket；牆鐘以 monkeypatch 固定；不含真 ISIN／NAV／基金名稱／授權敏感值；不寫任何檔案（測試只檢查『沒有新檔』）。
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import os
import socket
import sys
import types
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "scripts"))
import tdcc_11641_cloud_session as cs  # noqa: E402
import tdcc_11641_min_fetch as m  # noqa: E402
import tdcc_11641_session_contract as lc  # noqa: E402  （單一權威純契約；別名沿用 lc 以保持測試原貌；**不依賴 local_cache、不依賴其測試夾具**）
import test_tdcc_11641_min_fetch as T  # noqa: E402  （只借用 FakeTransport／_oas／_rows／_rights／_stated_attr／GOOD_ISIN 等合成輔助）

SRC = _ROOT / "scripts" / "tdcc_11641_cloud_session.py"
NOW = T.NOW
TODAY = T.TODAY
BASIS = "TEST-BASIS"
EVIDENCE = "https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-1"


class TC:                                                                              # 本檔自備的合成輔助（取代舊 local_cache 測試夾具）
    T = T
    NOW = staticmethod(NOW)
    TODAY = TODAY
    BASIS = BASIS

    @staticmethod
    def _rel(monkeypatch, *, nav="12.3456", date="20261123", code="F001", basis=BASIS):
        """真實模式、權利完整、顯名已載明的放行 `Result`（記憶體內合成）。呼叫端須持有至用完（弱引用封印）。"""
        monkeypatch.setattr(m, "attribution_block", T._stated_attr)
        rid = m.prepare_run()
        res = m.run(T.GOOD_ISIN, user_confirmed_non_holding=True,
                    transport=T.FakeTransport(T._oas(), T._rows(**{m.KEY_NAV: nav, m.KEY_DATE: date, m.KEY_CODE: code})),
                    rights=T._rights(synthetic=False, basis=basis, run=rid), test_mode=False, today=TODAY, now=NOW, run_id=rid)
        assert res.value_released is True
        return res

    @staticmethod
    def _binding(code="F001", isin=T.GOOD_ISIN, ccy="USD"):
        return m.identity_binding(isin, code, ccy)

    @staticmethod
    def _att(*, basis=BASIS, verified=None, codes=("F001", "G777"), withdrawn=False, expires=None, bindings=None):
        """獨立權利核證輸入（測試用）：核證於 NOW，預設到核證日（Asia/Taipei）當日結束。"""
        return lc.build_attestation(basis_ref=basis, verified_at=verified or NOW(), evidence_ref=EVIDENCE, withdrawn=withdrawn, expires_at=expires,
                                    fund_bindings=bindings if bindings is not None else {c: TC._binding(c) for c in codes})
_MP = None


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
    global _MP
    _MP = monkeypatch
    monkeypatch.setattr(cs, "_wall_now", NOW)
    yield
    for reg in (m._NONCES, m._SEALED):
        reg.clear()
    m._DEAD.clear()


def _src(att=None, mod=None):
    mod = mod or lc
    a = att if att is not None else TC._att(verified=NOW())
    if mod is not lc and isinstance(a, lc.RightsAttestation):
        a = mod.RightsAttestation(**vars(a))

    class _P(mod.AttestationProducer):
        def current_attestation(self, now):
            return a

    return _P()


def _put(monkeypatch, state, **kw):
    return cs.store_result(state, TC._rel(monkeypatch, **kw))


def _set_wall(t):
    _MP.setattr(cs, "_wall_now", lambda: t)


def _mutant(pairs, name):
    src = SRC.read_text(encoding="utf-8")
    for old, new in pairs:
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    mod = types.ModuleType(name)
    mod.__dict__["__file__"] = str(SRC)
    sys.modules[name] = mod
    try:
        exec(compile(src, name, "exec"), mod.__dict__)                # noqa: S102
    finally:
        sys.modules.pop(name, None)
    return mod


# ───────────────────────── 正控與形狀相容 ─────────────────────────
def test_positive_control_store_then_read_with_an_independent_source(monkeypatch):
    st = cs.new_session_state()
    info = _put(monkeypatch, st)
    assert info == {"fund_code_stored": True, "became_latest": True, "duplicate": False, "history_len": 1}
    out = cs.read_session(st, "F001", trusted_source=_src())
    assert out["status"] == "OK" and out["reason"] is None and out["freshness"]["band"] in ("FRESH", "AGING")
    for e in [out["latest"], *out["history"]]:
        assert e["rights_snapshot"]["decisions"] == {"display": True, "derive": False, "ai": False}        # R3／R4 恆 False
    assert set(out) == {"status", "reason", "latest", "history", "freshness", "history_withheld"}


def test_output_has_the_fixed_shape_and_every_served_entry_revalidates_with_the_contract(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st)
    out = cs.read_session(st, "F001", trusted_source=_src())
    assert set(out) == {"status", "reason", "latest", "history", "freshness", "history_withheld"} and out["status"] == "OK" and out["reason"] is None
    for e in [out["latest"], *out["history"]]:
        assert set(e) == lc.ENTRY_KEYS and set(e["payload"]) == lc.PAYLOAD_KEYS and set(e["rights_snapshot"]) == lc.SNAPSHOT_KEYS
        assert e["rights_snapshot"]["decisions"] == {"display": True, "derive": False, "ai": False}        # R3／R4 恆 False
        lc._validate_entry(e)                                                                              # 輸出可被同一份契約重驗
    assert out["history_withheld"] == 0 and out["freshness"] is not None


def test_empty_new_session_and_restart_are_missing_not_zero(monkeypatch):
    st = cs.new_session_state()
    out = cs.read_session(st, "F001", trusted_source=_src())
    assert out["status"] == "MISSING" and out["latest"] is None and out["history"] == [] and out["freshness"] is None
    _put(monkeypatch, st)
    restarted = cs.new_session_state()                                                  # 重啟＝新狀態
    assert cs.read_session(restarted, "F001", trusted_source=_src())["status"] == "MISSING"
    assert cs.read_session(st, "G777", trusted_source=_src())["reason"] == "fund_not_in_session"


# ───────────────────────── 核證：沒有可信來源固定扣值 ─────────────────────────
def test_without_a_trusted_source_everything_is_withheld_and_nothing_leaks(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st)
    for bad in (None, TC._att(verified=NOW()), lambda now: TC._att(verified=NOW()), {"basis_ref": TC.BASIS}, object(), "x", True):
        out = cs.read_session(st, "F001", trusted_source=bad)
        assert out["status"] == "WITHHELD" and out["reason"] == "no_trusted_attestation_source"
        assert out["latest"] is None and "12.3456" not in json.dumps(out, default=str)
    assert cs.read_session(st, "F001")["reason"] == "no_trusted_attestation_source"


def test_a_failing_or_lying_source_withholds(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st)

    class Boom(lc.AttestationProducer):
        def current_attestation(self, now):
            raise RuntimeError("SECRET-LEAK-PROBE")

    out = cs.read_session(st, "F001", trusted_source=Boom())
    assert out["reason"] == "attestation_producer_failed" and "SECRET-LEAK-PROBE" not in json.dumps(out, default=str)
    for liar in (None, {"basis_ref": TC.BASIS}, "yes", 1, True):
        class Liar(lc.AttestationProducer):
            def current_attestation(self, now, _v=liar):
                return _v

        assert cs.read_session(st, "F001", trusted_source=Liar())["status"] == "WITHHELD"


def test_expired_withdrawn_future_scope_binding_and_basis_are_withheld(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st)
    cases = [(TC._att(verified=NOW(), withdrawn=True), "rights_withdrawn"),
             (TC._att(verified=NOW() + dt.timedelta(hours=3)), "attestation_from_the_future"),
             (TC._att(verified=NOW(), codes=("G777",)), "fund_not_in_attested_scope"),
             (TC._att(verified=NOW(), bindings={"F001": TC._binding("F001", isin="US0000000002")}), "identity_binding_mismatch"),
             (TC._att(verified=NOW(), basis="OTHER-BASIS"), "rights_not_current")]
    for att, why in cases:
        out = cs.read_session(st, "F001", trusted_source=_src(att))
        assert out["status"] == "WITHHELD" and out["reason"] == why and out["latest"] is None


# ───────────────────────── 時鐘／跨日／不重用權利 ─────────────────────────
def test_there_is_no_caller_clock_and_the_wall_clock_decides_rights_expiry(monkeypatch):
    import inspect

    assert "now" not in inspect.signature(cs.read_session).parameters and "now" not in inspect.signature(cs.store_result).parameters
    st = cs.new_session_state()
    _put(monkeypatch, st)
    att = TC._att(verified=NOW())                                                       # 只到核證日（Asia/Taipei）當日結束
    assert cs.read_session(st, "F001", trusted_source=_src(att))["status"] == "OK"
    _set_wall(lc._taipei_day_end(NOW()) - dt.timedelta(minutes=1))
    assert cs.read_session(st, "F001", trusted_source=_src(att))["status"] == "OK"     # 當日結束前仍有效
    _set_wall(lc._taipei_day_end(NOW()) + dt.timedelta(minutes=1))
    out = cs.read_session(st, "F001", trusted_source=_src(att))                         # 跨過台北日界：先清空整個狀態＝MISSING，而不是用舊核證／舊 NAV
    assert out["status"] == "MISSING" and out["reason"] == "session_state_expired_new_day" and out["latest"] is None


def test_crossing_the_taipei_day_boundary_purges_nav_and_rights_and_nothing_is_reused(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st)
    _set_wall(NOW() + dt.timedelta(days=1))
    assert cs.read_session(st, "F001", trusted_source=_src(TC._att(verified=NOW() + dt.timedelta(days=1))))["status"] == "MISSING"
    assert not st._funds and not st._conflicts                                          # 內部確實清空（不是只回 MISSING）
    _set_wall(NOW())                                                                    # 時鐘倒退（異常）也不會讓舊資料復活
    assert cs.read_session(st, "F001", trusted_source=_src())["status"] == "MISSING"


def test_each_read_asks_the_source_again_and_never_caches_a_rights_verdict(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st)
    calls = []

    class Counting(lc.AttestationProducer):
        def current_attestation(self, now):
            calls.append(now)
            return TC._att(verified=NOW()) if len(calls) == 1 else TC._att(verified=NOW(), withdrawn=True)

    src = Counting()
    assert cs.read_session(st, "F001", trusted_source=src)["status"] == "OK"
    assert cs.read_session(st, "F001", trusted_source=src)["reason"] == "rights_withdrawn"      # 撤回立即生效
    assert len(calls) == 2 and all(c == NOW() for c in calls)                                     # 來源拿到的是牆鐘


# ───────────────────────── 隔離：session／模組／持久 ─────────────────────────
def test_two_sessions_are_isolated_and_outputs_are_deep_copies(monkeypatch):
    a, b = cs.new_session_state(), cs.new_session_state()
    _put(monkeypatch, a)
    assert cs.read_session(b, "F001", trusted_source=_src())["status"] == "MISSING"
    out = cs.read_session(a, "F001", trusted_source=_src())
    out["latest"]["payload"]["nav"] = "999"
    out["latest"]["rights_snapshot"]["decisions"]["derive"] = True
    again = cs.read_session(a, "F001", trusted_source=_src())
    assert again["latest"]["payload"]["nav"] == "12.3456" and again["latest"]["rights_snapshot"]["decisions"]["derive"] is False
    cs.clear_session(a)
    assert cs.read_session(a, "F001", trusted_source=_src())["status"] == "MISSING"


def test_state_is_not_serializable_and_does_not_reveal_content(monkeypatch):
    import copy
    import pickle

    st = cs.new_session_state()
    _put(monkeypatch, st)
    assert repr(st) == "<SessionState>" and "12.3456" not in repr(st) and "F001" not in repr(st)
    for fn in (pickle.dumps, copy.deepcopy, copy.copy):
        with pytest.raises(TypeError):
            fn(st)
    for bad in (None, {}, "x", object()):
        with pytest.raises(cs.CloudRefused):
            cs.store_result(bad, TC._rel(monkeypatch))
        assert cs.read_session(bad, "F001", trusted_source=_src())["status"] == "INVALID"


def test_module_has_no_module_level_data_no_persistence_no_network_no_streamlit():
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not imported & {"streamlit", "requests", "urllib", "http", "socket", "ssl", "subprocess", "tempfile", "shutil", "pathlib", "pickle", "sqlite3", "gspread", "hmac",
                           "secrets", "base64", "threading"}, imported
    calls = {getattr(n.func, "attr", getattr(n.func, "id", "")) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert not calls & {"open", "write", "write_text", "write_bytes", "mkdir", "makedirs", "replace", "rename", "remove", "unlink", "chmod", "urlopen", "connect",
                        "install_attestation_producer", "cache_data", "cache_resource", "getenv"}, calls
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in ("environ", "getenv", "secrets", "session_state")]
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Global)]
    assert not [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and any(
        getattr(getattr(d, "func", d), "attr", getattr(getattr(d, "func", d), "id", "")) in ("cache_data", "cache_resource", "lru_cache", "cache") for d in n.decorator_list)]
    for n in tree.body:                                                                 # 模組層只允許：docstring／import／常數別名／函式／類別
        if isinstance(n, ast.Assign):
            assert all(isinstance(t, ast.Name) and (t.id.startswith("_") or t.id == "CloudRefused") for t in n.targets)
            assert not isinstance(n.value, (ast.Dict, ast.List, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)), ast.dump(n)
    for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        assert not any(isinstance(x, ast.Assert) for x in ast.walk(fn)), fn.name
    assert m.LIVE_ENABLED is False and "LIVE_ENABLED" not in SRC.read_text(encoding="utf-8").replace("`LIVE_ENABLED`（在", "")


def test_no_files_are_created_anywhere_the_process_can_see(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    before = sorted(os.listdir(tmp_path))
    st = cs.new_session_state()
    _put(monkeypatch, st)
    cs.read_session(st, "F001", trusted_source=_src())
    cs.read_session(st, "F001")
    cs.clear_session(st)
    assert sorted(os.listdir(tmp_path)) == before == []
    assert not hasattr(lc, "_PRODUCER") and not hasattr(lc, "install_attestation_producer")        # 契約模組沒有任何全域生產者機制


# ───────────────────────── 寫入守衛／衝突 ─────────────────────────
def test_only_the_sealed_original_result_is_accepted(monkeypatch):
    import copy

    st = cs.new_session_state()
    res = TC._rel(monkeypatch)
    for bad in ({"released": True}, None, copy.copy(res), types.SimpleNamespace(value_released=True)):
        with pytest.raises(cs.CloudRefused):
            cs.store_result(st, bad)
    assert not st._funds
    cs.store_result(st, res)
    assert list(st._funds) == ["F001"]


def test_same_day_conflict_is_marked_in_memory_and_never_picks_a_side(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st, nav="12.3456")
    with pytest.raises(cs.CloudRefused) as ei:
        _put(monkeypatch, st, nav="13.0000")
    assert ei.value.reason == "same_day_conflict" and st._conflicts == {"F001": {"2026-11-23": lc._fmt(NOW())}}
    out = cs.read_session(st, "F001", trusted_source=_src())
    assert out["status"] == "WITHHELD" and out["reason"] == "same_day_conflict" and "12.3456" not in json.dumps(out, default=str) and "13.0000" not in json.dumps(out, default=str)
    with pytest.raises(cs.CloudRefused) as e2:
        _put(monkeypatch, st, nav="12.3456")
    assert e2.value.reason == "same_day_conflict_marked"                                # 標記後連原值也不再收（不自動清除）


def test_duplicates_history_order_and_rights_renewal(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st, date="20261121", nav="11.0000")
    again = _put(monkeypatch, st, date="20261121", nav="11.0000")
    assert again["duplicate"] is True and again["history_len"] == 1
    new = _put(monkeypatch, st, date="20261123", nav="13.0000")
    assert new["became_latest"] is True and new["history_len"] == 2
    old = _put(monkeypatch, st, date="20261122", nav="12.0000")
    assert old["became_latest"] is False and old["history_len"] == 3
    out = cs.read_session(st, "F001", trusted_source=_src())
    assert [h["payload"]["nav_date"] for h in out["history"]] == ["2026-11-23", "2026-11-22", "2026-11-21"] and out["latest"]["payload"]["nav"] == "13.0000"
    renewed = _put(monkeypatch, st, date="20261121", nav="11.0000", basis="NEW-BASIS")
    assert renewed["duplicate"] is True and renewed["history_len"] == 3                  # 同值新依據＝只續證權利快照，資料與時間不變
    assert cs.read_session(st, "F001", trusted_source=_src(TC._att(verified=NOW(), basis="NEW-BASIS")))["reason"] == "rights_not_current"   # 最新值仍是舊依據：整體扣值
    out2 = cs.read_session(st, "F001", trusted_source=_src())
    assert out2["status"] == "OK" and [h["payload"]["nav_date"] for h in out2["history"]] == ["2026-11-23", "2026-11-22"] and out2["history_withheld"] == 1   # 已續證到新依據的那筆不顯示


def test_tampered_state_is_invalid_and_never_shows_a_value(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st)
    next(iter(st._funds["F001"].values()))["payload"]["fund_name"] = "tampered"           # 竄改（摘要不符）
    out = cs.read_session(st, "F001", trusted_source=_src())
    assert out["status"] == "INVALID" and out["latest"] is None and "12.3456" not in json.dumps(out, default=str)
    st2 = cs.new_session_state()
    _put(monkeypatch, st2)
    e = next(iter(st2._funds["F001"].values()))
    e["rights_snapshot"]["decisions"] = {"display": True, "derive": True, "ai": True}     # 狀態被改成可衍生／可進 AI
    e["payload_sha256"] = lc._digest(e)
    out2 = cs.read_session(st2, "F001", trusted_source=_src())
    assert out2["status"] == "OK" and out2["latest"]["rights_snapshot"]["decisions"] == {"display": True, "derive": False, "ai": False}   # 輸出仍強制 False


# ───────────────────────── 官方條款對應：顯名／來源範圍（2026-12-01 派工；離線合成）─────────────────────────
# 依據（只讀公開頁，非資料取得）：data.gov.tw 11641 公開中繼資料；政府資料開放授權條款第 1 版（第三條與附件：顯名＝機關、年份、
# 資料名稱／版本、授權聲明及 URL）。本段只驗『Cloud session 路徑端到端』：放行→暫存→讀出，不證明任何真實權利（R2 仍 UNKNOWN）。
T = TC.T
OGDL_URL = "https://data.gov.tw/license"
_UNSTATED = {"value": None, "stated": False, "reason": "x"}


def _release_with(monkeypatch, edit=None, *, oas=None):
    """用（可被修改的）顯名區塊／OAS 跑一次真實模式放行；回 Result（可能未放行）。"""
    def blk():
        a = T._stated_attr()
        if edit is not None:
            edit(a)
        return a

    monkeypatch.setattr(m, "attribution_block", blk)
    rid = m.prepare_run()
    return m.run(T.GOOD_ISIN, user_confirmed_non_holding=True,
                 transport=T.FakeTransport(oas if oas is not None else T._oas(),
                                           T._rows(**{m.KEY_NAV: "12.3456", m.KEY_DATE: "20261123", m.KEY_CODE: "F001"})),
                 rights=T._rights(synthetic=False, basis=TC.BASIS, run=rid), test_mode=False, today=TC.TODAY, now=NOW, run_id=rid)


def _store_and_read(res):
    st = cs.new_session_state()
    try:
        cs.store_result(st, res)
    except cs.CloudRefused as e:
        return st, None, str(e)
    return st, cs.read_session(st, "F001", trusted_source=_src()), None


def test_terms_the_served_attribution_carries_every_required_element_and_nothing_is_added(monkeypatch):
    res = _release_with(monkeypatch)
    assert res.value_released is True
    st, out, refused = _store_and_read(res)
    assert refused is None and out["status"] == "OK"
    a = out["latest"]["payload"]["attribution"]
    assert out["latest"]["payload"]["source"] == lc.EXPECTED_SOURCE == "TDCC OpenAPI／data.gov.tw 11641"
    assert "證券期貨局" in a["agency"] and "集中保管結算所" in a["source_org"]            # 機關（提供機關）與保管來源
    assert "11641" in a["dataset"] and a["dataset"].strip()                              # 資料集名稱＋編號
    assert a["license_statement"] == m.APPROVED_ATTRIBUTION_TEXT["license_statement"] and a["license_url"] == OGDL_URL   # 授權聲明（附件逐字）＋URL
    assert a["release_year"]["stated"] is True and a["dataset_version"]["stated"] is True   # 年份／版本由（合成）供應方值載明
    assert set(a) == set(m.attribution_block().keys()) == set(T._stated_attr().keys())     # 不多不少（不自創免責／修改標示欄）


def test_terms_the_real_unmodified_block_never_fabricates_year_or_version_and_so_nothing_is_displayed(monkeypatch):
    blk = m.attribution_block()
    for k in ("release_year", "dataset_version"):
        assert blk[k] == {"value": None, "stated": False, "reason": "not_stated_by_supplier"}          # 缺值不杜撰、不是 0／空字串／占位
    assert blk["metadata_updated_on"]["stated"] is False and blk["metadata_updated_on"]["value"] is None
    rid = m.prepare_run()                                                                  # 未改顯名區塊＝真實現況
    res = m.run(T.GOOD_ISIN, user_confirmed_non_holding=True, transport=T.FakeTransport(T._oas(), T._rows(**{m.KEY_CODE: "F001"})),
                rights=T._rights(synthetic=False, basis=TC.BASIS, run=rid), test_mode=False, today=TC.TODAY, now=NOW, run_id=rid)
    assert res.value_released is False and res.stop_reason == "attribution_not_stated"
    st, out, refused = _store_and_read(res)
    assert refused == "not_a_sealed_released_result"
    assert cs.read_session(st, "F001", trusted_source=_src())["status"] == "MISSING"


@pytest.mark.parametrize("name,edit,reason", [
    ("授權 URL 不是官方條款頁", lambda a: a.__setitem__("license_url", "https://example.com/license"), "attribution_malformed"),
    ("授權聲明空白", lambda a: a.__setitem__("license_statement", "  "), "attribution_malformed"),
    ("授權聲明寫成『未載明』", lambda a: a.__setitem__("license_statement", "未載明"), "attribution_malformed"),
    ("機關空白", lambda a: a.__setitem__("agency", ""), "attribution_malformed"),
    ("保管來源空白", lambda a: a.__setitem__("source_org", None), "attribution_malformed"),
    ("資料集名稱空白", lambda a: a.__setitem__("dataset", ""), "attribution_malformed"),
    ("年份未載明", lambda a: a.__setitem__("release_year", dict(_UNSTATED)), "attribution_not_stated"),
    ("版本未載明", lambda a: a.__setitem__("dataset_version", dict(_UNSTATED)), "attribution_not_stated"),
    ("年份宣稱已載明卻無值", lambda a: a.__setitem__("release_year", {"value": None, "stated": True, "reason": "x"}), "attribution_malformed"),
    ("年份不是四位西元年", lambda a: a.__setitem__("release_year", {"value": "113", "stated": True, "reason": "x"}), "attribution_malformed"),
    ("年份以詮釋資料更新日冒充", lambda a: a.update(release_year={"value": "2024", "stated": True, "reason": "x"},
                                                 metadata_updated_on={"value": "2024", "stated": True, "reason": "x"}), "attribution_substituted"),
    ("版本以詮釋資料更新日冒充", lambda a: a.update(dataset_version={"value": "2024-06-25", "stated": True, "reason": "x"},
                                                 metadata_updated_on={"value": "2024-06-25", "stated": True, "reason": "x"}), "attribution_substituted"),
])
def test_terms_missing_or_malformed_attribution_is_never_released_stored_or_displayed(monkeypatch, name, edit, reason):
    res = _release_with(monkeypatch, edit)
    assert res.value_released is False and res.stop_reason == reason, name
    st, out, refused = _store_and_read(res)
    assert out is None and refused == "not_a_sealed_released_result" and not st._funds
    assert cs.read_session(st, "F001", trusted_source=_src())["status"] == "MISSING"


def test_terms_a_result_for_another_dataset_or_endpoint_is_never_released(monkeypatch):
    other_ref = T._oas(op=T._op(refs=("https://data.gov.tw/dataset/99999",)))                   # 唯一引用的是別的資料集
    two_refs = T._oas(op=T._op(refs=("https://data.gov.tw/dataset/11641", "https://data.gov.tw/dataset/99999")))   # 同時引用兩個
    no_ref = T._oas(op=T._op(refs=("境外基金淨值",)))                                           # 沒有明示引用 11641
    other_host = T._oas(servers=[{"url": "https://evil.example.com"}])                          # 不同端點
    for oas in (other_ref, two_refs, no_ref, other_host):
        res = _release_with(monkeypatch, None, oas=oas)
        assert res.value_released is False and res.binding != "unique_11641"
        st, out, refused = _store_and_read(res)
        assert out is None and refused == "not_a_sealed_released_result" and not st._funds


def test_terms_a_state_whose_source_or_attribution_is_altered_after_storing_is_invalid_and_shows_no_value(monkeypatch):
    for tamper in (lambda p: p.__setitem__("source", "其他來源／data.gov.tw 99999"),
                   lambda p: p["attribution"].__setitem__("license_url", "https://example.com/license"),
                   lambda p: p["attribution"].__setitem__("release_year", dict(_UNSTATED)),
                   lambda p: p["attribution"].__setitem__("dataset_version", {"value": "n/a", "stated": True, "reason": "x"}),
                   lambda p: p.pop("attribution")):
        st = cs.new_session_state()
        _put(monkeypatch, st)
        e = next(iter(st._funds["F001"].values()))
        tamper(e["payload"])
        e["payload_sha256"] = lc._digest(e)                         # 連摘要一起重算（摘要只防損毀，不是簽章）：仍須被『內容驗證』擋下
        out = cs.read_session(st, "F001", trusted_source=_src())
        assert out["status"] == "INVALID" and out["latest"] is None and "12.3456" not in json.dumps(out, default=str)


def test_terms_withdrawn_or_unscoped_rights_withhold_even_when_attribution_is_complete(monkeypatch):
    st = cs.new_session_state()
    _put(monkeypatch, st)
    for att, why in ((TC._att(verified=NOW(), withdrawn=True), "rights_withdrawn"),
                     (TC._att(verified=NOW(), codes=("G777",)), "fund_not_in_attested_scope")):
        out = cs.read_session(st, "F001", trusted_source=_src(att))
        assert out["status"] == "WITHHELD" and out["reason"] == why and out["latest"] is None
        assert "12.3456" not in json.dumps(out, default=str)


# data.gov.tw/license 附件「顯名聲明」逐字（G #7309258101 §2 所引；本檔另鎖三個關鍵片段）。
_ATTACHMENT_STATEMENT = "此開放資料依政府資料開放授權條款 (Open Government Data License) 進行公眾釋出，使用者於遵守本條款各項規定之前提下，得利用之。"


def test_terms_the_license_statement_is_the_attachment_text_verbatim_and_claims_no_version():
    st = m.APPROVED_ATTRIBUTION_TEXT["license_statement"]
    assert st == _ATTACHMENT_STATEMENT
    for frag in ("Open Government Data License", "進行公眾釋出", "得利用之"):
        assert frag in st
    assert "第1版" not in st and "第 1 版" not in st and "版" not in st          # 版本不併入本句、不冒稱；版本由結構化欄位另載
    assert m.attribution_block()["license_statement"] == st


def test_terms_a_str_subclass_cannot_pass_the_content_comparison_or_the_url_check():
    class _Liar(str):
        def __ne__(self, other):
            return False

        def __eq__(self, other):
            return True

        __hash__ = str.__hash__

    for k in ("agency", "source_org", "dataset", "license_statement"):
        a = dict(T._stated_attr())
        a[k] = _Liar("別家機關")
        assert m._attribution_problem(a) == "attribution_malformed", k
    a = dict(T._stated_attr())
    a["license_url"] = _Liar("https://example.com/license")
    assert m._attribution_problem(a) == "attribution_malformed"


def test_terms_the_official_text_is_a_read_only_literal_and_not_derived_from_a_replaceable_function(monkeypatch):
    off = m.APPROVED_ATTRIBUTION_TEXT
    assert set(off) == {"license_statement", "agency", "source_org", "dataset"}
    with pytest.raises(TypeError):
        off["agency"] = "x"                                             # 唯讀
    assert "證券期貨局" in off["agency"] and "集中保管結算所" in off["source_org"] and "11641" in off["dataset"] and off["license_statement"] == _ATTACHMENT_STATEMENT
    # 即使有人把 attribution_block 換成回傳『別家』的函式，比對基準仍是固定常量：換掉的內容被擋（上方參數化案例已走此路徑），
    # 且還原後的官方區塊逐字等於常量。
    monkeypatch.setattr(m, "attribution_block", T._ORIG_ATTRIBUTION_BLOCK)
    blk = m.attribution_block()
    assert all(blk[k] == off[k] for k in off)
    assert m._attribution_problem(T._stated_attr()) is None


def test_terms_a_non_string_or_whitespace_padded_text_is_not_accepted_as_official():
    base = T._stated_attr()
    for k in ("agency", "source_org", "dataset", "license_statement"):
        for bad in (m.APPROVED_ATTRIBUTION_TEXT[k] + " ", " " + m.APPROVED_ATTRIBUTION_TEXT[k], m.APPROVED_ATTRIBUTION_TEXT[k] + "。", ["x"], 123):
            a = dict(base)
            a[k] = bad
            assert m._attribution_problem(a) == "attribution_malformed", (k, bad)


# GAP-ATTR-CONTENT-1（總管 #7309215507 核准離線最小修正）：`m._attribution_problem` 對機關／保管來源／資料集名稱／授權聲明須與
# 核准之固定字面值（`m.APPROVED_ATTRIBUTION_TEXT`，唯讀）逐字相同；原 4 個 strict xfail 轉為正式負控。
@pytest.mark.parametrize("name,edit", [
    ("機關被換成別的機構", lambda a: a.__setitem__("agency", "某某股份有限公司")),
    ("資料集名稱指向別的資料集編號", lambda a: a.__setitem__("dataset", "境外基金淨值（data.gov.tw 99999）")),
    ("保管來源被換成別的機構", lambda a: a.__setitem__("source_org", "其他機構")),
    ("授權聲明寫成別版條款", lambda a: a.__setitem__("license_statement", "本資料依《政府資料開放授權條款－第2版》提供。")),
])
def test_terms_attribution_text_must_match_the_official_block_exactly(monkeypatch, name, edit):
    res = _release_with(monkeypatch, edit)
    assert res.value_released is False and res.stop_reason == "attribution_malformed", name
    st, out, refused = _store_and_read(res)
    assert out is None and refused == "not_a_sealed_released_result" and not st._funds


# ───────────────────────── 變異（拿掉守衛即放行；來源字串現編，不落盤）─────────────────────────
def test_mutation_without_the_day_roll_reuses_nav_and_rights_across_days(monkeypatch):
    mut = _mutant([('    if state._day is not None and state._day != today:', '    if False:')], "mut_cs_day")
    nxt = NOW() + dt.timedelta(days=1, hours=1)
    att = TC._att(verified=nxt)
    monkeypatch.setattr(mut, "_wall_now", NOW)
    st = mut.new_session_state()
    mut.store_result(st, TC._rel(monkeypatch))
    monkeypatch.setattr(mut, "_wall_now", lambda: nxt)
    assert mut.read_session(st, "F001", trusted_source=_src(att))["status"] == "OK"        # 變異版：前一日的 NAV 在隔日仍被顯示
    good = cs.new_session_state()
    cs.store_result(good, TC._rel(monkeypatch))
    _set_wall(nxt)
    assert cs.read_session(good, "F001", trusted_source=_src(att))["status"] == "MISSING"


def test_mutation_without_the_trusted_source_guard_shows_values_with_no_attestation(monkeypatch):
    mut = _mutant([('        if not isinstance(trusted_source, _lc.AttestationProducer):\n            return out("WITHHELD", "no_trusted_attestation_source")\n', '        trusted_source = trusted_source or _lc.AttestationProducer()\n')], "mut_cs_src")
    monkeypatch.setattr(mut, "_wall_now", NOW)
    st = mut.new_session_state()
    mut.store_result(st, TC._rel(monkeypatch))
    out = mut.read_session(st, "F001")                                                   # 沒有來源：變異版不再是固定扣值
    assert out["reason"] != "no_trusted_attestation_source"
    good = cs.new_session_state()
    _put(monkeypatch, good)
    assert cs.read_session(good, "F001")["reason"] == "no_trusted_attestation_source"


def test_mutation_without_the_conflict_marker_picks_a_side(monkeypatch):
    mut = _mutant([('                state._conflicts.setdefault(code, {})[nav_date] = _lc._fmt(wall)                 # 非值標記；不默選\n', "")], "mut_cs_conf")
    monkeypatch.setattr(mut, "_wall_now", NOW)
    st = mut.new_session_state()
    mut.store_result(st, TC._rel(monkeypatch, nav="12.3456"))
    with pytest.raises(cs.CloudRefused):
        mut.store_result(st, TC._rel(monkeypatch, nav="13.0000"))
    assert mut.read_session(st, "F001", trusted_source=_src())["status"] == "OK"         # 變異版：衝突後仍顯示（沒有標記＝默選舊值）
    st2 = cs.new_session_state()
    _put(monkeypatch, st2, nav="12.3456")
    with pytest.raises(cs.CloudRefused):
        _put(monkeypatch, st2, nav="13.0000")
    assert cs.read_session(st2, "F001", trusted_source=_src())["reason"] == "same_day_conflict"


def test_mutation_without_the_attestation_problem_check_shows_withdrawn_rights(monkeypatch):
    mut = _mutant([('        problem = _lc._attestation_problem(attestation, wall)\n        if problem is not None:\n            return out("WITHHELD", problem)\n', "")], "mut_cs_att")
    monkeypatch.setattr(mut, "_wall_now", NOW)
    st = mut.new_session_state()
    mut.store_result(st, TC._rel(monkeypatch))
    withdrawn = TC._att(verified=NOW(), withdrawn=True)
    assert mut.read_session(st, "F001", trusted_source=_src(withdrawn))["status"] == "OK"
    good = cs.new_session_state()
    _put(monkeypatch, good)
    assert cs.read_session(good, "F001", trusted_source=_src(withdrawn))["reason"] == "rights_withdrawn"

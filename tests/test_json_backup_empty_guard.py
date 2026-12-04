"""JSON 備份還原：空備份（空表頭範本／零基金零帳本零方案）不得清空現有資料。

合成輸入、不讀任何真實私人資料、不連網。
"""
from __future__ import annotations

import copy
import json

import pytest

from ui.helpers.io.json_backup import restore_from_json_bytes

_EMPTY = {"schema_version": "1.0", "portfolio_funds": [], "t7_ledgers": {},
          "t7_scenarios": [], "active_policy_id": "", "policy_sheet_id": ""}


def _raw(d: dict) -> bytes:
    return json.dumps(d).encode("utf-8")


def _ss_with(**kw) -> dict:
    base = {"portfolio_funds": [], "t7_ledgers": {}, "t7_scenarios": [],
            "policy_sheet_id": "SID", "active_policy_id": "P9",
            "_t7_auto_restore_done": True}
    base.update(kw)
    return base


@pytest.mark.parametrize("field,value", [
    ("portfolio_funds", [{"code": "TESTX1", "name": "合成基金", "invest_twd": 1}]),
    ("t7_ledgers", {"P1::TESTX1": {"pk": "P1::TESTX1"}}),
    ("t7_scenarios", ["S1"]),
])
def test_空備份遇任一項現有資料_拒收且session全不變(field, value):
    ss = _ss_with(**{field: value})
    before = copy.deepcopy(ss)
    r = restore_from_json_bytes(_raw(_EMPTY), ss)
    assert r["ok"] is False and r["n_funds"] == 0 and r["n_ledgers"] == 0
    assert "已拒收" in r["error"] and "未變動" in r["error"]
    assert ss == before          # 含旗標 _t7_auto_restore_done 與 sheet/policy id 都不動


def test_缺欄位的零資料備份_同樣拒收():
    ss = _ss_with(portfolio_funds=[{"code": "TESTX1"}])
    before = copy.deepcopy(ss)
    r = restore_from_json_bytes(_raw({"portfolio_funds": None}), ss)
    assert r["ok"] is False and ss == before


def test_空備份遇空session_維持原行為_ok零筆():
    ss = _ss_with()
    r = restore_from_json_bytes(_raw(_EMPTY), ss)
    assert r["ok"] is True and r["n_funds"] == 0 and r["n_ledgers"] == 0


def test_正常非空備份_仍可覆蓋非空session():
    ss = _ss_with(portfolio_funds=[{"code": "OLD"}], t7_scenarios=["old"])
    payload = dict(_EMPTY, portfolio_funds=[
        {"code": "TESTX2", "name": "新", "invest_twd": 5}], t7_scenarios=["N1"])
    r = restore_from_json_bytes(_raw(payload), ss)
    assert r["ok"] is True and r["n_funds"] == 1
    assert [f["code"] for f in ss["portfolio_funds"]] == ["TESTX2"]
    assert ss["t7_scenarios"] == ["N1"]


def test_零基金但含方案的備份_屬合法非基金資料_不被誤拒():
    ss = _ss_with(portfolio_funds=[{"code": "OLD"}])
    payload = dict(_EMPTY, t7_scenarios=["N1"])
    r = restore_from_json_bytes(_raw(payload), ss)
    assert r["ok"] is True and ss["t7_scenarios"] == ["N1"]


def test_零基金但含帳本的備份_維持現行_不被拒收():
    """已知風險（DEC-2026-12-04-01 登記、不處置）：零基金但含帳本的備份不屬本保護範圍，
    維持現行行為——不拒收、照常整批取代基金清單。釘住此行為，避免日後把帳本誤當成空。
    帳本內容刻意用無法解析的合成條目，對應最壞情形（還原後基金與帳本皆為空）。"""
    ss = _ss_with(portfolio_funds=[{"code": "OLD"}], t7_scenarios=["S1"])
    payload = dict(_EMPTY, t7_ledgers={"P1::TESTX1": "not-a-ledger"})
    r = restore_from_json_bytes(_raw(payload), ss)
    assert r["ok"] is True and r["error"] is None
    assert ss["portfolio_funds"] == [] and ss["t7_scenarios"] == []
    assert "_t7_auto_restore_done" not in ss       # 確實走完還原，而非被保護擋下

def test_真負控_拿掉保護_空備份會清空現有資料(monkeypatch):
    """守衛真的在擋：把保護條件弱化後，同一輸入必須變成清空（本測試自證負控可轉紅）。"""
    import ui.helpers.io.json_backup as m
    src = open(m.__file__, encoding="utf-8").read()
    assert "not (_in_funds or _in_led or _in_scn)" in src
    mutated = src.replace("not (_in_funds or _in_led or _in_scn)", "False")
    ns: dict = {"__name__": "mut_json_backup", "__file__": m.__file__}
    exec(compile(mutated, m.__file__, "exec"), ns)
    ss = _ss_with(portfolio_funds=[{"code": "TESTX1"}], t7_scenarios=["S1"])
    r = ns["restore_from_json_bytes"](_raw(_EMPTY), ss)
    assert r["ok"] is True and ss["portfolio_funds"] == [] and ss["t7_scenarios"] == []


# ── UI 層（Tab3 保單管理「📂 上傳 JSON 還原」uploader；AppTest，合成輸入、封網）──
import pathlib

_UL_APP = """
import sys
sys.path.insert(0, {repo!r})
import streamlit as st
ss = st.session_state
ss.setdefault("t3_io_panel", "ul")
ss.setdefault("policy_sheet_id", "")
ss.setdefault("portfolio_funds", [{{"code": "TESTX1", "name": "合成基金", "invest_twd": 100,
                                     "loaded": True}}])
ss.setdefault("t7_ledgers", {{}})
ss.setdefault("t7_scenarios", ["S1"])
ss.setdefault("_tier_snapshot_probe", "keep")
from ui.helpers.portfolio.policy_admin_section import render_policy_admin_section
class _C:
    def __getattr__(self, n):
        raise RuntimeError("no net")
render_policy_admin_section(
    oauth_configured=False, resolve_oauth_cfg=lambda: None,
    get_oauth_client=lambda: _C(), gsa_secret=None, sheet_id_secret=None,
    get_login_state=lambda: {{}}, sheet_client=lambda: _C())
"""


def _app(tmp_path):
    from streamlit.testing.v1 import AppTest
    p = tmp_path / "ul_app.py"
    p.write_text(_UL_APP.format(repo=str(pathlib.Path(__file__).resolve().parents[1])),
                 encoding="utf-8")
    return AppTest.from_file(str(p), default_timeout=60)


def test_UI上傳空範本_顯示拒收錯誤_不顯示成功_現有資料與快照不動(tmp_path):
    at = _app(tmp_path)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    at.file_uploader(key="t3_io_ul_top").upload(
        "empty_template.json", _raw(_EMPTY), "application/json").run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("已拒收" in e.value for e in at.error), [e.value for e in at.error]
    assert not any("已還原" in s.value for s in at.success)
    ss = at.session_state
    assert [f["code"] for f in ss["portfolio_funds"]] == ["TESTX1"]
    assert ss["portfolio_funds"][0]["loaded"] is True
    assert list(ss["t7_scenarios"]) == ["S1"]
    assert ss["_tier_snapshot_probe"] == "keep"

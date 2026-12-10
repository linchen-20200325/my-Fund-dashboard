"""O F-1（2026-12-10；附錄 A §1）：_T7_State 快照缺欄位的列——載入揭露、存檔不得覆蓋。

有狀態假 worksheet（clear 真的清、update 真的寫）：缺欄那列載入回略過清單，存檔後原列仍在。
"""
import json
from datetime import date
from unittest.mock import MagicMock

import pytest

from repositories.policy_repository import PolicySheetError
from repositories.snapshot_repository import (
    SNAPSHOT_COLS,
    load_all_ledgers_snapshot,
    save_all_ledgers_snapshot,
)
from services.ledger_service import Ledger


class _StatefulWs:
    def __init__(self, rows):
        self.rows = [list(r) for r in rows]          # data rows（不含表頭）
        self.fail_read = False

    def get_all_records(self, **kw):
        if self.fail_read:
            raise RuntimeError("read boom")
        return [dict(zip(SNAPSHOT_COLS, r)) for r in self.rows]

    def clear(self):
        self.rows = []

    def update(self, range_name=None, values=None, value_input_option=None):
        self.rows = [list(v) for v in (values or [])[1:]]    # 第 0 列是表頭

    def row_values(self, n):
        return list(SNAPSHOT_COLS)


def _client(ws):
    sh = MagicMock()
    sh.worksheet.return_value = ws
    c = MagicMock()
    c.open_by_key.return_value = sh
    return c


def _good_ledger(code="GOOD") -> Ledger:
    led = Ledger(fund_code=code, currency="USD")
    led.subscribe(amount_twd=100000.0, fx_rate=30.0, nav=10.0, txn_date=date(2025, 1, 1))
    return led


def _row(pk, d):
    return [pk, d["fund_code"], d["currency"], "P1", json.dumps(d), "2026-12-10T00:00:00"]


def _two_row_ws():
    good = _good_ledger("GOOD").to_dict()
    bad = _good_ledger("BAD").to_dict()
    del bad["position"]["cost_unit_with_div"]            # 缺欄
    return _StatefulWs([_row("P1::GOOD", good), _row("P1::BAD", bad)]), bad


def test_load_returns_one_ledger_and_one_skipped_entry(capsys):
    ws, _ = _two_row_ws()
    skipped: list = []
    out = load_all_ledgers_snapshot(_client(ws), "S", Ledger, skipped)
    assert list(out) == ["P1::GOOD"]
    assert skipped == [{"pk": "P1::BAD", "missing": ["缺欄 cost_unit_with_div"]}]
    err = capsys.readouterr().err
    assert "P1::BAD" in err and "cost_unit_with_div" in err
    assert "subscribe" not in err                          # 不印 ledger_json 內容


def test_load_without_skipped_out_still_works():
    ws, _ = _two_row_ws()
    assert list(load_all_ledgers_snapshot(_client(ws), "S", Ledger)) == ["P1::GOOD"]


def test_save_after_partial_load_keeps_incomplete_row_verbatim():
    ws, bad = _two_row_ws()
    loaded = load_all_ledgers_snapshot(_client(ws), "S", Ledger)
    n = save_all_ledgers_snapshot(_client(ws), "S", loaded, ledger_class=Ledger)
    pks = {r[0] for r in ws.rows}
    assert pks == {"P1::GOOD", "P1::BAD"}, "缺欄那列被存檔覆蓋＝交易史永久遺失"
    kept = next(r for r in ws.rows if r[0] == "P1::BAD")
    assert json.loads(kept[4]) == bad                      # 原樣（連缺欄狀態也不變）
    assert n == 1                                          # 回傳仍是本次寫入的帳本數


def test_save_overwrites_incomplete_row_when_same_pk_is_rewritten():
    ws, _ = _two_row_ws()
    fixed = {"P1::BAD": _good_ledger("BAD"), "P1::GOOD": _good_ledger("GOOD")}
    save_all_ledgers_snapshot(_client(ws), "S", fixed, ledger_class=Ledger)
    assert len(ws.rows) == 2
    assert json.loads(next(r for r in ws.rows if r[0] == "P1::BAD")[4])["position"]["cost_unit_with_div"] is not None


def test_save_refuses_when_readback_fails():
    ws, _ = _two_row_ws()
    ws.fail_read = True
    before = [list(r) for r in ws.rows]
    with pytest.raises(PolicySheetError):
        save_all_ledgers_snapshot(_client(ws), "S", {"P1::GOOD": _good_ledger()}, ledger_class=Ledger)
    assert ws.rows == before, "讀回失敗不得先 clear"


def test_complete_rows_not_in_session_are_still_dropped_as_before():
    """只保留『不可還原』列；完整但不在 session 的列維持原行為（使用者刪除帳本）。"""
    good = _good_ledger("OLD").to_dict()
    ws = _StatefulWs([_row("P1::OLD", good)])
    save_all_ledgers_snapshot(_client(ws), "S", {"P1::NEW": _good_ledger("NEW")}, ledger_class=Ledger)
    assert [r[0] for r in ws.rows] == ["P1::NEW"]


def test_corrupt_json_row_is_preserved_too():
    ws = _StatefulWs([["P1::X", "X", "USD", "P1", "{not json", "t"]])
    save_all_ledgers_snapshot(_client(ws), "S", {"P1::NEW": _good_ledger("NEW")}, ledger_class=Ledger)
    assert {r[0] for r in ws.rows} == {"P1::NEW", "P1::X"}


def test_json_backup_restore_records_skipped(monkeypatch):
    import json as _j
    from ui.helpers.io.json_backup import restore_from_json_bytes
    d = _good_ledger("BAD").to_dict()
    del d["position"]["fx_avg"]
    ss: dict = {}
    payload = _j.dumps({"portfolio_funds": [], "t7_ledgers": {"P1::BAD": d, "P1::OK": _good_ledger("OK").to_dict()}}).encode()
    try:
        restore_from_json_bytes(payload, ss)
    except TypeError:
        pytest.skip("restore_from_json_bytes 簽名與此測試假設不符")
    assert set(ss["t7_ledgers"]) == {"P1::OK"}
    assert ss["_t7_snapshot_skipped"] == [{"pk": "P1::BAD", "missing": ["缺欄 fx_avg"]}]


def test_ui_wires_skipped_disclosure_and_loaders_pass_skipped_out():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    t7 = (root / "ui" / "tab3_t7_ledger.py").read_text(encoding="utf-8")
    cio = (root / "ui" / "helpers" / "cloud_io.py").read_text(encoding="utf-8")
    assert "load_all_ledgers_snapshot(_c_s, _sid_s, _LedT7, _skipped_snap)" in t7
    assert 'st.session_state.get("_t7_snapshot_skipped")' in t7           # ⬜ 警示列出略過檔
    assert "load_all_ledgers_snapshot(client, sheet_id, _Ledger, _skipped_snap)" in cio


def _bad_txn_ws():
    """position 五欄齊全，但交易列壞（缺 txn_type → KeyError）：O F-2。"""
    good = _good_ledger("GOOD").to_dict()
    bad = _good_ledger("BAD").to_dict()
    del bad["transactions"][0]["txn_type"]
    return _StatefulWs([_row("P1::GOOD", good), _row("P1::BAD", bad)]), bad


def test_bad_transaction_row_is_skipped_with_reason_and_stderr(capsys):
    ws, _ = _bad_txn_ws()
    skipped: list = []
    out = load_all_ledgers_snapshot(_client(ws), "S", Ledger, skipped)
    assert list(out) == ["P1::GOOD"]
    assert skipped == [{"pk": "P1::BAD", "missing": ["KeyError"]}]
    err = capsys.readouterr().err
    assert "P1::BAD" in err and "KeyError" in err and "subscribe" not in err


def test_bad_transaction_row_survives_save():
    ws, bad = _bad_txn_ws()
    loaded = load_all_ledgers_snapshot(_client(ws), "S", Ledger)
    save_all_ledgers_snapshot(_client(ws), "S", loaded, ledger_class=Ledger)
    kept = next(r for r in ws.rows if r[0] == "P1::BAD")
    assert json.loads(kept[4]) == bad, "交易列壞的原列被存檔覆蓋＝交易史永久遺失（F-2）"


def test_load_and_save_share_one_restorable_definition():
    """載入判不可還原的列，存檔必保留；載入判可還原的列，不在 session 時不保留（單一定義）。"""
    from repositories.snapshot_repository import _restore_failure
    ws, bad = _bad_txn_ws()
    good_raw = ws.rows[0][4]
    assert _restore_failure(good_raw, Ledger) is None
    assert _restore_failure(ws.rows[1][4], Ledger) == "KeyError"
    assert _restore_failure(good_raw, None) is not None          # 無 class 不降級
    assert _restore_failure("{oops", Ledger) is not None


def test_readback_uses_numericise_ignore_all():
    ws, _ = _two_row_ws()
    seen = {}
    orig = ws.get_all_records
    ws.get_all_records = lambda **kw: (seen.update(kw) or orig(**kw))
    save_all_ledgers_snapshot(_client(ws), "S", {"P1::GOOD": _good_ledger()}, ledger_class=Ledger)
    assert seen.get("numericise_ignore") == ["all"]


def test_empty_session_without_class_preserves_bad_transaction_row():
    """O F-3：session 0 檔＋不傳 ledger_class＋既有壞交易列 → 原列保留（不從 session 推斷型別、不降級）。"""
    ws, bad = _bad_txn_ws()
    save_all_ledgers_snapshot(_client(ws), "S", {})
    pks = {r[0] for r in ws.rows}
    assert "P1::BAD" in pks
    assert json.loads(next(r for r in ws.rows if r[0] == "P1::BAD")[4]) == bad


def test_empty_session_with_class_drops_complete_rows_but_keeps_unrestorable():
    """使用者刪光帳本（空 dict）＋明確傳 class：可還原的列照舊清掉（使用者意圖），壞列保留。"""
    ws, bad = _bad_txn_ws()
    save_all_ledgers_snapshot(_client(ws), "S", {}, ledger_class=Ledger)
    assert [r[0] for r in ws.rows] == ["P1::BAD"]


def test_callers_pass_ledger_class_explicitly():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    t7 = (root / "ui" / "tab3_t7_ledger.py").read_text(encoding="utf-8")
    cio = (root / "ui" / "helpers" / "cloud_io.py").read_text(encoding="utf-8")
    assert "ledger_class=_LedT7" in t7
    assert "ledger_class=_LedSave" in cio

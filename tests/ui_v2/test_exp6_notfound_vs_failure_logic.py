# -*- coding: utf-8 -*-
"""EXP-6「查無此 fund_code」與「上游取數失敗」兩條路徑的專屬負控（#1364 後補測；純測試、不改產品碼）。

要跑：`pytest tests/ui_v2/test_exp6_notfound_vs_failure_logic.py -q`（不需要 streamlit；fixtures 路徑由 tests/conftest.py 提供）。

為什麼另開一檔（與既有守衛的差別，已先去重）：
- `test_exp_logic.py::test_上游取數失敗時_沒有一塊把它報成別的東西` 只比對 `notes`；本檔另鎖 `summary_text`、`_empty_kind`、
  `_state`，以及**整塊序列化後**都不得出現 `TEXT_NO_SUCH_FUND`（失敗不得以任何欄位謊稱查無）。
- 既有守衛的失敗情境，代碼本來就存在於資料裡；本檔多一格最尖銳的情境：**代碼真的不存在，同時取數失敗** →
  必須報「取數失敗」，不得報「查無」（失敗的優先序高於查無；真相是沒查到，不是不存在）。
- 反向正控：沒有失敗、代碼真的不在 `fund_profile` → 必須報「查無」，不得報「取數失敗」（兩條路徑各自走得到）。
- 每條契約檢查都附「拿掉失敗分支就會被抓到」的負控（在測試內 monkeypatch，不動產品碼）。
"""

import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from ui_v2.exp import logic  # noqa: E402
from ui_v2_fixtures import exp as fixtures  # noqa: E402


def _model(name, **override):
    params = dict(fixtures.scenario_with(name, save_failed=False))
    dataset = params.pop("dataset")
    params.update(override)
    return logic.build_page_model(dataset, save_failed=False, **params)


def _exp6(model):
    return logic.find_block(model, "EXP-6")


def _assert_reports_fetch_failure_not_missing(block, code):
    """契約：上游取數失敗 → 不得在任何欄位斷言「查無此 fund_code」。"""
    assert block["_fund_code"] == code
    assert block["_state"] == logic.STATE_ERROR, block["_state"]
    assert block["_empty_kind"] == logic.EMPTY_ERROR, block["_empty_kind"]
    assert block["summary_text"] == logic.ERR_TEXT, block["summary_text"]
    assert any(logic.ERR_TEXT in n and fixtures.FETCH_FAIL_MESSAGE in n for n in block["notes"]), block["notes"]
    blob = json.dumps(block, ensure_ascii=False, default=str)
    assert logic.TEXT_NO_SUCH_FUND not in blob, "失敗時整塊任何欄位都不得出現『查無此 fund_code』"


def _assert_reports_missing_not_failure(block, code):
    """契約：沒有失敗、代碼真的不在 `fund_profile` → 報『查無』，不得報成取數失敗。"""
    assert block["_fund_code"] == code
    assert block["_empty_kind"] == logic.EMPTY_SOURCE, block["_empty_kind"]
    assert block["_state"] == logic.STATE_MISSING, block["_state"]
    assert block["summary_text"] == logic.TEXT_NO_SUCH_FUND
    assert logic.TEXT_NO_SUCH_FUND in block["notes"]
    assert block["_fields"] == []
    blob = json.dumps(block, ensure_ascii=False, default=str)
    assert logic.ERR_TEXT not in blob, "沒有失敗時不得出現『取數失敗』"


def test_fund_profile取數失敗_代碼存在_報取數失敗而非查無():
    code = sorted(fixtures.COMPARE_THREE)[0]
    block = _exp6(_model("profilefail_picked"))
    _assert_reports_fetch_failure_not_missing(block, code)


def test_fund_profile取數失敗且代碼真的不存在_仍報取數失敗而非查無():
    """最尖銳的一格：失敗的優先序高於查無（真相是沒查到，不是不存在）。"""
    block = _exp6(_model("profilefail_picked", compare_checked=(fixtures.MISSING_FUND_CODE,)))
    _assert_reports_fetch_failure_not_missing(block, fixtures.MISSING_FUND_CODE)


def test_沒有失敗_代碼真的不在fund_profile_報查無而非取數失敗():
    block = _exp6(_model("unknownfund"))
    _assert_reports_missing_not_failure(block, fixtures.MISSING_FUND_CODE)


def test_負控_拿掉失敗分支_兩條失敗契約都被抓到(monkeypatch):
    """守衛真的抓得到：把 `upstream_failure_notes` 對 EXP-6 的結果清空（＝失敗分支被拿掉），失敗情境就會退回『查無』。"""
    real = logic.upstream_failure_notes
    monkeypatch.setattr(logic, "upstream_failure_notes", lambda ds, code: [] if code == "EXP-6" else real(ds, code))
    with pytest.raises(AssertionError):
        _assert_reports_fetch_failure_not_missing(_exp6(_model("profilefail_picked")), sorted(fixtures.COMPARE_THREE)[0])
    with pytest.raises(AssertionError):
        _assert_reports_fetch_failure_not_missing(
            _exp6(_model("profilefail_picked", compare_checked=(fixtures.MISSING_FUND_CODE,))), fixtures.MISSING_FUND_CODE)


def test_負控_把查無路徑改成永遠報失敗_查無契約被抓到(monkeypatch):
    """反方向：若『查無』被誤報成取數失敗，查無契約會紅。"""
    monkeypatch.setattr(logic, "upstream_failure_notes",
                        lambda ds, code: [f"{logic.ERR_TEXT}：{fixtures.FETCH_FAIL_MESSAGE}"] if code == "EXP-6" else [])
    with pytest.raises(AssertionError):
        _assert_reports_missing_not_failure(_exp6(_model("unknownfund")), fixtures.MISSING_FUND_CODE)

# -*- coding: utf-8 -*-
"""BL-0600 後續（G1 於 #1435 驗出；Actions log 公開，目前只靠 GitHub 對 secrets.* 的自動遮蔽，這點 NV）。

①`infra.source_backoff.mask_text` 補三種形式：`?key=<ID>`／`&id=<ID>`（query）、錯誤 JSON 內的 `"spreadsheetId": "<ID>"`
  （含被跳脫成 `\\"spreadsheetId\\": \\"<ID>\\"` 的字串形）。與既有同一雜湊（`_sheet_digest`），長度邊界同為 ≥20。
②workflow 腳本的例外輸出（weekly_switch_notify／export_fund_db 的 `_log`、fill_pool_currency 的錯誤列）一律經 `mask_text`。
③raise 時未遮罩的位置（nav_history_gs／PolicySheetError／fund_service）不在本批：例外語意不變，靠消費端遮罩（見 PR 說明）。
"""
from __future__ import annotations

import sys

import pytest

from infra import source_backoff as sb

SID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789SECRET"
DIG = sb._sheet_digest(SID)


@pytest.mark.parametrize("raw", [
    f"GET https://sheets.googleapis.com/v4/x?key={SID}&alt=json failed",
    f"GET https://example/api?foo=1&key={SID}",
    f"https://example/open?id={SID}",
    f"https://example/open?a=1&id={SID}&b=2",
    f'{{"error": {{"code": 404, "spreadsheetId": "{SID}"}}}}',
    f'{{"spreadsheetId":"{SID}"}}',
    f'{{"spreadsheetId" :   "{SID}"}}',
    'APIError: {\\"spreadsheetId\\": \\"' + SID + '\\", \\"code\\": 404}',
])
def test_new_forms_masked_with_same_digest(raw):
    out = sb.mask_text(raw)
    assert SID not in out
    assert DIG in out


def test_new_forms_keep_surrounding_text():
    out = sb.mask_text(f"x?key={SID}&alt=json")
    assert out == f"x?key={DIG}&alt=json"
    out = sb.mask_text(f'{{"spreadsheetId": "{SID}", "code": 404}}')
    assert out == f'{{"spreadsheetId": "{DIG}", "code": 404}}'


@pytest.mark.parametrize("raw", [
    "?key=short", "?id=12345", '"spreadsheetId": "tooShortId"', "?key=" + "a" * 19,
    "?keyword=" + "a" * 30, "?uid=" + "a" * 30, "monkey=" + "a" * 30,
])
def test_negative_controls_unrelated_or_short_untouched(raw):
    assert sb.mask_text(raw) == raw


def test_long_boundary_20_masked():
    sid = ("A1b_-" * 20)[:20]
    assert sid not in sb.mask_text(f"?id={sid}")
    assert sid not in sb.mask_text(f'"spreadsheetId": "{sid}"')


def test_never_raises_still_holds():
    assert sb.mask_text(None) == "None"


# ── ② 腳本例外輸出 ──────────────────────────────────────────────────────────

def test_weekly_switch_notify_log_masks(capsys):
    import scripts.weekly_switch_notify as W
    W._log(f"讀帳本失敗:APIError: https://docs.google.com/spreadsheets/d/{SID}/edit?key={SID}")
    err = capsys.readouterr().err
    assert SID not in err and DIG in err and err.startswith("[weekly_switch_notify] ")


def test_export_fund_db_log_masks(capsys):
    import scripts.export_fund_db as E
    E._log(f"⚠️ 略過 fx：USDTWD 抓取失敗（{{\"spreadsheetId\": \"{SID}\"}}）")
    err = capsys.readouterr().err
    assert SID not in err and DIG in err


def test_fill_pool_currency_error_line_masks(monkeypatch, capsys):
    import scripts.fill_pool_currency as F
    import repositories.pool_repository as P

    def boom():
        raise RuntimeError(f"APIError: [500]: https://sheets.googleapis.com/v4/spreadsheets/{SID}/values/a")
    monkeypatch.setattr(P, "_gs_enabled", lambda: True)
    monkeypatch.setattr(P, "list_pool", boom)
    monkeypatch.setattr(sys, "argv", ["fill_pool_currency.py", "--dry-run"])
    assert F.main() == 1
    err = capsys.readouterr().err
    assert "讀取選股池失敗" in err and SID not in err and DIG in err


def test_scripts_log_plain_text_unchanged(capsys):
    import scripts.weekly_switch_notify as W
    import scripts.export_fund_db as E
    W._log("正常訊息 timeout after 30s")
    E._log("正常訊息 timeout after 30s")
    err = capsys.readouterr().err
    assert "[weekly_switch_notify] 正常訊息 timeout after 30s" in err
    assert "\n正常訊息 timeout after 30s" in "\n" + err

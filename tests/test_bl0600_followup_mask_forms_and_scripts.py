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


# ── ② 補強（G1 c7581579046：weekly_nav_backfill／dividend_calendar_notify 的 _log 同根因）＋全面掃描守衛 ───────────

def test_weekly_nav_backfill_log_masks(capsys):
    import scripts.weekly_nav_backfill as W
    W._log(f"讀持倉失敗 https://docs.google.com/spreadsheets/d/{SID}/edit")
    err = capsys.readouterr().err
    assert SID not in err and DIG in err and err.startswith("[weekly_nav_backfill] ")


def test_dividend_calendar_notify_log_masks(capsys):
    import scripts.dividend_calendar_notify as D
    D._log(f'月曆產圖失敗:APIError: {{"spreadsheetId": "{SID}"}}')
    err = capsys.readouterr().err
    assert SID not in err and DIG in err and err.startswith("[dividend_calendar_notify] ")


# 會被 GitHub Actions（公開 log）執行的腳本：以 `.github/workflows/*.yml` 實際引用為準（見 test_workflow_scripts_list_matches_workflows）
_WORKFLOW_SCRIPTS = (
    "weekly_switch_notify", "weekly_nav_backfill", "dividend_calendar_notify", "export_fund_db", "fill_pool_currency",
    "fetch_nav_cache", "update_macro_history", "notify_workflow_failure", "watchlist_push",
)
_SAFE_WRAPPERS = {"mask_text", "_mask_text", "_mask", "_exc_msg", "_safe_traceback"}


def _parse(name):
    import ast
    import pathlib
    p = pathlib.Path(__file__).resolve().parents[1] / "scripts" / f"{name}.py"
    return ast.parse(p.read_text(encoding="utf-8"))


def _calls_safe(node):
    import ast
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _SAFE_WRAPPERS for n in ast.walk(node))


def unmasked_exception_prints(tree):
    """except 區塊內的 print(...)：f-string 直接插入例外變數（非 `type(e)`）且該插值沒有包安全遮罩函式 → 違規（回傳行號）。"""
    import ast
    bad = []
    for h in (n for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler) and n.name):
        for call in (c for c in ast.walk(h) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "print"):
            for fv in (v for a in ast.walk(call) if isinstance(a, ast.JoinedStr) for v in a.values if isinstance(v, ast.FormattedValue)):
                names = [n for n in ast.walk(fv.value) if isinstance(n, ast.Name) and n.id == h.name]
                only_type = all(isinstance(p, ast.Name) for p in names) and not names or _only_type_uses(fv.value, h.name)
                if names and not only_type and not _calls_safe(fv.value):
                    bad.append(call.lineno)
    return sorted(set(bad))


def _only_type_uses(expr, name):
    """插值只用 `type(e).__name__` 這種型別名（不含訊息）。"""
    import ast
    for n in ast.walk(expr):
        if isinstance(n, ast.Name) and n.id == name:
            parent_ok = False
            for p in ast.walk(expr):
                if isinstance(p, ast.Call) and isinstance(p.func, ast.Name) and p.func.id == "type" and n in p.args:
                    parent_ok = True
            if not parent_ok:
                return False
    return True


@pytest.mark.parametrize("name", _WORKFLOW_SCRIPTS)
def test_workflow_scripts_have_no_unmasked_exception_prints(name):
    assert unmasked_exception_prints(_parse(name)) == []


@pytest.mark.parametrize("name", ["weekly_switch_notify", "weekly_nav_backfill", "dividend_calendar_notify", "export_fund_db"])
def test_workflow_script_log_helper_routes_through_mask(name):
    import ast
    fn = next(n for n in ast.walk(_parse(name)) if isinstance(n, ast.FunctionDef) and n.name == "_log")
    assert _calls_safe(fn), f"{name}._log 沒有經過 mask_text"


def test_guard_negative_control_detects_raw_exception_print():
    import ast
    bad = ast.parse("try:\n    1\nexcept Exception as e:\n    print(f'x {e}')\n")
    assert unmasked_exception_prints(bad) == [4]
    ok = ast.parse("try:\n    1\nexcept Exception as e:\n    print(f'x {type(e).__name__}: {mask_text(e)}')\n")
    assert unmasked_exception_prints(ok) == []
    type_only = ast.parse("try:\n    1\nexcept Exception as e:\n    print(f'x {type(e).__name__}')\n")
    assert unmasked_exception_prints(type_only) == []


def test_workflow_scripts_list_matches_workflows():
    import pathlib
    import re
    wf = pathlib.Path(__file__).resolve().parents[1] / ".github" / "workflows"
    used = set()
    for f in wf.glob("*.yml"):
        used |= set(re.findall(r"scripts/([A-Za-z0-9_]+)\.py", f.read_text(encoding="utf-8")))
    probes = {u for u in used if u.startswith("probe_") or u.startswith("analyze_")}
    missing = used - set(_WORKFLOW_SCRIPTS) - probes
    assert missing == set(), f"workflow 引用了未納入遮罩守衛的腳本：{sorted(missing)}"


# ── O1 c7581661501 差額：更多形式、裸 ID（env 已設定的 sheet ID）、%編碼；?id= 過度遮罩屬安全方向維持 ───────────────

@pytest.mark.parametrize("raw", [
    f"{{'spreadsheetId': '{SID}', 'code': 404}}",                  # Python repr（單引號）
    f"APIError: {{'spreadsheetId':'{SID}'}}",
    f"spreadsheet_id={SID}", f"spreadsheet_id: {SID}", f"sheet_id: {SID}", f"sheet_id={SID}",
    f"sheetId={SID}", f"SPREADSHEETID: {SID}",
    f"https://x/y?KEY={SID}", f"https://x/y?a=1&Id={SID}", f"https://x/y?a=1&KEY={SID}&b=2",
    f"https%3A%2F%2Fx%2Fy%3Fkey%3D{SID}", f"x%3Fa%3D1%26id%3D{SID}",
    f"https%3A%2F%2Fdocs.google.com%2Fspreadsheets%2Fd%2F{SID}%2Fedit",
    f"https://docs.google.com/spreadsheets%2Fd%2F{SID}/edit",
    f"%2Fspreadsheets%2Fu%2F0%2Fd%2F{SID}",
])
def test_o1_more_forms_masked(raw):
    out = sb.mask_text(raw)
    assert SID not in out and DIG in out


@pytest.mark.parametrize("raw", [
    "sheet_id: short", "spreadsheet_id=" + "a" * 19, "?KEY=short", "%3Fkey%3Dshort", "keyboard=" + "a" * 30,
    "sheet_identifier=" + "a" * 30, "my_sheet_id_x=" + "a" * 30,
])
def test_o1_negative_controls_untouched(raw):
    assert sb.mask_text(raw) == raw


ENV_NAMES = ("POLICY_SHEET_ID", "macro_weights_sheet_id", "NAV_SHEET_ID", "POOL_SHEET_ID", "SETTINGS_SHEET_ID", "SHEET_ID")


@pytest.mark.parametrize("name", ENV_NAMES)
def test_o1_bare_id_from_configured_env_is_masked(monkeypatch, name):
    # 第三批起：形狀符合 Google ID 的裸字串由啟發式遮蔽；此處用「啟發式認不得」的全小寫 ID，
    # 專測「環境設定值精確替換」這條獨立防線。
    sid = "2" + "abcdefghij" * 4
    dig = sb._sheet_digest(sid)
    for n in ENV_NAMES:
        monkeypatch.delenv(n, raising=False)
    assert sb.mask_text(f"not found: {sid}") == f"not found: {sid}"          # 負控：沒設定且形狀不明的裸 ID 無法辨識（殘餘，PR 說明列出）
    monkeypatch.setenv(name, sid)
    out = sb.mask_text(f"not found: {sid} / again {sid}")
    assert sid not in out and out.count(dig) == 2


def test_o1_env_short_or_blank_ids_ignored(monkeypatch):
    for n in ENV_NAMES:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setenv("POLICY_SHEET_ID", "abc")
    monkeypatch.setenv("NAV_SHEET_ID", "   ")
    assert sb.mask_text("abc xyz timeout") == "abc xyz timeout"


def test_o1_env_read_failure_never_raises(monkeypatch):
    monkeypatch.setattr(sb, "_env_sheet_ids", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    assert sb.mask_text(f"/spreadsheets/d/{SID}/edit") == "<masked>"      # 既有契約：失敗回 <masked>，不外洩原文


def test_o1_id_param_over_masking_is_kept_safe_direction():
    """?id=<≥20 碼任意值> 也會被遮：過度遮罩屬安全方向，維持（PR 說明註明）。"""
    other = "x" * 25
    assert other not in sb.mask_text(f"https://x/y?id={other}")


def test_guard_scrub_exc_alone_is_not_a_safe_wrapper():
    """G1：`_scrub_exc` 只遮金鑰、不遮試算表 ID；單用它必須被守衛報出，外層要有 mask_text 才放行。"""
    import ast
    only = ast.parse("try:\n    1\nexcept Exception as e:\n    print(f'x {_scrub_exc(e)}')\n")
    assert unmasked_exception_prints(only) == [4]
    wrapped = ast.parse("try:\n    1\nexcept Exception as e:\n    print(f'x {_mask_text(_scrub_exc(e))}')\n")
    assert unmasked_exception_prints(wrapped) == []

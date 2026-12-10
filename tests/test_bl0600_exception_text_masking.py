# -*- coding: utf-8 -*-
"""BL-0600：例外文字夾帶試算表 ID／URL 不得外露到 UI／log（沿用 #1537 `mask_key` 同一雜湊，`mask_text` 共用 `_sheet_digest`）。"""
from __future__ import annotations

import pytest

from infra import source_backoff as sb
from services import nav_history_gs as M
from services.nav_history_gs import NavHistoryError

SID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789SECRET"
URL = f"https://sheets.googleapis.com/v4/spreadsheets/{SID}/values/nav_history!A:G:append"
EDIT = f"https://docs.google.com/spreadsheets/d/{SID}/edit#gid=0"


class TestMaskText:
    def test_url_form_masked(self):
        for raw in (URL, EDIT, f"APIError: [500]: boom {URL}"):
            out = sb.mask_text(raw)
            assert SID not in out
            assert "#" + sb._sheet_digest(SID)[1:] in out

    def test_same_digest_as_mask_key(self):
        """與 #1537 mask_key 同一實作：同一本 ID 碼一致，log 內可對應。"""
        k = sb.mask_key(f"gspread:sheet:actor:{SID}")
        assert k.endswith(sb._sheet_digest(SID))
        assert sb._sheet_digest(SID) in sb.mask_text(URL)

    def test_known_bare_id_masked(self):
        assert SID not in sb.mask_text(f"not found: {SID}", (SID,))

    def test_plain_text_and_short_ids_untouched(self):
        assert sb.mask_text("timeout after 30s", ("", None, "ab")) == "timeout after 30s"

    def test_never_raises(self):
        class Bad:
            def __str__(self):
                raise RuntimeError("x")
        assert sb.mask_text(Bad()) == "<masked>"
        assert sb.mask_text(None) == "None"

    def test_exception_object_input(self):
        assert SID not in sb.mask_text(RuntimeError(URL))


class _BoomWS:
    def get_all_values(self):
        raise RuntimeError(f"APIError: [503]: {URL}")

    def row_values(self, n):
        raise RuntimeError(f"APIError: [503]: {URL}")


class _BoomSheet:
    def worksheet(self, name):
        return _BoomWS()


def test_append_points_error_message_masks_sheet_id():
    pts = [{"code": "ANZ89", "nav": 9.87, "nav_date": "2026-07-22"}]
    with pytest.raises(NavHistoryError) as ei:
        M.append_points(pts, _sheet=_BoomSheet())
    assert SID not in str(ei.value)


def test_load_points_error_message_masks_sheet_id():
    with pytest.raises(NavHistoryError) as ei:
        M.load_points("ANZ89", _sheet=_BoomSheet())
    assert SID not in str(ei.value)


def test_pool_map_or_empty_log_masks_sheet_id(monkeypatch, capsys):
    from infra import gspread_retry as G
    from repositories import pool_repository as P
    monkeypatch.setattr(P, "_pool_backoff_ident", lambda *a, **k: ("actor", SID))
    monkeypatch.setattr(G, "should_skip_gspread", lambda *a, **k: (False, 0.0, ""))

    def _boom():
        raise RuntimeError(f"APIError {URL}")

    monkeypatch.setattr(P, "_cached_pool_map", _boom)
    assert P._pool_map_or_empty() == {}
    out = capsys.readouterr()
    assert "選股池不可用" in out.out + out.err
    assert SID not in out.out + out.err


def test_gspread_retry_forwarders_mask_output():
    """O N-1：services 層走的薄轉發 `infra.gspread_retry.mask_key／mask_text` 輸出不得含原 sheet id（轉發改 return 原值必紅）。"""
    from infra import gspread_retry as G
    assert SID not in G.mask_key(f"gspread:sheet:actor:{SID}")
    assert G.mask_key(f"gspread:sheet:actor:{SID}") == sb.mask_key(f"gspread:sheet:actor:{SID}")
    assert SID not in G.mask_text(URL)
    assert SID not in G.mask_text(f"bare {SID}", (SID,))
    assert G.mask_key("obs.example") == "obs.example"

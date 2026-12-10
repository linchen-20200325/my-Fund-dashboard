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

    @pytest.mark.parametrize("prefix", [
        "/spreadsheets/", "/spreadsheets/d/", "/spreadsheets/u/0/d/", "/spreadsheets/u/12/d/",
        "/spreadsheets/d/e/", "/spreadsheets/u/1/",
    ])
    def test_url_prefix_variants_masked(self, prefix):
        """帳號前綴（u/<n>/）、已發布（d/e/）等 URL 形也必須遮罩（D1 退修 2 實測原樣外洩）。"""
        raw = f"https://docs.google.com{prefix}{SID}/edit?x=1"
        out = sb.mask_text(raw)
        assert SID not in out
        assert sb._sheet_digest(SID) in out
        assert out.startswith(f"https://docs.google.com{prefix}#")   # 前綴與其餘路徑原樣保留

    @pytest.mark.parametrize("n,masked", [(19, False), (20, True), (21, True), (44, True)])
    def test_id_length_boundary(self, n, masked):
        """ID 長度邊界：<20 視為一般路徑字樣不動；>=20（含真實 44）遮罩。"""
        sid = ("A1b_-" * 20)[:n]
        out = sb.mask_text(f"/spreadsheets/d/{sid}/edit")
        assert (sid not in out) is masked
        if masked:
            assert sb._sheet_digest(sid) in out
        else:
            assert out == f"/spreadsheets/d/{sid}/edit"

    def test_real_length_44_id_masked_in_all_forms(self):
        sid = "1" + "aB3_-" * 8 + "xy1"   # 44 碼
        assert len(sid) == 44
        for raw in (f"/spreadsheets/{sid}/values", f"/spreadsheets/u/0/d/{sid}/edit"):
            assert sid not in sb.mask_text(raw)


class _BoomWS:
    def get_all_values(self):
        raise RuntimeError(f"APIError: [503]: {URL}")

    def row_values(self, n):
        raise RuntimeError(f"APIError: [503]: {URL}")


class _BoomSheet:
    def worksheet(self, name):
        return _BoomWS()


# ── 畫面／回傳值不遮（ACCEPTANCE 7.2丙「試算表 ID 讀到了、但本規則不遮」；D1 退修）：NavHistoryError 訊息會進畫面、
#    status() diag 是回傳值 → 與 main 逐字相同；遮罩只用在 log／stderr 輸出。 ──
def test_append_points_error_message_is_unchanged_from_main_not_masked():
    pts = [{"code": "ANZ89", "nav": 9.87, "nav_date": "2026-07-22"}]
    with pytest.raises(NavHistoryError) as ei:
        M.append_points(pts, _sheet=_BoomSheet())
    assert str(ei.value) == f"nav_history append_points 失敗:APIError: [503]: {URL}"     # 逐字同 main（含原 ID）


def test_load_points_error_message_is_unchanged_from_main_not_masked():
    with pytest.raises(NavHistoryError) as ei:
        M.load_points("ANZ89", _sheet=_BoomSheet())
    assert str(ei.value) == f"nav_history load 失敗:APIError: [503]: {URL}"


def test_status_diag_error_is_unchanged_from_main_not_masked(monkeypatch):
    def _boom(*_a, **_k):
        raise RuntimeError(f"APIError {URL}")
    import infra.config as _cfg
    monkeypatch.setattr(_cfg, "get_secret", _boom)
    out = M.status()
    assert out["diag"]["error"] == ("RuntimeError: " + f"APIError {URL}")[:len("RuntimeError: ") + 80]   # str(e)[:80] 原樣


def test_load_points_stderr_log_masks_sheet_id_but_exception_keeps_original(monkeypatch, capsys):
    """log（stderr）遮罩；拋出的 NavHistoryError 仍是原文（畫面用）。"""
    from infra import gspread_retry as G
    monkeypatch.setattr(M, "is_enabled", lambda: True)
    monkeypatch.setattr(M, "_nav_backoff_ident", lambda oauth_client=None: ("sa", SID))
    monkeypatch.setattr(G, "should_skip_gspread", lambda *a, **k: (False, 0.0, ""))
    monkeypatch.setattr(G, "record_gspread_failure", lambda *a, **k: (f"gspread:sheet:sa:{SID}", 30))

    class _Sheet:
        def worksheet(self, name):
            raise RuntimeError(f"APIError: [503]: {URL}")

    def _get_sheet(_c=None):
        return _Sheet()

    monkeypatch.setattr(M, "_get_sheet", _get_sheet)
    monkeypatch.setattr(G, "http_status_of", lambda e: 503)
    with pytest.raises(NavHistoryError) as ei:
        M.load_points("ANZ89", retries=0)
    err = capsys.readouterr().err
    assert "讀取失敗" in err and SID not in err                      # log 已遮
    assert SID in str(ei.value)                                        # 畫面例外訊息不遮（逐字同 main）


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


def test_after_pool_write_log_masks_sheet_id(monkeypatch, capsys):
    """`_after_pool_write` 解除冷卻失敗的 log（mask_text 無已知 ID，靠 URL 形遮罩）。"""
    from infra import gspread_retry as G
    from repositories import pool_repository as P
    monkeypatch.setattr(P, "_clear_pool_cache", lambda: None)
    monkeypatch.setattr(P, "_pool_backoff_ident", lambda *a, **k: ("actor", SID))

    def _boom(*_a, **_k):
        raise RuntimeError(f"APIError {URL}")

    monkeypatch.setattr(G, "record_gspread_success", _boom)
    P._after_pool_write()
    out = capsys.readouterr()
    assert "解除讀取冷卻時出錯" in out.out + out.err
    assert SID not in out.out + out.err


def test_load_pool_map_failure_log_masks_sheet_id_but_reraises_original(monkeypatch, capsys):
    from infra import gspread_retry as G
    from repositories import pool_repository as P
    monkeypatch.setattr(P, "_pool_backoff_ident", lambda *a, **k: ("actor", SID))
    monkeypatch.setattr(G, "record_gspread_failure", lambda *a, **k: (f"gspread:sheet:actor:{SID}", 30))

    def _boom():
        raise RuntimeError(f"APIError {URL}")

    monkeypatch.setattr(P, "list_pool", _boom)
    with pytest.raises(RuntimeError) as ei:
        P._load_pool_map()
    out = capsys.readouterr()
    assert "選股池讀取失敗" in out.out + out.err and SID not in out.out + out.err      # log 已遮
    assert SID in str(ei.value)                                                         # 原例外原樣往上拋

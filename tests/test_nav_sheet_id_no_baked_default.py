"""NAV_SHEET_ID 不再有寫死預設（BL-0600 公開歷史掃描後續；AI2 核定）：未設 → Fail Loud，訊息只列 secret 名稱。不連網。"""
from __future__ import annotations

from pathlib import Path

import pytest

import services.nav_history_gs as NG

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture()
def no_secret(monkeypatch):
    import infra.config as C
    real = C.get_secret
    monkeypatch.setattr(C, "get_secret", lambda k, *a, **kw: None if k == "NAV_SHEET_ID" else real(k, *a, **kw))


def test_unset_secret_gives_empty_id_not_a_default(no_secret):
    assert NG._nav_sheet_id() == ""
    assert not hasattr(NG, "_NAV_SHEET_ID_DEFAULT")


def test_secret_value_is_used_and_stripped(monkeypatch):
    import infra.config as C
    monkeypatch.setattr(C, "get_secret", lambda k, *a, **kw: "  BOOK_X " if k == "NAV_SHEET_ID" else None)
    assert NG._nav_sheet_id() == "BOOK_X"


def test_open_workbook_without_id_raises_naming_only_the_secret(no_secret):
    import re
    with pytest.raises(NG.NavHistoryError) as e:
        NG._get_sheet()
    msg = str(e.value)
    assert "NAV_SHEET_ID" in msg
    assert not re.search(r"[A-Za-z0-9_-]{30,}", msg)           # 訊息不含任何 ID 形字串


def test_status_reports_nav_sheet_id_missing(no_secret):
    st = NG.status()
    assert "NAV_SHEET_ID" in st["missing"] and st["enabled"] is False
    assert st["diag"].get("nav_sheet_id") == "absent"


def test_backoff_ident_empty_without_id(no_secret):
    assert NG._nav_backoff_ident(oauth_client=object()) == ("", "")


def test_no_sheet_id_shaped_literal_in_nav_history_gs_source():
    """原始碼不得再含 44 字元的 Sheet ID 形字面（以 1 開頭的 base64url 長字串）。"""
    import re
    src = (REPO / "services" / "nav_history_gs.py").read_text(encoding="utf-8")
    assert not re.search(r'"1[A-Za-z0-9_-]{40,46}"', src)

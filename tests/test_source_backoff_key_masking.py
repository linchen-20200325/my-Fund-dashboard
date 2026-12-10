# -*- coding: utf-8 -*-
"""退避鍵遮罩：sheet 類鍵（含試算表 ID）不得出現在任何對外輸出（stdout log、診斷快照）。內部字典 key／退避行為不變。"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from infra import gspread_retry as GR  # noqa: E402
from infra import source_backoff as SB  # noqa: E402

REAL_LOOKING_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789-_abCD"   # 合成：Google 試算表 ID 樣式（44 碼）
END4 = REAL_LOOKING_ID[-4:]


@pytest.fixture(autouse=True)
def _clean():
    SB.reset_all()
    yield
    SB.reset_all()


def _leaks(text: str) -> bool:
    return REAL_LOOKING_ID in text or REAL_LOOKING_ID[:20] in text or END4 in text


def test_mask_key_hides_sheet_id_but_keeps_prefix_actor_and_is_stable():
    k = GR.sheet_key("sa", REAL_LOOKING_ID)
    m = SB.mask_key(k)
    assert m.startswith("gspread:sheet:sa:#") and not _leaks(m)
    assert re.fullmatch(r"gspread:sheet:sa:#[0-9a-f]{8}", m)
    assert SB.mask_key(k) == m                                              # 同一本穩定可對應
    assert SB.mask_key(GR.sheet_key("sa", REAL_LOOKING_ID + "x")) != m      # 不同本不同碼


@pytest.mark.parametrize("key", ["example.com", "gspread:quota:sa", "gspread:quota:oauth", "finmind-dataset:abc", "", "x:y"])
def test_non_sheet_keys_are_unchanged(key):
    assert SB.mask_key(key) == key


def test_mask_key_never_raises():
    class Bad:
        def __str__(self):
            raise RuntimeError("boom")
    assert SB.mask_key(Bad()) == "<masked>"


def test_all_four_stdout_log_lines_mask_the_sheet_key(capsys):
    key = GR.sheet_key("oauth", REAL_LOOKING_ID)
    SB.record_failure(key, "server_error")      # 進入退避
    SB.record_failure(key, "not_found")         # 依分類不退避
    SB.reset_key(key)                            # 使用者明確解除
    SB.record_failure(key, "server_error")
    SB.record_success(key)                       # 恢復
    out = capsys.readouterr().out
    assert out.count("[source_backoff]") == 5 and not _leaks(out), out
    assert out.count("gspread:sheet:oauth:#") == 5


def test_non_sheet_key_log_lines_are_unchanged(capsys):
    SB.record_failure("example.com", "server_error")
    assert "[source_backoff] example.com 進入退避" in capsys.readouterr().out


def test_internal_state_key_and_backoff_behaviour_are_unchanged():
    key = GR.sheet_key("sa", REAL_LOOKING_ID)
    cd = SB.record_failure(key, "server_error")
    assert cd > 0 and SB.should_skip(key)[0] is True                        # 內部仍以原 key 退避
    assert [s["source"] for s in SB.get_backoff_state()] == [key]            # 預設（內部）原樣
    assert SB.reset_key(key) is True and SB.should_skip(key)[0] is False


def test_get_backoff_state_mask_flag_hides_the_id_for_external_presentation():
    key = GR.sheet_key("sa", REAL_LOOKING_ID)
    SB.record_failure(key, "server_error")
    SB.record_failure("example.com", "server_error")
    shown = SB.get_backoff_state(mask=True)
    assert not _leaks(repr(shown))
    assert sorted(s["source"] for s in shown)[0] == "example.com" or "example.com" in [s["source"] for s in shown]
    assert any(s["source"].startswith("gspread:sheet:sa:#") for s in shown)


def test_caller_stderr_prints_mask_the_key(capsys):
    """pool_repository／nav_history_gs 的失敗 log 以 `mask_key(_k)` 輸出（讀碼＋模擬同式）。"""
    for rel in ("repositories/pool_repository.py", "services/nav_history_gs.py"):
        src = (ROOT / rel).read_text(encoding="utf-8")
        assert "key={mask_key(_k)}" in src and "key={_k}" not in src, rel


def test_probe_script_exports_the_masked_snapshot():
    src = (ROOT / "scripts" / "probe_moneydj_basic_page.py").read_text(encoding="utf-8")
    assert "get_backoff_state(mask=True)" in src


def test_mutation_removing_the_mask_in_a_log_line_is_detected(monkeypatch, capsys):
    """變異：mask_key 退化成原樣回傳 → 洩漏斷言必紅（證明上面的 log 測試真的在擋）。"""
    monkeypatch.setattr(SB, "mask_key", lambda k: str(k))
    SB.record_failure(GR.sheet_key("sa", REAL_LOOKING_ID), "server_error")
    assert _leaks(capsys.readouterr().out)

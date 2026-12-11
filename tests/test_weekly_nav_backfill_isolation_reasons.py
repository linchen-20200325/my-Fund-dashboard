# -*- coding: utf-8 -*-
"""P1 事故（每日 NAV 排程 11 檔全 fetch_failed）：隔離原因不得被壓成 fetch_failed；原因固定分列。
合成 fixture、全離線；不讀 secret／私值；不改隔離／Gate 0／exit 語意（純隔離＝HOLD，仍非 0）。"""
from __future__ import annotations

import pytest

import scripts.weekly_nav_backfill as W
from shared.restricted_sources import REASON

CODES = ["AAA11", "BBB22", "CCC33"]


def _row(code, error=None, fetched=0, **kw):
    return {"code": code, "error": error, "fetched": fetched, "date_min": None, "date_max": None,
            "source": None, **kw}


def _res(rows, **kw):
    base = {"results": rows, "gs_enabled": True, "gs_written": 0, "gs_error": None,
            "n_ok": sum(1 for r in rows if not r["error"] and r["fetched"]),
            "n_fail": sum(1 for r in rows if r["error"]), "n_blocked": 0, "n_ccy_refused": 0,
            "gate_mode": "enforce"}
    base.update(kw)
    return base


ISO = f"{REASON}: MoneyDJ 衍生淨值回填（RESTRICTED_SOURCES_ISOLATION=on；缺≠0，未取得）"


# ── 分類（五情境合成）────────────────────────────────────────────────
def test_pure_isolation():
    c = W._classify(_res([_row(x, ISO) for x in CODES]))
    assert c["pure_isolation"] and c["isolated"] == 3 and not c["mixed"] and c["fetch_failed"] == 0
    assert not c["write_failed"] and not c["already_complete"] and c["not_yet_published"] is None


def test_mixed_isolated_plus_real_failure_and_ok():
    c = W._classify(_res([_row("AAA11", ISO), _row("BBB22", "抓不到"), _row("CCC33", None, 5)], gs_written=2))
    assert c["mixed"] and not c["pure_isolation"]
    assert c["isolated"] == 1 and c["fetch_failed"] == 1 and c["ok"] == 1


def test_real_fetch_failure_is_not_isolation():
    c = W._classify(_res([_row(x, "抓不到") for x in CODES]))
    assert c["fetch_failed"] == 3 and c["isolated"] == 0 and not c["pure_isolation"] and not c["mixed"]


def test_already_complete_no_new_rows():
    c = W._classify(_res([_row("AAA11", None, 5)], gs_written=0))
    assert c["already_complete"] and not c["write_failed"]


def test_write_failure_is_separate():
    c = W._classify(_res([_row("AAA11", None, 5)], gs_error="gs 寫入失敗"))
    assert c["write_failed"] and not c["already_complete"]


def test_empty_results_is_not_pure_isolation():
    assert not W._classify(_res([]))["pure_isolation"]


# ── CI 遮蔽模式：隔離原因碼保留，不被壓成 fetch_failed ────────────────────
def test_masked_reason_keeps_isolation_code(monkeypatch):
    monkeypatch.setattr(W, "_MASK", lambda t: t)
    out = W._reason(ISO, "fetch")
    assert REASON in out and "fetch_failed" not in out
    assert "HOLD" in out


def test_masked_reason_real_failure_still_fetch_failed(monkeypatch):
    monkeypatch.setattr(W, "_MASK", lambda t: t)
    assert "fetch_failed" in W._reason("TimeoutError: x", "fetch")


def test_mutant_reason_without_isolation_branch_is_caught(monkeypatch):
    """突變：拿掉隔離分支（恆判非隔離）→ 遮蔽下被壓成 fetch_failed → 守衛必紅。"""
    monkeypatch.setattr(W, "_MASK", lambda t: t)
    monkeypatch.setattr(W, "_is_isolated_error", lambda t: False)
    assert "fetch_failed" in W._reason(ISO, "fetch")


# ── 端到端：預設隔離（未設 env）＋真 backfill_to_gs ─────────────────────
@pytest.mark.isolation_default
def test_e2e_default_isolation_is_hold_not_fetch_failed(monkeypatch, tmp_path, capsys):
    import services.nav_history_gs as GS
    summ = tmp_path / "summary.md"
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: list(CODES))
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    rc = W.main([])
    cap = capsys.readouterr()
    out = cap.out + cap.err + summ.read_text(encoding="utf-8")
    assert rc == 1                                  # 不改 exit 掩紅：純隔離非成功
    assert REASON in out and "HOLD" in out
    assert "fetch_failed" not in out                # 不再被壓成 fetch_failed
    assert "純隔離=是" in out and "尚未公布=無法判定" in out
    for c in CODES:                                 # CI 不外露代號
        assert c not in out.replace("::add-mask::", "")


@pytest.mark.isolation_default
def test_e2e_default_isolation_local_mode_not_all_fetch_failed(monkeypatch, tmp_path, capsys):
    import services.nav_history_gs as GS
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: list(CODES))
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    assert W.main([]) == 1
    out = capsys.readouterr()
    text = out.out + out.err
    assert "全數抓不到" not in text                  # 純隔離不再謊稱「全數抓不到」
    assert "⏸" in text

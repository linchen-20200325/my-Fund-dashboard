# -*- coding: utf-8 -*-
"""P1 事故（每日 NAV 排程 11 檔全 fetch_failed）：隔離原因不得被壓成 fetch_failed；原因固定分列。
合成 fixture、全離線；不讀 secret／私值；不改隔離／Gate 0／exit 語意（純隔離＝HOLD，仍非 0）。"""
from __future__ import annotations

import pytest

import scripts.weekly_nav_backfill as W
from shared.restricted_sources import REASON

CODES = ["AAA11", "BBB22", "CCC33"]


@pytest.fixture(autouse=True)
def _clear_pool_cache_after():
    """backfill 路徑會經 resolve_* 走 `_cached_pool_map`（跨測試持久快取）；前後清掉避免污染他檔。"""
    from repositories import pool_repository as _pool
    _pool._clear_pool_cache()
    yield
    _pool._clear_pool_cache()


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


# ══ G1 c7612632741：保存閘門（逐來源、預設 fail-closed）＋原因碼互斥 ═══════════════════════
from shared import restricted_sources as RS  # noqa: E402


@pytest.mark.isolation_default
@pytest.mark.parametrize("src,expected", [
    ("moneydj", (False, RS.REASON)),
    ("yahoo(ISIN)", (False, RS.REASON)),
    ("cnyes(ISIN)", (False, RS.REASON)),
    ("fundclear", (False, RS.REASON)),
    ("some_new_source", (False, RS.SOURCE_RIGHTS_UNVERIFIED)),   # 未登記→預設 fail-closed
    ("", (False, RS.SOURCE_RIGHTS_UNVERIFIED)),
    (None, (False, RS.SOURCE_RIGHTS_UNVERIFIED)),
])
def test_persist_gate_is_fail_closed_per_source(src, expected):
    assert RS.persist_gate(src) == expected


@pytest.mark.isolation_default
def test_persist_gate_isolated_host_wins_over_unverified(monkeypatch):
    """來源主機已隔離（例如 Q3＝A 的 Morningstar）→ 判隔離，不是 rights_unverified（互斥）。"""
    monkeypatch.setattr(RS, "host_status", lambda h: "NV")
    assert RS.persist_gate("morningstar(ISIN)") == (False, RS.REASON)


def test_persist_gate_two_reason_codes_are_distinct():
    assert RS.REASON != RS.SOURCE_RIGHTS_UNVERIFIED
    assert not RS.SOURCE_RIGHTS_UNVERIFIED.startswith(RS.REASON) and not RS.REASON.startswith(RS.SOURCE_RIGHTS_UNVERIFIED)


def test_persist_gate_rollback_switch_keeps_old_behavior(monkeypatch):
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    assert RS.persist_gate("anything") == (True, "")


@pytest.mark.isolation_default
def test_persist_gate_allows_only_open_attrib_or_own_content(monkeypatch):
    """合成登記簿：moneydj:nav 若為 own_content（證據齊全）才可保存；其餘一律不可。"""
    import shared.source_license as SL
    monkeypatch.setattr(RS, "is_isolated_unit", lambda u: False)
    monkeypatch.setattr(RS, "host_status", lambda h: None)
    monkeypatch.setattr(SL, "is_public_allowed", lambda u, *a, **k: u == "moneydj:nav")
    assert RS.persist_gate("moneydj") == (True, "")
    assert RS.persist_gate("yahoo(ISIN)") == (False, RS.SOURCE_RIGHTS_UNVERIFIED)


@pytest.mark.isolation_default
def test_backfill_persist_gate_refuses_unverified_source_without_writing(monkeypatch):
    """隔離登記若被改走（moneydj 不再屬隔離類）時，保存閘門仍預設 fail-closed：不寫本機 cache／雲端。"""
    import pandas as pd
    import services.moneydj_fetcher as MF
    import services.nav_history_gs as GS
    import services.nav_history_store as NS
    monkeypatch.setattr(RS, "is_isolated_moneydj_persist", lambda: False)   # 繞過整批早退，單測保存閘
    monkeypatch.setattr(RS, "is_isolated_unit", lambda u: False)
    monkeypatch.setattr(RS, "host_status", lambda h: None)
    s = pd.Series([10.0, 10.1], index=pd.to_datetime(["2024-01-02", "2024-01-03"]), dtype=float)
    monkeypatch.setattr(MF, "auto_fetch_moneydj", lambda code, **kw: {"series": s, "fund_name": "X"})
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(GS, "load_points", lambda *a, **k: [])
    written, cached = [], []
    monkeypatch.setattr(GS, "append_points", lambda pts, **kw: written.extend(pts) or {"written": len(pts), "skipped": 0})
    monkeypatch.setattr(NS, "_save_cache_series", lambda c, x: cached.append(c))
    monkeypatch.setattr(NS, "_load_cache_series", lambda c: pd.Series(dtype=float))
    out = NS.backfill_to_gs(["AAA11"])
    r = out["results"][0]
    assert r["error"].startswith(RS.SOURCE_RIGHTS_UNVERIFIED)
    assert not written and not cached
    assert out["n_ok"] == 0


# ── 分類：兩原因碼互斥分列 ─────────────────────────────────────────────
RIGHTS = f"{RS.SOURCE_RIGHTS_UNVERIFIED}: 保存權利未核，不寫本機 cache／雲端（缺≠0）"


def test_classify_rights_unverified_is_separate_from_isolation():
    c = W._classify(_res([_row("AAA11", RIGHTS, 5), _row("BBB22", ISO)]))
    assert c["rights_unverified"] == 1 and c["isolated"] == 1 and c["fetch_failed"] == 0
    assert c["hold"] and not c["pure_isolation"] and not c["mixed"]


def test_classify_hold_false_when_real_failure_present():
    c = W._classify(_res([_row("AAA11", RIGHTS, 5), _row("BBB22", "抓不到")]))
    assert not c["hold"] and c["mixed"] and c["fetch_failed"] == 1


def test_masked_reason_rights_unverified_keeps_code(monkeypatch):
    monkeypatch.setattr(W, "_MASK", lambda t: t)
    out = W._reason(RIGHTS, "fetch")
    assert RS.SOURCE_RIGHTS_UNVERIFIED in out and "fetch_failed" not in out and RS.REASON not in out


# ══ ⑤ 公開輸出隱私：假代號不得出現在 stderr／summary（含遮蔽層失效時）══════════════════
FAKE = ["ZQXV9", "KJHW7", "PLMN3"]


def _public_run(monkeypatch, tmp_path, capsys, results, *, identity_mask=True):
    import sys as _sys
    import services.nav_history_gs as GS
    import services.nav_history_store as ST
    summ = tmp_path / "summary.md"
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: list(FAKE))
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(ST, "backfill_to_gs", lambda codes: results)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    if identity_mask:   # 遮蔽層完全失效：輸出本身仍不得含代號（結構性省略）
        monkeypatch.setattr(W, "_build_mask", lambda codes: (lambda t: t))
    rc = W.main([])
    cap = capsys.readouterr()
    return rc, cap.out + cap.err + (summ.read_text(encoding="utf-8") if summ.exists() else "")


def _mixed_results():
    return _res([
        _row(FAKE[0], None, 5, date_min="2024-01-01", date_max="2024-02-01", source="x"),
        _row(FAKE[1], "Gate 0 衝突", 3, blocked=True),
        _row(FAKE[2], "x", 2, ccy_refused="幣別 USD≠TWD"),
    ], gs_written=1, n_blocked=1, n_ccy_refused=1)


def test_public_output_contains_no_codes_even_if_mask_fails(monkeypatch, tmp_path, capsys):
    rc, out = _public_run(monkeypatch, tmp_path, capsys, _mixed_results())
    assert [c for c in FAKE if c in out.upper()] == []
    assert "Gate 0" in out and rc == 1       # 聚合資訊與非 0 仍在


def test_public_output_hold_has_no_codes(monkeypatch, tmp_path, capsys):
    rc, out = _public_run(monkeypatch, tmp_path, capsys, _res([_row(c, ISO) for c in FAKE]))
    assert [c for c in FAKE if c in out.upper()] == []
    assert rc == 1 and "HOLD" in out


def test_mutant_tag_leaking_code_is_caught(monkeypatch, tmp_path, capsys):
    """突變：_tag 回傳原代號（遮蔽失效時）→ 輸出含代號 → 守衛必紅。"""
    monkeypatch.setattr(W, "_tag", lambda r: str(r.get("code", "")))
    _, out = _public_run(monkeypatch, tmp_path, capsys, _mixed_results())
    assert [c for c in FAKE if c in out.upper()] != []


def test_local_mode_still_shows_codes(monkeypatch, tmp_path, capsys):
    import services.nav_history_gs as GS
    import services.nav_history_store as ST
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: list(FAKE))
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(ST, "backfill_to_gs", lambda codes: _mixed_results())
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    W.main([])
    cap = capsys.readouterr()
    assert FAKE[1] in (cap.out + cap.err)    # 本機／NAS 保留代號供除錯

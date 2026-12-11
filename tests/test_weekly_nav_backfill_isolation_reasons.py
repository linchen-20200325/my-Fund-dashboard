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


def _iso(code):
    return _row(code, ISO, reason_code=REASON)


# ── 分類（五情境合成）────────────────────────────────────────────────
def test_pure_isolation():
    c = W._classify(_res([_iso(x) for x in CODES]))
    assert c["pure_isolation"] and c["isolated"] == 3 and not c["mixed"] and c["fetch_failed"] == 0
    assert not c["write_failed"] and not c["already_complete"] and c["not_yet_published"] is None


def test_mixed_isolated_plus_real_failure_and_ok():
    c = W._classify(_res([_iso("AAA11"), _row("BBB22", "抓不到"), _row("CCC33", None, 5)], gs_written=2))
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


_CHAIN_LABELS = ["tcb_moneydj", "moneydj_www", "moneydj_nav30", "insurance_subdomain", "bank_platform", "yahoo_finance"]


@pytest.mark.isolation_default
@pytest.mark.parametrize("label", _CHAIN_LABELS)
def test_persist_gate_chain_labels_are_isolated_not_unverified(label):
    """G1 L-3：回填鏈實際產出的 MoneyDJ 引擎／Yahoo 標籤＝已證 tos_restricted（登記簿），應判 restricted_source_isolated，
    不得被當成『權利未證』（兩碼互斥，錯分會誤導補救方向）。含帶括號後綴的寫法。"""
    assert RS.persist_gate(label) == (False, RS.REASON)
    assert RS.persist_gate(f"{label}(ISIN)") == (False, RS.REASON)


@pytest.mark.isolation_default
@pytest.mark.parametrize("label", _CHAIN_LABELS)
def test_persist_gate_chain_labels_follow_registry_not_a_hardcoded_list(monkeypatch, label):
    """分類來自登記簿：單位被判為非隔離且未證公開可用 → 退回 fail-closed 的 rights_unverified（證明不是寫死受限）。"""
    import shared.source_license as SL
    monkeypatch.setattr(RS, "is_isolated_unit", lambda u: False)
    monkeypatch.setattr(RS, "host_status", lambda h: None)
    monkeypatch.setattr(SL, "is_public_allowed", lambda u, *a, **k: False)
    assert RS.persist_gate(label) == (False, RS.SOURCE_RIGHTS_UNVERIFIED)
    monkeypatch.setattr(SL, "is_public_allowed", lambda u, *a, **k: True)   # 登記簿證明可保存才放行
    assert RS.persist_gate(label) == (True, "")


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


def _rts(code, fetched=5):
    return _row(code, RIGHTS, fetched, reason_code=RS.SOURCE_RIGHTS_UNVERIFIED)


def test_classify_rights_unverified_is_separate_from_isolation():
    c = W._classify(_res([_rts("AAA11"), _iso("BBB22")]))
    assert c["rights_unverified"] == 1 and c["isolated"] == 1 and c["fetch_failed"] == 0
    assert c["hold"] and not c["pure_isolation"] and not c["mixed"]


def test_classify_hold_false_when_real_failure_present():
    c = W._classify(_res([_rts("AAA11"), _row("BBB22", "抓不到")]))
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
    rc, out = _public_run(monkeypatch, tmp_path, capsys, _res([_iso(c) for c in FAKE]))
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


# ══ AI2 #1638 新 head：M-1 summary fail-closed／O1 突變補斷言／D1 輕微／混合置頂 ═══════════════
def _summary_only(monkeypatch, tmp_path, results, *, mask=None):
    """直接呼叫 `_step_summary`（最差情境：不在 CI、`_MASK` 為 None、Gate0／幣別資料帶明文代號）。"""
    summ = tmp_path / "s.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(W, "_MASK", mask)
    blocked = [r for r in results["results"] if r.get("blocked")]
    ccy = [r for r in results["results"] if r.get("ccy_refused")]
    W._step_summary(results, blocked, ccy)
    return summ.read_text(encoding="utf-8")


def _leaky_results():
    """Gate0 的 error／幣別理由都夾帶明文代號與名稱（最差情境）。"""
    return _res([
        _row(FAKE[0], f"Gate 0 差異 ({FAKE[0]} 2026-12-01) 基金名稱X", 3, blocked=True),
        _row(FAKE[1], "x", 2, ccy_refused=f"幣別 USD≠TWD ({FAKE[1].lower()})"),
        _row(FAKE[2], None, 4),
    ], gs_written=1, n_blocked=1, n_ccy_refused=1, gs_error=f"雲端寫入失敗：{FAKE[2]}")


def test_summary_never_writes_codes_even_when_mask_is_none(monkeypatch, tmp_path):
    out = _summary_only(monkeypatch, tmp_path, _leaky_results(), mask=None)
    assert [c for c in FAKE if c in out.upper()] == []
    assert "基金名稱X" not in out
    assert "### 🔴 被 Gate 0 擋下" in out and "### 🟠 幣別不一致" in out      # 兩段都在、只是序號化
    assert "| #1 |" in out


def test_summary_mutant_leaky_blocked_row_is_caught(monkeypatch, tmp_path):
    """突變：Gate0 段改回明文（public 旗標失效）→ 守衛必紅。"""
    orig = W._reason
    monkeypatch.setattr(W, "_reason", lambda t, k, public=False: orig(t, k, public=False))
    out = _summary_only(monkeypatch, tmp_path, _leaky_results(), mask=None)
    assert [c for c in FAKE if c in out.upper()] != []


def test_summary_mutant_leaky_ccy_section_is_caught(monkeypatch, tmp_path):
    """突變：幣別段表格回到逐檔代號 → 守衛必紅（兩段分別有守）。"""
    import re as _re
    src = open(W.__file__, encoding="utf-8").read()
    assert "| #{i} | {_ccy_outcome(r)} |" in src       # 現行實作是序號化
    r = _leaky_results()
    out = _summary_only(monkeypatch, tmp_path, r, mask=None)
    assert not _re.search(r"\|\s*`?(ZQXV9|KJHW7|PLMN3)`?\s*\|", out, _re.I)


# ── O1：突變存活補斷言 ──────────────────────────────────────────────
def test_not_fetched_count_excludes_isolated_rows(monkeypatch, tmp_path):
    res = _res([_iso("AAA11"), _row("BBB22", "抓不到"), _row("CCC33", None, 5)], gs_written=1)
    out = _summary_only(monkeypatch, tmp_path, res)
    assert "抓不到:**1** 檔" in out                      # 只有真失敗那 1 檔；隔離不算
    assert "來源已隔離，暫停取數（HOLD，非失敗）:**1** 檔" in out


def test_reason_code_in_middle_of_error_text_is_not_isolation(monkeypatch):
    """負控：原因碼字樣出現在字串中段／無結構化 reason_code → 不算隔離（防 startswith→contains 突變）。"""
    mid = _row("AAA11", f"抓取失敗：上游訊息含 {REASON} 字樣", 0)
    c = W._classify(_res([mid]))
    assert c["isolated"] == 0 and c["fetch_failed"] == 1 and not c["hold"]
    monkeypatch.setattr(W, "_MASK", lambda t: t)
    assert "fetch_failed" in W._reason(f"abc {REASON} def", "fetch")      # 文字路徑只認開頭


def test_gate0_blocked_row_is_not_counted_as_fetch_failed():
    c = W._classify(_res([_row("AAA11", "Gate 0 衝突", 3, blocked=True), _row("BBB22", "抓不到")], n_blocked=1))
    assert c["gate0"] == 1 and c["fetch_failed"] == 1 and not c["hold"]


# ── D1：混合且 n_ok＝0 不得稱「全數抓不到」；結構化碼 ─────────────────────────
def _run_main(monkeypatch, tmp_path, capsys, res):
    import services.nav_history_gs as GS
    import services.nav_history_store as ST
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: list(FAKE))
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(ST, "backfill_to_gs", lambda codes: res)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    rc = W.main([])
    cap = capsys.readouterr()
    return rc, cap.out + cap.err


def test_mixed_with_zero_ok_never_says_all_failed(monkeypatch, tmp_path, capsys):
    res = _res([_iso("AAA11"), _row("BBB22", "抓不到"), _row("CCC33", "抓不到")])
    rc, out = _run_main(monkeypatch, tmp_path, capsys, res)
    assert rc == 1 and "全數抓不到" not in out and "權利阻塞＝未完成累積" in out


def test_all_real_failures_still_says_all_failed(monkeypatch, tmp_path, capsys):
    rc, out = _run_main(monkeypatch, tmp_path, capsys, _res([_row(c, "抓不到") for c in FAKE]))
    assert rc == 1 and "全數抓不到" in out


def test_classification_uses_structured_code_not_error_text():
    """error 以原因碼開頭但沒有結構化 reason_code → 不算隔離（以碼比對，不掃字串）。"""
    c = W._classify(_res([_row("AAA11", ISO)]))
    assert c["isolated"] == 0 and c["fetch_failed"] == 1


# ── 混合批次置頂：部分完成 ───────────────────────────────────────────
def test_partial_completion_banner_on_top_of_log_and_summary(monkeypatch, tmp_path, capsys):
    res = _res([_row("AAA11", None, 5), _iso("BBB22"), _iso("CCC33")], gs_written=3)
    summ = tmp_path / "s.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    rc, out = _run_main(monkeypatch, tmp_path, capsys, res)      # 內部會 delenv summary；再單獨驗 summary
    assert "部分完成：2 檔因來源隔離／保存權利未證未寫入" in out
    assert out.index("部分完成") < out.index("原因分列")          # 置頂於分列之前
    s = _summary_only(monkeypatch, tmp_path, res)
    assert s.splitlines()[2].startswith("> ⚠️ 部分完成")          # summary 標題後第一個區塊


def test_no_banner_when_nothing_held_or_nothing_ok():
    assert W._partial_banner(W._classify(_res([_row("AAA11", None, 5)]))) == ""
    assert W._partial_banner(W._classify(_res([_iso("AAA11")]))) == ""


# ══ D1 補六十四／O1 補強 ═══════════════════════════════════════════════
def test_ci_mode_reason_never_returns_free_text_even_when_mask_is_none(monkeypatch):
    """CI 模式下 `_MASK is None`（遮蔽層缺席）→ 原因欄仍只輸出固定原因碼，不回傳含代號的自由文字。"""
    monkeypatch.setattr(W, "_MASK", None)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    out = W._reason(f"Gate 0 差異 ({FAKE[0]} 2026-12-01)", "gate0")
    assert FAKE[0] not in out and "gate0_integrity_mismatch" in out
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert FAKE[0] in W._reason(f"Gate 0 差異 ({FAKE[0]} 2026-12-01)", "gate0")   # 本機保留原文


def test_mutant_reason_ignoring_ci_mode_is_caught(monkeypatch):
    monkeypatch.setattr(W, "_MASK", None)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(W, "_ci_mode", lambda: False)    # 突變：CI 判斷失效
    assert FAKE[0] in W._reason(f"x {FAKE[0]}", "fetch")  # 失效時外露→正式版以 _ci_mode 擋住，此處證明守衛有效


def test_not_fetched_count_excludes_rights_unverified_in_summary_and_log(monkeypatch, tmp_path, capsys):
    res = _res([_rts("AAA11"), _iso("BBB22"), _row("CCC33", "抓不到")], gs_written=0)
    out = _summary_only(monkeypatch, tmp_path, res)
    assert "抓不到:**1** 檔" in out and "保存權利未證，未寫入（HOLD，非失敗）:**1** 檔" in out
    rc, log = _run_main(monkeypatch, tmp_path, capsys, res)
    assert "1 檔抓不到" in log and rc == 1                # 隔離與權利未證都不算進「抓不到」


# ══ O1 comment 7612855120：權利分支端到端鎖（只加測試）═══════════════════════════
def _stub_success_unverified_source(monkeypatch):
    """stub 成功取數＋『非隔離的未核來源』：隔離早退繞過、主機／單位皆非隔離、登記簿不放行 → persist_gate 判 rights_unverified。"""
    import pandas as pd
    import services.moneydj_fetcher as MF
    import services.nav_history_gs as GS
    import services.nav_history_store as NS
    monkeypatch.setattr(RS, "is_isolated_moneydj_persist", lambda: False)
    monkeypatch.setattr(RS, "is_isolated_unit", lambda u: False)
    monkeypatch.setattr(RS, "host_status", lambda h: None)
    s = pd.Series([10.0, 10.1], index=pd.to_datetime(["2024-01-02", "2024-01-03"]), dtype=float)
    monkeypatch.setattr(MF, "auto_fetch_moneydj", lambda code, **kw: {"series": s, "fund_name": "X"})
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(GS, "load_points", lambda *a, **k: [])
    monkeypatch.setattr(GS, "append_points", lambda pts, **kw: {"written": len(pts), "skipped": 0})
    monkeypatch.setattr(NS, "_save_cache_series", lambda c, x: None)
    monkeypatch.setattr(NS, "_load_cache_series", lambda c: pd.Series(dtype=float))


@pytest.mark.isolation_default
def test_e2e_unverified_source_rows_carry_structured_code_and_hold_exit1(monkeypatch, tmp_path, capsys):
    _stub_success_unverified_source(monkeypatch)
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: ["AAA11", "BBB22"])
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    summ = tmp_path / "s.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    import services.nav_history_store as NS
    out = NS.backfill_to_gs(["AAA11", "BBB22"])
    assert [r["reason_code"] for r in out["results"]] == [RS.SOURCE_RIGHTS_UNVERIFIED] * 2   # 結構化碼必須存在
    rc = W.main([])
    cap = capsys.readouterr()
    text = cap.out + cap.err + summ.read_text(encoding="utf-8")
    assert rc == 1                                                    # 不掩紅
    assert "HOLD" in text and "保存權利未證=2 檔" in text            # 權利分支生效
    assert "全數抓不到" not in text and "抓不到:**0** 檔" in text    # 沒被當成真取數失敗


def test_not_fetched_count_deducts_rights_unverified_exactly(monkeypatch, tmp_path, capsys):
    """鎖『抓不到』＝n_fail − blocked − isolated − rights（兩處：summary 與 log），各扣一檔。"""
    res = _res([_rts("AAA11"), _rts("BBB22"), _iso("CCC33"), _row("DDD44", "抓不到"), _row("EEE55", None, 5)], gs_written=1)
    out = _summary_only(monkeypatch, tmp_path, res)
    assert "抓不到:**1** 檔" in out
    _, log = _run_main(monkeypatch, tmp_path, capsys, res)
    assert "1 檔抓不到" in log


# ── D1 補六十七：逐行顯示讀結構化 reason_code，不依賴 error 文字前綴 ─────────────────────
@pytest.mark.parametrize("code,fixed", [(REASON, REASON), ("source_rights_unverified", "source_rights_unverified")])
@pytest.mark.parametrize("ci", [True, False])
def test_row_display_follows_reason_code_even_if_text_has_no_prefix(monkeypatch, tmp_path, capsys, code, fixed, ci):
    res = _res([_row("AAA11", "某段與原因碼無關的自由文字", 0, reason_code=code)])
    import services.nav_history_gs as GS
    import services.nav_history_store as ST
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: ["AAA11"])
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(ST, "backfill_to_gs", lambda codes: res)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    if ci:
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
    else:
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    W.main([])
    cap = capsys.readouterr()
    out = cap.out + cap.err
    if ci:
        row = [ln for ln in out.splitlines() if "⏸" in ln and "【" in ln]
        assert row and all(fixed in ln for ln in row) and "fetch_failed" not in "".join(row)


def test_reason_never_returns_raw_text_in_ci_even_without_mask(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(W, "_MASK", None)
    assert "機密名稱" not in W._reason("機密名稱 https://x.invalid", "fetch")
    assert W._reason("任意", "fetch", code=REASON).startswith(REASON)

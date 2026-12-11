"""G1 預掃 R-1：公開 CI log 不出現持倉／追蹤代碼（fetch_nav_cache／weekly_switch_notify／watchlist_push）。
GITHUB_ACTIONS=true 下 stdout+stderr 不含已登記的測試代碼；本機（非 CI）照印。全離線（HTTP 一律替身拋錯）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared import log_redact as LR  # noqa: E402

CODE = "ZQXK77"


@pytest.fixture(autouse=True)
def _clean():
    LR.clear()
    yield
    LR.clear()


def test_redact_unit_ci_vs_local(monkeypatch):
    LR.register([CODE, "ab"])               # 長度 <3 忽略
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert LR.redact(f"x {CODE} y zqxk77 {CODE}1") == f"x {LR.MASK} y {LR.MASK} {CODE}1"   # 大小寫不拘；邊界內才換
    monkeypatch.delenv("GITHUB_ACTIONS")
    assert CODE in LR.redact(f"x {CODE}")


def _boom(*a, **k):
    raise RuntimeError(f"net down {CODE}")      # 連例外文字也夾帶代碼


@pytest.mark.parametrize("ci", [True, False])
@pytest.mark.parametrize("fn_name", ["fetch_moneydj_history", "fetch_moneydj_30day", "fetch_allianzgi_history",
                                     "fetch_sitca_history", "fetch_cnyes_history", "fetch_yahoo_finance_history"])
def test_fetch_nav_cache_sources_mask_code_in_ci(monkeypatch, capsys, fn_name, ci):
    import scripts.fetch_nav_cache as FN
    if ci:
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
    else:
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    FN._register_codes([CODE])
    monkeypatch.setattr(FN.SESSION, "get", _boom)
    monkeypatch.setattr(FN.SESSION, "post", _boom, raising=False)
    import requests
    monkeypatch.setattr(requests, "get", _boom)
    try:
        getattr(FN, fn_name)(CODE)
    except Exception:  # noqa: BLE001 — 本測只看輸出
        pass
    cap = capsys.readouterr()
    blob = cap.out + cap.err
    if ci:
        assert CODE not in blob and "zqxk77" not in blob.lower()
    else:
        assert blob == "" or CODE in blob or fn_name not in ("fetch_sitca_history",)   # 本機照印（sitca 必印）


def test_fetch_nav_cache_sitca_prints_code_locally_and_masks_in_ci(monkeypatch, capsys):
    import scripts.fetch_nav_cache as FN
    FN._register_codes([CODE])
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    FN.fetch_sitca_history(CODE)
    assert CODE in capsys.readouterr().out
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    FN.fetch_sitca_history(CODE)
    assert CODE not in capsys.readouterr().out


def test_fetch_nav_cache_step_summary_masks_codes(monkeypatch, tmp_path, capsys):
    import scripts.fetch_nav_cache as FN
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    summ = tmp_path / "s.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    FN._register_codes([CODE, "QQQ111", "RRR222"])
    FN._emit_coverage_alert([{"code": CODE, "count": 0, "fresh": False},
                             {"code": "QQQ111", "count": 0, "fresh": False},
                             {"code": "RRR222", "count": 5, "fresh": True}])
    text = summ.read_text(encoding="utf-8") + capsys.readouterr().out
    for c in (CODE, "QQQ111", "RRR222"):
        assert c not in text


def test_weekly_switch_notify_log_masks_registered_codes(monkeypatch, capsys):
    import scripts.weekly_switch_notify as W
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    LR.register([CODE])
    W._log(f"略過 {CODE}:抓取未成功")
    cap = capsys.readouterr()
    assert CODE not in cap.err + cap.out and "略過" in cap.err
    monkeypatch.delenv("GITHUB_ACTIONS")
    W._log(f"略過 {CODE}:x")
    assert CODE in capsys.readouterr().err


def test_watchlist_push_build_message_logs_mask_codes(monkeypatch, capsys):
    import scripts.watchlist_push as WP
    monkeypatch.setenv("GITHUB_ACTIONS", "true")

    def fetch(code):
        raise RuntimeError("x")
    WP.build_message([CODE], fetch_fn=fetch, hist_fn=None, as_of="2026-01-01")
    cap = capsys.readouterr()
    assert "抓取失敗" in cap.out and CODE not in cap.out + cap.err


def test_register_also_masks_base_of_suffixed_code(monkeypatch):
    LR.register(["ABC123-XY"])
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    out = LR.redact("a ABC123-XY b ABC123 c")
    assert "ABC123" not in out


@pytest.mark.parametrize("dry", [True, False])
def test_watchlist_push_main_masks_codes_and_names_in_ci(monkeypatch, capsys, dry):
    import scripts.watchlist_push as WP
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("WATCH_CSV_URL", "https://example.invalid/x.csv")
    monkeypatch.setattr(WP, "fetch_csv", lambda u, **k: "code\nZQXK77\nQWER88-AB\n")
    monkeypatch.setattr(WP, "extract_items_from_csv", lambda t: ["ZQXK77", "QWER88-AB"])
    monkeypatch.setattr(WP, "_default_fetch", lambda c: {"fund_name": "機密基金名稱甲", "nav": 1.0})
    monkeypatch.setattr(WP, "build_message", lambda items, **k: "機密基金名稱甲 ZQXK77 QWER88-AB")
    monkeypatch.setattr(WP, "send", lambda m, **k: {"sent": 1, "chunks": 1})
    WP.main(["--dry-run"] if dry else [])
    cap = capsys.readouterr()
    blob = cap.out + cap.err
    for frag in ("ZQXK77", "QWER88", "機密基金名稱甲"):
        if dry or frag != "機密基金名稱甲":
            assert frag not in blob, frag
    assert "2 檔" in blob

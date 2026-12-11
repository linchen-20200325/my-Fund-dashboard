"""公開 Actions log 隱私（G1 #1296 c7605537883 L1–L3）＋快取讀取端壞代號（G1 R1/R2）。
CI（GITHUB_ACTIONS=true）下 stdout／stderr 不得含持倉名稱／代碼／本金儲存格原值。全 monkeypatch、離線。"""
from __future__ import annotations

import datetime as _dt
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fund_fetcher  # noqa: F401,E402
from repositories.policy import _helpers as H  # noqa: E402

SECRET_RAW = "ZZ秘密本金77123"
SECRET_NAME = "機密持倉基金甲"
SECRET_CODE = "SECRETC9"


def test_invest_twd_parse_failure_logs_category_only(capsys):
    H._normalize_invest_twd(SECRET_RAW)
    H._normalize_invest_twd_or_none(SECRET_RAW)
    df = pd.DataFrame({"invest_twd": [SECRET_RAW, "1,000"]})
    H.normalize_invest_twd_column(df, source="t")
    cap = capsys.readouterr()
    blob = cap.out + cap.err
    assert SECRET_RAW not in blob and "原始值" not in blob
    assert "非數值" in blob and "invest_twd" in blob      # 仍告知失敗類別與欄位
    # registry（UI 私有畫面）維持原樣，不受影響
    assert any(SECRET_RAW in e["reason"] for e in H.get_invest_twd_parse_errors())


def test_invest_twd_inf_logs_category_only(capsys):
    H._normalize_invest_twd("inf")
    cap = capsys.readouterr()
    assert "原始值" not in cap.err and "數值無界" in cap.err


def test_dividend_notify_dry_run_masks_names_in_ci(monkeypatch, capsys):
    from scripts import dividend_calendar_notify as M
    import scripts.weekly_switch_notify as W
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(W, "_load_client_and_sheet", lambda: ("c", "s"))
    monkeypatch.setattr(W, "_read_holdings", lambda c, s: [SECRET_CODE])
    monkeypatch.setattr(W, "_read_watchlist", lambda: [])
    divs = [{"ex_date": _dt.date(2025, m, 14).isoformat(), "pay_date": _dt.date(2025, m, 14).isoformat(),
             "amount": 0.05, "yield_pct": 6.0} for m in range(1, 13)]
    monkeypatch.setattr(M, "_fetch_divs", lambda codes: [
        {"code": c, "name": SECRET_NAME, "house": "", "dividends": divs} for c in codes])
    assert M.main(["--dry-run"]) == 0
    cap = capsys.readouterr()
    blob = cap.out + cap.err
    assert SECRET_NAME not in blob and SECRET_CODE not in blob
    assert "已遮罩" in blob


def test_dividend_notify_dry_run_local_still_previews(monkeypatch, capsys):
    from scripts import dividend_calendar_notify as M
    import scripts.weekly_switch_notify as W
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(W, "_load_client_and_sheet", lambda: ("c", "s"))
    monkeypatch.setattr(W, "_read_holdings", lambda c, s: [SECRET_CODE])
    monkeypatch.setattr(W, "_read_watchlist", lambda: [])
    monkeypatch.setattr(M, "_fetch_divs", lambda codes: [
        {"code": c, "name": SECRET_NAME, "house": "", "dividends": []} for c in codes])
    M.main(["--dry-run"])
    assert "已遮罩" not in capsys.readouterr().out


def _fake_pool(monkeypatch, fail_write: bool = False):
    from scripts import fill_pool_currency as F
    import repositories.pool_repository as PR
    entry = types.SimpleNamespace(code=SECRET_CODE, name=f"{SECRET_NAME}(美元)", currency="")

    def _add(e):
        if fail_write:
            raise RuntimeError("boom")
    monkeypatch.setattr(PR, "_gs_enabled", lambda: True)
    monkeypatch.setattr(PR, "list_pool", lambda: [entry])
    monkeypatch.setattr(PR, "add_or_update", _add)
    monkeypatch.setattr(sys, "argv", ["fill_pool_currency"] + ([] if fail_write else ["--dry-run"]))
    return F


@pytest.mark.parametrize("fail_write", [False, True])
def test_fill_pool_currency_masks_in_ci(monkeypatch, capsys, fail_write):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    F = _fake_pool(monkeypatch, fail_write)
    F.main()
    cap = capsys.readouterr()
    blob = cap.out + cap.err
    assert SECRET_NAME not in blob and SECRET_CODE not in blob
    assert "選股池 1 檔" in blob                      # 只留筆數


def test_fill_pool_currency_local_lists_entries(monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    F = _fake_pool(monkeypatch)
    F.main()
    assert SECRET_CODE in capsys.readouterr().out


# ── G1 R1/R2：scripts/fetch_nav_cache 讀取端壞代號＝absent；最終路徑須在快取根之下 ──
def test_load_cache_bad_code_is_absent_not_raise(tmp_path, monkeypatch):
    import scripts.fetch_nav_cache as FN
    monkeypatch.setattr(FN, "CACHE_DIR", tmp_path / "nav")
    (tmp_path / "nav").mkdir()
    (tmp_path / "secret.json").write_text('{"leak": 1}', encoding="utf-8")
    for bad in ("../secret", "a/b", "", "ab", "TLZF9\n", "ſſſ", None):
        assert FN.load_cache(bad) == {}


def test_load_cache_good_code_reads(tmp_path, monkeypatch):
    import scripts.fetch_nav_cache as FN
    monkeypatch.setattr(FN, "CACHE_DIR", tmp_path)
    (tmp_path / "TLZF9.json").write_text('{"ok": 1}', encoding="utf-8")
    assert FN.load_cache("tlzf9") == {"ok": 1}


def test_cache_path_root_containment_assertion(tmp_path, monkeypatch):
    """縱深：即使格式閘被放寬，最終路徑也須在快取根之下（symlink 檔逃逸＝拒絕；讀取端視為 absent）。"""
    import scripts.fetch_nav_cache as FN
    root = tmp_path / "nav"
    root.mkdir()
    outside = tmp_path / "out"
    outside.mkdir()
    (outside / "x.json").write_text('{"leak": 1}', encoding="utf-8")
    (root / "ESC99.json").symlink_to(outside / "x.json")
    (root / "OKAY1.json").write_text('{"ok": 1}', encoding="utf-8")
    monkeypatch.setattr(FN, "CACHE_DIR", root)
    assert FN._cache_path("OKAY1").parent == root
    with pytest.raises(ValueError):
        FN._cache_path("ESC99")
    assert FN.load_cache("ESC99") == {}                      # 不讀到根外檔
    import shared.cache_code as CC
    monkeypatch.setattr(CC, "safe_cache_code", lambda c: "../escape")   # 格式閘被繞過的假設
    with pytest.raises(ValueError):
        FN._cache_path("whatever")


def test_save_cache_bad_code_skipped_loud(tmp_path, monkeypatch, capsys):
    import scripts.fetch_nav_cache as FN
    monkeypatch.setattr(FN, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(FN, "_sources_ok", lambda s: (True, ""))
    assert FN.save_cache("../evil", [], "src") is False
    assert not list(tmp_path.glob("**/*.json"))
    assert "不合格" in capsys.readouterr().out


# ── G1 N1／N2（實跑路徑）──
def test_dividend_fetch_skip_log_has_no_code(monkeypatch, capsys):
    from scripts import dividend_calendar_notify as M
    import services.moneydj_fetcher as MF

    def boom(c, *a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(MF, "auto_fetch_moneydj", boom)
    assert M._fetch_divs([SECRET_CODE]) == []
    cap = capsys.readouterr()
    assert SECRET_CODE not in cap.out + cap.err and "RuntimeError" in cap.out + cap.err


def test_save_cache_logs_mask_code_in_ci(tmp_path, monkeypatch, capsys):
    import scripts.fetch_nav_cache as FN
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(FN, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(FN, "_sources_ok", lambda s: (True, ""))
    assert FN.save_cache(SECRET_CODE, [], "src") is True
    monkeypatch.setattr(FN, "_sources_ok", lambda s: (False, "blocked"))
    assert FN.save_cache(SECRET_CODE, [], "src") is False
    cap = capsys.readouterr()
    assert SECRET_CODE not in cap.out + cap.err and "已遮罩" in cap.out


# ── GPT 12/11 ③：錯誤訊息只報類型／長度／原因，不回顯輸入片段 ──
def assert_no_echo(msg: str, raw: str, min_len: int = 3) -> None:
    """O1 T-2：輸入任何連續 ≥ min_len 字元的子字串都不得出現在訊息裡（比「列舉幾個片段」強）。"""
    for i in range(len(raw) - min_len + 1):
        for j in range(i + min_len, len(raw) + 1):
            frag = raw[i:j]
            assert frag not in msg, f"訊息回顯了輸入片段 {frag!r}"


@pytest.mark.parametrize("bad", ["../SECRETXY/etc", "ab", "SECRET 99!", "秘密代號ABC", "x" * 40, "Qz9!#k_77"])
def test_safe_cache_code_error_does_not_echo_input(bad):
    from shared.cache_code import safe_cache_code
    with pytest.raises(ValueError) as ei:
        safe_cache_code(bad)
    msg = str(ei.value)
    assert_no_echo(msg, bad)
    assert "長度" in msg or "類型" in msg


@pytest.mark.parametrize("bad", [None, 123, b"abc"])
def test_safe_cache_code_error_non_str_reports_type_only(bad):
    from shared.cache_code import safe_cache_code
    with pytest.raises(ValueError) as ei:
        safe_cache_code(bad)
    assert "類型" in str(ei.value)


def test_csv_precheck_error_does_not_echo_codes(tmp_path, monkeypatch):
    import services.nav_history_store as NS
    src = open(NS.__file__, encoding="utf-8").read()
    assert "repr(c[:20])" not in src and "repr(code[:8])" not in open(
        __import__("shared.cache_code", fromlist=["x"]).__file__, encoding="utf-8").read()

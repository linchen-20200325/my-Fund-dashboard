"""G-LOG-1：公開 repo 的 Actions log／Step Summary 不得外露持倉∪選股池基金代號。

守衛：`GITHUB_ACTIONS=true` 下 stdout／stderr／Step Summary 皆不含任何輸入代號（只剩計數與序號 `#i/N`）；
本機／NAS（無該 env）保留原輸出；拔掉遮蔽（mutant）必紅。全 monkeypatch，不打網路。
"""
import sys

import pytest

import scripts.weekly_nav_backfill as W

CODES = ["ACDD01", "jfzn3", "TLZF9", "ZZFN"]


def _results():
    return {
        "n_ok": 1, "n_fail": 3, "n_blocked": 1, "n_ccy_refused": 1, "gs_written": 5,
        "gate_mode": "enforce", "gs_error": None,
        "results": [
            {"code": "ACDD01", "error": None, "fetched": 10, "date_min": "2026-01-01",
             "date_max": "2026-12-01", "source": "moneydj"},
            {"code": "JFZN3", "error": "Gate 0 差異 (JFZN3 2026-12-01)", "fetched": 3, "blocked": True},
            {"code": "TLZF9", "error": "抓不到 TLZF9", "fetched": 0},
            {"code": "ZZFN", "error": "x", "fetched": 2, "ccy_refused": "幣別 USD≠TWD (zzfn)",
             "gate_blocked": False},
        ],
    }


@pytest.fixture
def run(monkeypatch, tmp_path, capsys):
    def _run(ci: bool, raise_exc: bool = False):
        summ = tmp_path / "summary.md"
        monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
        monkeypatch.setattr(W, "_gather_codes", lambda c, s: [x.upper() for x in CODES])
        import services.nav_history_gs as GS
        import services.nav_history_store as ST

        def _fake_backfill(codes):  # 模擬服務層自己 print 代號到 stderr／stdout
            for c in codes:
                print(f"[backfill_to_gs] {c} 處理中", file=sys.stderr)
                print(f"[backfill_to_gs/stdout] {c} OK")
            if raise_exc:
                raise RuntimeError("Sheet 寫入失敗：ACDD01 與 jfzn3 欄位錯誤")
            return _results()

        monkeypatch.setattr(GS, "is_enabled", lambda: True)
        monkeypatch.setattr(ST, "backfill_to_gs", _fake_backfill)
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
        if ci:
            monkeypatch.setenv("GITHUB_ACTIONS", "true")
        else:
            monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        W.main([])
        cap = capsys.readouterr()
        return cap.out + cap.err + (summ.read_text(encoding="utf-8") if summ.exists() else "")
    return _run


def _strip_cmds(text):
    """`::add-mask::` 是 Actions 工作流程命令（runner 消化並把該值之後的 log 一律 *** 遮蔽），不是 log 內容。"""
    return "\n".join(ln for ln in text.splitlines() if not ln.startswith("::add-mask::"))


def _leaks(text):
    text = _strip_cmds(text)
    return [c for c in CODES if c.upper() in text.upper()]


def test_ci_output_has_no_codes_but_keeps_counts(run):
    out = run(ci=True)
    assert _leaks(out) == []
    assert "將補抓 4 檔" in out          # 計數保留
    assert "(代號略)" in out              # 逐檔不輸出代號（G1 c7612632741 ⑤：結構性省略，不依賴遮蔽層）
    assert "NAV 回填結果" in out         # Step Summary 仍有寫


def test_local_output_keeps_codes(run):
    out = run(ci=False)
    assert set(_leaks(out)) == {c for c in CODES}
    assert "ACDD01, JFZN3, TLZF9, ZZFN" in out


def test_mutant_without_masking_is_caught(monkeypatch, run):
    """拔掉遮蔽（identity）→ CI 輸出必含代號 → 守衛必紅。"""
    monkeypatch.setattr(W, "_build_mask", lambda codes: (lambda t: t))
    monkeypatch.setattr(W, "_tag", lambda r: str(r.get("code", "")))   # 兩層（遮蔽＋結構性省略）都拔掉才會外露
    assert _leaks(run(ci=True)) != []


def test_mask_state_restored_after_main(run):
    run(ci=True)
    assert W._MASK is None
    assert not isinstance(sys.stderr, W._MaskedStream)


def test_mask_boundaries():
    m = W._build_mask(["AB1", "ab12"])
    assert m("x AB12 y ab1, AB123") == "x #2/2 y #1/2, AB123"   # 長者優先、前後為英數不誤傷


def test_ci_downstream_stdout_is_dropped_by_whitelist(run):
    """白名單輸出：服務層 print 的 stdout 行（可能含名稱）CI 下整行丟棄，且不外露代號。"""
    out = run(ci=True)
    assert "[backfill_to_gs/stdout]" not in out and _leaks(out) == []
    assert "已丟棄" in out                                            # 丟棄有計數、不是靜默


def test_mutant_stdout_wrapper_removed_is_caught(monkeypatch, run):
    """拔掉 stdout 包裝（只包 stderr）→ stdout 洩漏 → 守衛必紅。"""
    orig = W._MaskedStream
    monkeypatch.setattr(W, "_MaskedStream",
                        lambda inner, mask, **kw: inner if inner is sys.stdout else orig(inner, mask, **kw))
    assert _leaks(run(ci=True)) != []


def test_ci_uncaught_exception_traceback_is_masked(run):
    """CI：例外訊息含代號 → traceback 仍印出（Fail Loud、exit 1）但不含代號。"""
    out = run(ci=True, raise_exc=True)
    assert "RuntimeError" in out and "Sheet 寫入失敗" in out      # 沒被吞掉（traceback 行帶受控前綴才放行）
    assert "[weekly_nav_backfill][traceback]" in out
    assert _leaks(out) == []
    assert W._MASK is None and not isinstance(sys.stderr, W._MaskedStream)   # finally 仍還原


def test_ci_exception_returns_nonzero_and_local_still_raises(monkeypatch, run):
    with pytest.raises(RuntimeError):
        run(ci=False, raise_exc=True)                              # 本機維持原行為（照常往外拋）
    rc = {}
    orig_main = W.main
    monkeypatch.setattr(W, "main", lambda argv=None: rc.setdefault("rc", orig_main(argv)))
    run(ci=True, raise_exc=True)
    assert rc["rc"] == 1


def test_mutant_traceback_unmasked_is_caught(monkeypatch, run):
    """traceback 路徑不遮蔽（mask 變 identity）→ 例外訊息洩漏代號 → 必紅。"""
    monkeypatch.setattr(W, "_build_mask", lambda codes: (lambda t: t))
    assert _leaks(run(ci=True, raise_exc=True)) != []

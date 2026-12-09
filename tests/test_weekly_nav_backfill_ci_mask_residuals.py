"""G-LOG-1 殘留（O #1510 c7551838723／c7552844681）：fd 層遮蔽（B）與蒐集代號前窗口（C）。

B：`sys.stderr.buffer.write`／`os.write(2,…)`／子行程直寫 fd 也必須遮蔽（以真實子行程驗證）。
C：蒐集代號階段的 print／未捕獲例外不得外露代號（窗口暫存→遮蔽後放行；例外只留型別）。
限制（如實）：僅遮代號、不含基金名稱等其他欄位；既有 Actions log 不刪；無換行且 >4096B 的巨量輸出
以尾端 64B 保留法分段，極端跨段切碎理論上仍可能漏遮（代號長度遠小於 64B，實務不成立）。
"""
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

import scripts.weekly_nav_backfill as W

ROOT = Path(__file__).resolve().parent.parent
CODES = ["ACDD01", "JFZN3"]


def _leak(text: str) -> bool:
    low = text.lower()
    return any(c.lower() in low for c in CODES)


# ── B：fd 層（真實子行程）──────────────────────────────────────────────────────
_CHILD = textwrap.dedent("""
    import os, subprocess, sys
    sys.path.insert(0, {root!r})
    import scripts.weekly_nav_backfill as W
    m = W._build_mask({codes!r})
    f = W._FdMask(m).install() if {install} else None
    os.write(2, b"fd2 ACDD01\\n")
    sys.stderr.buffer.write(b"buf jfzn3\\n"); sys.stderr.buffer.flush()
    subprocess.run(["sh", "-c", "echo child ACDD01 >&2; echo out JFZN3"])
    os.write(1, b"fd1 tail-no-newline acdd01")
    if f: f.restore()
    print("done", file=sys.stderr)
""")


def _run_child(install: bool):
    code = _CHILD.format(root=str(ROOT), codes=CODES, install=install)
    return subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)


def test_fd_mask_covers_buffer_osw_subprocess_and_tail():
    r = _run_child(True)
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert not _leak(out), out
    assert "#1/2" in out and "#2/2" in out and "done" in out          # 已遮成序號、且還原後正常輸出
    assert "tail-no-newline" in out                                   # 無換行殘段結束時有送出


def test_fd_mask_mutant_without_install_leaks():
    """突變：不安裝 fd 層 → buffer／os.write／子行程外露（證明上列斷言真能抓到繞過）。"""
    r = _run_child(False)
    assert _leak(r.stdout + r.stderr)


# ── C：蒐集代號前窗口 ─────────────────────────────────────────────────────────
@pytest.fixture
def ci(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))


def test_window_prints_are_masked_after_codes_known(monkeypatch, ci, capsys):
    def _gather(c, s):
        print("略過壞損選股池項目: ACDD01 無法解析", file=sys.stderr)
        print("stdout jfzn3 讀取")
        return list(CODES)
    monkeypatch.setattr(W, "_gather_codes", _gather)
    import services.nav_history_gs as GS
    monkeypatch.setattr(GS, "is_enabled", lambda: False)             # 蒐集後走 exit 2，不碰網路
    assert W.main([]) == 2
    cap = capsys.readouterr()
    out = cap.out + cap.err
    assert not _leak(out), out
    assert "略過壞損選股池項目" in out                                 # 內容仍保留（只遮代號）


def test_window_uncaught_exception_only_type_exit1(monkeypatch, ci, capsys):
    def _gather(c, s):
        print("progress ACDD01", file=sys.stderr)
        raise ValueError("secret ACDD01 jfzn3")
    monkeypatch.setattr(W, "_gather_codes", _gather)
    assert W.main([]) == 1                                            # Fail Loud，不吞
    cap = capsys.readouterr()
    out = cap.out + cap.err
    assert not _leak(out), out
    assert "ValueError" in out and "已省略" in out


def test_window_exception_local_path_unchanged(monkeypatch, capsys):
    """本機（非 CI）：例外照原樣外拋，不被窗口邏輯吞掉。"""
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: (_ for _ in ()).throw(ValueError("x ACDD01")))
    with pytest.raises(ValueError):
        W.main([])


def test_window_no_client_releases_buffered_output(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet",
                        lambda: (print("loading…", file=sys.stderr), (None, None))[1])
    assert W.main([]) == 2
    cap = capsys.readouterr()
    assert "loading…" in cap.err and "exit 2" in cap.err              # 暫存輸出有放行、不吞


def test_state_restored_after_main(monkeypatch, ci, capsys):
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: list(CODES))
    import services.nav_history_gs as GS
    monkeypatch.setattr(GS, "is_enabled", lambda: False)
    before = (sys.stdout, sys.stderr)
    W.main([])
    assert (sys.stdout, sys.stderr) == before
    assert W._MASK is None and W._FD_MASK is None and W._WINDOW is None
    os.write(2, b"")                                                  # fd 仍可寫（已還原）


def test_main_wires_fd_mask_osw_inside_backfill_is_masked(monkeypatch, ci, capfd):
    """main() 接線：服務層以 os.write(2)／buffer 直寫也被遮蔽（拔掉 install 接線則必紅）。"""
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: list(CODES))
    import services.nav_history_gs as GS
    import services.nav_history_store as ST
    monkeypatch.setattr(GS, "is_enabled", lambda: True)

    def _bf(codes):
        os.write(2, b"direct fd2 ACDD01\n")
        os.write(1, b"direct fd1 jfzn3\n")      # （sys.stderr.buffer 於 pytest 為捕獲物件、非 fd 2，改由子行程測試驗）
        return {"n_ok": 2, "n_fail": 0, "n_blocked": 0, "n_ccy_refused": 0, "gs_written": 1,
                "gate_mode": "enforce", "gs_error": None, "results": []}
    monkeypatch.setattr(ST, "backfill_to_gs", _bf)
    W.main([])
    cap = capfd.readouterr()
    out = cap.out + cap.err
    assert not _leak(out), out
    assert "direct fd2" in out and "direct fd1" in out

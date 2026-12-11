"""共用 CI 公開 log 防護（infra/ci_public_log.py）：
(1) 自 weekly_nav_backfill 原樣抽出的原語行為固定（黃金值＝抽出前版本的輸出；該腳本既有 86 測試另鎖整體行為）；
(2) weekly_switch_notify／dividend_calendar_notify 在 CI 下，服務層 print／os.write／子行程輸出的
    假代號、ISIN、secId、名稱、來源主機不得出現在 stdout／stderr；本機（非 CI）輸出不變。
全離線、全假資料；不取數、不改 exit code。"""
from __future__ import annotations

import io
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from infra import ci_public_log as P  # noqa: E402
from shared import log_redact as LR  # noqa: E402

CODE = "ZQXK77"
ISIN = "XS0000000099"
SECID = "F00000ZZ9Z"
NAME = "機密假名稱基金甲"
HOST = "leaky-fund-host.example.invalid"
LEAKS = (CODE, ISIN, SECID, NAME, HOST)


@pytest.fixture(autouse=True)
def _clean_registry():
    LR.clear()
    yield
    LR.clear()


# ── (1) 原語黃金值（與抽出前 weekly_nav_backfill 輸出逐位元組相同）──────────────────
def test_build_mask_golden():
    m = P.build_mask(["abc123", "US0000000001", "tlzf9", "ABC123"])
    assert m("x ABC123 y us0000000001 z TLZF9! xABC123 ABC1234") == "x #1/4 y #2/4 z #3/4! xABC123 ABC1234"
    assert P.build_mask([])("keep ABC123") == "keep ABC123"


def test_line_filter_golden_and_drop_count():
    dropped = {"lines": 0}
    f = P.LineFilter("[t]", dropped)
    out = f.feed("[t] ok\nsecret line\r[t] ok2\r\nleak\n[t] part")
    out += f.feed("ial\nnoprefix\n")
    assert out == "[t] ok\n[t] ok2\r\n[t] partial\n"
    assert dropped["lines"] == 3            # 'secret line'、'leak'、'noprefix'


def test_lone_cr_cannot_smuggle_a_name_behind_an_allowed_prefix():
    f = P.LineFilter("[t]", {"lines": 0})
    assert NAME not in f.feed(f"[t] ok\r{NAME}\n")


def test_masked_stream_whitelist_and_mask():
    dropped = {"lines": 0}
    buf = io.StringIO()
    s = P.MaskedStream(buf, P.build_mask([CODE]), whitelist=True, make_filter=lambda: P.LineFilter("[t]", dropped))
    s.write(f"[t] {CODE}\n")
    s.write(f"downstream {CODE} {NAME}\n")
    assert buf.getvalue() == "[t] #1/1\n" and dropped["lines"] == 1


def test_safe_traceback_has_no_exception_text():
    try:
        try:
            raise KeyError(CODE)
        except KeyError as e:
            raise ValueError(f"{NAME} {CODE}") from e
    except ValueError as e:
        tb = P.safe_traceback(e)
    assert CODE not in tb and NAME not in tb and "ValueError" in tb and "KeyError" in tb


# ── (2) PublicLogSession：真 fd 層（子行程隔離，才能真的看到 fd 1／2）─────────────────
_CHILD = textwrap.dedent('''
    import os, subprocess, sys
    sys.path.insert(0, {root!r})
    from infra.ci_public_log import PublicLogSession
    from shared.log_redact import redact, register
    register(["{code}"])
    with PublicLogSession("[demo]", mask=redact):
        print("[demo] controlled {code} line", file=sys.stderr)
        print("service print {code} {isin} {secid} {name} {host}")
        print("service err {code}", file=sys.stderr)
        os.write(1, "raw fd {code} {name}\\n".encode())
        os.write(2, "raw fd2 {isin}\\n".encode())
        subprocess.run([sys.executable, "-c", "print('child {secid} {host}')"], check=False)
    print("after session {code}")
''')


def _run_child(ci: bool):
    code = _CHILD.format(root=str(ROOT), code=CODE, isin=ISIN, secid=SECID, name=NAME, host=HOST)
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
    if ci:
        env["GITHUB_ACTIONS"] = "true"
    return subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, env=env, timeout=60)


def test_session_blocks_all_service_layer_outputs_in_ci():
    r = _run_child(ci=True)
    blob = r.stdout + r.stderr
    inside = blob.split("after session")[0]
    for leak in LEAKS:
        assert leak not in inside, leak
    assert "[demo] controlled" in r.stderr and "(代碼已遮罩)" in r.stderr
    assert "已丟棄" in r.stderr                      # 丟棄計數有報


def test_session_is_a_noop_locally():
    r = _run_child(ci=False)
    blob = r.stdout + r.stderr
    for leak in (CODE, ISIN, SECID, NAME, HOST):
        assert leak in blob, leak                       # 本機輸出不變
    assert "已丟棄" not in blob


def test_session_restores_streams_even_when_body_raises(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    out0, err0 = sys.stdout, sys.stderr
    with pytest.raises(SystemExit) as ei:     # CI：例外改成安全 traceback＋SystemExit(1)（不吞、非 0）
        with P.PublicLogSession("[t]"):
            raise RuntimeError("boom")
    assert ei.value.code == 1
    assert sys.stdout is out0 and sys.stderr is err0


# ── (3) 兩支腳本端到端：服務層 print 洩漏不得出現（CI）；本機照舊 ──────────────────────
def _leaky_service(*a, **k):
    print(f"service {CODE} {ISIN} {SECID} {NAME} {HOST}")
    print(f"service err {CODE} {NAME}", file=sys.stderr)
    os.write(1, f"raw {SECID} {HOST}\n".encode())
    return {}


def _run_switch(monkeypatch, capfd, ci: bool):
    import scripts.weekly_switch_notify as W
    if ci:
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
    else:
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(W, "_load_client_and_sheet", lambda: (object(), "sid"))
    monkeypatch.setattr(W, "_read_holdings", lambda c, s: [CODE])
    monkeypatch.setattr(W, "_read_watchlist", lambda: [])
    monkeypatch.setattr(W, "_fetch_rich", _leaky_service)
    import repositories.pool_repository as PR
    monkeypatch.setattr(PR, "list_pool", lambda: [])
    rc = W.main([])
    cap = capfd.readouterr()
    return rc, cap.out + cap.err


def test_weekly_switch_notify_main_hides_service_layer_leaks_in_ci(monkeypatch, capfd):
    rc, blob = _run_switch(monkeypatch, capfd, ci=True)
    assert rc == 1                                       # exit code 不變（全部抓取失敗）
    for leak in LEAKS:
        assert leak not in blob, leak
    assert "全部基金資料抓取失敗" in blob                    # 受控訊息仍在（Fail Loud 不被吞）


def test_weekly_switch_notify_main_unchanged_locally(monkeypatch, capfd):
    rc, blob = _run_switch(monkeypatch, capfd, ci=False)
    assert rc == 1 and CODE in blob and NAME in blob       # 本機（非 CI）輸出不變


def _run_dividend(monkeypatch, capfd, ci: bool):
    import scripts.dividend_calendar_notify as D
    import scripts.weekly_switch_notify as W
    if ci:
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
    else:
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(W, "_load_client_and_sheet", lambda: (object(), "sid"))
    monkeypatch.setattr(W, "_read_holdings", lambda c, s: [CODE])
    monkeypatch.setattr(W, "_read_watchlist", lambda: [])
    monkeypatch.setattr(D, "_fetch_divs", _leaky_service)
    rc = D.main(["--dry-run", "--target-month", "2026-12"])
    cap = capfd.readouterr()
    return rc, cap.out + cap.err


def test_dividend_calendar_notify_main_hides_service_layer_leaks_in_ci(monkeypatch, capfd):
    rc, blob = _run_dividend(monkeypatch, capfd, ci=True)
    assert rc == 1                                       # 全部配息抓取失敗 → exit 1 不變
    for leak in LEAKS:
        assert leak not in blob, leak
    assert "全部基金配息抓取失敗" in blob


def test_dividend_calendar_notify_main_unchanged_locally(monkeypatch, capfd):
    rc, blob = _run_dividend(monkeypatch, capfd, ci=False)
    assert rc == 1 and CODE in blob and NAME in blob


def test_dividend_ci_dry_run_preview_stays_visible_but_masked(monkeypatch, capfd):
    """白名單不得把 CI dry-run 的受控預覽（只含筆數）一起丟掉。"""
    import scripts.dividend_calendar_notify as D
    import scripts.weekly_switch_notify as W
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(W, "_load_client_and_sheet", lambda: (object(), "sid"))
    monkeypatch.setattr(W, "_read_holdings", lambda c, s: [CODE])
    monkeypatch.setattr(W, "_read_watchlist", lambda: [])
    monkeypatch.setattr(D, "_fetch_divs", lambda codes: [{"code": CODE, "name": NAME, "dividends": []}])
    import services.dividend_calendar as DC
    monkeypatch.setattr(DC, "build_month_calendar", lambda *a, **k: {"counts": {"events": 1, "excluded": 0}})
    monkeypatch.setattr(DC, "build_summary_text", lambda cal: f"{NAME} {CODE}")
    monkeypatch.setattr(DC, "build_summary_flex", lambda cal: {"alt_text": NAME, "contents": {}})
    rc = D.main(["--dry-run", "--target-month", "2026-12"])
    cap = capfd.readouterr()
    blob = cap.out + cap.err
    assert rc == 0 and "CI 已遮罩預覽內文" in blob
    assert NAME not in blob and CODE not in blob


# ── watchlist_push：輸出加受控前綴後套同一白名單（AI2 裁定併入）──────────────────────
def _run_watchlist(monkeypatch, capfd, ci: bool, dry: bool = True):
    import scripts.watchlist_push as WP
    if ci:
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
    else:
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setenv("WATCH_CSV_URL", "https://example.invalid/x.csv")
    monkeypatch.setattr(WP, "fetch_csv", lambda u, **k: "x")
    monkeypatch.setattr(WP, "extract_items_from_csv", lambda t: [CODE])

    def _fetch(code):
        _leaky_service()
        return {"fund_name": NAME, "nav": 1.0}
    monkeypatch.setattr(WP, "_default_fetch", _fetch)
    monkeypatch.setattr(WP, "_default_hist", lambda c: (_leaky_service(), None)[1])
    monkeypatch.setattr(WP, "send", lambda m, **k: (_leaky_service(), {"sent": 1, "chunks": 1})[1])
    rc = WP.main(["--dry-run"] if dry else [])
    cap = capfd.readouterr()
    return rc, cap.out + cap.err


@pytest.mark.parametrize("dry", [True, False])
def test_watchlist_push_hides_service_layer_leaks_in_ci(monkeypatch, capfd, dry):
    rc, blob = _run_watchlist(monkeypatch, capfd, ci=True, dry=dry)
    for leak in LEAKS:
        assert leak not in blob, leak
    assert "追蹤 1 檔" in blob                       # 受控輸出仍在
    if dry:
        assert "CI 已遮罩預覽內文" in blob and rc == 0
    else:
        assert "已送" in blob and "已丟棄" in blob


def test_watchlist_push_unchanged_locally_apart_from_prefix(monkeypatch, capfd):
    rc, blob = _run_watchlist(monkeypatch, capfd, ci=False)
    assert rc == 0 and CODE in blob and "[watchlist_push]" in blob and "已丟棄" not in blob


# ── G1 M-1：未捕獲例外訊息不得外洩已登記代號；exit 非 0；不吞例外 ─────────────────────────
_CHILD_EXC = textwrap.dedent('''
    import sys
    sys.path.insert(0, {root!r})
    from infra.source_backoff import install_masking_excepthook
    install_masking_excepthook()
    from infra.ci_public_log import PublicLogSession
    from shared.log_redact import redact, register
    register(["{code}"])
    with PublicLogSession("[demo]", mask=redact):
        _c, _n = "{code_a}" + "{code_b}", "{name_a}" + "{name_b}"   # 執行期才組出（避免原始碼行本身含值）
        raise KeyError(_c + " failure " + _n)
''')


def _run_exc_child(ci: bool):
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
    if ci:
        env["GITHUB_ACTIONS"] = "true"
    return subprocess.run([sys.executable, "-I", "-c", _CHILD_EXC.format(root=str(ROOT), code=CODE, code_a=CODE[:3], code_b=CODE[3:], name_a=NAME[:3], name_b=NAME[3:])],
                          capture_output=True, text=True, env=env, timeout=60)


def test_uncaught_exception_message_never_leaks_in_ci_and_exit_nonzero():
    r = _run_exc_child(ci=True)
    blob = r.stdout + r.stderr
    assert r.returncode != 0
    assert CODE not in blob and NAME not in blob
    assert "KeyError" in blob and "[demo]" in blob            # 型別與堆疊仍在（Fail Loud 可診斷）


def test_uncaught_exception_unchanged_locally():
    r = _run_exc_child(ci=False)
    assert r.returncode != 0 and "KeyError" in r.stderr and "公開輸出防護已啟用" not in r.stderr


def test_ci_trace_line_is_fixed_and_valueless():
    r = _run_child(ci=True)
    assert "[demo] 公開輸出防護已啟用" in r.stderr
    assert r.stderr.count("公開輸出防護已啟用") == 1


# ── O1：traceback 必須經遮蔽、且每行帶受控前綴（兩個突變須轉紅）──────────────────────────
def _raise_in_marked_frame():
    def SENTINEL_FN():            # 函式名會出現在 traceback 的框架行 → 用來證明遮蔽有套用
        raise ValueError("x")
    SENTINEL_FN()


def _traceback_lines(capfd):
    with pytest.raises(SystemExit):
        with P.PublicLogSession("[t]", mask=lambda t: t.replace("SENTINEL_FN", "(m)"), enabled=True):
            _raise_in_marked_frame()
    err = capfd.readouterr().err
    return [ln for ln in err.splitlines() if "[traceback]" in ln or "Traceback" in ln or "ValueError" in ln]


def test_session_traceback_goes_through_mask(capfd):
    lines = _traceback_lines(capfd)
    blob = "\n".join(lines)
    assert "ValueError" in blob and "SENTINEL_FN" not in blob and "(m)" in blob


def test_session_traceback_every_line_has_controlled_prefix(capfd):
    lines = _traceback_lines(capfd)
    assert lines and all(ln.startswith("[t][traceback] ") for ln in lines)

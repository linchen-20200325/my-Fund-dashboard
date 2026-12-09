"""G-LOG-1 殘留（O #1510 c7551838723／c7552844681）：fd 層遮蔽（B）與蒐集代號前窗口（C）。

B：`sys.stderr.buffer.write`／`os.write(2,…)`／子行程直寫 fd 也必須遮蔽（以真實子行程驗證）。
C：蒐集代號階段的 print／未捕獲例外不得外露代號（窗口暫存→遮蔽後放行；例外只留型別）。
限制（如實）：僅遮代號、不含基金名稱等其他欄位；既有 Actions log 不刪。
無換行且 >4096 字的輸出：切點落在最後一個非英數字元之後（遮蔽前後界即非英數，故精確、不依賴代號長度）；
`test_pump_no_newline_code_never_split_at_any_offset` 掃描代號起點跨切點的全位移。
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
    low = "\n".join(ln for ln in text.splitlines() if not ln.startswith("::add-mask::")).lower()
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
    assert "略過壞損選股池項目" not in out and "已丟棄" in out          # 非受控前綴行依白名單丟棄（有計數）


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
    assert "exit 2" in cap.err                                        # Fail Loud 訊息有放行
    assert "loading…" not in cap.err and "已丟棄" in cap.err           # 窗口內非受控行依白名單丟棄（有計數）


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
    assert "direct fd2" not in out and "direct fd1" not in out        # 白名單：非受控前綴行丟棄（且未外露）


# ── F-1（O #1523 d950ba4e）：無換行 >4096 的輸出，代號橫跨切點不得外露 ───────────────────────
def _pump_through(payload: bytes, chunk: int, mask, split=None) -> str:
    import threading
    fm = W._FdMask(mask)
    if split is not None:
        fm._split = split
    r, w = os.pipe()
    o_r, o_w = os.pipe()
    t = threading.Thread(target=fm._pump, args=(r, o_w))
    t.start()
    for i in range(0, len(payload), chunk):
        os.write(w, payload[i:i + chunk])
    os.close(w)
    t.join(10)
    os.close(o_w)
    out = b""
    while True:
        d = os.read(o_r, 65536)
        if not d:
            break
        out += d
    os.close(r)
    os.close(o_r)
    return out.decode("utf-8")


@pytest.mark.parametrize("code", ["ACDD01", "jfzn3"])
@pytest.mark.parametrize("sep", [" ", ",", "中", "-"])
def test_pump_no_newline_code_never_split_at_any_offset(code, sep):
    mask = W._build_mask(CODES)
    for start in range(4080, 4110):                       # 代號起點掃過 4096 切點前後（含 −2～+2 與更寬）
        payload = (("x" + sep) * 3000)[:start].encode() + sep.encode() + code.encode() + sep.encode() + b"tail" * 50
        out = _pump_through(payload, chunk=1000, mask=mask)
        assert not _leak(out), (start, out[start - 5:start + 20])
        assert "tail" in out                              # 後續內容完整送出（只遮代號、不丟資料）


def test_pump_utf8_multibyte_not_corrupted_across_chunks():
    mask = W._build_mask(CODES)
    text = ("中文字" * 2000) + " ACDD01 " + ("測試" * 100)
    out = _pump_through(text.encode("utf-8"), chunk=997, mask=mask)   # 997 不被 3 整除 → 必切在字元中間
    assert "\ufffd" not in out and "中文字" in out and not _leak(out)


def test_pump_pure_alnum_run_does_not_hang_and_flushes():
    mask = W._build_mask(CODES)
    out = _pump_through(b"x" * 20000, chunk=3000, mask=mask)
    assert out == "x" * 20000


def test_split_pure_function_never_cuts_inside_a_code_for_all_offsets():
    """純函式層：對所有起點位移，(送出段, 保留段) 各自遮蔽後再串接不得外露（新法）；舊法（保留尾 64 字）必有外露。"""
    mask = W._build_mask(CODES)

    def _old(text, limit=4096):
        return (text[:-64], text[-64:]) if len(text) > limit else ("", text)

    def _leaks_with(split):
        hit = False
        for start in range(0, 200):
            # 總長 4100 → 超過 limit；代號起點 = 4100-64-off，掃過舊切點（尾端 64）前後
            pre = ("x " * 3000)[: 4036 - 3 + start - 100]
            text = pre + " ACDD01 " + ("y " * 100)
            text = text[:4100] if len(text) > 4100 else text + ("z " * 4100)[: 4100 - len(text)]
            emit, keep = split(text)
            if _leak(mask(emit) + mask(keep)):
                hit = True
        return hit
    assert _leaks_with(W._FdMask._split) is False
    assert _leaks_with(_old) is True                      # 突變：還原舊切法 → 外露（證明測試能抓到 F-1）


# ── 記憶體有界性（O 次要項）：全英數長輸出時 pending 不得無限成長 ─────────────────────
def _max_pending(stream: str, chunk: int, split) -> int:
    pending, peak = "", 0
    for i in range(0, len(stream), chunk):
        pending += stream[i:i + chunk]
        _emit, pending = split(pending)
        peak = max(peak, len(pending))
    return peak


def test_pending_bounded_for_pure_alnum_long_stream():
    peak = _max_pending("x" * 1_000_000, 65536, W._FdMask._split)
    assert peak <= 4096, peak                              # 純英數：超過 limit 即整段送出


def test_pending_bounded_for_alnum_tail_after_separator():
    peak = _max_pending("a " + "x" * 1_000_000, 65536, W._FdMask._split)
    assert peak <= 4096 + 65536, peak                      # 尾端英數連續段最多多留一個 chunk，之後整段送出


def test_pending_bounded_for_no_separator_mixed_with_cjk():
    peak = _max_pending(("中" + "x" * 50) * 20000, 65536, W._FdMask._split)
    assert peak <= 4096 + 65536, peak


def test_pending_unbounded_mutant_is_caught():
    """突變：全英數永久保留（不切）→ pending 隨輸入線性成長，上列有界斷言必紅。"""
    def _never_flush_alnum(text, limit=4096):
        if "\n" in text:
            k = text.rindex("\n") + 1
            return text[:k], text[k:]
        k = len(text)
        while k > 0 and text[k - 1].isascii() and text[k - 1].isalnum():
            k -= 1
        return (text[:k], text[k:])                        # k==0（全英數）時 emit 為空 → 永久保留
    assert _max_pending("x" * 1_000_000, 65536, _never_flush_alnum) > 4096 + 65536


# ── CI 白名單輸出（AI2 依 G #1523 c7561422838）：下游 print／子行程輸出（可能含名稱）一律丟棄 ─────────
NAME = "安聯收益成長基金ABC"      # 模擬基金名稱（非代號，遮罩層無從得知）


def _wire_backfill(monkeypatch, fake):
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: list(CODES))
    import services.nav_history_gs as GS
    import services.nav_history_store as ST
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(ST, "backfill_to_gs", fake)


def _ok_result():
    return {"n_ok": 2, "n_fail": 0, "n_blocked": 0, "n_ccy_refused": 0, "gs_written": 1,
            "gate_mode": "enforce", "gs_error": None, "results": []}


def test_whitelist_drops_downstream_name_lines_all_channels(monkeypatch, ci, capfd):
    import subprocess

    def _bf(codes):
        print(f"[direct_url] ✅ {NAME} NAV=12.3")                                # python stdout
        print(f"[backfill_to_gs] {NAME} 處理中", file=sys.stderr)                 # python stderr
        os.write(2, f"fd2 {NAME}\n".encode())                                    # 直寫 fd
        subprocess.run(["sh", "-c", f"echo child {NAME} >&2; echo out {NAME}"])  # 子行程
        print(f"[weekly_nav_backfill] 受控行 保留")                               # 受控前綴 → 放行
        return _ok_result()
    _wire_backfill(monkeypatch, _bf)
    W.main([])
    out = (lambda c: c.out + c.err)(capfd.readouterr())
    assert NAME not in out and "安聯" not in out                                  # 名稱零外露（四種通道）
    assert "受控行 保留" in out and "將補抓 2 檔" in out                           # 受控輸出仍在
    assert "已丟棄" in out                                                        # 丟棄有計數，非靜默


def test_whitelist_fail_loud_still_visible_and_exit1(monkeypatch, ci, capfd):
    def _bf(codes):
        print(f"[direct_url] ✅ {NAME}")
        raise RuntimeError(f"Sheet 寫入失敗 {CODES[0]}")
    _wire_backfill(monkeypatch, _bf)
    assert W.main([]) == 1
    out = (lambda c: c.out + c.err)(capfd.readouterr())
    assert "RuntimeError" in out and "Sheet 寫入失敗" in out                      # Fail Loud 沒被吞
    assert not _leak(out) and NAME not in out


def test_add_mask_emitted_per_code_raw_before_masking(monkeypatch, ci, capfd):
    _wire_backfill(monkeypatch, lambda codes: _ok_result())
    W.main([])
    out = capfd.readouterr().out
    lines = [ln for ln in out.splitlines() if ln.startswith("::add-mask::")]
    assert {ln.split("::add-mask::", 1)[1] for ln in lines} == {"ACDD01", "acdd01", "JFZN3", "jfzn3"}
    assert len(lines) == 4                                            # 每碼大小寫各一、未被我們自己的遮蔽改成序號


def test_local_mode_unchanged_no_whitelist_no_addmask(monkeypatch, capfd):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    _wire_backfill(monkeypatch, lambda codes: (print(f"[direct_url] ✅ {NAME}"), _ok_result())[1])
    W.main([])
    out = (lambda c: c.out + c.err)(capfd.readouterr())
    assert NAME in out and "::add-mask::" not in out and "已丟棄" not in out      # 本機語意完全不變


def test_line_filter_state_across_fragments():
    f = W._LineFilter()
    out = f.feed("[weekly_nav_backfill] a") + f.feed(" b\n") + f.feed("junk ") + f.feed("more\n") + f.feed("[weekly_nav_backfill] z\n")
    assert out == "[weekly_nav_backfill] a b\n[weekly_nav_backfill] z\n"


def test_whitelist_mutants_are_caught(monkeypatch, ci, capfd):
    """突變：白名單全放行 → 名稱外露，必紅（以等價替換演練）。"""
    monkeypatch.setattr(W, "_LineFilter", type("Pass", (), {"feed": lambda self, t: t}))
    _wire_backfill(monkeypatch, lambda codes: (print(f"[direct_url] ✅ {NAME} NAV=1"), _ok_result())[1])
    W.main([])
    out = (lambda c: c.out + c.err)(capfd.readouterr())
    assert NAME in out


# ── O F-1：Actions 命令注入（代號含換行／`::` 不得原樣寫進 ::add-mask::）＋ 孤立 \r 行界 ─────────────
EVIL = "X\n::error::boom"


def test_add_mask_only_for_safe_shaped_codes_no_injection(monkeypatch, ci, capfd):
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: ["ACDD01", EVIL, "bad code", "x" * 40, "A::b"])
    import services.nav_history_gs as GS
    import services.nav_history_store as ST
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(ST, "backfill_to_gs", lambda codes: _ok_result())
    W.main([])
    cap = capfd.readouterr()
    out_lines = cap.out.splitlines()
    cmds = [ln for ln in out_lines if ln.startswith("::")]
    assert {c.split("::add-mask::", 1)[1] for c in cmds if c.startswith("::add-mask::")} == {"ACDD01", "acdd01"}
    assert not any(c.startswith("::error::") for c in cmds)                    # 無注入出來的命令
    allout = cap.out + cap.err
    assert "boom" not in allout and "::error::" not in allout                   # 不印不符者原值
    assert "格式不符" in allout and "未發 ::add-mask::" in allout                # 只計數、有揭露


def test_add_mask_injection_mutant_is_caught(monkeypatch, ci, capfd):
    """突變：拿掉形狀檢查（全放行）→ 注入命令外露，必紅（以等價替換演練）。"""
    monkeypatch.setattr(W, "_SAFE_CODE", type("All", (), {"fullmatch": staticmethod(lambda s: True)}))
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: ["ACDD01", EVIL])
    import services.nav_history_gs as GS
    import services.nav_history_store as ST
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(ST, "backfill_to_gs", lambda codes: _ok_result())
    W.main([])
    assert any(ln.startswith("::error::") for ln in capfd.readouterr().out.splitlines())


@pytest.mark.parametrize("sep", ["\r", "\r\n", "\n"])
def test_bare_cr_does_not_let_following_text_ride_allowed_line(sep):
    f = W._LineFilter()
    out = f.feed(f"[weekly_nav_backfill] ok{sep}{NAME} 名稱\n")
    assert NAME not in out and "[weekly_nav_backfill] ok" in out


def test_cr_split_across_fragments_still_dropped():
    f = W._LineFilter()
    out = f.feed("[weekly_nav_backfill] ok\r") + f.feed(NAME) + f.feed(" tail\n") + f.feed("[weekly_nav_backfill] z\n")
    assert NAME not in out and out.endswith("[weekly_nav_backfill] z\n")


def test_other_unicode_line_separators_do_not_confuse_state():
    f = W._LineFilter()
    out = f.feed(f"junk\x0b{NAME} more\n[weekly_nav_backfill] keep\n")
    assert out == "[weekly_nav_backfill] keep\n"


def test_cr_mutant_old_splitlines_state_leaks():
    """突變：還原舊實作（splitlines＋終結符非 \\n 時沿用上一行放行狀態）→ 名稱隨放行行漏過。"""
    class Old:
        def __init__(self):
            self.a, self.s = True, True

        def feed(self, text):
            out = []
            for seg in text.splitlines(keepends=True):
                if self.s:
                    self.a = seg.startswith(W._ALLOW_PREFIX)
                if self.a:
                    out.append(seg)
                self.s = seg.endswith("\n")
            return "".join(out)
    assert NAME in Old().feed(f"[weekly_nav_backfill] ok\r{NAME}\n")


def test_safe_code_regex_rejects_trailing_newline():
    """O nit：`re.match` ＋ `$` 會接受結尾換行；改 fullmatch 後 "ABC\\n" 必須被拒。"""
    assert W._SAFE_CODE.fullmatch("ABC") and not W._SAFE_CODE.fullmatch("ABC\n")
    assert W._SAFE_CODE.match("ABC\n")                      # 證明舊寫法（match）確實會放行 → 此測能抓到回歸


def test_trailing_newline_code_gets_no_add_mask(monkeypatch, ci, capfd):
    monkeypatch.setattr(W, "_gather_codes", lambda c, s: ["ACDD01", "ABC\n"])
    import services.nav_history_gs as GS
    import services.nav_history_store as ST
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(ST, "backfill_to_gs", lambda codes: _ok_result())
    W.main([])
    out = capfd.readouterr().out
    masks = [ln for ln in out.splitlines() if ln.startswith("::add-mask::")]
    assert {m.split("::add-mask::", 1)[1] for m in masks} == {"ACDD01", "acdd01"}


# ── 受控行 error 穿透（G c7561771417 ①）：CI 下自由文字改為例外型別／固定原因碼 ───────────────────
URL = "https://www.moneydj.com/funddj/yp/yp011000.djhtm?a=ACDD01"
ISIN = "LU0123456789"


def _res_with_free_text():
    return {
        "n_ok": 1, "n_fail": 3, "n_blocked": 1, "n_ccy_refused": 1, "gs_written": 0,
        "gate_mode": "enforce", "gs_error": f"APIError: 寫入 {NAME} 失敗 {URL}",
        "results": [
            {"code": "ACDD01", "error": None, "fetched": 5, "date_min": "a", "date_max": "b", "source": "x"},
            {"code": "JFZN3", "error": f"Gate 0 差異 {NAME} {ISIN}", "fetched": 3, "blocked": True},
            {"code": "ACDD01", "error": f"ConnectionError: 連 {URL} 失敗（{NAME}）", "fetched": 0},
            {"code": "JFZN3", "error": f"{NAME} 抓不到", "fetched": 0,
             "ccy_refused": f"幣別 USD≠TWD {NAME} {ISIN}"},
        ],
    }


def test_ci_controlled_lines_never_carry_free_text(monkeypatch, ci, capfd, tmp_path):
    summ = tmp_path / "s.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    _wire_backfill(monkeypatch, lambda codes: _res_with_free_text())
    rc = W.main([])
    out = (lambda c: c.out + c.err)(capfd.readouterr()) + summ.read_text(encoding="utf-8")
    for bad in (NAME, URL, ISIN, "moneydj", "安聯"):
        assert bad not in out, bad                                       # log 與 Step Summary 皆無自由文字
    assert "type=ConnectionError" in out and "type=APIError" in out      # 例外型別仍可見
    assert "gate0_integrity_mismatch" in out and "fetch_failed" in out and "ccy_mismatch_refused" in out
    assert rc == 1                                                       # Fail Loud：非零退出不變
    assert not _leak(out)


def test_local_controlled_lines_keep_free_text_unchanged(monkeypatch, capfd):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    _wire_backfill(monkeypatch, lambda codes: _res_with_free_text())
    W.main([])
    out = (lambda c: c.out + c.err)(capfd.readouterr())
    assert NAME in out and ISIN in out and "Gate 0 差異" in out          # 本機語意不變


def test_reason_mutant_passthrough_leaks(monkeypatch, ci, capfd):
    """突變：_reason 直通（CI 也帶原文）→ 名稱外露，必紅。"""
    monkeypatch.setattr(W, "_reason", lambda text, kind: str(text or ""))
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    _wire_backfill(monkeypatch, lambda codes: _res_with_free_text())
    W.main([])
    assert NAME in (lambda c: c.out + c.err)(capfd.readouterr())


# ── 窗口 (c)：白名單 fd 層於程序最早點安裝，不依賴代號 ─────────────────────────────────────────
def test_fd_whitelist_active_before_codes_known(monkeypatch, ci, capfd):
    import subprocess
    seen = {}

    def _gather(c, s):
        # 蒐集代號期間：已綁 handler／os.write／子行程直寫（不經 Python print 窗口暫存）
        os.write(2, f"early fd2 {NAME}\n".encode())
        subprocess.run(["sh", "-c", f"echo early child {NAME} >&2"])
        seen["fd_installed"] = W._FD_MASK is not None
        return list(CODES)
    monkeypatch.setattr(W, "_gather_codes", _gather)
    import services.nav_history_gs as GS
    monkeypatch.setattr(GS, "is_enabled", lambda: False)
    W.main([])
    out = (lambda c: c.out + c.err)(capfd.readouterr())
    assert seen["fd_installed"] is True
    assert NAME not in out                                               # 蒐集期間的直寫 fd 也被白名單擋下


def test_fd_whitelist_mutant_not_early_leaks(monkeypatch, ci, capfd):
    """突變：fd 白名單改在蒐集後才安裝 → 蒐集期間直寫 fd 的名稱外露，必紅。"""
    import subprocess
    monkeypatch.setattr(W, "_FdMask", type("Late", (), {
        "__init__": lambda self, mask, whitelist=False: None,
        "install": lambda self: self, "set_mask": lambda self, m: None, "restore": lambda self: None}))

    def _gather(c, s):
        os.write(2, f"early fd2 {NAME}\n".encode())
        return list(CODES)
    monkeypatch.setattr(W, "_gather_codes", _gather)
    import services.nav_history_gs as GS
    monkeypatch.setattr(GS, "is_enabled", lambda: False)
    W.main([])
    assert NAME in (lambda c: c.out + c.err)(capfd.readouterr())


# ── 回歸缺口：set_mask（受控前綴的 fd 直寫含代號必被遮蔽）＋ 蒐集階段／traceback 自由文字 ───────────
def test_prefixed_fd_direct_write_with_code_is_masked_after_codes_known(monkeypatch, ci, capfd):
    def _bf(codes):
        os.write(2, b"[weekly_nav_backfill] direct ACDD01 and jfzn3 ok\n")     # 帶受控前綴 → 放行，但代號必遮蔽
        return _ok_result()
    _wire_backfill(monkeypatch, _bf)
    W.main([])
    out = (lambda c: c.out + c.err)(capfd.readouterr())
    assert "direct #" in out and not _leak(out), out


def test_set_mask_mutant_removed_leaks_prefixed_fd_write(monkeypatch, ci, capfd):
    """突變：拿掉 set_mask → 帶前綴的 fd 直寫代號外露（證明上測守得到 set_mask）。"""
    monkeypatch.setattr(W._FdMask, "set_mask", lambda self, m: None)

    def _bf(codes):
        os.write(2, b"[weekly_nav_backfill] direct ACDD01 ok\n")
        return _ok_result()
    _wire_backfill(monkeypatch, _bf)
    W.main([])
    assert _leak((lambda c: c.out + c.err)(capfd.readouterr()))


@pytest.mark.parametrize("which", ["holdings", "pool"])
def test_gather_phase_exception_text_is_type_only_in_ci(monkeypatch, ci, capfd, which):
    """蒐集階段 `_gather_codes` 內的受控 _log：CI 下不得帶 str(e)（可能含名稱／代號）。"""
    monkeypatch.undo()                                                    # 還原 ci fixture 對 _gather_codes 的假替換前提
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    import scripts.weekly_switch_notify as SW
    import repositories.pool_repository as PR
    boom = ValueError(f"壞檔 {NAME} {CODES[0]}")
    if which == "holdings":
        monkeypatch.setattr(SW, "_read_holdings", lambda c, s: (_ for _ in ()).throw(boom))
        monkeypatch.setattr(PR, "list_pool", lambda: [])
    else:
        monkeypatch.setattr(SW, "_read_holdings", lambda c, s: [CODES[1]])
        monkeypatch.setattr(PR, "list_pool", lambda: (_ for _ in ()).throw(boom))
    monkeypatch.setattr(W, "_load_client_and_holdings_sheet", lambda: (object(), "SID"))
    import services.nav_history_gs as GS
    monkeypatch.setattr(GS, "is_enabled", lambda: False)
    W.main([])
    out = (lambda c: c.out + c.err)(capfd.readouterr())
    assert NAME not in out and "ValueError" in out and "細節於 CI 省略" in out


def test_gather_phase_local_keeps_exception_text(monkeypatch, capfd):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    import scripts.weekly_switch_notify as SW
    import repositories.pool_repository as PR
    monkeypatch.setattr(SW, "_read_holdings", lambda c, s: (_ for _ in ()).throw(ValueError(f"壞檔 {NAME}")))
    monkeypatch.setattr(PR, "list_pool", lambda: [])
    W._gather_codes(object(), "SID")
    assert NAME in (lambda c: c.out + c.err)(capfd.readouterr())            # 本機不變


def test_ci_traceback_keeps_frames_but_not_exception_message(monkeypatch, ci, capfd):
    def _bf(codes):
        try:
            raise KeyError(f"內層 {NAME}")
        except KeyError as inner:
            raise RuntimeError(f"外層 {NAME} {CODES[0]}") from inner
    _wire_backfill(monkeypatch, _bf)
    assert W.main([]) == 1                                                  # Fail Loud 非零退出不變
    out = (lambda c: c.out + c.err)(capfd.readouterr())
    assert NAME not in out and not _leak(out)
    assert "RuntimeError" in out and "KeyError" in out                      # 型別（含鏈）仍在
    assert "_bf" in out and "Traceback (most recent call last)" in out      # 堆疊框架保留


def test_ci_traceback_mutant_full_message_leaks(monkeypatch, ci, capfd):
    """突變：_safe_traceback 退回完整 format_exc（含 str(e)）→ 名稱外露，必紅。"""
    import traceback
    monkeypatch.setattr(W, "_safe_traceback", lambda exc: "".join(traceback.format_exception(exc)))
    _wire_backfill(monkeypatch, lambda codes: (_ for _ in ()).throw(RuntimeError(f"外層 {NAME}")))
    W.main([])
    assert NAME in (lambda c: c.out + c.err)(capfd.readouterr())


# ── 真實子行程經 main()（G c7563609399 §2）：add-mask 不得被自家白名單丟棄 ───────────────────────────
_REAL_MAIN = textwrap.dedent("""
    import os, sys
    sys.path.insert(0, {root!r})
    import scripts.weekly_nav_backfill as W
    W._load_client_and_holdings_sheet = lambda: (object(), "SID")
    W._gather_codes = lambda c, s: {codes!r}
    rc = W.main(["--dry-run"])
    sys.exit(rc)
""")


def _run_real_main(extra_env=None):
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_STEP_SUMMARY",)}
    env["GITHUB_ACTIONS"] = "true"
    env.update(extra_env or {})
    code = _REAL_MAIN.format(root=str(ROOT), codes=CODES)
    return subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60, env=env)


def test_real_subprocess_main_emits_add_mask_per_code_on_stdout():
    r = _run_real_main()
    assert r.returncode == 0, r.stderr
    out_lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    masks = {ln.split("::add-mask::", 1)[1] for ln in out_lines if ln.startswith("::add-mask::")}
    assert masks == {"ACDD01", "acdd01", "JFZN3", "jfzn3"}                  # 逐代號（大小寫）都真的到了 stdout
    assert all(ln.startswith("::add-mask::") for ln in out_lines), out_lines   # stdout 不含其他未遮行
    # stderr 只剩受控前綴行（含丟棄計數行也帶前綴）；且代號全已遮蔽
    assert all(ln.startswith("[weekly_nav_backfill]") for ln in r.stderr.splitlines() if ln.strip()), r.stderr
    assert not _leak(r.stderr)


def test_real_subprocess_mutant_add_mask_via_sys_stdout_is_dropped():
    """突變：add-mask 改走 sys.stdout（被白名單丟棄）→ 真實子行程 stdout 無 add-mask，上測必紅。"""
    src = (ROOT / "scripts" / "weekly_nav_backfill.py").read_text(encoding="utf-8")
    needle = '                _FD_MASK.write_original(1, "".join(_cmds))'
    assert needle in src
    mutated = src.replace(needle, '                _real_out.write("".join(_cmds)); _real_out.flush()')
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "scripts").mkdir()
        (Path(d) / "scripts" / "__init__.py").write_text("", encoding="utf-8")
        (Path(d) / "scripts" / "weekly_nav_backfill.py").write_text(mutated, encoding="utf-8")
        code = _REAL_MAIN.format(root=d, codes=CODES) .replace(
            f"sys.path.insert(0, {d!r})", f"sys.path.insert(0, {str(ROOT)!r}); sys.path.insert(0, {d!r})")
        env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
        env["GITHUB_ACTIONS"] = "true"
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60, env=env)
    assert "::add-mask::" not in r.stdout                                  # 突變後 add-mask 失效（被自家白名單丟棄）

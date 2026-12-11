# -*- coding: utf-8 -*-
"""infra/ci_public_log.py — 公開 Actions log／Step Summary 的 CI 輸出防護（共用原語；自 scripts/weekly_nav_backfill.py 原樣抽出）。

本 repo 公開 → CI log 任何人可讀。持倉／選股池代號、基金名稱、ISIN、secId、來源主機等不得外露。
機制（僅 `GITHUB_ACTIONS=true` 啟用；本機／NAS 維持原輸出）：
  1) 白名單：stdout／stderr 只放行以腳本專屬前綴開頭的受控行；下游（服務層）print、子行程、C 擴充一律丟棄並計數。
  2) 代號→序號：已蒐集的代號一律改成 `#i/N`。
  3) fd 層遮蔽：把 fd 1／2 導向 pipe 逐行過濾，涵蓋 `os.write`、子行程與 C 擴充。
  4) `::add-mask::`：直寫原始 fd，由 runner 於其後 log 遮蔽。
行為與原 `weekly_nav_backfill` 內建版本逐位元組相同（以該腳本既有測試鎖定）；本模組只提供原語與 `PublicLogSession`，不取數、不改 exit。
"""
from __future__ import annotations

import os
import re
import sys


def ci_mode() -> bool:
    return os.environ.get("GITHUB_ACTIONS", "").strip().lower() == "true"


def build_mask(codes):
    """代號 → 序號標記（`#i/N`，i 依蒐集順序自 1 起）；回傳 str→str 遮蔽函式。

    比對：不分大小寫、前後不得為英數（避免誤傷較長單字）；長代號優先。
    """
    ordered = [str(c).strip().upper() for c in codes if str(c).strip()]
    n = len(ordered)
    mapping = {c: f"#{i}/{n}" for i, c in reversed(list(enumerate(ordered, 1)))}  # 重複取最先序號
    if not mapping:
        return lambda t: t
    alts = "|".join(re.escape(c) for c in sorted(mapping, key=len, reverse=True))
    rx = re.compile(rf"(?<![A-Za-z0-9])(?:{alts})(?![A-Za-z0-9])", re.IGNORECASE)
    return lambda t: rx.sub(lambda m: mapping[m.group(0).upper()], t)

class MaskedStream:
    """包裝 stderr／stdout：每次 write 先遮蔽，並（whitelist=True）只放行受控前綴行（供 CI 模式）。"""

    def __init__(self, inner, mask, whitelist: bool = False, make_filter=None):
        self._inner = inner
        self._mask = mask
        self._filter = make_filter() if whitelist else None

    def write(self, text):
        if not isinstance(text, str):
            return self._inner.write(text)
        out = self._mask(text)
        if self._filter is not None:
            out = self._filter.feed(out)
        if out:
            self._inner.write(out)
        return len(text)       # 對呼叫端而言「已寫入」（被丟棄的行不回報失敗）

    def __getattr__(self, name):  # flush／isatty／encoding 等一律轉發
        return getattr(self._inner, name)

LINE_TOKEN = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")   # 行＝直到 \r\n／\r／\n 為止（含終結符）
SAFE_CODE = re.compile(r"^[A-Za-z0-9._\-]{1,32}$")                # 可安全放進 `::add-mask::` 的代號形狀

class LineFilter:
    """逐行白名單過濾（有狀態：跨次 feed 的未結行沿用該行的放行／丟棄決定）。

    行界＝`\n`、`\r\n`、**孤立 `\r`**：孤立 `\r` 之後的文字視為新的一行、須自帶受控前綴才放行
    （否則 `[weekly_nav_backfill] ok\r<名稱>` 會讓名稱隨放行行漏過）。不用 `str.splitlines()`
    （它也會在 \x0b／\x0c／\x85／\u2028 等處斷行，且終結符非 `\n` 時狀態判斷會錯）。"""

    def __init__(self, prefix: str, dropped: dict):
        self._prefix = prefix
        self._dropped = dropped
        self._open_allowed = True      # 目前未結行（尚未遇到終結符）是否放行；行首時重新判定
        self._at_line_start = True

    def feed(self, text: str) -> str:
        out = []
        for m in LINE_TOKEN.finditer(text):
            seg = m.group(0)
            if self._at_line_start:
                self._open_allowed = seg.startswith(self._prefix)
            if self._open_allowed:
                out.append(seg)
            elif seg.strip() and self._at_line_start:
                self._dropped["lines"] += 1
            self._at_line_start = seg.endswith(("\n", "\r"))
        return "".join(out)

class FdMask:
    """fd 層遮蔽（G-LOG-1 殘留 B）：把行程的 fd 1／2 導向 pipe，由背景執行緒逐行遮蔽後寫回原 fd。

    涵蓋 `sys.stderr.buffer.write`、`os.write(2, …)`、子行程與 C 擴充直寫 fd（Python 層包裝攔不到的出口）。
    以「行」為單位遮蔽（代號不會跨行）；無換行的殘段累積到結束才送出，過長（>4096 字）則切在最後一個非英數字元之後先送（保留尾端英數連續段），
    避免無換行大量輸出無限佔記憶體，又不切斷跨 chunk 的代號（遮蔽前後界即為非英數，切點因此精確）。僅 CI 模式啟用；結束必須 `restore()`。
    """

    def __init__(self, mask, whitelist: bool = False, make_filter=None):
        self._make_filter = make_filter
        self._mask = mask
        self._whitelist = whitelist
        self._filters: dict = {}
        self._saved: dict = {}
        self._threads: list = []
        self._write_fds: dict = {}

    def install(self):
        import threading
        for fd in (1, 2):
            try:
                sys_stream = sys.stdout if fd == 1 else sys.stderr
                sys_stream.flush()
            except Exception:  # noqa: BLE001
                pass
            saved = os.dup(fd)
            r, w = os.pipe()
            os.dup2(w, fd)
            os.close(w)
            self._saved[fd] = saved
            t = threading.Thread(target=self._pump, args=(r, saved), daemon=True)
            t.start()
            self._threads.append((t, r))
        return self

    @staticmethod
    def _split(text: str, limit: int = 4096) -> "tuple[str, str]":
        """回 (可送出段, 保留段)。遮蔽規則的前後界是「非 [A-Za-z0-9]」，故代號只可能出現在被非英數字元
        隔開的片段內：切點一律落在『最後一個非英數字元之後』，保留段只含尾端的英數連續段（它若是代號，
        後界還沒到、前界已在送出段尾端）。有換行就切在最後一個換行（維持整行輸出）；無換行且未超過 limit 則全數保留。
        整段都是英數連續段且過長：其中不可能含「前後皆非英數」的代號，可全數送出。"""
        if "\n" in text:
            k = text.rindex("\n") + 1
            return text[:k], text[k:]
        if len(text) <= limit:
            return "", text
        k = len(text)
        while k > 0 and text[k - 1].isascii() and text[k - 1].isalnum():
            k -= 1
        return (text[:k], text[k:]) if k > 0 else (text, "")

    def write_original(self, fd: int, text: str) -> None:
        """直寫『原始』fd（略過 pipe／白名單／遮蔽）：僅供 `::add-mask::` 這類必須原值、由 runner 消化的
        工作流程命令使用。fd 層尚未安裝時退回 sys 串流。"""
        saved = self._saved.get(fd)
        buf = text.encode("utf-8", errors="replace")
        if saved is None:
            (sys.stdout if fd == 1 else sys.stderr).write(text)
            return
        while buf:
            n = os.write(saved, buf)
            buf = buf[n:]

    def set_mask(self, mask):
        """蒐集代號後換上真正的遮蔽函式（白名單過濾從程序最早點就已生效，與代號無關）。"""
        self._mask = mask

    def _emit_text(self, out_fd, text: str):
        text = self._mask(text)
        if self._whitelist:
            text = self._filters.setdefault(out_fd, self._make_filter()).feed(text)
        buf = text.encode("utf-8", errors="replace")
        while buf:
            n = os.write(out_fd, buf)
            buf = buf[n:]

    def _pump(self, r, out_fd):
        import codecs
        dec = codecs.getincrementaldecoder("utf-8")(errors="replace")   # 跨 chunk 的多位元組字元不被切壞
        pending = ""
        try:
            while True:
                chunk = os.read(r, 65536)
                if not chunk:
                    break
                pending += dec.decode(chunk)
                emit, pending = self._split(pending)
                if emit:
                    self._emit_text(out_fd, emit)
        finally:
            pending += dec.decode(b"", final=True)
            if pending:
                self._emit_text(out_fd, pending)

    def restore(self):
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.flush()
            except Exception:  # noqa: BLE001
                pass
        for fd, saved in self._saved.items():
            os.dup2(saved, fd)          # fd 1/2 還原 → pipe 寫端關閉 → pump 讀到 EOF
        for t, r in self._threads:
            t.join(timeout=5)
            os.close(r)
        for saved in self._saved.values():
            os.close(saved)
        self._saved, self._threads = {}, []

class WindowCapture:
    """蒐集代號前的窗口（G-LOG-1 殘留 C）：此時還不知道要遮哪些代號，先把 stdout／stderr 暫存在記憶體，
    代號蒐集完成後經遮蔽再放行；窗口內若有未捕獲例外，只輸出例外型別（訊息可能夾帶代號 → 省略）。"""

    def __init__(self):
        self.buf: list = []

    def write(self, text):
        self.buf.append(text if isinstance(text, str) else text.decode("utf-8", "replace"))
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        return False

    def text(self) -> str:
        return "".join(self.buf)

def safe_traceback(exc: BaseException) -> str:
    """CI 用 traceback：保留各層堆疊框架（診斷用，內容是程式碼位置／原始碼行），例外行只印型別＋固定說明，
    不含 `str(e)`；沿 `__cause__`／`__context__` 鏈逐層處理。"""
    import traceback
    chain, seen, cur = [], set(), exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        chain.append(cur)
        cur = cur.__cause__ or cur.__context__
    out = []
    for e in reversed(chain):
        out.append("Traceback (most recent call last):\n")
        out.extend(traceback.format_list(traceback.extract_tb(e.__traceback__)))
        out.append(f"{type(e).__name__}: （細節於 CI 省略，請本機重現）\n\n")
    return "".join(out)


class PublicLogSession:
    """CI 公開 log 防護的一站式 context manager（供沒有自己一套機制的腳本使用；weekly_nav_backfill 的內建流程不經此類）。

    僅 `GITHUB_ACTIONS=true`（或 `enabled=True`）啟用；否則為空操作（本機／NAS 輸出零變化）。
    啟用時：fd 1／2 導 pipe＋白名單（只放行以 `prefix` 開頭的行；服務層 print／子行程／C 擴充一律丟棄並計數）＋`mask` 遮蔽，
    並以 `MaskedStream` 包 `sys.stdout`／`sys.stderr`。離開時一律還原，並印一行丟棄計數（帶 `prefix`）。
    不取數、不改 exit code、不吞例外（例外照常往外傳，由呼叫端既有 excepthook 遮罩處理）。
    """

    def __init__(self, prefix: str, mask=None, enabled: "bool | None" = None):
        self._prefix = prefix
        self._mask_fn = mask if mask is not None else (lambda t: t)
        self._enabled = ci_mode() if enabled is None else bool(enabled)
        self.dropped = {"lines": 0}
        self._fd = None
        self._saved_streams = None

    def _late_mask(self, text):
        return self._mask_fn(text)

    def _make_filter(self):
        return LineFilter(self._prefix, self.dropped)

    def __enter__(self):
        if not self._enabled:
            return self
        self.dropped["lines"] = 0
        self._fd = FdMask(self._late_mask, whitelist=True, make_filter=self._make_filter).install()
        self._saved_streams = (sys.stdout, sys.stderr)
        sys.stdout = MaskedStream(sys.stdout, self._late_mask, whitelist=True, make_filter=self._make_filter)
        sys.stderr = MaskedStream(sys.stderr, self._late_mask, whitelist=True, make_filter=self._make_filter)
        sys.stderr.write(f"{self._prefix} 公開輸出防護已啟用\n")   # 固定痕跡：不含任何值
        return self

    def __exit__(self, exc_type, exc, tb):
        if not self._enabled or self._fd is None:
            return False
        try:
            sys.stdout, sys.stderr = self._saved_streams
            self._fd.restore()
        finally:
            self._fd = None
            if self.dropped["lines"]:
                sys.stderr.write(f"{self._prefix} (CI 白名單輸出) 已丟棄 {self.dropped['lines']} 行下游輸出"
                                 "（服務層 print／子行程；為避免暴露名稱／ISIN／來源主機等非代號欄位）\n")
                sys.stderr.flush()
        if exc is not None and isinstance(exc, Exception):
            # M-1：未捕獲例外的訊息可能夾帶已登記代號，而事後的 excepthook 只做 mask_text（不認代號）。
            # CI 下改由這裡輸出安全 traceback（堆疊框架＋例外型別＋固定說明，不含 str(e)），經遮蔽與受控前綴；
            # 再以 SystemExit(1) 結束＝非 0 退出碼、不吞例外（Fail Loud）。
            text = self._mask_fn(safe_traceback(exc))
            sys.stderr.write("".join(f"{self._prefix}[traceback] {ln}\n" for ln in text.splitlines()))
            sys.stderr.flush()
            raise SystemExit(1) from None
        return False

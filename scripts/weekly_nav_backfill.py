"""scripts/weekly_nav_backfill.py — 每週 NAV 自動補齊(GitHub Actions 美國 IP / NAS)v19.479。

不靠 user 開 App:**每天**(v19.495,原每週)對「**持倉 ∪ 選股池**」跑一次 `backfill_to_gs`,把最新可得淨值
append 進雲端 `nav_history`(永久、重開不丟)。與 App「🔄 一鍵補抓全部缺淨值」**同一條 L2**
(`services.nav_history_store.backfill_to_gs`),`(code, date)` 冪等去重;含 LU 檔的
**ISIN → Yahoo secId 自動解析**(v19.478),故雲端跑一次就把 LU 檔的最新淨值也補上。

── 為何建議 GitHub Actions(美國 IP)────────────────────────────
Yahoo / 晨星從**美國 IP** 可達(台灣 IP 被擋)。LU 檔要靠 `ISIN→secId→Yahoo chart` 抓,
只有在美國 IP 環境(GitHub Actions / Streamlit Cloud)才成功;NAS(台灣 IP)可跑但 LU 檔
只拿得到 MoneyDJ 短窗。TW000 台灣註冊檔兩邊都靠 MoneyDJ(增量抓最新一筆即可)。

── 前置(env / GitHub repo secrets;infra.config env fallback)────
    google_service_account = Service Account 完整 JSON 字串(須為 nav / pool Sheet 編輯者)
    NAV_SHEET_ID           = (選填)nav_history 目標 Sheet;未設走 baked 預設
    POLICY_SHEET_ID        = 持倉 Sheet ID(讀持倉代碼;未設 → 退 macro_weights_sheet_id)
    macro_weights_sheet_id = (fallback)持倉 / 內部表 Sheet ID
cron:.github/workflows/weekly_nav_backfill.yml(**每天** 20:00 台灣;NAV 多 T+1 傍晚已確定;
    (code,date) 冪等 → 週末/假日無新值時 no-op)。檔名沿用 weekly_*(legacy,避免動 references)。
先手動驗證(不寫入,只列將補的代號):
    python scripts/weekly_nav_backfill.py --dry-run

── 行為(§1 Fail Loud)──────────────────────────────────────────
缺 SA / 讀不到任何代號 → exit 2;backfill 全數抓不到 → exit 1;部分抓不到 → 顯式列出 + exit 0
(增量場景單檔暫時抓不到非致命);雲端未啟用(is_enabled=False)→ exit 2(只存本機無意義)。
**任一檔被 Gate 0 擋下 → exit 1**(2026-08-28 稽核修正:被擋 ≠ 抓不到,且是**持續性**
故障 —— 舊版 n_ok>0 就回 0,一檔被擋會綠燈零通知、每天重演,fail-closed 退化成
silent data loss;理由與「天天紅」的權衡完整寫在 `main` 末段)。
另寫 `$GITHUB_STEP_SUMMARY`(有設才寫)讓 run 頁面一眼看懂,見 `_step_summary`。

**幣別不一致 → 拒絕換源(2026-09-01)**:長歷史候選與本檔預期幣別對不上時,`backfill_to_gs`
會拒絕整條替換(§1 不換算、不混寫)。**單就「拒絕」這個決定本身而言沒有資料遺失**
——**但那不等於這一檔今天有補到**:同一檔可以「拒絕換源」再疊上「MoneyDJ 也抓不到」
或「被 Gate 0 擋下」而**完全沒有寫入**(兩支都以實跑 probe 複驗過)。
⛔ **逐檔結局一律走 `_ccy_outcome`,禁止在任何地方(含註解與 docstring)再寫成
「有寫入 / 照常寫入」這種無條件斷言** —— 2026-09-01 稽核抓到這句話在改完之後
還在同一批模組裡活了 4 處,其中一處正是 exit code 決策的書面理由。

它**刻意不影響 exit code**:與 Gate 0 的「被擋下」不同 —— 後者是**每一檔都確定沒寫入**
的持續性資料遺失,而且有 `NAV_GATE0_MODE=observe` 這個刻意的止血開關;
**幣別拒絕沒有任何開關**,選股池 currency 填錯的檔會每天拒絕、永遠不會自己好 →
真讓它 exit 1,這條 cron 會**永久紅**,把 `blocked` 賴以生效的訊號一起燒掉。
它照樣要**被看見**:逐檔 🟠 一行(帶結局)+ 完成行的聚合計數(含「其中幾檔完全沒寫入」)
+ Step Summary 專屬表格(見 `_step_summary`),否則就是 §1／§5 要防的無聲降級。
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _log(msg: str) -> None:
    from infra.source_backoff import mask_text   # Actions log 公開：例外文字可能夾帶試算表 ID／URL → 一律先遮（BL-0600 同一函式）
    print(f"[weekly_nav_backfill] {mask_text(msg)}", file=sys.stderr)


# ── G-LOG-1：公開 repo 的 Actions log／Step Summary 不得外露持倉∪選股池代號 ──────────
# 本 repo 公開 → Actions log 與 Step Summary 任何人可讀；代號清單＝私人持倉外露。
# 只在 `GITHUB_ACTIONS=true` 遮蔽（本機／NAS 維持原輸出）。遮蔽放在輸出端（stderr／stdout
# 包裝＋Summary 寫檔前），因此涵蓋本檔與下游 `backfill_to_gs` 等服務層的 print，
# 也涵蓋夾在 error 字串裡的代號；不改任何取數／寫入邏輯。
_MASK = None  # type: ignore[var-annotated]  # Callable[[str], str] | None；僅 CI 下於 main() 設定
_FD_MASK = None  # type: ignore[var-annotated]  # _FdMask | None（fd 層遮蔽）
_WINDOW = None  # type: ignore[var-annotated]  # _WindowCapture | None（蒐集代號前窗口）


def _ci_mode() -> bool:
    return os.environ.get("GITHUB_ACTIONS", "").strip().lower() == "true"


def _build_mask(codes):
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


class _MaskedStream:
    """包裝 stderr／stdout：每次 write 先遮蔽，並（whitelist=True）只放行受控前綴行（供 CI 模式）。"""

    def __init__(self, inner, mask, whitelist: bool = False):
        self._inner = inner
        self._mask = mask
        self._filter = _LineFilter() if whitelist else None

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


# ── G-LOG-1 白名單輸出（CI）：只放行本腳本自己的受控輸出行，下游 print 一律丟棄 ─────────────
# 遮蔽（代號→序號）只涵蓋代號；基金名稱／ISIN／secId／通路碼等無法逐一列舉，改以「白名單」把暴露面縮到最小：
# CI 下 stdout／stderr 只放行以 `[weekly_nav_backfill]` 開頭的行（`_log()`、遮蔽後的 traceback、結果摘要皆走此前綴）；
# 其餘（服務層 print、子行程、C 擴充）丟棄，只在結束時印一行丟棄計數。Fail Loud 訊息與退出碼不受影響。
_ALLOW_PREFIX = "[weekly_nav_backfill]"
_DROPPED = {"lines": 0}


_LINE_TOKEN = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")   # 行＝直到 \r\n／\r／\n 為止（含終結符）
_SAFE_CODE = re.compile(r"^[A-Za-z0-9._\-]{1,32}$")                # 可安全放進 `::add-mask::` 的代號形狀


class _LineFilter:
    """逐行白名單過濾（有狀態：跨次 feed 的未結行沿用該行的放行／丟棄決定）。

    行界＝`\n`、`\r\n`、**孤立 `\r`**：孤立 `\r` 之後的文字視為新的一行、須自帶受控前綴才放行
    （否則 `[weekly_nav_backfill] ok\r<名稱>` 會讓名稱隨放行行漏過）。不用 `str.splitlines()`
    （它也會在 \x0b／\x0c／\x85／\u2028 等處斷行，且終結符非 `\n` 時狀態判斷會錯）。"""

    def __init__(self):
        self._open_allowed = True      # 目前未結行（尚未遇到終結符）是否放行；行首時重新判定
        self._at_line_start = True

    def feed(self, text: str) -> str:
        out = []
        for m in _LINE_TOKEN.finditer(text):
            seg = m.group(0)
            if self._at_line_start:
                self._open_allowed = seg.startswith(_ALLOW_PREFIX)
            if self._open_allowed:
                out.append(seg)
            elif seg.strip() and self._at_line_start:
                _DROPPED["lines"] += 1
            self._at_line_start = seg.endswith(("\n", "\r"))
        return "".join(out)


def _whitelist_text(text: str) -> str:
    """一次性（無狀態）白名單過濾，供窗口暫存輸出放行時使用。"""
    return _LineFilter().feed(text)


class _FdMask:
    """fd 層遮蔽（G-LOG-1 殘留 B）：把行程的 fd 1／2 導向 pipe，由背景執行緒逐行遮蔽後寫回原 fd。

    涵蓋 `sys.stderr.buffer.write`、`os.write(2, …)`、子行程與 C 擴充直寫 fd（Python 層包裝攔不到的出口）。
    以「行」為單位遮蔽（代號不會跨行）；無換行的殘段累積到結束才送出，過長（>4096 字）則切在最後一個非英數字元之後先送（保留尾端英數連續段），
    避免無換行大量輸出無限佔記憶體，又不切斷跨 chunk 的代號（遮蔽前後界即為非英數，切點因此精確）。僅 CI 模式啟用；結束必須 `restore()`。
    """

    def __init__(self, mask, whitelist: bool = False):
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
            text = self._filters.setdefault(out_fd, _LineFilter()).feed(text)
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


class _WindowCapture:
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


def _exc_msg(e: BaseException) -> str:
    """例外訊息：CI 下只輸出固定說明（str(e) 可能夾帶名稱／URL／ISIN／代號）；本機原樣 str(e)。"""
    return "（細節於 CI 省略，請本機重現）" if _ci_mode() else str(e)


def _safe_traceback(exc: BaseException) -> str:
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


def _gather_codes(client, sheet_id) -> list:
    """持倉(政策 Sheet)∪ 選股池 → 去重(§2.1 upper)代號清單。純函式(client/sheet 注入,可測)。"""
    _codes: list = []
    # 持倉(重用已驗證的 headless 讀取)
    try:
        from scripts.weekly_switch_notify import _read_holdings
        _codes.extend(_read_holdings(client, sheet_id) if (client and sheet_id) else [])
    except Exception as _e:  # noqa: BLE001 — 讀持倉失敗不擋(還有選股池);§1 記 log 不靜默
        _log(f"讀持倉失敗(略過持倉):{type(_e).__name__}: {_exc_msg(_e)}")
    # 選股池(self-contained,SA 內部解析)
    try:
        from repositories.pool_repository import list_pool
        _codes.extend(str(e.code or "").strip().upper() for e in list_pool())
    except Exception as _e:  # noqa: BLE001
        _log(f"讀選股池失敗(略過選股池):{type(_e).__name__}: {_exc_msg(_e)}")
    _seen: set = set()
    out: list = []
    for _c in _codes:
        _c = str(_c or "").strip().upper()
        if _c and _c not in _seen:
            _seen.add(_c)
            out.append(_c)
    return out


def _load_client_and_holdings_sheet():
    """(gspread client, 持倉 sheet_id)。缺 SA → (None, None)。持倉 sheet 優先 POLICY_SHEET_ID。"""
    try:
        from infra.config import get_secret
        from repositories.policy_repository import get_gspread_client
    except Exception as _e:  # noqa: BLE001
        _log(f"import 失敗:{type(_e).__name__}: {_exc_msg(_e)}")
        return None, None
    _sa = get_secret("google_service_account")
    if not _sa:
        _log("缺 google_service_account secret")
        return None, None
    try:
        client = get_gspread_client(_sa)
    except Exception as _e:  # noqa: BLE001
        _log(f"建 gspread client 失敗:{type(_e).__name__}: {_exc_msg(_e)}")
        return None, None
    _sid = get_secret("POLICY_SHEET_ID") or get_secret("macro_weights_sheet_id")
    return client, (str(_sid) if _sid else None)


from shared.restricted_sources import REASON as _ISOLATION_REASON
from shared.restricted_sources import SOURCE_RIGHTS_UNVERIFIED as _RIGHTS_UNVERIFIED


def _tag(r: dict) -> str:
    """逐檔輸出的代號標籤：CI（公開 repo 的 Actions log／Step Summary）一律不輸出代號（結構性省略，
    不依賴遮蔽層是否涵蓋該代號）；本機／NAS 保留代號供除錯。公開輸出只留聚合計數與固定原因碼。"""
    return "(代號略)" if _ci_mode() else str(r.get("code", ""))


def _is_isolated_error(text) -> bool:
    """該檔錯誤是否為『來源隔離』（固定原因碼開頭；非字串掃描別的字樣）。"""
    return str(text or "").lstrip().startswith(_ISOLATION_REASON)


def _is_rights_unverified_error(text) -> bool:
    """純文字錯誤是否為『保存權利未證』（僅供沒有結構化欄位的文字路徑；逐檔分類請用 `_row_code`）。"""
    return str(text or "").lstrip().startswith(_RIGHTS_UNVERIFIED)


def _row_code(r: dict) -> str:
    """逐檔結果的**結構化**原因碼（上游 `backfill_to_gs` 設 `reason_code`）；沒有就回空字串＝非隔離／非權利未證。
    不掃 error 字串（字串中段出現原因碼字樣不算）。"""
    v = r.get("reason_code")
    return v if v in (_ISOLATION_REASON, _RIGHTS_UNVERIFIED) else ""


def _classify(res: dict) -> dict:
    """把 backfill_to_gs 結果分成互斥的固定類別計數（只讀聚合欄與逐檔 error，不含任何代號／名稱）。

    - isolated：該檔原因為 restricted_source_isolated（來源隔離，HOLD；非取數失敗）
    - gate0／ccy：沿用既有（blocked／ccy_refused）
    - fetch_failed：真取數失敗（error 非空、非隔離、非 Gate 0）
    - ok：抓到（error 為空且 fetched>0）
    - write_failed：批次層 gs_error（寫入失敗）
    - already_complete：有抓到、雲端寫入 0 筆、無寫入錯誤（已齊全無新增）
    - mixed：同一批同時有隔離與真失敗／已抓到（混合）
    - not_yet_published：發布規則未核（NV），**不計**，固定 None＝無法判定（publish_rule_unverified）
    """
    rows = list(res.get("results") or [])
    n_iso = sum(1 for r in rows if _row_code(r) == _ISOLATION_REASON)
    n_rights = sum(1 for r in rows if _row_code(r) == _RIGHTS_UNVERIFIED)
    n_gate0 = sum(1 for r in rows if r.get("blocked"))
    n_ok = sum(1 for r in rows if not r.get("error") and r.get("fetched"))
    n_real = sum(1 for r in rows if r.get("error") and not r.get("blocked") and not _row_code(r))
    gs_error = bool(res.get("gs_error"))
    written = int(res.get("gs_written") or 0)
    return {
        "total": len(rows), "isolated": n_iso, "rights_unverified": n_rights, "gate0": n_gate0, "fetch_failed": n_real,
        "ok": n_ok, "write_failed": gs_error,
        "already_complete": bool(n_ok > 0 and written == 0 and not gs_error),
        "pure_isolation": bool(rows) and n_iso == len(rows),
        # HOLD＝全部檔案皆因「隔離」或「保存權利未證」未取得／未保存（兩原因碼互斥分列；皆非成功、非取數失敗）
        "hold": bool(rows) and (n_iso + n_rights) == len(rows),
        "mixed": bool((n_iso + n_rights) > 0 and (n_real > 0 or n_ok > 0 or n_gate0 > 0)),
        "not_yet_published": None,
    }


def _partial_banner(c: dict) -> str:
    """混合批次置頂標示：有成功寫入、同時有檔因隔離／保存權利未證而未寫入 → 『部分完成』（非成功、非全失敗）。
    空字串＝不適用。權利阻塞屬『未完成累積』，不是網路失敗。"""
    held = c["isolated"] + c["rights_unverified"]
    if held > 0 and c["ok"] > 0:
        return (f"⚠️ 部分完成：{held} 檔因來源隔離／保存權利未證未寫入（權利阻塞＝未完成累積，非網路失敗）；"
                f"{c['ok']} 檔已抓到。只有已證已齊全才算成功。")
    return ""


def _classify_line(c: dict) -> str:
    return (f"原因分列：純隔離={'是' if c['pure_isolation'] else '否'}（{c['isolated']}/{c['total']} 檔隔離）；保存權利未證={c['rights_unverified']} 檔；"
            f"混合={'是' if c['mixed'] else '否'}；真取數失敗={c['fetch_failed']} 檔；"
            f"寫入失敗={'是' if c['write_failed'] else '否'}；"
            f"已齊全無新增={'是' if c['already_complete'] else '否'}；"
            f"尚未公布=無法判定（發布規則未核 publish_rule_unverified）")


_REASON_CODES = {"fetch": "fetch_failed", "gate0": "gate0_integrity_mismatch",
                 "ccy": "ccy_mismatch_refused", "gs": "gs_write_failed"}
_EXC_PREFIX = re.compile(r"\s*([A-Za-z_][\w.]*(?:Error|Exception|Timeout|Warning))\b")


def _reason(text, kind: str, public: bool = False) -> str:
    """CI（遮蔽啟用）下，把下游回傳的自由文字改成『例外型別／固定原因碼』：
    自由文字可能夾帶基金名稱、URL、ISIN 等遮罩層無從得知的欄位。本機（未遮蔽）原樣返回，語意不變。
    Fail Loud 不受影響：退出碼與錯誤類別（型別／原因碼）仍可見。"""
    if _MASK is None and not public and not _ci_mode():
        return str(text or "")   # 僅本機／NAS（非 CI）才保留原文；CI 即使遮蔽層缺席也只輸出固定原因碼
    t = str(text or "")
    if not t.strip():
        return ""
    if _is_isolated_error(t):
        # 固定原因碼（不含代號／名稱／URL）：隔離不是取數失敗，不得被壓成 fetch_failed
        return f"{_ISOLATION_REASON}（來源已隔離，暫停取數；HOLD）"
    if _is_rights_unverified_error(t):
        return f"{_RIGHTS_UNVERIFIED}（保存權利未證，未寫入；HOLD）"
    m = _EXC_PREFIX.match(t)
    code = _REASON_CODES.get(kind, "error")
    return f"{code}（type={m.group(1)}；細節於 CI 省略，請本機重現）" if m else f"{code}（細節於 CI 省略，請本機重現）"


def _ccy_outcome(r: dict) -> str:
    """一檔「幣別拒絕換源」的**實際結局**一句話。

    2026-09-01 稽核 🔴:上一版在四個地方無條件寫「原幣別序列照常寫入」——
    那是**斷言**,而它在兩個可達狀態下是**假的**(兩支都以實跑 probe 複驗過,不是推論):
      - **MoneyDJ 也抓不到**:`ccy_refused` 設在 `if s.empty` **之前** → 拒絕成立、
        序列是空的 → cron 會同時印「⬜ 抓不到淨值」與「🟠 原幣別序列…寫入」,
        **同一次 run 的兩行自相矛盾,而且根本不存在那條「原幣別序列」**。
      - **同一檔又被 Gate 0 擋下**:`ccy_refused` 也設在 Gate 0 **之前** → 會同時印
        🔴「已擋下未寫入」與 🟠「照常寫入」。⚠️ 而且這兩件事**正相關** ——
        幣別混亂的基金,正是歷史值對不上 Gate 0 的那一檔。

    §1:訊息說謊比沒有訊息更危險。**資料行為本身是對的**(空序列時拒絕美元候選仍然正確
    —— 寧可沒有,不可寫錯幣別);錯的純粹是敘述,所以這裡只改敘述。
    """
    if r.get("blocked"):
        return "本檔另被 Gate 0 擋下,今天沒有寫入任何淨值"
    if not r.get("fetched"):
        return "本檔沒有其他可寫入的序列,今天等於沒補到"
    # ⚠️ 用「保留、照常送出寫入」而不是「照常寫入」:本腳本的逐檔行是 **fetch 語意**
    # （檔內既有註解自陳「抓取成功 vs 雲端寫入失敗是兩件事」）。雲端 `append_points`
    # 若整批爆掉,這一檔一樣一筆都沒進去 —— 那是**全域**失敗,由完成行的
    # 「⚠️ 雲端寫入失敗」+ exit 1 大聲負責,但逐檔行不該先替它宣稱「已寫入」。
    return "原幣別序列保留,照常送出寫入"


def _ccy_nothing_written(ccy_refused: list) -> int:
    """被拒絕的檔裡,**今天完全沒有寫入**的檔數(blocked 或根本沒抓到)。"""
    return sum(1 for r in ccy_refused if r.get("blocked") or not r.get("fetched"))


def _step_summary(res: dict, blocked: list, ccy_refused: "list | None" = None) -> None:
    """把結果寫進 `$GITHUB_STEP_SUMMARY`（有設才寫;本機/NAS 無此 env → no-op）。

    exit code 負責**叫人來看**（見 `main` 末段的理由）,本函式負責**讓他一眼看懂** ——
    run 頁面直接看到哪一檔被擋、差在哪一天,不必翻 log。§5 可觀測。
    失敗只 log 不擋（寫 summary 壞掉不該讓一次成功的補淨值變成失敗）。

    2026-09-01 新增 `ccy_refused`（幣別不一致 → 拒絕換源）。**與 `blocked` 同規格渲染,
    但語意完全不同,渲染上必須分得開**:`blocked` 是「抓到了但**整檔沒寫入**」;
    `ccy_refused` 只表示「**沒有換成更長的候選**」——**這一檔今天到底有沒有寫入,
    要看 `_ccy_outcome(r)` 逐檔判**（可能有寫、可能疊上抓不到、可能疊上被 Gate 0 擋下）。
    ⛔ 本 docstring 上一版寫「`ccy_refused` 是『有寫入…』」,那正是 `_ccy_outcome`
    這個函式存在的理由所要消滅的那句無條件斷言 —— 產生條件式結局的函式旁邊
    留著一句無條件斷言,是 2026-09-01 稽核當場點名的諷刺。
    ⚠️ 為什麼非渲染不可:這道守門的「誠實揭露」原本只存在 stderr 數百行 log 裡,
    沒有任何聚合、沒有任何 UI —— 那就是 §1／§5 要防的**無聲降級**。
    """
    import os
    _path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not _path:
        return
    _ccy = list(ccy_refused or [])
    _ccy_none = _ccy_nothing_written(_ccy)
    _nb = int(res.get("n_blocked") or 0)
    _cls = _classify(res)
    _nf = int(res.get("n_fail") or 0) - _nb - _cls["isolated"] - _cls["rights_unverified"]
    _lines = [
        "## NAV 回填結果",
        "",
        *([f"> {_partial_banner(_cls)}", ""] if _partial_banner(_cls) else []),
        f"- ✅ 抓到並寫入:**{res.get('n_ok', 0)}** 檔（雲端去重後新增 "
        f"**{res.get('gs_written', 0)}** 筆）",
        f"- ⏸ 來源已隔離，暫停取數（HOLD，非失敗）:**{_cls['isolated']}** 檔",
        f"- ⏸ 保存權利未證，未寫入（HOLD，非失敗）:**{_cls['rights_unverified']}** 檔",
        f"- ⬜ 抓不到:**{_nf}** 檔（真取數失敗；不含隔離）",
        f"- 🔴 被 Gate 0 擋下（**抓到了但沒寫入**）:**{_nb}** 檔",
        f"- 🟠 幣別不一致 → 拒絕換源:**{len(_ccy)}** 檔"
        + (f"（其中 **{_ccy_none}** 檔今天**完全沒有寫入**）" if _ccy_none else ""),
        f"- Gate 0 模式:`{res.get('gate_mode', '?')}`",
        f"- {_classify_line(_cls)}",
    ]
    if _cls["hold"]:
        _lines += ["", "> ⏸ **HOLD**：全部檔案皆因來源隔離／保存權利未證而未取數或未保存；無已核可保存來源。"
                       "不是成功、也不是取數失敗；run 仍以非 0 結束以提醒人。"]
    if res.get("gs_error"):
        _lines += ["", f"> 🔴 雲端寫入:{_reason(res['gs_error'], 'gs', public=True)}"]
    if blocked:
        _lines += [
            "",
            "### 🔴 被 Gate 0 擋下的檔（資料完整性偵測,不是抓不到）",
            "",
            "| 序號 | 原因 |", "|---|---|",
        ]
        # summary 是公開成品：序號化＋固定原因碼（不依賴遮蔽層；_MASK 為 None 也不外露代號／自由文字）
        _lines += [f"| #{i} | {_reason(r.get('error'), 'gate0', public=True).replace('|', '/')} |"
                   for i, r in enumerate(blocked, 1)]
        _lines += [
            "",
            "這幾檔今天**沒有寫入任何淨值**,不處理就會每天重演。",
            "確認是誤擋 → 設 `NAV_GATE0_MODE=observe` 先止血,再修來源。",
        ]
    if _ccy:
        _lines += [
            "",
            "### 🟠 幣別不一致,已拒絕換源",
            "",
            "| 序號 | 這一檔今天的結局 | 理由 |", "|---|---|---|",
        ]
        _lines += [f"| #{i} | {_ccy_outcome(r)} | "
                   f"{_reason(r.get('ccy_refused'), 'ccy', public=True).replace('|', '/')} |"
                   for i, r in enumerate(_ccy, 1)]
        _lines += [
            "",
            "長歷史候選與本檔預期幣別對不上 → **拒絕整條換掉**（§1 不換算、不混寫）。",
            "**這個決定本身一定是對的**（寧可沒有,不可寫錯幣別）——",
            "但「今天有沒有補到」要看上表**逐檔**的結局欄,**不是每一檔都有寫入**。",
            "要補到 5 年請去選股池把 `currency` 填對。",
        ]
        if _ccy_none:
            _lines += [
                "",
                f"⚠️ 上表有 **{_ccy_none}** 檔**今天完全沒有寫入任何淨值** ——",
                "拒絕換源之外還疊了「MoneyDJ 也抓不到」或「被 Gate 0 擋下」。",
                "這幾檔不處理就會每天重演。",
            ]
    try:
        _text = "\n".join(_lines) + "\n"
        if _MASK is not None:  # G-LOG-1：CI 下 Summary 不含代號
            _text = _MASK(_text)
        with open(_path, "a", encoding="utf-8") as _f:
            _f.write(_text)
    except Exception as _e:  # noqa: BLE001 — 寫 summary 失敗不該擋補淨值;§1 記 log 不靜默
        _log(f"寫 GITHUB_STEP_SUMMARY 失敗(非致命):{type(_e).__name__}: {_exc_msg(_e)}")


def main(argv=None) -> int:
    """入口：CI 下於蒐集代號後安裝遮蔽，結束時還原（避免洩漏到同進程其他呼叫端）。"""
    global _MASK, _FD_MASK, _WINDOW
    _saved = (sys.stderr, sys.stdout, _MASK)
    _DROPPED["lines"] = 0
    if _ci_mode():
        # 白名單過濾不依賴代號 → 在程序最早點就安裝 fd 層（os.write／子行程／已綁 handler 皆經過）；
        # 代號遮蔽與 add-mask 於蒐集後再疊加（set_mask）。
        _FD_MASK = _FdMask(lambda t: t, whitelist=True).install()
    try:
        return _main(argv)
    except Exception as _exc:  # noqa: BLE001
        import traceback
        if _MASK is not None:
            # 未捕獲例外的訊息可能夾帶代號：不得讓直譯器在 finally 還原 stderr 後以未遮蔽的
            # traceback 輸出。這裡自己格式化→遮蔽→寫出，並以 exit 1 結束（Fail Loud，非靜默吞掉）。
            _tb = _MASK(_safe_traceback(_exc) if _ci_mode() else traceback.format_exc())
            if _ci_mode():                 # 白名單輸出：traceback 每行加受控前綴才放行（Fail Loud 不被吞）
                _tb = "".join(f"{_ALLOW_PREFIX}[traceback] {ln}\n" for ln in _tb.splitlines())
            sys.stderr.write(_tb)
            sys.stderr.flush()
            return 1
        if _WINDOW is not None:
            # 蒐集代號前的窗口：還不知道要遮哪些代號 → 訊息一律省略，只留例外型別（Fail Loud 仍 exit 1）。
            _WINDOW = None
            sys.stderr, sys.stdout = _saved[0], _saved[1]
            sys.stderr.write(f"[weekly_nav_backfill] ❌ 蒐集代號階段未捕獲例外：{type(_exc).__name__}"
                             "（CI 模式：訊息可能含基金代號，已省略；請於本機重現）\n")
            sys.stderr.flush()
            return 1
        raise
    finally:
        if _FD_MASK is not None:
            try:
                _FD_MASK.restore()
            finally:
                _FD_MASK = None
        _WINDOW = None
        sys.stderr, sys.stdout, _MASK = _saved
        if _ci_mode() and _DROPPED["lines"]:
            _log(f"(CI 白名單輸出) 已丟棄 {_DROPPED['lines']} 行下游輸出（服務層 print／子行程；為避免暴露名稱／ISIN 等非代號欄位）")


def _main(argv=None) -> int:
    global _MASK
    ap = argparse.ArgumentParser(description="每週 NAV 自動補齊(持倉 ∪ 選股池 → 雲端 nav_history)")
    ap.add_argument("--dry-run", action="store_true", help="只列將補的代號,不抓取/不寫入")
    args = ap.parse_args(argv)

    global _FD_MASK, _WINDOW
    if _ci_mode():
        # 蒐集代號前的窗口：先暫存輸出，待代號已知再經遮蔽放行（殘留 C）
        _WINDOW = _WindowCapture()
        _real_err, _real_out = sys.stderr, sys.stdout
        sys.stderr = sys.stdout = _WINDOW
    client, sheet_id = _load_client_and_holdings_sheet()
    if client is None:
        if _WINDOW is not None:       # 尚無代號可遮：放行暫存輸出（此路徑未讀任何持倉資料）
            sys.stderr, sys.stdout = _real_err, _real_out
            sys.stderr.write(_whitelist_text(_WINDOW.text()))
            _WINDOW = None
        _log("缺 Service Account → 無法讀持倉/選股池(§1 exit 2)")
        return 2

    codes = _gather_codes(client, sheet_id)
    if _ci_mode():
        _win, _WINDOW = _WINDOW, None
        sys.stderr, sys.stdout = _real_err, _real_out
        _MASK = _build_mask(codes)
        # 窗口內暫存的輸出：以已蒐集的代號遮蔽後放行（codes 為空時無可遮，原樣放行）
        _txt = _whitelist_text(_MASK(_win.text())) if _win is not None else ""
        if _txt:
            sys.stderr.write(_txt)
        # 每碼輸出 `::add-mask::`（Actions 之後的 log 自動以 *** 遮蔽）；須在遮蔽層安裝前直接寫出，
        # 否則代號會被我們自己的遮蔽改成序號而失效。大小寫各一（add-mask 區分大小寫）。
        # 只對 ^[A-Za-z0-9._-]{1,32}$ 的代號發命令（避免含換行／`::` 的值注入其他 workflow 命令）；
        # 不符者不發、不印原值，只計數（遮蔽層仍照常遮它）。
        # ⚠️ 必須直寫「原始 fd」：此時 fd 1 已被早裝的白名單 pipe 接管，經 sys.stdout 會被自家白名單丟棄
        # （真實 runner 上 add-mask 因此失效；pytest capfd 繞過 pipe 而假綠）。
        _unsafe = 0
        _cmds = []
        for _c in sorted({x for c in codes for x in (str(c), str(c).lower()) if x}):
            if _SAFE_CODE.fullmatch(_c):
                _cmds.append(f"::add-mask::{_c}\n")
            else:
                _unsafe += 1
        if _cmds:
            if _FD_MASK is not None:
                _FD_MASK.write_original(1, "".join(_cmds))
            else:
                _real_out.write("".join(_cmds))
                _real_out.flush()
    if not codes:
        _log("持倉與選股池都讀不到任何代號(§1 exit 2)")
        return 2
    if _ci_mode():
        sys.stderr = _MaskedStream(sys.stderr, _MASK, whitelist=True)
        sys.stdout = _MaskedStream(sys.stdout, _MASK, whitelist=True)
        if _FD_MASK is None:                  # （直接呼叫 _main 的路徑）
            _FD_MASK = _FdMask(_MASK, whitelist=True).install()
        else:
            _FD_MASK.set_mask(_MASK)          # fd 層早已安裝白名單；此時疊加代號遮蔽
        # CI：只輸出計數；逐檔明細一律以 `#i/N` 序號顯示（見 _build_mask）
        _log(f"將補抓 {len(codes)} 檔(CI 模式:代號已遮蔽為序號)")
        if _unsafe:
            _log(f"{_unsafe} 個代號格式不符 ^[A-Za-z0-9._-]{{1,32}}$，未發 ::add-mask::（僅由遮蔽層處理）")
    else:
        _log(f"將補抓 {len(codes)} 檔:{', '.join(codes)}")

    if args.dry_run:
        _log("--dry-run:不抓取/不寫入,結束。")
        return 0

    from services.nav_history_gs import is_enabled
    if not is_enabled():
        _log("雲端 nav_history 未啟用(缺 SA / NAV_SHEET_ID)→ 只存本機無意義(§1 exit 2)")
        return 2

    from services.nav_history_store import backfill_to_gs
    res = backfill_to_gs(codes)
    _blocked = [r for r in res["results"] if r.get("blocked")]
    # 2026-09-01:因幣別不一致而拒絕換源的檔。**不進 exit code**（理由見檔頭）——
    # ⚠️ 理由**不是**「這些檔都有寫入」（那句已被 STATE 1/2 證偽:同一檔可以再疊上
    # 「抓不到」或「被 Gate 0 擋下」而完全沒寫入,見 `_ccy_outcome`）,而是:
    #   (a) 幣別拒絕**沒有** `NAV_GATE0_MODE` 那種止血開關 → 讓它 exit 1 會永久紅,
    #       把 `blocked` 賴以生效的訊號一起燒掉;
    #   (b) 真正「確定沒寫入」的那兩種情形**本來就各自有自己的 exit code 途徑**
    #       （`blocked` → exit 1;全數抓不到 → exit 1）,不需要本旗標再叫一次。
    # 但它一定要被看見,否則這道守門等於沒揭露 —— 逐檔結局走 `_ccy_outcome`。
    _ccy_refused = [r for r in res["results"] if r.get("ccy_refused")]
    _cls0 = _classify(res)
    if _partial_banner(_cls0):
        _log(_partial_banner(_cls0))     # 置頂：混合批次＝部分完成（不得只印「混合=是」）
    for r in res["results"]:
        if r["error"] is None and r["fetched"]:
            # ⚠️ 2026-09-06 P0:這一行是 **fetch 語意**,講的是「抓到幾筆」,**不是**「寫進去幾筆」。
            # 事故當天 log 裡整片 `✅ ACDD19: 1621 筆`,而最後兩行才是「新增 0 筆」+
            # 「⚠️ 雲端寫入失敗」—— 掃一眼會以為一切正常。字面加上「抓到」,讓這一行
            # 自己就講清楚它在講什麼,不必讀到最後兩行才知道(§5 可觀測)。
            _log(f"  ✅ {_tag(r)}: 抓到 {r['fetched']} 筆 ({r['date_min']}~{r['date_max']}) "
                 f"src={r.get('source')}")
        elif _row_code(r) == _ISOLATION_REASON:
            _log(f"  ⏸ {_tag(r)}: 【來源已隔離，暫停取數（HOLD；非取數失敗）】{_reason(r['error'], 'fetch')}")
        elif _row_code(r) == _RIGHTS_UNVERIFIED:
            _log(f"  ⏸ {_tag(r)}: 【保存權利未證，未寫入（HOLD；非取數失敗）】{_reason(r['error'], 'fetch')}")
        elif r.get("blocked"):
            # 🔴 不是「抓不到」—— 抓得好好的,是**資料完整性偵測**把它擋下來的。
            _log(f"  🔴 {_tag(r)}: 【Gate 0 擋下,未寫入】{_reason(r['error'], 'gate0')}")
        else:
            _log(f"  ⬜ {_tag(r)}: {_reason(r['error'], 'fetch')}")
        # 幣別拒絕與上面三態**正交**（一檔可以同時「抓到並寫入」＋「拒絕過換源」）,
        # 故獨立一行,不塞進 if/elif 鏈裡。🟠 而不是 🔴:它沒有造成任何資料遺失。
        if r.get("ccy_refused"):
            _log(f"  🟠 {_tag(r)}: 【幣別不一致,已拒絕換源;{_ccy_outcome(r)}】"
                 f"{_reason(r['ccy_refused'], 'ccy')}")
    # 2026-08-28 稽核修正:被擋下的檔**抓得好好的**,舊版把它併進「N 檔抓不到」是說謊。
    _n_blocked = int(res.get("n_blocked") or 0)
    _cls = _classify(res)
    _n_nofetch = int(res["n_fail"]) - _n_blocked - _cls["isolated"] - _cls["rights_unverified"]
    # 與三行外的 `_n_blocked` 對稱:計數讀 L2 的聚合欄,不在這裡自己數
    # (稽核 minor:上一版加了 `n_ccy_refused` 卻沒有任何生產端讀者,
    #  同一個 commit 寫的唯一呼叫端還是去掃 `results` —— 那個欄位當場變成裝飾品)。
    _n_ccy = int(res.get("n_ccy_refused") or 0)
    _n_ccy_none = _ccy_nothing_written(_ccy_refused)
    _log(f"完成:{res['n_ok']} 檔抓到 → 雲端去重後新增 {res['gs_written']} 筆;"
         f"{_n_nofetch} 檔抓不到;{_n_blocked} 檔被 Gate 0 擋下(抓到了但沒寫入);"
         f"{_n_ccy} 檔幣別不一致拒絕換源"
         f"{f'(其中 {_n_ccy_none} 檔今天完全沒寫入)' if _n_ccy_none else ''}。"
         f" gate_mode={res.get('gate_mode', '?')}")
    _log(_classify_line(_cls))
    if _cls["hold"]:
        _log("⏸ HOLD：全部檔案皆因來源隔離（restricted_source_isolated）或保存權利未證（source_rights_unverified）而未取數／未保存；"
             "目前無已核可保存來源（缺口；權利阻塞＝未完成累積）。本次**不是**成功，亦非取數失敗；"
             "解除須本人新權利決策，不得自行關隔離（§1 exit 1）。")
    _step_summary(res, _blocked, _ccy_refused)
    if res.get("gs_error"):
        # ⚠️ 把「上面那些 ✅ 不等於有寫入」講死在同一行 —— 事故當天正是因為這件事
        # 只能靠讀者自己把最後兩行拼起來才看得出來。
        _log(f"⚠️ 雲端寫入失敗:{_reason(res['gs_error'], 'gs')}"
             f" —— 上面每一行 ✅ 都只代表「抓到」,本次雲端實際新增 "
             f"{res.get('gs_written', 0)} 筆(§1 exit 1)")
        return 1
    if res["n_ok"] == 0:
        if _cls["hold"]:
            return 1   # 隔離／保存權利未證＝HOLD（原因已於上方明示）；仍非 0 以提醒人，不改 exit 掩紅
        if _cls["isolated"] + _cls["rights_unverified"] > 0:
            # 混合且無任何成功：不可稱「全數抓不到」（其中有權利阻塞＝未完成累積，非網路失敗）
            _log(f"無任何檔案成功：{_cls['isolated']} 檔來源隔離、{_cls['rights_unverified']} 檔保存權利未證、"
                 f"{_cls['fetch_failed']} 檔真取數失敗（權利阻塞＝未完成累積；§1 exit 1）")
            return 1
        _log("全數抓不到(§1 exit 1)")
        return 1
    if _blocked:
        # ── 為什麼**被擋也要 exit 1**（2026-08-28 稽核修正）────────────────
        # 舊版只在 `gs_error` 或 `n_ok == 0` 時回 1。一檔被擋、其他正常 → n_ok > 0
        # → exit 0 → **綠燈、零通知**,那檔基金從此每天被擋、每天沒人知道 ——
        # fail-closed 於是退化成 **silent data loss**（本 repo 剛修完它的鏡像:
        # 「假紅讓真錯誤沒人看見」;這裡是「假綠讓真失敗沒人看見」）。
        # 這是**持續性**故障:不處理就每天重演,而 exit code 是這條排程上唯一
        # 會主動通知人的管道（沒有人會去點開綠色 run 的 summary）。
        # ⚠️ 「天天紅會麻痺」的疑慮成立,但答案不是靜音,是:
        #   (a) 訊息直接指名哪一檔、差在哪一天（上面已列）;
        #   (b) `NAV_GATE0_MODE=observe` 是**刻意的**止血開關,改 env 即可,不必改 code;
        #   (c) C1（把「1 天對不上就整檔擋」改成比例/型態門檻）要靠**真實觸發頻率**
        #       才能校準 —— 看得見是校準的前提,所以現在不能靜音。
        _log(f"🔴 {len(_blocked)} 檔被 Gate 0 擋下(資料完整性偵測,**不是抓不到**):"
             f"{'、'.join(_tag(r) for r in _blocked)} —— 這幾檔今天沒有寫入任何淨值,"
             f"不處理就會每天重演(§1 exit 1)。"
             f"確認是誤擋 → 設 NAV_GATE0_MODE=observe 先止血,再修來源。")
        return 1
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
    from infra.source_backoff import install_masking_excepthook   # 未捕獲例外的 traceback 也先遮罩（BL-0600 第三批）
    install_masking_excepthook()
    raise SystemExit(main())

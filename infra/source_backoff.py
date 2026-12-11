"""infra/source_backoff.py — 外部來源「失敗後退避」狀態機（L0 Infra）。

v3 憲法 §02：「只快取成功結果；**失敗時退避，不連續轟炸來源**」。
**冷卻秒數與失敗分類的理由全部寫在 `shared/backoff_policy.py`（SSOT），本檔只讀不定義。**

## 一句話

某個 host 剛失敗過 → 冷卻期內 `should_skip()` 回 True，`infra.proxy.fetch_url`
**直接回 `None` 不發請求**，呼叫端的 fallback chain 自然走下一個來源。

## ⚠️ 這**不是** `fx_and_main.py` v18.275 positive-only 快取的反轉

v18.275 刻意「**None 不入 cache → 下次仍會 retry**」，防的是 **None-poisoning**
（一次失敗讓 caller 在整個 TTL 內**拿到錯的答案**）。本模組**不存任何值** ——
狀態只有 `until / kind / cooldown / fails / last_fail` 五個欄位，
結構上沒有地方可以放「上次的失敗值」。兩者是串聯不是競爭，
完整對照表寫在 `shared/backoff_policy.py` docstring，**不在此重述（§2 SSOT）**。

## ⚠️ 這也**不是**既有「單次呼叫內重試」的替代品

既有的 `infra/proxy.py::_RATE_LIMIT_BACKOFF_SEC (2/4/8s)`、
`repositories/policy/_helpers.py`、`snapshot_repository.py`、`fundclear_offshore.py`
的 5xx/429 重試問的是「**再試一下**會不會就好」（秒級，一次呼叫內），
**本次一行都沒動**。本模組問的是「**這一輪還要不要碰**這個來源」（分鐘級，跨呼叫）。
前者額度耗盡 = 後者的輸入訊號。分工表同樣在 `shared/backoff_policy.py`。

## §1 Fail Loud 相容性（這是最容易讀錯的一點）

退避期內回傳的 `None` 與「真的打了但失敗」回傳的 `None` **完全相同** ——
本模組**不儲存任何回傳值**，不存成功值也不存失敗值，只存
「這個 host 何時可以再試」。因此：

- 呼叫端拿不到假資料、拿不到過期值、拿不到 dummy；
- 整條 fallback chain 都在冷卻期時，chain 尾端**照樣 fail loud**
  （回 None / raise / `source: "...all_failed"`，視各 chain 既有行為而定，本模組零介入）。

## §5 可觀測性

三種狀態轉換都有 stdout log（`[source_backoff] ...`）：進入退避 / 跳過一次請求 /
來源恢復。另有 `get_backoff_state()` 回傳結構化快照，供未來的資料診斷頁揭露
（本輪**刻意不接 UI** —— 那會動到畫面，依 §-1.5.4「UI 草稿先行」須先出線框）。

## 逃生門（§1 對偶：退避不可讓資料長期消失）

本模組以 `_BackoffRegistryProxy` 註冊進 `infra.cache._CACHE_REGISTRY`：
- sidebar「全域刷新」→ `global_refresh_all()` → `clear_all_caches()` → **退避全清**；
- ~~Tab5 的快取狀態表走 `get_all_cache_info()` → 會多出一列 `_SOURCE_BACKOFF`
  顯示目前有幾個 host 在冷卻（既有 UI 泛型渲染，**零 UI 改動**）。~~
  ⚠️ **2026-08-31 更正（有意識的更正，不是漏刪 · 決策者：資料與計算組）：
  這句話三處皆不實**，逐一實測：
  (a) **不在 Tab5** —— 全站唯一消費 `get_all_cache_info()` 的畫面在
      `ui/helpers/portfolio/policy_admin_section.py`，屬「📋 保單管理」
      expander 下的「🛠️ 進階工具」（AST 窮舉：production 端僅此 1 個呼叫點，
      且它是 `from fund_fetcher import get_all_cache_info as _gci` 的**別名**）。
  (b) **不是泛型渲染** —— 它是寫死的 f-string，只印「函式數 / entries /
      hit-rate」三個數字。新欄位（含本模組的 `backing_off`）**不會自己長出來**。
  (c) **它根本沒在渲染** —— 那行 caption 寫 `sum(r["size"] …)`，而本模組這一列
      當時只給 `currsize`，於是 `KeyError: 'size'` 被外層 `except Exception: pass`
      吞掉，**production 一次都沒印出來過**。
  **舊表述的用意仍然成立**（把退避狀態掛進 registry 確實讓它「可被觀測」，
  且逃生門那半句是真的、未受影響）；錯的是它宣稱**這件事已經做到了**。
  **現況（2026-08-31 本批之後）**：`_SOURCE_BACKOFF` 這一列已符合
  `infra.cache` 的欄位契約（補上 `size`），該 caption 已能正常渲染並把本列
  計入「函式數 / entries」；但 **`backing_off` 仍然沒有 UI 消費者** ——
  要把「哪些 host 在冷卻」顯示出來屬**欄位增減**，依客戶 2026-08-31 頒布的
  協作介面須**動工前先出線框給客戶審** → **另立一批，不是本批省略**。
  在那之前要看這個清單，請用 `get_all_cache_info()` 直接讀（測試已釘）。

## 執行緒安全

TW PMI 9 源賽跑用 `ThreadPoolExecutor` 並行呼叫 `fetch_url`，故全部狀態存取
都在 `_LOCK` 內。單一 dict + 短臨界區，競爭成本可忽略。
"""
from __future__ import annotations

import hashlib
import re
import threading
import time as _time
from urllib.parse import urlsplit

from shared.backoff_policy import (
    BACKOFF_COOLDOWN_SEC,
    BACKOFF_DEFAULT_KIND,
    BACKOFF_MAX_TRACKED_HOSTS,
    NO_COOLDOWN_KINDS,
)
from infra.cache import register_cache

# ⚠️ 刻意用 monotonic 而非 wall clock：退避是「距離上次失敗過了多久」的**間隔**問題，
# NTP 校時 / 夏令時 / 手動改系統時間都不該讓一個 host 提早解封或永遠鎖死。
# 模組層變數（不是直接呼叫 `_time.monotonic()`）是為了讓測試能注入 fake clock —— 見
# `tests/test_source_backoff.py`；突變測試的「假時鐘 + 呼叫計數器」設計依賴這一點。
_clock = _time.monotonic

# host -> {"until": float, "kind": str, "cooldown": int, "fails": int, "last_fail": float}
_STATE: dict[str, dict] = {}
_LOCK = threading.RLock()


_SHEET_KEY_PREFIX = "gspread:sheet:"


def _sheet_digest(sheet_id: str) -> str:
    """試算表 ID → 不可逆短雜湊 `#<sha256 前 8 碼>`（`mask_key` 與 `mask_text` 共用同一實作，同一本在 log 內碼一致）。"""
    return "#" + hashlib.sha256(sheet_id.encode("utf-8")).hexdigest()[:8]


# 例外文字常見夾帶試算表 ID 的 URL 形：…/spreadsheets/<ID>/values/…、…/spreadsheets/d/<ID>/edit
# 帳號前綴形（多帳號登入）：…/spreadsheets/u/0/d/<ID>；已發布形：…/spreadsheets/d/e/<ID>
# （O1 c7581661501：分隔符也收 `%2F`／`%2f`——ID 字元全是 URL unreserved，百分比編碼只會出現在周邊的 `/ ? & =`）
_S = r"(?:/|%2[Ff]|%252[Ff])"
_SHEET_URL_ID_RE = re.compile(r"(" + _S + r"spreadsheets" + _S + r"(?:u" + _S + r"\d+" + _S + r")?(?:d" + _S + r"(?:e" + _S + r")?)?)([A-Za-z0-9_-]{20,})", re.I)   # 路徑段名稱不分大小寫（/SpreadSheets/D/<ID>）

# BL-0600 後續（G1 #1435；O1 c7581661501）：
# ① query 形 `?key=<ID>`／`&id=<ID>`（鍵名不分大小寫；`?`／`&`／`=` 也收 `%3F`／`%26`／`%3D`）。`?id=` 對任意 ≥20 碼值也遮＝過度遮罩，屬安全方向，維持。
# ② 欄位形：`"spreadsheetId": "<ID>"`（JSON，含被跳脫成 `\\"` 的字串形）、Python repr `{'spreadsheetId': '<ID>'}`、
#    `spreadsheet_id=<ID>`、`sheet_id: <ID>`、`sheetId=<ID>`（鍵名不分大小寫、值的引號可有可無）。
# 與 URL 路徑形同一雜湊、同一長度邊界（≥20，過短當一般文字）；`?keyword=`、`monkey=`、`sheet_identifier=` 等不相干鍵不會被誤殺。
_SHEET_QUERY_ID_RE = re.compile(r"((?:[?&]|%3F|%26|%253F|%2526)(?:key|id)(?:=|%3D|%253D))([A-Za-z0-9_-]{20,})", re.I)
_SHEET_FIELD_ID_RE = re.compile(
    r"""((?<![A-Za-z0-9_])\\?["']?(?:spreadsheetId|spreadsheet_id|sheet_id|sheetId)\\?["']?\s*[:=]\s*\\?["']?)([A-Za-z0-9_-]{20,})""", re.I)
_SHEET_JSON_ID_RE = _SHEET_FIELD_ID_RE   # 舊名（#1606 首版）保留，指向同一條規則

# BL-0600 第三批（G1）：憑證形（query／header／JSON／repr）。名稱後必須緊接（可有引號與空白的）`=` 或 `:`，所以 `max_tokens=`、`tokenizer=`、
# `secret_santa:`、`password_hint:` 不會誤中；值 ≥8 碼才遮（`token: expired` 這類短字樣原樣保留，不傷除錯）；名稱與其餘文字保留。
# 過度遮罩屬安全方向。固定記號與 `services/v2_tables/masking.MASK` 同字（infra 不得 import services，故另存）。
_CRED_MASK = "\u2039\u5df2\u906e\u853d\u203a"   # ‹已遮蔽›
_CRED_NAMES = (r"(?:fred_?api_?key|api[_-]?key|x-api-key|access[_-]?token|refresh[_-]?token|id[_-]?token|auth[_-]?token|"
               r"client[_-]?secret|token|password|passwd|secret)")
_CRED_FIELD_RE = re.compile(r"(" + _CRED_NAMES + r"""\\?["']?\s*[:=]\s*\\?["']?)([A-Za-z0-9_.~+/=%-]{8,})""", re.I)
_CRED_AUTH_RE = re.compile(r"""(authorization\\?["']?\s*[:=]\s*\\?["']?(?:(?:bearer|basic|token)\s+)?)([A-Za-z0-9_.~+/=%-]{8,})""", re.I)
_CRED_BEARER_RE = re.compile(r"(\bbearer\s+)([A-Za-z0-9_.~+/=%-]{8,})", re.I)
_CRED_SIG_RE = re.compile(r"((?:[?&]|%3F|%26)sig(?:nature)?=)([A-Za-z0-9_.~+/%-]{8,})", re.I)
# G1 一級出口稽核（c7584747780）：無前綴的已知格式權杖、URL userinfo、PEM 私鑰、LINE userId、服務帳戶信箱、裸試算表 ID（啟發式）。
_CRED_PREFIX_TOKEN_RE = re.compile(r"ya29\.[A-Za-z0-9_.-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AIza[A-Za-z0-9_-]{30,}")
_CRED_USERINFO_RE = re.compile(r"(://)([^/\s:@]+):([^@\s/]+)@")
_PEM_BEGIN_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----", re.I)
_PEM_END_RE = re.compile(r"-----END [A-Z ]*PRIVATE KEY-----", re.I)
# 截斷（沒有 END）的私鑰：連同其後的 base64 本文一併遮。`(?!‹已遮蔽›)`＝冪等（已遮過的 BEGIN 後面緊接遮罩記號就不再加一次）
_CRED_PEM_TRUNC_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?!‹已遮蔽›)[A-Za-z0-9+/=\s\\]*", re.I)   # 截斷（沒有 END）的私鑰：連同其後的 base64 本文一併遮
_CRED_LINE_UID_RE = re.compile(r"(?<![A-Za-z0-9])U[0-9a-fA-F]{32}(?![A-Za-z0-9])")
# 左界 `(?<![A-Za-z0-9._-])`＋本地部上限 `{1,64}`（RFC 5321）：沒有它時，長 ID 字串（`"a"*100k`）每個起點都往右掃整段再失敗＝二次方回溯（O1 M-1：100k≈7s）
_CRED_SA_EMAIL_RE = re.compile(r"(?<![A-Za-z0-9._-])[A-Za-z0-9._-]{1,64}@[A-Za-z0-9-]+\.iam\.gserviceaccount\.com", re.I)
# 裸試算表 ID 啟發式（env／secrets 都沒設定時的最後防線）：以 1 開頭、33–60 碼、同時含大寫／小寫／數字，且前後不連著 ID 字元。
# 純小寫 hex（sha／md5／uuid）、純數字、日期、一般中文文字不會中（誤遮負控）；中者換成與其他形同一雜湊。
_BARE_SHEET_ID_RE = re.compile(
    r"(?<![A-Za-z0-9_-])(?=[a-z0-9_-]*[A-Z])(?=[A-Z0-9_-]*[a-z])(?=[A-Za-z_-]*\d)1[A-Za-z0-9_-]{32,59}(?![A-Za-z0-9_-])")

# 裸 ID（不在 URL／欄位形內）只能靠「已知 ID」精確取代：腳本由 env 取得的已設定試算表 ID（Actions 以 secrets 注入 env）。
# 取不到者（只存在 st.secrets 的 ID）是殘餘，由消費端遮罩。名稱＝`services/v2_tables/masking.py` 7.2 列出的試算表 ID 鍵。
_ENV_SHEET_ID_NAMES = ("POLICY_SHEET_ID", "macro_weights_sheet_id", "NAV_SHEET_ID", "POOL_SHEET_ID", "SETTINGS_SHEET_ID", "SHEET_ID")


# workflow 實際注入的機密名稱（只存名稱，不存值；對照 `services/v2_tables/masking.py` 7.2 與各 workflow 的 env）。
# 值於呼叫時才由 env／`infra.config.get_secret` 取得，以 ≥8 碼精確取代（逗號分隔多把逐把）。
_ENV_CREDENTIAL_NAMES = (
    "FRED_API_KEY", "FINMIND_TOKEN", "ALPHAVANTAGE_API_KEY", "GEMINI_API_KEY", "GEMINI_API_KEYS", "ANTHROPIC_API_KEY", "OPENAI_API_KEY",
    "LINE_CHANNEL_TOKEN", "LINE_CHANNEL_ACCESS_TOKEN", "LINE_USER_ID", "GITHUB_TOKEN", "PROXY_URL", "WATCH_CSV_URL",
    "GOOGLE_SERVICE_ACCOUNT", "GOOGLE_SERVICE_ACCOUNT_JSON", "GSPREAD_SA_JSON",
) + tuple(f"GEMINI_API_KEY_{i}" for i in range(1, 11))


# URL query／fragment 中視為機密的參數名（小寫比對）；已知取捨：機密值採精確大小寫比對（AI2 裁定，不擴大誤遮）、
# <6 碼不遮（門檻防誤殺）、重疊片段殘留 3 字元尾巴、`&amp;` 實體寫法不處理（真 env 不出現）。
_SECRET_QUERY_PARAMS = frozenset({
    "token", "key", "secret", "password", "sig", "signature", "code", "auth", "x-goog-signature", "sid", "pw",
    "credential", "x-goog-credential", "api_key", "apikey", "access_token", "client_secret", "passwd", "pwd",
    "x-amz-signature", "x-amz-credential", "refresh_token", "id_token", "private_key", "bearer",
})
_SECRET_QUERY_MIN_LEN = 6


def _query_secret_values(v: str) -> list:
    """BL-0600：從 URL 的 query、fragment（`?`／`#` 之後）取出機密參數的值，作為遮罩片段（區分大小寫）。
    參數以 `&` 或 `;` 分隔（fragment 內亦同）；參數名不分大小寫（含百分比編碼名）；
    每個值同時收「原樣」「unquote」「unquote_plus」及再解一層（雙重編碼）各形。解析失敗回空（遮罩絕不 raise）。"""
    out: list = []
    try:
        from urllib.parse import unquote, unquote_plus
        import re as _re
        idx = [i for i in (v.find("?"), v.find("#")) if i >= 0]
        if not idx:
            return out
        tail = v[min(idx) + 1:]
        for part in _re.split(r"[&;?#]", tail):
            k, eq, val = part.partition("=")
            if not eq or unquote_plus(k).strip().lower() not in _SECRET_QUERY_PARAMS:
                continue
            forms = {val, unquote(val), unquote_plus(val), unquote(unquote(val)), unquote_plus(unquote(val))}
            out += [x.strip() for x in forms if len(x.strip()) >= _SECRET_QUERY_MIN_LEN]
    except Exception:  # noqa: BLE001 — 解析失敗＝沒有（遮罩絕不 raise）
        return []
    return out


def _configured_values(names) -> tuple:
    """env＋`infra.config.get_secret`（st.secrets 優先、env 後備）已設定的字串值；任何失敗都當作沒有（遮罩絕不 raise）。"""
    import os
    vals = [os.environ.get(n) for n in names]
    try:
        from infra.config import get_secret
        for n in names:
            try:
                vals.append(get_secret(n, None))
            except Exception:  # noqa: BLE001 — secrets 讀取失敗＝沒有
                pass
    except Exception:  # noqa: BLE001
        pass
    return tuple(dict.fromkeys(v.strip() for v in vals if isinstance(v, str) and v.strip()))


def _env_sheet_ids() -> tuple:
    return _configured_values(_ENV_SHEET_ID_NAMES)


def _decompose_credential(v: str) -> tuple:
    """把「複合機密」拆成可單獨外洩的片段（只要任一片段出現在輸出就等同洩漏），回 `(區分大小寫片段, 不分大小寫片段)`：
    - URL 形（`PROXY_URL=http://user:pass@host:port`）：密碼（編碼／解碼形）、user:pass 屬**區分大小寫**；
      host、host:port、帳號、userinfo 後的 netloc 屬**不分大小寫**（DNS 名稱與埠號寫法本就不分大小寫；全大寫／首字大寫／任意混合都要遮）；
    - JSON 形（服務帳號）：`private_key` 整串＋**每一行本文**、`private_key_id`、`client_id` 區分大小寫；`client_email` 不分大小寫。
    解析失敗一律回空（遮罩絕不 raise）；片段長度門檻防止誤殺一般文字。"""
    cs: list = []
    ci: list = []
    try:
        if not v.lstrip().startswith("{") and ("://" in v or ("@" in v and ":" in v.rpartition("@")[0])):
            from urllib.parse import unquote
            # 手動拆 netloc（不用 `urlsplit`：帳號／host 含 `[` `]` 等字元時 urlsplit 會 raise ValueError，
            # 整個分解被丟棄＝fail-open 漏遮；遮罩寧可多拆不可少拆）。
            # 保守候選：①有 `://` 者取首個 `://` 之後；②另以整串當「無 scheme」再拆一次（涵蓋 scheme-less `user:pass@host`，
            # 及密碼本身含 `://`）。userinfo＝最後一個 `@` 左側（密碼可含未編碼的 `@` `/` `?` `#`），host＝右側至首個 `/?#`。
            rests = ([v.split("://", 1)[1]] if "://" in v else []) + ([v] if "@" in v else [])
            for rest in rests:
                userinfo, _at, after = rest.rpartition("@")
                tail = after.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0] if _at else ""
                # netloc 含 userinfo（`user:pass@host:port`）：整段候選，極短憑證（如 `ab:cd`）也不得退為 `ab:cd@‹已遮蔽›`
                netloc = f"{userinfo}@{tail}" if _at else rest.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
                if not _at:
                    tail = netloc
                user, _c, pw = userinfo.partition(":") if _at else ("", "", "")
                host = tail.rsplit(":", 1)[0] if (":" in tail and not tail.endswith("]")) else tail
                # 密碼：整串、URL 解碼形、以及以 `: / ? # @` 切出的各段（只洩漏任一段同樣等於洩漏）；URL 編碼形（p%40ssw0rd9）與解碼形都要遮
                pw_forms = [pw, unquote(pw)] + [seg for seg in re.split(r"[:/?#@]+", pw) if seg and seg != pw]
                user_forms = [user, unquote(user)]
                cs += [x for x in pw_forms if len(x) >= 6]
                ci += [x for x in user_forms if len(x) >= 8]
                ci += [x for x in (host, tail, netloc) if len(x) >= 8]
                if _at and len(f"{userinfo}@{host}") >= 8:
                    ci.append(f"{userinfo}@{host}")                   # 輸出不含埠號時：`ab:cd@host` 整段也要遮（短憑證不得殘留）
                for u in user_forms:
                    for w in pw_forms:
                        if u and w and len(f"{u}:{w}") >= 8:
                            cs.append(f"{u}:{w}")
                _port = tail.rsplit(":", 1)[1] if (":" in tail and not tail.endswith("]")) else ""
                if host and _port.isdigit():
                    ci.append(f"{host}:{_port}")
            cs += _query_secret_values(v)
        elif v.lstrip().startswith("{"):
            import json
            d = json.loads(v)
            if isinstance(d, dict):
                for k, bucket in (("private_key_id", cs), ("client_email", ci), ("client_id", cs)):
                    x = d.get(k)
                    if isinstance(x, (str, int)) and len(str(x)) >= 8:
                        bucket.append(str(x))
                pk = d.get("private_key")
                if isinstance(pk, str):
                    cs.append(pk)
                    for ln in pk.replace("\\n", "\n").splitlines():     # 字面 `\n` 與真換行都拆
                        ln = ln.strip()
                        if len(ln) >= 16 and not ln.startswith("-----"):
                            cs.append(ln)
    except Exception:
        return [], []
    return cs, ci


def _env_credentials() -> tuple:
    """已設定機密的精確片段：`(區分大小寫, 不分大小寫)` 兩組（各自去重）。"""
    out, cs_parts, ci_parts = [], [], []
    for v in _configured_values(_ENV_CREDENTIAL_NAMES):
        out.extend(p.strip() for p in v.split(",")) if "," in v and "://" not in v and "{" not in v else out.append(v)
        c1, c2 = _decompose_credential(v)                      # 片段各有自己的長度門檻（密碼 ≥6、其餘 ≥8／本文行 ≥16）
        cs_parts.extend(c1)
        ci_parts.extend(c2)
    return tuple(dict.fromkeys([c for c in out if len(c) >= 8] + cs_parts)), tuple(dict.fromkeys(ci_parts))


def _mask_pem_complete(text: str) -> str:
    """完整 PEM 私鑰區塊（BEGIN…END）整塊換成固定記號。以 `search` 逐段掃描、不用 `.*?`：
    一個 END 都找不到時**只掃一次就停**（多個 BEGIN 不再各自掃到字串尾＝二次方）；冪等（輸出本身再遮仍相同）。"""
    out, pos = [], 0
    while True:
        b = _PEM_BEGIN_RE.search(text, pos)
        if not b:
            break
        e = _PEM_END_RE.search(text, b.end())
        if not e:
            break
        out.append(text[pos:b.start()])
        out.append("-----BEGIN PRIVATE KEY-----" + _CRED_MASK + "-----END PRIVATE KEY-----")
        pos = e.end()
    if not out:
        return text
    out.append(text[pos:])
    return "".join(out)


def mask_text(text, sheet_ids=()) -> str:
    """**對外輸出的例外文字**遮罩（BL-0600）：把夾帶的試算表 ID／URL 以 `mask_key` 同一雜湊（`#<sha8>`）取代。

    ① 先以呼叫端已知的 `sheet_ids`＋env 已設定的試算表 ID（`_env_sheet_ids`）精確取代（含非 URL 形的裸 ID）；
    ② 再以 URL 路徑形（`/spreadsheets/[u/<n>/][d/[e/]]<ID>`）、query 形、欄位形補漏。
    非字串先 `str()`；**絕不 raise**（失敗回 `"<masked>"`，不外洩原文）。
    """
    try:
        out = str(text)
        for sid in tuple(sheet_ids or ()) + _env_sheet_ids():
            sid = str(sid or "")
            if len(sid) >= 8:                      # 過短的字串（空值／占位）不當 ID，避免誤殺一般文字
                out = out.replace(sid, _sheet_digest(sid))
        for _rx in (_SHEET_URL_ID_RE, _SHEET_QUERY_ID_RE, _SHEET_FIELD_ID_RE):
            out = _rx.sub(lambda m: m.group(1) + _sheet_digest(m.group(2)), out)
        _cs, _ci = _env_credentials()
        for _cred in sorted(_cs, key=len, reverse=True):                     # 已設定的機密值：精確取代（長者優先）
            out = out.replace(_cred, _CRED_MASK)
        if _ci:                                                              # host／帳號／信箱：不分大小寫取代（涵蓋原形／全小寫／全大寫／首字大寫／任意混合）
            # 單次掃描的交替式（長者在前，同一位置優先取最長）；逐片段各掃一次全文在 1MB 輸入＋多片段時會線性放大 N 倍。
            # 語意：片段彼此部分重疊時取「最左者」（最長優先），與逐片段循序遮罩僅在對抗性重疊輸入上有字元級差異（常態等價）。
            out = re.sub("|".join(re.escape(_c) for _c in sorted(_ci, key=len, reverse=True)), _CRED_MASK, out, flags=re.I)
        out = _mask_pem_complete(out)
        out = _CRED_PEM_TRUNC_RE.sub("-----BEGIN PRIVATE KEY-----" + _CRED_MASK, out)
        for _rx in (_CRED_AUTH_RE, _CRED_BEARER_RE, _CRED_FIELD_RE, _CRED_SIG_RE):   # 第三批：憑證形（Authorization 先於一般欄位，避免只遮到 scheme）
            out = _rx.sub(lambda m: m.group(1) + _CRED_MASK, out)
        out = _CRED_USERINFO_RE.sub(lambda m: m.group(1) + _CRED_MASK + ":" + _CRED_MASK + "@", out)
        for _rx in (_CRED_PREFIX_TOKEN_RE, _CRED_LINE_UID_RE, _CRED_SA_EMAIL_RE):
            out = _rx.sub(_CRED_MASK, out)
        out = _BARE_SHEET_ID_RE.sub(lambda m: _sheet_digest(m.group(0)), out)
        return out
    except Exception:  # noqa: BLE001
        return "<masked>"


def install_masking_excepthook() -> None:
    """workflow 腳本進入點呼叫：未捕獲例外（含執行緒內）的 traceback 先經 `mask_text` 才寫 stderr（G1 一級出口稽核：最大未見出口）。

    遮罩失敗時 fail closed：只印固定骨架（例外類名＋`<masked>`），絕不印原文；退出碼仍由直譯器決定（未捕獲例外＝1）。
    """
    import sys
    import threading
    import traceback

    def _hook(exc_type, exc, tb) -> None:
        name = getattr(exc_type, "__name__", "Exception")
        try:
            safe = mask_text("".join(traceback.format_exception(exc_type, exc, tb)))
            if safe == "<masked>":
                raise ValueError("mask failed")
        except Exception:  # noqa: BLE001 — 遮罩壞了也不得洩漏：固定骨架
            safe = f"Traceback (most recent call last):\n  <masked>\n{name}: <masked>\n"
        try:
            sys.stderr.write(safe)
            sys.stderr.flush()
        except Exception:  # noqa: BLE001
            pass

    sys.excepthook = _hook
    threading.excepthook = lambda args: _hook(args.exc_type, args.exc_value, args.exc_traceback)


def mask_key(key: str) -> str:
    """**對外輸出（log／診斷頁／報告）用**的退避鍵遮罩；內部字典 key 與退避行為不受影響。

    `gspread:sheet:<actor>:<sheet_id>` 的 sheet_id 是試算表 ID（可定位私人試算表）→ 以不可逆短雜湊
    `#<sha256 前 8 碼>` 取代：同一本在 log 內仍可對應（不同本不同碼），但無法回推完整 ID（也不洩漏末幾碼）。
    其他鍵（host、`gspread:quota:<actor>`、`finmind-dataset:` 等）原樣回傳。**絕不 raise**（退避是輔助機制）。
    """
    try:
        k = str(key)
        if k.startswith(_SHEET_KEY_PREFIX):
            actor, _, sheet_id = k[len(_SHEET_KEY_PREFIX):].partition(":")
            return f"{_SHEET_KEY_PREFIX}{actor}:{_sheet_digest(sheet_id)}"
        return k
    except Exception:  # noqa: BLE001 - 遮罩失敗也不得外洩原值
        return "<masked>"


def source_key(url: str) -> str:
    """URL → 退避鍵（host，小寫，不含 port 以外的東西）。

    粒度為 host 的理由見 `shared/backoff_policy.py` docstring 末段。
    無法解析時退回原字串前 80 字 —— **絕不 raise**：退避是輔助機制，
    它自己壞掉不該把取數整條打死（但仍會留下可辨識的 key 供 log 追蹤）。
    """
    try:
        _netloc = urlsplit(str(url)).netloc
        return _netloc.lower() or str(url)[:80]
    except Exception:
        return str(url)[:80]


def cooldown_for(kind: str) -> int:
    """失敗類型 → 冷卻秒數（0 = 不退避）。未知 kind 從寬，退回最短冷卻。"""
    if kind in NO_COOLDOWN_KINDS:
        return 0
    return BACKOFF_COOLDOWN_SEC.get(
        kind, BACKOFF_COOLDOWN_SEC[BACKOFF_DEFAULT_KIND]
    )


def kind_for_status(status: "int | None") -> str:
    """HTTP 狀態碼 → 失敗分類。

    給**不走 `infra.proxy.fetch_url`** 的裸 `requests.get` 路徑共用
    （例：`repositories/fund/fx_and_main.get_latest_fx` 的 open.er-api / Frankfurter
    兩段，v18.273 起刻意直打 proxy 不走 fetch_url）。分類邏輯只有這一份，
    避免同一套規則在兩處各寫一遍後漂移（§2 SSOT）。

    `status is None` = 連線層例外（逾時 / DNS / ConnectionError）→ unreachable。

    ⛔ **這是「冷卻分類」，不是「該不該重試」——不要拿它去決定重試（2026-09-07 補）**

    本函式回答的是「**這個來源接下來幾秒不要碰**」，回傳值餵給 `cooldown_for()`。
    它**刻意**把 400 / 401 / 402 / 409 / 410 這些非特例的 4xx 與 5xx 一起歸
    `server_error` —— 那是 `shared/backoff_policy.py`（冷卻 SSOT）白紙黑字的分法：
    「`server_error` ← 5xx / 401 / 402 等非 404 的錯誤碼 → 300s」，
    因為對**冷卻長度**而言它們同級。**在這條軸上，這個分法沒有錯。**

    ⚠️ 但它**不能**被讀成「暫時性 → 值得立刻重試」。2026-09-07 實證：
    `infra/gspread_retry.py::with_gspread_retry` 曾直接拿本函式（經
    `kind_for_gspread_error`）的結果當重試判準，於是 **400 / 404 / 407 / 409 / 410
    各被重打 4 次** —— 而 400（`exceeds grid limits`）正是 2026-09 那班 NAV 排程
    失敗的第一根因的形狀，重打一百次還是同一個錯，只是把**確定性失敗**變成
    **多打三次再失敗**，並且遮蔽根因。
    → 重試判準已另立一條軸：`infra/gspread_retry.py::is_transient_gspread_error()`。
    **要判「該不該重試」請用那個；本函式只管冷卻長度。**

    ⚠️ **本次（2026-09-07）刻意不動本函式的分類與回傳值**，理由存證：
    (a) 冷卻分法由邊界外的 `shared/backoff_policy.py` 定義；
    (b) 另兩個 production 消費者（`repositories/fund/fx_and_main.py`、
        `repositories/hot_money_repository.py`）都只拿它決定冷卻長度，
        分裂分類會讓它們的冷卻靜靜從 300s 掉到 60s（未知 kind 走「從寬」預設）；
    (c) `tests/test_gspread_source_backoff.py` 已釘住 `kind_for_status(401) == "server_error"`。
    **本段是文件補充，行為零變更。**
    """
    if status is None:
        return "unreachable"
    if status == 404:
        return "not_found"
    if status == 407:
        return "proxy_auth"
    if status == 403:
        return "blocked"
    if status == 429:
        return "rate_limited"
    if status >= 400:
        return "server_error"
    return ""          # 2xx/3xx 不是失敗


def should_skip(key: str) -> "tuple[bool, float, str]":
    """這個來源現在該不該跳過？

    Returns:
        (skip, remaining_sec, kind) — skip=False 時 remaining=0.0、kind=""。
    """
    now = _clock()
    with _LOCK:
        ent = _STATE.get(key)
        if not ent:
            return (False, 0.0, "")
        _left = ent["until"] - now
        if _left <= 0:
            # 冷卻期已過 → 立刻移除，讓下一次是乾淨的完整重試
            # （**不保留失敗計數**：不做指數放大，理由見 backoff_policy docstring）
            _STATE.pop(key, None)
            return (False, 0.0, "")
        return (True, _left, ent["kind"])


def record_failure(key: str, kind: str) -> int:
    """記一次來源失敗，回傳實際套用的冷卻秒數（0 = 依分類**刻意不退避**）。

    ⚠️ 回傳 0 有兩種可能，兩種都是**正常**：`not_found` / `proxy_auth`
    （見 `NO_COOLDOWN_KINDS`）。這是分類的結果，不是「查表失敗」。
    """
    try:   # 受限來源隔離中的主機：失敗是「被隔離擋下」不是來源故障，不進冷卻（D1 補四十二；關閉隔離後可立即連線）
        from shared.restricted_sources import host_status as _hs
        # 僅「實際隔離中」（登記簿命中 tos_restricted／NV 等）才略過；`registry_unreadable`＝登記簿讀不到、
        # 並非該主機被隔離，必須照常記冷卻（否則所有主機含 gspread 都不退避＝連續轟炸來源）。
        if _hs(str(key).split(":", 1)[0]) not in (None, "registry_unreadable"):
            return 0
    except Exception:  # noqa: BLE001 — 隔離判定自身壞掉不得影響退避：照常記錄
        pass
    _cd = cooldown_for(kind)
    if _cd <= 0:
        print(f"[source_backoff] {mask_key(key)} 失敗（kind={kind}）→ 依分類**不退避**，下次照常嘗試")
        return 0
    now = _clock()
    with _LOCK:
        _prune_locked(now)
        ent = _STATE.get(key) or {"fails": 0}
        _fails = int(ent.get("fails", 0)) + 1
        _STATE[key] = {
            "until": now + _cd,
            "kind": kind,
            "cooldown": _cd,
            "fails": _fails,
            "last_fail": now,
        }
    print(f"[source_backoff] {mask_key(key)} 進入退避 {_cd}s（kind={kind}，連續第 {_fails} 次失敗）")
    return _cd


def record_success(key: str) -> bool:
    """來源成功 → 立刻解除退避。回傳是否真的清掉了一筆（供 log / 測試判讀）。"""
    with _LOCK:
        _had = _STATE.pop(key, None)
    if _had:
        print(f"[source_backoff] {mask_key(key)} 恢復（前次 kind={_had['kind']}）→ 清除退避")
        return True
    return False


def get_backoff_state(mask: bool = False) -> "list[dict]":
    """目前仍在冷卻中的來源快照（§5 可觀測性；給診斷頁 / 測試用）。

    只回傳**尚未到期**的項目，欄位：source / kind / remaining_sec / cooldown_sec / fails。
    `mask=True`：`source` 經 `mask_key` 遮罩（**任何對外呈現——診斷頁、報告、log——必須用 True**；預設 False 供內部比對）。
    """
    now = _clock()
    out: list[dict] = []
    with _LOCK:
        for _k, _v in _STATE.items():
            _left = _v["until"] - now
            if _left <= 0:
                continue
            out.append({
                "source": mask_key(_k) if mask else _k,
                "kind": _v["kind"],
                "remaining_sec": round(_left, 1),
                "cooldown_sec": _v["cooldown"],
                "fails": _v["fails"],
            })
    out.sort(key=lambda d: -d["remaining_sec"])
    return out


def reset_all() -> int:
    """清空全部退避狀態，回傳清掉幾筆（逃生門 + 測試隔離用）。"""
    with _LOCK:
        _n = len(_STATE)
        _STATE.clear()
    return _n


def reset_key(key: str) -> bool:
    """解除**單一**來源鍵的退避，回傳是否真的清掉一筆。

    ## 它與 `reset_all()` 的差別是**射程**，不是強度

    `reset_all()` 是 sidebar「全域刷新」那個大按鈕的逃生門 —— 一次解開全部。
    本函式給「使用者針對**某一塊資料**明確要求重抓」用（Tab1「強制重抓」）：
    只解開那一塊自己登記的鍵，**同來源的其它查詢、以及 host 級冷卻一律不動**。
    有了它，「精準清 Tab1、不誤殺 Tab2~Tab5」這個既有承諾才延伸得到退避狀態。

    ## ⚠️ 不要拿 `record_success()` 代用（這是 §1 的問題，不是風格問題）

    `record_success()` 也會 pop 掉同一筆，但它印的是「**來源恢復**」——
    那是一句**觀測宣稱**。沒有真的成功過卻印它，就是 §1 講的錯誤歸因：
    log 會說某個來源復原了，而事實上只是有人按了按鈕。
    本函式印的是「依使用者明確要求解除」，據實。

    ## ⚠️ 這**不會**讓退避失效

    解除只是「允許下一次真的去打一次」。那一次若又失敗，`record_failure()`
    會**當場重新登記一個完整的冷卻**（本模組不做指數放大，見 `should_skip`）——
    所以連按的成本上界是「**一次按鈕 ＝ 至多一次上游請求**」，
    而不是「按了就一路暢通」。
    """
    with _LOCK:
        _had = _STATE.pop(key, None)
    if _had:
        print(f"[source_backoff] {mask_key(key)} 依使用者明確要求解除退避"
              f"（前次 kind={_had['kind']}）→ 下一次會真的重試一次")
        return True
    return False


def _prune_locked(now: float) -> None:
    """記憶體上限維護（必須已持有 `_LOCK`）。

    先清已到期的；仍超過上限就清「最久沒失敗過的」那筆 —— 它最接近到期，
    誤清的代價只是多打那個來源一次（安全方向）。
    """
    _expired = [k for k, v in _STATE.items() if v["until"] <= now]
    for _k in _expired:
        _STATE.pop(_k, None)
    while len(_STATE) >= BACKOFF_MAX_TRACKED_HOSTS:
        _oldest = min(_STATE.items(), key=lambda kv: kv[1]["last_fail"])[0]
        _STATE.pop(_oldest, None)


class _BackoffRegistryProxy:
    """把退避狀態掛進 `_CACHE_REGISTRY`（同 `repositories.fund.fx_and_main._FxCacheProxy` 手法）。

    效果：sidebar「全域刷新」一鍵解除全部退避（逃生門）。

    ~~且 Tab5 快取狀態表自動多一列可觀測 —— **兩者都零 UI 改動**。~~
    ⚠️ **2026-08-31 更正（有意識的更正，不是漏刪 · 決策者：資料與計算組）**：
    這是同一句不實宣稱在本檔的**第二份副本**（另一份在 module docstring
    「逃生門」段，已就地更正 —— 完整三點實測理由寫在那裡，此處不重複）。
    一句話版本：那個畫面**不在 Tab5**、**不是泛型渲染**，而且在本批修好之前
    **根本沒渲染**（`KeyError: 'size'` 被 `except Exception: pass` 吞掉）。
    **逃生門那半句仍然為真、未受影響。**
    📌 **方法教訓**：同一句話當時被寫進**三個載體**（本檔 module docstring、
    本檔這個 class docstring、`infra/cache.py` 的 `uncached_fail` 註解），
    而先前那一輪只更正了 `infra/cache.py` 那一份 —— **更正措辭時只修被點名的
    那個載體，剩下的副本會繼續說謊**。往後更正任何一句宣稱，請對
    「程式註解 / docstring / 測試 docstring / PR 描述 / commit message」
    各掃一遍。
    ⚠️ **本批已知仍未更正的副本**：`tests/test_source_backoff.py` 該測試的
    docstring 仍寫「Tab5 泛型渲染，零 UI 改動」—— 該檔**不在本批的檔案邊界內**，
    故**登記不動**（已寫進本批 PR 描述）。
    """
    __name__ = "_SOURCE_BACKOFF"

    @staticmethod
    def cache_clear() -> None:
        reset_all()

    @staticmethod
    def cache_info() -> dict:
        # F-1：cache_info 會進入診斷頁（對外呈現）→ 必須用遮罩後的來源名
        _live = get_backoff_state(mask=True)
        return {
            "name": "_SOURCE_BACKOFF",
            # 2026-08-31 欄位契約(infra.cache.CACHE_INFO_REQUIRED_KEYS):
            # entry 數的正式欄位名是 `size`;`currsize` 降為向後相容別名,
            # 保留不刪(**有意識的更正,不是漏刪**;決策者:資料與計算組)。
            # 理由見 infra/cache.py 的「cache_info() 欄位契約」段。
            "size": len(_live),
            "currsize": len(_live),
            "ttl": "per-failure-kind",
            # ⚠️ 本列**刻意不給** hits/misses/uncached_fail —— 退避狀態表不是
            # 「快取命中」的概念,命中率**不適用**;填 0 會是假數字(§1)。
            "backing_off": [d["source"] for d in _live],
        }


register_cache(_BackoffRegistryProxy())

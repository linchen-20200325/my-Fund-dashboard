# -*- coding: utf-8 -*-
"""標的探索（exp）正式模式的 `fund_profile` 逐欄出處（L2；exp 正式模式批 C 的 C2）。

把 C1 的三支 L1（`repositories/fund/declared_profile.py`）對每一檔基金「自己寫了什麼」，照客戶裁示逐欄
判成「可以顯示的值」或「為什麼不顯示」。**本檔不取新來源、不新增 API、不推斷、不補值，也不接任何畫面。**

## 客戶裁示（逐條落在下面的欄規則裡）

- 基本資料缺值保留並 ⬜資料未備（`STATUS_NOT_READY`）；取數失敗 → ⛔ 取數失敗（`STATUS_FAILED`）。
- 名稱只採 MoneyDJ；成立日期只讀 MoneyDJ「成立日期」；配息政策依 2026-09-26 對照表（`docs/v2/49` §6.1），表外 ⬜。
- 「最高經理費」不冒充經理費率 → `mgmt_fee_rate_pct` 恆為 None。
- 幣別只採來源自報、可追溯；多來源不一致 → ⬜（`STATUS_INCONSISTENT`，畫面以 ⬜ 呈現）。
  （「meta 幣別與淨值資料不一 → ⬜」那一半在淨值那一支判：`nav_dividend` 的幣別閘，本檔只交出 `declared`。）

## 輸出

`build_profiles(key_results)` 回 `{"rows", "cells", "declared", "source_status", "table_wide_failed"}`，見該函式。
**原文不遮蔽**（`raw`、`reason`、`source_status[...]["error"]`）—— 遮蔽在寫出點（L3）做一次，同 `market_indicator`。

## 綁定閘門（docs/v2/49 第 8 節 (n)）

~~MoneyDJ 基本資料頁的 ok 只確認「頁面可見文字提到代碼」＋「頁面上有一張含基金名稱的表」。本檔另要求~~
~~`binding["code_in_label_table"]` 為真（代碼出現在**那張表自身**的文字裡）才採用 MoneyDJ 的四個欄位；~~
~~否則名稱、成立日期、配息方式判 ⬜，MoneyDJ 也**不參與**幣別比對。⚠️ 真實頁面上代碼是否寫在那張表裡**未以樣本驗證**。~~

→ 2026-10-14 身分判準修訂（有意識的更正，不是漏刪；決策者：AI 總管；依據：#961 探測報告）：真實頁面的可見文字
（含那張表）**完全沒有印代碼**，舊閘門 0/8 成立，8 檔正常取回的頁面全被判成「無法確認是本檔」。
**現行**：MoneyDJ 的 ok 結果須帶 `binding`，且 `method == declared_profile.MONEYDJ_BINDING_METHOD`、
`identity_confirmed is True`、`name_nonempty is True`、`name_table_count == 1`、
`populated_name_table_count == 1`（型別嚴格；後者 #967 修正輪補）—— 即
「以請求的代碼取頁 → 200 → 恰一張含基金名稱的表且名稱非空」（判準本體在 L1 `_identify_name_table`）。
不符 → 名稱、成立日期、配息方式判 ⬜，MoneyDJ **不參與**幣別比對（與舊閘門相同的處置）。
`code_in_label_table`／`code_in_page_text` 照實保留在 L1 結果裡，**本檔不看**。

L1 回 `unrecognized_page`（頁面回來了但不符判準）→ ⬜「MoneyDJ 頁面無法確認是本檔：<逐網址原因>」，
**不是** ⛔ 取數失敗；`not_found`（全部 404）→ ⬜。只有 L1 `failed`（取不到）才是 ⛔。
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from repositories.fund import declared_profile as dp
from repositories.fund.sources import normalize_declared_ccy
from services.v2_tables.nav_dividend import MARKET_DATE_TZ

STATUS_OK = "ok"
STATUS_NOT_READY = "not_ready"
STATUS_FAILED = "fetch_failed"
STATUS_INCONSISTENT = "inconsistent"

#: 封閉、固定順序。`declared` 的出處字串只能由這三個名稱組成（例 `meta:MoneyDJ+TDCC`），順序照這裡。
SOURCES: tuple[str, ...] = ("MoneyDJ", "TDCC", "FundClear")

#: set 頁「重新取數」要清的三支公開 L1（各自的 `cache_clear()` 同時清成功快取與自己的失敗記憶，見 `dp._public`）。
DECLARED_CACHED_FUNCTIONS = (
    dp.fetch_moneydj_basic_fields,
    dp.fetch_tdcc_listing,
    dp.fetch_fundclear_declared_ccy,
)

#: `fund_profile` 的欄名與順序（與 `ui_v2/exp/logic.py::FUND_PROFILE_FIELDS` 逐字相同；L2 不得 import ui_v2，
#: 由 `tests/test_v2_tables_exp_profile.py` 對拍）。
FUND_PROFILE_FIELDS: tuple[str, ...] = (
    "fund_code", "fund_name", "ccy", "inception_on", "dividend_policy", "mgmt_fee_rate_pct", "fetched_at",
)
#: 有逐格出處的欄（`fund_code` 是輸入、`fetched_at` 是列層彙總，兩者不進 `cells`）。
CELL_FIELDS: tuple[str, ...] = ("fund_name", "ccy", "inception_on", "dividend_policy", "mgmt_fee_rate_pct")

DIVIDEND_POLICY_DIST = "dist"
DIVIDEND_POLICY_ACCUM = "accum"

#: 配息頻率對照表，逐字照 `docs/v2/49` §6.1〈配息頻率對照表（客戶 2026-09-26 定案）〉。
#: 值為 None ＝ 該表「不寫入」那一類（空白、「—」、不定期）：依對照表不判定配息方式。
#: 比對前只去頭尾空白，之後**整欄精確比對**（不做子字串、不轉全半形）。表上沒有的寫法 → 表外。
#: ⚠️ 左欄是推測的寫法，沒有實測過（49 原文）。
DIVIDEND_FREQ_TO_POLICY: dict = {
    "月配": DIVIDEND_POLICY_DIST, "月配息": DIVIDEND_POLICY_DIST,
    "季配": DIVIDEND_POLICY_DIST, "季配息": DIVIDEND_POLICY_DIST,
    "半年配": DIVIDEND_POLICY_DIST, "半年配息": DIVIDEND_POLICY_DIST,
    "年配": DIVIDEND_POLICY_DIST, "年配息": DIVIDEND_POLICY_DIST,
    "雙月配": DIVIDEND_POLICY_DIST, "月收": DIVIDEND_POLICY_DIST,
    "不配息": DIVIDEND_POLICY_ACCUM, "無配息": DIVIDEND_POLICY_ACCUM,
    "累積": DIVIDEND_POLICY_ACCUM, "累積型": DIVIDEND_POLICY_ACCUM,
    "": None, "—": None, "不定期": None,
}

#: 幣別「有值，但另有來源取數失敗」時的處置。
#: ~~`"fail"`（預設，從嚴）：整格 ⛔ 取數失敗 —— 失敗的那個來源可能報的是另一種幣別，無法確認各來源一致；~~
#: ~~⚠️ **預設從嚴、待客戶裁示**（決策者：AI 總管，暫定）。~~
#: → **2026-10-14 客戶裁示（有意識的政策變更，不是漏刪；決策者：客戶）**：預設改 `"accept"` ——
#:   其餘已成功的來源若一致且證據充分，可顯示該值；同時保留來源失敗標示與原因；**不得把失敗來源當成一致證據**。
#:   「證據充分」＝至少一個成功來源給出可正規化的 ISO 值，且所有成功來源之間沒有不同的 ISO、沒有「認不出」；
#:   MoneyDJ 未綁定（身分未核實）不算成功來源。`"accept"` 時：`status` ok、`value` 為一致的 ISO、
#:   `sources` 只列成功且同意的來源、`failed_sources` 列失敗來源、`reason` 寫失敗來源與原因摘要（原文留在
#:   `source_status`）。舊的從嚴用意（失敗來源可能報別的幣別）仍成立，被權衡掉的是它的結論：客戶接受這個風險，
#:   換取畫面不因單一來源失敗而整格 ⛔；失敗照樣標示，使用者看得到。
#:   `"fail"` 保留為可切換的從嚴行為（兩種行為都有測試），正式路徑不用。
PARTIAL_FAILURE_POLICY = "accept"
_PARTIAL_POLICIES = ("accept", "fail")

# 逐來源幣別歸類
CCY_VALUE = "value"                   # 認得出的 ISO 幣別
CCY_UNRECOGNIZED = "unrecognized"     # 有寫，但認不出（含零寬字元、自相矛盾）
CCY_NOT_PROVIDED = "not_provided"     # 來源有這一檔，但沒寫幣別
CCY_NOT_LISTED = "not_listed"         # 來源明確回答沒有這一檔
CCY_FAILED = "failed"                 # 取數失敗
CCY_UNVERIFIED = "identity_unverified"  # 只 MoneyDJ：頁面無法確認是本檔，不參與比對
CCY_NO_PAGE = "no_page"               # 只 MoneyDJ：兩頁型、兩主機都 404（2026-10-14）
CCY_CODE_UNMAPPED = "code_unmapped"   # 只 TDCC：清單成功、代碼 0 命中，另一套代碼體系（2026-10-14）
_CCY_CLASS_TEXT = {CCY_UNRECOGNIZED: "認不出", CCY_NOT_PROVIDED: "沒提供", CCY_NOT_LISTED: "未收錄",
                   CCY_FAILED: "取數失敗", CCY_UNVERIFIED: "身分未核實", CCY_NO_PAGE: "查無頁面（404）",
                   CCY_CODE_UNMAPPED: "代碼無法對照（TDCC 清單使用不同代碼體系）"}

#: 各來源 L1 可能交出的 status（`_call` 據此驗收；表外 → 當成 L1 回傳型別不符、判 failed）。
#: MoneyDJ／TDCC 的 `not_listed` 現行 L1 已不會交出（2026-10-14），留著是因為本檔對它仍有據實的處置。
_L1_STATUSES = {
    "MoneyDJ": (dp.STATUS_OK, dp.STATUS_NOT_LISTED, dp.STATUS_UNRECOGNIZED, dp.STATUS_NOT_FOUND, dp.STATUS_FAILED),
    "TDCC": (dp.STATUS_OK, dp.STATUS_NOT_LISTED, dp.STATUS_CODE_UNMAPPED, dp.STATUS_FAILED),
    "FundClear": (dp.STATUS_OK, dp.STATUS_NOT_LISTED, dp.STATUS_FAILED),
}

# ~~TEXT_UNBOUND = "MoneyDJ 頁面無法確認是本檔（表格內未見代碼）"~~ → 2026-10-14 身分判準修訂（有意識的更正，
# 不是漏刪）：「表格內未見代碼」不再是判準。本常數只剩一種用途：L1 交出 ok 卻沒有合格的 `binding`。
TEXT_UNBOUND = "MoneyDJ 頁面無法確認是本檔：取數結果沒有通過身分判準的紀錄（binding 缺漏或不符）"
TEXT_UNRECOGNIZED = "MoneyDJ 頁面無法確認是本檔：{reason}"
TEXT_MDJ_NOT_FOUND = "MoneyDJ 查無此代碼的基本資料頁（兩種頁型、兩個主機皆 404）"
TEXT_MGMT_FEE = "來源未提供經理費率（不以「最高經理費」代替）"
TEXT_KEY_FAILED = "代碼無法對照：{reason}"
TEXT_INCEPTION_TOO_EARLY = "成立日期 {raw} 早於 {year} 年，不採用（不猜是民國年、不換算）"
TEXT_INCEPTION_FUTURE = "成立日期 {raw} 晚於台灣今天 {today}，不採用"

# MoneyDJ 欄 → `declared_profile.MONEYDJ_LABELS` 的標籤
_MDJ_LABEL = {"fund_name": "基金名稱", "ccy": "計價幣別", "dividend_policy": "配息頻率", "inception_on": "成立日期"}
_INCEPTION_SEPARATORS = ("/", "-")
_ASCII_DIGITS = frozenset("0123456789")
#: 成立日期的年份下限。理由：`strptime("%Y")` 收 `0099` 這種四位數字（＝西元 99 年），對基金成立日期顯然不是真值，
#: 多半是民國年或欄位錯位；台灣境內外基金最早的成立年份遠晚於 1900，1900 只當「不可能更早」的保守下界，
#: 不是業務判斷。早於它 → ⬜（不猜是民國年、不換算）。2026-10-14 稽核 V／W 必修 7。
MIN_INCEPTION_YEAR = 1900


# ───────────────────────── 小工具 ─────────────────────────

def _cell(value=None, status=STATUS_NOT_READY, *, sources=(), failed_sources=(), raw=None,
          fetched_at=None, observed_at=None, reason=None) -> dict:
    return {"value": value, "status": status, "sources": tuple(sources), "failed_sources": tuple(failed_sources),
            "raw": dict(raw or {}), "fetched_at": dict(fetched_at or {}), "observed_at": dict(observed_at or {}),
            "reason": reason}


def _ordered(names) -> tuple:
    names = set(names)
    return tuple(s for s in SOURCES if s in names)


def _call(fetch, full_key: str, allowed=(dp.STATUS_OK, dp.STATUS_NOT_LISTED, dp.STATUS_FAILED)) -> dict:
    """呼叫一支 L1；例外與型別不符都轉成 failed 結果（原文可見，不吞）。`allowed`：該來源可交出的 status
    （2026-10-14 起各來源不同，見 `_L1_STATUSES`）。"""
    try:
        res = fetch(full_key)
    except Exception as exc:  # noqa: BLE001 —— 轉成可見的失敗原文，不是吞掉
        return {"status": dp.STATUS_FAILED, "error": f"{type(exc).__name__}: {exc}", "cooling": False,
                "cooling_remaining_sec": None, "fields": {}}
    if not isinstance(res, dict) or res.get("status") not in allowed:
        got = f"dict（status={res.get('status')!r}）" if isinstance(res, dict) else type(res).__name__
        return {"status": dp.STATUS_FAILED, "fields": {}, "cooling": False, "cooling_remaining_sec": None,
                "error": f"L1 回傳型別不符：預期帶合法 status 的 dict，收到 {got}"}
    return res


def _status_entry(res: dict) -> dict:
    return {"status": res.get("status"), "error": res.get("error"), "cooling": bool(res.get("cooling")),
            "cooling_remaining_sec": res.get("cooling_remaining_sec")}


def _failure_text(res: dict) -> str:
    """一個來源「為什麼取不到」的據實摘要。MoneyDJ 用 L1 的 `failure_reason`（只列取不到的那幾筆嘗試，
    404 與不符判準都不列）；其餘來源用 `error` 的第一行。每一筆超過 `_FAILURE_SUMMARY_MAX` 字截斷，
    完整原文在 `source_status`。（2026-10-14 #967 修正輪（有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G／H）；稽核 G-C：舊寫法拿 `error` 第一行，MoneyDJ 的第一筆常是 tcbbankfund
    的 404 —— 把不是失敗的嘗試當成失敗原因。）"""
    multi = res.get("failure_reason")
    if isinstance(multi, str) and multi.strip():
        items = [t.strip() for t in multi.split("；") if t.strip()]
    else:
        text = str(res.get("error") or "").strip()
        items = [text.splitlines()[0]] if text else []
    if not items:
        return "未提供原因"
    return " / ".join(t if len(t) <= _FAILURE_SUMMARY_MAX else t[:_FAILURE_SUMMARY_MAX] + "…" for t in items)


def _failed_reason(source: str, res: dict) -> str:
    # ~~text = f"{source} 取數失敗"~~ → 2026-10-14 #967 修正輪（有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G／H）：附上據實的失敗摘要（稽核 G-C）
    text = f"{source} 取數失敗：{_failure_text(res)}"
    if res.get("cooling"):
        text += f"（失敗記憶冷卻中，約剩 {res.get('cooling_remaining_sec')} 秒，本次未重打）"
    return text


def _bound(res: dict) -> bool:
    """MoneyDJ ok 結果是否通過身分判準（見模組開頭「綁定閘門」）。全部欄位型別嚴格：`True` 必須 `is True`，
    張數必須是 int 1（`True == 1` 不算）。
    ~~`binding.get("code_in_label_table") is True`~~ → 2026-10-14 身分判準修訂（有意識的更正，不是漏刪）。"""
    binding = res.get("binding")
    if not isinstance(binding, dict):
        return False
    count = binding.get("name_table_count")
    populated = binding.get("populated_name_table_count")    # 2026-10-14 #967 修正輪（有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G／H）：一併驗（型別嚴格 int 1）
    return (binding.get("method") == dp.MONEYDJ_BINDING_METHOD
            and binding.get("identity_confirmed") is True
            and binding.get("name_nonempty") is True
            and type(count) is int and count == 1
            and type(populated) is int and populated == 1)


def _mdj_reason(res: dict) -> str:
    """L1 的逐網址白話原因（`reason`）；沒有就退回 `error`；都沒有 → 明說沒有。"""
    text = res.get("reason") or res.get("error")
    return str(text) if text else "L1 未提供原因"


def _parse_aware(value) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


# ───────────────────────── MoneyDJ 三欄（名稱、成立日期、配息方式）─────────────────────────

def _mdj_gate(field: str, res: dict):
    """MoneyDJ 欄共用的閘門 → `(cell 或 None, 原字面)`。回 cell ＝ 已判定（不必再解析）。"""
    label = _MDJ_LABEL[field]
    status = res.get("status")
    if status == dp.STATUS_FAILED:
        return _cell(status=STATUS_FAILED, failed_sources=("MoneyDJ",), reason=_failed_reason("MoneyDJ", res)), None
    if status == dp.STATUS_NOT_LISTED:
        return _cell(reason="MoneyDJ 未收錄此代碼"), None
    if status == dp.STATUS_UNRECOGNIZED:      # 頁面回來了但不符身分判準：⬜，不是 ⛔（2026-10-14）
        return _cell(reason=TEXT_UNRECOGNIZED.format(reason=_mdj_reason(res))), None
    if status == dp.STATUS_NOT_FOUND:
        return _cell(reason=TEXT_MDJ_NOT_FOUND), None
    raw = (res.get("fields") or {}).get(label)
    raw_map = {"MoneyDJ": raw} if raw is not None else {}
    fetched = {"MoneyDJ": res.get("fetched_at")}
    if not _bound(res):
        return _cell(raw=raw_map, fetched_at=fetched, reason=TEXT_UNBOUND), None
    if raw is None:
        conflict = next((c for c in res.get("label_conflicts") or () if c.get("label") == label), None)
        if conflict is not None:
            return _cell(fetched_at=fetched,
                         reason=f"MoneyDJ 頁面上「{label}」出現不同的值：{list(conflict.get('values') or [])}"), None
        return _cell(fetched_at=fetched, reason=f"MoneyDJ 未提供「{label}」"), None
    return None, raw


def _fund_name_cell(res: dict) -> dict:
    decided, raw = _mdj_gate("fund_name", res)
    if decided is not None:
        return decided
    # ~~if not isinstance(raw, str) or not raw.strip():~~ → 2026-10-14 #967 修正輪（有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G／H）（總管裁定）：與 L1 身分判準共用
    # `declared_profile.name_is_blank`（空白、nbsp、Cf 類、佔位字），不另寫一份
    if not isinstance(raw, str) or dp.name_is_blank(raw):
        return _cell(raw={"MoneyDJ": raw}, fetched_at={"MoneyDJ": res.get("fetched_at")},
                     reason="MoneyDJ「基金名稱」為空白或佔位字")
    return _cell(raw, STATUS_OK, sources=("MoneyDJ",), raw={"MoneyDJ": raw},
                 fetched_at={"MoneyDJ": res.get("fetched_at")})


def parse_inception(raw, *, today: date) -> Optional[str]:
    """MoneyDJ「成立日期」→ ISO（`YYYY-MM-DD`）。

    去頭尾空白（半形、全形都去；`str.strip`）後，字面須為「4 位 ASCII 年 ＋ 分隔符 ＋ 1～2 位 ASCII 月 ＋
    同一個分隔符 ＋ 1～2 位 ASCII 日」，分隔符為 `/` 或 `-`；內部不得有空白、不得有全形數字。再以 `strptime`
    驗日期存在，且年份不早於 `MIN_INCEPTION_YEAR`、日期不晚於 `today`（台灣今天，由呼叫端注入）。
    不存在的日期（2018/02/30）、民國年、中文年月日、未來日期 → None。輸出一律補零的 ISO。

    ~~（舊：字面須**恰為** `DDDD/DD/DD` 或 `DDDD-DD-DD`，十個字元，不補零一律不收）~~ → 2026-10-14 稽核 V／W
    可選項（有意識的更正，不是漏刪；決策者：AI 總管）：`2012/3/5` 沒有歧義，拒收只會多一格 ⬜資料未備；
    兩組稽核獨立建議放寬。收緊的用意（擋 `strptime` 自己會收的內部空白，例 `2012/03/ 5`）照舊成立、照舊擋。
    同一輪新增上限：不晚於台灣今天（成立日期不可能在未來）。
    ⚠️ MoneyDJ 真實頁面的月日補不補零，**未以真實樣本驗證**（待 #961 探測報告）。"""
    return _check_inception(raw, today)[0]


#: 成立日期不採用的三種原因（`_check_inception` 的第二個回傳值）。
INCEPTION_UNRECOGNIZED = "unrecognized"   # 字樣認不出，或日期不存在（2018/02/30）
INCEPTION_TOO_EARLY = "too_early"         # 認得，但年份早於 MIN_INCEPTION_YEAR
INCEPTION_FUTURE = "future"               # 認得，但晚於台灣今天


def _check_inception(raw, today: date):
    """→ `(ISO 或 None, None 或 INCEPTION_*)`。判準同 `parse_inception`；第二個值說明為什麼不採用。"""
    if not isinstance(today, date) or isinstance(today, datetime):
        raise TypeError(f"today 須為 datetime.date（不是 datetime；收到 {type(today).__name__}）")
    if not isinstance(raw, str):
        return None, INCEPTION_UNRECOGNIZED
    text = raw.strip()
    sep = text[4] if len(text) > 4 else None
    if sep not in _INCEPTION_SEPARATORS:
        return None, INCEPTION_UNRECOGNIZED
    parts = text.split(sep)
    if len(parts) != 3:
        return None, INCEPTION_UNRECOGNIZED
    year, month, day = parts
    if len(year) != 4 or not 1 <= len(month) <= 2 or not 1 <= len(day) <= 2:
        return None, INCEPTION_UNRECOGNIZED
    if not all(ch in _ASCII_DIGITS for ch in year + month + day):
        return None, INCEPTION_UNRECOGNIZED
    if int(year) < MIN_INCEPTION_YEAR:
        return None, INCEPTION_TOO_EARLY
    try:
        parsed = datetime.strptime(f"{year}/{int(month):02d}/{int(day):02d}", "%Y/%m/%d").date()
    except ValueError:
        return None, INCEPTION_UNRECOGNIZED
    if parsed > today:
        return None, INCEPTION_FUTURE
    return parsed.isoformat(), None


def taiwan_today(now: Optional[datetime] = None) -> date:
    """台灣今天（`nav_dividend.MARKET_DATE_TZ`）。`now` 須帶時區；None ＝ 當下。"""
    if now is None:
        now = datetime.now(MARKET_DATE_TZ)
    elif not isinstance(now, datetime) or now.tzinfo is None:
        raise ValueError(f"now 須為帶時區的 datetime（{now!r}）")
    return now.astimezone(MARKET_DATE_TZ).date()


def _inception_cell(res: dict, today: date) -> dict:
    decided, raw = _mdj_gate("inception_on", res)
    if decided is not None:
        return decided
    fetched = {"MoneyDJ": res.get("fetched_at")}
    iso, problem = _check_inception(raw, today)
    # ~~認不出、早於 1900、晚於今天一律寫「成立日期字樣無法辨識」~~ → 2026-10-14 #965 小修（有意識的更正，
    # 不是漏刪；決策者：AI 總管）：後兩種字樣其實認得，據實分開寫原因。
    if problem == INCEPTION_TOO_EARLY:
        return _cell(raw={"MoneyDJ": raw}, fetched_at=fetched,
                     reason=TEXT_INCEPTION_TOO_EARLY.format(raw=raw, year=MIN_INCEPTION_YEAR))
    if problem == INCEPTION_FUTURE:
        return _cell(raw={"MoneyDJ": raw}, fetched_at=fetched,
                     reason=TEXT_INCEPTION_FUTURE.format(raw=raw, today=today.isoformat()))
    if iso is None:
        return _cell(raw={"MoneyDJ": raw}, fetched_at=fetched, reason=f"成立日期字樣無法辨識：{raw}")
    return _cell(iso, STATUS_OK, sources=("MoneyDJ",), raw={"MoneyDJ": raw}, fetched_at=fetched)


def _dividend_cell(res: dict) -> dict:
    decided, raw = _mdj_gate("dividend_policy", res)
    if decided is not None:
        return decided
    fetched = {"MoneyDJ": res.get("fetched_at")}
    text = raw.strip() if isinstance(raw, str) else None
    if text is None or text not in DIVIDEND_FREQ_TO_POLICY:
        return _cell(raw={"MoneyDJ": raw}, fetched_at=fetched, reason=f"配息頻率「{raw}」不在對照表")
    policy = DIVIDEND_FREQ_TO_POLICY[text]
    if policy is None:
        return _cell(raw={"MoneyDJ": raw}, fetched_at=fetched, reason=f"配息頻率「{text}」依對照表不判定配息方式")
    return _cell(policy, STATUS_OK, sources=("MoneyDJ",), raw={"MoneyDJ": raw}, fetched_at=fetched)


# ───────────────────────── 幣別（三來源）─────────────────────────

def _ccy_raw(source: str, res: dict):
    fields = res.get("fields") or {}
    if source == "MoneyDJ":
        raw = fields.get(_MDJ_LABEL["ccy"])
        if raw is None:
            conflict = next((c for c in res.get("label_conflicts") or () if c.get("label") == _MDJ_LABEL["ccy"]), None)
            if conflict is not None:
                return ("conflict", list(conflict.get("values") or []))
        return raw
    if source == "TDCC":
        return fields.get("計價幣別")
    return fields.get("currency")


def classify_ccy(source: str, res: dict):
    """單一來源 → `(歸類, 原字面, ISO 或 None)`。歸類見 `CCY_*`；值一律經 L1 `normalize_declared_ccy`（`_normalize_declared_ccy` 的公開名稱）正規化。"""
    status = res.get("status")
    if status == dp.STATUS_FAILED:
        return CCY_FAILED, None, None
    if status == dp.STATUS_NOT_LISTED:
        return CCY_NOT_LISTED, None, None
    if status == dp.STATUS_CODE_UNMAPPED:         # 只 TDCC（2026-10-14）：不是「未收錄」，是代碼無法對照
        return CCY_CODE_UNMAPPED, None, None
    if status == dp.STATUS_NOT_FOUND:             # 只 MoneyDJ（2026-10-14）
        return CCY_NO_PAGE, None, None
    if status == dp.STATUS_UNRECOGNIZED:          # 只 MoneyDJ（2026-10-14）：身分未核實，不參與比對
        return CCY_UNVERIFIED, None, None
    if source == "MoneyDJ" and not _bound(res):
        return CCY_UNVERIFIED, (res.get("fields") or {}).get(_MDJ_LABEL["ccy"]), None
    raw = _ccy_raw(source, res)
    if isinstance(raw, tuple):                       # MoneyDJ 同一標籤兩個不同值：自相矛盾，認不出
        return CCY_UNRECOGNIZED, "／".join(map(str, raw[1])), None
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return CCY_NOT_PROVIDED, raw, None
    if not isinstance(raw, str):
        return CCY_UNRECOGNIZED, raw, None
    iso = normalize_declared_ccy(raw)
    if not iso:
        return CCY_UNRECOGNIZED, raw, None
    return CCY_VALUE, raw, iso


#: 原因摘要的長度上限（原文完整留在 `source_status[代碼][來源]["error"]`）。
_FAILURE_SUMMARY_MAX = 80


def _failure_summary(results: dict, failed) -> str:
    """失敗來源 → 「來源：原文第一行（過長截斷）」；冷卻中另註明。原文完整版在 `source_status`。"""
    parts = []
    for src in failed:
        res = results[src]
        # ~~原文第一行~~ → 2026-10-14 #967 修正輪（有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G／H）：改用 `_failure_text`（MoneyDJ 只列取不到的嘗試）
        first = _failure_text(res)
        if res.get("cooling"):
            first += f"；失敗記憶冷卻中，約剩 {res.get('cooling_remaining_sec')} 秒"
        parts.append(f"{src}：{first}")
    return "；".join(parts) + "；完整原文見 source_status"


def _ccy_cell(results: dict, policy: str) -> dict:
    cls = {src: classify_ccy(src, results[src]) for src in SOURCES}
    raw = {src: c[1] for src, c in cls.items() if c[1] is not None}
    seen = [src for src in SOURCES if cls[src][0] not in (CCY_FAILED, CCY_NOT_LISTED, CCY_CODE_UNMAPPED, CCY_NO_PAGE)]
    fetched = {src: results[src].get("fetched_at") for src in seen}
    observed = ({"TDCC": results["TDCC"].get("observed_at")}
                if "TDCC" in seen and results["TDCC"].get("observed_at") else {})
    failed = _ordered(src for src in SOURCES if cls[src][0] == CCY_FAILED)
    isos = {}
    for src in SOURCES:
        if cls[src][0] == CCY_VALUE:
            isos.setdefault(cls[src][2], []).append(src)
    unrec = [src for src in SOURCES if cls[src][0] == CCY_UNRECOGNIZED]
    summary = "、".join(
        f"{src}:{cls[src][1]!r}→{cls[src][2]}" if cls[src][0] == CCY_VALUE
        else f"{src}:{_CCY_CLASS_TEXT[cls[src][0]]}" + (f"（{cls[src][1]!r}）" if cls[src][1] is not None else "")
        for src in SOURCES)
    common = dict(raw=raw, fetched_at=fetched, observed_at=observed, failed_sources=failed)
    if len(isos) >= 2 or (isos and unrec):
        return _cell(status=STATUS_INCONSISTENT, reason=f"各來源幣別不一致（{summary}）", **common)
    if len(isos) == 1:
        (iso, agree), = isos.items()
        if failed and policy == "fail":
            return _cell(status=STATUS_FAILED,
                         reason=f"部分來源取數失敗，無法確認各來源幣別一致（{summary}）", **common)
        if failed:   # 客戶 2026-10-14 裁示：其餘成功來源一致即可顯示，失敗照樣標示（失敗來源不進 sources）
            return _cell(iso, STATUS_OK, sources=_ordered(agree),
                         reason=f"部分來源取數失敗，以其餘一致的來源為準（{_failure_summary(results, failed)}）",
                         **common)
        return _cell(iso, STATUS_OK, sources=_ordered(agree), **common)
    if failed:
        return _cell(status=STATUS_FAILED, reason=f"幣別來源取數失敗（{summary}）", **common)
    if unrec:
        return _cell(reason=f"各來源幣別字樣無法辨識（{summary}）", **common)
    # ~~"各來源未提供幣別／未收錄（…）"~~ → 2026-10-14 #967 修正輪（有意識的更正，不是漏刪；決策者：AI 總管；依據：稽核 G／H）：「未收錄」會誤導（TDCC 是代碼無法對照、MoneyDJ 可能是頁面不符），
    # 標頭改中性措辭，細項照舊逐來源寫
    return _cell(reason=f"各來源未取得幣別（{summary}）", **common)


# ───────────────────────── 組表 ─────────────────────────

def _row_fetched_at(cells: dict, results: dict) -> Optional[str]:
    """被採用來源中最舊的實際取得時間（MoneyDJ／FundClear）。只有 TDCC 被採用、或沒有任何來源被採用 → None。
    被採用的 MoneyDJ／FundClear 有一個取不到合格時間 → None（最舊的那一個不可考，不挑別的冒充）。"""
    adopted = {src for cell in cells.values() if cell["status"] == STATUS_OK for src in cell["sources"]}
    timed = [src for src in ("MoneyDJ", "FundClear") if src in adopted]
    if not timed:
        return None
    pairs = []
    for src in timed:
        text = results[src].get("fetched_at")
        parsed = _parse_aware(text)
        if parsed is None:
            return None
        pairs.append((parsed, text))
    return min(pairs, key=lambda p: p[0])[1]


def _key_results_list(key_results) -> list:
    if isinstance(key_results, dict):
        if "results" not in key_results:
            raise TypeError("key_results 是 dict 時須為 fund_keys.resolve_full_keys 的回傳（帶 results 鍵）")
        key_results = key_results["results"]
    if not isinstance(key_results, (list, tuple)):
        raise TypeError(f"key_results 須為 resolve_full_keys 的回傳或其 results 串列（收到 {type(key_results).__name__}）")
    return list(key_results)


def _check_fetchers(fetchers) -> dict:
    if fetchers is None:
        return dict(zip(SOURCES, DECLARED_CACHED_FUNCTIONS))
    if not isinstance(fetchers, dict) or set(fetchers) != set(SOURCES):
        raise ValueError(f"fetchers 須為恰含 {SOURCES} 三個鍵的 dict（收到 {fetchers!r}）")
    for name, fn in fetchers.items():
        if not callable(fn):
            raise ValueError(f"fetchers[{name!r}] 須為可呼叫物（{fn!r}）")
    return dict(fetchers)


def _row(code: str, cells: dict, fetched_at) -> dict:
    row = {"fund_code": code}
    for f in CELL_FIELDS:
        cell = cells[f]
        row[f] = cell["value"] if cell["status"] == STATUS_OK else None
    row["fetched_at"] = fetched_at
    return {f: row[f] for f in FUND_PROFILE_FIELDS}


def build_profiles(key_results, *, fetchers=None, now=None) -> dict:
    """`fund_keys.resolve_full_keys` 的結果 → `fund_profile` 列與逐欄出處。

    - `key_results`：`resolve_full_keys(...)` 的回傳（帶 `results`），或其 `results` 串列。每一筆的 `input` 當
      `fund_code`（須為字串，否則 `TypeError`）；同一個代碼重複出現只處理第一筆（保持原順序）。
      `ok` 為真者以 `full_key` 呼叫三支 L1；`ok` 為假者不取數，各欄 ⬜「代碼無法對照：<原因>」。
    - `fetchers`：測試注入 `{"MoneyDJ": fn, "TDCC": fn, "FundClear": fn}`（恰三鍵）；None ＝ `DECLARED_CACHED_FUNCTIONS`。
    - `now`：帶時區的 datetime，只用來取「台灣今天」（成立日期不得晚於它）；None ＝ 當下（`taiwan_today`）。

    回傳::

        {"rows": [fund_profile 列（欄名照 FUND_PROFILE_FIELDS；非 ok 的格為 None）],
         "cells": {code: {欄: Cell}},          # 欄＝CELL_FIELDS
         "declared": {code: (ISO 或 None, "meta:<來源+來源>" 或 None)},   # 幣別 ok 時才有值
         "source_status": {code: {來源: {status, error, cooling, cooling_remaining_sec}}},  # 代碼無法對照 → {}
         "table_wide_failed": bool}            # 有取數的每一檔，三來源都 failed（沒有任何一檔取數 → False）

    Cell ＝ `{"value", "status", "sources", "failed_sources", "raw", "fetched_at", "observed_at", "reason"}`：
    `status` ∈ {ok, not_ready, fetch_failed, inconsistent}；`sources` ＝ 被採用的來源（依 `SOURCES` 順序）；
    `raw` ＝ 各來源原字面（不遮蔽）；`fetched_at` ＝ 各來源的實際取得時間（TDCC 恆 None，另放 `observed_at`）。
    """
    if PARTIAL_FAILURE_POLICY not in _PARTIAL_POLICIES:
        raise ValueError(f"PARTIAL_FAILURE_POLICY 須為 {_PARTIAL_POLICIES} 之一（{PARTIAL_FAILURE_POLICY!r}）")
    entries = _key_results_list(key_results)
    fns = _check_fetchers(fetchers)
    today = taiwan_today(now)
    out = {"rows": [], "cells": {}, "declared": {}, "source_status": {}, "table_wide_failed": False}
    fetched_any = False
    all_failed = True
    for entry in entries:
        if not isinstance(entry, dict):
            raise TypeError(f"key_results 的每一筆須為 dict（收到 {type(entry).__name__}）")
        code = entry.get("input")
        if not isinstance(code, str):
            raise TypeError(f"fund_code（key_results 的 input）須為字串（收到 {type(code).__name__}：{code!r}）")
        if code in out["cells"]:
            continue
        if entry.get("ok") is not True:
            reason = TEXT_KEY_FAILED.format(reason=entry.get("error"))
            cells = {f: _cell(reason=reason) for f in CELL_FIELDS}
            out["cells"][code] = cells
            out["declared"][code] = (None, None)
            out["source_status"][code] = {}
            out["rows"].append(_row(code, cells, None))
            continue
        full_key = entry.get("full_key")
        results = {src: _call(fns[src], full_key, _L1_STATUSES[src]) for src in SOURCES}
        fetched_any = True
        if any(results[src].get("status") != dp.STATUS_FAILED for src in SOURCES):
            all_failed = False
        mdj = results["MoneyDJ"]
        cells = {
            "fund_name": _fund_name_cell(mdj),
            "ccy": _ccy_cell(results, PARTIAL_FAILURE_POLICY),
            "inception_on": _inception_cell(mdj, today),
            "dividend_policy": _dividend_cell(mdj),
            "mgmt_fee_rate_pct": _cell(reason=TEXT_MGMT_FEE),
        }
        ccy = cells["ccy"]
        out["declared"][code] = ((ccy["value"], "meta:" + "+".join(ccy["sources"]))
                                 if ccy["status"] == STATUS_OK else (None, None))
        out["cells"][code] = cells
        out["source_status"][code] = {src: _status_entry(results[src]) for src in SOURCES}
        out["rows"].append(_row(code, cells, _row_fetched_at(cells, results)))
    out["table_wide_failed"] = fetched_any and all_failed
    return out


# ───────────────────────── 只取 MoneyDJ 的建構函式（F3 Q4＝O2；離線候選）─────────────────────────
#: `build_moneydj_profiles` 實際請求的來源（封閉、單一）。TDCC／FundClear **不請求、不偽造、不填狀態**。
MONEYDJ_ONLY_SOURCES: tuple[str, ...] = ("MoneyDJ",)

#: O2 契約（`docs/evidence/gate_d_path_b_contract_package_2026_11_18.md` O2 列；`…min_contract_scope_2026_11_19.md` A6）：
#: MoneyDJ 值僅三格——基金名稱／配息方式／成立日期（`fund_name`／`dividend_policy`／`inception_on`）。
#: 不產出 `ccy`／`declared`；第五格 `mgmt_fee_rate_pct` 不是 MoneyDJ 欄位，恆缺值。
MONEYDJ_CELL_FIELDS: tuple[str, ...] = ("fund_name", "dividend_policy", "inception_on")

#: `ccy` 格在本建構函式恆為缺值（`value=None`、`not_ready`），以此具名文字說明原因（不是 ⬜ 資料未備的一般缺值，也不是取數失敗）。
TEXT_MONEYDJ_ONLY_NO_CCY = "此建構函式不產出幣別（O2：只取 MoneyDJ，未請求其他來源）"


def _check_moneydj_fetcher(fetcher):
    if fetcher is None:
        return dp.fetch_moneydj_basic_fields
    if not callable(fetcher):
        raise ValueError(f"fetcher 須為可呼叫物（收到 {fetcher!r}；本函式只取 MoneyDJ，不收 fetchers 字典）")
    return fetcher


def build_moneydj_profiles(key_results, *, fetcher=None, now=None) -> dict:
    """`build_profiles` 的「只取 MoneyDJ」版本（F3 Q4＝O2；客戶 2026-12-04 核准的是**契約範圍**，不是資料權利）。

    只呼叫 MoneyDJ L1 一次／檔（`fetcher(full_key)`；預設 `declared_profile.fetch_moneydj_basic_fields`），**不呼叫、不偽造、
    不填入** TDCC／FundClear 的狀態：`source_status[代碼]` 只有 `"MoneyDJ"` 一個鍵，回傳另帶 `requested_sources == ("MoneyDJ",)`
    明示其餘來源「未請求」。重用本檔既有的 `_fund_name_cell`／`_inception_cell`／`_dividend_cell`／`_bound`，
    三格（名稱、配息方式、成立日期）與 `fetched_at`、`⬜／⛔` 語意、`mgmt_fee_rate_pct` 恆缺值皆與 `build_profiles` 的 MoneyDJ 部分逐位相同。

    **不產出 `ccy`／`declared`**（O2 契約）：回傳**沒有** `declared` 鍵；為了維持 `fund_profile` 列的欄位結構，
    `cells[代碼]["ccy"]` 恆為缺值格（`value=None`、`status=not_ready`、`reason=TEXT_MONEYDJ_ONLY_NO_CCY`），列的 `ccy` 因此為 None。
    ok 的格 `reason` 為 None。

    ⛔ 不放行任何資料權利：MoneyDJ 來源的權利／TLS／NAS 安全仍屬 G／BL-0551；本函式無 caller、不接畫面、不取數。
    """
    entries = _key_results_list(key_results)
    fn = _check_moneydj_fetcher(fetcher)
    today = taiwan_today(now)
    out = {"rows": [], "cells": {}, "source_status": {}, "table_wide_failed": False,
           "requested_sources": MONEYDJ_ONLY_SOURCES}
    fetched_any = False
    all_failed = True
    for entry in entries:
        if not isinstance(entry, dict):
            raise TypeError(f"key_results 的每一筆須為 dict（收到 {type(entry).__name__}）")
        code = entry.get("input")
        if not isinstance(code, str):
            raise TypeError(f"fund_code（key_results 的 input）須為字串（收到 {type(code).__name__}：{code!r}）")
        if code in out["cells"]:
            continue
        if entry.get("ok") is not True:
            reason = TEXT_KEY_FAILED.format(reason=entry.get("error"))
            cells = {f: _cell(reason=reason) for f in CELL_FIELDS}
            out["cells"][code] = cells
            out["source_status"][code] = {}
            out["rows"].append(_row(code, cells, None))
            continue
        mdj = _call(fn, entry.get("full_key"), _L1_STATUSES["MoneyDJ"])
        fetched_any = True
        if mdj.get("status") != dp.STATUS_FAILED:
            all_failed = False
        cells = {
            "fund_name": _fund_name_cell(mdj),
            "ccy": _cell(reason=TEXT_MONEYDJ_ONLY_NO_CCY),
            "inception_on": _inception_cell(mdj, today),
            "dividend_policy": _dividend_cell(mdj),
            "mgmt_fee_rate_pct": _cell(reason=TEXT_MGMT_FEE),
        }
        out["cells"][code] = cells
        out["source_status"][code] = {"MoneyDJ": _status_entry(mdj)}
        out["rows"].append(_row(code, cells, _row_fetched_at(cells, {"MoneyDJ": mdj})))
    out["table_wide_failed"] = fetched_any and all_failed
    return out

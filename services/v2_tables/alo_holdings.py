# -*- coding: utf-8 -*-
"""資產配置（alo）讀表的 L2：保單分頁＋兩張補充分頁 → `44` 4.1 `holding`、4.4 `policy` 的列。

ui_v2 只經由 `ui_v2/<頁>/source.py` 碰到本檔（`49` §3.3 方案 A；**本輪不接任何 UI**）。
本檔只呼叫 L1 `repositories/policy_supplement_repository.py`，不碰 gspread、不讀 secrets。
**本輪只讀，不寫試算表**（C4）；類別 `bucket` 唯讀（C1、D3），本檔沒有任何寫入路徑。

規則出處（客戶 2026-09-27 及之前的裁示；規格見 scratchpad `alo_sheet_tabs_spec.md` 定稿版）：
- T6：三個來源（保單分頁、`_持倉補充`、`_保單資料`）都讀 `POLICY_SHEET_ID` 那一本；沒設就 fail loud（L1）。
  （⚠️ 2026-10-26 更正：這只描述 `load_alo_tables`，現僅 `refetch_nav`［BL-0460］使用；hld／alo 走 `load_alo_tables_active`。）
- `_持倉補充` 鍵（保單編號, 基金代號）；比對前兩邊只去前後空白，不改大小寫、不補前導 0。
- R1＝B：`最後核對日` 只收 `YYYY-MM-DD`，換成當日 12:00 台灣時間 ＝ `YYYY-MM-DDT04:00:00Z`，
  填 `holding.last_synced_at`。時刻為推定值（`ACCEPTANCE.md` 第八節 8.1 登記）。不得以讀取時間冒充。
  其他格式（含帶時間、帶時區、沒有時區）一律拒收；U6 在 R1 下只保留紀錄，沒有套用對象。
- U7：`_持倉補充` 同鍵兩列以上 → 整組不採用；`_保單資料` 同保單編號兩列以上 → 整組不採用；
  孤兒列略過並列出；保單分頁有、補充分頁沒有 → 該持倉（或該保單列）不寫入並列出。
- DIRECT（出處逐項分開，`ACCEPTANCE.md` 8.2 同此）：
  - **U9 客戶裁示**（交接本 `docs/handover_2026_09_26_latest.md` :129-134）：DIRECT 列照讀；
    「這三欄」不寫入；逐筆警示，字樣逐字為 `DIRECT_WARNING`。
    「這三欄」＝ `policy` 的 `issuer`、`ccy`、`opened_on` 是**規格組讀法**，`49` 6.1 Q4 U9；
    **不是** `_持倉補充` 的持有起始日、最後核對日、類別 —— 那三欄照常讀；
    `_持倉補充` 裡 DIRECT 鍵的列格式不符時照規格列入 `bad_rows`，不因 DIRECT 而豁免。
    `44` HLD-5「直接持有」與 ALO 的 DIRECT 列不是同一件事、不可混用 —— 這句出自同處 U9 裁示紀錄（:133）。
  - **R2 總管裁定**（交接本 :42）：「DIRECT 列」兩種都算（`_保單資料` 的 DIRECT 列＋保單分頁 `policy_id`
    為 DIRECT 的持倉列）；DIRECT 不進 ALO-2 的分子與分母。
    `44` 4.4「DIRECT 固定存在」那條表判準暫停驗收 —— **總管依 R2 推導**（規格 6.2 R2 的建議方案 (1)），
    交接本 :42 沒有逐字這樣寫。
    本檔因此不產生 `policy` 的 DIRECT 列，也不產生任何「直接持有」字樣。
  - **總管暫定**（2026-09-27 第 2 輪；**不是客戶裁示**）：DIRECT 持倉**不產生 `holding` 列**。
    客戶只裁了「不計入配置」；不產生 `holding` 列的連帶後果是 hld 頁看不到 DIRECT 持倉 ——
    這件事掛在已登記的未定題「hld 頁遇到 DIRECT 持倉怎麼顯示」（交接本 :94）之下，待 hld 接真資料時送客戶裁示。
    ~~暫定理由：`policy` 的 DIRECT 列不產生，若產生 `holding` 列，它的 `policy_id` 會懸空參照。~~
    → **2026-09-28 第 14 輪更正（有意識的更正，不是漏刪；決策者：AI 總管，稽核 A 指出）：
    懸空參照不是 DIRECT 獨有的** —— 實測非 DIRECT 的持倉在 `_保單資料` 缺該保單列時，
    `holding` 照樣產生、`policy` 為空、同樣懸空（`missing_profile` 記下來，不擋）。
    **現行暫定理由**：`44` HLD-5 的空狀態規則是「`policy_id` 為 `DIRECT` → 保單欄位顯示『直接持有』」
    （`ui_v2/hld/logic.py::TEXT_DIRECT_HOLD`）。DIRECT 的 `holding` 列一旦產生，HLD-5 就會把它
    顯示成「直接持有」—— 那正是上一項「**另一件事、不可混用**」禁止的混用，也是本檔自訂的界線。
    一般保單缺 `_保單資料` 列時不會觸發這條顯示規則，所以這個理由分得出 DIRECT 與一般保單。
    完整記載見 `ACCEPTANCE.md` 8.3。
  - 大小寫敏感：只有去掉前後空白後恰為 `DIRECT` 才算；`direct`、`Direct` 當一般保單編號（與全系統一致）。
- U10：`淨投資金額` 空白＝沒填 → 該筆持倉不寫入，不補 0。L1 逐分頁讀，空白交回 None、填 `0` 交回 0、
  解析不了（例 `NT$1,000`）交回 None 並列入 `invest_twd_parse_errors`；本層依該清單把原因寫成
  「淨投資金額無法解析：<原文>」，不寫成空白（第 2 輪裁定 5）。填 `0` → 不寫入（規格 3.1：不把 0 當成本）。
- U11：基金代號、保單編號必須是字串才比對；既有讀取若把純數字代號轉成數字（前導 0 已消失），
  該筆不寫入並寫明原因，不猜原本的字串。
- U4：`fee_rate_pct` 本輪恆為空（畫面顯示 ⬜）。
- Q4 (a)：`units_shares` 取 `持有單位數`；`cost_orig_ccy` ＝ `持有單位數` × `平均買入單位成本`；任一為 0 或空白 → 沒填。
- Q8：`bucket` 取 `_持倉補充` 的 `類別`，不取保單分頁的 `級別`。空白 → 空值（未分類）。
- T2（總管自決）：`holding_id` ＝ `<保單編號>|<基金代號>|<n>`，n 為同一組鍵在保單分頁讀取順序中的第幾列（從 1 起）。
  同鍵分多列時各自一列（`44` 4.1：顯示時才加總）；組法寫死、同一份來源重跑得同一組 ID。
  第 2 輪（紅隊實測 `(A|B, C)` 與 `(A, B|C)` 撞號）：鍵含 `|` 的列一律不寫入並寫明原因；
  輸出前再檢查 `holding_id` 唯一，撞號就 raise `HoldingIdCollision`（fail loud，不靜默）。
- 位置標示：略過的列、DIRECT 列、格式不符的列一律以「分頁名＋試算表列號」（`tab`、`row`）標示。
"""

from __future__ import annotations

import math
import logging
from datetime import date, datetime, timezone
from typing import Callable

from repositories import personal_drive_repository as personal_drive
from repositories import personal_policy_reader as personal_repo
from repositories import policy_supplement_repository as repo
from services.v2_tables import contract, personal_session
from services.v2_tables.masking import make_masker, mask_message

PolicySupplementError = repo.PolicySupplementError

_LOG = logging.getLogger(__name__)

DIRECT = contract.DIRECT_POLICY_ID
# U9：客戶逐字給出的警示字樣。
DIRECT_WARNING = "DIRECT 列暫不支援，該筆不計入配置"
# U9「這三欄」不寫入；所指為 `44` 4.4 沒有給 DIRECT 值的三欄 —— 規格組讀法（`49` 6.1 Q4 U9）。
DIRECT_UNWRITTEN_COLUMNS = ("issuer", "ccy", "opened_on")

# R1＝B：當日 12:00 台灣時間（UTC+8）。
CHECK_DATE_LOCAL_HOUR = 12
from shared.tw_time import TAIPEI_TZ as TAIPEI, taipei_today  # noqa: E402  (台北 UTC+8 SSOT)

TAB_SUPPLEMENT = repo.TAB_HOLDING_SUPPLEMENT
TAB_PROFILE = repo.TAB_POLICY_PROFILE
POLICY_TAB = repo.POLICY_TAB_SOURCE
ID_SEPARATOR = "|"


class HoldingIdCollision(ValueError):
    """`holding_id` 撞號（T2 組法失效）。一律往上拋，不靜默去重。"""


def _holding_id(pid: str, code: str, n: int) -> str:
    return f"{pid}{ID_SEPARATOR}{code}{ID_SEPARATOR}{n}"


def masker(secret_values) -> Callable[[str], str]:
    """保留既有 L2 公開介面；共同的遮蔽 callback 邏輯集中在 masking。"""
    return make_masker(secret_values, render=lambda message, values: mask_message(message, values))


# BL-0081：最後核對日的合理範圍。晚於「台北今天」＝未來日（新鮮度會被灌水成比今天還新）；早於 1900-01-01＝不可能的舊日。
MIN_CHECK_DATE = date(1900, 1, 1)


def check_date_problem(text, today: "date | None" = None):
    """最後核對日不合格的原因（`str`），合格回 None。格式（只收 `YYYY-MM-DD`、真實存在）＋範圍（BL-0081）。

    字樣沿用既有「最後核對日：…」略過原因體例（`policy_supplement_repository` 的格式錯誤同一寫法）；不新增畫面字樣。
    `today`：台北今天（預設 `shared.tw_time.taipei_today()`；測試可注入）。**當天**算合格（只拒絕未來日）。
    """
    if not isinstance(text, str) or not repo.is_iso_date(text):
        return f"只收 YYYY-MM-DD 日期（{text!r}）"
    day = date.fromisoformat(text)
    if day < MIN_CHECK_DATE:
        return f"早於 {MIN_CHECK_DATE.isoformat()}（{text}）"
    if day > (taipei_today() if today is None else today):
        return f"晚於今天（{text}），未來日不當作核對日"
    return None


def last_synced_at_from_check_date(text, today: "date | None" = None) -> str:
    """R1＝B：`YYYY-MM-DD` → 當日 12:00 台灣時間的世界協調時間字串 `YYYY-MM-DDT04:00:00Z`。

    只收整格恰好 `YYYY-MM-DD` 且真實存在的日期；其他一律 ValueError，不猜、不截掉時間、不補零。
    BL-0081：另拒收未來日（晚於台北今天）與早於 1900-01-01，同樣 ValueError（Fail Loud）；
    本函式是純轉換，**呼叫端（`build_alo_tables`）先用 `check_date_problem` 判斷並把該列列入略過原因**，不讓整批崩潰。
    """
    problem = check_date_problem(text, today)
    if problem is not None:
        raise ValueError(f"最後核對日{problem}")
    day = date.fromisoformat(text)
    local = datetime(day.year, day.month, day.day, CHECK_DATE_LOCAL_HOUR, 0, 0, tzinfo=TAIPEI)
    return local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _key_text(value):
    """鍵欄：必須是非空字串；只去前後空白。不是字串 → None（U11：不猜原本的字串）。"""
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _positive_number(value):
    """> 0 的有限數值 → float；0、空白、None、非數值 → None（Q4 (a)：0 或空白＝沒填）。"""
    if not _is_number(value):
        return None
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def _holding_reasons(row: dict, parse_error=None):
    """保單分頁一列 → (部分欄位, 不寫入的原因清單)。鍵以外的欄。
    `parse_error`：L1 `invest_twd_parse_errors` 裡對到這一列（分頁名＋列號）的那一筆。"""
    reasons = []
    fund_name = row.get("fund_name")
    fund_name = fund_name.strip() if isinstance(fund_name, str) else None
    if not fund_name:
        reasons.append("基金名稱空白")
    ccy = row.get("currency")
    ccy = ccy.strip() if isinstance(ccy, str) else None
    if not ccy:
        reasons.append("幣別空白")
    units = _positive_number(row.get("units"))
    if units is None:
        reasons.append("持有單位數空白或為 0（沒填）")
    avg_nav = _positive_number(row.get("avg_nav"))
    if avg_nav is None:
        reasons.append("平均買入單位成本空白或為 0（沒填）")
    invest = row.get("invest_twd")
    cost_twd = None
    both_note = "；此分頁同時有「淨投資金額」與「invest_twd」兩欄，讀的是 invest_twd 欄"
    if parse_error is not None:
        # 第 6 輪 B 組 5：兩欄並存時，解析失敗的原因也寫明讀的是哪一欄
        reasons.append(f"淨投資金額無法解析：{parse_error.get('raw', '')}"
                       + (f"（{both_note[1:]}）" if row.get("_invest_both") else ""))
    elif invest is None or invest == "":
        if row.get("_invest_both"):
            # 第 5 輪 A 組 6：同一分頁同時有「淨投資金額」與「invest_twd」，讀的是英文欄（與既有函式同）
            reasons.append(f"淨投資金額空白（沒填{both_note}）")
        else:
            reasons.append("淨投資金額空白（沒填）")   # U10：不補 0
    elif _is_number(invest) and invest == 0:
        reasons.append("淨投資金額為 0（不當成本）")   # 規格 3.1
    elif isinstance(invest, int) and not isinstance(invest, bool) and invest > 0:
        cost_twd = int(invest)
    else:
        reasons.append(f"淨投資金額不是正整數（{invest!r}）")
    fields = {"fund_name": fund_name, "ccy": ccy, "units_shares": units,
              "cost_orig_ccy": (units * avg_nav) if (units and avg_nav) else None,
              "cost_twd": cost_twd}
    return fields, reasons


UNJUDGED_REASON_PREFIX = "可能屬於讀取失敗的分頁"
UNREAD_REASON_PREFIX = "可能屬於本次未讀的分頁"      # 第 13 輪 5（B 建議 4）：冷卻中、短路或預算而未讀
UNJUDGED_REASON_SUFFIX = "本次不判定孤兒"
SKIPPED_OWNER_REASON = "對應持倉已被略過（保單分頁該列的鍵不能用，見 skipped_holdings）"


def _is_ascii_digits(text: str) -> bool:
    return text != "" and all("0" <= ch <= "9" for ch in text)


def _value_forms(value) -> set:
    """保單分頁上被略過那一列的鍵值 → 正規化形式（第 4 輪 B-B：先正規化成 set，查找 O(1)）。

    文字 → `("s", 去前後空白)`；非負整數（被 gspread 轉成數字的純數字代號）→ `("d", 純 ASCII 數字、無前導 0)`；
    其餘 → `("s", str(值))`。
    """
    if value is None:
        return set()
    if isinstance(value, str):
        return {("s", value.strip())}
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return {("d", str(value))}
    return {("s", str(value))}


def _text_forms(text: str) -> set:
    """補充分頁的鍵（文字）→ 正規化形式。**只有 ASCII 數字**才另加 `("d", 去前導 0)`；
    全形數字不算（第 4 輪 B-F）。"""
    forms = {("s", text)}
    if _is_ascii_digits(text):
        forms.add(("d", text.lstrip("0") or "0"))
    return forms


def _hint_matches(text: str, value) -> bool:
    """補充分頁的鍵是不是「保單分頁上被略過那一列」的鍵。**只用來選原因字樣，不拿來比對寫入**（測試用的單點版）。"""
    return bool(_text_forms(text) & _value_forms(value))


def _direct_warning(source: str, **where) -> dict:
    return {"code": "direct_unsupported", "message": DIRECT_WARNING, "source": source, **where}


def _group(records, key_fn, tab):
    groups: dict = {}
    for rec in records:
        groups.setdefault(key_fn(rec), []).append(rec)
    unique = {k: v[0] for k, v in groups.items() if len(v) == 1}
    duplicates = [{"tab": tab, "key": k, "rows": [r["_row"] for r in v]}
                  for k, v in groups.items() if len(v) > 1]
    return unique, duplicates


def build_alo_tables(policy_rows, tabs: dict, *, skipped_tabs=(), invest_twd_parse_errors=(), today=None) -> dict:
    """純函式：三個來源 → `44` `holding`／`policy` 的列，外加每一種不寫入的原因。

    `policy_rows`：保單分頁的列（`ALL_COLS_V2` 欄名，L1 `load_policy_holding_rows()["rows"]`）。
    `tabs`：L1 `load_supplement_tabs()` 的回傳。
    回傳：
    - `holding`、`policy`：通過 `contract.*_row_problems` 的列（`44` 形狀）；
    - `direct`、`warnings`：U9 的 DIRECT 列與逐筆警示（字樣 `DIRECT_WARNING`）；
    - `skipped_holdings`：保單分頁上沒寫進 `holding` 的列與原因；
    - `missing_supplement`／`duplicate_supplement`／`orphan_supplement`；
    - `missing_profile`／`duplicate_profile`／`orphan_profile`；
    - `supplement_unjudged`／`profile_unjudged`：有保單分頁讀取失敗時，本來會報成孤兒的列改列在這裡，
      原因「可能屬於讀取失敗的分頁（<分頁名>），本次不判定孤兒」（第 6 輪 B 組 2）；
      第 13 輪 5（B 建議 4）：「讀取失敗」與「本次未讀」分開寫 —— 略過清單項 `unread` 為真（冷卻中、短路或預算而
      未讀）的分頁改列在「可能屬於本次未讀的分頁（<分頁名>）」；兩者都有時以「；」相接，最後寫「本次不判定孤兒」。
      沒有 `unread` 欄的項一律當「讀取失敗」（與舊輸入相容）。
      ⚠️ 已知限制（第 7 輪 4）：L1 的分頁清單快取 60 秒，這段時間內新增或刪除的保單分頁可能還讀不到／
      還在讀，孤兒判定可能過早（~~任一分頁讀失敗時 L1 會作廢分頁清單快取~~ 第 12 輪 2 起只有非 HTTP 錯誤或
      4xx〔不含 429〕的讀取失敗才作廢；單純新增分頁不會觸發）；
    - `supplement_of_skipped`／`profile_of_skipped`：保單分頁上**有**這組鍵、只是那一列因鍵不能用
      （不是文字、含 `|`）被略過 —— 不報成孤兒，原因寫 `SKIPPED_OWNER_REASON`（第 3 輪裁定 10）；
    - `bad_rows`、`blank_rows`、`tab_missing`（依分頁）；`skipped_tabs`、`invest_twd_parse_errors` 原樣轉交。
    """
    supp = tabs[TAB_SUPPLEMENT]
    prof = tabs[TAB_PROFILE]
    direct, warnings = [], []

    # ── `_保單資料` ──
    profile_records, profile_bad = [], []
    for rec in prof["records"]:
        if rec["policy_id"].strip() == DIRECT:
            entry = {"source": TAB_PROFILE, "tab": TAB_PROFILE, "row": rec["_row"], "policy_id": DIRECT,
                     "policy_name": rec["policy_name"], "premium_paid_twd": rec["premium_paid_twd"],
                     "status": rec["status"]}
            direct.append(entry)
            warnings.append(_direct_warning(TAB_PROFILE, tab=TAB_PROFILE, row=rec["_row"], policy_id=DIRECT))
        else:
            profile_records.append(rec)
    for bad in prof["bad_rows"]:
        if bad["cells"] and bad["cells"][0].strip() == DIRECT:
            # U9：照讀（不因三欄沒填就當格式不符），但不取任何欄值，只列出並警示。
            direct.append({"source": TAB_PROFILE, "tab": TAB_PROFILE, "row": bad["row"], "policy_id": DIRECT})
            warnings.append(_direct_warning(TAB_PROFILE, tab=TAB_PROFILE, row=bad["row"], policy_id=DIRECT))
        else:
            profile_bad.append(bad)
    profiles, duplicate_profile = _group(profile_records, lambda r: r["policy_id"].strip(), TAB_PROFILE)

    # ── `_持倉補充` ──
    supp_records = []
    for rec in supp["records"]:
        if rec["policy_id"].strip() == DIRECT:
            # U9「這三欄」不寫入；規格組讀法（`49` 6.1 Q4 U9）指 `policy` 的三欄，不是本分頁的三欄：
            # DIRECT 持倉的持有起始日、最後核對日、類別照常讀、照常換算；只是不產生 `holding` 列。
            # BL-0081：最後核對日超出範圍（未來日／早於 1900）→ `last_synced_at` 留 None 並附原因，不當成有效時間。
            _dprob = check_date_problem(rec["last_checked_on"], today)
            if _dprob:
                # 這一筆 DIRECT 列本來就不寫入、畫面不讀它的 `last_synced_at`（hld 只數保單分頁那種）；原因至少進 log，不靜默。
                # 只記位置（分頁、列號）與原因類別，不記基金代號、保單編號。
                _LOG.warning("DIRECT 補充列最後核對日不合格，last_synced_at 留空：分頁=%s 列=%s 原因=%s",
                             TAB_SUPPLEMENT, rec["_row"], _dprob)
            direct.append({"source": TAB_SUPPLEMENT, "tab": TAB_SUPPLEMENT, "row": rec["_row"], "policy_id": DIRECT,
                           "fund_code": rec["fund_code"].strip(), "opened_on": rec["opened_on"],
                           "last_synced_at": (None if _dprob else last_synced_at_from_check_date(rec["last_checked_on"], today)),
                           "bucket": rec["bucket"] if rec["bucket"] else None,
                           **({"check_date_problem": f"最後核對日：{_dprob}"} if _dprob else {})})
            warnings.append(_direct_warning(TAB_SUPPLEMENT, tab=TAB_SUPPLEMENT, row=rec["_row"], policy_id=DIRECT,
                                            fund_code=rec["fund_code"].strip()))
        else:
            supp_records.append(rec)
    # 格式不符的列（含 DIRECT 鍵的列）照規格：不收，列入 bad_rows。
    supp_bad = list(supp["bad_rows"])
    supplements, duplicate_supplement = _group(
        supp_records, lambda r: (r["policy_id"].strip(), r["fund_code"].strip()), TAB_SUPPLEMENT)
    duplicate_keys = {d["key"] for d in duplicate_supplement}

    # ── 保單分頁的持倉列 ──
    holdings, skipped, missing_supplement = [], [], []
    used_keys, policy_ids = set(), set()
    occurrence: dict = {}
    parse_errors = {(e.get("tab"), e.get("row")): e for e in invest_twd_parse_errors}
    policy_blank_rows = 0
    hint_pairs: set = set()          # 第 3 輪裁定 10：鍵不能用、被略過的保單分頁列（第 4 輪 B-B：正規化成 set）
    hint_pids: set = set()

    def remember_skipped_key(raw_p, raw_c):
        p_forms, c_forms = _value_forms(raw_p), _value_forms(raw_c)
        hint_pids.update(p_forms)
        hint_pairs.update((fp, fc) for fp in p_forms for fc in c_forms)

    for row in policy_rows:
        where = {"tab": row.get("_tab"), "row": row.get("_row")}
        raw_pid, raw_code = row.get("policy_id"), row.get("fund_code")
        if row.get("_blank"):
            # 第 3 輪裁定 6：**每一欄**原始值都空白（L1 判斷）才算空白列；
            # 有值但沒有鍵的列落到下面「保單編號或基金代號空白」那一條，列入略過並寫明原因。
            policy_blank_rows += 1
            continue
        pid, code = _key_text(raw_pid), _key_text(raw_code)
        if pid == DIRECT:
            direct.append({"source": POLICY_TAB, **where, "policy_id": DIRECT,
                           "fund_code": code, "fund_name": row.get("fund_name")})
            warnings.append(_direct_warning(POLICY_TAB, **where, policy_id=DIRECT, fund_code=code))
            if code is not None:
                used_keys.add((DIRECT, code))
            continue
        if pid is None or code is None:
            if isinstance(raw_pid, str) and isinstance(raw_code, str):
                reason = "保單編號或基金代號空白"
            else:
                # U11：純數字代號可能已被讀成數字、前導 0 消失；不拿 str(數字) 去猜原本的字串。
                reason = "保單編號或基金代號不是文字（可能被試算表轉成數字、前導 0 已遺失），不比對"
            skipped.append({**where, "policy_id": raw_pid, "fund_code": raw_code, "reasons": [reason]})
            remember_skipped_key(raw_pid, raw_code)
            if pid is not None:
                policy_ids.add(pid)    # 第 4 輪 A-1：保單編號可用、只有基金代號不可用時，保單列照常產生
            continue
        if ID_SEPARATOR in pid or ID_SEPARATOR in code:
            skipped.append({**where, "policy_id": pid, "fund_code": code,
                            "reasons": [f"保單編號或基金代號含「{ID_SEPARATOR}」，會與持倉識別碼的分隔字元混淆，不寫入"]})
            remember_skipped_key(pid, code)
            # 第 5 輪總管改判：policy 列能不能產生只看 pid 是不是可用文字；`|` 只影響 holding_id。
            policy_ids.add(pid)
            continue
        key = (pid, code)
        policy_ids.add(pid)
        used_keys.add(key)
        occurrence[key] = occurrence.get(key, 0) + 1
        holding_id = _holding_id(pid, code, occurrence[key])
        if key in duplicate_keys:
            skipped.append({**where, "policy_id": pid, "fund_code": code,
                            "reasons": ["_持倉補充 同一組鍵有兩列以上，整組不採用"]})
            continue
        extra = supplements.get(key)
        if extra is None:
            missing_supplement.append({"policy_id": pid, "fund_code": code})
            skipped.append({**where, "policy_id": pid, "fund_code": code, "reasons": ["缺持倉補充"]})
            continue
        fields, reasons = _holding_reasons(row, parse_errors.get((where["tab"], where["row"])))
        if reasons:
            skipped.append({**where, "policy_id": pid, "fund_code": code, "reasons": reasons})
            continue
        _cprob = check_date_problem(extra["last_checked_on"], today)
        if _cprob:
            # BL-0081：最後核對日超出範圍 → 該列不寫入，原因進略過清單（沿用既有略過原因體例，不新增畫面字樣）。
            skipped.append({**where, "policy_id": pid, "fund_code": code, "reasons": [f"最後核對日：{_cprob}"]})
            continue
        out = {
            "holding_id": holding_id,
            "policy_id": pid,
            "fund_code": code,
            "fund_name": fields["fund_name"],
            "ccy": fields["ccy"],
            "units_shares": fields["units_shares"],
            "cost_orig_ccy": fields["cost_orig_ccy"],
            "cost_twd": fields["cost_twd"],
            "opened_on": extra["opened_on"],
            "bucket": extra["bucket"] if extra["bucket"] else None,   # 空白＝未分類（空值）
            "last_synced_at": last_synced_at_from_check_date(extra["last_checked_on"], today),
        }
        problems = contract.holding_row_problems(out)
        if problems:
            skipped.append({**where, "policy_id": pid, "fund_code": code, "reasons": problems})
            continue
        holdings.append(out)
    seen_ids: dict = {}
    for item in holdings:
        seen_ids[item["holding_id"]] = seen_ids.get(item["holding_id"], 0) + 1
    collided = sorted(k for k, n in seen_ids.items() if n > 1)
    if collided:
        raise HoldingIdCollision(f"holding_id 撞號：{collided}")

    orphan_supplement, supplement_of_skipped, supplement_unjudged, profile_unjudged = [], [], [], []
    # 第 6 輪 B 組 2：有保單分頁讀取失敗時，孤兒判定不可信 —— 那張分頁上可能就有這組鍵。
    failed_tabs = [t.get("tab") for t in skipped_tabs if not t.get("unread")]
    unread_tabs = [t.get("tab") for t in skipped_tabs if t.get("unread")]
    parts = []
    if failed_tabs:
        parts.append(f"{UNJUDGED_REASON_PREFIX}（{'、'.join(str(t) for t in failed_tabs)}）")
    if unread_tabs:
        parts.append(f"{UNREAD_REASON_PREFIX}（{'、'.join(str(t) for t in unread_tabs)}）")
    unjudged_reason = f"{'；'.join(parts)}，{UNJUDGED_REASON_SUFFIX}" if parts else ""
    for k, rec in sorted(supplements.items(), key=lambda item: item[1]["_row"]):
        if k in used_keys:
            continue
        entry = {"tab": TAB_SUPPLEMENT, "row": rec["_row"], "key": k}
        if any((a, b) in hint_pairs for a in _text_forms(k[0]) for b in _text_forms(k[1])):
            supplement_of_skipped.append({**entry, "reason": SKIPPED_OWNER_REASON})
        elif unjudged_reason:
            supplement_unjudged.append({**entry, "reason": unjudged_reason})
        else:
            orphan_supplement.append(entry)

    # ── `policy` 表 ──
    policies, missing_profile, orphan_profile, profile_of_skipped = [], [], [], []
    duplicate_pids = {d["key"] for d in duplicate_profile}
    for pid, rec in sorted(profiles.items(), key=lambda item: item[1]["_row"]):
        if pid not in policy_ids:
            entry = {"tab": TAB_PROFILE, "row": rec["_row"], "key": pid}
            if _text_forms(pid) & hint_pids:
                profile_of_skipped.append({**entry, "reason": SKIPPED_OWNER_REASON})
            elif unjudged_reason:
                profile_unjudged.append({**entry, "reason": unjudged_reason})
            else:
                orphan_profile.append(entry)
            continue
        out = {"policy_id": pid, "policy_name": rec["policy_name"], "issuer": rec["issuer"],
               "ccy": rec["ccy"], "premium_paid_twd": rec["premium_paid_twd"],
               "fee_rate_pct": None,   # U4：本輪不放，畫面顯示 ⬜；不以 0 代替
               "opened_on": rec["opened_on"], "status": rec["status"]}
        problems = contract.policy_row_problems(out)
        if problems:
            profile_bad.append({"tab": TAB_PROFILE, "row": rec["_row"], "reason": "；".join(problems),
                                "cells": list(rec["_raw"])})
            continue
        policies.append(out)
    for pid in sorted(policy_ids):
        if pid not in profiles and pid not in duplicate_pids:
            missing_profile.append(pid)

    return {
        "holding": holdings,
        "policy": policies,
        "direct": direct,
        "warnings": warnings,
        "skipped_holdings": skipped,
        "missing_supplement": missing_supplement,
        "duplicate_supplement": duplicate_supplement,
        "orphan_supplement": orphan_supplement,
        "supplement_of_skipped": supplement_of_skipped,
        "supplement_unjudged": supplement_unjudged,
        "missing_profile": missing_profile,
        "duplicate_profile": duplicate_profile,
        "orphan_profile": orphan_profile,
        "profile_of_skipped": profile_of_skipped,
        "profile_unjudged": profile_unjudged,
        "bad_rows": {TAB_SUPPLEMENT: supp_bad, TAB_PROFILE: profile_bad},
        "blank_rows": {TAB_SUPPLEMENT: supp["blank_rows"], TAB_PROFILE: prof["blank_rows"],
                       POLICY_TAB: policy_blank_rows},
        "tab_missing": {TAB_SUPPLEMENT: supp["tab_missing"], TAB_PROFILE: prof["tab_missing"]},
        "skipped_tabs": list(skipped_tabs),
        "invest_twd_parse_errors": list(invest_twd_parse_errors),
    }


def load_alo_tables(secret_values) -> dict:
    """L3 → 這裡 → L1。讀三個來源後交給 `build_alo_tables`。

    L1 失敗（沒設 `POLICY_SHEET_ID`、標頭不符、上游讀取失敗）→ `PolicySupplementError` 往上拋，
    不吞、不退回別本、不回空表冒充成功。
    `HoldingIdCollision`（`build_alo_tables` 輸出前的唯一性檢查）同樣往上拋 —— **防禦性，正式路徑不可達**：
    同一組鍵以出現序號區分、鍵含 `|` 的列已先被略過，所以 T2 組法在正式路徑上不會撞號；
    這道檢查只為了萬一組法日後被改壞時 fail loud（第 3 輪裁定 8）。
    ⚠️ NBSP 與鍵內部空白的差異（比對只去前後空白）：已登記於交接本 `docs/handover_2026_09_26_latest.md`
    @ `ddc5625` :117（「鍵含 BOM、零寬字元、NBSP 的處理」），本輪不處理。
    """
    mask = masker(secret_values)
    tabs = repo.load_supplement_tabs(mask=mask)
    policy = repo.load_policy_holding_rows(mask=mask)
    out = build_alo_tables(policy["rows"], tabs, skipped_tabs=policy["skipped_tabs"],
                           invest_twd_parse_errors=policy["invest_twd_parse_errors"])
    # 第 14 輪 B-M1：L1 的讀取量診斷原樣轉交。**L2 不判斷、不擋、不改寫** ——
    # 它是給呈現端看的軟性提醒（分頁數、穩態每分鐘預估讀取數、以及「參考配額值未經一手查證」）。
    # 不放進 `build_alo_tables`：那一支是純函式、拿不到分頁數，診斷只有讀取端算得出來。
    out["read_estimate"] = policy["read_estimate"]
    return out


class ActiveSourceError(Exception):
    """`load_alo_tables_active` 專用：Active Sheet 路徑失敗，只帶九個 error code 之一（`shared/ui_v2_error_codes.py`），
    不含 token、不含上游原文。UI 以 `code` 比對，不比對例外字串（J-9）。"""

    def __init__(self, code: str, reason: str | None = None, tab: str | None = None):
        self.code = code
        # `SCHEMA_INVALID` 的細分原因（`personal_policy_reader.PersonalSchemaError.reason`）；仍是同一個 code，不新增 code。
        self.reason, self.tab = reason, tab
        super().__init__(code)


def load_alo_tables_active(state, secret_values) -> dict:
    """持倉體檢／資產配置讀表的**個人 Active Sheet** 路徑（批 3b-4）：讀使用者自己的 Google 帳號、已驗證的 Active Sheet，唯讀。

    與 `load_alo_tables`（服務帳戶＋ `POLICY_SHEET_ID`）完全分開，**沒有任何 fallback**（J-7、J-13）：
    沒有 Active、未登入、續期失敗 → `ActiveSourceError(code)`，不退回 `POLICY_SHEET_ID`、不用服務帳戶、不回空表。
    - 目標一律由 `personal_session.access_target(state)` 取得（內部先 `infra.personal_oauth.ensure_fresh` 續期；
      回 `(sheet_id, access_token, account_sub)`）；`state` 由呼叫端注入。
    - 讀取走 L1 `personal_policy_reader.load_workbook_tables`（token 只在 Authorization header；快取鍵含 account_sub）。
    - 之後與 `load_alo_tables` 同一條：`build_alo_tables`（本檔，**計算規則一個字未動**，只換原始表的來源）。
    - `mask` 把呼叫端給的秘密值**加上本次 access token** 一起遮（呼叫端的秘密值清單不含新 session 的 token）。
    補充分頁標頭不符 → `ActiveSourceError(SCHEMA_INVALID, reason="supplement_header")`（不帶標頭原文，標頭可能是使用者資料）。
    `HoldingIdCollision` 照舊往上拋。
    回傳比 `load_alo_tables` 多一個 `actor`（＝`"oauth"`，來源標示）。
    """
    code = reason = tab = None
    prior_sub = personal_session.current_sub(state)   # 續期失敗時 ensure_fresh 會自己清 session，所以要在它之前取
    try:
        sheet_id, token, account_sub = personal_session.access_target(state)
        mask = masker(list(secret_values) + [token])
        bundle = personal_repo.load_workbook_tables((sheet_id, token), account_sub=account_sub, mask=mask)
    except (personal_session.PersonalSessionError, personal_drive.PersonalDriveError) as exc:
        code, reason, tab = exc.code, getattr(exc, "reason", None), getattr(exc, "tab", None)
    if code is not None:
        # 讀 Google 回 AUTH_EXPIRED：死 token 不可再用 → 清 session（同 `list_for_picker`／`use_pending`）
        personal_session.handle_read_error(state, code, prior_sub)
        raise ActiveSourceError(code, reason, tab) from None
    policy = bundle["policy"]
    out = build_alo_tables(policy["rows"], bundle["supplement"], skipped_tabs=policy["skipped_tabs"],
                           invest_twd_parse_errors=policy["invest_twd_parse_errors"])
    out["read_estimate"] = policy["read_estimate"]
    out["actor"] = bundle["actor"]
    return out

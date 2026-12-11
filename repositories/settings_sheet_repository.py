# -*- coding: utf-8 -*-
"""設定與取數紀錄試算表的讀寫（L1；docs/v2/50_settings_sheet_design.md，`49` §6.3 N-2）。

本檔只做一件事：對客戶自建、分享給服務帳戶的那一本試算表（`SETTINGS_SHEET_ID`）
讀寫四張分頁 —— `user_setting_log`、`market_indicator`、`fetch_log`、`fetch_log_open`，
並在讀取端把儲存形態收斂回 `44` §4.5 的表形狀。**不做業務判定**（寫表的時機、
取數成功與否由 L2 `services/v2_tables/settings_store.py` 決定）。

規則出處（逐條對應 `50`）：
- 第 2 節：試算表 ID 只讀 secret `SETTINGS_SHEET_ID`（`st.secrets` → 環境變數，
  經 `infra.config.get_secret`）；**沒有預設值**，缺值 → `SettingsSheetError(code="not_configured")`。
  不退回本地檔、不自己建新試算表。憑證只用服務帳戶（`50` B7，本檔拍板：一律服務帳戶）。
- 第 4 節：寫入一律 `value_input_option="RAW"`；讀取一律取字串（`FORMATTED_VALUE`）後嚴格解析，
  解析不了的列不收、計數回報，不猜、不補。
- 第 5 節：`user_setting_log` 每個鍵取**最後一列**（依列號）；`market_indicator` 讀取端依主鍵去重、
  主鍵矛盾整組不採用、`is_revised` 以列集合重算；`fetch_log` 同一 `log_id` 取第一列並計數，
  與 `fetch_log_open` 合併出「中斷」列。
- 第 6 節：只做兩種寫入 —— `append_rows` 與「分頁完全零列時寫一次標頭」（含本檔剛建的分頁與
  客戶自己建的空分頁；回修第 3 輪）。**不刪分頁、不清除、不改寫既有列**。
  `user_setting_log` 的追加**不重試**；`market_indicator`、`fetch_log`、`fetch_log_open` 的追加
  以 `infra.gspread_retry.with_gspread_retry` 重試。
- 第 7.1 節：每次讀寫都先比對第 1 列標頭，不符 → `SettingsSheetError(code="header_mismatch")`，
  該分頁不讀不寫，**不自動改寫標頭**。唯一例外：分頁完全零列時寫一次標頭（不重試）。
- 第 8 節：冷卻沿用 `infra.gspread_retry` 的 `should_skip_gspread`／`record_gspread_failure`／
  `record_gspread_success`（actor 固定 `"sa"`）。
- 第 9.2 節：讀取端 60 秒手動快取（模組層 dict），**只快取成功的讀取**；
  任何一次寫入（存檔或取數紀錄）**不論成敗**都清掉該本的快取（派工單裁定，比 `50` 9.2 的
  「取數成功後清」更嚴）。

失敗訊息遮蔽（`ACCEPTANCE.md` 七）：本檔是 L1，**不得 import L2 的
`services/v2_tables/masking.py`**（`CLAUDE.md` §8.2 上行 import）。所以每一個公開函式都要求呼叫端
以關鍵字傳入 `mask`（字串 → 遮蔽後字串），本檔自己產生的每一句錯誤訊息都先過 `mask`；
`SettingsSheetError` 一律在 `except` 區塊**之外**拋出，所以 `__cause__` 與 `__context__` 都是 None，
不把未遮蔽的原始例外帶出去（2026-09-26 回修第 2 輪：原本只用 `from None`，`__context__` 仍掛著原例外）。
`details["actual"]`（標頭不符時試算表上的實際標頭）逐格過 `mask`。
`mask` 沒有預設值：忘了傳就是 TypeError，不會靜靜地不遮。
⚠️ 寫進 `fetch_log.message` 的字串由 L2 遮好再交進來（`50` 7.2：讀寫模組不再遮第二次）。

⚠️ **遮蔽的射程只到 `SettingsSheetError` 的訊息與 `details["actual"]`**，下列三處**不遮**，據實寫明：
- 輸入不合格時拋的 **`ValueError`** 會帶出呼叫端傳入的原值（例如 `setting_value`）——
  那是呼叫端自己的輸入，屬程式錯誤，不是上游回傳的失敗原文；
- 讀取結果的 **`bad_rows[*]["cells"]`／`reason`** 是試算表儲存格原文；
- **`conflicts`** 裡的主鍵與數值是試算表／來源的原值。
  後兩者要上畫面或寫進 `fetch_log` 前，由 L2 過遮蔽（`settings_store` 寫 `fetch_log` 的矛盾訊息時就是這樣做）。
"""

from __future__ import annotations

import math
import os
import re
import struct
import threading
import time
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Callable, Optional

from infra.config import get_secret

# ── 分頁名（`50` 第 3 節）─────────────────────────────────────────────
TAB_USER_SETTING = "user_setting_log"
TAB_MARKET_INDICATOR = "market_indicator"
TAB_FETCH_LOG = "fetch_log"
TAB_FETCH_LOG_OPEN = "fetch_log_open"

# ── 欄位規格（名, `44` 型別, 可空）。前三張是 `44` §4.5 的鏡像 ──────────
# ⚠️ 真相源是 `44`；`services/v2_tables/contract.py` 是另一份鏡像。L1 不得 import L2，
#    所以這裡另寫一份，由 tests/test_v2_tables_contract_settings.py 與 contract 逐欄比對。
USER_SETTING_SPEC = (
    ("setting_key", "字串", False),
    ("setting_value", "字串", True),
    ("value_kind", "字串", False),
    ("updated_at", "時間", True),
)
MARKET_INDICATOR_SPEC = (
    ("indicator_key", "字串", False),
    ("obs_date", "日期", False),
    ("release_date", "日期", False),
    ("value_num", "浮點", False),
    ("value_unit", "字串", False),
    ("source_tier", "字串", False),
    ("is_revised", "布林", False),
    ("fetched_at", "時間", False),
)
FETCH_LOG_SPEC = (
    ("log_id", "字串", False),
    ("source_tier", "字串", False),
    ("started_at", "時間", False),
    ("finished_at", "時間", True),
    ("outcome", "字串", False),
    ("row_count", "整數", True),
    ("message", "字串", True),
)
# `50` 4.4：輔助分頁，三欄借自 `fetch_log` 前三欄。
FETCH_LOG_OPEN_SPEC = FETCH_LOG_SPEC[:3]

TAB_SPECS = {
    TAB_USER_SETTING: USER_SETTING_SPEC,
    TAB_MARKET_INDICATOR: MARKET_INDICATOR_SPEC,
    TAB_FETCH_LOG: FETCH_LOG_SPEC,
    TAB_FETCH_LOG_OPEN: FETCH_LOG_OPEN_SPEC,
}

VALUE_KIND_VALUES = ("int", "float", "date", "ratio", "list", "rules")
SOURCE_TIER_VALUES = ("淨值", "配息", "市場指標", "其他")
OUTCOME_VALUES = ("ok", "failed")
_DOMAINS = {
    "value_kind": VALUE_KIND_VALUES,
    "source_tier": SOURCE_TIER_VALUES,
    "outcome": OUTCOME_VALUES,
}

SECRET_KEY = "SETTINGS_SHEET_ID"
ACTOR = "sa"                 # `50` B7：一律服務帳戶
CACHE_TTL_SEC = 60.0         # `50` 9.2
# `50` B3（本檔拍板）：`fetch_log_open` 有、`fetch_log` 沒有的 `log_id`，開始時間超過這個秒數
# 才判定為中斷。理由見 `OPEN_LOG_STALE_SEC` 下方註解。
OPEN_LOG_STALE_SEC = 3600
# 單次 `infra/proxy.py::fetch_url` 最壞約 3 分鐘（timeout 20s × 代理＋直連 × 1+3 次 429 重試，
# 另加 2/4/8s 退避）；`50` B3 建議「兩倍以上」。取 1 小時：七個鍵日後全部串行接上、每鍵都走到
# 最壞情形（約 20 分鐘）時仍有兩倍以上餘裕。代價是真正中斷的取數最多 1 小時後才在讀取端顯示為中斷，
# 這之前計入 `in_progress`（不偽裝成已結束）。本數字是推算，不是實測。
INTERRUPTED_MESSAGE = "取數沒有結束紀錄"   # `50` 5.3 的固定系統文字
# 客戶 2026-09-26 裁示的唯一說法（`50` 第 8 節「沒設 SETTINGS_SHEET_ID」那一列）。
NOT_CONFIGURED_MESSAGE = "未設定試算表 ID，暫停寫入"
NO_SERVICE_ACCOUNT_MESSAGE = "未設定服務帳戶（google_service_account）"

_TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_FLOAT_RE = re.compile(r"^-?\d+(\.\d+)?$")
_INT_RE = re.compile(r"^\d+$")

Mask = Callable[[str], str]


class SettingsSheetError(Exception):
    """設定試算表讀寫失敗。訊息已經過呼叫端傳入的 `mask`。

    `code`：`not_configured`（沒設 ID）／`no_service_account`／`header_mismatch`／
            `cooling`（冷卻中，未打上游）／`api`（上游讀寫失敗）。
    `http_status`：能從例外挖到的 HTTP 狀態碼（挖不到為 None）。
    `remaining_sec`：`cooling` 時的剩餘秒數。
    `hint`：`50` 第 8 節表中對 404／403 的提示（不含秘密值；`client_email` 依 ACCEPTANCE 7.2 丙不遮）。
    """

    def __init__(self, message: str, *, code: str, http_status: Optional[int] = None,
                 remaining_sec: Optional[float] = None, hint: Optional[str] = None,
                 details: Optional[dict] = None):
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.remaining_sec = remaining_sec
        self.hint = hint
        self.details = details or {}


# ════════════════════════ 時間、儲存格格式 ════════════════════════

_clock = time.monotonic


READ_ONLY_SECRET_KEY = "UI_V2_READ_ONLY"


def is_read_only() -> bool:
    """新 B UI（ui_v2）`user_setting` 存檔路徑是否唯讀：**第一階段恆為 True**，不讀任何旗標。

    ⚠️ 射程：**只管 `user_setting` 存檔路徑**（`settings_store.save_setting_for_page` 先問它）。
    ~~`SET-5`「重新取數」對 `fetch_log`／`fetch_log_open`／`market_indicator` 的 Google Sheet 寫入**不受本函式控制**，
    依裁示第 6 節另批停寫 —— 本函式回 True **不代表**新 B UI 已對 Google Sheet 零寫入。~~
    → 2026-10-26 狀態更新（不是漏刪）：`SET-5` 已依裁示第 6 節停寫 —— 重新取數的結果與取數紀錄改記在本次工作階段
    （`services/v2_tables/settings_store.py::RuntimeFetchStore`），不呼叫本檔任何寫入函式（守衛：
    `tests/ui_v2/test_readonly_write_surface_guard.py::test_no_settings_sheet_l1_write_calls`）。本函式射程照舊只到
    `user_setting` 存檔路徑；SET-5 的零寫入不是靠它，是靠不呼叫。

    依據：客戶 2026-10-26 正式裁示第 7 節（`docs/evidence/decisions/2026-10-26_ui_v2_implementation_security_gate_decisions.md`：
    「同一批或緊鄰批次把新 B UI 切為 default read-only」「不再依賴必須手動設定 `UI_V2_READ_ONLY=true` 才符合 J-6」
    「若環境旗標保留，只能用作更嚴格控制／測試，不得讓 production B UI 預設重新變成可寫」）；`DEC-2026-10-25-04` J-6
    （新 B UI 第一階段全部唯讀，含 SET-4 類型的設定寫入）。

    ~~只有明確真值字串才回 True；未設定一律回 False（「False 是現況，不是安全預設」）~~ —— 有意識的政策變更，不是漏刪
    （2026-10-26，決策者：客戶）。舊行為在寫下當時為真（#1059：唯讀化時點待客戶裁示，只提供可關的機制）；被推翻的是它的
    前提 —— 客戶已裁示預設唯讀。旗標只准更嚴格，而預設已是最嚴格，故不再解析 `UI_V2_READ_ONLY` 的值
    （`READ_ONLY_SECRET_KEY` 常數保留，只供測試與文件指認舊旗標名；設了任何值都不會讓這裡回 False）。

    函式本身保留：`services/v2_tables/settings_store.py::save_setting_for_page` 先問它；測試要模擬休眠中的寫入路徑時
    以 monkeypatch 讓它回 False。寫入函式本體（`save_user_setting`／append／fetch_log 等）原樣保留為休眠能力。
    """
    return True


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(moment: datetime) -> str:
    """`50` 第 4 節：ISO 8601、世界協調時間、秒為單位、結尾 `Z`。"""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _format_cell(column: str, kind: str, nullable: bool, value: Any) -> str:
    """值 → 儲存格字串（`50` 第 4 節）。不合格就 ValueError（呼叫端的 bug，當場炸）。"""
    if value is None:
        if not nullable:
            raise ValueError(f"{column}：不可空的欄取不到值")
        return ""
    if kind == "字串":
        if not isinstance(value, str) or value == "":
            raise ValueError(f"{column}：須為非空字串（{value!r}）")
        return value
    if kind == "日期":
        if not isinstance(value, str) or not _is_iso_date(value):
            raise ValueError(f"{column}：日期須為 YYYY-MM-DD（{value!r}）")
        return value
    if kind == "時間":
        if not isinstance(value, str):
            raise ValueError(f"{column}：時間須為 ISO 字串（{value!r}）")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError(f"{column}：時間格式不符（{value!r}）") from None
        if parsed.tzinfo is None:
            raise ValueError(f"{column}：時間沒有時區（{value!r}）")
        return _stamp(parsed)   # 同一瞬間、截到秒
    if kind == "浮點":
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(float(value)):
            raise ValueError(f"{column}：須為有限數值（{value!r}）")
        text = format(Decimal(repr(float(value))), "f")  # 十進位字面，不用科學記號
        if "." in text:
            text = text.rstrip("0").rstrip(".") or "0"
        return "0" if text in ("-0",) else text
    if kind == "整數":
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{column}：須為非負整數（{value!r}）")
        return str(value)
    if kind == "布林":
        if not isinstance(value, bool):
            raise ValueError(f"{column}：須為布林（{value!r}）")
        return "TRUE" if value else "FALSE"
    raise ValueError(f"未知型別 {kind!r}（{column}）")


def _is_iso_date(text: str) -> bool:
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _parse_cell(column: str, kind: str, nullable: bool, text: str):
    """儲存格字串 → (值, 問題)。問題非 None 表示這一列不收。"""
    if text == "":
        return (None, None) if nullable else (None, f"{column}：不可空")
    if kind == "字串":
        domain = _DOMAINS.get(column)
        if domain is not None and text not in domain:
            return None, f"{column}：不在值域（{text!r}）"
        return text, None
    if kind == "日期":
        return (text, None) if _is_iso_date(text) else (None, f"{column}：日期格式不符（{text!r}）")
    if kind == "時間":
        if not _TIME_RE.match(text):
            return None, f"{column}：時間格式不符（{text!r}）"
        try:
            datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None, f"{column}：時間格式不符（{text!r}）"
        return text, None
    if kind == "浮點":
        if not _FLOAT_RE.match(text):
            return None, f"{column}：數值格式不符（{text!r}）"
        return float(text), None
    if kind == "整數":
        if not _INT_RE.match(text):
            return None, f"{column}：整數格式不符（{text!r}）"
        return int(text), None
    if kind == "布林":
        if text == "TRUE":
            return True, None
        if text == "FALSE":
            return False, None
        return None, f"{column}：布林須為 TRUE 或 FALSE（{text!r}）"
    raise ValueError(f"未知型別 {kind!r}（{column}）")


def _parse_rows(spec, values: list):
    """分頁的資料列（不含標頭）→ (records, bad_rows, blank_rows)。

    record＝`{"_row": 試算表列號, "_raw": 補齊到欄數的字串列, 欄名: 值, ...}`。
    整列空白的列不是紀錄，只計數、不算格式不符。
    """
    width = len(spec)
    records, bad, blank = [], [], 0
    for offset, raw in enumerate(values):
        row_no = offset + 2   # 第 1 列是標頭
        cells = [str(c) for c in raw]
        if all(c == "" for c in cells):
            blank += 1
            continue
        if len(cells) > width and any(c != "" for c in cells[width:]):
            bad.append({"row": row_no, "reason": f"超出 {width} 欄的儲存格有值", "cells": cells})
            continue
        cells = (cells + [""] * width)[:width]
        record = {"_row": row_no, "_raw": tuple(cells)}
        problem = None
        for (name, kind, nullable), text in zip(spec, cells):
            value, problem = _parse_cell(name, kind, nullable, text)
            if problem:
                break
            record[name] = value
        if problem:
            bad.append({"row": row_no, "reason": problem, "cells": cells})
            continue
        records.append(record)
    return records, bad, blank


def _public(record: dict, spec) -> dict:
    return {name: record[name] for name, _k, _n in spec}


# ════════════════════════ 設定、連線、冷卻 ════════════════════════

def settings_sheet_id(*, mask: Mask) -> str:
    """`SETTINGS_SHEET_ID`：`st.secrets` → 環境變數；沒有預設值，缺值 fail loud。"""
    raw = get_secret(SECRET_KEY)
    text = raw.strip() if isinstance(raw, str) else ""
    if not text:
        # 客戶 2026-09-26 裁示：「ID 未設定」全站只留一種說法（會上畫面：L2 `persist["message"]`、
        # 存檔與讀設定的錯誤都直接顯示本訊息）。鍵名改放 details，不寫進這句。
        raise SettingsSheetError(mask(NOT_CONFIGURED_MESSAGE), code="not_configured",
                                 details={"secret_key": SECRET_KEY})
    return text


def _service_account() -> Optional[Any]:
    raw = get_secret("google_service_account")
    if raw is None or raw == "" or (hasattr(raw, "__len__") and len(raw) == 0):
        return None
    return raw


def _client_email(creds) -> str:
    try:
        if isinstance(creds, str):
            import json
            creds = json.loads(creds)
        email = creds.get("client_email")
        return email if isinstance(email, str) else ""
    except Exception:  # noqa: BLE001 —— 只是拿來組提示，拿不到就不寫信箱
        return ""


def _make_client(creds):
    """服務帳戶 → gspread client（測試以 monkeypatch 換成假物件）。"""
    from repositories.policy._helpers import get_gspread_client
    return get_gspread_client(creds)


def _hint_for(exc: BaseException, status: Optional[int], email: str) -> Optional[str]:
    who = f" `{email}`" if email else ""
    if status == 404 or type(exc).__name__ == "SpreadsheetNotFound":
        return f"請確認試算表 ID，以及已分享給服務帳戶{who}"
    if status == 403 or type(exc).__name__ == "PermissionError":
        return "服務帳戶可能只有檢視權限，需要編輯者"
    return None


def _run(op: Callable, *, mask: Mask, write: bool):
    """開表 → 執行 op(spreadsheet)，外面包冷卻與失敗登記。回傳 (sheet_id, op 的結果)。

    - 冷卻中 → 不打上游，`code="cooling"`。
    - `SettingsSheetError`（例如標頭不符）不是上游失敗，不登記冷卻，原樣往上拋。
    - 其餘例外 → 登記冷卻，轉成 `code="api"`，訊息過 `mask`，`from None`（不帶出原始例外）。
    - 寫入（`write=True`）不論成敗都清掉該本的快取。
    """
    from infra.gspread_retry import (
        http_status_of, record_gspread_failure, record_gspread_success,
        should_skip_gspread, with_gspread_retry,
    )

    sheet_id = settings_sheet_id(mask=mask)
    creds = _service_account()
    if creds is None:
        raise SettingsSheetError(mask(NO_SERVICE_ACCOUNT_MESSAGE), code="no_service_account")
    try:
        skip, left, kind = should_skip_gspread(ACTOR, sheet_id)
        if skip:
            raise SettingsSheetError(
                mask(f"設定試算表暫停重試，還剩 {math.ceil(left)} 秒（上次失敗類別：{kind}）"),
                code="cooling", remaining_sec=left)
        failure = None
        try:
            client = _make_client(creds)
            spreadsheet = with_gspread_retry(client.open_by_key, sheet_id)
            _remember_title(sheet_id, spreadsheet)
            result = op(spreadsheet)
        except SettingsSheetError as exc:
            failure = exc          # 本檔自己產生的（標頭不符等）：不是上游失敗，不登記冷卻
        except Exception as exc:  # noqa: BLE001 —— 轉成帶原文的 SettingsSheetError，不吞
            status = http_status_of(exc)
            record_gspread_failure(ACTOR, sheet_id, exc)
            name, raw = type(exc).__name__, str(exc)
            # gspread 的 APIError 自己的字串已經以「APIError: 」開頭；再加一次型別名會變成「APIError: APIError: …」。
            text = raw if raw.startswith(f"{name}:") else f"{name}: {raw}"
            email = _client_email(creds)
            # `client_email` 依 ACCEPTANCE 7.2 丙不遮（畫面要據以寫「分享給哪一個服務帳戶」）。
            failure = SettingsSheetError(
                mask(text), code="api", http_status=status,
                hint=_hint_for(exc, status, email), details={"client_email": email})
            del exc
        if failure is not None:
            # 在 except 區塊之外拋：`__context__` 不會掛上原始例外（回修第 2 輪 6）。
            failure.__cause__ = None
            failure.__context__ = None
            failure.__traceback__ = None
            raise failure
        record_gspread_success(ACTOR, sheet_id)
        return sheet_id, result
    finally:
        if write:
            clear_cache(sheet_id)


# ════════════════════════ 試算表標題、寫入閘門（set 頁正式模式）════════════════════════

# 試算表標題（set 頁 ★10「設定試算表：‹標題›」）。取自**打開試算表那一次呼叫**（`_run` 裡的
# `open_by_key`），不另加一次讀取（線框草稿 ★10 細項）；每次打開都覆寫，所以改名最慢在下一次
# 打開（快取 60 秒到期）後反映。標題不是憑證，本層不遮；要上畫面前由 L2 過遮蔽（若客戶把 ID
# 取成標題，會被遮成記號 —— 那是遮蔽規則的正常結果）。
_TITLES: dict = {}


def _remember_title(sheet_id: str, spreadsheet) -> None:
    """記下這一本的標題。拿不到（例如假物件沒有 title）就不記 —— 不是失敗，只是這一次沒順手拿到；
    要用時 `load_sheet_title` 會自己打開一次，那一次拿不到就照常拋錯。"""
    try:
        title = spreadsheet.title
    except Exception:  # noqa: BLE001 —— 只是順手記標題；拿不到交給 load_sheet_title 以正式讀取處理
        return
    if isinstance(title, str) and title:
        with _CACHE_LOCK:
            _TITLES[sheet_id] = title


def load_sheet_title(*, mask: Mask) -> str:
    """設定試算表的標題（未遮蔽的原值）。

    先用最近一次打開時記下的標題；沒有才自己打開一次（走 `_run`：冷卻、失敗登記、遮蔽照舊）。
    讀不到 → `SettingsSheetError`（訊息已過 `mask`）；標題為空 → 同樣視為讀不到。
    """
    sheet_id = settings_sheet_id(mask=mask)
    with _CACHE_LOCK:
        known = _TITLES.get(sheet_id)
    if known:
        return known

    def op(spreadsheet):
        title = spreadsheet.title
        if not isinstance(title, str) or not title:
            # BL-0005：試算表**打開成功**、只是標題為空（內容條件，不是上游失敗）→ 不得走通用 `except Exception` 登記冷卻
            # （否則一本標題為空的試算表會讓整本設定讀寫進入「暫停重試」）。以本檔自己的 `SettingsSheetError` 拋出：
            # `_run` 視為「本檔自己產生」不登記失敗，該路徑既不登記失敗、也不登記成功（SettingsSheetError 路徑）。畫面字樣沿用原句（不新增）。
            raise SettingsSheetError(mask("RuntimeError: 試算表標題為空"), code="title_empty")
        return title

    _sid, title = _run(op, mask=mask, write=False)
    return title


def service_account_status(*, mask: Mask) -> dict:
    """服務帳戶有沒有設定（**不打上游**，只讀 secret）：`{"configured": bool, "message": 已遮蔽的缺設定訊息}`。

    給 set 頁 `SET-0` 判「設定試算表未設定、服務帳戶也未設定」那一種情形（客戶 2026-10-18 裁示 C1／S1，
    `docs/DECISIONS.md` `DEC-2026-10-18-01`）：`gate_status` 先判 ID，ID 沒設時看不到服務帳戶缺不缺。
    判讀與 `_run`／`gate_status` 同一個 `_service_account()`；`message` 與缺服務帳戶時讀取失敗的訊息逐字相同。
    """
    return {"configured": _service_account() is not None, "message": mask(NO_SERVICE_ACCOUNT_MESSAGE)}


def gate_status(*, mask: Mask) -> dict:
    """寫入之前的閘門狀態（**不打上游**）：`{"state", "message", "remaining_sec"}`。

    `state`：`not_configured`（沒設 ID）／`no_service_account`／`cooling`（冷卻中）／`ok`。
    判讀與 `_run` 開頭同一套（同一個 secret、同一個憑證、同一組冷卻鍵），只是不往下打上游 ——
    給 set 頁在按鈕畫出來時就寫明停用原因（`50` 第 8 節：缺設定與冷卻期間「存檔」停用）。
    """
    from infra.gspread_retry import should_skip_gspread

    try:
        sheet_id = settings_sheet_id(mask=mask)
    except SettingsSheetError as exc:
        return {"state": exc.code, "message": str(exc), "remaining_sec": None}
    if _service_account() is None:
        return {"state": "no_service_account", "message": mask(NO_SERVICE_ACCOUNT_MESSAGE),
                "remaining_sec": None}
    skip, left, kind = should_skip_gspread(ACTOR, sheet_id)
    if skip:
        return {"state": "cooling", "remaining_sec": left,
                "message": mask(f"設定試算表暫停重試，還剩 {math.ceil(left)} 秒（上次失敗類別：{kind}）")}
    return {"state": "ok", "message": None, "remaining_sec": None}


# ════════════════════════ 分頁讀取、標頭 ════════════════════════

def _a1_tab(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"


def _read_tabs(spreadsheet, names) -> dict:
    """一次列出分頁、一次批次讀值。回傳 `{名: (worksheet 或 None, 全部列)}`；分頁不存在時為 (None, None)。"""
    from infra.gspread_retry import with_gspread_retry

    sheets = {ws.title: ws for ws in with_gspread_retry(spreadsheet.worksheets)}
    present = [n for n in names if n in sheets]
    out = {n: (None, None) for n in names}
    if present:
        resp = with_gspread_retry(
            spreadsheet.values_batch_get, [_a1_tab(n) for n in present],
            params={"valueRenderOption": "FORMATTED_VALUE"})
        ranges = (resp or {}).get("valueRanges", [])
        if len(ranges) != len(present):
            raise RuntimeError(f"批次讀取回傳 {len(ranges)} 段，預期 {len(present)} 段")
        for name, block in zip(present, ranges):
            out[name] = (sheets[name], [list(r) for r in block.get("values", [])])
    return out


def _check_header(name: str, values, *, mask: Mask) -> None:
    """`50` 7.1：第 1 列逐字等於規格欄名（尾端空白儲存格不算）；不符就停，不改寫。"""
    expected = [n for n, _k, _nl in TAB_SPECS[name]]
    header = [str(c) for c in (values[0] if values else [])]
    while header and header[-1] == "":
        header.pop()
    if header != expected:
        actual = [mask(c) for c in header]
        raise SettingsSheetError(
            mask(f"標頭與規格不符：分頁 {name}；規格 {expected}；試算表 {header}"),
            code="header_mismatch", details={"tab": name, "expected": expected, "actual": actual})


def _worksheet_for_append(spreadsheet, name: str, tabs: dict, *, mask: Mask):
    """寫入前取分頁（`50` 7.1，2026-09-26 回修第 3 輪改寫）。

    - 分頁**有任何一列**：比對標頭，不符就停（`header_mismatch`），不改寫。
    - 分頁存在但**完全零列**（連標頭都沒有；客戶自己建的空分頁也算）：寫一次標頭，再照常追加。
    - 分頁不存在：建立後同上寫一次標頭。
    標頭寫入**不重試**、**失敗不刪分頁**（`50` 第 6 節：不刪分頁）；失敗原例外往上拋，由 `_run`
    轉成 `code="api"` 並照常 `record_gspread_failure`（含 429 → 憑證鍵冷卻）。
    零列時寫標頭不改變任何既有資料的語意，所以 7.1「不代寫標頭」的理由在這裡不成立；
    已有資料時改寫標頭會把每一欄的語意換掉，所以那種情形照舊停下。
    ⚠️ 已知風險，未防護（本輪不處理，登記下一輪；見 `50` 7.1）：兩個寫入者**同時**看到零列、
    各寫一次標頭 → 第 2 列會是一列與標頭相同的字串列；讀取端把它當格式不符的列計數、不採用，
    不會遺失資料，但那一列會一直留在試算表裡。
    """
    ws, values = tabs[name]
    if ws is None:
        header = [n for n, _k, _nl in TAB_SPECS[name]]
        add_error = None
        try:
            ws = spreadsheet.add_worksheet(title=name, rows=100, cols=len(header))
            values = []
        except Exception as exc:  # noqa: BLE001 —— 可能是別的行程剛建好；重讀後再判，判不出就拋原例外
            add_error = exc
        if add_error is not None:
            again = _read_tabs(spreadsheet, [name])
            if again[name][0] is None:
                raise add_error
            del add_error
            ws, values = again[name]
    if values:
        _check_header(name, values, mask=mask)
        return ws
    header = [n for n, _k, _nl in TAB_SPECS[name]]
    ws.append_rows([header], value_input_option="RAW", insert_data_option="INSERT_ROWS")
    return ws


def _append(ws, rows: list, *, retry: bool) -> None:
    from infra.gspread_retry import with_gspread_retry

    if not rows:
        return
    if retry:
        with_gspread_retry(ws.append_rows, rows, value_input_option="RAW",
                           insert_data_option="INSERT_ROWS")
    else:
        ws.append_rows(rows, value_input_option="RAW", insert_data_option="INSERT_ROWS")


def _serialize(spec, row: dict) -> list:
    names = [n for n, _k, _nl in spec]
    extra = [k for k in row if k not in names]
    if extra:
        raise ValueError(f"多出規格沒有的欄：{extra}")
    return [_format_cell(n, k, nl, row.get(n)) for n, k, nl in spec]


# ════════════════════════ 快取（`50` 9.2）════════════════════════

_CACHE: dict = {}
_CACHE_LOCK = threading.Lock()
# 世代計數（回修第 2 輪 5）：每清一次快取就遞增。一次讀取開始時記下世代，讀完時世代若已改變
# （讀取期間有人寫入並清了快取），這次讀到的結果可能早於那次寫入 → 不存快取。
_CACHE_GEN = 0


def clear_cache(sheet_id: Optional[str] = None) -> None:
    """清掉某一本（或全部）的讀取快取，並遞增世代計數。"""
    global _CACHE_GEN
    with _CACHE_LOCK:
        _CACHE_GEN += 1
        if sheet_id is None:
            _CACHE.clear()
        else:
            for key in [k for k in _CACHE if k[0] == sheet_id]:
                del _CACHE[key]


def _cached_read(what: str, names, reducer: Callable, *, mask: Mask) -> dict:
    """讀 names 幾張分頁 → 比對標頭 → reducer(tabs)。只快取成功結果，60 秒。"""
    sheet_id = settings_sheet_id(mask=mask)
    now = _clock()
    with _CACHE_LOCK:
        hit = _CACHE.get((sheet_id, what))
        if hit is not None and now - hit[0] < CACHE_TTL_SEC:
            return hit[1]
        generation = _CACHE_GEN

    def op(spreadsheet):
        tabs = _read_tabs(spreadsheet, names)
        for name in names:
            # 零列的分頁（連標頭都沒有）＝尚無資料；寫入時才補標頭（回修第 3 輪）。
            if tabs[name][0] is not None and tabs[name][1]:
                _check_header(name, tabs[name][1], mask=mask)
        return tabs

    _sid, tabs = _run(op, mask=mask, write=False)
    result = reducer(tabs)
    with _CACHE_LOCK:
        if _CACHE_GEN == generation:
            _CACHE[(sheet_id, what)] = (_clock(), result)
    return result


class _SettingsCacheProxy:
    """把本檔的讀取快取登記進 `infra.cache._CACHE_REGISTRY`（回修第 2 輪 9）。

    效果：`clear_all_caches()`／「全域刷新」一併清掉本檔的 60 秒快取。
    ⚠️ `cache_clear` **只清本檔快取、不碰冷卻**（`infra.source_backoff` 另有自己的 proxy）。
    `cache_info` 照 `infra.cache` 的欄位契約：必備 `name`、`size`；本快取沒有攔截命中統計，
    所以統計欄**全無**（缺席＝不適用，不是 0）。
    """
    __name__ = "_SETTINGS_SHEET_CACHE"

    @staticmethod
    def cache_clear() -> None:
        clear_cache()

    @staticmethod
    def cache_info() -> dict:
        with _CACHE_LOCK:
            size = len(_CACHE)
        return {"name": "_SETTINGS_SHEET_CACHE", "size": size, "ttl_sec": CACHE_TTL_SEC}


def _register_cache_proxy() -> None:
    from infra.cache import _CACHE_REGISTRY, register_cache
    if not any(getattr(f, "__name__", "") == _SettingsCacheProxy.__name__ for f in _CACHE_REGISTRY):
        register_cache(_SettingsCacheProxy())


_register_cache_proxy()


def _data_rows(tabs, name):
    ws, values = tabs[name]
    return None if ws is None else values[1:]


# ════════════════════════ user_setting ════════════════════════

def _reduce_user_settings(tabs) -> dict:
    data = _data_rows(tabs, TAB_USER_SETTING)
    if data is None:
        return {"rows": {}, "bad_rows": [], "broken_keys": [], "blank_rows": 0,
                "tab_missing": True}
    records, bad, blank = _parse_rows(USER_SETTING_SPEC, data)
    last = {}
    for rec in records:                      # 依列號，後者覆蓋前者（`50` 5.1）
        last[rec["setting_key"]] = rec
    # 某個鍵在它最後一筆有效列之後，還有一列看得出鍵名、但其他欄解析不了 ——
    # 那一列才是最新的，而它壞了：不退回較舊的值，改列入 broken_keys（`50` 第 8 節）。
    broken = set()
    for item in bad:
        key = item["cells"][0] if item["cells"] else ""
        if key and (key not in last or item["row"] > last[key]["_row"]):
            broken.add(key)
    rows = {k: _public(v, USER_SETTING_SPEC) for k, v in last.items() if k not in broken}
    return {"rows": rows, "bad_rows": bad, "broken_keys": sorted(broken), "blank_rows": blank,
            "tab_missing": False}


def load_user_settings(*, mask: Mask) -> dict:
    """`user_setting` 表（每個鍵一列，`44` 形狀）。

    回傳 `{"rows": {鍵: 四欄 dict}, "bad_rows": [...], "broken_keys": [...],
    "blank_rows": N, "tab_missing": bool}`。分頁不存在＝尚無資料（`tab_missing`，不是錯誤）。
    `broken_keys`：最新一列解析不了的鍵 —— 畫面應顯示錯誤狀態，不是 `⬜ 未設定`。
    """
    return _cached_read("user_setting", (TAB_USER_SETTING,), _reduce_user_settings, mask=mask)


def save_user_setting(setting_key: str, setting_value: Optional[str], value_kind: str, *,
                      mask: Mask) -> dict:
    """追加一列到 `user_setting_log`（`setting_value=None` 即清除該鍵）。**不重試**（`50` 第 6 節）。

    值不合格（鍵名空、`value_kind` 不在值域、值為空字串或非字串）→ ValueError，不寫。
    成功回傳寫入的那一列（`44` 形狀）。存檔後不論成敗都清快取。
    """
    if not isinstance(setting_key, str) or setting_key.strip() == "" or setting_key != setting_key.strip():
        raise ValueError(f"setting_key 須為前後無空白的非空字串（{setting_key!r}）")
    if value_kind not in VALUE_KIND_VALUES:
        raise ValueError(f"value_kind 不在值域 {VALUE_KIND_VALUES}（{value_kind!r}）")
    if setting_value is not None and (not isinstance(setting_value, str) or setting_value == ""):
        raise ValueError("setting_value 須為非空字串；要清除請傳 None（`44`：清除後是空值，不是空字串）")
    row = {"setting_key": setting_key, "setting_value": setting_value,
           "value_kind": value_kind, "updated_at": _stamp(_utcnow())}
    cells = _serialize(USER_SETTING_SPEC, row)

    def op(spreadsheet):
        tabs = _read_tabs(spreadsheet, [TAB_USER_SETTING])
        ws = _worksheet_for_append(spreadsheet, TAB_USER_SETTING, tabs, mask=mask)
        _append(ws, [cells], retry=False)

    _run(op, mask=mask, write=True)
    return row


# ════════════════════════ fetch_log ════════════════════════

def open_fetch_log(source_tier: str, *, mask: Mask) -> dict:
    """一次取數開始：產生 `log_id`、追加一列到 `fetch_log_open`（可重試）。回傳三欄 dict。

    `log_id`＝`<started_at>-<8 個十六進位隨機字元>`（`50` 5.3）。
    """
    if source_tier not in SOURCE_TIER_VALUES:
        raise ValueError(f"source_tier 不在值域 {SOURCE_TIER_VALUES}（{source_tier!r}）")
    started = _stamp(_utcnow())
    opened = {"log_id": f"{started}-{os.urandom(4).hex()}", "source_tier": source_tier,
              "started_at": started}
    cells = _serialize(FETCH_LOG_OPEN_SPEC, opened)

    def op(spreadsheet):
        tabs = _read_tabs(spreadsheet, [TAB_FETCH_LOG_OPEN])
        ws = _worksheet_for_append(spreadsheet, TAB_FETCH_LOG_OPEN, tabs, mask=mask)
        _append(ws, [cells], retry=True)

    _run(op, mask=mask, write=True)
    return opened


def new_fetch_log_open(source_tier: str) -> dict:
    """純函式：產生一次取數的開始紀錄（`log_id`、`source_tier`、`started_at` 三欄），**不寫任何分頁**。

    `log_id` 格式同 `open_fetch_log`（`50` 5.3）。給新 B UI 第一階段的本次工作階段取數紀錄用
    （客戶 2026-10-26 裁示第 6 節：Google Sheet 零寫入；`services/v2_tables/settings_store.py::RuntimeFetchStore`）。
    `open_fetch_log` 本體不動（休眠寫入能力）。
    """
    if source_tier not in SOURCE_TIER_VALUES:
        raise ValueError(f"source_tier 不在值域 {SOURCE_TIER_VALUES}（{source_tier!r}）")
    started = _stamp(_utcnow())
    return {"log_id": f"{started}-{os.urandom(4).hex()}", "source_tier": source_tier, "started_at": started}


def fetch_log_row(opened: dict, *, outcome: str, row_count: Optional[int],
                  message: Optional[str]) -> dict:
    """由開始紀錄與結果組出 `fetch_log` 一列（`finished_at`＝當下）。不合規就 ValueError。"""
    if outcome not in OUTCOME_VALUES:
        raise ValueError(f"outcome 不在值域 {OUTCOME_VALUES}（{outcome!r}）")
    if outcome == "ok" and (message is not None or not isinstance(row_count, int)):
        raise ValueError("outcome 為 ok 時 row_count 須為整數、message 須為空")
    if outcome == "failed" and (row_count is not None or not message):
        raise ValueError("outcome 為 failed 時 row_count 須為空、message 須非空")
    return {"log_id": opened["log_id"], "source_tier": opened["source_tier"],
            "started_at": opened["started_at"], "finished_at": _stamp(_utcnow()),
            "outcome": outcome, "row_count": row_count, "message": message}


def close_fetch_log(opened: dict, *, outcome: str, row_count: Optional[int],
                    message: Optional[str], mask: Mask) -> dict:
    """一次取數結束：追加一列到 `fetch_log`（可重試）。`message` 須已由呼叫端遮好。"""
    row = fetch_log_row(opened, outcome=outcome, row_count=row_count, message=message)
    cells = _serialize(FETCH_LOG_SPEC, row)

    def op(spreadsheet):
        tabs = _read_tabs(spreadsheet, [TAB_FETCH_LOG])
        ws = _worksheet_for_append(spreadsheet, TAB_FETCH_LOG, tabs, mask=mask)
        _append(ws, [cells], retry=True)

    _run(op, mask=mask, write=True)
    return row


def _parse_stamp(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def _reduce_fetch_log(tabs, now: datetime) -> dict:
    closed = _data_rows(tabs, TAB_FETCH_LOG)
    opened = _data_rows(tabs, TAB_FETCH_LOG_OPEN)
    recs, bad, blank = _parse_rows(FETCH_LOG_SPEC, closed or [])
    open_recs, open_bad, open_blank = _parse_rows(FETCH_LOG_OPEN_SPEC, opened or [])
    rows, seen, duplicates = [], set(), 0
    # 回修第 2 輪 7：結束列格式壞了、但 `log_id` 看得出來 → 這次取數**有結束紀錄**（只是那一列不採用、
    # 計入 bad_rows），不可再合成「取數沒有結束紀錄」。
    closed_ids = {b["cells"][0] for b in bad if b["cells"] and b["cells"][0] != ""}
    for rec in recs:
        if rec["log_id"] in seen:          # 重試造成的重複：取第一列並計數（`50` 5.3）
            duplicates += 1
            continue
        seen.add(rec["log_id"])
        rows.append(_public(rec, FETCH_LOG_SPEC))
    in_progress, open_seen = 0, set()
    for rec in open_recs:
        if rec["log_id"] in seen or rec["log_id"] in closed_ids or rec["log_id"] in open_seen:
            continue
        open_seen.add(rec["log_id"])
        if (now - _parse_stamp(rec["started_at"])).total_seconds() >= OPEN_LOG_STALE_SEC:
            rows.append({"log_id": rec["log_id"], "source_tier": rec["source_tier"],
                         "started_at": rec["started_at"], "finished_at": None,
                         "outcome": "failed", "row_count": None,
                         "message": INTERRUPTED_MESSAGE})
        else:
            in_progress += 1
    rows.sort(key=lambda r: r["started_at"])   # 字面格式固定（秒＋Z），字串排序＝時間排序
    return {"rows": rows, "bad_rows": bad, "open_bad_rows": open_bad,
            "blank_rows": blank + open_blank, "duplicate_log_ids": duplicates,
            "in_progress": in_progress,
            "tab_missing": {TAB_FETCH_LOG: closed is None, TAB_FETCH_LOG_OPEN: opened is None}}


def load_fetch_log(*, mask: Mask) -> dict:
    """`fetch_log` 表（與 `fetch_log_open` 合併，`44` 形狀；依 `started_at` 排序）。

    回傳 `{"rows": [...], "bad_rows", "open_bad_rows", "blank_rows", "duplicate_log_ids",
    "in_progress", "tab_missing": {分頁: bool}}`。
    ⚠️ 中斷判定用讀取當下的時間；結果快取 60 秒，所以「進行中 → 中斷」的轉換最多晚 60 秒出現。
    """
    return _cached_read("fetch_log", (TAB_FETCH_LOG, TAB_FETCH_LOG_OPEN),
                        lambda tabs: _reduce_fetch_log(tabs, _utcnow()), mask=mask)


# ════════════════════════ market_indicator ════════════════════════

def _mi_pk(rec) -> tuple:
    return (rec["indicator_key"], rec["obs_date"], rec["release_date"])


# 同一筆的比較欄：排除 `fetched_at` 與 `is_revised`（`50` 5.2 複驗後更正）。
# `value_num` 是浮點，比較用容差（`CLAUDE.md` §4.3 禁止浮點 `==`；回修第 2 輪必修 1）。
VALUE_REL_TOL = 1e-9
VALUE_ABS_TOL = 1e-12


def _f32(x: float) -> Optional[float]:
    """float64 → 以 float32 往返後的值；超出 float32 範圍（OverflowError）→ None。"""
    try:
        return struct.unpack("f", struct.pack("f", x))[0]
    except (OverflowError, struct.error):
        return None


def _canon_value(x: float) -> float:
    """比較前的值正規化（BL-0003）：把「float32 原生長尾值」還原成能回到同一個 float32 的**最短十進位**。

    例：Yahoo close 的 `31.927799224853516`＝float32(31.9278) → 31.9278；與短小數 31.9278 判同。
    只改「比較用的值」，不改儲存字面、不放寬容差、不改寫舊列。步驟：
    1. x 不是有限值，或 `float32(x) != x`（非 float32 原生值）→ 原樣回傳（真 float64 值不被碰）。
    2. `repr(x)` 有效位數 < 10（已是短小數）→ 原樣回傳。
    3. 對 p = 1..9，`format(x, ".{p}g")` 第一個使 `float32(float(s)) == float32(x)` 者 → `float(s)`；找不到 → 原樣。
    已知限制（取樣法：種子 20261210；每區間 20000 筆；值於區間內均勻抽樣後取 N 位有效數字，再過 float32 往返；
    還原率＝`_canon_value` 還原後等於原本短小數的比例。不同種子／值域會有數個百分點的差，下列為量級而非保證）：
    · 有效位數 ≤6 且值 <1e6 → 100%；6 位但值 ≥1e6：1e6–1e7 100%、1e7–1e8 約 82%、1e8–1e9 約 25%。
    · 7 位：1–999 約 99.8%；1000–65535 約 99.9%；65536–1e6 約 80%；1e6–1.6e7 100%（此域整數可由 float32 精確表示）；
      1.7e7–9.9e7 約 50%；1e8–9.9e8 約 12%。
    · 8 位（值 1–999）約 27–31%（本處 30.4%；獨立重測 26.8%，差在取樣）、9 位約 3%。
    · **未能還原到原本字面者**：回傳「與輸入同一個 float32 的最短十進位字面」，可能 ≠ 原本短小數
      （例：31.927798 → 31.927797，兩者 float32 相同），但**不會變成另一個 float32 值**，也不會把兩個不同 float32 併成同一筆；
      找不到任何 ≤9 位字面時才原樣回傳。要消除 7 位以上的長尾需依報價 tick 四捨五入＝寫入面，屬客戶 Gate，不在此處理。
    """
    if not math.isfinite(x):
        return x
    f = _f32(x)
    if f is None or f != x:
        return x
    digits = len(repr(abs(x)).replace(".", "").replace("-", "").split("e")[0].lstrip("0").rstrip("0")) or 1
    if digits < 10:
        return x
    for p in range(1, 10):
        cand = float(format(x, f".{p}g"))
        if _f32(cand) == f:
            return cand
    return x


def _mi_same(a, b) -> bool:
    return (math.isclose(_canon_value(a["value_num"]), _canon_value(b["value_num"]),
                         rel_tol=VALUE_REL_TOL, abs_tol=VALUE_ABS_TOL)
            and a["value_unit"] == b["value_unit"] and a["source_tier"] == b["source_tier"])


def _mi_revised(pk, pks) -> bool:
    """同一 (indicator_key, obs_date) 已存在 release_date 較早的列 → TRUE（`50` 5.2）。"""
    key, obs, rel = pk
    return any(k == key and o == obs and r < rel for (k, o, r) in pks)


def _reduce_market_indicator(tabs) -> dict:
    data = _data_rows(tabs, TAB_MARKET_INDICATOR)
    if data is None:
        return {"rows": [], "bad_rows": [], "blank_rows": 0, "conflicts": [],
                "duplicates_merged": 0, "is_revised_mismatch": 0, "tab_missing": True}
    records, bad, blank = _parse_rows(MARKET_INDICATOR_SPEC, data)
    groups: dict = {}
    for rec in records:
        groups.setdefault(_mi_pk(rec), []).append(rec)
    all_pks = set(groups)
    rows, conflicts, merged, mismatch = [], [], 0, 0
    for pk, recs in groups.items():
        if any(not _mi_same(recs[0], r) for r in recs[1:]):
            conflicts.append({"key": pk, "rows": [
                {"row": r["_row"], "value_num": r["value_num"], "value_unit": r["value_unit"],
                 "source_tier": r["source_tier"]} for r in recs]})
            continue
        merged += len(recs) - 1
        first = min(recs, key=lambda r: r["_row"])
        revised = _mi_revised(pk, all_pks)
        if any(r["is_revised"] != revised for r in recs):
            mismatch += 1
        out = _public(first, MARKET_INDICATOR_SPEC)
        out["is_revised"] = revised
        rows.append((first["_row"], out))
    rows.sort(key=lambda item: item[0])
    return {"rows": [r for _n, r in rows], "bad_rows": bad, "blank_rows": blank,
            "conflicts": conflicts, "duplicates_merged": merged,
            "is_revised_mismatch": mismatch, "tab_missing": False}


def load_market_indicator(*, mask: Mask) -> dict:
    """`market_indicator` 表（讀取端依主鍵去重，`44` 形狀）。

    回傳 `{"rows", "bad_rows", "blank_rows", "conflicts"（主鍵相同、數值不同，整組不採用）,
    "duplicates_merged", "is_revised_mismatch"（儲存值與重算不符的主鍵數；以重算值為準）,
    "tab_missing"}`。
    """
    return _cached_read("market_indicator", (TAB_MARKET_INDICATOR,), _reduce_market_indicator,
                        mask=mask)


def merge_market_indicator(existing: list, rows: list) -> dict:
    """純函式：把本次取回的 `market_indicator` 列併進一份記憶體中的列（`44` 形狀），**不碰任何分頁**。

    去重與矛盾規則同 `append_market_indicator`（同主鍵同值 → `already_present`；同主鍵不同值 → 只擋那些主鍵、
    列入 `conflicts`）；`is_revised` 以「既有＋本批」主鍵集合重算。列格式不合 → ValueError（呼叫端 bug）。
    給新 B UI 第一階段的本次工作階段取數結果用（客戶 2026-10-26 裁示第 6 節：Google Sheet 零寫入）。
    `append_market_indicator` 本體不動（休眠寫入能力）。

    回傳 `{"rows": 併好的列（既有在前、新列在後）, "appended", "already_present", "conflicts"}`。
    """
    def parse(row):
        cells = _serialize(MARKET_INDICATOR_SPEC, row)   # 不合格 → ValueError
        parsed, bad, _blank = _parse_rows(MARKET_INDICATOR_SPEC, [cells])
        if bad:
            raise ValueError(f"market_indicator 列格式化後無法解析：{bad[0]['reason']}")
        return parsed[0]

    known_list = [parse(r) for r in existing]
    incoming = [parse(r) for r in rows]
    known: dict = {}
    for rec in known_list:
        known.setdefault(_mi_pk(rec), []).append(rec)
    batch: dict = {}
    for rec in incoming:
        batch.setdefault(_mi_pk(rec), []).append(rec)
    conflicts, fresh, present = [], {}, 0
    for pk, recs in batch.items():
        pool = known.get(pk, []) + recs
        clash = next(((a, b) for a in pool for b in pool if not _mi_same(a, b)), None)
        if clash is not None:
            old, new = clash
            conflicts.append({"key": pk, "existing_value_num": old["value_num"],
                              "new_value_num": new["value_num"],
                              "existing_value_unit": old["value_unit"],
                              "new_value_unit": new["value_unit"]})
            continue
        if pk in known:
            present += len(recs)
        else:
            fresh[pk] = recs[0]
            present += len(recs) - 1
    all_pks = set(known) | set(fresh)
    out = []
    for rec in known_list + list(fresh.values()):
        row = _public(rec, MARKET_INDICATOR_SPEC)
        row["is_revised"] = _mi_revised(_mi_pk(rec), all_pks)
        out.append(row)
    return {"rows": out, "appended": len(fresh), "already_present": present, "conflicts": conflicts}


def append_market_indicator(rows: list, *, mask: Mask) -> dict:
    """寫入 `market_indicator`：先讀既有主鍵（盡力而為的寫前去重），只追加沒出現過的主鍵。

    - 同主鍵、同數值（除 `fetched_at`／`is_revised`；`value_num` 以容差比較）→ 不追加，
      計入 `already_present`。
    - 同主鍵、不同數值（與既有任一列，或同一批內互相矛盾）→ **只擋那些主鍵**，其餘照寫，
      矛盾列入 `conflicts`（回修第 2 輪必修 1，總管拍板；呼叫端據此把這次取數記為 failed）。
      ⚠️ 這取代了上一版的「整批不寫」：整批不寫會讓一個永遠矛盾的舊日期卡死之後每一天的寫入。
    - `is_revised` 以「既有列＋本批」的主鍵集合重算後寫入（`50` 5.2）。
    - 追加可重試（`50` 第 6 節）。寫入後不論成敗都清快取。

    回傳 `{"appended": N, "already_present": N, "conflicts": [...]}`；
    `conflicts` 每筆 `{"key": 主鍵, "existing_value_num", "new_value_num", "existing_value_unit",
    "new_value_unit"}`（原值，未遮蔽；見檔頭）。
    """
    incoming = []
    for row in rows:
        cells = _serialize(MARKET_INDICATOR_SPEC, row)   # 不合格 → ValueError（呼叫端 bug）
        parsed, bad, _blank = _parse_rows(MARKET_INDICATOR_SPEC, [cells])
        if bad:
            raise ValueError(f"market_indicator 列格式化後無法解析：{bad[0]['reason']}")
        incoming.append(parsed[0])

    def op(spreadsheet):
        tabs = _read_tabs(spreadsheet, [TAB_MARKET_INDICATOR])
        ws, values = tabs[TAB_MARKET_INDICATOR]
        if ws is not None and values:
            _check_header(TAB_MARKET_INDICATOR, values, mask=mask)
            existing, _bad, _blank = _parse_rows(MARKET_INDICATOR_SPEC, values[1:])
        else:
            existing = []
        known: dict = {}
        for rec in existing:
            known.setdefault(_mi_pk(rec), []).append(rec)
        batch: dict = {}
        for rec in incoming:
            batch.setdefault(_mi_pk(rec), []).append(rec)
        conflicts, fresh, present = [], {}, 0
        for pk, recs in batch.items():
            pool = known.get(pk, []) + recs
            clash = next(((a, b) for a in pool for b in pool if not _mi_same(a, b)), None)
            if clash is not None:
                old, new = clash
                conflicts.append({"key": pk, "existing_value_num": old["value_num"],
                                  "new_value_num": new["value_num"],
                                  "existing_value_unit": old["value_unit"],
                                  "new_value_unit": new["value_unit"]})
                continue
            if pk in known:
                present += len(recs)
            else:
                fresh[pk] = recs[0]
                present += len(recs) - 1
        if not fresh:
            return {"appended": 0, "already_present": present, "conflicts": conflicts}
        target = _worksheet_for_append(spreadsheet, TAB_MARKET_INDICATOR, tabs, mask=mask)
        all_pks = set(known) | set(fresh)
        out = []
        for pk, rec in fresh.items():
            row = _public(rec, MARKET_INDICATOR_SPEC)
            row["is_revised"] = _mi_revised(pk, all_pks)
            out.append(_serialize(MARKET_INDICATOR_SPEC, row))
        _append(target, out, retry=True)
        return {"appended": len(out), "already_present": present, "conflicts": conflicts}

    _sid, result = _run(op, mask=mask, write=True)
    return result

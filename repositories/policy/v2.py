"""repositories/policy/v2.py — V2 schema 「每保單一頁」(B2 拆自 policy_repository v19.206).

V2 schema:每張保單獨立 worksheet(policy_id 為 tab name),既支援巢狀資料結構也
能避開 V1「同 policy_id 多列」單頁過長問題。

包含:
- worksheet 管理:list_policy_worksheets / ensure_policy_worksheet /
  load_policy_worksheet / load_all_policy_worksheets / clear_load_all_ws_cache /
  upsert_fund_in_policy / delete_fund_in_policy / delete_policy_worksheet
- Sheet 工具:rename_sheet / get_sheet_title / list_user_sheets /
  list_user_folders / create_dashboard_sheet
- V2 data:compute_units / avg_nav_with_div_from_cumul_div_twd /
  is_v2_worksheet / detect_sheet_schema_version / estimate_dividend_split /
  load_policy_v2 / write_policy_v2 / load_all_policies_v2
- backup:copy_sheet_as_backup
- V2-only `_*`:`_sanitize_tab_name` / `_records_to_policy_df` /
  `_normalize_header_to_en` / `_normalize_div_cash_pct` / `_apply_v2_header_format`
"""
from __future__ import annotations

from typing import Any, Optional

import pandas as pd

from shared.converters import fx_rate_or_reason as _fx_ok
from shared.policy_tier import merge_sheet_tier, normalize_tier

from ._helpers import (
    ALL_COLS,
    DEFAULT_WORKSHEET,
    PolicySheetError,
    describe_sheet_exc,
    _is_worksheet_not_found,
    _normalize_float,
    _normalize_fx,
    _normalize_invest_twd,
    _record_invest_twd_parse_error,
    _row_to_list,
    _with_quota_retry,
    get_invest_twd_parse_errors,
    normalize_invest_twd_column,
    reset_invest_twd_parse_errors,
)
from .value_state import classify_policy_frame, parse_div_cash_pct


#     用於既有 Policies 平面 schema；新使用者建議用以下 API
# ══════════════════════════════════════════════════════════════════════

# 保留給 ledger / metadata 等內部 tab 的前綴，list_policy_worksheets 會過濾
_RESERVED_TAB_PREFIX = "_"

# Google Sheets worksheet 名禁字符
_BAD_TAB_CHARS = set("[]:\\?/*'\"")


def _sanitize_tab_name(policy_id: str) -> str:
    """把 policy_id 變成合法的 worksheet 名（禁字符換 _，長度 ≤ 100）。"""
    s = str(policy_id or "").strip()
    if not s:
        raise PolicySheetError("policy_id 不可為空")
    clean = "".join("_" if c in _BAD_TAB_CHARS else c for c in s)[:100]
    if clean.startswith(_RESERVED_TAB_PREFIX):
        raise PolicySheetError(f"policy_id 不能以 '{_RESERVED_TAB_PREFIX}' 開頭（保留給系統 tab）")
    return clean


def list_policy_worksheets(client: Any, sheet_id: str) -> list[str]:
    """回傳所有保單 tab 名（過濾掉 _ 開頭的系統 tab，如 _Ledgers）。"""
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
        names = [ws.title for ws in _with_quota_retry(sh.worksheets)]
    except Exception as e:
        raise PolicySheetError(f"列 worksheets 失敗：{describe_sheet_exc(e, sheet_id)}") from e
    return [n for n in names
            if not n.startswith(_RESERVED_TAB_PREFIX) and n != DEFAULT_WORKSHEET]


def ensure_policy_worksheet(client: Any, sheet_id: str, policy_id: str,
                            cols: int = 12, rows: int = 100) -> Any:
    """
    確保該 policy_id 的 worksheet 存在；不存在則建立並寫入表頭。
    回傳 worksheet 物件。
    """
    tab = _sanitize_tab_name(policy_id)
    if not sheet_id:
        raise PolicySheetError("開啟 Sheet 失敗：sheet_id 為空")
    try:
        sh = client.open_by_key(sheet_id)
    except Exception as e:
        # v18.41 強化錯誤訊息：gspread 例外 str(e) 常空白，補上型別與 ID 前綴
        _hint = f"[{type(e).__name__}] {e}" if str(e) else type(e).__name__
        _sid_hint = sheet_id[:12] + ("…" if len(sheet_id) > 12 else "")
        raise PolicySheetError(
            f"開啟 Sheet 失敗（ID `{_sid_hint}`）：{_hint}"
        ) from e

    try:
        ws = sh.worksheet(tab)
        # 確保表頭存在
        try:
            header = ws.row_values(1)
        except Exception:
            header = []
        if not header:
            # v18.171：用 update("A1",...) 強制 row 1 — append_row 會把 header
            # 塞到資料最末列（rows 1 空但 rows 2+ 有資料時），造成 schema 列
            # 被當資料寫進保單分頁。
            ws.update("A1", [list(ALL_COLS)])
        return ws
    except Exception:
        # tab 不存在 → 建立
        try:
            ws = sh.add_worksheet(title=tab, rows=rows, cols=cols)
            # v18.171：新建空 sheet 用 update("A1",...) 也比 append_row 穩
            # （行為一致、不依賴「資料範圍從哪算」的 gspread 細節）。
            ws.update("A1", [list(ALL_COLS)])
            return ws
        except Exception as e:
            raise PolicySheetError(f"建立 worksheet '{tab}' 失敗：{e}") from e


def _records_to_policy_df(records: list) -> pd.DataFrame:
    """gspread get_all_records → 正規化 + 過濾 schema 鬼列的保單 DataFrame。

    v18.200：從 load_policy_worksheet 抽出，讓 load_policy_worksheet（單分頁）與
    load_all_policy_worksheets（open 一次、重用 worksheet 物件）共用同一份解析邏輯。
    """
    if not records:
        return pd.DataFrame(columns=list(ALL_COLS))
    df = pd.DataFrame(records)
    # v19.432：中文表頭分頁(基金代號/淨投資金額/級別/幣別…)也要吃 —— 先映射到 v1 欄名,
    # 否則下方 reindex 到 ALL_COLS 時整批中文欄被丟掉 → 該分頁基金全漏(混合 Sheet 相容)。
    # 重用 EN_HEADERS_V2 SSOT;再把兩個 v2/v1 名稱衝突改成 v1 名(基金代號→fund_url、級別→policy_tier)。
    # guard `en not in df.columns`:已有真英文欄的分頁不被覆蓋(no-op),既有純英文 Sheet 行為零變化。
    _zh_to_v1 = {**EN_HEADERS_V2, "基金代號": "fund_url", "級別": "policy_tier"}
    df = df.rename(columns={zh: en for zh, en in _zh_to_v1.items()
                            if zh in df.columns and en not in df.columns})
    for c in ALL_COLS:
        if c not in df.columns:
            df[c] = ""
    df = df[list(ALL_COLS)].copy()
    # §1：逐列解析本金，無法解析的列帶「列號 + 主鍵」回報（不再靜默歸零）
    normalize_invest_twd_column(
        df, source="保單分頁", id_cols=("policy_id", "fund_url"))
    df["fx_at_buy"]  = df["fx_at_buy"].map(_normalize_fx)
    for c in ("policy_id", "policy_name", "fund_url", "invest_date",
              "currency", "notes", "policy_tier"):
        df[c] = df[c].fillna("").astype(str).str.strip()
    # 同 v1.load_policies：core/satellite（含中文「核心／衛星」）以外視為 ""（未設定）；
    # 寫回時未設定的列保留 Sheet 原值（`upsert_fund_in_policy` → `merge_sheet_tier`）。
    df["policy_tier"] = df["policy_tier"].map(lambda v: normalize_tier(v) or "")
    # v18.171/172：防禦性過濾 schema 鬼列（fund_url/invest_date/currency 三欄都是
    # 字面 schema key 的明顯鬼列；case-insensitive 擋大小寫兩種）。
    _fu_low = df["fund_url"].astype(str).str.lower()
    _id_low = df["invest_date"].astype(str).str.lower()
    _cc_low = df["currency"].astype(str).str.lower()
    _ghost_mask = (
        (_fu_low == "fund_url")
        & (_id_low == "invest_date")
        & (_cc_low == "currency")
    )
    if _ghost_mask.any():
        df = df[~_ghost_mask].copy()
    return df


def load_policy_worksheet(client: Any, sheet_id: str, policy_id: str) -> pd.DataFrame:
    """讀單一保單的所有基金列。tab 不存在回空 DataFrame（不丟錯）。"""
    tab = _sanitize_tab_name(policy_id)
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
        ws = sh.worksheet(tab)
    except Exception:
        return pd.DataFrame(columns=list(ALL_COLS))

    try:
        records = _with_quota_retry(ws.get_all_records)
    except Exception as e:
        raise PolicySheetError(f"讀取 '{tab}' 失敗：{e}") from e

    return _records_to_policy_df(records)


def load_all_policy_worksheets(client: Any, sheet_id: str) -> pd.DataFrame:
    """跨所有保單 tab 合併成一張 DataFrame（用於分組視圖、總配置統計）。

    v18.200（讀取治本）：open 試算表**一次**，`sh.worksheets()` 一次拿到所有分頁
    物件（同時當清單 + 讀取 handle），再逐分頁 get_all_records — 省掉原本「每分頁
    各 open_by_key 一次」的大量讀取（429 Quota 主因）。讀取數從 ~2+3N → ~2+N。

    v18.248（短 TTL 快取）：同 user session 反覆 rerun 仍會打 API 撞 429；加 60 秒
    TTL 快取（key=sheet_id），同 sheet 60 秒內第二次呼叫直接回 cached DataFrame
    `.copy()`（防外部 mutate）。`gspread.Client` 物件 unhashable，故走手動 dict
    而非 `infra/cache.py:_ttl_cache`。

    2026-09-26（docs/v2/49 §6.3 E-1 (a)）：本體移到
    `load_all_policy_worksheets_with_error`，本函式只取其第一個值 —— 回傳型別、
    值、快取行為（含「缺分頁的結果照舊快取 60 秒」）與改動前逐字相同。
    """
    return load_all_policy_worksheets_with_error(client, sheet_id)[0]


def load_all_policy_worksheets_with_error(
    client: Any, sheet_id: str,
) -> tuple[pd.DataFrame, list[dict]]:
    """同 `load_all_policy_worksheets`，另外交出**被略過的分頁**（docs/v2/49 §6.3 E-1 (a)）。

    Returns
    -------
    (DataFrame, skipped)
        DataFrame 與 `load_all_policy_worksheets` 完全相同；`skipped` 為
        `[{"tab": 分頁名, "error": "例外型別: 訊息"}]`（原文，不改寫、不截斷），
        沒有分頁被略過時為 `[]`。

    ⚠️ 快取語意沿用 v18.248（**缺分頁的結果照舊快取 60 秒**，§4.4 已登記）——
    本函式不改它，只把「當時略過了哪些分頁」與結果一起存進同一筆快取，
    所以快取命中時交出的 `skipped` 與當初那次讀取相同，不會變成「沒有略過」。
    """
    import time as _t
    _now = _t.time()
    _hit = _LOAD_ALL_WS_CACHE.get(sheet_id)
    if _hit is not None and (_now - _hit[0]) < _LOAD_ALL_WS_TTL:
        return _hit[1].copy(), [dict(_x) for _x in _hit[2]]
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
        all_ws = _with_quota_retry(sh.worksheets)
    except Exception as e:
        raise PolicySheetError(f"列 worksheets 失敗：{describe_sheet_exc(e, sheet_id)}") from e

    # 過濾出保單分頁（排除 _ 開頭系統 tab 與 legacy 單表 DEFAULT_WORKSHEET）
    policy_ws = [ws for ws in all_ws
                 if not ws.title.startswith(_RESERVED_TAB_PREFIX)
                 and ws.title != DEFAULT_WORKSHEET]
    if not policy_ws:
        _empty = pd.DataFrame(columns=list(ALL_COLS))
        _LOAD_ALL_WS_CACHE[sheet_id] = (_now, _empty, [])
        return _empty.copy(), []

    frames = []
    skipped: list[dict] = []
    for ws in policy_ws:
        try:
            records = _with_quota_retry(ws.get_all_records)
        except Exception as e:
            # 單一分頁失敗不影響其他（v18.200 既有行為）；§6.3 E-1 (a)：
            # 略過歸略過，**分頁名與原因要交出去**，不能讓持倉無聲少一張保單。
            skipped.append({"tab": ws.title, "error": f"{type(e).__name__}: {e}"})
            continue
        df = _records_to_policy_df(records)
        if not df.empty:
            df = df.assign(policy_id=ws.title)   # tab 名覆寫 policy_id（保證一致）
            frames.append(df)
    if not frames:
        _empty = pd.DataFrame(columns=list(ALL_COLS))
        _LOAD_ALL_WS_CACHE[sheet_id] = (_now, _empty, skipped)
        return _empty.copy(), [dict(_x) for _x in skipped]
    _result = pd.concat(frames, ignore_index=True)
    _LOAD_ALL_WS_CACHE[sheet_id] = (_now, _result, skipped)
    return _result.copy(), [dict(_x) for _x in skipped]


# v18.248: 60 秒 TTL 快取（key=sheet_id）— 配合「🔄 清空快取」按鈕
# 2026-09-26（49 §6.3 E-1 (a)）：值由 (時間, df) 擴為 (時間, df, 略過的分頁清單)。
_LOAD_ALL_WS_CACHE: dict = {}
_LOAD_ALL_WS_TTL = 60


def clear_load_all_ws_cache() -> None:
    """清空 load_all_policy_worksheets 的短 TTL 快取（手動失效用）。"""
    _LOAD_ALL_WS_CACHE.clear()


def upsert_fund_in_policy(
    client: Any, sheet_id: str, policy_id: str, row: dict,
) -> str:
    """
    在指定保單 tab 內 upsert 一檔基金（以 fund_url 為主鍵）。
    回傳 "inserted" / "updated"。
    自動 ensure tab 存在。

    級別欄（`policy_tier`）：更新既有列時走 `merge_sheet_tier` —— 這次沒有明確級別
    （空白／缺鍵）就**保留該格的 Sheet 原值**，不寫空白蓋掉客戶的設定；語意相同時也保留原拼法。
    本函式的呼叫端（全部寫入、批次加入、T7 套用起始部位）都沒有「客戶要清空級別」的語意。
    """
    tab = _sanitize_tab_name(policy_id)
    url = str(row.get("fund_url", "")).strip()
    if not url:
        raise PolicySheetError("upsert_fund_in_policy 必須提供 fund_url")

    ws = ensure_policy_worksheet(client, sheet_id, policy_id)
    # 強制覆寫 policy_id 為 tab 名（保證一致）
    row = dict(row)
    row["policy_id"] = tab

    try:
        all_values = ws.get_all_values()
    except Exception as e:
        raise PolicySheetError(f"讀取 '{tab}' 失敗：{e}") from e

    header = all_values[0] if all_values else list(ALL_COLS)
    try:
        url_idx = header.index("fund_url")
    except ValueError as e:
        raise PolicySheetError(f"'{tab}' 表頭缺 fund_url：{e}") from e
    # 升級表頭只在尾端追加欄位、不搬動既有欄 → 用升級前的表頭定位既有列的級別格。
    _tier_idx = header.index("policy_tier") if "policy_tier" in header else None

    # v18.183：表頭缺 ALL_COLS 任一欄（如舊表沒有 div_cash_pct/avg_nav_with_div）→
    # 升級表頭。OPTIONAL_COLS 接在尾端、純追加，既有欄位位置不變、既有資料列只是尾端
    # 多出空格，不會錯位；之後該列被 upsert 才補滿值。
    if any(c not in header for c in ALL_COLS):
        try:
            _hdr_last = chr(ord("A") + len(ALL_COLS) - 1)
            ws.update(f"A1:{_hdr_last}1", [list(ALL_COLS)])
        except Exception as e:
            raise PolicySheetError(f"升級 '{tab}' 表頭失敗：{e}") from e
        header = list(ALL_COLS)
        if all_values:
            all_values[0] = list(ALL_COLS)

    cols = ALL_COLS
    last_col_letter = chr(ord("A") + len(cols) - 1)

    found_row = None
    for r, line in enumerate(all_values[1:], start=2):
        if len(line) > url_idx and line[url_idx] == url:
            found_row = r
            _existing_tier = (line[_tier_idx]
                              if _tier_idx is not None and len(line) > _tier_idx else "")
            row["policy_tier"] = merge_sheet_tier(row.get("policy_tier"), _existing_tier)
            break
    values = _row_to_list(row, cols)

    try:
        if found_row is None:
            ws.append_row(values)
            return "inserted"
        ws.update(f"A{found_row}:{last_col_letter}{found_row}", [values])
        return "updated"
    except Exception as e:
        raise PolicySheetError(f"寫入 '{tab}' 失敗：{e}") from e


def delete_fund_in_policy(
    client: Any, sheet_id: str, policy_id: str, fund_url: str,
) -> bool:
    """從指定保單 tab 刪除一檔基金（fund_url 主鍵）。回傳是否真有刪到。"""
    tab = _sanitize_tab_name(policy_id)
    url = str(fund_url or "").strip()
    if not url:
        raise PolicySheetError("delete_fund_in_policy 必須提供 fund_url")

    try:
        sh = client.open_by_key(sheet_id)
        ws = sh.worksheet(tab)
    except Exception:
        return False

    try:
        all_values = ws.get_all_values()
    except Exception as e:
        raise PolicySheetError(f"讀取 '{tab}' 失敗：{e}") from e

    if not all_values:
        return False
    header = all_values[0]
    try:
        url_idx = header.index("fund_url")
    except ValueError:
        return False

    for r, line in enumerate(all_values[1:], start=2):
        if len(line) > url_idx and line[url_idx] == url:
            try:
                ws.delete_rows(r)
                return True
            except Exception as e:
                raise PolicySheetError(f"刪除 '{tab}' 列失敗：{e}") from e
    return False


def delete_policy_worksheet(client: Any, sheet_id: str, policy_id: str) -> bool:
    """刪除整個保單 tab（含所有基金）。回傳是否真有刪到。"""
    tab = _sanitize_tab_name(policy_id)
    try:
        sh = client.open_by_key(sheet_id)
        ws = sh.worksheet(tab)
    except Exception:
        return False
    try:
        sh.del_worksheet(ws)
        return True
    except Exception as e:
        raise PolicySheetError(f"刪除 worksheet '{tab}' 失敗：{e}") from e


# ──────────────────────────────────────────────────────────────────────
# v18.40 自動建立新 Sheet（免去使用者先到 Drive 開檔）
# ──────────────────────────────────────────────────────────────────────
def rename_sheet(client: Any, sheet_id: str, new_title: str) -> bool:
    """v18.48：重新命名既有 Google Sheet。需要編輯權限。"""
    if not sheet_id or not (new_title or "").strip():
        raise PolicySheetError("rename_sheet: sheet_id 或 new_title 為空")
    try:
        sh = client.open_by_key(sheet_id)
        sh.update_title(new_title.strip())
        return True
    except Exception as e:
        _hint = f"[{type(e).__name__}] {e}" if str(e) else type(e).__name__
        raise PolicySheetError(f"重新命名 Sheet 失敗：{_hint}") from e


def get_sheet_title(client: Any, sheet_id: str) -> str:
    """v18.48：取得 Sheet 目前的標題。失敗回空字串。"""
    if not sheet_id:
        return ""
    try:
        sh = client.open_by_key(sheet_id)
        return getattr(sh, "title", "") or ""
    except Exception:
        return ""


def list_user_sheets(client: Any, folder_id: str = "") -> list[dict]:
    """v18.45：列出使用者 Drive 內所有 Google Sheets。

    Args:
        client: gspread Client (OAuth)
        folder_id: 若提供，僅列該資料夾內的 Sheets；留空 = 列全部。

    需要 OAuth scope `drive.metadata.readonly`（或 drive.readonly）。
    回傳 [{"id": ..., "name": ...}, ...] 依名稱排序。

    v18.155：直接走 Drive v3 API（同 `list_user_folders`）加 `trashed=false` 過濾，
    取代原本 gspread `list_spreadsheet_files()`（會抓出已刪除 / trashed Sheets，造成
    UI 下拉出現殭屍項）。
    """
    url = "https://www.googleapis.com/drive/v3/files"
    q_parts = [
        'mimeType="application/vnd.google-apps.spreadsheet"',
        "trashed=false",
    ]
    if folder_id and folder_id.strip():
        q_parts.append(f'"{folder_id.strip()}" in parents')
    params = {
        "q": " and ".join(q_parts),
        "pageSize": 1000,
        "supportsAllDrives": True,
        "includeItemsFromAllDrives": True,
        "fields": "nextPageToken,files(id,name)",
    }
    files: list[dict] = []
    page_token: str | None = None
    try:
        while True:
            if page_token:
                params["pageToken"] = page_token
            resp = client.http_client.request("get", url, params=params)
            data = resp.json() if hasattr(resp, "json") else resp
            for f in (data.get("files") or []):
                _id, _nm = f.get("id"), f.get("name")
                if _id and _nm:
                    files.append({"id": _id, "name": _nm})
            page_token = data.get("nextPageToken")
            if not page_token:
                break
    except Exception as e:
        _hint = f"[{type(e).__name__}] {e}" if str(e) else type(e).__name__
        raise PolicySheetError(f"列出 Drive Sheets 失敗：{_hint}") from e
    files.sort(key=lambda x: x["name"].lower())
    return files


def list_user_folders(client: Any) -> list[dict]:
    """v18.146：列出使用者 Google Drive 內所有資料夾（含共享）。

    走 gspread http_client 打 Drive v3 API（不依賴 googleapiclient）。
    需要 OAuth scope `drive.metadata.readonly`。
    回傳 [{"id": ..., "name": ...}, ...] 依名稱排序。
    """
    url = "https://www.googleapis.com/drive/v3/files"
    params = {
        "q": 'mimeType="application/vnd.google-apps.folder" and trashed=false',
        "pageSize": 1000,
        "supportsAllDrives": True,
        "includeItemsFromAllDrives": True,
        "fields": "nextPageToken,files(id,name)",
    }
    folders: list[dict] = []
    page_token: str | None = None
    try:
        while True:
            if page_token:
                params["pageToken"] = page_token
            resp = client.http_client.request("get", url, params=params)
            data = resp.json()
            for f in (data.get("files") or []):
                _id, _nm = f.get("id"), f.get("name")
                if _id and _nm:
                    folders.append({"id": _id, "name": _nm})
            page_token = data.get("nextPageToken")
            if not page_token:
                break
    except Exception as e:
        _hint = f"[{type(e).__name__}] {e}" if str(e) else type(e).__name__
        raise PolicySheetError(f"列出 Drive 資料夾失敗：{_hint}") from e
    folders.sort(key=lambda x: x["name"].lower())
    return folders


def create_dashboard_sheet(client: Any,
                            title: str = "Fund Dashboard - 投資組合") -> tuple[str, str]:
    """建立新 Google Sheet 並回傳 (sheet_id, sheet_url)。
    OAuth 模式下 client 的 `drive.file` scope 已允許建立並擁有此檔。
    """
    try:
        sh = client.create(title)
    except Exception as e:
        raise PolicySheetError(f"建立 Sheet 失敗：{e}") from e
    sheet_id = getattr(sh, "id", "") or ""
    sheet_url = getattr(sh, "url", "") or (
        f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit" if sheet_id else "")
    if not sheet_id:
        raise PolicySheetError("建立 Sheet 後未取得 ID（gspread 回傳異常）")
    return sheet_id, sheet_url


# ════════════════════════════════════════════════════════════
# v18.149 — Schema v2（snapshot-only，內聯 _T7_State 持倉 + 多幣別現金）
# ════════════════════════════════════════════════════════════
# 設計目的：把舊 3-tab（保單分頁 + _T7_State + _Ledgers）的「**目前持倉**」內聯
# 到單張保單 worksheet。T7 變成純讀模擬器；user 真的加碼贖回時自己改 Sheet。
#
# 與 v1 的差異：
# - v1：保單分頁只有「規劃投入」(invest_twd / fx_at_buy)，實際持倉在 _T7_State.ledger_json
# - v2：保單分頁同時有「規劃投入」(invest_twd) + 「目前持倉」(units / avg_nav / avg_fx)
#       + 「多幣別現金部位」（item_type=cash 列）
# - v2 不需要 _Ledgers（T7 唯讀），不需要 _T7_State（資料內聯了）
#
# v1 → v2 migration 走 `scripts/migrate_v149_schema.py`。
# 偵測方式(v19.436):worksheet 第一列 header 含 `fund_code` / `基金代號` 即為 v2
# (取代原 item_type 鍵;v1 用 fund_url 無 fund_code,可乾淨區分)。
# v19.436 精簡:13 → 10 欄。移除 item_type(fund/cash 類型)、avg_nav_with_div(含息成本)、
# amount(現金金額) —— audit 確認前二者無實質下游消費者、amount 只給現金列(user 全無現金列
# 且無分析讀者)。保留 units/avg_nav/avg_fx 供 T7 持倉模擬(市值/損益);其餘為 user 主填。
# 重新排序:user 主填欄在前、T7 選填欄在後。**保留原中文 header 字串**(向後相容:舊 13 欄
# 分頁仍能被 EN_HEADERS_V2 依名映射讀回,多的 3 欄讀時自動丟棄、下次寫入即物理消失)。
ALL_COLS_V2: tuple[str, ...] = (
    "policy_id",
    "fund_code",
    "fund_name",
    "currency",
    "tier",              # "core" | "satellite" | ""
    "invest_twd",        # 投資金額（TWD，對帳單欄(4)）
    "div_cash_pct",      # v18.160: 配息「現金給付」百分比 (0~100)；單位數% = 100 - 該值
    "units",             # 持倉模擬選填（對帳單抄；空 → T7 不算市值）
    "avg_nav",           # 持倉模擬選填（平均買入單位成本）
    "avg_fx",            # 持倉模擬選填（平均買入匯率）
)

# v19.436 退役但保留常數定義:仍有 legacy caller import(cloud_io / v2_editor);
# 新 schema 全為基金列(無現金列),item_type 不再寫入 Sheet。
ITEM_TYPE_FUND = "fund"
ITEM_TYPE_CASH = "cash"

# v18.153：中文 header 雙向翻譯（Sheet 上顯示中文、程式內部仍用英文 col name）
# v19.436:移除 item_type/avg_nav_with_div/amount 三欄的翻譯;**保留其餘欄原字串**
# (EN_HEADERS_V2 依名反查,舊分頁 header 不變即可讀回)。
ZH_HEADERS_V2: dict[str, str] = {
    "policy_id":         "保單編號",
    "fund_code":         "基金代號",
    "fund_name":         "基金名稱",
    "currency":          "幣別",
    "tier":              "級別",
    "invest_twd":        "淨投資金額",
    "div_cash_pct":      "現金給付%",   # v18.160
    "units":             "持有單位數",
    "avg_nav":           "平均買入單位成本",
    "avg_fx":            "平均買入匯率",
}
EN_HEADERS_V2: dict[str, str] = {v: k for k, v in ZH_HEADERS_V2.items()}
# v19.436 相容別名:舊 13 欄分頁的 3 個退役中文 header,讀回時仍映到英文名(隨後 reindex
# 到 ALL_COLS_V2 時被丟棄),避免混合期舊分頁欄被誤當資料欄。
_LEGACY_ZH_ALIASES_V2: dict[str, str] = {
    "類型":               "item_type",
    "平均買入含息單位成本":  "avg_nav_with_div",
    "金額":               "amount",
}

# v18.153：欄位填寫責任分類（給 UI + Sheet 配色用）
# user 自行填寫（從對帳單抄）：黃底
USER_INPUT_COLS: tuple[str, ...] = (
    "policy_id", "fund_code", "invest_twd",
    "div_cash_pct",   # v18.160: user 從保險公司 APP 抄（如 80% 現金 / 20% 單位）
    "avg_nav", "avg_fx",   # T7 持倉模擬選填
)
# 自動填寫（MoneyDJ 抓 / 系統算 / 系統定）：灰底（read-only signal）
AUTO_COLS: tuple[str, ...] = (
    "fund_name", "currency", "tier", "units",
)


def _normalize_header_to_en(header_cell: str) -> str:
    """收到一個 header cell（可能是中文或英文）→ 回對應的英文 col name。
    認不出來就回原字串（向後相容 v1 schema 偵測）。"""
    s = str(header_cell or "").strip()
    return EN_HEADERS_V2.get(s, s)


def _finite_amount(v: Any) -> "tuple[Optional[float], Optional[str]]":
    """金額／單位數輸入：None／空／bool／非數值／NaN／±inf → (None, 原因)；其餘（含 0、負數，沿用舊算式語意）→ (float, None)。"""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None, "missing"
    if isinstance(v, bool) or type(v).__name__ in ("bool_", "bool"):
        return None, "bool"
    try:
        f = float(v)
    except (TypeError, ValueError, OverflowError):
        return None, "non_numeric"
    if f != f or f in (float("inf"), float("-inf")):
        return None, "nonfinite"
    return f, None


def compute_units_or_reason(invest_twd: Any, avg_nav: Any, avg_fx: Any) -> "tuple[Optional[float], Optional[str]]":
    """G3 正式修正：對帳單算式 units = invest_twd ÷ (avg_nav × avg_fx)。
    avg_fx／avg_nav 必須是正有限數（bool／NaN／inf／≤0／非數值／缺 → `(None, fx_*／nav_*)`）；
    invest_twd 缺／bool／非有限 → `(None, invest_*)`。**真 0 投資額 → `(0.0, None)`**（持倉數量 0 與匯率缺值分列）。
    合法輸入的算式與運算次序同舊版（`invest / (nav * fx)`），結果逐位元相同。"""
    fx, why = _fx_ok(avg_fx)
    if fx is None:
        return None, why
    nav, why = _fx_ok(avg_nav)
    if nav is None:
        return None, "nav_" + str(why)[3:]
    inv, why = _finite_amount(invest_twd)
    if inv is None:
        return None, "invest_" + str(why)
    return inv / (nav * fx), None


def compute_units(invest_twd: float, avg_nav: float, avg_fx: float) -> "Optional[float]":
    """v18.153 算式 units = invest_twd / (avg_nav × avg_fx)。**G3 正式修正：無法證明有效 → None（不再回 0.0）**；原因見 `compute_units_or_reason`。"""
    return compute_units_or_reason(invest_twd, avg_nav, avg_fx)[0]


def avg_nav_with_div_or_reason(
    avg_nav: Any, avg_fx: Any, units: Any, cumul_div_twd: Any,
) -> "tuple[Optional[float], Optional[str]]":
    """v18.157：含息單位成本 = avg_nav − 累積配息TWD ÷ (avg_fx × units)。
    G3 正式修正：fx／units／nav 須為正有限數、累積配息須為有限數（0 合法）；任一不成立 → `(None, 原因)`。
    公式結果 < 0 被截為 0 → `(0.0, "clamped_to_zero")`（公式截零）；結果恰為 0 → `(0.0, None)`（真 0）；兩者分列。"""
    fx, why = _fx_ok(avg_fx)
    if fx is None:
        return None, why
    units_f, why = _fx_ok(units)
    if units_f is None:
        return None, "units_" + str(why)[3:]
    nav_f, why = _fx_ok(avg_nav)
    if nav_f is None:
        return None, "nav_" + str(why)[3:]
    div, why = _finite_amount(cumul_div_twd)
    if div is None:
        return None, "div_" + str(why)
    result = nav_f - div / (fx * units_f)
    if result < 0:
        return 0.0, "clamped_to_zero"
    return result, None


def avg_nav_with_div_from_cumul_div_twd(
    avg_nav: float, avg_fx: float, units: float, cumul_div_twd: float,
) -> "Optional[float]":
    """v18.157 同名入口。G3 正式修正：無法證明有效 → None（不再回 0.0）；公式截零仍回 0.0（原因見 `avg_nav_with_div_or_reason`）。"""
    return avg_nav_with_div_or_reason(avg_nav, avg_fx, units, cumul_div_twd)[0]


def is_v2_worksheet(ws: Any) -> bool:
    """偵測單張 worksheet 是不是 v2 schema：

    v19.436:改以 `fund_code` / `基金代號` header 判定(取代退役的 item_type/類型)。
    v1 schema 用 `fund_url`(無 fund_code),故此鍵可乾淨區分 v1/v2;新 10 欄 schema
    與舊 13 欄 schema 皆含 fund_code → 兩者都正確判為 v2。
    讀檔失敗 / 無 header 一律回 False（caller 走 v1 fallback 安全）。
    """
    try:
        header = _with_quota_retry(ws.row_values, 1) or []
    except Exception:
        return False
    cells = [str(c).strip() for c in header]
    return "fund_code" in cells or "基金代號" in cells


def detect_sheet_schema_version(client: Any, sheet_id: str) -> str:
    """偵測整本 Sheet 是 v1 還是 v2：

    - 沒有任何保單 worksheet → "empty"（一張新 Sheet）
    - 至少一張保單分頁 header 含 item_type → "v2"
    - 否則 → "v1"（舊 schema 待升級）
    """
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
        tabs = [ws for ws in _with_quota_retry(sh.worksheets)
                if not ws.title.startswith("_") and ws.title != DEFAULT_WORKSHEET]
    except Exception as e:
        raise PolicySheetError(f"開啟 Sheet 失敗：{describe_sheet_exc(e, sheet_id)}") from e
    if not tabs:
        return "empty"
    for ws in tabs:
        if is_v2_worksheet(ws):
            return "v2"
    return "v1"



def split_fx_args(currency: Any, fetched_fx: Any) -> dict:
    """配息拆分的 FX 引數單一組裝處（UI 兩處共用；純函式、可單測）：
    current_fx＝取到的即時匯率經 G3 守衛（None／0／NaN／inf／bool／≤0／非數值 → None，**不補 0.0**）；
    same_currency＝僅當幣別字串**確證為 TWD** 才 True（空幣別／未知＝False，不當台幣）。"""
    ccy = str(currency or "").strip().upper()
    return {"current_fx": _fx_ok(fetched_fx)[0], "same_currency": ccy == "TWD"}


def invest_display_int(v: Any) -> "Optional[int]":
    """表格「投資金額」顯示值：缺／NaN／inf／bool／非數值 → None（顯示「—」），不崩、不補 0（修 `int(NaN)` 崩頁）。"""
    f, _ = _finite_amount(v)
    return None if f is None else int(f)


def aggregate_split_estimates(items: "list[tuple[str, dict]]") -> dict:
    """彙總配息拆分估算：只加總 `annual_div_twd` 非 None 的標的；其餘列入 `skipped`（`代號（原因）`），**不當 0**。"""
    tot = {"total_div": 0.0, "total_cash": 0.0, "total_reinv": 0.0, "skipped": []}
    for code, est in items:
        if est.get("annual_div_twd") is None:
            tot["skipped"].append(f"{code}（{est.get('fx_reason') or est.get('input_reason')}）")
            continue
        tot["total_div"] += est["annual_div_twd"]
        tot["total_cash"] += est["cash_twd"]
        tot["total_reinv"] += est["reinvest_twd"]
    return tot


def skipped_note(skipped: "list[str]") -> "Optional[str]":
    """缺匯率／輸入而未納入合計的提示行；有任何 skipped 就必顯示（含「全部標的皆缺」＝合計為 0 的情形）。"""
    if not skipped:
        return None
    return "  - 以下標的缺匯率或輸入，未納入上列合計（非 0）：" + "、".join(skipped)


def estimate_dividend_split(
    invest_twd: float,
    annual_div_rate_pct: float,
    div_cash_pct: float,
    avg_nav: float = 0.0,
    avg_fx: Any = None,          # G3：預設不再是 0.0（缺值≠0）
    current_fx: Any = None,      # G3：同上；缺 → fx_reason=current_fx_missing
    current_nav: float = 0.0,
    missing_as_none: bool = False,
    same_currency: bool = False,
) -> dict[str, Any]:
    """v18.160：依 user 設定的「現金給付%」拆分年配息估算。

    v18.273：分離「成本基礎 FX/NAV」與「配息折算 FX/NAV」 — user 反饋
    「組合買入的匯率固定，但轉配息由美元轉台必須要即時匯率」。
    - 成本基礎用 avg_* （買入時的歷史值，不變）
    - 配息折算用 current_*（未傳則 fallback 到 avg_*，向後相容）

    Args:
        invest_twd: 淨投資金額 (TWD)
        annual_div_rate_pct: 年配息率 (%)，如 6 表示 6%
        div_cash_pct: 配息現金給付百分比 (0~100)
        avg_nav: 平均買入單位成本
        avg_fx: 平均買入匯率
        current_fx: 配息發放當下匯率（傳 0 視為「等同 avg_fx」）
        current_nav: 配息發放當下 NAV（用於再投入新單位數，傳 0 → 用 avg_nav）
        missing_as_none: 預設 False＝回傳與改動前相同（舊 UI 呼叫端依賴 float 回傳）。True（新消費端 opt-in）：
            `div_cash_pct` 為 missing 或 unknown 時，現金／再投入拆分一律回 None；為 value 時以 parse 出的數值計算
            （如 "50%" → 50.0）。**本函式刻意不傳 `confirmed`**：目前沒有任何「使用者確實明確輸入 0／100」的確證來源，
            故恰為 0 或 100 一律 unknown（日後若有確證來源，再由呼叫端以 parse_div_cash_pct(confirmed=True) 先判）。

    G3 帳本 FX 正式修正（預設行為改變，非 opt-in）：
        - 依賴當期 FX 的欄位（annual_div_twd／cash_twd／reinvest_twd／new_units／fx_ratio）只在 avg_fx 與 current_fx
          **皆為有效正有限數**時才有值；任一為 None／0／空／bool／NaN／inf／≤0／非數值 → 這些欄位 None，
          `fx_reason` 帶原因碼（`avg_fx_*`／`current_fx_*`）。不再以 `fx_ratio=1.0` 中性替代，也不以平均匯率冒當期匯率。
        - `same_currency=True`（呼叫端已確證基金幣別＝TWD、無匯兌）才可用 ratio=1.0、eff_fx=1.0。
        - 不依賴 FX 的已證 TWD 量獨立保留：`annual_div_cost_basis_twd`／`cash_cost_basis_twd`／`reinvest_cost_basis_twd`
          （＝投資額 × 配息率 × 現金%，不含匯率變動；與「按當期匯率折算」分列）。
        - invest_twd／annual_div_rate_pct／div_cash_pct 缺／bool／非有限／非數值 → 全部金額欄 None，`input_reason` 帶原因（不補 0）。
        - 有效輸入的數值與運算次序同舊版，逐位元相同。

    Returns:
        dict 含：
        - annual_div_twd:  年配息折算 TWD（用 current_fx）
        - cash_twd:        年現金給付部分 TWD
        - reinvest_twd:    年再投入部分 TWD
        - new_units:       年新增單位數（用 current_nav × current_fx 還原）
        - cash_pct / unit_pct: echo back
        - fx_ratio:        current_fx / avg_fx（>1 為新台幣貶值對配息有利）
    """
    # 4B：三態只以「附加欄位」標記；預設維持現況回傳（舊 UI 呼叫端 data_editor 清格會傳 NaN／None，
    # 其算術路徑依賴 float 回傳；舊 UI 凍結不得改，故預設不改型別與數值＝仍沿用現況猜值）。
    # 新消費端以 `missing_as_none=True` opt-in：缺值或無確證（unknown：恰為 0／100 無法與舊填充區分、超界、無法解析）時
    # 現金／再投入拆分回 None（Missing≠0，不猜 0、不猜 100、不猜全配或全再投）。
    _dcp_state = parse_div_cash_pct(div_cash_pct)
    _inv_v, _inv_why = _finite_amount(invest_twd)
    _rate_v, _rate_why = _finite_amount(annual_div_rate_pct)
    _none_amt = {"annual_div_twd": None, "cash_twd": None, "reinvest_twd": None, "new_units": None,
                 "fx_ratio": None, "annual_div_cost_basis_twd": None, "cash_cost_basis_twd": None,
                 "reinvest_cost_basis_twd": None, "fx_reason": None, "input_reason": None,
                 "div_cash_pct_state": _dcp_state.state, "div_cash_pct_raw": div_cash_pct}
    if _inv_v is None or _rate_v is None:
        return {**_none_amt, "cash_pct": None, "unit_pct": None,
                "input_reason": ("invest_" + str(_inv_why)) if _inv_v is None else ("rate_" + str(_rate_why))}
    # ── 匯率解析（G3）：只在可證明有效時才有當期折算；same_currency 才可用 1 ──
    _fx_reason = None
    afx = eff_fx = fx_ratio = None
    if same_currency:
        afx = eff_fx = fx_ratio = 1.0
    else:
        _a, _aw = _fx_ok(avg_fx)
        _c, _cw = _fx_ok(current_fx)
        if _a is None:
            _fx_reason = "avg_" + str(_aw)
        elif _c is None:
            _fx_reason = "current_" + str(_cw)
        else:
            afx, eff_fx = _a, _c
            fx_ratio = eff_fx / afx
    if missing_as_none and _dcp_state.state in ("missing", "unknown"):
        _cb = _inv_v * _rate_v / 100.0
        return {
            **_none_amt,
            "annual_div_twd": None if fx_ratio is None else _inv_v * _rate_v / 100.0 * fx_ratio,
            "cash_twd": None, "reinvest_twd": None, "new_units": None,
            "fx_ratio": fx_ratio, "fx_reason": _fx_reason, "annual_div_cost_basis_twd": _cb,
            "cash_pct": None, "unit_pct": None,
        }
    if missing_as_none and _dcp_state.state == "value":
        div_cash_pct = _dcp_state.value      # opt-in 路徑：數值必須用 parse 出的值（如 "50%" → 50.0），與狀態一致
    inv, rate = _inv_v, _rate_v
    try:                                   # div_cash_pct 沿用 4B 既有契約（非 FX；三態另由 missing_as_none／div_cash_pct_state 揭露）
        cash_pct = max(0.0, min(100.0, float(div_cash_pct or 0)))
    except (TypeError, ValueError):
        cash_pct = 0.0
    _cb_total = inv * rate / 100.0                      # 不含匯率變動的年配息（成本基礎 TWD）
    _cb_cash = _cb_total * cash_pct / 100.0
    _cb = {"annual_div_cost_basis_twd": _cb_total, "cash_cost_basis_twd": _cb_cash,
           "reinvest_cost_basis_twd": _cb_total - _cb_cash}
    if fx_ratio is None:
        return {**_none_amt, **_cb, "cash_pct": cash_pct, "unit_pct": 100.0 - cash_pct, "fx_reason": _fx_reason}
    annual_div_twd = inv * rate / 100.0 * fx_ratio
    cash_twd = annual_div_twd * cash_pct / 100.0
    reinvest_twd = annual_div_twd - cash_twd
    # 再投入新單位數：用「配息時的 NAV × FX」還原 local 後 ÷ NAV；NAV 無法證明有效 → None（不補 0）
    _anav, _ = _fx_ok(avg_nav)
    _cnav, _ = _fx_ok(current_nav)
    eff_nav = _cnav if _cnav is not None else _anav     # current_nav 缺／0 → 沿用既有語意改用 avg_nav
    new_units = None if eff_nav is None else reinvest_twd / (eff_nav * eff_fx)
    return {
        "annual_div_twd": annual_div_twd,
        "cash_twd": cash_twd,
        "reinvest_twd": reinvest_twd,
        "new_units": new_units,
        "fx_ratio": fx_ratio,
        **_cb,
        "fx_reason": None,
        "input_reason": None if new_units is not None else "nav_unavailable",
        "cash_pct": cash_pct,
        "unit_pct": 100.0 - cash_pct,
        "div_cash_pct_state": _dcp_state.state,
        "div_cash_pct_raw": div_cash_pct,
    }


def _normalize_div_cash_pct(v: Any) -> float:
    """v18.160：配息現金給付百分比 (0~100)。
    缺值/解析失敗 → 100（多數保單預設「全部現金給付」）。
    超界 → clip 到 [0, 100]。
    """
    if v is None or v == "" or (isinstance(v, float) and pd.isna(v)):
        return 100.0
    if isinstance(v, (int, float)):
        n = float(v)
    else:
        s = str(v).replace("%", "").replace(",", "").strip()
        if not s:
            return 100.0
        try:
            n = float(s)
        except (TypeError, ValueError):
            return 100.0
    if n < 0:
        return 0.0
    if n > 100:
        return 100.0
    return n


def load_policy_v2(client: Any, sheet_id: str, policy_id: str) -> pd.DataFrame:
    """讀單張 v2 保單分頁，回 DataFrame（10 欄齊備,v19.436）。

    若該 worksheet 不存在或非 v2 schema → 回空 DataFrame（10 欄 header 齊）。
    """
    # §1：本次載入的本金解析失敗清單為 replace 語意，進場先清空
    reset_invest_twd_parse_errors()
    empty = pd.DataFrame(columns=list(ALL_COLS_V2))
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
        title = _sanitize_tab_name(policy_id)
        try:
            ws = _with_quota_retry(sh.worksheet, title)
        except Exception:
            return empty
        if not is_v2_worksheet(ws):
            return empty
        rows = _with_quota_retry(ws.get_all_records) or []
    except Exception as e:
        raise PolicySheetError(f"讀取 v2 保單分頁失敗：{e}") from e
    if not rows:
        return empty
    df = pd.DataFrame(rows)
    # v18.153：rename 中文 header → 英文 col name（向後相容雙語）
    # v19.436:併入退役欄別名(類型/含息成本/金額),讓舊 13 欄分頁的中文欄先映到英文名,
    # 隨後 reindex 到 ALL_COLS_V2(10 欄)時被丟棄 —— 不殘留中文欄。
    _zh2en = {**EN_HEADERS_V2, **_LEGACY_ZH_ALIASES_V2}
    df = df.rename(columns={zh: en for zh, en in _zh2en.items()
                              if zh in df.columns and en not in df.columns})
    for c in ALL_COLS_V2:
        if c not in df.columns:
            df[c] = ""
    df = df[list(ALL_COLS_V2)].copy()
    # 4B（讀取側）：正規化之前先留下三態＋原值（value／missing／unknown）；不覆寫、不改 Sheet；
    # 下方 `_normalize_*` 的輸出（0／100 預設）維持原樣，寫入側不動。消費端以 `df.attrs["value_states"]` 判斷哪些 0／100 不可當真。
    _value_states = classify_policy_frame(df)
    df["units"]            = df["units"].map(_normalize_float)
    df["avg_nav"]          = df["avg_nav"].map(_normalize_float)
    df["avg_fx"]           = df["avg_fx"].map(_normalize_float)
    # §1：逐列解析本金，無法解析的列帶「列號 + 主鍵」回報（不再靜默歸零）
    normalize_invest_twd_column(
        df, source=f"v2/{policy_id}", id_cols=("policy_id", "fund_code"))
    # v18.160：div_cash_pct 預設 100（全現金給付）；舊 Sheet 缺欄補 100；超界 clip
    df["div_cash_pct"]     = df["div_cash_pct"].map(_normalize_div_cash_pct)
    df.attrs["value_states"] = _value_states
    return df


import re as _re
_THOUSANDS_RE = _re.compile(r"^\d{1,3}(,\d{3})+(\.\d+)?$")


def _parse_fx_cell(raw: Any) -> "tuple[Optional[float], Optional[str]]":
    """G3 私帳 FX 儲存格解析：去前後空白可接受（"31.5 "／" 31.5"）；**嚴格**千分位（"1,234.5"：每三位一組）可接受；
    其餘（"abc"、"1,2,3"、0、空白、NaN、bool、≤0…）→ (None, 原因)。不修改、不猜、不補。"""
    if isinstance(raw, str):
        t = raw.strip()
        if _THOUSANDS_RE.match(t):
            raw = t.replace(",", "")
    return _fx_ok(raw)


def _preserve_raw_cell(raw: Any) -> Any:
    """寫回時**保留使用者原始儲存格原文**（逐字）：str／bool／int／float 原樣；None／pandas 缺值／NaN／±inf（無原文可保留，
    且 inf 無法序列化）→ ""。只有本程式計算的衍生欄位（如 units）才可因解析失敗而留空。"""
    if raw is None:
        return ""
    if hasattr(raw, "item") and not isinstance(raw, (str, bytes)):     # numpy 純量 → Python 原生
        try:
            raw = raw.item()
        except Exception:                                              # noqa: BLE001
            return ""
    if isinstance(raw, float) and (raw != raw or raw in (float("inf"), float("-inf"))):
        return ""
    if isinstance(raw, (str, bool, int, float)):
        return raw
    return str(raw)


def write_policy_v2(
    client: Any, sheet_id: str, policy_id: str, df: pd.DataFrame,
    *, keep_sheet_tier: bool = False, fx_issues: "Optional[list]" = None,
) -> int:
    """整 tab 覆寫單張 v2 保單分頁（user 點「💾 存到雲端」時呼叫）。

    df 缺欄會自動補空字串；多餘欄會被丟掉（只寫 ALL_COLS_V2 10 欄,v19.436）。
    回傳寫入列數（不含 header）。

    keep_sheet_tier=True（「全部寫入」用）：覆寫前先讀該分頁現有的級別欄。
    ~~每列走 `merge_sheet_tier` —— df 沒有明確級別的列**保留 Sheet 原值**（不寫空白、不洗掉認不得的值）。~~
    （2026-10-11 更正：b8aa0ec 起只有「單列代號」走 `merge_sheet_tier`，同代號多列會被寫成空白，
    上句已不符現況。）現行：
    - 單列代號 → `merge_sheet_tier`：df 沒有明確級別 → 保留 Sheet 原值（含認不得的值）。
    - 同代號多列 → `_multi_row_tier_out`：df 沒有明確級別的列，Sheet 上能給它的值只有一種語意
      → 保留 Sheet 原拼法；有兩種以上（core／satellite 互衝、認不得的字串、或有的設定有的留白
      而對不上是哪一列）→ 丟 `PolicyTierConflictError`，**整張分頁不寫**（客戶 2026-10-11 裁示）。
    - df 有明確級別的列照舊以 df 為準。
    讀不到現有分頁 → 丟 `PolicySheetError`，**不清空分頁**（讀與衝突判定都在 clear 之前）。
    預設 False：編輯器等「df 就是使用者要的整張表」的呼叫端行為不變。
    """
    _ws_created = False
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
        title = _sanitize_tab_name(policy_id)
        try:
            ws = _with_quota_retry(sh.worksheet, title)
        except Exception as _e_ws:
            # v18.253：只在「真的找不到分頁」時才 add_worksheet；
            # 429 quota / 其他 API 錯誤一律 raise，避免誤判成「不存在」→
            # 試圖建立 → 撞既存分頁拿 400 Invalid addSheet。
            if not _is_worksheet_not_found(_e_ws):
                raise
            ws = _with_quota_retry(
                sh.add_worksheet, title=title,
                rows=max(len(df) + 5, 20),
                cols=len(ALL_COLS_V2) + 2)
            _ws_created = True
    except Exception as e:
        raise PolicySheetError(f"開啟/建立保單分頁失敗：{e}") from e

    # 現有級別：fund_code（大寫）→ 該代號在分頁中每一列的 Sheet 原字串（清單長度 ＝ 出現次數）。
    # 只在 keep_sheet_tier 且分頁原本就存在時讀。
    _sheet_tier_by_code: dict[str, list[str]] = {}
    if keep_sheet_tier and not _ws_created:
        try:
            _existing = _with_quota_retry(ws.get_all_values) or []
        except Exception as e:
            raise PolicySheetError(f"讀取 '{title}' 失敗：{e}") from e
        _sheet_tier_by_code = _tier_by_code_from_values(_existing)

    norm = df.copy()
    for c in ALL_COLS_V2:
        if c not in norm.columns:
            norm[c] = ""
    norm = norm[list(ALL_COLS_V2)].copy()
    # 整列空（全部欄都空白或 NaN）剔除；pandas NaN.str == 'nan' 要排除
    def _cell_empty(v):
        if v is None:
            return True
        if isinstance(v, float) and pd.isna(v):
            return True
        return str(v).strip() in ("", "nan", "NaN", "None")
    norm = norm[norm.apply(lambda r: not all(_cell_empty(v) for v in r), axis=1)]

    # v19.436:10 欄 schema,全為基金列(不再有現金列)。無 fund_code 的列跳過
    # (§1:不寫幽靈列)。units 用公式自動算(給 T7 模擬用;user override 非零則優先)。
    # 欄序必須與 ALL_COLS_V2 完全一致。
    rows_out: list[list] = [
        [ZH_HEADERS_V2[c] for c in ALL_COLS_V2],   # 中文 header 列
    ]
    # keep_sheet_tier：單列代號走 `merge_sheet_tier`；某代號在這張分頁的 Sheet 或 df 裡出現多於
    # 一次（例如分批買進）→ 走 `_multi_row_tier_out`。同代號多列之間沒有可靠的對齊鍵 —— 只用代號
    # 會把 A 列的級別保留到 B 列；依「第 k 次出現」對齊，客戶在 Sheet 上調換列序（或備份後調過再
    # 還原）時一樣會把 core 寫到未設定的那一列。兩者都是捏造客戶沒設的級別，所以不做列對列對齊。
    # ~~⚠️ 刻意取捨：同代號多列、且 session 判為未設定的列，若 Sheet 上原本有值會被寫成空白~~
    # ~~—— 與 e6b4702 之前的既有行為相同；寧可寫空白，也不把別列的級別搬過來。~~
    # 2026-10-11 客戶裁示推翻上面的取捨：寫成空白會把客戶明示的級別無聲清掉（JSON 還原後最明顯）。
    # 現行：Sheet 能給未設定列的值只有一種語意 → 保留；不只一種 → 該保單整張不寫、丟衝突。
    _df_tiers_by_code: dict[str, list] = {}
    _code_disp: dict[str, str] = {}
    _multi_out: dict[str, list[str]] = {}
    _conflict_codes: list[str] = []
    if keep_sheet_tier:
        for _c, _t in zip(norm["fund_code"], norm["tier"]):
            _cu = str(_c or "").strip().upper()
            if _cu:
                _df_tiers_by_code.setdefault(_cu, []).append(_t)
                _code_disp.setdefault(_cu, str(_c).strip())
        for _cu, _tiers in _df_tiers_by_code.items():
            _sheet_list = _sheet_tier_by_code.get(_cu, [])
            if _sheet_list and (len(_sheet_list) > 1 or len(_tiers) > 1):
                _plan = _multi_row_tier_out(_tiers, _sheet_list)
                if _plan is None:
                    _conflict_codes.append(_code_disp[_cu])
                else:
                    _multi_out[_cu] = _plan
        if _conflict_codes:
            # 讀在 clear 之前、這裡也在 clear 之前 → 衝突時整張分頁一格都不動。
            raise PolicyTierConflictError(_conflict_codes)
    _multi_pos: dict[str, int] = {}
    for _, r in norm.iterrows():
        _code = str(r.get("fund_code", "") or "").strip()
        if not _code:
            continue   # 跳過無代號列(舊現金列 / 空列)
        _tier_out = str(r.get("tier", "") or "")
        if keep_sheet_tier:
            _cu = _code.upper()
            _sheet_list = _sheet_tier_by_code.get(_cu, [])
            if _cu in _multi_out:
                # 依該代號在 df 中的列序取用（不是對齊 Sheet 列序 —— 見 `_multi_row_tier_out`）
                _k = _multi_pos.get(_cu, 0)
                _multi_pos[_cu] = _k + 1
                _tier_out = _multi_out[_cu][_k]
            elif len(_sheet_list) == 1 and len(_df_tiers_by_code.get(_cu, [])) == 1:
                _tier_out = merge_sheet_tier(r.get("tier"), _sheet_list[0])
        _avg_nav = _normalize_float(r.get("avg_nav", 0))
        _fx_raw = r.get("avg_fx")
        _avg_fx, _fx_why = _parse_fx_cell(_fx_raw)   # G3：解析失敗 → None（衍生欄位 units 留空），但**使用者原始 FX 儲存格原文照寫回**
        if _fx_why is not None and fx_issues is not None:
            fx_issues.append({"fund_code": _code, "reason": _fx_why})
        _inv_twd = _normalize_invest_twd(r.get("invest_twd", 0))
        _u_user = _normalize_float(r.get("units", 0))
        _u_calc = compute_units(_inv_twd, _avg_nav, _avg_fx)
        if _u_calc is None:                           # 無法由對帳單算式算出：僅保留使用者自填且 >0 的單位數，否則留空（不補 0）
            _u_final = _u_user if _u_user > 0 else ""
        else:
            _u_final = _u_user if (_u_user > 0 and abs(_u_user - _u_calc) > 0.5) else _u_calc
        rows_out.append([
            str(r.get("policy_id", "") or ""),
            _code,
            str(r.get("fund_name", "") or ""),
            str(r.get("currency", "") or ""),
            _tier_out,
            _inv_twd,
            _normalize_div_cash_pct(r.get("div_cash_pct", "")),
            _u_final,
            _avg_nav,
            _avg_fx if _avg_fx is not None else _preserve_raw_cell(_fx_raw),   # 有效→float（同舊版）；無效→原文（不銷毀使用者輸入）
        ])
    try:
        _with_quota_retry(ws.clear)
        _with_quota_retry(ws.update, "A1", rows_out)
        # v18.153：header 配色 — user-input 黃、auto 灰
        _apply_v2_header_format(ws)
    except Exception as e:
        raise PolicySheetError(f"寫入 v2 保單分頁失敗：{e}") from e
    return len(rows_out) - 1


class PolicyTierConflictError(PolicySheetError):
    """「全部寫入」時同代號多列的 Sheet 級別無法判定為同一語意 → 該保單分頁整張不寫。

    `str(e)` 即客戶裁示（2026-10-11）的提示字句；`codes` 為衝突代號（依 df 首次出現序）。
    """

    def __init__(self, codes: list[str]):
        self.codes = list(codes)
        super().__init__(f"❌ 級別設定衝突：{'、'.join(self.codes)}，未寫入此保單。")


def _multi_row_tier_out(df_tiers: list, sheet_raws: list) -> list[str] | None:
    """同代號多列（客戶 2026-10-11 裁示）：回傳該代號每一 df 列要寫的級別字串（依 df 列序）；
    Sheet 上能給「未設定列」的值不只一種語意 → 回 `None`（衝突，呼叫端整張保單不寫）。

    不做列對列對齊（列序不可靠，見 `write_policy_v2`）。做法：
    1. df 有明確級別的列 → 以 df 為準；Sheet 上若還有一格語意相同 → 寫那一格的原拼法並「用掉」它
       （與 `merge_sheet_tier` 的保留原拼法一致），沒有 → 寫 `core` / `satellite`。
    2. 剩下沒被用掉的 Sheet 格，就是能給 df 未設定列的全部候選。候選只有一種語意 → 保留
       （拼法依剩餘 Sheet 格的出現序取用 —— 語意全同，列序只影響拼法、不決定級別）。
       - 留白算一種（「未設定」）；df 未設定列多於剩餘 Sheet 格（session 多出的列）→ 候選含留白。
       - 認不得的字串（如「核心資產」）→ 無法判定與其他列語意相同 → 衝突。
       - core 與 satellite 並存、或某語意與留白並存（對不上哪一列是留白）→ 衝突。
    3. 只要有未設定列，Sheet **全部格子**（含已被第 1 步用掉的）的非空明示級別超過一種語意、
       或有認不得的字串 → 衝突（2026-10-11 稽核必修 1：只看剩下的格會依列序配對捏造級別）。
       df 每列都明確時不判衝突（session 明示優先，例如讀回後 [core, satellite] 照常寫入）。
    """
    out: list = [None] * len(df_tiers)
    left = list(sheet_raws)          # 尚未被 df 明確列用掉的 Sheet 原字串
    unset_idx: list[int] = []
    n_unmatched = 0                  # df 明確列在 Sheet 上找不到同語意格 → 取代了哪一格不可知
    for i, t in enumerate(df_tiers):
        want = normalize_tier(t)
        if want is None:
            unset_idx.append(i)
            continue
        j = next((j for j, raw in enumerate(left) if normalize_tier(raw) == want), None)
        if j is None:
            out[i] = want
            n_unmatched += 1
        else:
            out[i] = str(left.pop(j))
    if not unset_idx:
        return out
    # 2026-10-11 稽核必修 1：先看 Sheet 上「全部格子」（不扣掉被 df 明確列用掉的）的非空明示級別。
    # 只看剩下的格會出事：Sheet [core, satellite]、df [satellite, 未設定] → satellite 被用掉後
    # 剩下只有 core → 判無衝突 → 把 core 寫進未設定列 ＝ 依列序配對＋捏造。
    # 有任何未設定列、且全部格子出現兩種以上語意（或有認不得的字串）→ 衝突。
    all_kinds: set = set()
    for raw in sheet_raws:
        s = str(raw).strip()
        if s:
            n = normalize_tier(s)
            if n is None:
                return None
            all_kinds.add(n)
    if len(all_kinds) > 1:
        return None
    kinds: set = set()
    for raw in left:
        s = str(raw).strip()
        if not s:
            kinds.add("")
            continue
        n = normalize_tier(s)
        if n is None:
            return None
        kinds.add(n)
    if len(left) - n_unmatched < len(unset_idx):
        kinds.add("")
    if len(kinds) > 1:
        return None
    for k, i in enumerate(unset_idx):
        out[i] = str(left[k]) if k < len(left) else ""
    return out


def _tier_by_code_from_values(values: list) -> dict[str, list[str]]:
    """`ws.get_all_values()` → {基金代號(大寫): [該代號每一列的級別格原字串, …]}。

    表頭可為 v2 中文（基金代號／級別）、v2 英文（fund_code／tier），或混在 v2 Sheet 裡的
    v1 分頁（fund_url／policy_tier）。同代號多列**全部列出**，讓呼叫端知道出現次數
    與每一格的值（~~`write_policy_v2` 只保留單列代號~~ → 2026-10-11 起多列代號走
    `_multi_row_tier_out` —— 見 `write_policy_v2` 的說明）。認不出表頭 → 空 dict。
    """
    if not values:
        return {}
    _hdr = [_normalize_header_to_en(h) for h in values[0]]
    _code_idx = _hdr.index("fund_code") if "fund_code" in _hdr else None
    _url_idx = _hdr.index("fund_url") if "fund_url" in _hdr else None
    if "tier" in _hdr:
        _tier_idx = _hdr.index("tier")
    elif "policy_tier" in _hdr:
        _tier_idx = _hdr.index("policy_tier")
    else:
        return {}
    if _code_idx is None and _url_idx is None:
        return {}
    from repositories.policy.v1 import _extract_code_from_url  # noqa: PLC0415
    out: dict[str, list[str]] = {}
    for _line in values[1:]:
        if _code_idx is not None:
            _c = str(_line[_code_idx]).strip() if len(_line) > _code_idx else ""
        else:
            _c = (_extract_code_from_url(str(_line[_url_idx]))
                  if len(_line) > _url_idx else "")
        _c = str(_c or "").strip().upper()
        if not _c:
            continue
        out.setdefault(_c, []).append(
            str(_line[_tier_idx]) if len(_line) > _tier_idx else "")
    return out


def _apply_v2_header_format(ws: Any) -> None:
    """v18.153：把 v2 worksheet 的 header 列依 user-input/auto 上色。

    - USER_INPUT_COLS → 黃底 (#fff2cc)
    - AUTO_COLS       → 灰底 (#e0e0e0)
    全部 bold。配色失敗（gspread format API 例外）不拋，靜默放過。
    """
    user_bg = {"red": 1.0, "green": 0.949, "blue": 0.8}      # #fff2cc
    auto_bg = {"red": 0.878, "green": 0.878, "blue": 0.878}  # #e0e0e0
    bold = {"bold": True}
    user_ranges: list[str] = []
    auto_ranges: list[str] = []
    for i, c in enumerate(ALL_COLS_V2):
        col_letter = chr(ord("A") + i)
        rng = f"{col_letter}1"
        if c in USER_INPUT_COLS:
            user_ranges.append(rng)
        else:
            auto_ranges.append(rng)
    try:
        if user_ranges:
            _with_quota_retry(
                ws.format, user_ranges,
                {"backgroundColor": user_bg, "textFormat": bold})
        if auto_ranges:
            _with_quota_retry(
                ws.format, auto_ranges,
                {"backgroundColor": auto_bg, "textFormat": bold})
    except Exception:
        pass  # smoke-allow-pass — 配色失敗不影響資料正確性


def _v1_frame_to_v2(df_v1: pd.DataFrame) -> pd.DataFrame:
    """把 v1/英文 schema 分頁映射到 v2 schema 欄位(混合 Sheet 相容,v19.432)。

    同一本 Sheet 可能同時有 v2(含 item_type/類型)與 v1(fund_url/policy_tier)分頁 ——
    偵測回 v2 時,原本 `load_all_policies_v2` 會**跳過 v1 分頁 → 那些基金整批漏掉**
    (user 2026-08-11 回報「抓不到所有基金」的直接根因)。這裡把 v1 欄位改名到 v2 名:
      fund_url → fund_code(裸代號原樣通過 `_extract_code_from_url`)、policy_tier → tier、
      fx_avg → avg_fx;v1 分頁全為基金列 → 補 item_type=fund。其餘同名欄(policy_id /
      invest_twd / currency / units / avg_nav / avg_nav_with_div / div_cash_pct)直接沿用。
    """
    from repositories.policy.v1 import _extract_code_from_url
    out = df_v1.copy()
    # schema-leak 鬼列過濾(與 _records_to_policy_df 同一防線):header 字面值被當資料寫入的
    # 舊產物,三欄皆等於自己欄名 → 丟掉,否則 _extract_code_from_url("fund_url")="FUND_URL"
    # 會變幽靈基金(稽核 FINDING 2)。
    if {"fund_url", "invest_date", "currency"}.issubset(out.columns):
        _ghost = ((out["fund_url"].astype(str).str.lower() == "fund_url")
                  & (out["invest_date"].astype(str).str.lower() == "invest_date")
                  & (out["currency"].astype(str).str.lower() == "currency"))
        if _ghost.any():
            out = out[~_ghost].copy()
    if "fund_url" in out.columns and "fund_code" not in out.columns:
        out["fund_code"] = out["fund_url"].map(lambda u: _extract_code_from_url(str(u)) or "")
    _ren = {"policy_tier": "tier", "fx_avg": "avg_fx"}
    out = out.rename(columns={k: v for k, v in _ren.items()
                              if k in out.columns and v not in out.columns})
    # v19.436:item_type 已退役,不再補欄(v1 分頁全為基金列,reindex 到 10 欄即可)。
    return out


def load_all_policies_v2(client: Any, sheet_id: str, *,
                         cache_user: "str | None" = None) -> pd.DataFrame:
    """讀整本 Sheet 內所有保單分頁，合併成一張 v2 DataFrame。

    v19.432:**混合 schema 相容** —— v2 分頁(item_type/類型)照 v2 讀;v1/英文分頁
    (fund_url/policy_tier)經 `_v1_frame_to_v2` 映射後一併納入,避免混合 Sheet 漏基金。

    2026-09-26（docs/v2/49 §6.3 E-1）：本體移到 `load_all_policies_v2_with_error`，
    本函式只取其第一個值。`cache_user` 見該函式；**不帶（既有呼叫端）時不快取**，
    回傳型別、值與改動前逐字相同。
    """
    return load_all_policies_v2_with_error(client, sheet_id, cache_user=cache_user)[0]


# 2026-09-26（49 §6.3 E-1 (b)、§4.4）：load_all_policies_v2 的 60 秒手動快取。
# 比照上方 `_LOAD_ALL_WS_CACHE`（`gspread.Client` 不可雜湊 → 模組層 dict），但：
#   ① 鍵是「登入者＋試算表 ID」，不是只有試算表 ID —— OAuth 模式下不同登入者的
#      讀取權限不同，只用試算表 ID 會把甲看得到的保單交給乙；
#   ② 只快取成功的結果：**有任何一張分頁被略過就算失敗、不快取**（與上方 v1 讀取
#      函式刻意不同，它會把缺分頁的結果快取 60 秒，§4.4 已登記）；
#   ③ 值另存本次載入的本金解析失敗清單，命中時還原到 `_helpers` 的 registry ——
#      否則命中時 `get_invest_twd_parse_errors()` 會停在「上一個別的 loader」的清單。
# 值：(時間, DataFrame, 本金解析失敗清單)。「存檔」「重新取數」時呼叫
# `clear_load_all_policies_v2_cache()` 清掉。
_LOAD_ALL_V2_CACHE: dict = {}
_LOAD_ALL_V2_TTL = 60


def clear_load_all_policies_v2_cache() -> None:
    """清空 `load_all_policies_v2` 的 60 秒快取（「存檔」「重新取數」時呼叫）。"""
    _LOAD_ALL_V2_CACHE.clear()


def load_all_policies_v2_with_error(
    client: Any, sheet_id: str, *, cache_user: "str | None" = None,
) -> tuple[pd.DataFrame, list[dict]]:
    """同 `load_all_policies_v2`，另外交出**被略過的分頁**（docs/v2/49 §6.3 E-1）。

    Parameters
    ----------
    cache_user : str | None
        登入者識別（例如 OAuth 登入信箱，或服務帳戶的固定代號）。
        - `None`（預設，既有呼叫端）→ **不快取**，每次都讀 Sheets（與改動前相同）；
        - 非空字串 → 以 `(cache_user, sheet_id)` 為鍵快取 60 秒，只快取沒有略過任何分頁的結果；
        - 空字串／純空白 → `ValueError`：呼叫端認不出登入者時應明說 `None`，
          不能拿空字串當鍵（那等於所有認不出的人共用一筆快取）。

    Returns
    -------
    (DataFrame, skipped)
        DataFrame 與 `load_all_policies_v2` 完全相同；`skipped` 為
        `[{"tab": 分頁名, "error": "例外型別: 訊息"}]`（原文，不改寫、不截斷），
        沒有分頁被略過時為 `[]`。整本打不開時照舊 raise `PolicySheetError`（不快取）。
    """
    import time as _t
    if cache_user is not None:
        if not isinstance(cache_user, str):
            raise TypeError(f"cache_user 必須是 str 或 None，收到 {type(cache_user).__name__}")
        if not cache_user.strip():
            raise ValueError("cache_user 不可為空字串：認不出登入者時請傳 None（不快取）")
    _key = (cache_user, sheet_id) if cache_user is not None else None
    _now = _t.time()
    if _key is not None:
        _hit = _LOAD_ALL_V2_CACHE.get(_key)
        if _hit is not None and (_now - _hit[0]) < _LOAD_ALL_V2_TTL:
            # 還原本金解析失敗 registry（replace 語意），讓命中與重讀一次的結果一致
            reset_invest_twd_parse_errors()
            for _rec in _hit[2]:
                _record_invest_twd_parse_error(_rec)
            return _hit[1].copy(), []
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
        tabs = [ws for ws in _with_quota_retry(sh.worksheets)
                if not ws.title.startswith("_") and ws.title != DEFAULT_WORKSHEET]
    except Exception as e:
        raise PolicySheetError(f"列保單分頁失敗：{describe_sheet_exc(e, sheet_id)}") from e
    # §1：本次載入的本金解析失敗清單為 replace 語意（跨分頁累加），開始逐分頁前清空
    reset_invest_twd_parse_errors()
    frames: list[pd.DataFrame] = []
    _all_states: list[dict] = []
    skipped: list[dict] = []
    for ws in tabs:
        try:
            rows = _with_quota_retry(ws.get_all_records) or []
        except Exception as e:
            # 既有行為：單一分頁失敗略過、不影響其他分頁。§6.3 E-1 (a)：分頁名與原因交出去。
            skipped.append({"tab": ws.title, "error": f"{type(e).__name__}: {e}"})
            continue
        if not rows:
            continue
        df_one = pd.DataFrame(rows)
        _cols = set(df_one.columns)
        if ("fund_code" in _cols) or ("基金代號" in _cols):
            # v19.436:v2 分頁改以 fund_code/基金代號 判定(item_type 已退役)。
            # 中文 header → 英文 col name(含退役欄別名,隨後 reindex 丟棄);guard
            # `en not in`:同時有中英文欄時不製造重複欄 → 避免 df['fund_code'] 變
            # DataFrame(稽核 FINDING 3)。
            _zh2en = {**EN_HEADERS_V2, **_LEGACY_ZH_ALIASES_V2}
            df_one = df_one.rename(columns={zh: en for zh, en in _zh2en.items()
                                              if zh in df_one.columns and en not in df_one.columns})
        else:
            # v19.432：v1/英文 schema 分頁 → 映射到 v2 欄位(混合 Sheet 不漏基金)
            df_one = _v1_frame_to_v2(df_one)
        for c in ALL_COLS_V2:
            if c not in df_one.columns:
                df_one[c] = ""
        df_one = df_one[list(ALL_COLS_V2)].copy()
        _states_one = classify_policy_frame(df_one)   # 4B：正規化之前先留三態＋原值
        df_one["units"]            = df_one["units"].map(_normalize_float)
        df_one["avg_nav"]          = df_one["avg_nav"].map(_normalize_float)
        df_one["avg_fx"]           = df_one["avg_fx"].map(_normalize_float)
        # §1：逐列解析本金，無法解析的列帶「列號 + 主鍵」回報（不再靜默歸零）
        normalize_invest_twd_column(
            df_one, source=f"v2/{ws.title}",
            id_cols=("policy_id", "fund_code"))
        df_one["div_cash_pct"]     = df_one["div_cash_pct"].map(_normalize_div_cash_pct)
        frames.append(df_one)
        _all_states.extend(_states_one)
    if not frames:
        _out = pd.DataFrame(columns=list(ALL_COLS_V2))
    else:
        _out = pd.concat(frames, ignore_index=True)
    _out.attrs["value_states"] = _all_states
    if _key is None:
        return _out, skipped
    if not skipped:
        _LOAD_ALL_V2_CACHE[_key] = (_now, _out, get_invest_twd_parse_errors())
    return _out.copy(), skipped


def copy_sheet_as_backup(
    client: Any, src_sheet_id: str, backup_suffix: str = " - backup",
) -> tuple[str, str]:
    """v18.149 migration safety net：把整本 Sheet copy 一份做 backup。

    gspread 6.x 用 `client.copy(file_id, title=..., copy_permissions=False)` 走 Drive API。
    回傳 (backup_sheet_id, backup_sheet_url)。
    """
    try:
        src_title = get_sheet_title(client, src_sheet_id) or "Fund Dashboard"
    except Exception:
        src_title = "Fund Dashboard"
    from shared.tw_time import taipei_now   # 備份標題的時間標記用台北時間（SSOT）
    backup_title = f"{src_title}{backup_suffix} {taipei_now().strftime('%Y%m%d_%H%M')}"
    try:
        new_sh = client.copy(src_sheet_id, title=backup_title, copy_permissions=False)
    except Exception as e:
        raise PolicySheetError(f"備份 Sheet 失敗：{e}") from e
    new_id = getattr(new_sh, "id", "") or ""
    new_url = getattr(new_sh, "url", "") or (
        f"https://docs.google.com/spreadsheets/d/{new_id}/edit" if new_id else "")
    if not new_id:
        raise PolicySheetError("備份成功但未取得新 Sheet ID")
    return new_id, new_url

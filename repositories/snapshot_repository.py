"""
repositories/snapshot_repository.py — T7 帳本 quick-restore snapshot
（v11.0 從 ledger_snapshot_store.py 搬入）

設計原則：
- 與 repositories/ledger_repository.py 互補：_Ledgers 是 audit trail（逐筆交易），
  _T7_State 是 quick-restore snapshot（每檔基金一列，完整 Ledger.to_dict()）
- 純資料層：不 import streamlit
- 共用 PolicySheetError，呼叫端只接這個例外
- 一檔基金一列：(pk_str, fund_code, currency, policy_id, ledger_json, updated_at)
  ledger_json 是 fund_ledger.Ledger.to_dict() 的 JSON 字串

T7 入口會自動 load 還原；A/B/C/初始持倉落帳完成後 dump 全表覆寫。

v11.0 分層歸位：本檔屬於 Repository Layer，Google Sheets snapshot 持久化 I/O。
向後相容：根目錄 ledger_snapshot_store.py 保留 `from repositories.snapshot_repository import *`
        shim，E 階段收尾後 shim 刪除。
"""
from __future__ import annotations

from typing import Any, Callable
import datetime as _dt
import json as _json

import pandas as pd

from repositories.policy_repository import PolicySheetError
# 級別判定 SSOT 在 L0（本檔 L1 不得 import L3，`CLAUDE.md §8.2`）。
from models.ledger import snapshot_missing_fields
from shared.policy_tier import CORE_TIER, SATELLITE_TIER, resolve_tier
# v19.385 T2a:gspread 429 偵測 + 退避收 L0 infra(與 policy/_helpers 去重)。
from infra.gspread_retry import (
    with_quota_retry as _shared_quota_retry,
)


T7_STATE_TAB = "_T7_State"

# v18.182：人看得懂的「完整成本帳本」分頁。`_` 開頭 → 不會被 list_policy_worksheets /
# detect_sheet_schema_version 誤認成保單分頁。每檔基金一列、成本面（不含市值，
# 市值會隨 NAV 過時）。給使用者打開 Sheet 直接看，不像 _T7_State 是 JSON blob。
HOLDINGS_TAB = "_持倉總覽"

HOLDINGS_COLS: tuple[str, ...] = (
    "保單號碼", "基金代碼", "基金名稱", "幣別", "級別",
    "持有單位數", "平均成本淨值", "平均含息成本", "平均匯率",
    "投資金額(TWD)", "現金給付%", "累積已領配息(TWD)", "更新時間",
)

# 台灣時間 (UTC+8)：repo 層不依賴 ui.helpers.tw_time（避免 repo→ui 反向依賴），
# 固定 offset 即可（台灣無 DST）。
_TW_TZ = _dt.timezone(_dt.timedelta(hours=8))

SNAPSHOT_COLS: tuple[str, ...] = (
    "pk_str",
    "fund_code",
    "currency",
    "policy_id",
    "ledger_json",
    "updated_at",
)

# v18.73: Sheets 429 指數退避 — Google Sheets API per-user 60 reads/min，
# delete_rows/append_row 迴圈很容易爆。逐次重試 1/2/4/8s 共 4 次（總 15s）。
# v19.385 T2a：偵測 + 迴圈收 infra.gspread_retry（與 policy/_helpers 去重）；退避節奏
# _QUOTA_BACKOFFS 仍本層專屬（15s，policy 為 30s，值不同不合併，§8.4）。
_QUOTA_BACKOFFS: tuple[float, ...] = (1.0, 2.0, 4.0, 8.0)


def _with_quota_retry(call: Callable, *args, **kwargs):
    """snapshot 層 gspread 退避（節奏 _QUOTA_BACKOFFS=15s）；邏輯委派 infra.gspread_retry。"""
    return _shared_quota_retry(call, *args, backoffs=_QUOTA_BACKOFFS, **kwargs)


# ──────────────────────────────────────────────────────────────────────
# Worksheet 管理
# ──────────────────────────────────────────────────────────────────────
def ensure_state_worksheet(client: Any, sheet_id: str, rows: int = 200) -> Any:
    """確保 _T7_State tab 存在；不存在則建立並寫表頭。"""
    if not sheet_id:
        raise PolicySheetError("開啟 Sheet 失敗：sheet_id 為空（請先在「📋 保單管理」設定或自動建立）")
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
    except Exception as e:
        # v18.41 強化錯誤訊息：gspread 例外 str(e) 常空白，補上型別與 ID 前綴
        _hint = f"[{type(e).__name__}] {e}" if str(e) else type(e).__name__
        _sid_hint = sheet_id[:12] + ("…" if len(sheet_id) > 12 else "")
        raise PolicySheetError(
            f"開啟 Sheet 失敗（ID `{_sid_hint}`）：{_hint}"
        ) from e

    try:
        ws = _with_quota_retry(sh.worksheet, T7_STATE_TAB)
        try:
            header = _with_quota_retry(ws.row_values, 1)
        except Exception:
            header = []
        if not header:
            _with_quota_retry(ws.append_row, list(SNAPSHOT_COLS))
        return ws
    except Exception:
        try:
            ws = _with_quota_retry(
                sh.add_worksheet,
                title=T7_STATE_TAB, rows=rows, cols=len(SNAPSHOT_COLS) + 2,
            )
            _with_quota_retry(ws.append_row, list(SNAPSHOT_COLS))
            return ws
        except Exception as e:
            raise PolicySheetError(f"建立 _T7_State worksheet 失敗：{e}") from e


def _restore_failure(raw: Any, ledger_class: Any) -> "str | None":
    """單列 ledger_json 能否還原——**載入端與存檔端共用的唯一判定**（O F-2）。

    能還原 → None；不能 → 原因字串（缺欄名清單，或例外類名）。
    實際 `json.loads` ＋ `ledger_class.from_dict`（與載入同一路徑，連交易列壞也抓得到）。
    **ledger_class 為 None → 一律視為不可還原（保守保留）**，不降級為只查缺欄（O F-3）：
    不知道怎麼還原就不能斷言「這列沒價值、可以覆蓋」。
    """
    if ledger_class is None:
        return "未提供 ledger_class（保守保留）"
    try:
        ledger_class.from_dict(_json.loads(raw))
        return None
    except Exception as e:  # noqa: BLE001 — 任何還原失敗都視為「不可還原」
        miss = getattr(e, "missing", None)
        return ("缺欄 " + ",".join(miss)) if miss else type(e).__name__


def _collect_unrestorable_rows(ws: Any, written_pks: set, ledger_class: Any = None) -> list[list[str]]:
    """讀回既有 _T7_State 列，挑出「不在本次寫入集合且不可還原」者（原列原樣、補齊 SNAPSHOT_COLS 欄數）。"""
    try:
        # numericise_ignore=["all"]：原樣取回字串，不讓 gspread 把 pk／數字樣字串轉型後回寫（O N-1）
        records = _with_quota_retry(ws.get_all_records, numericise_ignore=["all"])
    except Exception as e:
        raise PolicySheetError(f"存檔前讀回 _T7_State 失敗，為免覆蓋無法還原的列而拒存：{e}") from e
    out: list[list[str]] = []
    for rec in records or []:
        pk = str(rec.get("pk_str", "")).strip()
        raw = rec.get("ledger_json", "")
        if not pk or pk in written_pks or not raw:
            continue
        if _restore_failure(raw, ledger_class) is not None:
            out.append([str(rec.get(c, "")) for c in SNAPSHOT_COLS])
    return out


# ──────────────────────────────────────────────────────────────────────
# Save: 一次性覆寫整張表（最簡單也最不易 race condition）
# ──────────────────────────────────────────────────────────────────────
def save_all_ledgers_snapshot(
    client: Any, sheet_id: str,
    ledgers_dict: dict, funds_lookup: dict | None = None,
    ledger_class: Any = None,
) -> int:
    """
    把 t7_ledgers 全表寫進 _T7_State（清掉舊資料再 batch 寫入；不可還原的既有列原樣保留，見 `_restore_failure`）。
    ledger_class：呼叫端須明確傳入（Ledger 類別，供試跑還原判定）；未傳＝保守保留所有未寫入的既有列。
    ledgers_dict: {pk_str: Ledger}
    funds_lookup: {pk_str: fund_dict} 用來取 policy_id（可省略，從 pk_str 解析）
    回傳實際寫入列數。

    v18.73: 由 (M delete_rows + N append_row) 改為 (1 clear + 1 batch update)，
    把 Sheets API 呼叫數從 O(M+N) 降到固定 2 次，根治 429 配額錯誤。
    """
    if ledgers_dict is None:
        return 0
    ws = ensure_state_worksheet(client, sheet_id)

    # 1. 先在記憶體組裝所有列（不打 API）
    now = _dt.datetime.now().isoformat(timespec="seconds")
    lookup = funds_lookup or {}
    rows: list[list[str]] = []
    for pk_str, led in ledgers_dict.items():
        if led is None:
            continue
        try:
            led_dict = led.to_dict()
        except Exception:
            continue
        # policy_id：優先 funds_lookup → 從 pk_str ("pid::code") 解析
        pid = ""
        if pk_str in lookup:
            pid = str(lookup[pk_str].get("policy_id", "") or "")
        if not pid and "::" in pk_str:
            pid = pk_str.split("::", 1)[0]
        rows.append([
            pk_str,
            led_dict.get("fund_code", ""),
            led_dict.get("currency", ""),
            pid,
            _json.dumps(led_dict, ensure_ascii=False),
            now,
        ])

    # 1.5 2026-12-10（O F-1；附錄 A §1）：快照缺欄位的既有列在載入端不會還原進 session，
    #     若直接 clear 再只寫 session 內的帳本，該檔連交易史會被永久覆蓋。
    #     → 清空前先讀回，凡「pk 不在本次寫入集合、且 ledger_json 不可還原（缺欄／壞 JSON）」的原列原樣回寫。
    #     讀回失敗＝無法確認有沒有要保留的列 → 拒存（Fail Loud），不冒險覆蓋。
    #     ledger_class 由呼叫端明確傳入（不從 session 內容推斷——session 0 檔時推不出來）；
    #     未傳＝保守保留所有「不在寫入集合」的既有列。session 為空 dict（使用者刪光帳本）同樣經過此判定：
    #     可還原的列照舊被清掉（使用者意圖），不可還原的列保留。
    preserved = _collect_unrestorable_rows(ws, {r[0] for r in rows}, ledger_class)

    # 2. 一次清空整個 worksheet（保留結構，清掉所有 cell）
    try:
        _with_quota_retry(ws.clear)
    except Exception as e:
        raise PolicySheetError(f"清空 _T7_State 失敗：{e}") from e

    # 3. 一次 batch 寫入（表頭 + 全部 data rows），對 Sheets API 而言是「一個」呼叫
    rows = rows + preserved
    if not rows:
        # 空 ledgers → 仍要把表頭寫回，後續讀取才能解析欄位
        try:
            _with_quota_retry(ws.update,
                              range_name="A1",
                              values=[list(SNAPSHOT_COLS)],
                              value_input_option="RAW")
        except Exception as e:
            raise PolicySheetError(f"寫 _T7_State 表頭失敗：{e}") from e
        return 0

    all_values = [list(SNAPSHOT_COLS)] + rows
    end_col_idx = len(SNAPSHOT_COLS)  # 6 → 'F'
    end_col = chr(ord("A") + end_col_idx - 1)
    end_row = len(all_values)
    rng = f"A1:{end_col}{end_row}"
    try:
        _with_quota_retry(ws.update,
                          range_name=rng,
                          values=all_values,
                          value_input_option="RAW")
    except Exception as e:
        raise PolicySheetError(f"寫 _T7_State 失敗：{e}") from e
    return len(rows) - len(preserved)      # 回傳本次寫入的帳本數（不含原樣保留的列）


# ──────────────────────────────────────────────────────────────────────
# v18.182：人看得懂的「完整成本帳本」分頁 _持倉總覽
# ──────────────────────────────────────────────────────────────────────
def _ensure_overview_worksheet(client: Any, sheet_id: str, rows: int = 200) -> Any:
    """確保 _持倉總覽 tab 存在；不存在則建立並寫表頭。"""
    if not sheet_id:
        raise PolicySheetError("開啟 Sheet 失敗：sheet_id 為空")
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
    except Exception as e:
        _hint = f"[{type(e).__name__}] {e}" if str(e) else type(e).__name__
        raise PolicySheetError(f"開啟 Sheet 失敗：{_hint}") from e
    try:
        ws = _with_quota_retry(sh.worksheet, HOLDINGS_TAB)
        try:
            header = _with_quota_retry(ws.row_values, 1)
        except Exception:
            header = []
        if not header:
            _with_quota_retry(ws.append_row, list(HOLDINGS_COLS))
        return ws
    except Exception:
        try:
            ws = _with_quota_retry(
                sh.add_worksheet,
                title=HOLDINGS_TAB, rows=rows, cols=len(HOLDINGS_COLS) + 2,
            )
            _with_quota_retry(ws.append_row, list(HOLDINGS_COLS))
            return ws
        except Exception as e:
            raise PolicySheetError(f"建立 _持倉總覽 worksheet 失敗：{e}") from e


def save_holdings_overview(
    client: Any, sheet_id: str,
    ledgers_dict: dict, funds_lookup: dict | None = None,
) -> int:
    """把 t7_ledgers ⨝ portfolio_funds 組成「每檔基金一列」的可讀成本帳本，
    寫進 _持倉總覽（clear + 1 batch，與 _T7_State 同模式）。回傳寫入列數。

    ledgers_dict: {pk_str: Ledger}；funds_lookup: {pk_str: fund_dict}（取名稱/級別/
    現金給付%/投資金額）。只存成本面，不存市值（市值隨 NAV 過時，由 app 即時算）。
    """
    if ledgers_dict is None:
        return 0
    ws = _ensure_overview_worksheet(client, sheet_id)
    now = _dt.datetime.now(_TW_TZ).strftime("%Y-%m-%d %H:%M")
    lookup = funds_lookup or {}
    rows: list[list[Any]] = []
    for pk_str, led in ledgers_dict.items():
        if led is None:
            continue
        try:
            d = led.to_dict()
        except Exception:
            continue
        pos = d.get("position", {}) or {}
        f = lookup.get(pk_str, {}) or {}
        pid = str(f.get("policy_id", "") or "")
        if not pid and "::" in pk_str:
            pid = pk_str.split("::", 1)[0]
        # 2026-10-10：~~只讀 `is_core`~~ —— v1 明示的 `policy_tier` 在這張表上看不到。
        # 改走 L0 SSOT；未設定一律留空白（不印成衛星）。
        _tier = resolve_tier(f)
        tier = ("核心" if _tier == CORE_TIER
                else "衛星" if _tier == SATELLITE_TIER else "")
        rows.append([
            pid,
            d.get("fund_code", ""),
            str(f.get("name", "")),
            d.get("currency", ""),
            tier,
            round(float(pos.get("units", 0) or 0), 4),
            round(float(pos.get("cost_unit", 0) or 0), 4),
            round(float(pos.get("cost_unit_with_div", 0) or 0), 4),
            round(float(pos.get("fx_avg", 0) or 0), 4),
            int(f.get("invest_twd", 0) or 0),
            float(f.get("div_cash_pct", 100) or 0),
            round(float(pos.get("dividends_received_twd", 0) or 0), 0),
            now,
        ])

    try:
        _with_quota_retry(ws.clear)
    except Exception as e:
        raise PolicySheetError(f"清空 _持倉總覽 失敗：{e}") from e

    if not rows:
        try:
            _with_quota_retry(ws.update, range_name="A1",
                              values=[list(HOLDINGS_COLS)],
                              value_input_option="RAW")
        except Exception as e:
            raise PolicySheetError(f"寫 _持倉總覽 表頭失敗：{e}") from e
        return 0

    all_values = [list(HOLDINGS_COLS)] + rows
    end_col = chr(ord("A") + len(HOLDINGS_COLS) - 1)
    rng = f"A1:{end_col}{len(all_values)}"
    try:
        _with_quota_retry(ws.update, range_name=rng,
                          values=all_values, value_input_option="RAW")
    except Exception as e:
        raise PolicySheetError(f"寫 _持倉總覽 失敗：{e}") from e
    return len(rows)


# ──────────────────────────────────────────────────────────────────────
# Load: 讀回 + 反序列化（不重 replay，直接還原 position 快照）
# ──────────────────────────────────────────────────────────────────────
def load_all_ledgers_snapshot(
    client: Any, sheet_id: str, ledger_class: Any,
    skipped_out: "list | None" = None,
) -> dict:
    """
    從 _T7_State 讀回所有 ledger snapshot，反序列化成 {pk_str: Ledger} dict。
    ledger_class: fund_ledger.Ledger（傳入避免本模組依賴 fund_ledger 帶來 Streamlit 循環依賴）
    缺 tab / 空表 → 回 {}（不丟錯，方便 UI flow）

    2026-12-10（O F-1）：快照缺 position 狀態欄（`from_dict` 拋 `LedgerSnapshotIncomplete`）的列**不再無聲略過**：
    stderr 記 pk＋缺欄名（不印 ledger_json 內容），並把 `{"pk","missing"}` 附加到呼叫端傳入的 `skipped_out`，
    供 UI 揭露；該列在存檔時由 `save_all_ledgers_snapshot` 原樣保留。其他例外維持原行為（略過）。
    """
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
        ws = _with_quota_retry(sh.worksheet, T7_STATE_TAB)
    except Exception:
        return {}

    try:
        records = _with_quota_retry(ws.get_all_records, numericise_ignore=["all"])
    except Exception as e:
        raise PolicySheetError(f"讀 _T7_State 失敗：{e}") from e

    if not records:
        return {}

    out: dict = {}
    for rec in records:
        pk = str(rec.get("pk_str", "")).strip()
        ledger_json = rec.get("ledger_json", "")
        if not pk or not ledger_json:
            continue
        _why = _restore_failure(ledger_json, ledger_class)
        if _why is not None:
            # 2026-12-10（O F-1／F-2）：任何還原失敗都不無聲略過——stderr 記 pk＋原因（缺欄名或例外類名，不印內容），
            # 並附加到呼叫端的 skipped_out 供 UI 揭露；該列存檔時原樣保留（同一判定 `_restore_failure`）。
            import sys as _sys
            print(f"[snapshot/load] {pk} 無法還原（{_why}）→ 未載入（存檔時保留原列）", file=_sys.stderr)
            if skipped_out is not None:
                skipped_out.append({"pk": pk, "missing": [_why]})
            continue
        out[pk] = ledger_class.from_dict(_json.loads(ledger_json))
    return out


def get_state_metadata(client: Any, sheet_id: str) -> dict:
    """回傳 {row_count, latest_updated_at}，給 UI 顯示「最後同步時間」用。缺 tab 回空。"""
    try:
        sh = _with_quota_retry(client.open_by_key, sheet_id)
        ws = _with_quota_retry(sh.worksheet, T7_STATE_TAB)
    except Exception:
        return {}

    try:
        records = _with_quota_retry(ws.get_all_records)
    except Exception:
        return {}

    if not records:
        return {"row_count": 0, "latest_updated_at": ""}

    df = pd.DataFrame(records)
    latest = ""
    if "updated_at" in df.columns:
        try:
            latest = str(df["updated_at"].dropna().sort_values().iloc[-1])
        except Exception:
            latest = ""
    return {"row_count": len(df), "latest_updated_at": latest}

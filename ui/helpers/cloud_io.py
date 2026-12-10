"""v18.162 PR：雲端讀寫 helper（純函式，便於上下方快捷面板共用）。

抽自 ui/tab3_portfolio.py L884-980 的「全部寫入」「全部讀回」核心邏輯。
Streamlit-agnostic：warning / error 透過 return 的 dict 帶出，由 caller 顯示。
這樣上方快捷面板（v18.162 新）與下方 L884+ 完整面板都用同一份序列化規則。
"""
from __future__ import annotations

from typing import Any, MutableMapping

from models.policy import fund_pk_str
from repositories.policy_repository import (
    ALL_COLS_V2,
    PolicySheetError,
    PolicyTierConflictError,
    _is_quota_error,
    detect_sheet_schema_version,
    load_all_policies_v2,
    load_all_policy_worksheets,
    load_policies,
    sync_policies_to_portfolio_funds,
    upsert_fund_in_policy,
    write_policy_v2,
)
from repositories.snapshot_repository import (
    load_all_ledgers_snapshot,
    save_all_ledgers_snapshot,
    save_holdings_overview,
)
from infra.oauth import OAuthError
# 寫回 Sheet 的「級別」一律走 L0 SSOT（`policy_tier` → `is_core` 三態 → 未設定給空白）；
# ~~真正寫進格子前，repository 端再走 `merge_sheet_tier`：未設定的列保留 Sheet 原值。~~
# （2026-10-11 更正：上句只對單列代號成立。）現行：v2「全部寫入」單列代號走 `merge_sheet_tier`；
# 同代號多列走 `_multi_row_tier_out` —— Sheet 級別同一語意才保留，衝突則該保單整張不寫
# （`PolicyTierConflictError`，見下方 `_dump_all_to_sheet_v2`）。
from shared.policy_tier import fund_tier_sheet_value, normalize_tier


def _dump_all_to_sheet_v2(client: object,
                            sheet_id: str,
                            ss: MutableMapping[str, Any]) -> dict:
    """v18.250 PR C：v2 schema 主寫入路徑（per-policy 整 tab 覆寫 10 欄,v19.436）。

    portfolio_funds + t7_ledgers groupby policy_id 後組成 v2 DataFrame，
    per-policy call `write_policy_v2`。**不寫 `_T7_State` / `_持倉總覽`**
    （v2 schema 10 欄已含 units/avg_nav/fx_avg，足以重建持倉）。

    成本基礎來源 priority：t7_ledger.position（權威）→ fund dict 欄位（fallback）
    """
    import pandas as pd  # noqa: PLC0415
    out = {"ok": False, "written": 0, "skipped_no_pid": 0,
           "n_state": 0, "n_overview": 0, "warnings": [], "error": None}
    try:
        _t7 = ss.get("t7_ledgers", {}) or {}
        _by_policy: dict[str, list[dict]] = {}
        for _f in ss.get("portfolio_funds", []) or []:
            _pid = str(_f.get("policy_id", "") or "").strip()
            _code = str(_f.get("code", "") or "").strip().upper()
            if not _pid:
                out["skipped_no_pid"] += 1
                continue
            if not _code:
                continue
            _pos = getattr(_t7.get(fund_pk_str(_f)), "position", None)
            _avg_nav = (float(getattr(_pos, "cost_unit", 0) or 0) if _pos
                        else float(_f.get("avg_nav", 0) or 0))
            _fx_avg = (float(getattr(_pos, "fx_avg", 0) or 0) if _pos
                       else float(_f.get("fx_avg", 0) or 0))
            _units = (float(getattr(_pos, "units", 0) or 0) if _pos
                      else float(_f.get("units", 0) or 0))
            # v19.436:10 欄 schema — 不再寫 item_type/avg_nav_with_div/amount
            _by_policy.setdefault(_pid, []).append({
                "policy_id":        _pid,
                "fund_code":        _code,
                "fund_name":        str(_f.get("name", "") or ""),
                "currency":         str(_f.get("currency", "")),
                # 2026-10-10：~~只讀 `is_core` 的三元式~~ → L0 SSOT（v1 明示的 `policy_tier` 也算數）。
                "tier":             fund_tier_sheet_value(_f),
                "invest_twd":       int(_f.get("invest_twd", 0) or 0),
                "div_cash_pct":     float(_f.get("div_cash_pct", 100) or 0),
                "units":            _units,
                "avg_nav":          _avg_nav,
                "avg_fx":           _fx_avg,
            })
        _written = 0
        _errors: list[str] = []
        # v18.253：節流 — 每保單寫入後 sleep 0.15s，13 檔 ≈ 2s 額外延遲，
        # 避免短時間集中砲轟撞 Google Sheets 60 reads/min quota（每檔 4-6 個 API call）
        import time as _time  # noqa: PLC0415
        _pids = list(_by_policy.items())
        for _i, (_pid, _rows) in enumerate(_pids):
            try:
                _df = pd.DataFrame(_rows, columns=list(ALL_COLS_V2))
                # ── N1 寫入閘門（客戶 2026-10-11）：同代號 ≥2 列且有未設定列時，寫入前重讀該分頁
                # 各代號的逐列級別序列，與讀回快照「逐項相等」才放行（比對，不是配對；細節見
                # shared/tier_write_gate.py）。不一致／沒有可靠快照（JSON 還原後）／認不得的字串
                # → 丟 PolicyTierConflictError，這張保單整張不寫、其他保單照常。
                from shared.tier_write_gate import (  # noqa: PLC0415
                    evaluate_tier_gate, needs_gate, snapshot_for_policy)
                _keep = True
                _codes, _tiers = _df["fund_code"].tolist(), _df["tier"].tolist()
                if needs_gate(_codes, _tiers):
                    from repositories.policy_repository import (  # noqa: PLC0415
                        _is_worksheet_not_found, _multi_row_tier_out,
                        _sanitize_tab_name, _tier_by_code_from_values,
                        _with_quota_retry)
                    try:
                        _sh = _with_quota_retry(client.open_by_key, sheet_id)
                        try:
                            _ws = _with_quota_retry(_sh.worksheet, _sanitize_tab_name(_pid))
                        except Exception as _e_ws:
                            if not _is_worksheet_not_found(_e_ws):
                                raise
                            _ws = None   # 分頁還不存在：沒有 Sheet 級別可比對，write_policy_v2 會建立
                        _sheet_levels = _tier_by_code_from_values(
                            (_with_quota_retry(_ws.get_all_values) or []) if _ws is not None else [])
                    except PolicySheetError:
                        raise
                    except Exception as _e_rd:
                        raise PolicySheetError(f"讀取 '{_pid}' 級別失敗：{_e_rd}") from _e_rd
                    _gate = evaluate_tier_gate(
                        _codes, _tiers, _sheet_levels,
                        snapshot_for_policy(ss, _pid), _multi_row_tier_out)
                    if _gate.conflicts:
                        raise PolicyTierConflictError(list(_gate.conflicts))
                    if _gate.uses_snapshot:
                        # 靠快照一致放行：級別欄由閘門定案（session 值原樣，留白維持留白），
                        # 不再交給 keep_sheet_tier（它看不到快照，會把 [核心,衛星,留白] 誤判衝突）。
                        _df["tier"] = list(_gate.tiers)
                        _keep = False
                # keep_sheet_tier：session 沒有客戶級別的列保留 Sheet 原值（例如剛還原
                # JSON 備份、或 Sheet 上的值認不得）—— 整張覆寫不可把客戶設定洗成空白。
                # 同代號多列的 Sheet 級別互相衝突 → 該保單整張不寫（PolicyTierConflictError），
                # 其他保單照常寫入。
                _n = write_policy_v2(client, sheet_id, _pid, _df, keep_sheet_tier=_keep)
                _written += int(_n)
            except PolicyTierConflictError as _e_tc:
                # 客戶裁示字句不截斷（下方通用分支截 80 字，代號多時會切掉「未寫入此保單」）
                _errors.append(f"{_pid}: {_e_tc}")
            except (PolicySheetError, OAuthError) as _e:
                _errors.append(f"{_pid}: {str(_e)[:80]}")
            if _i < len(_pids) - 1:
                _time.sleep(0.15)
        out["written"] = _written
        if _errors:
            out["warnings"].append(
                f"⚠️ {len(_errors)} 個保單分頁寫入失敗："
                + "；".join(_errors[:5])
                + ("…" if len(_errors) > 5 else ""))
        out["ok"] = True
    except (PolicySheetError, OAuthError) as _pe:
        out["error"] = f"v2 寫入失敗：{_pe}"
    except Exception as _e:
        out["error"] = f"未預期錯誤：[{type(_e).__name__}] {_e}"
    return out


def _row_needs_name_fix(fund_name: Any, policy_id: Any) -> bool:
    """v19.436:fund_name 為空、或被灌成 policy_id(舊 v1→v2 migration bug) → 需重抓真名。
    純函式,供單元測試。"""
    _fn = str(fund_name or "").strip()
    return (not _fn) or (_fn == str(policy_id or "").strip())


def fix_and_shrink_v2_sheets(client: object, sheet_id: str, *,
                              info_fetcher, progress_cb=None,
                              with_backup: bool = True) -> dict:
    """v19.436 一鍵修正 + 精簡:逐張 v2 保單分頁 ——
    (1) fund_name 被灌成 policy_id / 空 → 用 `info_fetcher(code)` 從 MoneyDJ 重抓真名
        (順帶補空的 currency / tier);
    (2) 以 10 欄 schema 整張重寫(write_policy_v2)→ **物理精簡**:舊 13 欄的
        item_type / 含息成本 / 金額 三欄自然消失。

    §1 安全網:`write_policy_v2` 為 clear→update,整批重寫途中若某張失敗會留下空分頁,
    且舊現金列(金額)在精簡時被移除 → 動原本前**先整本備份**(`copy_sheet_as_backup`)。
    備份失敗即中止,不進行破壞性重寫(fail loud,不在無備份下清空使用者資料)。

    Args:
        info_fetcher: `code -> (fund_name, currency, tier)`;注入以便單元測試
                      (UI 端傳 MoneyDJ 版本)。
        progress_cb:  optional `(done:int, total:int, policy_id:str) -> None`。
        with_backup:  True(預設)先複製整本 Sheet;測試可關。
    Returns:
        {"policies", "funds", "names_fixed", "backup_url", "errors"}
    """
    from repositories.policy_repository import (  # noqa: PLC0415
        copy_sheet_as_backup, list_policy_worksheets, load_policy_v2)
    out: dict = {"policies": 0, "funds": 0, "names_fixed": 0,
                 "backup_url": "", "errors": []}
    # §1:破壞性整批重寫前先備份;備份失敗 → 中止(不在無備份下清空)
    if with_backup:
        try:
            _bid, _burl = copy_sheet_as_backup(client, sheet_id)
            out["backup_url"] = _burl
        except Exception as _e:  # noqa: BLE001
            out["errors"].append(f"備份失敗(已中止,未動原本):{str(_e)[:120]}")
            return out
    try:
        _pids = list_policy_worksheets(client, sheet_id)
    except Exception as _e:  # noqa: BLE001
        out["errors"].append(f"列保單分頁失敗:{str(_e)[:100]}")
        return out
    _total = len(_pids)
    for _i, _pid in enumerate(_pids):
        try:
            _df = load_policy_v2(client, sheet_id, _pid)
        except Exception as _e:  # noqa: BLE001
            out["errors"].append(f"{_pid}: 讀取失敗 {str(_e)[:80]}")
            if progress_cb:
                progress_cb(_i + 1, _total, _pid)
            continue
        out["policies"] += 1
        if _df is None or _df.empty:
            if progress_cb:
                progress_cb(_i + 1, _total, _pid)
            continue
        _df = _df.copy()
        for _idx, _r in _df.iterrows():
            _code = str(_r.get("fund_code", "") or "").strip()
            if not _code:
                continue
            out["funds"] += 1
            if _row_needs_name_fix(_r.get("fund_name", ""), _pid):
                try:
                    _fn, _ccy, _tier = info_fetcher(_code)
                except Exception:  # noqa: BLE001
                    _fn = _ccy = _tier = ""
                if _fn:
                    _df.at[_idx, "fund_name"] = _fn
                    out["names_fixed"] += 1
                if _ccy and not str(_r.get("currency", "") or "").strip():
                    _df.at[_idx, "currency"] = _ccy
                if _tier and not str(_r.get("tier", "") or "").strip():
                    _df.at[_idx, "tier"] = _tier
        try:
            write_policy_v2(client, sheet_id, _pid, _df)
        except Exception as _e:  # noqa: BLE001
            out["errors"].append(f"{_pid}: 寫回失敗 {str(_e)[:80]}")
        if progress_cb:
            progress_cb(_i + 1, _total, _pid)
    return out


def dump_all_to_sheet(client: object,
                      sheet_id: str,
                      ss: MutableMapping[str, Any]) -> dict:
    """全部寫入：portfolio_funds → 保單分頁 + t7_ledgers → _T7_State。

    v18.250 PR C：開頭 detect schema 版本 — 已升級到 v2 (header 含 `fund_code`,v19.436)
    → 自動走 `_dump_all_to_sheet_v2`（per-policy 整 tab 覆寫 10 欄 schema）；
    v1 / empty / detect 失敗 → 維持下方既有 v1 path（向後相容、不破壞舊資料）。

    回傳 dict：
      - ok:               bool — 整體是否成功（True 即使有 warnings）
      - written:          int  — 寫進保單分頁的基金數
      - skipped_no_pid:   int  — 因無 policy_id 被略過的基金數
      - n_state:          int  — 寫進 _T7_State 的快照列數（v2 path = 0）
      - warnings:         list[str] — 非致命警告（如 _T7_State 寫入失敗訊息）
      - error:            str|None  — 致命錯誤訊息（PolicySheetError / OAuthError）
    """
    # v18.250: schema-aware routing
    try:
        _ver = detect_sheet_schema_version(client, sheet_id)
    except Exception:
        _ver = "v1"   # detect 失敗保險走舊路徑
    if _ver == "v2":
        return _dump_all_to_sheet_v2(client, sheet_id, ss)

    out = {"ok": False, "written": 0, "skipped_no_pid": 0,
           "n_state": 0, "n_overview": 0, "warnings": [], "error": None}
    try:
        _written = 0
        _skipped_no_pid = 0
        _write_errors: list[str] = []   # v18.189：收集 per-fund 寫入失敗（原本靜默 continue）
        _t7 = ss.get("t7_ledgers", {}) or {}   # v18.198：成本基礎權威來源
        for _f in ss.get("portfolio_funds", []) or []:
            _pid = str(_f.get("policy_id", "") or "").strip()
            _code = str(_f.get("code", "") or "").strip().upper()
            if not _pid:
                _skipped_no_pid += 1
                continue
            if not _code:
                continue
            # v18.198：完整成本基礎優先取 t7_ledgers（帳本），缺則退 portfolio_funds
            _pos = getattr(_t7.get(fund_pk_str(_f)), "position", None)
            _avg_nav = (float(getattr(_pos, "cost_unit", 0) or 0) if _pos
                        else float(_f.get("avg_nav", 0) or 0))
            _fx_avg = (float(getattr(_pos, "fx_avg", 0) or 0) if _pos
                       else float(_f.get("fx_avg", 0) or 0))
            _units = (float(getattr(_pos, "units", 0) or 0) if _pos
                      else float(_f.get("units", 0) or 0))
            try:
                upsert_fund_in_policy(client, sheet_id, _pid, {
                    "fund_url":     _code,
                    "policy_name":  _pid,
                    "invest_twd":   int(_f.get("invest_twd", 0) or 0),
                    "invest_date":  "",
                    "currency":     str(_f.get("currency", "")),
                    "fx_at_buy":    0.0,
                    "notes":        "v18.162 全部寫入",
                    # 2026-10-10：~~只讀 `is_core` 的三元式~~ —— v1 讀回只寫 `policy_tier`，
                    # 舊式會拿名稱猜測覆寫（停猜後則清空）客戶在 Sheet 明示的級別。改走 L0 SSOT。
                    "policy_tier":  fund_tier_sheet_value(_f),
                    # v18.183：現金給付% + 含息成本也寫進保單分頁
                    "div_cash_pct":     float(_f.get("div_cash_pct", 100) or 0),
                    "avg_nav_with_div": float(_f.get("avg_nav_with_div", 0) or 0),
                    # v18.198：完整成本基礎（平均買入淨值/匯率/單位數）
                    "avg_nav":          _avg_nav,
                    "fx_avg":           _fx_avg,
                    "units":            _units,
                })
                _written += 1
            except (PolicySheetError, OAuthError) as _e_up:
                # v18.189：不再靜默 — 收集失敗原因，讓「含息成本沒寫進去」這類
                # 問題能在畫面上看到根因（配額/權限/表頭升級失敗…）而非默默漏寫。
                _write_errors.append(f"{_pid}/{_code}：{str(_e_up)[:100]}")
                continue
        out["written"] = _written
        out["skipped_no_pid"] = _skipped_no_pid
        if _write_errors:
            out["warnings"].append(
                f"⚠️ {len(_write_errors)} 檔寫入保單分頁失敗（含息成本/欄位可能沒存進去）："
                + "；".join(_write_errors[:5])
                + ("…" if len(_write_errors) > 5 else ""))

        _t7_dict = ss.get("t7_ledgers", {}) or {}
        _funds_lookup = {fund_pk_str(_f): _f
                         for _f in ss.get("portfolio_funds", []) or []}
        if _t7_dict:
            try:
                from services.ledger_service import Ledger as _LedSave
                out["n_state"] = save_all_ledgers_snapshot(
                    client, sheet_id, _t7_dict, _funds_lookup, ledger_class=_LedSave)
            except (PolicySheetError, OAuthError) as _e_sn:
                out["warnings"].append(
                    f"_T7_State 寫入失敗：{str(_e_sn)[:120]}")
            # v18.182：人看得懂的完整成本帳本 → _持倉總覽
            try:
                out["n_overview"] = save_holdings_overview(
                    client, sheet_id, _t7_dict, _funds_lookup)
            except (PolicySheetError, OAuthError) as _e_ov:
                out["warnings"].append(
                    f"_持倉總覽 寫入失敗：{str(_e_ov)[:120]}")
        out["ok"] = True
    except (PolicySheetError, OAuthError) as _pe:
        out["error"] = f"Sheet 寫入失敗：{_pe}"
    except Exception as _e:
        out["error"] = f"未預期錯誤：[{type(_e).__name__}] {_e}"
    return out


def _load_all_from_sheet_v2(client: object,
                              sheet_id: str,
                              ss: MutableMapping[str, Any],
                              *,
                              refresh_only: bool = False) -> dict:
    """v18.250 PR C：v2 schema 主讀回路徑（10 欄 → portfolio_funds + ledger,v19.436）。

    從 v2 10 欄反推：
    - portfolio_funds：保留 prev fund 的 metadata（name/series/dividends/metrics/
      moneydj_raw），覆蓋 units/avg_nav/avg_fx/invest_twd/div_cash_pct/is_core 等
      持倉欄位（10 欄帶來的最新值）
    - t7_ledgers：對每檔 units>0 的基金，建空 Ledger + 一筆 subscribe 還原
      position snapshot（units / cost_unit / fx_avg / TWD 成本）

    **trade-off**：完整 transactions 歷史不從 v2 重建（10 欄沒這個資訊）；
    若需歷史，仍需 `_T7_State` snapshot — 但 v2 主路徑設計上不依賴它。
    """
    from datetime import date as _date
    out = {"ok": False, "refresh_only": refresh_only,
           "added": [], "kept": [], "removed": [], "reused": [],
           "restored_ct": 0, "reconciled_added": 0,
           "warnings": [], "error": None}
    try:
        _df = load_all_policies_v2(client, sheet_id)
        if not _df.empty and "policy_id" in _df.columns:
            ss["policy_tabs"] = sorted(
                {str(_t).strip() for _t in _df["policy_id"] if str(_t).strip()})
        else:
            ss["policy_tabs"] = []
        ss["policies_df"] = _df

        if refresh_only:
            out["ok"] = True
            return out

        _prev_funds = list(ss.get("portfolio_funds", []) or [])
        _prev_by_pk = {fund_pk_str(_f): _f for _f in _prev_funds}
        _new_funds: list[dict] = []
        _prev_codes = {fund_pk_str(_f) for _f in _prev_funds}
        _new_codes = set()
        for _, _row in _df.iterrows():
            # v19.436:item_type 已退役,10 欄 schema 全為基金列 → 只需跳過無主鍵的空列
            # (原 `item_type != fund → continue` 在無 item_type 欄時會把每列都當非基金跳掉)。
            _pid = str(_row.get("policy_id", "") or "").strip()
            _code = str(_row.get("fund_code", "") or "").strip().upper()
            if not _pid or not _code:
                continue
            _pk = f"{_pid}::{_code}"
            _new_codes.add(_pk)
            _prev = _prev_by_pk.get(_pk) or {}
            # 含中文「核心／衛星」；認不得的值 → None（未設定；寫回時保留 Sheet 原值）。
            _tier = normalize_tier(_row.get("tier"))
            _new_funds.append({
                **_prev,   # 保留 name / series / dividends / metrics / moneydj_raw 等
                "code":             _code,
                "policy_id":        _pid,
                "name":             (str(_row.get("fund_name", "") or "").strip()
                                       or _prev.get("name", "") or _code),
                # 2026-10-10 客戶裁示:未知幣別 ≠ USD —— Sheet 空白且無舊值 → 空白(未知)。
                "currency":         (str(_row.get("currency", "") or "").strip()
                                       or str(_prev.get("currency") or "").strip()),
                "units":            float(_row.get("units", 0) or 0),
                "avg_nav":          float(_row.get("avg_nav", 0) or 0),
                # v19.436:avg_nav_with_div 已非 v2 欄 → 不在此強寫 0(否則會蓋掉 `**_prev`
                # 帶進來的舊值,T7 含息成本 pre-fill 會被清零)。由 **_prev 沿用。
                "fx_avg":           float(_row.get("avg_fx", 0) or 0),
                "invest_twd":       int(_row.get("invest_twd", 0) or 0),
                "div_cash_pct":     float(_row.get("div_cash_pct", 100) or 0),
                "is_core":          (True if _tier == "core" else
                                     False if _tier == "satellite" else None),
                # 2026-10-10：v2 分頁的 `tier` 是本路徑唯一的級別權威；`**_prev` 可能帶進
                # 過期的 v1 `policy_tier`（同 session 先走過 v1 讀回，或還原過 JSON 備份），
                # 而 `resolve_tier` 讓 `policy_tier` 優先 —— 不清掉，舊值會蓋過這次讀回的級別，
                # 並在下次寫入時寫回 Sheet。寫空字串與「沒有這個鍵」對所有讀取端等價。
                "policy_tier":      "",
            })
        ss["portfolio_funds"] = _new_funds
        out["added"]   = sorted(_new_codes - _prev_codes)
        out["kept"]    = sorted(_new_codes & _prev_codes)
        out["removed"] = sorted(_prev_codes - _new_codes)

        # 從 10 欄重建 ledger snapshot
        try:
            from services.ledger_service import Ledger as _Ledger
            _new_ledgers: dict = {}
            for _f in _new_funds:
                _u = float(_f.get("units") or 0)
                _n = float(_f.get("avg_nav") or 0)
                _fx = float(_f.get("fx_avg") or 0)
                if _u > 0 and _n > 0 and _fx > 0:
                    _led = _Ledger(fund_code=_f["code"],
                                    currency=str(_f.get("currency") or "").strip())  # 未知≠USD
                    try:
                        _led.subscribe(amount_twd=_u * _n * _fx,
                                        fx_rate=_fx, nav=_n,
                                        txn_date=_date.today())
                        _new_ledgers[fund_pk_str(_f)] = _led
                    except Exception:
                        continue
            ss["t7_ledgers"] = _new_ledgers
            out["restored_ct"] = len(_new_ledgers)
            ss.pop("_t7_auto_restore_done", None)
            ss.pop("_t7_auto_estimate_done", None)
        except Exception as _e_ld:
            out["warnings"].append(
                f"v2 ledger 重建失敗（不影響 portfolio_funds）：{str(_e_ld)[:80]}")

        out["ok"] = True
    except (PolicySheetError, OAuthError) as _pe:
        if _is_quota_error(_pe):
            out["error"] = ("⏳ Google Sheets 讀取配額暫時超載（每分鐘上限）。"
                             "請等 30~60 秒再按「📥 立即全部讀回」。")
        else:
            out["error"] = f"v2 讀取失敗：{_pe}"
    except Exception as _e:
        out["error"] = f"未預期錯誤：[{type(_e).__name__}] {_e}"
    return out


def load_all_from_sheet(client: object,
                        sheet_id: str,
                        ss: MutableMapping[str, Any],
                        *,
                        oauth_mode: bool,
                        refresh_only: bool = False) -> dict:
    """全部讀回 / 只刷新清單。

    refresh_only=True 時只刷新 policy_tabs / policies_df，不動本地投組。

    回傳 dict：
      - ok:           bool
      - refresh_only: bool — 跟 input 對齊
      - added/kept/removed: list[str] — sync_policies_to_portfolio_funds report
      - restored_ct:  int  — T7 ledger 還原筆數
      - warnings:     list[str]
      - error:        str|None
    """
    # v18.250 PR C：schema-aware routing — v2 走專屬 helper
    if oauth_mode:
        try:
            _ver = detect_sheet_schema_version(client, sheet_id)
        except Exception:
            _ver = "v1"
        if _ver == "v2":
            return _load_all_from_sheet_v2(
                client, sheet_id, ss, refresh_only=refresh_only)

    out = {"ok": False, "refresh_only": refresh_only,
           "added": [], "kept": [], "removed": [], "reused": [],
           "restored_ct": 0, "reconciled_added": 0,
           "warnings": [], "error": None}
    try:
        if oauth_mode:
            _pdf = load_all_policy_worksheets(client, sheet_id)
            # v18.199：policy_tabs 直接從已讀回的 DataFrame 推（policy_id 欄 = 分頁名），
            # 不再額外呼叫 list_policy_worksheets → 省一次 open_by_key + worksheets 讀取
            # （切換/重讀帳本時讀取配額吃緊、易觸發 429 Quota exceeded）。
            if not _pdf.empty and "policy_id" in _pdf.columns:
                ss["policy_tabs"] = sorted(
                    {str(_t).strip() for _t in _pdf["policy_id"] if str(_t).strip()})
            else:
                ss["policy_tabs"] = []
        else:
            _pdf = load_policies(client, sheet_id)
        ss["policies_df"] = _pdf

        if refresh_only:
            out["ok"] = True
            return out

        _prev_funds = list(ss.get("portfolio_funds", []) or [])
        _merged, _report = sync_policies_to_portfolio_funds(_pdf, _prev_funds)
        # 跨帳本共用基金資訊：同 code 上一本已載入過 → 沿用免重抓（持倉仍走新帳本）
        from ui.helpers.portfolio_load import reuse_fund_info_by_code
        out["reused"] = reuse_fund_info_by_code(_merged, _prev_funds)
        ss["portfolio_funds"] = _merged
        out["added"]   = list(_report.get("added", []))
        out["kept"]    = list(_report.get("kept", []))
        out["removed"] = list(_report.get("removed", []))

        try:
            from services.ledger_service import Ledger as _Ledger
            _skipped_snap: list = []
            _restored = load_all_ledgers_snapshot(client, sheet_id, _Ledger, _skipped_snap)
            ss["_t7_snapshot_skipped"] = _skipped_snap     # 缺欄位未載入的帳本（UI 揭露；存檔時原列保留）
            if _skipped_snap:
                out["warnings"].append(
                    f"⬜ {len(_skipped_snap)} 檔雲端帳本快照無法還原未載入（原列保留、不會被覆寫）："
                    + "、".join(x["pk"] for x in _skipped_snap[:5]))
            # v18.187：一律覆蓋 t7_ledgers（含「空 → 清掉」）。否則切換到「沒有
            # _T7_State 快照」的帳本時會殘留前一本的帳本，造成 user 反映的
            # 「切換帳本後帳本無法更新」（持倉換了、T7 帳本面板卻還是舊本）。
            ss["t7_ledgers"] = _restored or {}
            out["restored_ct"] = len(_restored or {})
            # 清自動還原旗標 → 換帳本後 T7 區塊會對「新帳本」重跑 auto-restore，
            # 新本無快照時 t7_ledgers 維持空（正確），不再顯示舊本資料。
            ss.pop("_t7_auto_restore_done", None)
            ss.pop("_t7_auto_estimate_done", None)
            if _restored:
                try:
                    from ui.tab3_t7_ledger import _sync_invest_twd_from_ledgers
                    _sync_invest_twd_from_ledgers()
                except Exception as _e_sync:
                    out["warnings"].append(
                        f"invest_twd 同步失敗（不影響資料正確性）：{str(_e_sync)[:80]}")
        except (PolicySheetError, OAuthError) as _e_ld:
            out["warnings"].append(f"_T7_State 讀回失敗：{str(_e_ld)[:120]}")

        # v18.191：讀取齊全 — 保證每個帳本部位都有 portfolio_funds spine + 回填成本
        # 基礎（avg_nav/fx_avg/units/含息成本）。修 user「讀取時帳本一直缺資料」：
        # 保單分頁與 _T7_State 漂移時，只在快照裡的基金原本會看不到。
        try:
            from ui.helpers.portfolio_load import reconcile_funds_with_ledgers
            _rec_funds, _n_added = reconcile_funds_with_ledgers(
                ss.get("portfolio_funds", []), ss.get("t7_ledgers", {}))
            ss["portfolio_funds"] = _rec_funds
            out["reconciled_added"] = _n_added
        except Exception as _e_rec:
            out["warnings"].append(
                f"帳本對帳失敗（不影響既有資料）：{str(_e_rec)[:80]}")

        out["ok"] = True
    except (PolicySheetError, OAuthError) as _pe:
        # v18.199：429 配額超載 → 友善訊息（切換/重讀太頻繁，等 30-60s 配額重置即可）
        if _is_quota_error(_pe):
            out["error"] = ("⏳ Google Sheets 讀取配額暫時超載（每分鐘上限）。"
                            "剛切換 / 重讀帳本太頻繁——請等 30~60 秒，待配額重置後"
                            "再按一次「📥 立即全部讀回」即可（資料沒壞）。")
        else:
            out["error"] = f"Sheet 操作失敗：{_pe}"
    except Exception as _e:
        if _is_quota_error(_e):
            out["error"] = ("⏳ Google Sheets 讀取配額暫時超載（每分鐘上限）。"
                            "請等 30~60 秒再按「📥 立即全部讀回」。")
        else:
            out["error"] = f"未預期錯誤：[{type(_e).__name__}] {_e}"
    return out

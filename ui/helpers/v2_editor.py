"""ui/helpers/v2_editor.py — v18.149 Schema v2 native UI（PR B）

提供 user 跟 v2 schema（每張保單一個 worksheet、11 欄）互動的編輯介面：
- `render_v2_section(client, sheet_id)`：主入口（從 tab3 expander 呼叫）
- `render_first_use_wizard(...)`：empty sheet 時的 4-step 引導
- 每張保單一個區塊，內含 fund / cash 兩個 `st.data_editor` + [💾 存到雲端] 按鈕

設計原則（與 CLAUDE.md §2 一致）：
- 純 UI 層；CRUD I/O 委由 `repositories.policy_repository` 的 v2 API
- 本機編輯狀態存在 `st.session_state["_v2_buf"][policy_id]` 內，按存檔才推雲端
- 失敗訊息 in-place（`st.error`），不在這一層丟例外
"""
from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from shared.ttls import TTL_1MIN
from repositories.policy_repository import (
    ALL_COLS_V2,
    PolicySheetError,
    _sanitize_tab_name,
    aggregate_split_estimates,
    compute_units,
    ensure_policy_worksheet,
    estimate_dividend_split,
    invest_display_int,
    load_policy_v2,
    skipped_note,
    split_fx_args,
    write_policy_v2,
)


# ════════════════════════════════════════════════════════════
# session_state key 助記
# ════════════════════════════════════════════════════════════
_KEY_V2_BUF = "_v2_buf"           # dict[policy_id, {"fund": df, "dirty": bool}]
_KEY_V2_LOADED = "_v2_loaded_sid"  # 已從這個 sheet_id 讀過資料


def _ensure_buf() -> dict:
    if _KEY_V2_BUF not in st.session_state:
        st.session_state[_KEY_V2_BUF] = {}
    return st.session_state[_KEY_V2_BUF]


# v19.436:編輯器顯示欄(9 欄) —— 去掉 avg_nav_with_div/現金列;policy_id 由 tab 名帶。
_FUND_EDIT_COLS = ["fund_code", "fund_name", "units", "avg_nav",
                   "avg_fx", "currency", "tier", "invest_twd", "div_cash_pct"]


def _empty_fund_df() -> pd.DataFrame:
    return pd.DataFrame(columns=list(_FUND_EDIT_COLS))


def _ccy_from_sheet(raw: Any) -> str:
    """Sheet 的 `currency` 欄 → ISO 3 碼；**空白就回空字串，絕不猜 USD**。

    稽核 J1 根因修復（2026-08-14）
    ---------------------------------
    原本這裡是 `str(r.get("currency", "") or "USD")` —— 相鄰的 `fund_name` 與
    `tier` 都是 `or ""`（空就空），**獨獨這一欄無中生有一個 "USD"**。

    後果（已在部署站台實測）：Sheet 的 currency 欄空白時，台幣計價的基金
    （安聯台灣大壩 ACDD01 / 安聯台灣智慧 ACDD19，NAV 324.85 / 418.03 **台幣**）
    被標成 USD → `checkup.py` 拿它去 `_safe_fx("USD")` 得 32.11 →
    「原幣本金」= 294,904 ÷ 32.112 = 9,183.64、可申購單位數 = 95.86，
    而正確值是 294,904 ÷ 324.85 = **907.8 單位** → **低估 32.1 倍**。
    同時讓「FX 曝險摘要」印出「USD 25 檔（100%）」與一句錯誤的風險警語。

    關鍵是：下游其實**守得很嚴**（`services/fund_row.py:81,90-94` 與
    `ui/helpers/fund/checkup.py:328,365` 都用 `default=""`，抓不到就整列標失敗
    或顯示 `—`），但它們檢查的是「有沒有值」—— 而上游已經把值填好了，
    於是全部失效。守門必須設在注入點，也就是這裡。

    三種 Sheet 內容都正確處理：
    - 空白 / None      → `""`（下游守門接手，顯示 `—` 或整列標失敗）
    - 中文「台幣」/「美元」→ 走 `services.currency.normalize_ccy` 正規化成 TWD / USD
    - 已是 ISO「USD」   → 原樣保留（尊重 Sheet）
    """
    from services.currency import normalize_ccy  # noqa: PLC0415 — 純函式、零 IO
    _raw = str(raw or "").strip()
    if not _raw:
        return ""
    # default="" 顯式覆寫掉 normalize_ccy 自己的 "USD" 預設（services/currency.py:40）
    return normalize_ccy(_raw, default="")


def _split_policy_df(df: pd.DataFrame) -> pd.DataFrame:
    """v2 10 欄 df → fund 編輯視圖(9 欄)。v19.436:現金列已退役,不再分區。"""
    if df is None or df.empty:
        return _empty_fund_df()
    _cols = [c for c in _FUND_EDIT_COLS if c in df.columns]
    return df[_cols].reset_index(drop=True)


def _merge_policy_df(policy_id: str, fund_df: pd.DataFrame) -> pd.DataFrame:
    """fund 編輯視圖 → 10 欄 df（給 write_policy_v2 用）。v19.436:全基金列、無現金列。"""
    rows: list[dict] = []
    for _, r in fund_df.iterrows():
        code = str(r.get("fund_code", "") or "").strip()
        if not code:
            continue
        # v18.153：units 公式自動算（user 直接看到結果，存進去給 T7 用）
        _inv = float(r.get("invest_twd", 0) or 0)
        _nav = float(r.get("avg_nav", 0) or 0)
        _fx  = float(r.get("avg_fx", 0) or 0)
        # v18.160：div_cash_pct clip 至 [0,100]，缺值預設 100
        _dcp = r.get("div_cash_pct", 100)
        try:
            _dcp = float(_dcp) if _dcp not in (None, "") else 100.0
        except (TypeError, ValueError):
            _dcp = 100.0
        _dcp = max(0.0, min(100.0, _dcp))
        rows.append({
            "policy_id":        policy_id,
            "fund_code":        code,
            "fund_name":        str(r.get("fund_name", "") or ""),
            # 稽核 J1 根因：原 `or "USD"` 會憑空造幣別 → 台幣基金金額差 32 倍。
            # 詳見本檔 `_ccy_from_sheet` 的 docstring。
            "currency":         _ccy_from_sheet(r.get("currency", "")),
            "tier":             str(r.get("tier", "") or ""),
            "invest_twd":       _inv,
            "div_cash_pct":     _dcp,
            "units":            compute_units(_inv, _nav, _fx),
            "avg_nav":          _nav,
            "avg_fx":           _fx,
        })
    return pd.DataFrame(rows, columns=list(ALL_COLS_V2))


def _render_div_split_estimate(policy_id: str, fund_df: pd.DataFrame) -> None:
    """v18.160：在保單編輯區下方顯示「📊 配息估算」mini-section。

    依 user 手填的年配息率假設 + 每檔基金的 div_cash_pct，估算
    年現金流 / 年新增單位數。純前端計算（不依賴 portfolio_funds metrics），
    user 即看即得。
    """
    if fund_df is None or fund_df.empty:
        return
    # 只算有 invest_twd 的列
    rows = []
    for _, r in fund_df.iterrows():
        code = str(r.get("fund_code", "") or "").strip()
        inv = float(r.get("invest_twd", 0) or 0)
        if not code or inv <= 0:
            continue
        rows.append(r)
    if not rows:
        return

    # v19.346：expander → container(border)。本 mini-section 從 _render_policy_block
    # 內渲染,而該區塊又位於 tab3「保單管理」expander 內 → 不得用巢狀 expander
    # (StreamlitAPIException: Expanders may not be nested inside other expanders)。
    with st.container(border=True):
        st.markdown("**📊 配息現金/單位拆分估算（依 div_cash_pct）**")
        st.caption(
            "ℹ️ 估算用 user 手填的「年配息率假設 %」乘上每檔基金的 invest_twd，"
            "再依 `現金給付%` 拆分。實際配息以保險公司每月對帳單為準。"
        )
        # v18.170：年/月切換 — 月模式下年率÷12 顯示月配息/月現金/月新增單位
        _est_c1, _est_c2 = st.columns([1, 2])
        rate_pct = _est_c1.number_input(
            "年配息率假設 %", min_value=0.0, max_value=30.0, value=5.0, step=0.5,
            key=f"div_est_rate_{policy_id}",
            help="如不確定可填 5（市場平均月配息基金約 4-7%）。Tab2 載入該基金後可看到實際年化配息率。",
        )
        _period = _est_c2.segmented_control(
            "估算週期",
            ["📅 年估算", "📆 月估算"],
            default="📅 年估算",
            key=f"div_est_period_{policy_id}",
            help="年估算：rate × invest；月估算：rate/12 × invest（對保險公司月對帳單用）",
        ) or "📅 年估算"
        _is_monthly = _period.startswith("📆")
        _div = 12.0 if _is_monthly else 1.0
        _label = "月" if _is_monthly else "年"

        # v18.273：抓即時 FX 給「配息折算」用（成本基礎仍走 avg_fx）
        # User 反饋「組合買入的匯率固定，但轉配息由美元轉台必須要即時匯率」
        _current_fx_cache: dict[str, float] = {}
        def _get_current_fx(_ccy: str) -> "float | None":
            _ccy = (_ccy or "").strip().upper()
            if not _ccy or _ccy == "TWD":
                return None            # G3：TWD 以 same_currency 明示；空幣別＝未知，不當 TWD、不補 0
            if _ccy in _current_fx_cache:
                return _current_fx_cache[_ccy]
            try:
                from services.fund_service import get_latest_fx as _gf
                import os as _os_dvs
                _fk = ""
                try:
                    _fk = st.secrets.get("FRED_API_KEY", "")
                except Exception:
                    _fk = ""
                _fk = _fk or _os_dvs.environ.get("FRED_API_KEY", "")
                _v = _gf(f"{_ccy}TWD=X", fred_api_key=_fk)
                from shared.converters import fx_rate_or_reason as _fxr
                _current_fx_cache[_ccy] = _fxr(_v)[0]      # 無效（None／0／NaN／bool…）→ None，不補 0
            except Exception:
                _current_fx_cache[_ccy] = None
            return _current_fx_cache[_ccy]

        out_rows = []
        _est_items: list = []
        for r in rows:
            _avg_fx_r = r.get("avg_fx")
            _ccy_r = str(r.get("currency", "") or "").strip().upper()
            est = estimate_dividend_split(
                invest_twd=r.get("invest_twd"),
                annual_div_rate_pct=rate_pct / _div,
                div_cash_pct=r.get("div_cash_pct", 100) or 100,
                avg_nav=r.get("avg_nav"),
                avg_fx=_avg_fx_r,
                **split_fx_args(_ccy_r, _get_current_fx(_ccy_r)),   # v18.273／G3：current_fx 守衛＋same_currency 僅確證 TWD
            )
            _est_items.append((str(r.get("fund_code", "") or ""), est))
            _na = "—"   # G3：缺值顯示「—」＋原因，不顯示 0
            _why = est.get("fx_reason") or est.get("input_reason")
            out_rows.append({
                "基金代號":                str(r.get("fund_code", "") or ""),
                "投資金額(TWD)":           ("—" if invest_display_int(r.get("invest_twd")) is None else invest_display_int(r.get("invest_twd"))),   # 修：int(NaN) 崩頁
                "現金%":                   _na if est["cash_pct"] is None else int(est["cash_pct"]),
                "單位%":                   _na if est["unit_pct"] is None else int(est["unit_pct"]),
                f"{_label}配息總額(TWD)":  _na if est["annual_div_twd"] is None else int(est["annual_div_twd"]),
                f"{_label}現金流入(TWD)":  _na if est["cash_twd"] is None else int(est["cash_twd"]),
                f"{_label}再投入(TWD)":    _na if est["reinvest_twd"] is None else int(est["reinvest_twd"]),
                f"{_label}新增單位數":      _na if est["new_units"] is None else round(est["new_units"], 4),
                "缺值原因":                 _why or "",
            })
        _agg = aggregate_split_estimates(_est_items)      # 缺值列不進合計（合計為「已知列」，不是全組合）
        total_div, total_cash, total_reinv = _agg["total_div"], _agg["total_cash"], _agg["total_reinv"]
        st.dataframe(pd.DataFrame(out_rows), use_container_width=True, hide_index=True)
        _sk = skipped_note(_agg["skipped"])
        if _sk:
            st.caption(_sk)
        c1, c2, c3 = st.columns(3)
        c1.metric(f"📦 {_label}配息總額", f"NTD {int(total_div):,}")
        c2.metric(f"💵 {_label}現金流入", f"NTD {int(total_cash):,}",
                  delta=f"{(total_cash/total_div*100 if total_div else 0):.0f}% 現金")
        c3.metric(f"🪙 {_label}再投入累積單位",
                  f"NTD {int(total_reinv):,}",
                  delta=f"{(total_reinv/total_div*100 if total_div else 0):.0f}% 單位")


def _is_quota_msg(e: Exception) -> bool:
    """v18.152: 偵測 Google Sheets 429 quota，給 friendly UI 訊息用。"""
    m = str(e)
    return ("429" in m or "Quota exceeded" in m
            or "RATE_LIMIT" in m or "RESOURCE_EXHAUSTED" in m)


def _show_quota_friendly(prefix: str, e: Exception) -> None:
    """v18.152: 把 raw API 例外換成中文友善訊息。"""
    if _is_quota_msg(e):
        st.warning(
            f"⏳ {prefix}：Google Sheets API 配額暫時超載"
            "（每 user 每分鐘 60 reads 上限）。"
            "請等 30-60 秒再點頁面任何按鈕重整（已內建退避重試，仍可能需要稍候）。"
        )
    else:
        st.error(f"❌ {prefix}：{e}")


# v18.152：Streamlit cache wrapper — 同一 (sheet_id, policy_id) 60 秒內只打一次 API
# 避免 Tab3 反覆 rerun（任何 button 點擊）都重新 list+load 整個帳本爆 quota。
@st.cache_data(ttl=TTL_1MIN, show_spinner=False)
def _cached_load_policy_v2(_client: Any, sheet_id: str, policy_id: str):
    """`_client` 前綴底線 → Streamlit 不對 client object 計 hash。"""
    return load_policy_v2(_client, sheet_id, policy_id)


@st.cache_data(ttl=TTL_1MIN, show_spinner=False)
def _cached_list_policies(_client: Any, sheet_id: str):
    from repositories.policy_repository import list_policy_worksheets as _lpw
    return _lpw(_client, sheet_id)


def _invalidate_cache(sheet_id: str, policy_id: str | None = None) -> None:
    """寫入後 / user 主動 reload 時清快取。policy_id None → 清整本。"""
    _cached_list_policies.clear()
    _cached_load_policy_v2.clear()


def _load_policy_into_buf(client: Any, sheet_id: str, policy_id: str) -> None:
    """從雲端讀單張保單 v2 資料進 buf；走 60s cache 避免 429。"""
    buf = _ensure_buf()
    try:
        df = _cached_load_policy_v2(client, sheet_id, policy_id)
    except PolicySheetError as e:
        _show_quota_friendly(f"讀「{policy_id}」失敗", e)
        return
    buf[policy_id] = {"fund": _split_policy_df(df), "dirty": False}


# ════════════════════════════════════════════════════════════
# 主入口
# ════════════════════════════════════════════════════════════
def render_v2_section(client: Any, sheet_id: str) -> None:
    """v2 native UI 主入口 — 從 tab3 expander 內呼叫。

    呼叫條件：caller 已確認 `detect_sheet_schema_version(...)` == "v2"。
    """
    st.markdown("---")
    st.markdown("##### 📋 v2 保單顯示（唯讀）")
    st.caption(
        "**唯讀顯示** —— App 不再寫回、**不會清空**你的 Google Sheet 資料（user 2026-08-13 決策）。"
        "要新增/修改保單或基金，請**直接到 Google Sheet 依範本欄位填**（每張保單一個分頁）；"
        "改完回這裡按 **[📥 重新讀回]** 拿最新。"
    )

    # 列保單（v18.152：走 60s cache）
    try:
        policy_ids = _cached_list_policies(client, sheet_id)
    except PolicySheetError as e:
        _show_quota_friendly("列保單分頁失敗", e)
        if st.button("🔄 重試（清快取）", key="btn_retry_list_v2"):
            _invalidate_cache(sheet_id)
            st.rerun()
        return

    # session_state buf：新 sheet 或還沒讀過 → 全部 lazy load
    if st.session_state.get(_KEY_V2_LOADED) != sheet_id:
        for pid in policy_ids:
            _load_policy_into_buf(client, sheet_id, pid)
        st.session_state[_KEY_V2_LOADED] = sheet_id

    # Empty Sheet / 沒有保單 → 唯讀模式:提示直接到 Google Sheet 建立(不在 App 寫)
    if not policy_ids:
        st.info("ℹ️ 這本帳本還沒有任何保單。請**直接到 Google Sheet 新增一個保單分頁**"
                "(依範本欄位),再回這裡按 [📥 重新讀回]。App 不再代寫、不會清空你的資料。")
        return

    # 既有保單列表(唯讀顯示)
    buf = _ensure_buf()
    for pid in policy_ids:
        _render_policy_block(client, sheet_id, pid, buf.get(pid, {}))

    # v19.451 唯讀:移除「➕ 新增保單」寫入區。新增保單請直接在 Google Sheet 開新分頁(依範本)。
    st.markdown("---")
    st.caption("➕ 要新增保單?請直接到 Google Sheet 建一個新分頁(依範本欄位),App 不代寫。")


# ════════════════════════════════════════════════════════════
# 單張保單區塊
# ════════════════════════════════════════════════════════════
def _render_policy_block(client: Any, sheet_id: str, policy_id: str, buf_one: dict) -> None:
    fund_df = buf_one.get("fund", _empty_fund_df())
    dirty = buf_one.get("dirty", False)

    _title = f"📋 保單「{policy_id}」"
    if dirty:
        _title += "  🔸 未存檔"
    # v19.346：expander → container(border)。render_v2_section 從 tab3「保單管理」
    # expander 內呼叫(見 module docstring),巢狀 expander 會 crash 整個 v2 編輯 UI
    # (StreamlitAPIException: Expanders may not be nested inside other expanders)。
    # 代價:每張保單改為常開外框卡片,不再各自收合。
    with st.container(border=True):
        st.markdown(f"#### {_title}")
        # v18.153：色彩說明 + auto 欄位視覺區隔
        st.caption(
            "🟨 黃底：自己填（保單對帳單抄）　·　"
            "⬜ 灰底：自動帶（MoneyDJ / 公式算）"
        )
        # fund 編輯 — 12 欄裡的 9 欄；auto cols 標 disabled、user cols 可編
        st.markdown("**💼 基金持有**")
        # 在送 data_editor 前 inject units 計算結果（read-only 顯示）
        if not fund_df.empty:
            fund_df = fund_df.copy()
            fund_df["units"] = fund_df.apply(
                lambda r: compute_units(r.get("invest_twd", 0) or 0,
                                          r.get("avg_nav", 0) or 0,
                                          r.get("avg_fx", 0) or 0), axis=1)
        edited_fund = st.data_editor(
            fund_df,
            num_rows="fixed",
            disabled=True,       # v19.451 唯讀:App 不再寫回/清空 Sheet;新增修改請直接改 Google Sheet
            use_container_width=True,
            key=f"de_fund_{policy_id}",
            column_config={
                # USER-input (yellow)
                "fund_code":        st.column_config.TextColumn(
                                        "🟨 基金代號", required=True,
                                        help="到 MoneyDJ 抓 NAV 的代號"),
                "avg_nav":          st.column_config.NumberColumn(
                                        "🟨 平均買入單位成本（選填）", format="%.4f",
                                        help="持倉模擬用;對帳單欄(1)。不填不影響配置分析"),
                "avg_fx":           st.column_config.NumberColumn(
                                        "🟨 平均買入匯率（選填）", format="%.4f",
                                        help="持倉模擬用;對帳單欄(3)"),
                "invest_twd":       st.column_config.NumberColumn(
                                        "🟨 投資金額 (TWD)", format="%d",
                                        help="對帳單欄(4);配置分析的核心欄"),
                # AUTO (grey, disabled)
                "fund_name":        st.column_config.TextColumn(
                                        "⬜ 基金名稱（自動）", disabled=True,
                                        help="存檔時用 fund_code 從 MoneyDJ 帶入"),
                "units":            st.column_config.NumberColumn(
                                        "⬜ 持有單位數（自動算）", format="%.4f",
                                        disabled=True,
                                        help="= 淨投資金額 / (平均單位成本 × 平均匯率)"),
                "currency":         st.column_config.TextColumn(
                                        "⬜ 幣別（自動）", disabled=True,
                                        help="存檔時從 MoneyDJ 帶入"),
                # 2026-10-10：~~help="存檔時自動判斷，可手動修正"~~ —— 系統不再自動判斷級別
                # （且本表唯讀），那句說明已不成立，移除（不另寫新文案）。
                "tier":             st.column_config.SelectboxColumn(
                                        "配置級別", options=["", "core", "satellite"]),
                # v18.160：配息「現金給付 %」（單位數% = 100 - 該值）
                "div_cash_pct":     st.column_config.NumberColumn(
                                        "🟨 現金給付 %",
                                        min_value=0, max_value=100, step=10,
                                        format="%d",
                                        help="保險公司 APP 設定的「配息現金給付%」。"
                                             "100 = 全部現金、0 = 全部新增單位、"
                                             "80 = 80% 現金 + 20% 新增單位（如 USDEQ5110）。"
                                             "預設 100（多數保單預設行為）。"),
            },
        )
        # v18.160：顯示「單位數%」derived caption + 配息估算 mini-section
        try:
            _dcps = [float(v) for v in edited_fund.get("div_cash_pct", []) if v not in (None, "")]
            if _dcps:
                _avg_cash = sum(_dcps) / len(_dcps)
                st.caption(
                    f"💡 配息拆分均值：**現金 {_avg_cash:.0f}%** / "
                    f"**新增單位 {100 - _avg_cash:.0f}%**（保單內所有基金平均）。"
                    "每檔基金可獨立設定，例如保險公司 APP 設「80% 現金、20% 單位」就填 80。"
                )
        except Exception:
            pass
        _render_div_split_estimate(policy_id, edited_fund)

        # v19.451 唯讀:移除「存到雲端 / 刪除保單」寫入按鈕(避免 write_policy_v2 clear→覆寫
        # 誤清空 Sheet;user 2026-08-13 決策)。只留「重新讀回」(純讀,從雲端拿最新)。
        if st.button("📥 重新讀回（從雲端讀最新）", key=f"btn_reload_{policy_id}",
                     use_container_width=True):
            _invalidate_cache(sheet_id, policy_id)
            _load_policy_into_buf(client, sheet_id, policy_id)
            st.rerun()


# ════════════════════════════════════════════════════════════
# 新增保單
# ════════════════════════════════════════════════════════════
def _render_new_policy_section(client: Any, sheet_id: str) -> None:
    st.markdown("##### ➕ 新增保單")
    _nc1, _nc2 = st.columns([3, 2])
    new_pid = _nc1.text_input(
        "新保單名稱（會變成 Sheet 的 worksheet tab 名）",
        key="v2_new_policy_name",
        placeholder="例：富邦人壽-001 / 國泰-USD / 退休帳戶",
    ).strip()
    _nc2.write("")
    _nc2.write("")
    if _nc2.button("🆕 建立保單分頁", key="btn_v2_new_policy",
                    type="primary", use_container_width=True,
                    disabled=not new_pid):
        try:
            sanitized = _sanitize_tab_name(new_pid)
            ensure_policy_worksheet(client, sheet_id, sanitized)
            # 寫一個 v2 header（讓 detect_sheet_schema_version 一致回 v2）
            empty_df = pd.DataFrame(columns=list(ALL_COLS_V2))
            write_policy_v2(client, sheet_id, sanitized, empty_df)
            st.success(f"✅ 已建立保單「{sanitized}」")
            _invalidate_cache(sheet_id)
            _load_policy_into_buf(client, sheet_id, sanitized)
            # 清掉 input
            st.session_state.pop("v2_new_policy_name", None)
            st.rerun()
        except PolicySheetError as e:
            _show_quota_friendly("建立失敗", e)


# ════════════════════════════════════════════════════════════
# 第一次使用 wizard（empty sheet 引導）
# ════════════════════════════════════════════════════════════
def render_first_use_wizard(client: Any, sheet_id: str) -> None:
    """2-step wizard：建保單名 → 加第一檔基金 → 存檔（v19.436:移除含息成本/現金步驟）。"""
    st.markdown("---")
    st.markdown("#### 🪜 第一次使用嚮導")
    st.caption("跟著 2 步走，建立你的第一張保單與第一檔基金（之後直接編輯即可）。")

    # Step 1：保單名
    # v18.153：wizard 只露 user-input 欄位
    # 自動帶：fund_name、currency（MoneyDJ）｜ units（公式算）｜ ~~tier（_is_core_fund）~~
    # 2026-10-10（客戶裁示：不猜級別）：tier 不再自動帶，寫進 Sheet 的是空白（未設定）。
    st.markdown("**Step 1 / 2：保單名稱**")
    pid = st.text_input("🟨 保單名稱", key="wiz_pid",
                          placeholder="例：富邦人壽-001").strip()

    st.markdown("**Step 2 / 2：第一檔基金（保險公司對帳單抄上來）**")
    _f1, _f2 = st.columns(2)
    fcode = _f1.text_input("🟨 基金代號", key="wiz_fcode",
                              placeholder="例：FIDXEQI.LX",
                              help="到 MoneyDJ 抓 NAV 的代號；存檔時自動帶基金名稱/幣別").strip()
    inv_twd = _f2.number_input("🟨 投資金額 TWD（對帳單欄(4)）", key="wiz_inv_twd",
                                 min_value=0, step=1000, format="%d",
                                 help="配置分析的核心欄位（必填）")
    st.caption("下面兩欄是**持倉模擬選填**（想看市值/損益才填，不填不影響配置分析）：")
    _f5, _f6 = st.columns(2)
    avg_nav = _f5.number_input("平均買入單位成本（選填，欄(1)）", key="wiz_avg_nav",
                                min_value=0.0, step=0.001, format="%.4f")
    avg_fx = _f6.number_input("平均買入匯率（選填，欄(3)）", key="wiz_avg_fx",
                                min_value=0.0, step=0.01, format="%.4f")

    # 即時算 units 預覽
    if avg_nav > 0 and avg_fx > 0 and inv_twd > 0:
        _u_preview = compute_units(inv_twd, avg_nav, avg_fx)
        if _u_preview is None:
            st.info("🧮 無法由對帳單算式推得持有單位數（匯率／淨值／投資額無效）；請手動輸入單位數。")
        else:
            st.info(f"🧮 自動算：持有單位數 ≈ **{_u_preview:.4f}**（= {inv_twd:,} / ({avg_nav:.4f} × {avg_fx:.4f}）")

    st.markdown("---")
    _ok1, _ok2 = st.columns([2, 3])
    if _ok1.button("✅ 建立並存檔", key="btn_wiz_finish",
                    type="primary", use_container_width=True,
                    disabled=not (pid and fcode and inv_twd > 0)):
        try:
            sanitized = _sanitize_tab_name(pid)
            # 自動：MoneyDJ 抓 fund_name + currency（~~_is_core_fund 判 tier~~ 已停用，tier 恆為空白）
            _fname, _ccy, _tier = _autofill_from_moneydj(fcode)
            rows = [{
                "policy_id":        sanitized,
                "fund_code":        fcode,
                "fund_name":        _fname,
                # 稽核 J1：同 `_ccy_from_sheet` 的理由 —— MoneyDJ 沒給計價幣別時
                # 不可捏造 USD。寫空字串進 Sheet 是誠實的：下游 checkup / fund_row
                # 會顯示「—」或整列標失敗，而不是拿 32.11 的匯率去乘一檔台幣基金。
                # ⚠️ 本函式（render_first_use_wizard）目前 production 0 caller，
                #    此修正是為了「若日後復活不會帶著地雷」，非現行路徑。
                "currency":         _ccy_from_sheet(_ccy),
                "tier":             _tier,
                "invest_twd":       inv_twd,
                "div_cash_pct":     100,
                "units":            compute_units(inv_twd, avg_nav, avg_fx),
                "avg_nav":          avg_nav,
                "avg_fx":           avg_fx,
            }]
            df = pd.DataFrame(rows, columns=list(ALL_COLS_V2))
            write_policy_v2(client, sheet_id, sanitized, df)
            st.success(
                f"✅ 已建立保單「{sanitized}」+ {len(rows)} 列資料"
                + (f"，自動帶入：{_fname} ({_ccy})" if _fname else "")
            )
            _invalidate_cache(sheet_id)
            st.session_state.pop("_v2_show_wizard", None)
            for k in ("wiz_pid", "wiz_fcode", "wiz_avg_nav",
                      "wiz_avg_fx", "wiz_inv_twd"):
                st.session_state.pop(k, None)
            st.session_state.pop(_KEY_V2_LOADED, None)
            st.rerun()
        except PolicySheetError as e:
            _show_quota_friendly("建立失敗", e)

    if _ok2.button("取消（回主畫面）", key="btn_wiz_cancel",
                    use_container_width=True):
        st.session_state.pop("_v2_show_wizard", None)
        st.rerun()


def _autofill_from_moneydj(fund_code: str) -> tuple[str, str, str]:
    """v18.153：從 MoneyDJ 抓 fund_name / currency。

    ~~用 _is_core_fund 判 tier~~ —— 2026-10-10（客戶裁示：系統不以基金名稱猜核心／衛星，
    也不把猜測寫進 Sheet）：第三個回傳值 tier **恆為空字串**（未設定），保留位置只為不改簽章。

    抓失敗 → 回 ("", "", "")，caller 再 fallback default。
    """
    fname, ccy, tier = "", "", ""
    if not fund_code:
        return fname, ccy, tier
    try:
        # v19.240 R8 EX-L1ORCH-1 退役:走 L2 enriched wrapper(含 metrics + reconcile)
        from services.fund_service import fetch_fund_from_moneydj_url_enriched
        raw = fetch_fund_from_moneydj_url_enriched(fund_code)
        fname = raw.get("fund_name", "") or ""
        ccy = raw.get("currency", "") or raw.get("metrics", {}).get("currency", "")
    except Exception:
        pass   # smoke-allow-pass — MoneyDJ 抓失敗，user 之後可手動補
    return fname, ccy, tier

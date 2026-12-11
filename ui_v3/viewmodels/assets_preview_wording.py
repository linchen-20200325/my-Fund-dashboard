# -*- coding: utf-8 -*-
"""💼 我的資產頁 Preview 的**暫行**字樣（只供隔離式假資料 Preview 的 renderer 使用；暫行·未核准）。

與 `assets_page.py` 內的 `ASSETS_PENDING_WORDING`（狀態與原因句）分工：本檔只放 renderer 版面需要、但前者沒有的幾個標籤字樣。
每一條都是 `PendingWording`（status 恆為 pending、帶出處）；畫面上以 `data-pending-wording` 標記並帶虛線底線，客戶定字後搬進規則表並刪除該列。

出處（讀碼對照）：A20 四格標籤＝`docs/v2/82` 說明的「程式現行標籤（總資產、總損益、報酬、配息）」，即 `ui_v2/asset/overview.py` 的
`SUMMARY_LABELS`；82 明寫「四格標籤＝A20 現行標籤，不代表核准新文案」。其餘標籤取自 82 §11.9.4 線框的欄位名。
**一律暫行、未核准，可被客戶推翻；不新增任何狀態詞、符號或規則。**
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Mapping, Tuple

from ui_v3.viewmodels.assets_page import A20_CELL_CODES
from ui_v3.viewmodels.preview_wording import STATUS_PENDING, PendingWording

_SRC_LABEL = "docs/v2/82 摘要標籤說明（程式現行標籤；暫行、未核准、可被客戶推翻）"
_SRC_WIRE = "docs/v2/82 §11.9.4 線框欄位名（暫行、未核准、可被客戶推翻）"
_SRC_EXEC = "執行組暫擬（Preview 用；暫行、未核准）"
_SRC_DEC = "執行組依既有欄位語意暫擬（DEC-2026-11-16-01 待確認 (b) 未裁；暫行、未核准、不進已核准字樣表）"
_SRC_A60 = "執行組依 DEC-2026-11-17-01 D3／D6 要點暫擬（A60 標題與欄名、件數措辭皆待客戶確認；暫行、未核准、不進已核准字樣表）"
_SRC_TIER = "A1 持有頁三項線框 v3.1（SSOT issue 1296 留言 7610185640）；級別「⬜ 未定」＝GPT 核准 (a)（留言 7581269117），其餘為執行組暫擬的候選字樣；暫行、未核准、不進已核准字樣表"
_SRC_A60_UI = "ChatGPT UI 設計方向 2026-11-17（非客戶逐字裁示；暫行、未核准、不進已核准字樣表；件數 None 顯示 `◇ 資料未備` 是 FAKE Preview 對已核准正式模式字樣的預覽演示，不自動使其成為所有示範模式的正式契約）"

# A50 四欄的欄位代碼 → 暫行欄名字樣鍵（順序＝`adapters.assets_page.PROVISIONAL_ROW_FIELDS`；本檔不 import adapter，順序由測試鎖定）。
A50_FIELD_LABEL_KEYS: Tuple[Tuple[str, str], ...] = (
    ("fund_name", "a50_col_fund_name"), ("fund_code", "a50_col_fund_code"), ("ccy", "a50_col_ccy"), ("units_shares", "a50_col_units_shares"),
    ("policy_tier", "a50_col_policy_tier"))

# 級別三態（`shared.policy_tier.resolve_tier` 的結果 core／satellite／None→undefined）→ 暫行字樣鍵；髒值與缺值都是「未定」，不依名稱猜。
TIER_WORDING_KEYS: Mapping[str, str] = MappingProxyType({"core": "tier_core", "satellite": "tier_satellite", "undefined": "tier_undefined"})

# A20 四格位置代碼 → 暫行標籤字樣鍵（順序＝`A20_CELL_CODES`）。
A20_LABEL_KEYS: Tuple[Tuple[str, str], ...] = tuple(zip(A20_CELL_CODES, (
    "label_total_assets", "label_total_pnl", "label_return", "label_dividend")))

_LIST = (
    PendingWording("label_total_assets", "總資產", _SRC_LABEL),
    PendingWording("label_total_pnl", "總損益", _SRC_LABEL),
    PendingWording("label_return", "報酬", _SRC_LABEL),
    PendingWording("label_dividend", "配息", _SRC_LABEL),
    PendingWording("a00_label", "來源", _SRC_WIRE),
    PendingWording("a10_title", "資產配置", _SRC_WIRE),
    PendingWording("a10_basis_label", "基準", _SRC_WIRE),
    PendingWording("separator", "｜", _SRC_WIRE),
    PendingWording("a50_title", "完整持倉", _SRC_WIRE + "：A50 標題「完整持倉」；執行組依既有欄位語意暫擬（DEC-2026-11-16-01 待確認 (b) 未裁）"),
    PendingWording("a50_col_fund_name", "基金名稱", _SRC_DEC),
    PendingWording("a50_col_fund_code", "基金代號", _SRC_DEC),
    PendingWording("a50_col_ccy", "幣別", _SRC_DEC),
    PendingWording("a50_col_units_shares", "單位數", _SRC_DEC),
    PendingWording("a60_title", "來源與缺項證據", _SRC_WIRE + "：A60 標題「來源、略過、缺項證據」；" + _SRC_A60),
    PendingWording("a60_label_skipped_tabs", "略過分頁數", _SRC_A60),
    PendingWording("a60_label_skipped_rows", "略過列數", _SRC_A60),
    PendingWording("a60_state_read_failed", "來源讀取失敗，略過情形無法確認。", _SRC_A60_UI),
    PendingWording("a60_state_partial", "本次資料有部分略過，詳見上方件數。", _SRC_A60_UI),
    PendingWording("a60_state_complete_no_rows", "本次已讀取的資料沒有可顯示的持倉列。", _SRC_A60_UI),
    PendingWording("a50_col_policy_tier", "級別", _SRC_TIER),
    PendingWording("tier_core", "🛡️ 核心", _SRC_TIER),
    PendingWording("tier_satellite", "⚡ 衛星", _SRC_TIER),
    PendingWording("tier_undefined", "⬜ 未定", _SRC_TIER),
    PendingWording("a50_tier_note", "級別依帳本設定；未設定顯示未定", _SRC_TIER),
    PendingWording("j_title", "完整判斷依據", _SRC_TIER),
    PendingWording("j_alloc_title", "配置依據", _SRC_TIER),
    PendingWording("j_holdings_title", "持股分析", _SRC_TIER),
    PendingWording("j_col_category", "類別", _SRC_TIER),
    PendingWording("j_col_current", "目前比重", _SRC_TIER),
    PendingWording("j_col_target", "目標比重", _SRC_TIER),
    PendingWording("j_col_diff", "差額（pp）", _SRC_TIER),
    PendingWording("j_col_band", "容許帶", _SRC_TIER),
    PendingWording("j_ret_label", "原幣價格報酬、不含配息", _SRC_TIER),
    PendingWording("j_dd_label", "原幣價格回撤、不含配息", _SRC_TIER),
    PendingWording("j_basis_off", "計算口徑未核准，暫不提供數值", _SRC_TIER),
    PendingWording("j_fund_class", "基金類別", _SRC_TIER),
    PendingWording("j_fund_class_sys", "系統推算類型", _SRC_TIER),
    PendingWording("j_fund_class_raw", "原始 MoneyDJ 類別", _SRC_TIER),
    PendingWording("j_source_none", "目前沒有可顯示的來源", _SRC_TIER + "；G1 Q8 中性字樣"),
)


def _index(items: Tuple[PendingWording, ...]) -> Mapping[str, PendingWording]:
    table = {w.key: w for w in items}
    if len(table) != len(items):
        raise ValueError("ASSETS_PREVIEW_WORDING 有重複鍵")
    for w in items:
        if w.status != STATUS_PENDING:
            raise ValueError(f"{w.key}: 暫行字樣的 status 只能是 pending")
    return MappingProxyType(table)


ASSETS_PREVIEW_WORDING: Mapping[str, PendingWording] = _index(_LIST)


def preview_wording(key: str) -> PendingWording:
    """查暫行字樣；未知鍵 KeyError（不猜）。"""
    return ASSETS_PREVIEW_WORDING[key]

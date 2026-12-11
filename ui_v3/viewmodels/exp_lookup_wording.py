# -*- coding: utf-8 -*-
"""單檔基金查詢呈現元件｜字樣（既有隔離預覽字樣的複本；Gate-M M-copy 第一段；全部暫行，待客戶／設計者定字）。

授權：`DEC-2026-11-18-04`（要點轉述，來源待核，NOT VERIFIED）。本檔的**新字樣一律是 `PendingWording`**（status 恆為 pending），
出處一律標 `SOURCE`；畫面上以 `data-pending-wording` 與虛線底線標記。

- 已核准字樣**不複寫**：狀態列符號與字樣（`⛔ 取數失敗`、`⬜ 無法判定`）一律經 `shared.ui_semantics.rules` 的 API 取得（`status()`），
  本檔沒有任何一個字串等於規則表已核准字樣（守衛逐條比對）。
- 缺值字樣**刻意不用符號**：`◇ 資料未備`（規則表 `missing`）只限正式模式，`⬜ 資料未備` 是 fund_search 預覽的 PendingWording（R2 待裁示）；
  本元件的缺值字樣是不帶符號的 `field_missing`，**不替客戶決定 ◇／⬜**（`DEC-2026-11-18-01` R2、`DEC-2026-11-18-04` (E5) 仍待裁）。
- 沒有任何字樣表達「基金不存在／查無」：取數失敗、頁面無法確認、入口攔截都不是對基金存在與否的結論，各有獨立文案。
"""
from __future__ import annotations

from html import escape
from types import MappingProxyType
from typing import Mapping

from shared.ui_semantics import rules
from ui_v3.viewmodels.preview_wording import PendingWording

PAGE_H1 = rules.approved("exp_page_title").text   # 🎯 標的（GPT 12/11 07:41Z 核准；與他頁同級 h1）
#: 清單分隔符：取規則表已核准的「頓號」（GPT 2026-12-11 核准 missing_names_sep；單一來源，頁檔不重複字面）
LIST_SEP = rules.approved("missing_names_sep").text

SOURCE = "DEC-2026-11-18-04（轉述，待核）"


def _w(key: str, text: str) -> PendingWording:
    return PendingWording(key, text, SOURCE)


_LIST = (
    # 表單
    _w("page_title", "找一檔基金"),
    _w("input_label", "MoneyDJ 基金代碼或 ISIN"),
    _w("isin_note", "ISIN：尚未啟用（目前沒有已核准的 ISIN 對照來源）"),
    _w("submit_label", "查詢"),
    # 結果卡共用
    _w("not_queried", "尚未查詢"),
    _w("single_note", "單檔查詢結果（唯讀；不會加入選股池或任何清單）"),
    _w("not_identity", "這不是對基金身份的判斷"),
    # 五欄標籤（依客戶列出的順序）
    _w("row_input_code", "輸入代碼"),
    _w("row_name", "基金名稱"),
    _w("row_dividend_mode", "配息方式"),
    _w("row_inception", "成立日期"),
    _w("row_mgmt_fee", "經理費率"),
    # 欄位值
    _w("div_mode_distributing", "配息型"),
    _w("div_mode_accumulating", "累積型"),
    _w("field_missing", "此欄尚無可顯示的值"),
    _w("field_conflict", "此欄的來源值不一致，未選用任何一個"),
    # RESULT
    _w("state_result", "查詢結果（模擬資料）"),
    # SOURCE_FAILED（⛔ 取數失敗 取規則表；下列是補充說明）
    _w("failed_impact", "無法顯示這檔基金的欄位"),
    _w("failed_source_failed", "來源回報取數失敗"),
    _w("failed_source_cooling", "來源剛失敗，暫時冷卻中，請稍後再查"),
    _w("failed_loader_io_error", "取數連線失敗"),
    # PAGE_UNMATCHED（⬜ 無法判定 取規則表；下列是補充說明）
    # 非 FAKE 安全分支（資料來源尚未接線；總管 #7302126041）：沒有查詢任何來源，不是取數失敗、不是查無基金；暫行字樣、待客戶定字
    # NOTE-LEAK-1364 N5：句首詞「資料來源尚未接線」改為 G5 核准句子串「尚未載入合法真資料」（#1296 comment 7409842452；總管2 讀回核可 7431413609）
    _w("page_unwired_banner", "尚未載入合法真資料：目前只檢查輸入格式，不查詢任何來源、不顯示任何基金資料"),
    _w("not_wired_impact", "尚未載入合法真資料：這次沒有查詢任何來源，不顯示任何基金欄位"),
    _w("not_wired_not_conclusion", "這不是取數失敗，也不是對基金身分或存在與否的結論"),
    _w("unmatched_impact", "頁面無法確認是這一檔，不顯示任何欄位"),
    _w("unmatched_unrecognized_page", "頁面格式無法辨識"),
    _w("unmatched_no_page", "找不到對應頁面"),
    _w("unmatched_source_not_listed", "來源沒有列出這一檔"),
    _w("unmatched_name_unconfirmed", "頁面上的基金名稱無法確認"),
    # BLOCKED（入口攔截；未發出任何查詢）
    _w("blocked_impact", "輸入未通過檢查，未發出查詢"),
    _w("blocked_blank", "請先輸入基金代碼"),
    _w("blocked_control_or_non_ascii", "輸入含不可顯示或非英數的字元"),
    _w("blocked_url_shape", "請輸入基金代碼，不要貼網址"),
    _w("blocked_isin_shape", "ISIN 目前未啟用"),
    _w("blocked_isin_detail", "未用 ISIN 取數、未猜測任何代碼"),
    _w("blocked_code_format", "代碼格式不符"),
    _w("blocked_key_rejected", "這個代碼無法用於查詢"),
    # ── NAV／輔助判定 sibling（A-EXP-NAV-SIBLING-FAKE-1；全部暫行字樣，待客戶／設計者定字）──
    _w("nav_section", "淨值（原幣）"),
    _w("nav_row_value", "最新淨值"),
    _w("nav_row_date", "觀測日"),
    _w("nav_row_source", "來源"),
    _w("nav_row_cache", "快取更新時間"),
    _w("nav_row_supplier", "原始供應者擷取時間"),
    _w("nav_supplier_unknown", "未知"),
    _w("nav_row_ccy_declared", "自報幣別（不視為淨值幣別）"),
    _w("nav_row_ccy_at", "幣別自報時間"),
    _w("nav_time_differ", "資料時間不同：依欄位分別標示"),
    _w("nav_row_dividend", "配息資料"),
    _w("nav_div_missing", "未取得"),
    _w("nav_div_present", "有配息"),
    _w("nav_div_none", "無配息（事實）"),
    _w("nav_withheld_conflict", "淨值已扣下：資料互相矛盾"),
    _w("nav_withheld_not_admitted", "淨值已扣下：來源准入未通過"),
    _w("nav_missing", "淨值：尚無可顯示的值"),
    _w("nav_diag", "診斷"),
    _w("nav_diag_dates", "NAV 最早日 {a}／宣告成立日 {b}"),
    _w("nav_diag_t0", "NAV 日期與宣告成立日不一致"),
    _w("nav_row_reasons", "未通過准入"),
    _w("nr_input_conflict", "資料互相矛盾"),
    _w("nr_identity_unverified", "基金身分尚未核證"),
    _w("nr_class_unverified", "基金級別尚未核證"),
    _w("nr_rights_unverified", "權利未核證"),
    _w("nr_source_untraceable", "來源無法追溯"),
    _w("nr_ccy_source_unclear", "幣別來源不明"),
    _w("judge_section", "輔助判定（非建議）"),
    _w("judge_row_333", "3-3-3"),
    _w("judge_row_eating", "吃本金"),
    _w("judge_pass_333", "通過 3-3-3"),
    _w("judge_fail_333", "未達 3-3-3"),
    _w("judge_pass_eating", "含息報酬不低於配息率（未吃本金）"),
    _w("judge_fail_eating", "含息報酬低於配息率（吃本金）"),
    _w("judge_eating_na", "吃本金：不適用"),
    _w("mr_input_conflict", "無法判定原因：資料互相矛盾"),
    _w("mr_identity_unverified", "無法判定原因：基金身分尚未核證"),
    _w("mr_rights_unverified", "無法判定原因：衍生計算權利未核證"),
    _w("mr_nav_not_admitted", "無法判定原因：淨值未通過准入"),
    _w("mr_dividend_not_obtained", "無法判定原因：配息資料未取得"),
    _w("mr_history_short", "無法判定原因：3 年年化未取得（序列不足）"),
    _w("mr_inception_missing", "無法判定原因：缺成立日"),
    _w("mr_return_1y_missing", "無法判定原因：缺 1 年含息報酬"),
    _w("mr_proxy_input", "無法判定原因：成立年數為推估值"),
    _w("mr_stale", "無法判定原因：資料偏舊"),
    _w("mr_required_input_missing", "無法判定原因：必要輸入缺失"),
    _w("fold_why", "為什麼／來源／限制"),
    _w("fold_missing", "尚未取得"),
    _w("fold_none", "無"),
    _w("limit_withheld", "淨值未顯示：資料互相矛盾或來源未通過准入；本頁不判斷誰對，也不修正任何一邊。"),
    _w("limit_verified", "淨值已通過身分、來源、權利、用途四項准入。判定只在輸入完整且已准入時才計算；公式本身未改。"),
    _w("limit_ai", "AI 使用權：未核證（不得供 AI 讀取）"),
    _w("miss_nav", "淨值可信度"),
    _w("miss_dividend", "配息序列"),
    _w("miss_return_3y", "3 年配息還原年化"),
    _w("miss_rights", "權利核證"),
    _w("miss_class", "級別核證"),
    _w("slot_title", "OneBrain 解釋：未啟用"),
    _w("slot_body", "此位置之後只會顯示有來源、有反面證據的短結論；目前不產生任何 AI 結論。"),
)

# ── 「依條件篩選」正式 UI 骨架字樣（F3；總管 #7368540127 轉錄之客戶 2026-12-03 裁示）──
# 全部暫行字樣（PendingWording）；只有 `browse_not_loaded` 的字句是客戶核定原文（出處照實標）。
_BROWSE_SOURCE = "客戶 2026-12-03 F3 UI 骨架裁示（#1296 總管 #7368540127 存檔）；其餘字句為執行組暫擬，待客戶定字"


def _b(key: str, text: str) -> PendingWording:
    return PendingWording(key, text, _BROWSE_SOURCE)


_BROWSE_LIST = (
    _b("browse_title", "依條件篩選"),
    _b("browse_not_loaded", "尚未載入真資料（missing ≠ 0）"),    # 客戶核定原文（逐字）
    _b("browse_not_loaded_note", "目前沒有任何基金資料可供篩選：本區不顯示任何基金、淨值或 N／M 數字，也不代表「沒有符合的基金」。"),
    _b("browse_loaded_empty", "資料來源已載入，但其中沒有任何基金（資料集本身為空）"),
    _b("browse_load_failed", "資料載入失敗：這次沒有取得資料，不是資料集為空"),
    _b("browse_refused", "資料被拒收：未通過資料檢查，不顯示任何基金"),
    _b("browse_undetermined", "無法判定資料是否可用：不顯示任何基金"),
    _b("browse_scope_note", "本次瀏覽中，換頁返回會保留篩選條件；重新整理會回到預設。不存檔、不跨裝置。"),
    _b("browse_not_loaded_no_filter", "未載入真資料前，不會執行任何篩選或排序。"),   # A3 尾綴：自 browse_scope_note 移出，只在未載入狀態區顯示（GPT c7500130763 ② 候選 A；暫行字樣、走 Copy Gate）
    # 條件（EXP-1 本次瀏覽暫時條件）
    _b("cond_title", "本次瀏覽暫時條件"),
    _b("cond_none_hint", "可按「新增條件」開始設定"),
    _b("cond_add", "新增條件"),
    _b("cond_remove", "刪除這一列"),
    _b("cond_reset", "重設條件與排序"),
    _b("cond_field_label", "欄位"),
    _b("cond_op_label", "比較方向"),
    _b("cond_value_label", "數值"),
    _b("cond_field_placeholder", "選擇欄位"),
    _b("cond_op_placeholder", "選擇方向"),
    _b("cond_staged", "已暫存 {n} 個有效條件（尚未套用於任何資料）"),
    _b("cond_row_field_unset", "第 {i} 列：尚未選擇欄位，這一列不生效"),
    _b("cond_row_operator_unset", "第 {i} 列：尚未選擇比較方向，這一列不生效"),
    _b("cond_row_operator_not_allowed", "第 {i} 列：這個欄位不支援所選的比較方向，這一列不生效"),
    _b("cond_row_value_missing", "第 {i} 列：資料未備：數值未填，這一列不生效"),
    _b("cond_row_value_invalid", "第 {i} 列：條件數值不是有效的{kind}，這一列不生效（不自動修正）"),
    _b("kind_number", "數字"),
    _b("kind_date", "日期（YYYY-MM-DD）"),
    _b("op_gt", "大於"),
    _b("op_lt", "小於"),
    _b("op_eq", "等於"),
    # 欄位（EXP-2 規則欄既有欄名）
    _b("fld_fund_name", "基金名稱"),
    _b("fld_ccy", "幣別"),
    _b("fld_nav_date", "最近淨值日"),
    _b("fld_nav_value", "最近淨值"),
    _b("fld_div_yield_12m", "近 12 個月配息佔淨值比"),
    # 欄位與排序（EXP-4 本次瀏覽暫時）
    _b("cols_title", "顯示欄位與排序（本次瀏覽暫時）"),
    _b("cols_label", "顯示欄位"),
    _b("cols_only_name", "目前只顯示基金名稱"),
    _b("cols_placeholder", "未選任何欄位"),
    _b("sort_label", "排序欄位"),
    _b("sort_none", "不排序"),
    _b("sort_dir_label", "排序方向"),
    _b("sort_asc", "由小到大"),
    _b("sort_desc", "由大到小"),
    _b("sort_missing_last", "排序時缺值一律排在最後，不當作 0"),
    _b("sort_reset_note", "排序欄位已取消顯示，排序回到「不排序」"),
    # 結果區
    _b("results_title", "結果清單"),
    _b("results_empty_state", "沒有可顯示的基金列"),
    # 本機合法快取／檔案匯入（介面預留；停用）
    _b("import_title", "本機合法快取／檔案匯入"),
    _b("import_button", "匯入本機檔案（尚未啟用）"),
    _b("import_note", "尚未啟用：需先通過資料權利、來源、欄位、身份、幣別、時效與完整性核准。本頁不會自動掃描本機或 NAS，也不會讀取、上傳或解析任何檔案。"),
)


def _index(items) -> Mapping[str, PendingWording]:
    table = {w.key: w for w in items}
    if len(table) != len(items):
        raise ValueError("FUND_LOOKUP_PENDING 有重複鍵")
    return MappingProxyType(table)


FUND_LOOKUP_PENDING: Mapping[str, PendingWording] = _index(_LIST + _BROWSE_LIST)

#: 本元件使用的規則表狀態列鍵（已核准字樣；符號＋字樣都取規則表，本檔不複寫）。
RULE_STATUS_KEYS = ("undetermined", "fetch_failed")


def text(key: str, **fields: object) -> str:
    """暫行字樣取字（未知鍵 → KeyError，不猜）。"""
    template = FUND_LOOKUP_PENDING[key].text
    return template.format(**fields) if fields else template


def pending(key: str, **fields: object) -> str:
    """畫面用 HTML：暫行字樣加 `data-pending-wording` 與虛線底線。"""
    return f'<span class="uv3-pending" data-pending-wording="{escape(key)}">{escape(text(key, **fields))}</span>'


def status(key: str) -> str:
    """畫面用 HTML：規則表的狀態列字樣（符號＋字樣取自規則表，tone 取自規則表）。"""
    if key not in RULE_STATUS_KEYS:
        raise KeyError(f"{key!r} 不是本元件使用的規則表狀態列鍵")
    entry = rules.entry(key)
    return f'<span class="uv3-st uv3-st-{entry.tone}" data-status-key="{escape(key)}">{escape(entry.wording)}</span>'

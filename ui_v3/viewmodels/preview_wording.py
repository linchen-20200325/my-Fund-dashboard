# -*- coding: utf-8 -*-
"""🌍 Preview 頁的字樣查表：**已核准字樣取規則表、尚未核准的暫時字樣集中在這一個檔**（BL-0536 rendering 批）。

規則：
- 客戶 2026-11-03 已裁示的正式字樣（`DEC-2026-11-03-07`）住 `shared/ui_semantics/rules.py::APPROVED_WORDING`，**單一來源、不在這裡重複**；
  `text()`／`span()` 先查規則表、再查本檔，畫面上已核准字樣**不帶** `data-pending-wording` 與虛線底線。
- 本檔只剩**尚未核准**的暫時字樣（`PREVIEW_PENDING_WORDING`，status 恆為 `pending`）。已核准的鍵不得同時留在本檔
  （守衛 `tests/ui_v3/test_ui_v3_preview_wording_guard.py` 鎖：兩表鍵不重疊；暫時字樣不得與規則表任何已核准字樣相同）。
- 已核准的狀態符號與字樣（◆ ◇ ⬜ ⛔ ◷ 與其句型）一律取規則表 `ENTRIES`，**不在這裡重複**。
- 每一條暫時字樣都帶 `source`（81 線框「擬：」、ui_v2 既有字樣沿用、或執行組暫擬）；畫面上以 `pending_span()` 輸出時帶
  `data-pending-wording="<key>"` 屬性，機器可辨識。客戶定字後搬進規則表並自此刪除對應列。

⚠️ 本檔的字樣為**執行組暫擬／沿用**，可被客戶推翻；「沿用 ui_v2」者的核准狀態**未查證**。
"""
from __future__ import annotations

from dataclasses import dataclass
from html import escape
from types import MappingProxyType
from typing import Mapping

from shared.ui_semantics import rules

STATUS_PENDING = "pending"

_SRC_81 = "81 第 3.1 節「擬：」（PENDING，待客戶定字）"
_SRC_UIV2 = "沿用 ui_v2 既有字樣（核准狀態未查證）"
_SRC_EXEC = "執行組暫擬（Preview 用；可被客戶推翻）"
_SRC_BL0614 = "BL-0614 候選字樣（本人 2026-12-11 核介面方向；字樣 Copy 待核，不是已核准文字）"
_SRC_AI_PAGE = "「AI」頁名取自 DEC-2026-11-03-11 (4) 導覽短標；「不呼叫任何 AI」沿用 ai_demo.unwired_note 既有句尾；NOTE-LEAK-1364（總管2 讀回核可 #1296 comment 7431413609） N3 修頁名誤指（舊句寫「設定頁」）"


@dataclass(frozen=True)
class PendingWording:
    key: str
    text: str
    source: str
    status: str = STATUS_PENDING

    def __post_init__(self) -> None:
        if not self.key or not self.text.strip():
            raise ValueError("key 與 text 不得為空")
        if self.status != STATUS_PENDING:
            raise ValueError("Preview 暫時字樣的 status 只能是 pending（定字後請移進規則表並刪除這一列）")


def _w(key: str, text: str, source: str) -> PendingWording:
    return PendingWording(key, text, source)


_LIST = (
    # 首屏欄位名「市場狀態」「是否需注意」已核准（`field_market_state`／`field_attention`，規則表）；原合併列標籤 `status_row_label`
    # 於客戶 2026-11-03 首屏採 C 後移除（DEC-2026-11-03-09：兩列各自有欄位標籤）。
    _w("evidence_single_note", "只含這一條序列自身的視窗，未與另一條比較", _SRC_EXEC),
    # Primary
    _w("title_compare", "台股 vs S&P 500（歸一化）", _SRC_81 + "；標題字樣 PENDING"),
    _w("view_label", "檢視", _SRC_81),
    _w("period_label", "期間", _SRC_EXEC),
    _w("series_taiex", "台股", _SRC_UIV2),
    _w("series_sp500", "S&P 500", _SRC_UIV2),
    _w("series_vix", "VIX", _SRC_UIV2),
    _w("data_date_no_elapsed", "{label} 資料日 {date}", _SRC_EXEC),
    _w("negative_elapsed_suffix", "取得時間早於觀測日", _SRC_UIV2 + "；字首 `⬜ 不適用` 取規則表（BACKLOG H2 adapter 要求 (1)）"),
    _w("insufficient_effect", "此期間比序列涵蓋範圍長，未縮短冒充", _SRC_EXEC),
    _w("fetch_failed_effect", "此序列未畫出", _SRC_EXEC + "；`⛔ <中文資料類> 取數失敗` 句型取規則表"),
    _w("window_withheld_note", "兩條序列在這個期間內無法在同一基準日比較（{reason}）", _SRC_EXEC),
    _w("reason_missing", "缺資料", _SRC_EXEC),
    _w("reason_fetch_failed", "取數失敗", _SRC_EXEC + "；取數失敗≠缺資料，不併入「缺資料」"),
    _w("reason_not_configured", "尚未設定", _SRC_EXEC),
    _w("reason_no_common", "沒有共同有效觀測日", _SRC_EXEC),
    _w("reason_few_common", "共同有效觀測日不足", _SRC_EXEC),
    _w("reason_few_points", "有效點數不足", _SRC_EXEC),
    # 來源與限制
    _w("source_limits_title", "▸ 來源與限制", _SRC_81),
    _w("limits_taiex", "台股來源為 Yahoo Finance ^TWII（非 TWSE 官方）；只作指數價格，不延伸成交量與市場統計", "`DEC-2026-10-27-43` 既有說明"),
    _w("limits_obs_date", "資料日為觀測日；取得時間為本頁取數時間，不是公布時間", _SRC_EXEC),
    _w("fetched_at_line", "{label} 取得時間 {stamp}（台北時間）", _SRC_EXEC),
    # D3 退修（2026-12-10）：取得時間無法判定（無時區／壞字串）時不得掛「（台北時間）」——對未知時區的值掛台北標示＝誤標。
    _w("fetched_at_line_undetermined", "{label} 取得時間 {stamp}", _SRC_EXEC),
    _w("source_line", "{label} 來源 {source}", _SRC_EXEC),
    # Secondary
    _w("secondary_vix_title", "風險｜VIX", _SRC_UIV2),
    _w("secondary_rates_title", "利率與信用", _SRC_UIV2),
    _w("rates_term_spread", "期限利差", _SRC_UIV2),
    _w("rates_credit_spread", "信用利差", _SRC_UIV2),
    _w("rates_policy_rate", "政策利率", _SRC_UIV2),
    _w("rates_obs_note", "資料日為 FRED 觀測日（不是公布日）；利差單位為百分點（pp），政策利率單位為百分比（%）", _SRC_UIV2),
    _w("secondary_latest", "最新 {value}{unit}", _SRC_EXEC),
    _w("secondary_spark_caption", "近 1Y 走勢", _SRC_EXEC),
    # 依據卡
    _w("evidence_card_1", "MKT-1 風險情緒", _SRC_UIV2),
    _w("evidence_card_2", "MKT-2 景氣位置", _SRC_UIV2),
    _w("evidence_card_3", "MKT-3 資金與匯率", _SRC_UIV2),
    _w("evidence_no_rule_note", "僅列已取得的觀測值，沒有正式規則可判定", _SRC_EXEC),
    # 尚未取得／各項狀態
    _w("missing_group_title", "▸ 尚未取得（{n} 項）", _SRC_81),
    # ── BL-0614 本人 2026-12-11 核方向（#1296 c7581269117）後的**候選字樣**：全部 Copy 待核（不是已核准字樣；本人預覽核可前不得合併）──
    _w("missing_group_title_named", "▸ 尚未取得（{n} 項）：{names}", _SRC_BL0614),
    _w("missing_names_sep", "、", _SRC_BL0614),
    _w("reason_nonpositive_excluded", "原值 ≤ 0 已剔除，不納入歸一化", _SRC_BL0614),
    _w("note_last_obs_shifted", "{label}：最新一筆（{latest}）為非正值已剔除，改用 {used}", _SRC_BL0614),
    _w("flow_title", "決策流", _SRC_BL0614),
    # 來源隔離（O1 實測 main 7b672c84）：預設隔離下主序列為灰 missing（restricted_source_isolated），須與「資料未備」「取數失敗」區分
    _w("reason_source_isolated", "來源已隔離（權利未證，依規停用）", _SRC_BL0614),
    _w("source_isolated_line", "{label} 來源已隔離（權利未證，依規停用），本次未取得資料", _SRC_BL0614),
    _w("status_group_title", "▸ 各項資料狀態", _SRC_81),
    _w("missing_taiex_volume", "台股成交量", _SRC_UIV2),
    _w("missing_market_stats", "市場統計", _SRC_UIV2),
    _w("missing_nasdaq", "NASDAQ", _SRC_UIV2),
    _w("missing_msci_world", "MSCI World", _SRC_UIV2),
    _w("missing_msci_em", "MSCI EM", _SRC_UIV2),
    _w("missing_eps_pe", "EPS×PE 情境", _SRC_UIV2),
    _w("missing_implied_earnings", "implied trailing 盈餘", _SRC_UIV2),
    # 版面連接字樣（原硬寫在頁面程式內）
    _w("colon", "：", _SRC_EXEC),
    _w("separator", " ｜ ", _SRC_EXEC),
    _w("label_colon", "{label}：", _SRC_EXEC),
    _w("evidence_period_change", "近{period} {change}", _SRC_EXEC),
    _w("chart_aria", "{title}（{period}）", _SRC_EXEC),
    _w("status_ok_row", "{label}：取得 ｜ 來源 {source} ｜ 資料日 {date}", _SRC_EXEC),
    # 全站 Navigation Shell 的字樣已於客戶 2026-11-03 裁示（`DEC-2026-11-03-11`）全數核准，住 `rules.APPROVED_WORDING`（`shell_*` 鍵）；
    # 這裡不再留任何 Shell 字樣（不建立第二套字樣表）。
    # ⚙️ 設定→資料健康度（BL-0540 Phase 1A；客戶 2026-11-21 裁示 #7056447977）。全部是執行組暫擬，待客戶定字；狀態字樣取規則表。
    _w("health_title", "資料健康度", _SRC_EXEC),
    _w("health_scope", "涵蓋範圍：市場與利率（本次 {n} 條主要資料序列；未包含期限利差、信用利差、政策利率及其他未備資料）。不是全站資料健康度。", _SRC_EXEC),
    # D4（2026-12-10，P1 增量；字樣待 GPT 最終驗收、可原位改字）：側欄「n／m 項已取得」同列之後的範圍說明（原位接字，不新增 row）。{total} 與計數同源，不寫死。
    _w("side_status_scope", "（{total} 條主要資料序列；未包含期限利差、信用利差、政策利率及其他未備資料）", _SRC_EXEC),
    _w("health_scope_note", "「取得」不代表資料可用或齊全；其餘類別本頁尚未評估。", _SRC_EXEC),
    _w("health_tally", "取得 {ok} ｜ 缺資料 {gone} ｜ 取數失敗 {fail} ｜ 尚未設定 {unset} ｜ 無法判定 {undet}", _SRC_EXEC),
    _w("health_state_ok", "取得", _SRC_EXEC),
    _w("health_field_source", "來源", _SRC_EXEC),
    _w("health_field_as_of", "資料日", _SRC_EXEC),
    _w("health_field_fetched", "取得時間（台北時間）", _SRC_EXEC),
    _w("health_no_snapshot", "尚未評估：這次開啟還沒有市場與利率的資料可看。請先到市場頁；本頁不會自行取數。", _SRC_EXEC),
    # ⚙️ 外觀（D3 暗色切片；客戶 2026-12-07 核准 #1296 c7477770308 D4：資料健康度下方獨立區塊、原生單選、明亮預設／暗色）。**新文案屬執行組暫擬，待客戶定字**；
    # 限制句只寫已經過實測的事實（見 tests/ui_v3/test_ui_v3_appearance_*）：同網址重新整理或書籤會保留；不是永久記住、不跨裝置；沒有參數的新分頁預設明亮。
    _w("appearance_title", "外觀", _SRC_EXEC),
    _w("appearance_label", "顯示模式", _SRC_EXEC),
    _w("appearance_light", "☀️ 明亮（預設）", _SRC_EXEC),
    _w("appearance_dark", "🌙 暗色", _SRC_EXEC),
    _w("appearance_now_light", "目前為「明亮」。", _SRC_EXEC),
    _w("appearance_now_dark", "目前為「暗色」。", _SRC_EXEC),
    _w("appearance_note", "只改變外觀，不改任何資料。含有效主題設定的網址可在重新整理或加入書籤後保留外觀；不會永久記住，也不會同步到其他裝置。未帶主題設定的新分頁預設為明亮，換頁後立即重新整理也可能回到明亮。", _SRC_EXEC),
    # 第一層「各類別覆蓋」（F5；總管 #7309215507；線框 §5-B 類別名與類別層狀態詞皆待客戶定字，以下全為執行組暫擬 PENDING，不是正式字樣）
    _w("health_cat_title", "各類別覆蓋", _SRC_EXEC),
    _w("health_cat_market", "市場類", _SRC_EXEC),
    _w("health_cat_rates", "利率類", _SRC_EXEC),
    _w("health_cat_fund", "基金類", _SRC_EXEC),
    _w("health_cat_nav", "淨值類", _SRC_EXEC),
    _w("health_cat_holdings", "持倉類", _SRC_EXEC),
    _w("health_cat_dividend", "配息類", _SRC_EXEC),
    _w("health_cat_fx", "匯率類", _SRC_EXEC),
    _w("health_cat_macro_cycle", "景氣循環類", _SRC_EXEC),
    _w("health_cat_tally", "共 {n} 項：取得 {ok} ｜ 缺資料 {gone} ｜ 取數失敗 {fail} ｜ 尚未設定 {unset} ｜ 無法判定 {undet}", _SRC_EXEC),
    _w("health_cat_note", "「取得」只表示這次拿到了資料，不代表可用、齊全或最新；沒有列出數字的類別是本頁沒有可計數的資料，不是 0 項。", _SRC_EXEC),
    _w("health_cov_not_evaluated", "本頁尚未評估", _SRC_EXEC),
    _w("health_cov_not_wired", "資料來源尚待建立", _SRC_EXEC),
    _w("health_cov_pending_ruling", "判定規則待客戶裁示", _SRC_EXEC),
    # 設定頁四軸（①取得完整度、③新鮮度＋②④占位；承 F5 文字線框版位，客戶 2026-12-09 核准版位）：卡標題、計數句式、卡尾句全為執行組暫擬，正式用字走原核准流程
    _w("axis_completeness_title", "取得完整度", _SRC_EXEC),
    _w("axis_freshness_title", "新鮮度", _SRC_EXEC),
    _w("axis_correctness_title", "正確性", _SRC_EXEC),
    _w("axis_onebrain_title", "OneBrain 分析完整度", _SRC_EXEC),
    _w("axis_obtained", "已取得 {a}／應有 {n} 項", _SRC_EXEC),
    _w("axis_breakdown", "缺資料 {m} ｜ 取數失敗 {f} ｜ 尚未設定 {u} ｜ 無法判定 {d}", _SRC_EXEC),
    _w("axis_gaps", "其中 {g} 項證據欄位有缺口", _SRC_EXEC),
    _w("axis_no_list", "尚無應有項清單", _SRC_EXEC),
    _w("axis_none_judgeable", "沒有可判定新鮮度的項目", _SRC_EXEC),
    _w("axis_delay", "延遲 {d} 日（取得日減資料日，不是距今）", _SRC_EXEC),
    _w("axis_delay_missing", "延遲算不出來", _SRC_EXEC),
    _w("axis_no_as_of", "{k} 項沒有資料日，不判新鮮度", _SRC_EXEC),
    _w("axis_footer_completeness", "取得完整度高不代表可用，也不代表已授權。", _SRC_EXEC),
    _w("axis_footer_freshness", "延遲不是距今；新鮮度資訊不代表可用，也不代表已授權。", _SRC_EXEC),
    _w("axis_placeholder_correctness", "檢查清單與母集尚未核定", _SRC_EXEC),
    _w("axis_placeholder_onebrain", "分析母集與資料產生端尚未核定", _SRC_EXEC),
    # 💼 離線示範頁（A-AST-MOUNT-FAKE-1；客戶 2026-11-25 方案甲）：四句為客戶已核准字樣（逐字），OneBrain 槽字樣為執行組暫擬
    # 🌍／💼 共用的 OneBrain 解釋槽（MK-1）：恆「未啟用」，不是 AI 結論
    _w("onebrain_slot_title", "OneBrain 解釋：未啟用", _SRC_EXEC),
    _w("onebrain_slot_body", "此位置之後只會顯示有來源、有反面證據的短結論；目前不產生任何 AI 結論，本頁其他功能不受影響。", _SRC_EXEC),
    # 🤖 離線示範頁（CURRENT_PLAN r78；字樣全為執行組暫擬，待客戶定字；`⬜` 等狀態符號字首取規則表，不寫進暫時字樣）
    _w("ai_topic_risk_defense", "風險防禦", _SRC_EXEC),
    _w("ai_topic_cashflow", "現金流", _SRC_EXEC),
    _w("ai_topic_trend_watch", "趨勢觀察", _SRC_EXEC),
    _w("ai_chip_partial", "◐ 部分證據", _SRC_EXEC),
    _w("ai_chip_insufficient", "證據不足", _SRC_EXEC),
    _w("ai_open_topic", "查看「{topic}」的證據與缺口", _SRC_EXEC),
    _w("ai_back", "← 返回總結", _SRC_EXEC),
    _w("ai_sec_evidence", "支持證據", _SRC_EXEC),
    _w("ai_sec_counter", "反證", _SRC_EXEC),
    _w("ai_sec_gaps", "缺口（含被拒收卡的固定缺口碼）", _SRC_EXEC),
    _w("ai_sec_boundary", "可信邊界", _SRC_EXEC),
    _w("ai_no_support", "無可顯示的支持證據", _SRC_EXEC),
    _w("ai_no_gaps", "（無已知缺口）", _SRC_EXEC),
    _w("ai_boundary_line", "卡片 {cards}｜來源 {sources}｜視窗 {window}｜非預測", _SRC_EXEC),
    _w("ai_refused_title", "拒收（僅原因碼）", _SRC_EXEC),
    _w("ai_refused_note", "內容不讀取、不顯示", _SRC_EXEC),
    _w("ai_global_gaps_title", "全站缺口（含無固定主題的拒收缺口）", _SRC_EXEC),
    _w("ai_no_ai_note", "AI 頁目前不呼叫任何 AI，也不產生任何 AI 文字。", _SRC_AI_PAGE),
    _w("ai_status_disabled", "AI 未啟用：證據、反證與缺口照常顯示", _SRC_EXEC),
    _w("ai_status_error", "AI 啟用但失敗（測試替身）：不顯示任何解釋文字，證據與規則結果不變", _SRC_EXEC),
    _w("ai_status_no_evidence", "無證據：不產生解釋", _SRC_EXEC),
    _w("ai_status_failed", "AI 啟用但失敗：不顯示任何解釋文字，證據與規則結果不變", _SRC_EXEC),
    _w("ai_status_text_rejected", "AI 文字未通過檢查：不顯示任何解釋文字，證據與規則結果不變", _SRC_EXEC),
    _w("ai_status_ok", "AI 已回應：本示範頁不顯示 AI 文字，證據與規則結果不變", _SRC_EXEC),
    _w("ai_status_unknown", "AI 狀態無法判定：不顯示任何解釋文字，證據與規則結果不變", _SRC_EXEC),
)

def _index(items) -> Mapping[str, PendingWording]:
    table = {w.key: w for w in items}
    if len(table) != len(items):  # 重複鍵＝寫錯
        raise ValueError("PREVIEW_PENDING_WORDING 有重複鍵")
    return MappingProxyType(table)


PREVIEW_PENDING_WORDING: Mapping[str, PendingWording] = _index(_LIST)


def text(key: str, **fields: object) -> str:
    """取字樣（先規則表的正式字樣、再暫時字樣）並代入欄位；未知鍵 → KeyError（不猜）。"""
    if key in rules.APPROVED_WORDING:
        template = rules.APPROVED_WORDING[key].text
    else:
        template = PREVIEW_PENDING_WORDING[key].text
    return template.format(**fields) if fields else template


def is_approved(key: str) -> bool:
    return key in rules.APPROVED_WORDING


def pending_span(key: str, **fields: object) -> str:
    """畫面用 HTML：暫時字樣加 `data-pending-wording` 屬性與虛線底線（機器與人眼都可辨識）。已核准的鍵不得走這裡。"""
    if key in rules.APPROVED_WORDING:
        raise KeyError(f"{key!r} 已是正式字樣，請用 span()（不得再標 pending）")
    return f'<span class="uv3-pending" data-pending-wording="{escape(key)}">{escape(text(key, **fields))}</span>'


def span(key: str, **fields: object) -> str:
    """畫面用 HTML：正式字樣＝純文字（不加虛線、不標 pending）；暫時字樣＝`pending_span`。呼叫端不需知道它核准了沒有。"""
    if key in rules.APPROVED_WORDING:
        return escape(text(key, **fields))
    return pending_span(key, **fields)


def span_html(key: str, **html_fields: str) -> str:
    """同 `span`，但欄位值是**已跳脫的 HTML 片段**（例如巢狀的暫時字樣）；模板本身仍會跳脫。"""
    if key in rules.APPROVED_WORDING:
        template = rules.APPROVED_WORDING[key].text
    else:
        template = PREVIEW_PENDING_WORDING[key].text
    return escape(template).format(**html_fields)

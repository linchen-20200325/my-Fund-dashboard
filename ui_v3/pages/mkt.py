# -*- coding: utf-8 -*-
"""🌍 市場與趨勢頁（Preview；BL-0536 rendering 批；線框 `docs/v2/81`）。頁只吃 `MarketPageModel`，不取數、不計算領域值。

- `streamlit` 只在函式內 import（import `ui_v3` 時不得載入 Streamlit；守衛 `test_ui_v3_preview_not_formal_guard`）。
- 已核准字樣一律取規則表 `shared/ui_semantics/rules.py`；尚未核准的字樣一律取 `viewmodels/preview_wording.py` 並以
  `pending_span()` 輸出（`data-pending-wording` 屬性＋虛線底線，機器與人眼都可辨識）。這裡**不發明任何字樣**。
- 顏色不是唯一訊息：每個狀態 chip 都是「符號＋文字」；`tone` 只決定 chip 的字／底／邊色。色與尺寸一律取 `design/tokens.py` 的核准值
  （G3 批：候選 B 色票＋候選 A 尺寸；經 `design/theme.py`），本檔不另寫色碼。
- 容器（G6 批，只改容器與對齊、不改順序與內容）：首屏摘要＝`card.summary`（`st.container(key="uv3-card-summary")`）、Primary 圖＝`card.chart`
  （`uv3-card-chart`，原生單選控制項在卡內）、Secondary 兩卡各一個具名容器（`uv3-card-sec-vix`／`uv3-card-sec-rates`，利率卡的子序列單選移進卡內，
  兩卡頂對齊、不強制等高）；依據卡仍是 HTML 卡。原先卡與卡之間的 `st.divider()` 由卡片間距取代（見 build evidence）。
- 沒有任何方向詞、好壞詞、方向色、目標價線、threshold／band；首屏只放事實與規則表 chip：市場狀態、是否需注意各一枚 `⬜ 無法判定`＋資料新鮮度一枚 `⬜ 門檻待裁示`（首屏採 C；基準日改為圖表附近的純文字揭露行）。
"""
from __future__ import annotations

from contextvars import ContextVar
from html import escape
from typing import Optional

from shared.ui_semantics import rules
from ui_v3.design import theme, tokens
from ui_v3.pages import chart_svg, onebrain_slot
from ui_v3.shell import filter_keep as fk
from ui_v3.shell import nav
from ui_v3.shell.registry import IA_PAGES
from ui_v3.viewmodels import preview_wording as W
from ui_v3.viewmodels.common import STATUS_FAILED, STATUS_MISSING, STATUS_OK, STATUS_UNDETERMINED
from ui_v3.viewmodels.components import ChartCard
from ui_v3.viewmodels.market_page import (
    DEFAULT_PRIMARY_VIEW,
    DEFAULT_RATES_KEY,
    PRIMARY_VIEWS,
    RATES_KEYS,
    VIEW_COMPARE,
    DomainStatus,
    EvidenceFact,
    MarketPageModel,
    SecondaryCard,
    SeriesNote,
)

PAGE_TITLE = next(p.title for p in IA_PAGES if p.slug == "mkt")
DEFAULT_PERIOD = "1Y"
PERIODS = ("3M", "6M", "1Y", "3Y")
KEY_PERIOD, KEY_VIEW, KEY_RATES = "uv3_mkt_period", "uv3_mkt_view", "uv3_mkt_rates"
# 卡片容器的 key（Streamlit 會給外層 `st-key-<key>` class；CSS 與瀏覽器守衛以它辨識）。
KEY_CARD_SUMMARY, KEY_CARD_CHART = "uv3-card-summary", "uv3-card-chart"
KEY_CARD_SEC_VIX, KEY_CARD_SEC_RATES = "uv3-card-sec-vix", "uv3-card-sec-rates"
# 換頁返回保留（D-F3 / DEC-2026-12-07-09）：影子鍵只在同一 session、不入網址／log／儲存；值先驗證（不在選項內＝丟棄回預設）。
KEEP_SPECS = {KEY_VIEW: fk.KeepSpec(KEY_VIEW, fk.one_of(PRIMARY_VIEWS)), KEY_PERIOD: fk.KeepSpec(KEY_PERIOD, fk.one_of(PERIODS)),
              KEY_RATES: fk.KeepSpec(KEY_RATES, fk.one_of(RATES_KEYS))}
_VIEW_LABEL_KEY = {"compare": "view_compare", "vix": "view_vix", "us10y": "view_us10y", "us2y": "view_us2y"}


def _css() -> str:
    """頁面 CSS：色與尺寸全取 token（`design/theme.py`）。

    卡內最後一個 markdown 的 `margin-bottom` 歸零：Streamlit 的 markdown 容器帶 `margin-bottom:-1rem`，卡內最後一個 markdown 會因此
    把內容拉出下內距（實測：文字壓到下邊線）；只在卡內最後一個元素歸零，其餘元素間距不動。

    390px 首屏（G5 守衛的後續處置）：≤768 時主圖在卡內左右滿版（圖本身的左右各伸入卡片內距 `pad_x`，文字與控制項仍保留內距、不貼邊），
    寬度回到卡外寬（390 約 358；比例不變、最大寬 720）；`card.chart` 內標題的上內距歸零（卡片自己的 10px 內距已是上緣留白），
    讓首屏露出量不低於改前。

    狀態列折行（視覺批 2，390 折行復測）：`.uv3-status-row` ＝ CJK 不在字中折行（`keep-all`；沒有可折處時 `anywhere` 兜底，不橫向溢出）、兩行時平均分配
    （`text-wrap:balance`）；`.uv3-unit` ＝ 來源與資料日各自是不拆開的單位（`inline-block`；比一整行寬才在單位內折）。只改折行，不改字樣、順序、欄位。
    （CSS 字串內不放中文：守衛 `test_mkt_page_has_no_hardcoded_cjk_screen_wording` 會掃。）"""
    gutter, page, section = theme.v("gutter.mobile"), theme.v("type.page"), theme.v("type.section")
    caption, metric, body = theme.v("type.caption"), theme.v("type.metric"), theme.v("type.body")
    text2, border, pad_x = theme.v("color.text.secondary"), theme.v("color.card.border"), theme.card_pad_x()
    return f"""
<style>
.block-container,.stMainBlockContainer{{padding-top:3.4rem !important}}
.block-container{{max-width:1100px;padding-left:{gutter};padding-right:{gutter};padding-top:3.4rem}}
h1{{font-size:{page} !important;padding:.2rem 0 !important}}
.uv3-hd{{display:block;color:inherit;font-weight:600;word-break:break-word}}
.uv3-hd3{{font-size:{section};line-height:1.2;letter-spacing:-.005em;margin:0;padding:0 0 1rem}}
.uv3-hd4{{font-size:{body};line-height:1.2;margin:0 0 4px 0;padding:.5rem 0 1rem}}
.uv3-pending{{border-bottom:1px dashed {border}}}
{theme.tone_css()}
{theme.pill_css()}
.uv3-st{{white-space:normal}}
.uv3-st-red{{font-weight:700}}
.uv3-row{{margin:{theme.v("space.1")} 0;line-height:1.55}}
.uv3-status-row{{word-break:keep-all;overflow-wrap:anywhere;text-wrap:balance}}
.uv3-unit{{display:inline-block;max-width:100%}}
.uv3-label{{font-size:{caption};color:{text2};margin-right:6px}}
.uv3-note{{font-size:{caption};color:{text2};line-height:1.5;margin:.15rem 0}}
{theme.card_css(".uv3-card")}
{theme.card_css('[class*="st-key-uv3-card-"]', margin_bottom="0")}
[class*="st-key-uv3-card-"] > [data-testid="stElementContainer"]:last-child [data-testid="stMarkdownContainer"]{{margin-bottom:0}}
.uv3-metric{{font-size:{metric};margin:2px 0}}
.uv3-chart{{width:100%;max-width:720px;height:auto;display:block}}
@media (min-width:{nav.MOBILE_MAX_PX + 1}px){{
  .uv3-chart{{margin-left:auto;margin-right:auto}}
}}
@media (max-width:{nav.MOBILE_MAX_PX}px){{
  .uv3-chart{{width:calc(100% + 2 * {pad_x});margin-left:-{pad_x}}}
}}
.uv3-spark{{width:100%;height:auto;display:block;margin:4px 0}}
.uv3-spark path{{vector-effect:non-scaling-stroke}}
</style>
"""


# 頁面 CSS（只在 `render()` 注入；模組層只做一次字串組裝）。
CSS = _css()


# ───────────────────────────── 小工具（純字串） ─────────────────────────────

def chip(key: str, label: Optional[str] = None, *, label_html: Optional[str] = None) -> str:
    """規則表一列 → chip HTML（符號＋字樣；`label`／`label_html` 只用在 fetch_failed／not_configured 的組合形式）。"""
    entry = rules.entry(key)
    inner = label_html if label_html is not None else escape(label if label is not None else entry.wording)
    return f'<span class="uv3-chip uv3-tone-{entry.tone}" data-status-key="{escape(key)}">{inner}</span>'


def plain_status(key: str, label: Optional[str] = None, *, label_html: Optional[str] = None) -> str:
    """規則表一列 → **純文字**狀態（符號＋字樣，與 `chip()` 同字、同 `data-status-key`，但**不是 chip 形式元素**）。

    用在首屏預算之外的逐序列狀態摘要（客戶 2026-11-03 裁示第三項；`docs/v2/81` 第 10.2 節）：頁級必要狀態仍是 chip，
    逐序列的重複狀態改成同一行的文字，原因與狀態字樣一字不少。"""
    entry = rules.entry(key)
    inner = label_html if label_html is not None else escape(label if label is not None else entry.wording)
    return f'<span class="uv3-st uv3-st-{entry.tone}" data-status-key="{escape(key)}">{inner}</span>'


def failed_text(label: str) -> str:
    return rules.FETCH_FAILED_SCREEN_FORM.replace("<中文資料類>", label)


def not_configured_html() -> str:
    """第一次完整句：`⛔ 利率資料來源尚未設定`（客戶 2026-11-03 核准字樣，`DEC-2026-11-03-09`）。

    「哪一項」用使用者看得懂的資料類別字樣，**不得**是環境變數名或設定鍵名。本頁只有「利率資料來源」這一項會走到這裡；
    frozen 44 的句型 `NOT_CONFIGURED_FORM` 不改、不在這裡使用。
    """
    return escape(rules.NOT_CONFIGURED_RATES_SOURCE_TEXT)


_REASON_WORDING = {
    "missing": "reason_missing", "insufficient": "insufficient", "no_common_base": "reason_no_common",
    "too_few_common_days": "reason_few_common", "too_few_points": "reason_few_points",
    "no_source": "reason_no_source", "no_observation": "reason_no_observation",
    "restricted_source_isolated": "reason_source_isolated",   # 受限來源隔離：與「資料未備」「取數失敗」區分（O1 實測；字樣已核：GPT 核准 11 鍵，#1296 c7581269117）
    "nonpositive_excluded": "reason_nonpositive_excluded",   # BL-0614 (11)B：原值 ≤ 0 被剔除（候選字樣，Copy 待核）
}


def reason_span(code: Optional[str]) -> str:
    """原因代碼 → 暫時字樣。未知代碼一律走 `reason_unknown`；內部代碼不上畫面。"""
    return W.span(_REASON_WORDING.get(code or "", "reason_unknown"))


# 「尚未設定：<哪一項>」的「哪一項」一頁只交代一次（44 之七其二第 3 條）：render() 期間第一次出現寫完整句，其餘位置只寫狀態族
# `⛔ 尚未設定`。`active` 只在 render() 內為真；render() 以外直接呼叫輔助函式時一律寫完整句（不影響單元測試與其他呼叫端）。
# 狀態放 ContextVar（每個執行緒／context 各自一份；Streamlit 多 session 共用模組，不得用模組層可變全域）。
_NC_STATE: ContextVar[Optional[dict]] = ContextVar("uv3_mkt_not_configured_state", default=None)


def _not_configured_chip(render=chip) -> str:
    state = _NC_STATE.get()
    if state is not None and state["seen"]:
        return render("not_configured")
    if state is not None:
        state["seen"] = True
    return render("not_configured", label_html=not_configured_html())


def status_html(status: str, reason: Optional[str], label_key: str, *, plain: bool = False) -> str:
    """非 ok 的狀態 → HTML。缺資料／取數失敗／尚未設定／無法判定各自獨立，不互相冒充。
    `plain=True` 輸出純文字狀態（字樣與符號相同、不是 chip 形式元素），只給逐序列狀態摘要用。"""
    render = plain_status if plain else chip
    label = W.text(label_key)
    if status == STATUS_MISSING:
        if reason == "restricted_source_isolated":   # 來源已隔離，暫停取數：狀態仍是灰色 missing，另補原因字樣，使用者分得出與真缺料
            return render("missing") + W.span("reason_source_isolated")
        return render("missing")
    if status == STATUS_FAILED:
        if reason == "not_configured":
            return _not_configured_chip(render)
        return render("fetch_failed", failed_text(label))
    if status == STATUS_UNDETERMINED:
        extra = W.span("insufficient") if reason == "insufficient" else reason_span(reason)
        return render("undetermined") + extra
    raise ValueError(f"status_html 只處理非 ok 狀態：{status!r}")


def fmt_change(value: float) -> str:
    return f"{value:+.2f}%"


def fmt_value(value: float, unit: Optional[str], decimals: int = 2) -> str:
    suffix = "" if unit in (None, "", "index") else unit
    return f"{value:,.{decimals}f}{suffix}"


# 依據卡各指標的小數位數（44 第三節 3.1 規則欄：波動度指數 1 位、信用利差 2 位、政策利率 2 位、新臺幣對美元匯率 3 位）。
# 領先／同時指標的位數 44 沒有定（47 Q-13）：不替它挑＝不套用 2 位預設，有值時照原值轉字串、不四捨五入（`_raw_value`）；目前兩鍵皆 Missing。
_FACT_DECIMALS = {"fact_vix": 1, "fact_credit_spread": 2, "fact_policy_rate": 2, "fact_fx": 3}


def _raw_value(value: float, unit: Optional[str]) -> str:
    """位數未裁示的指標：照原值轉字串（不四捨五入、不補位數、不加千分位）。"""
    suffix = "" if unit in (None, "", "index") else unit
    return f"{value}{suffix}"


def elapsed_html(label: str, as_of: Optional[str], elapsed: Optional[int]) -> str:
    """圖下資料日一行：日期與經過天數只在圖卡出現；負值＝不適用（取得時間早於觀測日），不得顯示「-N 日」、不得當成新。"""
    if as_of is None:
        return ""
    if elapsed is None:
        return W.span("data_date_no_elapsed", label=label, date=as_of)
    if elapsed < 0:
        return (W.span("data_date_no_elapsed", label=label, date=as_of) + " "
                + f'<span class="uv3-st" data-status-key="not_applicable">'
                  f'{escape(rules.entry("not_applicable").wording)}{W.span("colon")}</span>' + W.span("negative_elapsed_suffix"))
    return W.span("data_date_line", label=label, date=as_of, days=elapsed)


def _label_of(key: str) -> str:
    return W.text(_label_key_of(key))


def primary_chart_html(model: MarketPageModel) -> Optional[str]:
    """Primary 圖。沒有任何畫線序列 → None（呼叫端改顯示空狀態，不畫空座標軸）。"""
    card: ChartCard = model.primary_card
    lines = []
    for index, series in enumerate(card.series):
        points = tuple((p.date, p.value) for p in series.points)
        if not any(v is not None for _d, v in points):
            continue
        last = [v for _d, v in points if v is not None][-1]
        text = f"{series.label} {last:.1f}" if card.normalized else f"{series.label} {fmt_value(last, model.primary_unit)}"
        # 雙系列色（客戶核准方案 A）：只給「歸一化比較」圖的前兩條；單序列檢視（VIX／美債）維持 currentColor
        color = tokens.value(f"chart.series.{index + 1}") if card.normalized and index < 2 else None
        lines.append(chart_svg.Line(points, dashed=index % 2 == 1, end_label=text, color=color))
    if not lines:
        return None
    return chart_svg.line_chart_svg(lines, aria_label=W.text("chart_aria", title=card.title, period=model.period))


def disclosure_notes(model: MarketPageModel) -> list:
    """歸一化揭露與非比較說明（HTML 片段清單）。只在比較檢視。"""
    card = model.primary_card
    d = card.disclosure
    if d is None:
        return []
    notes = []
    # 基準日不再是 chip（首屏採 C，`DEC-2026-11-03-09`）：圖表附近一行純文字揭露，字樣不變（基準日…＝100；頻率：日｜缺值不補、斷線）。
    line = W.span("disclosure_line", date=d.base_date) if d.base_date is not None else W.span("frequency_line")
    notes.append(f'<div class="uv3-note" data-disclosure="base-frequency">{line}</div>')
    issues = {i.series_key: i.reason_code for i in d.series_issues}
    if d.mode == "pair" and d.base_date is None:   # 兩條都有資料但整張不可畫：真正原因只在比較層狀態
        notes.append(f'<div class="uv3-note">{W.span_html("window_withheld_note", reason=W.span(_reason_phrase(d.status)))}</div>')
    elif d.mode in ("single", "fallback"):
        reason = _reason_phrase(next(iter(issues.values()), None) if d.mode == "single" else d.fallback_reason)
        notes.append(f'<div class="uv3-note">{W.span_html("single_fallback", reason=W.span(reason))}</div>')
    return notes


def _reason_phrase(code: Optional[str]) -> str:
    return {"missing": "reason_missing", "fetch_failed": "reason_fetch_failed", "not_configured": "reason_not_configured",
            "insufficient": "insufficient", "no_common_base": "reason_no_common",
            "too_few_common_days": "reason_few_common", "too_few_points": "reason_few_points",
            "nonpositive_excluded": "reason_nonpositive_excluded",
            "restricted_source_isolated": "reason_source_isolated"}.get(code or "", "reason_unknown")


def note_html(note: SeriesNote) -> str:
    """圖下一條序列：資料日一行，或（沒有資料日時）該序列的狀態。（單條形式；頁面實際用 `primary_notes_html` 把非 ok 狀態收成一行摘要。）"""
    label = _label_of(note.key)
    if note.status == STATUS_OK or note.as_of is not None:
        line = elapsed_html(label, note.as_of, note.elapsed_days)
        if note.status != STATUS_OK:   # 有資料日但沒畫線：資料日照實顯示，另標原因
            line += " " + status_html(note.status, note.reason_code, _label_key_of(note.key))
        return f'<div class="uv3-row">{line}</div>'
    return f'<div class="uv3-row"><span class="uv3-label">{escape(label)}</span>{status_html(note.status, note.reason_code, _label_key_of(note.key))}</div>'


def primary_notes_html(notes) -> list:
    """圖下逐序列資訊（HTML 片段清單）：有資料日的序列各一行資料日（純文字）；**所有非 ok 的逐序列狀態收成一行摘要**
    （`data-summary="series-status"`，純文字、每項＝序列名＋該序列自己的狀態與原因，缺資料／取數失敗／尚未設定各自字樣不合併、
    不寫「正常」）。降級時首屏的 chip 形式元素因此只剩頁級的 5 個名額（客戶 2026-11-03 裁示第三項；`docs/v2/81` 第 10.2 節）；
    各序列來源與取得時間仍在 `▸ 來源與限制`、全量狀態仍在 `▸ 各項資料狀態`。"""
    dates, pending, shifts = [], [], []
    for note in notes:
        label = _label_of(note.key)
        if note.last_obs_shifted is True and note.as_of and note.excluded_nonpositive_dates:   # BL-0614 (11)B：最新有效觀測前移（摘要可見）；沒有有效觀測日就不寫「改用」
            shifts.append(f'<div class="uv3-row" data-note="last-obs-shifted">{W.span("note_last_obs_shifted", label=label, latest=note.excluded_nonpositive_dates[-1], used=note.as_of)}</div>')
        if note.status == STATUS_OK or note.as_of is not None:
            dates.append(f'<div class="uv3-row">{elapsed_html(label, note.as_of, note.elapsed_days)}</div>')
        if note.status != STATUS_OK:
            pending.append(f'<span class="uv3-label">{escape(label)}</span>'
                           f'{status_html(note.status, note.reason_code, _label_key_of(note.key), plain=True)}')
    out = []
    if pending:
        out.append(f'<div class="uv3-row" data-summary="series-status">{W.span("separator").join(pending)}</div>')
    return out + dates + shifts


def _label_key_of(key: str) -> str:
    return {"taiex": "series_taiex", "sp500": "series_sp500", "vix": "series_vix", "us10y": "series_us10y",
            "us2y": "series_us2y"}[key]


# ───────────────────────────── 頁面區塊 ─────────────────────────────

def summary_html(model: MarketPageModel) -> str:
    # 首屏採 C（客戶 2026-11-03，`DEC-2026-11-03-09`）：「市場狀態」「是否需注意」兩列、各自欄位標籤與各自一枚 chip
    # （無正式規則時各自 `⬜ 無法判定`，語意不變、不新增規則）；符號＋文字，不只靠顏色。
    rows = [
        f'<div class="uv3-row" data-field="market_state"><span class="uv3-label">{W.span("field_market_state")}</span>'
        f'{chip("undetermined")}<span>{W.span("hero_sentence")}</span></div>',
        f'<div class="uv3-row" data-field="attention"><span class="uv3-label">{W.span("field_attention")}</span>'
        f'{chip("undetermined")}</div>',
    ]
    items = []
    for change in model.evidence_changes:
        label_key = _label_key_of(change.key)
        label = escape(W.text(label_key))
        if change.status == STATUS_OK:
            items.append(f'<span class="uv3-evidence" data-key="{escape(change.key)}">{W.span(label_key)} '
                         f'{W.span("evidence_period_change", period=model.period, change=fmt_change(change.period_change))}</span>')
        else:
            items.append(f'<span class="uv3-evidence" data-key="{escape(change.key)}">{label} '
                         f'{status_html(change.status, change.reason_code, label_key)}</span>')
    note = ""
    if not model.evidence_comparable and any(c.status == STATUS_OK for c in model.evidence_changes):
        note = f'<div class="uv3-note">{W.span("evidence_single_note")}</div>'
    rows.append(f'<div class="uv3-row"><span class="uv3-label">{W.span("evidence_label")}</span>'
                f'{W.span("separator").join(items)}</div>{note}')
    rows.append(f'<div class="uv3-row"><span class="uv3-label">{W.span("freshness_label")}</span>{chip("threshold_pending")}</div>')
    return "".join(rows)


def _secondary_parts(card: SecondaryCard, title_key: str, sub_label_key: Optional[str] = None) -> tuple:
    """Secondary 卡的 `(標題 h4, 內容)` 兩段 HTML（不含外框；外框由具名容器給）。"""
    title = W.span(title_key)
    sub = f"{W.span('separator')}{W.span(sub_label_key)}" if sub_label_key else ""
    head = f'<div class="uv3-hd uv3-hd4" role="heading" aria-level="4">{title}{sub}</div>'
    label_key = sub_label_key or "series_vix"
    if card.status != STATUS_OK:
        return head, status_html(card.status, card.reason_code, label_key)
    body = f'<div class="uv3-metric">{escape(fmt_value(card.value, card.unit))}</div>'
    body += f'<div class="uv3-note">{elapsed_html(W.text(label_key), card.as_of, card.elapsed_days)}</div>'
    if card.spark:
        body += chart_svg.spark_svg(tuple((p.date, p.value) for p in card.spark), aria_label=f"{W.text(title_key)} {W.text('secondary_spark_caption')}")
        body += f'<div class="uv3-note">{W.span("secondary_spark_caption")}</div>'
    elif card.spark_status == "insufficient":
        body += f'<div class="uv3-note">{W.span("secondary_spark_caption")}{W.span("colon")}{W.span("insufficient")}</div>'
    return head, body


def secondary_html(card: SecondaryCard, title_key: str, sub_label_key: Optional[str] = None) -> str:
    """標題＋內容一段 HTML（沒有卡內控制項的 Secondary 卡用；`data-card` 屬性是機器可辨識的卡識別，頁上每張卡只出現一次）。"""
    head, body = _secondary_parts(card, title_key, sub_label_key)
    return f'<div class="uv3-card-in" data-card="{escape(card.key)}">{head}{body}</div>'


def _fact_value_text(fact: EvidenceFact) -> str:
    if fact.label_key in _FACT_DECIMALS:
        return fmt_value(fact.value, fact.unit, _FACT_DECIMALS[fact.label_key])
    return _raw_value(fact.value, fact.unit)


def fact_html(fact: EvidenceFact) -> str:
    label = W.span(fact.label_key)
    if fact.status == STATUS_OK:
        return (f'<div class="uv3-row">{label} {escape(_fact_value_text(fact))}'
                f' <span class="uv3-note">{escape(fact.as_of)}</span></div>')
    return f'<div class="uv3-row">{label} {status_html(fact.status, fact.reason_code, fact.label_key)}</div>'


def _unit(text: str) -> str:
    """不拆開的單位（`.uv3-unit`；純包裝，不改字、不加元件）。"""
    return f'<span class="uv3-unit">{escape(text)}</span>'


def status_row_html(row: DomainStatus) -> str:
    label = W.text(row.label_key)
    if row.status == STATUS_OK:
        # 來源與資料日包成不拆開的單位（390 折行復測；字樣與順序不變）。字樣仍走暫時字樣模板（span_html 會跳脫模板）；
        # 暫時字樣的標記（虛線底線＋data-pending-wording）與 `W.pending_span` 同形，核准後（is_approved）則不加。
        inner = W.span_html("status_ok_row", label=escape(label), source=_unit(row.source or "—"), date=_unit(row.as_of or "—"))
        if not W.is_approved("status_ok_row"):
            inner = f'<span class="uv3-pending" data-pending-wording="status_ok_row">{inner}</span>'
        return f'<div class="uv3-row uv3-status-row">{inner}</div>'
    return f'<div class="uv3-row uv3-status-row">{W.span("label_colon", label=label)}{status_html(row.status, row.reason_code, row.label_key)}</div>'


# ───────────────────────────── 進入點 ─────────────────────────────

def selected_controls() -> tuple:
    """讀（並在第一次設定預設）目前選的 `(period, view, rates_key)`。controls 的 widget 稍後以同一組 key 畫出。"""
    import streamlit as st

    fk.keep(st.session_state, KEEP_SPECS.values())   # widget 渲染之前、setdefault 之前：先還原影子（widget key 已在 session 就不動）
    st.session_state.setdefault(KEY_PERIOD, DEFAULT_PERIOD)
    st.session_state.setdefault(KEY_VIEW, DEFAULT_PRIMARY_VIEW)
    st.session_state.setdefault(KEY_RATES, DEFAULT_RATES_KEY)
    period, view, rates = st.session_state[KEY_PERIOD], st.session_state[KEY_VIEW], st.session_state[KEY_RATES]
    return (period if period in PERIODS else DEFAULT_PERIOD, view if view in PRIMARY_VIEWS else DEFAULT_PRIMARY_VIEW,
            rates if rates in RATES_KEYS else DEFAULT_RATES_KEY)


def render(model: MarketPageModel) -> None:
    token = _NC_STATE.set({"seen": False})
    try:
        _render(model)
    finally:
        _NC_STATE.reset(token)


def _render(model: MarketPageModel) -> None:
    import streamlit as st

    md = lambda html: st.markdown(html, unsafe_allow_html=True)  # noqa: E731
    md(_css())   # 每次渲染依目前模式（淺／深）重組；模組層 CSS 常數＝淺色基準，只給測試用
    st.title(PAGE_TITLE, anchor=False)   # 不產生標題錨點連結（與 assets／nas_diag 一致；避免多出看不見、名稱為英文的 Tab 停駐點）
    with st.container(key=KEY_CARD_SUMMARY):          # card.summary：首屏狀態卡（只是容器；內容與順序同 81）
        md(summary_html(model))

    card = model.primary_card
    # D3③（客戶核准 c7471411671；契約 docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md 第 3 列）：市場主圖 8 欄；既有 MKT-1～3 依據卡移右 4 欄，只移位。
    # 手機（Streamlit 欄在窄寬自動堆疊）順序＝主欄（圖卡→Secondary）→右欄（依據卡），與舊單欄順序相同。
    main_col, side_col = st.columns([8, 4])
    with main_col:
        with st.container(key=KEY_CARD_CHART):            # card.chart：Primary 圖卡（原生控制項在卡內，widget key 不變）
            md(f'<div class="uv3-hd uv3-hd3" role="heading" aria-level="3">{W.span("title_compare") if model.view == VIEW_COMPARE else escape(card.title)}</div>')
            st.radio(W.text("view_label"), PRIMARY_VIEWS, key=KEY_VIEW, horizontal=True,
                     format_func=lambda v: W.text(_VIEW_LABEL_KEY[v]))
            st.radio(W.text("period_label"), PERIODS, key=KEY_PERIOD, horizontal=True)
            fk.remember(st.session_state, (KEEP_SPECS[KEY_VIEW], KEEP_SPECS[KEY_PERIOD]))   # 兩個 radio 都渲染完才抄影子
            for note in disclosure_notes(model):
                md(note)
            chart = primary_chart_html(model)
            if chart is not None:
                md(chart)
            else:
                md(f'<div class="uv3-row">{W.span("chart_empty")}</div>')
            for html in primary_notes_html(model.primary_notes):
                md(html)
            with st.expander(W.text("source_limits_title")):
                md(source_limits_html(model))

        columns = st.columns(len(model.secondary))
        for column, secondary in zip(columns, model.secondary):
            with column:
                if secondary.key == "vix":
                    with st.container(key=KEY_CARD_SEC_VIX):
                        md(secondary_html(secondary, "secondary_vix_title"))
                else:
                    # 利率卡：標題 → 子序列單選（卡內，兩張 Secondary 卡因此同在一條頂線）→ 內容。
                    # 單選的可見標籤收起（與卡標題「利率與信用」重複）；無障礙名稱仍是原標籤（radiogroup 的 aria-label）。
                    head, body = _secondary_parts(secondary, "secondary_rates_title", _RATES_LABEL[secondary.key])
                    with st.container(key=KEY_CARD_SEC_RATES):
                        md(f'<div class="uv3-card-in" data-card="{escape(secondary.key)}">{head}</div>')
                        st.radio(W.text("secondary_rates_title"), RATES_KEYS, key=KEY_RATES, horizontal=True,
                                 format_func=lambda k: W.text(_RATES_LABEL[k]), label_visibility="collapsed")
                        fk.remember(st.session_state, (KEEP_SPECS[KEY_RATES],))
                        md(f'<div class="uv3-card-in">{body}</div>')
    with side_col:
        md(f'<div class="uv3-note">{W.span("evidence_no_rule_note")}</div>')
        for evidence in model.evidence_cards:           # 右 4 欄：三張依據卡垂直堆疊（只移位；內容、來源、順序不變）
            md(f'<div class="uv3-card" data-card="{escape(evidence.code)}"><div class="uv3-hd uv3-hd4" role="heading" aria-level="4">{W.span(evidence.title_key)}</div>'
               + "".join(fact_html(f) for f in evidence.facts) + "</div>")
    # BL-0614 (3)β：標題直接列出缺項名稱（沿用各項既有 label；沒有缺項時維持原標題，不寫空的「：」）
    missing_title = (W.text("missing_group_title_named", n=len(model.missing), names=W.text("missing_names_sep").join(W.text(m.label_key) for m in model.missing))
                     if model.missing else W.text("missing_group_title", n=0))
    with st.expander(missing_title):
        md("".join(f'<div class="uv3-row">{escape(W.text(m.label_key))} {status_html(m.status, m.reason_code, m.label_key)}</div>'
                   for m in model.missing))
    with st.expander(W.text("status_group_title")):
        md("".join(status_row_html(s) for s in model.statuses))
    # D3④（客戶核准 c7471411671）：既有 OneBrain 靜態槽位於頁底（8:4 兩欄之後的全寬頂層最後區塊）。只移位；仍恆靜態「未啟用」、不接受任何證據投影。
    onebrain_slot.render()   # MK-1：本頁唯一的 OneBrain 解釋槽（恆靜態「未啟用」；不接受任何證據投影）


_RATES_LABEL = {"term_spread_pct": "rates_term_spread", "credit_spread_pct": "rates_credit_spread",
                "policy_rate_pct": "rates_policy_rate"}


def source_limits_html(model: MarketPageModel) -> str:
    """▸ 來源與限制（層 3）：取得時間、來源、限制。失敗原文不在任何一般畫面（44 P0-①）。"""
    parts = []
    for note in model.primary_notes:
        label = _label_of(note.key)
        if note.reason_code == "restricted_source_isolated":   # 隔離中不寫「來源 Yahoo…」（沒取得就沒有來源可說）；誠實寫隔離狀態
            parts.append(f'<div class="uv3-note">{W.span("source_isolated_line", label=label)}</div>')
            continue
        if note.source:
            parts.append(f'<div class="uv3-note">{W.span("source_line", label=label, source=note.source)}</div>')
        if note.fetched_at:
            parts.append(f'<div class="uv3-note">{_fetched_at_line_html(label, note.fetched_at)}</div>')
    for label_key, source in model.source_lines:   # BL-0614 (2)B：Secondary 與 MKT-2／MKT-3 有值事實的來源（MKT-1 依設計不列）
        parts.append(f'<div class="uv3-note">{W.span("source_line", label=W.text(label_key), source=source)}</div>')
    if not any(n.key == "taiex" and n.reason_code == "restricted_source_isolated" for n in model.primary_notes):   # 隔離中不再宣稱「台股來源為 Yahoo…」
        parts.append(f'<div class="uv3-note">{W.span("limits_taiex")}</div>')
    parts.append(f'<div class="uv3-note">{W.span("limits_obs_date")}</div>')
    parts.append(f'<div class="uv3-note">{W.span("rates_obs_note")}</div>')
    return "".join(parts)


def _fetched_at_line_html(label: str, stamp: str) -> str:
    """「{label} 取得時間 {stamp}（台北時間）」一行（無法判定時為「{label} 取得時間 ⬜ 無法判定」，**不掛時區後綴**）。換算走 `chrome.format_taipei`（全站取得時間單一實作，D3 收斂）：
    不帶時區／無法解析 → 規則表「無法判定」字樣（不原樣輸出、不猜、不 raise）。"""
    from ui_v3.pages import chrome

    shown = chrome.format_taipei(stamp, full=True)
    if shown is None:
        entry = rules.entry("undetermined")
        undetermined = f'<span data-status-key="undetermined">{escape(entry.wording)}</span>'
        return W.span_html("fetched_at_line_undetermined", label=escape(label), stamp=undetermined)   # 無「（台北時間）」後綴
    return W.span("fetched_at_line", label=label, stamp=shown)


def forget_all_filters(session) -> tuple:
    """身份切換（帳號／Active Sheet）用：清掉本頁全部保留的影子與 widget 值（G c7481818314 掛載條件）。回傳清掉的 key 名。"""
    keys = tuple(KEEP_SPECS)
    dropped = list(fk.forget(session, keys))
    for k in keys:
        if k in session:
            del session[k]
    return tuple(dropped)

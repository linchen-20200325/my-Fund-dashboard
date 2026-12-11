# -*- coding: utf-8 -*-
"""⚙️ 設定→資料健康度 第一階段 renderer（BL-0540 Phase 1A；客戶 2026-11-21 裁示 #7056447977）。

- **唯讀**：只吃 `SettingsHealthModel`（由市場頁已產生的 `DomainStatus` 快照組出）；不取數、不連線、不讀憑證、不提供任何操作。
  沒有快照 → 如實寫「尚未評估」並給市場入口；不自行觸發讀取、不偽造成功、不補現在時間、不給全站總數。
- **範圍**：頁首明示只涵蓋「市場與利率」，不是全站健康度；與 🌍 市場頁的必要揭露**並存**（市場頁一字不動）。
- 字樣：狀態符號與字樣取規則表（缺資料／取數失敗／尚未設定／無法判定）；其餘為 `preview_wording` 的暫時字樣（標 `data-pending-wording`）。
  本檔不硬寫中文字樣。失敗／未評估／未設定／缺資料各自獨立，不互相冒充。
- 只用 `streamlit`（函式內 import）／`html`／標準庫；HTML 組裝是純函式，可在沒有 Streamlit 的環境單測。
"""
from __future__ import annotations

from html import escape
from typing import Optional

from shared.ui_semantics import rules
from ui_v3.design import theme, tokens
from ui_v3.pages import chrome, mkt
from ui_v3.shell.registry import IA_PAGES
from ui_v3.viewmodels import preview_wording as W
from ui_v3.viewmodels import settings_health as vm
from ui_v3.viewmodels import settings_health_axes as axs
from ui_v3.viewmodels import settings_health_completeness as sc
from ui_v3.viewmodels import settings_health_freshness as sf
from ui_v3.viewmodels.settings_health_center import CenterModel, published_reason, rights_reason
from ui_v3.viewmodels.common import STATUS_FAILED, STATUS_MISSING, STATUS_UNDETERMINED

PAGE_TITLE = next(p.title for p in IA_PAGES if p.slug == "set")
MARKET_TITLE = next(p.title for p in IA_PAGES if p.slug == "mkt")
BACK_KEY = "uv3-health-back"
LOG_ZONE_KEY = "uv3-zone-log"            # 紀錄區骨架（只有標題＋空態；沒有筆數，缺值≠0）
APPEARANCE_KEY = "uv3-appearance"          # 外觀區塊容器（D4）
APPEARANCE_RADIO_KEY = "uv3-appearance-mode"
_MODE_LABEL_KEY = {tokens.MODE_LIGHT: "appearance_light", tokens.MODE_DARK: "appearance_dark"}
_MODE_NOW_KEY = {tokens.MODE_LIGHT: "appearance_now_light", tokens.MODE_DARK: "appearance_now_dark"}

_STATE_TO_STATUS = {vm.STATE_MISSING: STATUS_MISSING, vm.STATE_FAILED: STATUS_FAILED,
                    vm.STATE_NOT_CONFIGURED: STATUS_FAILED, vm.STATE_UNDETERMINED: STATUS_UNDETERMINED}


def css() -> str:
    caption, text2, focus = theme.v("type.caption"), theme.v("color.text.secondary"), theme.v("color.pill.focus")
    link = f'.st-key-{BACK_KEY} a[data-testid="stPageLink-NavLink"]'
    return (f"<style>{theme.card_css('.uv3-health-row')}{theme.card_css('.uv3-health-cats')}{theme.pill_css()}"
            # 返回市場連結：觸控高度 ≥48px、鍵盤焦點外框可見（Streamlit 預設兩者皆不足；真 Chromium 實測 28px、outline none）
            f"{link}{{min-height:48px;display:flex;align-items:center}}"
            f"{link}:focus-visible{{outline:2px solid {focus};outline-offset:2px}}"
            f".uv3-health-row .uv3-row{{overflow-wrap:anywhere}}"
            f".uv3-health-label{{font-size:{caption};color:{text2};margin-right:6px}}"
            f".uv3-health-scope{{margin:.4rem 0;line-height:1.55}}"
            f".uv3-hc-axes{{display:grid;grid-template-columns:minmax(0,1fr);gap:.5rem}}"                       # 手機（320／390）單欄、無橫捲
            f"@media (min-width:769px){{.uv3-hc-axes{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}"        # 桌機 2×2（順序＝①②③④）
            f".uv3-hc-cat{{margin:.4rem 0}}"
            f".uv3-appearance-note{{font-size:{caption};color:{text2};line-height:1.5;margin:.15rem 0;overflow-wrap:anywhere}}</style>")


def _missing_html() -> str:
    entry = rules.entry("missing")
    return f'<span data-status-key="missing">{escape(entry.wording)}</span>'


def _value_html(value: Optional[str]) -> str:
    return escape(value) if value else _missing_html()     # 缺值一律寫規則表的缺資料字樣：不是 0、不補現在、不以他欄代替


def _fetched_html(stamp: Optional[str]) -> str:
    if not stamp:
        return _missing_html()
    shown = chrome.format_taipei(stamp, full=True)
    if shown is None:                                          # 不帶時區／無法解析：不猜、不改寫成台北時間，寫規則表的「無法判定」
        entry = rules.entry("undetermined")
        return f'<span data-status-key="undetermined">{escape(entry.wording)}</span>'
    return escape(shown)


def _state_html(row: vm.HealthRow) -> str:
    if row.state == vm.STATE_OK:
        return f'<span class="uv3-st" data-status-key="ok">{W.span("health_state_ok")}</span>'
    return mkt.status_html(_STATE_TO_STATUS[row.state], row.reason_code, row.label_key, plain=True)


def row_html(row: vm.HealthRow) -> str:
    """② 一列：序列名＋狀態，下方來源、資料日、取得時間。純函式，只由該列自身決定（與其他列無關）。"""
    def line(label_key: str, value_html: str) -> str:
        return f'<div class="uv3-row"><span class="uv3-health-label">{W.span(label_key)}</span>{value_html}</div>'

    attrs = (f'data-health-key="{escape(row.key)}" data-health-state="{escape(row.state)}" '
             f'data-reason="{escape(row.reason_code or "")}" data-as-of="{escape(row.as_of or "")}" '
             f'data-fetched-at="{escape(row.fetched_at or "")}" data-gaps="{escape(",".join(row.gaps))}"')
    head = f'<div class="uv3-row"><strong>{escape(W.text(row.label_key))}</strong> {_state_html(row)}</div>'
    body = (line("health_field_source", _value_html(row.source)) + line("health_field_as_of", _value_html(row.as_of))
            + line("health_field_fetched", _fetched_html(row.fetched_at)))
    # 發布（可得）時點：來源自報才算；目前沒有任何列帶已核發布時點／發布規則 → 「無法判定」，不以取得時間回填、不拿快取期限（TTL）冒充
    body += f'<div class="uv3-row" data-published="undetermined" data-published-reason="{published_reason()}" data-rights-reason="{rights_reason(row.reason_code)}"><span class="uv3-health-label">{W.span("health_field_published")}</span>{_undetermined("")}</div>'
    return f'<div class="uv3-card uv3-health-row" {attrs}>{head}{body}</div>'


def scope_html(model: vm.SettingsHealthModel) -> str:
    tally = [c.tally for c in model.categories if c.tally is not None]
    total = {name: sum(getattr(t, name) for t in tally) for name in vm.HEALTH_STATES}
    n = sum(total.values())
    tally_line = W.span("health_tally", ok=total["ok"], gone=total["missing"], fail=total["failed"],
                        unset=total["not_configured"], undet=total["undetermined"])
    return (f'<div class="uv3-health-scope" data-health="scope" data-covered="{escape(",".join(model.covered_keys))}">'
            f'<div class="uv3-row">{W.span("health_scope", n=n)}</div>'
            f'<div class="uv3-row" data-health="tally">{tally_line}</div>'
            f'<div class="uv3-row">{W.span("health_scope_note")}</div></div>')


_COVERAGE_KEY = {vm.COVERAGE_NOT_EVALUATED: "health_cov_not_evaluated", vm.COVERAGE_NOT_WIRED: "health_cov_not_wired",
                 vm.COVERAGE_PENDING_RULING: "health_cov_pending_ruling"}


def category_html(cat: vm.CategoryHealth) -> str:
    """第一層的一個類別：covered＝五態計數（取得≠可用）；其餘＝只寫覆蓋狀態，**沒有任何數字**（沒有資料≠0 項）、沒有綠色／「正常」。純函式。"""
    name = W.span(f"health_cat_{cat.category_key}")
    if cat.coverage == vm.COVERAGE_COVERED:
        t = cat.tally
        body = W.span("health_cat_tally", n=t.total, ok=t.ok, gone=t.missing, fail=t.failed, unset=t.not_configured, undet=t.undetermined)
    else:
        symbol = escape(rules.entry("undetermined").symbol)   # 已核准的「無法判定」符號；覆蓋狀態字樣本身仍是暫行字樣
        body = f'{symbol} {W.span(_COVERAGE_KEY[cat.coverage])}'
    return (f'<div class="uv3-row" data-health-cat="{escape(cat.category_key)}" data-coverage="{escape(cat.coverage)}">'
            f'<strong>{name}</strong> {body}</div>')


def categories_html(model: vm.SettingsHealthModel) -> str:
    """第一層「各類別覆蓋」：八類固定順序（只由模型決定）；不給任何整體健康度。"""
    rows = "".join(category_html(c) for c in model.categories)
    return (f'<div class="uv3-card uv3-health-cats" data-health="categories"><div class="uv3-row"><strong>{W.span("health_cat_title")}</strong></div>'
            f'{rows}<div class="uv3-row">{W.span("health_cat_note")}</div></div>')


# ───────────── 四軸卡（純函式；**未掛載到 `render()`**）：①取得完整度、③新鮮度＋②④未核占位 ─────────────
# F5 文字線框版位（客戶 2026-12-09 核准版位）：四軸各自獨立、不合成、沒有任何比例／百分比／整體燈號；
# 狀態與缺值字樣取規則表；計數句式、卡標題、卡尾句為暫擬字樣（W 的 `axis_*`）。`no_row`（清單內沒有狀態列）F5 未定義，**不顯示、不併入缺資料**。


def _sym_word(key: str) -> str:
    """規則表狀態的「符號＋字樣」（缺值語意：missing≠0）。"""
    entry = rules.entry(key)
    return f'<span data-status-key="{escape(key)}">{escape(entry.symbol)} {escape(entry.wording)}</span>'


def _axis_card(axis: str, title_key: str, body: str, footer_key: Optional[str] = None) -> str:
    foot = f'<div class="uv3-row">{W.span(footer_key)}</div>' if footer_key else ""
    return (f'<div class="uv3-card uv3-health-cats" data-health="axis" data-axis="{escape(axis)}">'
            f'<div class="uv3-row"><strong>{W.span(title_key)}</strong></div>{body}{foot}</div>')


def _cat_name(category_key: str) -> str:
    return W.span(f"health_cat_{category_key}")


def _row(category_key: str, basis: str, inner: str) -> str:
    return (f'<div class="uv3-row" data-axis-cat="{escape(category_key)}" data-basis="{escape(basis)}">'
            f'<strong>{_cat_name(category_key)}</strong> {inner}</div>')


def _undetermined(reason_html: str) -> str:
    return f'{_sym_word("undetermined")} {reason_html}'


def completeness_category_html(cat: sc.CategoryCompleteness) -> str:
    """①一個類別：可計數＝「已取得 a／應有 n 項」＋四個獨立計數；沒有清單／未評估＝無法判定（不顯示 0／0、百分比）。"""
    if cat.basis == sc.BASIS_NO_EXPECTED_LIST:
        return _row(cat.category_key, cat.basis, _undetermined(W.span("axis_no_list")))
    if cat.basis == sc.BASIS_NOT_COUNTABLE:
        return _row(cat.category_key, cat.basis, _undetermined(W.span(_COVERAGE_KEY.get(cat.coverage, "health_cov_not_evaluated"))))
    c = cat.counts
    parts = [W.span("axis_obtained", a=c.obtained, n=cat.denominator),
             W.span("axis_breakdown", m=c.missing, f=c.failed, u=c.not_configured, d=c.undetermined)]
    if c.ok_with_gaps:
        parts.append(W.span("axis_gaps", g=len(c.ok_with_gaps)))
    return _row(cat.category_key, cat.basis, " ｜ ".join(parts))


def completeness_html(model: sc.CompletenessModel) -> str:
    """①取得完整度卡：八類固定順序；沒有整體欄位、沒有比例。"""
    if not isinstance(model, sc.CompletenessModel):
        raise TypeError("model 必須是 CompletenessModel")
    return _axis_card("completeness", "axis_completeness_title", "".join(completeness_category_html(c) for c in model.categories), "axis_footer_completeness")


def freshness_category_html(cat: sf.CategoryFreshness) -> str:
    """③一個類別：逐項「延遲 d 日」＋規則表「門檻待裁示」；不判新舊、不寫「正常」；沒有資料日＝資料日缺漏、新鮮度無法判定。"""
    if cat.basis == sf.BASIS_NOT_EVALUATED:
        return _row(cat.category_key, cat.basis, _undetermined(W.span(_COVERAGE_KEY.get(cat.coverage, "health_cov_not_evaluated"))))
    parts = []
    for r in cat.rows:
        delay = W.span("axis_delay", d=r.delay_days) if r.delay_days is not None else f'{_sym_word("missing")} {W.span("axis_delay_missing")}'
        parts.append(f'<span data-axis-item="{escape(r.key)}">{escape(r.key)}：{delay}</span>')
    if cat.no_as_of_keys:
        parts.append(f'{_sym_word("missing")} {W.span("axis_no_as_of", k=len(cat.no_as_of_keys))}')
    if cat.basis == sf.BASIS_NONE_JUDGEABLE:
        parts.insert(0, _undetermined(W.span("axis_none_judgeable")))
    else:
        parts.append(_sym_word("threshold_pending"))
    return _row(cat.category_key, cat.basis, " ｜ ".join(parts))


def freshness_html(model: sf.FreshnessModel) -> str:
    """③新鮮度卡：八類固定順序；沒有整體欄位、沒有比例、沒有任何新舊判定。"""
    if not isinstance(model, sf.FreshnessModel):
        raise TypeError("model 必須是 FreshnessModel")
    note = f'<div class="uv3-row" data-health="freshness-fields">{W.span("axis_freshness_fields_note")}</div>'
    return _axis_card("freshness", "axis_freshness_title", "".join(freshness_category_html(c) for c in model.categories) + note, "axis_footer_freshness")


def _placeholder_cards(correctness=None, onebrain=None) -> tuple:
    """②正確性、④OneBrain：母集未定（population_undefined；現況唯一狀態）＝「無法判定」＋「應取得項目尚未確定，無法計算比例」，不造計數／比例。
    其他 basis（evaluable／zero_denominator）尚未掛載（HOLD）：維持誠實「無法判定」占位，不顯示任何數字。"""
    def body(axis, key):
        undefined = axis is None or axis.basis == axs.BASIS_POPULATION_UNDEFINED
        note = W.span("axis_no_list") if undefined else W.span(key)
        return f'<div class="uv3-row" data-basis="{escape("population_undefined" if undefined else "placeholder")}">{_undetermined(note)}</div>'
    cor = _axis_card("correctness", "axis_correctness_title", body(correctness, "axis_placeholder_correctness"))
    one = _axis_card("onebrain", "axis_onebrain_title", body(onebrain, "axis_placeholder_onebrain"))
    return cor, one


def axis_placeholders_html() -> str:
    """②正確性、④OneBrain 分析完整度：只保留軸名與「無法判定」占位（母集／檢查清單／產生端未核；非真值、非掛載）。"""
    cor, one = _placeholder_cards()
    return cor + one


def four_axes_html(completeness: sc.CompletenessModel, freshness: sf.FreshnessModel) -> str:
    """四軸各自獨立呈現：①、③、②占位、④占位；不合成總分。**純函式；呼叫端（尚未有）才決定掛載**。"""
    return completeness_html(completeness) + freshness_html(freshness) + axis_placeholders_html()


def ordered_axes_html(completeness: sc.CompletenessModel, freshness: sf.FreshnessModel, correctness=None, onebrain=None) -> str:
    """健康中心四軸：①取得完整度 ②正確性 ③新鮮度 ④OneBrain 分析完整度（GPT 核准順序）。各自獨立卡、沒有總分；桌機 2×2、手機單欄（CSS grid）。"""
    cor, one = _placeholder_cards(correctness, onebrain)
    return (f'<div class="uv3-hc-axes" data-health="axes">{completeness_html(completeness)}{cor}{freshness_html(freshness)}{one}</div>')


def summary_html(health: vm.SettingsHealthModel, has_snapshot: bool) -> str:
    """設定首屏健康摘要＋實際覆蓋範圍。沒有快照：只有「尚未評估」；有局部快照：標明「本次僅有市場與利率的資料狀態」，不冒全站。"""
    if not has_snapshot:
        return (f'<div class="uv3-health-scope" data-health="scope" data-snapshot="none">'
                f'<div class="uv3-row" data-health="not-evaluated">{W.span("hc_not_evaluated")}</div>{no_snapshot_html()}</div>')
    partial = f'<div class="uv3-row" data-health="partial-scope">{W.span("hc_partial_scope")}</div>' if health.uncovered_keys else ""
    return partial + scope_html(health)


def filter_rows(health: vm.SettingsHealthModel, categories, states) -> tuple:
    """本地過濾（類別、狀態）；空選＝不過濾該維度。純函式；不取數、不改列。"""
    cats, sts = tuple(categories or ()), tuple(states or ())
    for c in cats:
        if c not in vm.HEALTH_CATEGORY_KEYS:
            raise ValueError(f"未知類別 {c!r}")
    for st in sts:
        if st not in vm.HEALTH_STATES:
            raise ValueError(f"未知狀態 {st!r}")
    return tuple(r for r in health.rows if (not cats or r.category_key in cats) and (not sts or r.state in sts))


def detail_html(health: vm.SettingsHealthModel, categories, states) -> str:
    """八類逐項明細：每類一段（固定順序，受類別選擇限制）。covered 類別列出（已過濾）的列；其餘類別誠實「尚未評估」（沒有列、沒有數字）。"""
    shown = filter_rows(health, categories, states)
    wanted = set(categories or vm.HEALTH_CATEGORY_KEYS)
    out = []
    for cat in health.categories:
        if cat.category_key not in wanted:
            continue
        name = W.span(f"health_cat_{cat.category_key}")
        if cat.coverage != vm.COVERAGE_COVERED:
            symbol = escape(rules.entry("undetermined").symbol)
            body = f'<div class="uv3-row" data-detail-empty="not-evaluated">{symbol} {W.span("hc_not_evaluated")}</div>'
        else:
            mine = [r for r in shown if r.category_key == cat.category_key]
            body = "".join(row_html(r) for r in mine) or f'<div class="uv3-row" data-detail-empty="no-match">{W.span("hc_filter_none")}</div>'
        out.append(f'<div class="uv3-hc-cat" data-detail-cat="{escape(cat.category_key)}" data-coverage="{escape(cat.coverage)}">'
                   f'<div class="uv3-row"><strong>{name}</strong></div>{body}</div>')
    return f'<div data-health="detail">{"".join(out)}</div>'


def no_snapshot_html() -> str:
    return f'<div class="uv3-row" data-health="no-snapshot">{W.span("health_no_snapshot")}</div>'


def appearance_now_html(mode: str) -> str:
    """目前模式的文字說明（選取不只靠色彩：粗體＋實心填色之外，再有這句文字）。純函式。"""
    return f'<div class="uv3-row" data-appearance="now" data-mode="{escape(mode)}">{W.span(_MODE_NOW_KEY[mode])}</div>'


def _on_appearance_change() -> None:
    """使用者按了外觀單選：只經 `theme_pref.set_theme`（S1 session_state＋S2 單一網址鍵 `theme` 鏡像）；回呼先於 rerun 執行，所以這次 rerun 就是新模式。"""
    import streamlit as st

    from ui_v3.shell import theme_pref

    theme_pref.set_theme(st.session_state, st.query_params, st.session_state.get(APPEARANCE_RADIO_KEY))


def render_appearance() -> None:
    """外觀區塊（D4）：原生 `st.radio`（明亮預設／暗色，橫列 pill、觸控 ≥48px）＋目前模式說明＋誠實限制句。選項值是兩個固定常數，不是使用者輸入。"""
    import streamlit as st

    md = lambda html: st.markdown(html, unsafe_allow_html=True)  # noqa: E731
    mode = tokens.active_mode()
    with st.container(key=APPEARANCE_KEY):
        md(f'<h3 data-appearance="title">{W.span("appearance_title")}</h3>')
        st.radio(W.text("appearance_label"), tokens.MODES, index=tokens.MODES.index(mode), key=APPEARANCE_RADIO_KEY, horizontal=True,
                 format_func=lambda m: W.text(_MODE_LABEL_KEY[m]), on_change=_on_appearance_change)
        md(appearance_now_html(mode))
        md(f'<div class="uv3-appearance-note" data-appearance="note">{W.span("appearance_note")}</div>')


def zone_html(zone: str, title_key: str, empty_key: str) -> str:
    """篩選／紀錄區骨架：標題＋空態句。沒有任何資料、計數或控件（缺值不寫 0、不假裝有清單）。"""
    return (f'<div data-zone="{escape(zone)}"><h3 data-zone-title="{escape(zone)}">{W.span(title_key)}</h3>'
            f'<div class="uv3-appearance-note" data-zone-empty="{escape(zone)}">{W.span(empty_key)}</div></div>')


HC_AXES_KEY = "uv3-hc-axes"
HC_DETAIL_KEY = "uv3-hc-detail"
HC_DIAG_KEY = "uv3-hc-diagnostics"
HC_PREFS_KEY = "uv3-hc-prefs"
FILTER_CAT_KEY = "uv3_hc_filter_cat"
FILTER_STATE_KEY = "uv3_hc_filter_state"


def render_detail(health: vm.SettingsHealthModel) -> None:
    """八類逐項明細＋篩選（類別、狀態）：選擇只存在 widget 本身（session 內），不取數、不寫任何快照鍵；無列的類別誠實「尚未評估」。"""
    import streamlit as st

    md = lambda html: st.markdown(html, unsafe_allow_html=True)  # noqa: E731
    state_label = {vm.STATE_OK: lambda: W.text("health_state_ok"), vm.STATE_MISSING: lambda: rules.entry("missing").wording,
                   vm.STATE_FAILED: lambda: rules.entry("fetch_failed").wording, vm.STATE_NOT_CONFIGURED: lambda: rules.entry("not_configured").wording,
                   vm.STATE_UNDETERMINED: lambda: rules.entry("undetermined").wording}
    with st.container(key=HC_DETAIL_KEY):
        md(f'<h3 data-zone-title="filter">{W.span("zone_filter_title")}</h3>')
        cats = st.multiselect(W.text("hc_filter_category"), vm.HEALTH_CATEGORY_KEYS, key=FILTER_CAT_KEY,
                              format_func=lambda k: W.text(f"health_cat_{k}"))
        sts = st.multiselect(W.text("hc_filter_state"), vm.HEALTH_STATES, key=FILTER_STATE_KEY, format_func=lambda k: state_label[k]())
        md(detail_html(health, cats, sts))


def render_diagnostics(health: vm.SettingsHealthModel, extra: tuple = ()) -> None:
    """進階脫敏診斷：預設收合；只列狀態代碼（不列原始錯誤文字、不列金鑰／內部路徑）。沒有快照＝「尚未評估」。"""
    import streamlit as st

    with st.container(key=HC_DIAG_KEY):
        with st.expander(W.text("hc_diag_title"), expanded=False):
            st.markdown(f'<div class="uv3-appearance-note" data-diag="note">{W.span("hc_diag_note")}</div>', unsafe_allow_html=True)
            for code in extra:   # 邊界隔離單項的診斷碼（只有代碼）
                st.markdown(f'<div class="uv3-row" data-diag-boundary="{escape(code)}">{escape(code)}</div>', unsafe_allow_html=True)
            if not health.rows:
                st.markdown(f'<div class="uv3-row" data-diag="empty">{W.span("hc_not_evaluated")}</div>', unsafe_allow_html=True)
            for r in health.rows:
                st.markdown(f'<div class="uv3-row" data-diag-row="{escape(r.key)}" data-state="{escape(r.state)}" data-reason="{escape(r.reason_code or "")}">'
                            f'{escape(r.key)}：{escape(r.state)}{" ／ " + escape(r.reason_code) if r.reason_code else ""}</div>', unsafe_allow_html=True)


def render(center: "CenterModel", *, market_page: object = None) -> None:
    """資料健康中心（GPT 2026-12-11 核准版面）：首屏摘要＋覆蓋範圍 → 四軸（①②③④各自獨立卡）→ 各類別覆蓋 → 八類逐項明細＋篩選 →
    取數與分析紀錄（未接明示）→ 進階脫敏診斷（預設收合）→ 通知／外觀偏好。沒有快照也顯示同一架構（未評估）；不取數、不自動讀市場。
    `market_page`：🌍 的 `st.Page`（給返回入口；沒有就不畫連結）。"""
    import streamlit as st

    health = center.health
    md = lambda html: st.markdown(html, unsafe_allow_html=True)  # noqa: E731
    md(css())
    st.title(PAGE_TITLE, anchor=False)
    md(f'<h3 data-health="title">{W.span("health_title")}</h3>')
    md(summary_html(health, center.has_snapshot))
    with st.container(key=HC_AXES_KEY):
        md(ordered_axes_html(center.completeness, center.freshness, center.correctness, center.onebrain))
    md(categories_html(health))
    render_detail(health)
    with st.container(key=LOG_ZONE_KEY):
        md(zone_html("log", "zone_log_title", "zone_log_empty"))
    render_diagnostics(health, center.diagnostics)
    with st.container(key=HC_PREFS_KEY):
        md(f'<h3 data-zone-title="prefs">{W.span("hc_prefs_title")}</h3>'
           f'<div class="uv3-appearance-note" data-prefs="notify">{W.span("hc_notify_unavailable")}</div>')
        render_appearance()
    if market_page is not None:
        with st.container(key=BACK_KEY):
            st.page_link(market_page, label=MARKET_TITLE)
    chrome.render_footer()

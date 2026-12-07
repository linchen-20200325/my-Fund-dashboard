# -*- coding: utf-8 -*-
"""Design token 命名守衛（批 2b；80 第 5 節；NG-4 A）。純讀檔，不依賴 conftest fixture。

1. 80 第 5 節表格點名的 token 名字全部存在（`state.empty.*` 以前綴對）；名字格式為點分隔小寫；不重複。
2. **只有客戶核准（G3：候選 B 色票＋候選 A 尺寸）的 token 才有值**（核准清單與逐值寫死在本檔，改值必須同步改這裡＝刻意的摩擦）；
   其餘一律 None；80 第 5 節的建議尺度只記在 `proposed`，且逐字對得上 80（核准值可以與 `proposed` 不同，如 caption 12→13）。
3. 唯一真相源：`theme.py`／`shell/nav.py`／`pages/mkt.py` 輸出的 CSS 內，每個色碼都來自 token 表，不得另寫色碼或 rgba；
   G3 批沒有改全 repo 共用的 `.streamlit/config.toml`（改它會連動正式入口與 `ui_v2`）。
4. chip token 與 `StatusChip.kind` 一致；`color.tone.*` 與規則表 tone 鍵一致；`color.status.*` 涵蓋規則表每一列已核准者、
   指向正確的 tone，且不是色碼。
"""
from __future__ import annotations

import re

import ui_v3_guard_lib as lib
from shared.ui_semantics import rules
from ui_v3.design import tokens
from ui_v3.viewmodels import components

DOC_80 = (lib.ROOT / rules.DOC_80).read_text(encoding="utf-8")
SECTION_5 = DOC_80[DOC_80.index("## 5. Design Contract"):DOC_80.index("## 6. View Model Contract")]


def test_token_names_are_dotted_lowercase_and_unique():
    assert len(tokens.TOKEN_NAMES) == len(set(tokens.TOKEN_NAMES))
    for name in tokens.TOKEN_NAMES:
        assert re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z0-9_]+)+", name), name


def test_every_token_named_in_80_section_5_exists():
    named = set(re.findall(r"`([a-z]+(?:\.[a-z0-9*]+)+)`", SECTION_5))
    assert {"space.1", "type.metric", "chip.attention", "nav.bottom", "state.empty.*"} <= named
    for name in named:
        if name.endswith(".*"):
            assert any(t.startswith(name[:-1]) for t in tokens.TOKEN_NAMES), name
        else:
            assert name in tokens.TOKENS, name


# G3 核准值（#1204 §A.5 候選 B 色票＋候選 A 尺寸；客戶經總管轉達）。逐值寫死：改值必須明確改這裡。
APPROVED_SCALARS = {
    "space.1": "4px", "space.2": "8px", "space.3": "12px", "space.4": "16px", "space.6": "24px", "space.8": "32px",
    "gutter.mobile": "16px",
    "type.page": "1.7rem", "type.section": "1.2rem", "type.metric": "20px", "type.body": "15px", "type.caption": "13px",
    "radius.card": "8px", "elevation.none": "none",
    "color.page.bg": "#f5f7fb", "color.surface": "#ffffff", "color.text.primary": "#172033", "color.text.secondary": "#4a5670",
    "color.primary": "#1a5fd0", "color.card.border": "#7f8ca6",
    # D3②（客戶正式核准 #1296 c7475982071；DEC-2026-12-07-02）：明亮側欄六映射。舊值→新值：
    # bg #101a33→#ffffff（surface）／bg2 #18254a→#f5f7fb（page.bg）／text #e6edf3→#172033／text2 #aab6cf→#4a5670／accent #5fd3d0→#1a5fd0／border #34466e→#7f8ca6
    "color.sidebar.bg": "#ffffff", "color.sidebar.bg2": "#f5f7fb", "color.sidebar.text": "#172033",
    "color.sidebar.text2": "#4a5670", "color.sidebar.accent": "#1a5fd0", "color.sidebar.border": "#7f8ca6",
    # 🌍 視覺批 1（ChatGPT 總管／客戶 2026-11-20 授權）：單選 pill。色沿用上列色票同一組值（不新增新色）；
    # 圓角 999px＝膠囊；48px＝觸控下限（同頁首五格 TOUCH_MIN_PX）。
    "color.pill.bg": "#ffffff", "color.pill.border": "#7f8ca6", "color.pill.selected.bg": "#1a5fd0",
    "color.pill.selected.text": "#ffffff", "color.pill.focus": "#1a5fd0", "radius.pill": "999px", "size.touch.min": "48px",
    # 🌍 比較圖雙系列色票方案 A（客戶 2026-11-21 正式裁示 #1296 comment 7057582576）：逐字等式，改色必須明確改這裡
    "chart.series.1": "#0a3f86", "chart.series.2": "#d06a00",
}
APPROVED_TONES = {
    "neutral": {"text": "#172033", "background": "#e6eaf3", "border": "#7f8ca6"},
    "grey": {"text": "#172033", "background": "#e6eaf3", "border": "#7f8ca6"},
    "yellow": {"text": "#6b4a0a", "background": "#fbf0d6", "border": "#b7791f"},
    "red": {"text": "#8a1f12", "background": "#fbe6e2", "border": "#c0392b"},
}
APPROVED_CARD = {"border_width": "1px", "padding": "10px 12px"}          # 內距 10×12 刻意不收斂到 4px 基數（G3：A 尺寸）
APPROVED_CHIP = {"radius": "12px", "padding": "1px 10px", "font_size": "14px"}


def test_only_approved_tokens_have_values_and_the_values_are_the_approved_ones():
    expected_valued = (set(APPROVED_SCALARS) | {f"color.tone.{t}" for t in APPROVED_TONES}
                       | {"card.summary", "card.chart", "card.detail"} | {f"chip.{k}" for k in components.CHIP_KINDS})
    assert set(tokens.VALUED_NAMES) == expected_valued
    assert set(tokens.UNVALUED_BY_DESIGN) == set(tokens.TOKENS) - expected_valued
    for name, value in APPROVED_SCALARS.items():
        assert tokens.TOKENS[name].value == value, name
    for tone, value in APPROVED_TONES.items():
        assert dict(tokens.TOKENS[f"color.tone.{tone}"].value) == value, tone
    for name in ("card.summary", "card.chart", "card.detail"):
        assert dict(tokens.TOKENS[name].value) == APPROVED_CARD, name
    for kind in components.CHIP_KINDS:
        assert dict(tokens.TOKENS[f"chip.{kind}"].value) == APPROVED_CHIP, kind


def test_pill_tokens_are_exactly_the_approved_palette_values_and_touch_size_matches_nav():
    """pill 色不得是新色：逐一等式對到 G3 已核准色票的指定 token（改任何一邊都要同步改這裡）；48px 與頁首五格觸控下限同值。"""
    from ui_v3.shell import nav
    equal = {"color.pill.bg": "color.surface", "color.pill.border": "color.card.border", "color.pill.selected.bg": "color.primary",
             "color.pill.focus": "color.primary", "color.pill.selected.text": "color.surface"}
    for pill, base in equal.items():
        assert tokens.value(pill) == tokens.value(base), (pill, base)
    assert tokens.value("size.touch.min") == f"{nav.TOUCH_MIN_PX}px"
    assert tokens.value("radius.pill") == "999px"


def test_pill_rules_live_only_in_the_market_page_css_not_in_shared_app_css():
    """S2：pill 只作用於市場頁——共用的 `theme.app_css()`（assets／nas_diag／poc 預覽／shell 都用它）不得含 pill 規則；`mkt.CSS` 必含。
    並鎖「焦點環兩條規則各自獨立」（不可合成一個選擇器清單：不支援 :has() 的瀏覽器會讓整個清單失效）。"""
    from ui_v3.design import theme
    from ui_v3.pages import mkt
    from ui_v3.shell import nav
    # 只列 pill 專屬的標記（`min-height:48px`／`font-weight:700` 頁首導覽也有，不能當判別）
    markers = ("999px", 'data-focus-visible="true"', "input:focus-visible", '[data-testid="stRadio"]{display:flex')
    for label, css in (("theme.app_css", theme.app_css()), ("nav.shell_css", nav.shell_css())):
        assert not [m for m in markers if m in css], (label, [m for m in markers if m in css])
    assert all(m in mkt.CSS for m in markers), [m for m in markers if m not in mkt.CSS]
    assert "min-height:48px" in mkt.CSS
    rules = [r for r in mkt.CSS.replace("}", "}\n").splitlines() if "outline:2px solid" in r]
    assert len(rules) == 2 and any('[data-focus-visible="true"]' in r and ":has(" not in r for r in rules) \
        and any(":has(input:focus-visible)" in r and "data-focus-visible" not in r for r in rules), rules


def test_tokens_outside_g3_scope_stay_unvalued():
    for name in tokens.TOKEN_NAMES:
        if name in ("chart.series.1", "chart.series.2"):   # 客戶 2026-11-21 核准（方案 A）；值由 APPROVED_SCALARS 逐字鎖
            continue
        if name.startswith(("chart.", "state.", "cta.", "nav.", "meta.", "color.status.")):
            assert tokens.TOKENS[name].value is None, name
    for name in ("meta.asof", "meta.source", "meta.freshness"):   # #1204 §A.5：type.caption 含 meta.*，只指向、不另給值
        assert tokens.TOKENS[name].refers_to == "type.caption"


def test_value_accessor_fails_loud_without_a_default():
    import pytest as _pytest
    with _pytest.raises(ValueError):
        tokens.value("chart.height.primary")
    with _pytest.raises(KeyError):
        tokens.value("space.99")


def sidebar_palette_violations(values: dict) -> list:
    """真守衛函式：D3② 明亮預設——主內容與側欄底都必須是亮色（亮度 >0.8）；側欄六值必須逐一等於對映的既有 page 色值（零新色）。"""
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    out = []
    for name in ("color.page.bg", "color.surface", "color.sidebar.bg", "color.sidebar.bg2"):
        if lum(values[name]) <= 0.8:
            out.append(("不是亮色", name))
    for side, page in (("color.sidebar.bg", "color.surface"), ("color.sidebar.bg2", "color.page.bg"), ("color.sidebar.text", "color.text.primary"),
                       ("color.sidebar.text2", "color.text.secondary"), ("color.sidebar.accent", "color.primary"), ("color.sidebar.border", "color.card.border")):
        if values[side] != values[page]:
            out.append(("側欄值不等於對映的 page 色值", side, page))
    return out


def test_approved_palette_is_light_main_and_light_sidebar_mapped_only_from_existing_page_colours():
    """D3②（舊：G2／DEC-2026-10-27-09 淺色主內容＋深色側欄，斷言側欄亮度 <0.05）→ 明亮預設：側欄亦亮色且六值＝既有 page 色值；深色主內容仍不在範圍。"""
    values = {n: tokens.value(n) for n in ("color.page.bg", "color.surface", "color.text.primary", "color.text.secondary", "color.primary",
                                           "color.card.border", "color.sidebar.bg", "color.sidebar.bg2", "color.sidebar.text",
                                           "color.sidebar.text2", "color.sidebar.accent", "color.sidebar.border")}
    assert sidebar_palette_violations(values) == []


def test_negative_controls_dark_sidebar_or_new_colour_is_flagged_by_the_same_guard():
    values = {n: tokens.value(n) for n in ("color.page.bg", "color.surface", "color.text.primary", "color.text.secondary", "color.primary",
                                           "color.card.border", "color.sidebar.bg", "color.sidebar.bg2", "color.sidebar.text",
                                           "color.sidebar.text2", "color.sidebar.accent", "color.sidebar.border")}
    assert sidebar_palette_violations({**values, "color.sidebar.bg": "#101a33"})          # 舊深色側欄底
    assert sidebar_palette_violations({**values, "color.sidebar.bg2": "#18254a"})
    assert sidebar_palette_violations({**values, "color.sidebar.accent": "#5fd3d0"})      # 舊強調色＝新色（不在 page 色值內）
    assert sidebar_palette_violations({**values, "color.surface": "#101a33"})             # 深色主內容
    # D #1412 nit：側欄 text／text2／border 錯值也必須被同一守衛抓到（原負控只涵蓋 bg／bg2／accent／surface）；錯值取「與對映 page 值不同但仍是合法色碼」
    for name in ("color.sidebar.text", "color.sidebar.text2", "color.sidebar.border"):
        wrong = "#000000" if values[name].lower() != "#000000" else "#ffffff"
        assert sidebar_palette_violations({**values, name: wrong}) == [("側欄值不等於對映的 page 色值", name, {
            "color.sidebar.text": "color.text.primary", "color.sidebar.text2": "color.text.secondary", "color.sidebar.border": "color.card.border"}[name])]


def test_proposed_scales_are_verbatim_from_80_and_not_applied():
    for name in ("space.1", "space.2", "space.3", "space.4", "space.6", "space.8", "gutter.mobile"):
        assert f"`{name}`＝{tokens.TOKENS[name].proposed}" in SECTION_5, name
    sizes = "／".join(tokens.TOKENS[f"type.{n}"].proposed for n in ("page", "section", "metric", "body", "caption"))
    assert f"（建議 {sizes}）" in SECTION_5
    assert "建議尺度，屬提案" in SECTION_5


def _token_color_literals():
    out = {v.lower() for v in APPROVED_SCALARS.values() if v.startswith("#")}
    for tone in APPROVED_TONES.values():
        out |= {v.lower() for v in tone.values()}
    return out


def test_css_has_no_color_literal_outside_the_token_table():
    from ui_v3.design import theme
    from ui_v3.pages import mkt
    from ui_v3.shell import nav

    allowed = _token_color_literals()
    for label, css in (("theme.app_css", theme.app_css()), ("theme.tone_css", theme.tone_css()),
                       ("theme.card_css", theme.card_css(".x")), ("nav.shell_css", nav.shell_css()), ("mkt.CSS", mkt.CSS)):
        assert "rgba(" not in css and "rgb(" not in css, f"{label} 內有 rgb()/rgba() 字面值：不得另寫色，請取 token"
        stray = {h.lower() for h in re.findall(r"#[0-9a-fA-F]{3,8}\b", css)} - allowed
        assert not stray, f"{label} 內有不在 token 表的色碼：{sorted(stray)}"
    assert mkt.CSS.count("#") and nav.shell_css().count("#")


def test_shared_streamlit_config_is_untouched_by_the_g3_batch():
    """`.streamlit/config.toml` 全 repo 共用（正式入口與 `ui_v2` 也讀它）；G3 批只改 ui_v3 自己的 CSS，不得連動別條線的外觀。
    要改它必須由客戶另批（影響正式入口與 ui_v2），改的人同時改這裡。"""
    text = (lib.ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    for legacy in ('primaryColor = "#1f6feb"', 'backgroundColor = "#f6f8fa"', 'secondaryBackgroundColor = "#eef1f4"',
                   'textColor = "#1f2328"', 'backgroundColor = "#0e1117"'):
        assert legacy in text, legacy


def test_every_token_carries_a_source():
    assert all(t.source.strip() for t in tokens.TOKENS.values())


def test_chip_tokens_match_status_chip_kinds():
    assert tokens.CHIP_TOKEN_KINDS == components.CHIP_KINDS
    assert {f"chip.{k}" for k in components.CHIP_KINDS} <= set(tokens.TOKENS)


def test_color_tokens_follow_rules_table_tones():
    assert tokens.TONE_KEYS == tuple(rules.TONES)
    approved = {e.key: e.tone for e in rules.ENTRIES.values() if not e.is_pending}
    assert tokens.STATUS_TONES == approved
    for key, tone in approved.items():
        token = tokens.TOKENS[f"color.status.{key}"]
        assert token.refers_to == f"color.tone.{tone}" and token.refers_to in tokens.TOKENS
    for e in rules.pending_entries():
        assert f"color.status.{e.key}" not in tokens.TOKENS  # 字樣未核准的列不配色

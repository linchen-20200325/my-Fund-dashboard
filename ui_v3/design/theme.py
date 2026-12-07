# -*- coding: utf-8 -*-
"""Design token → CSS（G3 批）。**ui_v3 的 CSS 只能經由本檔從 `design/tokens.py` 取值**，`pages/mkt.py`、`shell/nav.py` 不得另寫色碼或尺寸。

- 只用標準函式庫；零 streamlit import；import 零副作用（只有 def）。
- 取值一律 Fail Loud：`tokens.value()` 對沒有核准值的 token 直接 raise，不給預設。
- 只注入在 ui_v3 頁面（`shell.nav.shell_css()` 由 `pages/chrome.render_navigation` 輸出；`pages/mkt.CSS`）。
  ⚠️ 這裡的 `app_css()` 會覆寫 Streamlit 在 `.streamlit/config.toml` 設的 theme 色（背景／文字／側欄／primary 單選點）：
  config.toml 為全 repo 共用（正式入口與 `ui_v2` 也讀它），G3 批不改它，所以覆寫只能住在 ui_v3 自己的 CSS。
  覆寫的選擇器是 Streamlit 的 `data-testid`；Streamlit 升級若改了 DOM，瀏覽器守衛（`test_ui_v3_market_page_browser.py` 的
  「token 實際套用」測試）會轉紅，不會靜默退回 config.toml 的舊色。
"""
from __future__ import annotations

from typing import Mapping

from ui_v3.design import tokens


def v(name: str) -> str:
    """純量 token 值（字串）。複合 token 請用 `m()`。"""
    out = tokens.value(name)
    if not isinstance(out, str):
        raise TypeError(f"token {name!r} 不是純量值：{type(out).__name__}")
    return out


def m(name: str) -> Mapping[str, str]:
    """複合 token 值（唯讀 Mapping）。"""
    out = tokens.value(name)
    if isinstance(out, str):
        raise TypeError(f"token {name!r} 不是複合值")
    return out  # type: ignore[return-value]


def card_css(selector: str, *, margin_bottom: str = "") -> str:
    """卡片外框規則（候選 A 尺寸＋B 色票）：邊 1px、面 `color.surface`、圓角 `radius.card`、內距 10×12、下距（預設 `space.2`）、無陰影。
    `selector` 同時用在 HTML 卡（`.uv3-card`）與 Streamlit 具名容器（`.st-key-uv3-card-*`），兩者同一組值；
    具名容器之間已有 Streamlit 的區塊間距（flex gap），所以它傳 `margin_bottom="0"`。"""
    shape = m("card.detail")
    return (f"{selector}{{border:{shape['border_width']} solid {v('color.card.border')};border-radius:{v('radius.card')};"
            f"padding:{shape['padding']};margin-bottom:{margin_bottom or v('space.2')};background:{v('color.surface')};"
            f"box-shadow:{v('elevation.none')}}}")


def card_pad_x() -> str:
    """卡片左右內距（`card.detail.padding` 的第二個值；10px 12px → 12px）。"""
    return m("card.detail")["padding"].split()[1]


def tone_css() -> str:
    """chip 形狀與 tone 色（字／底／邊；neutral／grey 共用同組值）。"""
    chip = m("chip.neutral")
    rows = [f".uv3-chip{{display:inline-block;border-radius:{chip['radius']};padding:{chip['padding']};font-size:{chip['font_size']};"
            f"border:1px solid {m('color.tone.neutral')['border']};background:{m('color.tone.neutral')['background']};"
            f"color:{m('color.tone.neutral')['text']};margin:1px 6px 1px 0;white-space:normal}}"]
    for tone in tokens.TONE_KEYS:
        t = m(f"color.tone.{tone}")
        rows.append(f".uv3-tone-{tone}{{border-color:{t['border']};background:{t['background']};color:{t['text']}}}")
    return "\n".join(rows)


def pill_css() -> str:
    """原生單選（`st.radio`）→ segmented／pill（🌍 視覺批 1；純 CSS，不換 widget 型別，`key` 與狀態契約不變）。

    **只由 `pages/mkt.py` 的 `CSS` 注入**（不在共用的 `app_css()` 內）：assets／nas_diag／其他預覽頁的 CSS 輸出不含本段，行為不變
    （它們用 `app_css()` 內原有的圓點規則）。

    - 選項＝48px 高膠囊（`size.touch.min`）、圓點隱藏（原生 `input[type=radio]` 仍在 DOM、仍可 Tab 與方向鍵）；
    - 選取＝填 `color.pill.selected.bg`＋粗體（顏色不是唯一訊息：粗體與填色同時出現）；文字色取 `color.pill.selected.text`；
    - 鍵盤焦點＝2px `color.pill.focus` 外框。兩條**各自獨立**的規則（不可合併成一個選擇器清單：不支援 `:has()` 的瀏覽器會讓整個清單失效）：
      (1) `label[data-focus-visible="true"]`——Streamlit 1.59.2（react-aria）在鍵盤聚焦時加在 label 上的屬性（實測：鍵盤 Tab 後出現，滑鼠點擊後不出現；
          另一個隔離預覽的主題 CSS 有同款屬性先例）；(2) `label:has(input:focus-visible)`——標準偽類。任一生效即出環；
    - 「檢視／期間／…」標籤與選項同列（標籤 `type.caption`、無額外上下距）。
    ⚠️ 依賴 Streamlit 內部 `data-testid`／`data-selected`／`data-focus-visible`（80 §17.1 已知限制）；升版若改 DOM，
    `test_ui_v3_market_page_browser.py` 的 pill 與焦點環守衛會轉紅。"""
    caption, s1, s2, s3 = v("type.caption"), v("space.1"), v("space.2"), v("space.3")
    radius, touch = v("radius.pill"), v("size.touch.min")
    bg, border = v("color.pill.bg"), v("color.pill.border")
    sel_bg, sel_text, focus = v("color.pill.selected.bg"), v("color.pill.selected.text"), v("color.pill.focus")
    r = '[data-testid="stMain"] [data-testid="stRadio"]'
    opt = '[data-testid="stMain"] label[data-testid="stRadioOption"]'
    return f"""/* 單選 pill（🌍 視覺批 1；說明見 theme.pill_css） */
{r}{{display:flex;flex-direction:row;flex-wrap:wrap;align-items:center;gap:{s1} {s2}}}
{r} [data-testid="stWidgetLabel"]{{min-height:0;margin:0;padding:0;width:auto}}
{r} [data-testid="stWidgetLabel"] p{{font-size:{caption};margin:0}}
[data-testid="stMain"] [data-testid="stRadioGroup"]{{gap:{s1} {s2};flex-wrap:wrap}}
{opt}{{margin:0;min-height:{touch};min-width:{touch};padding:0 {s3};display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;
  border:1px solid {border};border-radius:{radius};background:{bg};cursor:pointer}}
{opt} > div > div > div:first-child{{display:none !important}}
{opt} p{{margin:0}}
{opt}[data-selected="true"]{{background:{sel_bg};border-color:{sel_bg}}}
{opt}[data-selected="true"],{opt}[data-selected="true"] *{{color:{sel_text};font-weight:700}}
{opt}[data-focus-visible="true"]{{outline:2px solid {focus};outline-offset:2px}}
{opt}:has(input:focus-visible){{outline:2px solid {focus};outline-offset:2px}}"""


def dark_native_css() -> str:
    """D5（客戶核准 #1296 c7477770308）：**僅暗色模式、僅 ui_v3 scoped CSS** 對 Streamlit 原生元件逐件覆蓋（config.toml 的 theme 是共用淺色、客戶明示不動）。
    逐件列名（每一件都有對應的真瀏覽器守衛；不用 JS、不改共享 config、不用 `:has()` 之類脆弱選擇器，只用 Streamlit 穩定的 `data-testid`／BaseWeb `data-baseweb`）：
    ① 全頁 `color-scheme:dark`（原生捲軸／表單控制項）；② 按鈕（`stBaseButton-secondary*`，含表單送出與停用態）；③ 文字輸入（`stTextInput`）；
    ④ 下拉／多選控制項（`stSelectbox`／`stMultiSelect` 的 `data-baseweb="select"`）與多選標籤（`data-baseweb="tag"`）；
    ⑤ 下拉選單與彈出層（`data-baseweb="popover"`／selectbox 的 `role="group"` 與 `*VirtualDropdown`／`menu`／`listbox`，含頁首主選單 `stMainMenuPopover`，該容器不帶 data-baseweb 故另列）；⑥ expander（`stExpander`）；⑦ 單選（`stRadio`，圓點與標籤）。
    色值一律取目前模式（暗色）的 token（`value()` 依模式），沒有任何新色碼；顏色只是輔助，選取／停用／焦點另有粗體、輪廓、實虛線等非顏色辨識（原語意不變）。
    ⚠️ 原生 popover 小字 4.16:1 的歷史缺口（G4）不算 PASS：本檔只對真量測 ≥4.5 的項目宣稱達標。"""
    if tokens.active_mode() != tokens.MODE_DARK:
        return ""
    page, surface, text, text2 = v("color.page.bg"), v("color.surface"), v("color.text.primary"), v("color.text.secondary")
    border, accent, hover = v("color.card.border"), v("color.primary"), v("color.sidebar.bg2")
    on_accent = v("color.pill.selected.text")
    return f"""
/* D5 暗色：原生元件逐件覆蓋（說明見 theme.dark_native_css） */
[data-testid="stApp"]{{color-scheme:dark}}
[data-testid="stMain"] [data-testid^="stBaseButton-secondary"]{{background:{surface};border:1px solid {border};color:{text}}}
[data-testid="stMain"] [data-testid^="stBaseButton-secondary"] *{{color:inherit}}
[data-testid="stMain"] [data-testid^="stBaseButton-secondary"]:disabled{{color:{text2};opacity:1;border-style:dashed}}
[data-testid="stMain"] [data-testid^="stBaseButton-secondary"]:focus-visible{{outline:2px solid {accent};outline-offset:2px}}
[data-testid="stTextInput"] input,[data-testid="stTextInput"] [data-baseweb="input"],[data-testid="stTextInput"] [data-baseweb="base-input"]{{background:{surface};color:{text};border-color:{border}}}
[data-testid="stTextInput"] input::placeholder{{color:{text2};opacity:1}}
[data-testid="stSelectbox"] [data-baseweb="select"] > div,[data-testid="stMultiSelect"] [data-baseweb="select"] > div{{background:{surface};color:{text};border-color:{border}}}
[data-testid="stSelectbox"] [data-baseweb="select"] input,[data-testid="stMultiSelect"] [data-baseweb="select"] input{{color:{text}}}
[data-testid="stSelectbox"] [data-baseweb="select"] svg,[data-testid="stMultiSelect"] [data-baseweb="select"] svg{{fill:{text2}}}
[data-testid="stMultiSelect"] [data-baseweb="tag"]{{background:{accent};color:{on_accent}}}
[data-testid="stMultiSelect"] [data-baseweb="tag"] *{{color:{on_accent}}}
[data-testid="stMultiSelect"] [data-baseweb="tag"] svg{{fill:{on_accent}}}
[data-baseweb="popover"],[data-baseweb="popover"] > div,[data-baseweb="popover"] [data-baseweb="menu"],[data-baseweb="popover"] ul,[data-baseweb="popover"] [role="listbox"]{{background:{surface};color:{text}}}
[data-baseweb="popover"] li,[data-baseweb="popover"] [role="option"]{{background:{surface};color:{text}}}
[data-baseweb="popover"] li:hover,[data-baseweb="popover"] [role="option"]:hover,[data-baseweb="popover"] [role="option"][aria-selected="true"]{{background:{hover}}}
[data-baseweb="popover"] *{{color:inherit}}
/* Streamlit 1.59 的 selectbox 沒有 data-baseweb 屬性：控制項是 `role="group"`、開啟的清單是 `*VirtualDropdown`（真瀏覽器實測；上面 data-baseweb 規則對它不生效） */
[data-testid="stSelectbox"] [role="group"],[data-testid="stMultiSelect"] [role="group"]{{background:{surface};color:{text};border-color:{border}}}
[data-testid="stSelectbox"] [role="group"] *,[data-testid="stMultiSelect"] [role="group"] *{{color:inherit}}
[data-testid="stSelectbox"] [role="group"]:focus-within,[data-testid="stMultiSelect"] [role="group"]:focus-within{{border-color:{accent};box-shadow:0 0 0 1px {accent}}}
[data-testid="stSelectbox"] input::placeholder,[data-testid="stMultiSelect"] input::placeholder{{color:{text2};opacity:1}}
[data-testid$="VirtualDropdown"]{{background:{surface};color:{text};border:1px solid {border}}}
[data-testid$="VirtualDropdown"] [role="option"]{{background:{surface};color:{text}}}
[data-testid$="VirtualDropdown"] [role="option"]:hover,[data-testid$="VirtualDropdown"] [role="option"][aria-selected="true"]{{background:{hover}}}
[data-testid="stMainMenuPopover"]{{background:{surface};color:{text};border:1px solid {border}}}
[data-testid="stMainMenuPopover"] *{{color:inherit}}
[data-testid="stMainMenuPopover"] [data-testid^="stMainMenuItem"]:hover{{background:{hover}}}
[data-testid="stExpander"] details{{background:{surface};border-color:{border}}}
[data-testid="stExpander"] summary,[data-testid="stExpander"] summary *{{color:{text}}}
[data-testid="stMain"] [data-testid="stRadio"] label,[data-testid="stMain"] [data-testid="stRadio"] label *{{color:inherit}}
"""


def app_css() -> str:
    """覆寫 Streamlit theme 色（只在 ui_v3 頁面；理由見檔頭）：主內容淺色、側欄深藍；primary 單選點；expander 邊線。"""
    page, text, primary = v("color.page.bg"), v("color.text.primary"), v("color.primary")
    sb_bg, sb_bg2, sb_text = v("color.sidebar.bg"), v("color.sidebar.bg2"), v("color.sidebar.text")
    sb_border, sb_text2 = v("color.sidebar.border"), v("color.sidebar.text2")
    return f"""
body,.stApp,[data-testid="stApp"]{{background:{page};color:{text}}}
[data-testid="stHeader"]{{background:{page}}}
/* Streamlit 原生元件（單選標籤、markdown、expander…）各自帶 theme 的舊文字色；主區與頁首一律改為繼承，文字色單一來源＝`color.text.primary`。
   與後面同權重的 `.uv3-*` 色規則比來源順序（本段在最前面），所以 tone／label／note 的明確色不受影響。 */
[data-testid="stMain"],[data-testid="stMain"] *,[data-testid="stHeader"],[data-testid="stHeader"] *{{color:inherit}}
[data-testid="stSidebar"]{{background:{sb_bg};color:{sb_text};border-right:1px solid {sb_border}}}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]{{border-color:{sb_border}}}
/* D3② 補件（O c7476743386）：config.toml 的舊淡字色（四成透明度）使停用的「更新資料」鈕在明亮底只剩約 1.07:1；
   只在 ui_v3 樣式改用核准六映射內的側欄 text2（＝text.secondary 7.35:1），不動 config.toml、不加新色 */
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"],[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] *{{color:{sb_text2} !important}}
/* 側欄目前頁的連結字色：Streamlit 以 primary 衍生一個淡紫（舊 theme）→ 改回側欄文字色；「目前頁」由粗體＋左側色條表示，不靠這個顏色 */
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"],[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] *{{color:{sb_text}}}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover{{background:{sb_bg2}}}
/* 單選的圓點（原生控制項；config.toml 的 primaryColor／背景是舊值）：選取＝primary 實心；未選＝卡片邊線色的 1px 圓環＋卡面色內圈 */
[data-testid="stMain"] label[data-testid="stRadioOption"][data-selected="true"] > div > div > div:first-child{{background-color:{primary} !important}}
[data-testid="stMain"] label[data-testid="stRadioOption"]:not([data-selected="true"]) > div > div > div:first-child{{background-color:{v('color.card.border')} !important}}
[data-testid="stMain"] label[data-testid="stRadioOption"]:not([data-selected="true"]) > div > div > div:first-child > div{{background-color:{v('color.surface')} !important}}
[data-testid="stMain"] [data-testid="stExpander"] details{{border-color:{v('color.card.border')}}}
{dark_native_css()}"""

# -*- coding: utf-8 -*-
"""🔍 探索頁折疊列 `.fl-fold summary` 的觸控高度守衛（客戶 2026-12-09 核准；AI2 紀錄 #1435 c7550827860 第 1 項）。

核准內容（逐項、不外推）：手機（≤768px）有效觸控高度 ≥48 CSS px；桌機（>768px）維持 32px；不擴全站；尺寸標註代替線框。
本檔只量這兩個折疊列（「為什麼／來源／限制」「尚未取得」），**不量**其他元件、不處理 Streamlit 原生控制項。

資料：`tests/fixtures/ui_v3_fixtures/exp_lookup_fake.py` 的 FAKE 夾具（`FAKE-ZZC3A`；人造資料，不連任何來源、不讀私人資料）。
受測面：以真實 `exp_lookup._css()` 與 `lookup_card_html()` 組成靜態頁（不起 Streamlit）；⚠️ 靜態頁沒有 Streamlit 全域樣式，
本檔結果是「本機／CI Chromium＋真實頁 CSS＋合成夾具」，**不是** Cloud／真機驗證（那些仍 NOT VERIFIED）。

斷言：
- 390 與 768（含邊界）：兩個 summary 高度 ≥48；
- 769 與 1280：兩個 summary 高度＝32（桌機維持；防誤改全站）；
- 兩個 details 都存在（防假綠：結構或選擇器消失即紅）；
- 寬度 ≥44、不橫向溢出。
負控（突變）：拔掉 @media 規則 → 手機斷言必紅；把規則改成全寬度 48 → 桌機斷言必紅。

執行：pytest tests/ui_v3/test_ui_v3_exp_fold_touch_browser.py -q --noconftest -p no:cacheprovider（慢速測試；沿 `_ui_v2_chromium`）。
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
for _p in (str(_ROOT), str(_ROOT / "tests" / "ui_v2"), str(_ROOT / "tests" / "fixtures" / "ui_v3_fixtures"), str(_ROOT / "tests" / "fixtures")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

import _ui_v2_chromium  # noqa: E402  瀏覽器解析（CI 找不到要 fail）
import ui_v3_fixtures.exp_lookup_fake as fake  # noqa: E402
from ui_v3.adapters.exp_nav import load_exp_nav  # noqa: E402
from ui_v3.adapters.fund_lookup import lookup_fund  # noqa: E402
from ui_v3.pages import exp_lookup as page  # noqa: E402

pytestmark = pytest.mark.slow

_CODE = "FAKE-ZZC3A"               # 已證實無配息：會畫出兩個 .fl-fold（為什麼／來源／限制、尚未取得）
_MOBILE_WIDTHS = (390, 768)       # 768 是邊界：≤768 算手機（與頁首 S1 同一個斷點）
_DESKTOP_WIDTHS = (769, 1280)
_MOBILE_MIN_PX, _DESKTOP_PX = 48, 32

_MEASURE_JS = """
() => [...document.querySelectorAll('.fl-fold summary')].map(e => {
  const r = e.getBoundingClientRect();
  return {h: r.height, w: r.width, minH: getComputedStyle(e).minHeight, over: e.scrollWidth > e.clientWidth + 1};
})
"""


def _html(css_transform=None) -> str:
    view = lookup_fund(fake.make_loader(), _CODE)
    nav = load_exp_nav(fake.make_nav_loader(), _CODE)
    css = page._css()
    if css_transform is not None:
        css = css_transform(css)
    body = page.lookup_card_html(view, nav=nav)
    return f"<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'><body style='margin:0;padding:8px'>{css}{body}</body>"


def _measure(html: str, widths) -> dict:
    api = _ui_v2_chromium.import_sync_api()
    out: dict = {}
    with api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            for w in widths:
                ctx = browser.new_context(viewport={"width": w, "height": 844}, device_scale_factor=1, has_touch=w <= 768)
                pg = ctx.new_page()
                pg.set_content(html)
                out[w] = pg.evaluate(_MEASURE_JS)
                ctx.close()
        finally:
            browser.close()
    return out


def _mobile_violations(m: dict) -> list:
    bad = []
    for w, rows in m.items():
        if len(rows) != 2:
            bad.append((w, "折疊列數量不是 2", len(rows)))
        for i, r in enumerate(rows):
            if r["h"] < _MOBILE_MIN_PX - 0.5:
                bad.append((w, i, "手機高度 <48", round(r["h"], 1)))
            if r["w"] < 44 or r["over"]:
                bad.append((w, i, "寬度 <44 或溢出", round(r["w"], 1)))
    return bad


def _desktop_violations(m: dict) -> list:
    bad = []
    for w, rows in m.items():
        if len(rows) != 2:
            bad.append((w, "折疊列數量不是 2", len(rows)))
        for i, r in enumerate(rows):
            if abs(r["h"] - _DESKTOP_PX) > 0.5:
                bad.append((w, i, "桌機高度必須維持 32", round(r["h"], 1)))
    return bad


def test_fixture_card_has_exactly_two_folds():
    html = _html()
    assert len(re.findall(r'<details class="fl-fold"', html)) == 2, "假夾具卡必須恰有兩個折疊列（防假綠）"


def test_mobile_summary_touch_height_is_at_least_48px():
    m = _measure(_html(), _MOBILE_WIDTHS)
    assert not _mobile_violations(m), (_mobile_violations(m), m)


def test_desktop_summary_height_stays_32px():
    m = _measure(_html(), _DESKTOP_WIDTHS)
    assert not _desktop_violations(m), (_desktop_violations(m), m)


# ───────────────────────── 負控（變異驗證） ─────────────────────────
def _drop_media(css: str) -> str:
    return re.sub(r"@media[^{]*\{\s*\.fl-fold summary\{[^}]*\}\s*\}", "", css)


def _all_widths_48(css: str) -> str:
    return _drop_media(css).replace(".fl-fold summary{cursor:pointer;min-height:32px}", ".fl-fold summary{cursor:pointer;min-height:48px}")


def test_mutation_removing_the_media_rule_is_flagged_on_mobile():
    css_plain = _drop_media(page._css())
    assert css_plain != page._css(), "突變必須真的改到 CSS（@media 規則存在）"
    m = _measure(_html(_drop_media), _MOBILE_WIDTHS)
    assert _mobile_violations(m), m


def test_mutation_forcing_48px_everywhere_is_flagged_on_desktop():
    assert _all_widths_48(page._css()) != page._css()
    m = _measure(_html(_all_widths_48), _DESKTOP_WIDTHS)
    assert _desktop_violations(m), m

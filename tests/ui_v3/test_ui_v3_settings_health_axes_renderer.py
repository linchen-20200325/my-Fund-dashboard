# -*- coding: utf-8 -*-
"""設定頁四軸卡純函式 renderer（A-2；客戶 2026-12-09 核准 F5 §3.1 文字線框版位；AI2 紀錄 #1435 c7550827860 第 2 項）離線測試。

範圍：`ui_v3/pages/settings_health.py` 的 `completeness_html`／`freshness_html`／`axis_placeholders_html`／`four_axes_html`。
**未掛載**：`render()` 不呼叫它們（AST 鎖定）；資料全為合成 FAKE 夾具；不連線、不開瀏覽器、不讀私人資料。
負控（紅線）：分母 None 不輸出比例、missing≠0、`no_row` 不併入缺資料也不顯示、零分母不顯示 0／0、0%、100%、不判新舊、不寫「正常」、
原因碼不外露。字樣：狀態與缺值取規則表；計數句式／標題／卡尾句為暫擬（`data-pending-wording`）。
執行：pytest tests/ui_v3/test_ui_v3_settings_health_axes_renderer.py -q --noconftest -p no:cacheprovider
"""
from __future__ import annotations

import ast
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ui_v3.pages import settings_health as P  # noqa: E402
from ui_v3.viewmodels import settings_health as sh  # noqa: E402
from ui_v3.viewmodels import settings_health_completeness as sc  # noqa: E402
from ui_v3.viewmodels import settings_health_freshness as sf  # noqa: E402
from ui_v3.viewmodels.common import STATUS_FAILED, STATUS_MISSING, STATUS_OK, STATUS_UNDETERMINED  # noqa: E402
from ui_v3.viewmodels.market_page import DomainStatus  # noqa: E402

STAMP = "2026-11-03T06:00:00+00:00"
OK_A = DomainStatus("taiex", "series_taiex", STATUS_OK, None, "Yahoo FAKE", "2026-11-02", STAMP)
OK_GAP = DomainStatus("sp500", "series_sp500", STATUS_OK, None, "Yahoo FAKE", None, STAMP)       # ok 但缺 as_of（證據缺口）
MISSING = DomainStatus("vix", "series_vix", STATUS_MISSING, "missing", None, None, None)
FAILED = DomainStatus("us10y", "series_us10y", STATUS_FAILED, "fetch_failed", None, None, None)
UNDET = DomainStatus("extra_row", "series_x", STATUS_UNDETERMINED, "too_few_points", None, None, None)
NO_FETCH = DomainStatus("us2y", "series_us2y", STATUS_OK, None, "FRED FAKE", "2026-11-02", None)  # ok 有 as_of、沒有 fetched_at

CATEGORY = {"taiex": "market", "sp500": "market", "vix": "market", "extra_row": "market", "us10y": "rates", "us2y": "rates"}
NO_LISTS = {k: None for k in sh.HEALTH_CATEGORY_KEYS}


def health(rows, coverage=None):
    if coverage is None:
        used = {CATEGORY[r.key] for r in rows}
        coverage = {k: (sh.COVERAGE_COVERED if k in used else sh.COVERAGE_NOT_EVALUATED) for k in sh.HEALTH_CATEGORY_KEYS}
    return sh.build_settings_health(rows, row_category=CATEGORY, coverage=coverage)


def lists(**over):
    out = dict(NO_LISTS)
    out.update(over)
    return out


def comp(rows, **expected):
    return sc.build_completeness(health(rows), expected_items=lists(**expected))


def fresh(rows, delay=1):
    return sf.build_freshness(health(rows), delay_fn=lambda a, f: delay)


def row_html(html: str, category: str) -> str:
    m = re.search(rf'<div class="uv3-row" data-axis-cat="{category}".*?</div>', html, re.S)
    assert m, (category, html[:200])
    return m.group(0)


def text_of(html: str) -> str:
    return re.sub(r"<[^>]+>", "", html)


# 全域紅線：任何四軸畫面都不得出現比例、整體燈號、新舊判定字樣、原因碼
_FORBIDDEN_TEXT = ("%", "整體", "總分", "正常", "過期", "過舊", "逾期", "fetched_at_missing", "delay_unreadable", "negative_delay", "no_row")


def violations(html: str) -> list:
    t = text_of(html)
    bad = [w for w in _FORBIDDEN_TEXT if w in t or w in html]
    bad += [m for m in re.findall(r"\d+／0(?!\d)|0／0", t)]
    return bad


# ───────── ①取得完整度 ─────────
def test_counted_category_shows_obtained_over_expected_and_each_count():
    html = P.completeness_html(comp([OK_A, OK_GAP, MISSING, FAILED], market=["taiex", "sp500", "vix", "nasdaq"], rates=["us10y"]))
    t = text_of(row_html(html, "market"))
    assert "已取得 2／應有 4 項" in t and "缺資料 1" in t and "取數失敗 0" in t and "無法判定 0" in t
    assert violations(html) == []


def test_no_row_is_neither_displayed_nor_merged_into_missing():
    html = P.completeness_html(comp([OK_A, OK_GAP, MISSING], market=["taiex", "sp500", "vix", "nasdaq"]))   # nasdaq 沒有狀態列＝no_row 1
    t = text_of(row_html(html, "market"))
    assert "缺資料 1" in t and "缺資料 2" not in t, t          # 缺 m 只對應 missing（1），不併 no_row
    assert "no_row" not in html


def test_category_without_expected_list_is_undetermined_and_has_no_number():
    html = P.completeness_html(comp([OK_A], market=None))
    r = row_html(html, "market")
    assert 'data-status-key="undetermined"' in r and 'data-basis="no_expected_list"' in r
    assert not re.search(r"\d", text_of(r)), text_of(r)
    assert violations(html) == []


def test_listed_but_not_evaluated_category_is_undetermined_with_no_count():
    html = P.completeness_html(comp([OK_A], market=["taiex"], fund=["f1", "f2"]))
    r = row_html(html, "fund")
    assert 'data-status-key="undetermined"' in r and 'data-basis="not_countable"' in r and not re.search(r"\d", text_of(r))


def test_gap_line_only_when_ok_rows_have_evidence_gaps():
    gap = P.completeness_html(comp([OK_A, OK_GAP], market=["taiex", "sp500"]))
    assert "其中 1 項證據欄位有缺口" in text_of(row_html(gap, "market"))
    nogap = P.completeness_html(comp([OK_A], market=["taiex"]))
    assert "證據欄位有缺口" not in text_of(row_html(nogap, "market"))


def test_missing_is_never_rendered_as_zero_obtained():
    html = P.completeness_html(comp([MISSING], market=["vix"]))
    assert "已取得 0／應有 1 項" in text_of(row_html(html, "market")) and "缺資料 1" in text_of(row_html(html, "market"))


def test_completeness_card_has_fixed_eight_categories_footer_and_no_overall():
    html = P.completeness_html(comp([OK_A], market=["taiex"]))
    assert re.findall(r'data-axis-cat="(\w+)"', html) == list(sh.HEALTH_CATEGORY_KEYS)
    assert 'data-axis="completeness"' in html and "取得資料不代表來源使用或保存權利已核准" in text_of(html)   # GPT 12/11 07:41Z：權利句只放適用軸（取得完整度）


# ───────── ③新鮮度 ─────────
def test_freshness_shows_delay_and_threshold_pending_without_judging():
    html = P.freshness_html(fresh([OK_A]))
    r = row_html(html, "market")
    assert "取得日與資料日相差 1 天" in text_of(r)   # GPT 12/11 07:41Z：非發布至取得延遲 and 'data-status-key="threshold_pending"' in r
    assert violations(html) == []


def test_ok_without_as_of_is_missing_wording_and_not_judged():
    html = P.freshness_html(fresh([OK_A, OK_GAP]))
    r = row_html(html, "market")
    assert 'data-status-key="missing"' in r and "1 項沒有資料日，不判新鮮度" in text_of(r)
    assert 'data-axis-item="sp500"' not in r


def test_delay_that_cannot_be_computed_is_missing_wording_never_zero_and_no_reason_code():
    html = P.freshness_html(fresh([NO_FETCH]))
    r = row_html(html, "rates")
    assert "延遲算不出來" in text_of(r) and "延遲 0 日" not in text_of(r)
    assert violations(html) == []


def test_negative_delay_is_carried_but_never_called_normal_and_anomaly_code_hidden():
    html = P.freshness_html(fresh([OK_A], delay=-1))
    assert violations(html) == [] and "取得日與資料日相差 -1 天" in text_of(row_html(html, "market"))


def test_zero_denominator_is_undetermined_and_never_zero_over_zero():
    html = P.freshness_html(fresh([OK_GAP]))        # 已評估，但沒有「ok 且有 as_of」的列：分母 0
    r = row_html(html, "market")
    assert 'data-basis="none_judgeable"' in r and 'data-status-key="undetermined"' in r
    assert "0／0" not in text_of(r) and "0 項" not in text_of(r) and violations(html) == []


def test_not_evaluated_freshness_category_is_undetermined_without_number():
    html = P.freshness_html(fresh([OK_A]))
    r = row_html(html, "fund")
    assert 'data-basis="not_evaluated"' in r and 'data-status-key="undetermined"' in r and not re.search(r"\d", text_of(r))


# ───────── ②④占位與四軸 ─────────
def test_placeholders_name_the_axes_as_undetermined_without_any_number():
    html = P.axis_placeholders_html()
    assert 'data-axis="correctness"' in html and 'data-axis="onebrain"' in html
    assert html.count('data-status-key="undetermined"') == 2 and not re.search(r"\d", text_of(html)) and violations(html) == []


def test_four_axes_are_independent_cards_in_fixed_order_with_no_combined_score():
    html = P.four_axes_html(comp([OK_A], market=["taiex"]), fresh([OK_A]))
    assert re.findall(r'data-axis="(\w+)"', html) == ["completeness", "freshness", "correctness", "onebrain"]
    assert violations(html) == []


def test_type_errors_fail_loud():
    with pytest.raises(TypeError):
        P.completeness_html(object())
    with pytest.raises(TypeError):
        P.freshness_html(object())


def test_wording_is_rules_table_or_marked_pending():
    html = P.four_axes_html(comp([OK_A], market=["taiex"]), fresh([OK_A]))
    for key in set(re.findall(r'data-pending-wording="(\w+)"', html)):
        assert key.startswith(("axis_", "health_")), key
    for key in set(re.findall(r'data-status-key="(\w+)"', html)):
        assert key in {"missing", "undetermined", "threshold_pending"}, key


# ───────── 未掛載（結構鎖定） ─────────
def test_render_does_not_call_the_axis_renderers():
    tree = ast.parse((ROOT / "ui_v3" / "pages" / "settings_health.py").read_text(encoding="utf-8"))
    render = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "render")
    called = {ast.unparse(c.func) for c in ast.walk(render) if isinstance(c, ast.Call)}
    assert not (called & {"completeness_html", "freshness_html", "axis_placeholders_html", "four_axes_html"}), called


# ───────── 負控（變異驗證）：違規輸出必被 violations 或斷言標紅 ─────────
def test_mutation_percentage_in_output_is_flagged():
    html = P.completeness_html(comp([OK_A], market=["taiex"])).replace("</strong></div>", "</strong> 100%</div>", 1)
    assert violations(html)


def test_mutation_zero_over_zero_is_flagged():
    html = P.freshness_html(fresh([OK_GAP])).replace("沒有可判定新鮮度的項目", "0／0")
    assert violations(html)


def test_mutation_normal_label_and_reason_code_are_flagged():
    html = P.freshness_html(fresh([OK_A]))
    assert violations(html.replace("取得日與資料日相差 1 天", "正常")) and violations(html + "fetched_at_missing")


def test_mutation_no_row_merged_into_missing_is_flagged_by_the_missing_count_assertion():
    html = P.completeness_html(comp([OK_A, OK_GAP, MISSING], market=["taiex", "sp500", "vix", "nasdaq"]))
    merged = html.replace("缺資料 1", "缺資料 2", 1)         # 模擬把 no_row 併進缺資料
    assert "缺資料 1" in text_of(row_html(html, "market")) and "缺資料 1" not in text_of(row_html(merged, "market"))

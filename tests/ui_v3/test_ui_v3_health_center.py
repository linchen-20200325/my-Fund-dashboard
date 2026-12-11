# -*- coding: utf-8 -*-
"""資料健康中心集中化（客戶 2026-12-11 糾偏）：四軸①②③④各自獨立卡、無快照同架構＋未評、局部快照不冒全站、篩選本地、診斷預設收合。
只用合成 fixture；不取真資料。字樣來自規則表（GPT 核准）或 pending（Copy 待核）。"""
from __future__ import annotations

import re

import pytest

pytest.importorskip("streamlit.testing.v1")

from test_ui_v3_settings_health_page import FOUR_ROWS, Env, health_rows, md
from ui_v3.adapters.settings_health_center import build_center
from ui_v3.pages import settings_health as page
from ui_v3.viewmodels import preview_wording as W
from ui_v3.viewmodels import settings_health as vm

_AXIS_RE = re.compile(r'data-health="axis" data-axis="([a-z_]+)"')
_BAD = re.compile(r"0/0|\b100\s*%|\b0\s*%|總健康分|整體健康|全站健康")


def _axes(text):
    return tuple(_AXIS_RE.findall(text))


def test_axes_order_and_independence_without_snapshot(monkeypatch):
    env = Env(monkeypatch)
    at = env.session()
    env.visit(at, "set")
    assert not at.exception
    text = md(at)
    assert _axes(text) == ("completeness", "correctness", "freshness", "onebrain")   # ①②③④ 順序固定、各自一張卡
    assert env.calls == 0                                                            # 不自動取數、不要求先開市場
    assert W.text("hc_not_evaluated") in text and W.text("axis_no_list") in text      # 分母未定：不造比例
    assert not _BAD.search(re.sub(r"<style>.*?</style>", "", text, flags=re.S))       # 不造 0%／100%／0/0／總分


def test_partial_snapshot_labels_scope_and_keeps_axes(monkeypatch):
    env = Env(monkeypatch, rows=FOUR_ROWS)
    at = env.session()
    env.visit(at, "mkt")
    env.visit(at, "set")
    text = md(at)
    assert W.text("hc_partial_scope") in text                                        # 不冒全站
    assert _axes(text) == ("completeness", "correctness", "freshness", "onebrain")
    assert len(health_rows(at)) == len(FOUR_ROWS)


def test_filter_rows_is_local_and_validated():
    c = build_center(None)
    assert page.filter_rows(c.health, (), ()) == ()
    with pytest.raises(ValueError):
        page.filter_rows(c.health, ("nope",), ())
    with pytest.raises(ValueError):
        page.filter_rows(c.health, (), ("nope",))


def test_filter_by_state_and_category_with_snapshot(monkeypatch):
    env = Env(monkeypatch, rows=FOUR_ROWS)
    at = env.session()
    env.visit(at, "mkt")
    env.visit(at, "set")
    base = len(health_rows(at))
    at.multiselect(key=page.FILTER_STATE_KEY).set_value([vm.STATE_FAILED]).run()
    assert not at.exception and 0 < len(health_rows(at)) < base                      # 狀態過濾只留失敗列
    assert env.calls == 1                                                            # 過濾不取數
    at.multiselect(key=page.FILTER_CAT_KEY).set_value(["fund"]).run()
    assert W.text("hc_filter_none") in md(at) or W.text("hc_not_evaluated") in md(at)  # 無列誠實空態，不寫 0 筆
    assert "0 筆" not in md(at)


def test_diagnostics_collapsed_and_code_only(monkeypatch):
    env = Env(monkeypatch, rows=FOUR_ROWS)
    at = env.session()
    env.visit(at, "mkt")
    env.visit(at, "set")
    assert not at.exception
    assert [e.proto.expanded for e in at.expander if e.label == W.text("hc_diag_title")] == [False]
    text = md(at)
    assert "Traceback" not in text and "Exception" not in text


def test_log_zone_declared_not_wired(monkeypatch):
    env = Env(monkeypatch)
    at = env.session()
    env.visit(at, "set")
    text = md(at)
    assert W.text("zone_log_empty") in text and "尚無紀錄" not in text                # 未接明示、不造假紀錄


def test_mutant_page_dropping_axis_is_caught():
    c = build_center(None)
    html = page.ordered_axes_html(c.completeness, c.freshness)
    assert _axes(html) == ("completeness", "correctness", "freshness", "onebrain")
    assert _axes(html.replace('data-axis="correctness"', 'data-axis="x"')) != _axes(html)


def test_correctness_and_onebrain_cards_show_population_undefined_not_numbers():
    """P1 候選純函式接入：母集未定＝population_undefined → 「無法判定」＋「應取得項目尚未確定，無法計算比例」；沒有任何計數／比例。"""
    c = build_center(None)
    assert c.correctness.basis == "population_undefined" and c.onebrain.basis == "population_undefined"
    assert c.correctness.denominator is None and c.onebrain.demand_total is None and c.onebrain.analyzed is None
    html = page.ordered_axes_html(c.completeness, c.freshness, c.correctness, c.onebrain)
    for axis in ("correctness", "onebrain"):
        card = html[html.index(f'data-axis="{axis}"'):]
        card = card[:card.index("</div></div>") + 12]
        assert 'data-basis="population_undefined"' in card and W.text("axis_no_list") in card
        assert not re.search(r"\d", re.sub(r"<[^>]+>", "", card))                       # 卡內沒有任何數字


def test_center_model_rejects_wrong_axis_types():
    from ui_v3.viewmodels.settings_health_center import CenterModel
    c = build_center(None)
    with pytest.raises(TypeError):
        CenterModel(c.health, c.completeness, c.freshness, False, object(), c.onebrain)


def test_published_time_is_separate_and_never_backfilled_from_fetched(monkeypatch):
    """雙案發布契約（B1 c7612110717）：觀測日／發布（可得）時點／取得時點分開；發布時點無已核來源＝「無法判定」，不以取得時間回填。"""
    env = Env(monkeypatch, rows=FOUR_ROWS)
    at = env.session()
    env.visit(at, "mkt")
    env.visit(at, "set")
    text = md(at)
    n = len(health_rows(at))
    assert text.count('data-published="undetermined"') == n and n == len(FOUR_ROWS)
    assert W.text("health_field_published") in text and W.text("axis_freshness_fields_note") in text
    block = text[text.index('data-health="freshness-fields"'):][:300]
    assert "TTL" not in re.sub(r"<[^>]+>", "", block)                                       # 快取期限不當作新鮮度


def test_published_line_is_independent_of_fetched_at():
    """有取得時間的列，發布時點仍是「無法判定」（不隨 fetched_at 變）；負控：把發布時點換成取得時間的實作會被抓到。"""
    src = open(page.__file__, encoding="utf-8").read()
    seg = src[src.index('data-published="undetermined"'):][:260]
    assert "fetched" not in seg and "as_of" not in seg                                     # 發布時點那行不讀任何取得／觀測欄位


def test_reason_groups_are_separate_and_not_authorization_claims():
    """GPT 12/11：calendar_not_covering≠publish_rule_unverified；restricted_source_isolated≠source_rights_unverified；隔離只是狀態。"""
    from ui_v3.viewmodels import settings_health_center as hc
    assert hc.published_reason() == "publish_rule_unverified"
    assert hc.published_reason(rule_verified=True, calendar_covers=False) == "calendar_not_covering"
    assert hc.published_reason(rule_verified=True, calendar_covers=True) == ""
    assert hc.rights_reason("restricted_source_isolated") == "restricted_source_isolated"
    assert hc.rights_reason(None) == "source_rights_unverified" and hc.rights_reason("fetch_failed") == "source_rights_unverified"
    assert not set(hc.PUBLISH_REASONS) & set(hc.RIGHTS_REASONS) and len(set(hc.PUBLISH_REASONS + hc.RIGHTS_REASONS)) == 4


def test_row_carries_both_reason_attributes_and_no_authorization_text(monkeypatch):
    env = Env(monkeypatch, rows=FOUR_ROWS)
    at = env.session()
    env.visit(at, "mkt")
    env.visit(at, "set")
    text = md(at)
    assert text.count('data-published-reason="publish_rule_unverified"') == len(FOUR_ROWS)
    assert text.count('data-rights-reason="source_rights_unverified"') == len(FOUR_ROWS)
    visible = re.sub(r"<[^>]+>", "", re.sub(r"<style>.*?</style>", "", text, flags=re.S))
    assert not re.search(r"(?<!不代表)已授權|未授權|已取得授權", visible)                 # 隔離是狀態；只有既有否定句「不代表已授權」

# -*- coding: utf-8 -*-
"""💼 持有頁骨架（v3.1 線框，SSOT issue 1296 留言 7610185640，GPT 已核）：A50「級別」欄三態＋第三層「完整判斷依據」（預設收合、值停用）。純 HTML，無 Streamlit。

級別唯一 SSOT＝`shared.policy_tier.resolve_tier`；純 UI 層只認上游已解出的 core／satellite，其餘一律「未定」（不退回 is_core、不依名稱猜）。
"""
from __future__ import annotations

import re

import pytest

import assets_page_support as sup
from shared import policy_tier
from ui_v3.adapters.assets_page import TIER_FIELD, build_assets_page
from ui_v3.pages import assets
from ui_v3.viewmodels import assets_preview_wording as AW


def _page(tiers):
    holdings = [sup.fake_holding(i + 1, ccy="TWD") for i in range(len(tiers))]
    for h, t in zip(holdings, tiers):
        h[TIER_FIELD] = t
    return build_assets_page(sup.fake_result(evidence=sup.fake_evidence(holdings=holdings)))


def _txt(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


@pytest.mark.parametrize("raw_fund,expected", [
    ({"policy_tier": "core"}, "tier_core"), ({"policy_tier": "satellite"}, "tier_satellite"),
    ({"policy_tier": None, "is_core": True}, "tier_core"), ({"policy_tier": "", "is_core": False}, "tier_satellite"),
    ({}, "tier_undefined"), ({"policy_tier": "foo"}, "tier_undefined"), ({"policy_tier": 123, "is_core": True}, "tier_undefined"),
])
def test_tier_cell_equals_resolve_tier_three_states(raw_fund, expected):
    """上游以 resolve_tier 解出 → 純 UI 層顯示三態；髒值（foo／123）＝未定，不退回 is_core 猜成核心。"""
    resolved = policy_tier.resolve_tier(raw_fund)
    html = assets.page_html(_page([resolved]))
    assert f'data-pending-wording="{expected}"' in html
    for other in {"tier_core", "tier_satellite", "tier_undefined"} - {expected}:
        assert f'data-pending-wording="{other}"' not in html


def test_unresolved_or_missing_tier_is_undefined_never_satellite():
    """沒有解析過的值（None、缺、原始中文別名、大小寫別名）一律未定；不得壓成衛星。"""
    html = assets.page_html(_page([None, "核心", "Core", "衛星"]))
    assert html.count('data-pending-wording="tier_undefined"') == 4 and "tier_satellite" not in html and "tier_core" not in html


def test_tier_column_label_and_note_present_and_no_tier_means_no_note():
    html = assets.page_html(_page(["core"]))
    assert 'data-pending-wording="a50_col_policy_tier"' in html and 'data-a50="tier-note"' in html
    assert "級別依帳本設定；未設定顯示未定" in _txt(html)


def test_tier_is_not_missing_state_and_wording_keys_cover_three_states():
    assert set(AW.TIER_WORDING_KEYS) == {"core", "satellite", "undefined"}
    assert AW.preview_wording("tier_undefined").text == "⬜ 未定"
    assert "◇ 資料未備" not in _txt(assets.page_html(_page(["core"])).split('data-block="judgement"')[0].split('data-block="a50"')[1])


def test_judgement_layer_is_collapsed_independent_details_between_a50_and_a60():
    html = assets.page_html(_page(["core", None]))
    a50, jud, a60 = html.index('data-block="a50"'), html.index('data-block="judgement"'), html.index('data-block="a60"')
    assert a50 < jud < a60
    tag = re.search(r'<details[^>]*data-block="judgement"[^>]*>', html).group(0)
    assert " open" not in tag and "data-first-screen" not in tag      # 預設收合、不標首屏
    body = html.split('data-block="judgement"')[1].split("</details>")[0]
    assert "<details" not in body                                      # 不巢狀


def test_judgement_values_disabled_no_numbers_no_scores_no_holding_id():
    html = assets.page_html(_page(["core", "satellite"]))
    body = html.split('data-block="judgement"')[1].split('data-block="a60"')[0]
    t = _txt(body)
    assert "無法判定" in t and "計算口徑未核准，暫不提供數值" in t and "資料未備" in t
    assert not re.search(r"\d+(\.\d+)?\s*%|\bpp\b\s*[+-]?\d|總分|健康|建議|再平衡|偏離", t)
    assert "holding_id" not in body and 'data-holding' not in body
    assert body.count('data-j="holding"') == 2
    assert all(k in body for k in ('data-j-class="j_fund_class"', 'data-j-class="j_fund_class_sys"', 'data-j-class="j_fund_class_raw"'))
    assert "\n\n" not in body                                          # 不產生 HTML 空行（會截斷 Markdown 區塊）


def test_judgement_layer_absent_without_holding_rows():
    """沒有持倉列（未接線、完整無列、失敗…）：不畫第三層（不冒充來源狀態、不寫資料未備、不寫持倉 0）。"""
    for result in (sup.complete_no_rows_result(), sup.no_active_result(), sup.read_failed_result()):
        model = build_assets_page(result)
        assert assets.judgement_html(model.a50) == "" and 'data-block="judgement"' not in assets.page_html(model)

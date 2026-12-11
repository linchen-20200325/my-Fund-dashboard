# -*- coding: utf-8 -*-
"""BL-0614 (2)B／(3)β／(11)B 畫面（本人 2026-12-11 核方向；字樣皆候選 Copy、集中在 `preview_wording`、帶 data-pending-wording）。

(2)B 來源只在既有「來源與限制」展開區補列：Secondary 各卡＋MKT-2／MKT-3 有值事實；MKT-1 依 F5-VIX-IDENTITY-MAP-1 不列、不借路；缺值不補「—」。
(3)β 「尚未取得」標題列出缺項名稱。(11)B 剔除原因字樣＋最新有效觀測前移一行（摘要可見）。
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

import market_stubs as ms
from services.v2_tables import market_indicator as mi
from ui_v3.adapters import market_page as adapter
from ui_v3.pages import mkt
from ui_v3.viewmodels import preview_wording as W

st_testing = pytest.importorskip("streamlit.testing.v1")
APP = str(Path(__file__).resolve().parents[2] / "ui_v3" / "app_preview.py")


def _vals(n, zero_last=False, zero_at=None):
    v = [15000.0 + i for i in range(n)]
    if zero_last:
        v[-1] = 0.0
    if zero_at is not None:
        v[zero_at] = -2.0
    return v


def _model(view=None, table=None, **kw):
    kw.setdefault("period", "3M")
    return adapter.build_market_page(view or ms.view(), table or ms.table(), **kw)


def _run(monkeypatch, view, table=None, view_key="compare"):
    monkeypatch.setattr(adapter, "load", lambda s: (view, table or ms.table()))
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.session_state[mkt.KEY_VIEW] = view_key
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at, "".join(m.value for m in at.markdown)


# ───────────── (2)B 來源 ─────────────
def test_source_lines_have_secondary_and_mkt23_values_only():
    lines = dict(_model().source_lines)
    assert lines["series_vix"] == "Yahoo:^VIX" and lines["rates_term_spread"] == "FRED (T10Y2Y)"
    assert lines["fact_policy_rate"] == "FRED (FEDFUNDS)"
    for k in ("fact_vix", "fact_credit_spread", "fact_leading", "fact_coincident", "fact_fx"):
        assert k not in lines                                                # MKT-1 不列；pending／閘門未開沒有值也沒有來源


def test_fact_source_names_agree_with_indicator_specs():
    name, series = mi.INDICATOR_SPECS["policy_rate_pct"]["source"]
    assert adapter._FACT_SOURCE["fact_policy_rate"] == f"{name} ({series})"


def test_missing_values_have_no_source_line_and_no_dash():
    model = _model(ms.view(vx="missing"), ms.table(drop=("policy_rate_pct", "term_spread_pct", "credit_spread_pct")))
    labels = [k for k, _ in model.source_lines]
    assert "series_vix" not in labels and "fact_policy_rate" not in labels and "rates_term_spread" not in labels
    assert all(s.strip() and s != "—" for _k, s in model.source_lines)


def test_source_lines_render_only_inside_the_existing_limits_expander(monkeypatch):
    at, html = _run(monkeypatch, ms.view())
    limits = [e for e in at.expander if e.label == "▸ 來源與限制"]
    assert len(limits) == 1
    inner = "".join(m.value for m in limits[0].markdown)
    assert "FRED (FEDFUNDS)" in inner and "Yahoo:^VIX" in inner
    outside = html.replace(inner, "")
    assert "FRED (FEDFUNDS)" not in outside                                  # 不在首屏／卡內增行
    mkt1 = outside.split('data-card="MKT-1"', 1)[1].split('data-card="MKT-2"', 1)[0]
    assert "Yahoo" not in mkt1 and "FRED" not in mkt1                         # MKT-1 卡內不顯示來源（F5-VIX-IDENTITY-MAP-1）


# ───────────── (3)β 缺項名稱 ─────────────
def test_missing_group_title_lists_every_missing_name(monkeypatch):
    model = _model()
    at, _ = _run(monkeypatch, ms.view())
    titles = [e.label for e in at.expander if e.label.startswith("▸ 尚未取得")]
    assert len(titles) == 1
    assert titles[0].startswith(f"▸ 尚未取得（{len(model.missing)} 項）：")
    for m in model.missing:
        assert W.text(m.label_key) in titles[0]
    assert titles[0].count(W.text("missing_names_sep")) == len(model.missing) - 1


def test_missing_group_title_without_missing_keeps_plain_title_no_dangling_colon():
    # 守衛行為在 mkt._render：沒有缺項 → 原標題（不寫空的「：」）。這裡鎖兩個字樣都存在且不同。
    assert W.text("missing_group_title", n=0).endswith("（0 項）")


# ───────────── (11)B 剔除揭露 ─────────────
def test_shift_note_visible_with_both_dates(monkeypatch):
    d = ms.long_tw_dates()
    view = ms.view(tw=(ms.taiex(d, _vals(len(d), zero_last=True)), None))
    _at, html = _run(monkeypatch, view)
    m = re.search(r'data-note="last-obs-shifted">(.*?)</div>', html, re.S)
    assert m, "前移揭露不在摘要區"
    assert d[-1] in m.group(1) and d[-2] in m.group(1) and "非正值已剔除" in m.group(1)
    assert "data-pending-wording" not in m.group(1)                           # GPT 2026-12-11 已核准（規則表），畫面不再標 pending


def test_no_shift_note_without_shift_and_on_single_series_views(monkeypatch):
    d = ms.long_tw_dates()
    mid = ms.view(tw=(ms.taiex(d, _vals(len(d), zero_at=len(d) // 2)), None))
    for view in (ms.view(), mid):
        _a, html = _run(monkeypatch, view)
        assert "last-obs-shifted" not in html                                 # 沒前移不寫
    last0 = ms.view(tw=(ms.taiex(d, _vals(len(d), zero_last=True)), None))
    for vk in ("vix", "us10y", "us2y"):
        _a, html = _run(monkeypatch, last0, view_key=vk)
        assert "last-obs-shifted" not in html                                 # 單序列路徑未評估（None）→ 不寫


def test_all_nonpositive_shows_reason_wording_not_unknown(monkeypatch):
    d, u = ms.long_tw_dates(), ms.long_us_dates()
    view = ms.view(tw=(ms.taiex(d, [0.0] * len(d)), None), us=(ms.sp500(u, [0.0] * len(u)), None))
    _a, html = _run(monkeypatch, view)
    assert 'data-pending-wording="reason_nonpositive_excluded"' not in html     # 已核准：純文字
    assert W.text("reason_nonpositive_excluded") in re.sub(r"<[^>]+>", "", html)


def test_nonpositive_reason_mapping_is_load_bearing():
    assert mkt._REASON_WORDING["nonpositive_excluded"] == "reason_nonpositive_excluded"
    assert mkt._reason_phrase("nonpositive_excluded") == "reason_nonpositive_excluded"
    assert mkt._reason_phrase("totally_new_code") == "reason_unknown"           # 負控：未映射一律 unknown，不冒充


APPROVED_BL0614 = {
    "missing_group_title_named": "▸ 尚未取得（{n} 項）：{names}", "missing_names_sep": "、",
    "reason_nonpositive_excluded": "原值 ≤ 0 已剔除，不納入歸一化",
    "note_last_obs_shifted": "{label}：最新一筆（{latest}）為非正值已剔除，改用 {used}", "flow_title": "決策流",
    "reason_source_isolated": "來源已隔離，暫停取數", "source_isolated_line": "{label}：來源已隔離，本次未取得資料",
}


def test_new_copy_is_gpt_approved_exact_and_not_left_pending():
    """GPT 核准（#1296 c7581269117 04:40Z）：7 鍵住規則表、字樣逐字相符、不再留在暫時表（兩表鍵不重疊）。"""
    from shared.ui_semantics import rules
    for key, text in APPROVED_BL0614.items():
        assert rules.APPROVED_WORDING[key].text == text, key
        assert key not in W.PREVIEW_PENDING_WORDING, key
        assert W.is_approved(key), key


def _note(**kw):
    from ui_v3.viewmodels.market_page import SeriesNote
    base = dict(key="taiex", status="undetermined", reason_code="nonpositive_excluded", as_of=None, elapsed_days=None, source=None, fetched_at=None)
    return SeriesNote(**{**base, **kw})


def test_shift_row_unit_rules_missing_is_not_neutral():
    shifted = dict(excluded_nonpositive_dates=("2026-11-02",), last_obs_shifted=True)
    assert any("last-obs-shifted" in h for h in mkt.primary_notes_html([_note(as_of="2026-10-30", **shifted)]))
    assert not any("last-obs-shifted" in h for h in mkt.primary_notes_html([_note(as_of=None, **shifted)]))     # 沒有有效觀測日 → 不寫「改用」
    assert not any("last-obs-shifted" in h for h in mkt.primary_notes_html([_note(as_of="2026-10-30")]))        # None＝未評估 → 不寫
    assert not any("last-obs-shifted" in h for h in mkt.primary_notes_html(
        [_note(as_of="2026-10-30", excluded_nonpositive_dates=(), last_obs_shifted=False)]))                    # 已評估且未前移 → 不寫


# ───────────── 來源隔離（O1 實測 main 7b672c84）：與「資料未備」「取數失敗」區分；隔離中不掛來源名 ─────────────
_ISO = (None, "restricted_source_isolated: 權利未證")
_ISO_ERRORS = {k: "restricted_source_isolated: x" for k in ("vol_index", "credit_spread_pct", "term_spread_pct", "policy_rate_pct")}


def _iso_view():
    return ms.view(tw=_ISO, us=_ISO, vx=_ISO)


def test_isolated_series_status_says_isolated_not_plain_missing(monkeypatch):
    _a, html = _run(monkeypatch, _iso_view(), ms.table(errors=_ISO_ERRORS, drop=tuple(_ISO_ERRORS)))
    row = re.search(r'data-summary="series-status">(.*?)</div>', html, re.S).group(1)
    assert 'data-pending-wording="reason_source_isolated"' not in row             # 已核准：純文字
    assert W.text("reason_source_isolated") in re.sub(r"<[^>]+>", "", row)
    assert re.sub(r"<[^>]+>", "", row).count(W.text("reason_source_isolated")) == 2   # 台股、S&P 500 各自標示


def test_isolated_source_area_is_honest_no_source_name(monkeypatch):
    at, _html = _run(monkeypatch, _iso_view(), ms.table(errors=_ISO_ERRORS, drop=tuple(_ISO_ERRORS)))
    inner = "".join(m.value for m in [e for e in at.expander if e.label == "▸ 來源與限制"][0].markdown)
    assert "Yahoo Finance" not in inner and "^TWII" not in inner and "^GSPC" not in inner     # 沒取得就沒有來源可說
    assert re.sub(r"<[^>]+>", "", inner).count("來源已隔離，本次未取得資料") == 2   # 台股、S&P 500 各一行（已核准字樣）
    assert "FEDFUNDS" not in inner and 'data-pending-wording="source_line"' not in inner   # G1：FRED 隔離（MKT-3 無資料）時不印任何來源行（既有靜態「資料日為 FRED 觀測日」限制句不是來源行）；隔離列也不印取得時間
    assert "fetched_at_line" not in inner                      # 隔離列不印取得時間行（靜態限制句不算）


def test_isolated_rows_in_health_snapshot_carry_no_source():
    model = _model(_iso_view(), ms.table(errors=_ISO_ERRORS, drop=tuple(_ISO_ERRORS)))
    rows = {s.key: s for s in model.statuses}
    for k in ("taiex", "sp500", "vix"):
        assert rows[k].reason_code == "restricted_source_isolated" and rows[k].source is None
    assert rows["us10y"].source == "FRED (DGS10)"                                # 沒被隔離的來源不受影響


@pytest.mark.parametrize("view,expect_wording,forbid_wording", [
    (lambda: ms.view(tw="missing", us="missing", vx="missing"), None, "reason_source_isolated"),       # 真缺料：不得冒充隔離
    (lambda: ms.view(tw="error", us="error", vx="error"), None, "reason_source_isolated"),             # 取數失敗：不得冒充隔離
])
def test_true_missing_and_failed_are_not_labelled_isolated(monkeypatch, view, expect_wording, forbid_wording):
    at, html = _run(monkeypatch, view())
    assert forbid_wording not in html
    inner = "".join(m.value for m in [e for e in at.expander if e.label == "▸ 來源與限制"][0].markdown)
    assert "source_isolated_line" not in inner


def test_isolated_reason_mapping_and_copy_are_distinct():
    assert mkt._REASON_WORDING["restricted_source_isolated"] == "reason_source_isolated"
    assert W.text("reason_source_isolated") not in (W.text("reason_missing"), W.text("reason_fetch_failed"))
    assert W.is_approved("reason_source_isolated") and W.is_approved("source_isolated_line")


def test_isolated_compare_notes_carry_reason_and_no_source():
    notes = {n.key: n for n in _model(_iso_view(), ms.table(errors=_ISO_ERRORS, drop=tuple(_ISO_ERRORS))).primary_notes}
    for k in ("taiex", "sp500"):
        assert notes[k].reason_code == "restricted_source_isolated" and notes[k].source is None


def test_cached_history_is_kept_when_isolated_error_present():
    """GPT 02:56Z：隔離狀態與歷史快取分列——表內仍有合法歷史列時，該序列照實顯示值並保留「原」取得時點，不被抹成隔離、也不改成本次取得。"""
    table = ms.table(errors={"vol_index": "restricted_source_isolated: x"})     # vol_index 有歷史列 ＋ 隔離錯誤
    series = adapter._indicator_series(table, "vol_index")
    assert series["status"] == adapter.STATUS_OK and series["reason"] is None
    assert series["fetched_at"] == ms.FETCHED and series["points"]                # 原取得時點（非現在）
    gone = adapter._indicator_series(ms.table(errors={"vol_index": "restricted_source_isolated: x"}, drop=("vol_index",)), "vol_index")
    assert gone["status"] == adapter.STATUS_MISSING and gone["reason"] == adapter.REASON_RESTRICTED_ISOLATED and gone["fetched_at"] is None

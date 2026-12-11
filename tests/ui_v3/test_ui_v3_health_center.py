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
    assert hc.published_reason(rule_verified=True, calendar_covers=True) == "publish_rule_unverified"   # fail-closed：不回空字串
    assert hc.published_reason(True, True) != "" and hc.published_reason(False, False) == "publish_rule_unverified"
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


# ── delay_fn 邊界隔離（GPT 07:07Z 收口）：每種失敗各一＋突變 ─────────────────────────────────────────────

def _snapshot(monkeypatch):
    from test_ui_v3_settings_health_page import OK_ROW, STAMP
    from ui_v3.viewmodels.market_page import DomainStatus
    two_ok = (OK_ROW, DomainStatus("sp500", "series_sp500", "ok", None, "Yahoo FAKE", "2026-11-02", STAMP),
              DomainStatus("us2y", "series_us2y", "ok", None, "FRED FAKE", "2026-11-02", STAMP))     # 三個 ok 列（市場兩、利率一＝兩類皆 covered）：驗「只隔離單一項」
    env = Env(monkeypatch, rows=two_ok)
    at = env.session()
    env.visit(at, "mkt")
    return at.session_state[vm.SNAPSHOT_KEY]


def _fresh_rows(center):
    return [r for c in center.freshness.categories if c.rows for r in c.rows]


def test_delay_fn_expected_failure_isolates_to_undetermined_with_diagnostic(monkeypatch):
    from ui_v3.adapters import settings_health_center as ad
    snap = _snapshot(monkeypatch)

    def reject(as_of, fetched_at):
        raise ValueError("secret-private-text")
    c = ad.build_center(snap, delay_fn=reject)
    rows = _fresh_rows(c)
    assert rows and all(r.delay_days is None and r.reason_code == "delay_unreadable" for r in rows)   # 無法判定，不是 ok、不補 0
    assert c.diagnostics and all(re.fullmatch(r"delay_fn_rejected@\d+", d) for d in c.diagnostics) and "secret" not in " ".join(c.diagnostics)   # 診斷只有代碼，不含原始訊息


def test_delay_fn_unexpected_error_is_loud_but_isolated(monkeypatch, caplog):
    from ui_v3.adapters import settings_health_center as ad
    snap = _snapshot(monkeypatch)
    calls = {"n": 0}

    def boom(as_of, fetched_at):
        calls["n"] += 1
        if calls["n"] == 1:
            raise KeyError("x")                     # 意外程式錯誤：只隔離這一項
        return 1
    with caplog.at_level("ERROR"):
        c = ad.build_center(snap, delay_fn=boom)
    rows = _fresh_rows(c)
    assert sum(1 for r in rows if r.reason_code == "delay_unreadable") == 1                          # 單一項
    assert any(r.delay_days == 1 for r in rows)                                                       # 其他項不受影響
    assert c.diagnostics == ("delay_fn_error:KeyError@1",) and "delay_fn 意外錯誤" in caplog.text    # 大聲（log＋診斷碼）、不靜默


def test_delay_fn_bad_return_is_isolated_not_whole_page_crash(monkeypatch):
    from ui_v3.adapters import settings_health_center as ad
    snap = _snapshot(monkeypatch)
    for bad in ("1", 1.5, True, None):
        c = ad.build_center(snap, delay_fn=lambda a, f, bad=bad: bad)
        assert all(r.reason_code == "delay_unreadable" and r.delay_days is None for r in _fresh_rows(c)), bad
        assert c.diagnostics and all(re.fullmatch(r"delay_fn_bad_return@\d+", d) for d in c.diagnostics), bad


def test_mutant_swallowing_error_as_zero_delay_is_caught(monkeypatch):
    """突變：若邊界把失敗吞成 0 日（看似最新鮮）→ 這裡的斷言必紅。"""
    from ui_v3.adapters import settings_health_center as ad
    snap = _snapshot(monkeypatch)
    c = ad.build_center(snap, delay_fn=lambda a, f: (_ for _ in ()).throw(RuntimeError("x")))
    assert not any(r.delay_days == 0 for r in _fresh_rows(c)) and all(r.delay_days is None for r in _fresh_rows(c))


def test_page_renders_with_failing_delay_fn_and_lists_boundary_diagnostic(monkeypatch):
    from ui_v3.adapters import settings_health_center as ad
    monkeypatch.setattr(ad, "delay_days", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    env = Env(monkeypatch, rows=FOUR_ROWS)
    at = env.session()
    env.visit(at, "mkt")
    env.visit(at, "set")
    assert not at.exception                                                                           # 不拖垮全頁
    text = md(at)
    assert 'data-diag-boundary="delay_fn_error:RuntimeError@1"' in text and len(health_rows(at)) == len(FOUR_ROWS)


# ── O1 缺口補測 ───────────────────────────────────────────────────────────────

def test_onebrain_qualified_must_be_subset_of_demand():
    from ui_v3.viewmodels import settings_health_axes as ax
    with pytest.raises(ValueError):
        ax.build_onebrain_completeness(["a", "b"], ["c"], [])            # 未證合法者不得混入合格分母、也不得憑空多出需求
    ok = ax.build_onebrain_completeness(["a", "b"], ["a"], ["a"])
    assert (ok.demand_total, ok.qualified_total, ok.analyzed) == (2, 1, 1)
    with pytest.raises(ValueError):
        ax.build_onebrain_completeness([], ["a"], [])                    # 空需求母集不得有 qualified


def test_center_model_without_snapshot_cannot_claim_covered_categories():
    from ui_v3.viewmodels.settings_health_center import CenterModel
    c = build_center(None)
    # 以真實快照建出含 covered 類別的 health，再謊稱沒有快照 → 必須拒絕
    assert c.has_snapshot is False and c.health.covered_keys == ()
    with pytest.raises((ValueError, TypeError)):
        CenterModel(page_health_with_covered(), c.completeness, c.freshness, False, c.correctness, c.onebrain)


def page_health_with_covered():
    from ui_v3.viewmodels import settings_health as sh
    from ui_v3.viewmodels.market_page import DomainStatus
    from test_ui_v3_settings_health_page import OK_ROW, STAMP
    rows = (OK_ROW, DomainStatus("us2y", "series_us2y", "ok", None, "FRED FAKE", "2026-11-02", STAMP))
    return sh.build_settings_health(rows, row_category=sh.DEFAULT_ROW_CATEGORY, coverage=sh.PHASE_1A_COVERAGE)


def test_not_evaluated_wording_is_locked_to_the_rules_table(monkeypatch):
    """D1 Low：鎖規則表（shared/ui_semantics）真值，不是測試內自改的文字——產品側把「尚未評估」改字（含改成「未評估」）時必須轉紅。"""
    from shared.ui_semantics import rules
    env = Env(monkeypatch)
    at = env.session()
    env.visit(at, "set")
    text = md(at)
    approved = rules.approved("hc_not_evaluated").text
    assert approved == "尚未評估"                                                   # 規則表真值（GPT 核准字樣）
    assert W.text("hc_not_evaluated") == approved
    assert text.count(f">{approved}<") >= 1                                       # 畫面逐處是規則表字樣（精確、非子字串）
    assert not re.search(r"(?<!尚)未評估", re.sub(r"<[^>]+>", "", text))          # 不得出現被改短的「未評估」



def test_isolated_row_renders_restricted_source_isolated_rights_reason_end_to_end(monkeypatch):
    """O1：隔離列輸出 data-rights-reason=restricted_source_isolated（把 rights_reason 改傳 None 的突變必轉紅）；非隔離列＝source_rights_unverified，兩者分立。"""
    from test_ui_v3_settings_health_page import OK_ROW
    from ui_v3.viewmodels.common import STATUS_MISSING
    from ui_v3.viewmodels.market_page import DomainStatus
    iso = DomainStatus("sp500", "series_sp500", STATUS_MISSING, "restricted_source_isolated", None, None, None)
    env = Env(monkeypatch, rows=(OK_ROW, iso, DomainStatus("us2y", "series_us2y", "ok", None, "FRED FAKE", "2026-11-02", "2026-11-03T06:00:00+00:00")))
    at = env.session()
    env.visit(at, "mkt")
    env.visit(at, "set")
    assert not at.exception
    text = md(at)
    cards = re.findall(r'<div class="uv3-card uv3-health-row" data-health-key="([a-z0-9_]+)".*?data-rights-reason="([a-z_]+)"', text, re.S)
    by_key = dict(cards)
    assert by_key.get("sp500") == "restricted_source_isolated", by_key
    assert by_key.get("taiex") == "source_rights_unverified", by_key
    assert "已授權" not in re.sub(r"<[^>]+>", "", text).replace("不代表已授權", "")      # 隔離只是狀態，不寫授權結論


def test_resource_errors_are_not_isolated(monkeypatch):
    """MemoryError／RecursionError：log 後重新拋出，不得被隔離成『無法判定』吞掉。"""
    from ui_v3.adapters import settings_health_center as ad
    snap = _snapshot(monkeypatch)
    for exc in (MemoryError, RecursionError):
        def boom(a, f, exc=exc):
            raise exc()
        with pytest.raises(exc):
            ad.build_center(snap, delay_fn=boom)


def test_diagnostic_codes_carry_ordinal_not_keys(monkeypatch):
    from ui_v3.adapters import settings_health_center as ad
    snap = _snapshot(monkeypatch)
    c = ad.build_center(snap, delay_fn=lambda a, f: (_ for _ in ()).throw(ValueError("x")))
    assert len(c.diagnostics) >= 2 and [d.split("@")[1] for d in c.diagnostics] == [str(i) for i in range(1, len(c.diagnostics) + 1)]
    assert not any(k in " ".join(c.diagnostics) for k in ("taiex", "sp500", "us2y"))                  # 不放 key／代號

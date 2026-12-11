# -*- coding: utf-8 -*-
"""跨視圖一致性（PROJECT_RULES 13.3）＋ Missing／NV 負向（附錄 A §1「missing≠0」）：離線、只讀 viewmodel／adapter，畫面零改動。

(1) 同一資料域在 🌍（`MarketPageModel.statuses`）→ ⚙️（`build_from_snapshot`）→ Shell 狀態列（`from_market_model`）三處：
    key／label／來源／資料日／取得時間／狀態逐列一致；計數互相對得上；🌍 的 Secondary VIX 與 ⚙️ 的 VIX 列同資料日、同狀態。
(2) 上游缺值（缺資料／取數失敗／未設定）時，所有 viewmodel 欄位：非 ok 不得有數值（不是 0、不是 100%、不是中性）、不得有迷你線；
    ok 的數值必為有限數；缺值不得出現在「有值」集合。
負控：在記憶體內把缺值改成 0.0／把 ⚙️ 資料日改掉，守衛函式必須回報違規（證明這些斷言鎖得住）。
"""
from __future__ import annotations

import dataclasses
import math
import types

import pytest

import market_stubs as ms
from ui_v3.adapters import market_page as adapter
from ui_v3.adapters.shell_status import from_market_model
from ui_v3.viewmodels import settings_health as sh
from ui_v3.viewmodels.common import STATUS_FAILED, STATUS_OK

_NO_RATES = ("credit_spread_pct", "term_spread_pct", "policy_rate_pct")
_ALL = ("vol_index",) + _NO_RATES

SCENARIOS = {
    "complete": lambda: (ms.view(), ms.table()),
    "tw_missing": lambda: (ms.view(tw="missing"), ms.table()),
    "us_failed": lambda: (ms.view(us="error"), ms.table()),
    "both_failed": lambda: (ms.view(tw="error", us="error", vx="error"), ms.table()),
    "all_missing": lambda: (ms.view(tw="missing", us="missing", vx="missing"), ms.table(drop=_ALL)),
    "no_rates_key": lambda: (ms.view(key=""), ms.table(errors={k: "x" for k in _NO_RATES}, drop=_NO_RATES)),
    "stale": lambda: (ms.view(us_dates=ms.weekdays("2021-06-01", "2026-10-30")), ms.table()),
}


def build(name, **kw):
    view, table = SCENARIOS[name]()
    kw.setdefault("period", "1Y")
    return adapter.build_market_page(view, table, **kw)


# ───────────── (1) 跨視圖一致 ─────────────
def consistency_violations(model, health=None, shell=None) -> list:
    """🌍 → ⚙️ → Shell 三處的一致性違規清單（`health`／`shell` 可注入被竄改的版本供負控）。"""
    snap = sh.HealthSnapshot(model.statuses, from_market_model(model))
    health = health or sh.build_from_snapshot(snap)
    shell = shell or snap.shell_status
    bad = []
    if [r.key for r in health.rows] != [s.key for s in model.statuses]:
        bad.append(("⚙️ 列與 🌍 狀態列不是一一對應", [r.key for r in health.rows]))
    for row, st in zip(health.rows, model.statuses):
        if (row.source, row.as_of, row.fetched_at, row.label_key) != (st.source or None, st.as_of or None, st.fetched_at or None, st.label_key):
            bad.append(("⚙️ 與 🌍 的來源／資料日／取得時間不一致", row.key))
        if (row.state == sh.STATE_OK) != (st.status == STATUS_OK):
            bad.append(("⚙️ 與 🌍 的 ok 判定不一致", row.key))
    n_ok = sum(1 for s in model.statuses if s.status == STATUS_OK)
    if (shell.ok_count, shell.total) != (n_ok, len(model.statuses)):
        bad.append(("Shell 計數與 🌍 狀態列不一致", (shell.ok_count, shell.total, n_ok)))
    if sum(c.tally.ok for c in health.categories if c.tally is not None) != n_ok:
        bad.append(("⚙️ 類別彙總 ok 數與 🌍 不一致", n_ok))
    n_failed = sum(1 for r in health.rows if r.state == sh.STATE_FAILED)
    if shell.failed_count != n_failed:
        bad.append(("Shell 取數失敗數與 ⚙️ 不一致", (shell.failed_count, n_failed)))
    stamps = [s.fetched_at for s in model.statuses if s.fetched_at]
    if bool(stamps) != (shell.last_fetched_at is not None):
        bad.append(("Shell 取得時間有／無與 🌍 不一致", (stamps, shell.last_fetched_at)))
    return bad


@pytest.mark.parametrize("name", sorted(SCENARIOS))
@pytest.mark.parametrize("view", ["compare", "vix", "us10y", "us2y"])
def test_health_and_shell_agree_with_market_statuses(name, view):
    assert consistency_violations(build(name, primary_view=view)) == []


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_secondary_vix_agrees_with_health_vix_row(name):
    model = build(name)
    sec = {c.key: c for c in model.secondary}.get("vix")
    row = {s.key: s for s in model.statuses}.get("vix")
    assert sec is not None and row is not None
    assert (sec.status == STATUS_OK) == (row.status == STATUS_OK)
    if sec.status == STATUS_OK:
        assert sec.as_of == row.as_of and sec.source == row.source


def _shell(base, **over):
    """被竄改的 Shell 狀態（繞過 ShellStatus 自己的建構驗證，只為餵負控）。"""
    return types.SimpleNamespace(**{**{f.name: getattr(base, f.name) for f in dataclasses.fields(base)}, **over})


def test_consistency_guard_negative_controls():
    model = build("complete")
    snap = sh.HealthSnapshot(model.statuses, from_market_model(model))
    health = sh.build_from_snapshot(snap)
    assert consistency_violations(model, health, snap.shell_status) == []
    rows = (dataclasses.replace(health.rows[0], as_of="1999-01-01"),) + health.rows[1:]
    assert consistency_violations(model, types.SimpleNamespace(rows=rows, categories=health.categories))              # 資料日被改
    assert consistency_violations(model, types.SimpleNamespace(rows=health.rows[1:], categories=health.categories))   # 少一列
    assert consistency_violations(model, shell=_shell(snap.shell_status, ok_count=snap.shell_status.ok_count - 1))
    assert consistency_violations(model, shell=_shell(snap.shell_status, last_fetched_at=None))
    failed = build("both_failed")
    fsnap = sh.HealthSnapshot(failed.statuses, from_market_model(failed))
    assert consistency_violations(failed, shell=_shell(fsnap.shell_status, failed_count=0))   # 失敗數被吞掉


# ───────────── (2) Missing／NV 負向 ─────────────
def _numeric_leaks(model) -> list:
    """非 ok 的欄位不得有數值；ok 的數值必為有限數（回傳違規清單）。"""
    bad = []
    for c in model.secondary:
        if c.status != STATUS_OK and (c.value is not None or c.spark or c.as_of is not None):
            bad.append(("Secondary 非 ok 卻有值／迷你線／資料日", c.key))
        if c.status == STATUS_OK and not (isinstance(c.value, float) and math.isfinite(c.value)):
            bad.append(("Secondary ok 但值不是有限數", c.key))
    for card in model.evidence_cards:
        for f in card.facts:
            if f.status != STATUS_OK and (f.value is not None or f.as_of is not None):
                bad.append(("依據事實非 ok 卻有值／資料日", f.label_key))
            if f.status == STATUS_OK and not math.isfinite(f.value):
                bad.append(("依據事實 ok 但值不是有限數", f.label_key))
    for ch in model.evidence_changes:
        if ch.status != STATUS_OK and ch.period_change is not None:
            bad.append(("期間漲跌非 ok 卻有值", ch.key))
        if ch.status == STATUS_OK and not math.isfinite(ch.period_change):
            bad.append(("期間漲跌 ok 但非有限數", ch.key))
    for s in model.primary_card.series:
        pts = [p for p in s.points if p.value is not None]
        if s.meta.status != STATUS_OK and pts:
            bad.append(("圖序列非 ok 卻有數值點（缺值被畫成線／零）", s.label))
    return bad


@pytest.mark.parametrize("name", sorted(SCENARIOS))
@pytest.mark.parametrize("view", ["compare", "vix", "us10y", "us2y"])
def test_no_value_where_upstream_is_missing_failed_or_unset(name, view):
    assert _numeric_leaks(build(name, primary_view=view)) == []


def test_missing_scenarios_really_produce_non_ok_rows():
    """前提檢查：缺值情境確實產生非 ok 列（避免上面的負向測試空轉）。"""
    assert any(s.status != STATUS_OK for s in build("all_missing").statuses)
    assert any(s.status == STATUS_FAILED for s in build("both_failed").statuses)
    assert all(c.status != STATUS_OK for c in build("all_missing").secondary)


def test_missing_negative_guard_catches_zero_filled_missing():
    model = build("all_missing")
    fake = type("S", (), {"status": "missing", "value": 0.0, "spark": (), "as_of": None, "key": "vix"})()
    patched = dataclasses.replace(model, secondary=(fake,))
    assert _numeric_leaks(patched) == [("Secondary 非 ok 卻有值／迷你線／資料日", "vix")]       # 缺值被補成 0.0 → 抓到


def test_stale_data_is_never_called_fresh_or_ok_by_age_alone():
    """過期資料：freshness 恆為 undetermined（門檻未裁示）；Shell 不會因取得時間新就宣稱新鮮。"""
    for name in sorted(SCENARIOS):
        assert build(name).freshness_state == "undetermined"

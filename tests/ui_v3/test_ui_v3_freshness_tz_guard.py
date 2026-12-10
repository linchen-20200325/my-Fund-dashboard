# -*- coding: utf-8 -*-
"""D6：延遲日數的時區陷阱守衛（`services/v2_domain/freshness.delay_days` 預設 `tz=None` ＝ 取 `fetched_at` 的 UTC 日）。

算式不動（PORT 一字未改、golden 不碰）；改以兩條守衛鎖住 ui_v3 的用法：
1. AST：ui_v3 內所有 `delay_days(`／`series_freshness(` 呼叫必須帶 `tz=` 關鍵字（漏帶＝跨午夜差 1 日）。
2. 一致性：③軸注入端（帶 TAIPEI）與市場頁 `_elapsed` 對同一跨午夜輸入同為 1 日；UTC 預設為 0 日＝陷阱示範。
"""
from __future__ import annotations

import ast
import functools
import pathlib
import sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from services.v2_domain.freshness import delay_days  # noqa: E402
from ui_v3.adapters import market_page as mp  # noqa: E402
from ui_v3.viewmodels import settings_health as sh  # noqa: E402
from ui_v3.viewmodels import settings_health_freshness as sf  # noqa: E402
from ui_v3.viewmodels.common import STATUS_OK  # noqa: E402
from ui_v3.viewmodels.market_page import DomainStatus  # noqa: E402

TAIPEI = ZoneInfo("Asia/Taipei")
GUARDED = ("delay_days", "series_freshness")
# 台北 2026-12-10 01:00 ＝ UTC 2026-12-09 17:00：跨午夜
FETCHED = "2026-12-09T17:00:00+00:00"
OBS = "2026-12-09"


def calls_missing_tz(source: str) -> list:
    """回傳 source 內缺 `tz=` 關鍵字的受守衛呼叫（行號, 名稱）。"""
    bad = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None
            if name in GUARDED and not any(k.arg == "tz" for k in node.keywords):
                bad.append((node.lineno, name))
    return bad


def test_ui_v3_every_delay_call_passes_tz():
    offenders = []
    for path in sorted((ROOT / "ui_v3").rglob("*.py")):
        for line, name in calls_missing_tz(path.read_text(encoding="utf-8")):
            offenders.append(f"{path.relative_to(ROOT)}:{line} {name}(…) 缺 tz=")
    assert not offenders, "ui_v3 內延遲日數呼叫必須明確帶 tz（預設 UTC 日會跨午夜差 1 日）：\n" + "\n".join(offenders)


def test_guard_detects_missing_tz_negative_control():
    assert calls_missing_tz("x = delay_days(a, f)") == [(1, "delay_days")]
    assert calls_missing_tz("x = mod.series_freshness(c, f)") == [(1, "series_freshness")]
    assert calls_missing_tz("x = delay_days(a, f, tz=TAIPEI)") == []
    assert calls_missing_tz("x = series_freshness(c, f, tz=None)") == []   # 明確寫出 None＝有意識（仍由 review 把關）


def test_third_axis_injection_matches_market_page_across_midnight():
    d = DomainStatus("taiex", "series_taiex", STATUS_OK, None, "Yahoo FAKE", OBS, FETCHED)
    market_days = mp._elapsed(OBS, FETCHED, TAIPEI)
    health = sh.build_settings_health(
        (d,), row_category={"taiex": "market"},
        coverage={k: (sh.COVERAGE_COVERED if k == "market" else sh.COVERAGE_NOT_EVALUATED) for k in sh.HEALTH_CATEGORY_KEYS})
    model = sf.build_freshness(health, delay_fn=functools.partial(delay_days, tz=TAIPEI))
    row = next(c for c in model.categories if c.category_key == "market").rows[0]
    assert market_days == 1 and row.delay_days == market_days


def test_utc_default_is_the_trap_and_differs():
    """陷阱示範：不帶 tz 時同輸入為 0 日（UTC 日）≠ 市場頁 1 日。此測存在的理由＝上面一致性測不可被『預設值』悄悄通過。"""
    assert delay_days(OBS, FETCHED) == 0
    assert delay_days(OBS, FETCHED, tz=TAIPEI) == 1

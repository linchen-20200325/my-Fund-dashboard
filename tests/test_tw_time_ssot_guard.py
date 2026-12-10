# -*- coding: utf-8 -*-
"""P1 PR-5a-1：台北時間 SSOT。(1) `shared.tw_time` 與舊式內嵌寫法逐點等價；(2) ratchet：
repositories／services／infra／shared／app.py 不得再自建 +8 時區（只准 `shared/tw_time.py`）。
"""
from __future__ import annotations

import ast
import datetime as dt
from pathlib import Path

import pytest

from shared.tw_time import TAIPEI_TZ, taipei_date_of, taipei_now, taipei_today

ROOT = Path(__file__).resolve().parent.parent
SCOPE = ["repositories", "services", "infra", "shared", "core", "app.py"]
ALLOWED = {"shared/tw_time.py"}


def _legacy_today(now_utc: dt.datetime) -> dt.date:                 # 內嵌參考實作（舊寫法）
    return now_utc.astimezone(dt.timezone(dt.timedelta(hours=8))).date()


@pytest.mark.parametrize("iso", ["2026-01-01T15:59:59+00:00", "2026-01-01T16:00:00+00:00",
                                 "2026-02-28T16:00:00+00:00", "2024-02-28T16:00:00+00:00",
                                 "2026-12-31T23:59:59+00:00"])
def test_taipei_today_equals_legacy_across_day_boundary(iso):
    now = dt.datetime.fromisoformat(iso)
    assert taipei_today(now) == _legacy_today(now) == taipei_date_of(now)


def test_taipei_now_rejects_naive_and_defaults_to_aware_plus8():
    with pytest.raises(ValueError):
        taipei_now(dt.datetime(2026, 1, 1))
    assert taipei_now().utcoffset() == dt.timedelta(hours=8)
    assert TAIPEI_TZ.utcoffset(None) == dt.timedelta(hours=8)


@pytest.mark.parametrize("bad", [None, "2026-01-01", dt.date(2026, 1, 1), dt.datetime(2026, 1, 1)])
def test_taipei_date_of_never_guesses(bad):
    assert taipei_date_of(bad) is None


def _offending(src: str) -> list[int]:
    out = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name == "timedelta" and any(
                    kw.arg == "hours" and isinstance(kw.value, ast.Constant) and kw.value.value == 8
                    for kw in n.keywords):
                out.append(n.lineno)
            if name == "ZoneInfo" and n.args and isinstance(n.args[0], ast.Constant) \
                    and n.args[0].value == "Asia/Taipei":
                out.append(n.lineno)
    return out


def test_ratchet_no_private_utc8_in_non_ui_layers():
    bad = {}
    for scope in SCOPE:
        base = ROOT / scope
        files = [base] if base.is_file() else sorted(base.rglob("*.py")) if base.exists() else []
        for p in files:
            rel = p.relative_to(ROOT).as_posix()
            if rel in ALLOWED:
                continue
            hit = _offending(p.read_text(encoding="utf-8"))
            if hit:
                bad[rel] = hit
    assert not bad, f"請改用 shared.tw_time：{bad}"


def test_ratchet_negative_control_detects_both_spellings():
    assert _offending("import datetime as d\nx = d.timezone(d.timedelta(hours=8))")
    assert _offending("from zoneinfo import ZoneInfo\nZoneInfo('Asia/Taipei')")
    assert not _offending("x = timedelta(hours=9)")

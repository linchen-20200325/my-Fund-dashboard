# -*- coding: utf-8 -*-
"""台北時間（UTC+8）單一真相（P1 PR-5a-1，2026-12-10）。

台灣無 DST，固定 +8 offset 即與 `ZoneInfo("Asia/Taipei")` 等價且**不依賴 tzdata**（容器／Windows 缺 tzdata 不會炸）。
L0（shared）純函式、零 IO、零第三方依賴；repositories／services／infra／app 一律由此取台北時間，
不得各自 `timezone(timedelta(hours=8))`（ratchet 守衛：`tests/test_tw_time_ssot_guard.py`）。

API：
- `TAIPEI_TZ`                       固定 +8 tzinfo
- `taipei_now(now=None)`            台北現在（tz-aware）；`now` 供測試注入（須 tz-aware，naive 拒絕 Fail Loud）
- `taipei_today(now=None)`          台北今日 `date`
- `taipei_date_of(stamp)`           tz-aware datetime → 台北日期；naive／非 datetime → None（缺≠0，不猜時區）
"""
from __future__ import annotations

import datetime as _dt

TAIPEI_TZ: _dt.timezone = _dt.timezone(_dt.timedelta(hours=8))


def taipei_now(now: "_dt.datetime | None" = None) -> _dt.datetime:
    """台北現在（tz-aware）。`now` 若給，必須 tz-aware（naive 無法判定其時區 → ValueError，不猜）。"""
    if now is None:
        return _dt.datetime.now(TAIPEI_TZ)
    if not isinstance(now, _dt.datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("taipei_now(now=...) 需為 tz-aware datetime")
    return now.astimezone(TAIPEI_TZ)


def taipei_today(now: "_dt.datetime | None" = None) -> _dt.date:
    """台北今日日期。"""
    return taipei_now(now).date()


def taipei_date_of(stamp) -> "_dt.date | None":
    """tz-aware datetime → 台北日期；naive／其他型別 → None（不猜時區）。"""
    if not isinstance(stamp, _dt.datetime) or stamp.tzinfo is None or stamp.utcoffset() is None:
        return None
    return stamp.astimezone(TAIPEI_TZ).date()

"""配息率「近 12 個月」窗口 SSOT（純函式、零 IO）。

依 `DEC-2026-10-23-02`（1B）：配息率 ＝ 近 12 個月實際配息合計 ÷ 最新淨值。**12 個月＝日曆月**，不是 365 天
（舊式在閏年跨度少算 1 天；客戶裁示 D 另處理月底錨）。

邊界定義沿用 `docs/v2/44_fund_ui_ssot.md` 配息比算式（約 :4353）與 `ui_v2/exp/live.py::window_start/in_ratio_window`：
    窗口 W ＝ (window_start(anchor), anchor]（**不含**起點、**含**截止日）；
    window_start(anchor) ＝ anchor 往前 12 個月的同一天；**錨為該月最後一日 → 12 個月前同月最後一日**（客戶裁示 D）。
邊界裁示：本人 2026-12-10 69-DG-5（#1296 c7581356264）採客戶裁示 D；2020–2027 逐日掃描偏多錨日 0、僅剩閏年 2/28 偏少 2（如實：2/29 配息尚未發生）。

`ui_v2` 因規則不 import services／shared，維持自己的同名函式（鏡像）；兩者由
`tests/test_dividend_window_ssot.py` 逐日對拍，不得分歧。
"""
from __future__ import annotations

import datetime as _dt
from typing import Any


def _as_date(v: Any) -> _dt.date:
    """date／datetime／pandas Timestamp → date（取其自身日曆日，不換時區）。"""
    if isinstance(v, _dt.datetime):
        return v.date()
    if isinstance(v, _dt.date):
        return v
    if hasattr(v, "date") and callable(v.date):          # pandas Timestamp 等
        return v.date()
    raise TypeError(f"需要 date／datetime，收到 {type(v).__name__}")


def _is_month_end(d: _dt.date) -> bool:
    return (d + _dt.timedelta(days=1)).day == 1


def window_start(anchor: Any) -> _dt.date:
    """窗口起點（不含），客戶裁示 D（本人 69-DG-5 裁示）：

    - 錨日**不是**月底：12 個月前的同一天（此時該日必然存在）。
    - 錨日是該月**最後一日**：12 個月前**同月的最後一日**（例：2025-02-28 → 2024-02-29；2024-02-29 → 2023-02-28；
      2025-03-31 → 2024-03-31；2025-04-30 → 2024-04-30）。避免月底配息在閏年前後被算成 13 筆。
    """
    a = _as_date(anchor)
    y = a.year - 1
    if _is_month_end(a):
        nxt = _dt.date(y + (a.month == 12), (a.month % 12) + 1, 1)
        return nxt - _dt.timedelta(days=1)
    return a.replace(year=y)


def in_window(day: Any, anchor: Any) -> bool:
    """`day` 是否落在 (window_start(anchor), anchor]（不含起點、含截止日）。"""
    return window_start(anchor) < _as_date(day) <= _as_date(anchor)

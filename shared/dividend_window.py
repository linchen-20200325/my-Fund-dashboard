"""配息率「近 12 個月」窗口 SSOT（純函式、零 IO）。

依 `DEC-2026-10-23-02`（1B）：配息率 ＝ 近 12 個月實際配息合計 ÷ 最新淨值。**12 個月＝日曆月**，不是 365 天
（逐日實測 2020–2027：窗口起點凡有差異恆差 **1 天**，約 25% 的錨日；錨為 2/29 時也是 1 天，非 2 天）。
⚠️ 副作用：錨為閏年後的 2/28 且配息落在月底（2024-02-29 與 2025-02-28）時，新窗口會同時含兩筆＝13 筆；見 #1567 作者差額說明。

邊界定義沿用 `docs/v2/44_fund_ui_ssot.md` 配息比算式（約 :4353）與 `ui_v2/exp/live.py::window_start/in_ratio_window`：
    窗口 W ＝ (window_start(anchor), anchor]（**不含**起點、**含**截止日）；
    window_start(anchor) ＝ anchor 往前 12 個月的同一天；該年無同一天（2/29）→ 2/28。
⚠️ 該邊界定義的決策者是 AI 總管（非客戶 DEC）；C1 於 `docs/v2/69` 記為「待 GPT 確認」。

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


def window_start(anchor: Any) -> _dt.date:
    """窗口起點（不含）：截止日往前 12 個月的同一天；2/29 → 前一年 2/28。"""
    a = _as_date(anchor)
    try:
        return a.replace(year=a.year - 1)
    except ValueError:
        return a.replace(year=a.year - 1, day=28)


def in_window(day: Any, anchor: Any) -> bool:
    """`day` 是否落在 (window_start(anchor), anchor]（不含起點、含截止日）。"""
    return window_start(anchor) < _as_date(day) <= _as_date(anchor)

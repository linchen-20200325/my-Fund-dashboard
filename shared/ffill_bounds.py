"""有界的時間承接（as-of）對齊——取代無界 `ffill()`（附錄 A §1；PROJECT_RULES L1765／L1989）。

規則：目標日期只承接「在容忍天數內」的最近一筆**既有觀測**；超界 → NaN（缺值，由呼叫端顯式處理），
並以 stderr log 記「補幾筆、超界幾筆」。容忍天數依原始發布頻率（AI2 裁定 2026-12-10）：
日頻 ≤5、週頻 ≤10、月頻 ≤45、季頻 ≤120 天。頻率優先取既有 spec（`INDICATOR_FREQ_MAP`），
否則由觀測中位間隔推定；實際容忍取 max(spec, 觀測節奏)，上限 120 天——不會因 spec 把季頻資料誤標月頻而全數砍光，
也不會把長缺口當成連續觀測。純函式，無 Streamlit／IO 依賴。
"""
from __future__ import annotations

import sys
from typing import Optional

import pandas as pd

FREQ_TOLERANCE_DAYS: dict[str, int] = {"daily": 5, "weekly": 10, "monthly": 45, "quarterly": 120}
_MAX_TOL = 120


def infer_freq(s: pd.Series) -> Optional[str]:
    """由觀測中位間隔（天）推定頻率；觀測 <3 筆 → None（呼叫端取最嚴＝日頻）。"""
    idx = pd.DatetimeIndex(s.dropna().index).sort_values()
    if len(idx) < 3:
        return None
    gap = float(pd.Series(idx).diff().dropna().dt.days.median())
    if gap <= 4:
        return "daily"
    if gap <= 10:
        return "weekly"
    if gap <= 40:
        return "monthly"
    return "quarterly"


def tolerance_days(spec_freq: Optional[str], s: pd.Series) -> int:
    """容忍天數＝max(spec 頻率對應, 觀測節奏對應)，上限 120；兩者皆無 → 日頻 5（最嚴）。"""
    a = FREQ_TOLERANCE_DAYS.get(spec_freq or "", 0)
    b = FREQ_TOLERANCE_DAYS.get(infer_freq(s) or "", 0)
    return min(max(a, b, FREQ_TOLERANCE_DAYS["daily"]), _MAX_TOL)


def bounded_asof(
    s: pd.Series,
    target_index: pd.DatetimeIndex,
    spec_freq: Optional[str] = None,
    label: str = "",
) -> pd.Series:
    """把 s 對齊到 target_index：精確命中取原值；否則取「≤該日、且距今 ≤容忍天數」的最近觀測；超界 NaN。

    s 的 index 非 DatetimeIndex 或空 → 回全 NaN（不丟例外）。log：補 N 筆、超界 M 筆（僅計首筆觀測之後的目標日）。
    """
    target_index = pd.DatetimeIndex(target_index)
    if s is None or len(s) == 0:
        return pd.Series(float("nan"), index=target_index, dtype=float)
    ss = s.dropna()
    ss = ss[~ss.index.duplicated(keep="last")].sort_index()
    ss.index = pd.DatetimeIndex(ss.index)
    if len(ss) == 0:
        return pd.Series(float("nan"), index=target_index, dtype=float)
    tol = tolerance_days(spec_freq, ss)
    out = ss.reindex(target_index, method="ffill", tolerance=pd.Timedelta(days=tol))
    exact = int(target_index.isin(ss.index).sum())
    after_first = target_index >= ss.index[0]
    n_filled = int(out.notna().sum()) - exact
    n_over = int((out.isna() & after_first).sum())
    if n_filled or n_over:
        print(f"[bounded_asof] {label or '?'} 承接 {n_filled} 筆（容忍 {tol} 天），超界缺值 {n_over} 筆",
              file=sys.stderr)
    return out

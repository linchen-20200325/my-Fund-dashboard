"""有界的時間承接（as-of）對齊——取代無界 `ffill()`（附錄 A §1；PROJECT_RULES L1765／L1989）。

規則：目標日期只承接「在容忍天數內」的最近一筆**既有觀測**；超界 → NaN（缺值，由呼叫端顯式處理），
並以 stderr log 記「補幾筆、超界幾筆」。容忍天數依原始發布頻率（AI2 裁定 2026-12-10）：
日頻 ≤5、週頻 ≤10、月頻 ≤45、季頻 ≤120 天。頻率優先取既有 spec（`INDICATOR_FREQ_MAP`），
否則由觀測中位間隔推定；實際容忍取 max(spec, 觀測節奏)，上限 120 天——不會因 spec 把季頻資料誤標月頻而全數砍光，
也不會把長缺口當成連續觀測。純函式，無 Streamlit／IO 依賴。
"""
from __future__ import annotations

import sys
import warnings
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


class FreqSpecMismatch(ValueError):
    """spec 頻率（`INDICATOR_FREQ_MAP`）與觀測節奏不符，或 spec 不是已知頻率。strict 模式丟出；預設模式以 warning＋`attrs` 揭露。"""


class FreqSpecMismatchWarning(UserWarning):
    pass


_FREQ_ORDER = ("daily", "weekly", "monthly", "quarterly")


def check_spec_vs_observed(spec_freq: Optional[str], s: pd.Series) -> Optional[dict]:
    """spec 頻率與觀測節奏是否一致；一致、無 spec、或觀測 <3 筆（無從推定）→ None。

    `tolerance_days` 取 max(spec, 觀測)：spec 只能放寬、**不能收緊**——spec 比觀測嚴時會被觀測悄悄蓋過，
    spec 比觀測鬆時容忍被悄悄放大；兩者都等於「spec 寫錯卻無人知道」，故不一致一律回報（不只寫 stderr）。
    spec 不在已知頻率內（如拼錯 "dailly"）→ `unknown_spec`（舊行為會被悄悄當日頻）。
    """
    if not spec_freq:
        return None
    if spec_freq not in FREQ_TOLERANCE_DAYS:
        return {"kind": "unknown_spec", "spec": spec_freq, "observed": infer_freq(s)}
    observed = infer_freq(s)
    if observed is None or observed == spec_freq:
        return None
    direction = ("spec_stricter_than_observed"
                 if _FREQ_ORDER.index(spec_freq) < _FREQ_ORDER.index(observed)
                 else "spec_looser_than_observed")
    return {"kind": direction, "spec": spec_freq, "observed": observed}


def tolerance_days(spec_freq: Optional[str], s: pd.Series) -> int:
    """容忍天數＝max(spec 頻率對應, 觀測節奏對應)，上限 120；兩者皆無 → 日頻 5（最嚴）。

    **刻意只放寬、不收緊**（Level-2 ②決定）：spec 比觀測嚴（如 spec daily、實際月頻）若依 spec 收緊到 5 天，
    整條月頻序列的月底對齊會全部超界變 NaN（把「spec 寫錯」放大成「整條指標消失」）；改以觀測節奏為準＋
    `check_spec_vs_observed` 一律揭露不一致（fail loud）。負控：`tests/test_ffill_spec_mismatch_fail_loud.py::
    test_tolerance_numbers_unchanged`（daily spec＋月頻序列 → 45）與 `test_stricter_spec_is_not_tightened_and_still_reports`。
    """
    a = FREQ_TOLERANCE_DAYS.get(spec_freq or "", 0)
    b = FREQ_TOLERANCE_DAYS.get(infer_freq(s) or "", 0)
    return min(max(a, b, FREQ_TOLERANCE_DAYS["daily"]), _MAX_TOL)


def month_end_targets(*series: pd.Series) -> pd.DatetimeIndex:
    """各序列涵蓋期間的月底目標點；當月未完結時，最後一點取 min(月底, 各序列最新觀測日的最大值)。

    日頻序列終於月中時，以「實際最新觀測日」為最後目標（值＝最新觀測，不偽造月底值，也不因距月底 >容忍天數而剔除當月）。
    """
    idxs = []
    last_obs = []
    for s in series:
        if s is None or len(s) == 0:
            continue
        ss = s.dropna()
        if len(ss) == 0:
            continue
        ix = pd.DatetimeIndex(ss.index).sort_values()
        idxs.append(pd.Series(0, index=ix).resample("ME").last().index)
        last_obs.append(ix[-1])
    if not idxs:
        return pd.DatetimeIndex([])
    me = idxs[0]
    for x in idxs[1:]:
        me = me.union(x)
    me = pd.DatetimeIndex(sorted(me))
    newest = max(last_obs)
    if len(me) and newest < me[-1]:
        tail = newest
        if len(me) >= 2 and tail <= me[-2]:   # 防呆：最新觀測不晚於前一月底 → 保持月底點
            return me
        me = me[:-1].append(pd.DatetimeIndex([tail]))
    return me


def bounded_asof(
    s: pd.Series,
    target_index: pd.DatetimeIndex,
    spec_freq: Optional[str] = None,
    label: str = "",
    strict: bool = False,
) -> pd.Series:
    """把 s 對齊到 target_index：精確命中取原值；否則取「≤該日、且距今 ≤容忍天數」的最近觀測；超界 NaN。

    s 的 index 非 DatetimeIndex 或空 → 回全 NaN（不丟例外）。log：補 N 筆、超界 M 筆（僅計首筆觀測之後的目標日）。

    spec 與觀測節奏不一致（或 spec 未知）→ fail loud：`strict=True` 丟 `FreqSpecMismatch`；預設不中斷頁面，
    但一律發 `FreqSpecMismatchWarning`，並把明細放 `out.attrs["freq_mismatch"]` 供呼叫端揭露（容忍天數仍取 max，不因此偽造資料）。
    """
    target_index = pd.DatetimeIndex(target_index)
    if s is None or len(s) == 0:
        return pd.Series(float("nan"), index=target_index, dtype=float)
    ss = s.dropna()
    ss = ss[~ss.index.duplicated(keep="last")].sort_index()
    ss.index = pd.DatetimeIndex(ss.index)
    if len(ss) == 0:
        return pd.Series(float("nan"), index=target_index, dtype=float)
    _mm = check_spec_vs_observed(spec_freq, ss)
    if _mm is not None:
        _msg = f"[bounded_asof] {label or '?'} 頻率 spec 與觀測不符：{_mm}"
        if strict:
            raise FreqSpecMismatch(_msg)
        warnings.warn(_msg, FreqSpecMismatchWarning, stacklevel=2)
    tol = tolerance_days(spec_freq, ss)
    out = ss.reindex(target_index, method="ffill", tolerance=pd.Timedelta(days=tol))
    exact = int(target_index.isin(ss.index).sum())
    after_first = target_index >= ss.index[0]
    n_filled = int(out.notna().sum()) - exact
    n_over = int((out.isna() & after_first).sum())
    if _mm is not None:
        out.attrs["freq_mismatch"] = _mm
    if n_filled or n_over:
        print(f"[bounded_asof] {label or '?'} 承接 {n_filled} 筆（容忍 {tol} 天），超界缺值 {n_over} 筆",
              file=sys.stderr)
    return out

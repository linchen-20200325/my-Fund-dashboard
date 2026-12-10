"""組合淨值成長模擬曲線（共同交易日對齊；附錄 A §1、L1774／L1967：NAV 不可 ffill 偽造）。

舊作法：多基金 outer join → `ffill()` → `sum(axis=1)`。NAV 被前值承接（偽造每日值），且「上市前」NaN 在
`sum` 預設 skipna 下計為 0，新基金上市日曲線出現跳升（缺值被當 0）。

新作法：只取「所有納入基金皆有觀測」的共同交易日（inner），不填補；各檔以**共同起點**當日 NAV 為基準
折算投入本金，故起點總額＝Σ投入本金，之後只隨各檔淨值相對漲跌縮放。純函式，無 Streamlit 依賴。
"""
from __future__ import annotations

import math
from typing import Any, Mapping

import pandas as pd


def build_common_day_curve(
    series_by_code: Mapping[str, pd.Series],
    amount_by_code: Mapping[str, float],
) -> "dict[str, Any] | None":
    """回傳 {"total": Series, "start": Timestamp, "n_funds": int, "n_days": int, "n_dropped_days": int}；
    納入檔數 <1、共同交易日 <2 → None（資料不足，不畫、不補）。

    series_by_code：{code: NAV Series（DatetimeIndex）}；amount_by_code：{code: 投入 TWD（>0 才納入）}。
    NAV ≤0 或 NaN 的點視為缺值（先剔除）；任一基金有效點 <2 → 該檔不納入。不 ffill、不 bfill、不 fillna。
    投入金額 NaN／inf／≤0 的基金不納入。n_dropped_days＝聯集交易日 − 共同交易日（因缺任一檔觀測而剔除的日數，供揭露／log）。
    """
    cleaned: dict[str, pd.Series] = {}
    for code, s in series_by_code.items():
        amt = amount_by_code.get(code) or 0
        try:
            amt_f = float(amt)
        except (TypeError, ValueError):
            continue
        # 投入金額 NaN／inf／≤0 → 該檔不納入（NaN 乘進去會讓該檔貢獻靜默變 0，屬缺值當零）
        if s is None or not math.isfinite(amt_f) or amt_f <= 0:
            continue
        ss = pd.to_numeric(s, errors="coerce").dropna()
        ss = ss[ss > 0]
        if len(ss) < 2:
            continue
        ss = ss[~ss.index.duplicated(keep="last")].sort_index()
        cleaned[code] = ss
    if not cleaned:
        return None
    common = None
    union: set = set()
    for ss in cleaned.values():
        idx = ss.index
        common = idx if common is None else common.intersection(idx)
        union |= set(idx)
    if common is None or len(common) < 2:
        return None
    common = common.sort_values()
    cols = {
        code: (ss.loc[common] / float(ss.loc[common].iloc[0])) * float(amount_by_code[code])
        for code, ss in cleaned.items()
    }
    total = pd.DataFrame(cols).sum(axis=1)
    return {
        "total": total,
        "start": common[0],
        "n_funds": len(cleaned),
        "n_days": len(common),
        "n_dropped_days": len(union) - len(common),
    }

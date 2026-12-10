"""MoneyDJ「MM/DD」條目補年份的單一規則（BL-0065；#870 `fetch_nav` 規則抽出）。

規則：MM/DD 以 today.year−1／today.year／today.year+1 組三個候選，取離 today 最近者；
不存在的日期（非閏年 02/29、04/31）略過該候選；距離相同取較早者。
- 最近候選晚於 today（頁面不應有未來日期）→ 拒收，由呼叫端計數／log，**不推回去年造假**。
- 無任何合法候選 → None。
舊規則（只比月日：晚於今天 → 去年）有兩種失效：未來條目被補成「合理的去年假歷史」；
12/30 讀到 01/02 時不認為 01/02 晚於今天而補成約一年前。
`today` 必須是台灣日期（§4.5）。純函式、零依賴、不讀時鐘。
"""
from __future__ import annotations

import datetime as _dt
from typing import Optional


def nearest_candidate(mo: int, da: int, today: _dt.date) -> Optional[_dt.date]:
    cands = []
    for y in (today.year - 1, today.year, today.year + 1):
        try:
            cands.append(_dt.date(y, mo, da))
        except ValueError:
            continue
    if not cands:
        return None
    return min(cands, key=lambda c: (abs((c - today).days), c))


def resolve_mmdd(mo: int, da: int, today: _dt.date) -> Optional[_dt.date]:
    """最近候選且不晚於 today → 該日期；否則（無合法候選／為未來）→ None（呼叫端拒收並計數）。"""
    c = nearest_candidate(mo, da, today)
    return c if (c is not None and c <= today) else None

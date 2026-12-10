"""合計涵蓋範圍揭露（附錄 A §1 missing≠0；2026-12-10）。

T7 的總市值／總損益／總報酬只含「算得出市值」的部位。有任一部位因今日 NAV／匯率缺而被排除時，
合計是不完整的，必須講出「僅含 N／M 檔」，不得讓使用者把部分合計當成全部。純函式、無 Streamlit 依賴。
"""
from __future__ import annotations


def coverage_note(n_held: int, n_excluded: int) -> str | None:
    """回傳揭露句；沒有任何部位被排除（或無持倉）→ None（不顯示）。

    n_held：有持倉（units>0）的檔數 M；n_excluded：其中今日 NAV／匯率缺而未計入的檔數 X。
    N = M − X。輸入無效（負數、X>M）→ 以保守方式夾住，不丟例外。
    """
    m = max(int(n_held or 0), 0)
    x = min(max(int(n_excluded or 0), 0), m)
    if m == 0 or x == 0:
        return None
    return f"僅含 {m - x}／{m} 檔，未含今日匯率或淨值缺之 {x} 檔（其市值與損益為 ⬜，未併入合計）"

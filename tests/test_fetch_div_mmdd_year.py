"""BL-0061：fetch_div 配息列若只有 MM/DD，與淨值同一規則補年份（#1544 D7 未涵蓋 fetch_div；只留增量）。"""
import datetime as dt

import pytest


def _div_page(first_cell):
    return ("<table><tr><th>配息日</th><th>配息</th></tr>"
            f"<tr><td>{first_cell}</td><td>0.05</td></tr></table>")


class _R:
    def __init__(self, text):
        self.text = text


@pytest.mark.parametrize("cell,expect_dates", [
    ("12/31", ["2025-12-31"]),     # 台灣今天 2026-01-02：去年 12/31（舊：pandas 補系統今年 → 未來日期）
    ("01/05", []),                 # 晚於台灣今天 → 不收
    ("2026/01/01", ["2026-01-01"]),  # 完整日期不受影響
])
def test_fetch_div_mmdd_only_row(monkeypatch, cell, expect_dates):
    import repositories.fund.nav_metrics as NM
    monkeypatch.setattr(NM, "_tw_today", lambda: dt.date(2026, 1, 2))
    monkeypatch.setattr(NM, "fetch_url_with_retry", lambda *a, **k: _R(_div_page(cell)))
    fn = getattr(NM.fetch_div, "__wrapped__", NM.fetch_div)
    out = fn("TLMM0-" + cell.replace("/", ""))
    assert [d["date"] for d in out] == expect_dates

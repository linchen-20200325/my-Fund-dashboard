"""BL-0065／BL-0061：MM/DD 補年份單一規則（shared/mmdd_year.py）套到 _src_nav_30day／legacy 近30日／fetch_div。

跨年邊界：12/31→1/2、1/1 讀到 12/30、未來條目拒收（不補成去年）、02/29。"""
import datetime as dt

import pytest

from shared.mmdd_year import nearest_candidate, resolve_mmdd

D = dt.date


@pytest.mark.parametrize("mo,da,today,expect", [
    (12, 31, D(2026, 1, 2), D(2025, 12, 31)),     # 1/2 讀到 12/31 → 去年（跨年）
    (12, 30, D(2026, 1, 1), D(2025, 12, 30)),     # 1/1 讀到 12/30 → 去年
    (1, 2, D(2025, 12, 31), None),                # 12/31 讀到 01/02 → 明年（未來）→ 拒收（舊規則補成約一年前）
    (7, 11, D(2026, 7, 10), None),                # 未來 1 天 → 拒收（舊規則補成去年 7/11 造假）
    (7, 10, D(2026, 7, 10), D(2026, 7, 10)),      # 當日
    (2, 29, D(2026, 3, 1), None),                 # 2025／2026／2027 皆無 2/29
    (2, 29, D(2024, 3, 1), D(2024, 2, 29)),
    (13, 45, D(2026, 3, 1), None),
])
def test_resolve_mmdd(mo, da, today, expect):
    assert resolve_mmdd(mo, da, today) == expect


def test_infer_year_wrapper_matches_rule():
    from repositories.fund.sources import _infer_year_for_mmdd
    assert _infer_year_for_mmdd(12, 31, D(2026, 1, 2)) == 2025
    assert _infer_year_for_mmdd(1, 2, D(2025, 12, 31)) is None
    assert _infer_year_for_mmdd(7, 11, D(2026, 7, 10)) is None


def test_nearest_candidate_unchanged_for_parse_nav_html():
    from repositories.fund.nav_metrics import _mmdd_nearest_candidate
    assert _mmdd_nearest_candidate(12, 31, D(2026, 1, 2)) == nearest_candidate(12, 31, D(2026, 1, 2))


def test_legacy_and_nav30_call_sites_reject_none_not_crash():
    """原始碼守衛：兩個呼叫端都處理 None（不得把 None 當年份丟進 date()）。"""
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "repositories" / "fund"
    for name in ("sources.py", "fund_orchestration.py"):
        src = (root / name).read_text(encoding="utf-8")
        assert "if yr is None" in src or "if _yr is None" in src, name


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

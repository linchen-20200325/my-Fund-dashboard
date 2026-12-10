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


# ═════ BL-0071：被略過的列要計數並揭露，不再沉默 ═════
def _page(*rows):
    body = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in rows)
    return f"<table><tr><th>配息日</th><th>配息</th></tr>{body}</table>"


def _run(monkeypatch, html):
    import repositories.fund.nav_metrics as NM
    monkeypatch.setattr(NM, "_tw_today", lambda: dt.date(2026, 1, 2))
    monkeypatch.setattr(NM, "fetch_url_with_retry", lambda *a, **k: _R(html))
    fn = getattr(NM.fetch_div, "__wrapped__", NM.fetch_div)
    return fn("TLSK-" + str(abs(hash(html)) % 10**6))


def test_skipped_rows_are_counted_not_silent(monkeypatch):
    html = _page(("2025/12/01", "0.05"),      # 好列
                 ("113/12/10", "0.05"),       # 民國年（不猜）
                 ("2025/99/99", "0.05"),      # 壞日期
                 ("01/05", "0.05"),           # MM/DD 未來
                 ("2025/11/01", "—"))         # 缺金額
    out = _run(monkeypatch, html)
    assert [d["date"] for d in out] == ["2025-12-01"]
    sk = out.skipped
    assert sk["mmdd_rejected"] == 1 and sk["no_amount"] == 1
    assert sk["date_unparsed"] == 2             # 民國年 1 ＋ 壞日期 1（精確計數；不依賴 pandas 版本行為）
    assert isinstance(out, list)                 # 回傳形狀不變


def test_clean_page_has_zero_skipped(monkeypatch):
    out = _run(monkeypatch, _page(("2025/12/01", "0.05"), ("2025/11/01", "0.04")))
    assert len(out) == 2 and out.skipped == {"date_unparsed": 0, "mmdd_rejected": 0, "no_amount": 0}


def test_roc_year_is_never_guessed_into_a_gregorian_date(monkeypatch):
    out = _run(monkeypatch, _page(("113/12/10", "0.05")))
    assert [d["date"] for d in out if d["date"].startswith("2024-12-10")] == []


@pytest.mark.parametrize("cell", ["113/12/10", "113/1/5"])
def test_roc_year_counted_exactly_and_no_gregorian_row_even_if_pandas_parses(monkeypatch, cell):
    """明確規則：3 位數年份一律拒收並計入 date_unparsed；即使 pandas.to_datetime 能解析也不產出任何西元列。"""
    import repositories.fund.nav_metrics as NM
    real = NM.pd.to_datetime
    monkeypatch.setattr(NM.pd, "to_datetime", lambda *a, **k: real("2024-12-10"))   # 模擬「某版 pandas 不拋例外」
    out = _run(monkeypatch, _page((cell, "0.05")))
    assert list(out) == [] and out.skipped["date_unparsed"] == 1

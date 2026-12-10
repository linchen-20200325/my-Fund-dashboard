"""T7 合計涵蓋範圍揭露（附錄 A §1 missing≠0；2026-12-10）：有部位因今日匯率／淨值缺被排除時，合計必須揭露「僅含 N／M 檔」。"""
from pathlib import Path

from ui.helpers.portfolio.coverage_note import coverage_note

_SRC = Path(__file__).resolve().parents[1] / "ui" / "tab3_t7_ledger.py"


def test_partial_missing_discloses_n_of_m():
    t = coverage_note(5, 2)
    assert t is not None and "僅含 3／5 檔" in t and "2 檔" in t


def test_all_priced_or_no_holdings_no_disclosure():
    assert coverage_note(5, 0) is None
    assert coverage_note(0, 0) is None


def test_all_excluded_and_invalid_inputs_are_clamped():
    assert "僅含 0／3 檔" in coverage_note(3, 3)
    assert "僅含 0／2 檔" in coverage_note(2, 9)      # X>M 夾住，不出現負數
    assert coverage_note(-1, 1) is None and coverage_note(None, None) is None


def test_mutant_always_none_would_be_caught():
    """負控：若揭露函式被改成永遠回 None（隱藏不完整合計），部分缺的斷言必紅。"""
    def mutant(n_held, n_excluded):
        return None
    assert mutant(5, 2) is None
    assert coverage_note(5, 2) is not None


def test_t7_wires_disclosure_into_kpi_caption_and_compare_table():
    s = _SRC.read_text(encoding="utf-8")
    assert "coverage_note as _coverage_note" in s
    assert '"n_held": _n_held' in s                                   # summary 帶出 M
    assert '_coverage_note(_live_summary.get("n_held", 0)' in s       # 方案比較表主帳本揭露
    assert "_coverage_note(len(_pf_t7), len(_unpriced_funds))" in s   # 主 KPI caption 取代誤導的「全部 N 檔」
    # 有 unpriced 時不得落入「✅ KPI 已計入全部」分支
    i = s.index("elif _unpriced_funds:")
    j = s.index("✅ KPI 已計入全部")
    assert i < j
    assert "~~舊：今日匯率缺" not in s                                 # 不以刪除線並存舊行為

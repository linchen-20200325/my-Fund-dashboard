"""No-Fake（2026-12-03）：ui/components/mk_clock.py 不得再內嵌寫死的金融預設值。"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parent.parent / "ui" / "components" / "mk_clock.py"


def test_no_mock_indicators_constant():
    tree = ast.parse(_SRC.read_text(encoding="utf-8"))
    names = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    assert "_MOCK_INDICATORS" not in names


def test_missing_indicators_classify_unknown_not_default():
    pytest.importorskip("streamlit")
    pytest.importorskip("plotly")
    from ui.components.mk_clock import classify_phase

    phase, meta = classify_phase({})
    assert phase == "unknown"
    assert meta["zh"] == "資料不足"

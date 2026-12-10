# -*- coding: utf-8 -*-
"""BL-0148：HLD-4 摘要句的判斷次序（`ui_v2/hld/logic.py::_build_hld4`）特徵測試（現況，非新裁示）。

現況次序（上到下，先成立者勝）：
  1. 欄位當下值的區間壞了（`bad_range`：兩格都填、顛倒或格式不符）→「輸入尚未通過檢查」
  2. 設定讀不到（`window_unknown` 或 `rules_unknown`）→「⛔ 取數失敗：<訊息>」（不寫成「尚未設定」，2026-10-05 讀取失敗不說空）
  3. 已套用區間與門檻皆空 →「尚未設定區間…」
  4. 已套用區間本身不合法 →「輸入尚未通過檢查」
  5. 其餘 →「區間 … 至 … · 門檻 N 列」
先前沒有測試釘住第 1 與第 2 的先後（壞區間先於讀取失敗）。負控：互換 1、2 兩支 `if` 的順序 → 轉紅；
把第 2 支挪到第 3 支之後 → 轉紅。
"""
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

from ui_v2.hld import logic  # noqa: E402

BAD = "輸入尚未通過檢查"
ERR = "試算表讀取失敗（測試用訊息）"
READ_FAILED = logic.fetch_failed_text(ERR)


def _summary(*, applied=(None, None), fields=None, rules=(), settings_error=None,
             window_unknown=False, rules_unknown=False):
    block = logic._build_hld4(applied_window=applied, fields=fields or {}, rules=list(rules),
                              settings_error=settings_error, window_unknown=window_unknown,
                              rules_unknown=rules_unknown)
    return block["summary_text"]


def test_壞區間先於設定讀取失敗_欄位顛倒又讀不到_寫輸入尚未通過檢查():
    fields = {"window_start": "2026-06-30", "window_end": "2026-06-01"}
    for unknown in ({"window_unknown": True}, {"rules_unknown": True}, {"window_unknown": True, "rules_unknown": True}):
        assert _summary(fields=fields, settings_error=ERR, **unknown) == BAD


def test_壞區間_格式不符也先於設定讀取失敗():
    fields = {"window_start": "2026/06/01", "window_end": "2026-06-30"}
    assert _summary(fields=fields, settings_error=ERR, window_unknown=True) == BAD


@pytest.mark.parametrize("unknown", [{"window_unknown": True}, {"rules_unknown": True}])
def test_設定讀不到_寫取數失敗原文_不寫成尚未設定(unknown):
    out = _summary(settings_error=ERR, **unknown)
    assert out == READ_FAILED and "尚未設定" not in out


def test_設定讀不到先於已套用區間為空的尚未設定句():
    assert _summary(applied=(None, None), settings_error=ERR, window_unknown=True) == READ_FAILED


def test_設定讀不到也先於已套用區間不合法那一句():
    # 已套用區間顛倒（不是欄位當下值）：讀取失敗仍先判
    assert _summary(applied=("2026-06-30", "2026-06-01"), settings_error=ERR, window_unknown=True) == READ_FAILED


def test_沒有讀取失敗時_已套用區間不合法_寫輸入尚未通過檢查():
    assert _summary(applied=("2026-06-30", "2026-06-01")) == BAD


def test_沒有任何異常_各自的現況句():
    assert _summary() == "尚未設定區間；門檻一列也沒有；存檔停用"
    assert _summary(rules=[{"indicator": "x", "direction": ">", "value": "1"}]) == "尚未設定區間"
    assert _summary(applied=("2026-06-01", "2026-06-30")).startswith("區間 2026-06-01")

# -*- coding: utf-8 -*-
"""暗色 palette 守衛（fast lane；純運算）：客戶核准 #1296 c7477770308 D1／D2。

1) 12 值鎖：深色所有 hex 必須落在 `DARK_APPROVED_HEX`（12 個具名值）；研究候選不得入值。
2) 對比矩陣：實際配對（文字 ≥4.5；非文字 ≥3）；半透明先合成。公式與明亮檔相同（沿用 `test_ui_v3_token_contrast`）。
3) 負控：現編越界值／低對比配對，確認守衛真的會報（不改任何檔案）。
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

import ui_v3_guard_lib as lib  # noqa: F401
from ui_v3.design import tokens
from test_ui_v3_token_contrast import TEXT, UI, _rgb, failures, ratio

D = tokens.MODE_DARK
HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
RESEARCH_CANDIDATES = ("#a9b4c9", "#5a6c94")


def _dc(name: str):
    return _rgb(tokens.value_for(name, D))  # type: ignore[arg-type]


def _dt(tone: str, part: str):
    return _rgb(tokens.value_for(f"color.tone.{tone}", D)[part])  # type: ignore[index]


def _all_dark_hex() -> List[str]:
    out: List[str] = []
    for v in tokens.DARK_VALUES.values():
        out += list(v.values()) if hasattr(v, "values") else [v]
    return [str(x).lower() for x in out]


def out_of_set(values) -> List[str]:
    return sorted({v for v in values if v.lower() not in tokens.DARK_APPROVED_HEX})


def test_approved_set_is_exactly_twelve_distinct_values():
    assert len(tokens.DARK_APPROVED_HEX) == 12 == len(set(tokens.DARK_APPROVED_HEX))
    assert all(HEX.fullmatch(h) for h in tokens.DARK_APPROVED_HEX)


def test_every_dark_value_is_inside_the_twelve():
    assert out_of_set(_all_dark_hex()) == []
    assert not set(_all_dark_hex()) & set(RESEARCH_CANDIDATES)


def test_every_approved_value_is_actually_used():
    assert set(tokens.DARK_APPROVED_HEX) == set(_all_dark_hex())


def test_lock_negative_controls_report():
    assert out_of_set(_all_dark_hex() + ["#a9b4c9"]) == ["#a9b4c9"]
    assert out_of_set(["#e6edf4"]) == ["#e6edf4"]   # 差一階也要抓到


def test_light_mode_values_unchanged_by_dark_table():
    assert tokens.value_for("color.page.bg", tokens.MODE_LIGHT) == tokens.TOKENS["color.page.bg"].value


def dark_pairs() -> List[Tuple[str, Tuple[int, int, int], Tuple[int, int, int], float]]:
    page, surf, t1, t2 = _dc("color.page.bg"), _dc("color.surface"), _dc("color.text.primary"), _dc("color.text.secondary")
    sb, hov, sbt, sbt2 = _dc("color.sidebar.bg"), _dc("color.sidebar.bg2"), _dc("color.sidebar.text"), _dc("color.sidebar.text2")
    accent, primary, border = _dc("color.sidebar.accent"), _dc("color.primary"), _dc("color.card.border")
    out = [
        ("主文字 on 主背景", t1, page, TEXT), ("主文字 on 卡面", t1, surf, TEXT),
        ("次要文字 on 主背景", t2, page, TEXT), ("次要文字 on 卡面", t2, surf, TEXT),
        ("側欄文字 on 側欄底", sbt, sb, TEXT), ("側欄文字 on hover 底", sbt, hov, TEXT),
        ("側欄次要文字 on 側欄底", sbt2, sb, TEXT), ("側欄次要文字 on hover 底", sbt2, hov, TEXT),
        ("側欄強調 on 側欄底", accent, sb, UI), ("側欄強調 on hover 底", accent, hov, UI),
        ("側欄邊線 on 側欄底", _dc("color.sidebar.border"), sb, UI),
        ("primary on 卡面", primary, surf, UI), ("primary on 主背景", primary, page, UI),
        ("卡片邊線 on 主背景", border, page, UI), ("卡片邊線 on 卡面", border, surf, UI),
        ("系列 1 on 卡面", _dc("chart.series.1"), surf, UI), ("系列 2 on 卡面", _dc("chart.series.2"), surf, UI),
    ]
    pbg, pb, psel, pst, pf = (_dc("color.pill.bg"), _dc("color.pill.border"), _dc("color.pill.selected.bg"),
                              _dc("color.pill.selected.text"), _dc("color.pill.focus"))
    out += [("pill 選取：文字 on 選取底", pst, psel, TEXT), ("pill 未選：主文字 on pill 底", t1, pbg, TEXT),
            ("pill 邊線 on 卡面", pb, surf, UI), ("pill 邊線 on 主背景", pb, page, UI),
            ("pill 選取底 on 卡面", psel, surf, UI), ("pill 選取底 on 主背景", psel, page, UI),
            ("焦點環 on 卡面", pf, surf, UI), ("焦點環 on 主背景", pf, page, UI)]
    for tone in tokens.TONE_KEYS:
        out += [(f"chip {tone}：字 on 底", _dt(tone, "text"), _dt(tone, "background"), TEXT),
                (f"chip {tone}：邊 on 卡面", _dt(tone, "border"), surf, UI),
                (f"chip {tone}：邊 on 主背景", _dt(tone, "border"), page, UI)]
    return out


def test_every_dark_pairing_clears_its_threshold():
    assert failures(dark_pairs()) == []


def test_dark_key_ratios_match_independent_values():
    got = {label: ratio(fg, bg) for label, fg, bg, _ in dark_pairs()}
    assert abs(got["pill 選取：文字 on 選取底"] - 10.07) < 0.05   # GPT 重算值（c7477770308）
    assert got["主文字 on 卡面"] > 12 and got["次要文字 on 卡面"] >= 7


def test_dark_negative_controls_report():
    surf = _dc("color.surface")
    bad = [("假的暗灰字", _rgb("#3a4560"), surf, TEXT), ("假的暗邊線", _rgb("#2a3350"), surf, UI)]
    assert [f[0] for f in failures(bad)] == ["假的暗灰字", "假的暗邊線"]

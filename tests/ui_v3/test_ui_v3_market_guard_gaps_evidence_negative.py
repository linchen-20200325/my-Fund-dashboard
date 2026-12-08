# -*- coding: utf-8 -*-
"""O（非作者 QA）守衛缺口 (v)：S0 §2 第 3 列「不放行」欄的**負向內容約束**中，可編碼的部分（市場頁右 4 欄依據卡）。
契約：`docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md` §2 第 3 列；判定見 #1435 留言 c7513683055（P）。

| 契約字面 | 本檔 | 編碼方式 |
|---|---|---|
| 不新增內容與來源（「重點／資金／風險」無規格，不得自造） | **部分編碼** | 右欄的依據卡**只准** MKT-1／MKT-2／MKT-3 三張（順序不變）、標題 key 只准 `evidence_card_1~3`；沒有任何標題段落的整句等於「重點」「資金」「風險」。**不禁字**：既有 MKT-3 標題「資金與匯率」、Secondary「風險｜VIX」本來就含這些字，字掃會誤殺 |
| 依據卡沿既有逐列來源／資料日／缺值 | **部分編碼** | 每張卡的每一列必須帶「資料日」（`uv3-note` 的 `YYYY-MM-DD`）或「缺值」狀態 chip（`data-status-key`）。**NV：逐列來源**——現行列內沒有逐列來源欄位（來源在「來源與限制」摺疊區），不編碼、不宣稱 |
| 市場來源權利 UNKNOWN，不得出現「權利已核」 | 編碼 | 市場頁全部 markdown 不含「權利已核」 |
| FRED／H.15 HOLD；`DEC-2026-10-27-44` 不作權利依據 | **NV** | 是對放行決定與依據文件的限制，不是可由畫面文字判定的規格；不編碼 |

突變（測試內現編）：右欄多一張自造「重點」卡／標題換成「資金」／依據卡少一張或換序／某一列拿掉資料日與缺值 chip／頁面注入「權利已核」→ 守衛必須紅；還原綠。
範圍：AppTest（不載入瀏覽器 CSS）；Cloud／視覺未驗。
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

import market_stubs as ms
from ui_v3.adapters import market_page as adapter
from ui_v3.pages import mkt

APP = str(Path(__file__).resolve().parents[2] / "ui_v3" / "app_preview.py")
_ROW_SPLIT = '<div class="uv3-row">'
_HEADING_RE = re.compile(r'role="heading" aria-level="\d">(.*?)</div>', re.S)
_DATE_NOTE = re.compile(r'<span class="uv3-note">\d{4}-\d{2}-\d{2}</span>')
_TITLE_KEYS = ("evidence_card_1", "evidence_card_2", "evidence_card_3")
_SELF_MADE_HEADINGS = ("重點", "資金", "風險")


def _plain(html: str) -> str:
    return re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", html))


def evidence_violations(markdown_values: list) -> list:
    """`markdown_values`＝市場頁所有 markdown 的 HTML。"""
    out = []
    page = "\n".join(markdown_values)
    if "權利已核" in page:
        out.append(("出現「權利已核」（市場來源權利 UNKNOWN）",))
    cards = [(m.group(1), m.group(2), v) for v in markdown_values for m in [re.match(r'<div class="uv3-card" data-card="(MKT-\d)">(.*)</div>$', v, re.S)] if m]
    if tuple(c[0] for c in cards) != ("MKT-1", "MKT-2", "MKT-3"):
        out.append(("依據卡不是既有的 MKT-1～3（多卡、少卡或換序）", tuple(c[0] for c in cards)))
    keys = tuple(re.findall(r'data-pending-wording="(evidence_card_\d)"', "".join(c[2] for c in cards)))
    if keys != _TITLE_KEYS:
        out.append(("依據卡標題 key 不是既有的 evidence_card_1~3", keys))
    for code, body, whole in cards:
        for h in _HEADING_RE.findall(whole):
            if _plain(h) in _SELF_MADE_HEADINGS:
                out.append(("自造區名", code, _plain(h)))
        rows = body.split(_ROW_SPLIT)[1:]
        if not rows:
            out.append(("依據卡沒有任何逐列內容", code))
        for row in rows:
            if not (_DATE_NOTE.search(row) or 'data-status-key="missing"' in row):
                out.append(("列缺資料日也缺缺值標示", code, _plain(row)))
    return out


def _values(monkeypatch, *, view=None, table=None, patch=None) -> list:
    monkeypatch.setattr(adapter, "load", lambda sources: (ms.view(**(view or {})), ms.table(**(table or {}))))
    if patch:
        patch(monkeypatch)
    at = streamlit_testing.AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    return [str(m.value) for m in at.markdown]


SCENARIOS = {"正常": {}, "缺值": dict(table=dict(drop=("credit_spread_pct",), errors={"term_spread_pct": "x"}))}


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_evidence_cards_are_only_the_existing_three_with_date_or_missing_on_every_row(monkeypatch, name):
    vals = _values(monkeypatch, **SCENARIOS[name])
    assert evidence_violations(vals) == []
    assert sum('data-card="MKT-' in v for v in vals) == 3                       # 掃描不是空轉


def _add_card(vals):
    vals.append('<div class="uv3-card" data-card="MKT-4"><div class="uv3-hd uv3-hd4" role="heading" aria-level="4">重點</div><div class="uv3-row">x</div></div>')
    return vals


def _rename_heading(vals):
    return [v.replace("MKT-3 資金與匯率", "資金") if 'data-card="MKT-3"' in v else v for v in vals]


def _drop_card(vals):
    return [v for v in vals if 'data-card="MKT-2"' not in v]


def _swap(vals):
    i, j = [k for k, v in enumerate(vals) if 'data-card="MKT-1"' in v or 'data-card="MKT-2"' in v]
    vals[i], vals[j] = vals[j], vals[i]
    return vals


def _strip_date(vals):
    return [re.sub(r'<span class="uv3-note">[^<]*</span>', "", v, count=1) if 'data-card="MKT-1"' in v else v for v in vals]


def _rights(vals):
    return vals + ["<div>權利已核</div>"]


@pytest.mark.parametrize("mutator,needle", [(_add_card, "多卡"), (_rename_heading, "自造區名"), (_drop_card, "少卡"), (_swap, "換序"), (_strip_date, "缺資料日"), (_rights, "權利已核")],
                         ids=["多一張自造卡", "標題換成資金", "少一張", "換序", "拿掉資料日", "注入權利已核"])
def test_mutation_each_forbidden_change_turns_the_guard_red_and_restore_is_green(monkeypatch, mutator, needle):
    base = _values(monkeypatch)
    assert evidence_violations(base) == []                                      # 基線綠
    bad = evidence_violations(mutator(list(base)))
    assert bad, "突變後守衛沒有轉紅"
    monkeypatch.undo()
    assert evidence_violations(_values(monkeypatch)) == []                      # 還原＝綠


def test_mutation_runtime_removing_the_date_note_from_a_real_renderer_is_flagged(monkeypatch):
    """renderer 層突變：把 `fact_html` 輸出的資料日 note 拿掉（真的改頁面輸出，不是只改 HTML 字串）。"""
    real = mkt.fact_html
    vals = _values(monkeypatch, patch=lambda mp: mp.setattr(mkt, "fact_html", lambda f: re.sub(r'<span class="uv3-note">[^<]*</span>', "", real(f))))
    assert any(v[0] == "列缺資料日也缺缺值標示" for v in evidence_violations(vals))
    monkeypatch.undo()
    assert evidence_violations(_values(monkeypatch)) == []


def test_judge_does_not_ban_the_existing_words_in_existing_headings(monkeypatch):
    """負對照：既有標題「MKT-3 資金與匯率」含『資金』、Secondary「風險｜VIX」含『風險』，都是既有核准區名，守衛不得因字掃誤殺。"""
    vals = _values(monkeypatch)
    assert any("資金與匯率" in v for v in vals) and any("風險｜VIX" in v for v in vals)
    assert evidence_violations(vals) == []

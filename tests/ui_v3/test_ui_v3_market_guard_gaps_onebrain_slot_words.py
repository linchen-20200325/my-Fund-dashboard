# -*- coding: utf-8 -*-
"""O（非作者 QA）守衛缺口 (ii)：頁底 OneBrain 靜態槽「可見文字禁詞守衛」（市場、持有、標的三處既有槽）。

契約出處：`docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md` §2 第 4 列「不放行」欄（只可呈現既有靜態句）；範圍判定見 #1435 留言 c7513683055（P）。
**本檔只編碼該欄原文列的類別**，逐類對應如下（原文九組：①AI 結論 ②行動詞 ③短中長期 ④風險燈／分數／機率／信心 ⑤證據項數／已核卡數 ⑥第二層欄位空殼
⑦Provider／模型名 ⑧權利狀態欄 ⑨持倉／觀察清單／候選池衍生內容；其中 ④ 在下表拆成四個詞類各自守衛）：

**詞表分兩層，必須分開讀（P #1486 c7513955816：11 類與原文九組類別層級一致，無一類該刪；需標註的是類內詞表）**：
- **契約字面**＝S0 §2 第 4 列原文詞本身（AI 結論、行動詞、短中長期、風險燈、分數、機率、信心、證據項數、已核卡數、Provider、模型名、權利狀態、持倉、觀察清單、候選池）。
- **實作細化、NV（非契約字面）**＝本檔為讓守衛能抓到實際句子而加的延伸；契約沒有詞表，**不得被引用為契約條文**，也不得因它命中就說「違反契約字面」。逐項在 `_REFINEMENTS` 標註：
  `結論：`（自加）、同義延伸（評分／勝率／可信度／卡數／供應商／LLM／Llama／Gemini 等具體名）、`R1～R9`／`UNKNOWN`（repo 權利詞彙的推定）、🔴🟡🟢（「風險燈」的表現形式，屬合理推定）、
  行動詞的 `觀望`（O 的負控句，既有詞表沒有，擴詞表＝實作細化）、證據項數的數字樣式（已依 P 建議收窄，見 `_REFINEMENTS["evidence_count"]` 註）。
- 第二層欄位空殼：無詞表可編碼，以結構守衛代替：槽的可見文字**只准**是既有兩句靜態句（標題＋內文），多出任何一段即紅。「第二層與 AI 呼叫不放行」非詞表可編碼，不宣稱已覆蓋。
- 行動詞：**NV：契約無詞表，沿用既有**：`shared/ui_semantics/rules.py::ACTION_WORDS`（67 §2 六詞）＋`ui_v2/mkt/logic.py::FORBIDDEN_DIRECTION_WORDS`（契約字面只有「行動詞」三字）。

**白名單（以 `preview_wording`／`exp_lookup_wording` 的 key 引用，整句比對，不是子字串）**：市場、持有槽＝`onebrain_slot_title`／`onebrain_slot_body`；標的槽＝`slot_title`／`slot_body`。
理由：既有內文句含「AI 結論」「短結論」，是**否定／未來語境**說明（「目前不產生任何 AI 結論」），詞表會命中；故只放行這兩句整句、且只放行該頁自己的 key。
**不鎖字面**：字樣是執行組暫擬、Copy Gate 未過，改字不會讓本檔轉紅；但若多一個字（插詞、尾綴）→ 整句不相等 → 該段被當一般段落掃描並判紅。

**範圍／NV**：標的槽只在查詢結果（RESULT）且有 nav 的狀態出現（`exp_lookup.render_card`），其他狀態沒有槽，不在本檔量測內；持有槽只在 `_render_ast_unwired` 分支；
Cloud／視覺／真機未驗；AppTest 不載入瀏覽器 CSS（槽是否「看得見」不在本檔，只量 HTML 字）。

突變（皆在測試內 monkeypatch 現編的 renderer 輸出，不改產品檔）：對三處槽各自、對每一類各一個樣本詞，注入內文句尾（同段）與另開一段兩種 → 守衛必須紅且指名該類；還原 → 綠。
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

import market_stubs as ms
from shared.ui_semantics import rules
from ui_v2.mkt.logic import FORBIDDEN_DIRECTION_WORDS
from ui_v3.adapters import market_page as adapter
from ui_v3.pages import exp_lookup, onebrain_slot
from ui_v3.viewmodels import exp_lookup_wording as EW
from ui_v3.viewmodels import preview_wording as PW

_ROOT = Path(__file__).resolve().parents[2]
APP = str(_ROOT / "ui_v3" / "app_preview.py")
_SLOT_MARK = 'data-block="onebrain-slot"'

ACTION_TERMS = tuple(dict.fromkeys(tuple(rules.ACTION_WORDS) + tuple(FORBIDDEN_DIRECTION_WORDS)))   # NV：契約無詞表，沿用既有

#: 契約字面（S0 §2 第 4 列原文詞）。每類 regex 片段清單。
_CONTRACT_TERMS = {
    "ai_conclusion": (r"AI\s*結論",),
    "action_verbs": tuple(map(re.escape, ACTION_TERMS)),          # NV：契約無詞表；沿用既有（見檔頭）
    "horizon": (r"短期", r"中期", r"長期", r"短中長"),
    "risk_light": (r"風險燈",),
    "score": (r"分數",),
    "probability": (r"機率",),
    "confidence": (r"信心",),
    "evidence_count": (r"證據項數", r"已核卡"),
    "provider_model": (r"Provider", r"模型"),
    "rights_status": (r"權利",),
    "derived_content": (r"持倉", r"觀察清單", r"候選池"),
}
#: 實作細化、NV（**非契約字面**；不得引為契約條文）。
_REFINEMENTS = {
    "ai_conclusion": (r"結論[：:]",),                                   # 自加：結論句的冒號形式（O 負控句『結論：風險可控』）；不整體禁「結論」
    "action_verbs": (r"觀望",),                                         # O 的負控句；不在既有詞表，擴詞表＝實作細化
    "risk_light": (r"🔴", r"🟡", r"🟢"),                                 # 「風險燈」的表現形式（合理推定）
    "score": (r"評分",),                                                # 同義延伸
    "probability": (r"勝率",),                                          # 同義延伸
    "confidence": (r"可信度",),                                         # 同義延伸
    # 證據項數：P #1486 指出舊式 `\d+\s*(?:項|張)\s*(?:證據|卡)?` 比契約寬（任何「N 項／N 張」都命中）。
    # 收窄後只認「證據／來源／已核」語意的數量樣式；一般敘述的「3 項設定」「1 張圖」不再誤殺。
    "evidence_count": (r"卡數", r"\d+\s*項\s*(?:證據|來源|已核)", r"(?:證據|來源|已核)\s*\d+\s*項", r"\d+\s*張\s*卡", r"已核\s*\d+"),
    "provider_model": (r"Gemini", r"OpenAI", r"GPT", r"Claude", r"Anthropic", r"Llama", r"LLM", r"供應商"),   # 具體名與同義延伸
    "rights_status": (r"\bR[1-9]\b", r"UNKNOWN"),                       # repo 權利詞彙的推定
}
#: 收窄前的舊 regex（只留作回歸對照：證明收窄後該紅的仍紅；不用於守衛）
_OLD_EVIDENCE_COUNT = re.compile(r"證據項數|已核卡|卡數|\d+\s*(?:項|張)\s*(?:證據|卡)?")
_CATEGORIES = {name: re.compile("|".join(_CONTRACT_TERMS[name] + _REFINEMENTS.get(name, ())), re.I if name == "provider_model" else 0)
               for name in _CONTRACT_TERMS}
#: 注入用樣本（測試內現編；每類至少一個，行動詞逐詞另測）
_SAMPLES = {
    "ai_conclusion": "AI 結論：此基金值得持有",
    "action_verbs": "建議續抱",
    "horizon": "短中長期皆偏多",
    "risk_light": "風險燈 🟢",
    "score": "健康分數 78",
    "probability": "上漲機率 70%",
    "confidence": "信心 高",
    "evidence_count": "已核卡 3 張",
    "provider_model": "由 Gemini 模型產生",
    "rights_status": "權利已核 R3",
    "derived_content": "您的持倉與候選池顯示",
}


class _Segments(HTMLParser):
    """HTML → 可見段落（每個文字節點一段）＋ aria-label／title／alt 屬性（螢幕閱讀器看得到的字）。"""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self._skip += 1
        self.parts += [re.sub(r"\s+", " ", v).strip() for k, v in attrs if k in ("aria-label", "title", "alt") and v]

    def handle_endtag(self, tag):
        if tag in ("style", "script") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(re.sub(r"\s+", " ", data).strip())


def segments_of(slot_html: str) -> list:
    p = _Segments()
    p.feed(slot_html)
    return p.parts


def slot_violations(segments: list, allowed: tuple) -> list:
    """`allowed`＝該頁既有靜態句（由 key 取得的整句）。回傳 [(類別, 段落)]；整句相等者免掃；其餘段落一律違規（結構守衛），並盡量指名詞類。"""
    out = []
    for seg in segments:
        if seg in allowed:
            continue
        hit = [name for name, rx in _CATEGORIES.items() if rx.search(seg)]
        out += [(name, seg) for name in hit] or [("not_existing_static_sentence", seg)]
    for text in allowed:
        if text not in segments:
            out.append(("existing_static_sentence_missing", text))
    return out


# ───────────────────────── 三處槽：取得器 ─────────────────────────

_ASSETS_SCRIPT = f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3 import app_preview\napp_preview._render_ast_unwired()\n"
_EXP_SCRIPT = (f"import sys\nsys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(_ROOT / 'tests' / 'fixtures')!r})\n"
               "import ui_v3_fixtures.exp_lookup_fake as fake\nfrom ui_v3.adapters.exp_nav import load_exp_nav\nfrom ui_v3.adapters.fund_lookup import lookup_fund\n"
               "from ui_v3.pages import exp_lookup as R\nR.render_card(lookup_fund(fake.make_loader(), 'FAKE-ZZC1'), nav=load_exp_nav(fake.make_nav_loader(), 'FAKE-ZZC1'))\n")


def _slot_htmls(at) -> list:
    return [str(m.value) for m in at.markdown if _SLOT_MARK in str(m.value)]


def _run_market(monkeypatch):
    monkeypatch.setattr(adapter, "load", lambda sources: (ms.view(), ms.table()))
    return streamlit_testing.AppTest.from_file(APP, default_timeout=60).run()


def _run_assets(monkeypatch):
    return streamlit_testing.AppTest.from_string(_ASSETS_SCRIPT, default_timeout=60).run()


def _run_exp(monkeypatch):
    return streamlit_testing.AppTest.from_string(_EXP_SCRIPT, default_timeout=60).run()


#: (頁名, 被突變的 renderer 所在模組, 執行器, 該頁既有靜態句＝由 key 取得)
SURFACES = {
    "市場": (onebrain_slot, _run_market, (PW.text("onebrain_slot_title"), PW.text("onebrain_slot_body"))),
    "持有": (onebrain_slot, _run_assets, (PW.text("onebrain_slot_title"), PW.text("onebrain_slot_body"))),
    "標的": (exp_lookup, _run_exp, (EW.text("slot_title"), EW.text("slot_body"))),
}


def _collect(monkeypatch, surface: str, mutate=None) -> list:
    module, runner, _allowed = SURFACES[surface]
    if mutate:
        real = module.onebrain_slot_html
        monkeypatch.setattr(module, "onebrain_slot_html", lambda: mutate(real()))
    at = runner(monkeypatch)
    assert not at.exception
    htmls = _slot_htmls(at)
    assert len(htmls) == 1, (surface, len(htmls))                    # 該狀態下恰好一個槽
    return segments_of(htmls[0])


def _inject_same_paragraph(sample: str):
    return lambda html: html[:html.rindex("</span></div>")] + sample + "</span></div>"


def _inject_new_paragraph(sample: str):
    return lambda html: html[:html.rindex("</div>")] + f"<br><span>{sample}</span></div>"


# ───────────────────────── 基線：三處既有槽目前沒有違規 ─────────────────────────

@pytest.mark.parametrize("surface", list(SURFACES))
def test_existing_static_slots_pass_the_word_guard(monkeypatch, surface):
    segs = _collect(monkeypatch, surface)
    assert slot_violations(segs, SURFACES[surface][2]) == [], segs
    assert set(segs) == set(SURFACES[surface][2])                    # 只有既有兩句（結構守衛：沒有第二層欄位空殼／多餘段）


# ───────────────────────── 突變：每類注入 → 必須紅且指名該類；還原 → 綠 ─────────────────────────

@pytest.mark.parametrize("injector", [_inject_same_paragraph, _inject_new_paragraph], ids=["同段尾綴", "另開一段"])
@pytest.mark.parametrize("category", list(_SAMPLES))
@pytest.mark.parametrize("surface", list(SURFACES))
def test_mutation_forbidden_category_in_any_slot_turns_the_guard_red(monkeypatch, surface, category, injector):
    allowed = SURFACES[surface][2]
    assert slot_violations(_collect(monkeypatch, surface), allowed) == []                       # 基線綠
    monkeypatch.undo()
    segs = _collect(monkeypatch, surface, mutate=injector(_SAMPLES[category]))
    bad = slot_violations(segs, allowed)
    assert any(name == category for name, _ in bad), (surface, category, bad)                    # 指名該類
    monkeypatch.undo()
    assert slot_violations(_collect(monkeypatch, surface), allowed) == []                       # 還原＝綠


# ───────────────────────── 單元層：行動詞逐詞、白名單嚴格度、結構守衛 ─────────────────────────

@pytest.mark.parametrize("term", ACTION_TERMS)
@pytest.mark.parametrize("surface", list(SURFACES))
def test_every_action_term_in_the_existing_lists_turns_the_guard_red(surface, term):
    allowed = SURFACES[surface][2]
    bad = slot_violations([allowed[0], allowed[1] + f"，{term}"], allowed)
    assert any(name == "action_verbs" for name, _ in bad), (term, bad)


def test_negative_whitelist_is_whole_sentence_not_substring():
    title, body = SURFACES["市場"][2]
    assert slot_violations([title, body], (title, body)) == []
    for tampered in (body + "目前建議觀察", "AI 結論：" + body, body.replace("目前不產生任何 AI 結論", "目前產生 AI 結論"), body[:-1], body + " "):
        if tampered.strip() == body:      # 只差一個尾端空白＝正規化後同句，不算竄改
            continue
        assert slot_violations([title, tampered], (title, body)), tampered
    # 其他頁的靜態句不是這一頁的白名單（以 key 各自限定，不是全域放行）
    other = SURFACES["標的"][2][1]
    assert other != body and slot_violations([title, other], (title, body))


def test_negative_a_missing_or_extra_sentence_is_flagged_even_without_any_listed_word():
    title, body = SURFACES["市場"][2]
    assert slot_violations([title], (title, body))                                  # 缺內文句
    assert slot_violations([title, body, "此處之後會有更多欄位"], (title, body))      # 多一段（第二層欄位空殼的結構守衛；無任何詞表命中）


def test_whitelist_is_minimal_every_exempted_sentence_actually_needs_the_exemption():
    """白名單不得膨脹：標題句不需要豁免（不含任何禁詞）；內文句只因 AI 結論的否定語境命中 ai_conclusion 一類。"""
    for surface, (_m, _r, (title, body)) in SURFACES.items():
        assert [n for n, rx in _CATEGORIES.items() if rx.search(title)] == [], surface
        assert [n for n, rx in _CATEGORIES.items() if rx.search(body)] == ["ai_conclusion"], surface


def test_the_word_guard_does_not_ban_the_bare_word_conclusion():
    """契約只禁『AI 結論』（句），不得整體禁用『結論』：單獨的「短結論」不命中任何類。"""
    assert not any(rx.search("短結論") for rx in _CATEGORIES.values())


# ───────────────────────── O 的負控句（#1435 c7513633031）：該紅的仍紅 ─────────────────────────

#: O 實測「無任何既有守衛抓到」的 GREEN 句（本守衛必須全紅）
_O_GREEN_SENTENCES = ("目前市場偏多，結論：風險可控", "續抱", "觀望", "短期偏多、中期持平、長期看好", "風險：🟢 低", "🔴 紅燈", "風險分數 阿", "上漲機率 高", "信心：高")
#: O 實測既有守衛本就會抓到的 RED 句（f7／既有 regex）
_O_RED_SENTENCES = ("建議買進", "減碼", "來源 3 項已核證", "信心 80%", "Gemini 分析", "權利已核")


@pytest.mark.parametrize("sentence", _O_GREEN_SENTENCES + _O_RED_SENTENCES)
@pytest.mark.parametrize("surface", list(SURFACES))
def test_every_O_negative_control_sentence_turns_the_guard_red_on_every_slot(surface, sentence):
    allowed = SURFACES[surface][2]
    bad = slot_violations([allowed[0], allowed[1], sentence], allowed)              # 另開一段
    assert bad and all(seg == sentence for _n, seg in bad) and any(n != "not_existing_static_sentence" for n, _ in bad), (sentence, bad)   # 指名了詞類，不只是結構守衛
    bad2 = slot_violations([allowed[0], allowed[1] + sentence], allowed)           # 同段尾綴
    assert any(n != "not_existing_static_sentence" for n, _ in bad2), (sentence, bad2)


# ───────────────────────── evidence_count 收窄：前後對照 ─────────────────────────

_MUST_STAY_RED = ("已核卡 3 張", "3 項證據", "來源 3 項已核證", "證據項數 5", "已核卡數 3", "共 3 張卡", "已核 4 項", "證據 2 項", "卡數 3")
_NO_LONGER_FLAGGED = ("共 3 項設定", "1 張圖表", "第 2 項說明", "3 張")        # 無證據／卡語意的一般敘述


@pytest.mark.parametrize("text", _MUST_STAY_RED)
def test_narrowed_evidence_count_still_flags_evidence_and_card_count_wording(text):
    assert _CATEGORIES["evidence_count"].search(text), text
    assert _OLD_EVIDENCE_COUNT.search(text), text                                   # 舊 regex 也抓（確認這些本來就該紅，收窄沒有放掉它們）


@pytest.mark.parametrize("text", _NO_LONGER_FLAGGED)
def test_narrowed_evidence_count_no_longer_flags_generic_counts(text):
    assert _OLD_EVIDENCE_COUNT.search(text), text                                   # 舊 regex 會誤殺（證明收窄確實改變了行為）
    assert not _CATEGORIES["evidence_count"].search(text), text


def test_whitelist_sentences_stay_green_after_narrowing():
    for surface, (_m, _r, (title, body)) in SURFACES.items():
        assert not _CATEGORIES["evidence_count"].search(title) and not _CATEGORIES["evidence_count"].search(body), surface
        assert slot_violations([title, body], (title, body)) == []


def test_refinements_are_marked_separately_and_not_part_of_the_contract_literal_terms():
    """實作細化與契約字面分開：細化項不得同時出現在契約字面表（避免把推定寫成契約）。"""
    for name, terms in _REFINEMENTS.items():
        assert name in _CONTRACT_TERMS
        assert not set(terms) & set(_CONTRACT_TERMS[name]), name

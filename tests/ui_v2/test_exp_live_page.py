# -*- coding: utf-8 -*-
"""標的探索正式模式的執行期測試（slow lane；需要 streamlit）。

依據客戶 2026-10-13 裁示（B 線標的探索正式模式第一批）與 docs/v2/49_data_integration_plan.md §4.7 第 4 點：
- 把 `page` 模組上的 `fixtures` 換成「一存取就拋錯」的替身，正式模式照樣渲染完成（正控：示範模式必炸）；
- 篩選條件**只有成功儲存的才生效**：輸入欄填了不存 → 結論列與候選清單不動；按存檔 → 下一次重跑才套用；
- 基本資料缺欄：基金照列、缺的格「⬜ 資料未備：<原因>」，畫面上沒有示意字樣、沒有 None；
- `EXP-4` 一成一敗：畫面照實寫哪一鍵成功、哪一鍵失敗。

載入與寫入函式用替身（`tests/ui_v2/_exp_live_stub.py`），不呼叫 `source`、不打任何網路。
"""

import html
import json
import pathlib
import re
import sys

import pytest

# 整檔標 slow：畫面測試不進 fast lane（守衛：tests/ui_v2/test_ui_v2_lane_guards.py）。
pytestmark = pytest.mark.slow

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_HERE))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

import _exp_live_stub as STUB  # noqa: E402
import _exp_wired_fixture as WF  # noqa: E402
from ui_v2 import plain, sections  # noqa: E402
from ui_v2.exp import live, logic, page  # noqa: E402

# Phase 3 P0-①（44 第七節第三小節之七其二）：正式模式一般畫面的欄位鍵改中文名、失敗原文移到跨頁的原始訊息、
# `EXP-1`「欄位」改下拉選單。以下兩支是本檔改定位／改字面期望用的小工具（斷言本身沒有拿掉）。
_CODE_HEAD = plain.key_name(logic.CODE_COLUMN)   # 「基金代碼」


def _raw_texts(at) -> str:
    return "\n".join(e["text"] for e in at.session_state[plain.RAW_STATE]["exp"]["entries"])


def _pick_field(at, key, field):
    """`EXP-1`「欄位」下拉：以中文名找到那一個選項（底層值仍是欄位鍵）。"""
    box = at.selectbox(key=key)
    return box.select_index(box.options.index(plain.key_name(field)))

_MARK = "正式路徑碰到 fixtures"


_SCRIPT_LIVE = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
sys.path.insert(0, {str(_HERE)!r})
import _exp_live_stub as STUB
from ui_v2.exp import page
page.render(load_live=STUB.load_live, save_live=STUB.save_setting)
"""

_SCRIPT_DEMO = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
from ui_v2.exp import page
page.render()
"""


@pytest.fixture(autouse=True)
def _clean_stub():
    STUB.reset()
    yield
    STUB.reset()


def _run(script, monkeypatch):
    from streamlit.testing.v1 import AppTest

    assert not hasattr(page, "fixtures")   # No-Fake：產品頁已無 fixtures 屬性（比原「碰到就炸」更強）
    at = AppTest.from_string(script, default_timeout=60)
    at.run()
    return at


def _text(at) -> str:
    out = [html.unescape(e.value) for e in at.markdown] + [e.value for e in at.caption]
    out += [e.label for e in at.button] + [e.label for e in at.expander] + [e.label for e in at.checkbox]
    return "\n".join(out)


def _lamp(at) -> str:
    hits = [m.group(1) for e in at.markdown for m in re.finditer(r'class="exp-lamp-text">(.*?)</span>', e.value)]
    assert len(hits) == 1, hits
    return html.unescape(hits[0])


def _ok(at):
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_正式模式_fixtures一碰就炸也照樣渲染_缺欄照寫_沒有示意字樣(monkeypatch):
    STUB.STORE["exp_filter_rules"] = json.dumps([{"field": "fund_code", "op": "不等於", "value": "C03"}],
                                                ensure_ascii=False)
    STUB.STORE["exp_visible_columns"] = json.dumps(list(logic.COLUMN_ORDER))
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    text = _text(at)
    assert _MARK not in text
    assert _lamp(at) == "目前條件下有 2 檔"
    assert "◇ 資料未備：基本資料尚未接入" in text and "◇ 資料未備：淨值尚未接入" in text  # 2026-10-17 ◆／◇ 小批：正式模式「⬜ 資料未備」改 ◇（44 第七節第三小節之七其四；示範模式照舊）
    assert "⬜ 資料未備" not in text
    assert f"<th>{_CODE_HEAD}</th>" in text and ">A01</td>" in text and ">B02</td>" in text and ">C03</td>" not in text
    assert "示意" not in text and "None" not in text
    assert not at.warning  # 沒有 session state 與 widget 預設值相衝的警告
    assert not re.search(r"·\s*情境 ", text)


def test_正控_不傳載入函式只畫標準空態_不碰夾具(monkeypatch):
    """正控（No-Fake 重寫）：原「同一個替身之下示範模式一定會炸」的前提（page 有 fixtures、不傳載入函式走示範）已不存在。
    現在不傳載入函式只畫標準空態：不例外、不讀任何夾具、沒有示意字樣、沒有數字。"""
    at = _run(_SCRIPT_DEMO, monkeypatch)
    assert not at.exception, [e.value for e in at.exception]
    blocks = [e.value for e in at.markdown]
    assert any('data-block="ui-v2-unloaded"' in b for b in blocks), blocks
    text = "\n".join(blocks)
    assert "尚未載入合法真資料" in text and "示意" not in text and _MARK not in text
    assert not hasattr(page, "fixtures")


def test_只吃已存值_填了不存不生效_存檔後下一次重跑才套用(monkeypatch):
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    assert _lamp(at) == logic.TEXT_NO_CONDITION
    at.button(key="exp1live_btn_0").click().run()            # 新增條件
    _ok(at)
    _pick_field(at, "exp1live_1_field", "fund_code")
    at.text_input(key="exp1live_1_op").input("等於")
    at.text_input(key="exp1live_1_value").input("A01").run()
    _ok(at)
    assert _lamp(at) == logic.TEXT_NO_CONDITION              # 未存：正式結果不動
    assert logic.TEXT_UNSAVED_RULES in _text(at)
    assert STUB.SAVES == []
    at.button(key="exp1live_btn_1").click().run()            # 存檔
    _ok(at)
    assert STUB.SAVES == [("exp_filter_rules", '[{"field": "fund_code", "op": "等於", "value": "A01"}]', "rules")]
    assert _lamp(at) == "目前條件下有 1 檔"                    # 重跑重新讀已存值 → 生效
    assert logic.TEXT_UNSAVED_RULES not in _text(at)
    assert live.TEXT_SAVED in _text(at)


def test_存檔失敗_條件列留在畫面上_正式結果不變(monkeypatch):
    STUB.FAIL_KEYS.add("exp_filter_rules")
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    at.button(key="exp1live_btn_0").click().run()
    _pick_field(at, "exp1live_1_field", "fund_code")
    at.text_input(key="exp1live_1_op").input("等於")
    at.text_input(key="exp1live_1_value").input("A01").run()
    at.button(key="exp1live_btn_1").click().run()
    _ok(at)
    text = _text(at)
    raw = "存檔寫入失敗：exp_filter_rules：exp_filter_rules 寫入失敗（測試注入）"
    # 失敗訊息（替身回的是整句中文、不帶上游英文字樣）照 `plain._looks_raw` 判定留在一般畫面，鍵名照換中文。
    assert plain.plain_text(raw, page="exp", code="EXP-1") in text
    assert "存檔寫入失敗：" in text and raw.split("：")[1] not in text.replace("寫入失敗（測試注入）", "")
    assert at.text_input(key="exp1live_1_value").value == "A01"
    assert _lamp(at) == logic.TEXT_NO_CONDITION


def test_EXP4一成一敗_畫面照實寫哪一鍵成功哪一鍵失敗(monkeypatch):
    STUB.FAIL_KEYS.add("exp_sort_column")
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    at.checkbox(key="exp4live_col_ccy").check().run()
    _ok(at)
    assert live.TEXT_UNSAVED_EXP4 in _text(at)
    at.button(key="exp4live_btn_0").click().run()
    _ok(at)
    text = _text(at)
    assert f"{plain.key_name('exp_visible_columns')}：已存檔" in text
    raw = "存檔寫入失敗：exp_sort_column：exp_sort_column 寫入失敗（測試注入）"
    # 失敗訊息（替身回的是整句中文、不帶上游英文字樣）照 `plain._looks_raw` 判定留在一般畫面，鍵名照換中文。
    assert plain.plain_text(raw, page="exp", code="EXP-4") in text
    assert "存檔寫入失敗：" in text and raw.split("：")[1] not in text.replace("寫入失敗（測試注入）", "")
    assert STUB.STORE == {"exp_visible_columns": '["ccy"]'}


def test_EXP4五項與草稿四項的差異_正式模式真的畫在畫面上_不是只寫在原始碼(monkeypatch):
    """補回退役 test_exp_page #30（示範入口已退役；EXP-4 `detail_lines` 那一句在正式模式仍被渲染）。

    承重事實三個：五項 vs 草稿四項、這是一次視覺元件增加、授權來自總管派工指定而非客戶裁示。
    只看渲染結果、不掃原始碼；負控：把 `ui_v2/exp/logic.py` EXP-4 `detail_lines` 那句刪掉 → 轉紅。
    """
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    shown = "".join(html.unescape(e.value) for e in at.markdown if "<style>" not in e.value)
    assert "可選欄位四項" in shown, "草稿的四項這個事實沒有出現在畫面上"
    assert "五項" in shown
    assert "視覺元件增加" in shown
    assert "AI 總管，本輪派工指定" in shown
    assert "不是客戶裁示" in shown
    # 常態資訊：已存設定不同（全勾／只勾一欄）也都在，不是只有某一情境才出現。
    for saved in (list(logic.COLUMN_ORDER), [logic.COLUMN_ORDER[0]]):
        STUB.reset()
        STUB.STORE["exp_visible_columns"] = json.dumps(saved)
        other = _ok(_run(_SCRIPT_LIVE, monkeypatch))
        text = "".join(html.unescape(e.value) for e in other.markdown if "<style>" not in e.value)
        assert "可選欄位四項" in text and "視覺元件增加" in text, saved


def test_EXP5加入觀察清單_寫已存與勾起的聯集(monkeypatch):
    STUB.STORE["exp_filter_rules"] = json.dumps([{"field": "fund_code", "op": "不等於", "value": "C03"}],
                                                ensure_ascii=False)
    STUB.STORE["exp_watchlist"] = '["Z09"]'
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    # ~~at.checkbox(key="exp2_觀察清單_A01__live").check().run()~~ → BL-0250 批次 3-B（44 第七節第三小節之十三；有意識的更正，
    # 不是漏刪）：正式模式每列兩組勾選框改為兩份多選清單；本條驗的「寫已存與勾起的聯集」照舊，只換輸入元件。
    at.multiselect(key="exp2live_pick_watch").select("A01").run()
    _ok(at)
    at.button(key="exp5live_btn_0").click().run()
    _ok(at)
    assert STUB.STORE["exp_watchlist"] == '["A01", "Z09"]'


# ═════════════════════ 2026-10-13 稽核 L 回修：讀失敗 → 恢復 → 存檔，不得用空值蓋掉雲端 ═════════════════════

_SAVED_RULES = json.dumps([{"field": "fund_code", "op": "不等於", "value": "C03"}], ensure_ascii=False)


def _first_rule_id(at) -> str:
    ids = sorted({t.key.split("_")[1] for t in at.text_input if t.key and t.key.startswith("exp1live_")})
    assert len(ids) == 1, ids
    return ids[0]


def test_讀失敗那一輪_不建EXP4勾選框_新增條件與存檔都停用(monkeypatch):
    STUB.READ_ERROR.append("讀設定失敗（測試注入）")
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    keys = {c.key for c in at.checkbox}
    assert not [k for k in keys if k and k.startswith("exp4live_col_")]
    assert not [s for s in at.selectbox if s.key == "exp4live_sort"]
    assert at.button(key="exp1live_btn_0").disabled                 # 新增條件
    for key in ("exp1live_btn_1", "exp4live_btn_0", "exp5live_btn_0"):
        assert at.button(key=key).disabled, key
    assert "讀設定失敗（測試注入）" not in _text(at)                 # 原文移到跨頁的原始訊息
    assert "讀設定失敗（測試注入）" in _raw_texts(at)
    # ~~assert "⛔ 使用者設定 取數失敗" in _text(at)~~ → 2026-10-17 Phase 3 P0-②（44 第七節第三小節之七其二第 3 條；
    # 有意識的更正，不是漏刪）：同源失敗摘要只在頁首資料狀態行出現一次；那一句換成「⛔ 取數失敗：使用者設定」。
    # ~~`"⛔ 取數失敗：使用者設定" in _text(at)`（頁首資料狀態行）~~ → 3-C U9：頁首改主要原因一行（BL-0250 批次 3-C；`DEC-2026-10-21-01`、`-02`；有意識的政策變更，不是漏刪）。
    assert "⛔ 主要原因：使用者設定取數失敗" in _text(at)
    assert "⛔ 使用者設定 取數失敗" not in _text(at)


def test_讀失敗後恢復_輸入欄改回已存值_存檔不寫空值(monkeypatch):
    STUB.STORE["exp_visible_columns"] = '["fund_name", "nav_date"]'
    STUB.STORE["exp_sort_column"] = '["nav_date"]'
    STUB.STORE["exp_filter_rules"] = _SAVED_RULES
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))                      # 第一輪：讀得到，以已存值填
    assert at.checkbox(key="exp4live_col_nav_date").value is True
    STUB.READ_ERROR.append("讀設定失敗（測試注入）")
    _ok(at.run())                                                  # 第二輪：讀失敗
    STUB.READ_ERROR.clear()
    _ok(at.run())                                                  # 第三輪：恢復
    assert at.checkbox(key="exp4live_col_fund_name").value is True
    assert at.checkbox(key="exp4live_col_nav_date").value is True
    assert at.selectbox(key="exp4live_sort").value == logic.COLUMN_LABELS["nav_date"]
    assert at.text_input(key="exp1live_" + _first_rule_id(at) + "_value").value == "C03"
    at.button(key="exp4live_btn_0").click().run()                  # 存檔：寫回的是已存值，不是空值
    _ok(at)
    at.button(key="exp1live_btn_1").click().run()
    _ok(at)
    assert ("exp_visible_columns", '["fund_name", "nav_date"]', "list") in STUB.SAVES
    assert ("exp_sort_column", '["nav_date"]', "list") in STUB.SAVES
    assert ("exp_filter_rules", _SAVED_RULES, "rules") in STUB.SAVES
    assert STUB.STORE["exp_visible_columns"] == '["fund_name", "nav_date"]'
    assert STUB.STORE["exp_filter_rules"] == _SAVED_RULES


def test_他處改了設定_重跑後輸入欄改成新的已存值(monkeypatch):
    STUB.STORE["exp_visible_columns"] = '["fund_name"]'
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    assert at.checkbox(key="exp4live_col_fund_name").value is True
    at.checkbox(key="exp4live_col_ccy").check().run()               # 使用者動了一格、沒存
    _ok(at)
    STUB.STORE["exp_visible_columns"] = '["nav_date"]'             # 別處（例如設定與診斷）改了
    _ok(at.run())
    assert at.checkbox(key="exp4live_col_nav_date").value is True
    assert at.checkbox(key="exp4live_col_fund_name").value is False
    assert at.checkbox(key="exp4live_col_ccy").value is False


def test_存檔成功後_同一份結果不被當成他處改了而清掉_已存檔照樣顯示(monkeypatch):
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    at.checkbox(key="exp4live_col_ccy").check().run()
    at.button(key="exp4live_btn_0").click().run()
    _ok(at)
    assert live.TEXT_SAVED in _text(at)
    assert at.checkbox(key="exp4live_col_ccy").value is True


# ═════════════════════ 客戶 2026-10-13 裁示：條件作用在資料未備欄位 → 無法判定 ═════════════════════


def test_條件作用在資料未備欄位_畫面照列並標無法判定_結論列灰燈不紅(monkeypatch):
    STUB.STORE["exp_filter_rules"] = json.dumps(
        [{"field": "fund_code", "op": "不等於", "value": "C03"}, {"field": "ccy", "op": "等於", "value": "USD"}],
        ensure_ascii=False)
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    text = _text(at)
    assert _lamp(at) == "目前條件下沒有符合的基金；另有 2 檔無法判定"
    assert "⛔" not in "".join(m.group(0) for e in at.markdown
                               for m in re.finditer(r'class="exp-lamp".*?</div>', e.value, re.S))
    assert f"<th>{_CODE_HEAD}</th><th>篩選判定</th>" in text
    assert text.count(f"⬜ 無法判定（資料未備：{plain.key_name('ccy')}）") == 2
    assert ">A01</td>" in text and ">B02</td>" in text and ">C03</td>" not in text
    assert "<th>無法判定</th>" in text                                    # EXP-7 第四欄


def test_大於小於填了非數字_存檔停用_存檔區寫明_改成數字後才可存(monkeypatch):
    """總管 2026-10-13 決定（比照 Q-07 前例）：停用存檔、寫明哪一列；不自動修正、不丟棄那一列。"""
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    at.button(key="exp1live_btn_0").click().run()            # 新增條件
    rule_id = _first_rule_id(at)
    _pick_field(at, f"exp1live_{rule_id}_field", "mgmt_fee_rate_pct")
    at.text_input(key=f"exp1live_{rule_id}_op").input("大於")
    at.text_input(key=f"exp1live_{rule_id}_value").input("abc").run()
    _ok(at)
    line = "第 1 列：條件數值「abc」不是數值，大於／小於只能比數值"
    assert at.button(key="exp1live_btn_1").disabled
    assert line in _text(at)
    assert at.text_input(key=f"exp1live_{rule_id}_value").value == "abc"   # 不改、不丟
    assert STUB.SAVES == []
    at.text_input(key=f"exp1live_{rule_id}_value").input("1.5").run()
    _ok(at)
    assert not at.button(key="exp1live_btn_1").disabled
    assert line not in _text(at)
    at.button(key="exp1live_btn_1").click().run()
    _ok(at)
    assert STUB.SAVES == [("exp_filter_rules",
                           '[{"field": "mgmt_fee_rate_pct", "op": "大於", "value": "1.5"}]', "rules")]


# ───────────────────────── 2026-10-14 C2 接線：基本資料、淨值、配息比 ─────────────────────────

_ALL_RULES = json.dumps([{"field": "fund_code", "op": "不等於", "value": "ZZZ"}], ensure_ascii=False)


def _wired_store():
    STUB.WIRED.append(True)
    STUB.STORE["exp_filter_rules"] = _ALL_RULES
    STUB.STORE["exp_visible_columns"] = json.dumps(list(logic.COLUMN_ORDER))


def _raw_table(at) -> str:
    hits = [e.value for e in at.markdown if 'class="exp-table"' in e.value and f"<th>{_CODE_HEAD}</th>" in e.value]
    assert len(hits) == 1, len(hits)                 # EXP-2 那一張（EXP-7 另有一張，不含代碼欄）
    return hits[0]


def test_C2接線_代碼欄第一欄_沒有新增欄位_舊淨值與無配息照裁示寫(monkeypatch):
    _wired_store()
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    table = _raw_table(at)
    heads = [html.unescape(h) for h in re.findall(r"<th>(.*?)</th>", table)]
    assert heads == [_CODE_HEAD] + [plain.key_name(logic.COLUMN_LABELS[c]) for c in logic.COLUMN_ORDER]   # 規則 2、10
    text = html.unescape(table)
    assert "◇ 資料未備：最近一筆淨值 2026-10-03，已超過 10 日" in text                       # 規則 11；◆／◇ 小批起正式模式改 ◇
    assert ">2026-10-04<" in text                                                              # 10 天照用
    assert "⬜ 不適用：近 12 個月無配息" in text and "0.00%" not in text                       # 規則 13
    assert ">6.00%<" in text
    # ~~`text.count('class="exp-src"') >= 8`（規則 10：格內來源標示）~~ → 3-C：結果清單格內只留值，來源在每列展開（BL-0250 批次 3-C；`DEC-2026-10-21-01`、`-02`；有意識的政策變更，不是漏刪）。
    assert text.count('class="exp-src"') == 0 and text.count('<details class="exp-rowsrc">') >= 8
    # 遮蔽：那一格的失敗原文移到跨頁的原始訊息（Phase 3 P0-①），遮蔽照舊在原文上做、秘密值哪裡都不出現。
    assert "‹已遮蔽›" in _raw_texts(at) and WF.SECRET not in text and WF.SECRET not in _raw_texts(at)
    assert "尚未接入" not in _text(at)


def test_C2接線_值與tooltip含腳本與引號_一律escape(monkeypatch):
    _wired_store()
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    table = _raw_table(at)
    assert "<script>" not in table and 'Evil"Src' not in table
    # 2026-10-14 修正輪（Q M1）：`_esc` 比照 hld —— HTML 與 Markdown 字元一律改成數字字元參照。
    assert page._esc(WF.XSS_NAME) in table and "&#60;script&#62;alert&#40;&#34;x&#34;&#41;" in table
    # ~~`'title="淨值來源：Evil&#34;Src&#60;b&#62;' in table`~~ → 3-C：那一段移到每列展開的備註，escape 照樣成立（BL-0250 批次 3-C；`DEC-2026-10-21-01`、`-02`；有意識的政策變更，不是漏刪）。
    assert "<td>淨值來源：Evil&#34;Src&#60;b&#62;" in table and 'title="淨值來源：' not in table
    assert re.search(r'<td style="[^"]*" title="[^"]*">', table)


def test_C2接線_錯誤原文含換行與Markdown語法_不跳出表格_不變成標題(monkeypatch):
    """Q M1：原文含 `\n\n`、`## `、`|`、`*` —— 交給 `st.markdown` 的表格字串裡一個都不得以語法形式出現。"""
    _wired_store()
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    table = _raw_table(at)
    assert "\n" not in table                                               # 換行折掉（Markdown 不會跳出 HTML 區塊）
    for raw in ("## ", "|", "*粗體*", "_斜體_"):
        assert raw not in table, raw
    # Phase 3 P0-①：那一格的失敗原文移到跨頁的原始訊息（一般畫面只寫狀態句）；內容還在、只是換了地方。
    assert "## 注入標題\n| a | b |" in _raw_texts(at)
    text = html.unescape(table)
    # ~~assert "⛔ 資料 取數失敗" in text~~ → 2026-10-17 Phase 3 P0-②（有意識的更正，不是漏刪）：表格列裡的失敗只留
    # 狀態族「⛔ 取數失敗」（資料類摘要只在頁首資料狀態行一次）；那一格照舊是失敗、照舊看得到 ⛔。
    assert "⛔ 取數失敗" in text and "⛔ 資料 取數失敗" not in text


def _wired_app(tmp_path) -> pathlib.Path:
    app = tmp_path / "exp_wired_app.py"
    app.write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(_ROOT)!r})\n"
        f"sys.path.insert(0, {str(_HERE)!r})\n"
        "import json\n"
        "import _exp_live_stub as STUB\n"
        "from ui_v2.exp import logic, page\n"
        "STUB.reset()\n"
        "STUB.WIRED.append(True)\n"
        f"STUB.STORE['exp_filter_rules'] = {_ALL_RULES!r}\n"
        "STUB.STORE['exp_visible_columns'] = json.dumps(list(logic.COLUMN_ORDER))\n"
        "page.render(load_live=STUB.load_live, save_live=STUB.save_setting)\n",
        encoding="utf-8",
    )
    return app


# BL-0250 批次 3-B（44 第七節第三小節之十三其二；有意識的更正，不是漏刪）：正式模式結果清單每一列下方多一列
# `<tr><td colspan=表頭數><details class="exp-rowsrc">…小表…</details></td></tr>`（「來源與取得時間」列展開，窄例外）。
# ~~舊查法 `t.querySelectorAll('tbody tr')` 把列展開那一列與它裡面那張小表的每一列都當成資料列~~（取 `cells[1]` 就炸），
# ~~`thead th`／`td table` 也會掃進小表~~。改為：只看外層表的「直接」表頭與 tbody 直接子列，逐列分成
# 「資料列」與「列展開列」；任何兩者都不是的列計入 `odd_rows`（必須為 0）——新增欄位、第二種插入列都會在這裡轉紅。
# 守的四件事照舊：代碼欄第一欄、title 已 escape、來源標示存在、沒有新增欄位。
# 獨立稽核補強（2026-10-20）：外層表只准一個 thead（一列）、一個 tbody、沒有 tfoot（防另開 tbody 夾帶列）；
# 列展開格至少要有一個子元素；`details.exp-rowsrc` 的直接子元素只准 `summary` 與一個只包小表的容器，
# 整枚列展開內沒有按鈕與輸入元件（44 第七節第三小節之十三其二第 3 條：「不放數值、判定、按鈕、輸入元件或任何其他內容」）。
_EXP2_DOM_JS = """() => {
  const tables = [...document.querySelectorAll('table.exp-table')]
    .filter(t => t.querySelector('th') && t.querySelector('th').textContent === CODE_HEAD);
  const t = tables[0];
  const heads = t && t.tHead ? [...t.tHead.rows[0].cells].map(e => e.textContent) : [];
  const direct = t && t.tBodies[0] ? [...t.tBodies[0].rows] : [];
  const isRowSrc = r => r.cells.length === 1 && r.cells[0].colSpan === heads.length
    && r.cells[0].children.length >= 1
    && [...r.cells[0].children].every(c => c.matches('details.exp-rowsrc') || (c.tagName === 'DIV' && c.textContent === WATCHED));
  const rows = direct.filter(r => !isRowSrc(r) && r.cells.length === heads.length);
  const rowsrc = direct.filter(isRowSrc);
  const dataCells = rows.flatMap(r => [...r.cells]);
  const rowsrcTables = t ? [...t.querySelectorAll('details.exp-rowsrc table')] : [];
  const rowsrcDetails = t ? [...t.querySelectorAll('details.exp-rowsrc')] : [];
  const detailsShapeOk = d => {
    const kids = [...d.children];
    return kids.length === 2 && kids[0].tagName === 'SUMMARY' && kids[1].tagName === 'DIV'
      && kids[1].children.length === 1 && kids[1].children[0].matches('table.exp-table');
  };
  return {
    tables: tables.length,
    heads: heads,
    first: rows.map(r => r.cells[0].textContent),
    widths: rows.map(r => r.cells.length),
    odd_rows: direct.length - rows.length - rowsrc.length,
    rowsrc_rows: rowsrc.length,
    tbodies: t ? t.tBodies.length : -1,
    thead_rows: t && t.tHead ? t.tHead.rows.length : -1,
    has_tfoot: t ? t.tFoot !== null : true,
    rowsrc_shape_bad: rowsrcDetails.filter(d => !detailsShapeOk(d)).length,
    rowsrc_nodetails_bad: rowsrc.filter(r => {
      const kids = [...r.cells[0].children];
      if (kids.some(c => c.matches('details.exp-rowsrc'))) return false;
      return !(kids.length === 1 && kids[0].tagName === 'DIV' && kids[0].children.length === 0
               && kids[0].textContent === WATCHED);
    }).length,
    rowsrc_controls: rowsrcDetails.reduce((n, d) => n + d.querySelectorAll('button,input,select,textarea,[role=button]').length, 0),
    rowsrc_after_data: rowsrc.every(r => r.previousElementSibling && rows.includes(r.previousElementSibling)),
    titles: dataCells.filter(e => e.hasAttribute('title')).map(e => e.getAttribute('title')),
    scripts: t ? t.querySelectorAll('script').length : -1,
    bold: t ? t.querySelectorAll('td b').length : -1,
    src: dataCells.reduce((n, e) => n + e.querySelectorAll('.exp-src').length, 0),
    names: rows.map(r => r.cells[1].textContent),
    injected_headings: [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')]
      .filter(h => h.textContent.includes('注入標題')).length,
    tables_in_cells: t ? [...t.querySelectorAll('td table')].filter(x => !rowsrcTables.includes(x)).length : -1,
    rowsrc_details: t ? t.querySelectorAll('details.exp-rowsrc').length : -1,
    rowsrc_table_heads: rowsrcTables.map(x => x.tHead ? [...x.tHead.rows[0].cells].map(e => e.textContent) : []),
    scroll_width: t ? t.closest('.exp-scroll').scrollWidth : -1,
    client_width: t ? t.closest('.exp-scroll').clientWidth : -1,
    src_max_width: t ? Math.max(...[...t.querySelectorAll('.exp-src')].map(e => e.getBoundingClientRect().width)) : -1,
    src_limit_px: t && t.querySelector('.exp-src')
      ? parseFloat(getComputedStyle(t.querySelector('.exp-src')).maxWidth) : -1,
  };
}"""


def test_C2接線_瀏覽器_代碼欄第一欄_title已escape_來源標示存在_沒有新增欄位(tmp_path):
    """Chromium 實測（客戶規則 2、10 與 escape）：DOM 查詢，不看截圖。"""
    import _ui_v2_chromium

    api = _ui_v2_chromium.import_sync_api()
    with api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            with _ui_v2_chromium.streamlit_server(_wired_app(tmp_path)) as base:
                tab = browser.new_page(viewport={"width": 1600, "height": 2200})
                tab.goto(base + "/", wait_until="networkidle")
                # Phase 3 P1-④（44 第七節第三小節之八其一 (a-1) 第 3 條）：EXP-2／EXP-3 移進 ④ 預設收合的「結果清單」框
                # （Streamlit 展開區 ＝ `details > summary`）。先點開那一枚，再等候選表可見；下面要驗的內容一條未減。
                result_box = tab.locator("details", has=tab.locator("summary", has_text=sections.EXP_RESULT_TITLE)).first
                result_box.locator("summary").first.click(timeout=60000)
                result_box.locator("table.exp-table").first.wait_for(state="visible", timeout=60000)
                tab.wait_for_timeout(1500)
                dom = tab.evaluate(_EXP2_DOM_JS.replace("CODE_HEAD", repr(_CODE_HEAD))
                                   .replace("WATCHED", repr(logic.TEXT_ALREADY_WATCHED)))
                assert dom["tables"] == 1, dom                                   # EXP-2 那一張（帶代碼欄）
                assert dom["heads"] == [_CODE_HEAD] + [plain.key_name(logic.COLUMN_LABELS[c]) for c in logic.COLUMN_ORDER]
                assert dom["first"] == sorted(WF.CODES)                          # 代碼欄是第一欄
                # 註（稽核指出）：`rows` 在 JS 端已先以「格數＝表頭數」過濾，下一行對格數本身是同義反覆；
                # 「沒有新增欄」實際由 `odd_rows == 0`（格數不符的列都落在這裡）與上一行 `first` 的檔數承擔，本行只留作形狀紀錄。
                assert dom["widths"] == [len(dom["heads"])] * len(WF.CODES)     # 每列格數＝表頭數，沒有新增欄
                # 3-B：tbody 直接子列只准兩種 —— 資料列（格數＝表頭數）與緊跟在資料列後面的列展開列（一格、跨滿表頭數）。
                assert dom["odd_rows"] == 0, dom
                # 稽核補強：只有一個 tbody、一列表頭、沒有 tfoot（另開 tbody／tfoot 夾帶的列不會被上面的直接子列看到）。
                assert dom["tbodies"] == 1 and dom["thead_rows"] == 1 and not dom["has_tfoot"], dom
                assert 1 <= dom["rowsrc_rows"] <= len(WF.CODES) and dom["rowsrc_after_data"], dom
                # ~~`any(t.startswith('淨值來源：Evil"Src<b>') ...)`、`dom["src"] >= 8`~~ → 3-C：格內滑鼠提示不再有來源段落、
                # 格內不畫來源標示（來源在每列展開）（BL-0250 批次 3-C；`DEC-2026-10-21-01`、`-02`；有意識的政策變更，不是漏刪）；留下的提示是判定句與計數句。
                assert dom["titles"] and not any(t.startswith(("淨值來源：", "出處：", "取得時間：")) for t in dom["titles"])
                assert dom["scripts"] == 0 and dom["bold"] == 0                  # 字串沒有變成標籤
                assert dom["src"] == 0
                assert any(n.startswith(WF.XSS_NAME) for n in dom["names"])
                # Q M1：錯誤原文裡的 `## ` 不得變成標題、`|` 不得變成另一張表。
                assert dom["injected_headings"] == 0 and dom["tables_in_cells"] == 0
                # 3-B 窄例外：格內唯一允許的表是列展開裡那張小表 —— 每枚列展開恰好一張，表頭逐字是那五欄。
                # ~~`len(rowsrc_table_heads) == rowsrc_details == rowsrc_rows`~~（複驗指出會誤殺合法畫面；有意識的更正，不是漏刪）：
                # 某檔已在觀察清單、但一格來源資訊都沒有時，44 其二第 2 條不畫列展開、`EXP-5` 仍在該列下方畫「已在觀察清單」那一行，
                # 於是列展開列多於 details。改為：每枚 details 恰好一張小表，details 不多於列展開列；
                # 沒有 details 的列展開格，內容只能是「已在觀察清單」那一個 div（不得為空、不得有其他元素）。
                assert len(dom["rowsrc_table_heads"]) == dom["rowsrc_details"], dom
                assert dom["rowsrc_details"] <= dom["rowsrc_rows"], dom
                assert dom["rowsrc_nodetails_bad"] == 0, dom
                assert all(h == list(live.ROW_SOURCE_LABELS) for h in dom["rowsrc_table_heads"]), dom
                # 44 其二第 3 條：列展開只放來源資訊 —— 子元素只有 summary 與包小表的容器，裡面沒有按鈕與輸入元件。
                assert dom["rowsrc_shape_bad"] == 0 and dom["rowsrc_controls"] == 0, dom
                # Q O1：1600 寬桌機，候選表不需要橫捲（`.exp-src` 限寬＋省略號，全文在 tooltip）。
                assert dom["scroll_width"] <= dom["client_width"] + 1, (dom["scroll_width"], dom["client_width"])
                assert dom["src_max_width"] <= dom["src_limit_px"] + 1
                tab.close()
        finally:
            browser.close()


# ───────── 新 B UI 第一階段唯讀下的休眠寫入路徑（2026-10-26） ─────────
DORMANT_WRITE_PATH = True   # 套用 tests/ui_v2/conftest.py 的 `_dormant_write_path`（原本此處逐字重複一份 autouse fixture）


# ═══════════════ 紅線掃描（No-Fake 重寫：原示範入口 `app_exp.py` 路徑已退役，改掃正式畫面）═══════════════
# 原 `test_exp_page.py` 的兩條紅線（現況守衛：渲染文字零方向詞零箭頭；按鈕標籤零禁詞）跑的是示範入口，
# 入口退役後那兩條只剩「紅」或「空掃」兩種結局；紅線本身是產品要守的，所以改掃**正式畫面**（本檔的 `_SCRIPT_LIVE` 路徑）。
# 有意識的搬移，不是漏刪：原兩條在 `test_exp_page.py` 退役，本檔新增對應兩條。

def _redline_variants(monkeypatch):
    """正式畫面的三種樣態：未接線／已存篩選＋顯示欄／接線完成（`STUB.WIRED`）。"""
    STUB.reset()
    yield _ok(_run(_SCRIPT_LIVE, monkeypatch))
    STUB.STORE["exp_filter_rules"] = json.dumps([{"field": "fund_code", "op": "不等於", "value": "C03"}],
                                                ensure_ascii=False)
    STUB.STORE["exp_visible_columns"] = json.dumps(list(logic.COLUMN_ORDER))
    yield _ok(_run(_SCRIPT_LIVE, monkeypatch))
    STUB.WIRED.append(True)
    yield _ok(_run(_SCRIPT_LIVE, monkeypatch))


def test_現況守衛_正式畫面零方向詞零箭頭(monkeypatch):
    import _live_redline as rl

    seen = 0
    for at in _redline_variants(monkeypatch):
        strings = rl.rendered_strings(at)
        assert strings, "一句畫面文字也沒收到 —— 這一條會變成空掃"
        assert logic.scan_forbidden(strings) == {}
        seen += 1
    assert seen == 3


def test_正式畫面按鈕標籤零禁詞_且全頁一枚重新取數的按鈕都沒有(monkeypatch):
    """`E-22` 登記：那枚鈕按了不能寫它缺的那兩張表（原 `test_全頁一枚重新取數的按鈕都沒有` 併入本條，改掃正式畫面）。"""
    import _live_redline as rl

    seen = 0
    for at in _redline_variants(monkeypatch):
        labels = rl.button_labels(at)
        assert labels, "一顆按鈕也沒有 —— 這一條會變成空掃"
        assert "重新取數" not in labels, labels
        for label in labels:
            for word in logic.FORBIDDEN_BUTTON_WORDS:
                assert word not in label, (label, word)
        seen += 1
    assert seen == 3


# ═══════ 補回示範入口退役後失去覆蓋的現行頁面行為（A-DEMO-RETIRE-COVERAGE-3 第 11～15 項）═══════


def _lamp_block(at) -> str:
    """結論燈那一塊（`exp-lamp-text` 所在的 markdown）去掉 HTML 之後的字。"""
    hits = [e.value for e in at.markdown if 'class="exp-lamp-text"' in e.value]
    assert len(hits) == 1, len(hits)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", hits[0])).split())


def _store_rules(*rules):
    STUB.STORE["exp_filter_rules"] = json.dumps(list(rules), ensure_ascii=False)


def test_零檔符合_結論列並列出目前生效的條件列_含標題與條件文字(monkeypatch):
    """P 表第 11 項（exp #16）：已存條件 fund_code 等於 NOPE → 沒有任何一檔符合：燈寫「目前條件下沒有符合的基金」、
    狀態字「零檔符合」，並列出那一條條件（標題「目前生效的條件列」在說明列、條件文字在燈下）。

    負控：把 `ui_v2/exp/logic.py` 的 `condition_lines = [rule_text(rule) ...]` 改成 `[]` → 條件文字消失 → 本測試轉紅。
    """
    _store_rules({"field": "fund_code", "op": "等於", "value": "NOPE"})
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    lamp = _lamp_block(at)
    assert logic.TEXT_NO_MATCH in lamp and "狀態：零檔符合" in lamp, lamp
    # 標題「目前生效的條件列」是說明列（caption），緊接著下一個元素就是條件列本身（欄位鍵換中文名、值照原樣）。
    captions = [c.value for c in at.caption]
    assert logic.TEXT_EFFECTIVE_CONDITIONS in captions, captions
    lines = [html.unescape(re.sub(r"<[^>]+>", "", e.value)).strip() for e in at.markdown
             if 'class="exp-note"' in e.value]
    assert f"{_CODE_HEAD} 等於 NOPE" in lines, lines


def test_EXP7未生效條件_列尾寫未生效_兩個檔數相等(monkeypatch):
    """P 表第 12 項（exp #18）：已存條件的值是空的（等於 ""）→ 這一條沒有生效：EXP-7 那一列列尾寫「未生效」，
    套用前＝套用後（3、3），整頁照樣算（不被它砍檔數）。

    負控：把 `ui_v2/exp/logic.py` EXP-7 列的 `"tail_text": "" if effective else TEXT_NOT_EFFECTIVE` 改成永遠 `""`
    → 「未生效」消失 → 本測試轉紅。
    """
    _store_rules({"field": "fund_code", "op": "等於", "value": ""})
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    rows = [e.value for e in at.markdown if "<td>" in e.value and logic.TEXT_NOT_EFFECTIVE in e.value]
    assert rows, "EXP-7 沒有任何一列寫「未生效」"
    cells = [html.unescape(re.sub(r"<[^>]+>", " ", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", rows[0], flags=re.S)]
    assert logic.TEXT_NOT_EFFECTIVE in " ".join(cells)
    assert cells[-3:] == ["3", "3", "0"], cells                          # 套用前 3、符合 3、無法判定 0：這一條沒有砍任何一檔


def test_混幣別並排_欄頭各自寫幣別_沒有合計平均差額(monkeypatch):
    """P 表第 13 項（exp #20）：對照兩檔、幣別不同（USD／EUR）→ 兩個欄頭各寫自己的幣別；卡上沒有合計、平均、差額。

    負控：把 `ui_v2/exp/page.py` 並排卡欄頭 `column["head_text"]` 換成不含幣別的字串 → 欄頭沒有 EUR → 本測試轉紅；
    若有人在欄尾加一格「合計」→ 本測試轉紅。
    """
    original = WF.default_overrides

    def mixed():
        out = original()
        out["B02"] = {**out.get("B02", {}), "ccy": WF.cell("EUR", sources=("MoneyDJ", "TDCC"))}
        return out

    monkeypatch.setattr(WF, "default_overrides", mixed)
    _wired_store()
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    at.multiselect(key="exp2live_pick_compare").select("A01").select("B02").run()
    _ok(at)
    grids = [e.value for e in at.markdown if 'class="exp-cmp-grid"' in e.value]
    assert len(grids) == 1
    heads = [html.unescape(h) for h in re.findall(r'class="exp-cmp-head">(.*?)</div>', grids[0])]
    assert heads == ["測試基金 A01\u3000USD", "測試基金 B02\u3000EUR"], heads   # 基金名與幣別以全形空白相隔
    visible = html.unescape(re.sub(r"<[^>]+>", " ", grids[0]))      # 只看畫面上的字（滑鼠提示在屬性裡，不算）
    for word in ("合計", "平均", "差額", "加總"):
        assert word not in visible, word


def test_EXP0四種狀態各有圖示與狀態字_條件未設_零檔符合_有檔符合(monkeypatch):
    """P 表第 14 項（exp #15）：結論燈不靠顏色單獨辨識 —— 圖示與「狀態：…」文字同時出現。

    條件未設：⬜＋「狀態：條件未設」；零檔符合：⬜＋「狀態：零檔符合」；有檔符合：◧＋「狀態：有檔符合」。
    （取數失敗那一種：⛔＋「狀態：取數失敗」由 `test_讀失敗那一輪…` 與 hld 同型守衛各自覆蓋；本測試只補另三種。）
    負控：把 `ui_v2/exp/logic.py` 的 `glyph = {"灰": "⬜", "黃": "◧", ...}` 的黃改成 ⬜ → 有檔符合那一種轉紅；
    把 `state_word = "條件未設"` 改成「資料未備」→ 條件未設那一種轉紅。
    """
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    lamp = _lamp_block(at)
    assert "⬜" in lamp and "狀態：條件未設" in lamp and logic.TEXT_NO_CONDITION in lamp, lamp
    assert "資料未備" not in lamp.split("狀態：")[1].split()[0]           # 條件未設不是「資料未備」（方向相反的那一個陷阱）

    STUB.reset()
    _store_rules({"field": "fund_code", "op": "等於", "value": "NOPE"})
    lamp = _lamp_block(_ok(_run(_SCRIPT_LIVE, monkeypatch)))
    assert "⬜" in lamp and "狀態：零檔符合" in lamp, lamp

    STUB.reset()
    _store_rules({"field": "fund_code", "op": "不等於", "value": "C03"})
    lamp = _lamp_block(_ok(_run(_SCRIPT_LIVE, monkeypatch)))
    assert "◧" in lamp and "狀態：有檔符合" in lamp and "⬜" not in lamp, lamp


def test_取消對照一檔_並排卡的欄數跟著少一欄(monkeypatch):
    """P 表第 15 項（exp #13）：對照勾 3 檔 → 3 欄；取消其中 1 檔 → 2 欄，被取消的那檔不再出現。

    負控：把 `ui_v2/exp/page.py` 並排卡讀對照清單處改成讀「上一輪」的勾選（或寫死前 3 檔）→ 取消後仍是 3 欄 → 本測試轉紅。
    """
    _wired_store()
    at = _ok(_run(_SCRIPT_LIVE, monkeypatch))
    pick = lambda: at.multiselect(key="exp2live_pick_compare")   # noqa: E731
    pick().select("A01").select("B02").select("C03").run()
    _ok(at)

    def columns():
        grid = [e.value for e in at.markdown if 'class="exp-cmp-grid"' in e.value]
        assert len(grid) == 1
        return re.findall(r'class="exp-cmp-head">(.*?)</div>', grid[0])

    assert len(columns()) == 3, columns()
    pick().unselect("B02").run()
    _ok(at)
    heads = columns()
    assert len(heads) == 2 and not any("B02" in h for h in heads), heads

# -*- coding: utf-8 -*-
"""市場總覽正式模式的執行期測試（slow lane；需要 streamlit）。

依據 docs/v2/49_data_integration_plan.md §4.7 第 4 點：
把 `page` 模組上的 `fixtures` 屬性換成「一存取就拋錯」的替身，再以 stub 載入函式呼叫
`page.render(load_live=...)`。只要正式模式的任何一條路徑讀了 fixtures，這裡就紅。
這一條補的是 import 掃描抓不到的東西：`page.py` 本來就 import `fixtures`（示範模式要用），
「有沒有 import」證明不了「正式模式有沒有呼叫」。

另附正控：同一個替身之下**不傳**載入函式（示範模式）必須炸 —— 證明替身真的會咬人。
stub 只回一份最小的合法資料，不呼叫 `source`、不打任何網路。
"""

import pathlib
import sys

import pytest

# 整檔標 slow：畫面測試不進 fast lane（守衛：tests/ui_v2/test_ui_v2_lane_guards.py）。
pytestmark = pytest.mark.slow

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

from ui_v2.mkt import page  # noqa: E402

_MARK = "正式路徑碰到 fixtures"


_SCRIPT_LIVE = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
from ui_v2.mkt import page

def _stub_loader():
    return {{
        "dataset": {{
            "rows": [{{
                "indicator_key": "vol_index", "obs_date": "2026-09-24",
                "release_date": "2026-09-24", "value_num": 43.21, "value_unit": "index",
                "source_tier": "市場指標", "is_revised": False,
                "fetched_at": "2026-09-25T06:00:00+00:00",
            }}],
            "errors": {{"credit_spread_pct": {{MASKED!r}}}},
        }},
        "notes": {{
            "pending": {{"leading_index": "ndc_no_release_date",
                         "coincident_index": "ndc_no_release_date",
                         "fx_twd_per_usd": "fx_obs_date_rule",
                         "policy_rate_pct": "fred_release_date",
                         "term_spread_pct": "fred_release_date"}},
            "masked_keys": ["credit_spread_pct"],
            "cooldowns": [],
        }},
    }}

page.render(load_live=_stub_loader)
"""

_SCRIPT_DEMO = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
from ui_v2.mkt import page
page.render()
"""


def _masked_message():
    """M11（MKT 版）：真的走 L2 遮蔽函式產生一條遮蔽後的訊息（假金鑰現場隨機產生）。"""
    import secrets as _rnd

    masking = pytest.importorskip("services.v2_tables.masking")
    key = _rnd.token_hex(12)
    raw = f"HTTPSConnectionPool(host='127.0.0.1'): /fred?api_key={key} 連線被拒"
    masked = masking.mask_message(raw, masking.secret_values([{"FRED_API_KEY": key}]))
    return key, masked


def _run(script, monkeypatch):
    from streamlit.testing.v1 import AppTest

    # AppTest 在同一個行程裡跑腳本，腳本 import 到的就是這一個 page 模組物件。
    assert not hasattr(page, "fixtures")   # No-Fake：產品頁已無 fixtures 屬性（比原「碰到就炸」更強）
    at = AppTest.from_string(script.replace("{MASKED!r}", repr(_MASKED[1])), default_timeout=60)
    at.run()
    return at


_MASKED = None


@pytest.fixture(autouse=True)
def _masked(monkeypatch):
    global _MASKED
    _MASKED = _masked_message()


def _rendered(at):
    out = [e.value for e in at.markdown] + [e.value for e in at.caption]
    out += [e.label for e in at.button] + [e.label for e in at.expander]
    return out


def test_正式模式_fixtures一碰就炸的情況下照樣渲染完成(monkeypatch):
    at = _run(_SCRIPT_LIVE, monkeypatch)
    assert not at.exception, [e.value for e in at.exception]
    text = "\n".join(_rendered(at))
    assert "43.2" in text                       # stub 的值真的上了畫面（MKT-1 小數 1 位）
    assert _MARK not in text


def test_草稿1_頁首只留提問句(monkeypatch):
    at = _run(_SCRIPT_LIVE, monkeypatch)
    sub = [e.value for e in at.markdown if e.value.startswith('<div class="mkt-page-sub">')]
    assert sub == ['<div class="mkt-page-sub">現在的市場環境，和我上次看的時候比，變了哪裡</div>']
    text = "\n".join(_rendered(at))
    assert "情境" not in text and "示意值" not in text


def test_M11_MKT版_畫面上的訊息與遮蔽後字串逐字相同_下一行加註(monkeypatch):
    """~~畫面上的訊息與遮蔽後字串逐字相同~~ → Phase 3 P0-①（44 第七節第三小節之七其二第 2 條；有意識的更正，不是漏刪）：
    原文移到跨頁的原始訊息（設定與診斷頁的進階診斷），那裡與遮蔽後字串逐字相同；卡上主值位置是改寫後的狀態句，
    下一行照舊加註「已遮蔽憑證」。金鑰兩處都不出現。測試名保留，便於對照沿革。"""
    from ui_v2 import plain

    key, masked = _MASKED
    at = _run(_SCRIPT_LIVE, monkeypatch)
    card = [e.value for e in at.markdown if "高收益信用利差" in e.value]
    assert len(card) == 1
    raw = [e["text"] for e in at.session_state[plain.RAW_STATE]["mkt"]["entries"]]
    assert "⛔ 取數失敗：" + masked in raw                       # 原文逐字（遮蔽後）收進原始訊息
    # ~~shown = escape(plain.plain_text("⛔ 取數失敗：" + masked, …))~~ → 2026-10-17 Phase 3 P0-②（44 第七節第三小節之七
    # 其二第 3 條；有意識的更正，不是漏刪）：那一句失敗摘要只在頁首資料狀態行出現一次；卡上主值位置改寫成狀態族
    # （該塊是 `系統錯誤` 時第一處寫「⛔ 此區塊暫時無法判定」，其餘「⛔ 取數失敗」／「⛔ 尚未設定」）。下一行加註照舊。
    from ui_v2 import health

    summary = plain.plain_text("⛔ 取數失敗：" + masked, page="mkt", code="MKT-1")
    # 本情境：風險情緒卡的高收益信用利差取數失敗（波動度指數 ok）⇒ 該塊是 `系統錯誤`、那一句是本塊第一處也是唯一一處
    # ⇒ 只接受「⛔ 此區塊暫時無法判定」一種字樣（2026-10-17 稽核可選 1 收緊）。
    shown = __import__("html").escape(health.LINE_BLOCK_UNDECIDABLE, quote=True)
    assert card[0].count(shown) == 1 and masked not in card[0], card[0]
    for other in (health.LINE_FETCH_FAILED, health.LINE_NOT_CONFIGURED):
        assert f">{other}<" not in card[0], (other, card[0])
    assert __import__("html").escape(summary, quote=True) not in card[0]
    assert key not in "\n".join(_rendered(at)) and key not in "\n".join(raw)
    after = card[0].split(shown, 1)[1]
    assert after.lstrip().startswith("</div>") and "已遮蔽憑證" in after.split("mkt-badge")[0]


def test_草稿3_資料未備下一行寫原因(monkeypatch):
    at = _run(_SCRIPT_LIVE, monkeypatch)
    text = "\n".join(_rendered(at))
    assert "原因：來源不提供公布日" in text
    assert "原因：本指標規則未定，暫不顯示" in text
    assert "切日" not in text  # 舊文案（技術用語）不上畫面
    assert "原因：公布日尚未接上，暫不寫入" in text


def test_草稿4與5_存檔與重新取數停用並寫原因_沒有in_memory說明(monkeypatch):
    at = _run(_SCRIPT_LIVE, monkeypatch)
    # ~~`mkt4_save` 恰一枚、停用、help 為「設定存檔尚未接上，存了也留不到下次開頁」~~ —— 有意識的行為變更，不是漏刪
    # （決策者：客戶 2026-10-26 裁示第 7 節；`DEC-2026-10-25-04` J-6）：新 B UI 第一階段寫 `user_setting` 的「存檔」一律不畫
    # （`ui_v2/readonly.py`），停用的也不畫。44 MKT-4／MKT-5 的存檔鈕待正式修正程序（44 凍結，本測試不改 44）。
    assert not [b for b in at.button if b.key in ("mkt4_save", "mkt5_save") or b.label == "存檔"]
    # ~~retry 存在且停用、help 為「重新取數尚未接上」~~ → 2026-10-17 Phase 3 P0-③（44 第七節第三小節之七其二第 7 條；
    # 有意識的更正，不是漏刪）：正式模式下永遠停用的「重新取數」與「套用」在一般畫面不畫；停用原因照舊留在模型裡
    # （`tests/ui_v2/test_mkt_p03_controls_logic.py` 驗）。測試名保留，便於對照沿革。
    assert not [b for b in at.button if b.label in ("重新取數", "套用")]
    text = "\n".join(_rendered(at))
    assert "in-memory" not in text and "updated_at" not in text
    assert "舊資料" not in text                 # 草稿 6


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


def test_不傳載入函式時_render的預設值就是None():
    import inspect

    param = inspect.signature(page.render).parameters["load_live"]
    assert param.default is None
    assert param.kind is inspect.Parameter.KEYWORD_ONLY


# ═══════════════ 紅線掃描（No-Fake 重寫：原示範入口 `app_mkt.py` 路徑已退役，改掃正式畫面）═══════════════
# 原 `test_mkt_page.py` 的兩條紅線（現況守衛：渲染文字零方向詞零箭頭；按鈕標籤零禁詞）跑的是示範入口，
# 入口退役後那兩條只剩「紅」或「空掃」兩種結局；紅線本身是產品要守的，所以改掃**正式畫面**（本檔的 `_SCRIPT_LIVE` 路徑）。
# 有意識的搬移，不是漏刪：原兩條在 `test_mkt_page.py` 退役，本檔新增對應兩條。

def test_現況守衛_正式畫面零方向詞零箭頭(monkeypatch):
    from ui_v2.mkt import logic
    import _live_redline as rl

    at = _run(_SCRIPT_LIVE, monkeypatch)
    assert not at.exception, [e.value for e in at.exception]
    strings = rl.rendered_strings(at)
    assert strings, "一句畫面文字也沒收到 —— 這一條會變成空掃"
    assert logic.scan_forbidden(strings) == {}


def test_正式畫面按鈕標籤零禁詞(monkeypatch):
    from ui_v2.mkt import logic
    import _live_redline as rl

    at = _run(_SCRIPT_LIVE, monkeypatch)
    labels = rl.button_labels(at)
    # 新 B UI 第一階段唯讀（`DEC-2026-10-25-04` J-6）：本頁正式畫面現在沒有任何按鈕（存檔鈕不畫），所以這一條對「現況」是空掃；
    # 原示範入口那條同樣沒有「至少一顆」的斷言。⇒ 這裡改釘兩件事：(1) 禁詞表非空；(2) 掃描函式本身會咬（塞一顆壞標籤必抓）。
    assert logic.FORBIDDEN_BUTTON_WORDS
    assert any(word in "一鍵最佳" for word in logic.FORBIDDEN_BUTTON_WORDS), "負控：禁詞表要抓得到壞標籤"
    for label in labels:
        for word in logic.FORBIDDEN_BUTTON_WORDS:
            assert word not in label, (label, word)


# ═══════ 補回示範入口退役後失去覆蓋的現行頁面行為（A-DEMO-RETIRE-COVERAGE-3 第 7 項）═══════

def _tied_app(which):
    from ui_v2.mkt import page
    from ui_v2_fixtures import mkt as fixtures

    ds = fixtures.dataset_mkt3_tied_in_one_card() if which == "in_one_card" else fixtures.dataset_two_cards_tied()
    page.render(load_live=lambda: {"dataset": ds, "notes": {"pending": {}, "masked_keys": [], "cooldowns": []}})


def _tied_lamp_text(which):
    """正式整頁跑同級夾具，回傳結論燈（MKT-0）那一塊畫面上的字（去 HTML）。"""
    import html
    import re

    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_tied_app, args=(which,), default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    blocks = [m.value for m in at.markdown if "環境結論燈" in m.value]
    assert len(blocks) == 1, len(blocks)
    return html.unescape(re.sub(r"<[^>]+>", " ", blocks[0]))


def test_結論燈同級_卡內兩件事都真的發生_畫面兩個字面值都寫出來而不是挑一個():
    """P 表第 7 項：同一張卡同時有 `資料未備` 與 `業務例外`（畫面字面為「不適用」）→ 燈上兩個字都寫，沒有先後。

    負控：把 `ui_v2/mkt/logic.py` 結論燈文案組裝處（`_UNRANKED_PAIR` 的 `"／".join(...)`）改成只取第一個
    → 畫面少一個字面值 → 本測試轉紅。
    """
    text = _tied_lamp_text("in_one_card")
    assert "資金與匯率卡：資料未備／不適用" in " ".join(text.split()), text
    assert "None" not in text


def test_結論燈同級_三塊之間_兩張卡都點名_沒進最高級的卡不點名():
    """P 表第 7 項：兩張卡同級最差 → 燈上兩張都點名；第三張（正常）不得被點名。

    負控：把 `ui_v2/mkt/logic.py` 的 `"；".join(f"{card['title']}：{_light_words(card)}" for card in named)`
    改成只取 `named[:1]` → 少點一張卡 → 本測試轉紅。
    """
    text = " ".join(_tied_lamp_text("two_cards_tied").split())
    assert "風險情緒卡：資料未備；資金與匯率卡：不適用" in text, text
    assert "景氣位置卡" not in text, text

# -*- coding: utf-8 -*-
"""標的探索（EXP）渲染層測試。

需要 streamlit；本環境的系統 python3 匯入不到 streamlit，故缺 streamlit 時整檔 skip。
要跑起來：`PYTHONPATH=<裝有 streamlit 的目錄> pytest tests/ui_v2/ -q --noconftest`

⚠️ **本檔的存在理由，寫在最前面**：streamlit 對每一個路由都回同一份靜態殼，
   **單看 HTTP 200 證明不了頁面有跑**。本檔用 `AppTest` 把每一個情境的腳本**真的執行一次**，
   看 `at.exception` 與**實際渲染出來的元素**。
"""

import html
import pathlib
import re
import sys

import pytest

# 整檔標 slow（客戶 2026-09-25 裁示）：畫面測試（AppTest 與真瀏覽器）不進 fast lane
# （pre-commit 的 `pytest -m "not slow"`），改由 CI slow lane 跑。
# 守衛：`tests/ui_v2/test_ui_v2_lane_guards.py` —— 拿掉這一行會紅。
pytestmark = pytest.mark.slow

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

from ui_v2.exp import logic, page, theme  # noqa: E402
from ui_v2_fixtures import exp as fixtures  # noqa: E402

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_APP = _ROOT / "ui_v2" / "app_exp.py"


def _run(scenario="full", *, save_failed=False):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(_APP), default_timeout=120)
    at.query_params["scenario"] = scenario
    if save_failed:
        at.query_params["savefail"] = "1"
    at.run()
    return at


def _rendered(at):
    """渲染出來的畫面字串 —— 權威檢查掃的是這個，不是原始碼。

    ⚠️ **展開區的標題列也是畫面文字**；勾選框與下拉的標籤、選項也是。
    姊妹頁第一版這支只收 markdown／caption／button，於是層 3 與層 4 整片掃不到 ——
    紅線字表掃描會跟著瞎掉一半。**寧可多抓，不可漏抓。**
    """
    out = []
    for element in at.markdown:
        # 2026-10-14 exp C2 修正輪（Q M1）：`page._esc` 比照 hld，HTML 與 Markdown 字元一律改成數字字元參照 ——
        # 瀏覽器上看到的是解碼後的字，所以這裡解碼後再比（~~原樣 `element.value`~~；有意識的更正，不是漏刪）。
        out.append(html.unescape(element.value))
    for element in at.caption:
        out.append(element.value)
    for element in at.button:
        out.append(element.label)
    for element in at.expander:
        out.append(element.label)
    for element in at.checkbox:
        out.append(element.label)
    for element in at.text_input:
        out.append(element.label)
        if element.placeholder:
            out.append(element.placeholder)
        if element.value:
            out.append(str(element.value))
    for element in at.selectbox:
        out.append(element.label)
        out.extend(str(option) for option in element.options)
    for group in (at.title, at.text, at.error, at.warning, at.info, at.success):
        for element in group:
            out.append(element.value)
    return out


def _every_case():
    for name in fixtures.ALL_SCENARIO_NAMES:
        for save_failed in fixtures.SAVE_FAIL_CHOICES:
            yield name, save_failed


def _lamp_text(at) -> str:
    """結論列那一行**文案本身**，不含它旁邊的塊代號。

    ⚠️ 用 `class="…"` 比對，不是用類名比對 —— `<style>` 那一塊裡也有 `.exp-lamp-text`。
    ⚠️ 而且只取那個 span 的內容：整塊 markdown 裡還有「EXP-0」，
       拿整塊去驗「文案裡沒有 0」會被那個 `0` 推翻（本輪實測踩過）。
    """
    hits = []
    for element in at.markdown:
        for match in re.finditer(r'class="exp-lamp-text">(.*?)</span>', element.value):
            hits.append(match.group(1))
    assert len(hits) == 1, hits
    return hits[0]


# ═════════════════════ 一、分離 ═════════════════════


def test_page只呼叫logic與fixtures與theme_自己不做判定():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    for banned in (
        "STATE_OK =",
        "def columns_for_width",
        "def worst_state",
        "def conclusion_light",
        "def apply_rules",
        "def _compare",
        "def rule_is_effective",
        "COMPARE_LIMIT =",
        "def toggle_checked",
    ):
        assert banned not in source, banned


def _page_display_literals():
    """`page.py` 裡**會上畫面**的字串常數。

    ⚠️ 排除 docstring（那是給讀的人看的，不是畫面文字）——
    不排除的話，一句在講「不要寫那個字面」的註解會把自己抓進來。
    """
    import ast

    tree = ast.parse(pathlib.Path(page.__file__).read_text(encoding="utf-8"))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", None)
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                docstrings.add(id(body[0].value))
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        and id(node) not in docstrings
    }


def test_page沒有把任何一句44文案寫成字面值():
    """⛔ **畫面層不准自己拿著 `44` 的文案。**

    `44` 各塊的文案是規格；它只准從 `logic` 的常數經模型流到畫面。
    一句被複製到 `page.py` 的文案 ＝ **同一句話有兩份來源**，
    改了其中一份另一份不會有任何反應（本 repo 的憲法把這個形狀記成「同一個事實兩個真相源」）。

    ⚠️ **射程誠實**：本條管的是 `logic.TEXT_*` 那一族（`44` 各塊寫出字面的那些）。
    版面標籤（「層 1　結論」之類）**不在射程內** —— 那是頁面骨架，`44` 沒有給字面。
    """
    literals = _page_display_literals()
    assert literals, "一個字串常數也沒抽到 —— 這一條會變成空掃"
    texts = {name: getattr(logic, name) for name in dir(logic) if name.startswith("TEXT_")}
    assert len(texts) >= 15, len(texts)
    # ⛔ **2026-09-24 突變測試抓到的洞：這裡本來有一張兩筆的豁免表。**
    #    豁免的理由是「那兩個是頁面自己的標籤、由 `page` 具名引用」——
    #    **但「具名引用」正好表示它們不會以字面值出現**，所以那張豁免表根本不必要，
    #    而它一存在就開了一個洞：把那兩句之一複製成字面值，這條守衛不會叫。
    #    **實測**：把 `block["condition_caption"]` 換成字面值 → 157 條全綠存活。
    #    ⇒ **豁免表整張刪掉。** 一張沒有必要的豁免表，就是一個沒有人看著的缺口。
    leaked = {
        name: value
        for name, value in texts.items()
        if any(value in literal for literal in literals)
    }
    assert leaked == {}, leaked
    # 反空掃 ＋ 負控：這條守衛真的認得出洩漏。
    assert any(logic.TEXT_NO_CONDITION in l for l in {"x" + logic.TEXT_NO_CONDITION + "y"})


def test_page沒有import舊repo模組也沒有網路字表():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    for banned in (
        "from ui.",
        "from services.",
        "from repositories.",
        "from shared.",
        "from infra.",
        "import fund_fetcher",
        "requests",
        "httpx",
        "urllib",
        "yfinance",
        "gspread",
        "feedparser",
        "subprocess",
        "socket",
        "ui_v2.mkt",
        "ui_v2.hld",
    ):
        assert banned not in source, banned


def test_page一個色碼字面值都沒有寫():
    """⛔ **色碼只准從 `theme` 取** —— 那一份每一組都算過對比。

    一個寫死在 `page.py` 的色碼，結構上不會被 `CONTRAST_PAIRS` 檢查到。
    """
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    hits = re.findall(r"#[0-9a-fA-F]{3,8}\b", source)
    assert hits == [], hits
    # 反空掃：`theme` 那一份確實有色碼，所以上面那條 regex 真的認得出色碼。
    theme_hits = re.findall(r"#[0-9a-fA-F]{6}\b", pathlib.Path(theme.__file__).read_text(encoding="utf-8"))
    assert len(theme_hits) >= 15, len(theme_hits)


def test_page用到的每一個色都是theme公開的常數():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    used = set(re.findall(r"theme\.([A-Z_][A-Z0-9_]*)", source))
    used |= {"TONE_HEX"} if "tone_hex" in source else set()
    assert used, "一個 theme 常數也沒用到 —— 這一條會變成空掃"
    for name in used:
        assert hasattr(theme, name), name


# ═════════════════════ 二、真的跑起來（不是 HTTP 200） ═════════════════════


def test_畫面的斷點與logic同一個真相源_不寫死數字():
    """⛔ CSS 裡那幾個寬度是從 `logic` 的純函式掃出來的，不是打上去的。

    一個寫死在 CSS 裡的斷點，`44` 改值時不會有任何東西轉紅。
    """
    import re

    css = page._grid_css()
    widths = {int(w) for w in re.findall(r"(?:min|max)-width:\s*(\d+)px", css)}
    assert widths, "一個斷點也沒抽到 —— 這一條會變成空掃"
    # 每一個出現在 CSS 裡的寬度，都要是 logic 那幾支函式自己的邊界。
    layer_edges = {
        width
        for layer in (2, 3)
        for width in range(2, 2000)
        if logic.layer_columns(layer, width) != logic.layer_columns(layer, width - 1)
    }
    stack_edge = max(w for w in range(1, 2000) if logic.compare_stacks(w))
    assert widths <= (layer_edges | {stack_edge}), widths - (layer_edges | {stack_edge})
    # `44` 廢棄的那兩個值一個也不准出現。
    assert 1024 not in widths and 640 not in widths, widths
    # 原始碼裡也不准把它們打成字面值。
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    for dead in ("1024px", "640px", "768px", "1280px"):
        assert dead not in source, dead


def test_層二的三張核心卡畫在同一列的三個欄位裡():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    assert "st.columns(3)" in source
    assert 'logic.codes_in_layer(model, 2)' in source


# ═════════════════════ 三、紅線（掃實際渲染出來的字串） ═════════════════════


# ═════════════════════ 四、勾選框真的是兩組、而且真的可按 ═════════════════════


def _params(name, *, save_failed=False):
    params = dict(fixtures.scenario_with(name, save_failed=save_failed))
    dataset = params.pop("dataset")
    return {"dataset": dataset, **params}


# ═════════════════════ 五、各塊畫出來的東西 ═════════════════════


def test_page不再用字串比對去挑失敗行():
    """⛔ 承上 (a)：畫面層不准分類模型內容。

    ⚠️ 用 AST 掃**真的程式碼**，不掃 docstring —— `_fetch_fail_lines` 的 docstring 裡
    就引著那一行舊寫法當反例，掃原始碼會被自己的註解推翻（本輪實測踩過）。
    """
    import ast

    tree = ast.parse(pathlib.Path(page.__file__).read_text(encoding="utf-8"))
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and any(isinstance(o, ast.In) for o in node.ops):
            text = ast.unparse(node)
            if "ERR_TEXT" in text or "取數失敗" in text:
                bad.append(text)
    assert bad == [], bad
    assert 'block.get("fetch_fail_lines"' in pathlib.Path(page.__file__).read_text(encoding="utf-8")


def test_結論燈的狀態標記在視覺上不是一枚徽章():
    """⛔ **2026-09-24 就地更正：`.exp-stword` 原本與 `.exp-badge` 在視覺上逐項相同。**

    （`inline-block`／`.68rem`／`border-radius:999px`／同樣的 padding／`1px solid`），
    而它的字面之一「取數失敗」**正是 `44` 5.2 那七個封閉字面值之一**、顏色也是 44 給它的紅
    —— 於是「本頁一枚狀態徽章也沒有掛」**只在模型的 `_kind` 記帳上成立，畫面上不成立**。

    ⚠️ **不能把它宣告成徽章**：它另外三個字面（條件未設／零檔符合／有檔符合）
    **不在**那七個之內，宣告成徽章當場違反 5.2 的封閉列舉。
    ⇒ 處置是「**讓它看起來不是**」。本條逐項釘住那個差別。
    """
    css = page._base_css()
    def rule(selector):
        body = css.split(selector + " {", 1)[1].split("}", 1)[0]
        return " ".join(body.split())
    stword, badge = rule(".exp-stword"), rule(".exp-badge")
    assert "border-radius: 999px" in badge, badge          # 徽章是藥丸形
    assert "border-radius: 999px" not in stword, stword    # 狀態標記不是
    assert "border: 1px solid" in badge, badge             # 徽章有一圈外框
    assert "border: 0" in stword, stword                   # 狀態標記沒有
    assert "border-left: 3px solid" in stword, stword      # 改成左側粗邊
    assert "border-left" not in badge, badge
    # ⚠️ 而且它的字面**確實**有一個落在那七個之內 —— 這一條不假裝那個重疊不存在。
    words = set()
    for name, save_failed in _every_case():
        words.add(logic.find_block(
            logic.build_page_model(save_failed=save_failed, **_params(name, save_failed=save_failed)),
            "EXP-0")["state_word"])
    overlap = words & set(logic.STATUS_BADGE_LITERALS)
    assert overlap == {"取數失敗"}, overlap


# ═════════════════════ 六、名字集合 ═════════════════════

_LOAD_BEARING = (
    "test_page一個色碼字面值都沒有寫",
    "test_page沒有把任何一句44文案寫成字面值",
    "test_page不再用字串比對去挑失敗行",
    "test_結論燈的狀態標記在視覺上不是一枚徽章",
)
# ⚠️ 2026-12-03（No-Fake 重寫；有意識的更正，不是漏刪）：下列九條承重測試隨示範入口 `app_exp.py` 退役，**逐條**移出本名單，
# 每一條的去向（改寫到哪、或為何退役、正式路徑是否有等價）登記在 B 線交付帳（#1296 該則回報的逐 nodeid 表）：
#   - test_每一個情境乘存檔失敗開關都真的渲染過而且沒有例外
#   - test_情境閘門認得的名字就是fixtures那一份
#   - test_進入點docstring列的情境集合等於fixtures那一份
#   - test_現況守衛_目前B線v1沒有未授權方向性輸出_渲染文字零方向詞零箭頭
#   - test_勾選框真的可按_按下去之後模型跟著變
#   - test_對照那一組勾滿三檔之後第四個框是停用的_而同列觀察清單仍可按
#   - test_全頁一枚重新取數的按鈕都沒有
#   - test_上游掛掉時畫面上不會出現查無此代碼那句假話
#   - test_取數失敗的訊息每塊每張失敗的表各印一次_外加EXP0轉述一次
# 紅線兩條（零方向詞零箭頭／按鈕零禁詞，含「全頁一枚重新取數的按鈕都沒有」）已改掃正式畫面，見 `test_exp_live_page.py` 檔尾。


def test_承重測試一條都不准無聲消失():
    """⛔ **「總數沒變」不是沒刪東西的證據。要比的是名字的集合。**"""
    here = {name for name in globals() if name.startswith("test_")}
    missing = [name for name in _LOAD_BEARING if name not in here]
    assert not missing, f"這幾條承重測試不見了：{missing}"
    assert len(here) >= 10, len(here)   # 原 28；示範入口退役後本檔剩 10 條（有意識的更正，不是漏刪）



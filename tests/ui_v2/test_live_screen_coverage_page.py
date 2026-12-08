# -*- coding: utf-8 -*-
"""設定與診斷（set）／資產配置（alo）正式頁：補回示範入口退役（75a4e6fc）後仍屬現行行為的畫面層斷言。slow lane；需要 streamlit。

AI2 2026-12-08 裁示（退役成立、失去覆蓋的現行行為要補回）；P 對照見 #1460 comment 7507651006 的 PARTIAL 清單。
本檔只補「現行正式頁仍成立、且原本只在示範入口測過」的幾組，逐項對照與未補原因見 PR 說明。

- 每一個情境（含存檔失敗開關）都渲染得出來、不炸、畫面文字零方向詞零箭頭、沒有 None／nan 洩漏、按鈕標籤零禁詞
  （原 set 示範測試只在示範入口跑全部情境；正式頁測試只掃一個情境）。
- 層 3／層 4 展開區預設收合（SET-3～7、ALO-4～7、EXP-4／5／6／7；示範測試 `test_層3層4四塊是展開區_而且預設收合`、test_exp_page #5／#6 的正式頁版）。

資料全是測試內組出的合成替身（沿用 `tests/fixtures/ui_v2_fixtures` 與 `test_alo_live_page._DATASET`），不進產品碼。
"""

import html
import pathlib
import re
import sys

import pytest

# 整檔標 slow：畫面測試不進 fast lane（守衛：tests/ui_v2/test_ui_v2_lane_guards.py）。
pytestmark = pytest.mark.slow

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "tests"))
sys.path.insert(0, str(_ROOT / "tests" / "fixtures"))
sys.path.insert(0, str(_HERE))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")


def _set_script(scenario, save_failed):
    return f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
sys.path.insert(0, {str(_ROOT / "tests" / "fixtures")!r})
from services.v2_tables import masking, settings_store as ss
from ui_v2.set import page, spec
from ui_v2_fixtures import set as F


def load():
    ds = F.scenario_with({scenario!r}, save_failed={save_failed!r})
    ds["spec"] = spec.dataset_spec(live=True)
    notes = {{
        "mask_token": masking.MASK, "pending_tables": list(ss.PENDING_TABLES),
        "wired_tiers": list(ss.WIRED_TIERS), "pages_reading_settings": list(ss.PAGES_READING_SETTINGS),
        "gate": {{"state": "ok", "message": "", "remaining_sec": 0}},
        "service_account": {{"configured": True, "message": ""}},
        "title": {{"state": "ok", "text": "測試設定本"}},
        "table_errors": {{}}, "structure": {{}}, "source_cooldowns": [], "runtime": {{}},
    }}
    return {{"dataset": ds, "notes": notes}}


page.render(load_live=load, save_live=lambda *a, **k: {{"status": "saved"}}, refetch_live=lambda *a, **k: {{}})
"""


_ALO_SCRIPT = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
sys.path.insert(0, {str(_HERE)!r})
import test_alo_live_page as T
from ui_v2.alo import page
page.render(load_live=lambda: {{"dataset": T._DATASET, "notes": {{}}}})
"""


def _run(script):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_string(script, default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _rendered(at):
    out = [html.unescape(e.value) for e in at.markdown] + [e.value for e in at.caption]
    out += [b.label for b in at.button] + [e.label for e in at.expander]
    return [s for s in out if s]


def _visible_text(strings):
    """去掉 <style> 區塊（樣式表裡有 `none`、`nan` 之類的字樣）。"""
    return "\n".join(s for s in strings if "<style>" not in s)


_LEAK = re.compile(r"(?<![A-Za-z_])(None|nan|NaN|undefined|null)(?![A-Za-z_])")


def _set_scenarios():
    from ui_v2_fixtures import set as F

    return [(name, save_failed) for name in F.ALL_SCENARIO_NAMES for save_failed in F.SAVE_FAIL_CHOICES]


def test_set_正式頁_每一個情境與存檔失敗開關都渲染得出來_零方向詞_零洩漏_按鈕零禁詞():
    """負控：在 `ui_v2/set/page.py` 任一情境多印一個 `None`、或在 `logic` 字表放進方向詞 → 對應情境轉紅。"""
    from ui_v2.set import logic

    scenarios = _set_scenarios()
    assert len(scenarios) >= 30, scenarios            # 空掃防呆：17 情境 × 2 開關
    for name, save_failed in scenarios:
        at = _run(_set_script(name, save_failed))
        strings = _rendered(at)
        assert strings, (name, save_failed)
        assert logic.scan_forbidden(strings) == {}, (name, save_failed)
        leaks = _LEAK.findall(_visible_text(strings))
        assert not leaks, (name, save_failed, leaks)
        for button in at.button:
            for word in logic.FORBIDDEN_BUTTON_WORDS:
                assert word not in button.label, (name, button.label)


def test_alo_正式頁_渲染文字零方向詞_零洩漏_按鈕零禁詞():
    from ui_v2.alo import logic

    at = _run(_ALO_SCRIPT)
    strings = _rendered(at)
    assert strings
    assert logic.scan_forbidden(strings) == {}
    leaks = _LEAK.findall(_visible_text(strings))
    assert not leaks, leaks
    for button in at.button:
        for word in logic.FORBIDDEN_BUTTON_WORDS:
            assert word not in button.label, button.label


def _collapsed(at, title_prefix):
    hits = [e for e in at.expander if e.label.startswith(title_prefix)]
    assert len(hits) == 1, (title_prefix, [e.label for e in at.expander])
    return hits[0].proto.expanded is False


def test_set_正式頁_層3層4展開區預設收合():
    """原示範測試 `test_層3層4四塊是展開區_而且預設收合` 的正式頁版。負控：把任一塊的 `expanded` 改成 True → 轉紅。"""
    at = _run(_set_script("ok", False))
    for title in ("規則參數卡", "重新取數", "取數紀錄", "欄位對照", "進階診斷"):
        assert _collapsed(at, title), title


def test_alo_正式頁_層3層4展開區預設收合():
    at = _run(_ALO_SCRIPT)
    for title in ("開始試算", "目標輸入卡", "分組定義", "試算結果匯出", "歸屬明細", "目標修改紀錄"):
        assert _collapsed(at, title), title


_EXP_SCRIPT = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
sys.path.insert(0, {str(_HERE)!r})
import _exp_live_stub as STUB
from ui_v2.exp import page
page.render(load_live=STUB.load_live, save_live=STUB.save_setting)
"""


def test_exp_正式頁_EXP4_EXP5_EXP6_EXP7展開區預設收合_塊名都在():
    """退役 test_exp_page #5／#6 的正式頁版：EXP-4／5／6／7 的塊名在畫面上，且都預設收合。負控：任一塊 `expanded` 改 True → 轉紅。"""
    from ui_v2.exp import logic

    at = _run(_EXP_SCRIPT)
    for code in ("EXP-4", "EXP-5", "EXP-6", "EXP-7"):
        assert _collapsed(at, logic.BLOCK_TITLES[code]), code


def test_alo_正式頁_七個情境各自渲染得出來_零方向詞_零洩漏_按鈕零禁詞():
    """P 表第 24 項：原本只掃 alo 的一個情境（`_DATASET`）；補成 `_plain_scan.SCRIPTS["alo"]` 的全部情境
    （正常／未設定／未設定保單／取數失敗／局部失敗／stale／整頁失敗）。

    NV：情境腳本是 `_plain_scan` 的合成替身（走正式管線），不是真試算表。
    負控：在 `ui_v2/alo/page.py` 任一情境多印一個 `None`、或在字表放進方向詞 → 對應情境轉紅。
    """
    import _plain_scan as SCAN
    from ui_v2.alo import logic

    scripts = SCAN.SCRIPTS["alo"]
    assert len(scripts) >= 7, list(scripts)          # 空掃防呆
    for name, script in scripts.items():
        at = _run(script)
        strings = _rendered(at)
        assert strings, name
        assert logic.scan_forbidden(strings) == {}, name
        leaks = _LEAK.findall(_visible_text(strings))
        assert not leaks, (name, leaks)
        for button in at.button:
            for word in logic.FORBIDDEN_BUTTON_WORDS:
                assert word not in button.label, (name, button.label)

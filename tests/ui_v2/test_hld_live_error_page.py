# -*- coding: utf-8 -*-
"""持倉體檢正式模式的錯誤畫面（hld S6b-1「防當機」）。slow lane；需要 streamlit。

Streamlit 預設 `showErrorDetails=full`：正式模式原本沒有任何 try，`load_live()` 或
`live.build_live_model(...)` 一拋例外就把 Traceback 印上畫面（含未遮蔽的訊息原文）。
本檔驗：不印 Traceback、不吞錯（畫出錯誤畫面，型別與遮蔽後的訊息原文都在）、假秘密值不上畫面。
"""

import pathlib
import sys

import pytest

pytestmark = pytest.mark.slow

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

# 假秘密值：只在本檔用，遮蔽函式把它換成記號。測試要驗它不出現在畫面上。
_FAKE_SECRET = "zz-fake-secret-7f3a"
_MASK = "‹已遮蔽›"


def _app(kind):
    from ui_v2.hld import logic, page
    from ui_v2_fixtures import hld as fixtures

    secret = "zz-fake-secret-7f3a"

    def mask(message):
        return message.replace(secret, "‹已遮蔽›")

    if kind == "mask_raises":
        def mask(message):  # noqa: F811
            raise KeyError(f"遮蔽壞了 {secret}")
    elif kind == "mask_nonstr":
        def mask(message):  # noqa: F811
            return None

    if kind == "str_raises":
        class BadStr(Exception):
            def __str__(self):
                raise RuntimeError(f"str 也壞了 {secret}")

        def load():
            raise BadStr()
    elif kind == "type_secret":
        def load():
            raise type(f"Err{secret}", (Exception,), {})("型別名裡藏了秘密")
    elif kind in ("open_fund_bug", "current_fields_bug"):
        def boom(*_args, **_kwargs):
            raise ZeroDivisionError("page 自己的 bug")

        # ⚠️ AppTest 與 pytest 同一個行程、共用同一個 `page` 模組物件：換掉之後一定要換回來，
        #    否則之後每一支 hld 畫面測試都會撞到這個 boom（第一次跑全套就這樣紅了 56 支）。
        name = "_open_fund" if kind == "open_fund_bug" else "_current_fields"
        original = getattr(page, name)
        setattr(page, name, boom)
        try:
            page.render(load_live=lambda: {"dataset": {}, "live_args": {}}, mask_error=mask,
                        save_live=lambda *_a: {"status": "saved"})  # 2026-10-16 第 2 點
        finally:
            setattr(page, name, original)
        return
    elif kind in ("load_raises", "mask_raises", "mask_nonstr"):
        def load():
            raise RuntimeError(f"上游讀取失敗 token={secret} 請求逾時")
    else:
        def scrub(node):
            if isinstance(node, str):
                return node.replace(logic.HINT, "")
            if isinstance(node, dict):
                return {k: scrub(v) for k, v in node.items()}
            if isinstance(node, list):
                return [scrub(v) for v in node]
            return node

        dataset = scrub(fixtures.scenario("full")["dataset"])
        for holding in dataset["holding"]:
            if holding["policy_id"] == "DIRECT":
                holding["policy_id"] = "P-001"
        # 壞資料：`fund_errors` 點名持倉裡沒有的代碼 ⇒ `logic.fund_errors` raise ValueError，
        # 訊息裡會原樣帶出那個代碼 —— 把假秘密值塞在代碼裡，驗它經遮蔽才上畫面。
        dataset["fund_errors"] = {"nav": {secret: "x"}}
        live_args = {
            "direct_policy_id": "DIRECT",
            "nav_provenance": {
                row["fund_code"]: {"cache_fallback": False, "stale": None} for row in dataset["nav"]
            },
        }

        def load():
            return {"dataset": dataset, "live_args": live_args}

    page.render(load_live=load, mask_error=mask, save_live=lambda *_a: {"status": "saved"})  # 2026-10-16 第 2 點


def _run(kind):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_app, args=(kind,), default_timeout=60)
    at.run()
    return at


def _raw(at) -> list:
    """Phase 3 P0-①（44 第七節第三小節之七其二第 2 條）：「<型別>：<遮蔽後訊息>」那一行照舊組好，
    只移到跨頁的原始訊息（設定與診斷頁的進階診斷）；一般畫面只寫一句狀態。"""
    from ui_v2 import plain

    return [e["text"] for e in at.session_state[plain.RAW_STATE]["hld"]["entries"]]


def _plain_line():
    from ui_v2 import plain

    return plain.plain_error_line("⛔ 取數失敗：x", page="hld")[0]


def _texts(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    parts += [e.value for e in at.error] + [str(x.value) for x in at.exception]
    parts += [b.label for b in at.button] + [str(b.help) for b in at.button]
    return "\n".join(parts)


@pytest.mark.parametrize("kind, type_name", [
    ("load_raises", "RuntimeError"),
    ("build_raises", "ValueError"),
])
def test_S6b1_正式模式拋例外_畫錯誤畫面_不印Traceback_訊息經遮蔽(kind, type_name):
    from ui_v2.hld import logic

    at = _run(kind)
    # 不印 Traceback：沒有 st.exception 元素、任何文字裡都沒有 "Traceback"。
    assert len(at.exception) == 0, [x.value for x in at.exception]
    blob = _texts(at)
    assert "Traceback" not in blob
    # 不吞錯：錯誤畫面在（一般畫面一句狀態），型別與遮蔽後的訊息原文都在（跨頁的原始訊息）。
    md = [m.value for m in at.markdown]
    errs = [v for v in _raw(at) if logic.fetch_failed_text(type_name + "：") in v]
    assert len(errs) == 1, _raw(at)
    assert _MASK in errs[0]
    assert [v for v in md if _plain_line() in v] and not [v for v in md if type_name in v]
    # 照印句跟著原文走：一般畫面不再印（原文已不在一般畫面上，留著就是假話）。
    assert not any(logic.PRINT_AS_IS_LINE in v for v in md)
    assert f'<div class="hld-title">{logic.PAGE_TITLE}</div>' in md
    # 假秘密值不得出現在畫面任何地方，也不得出現在原始訊息裡。
    assert _FAKE_SECRET not in blob
    assert not [v for v in _raw(at) if _FAKE_SECRET in v]
    # ~~「重新取數」照 `44` 5.5 掛上、正式版停用、原因逐字（裁示 A）。~~
    # → 客戶 2026-10-09 裁示：正式畫面拿掉「重新取數」，錯誤畫面一枚按鈕都沒有（有意識的更正，不是漏刪）。
    assert [b.label for b in at.button] == []
    # 整頁其餘塊不畫（例外之後沒有任何一塊被畫出半截）。
    assert not any('class="hld-layer-label' in v for v in md)


def test_S6b1_訊息原文其餘字元逐字保留():
    at = _run("load_raises")
    assert "上游讀取失敗 token=‹已遮蔽› 請求逾時" in "\n".join(_raw(at))


def test_S6b1_mask_error與load_live要一起傳():
    from ui_v2.hld import page

    with pytest.raises(ValueError, match="要一起傳"):
        page.render(load_live=lambda: {}, mask_error=None)
    with pytest.raises(ValueError, match="要一起傳"):
        page.render(mask_error=str)


# ───────────────────────── S6b-1 第二輪（總管 2026-10-03 裁定） ─────────────────────────


@pytest.mark.parametrize("kind, type_name", [
    ("mask_raises", "RuntimeError"),   # 遮蔽函式本身拋例外
    ("mask_nonstr", "RuntimeError"),   # 遮蔽函式回傳非字串
    ("str_raises", "BadStr"),          # str(exc) 本身拋例外
])
def test_S6b1_後備_遮蔽或str壞了_只印型別_不帶訊息_不印Traceback(kind, type_name):
    from ui_v2.hld import logic

    at = _run(kind)
    assert len(at.exception) == 0, [x.value for x in at.exception]
    blob = _texts(at)
    assert "Traceback" not in blob
    assert _FAKE_SECRET not in blob
    md = [m.value for m in at.markdown]
    errs = [v for v in md if "⛔" in v]
    # 一般畫面一句狀態（逐字整行比對）；原始訊息只有型別、不帶任何訊息內容（逐字比對）。
    assert errs == [f'<div class="hld-line" style="color:{_red()}">{_plain_line()}</div>'], errs
    assert _raw(at) == [logic.fetch_failed_text(type_name)]
    for piece in ("上游讀取失敗", "請求逾時", "遮蔽壞了", "str 也壞了"):
        assert piece not in blob, piece
        assert piece not in "\n".join(_raw(at)), piece
    # 其餘畫面照錯誤畫面原樣；照印句跟著原文走，一般畫面不再印。
    assert not any(logic.PRINT_AS_IS_LINE in v for v in md)
    assert f'<div class="hld-title">{logic.PAGE_TITLE}</div>' in md
    assert [b.label for b in at.button] == []  # 客戶 2026-10-09 裁示：不掛「重新取數」
    assert not any('class="hld-layer-label' in v for v in md)


def _red():
    from ui_v2.hld import theme

    return theme.tone_hex("紅")


def test_S6b1_例外型別名也經遮蔽():
    at = _run("type_secret")
    assert len(at.exception) == 0
    blob = _texts(at)
    assert _FAKE_SECRET not in blob
    assert "⛔ 取數失敗：Err‹已遮蔽›：型別名裡藏了秘密" in _raw(at)
    assert not [v for v in _raw(at) if _FAKE_SECRET in v]
    assert [b.label for b in at.button] == []  # 客戶 2026-10-09 裁示：不掛「重新取數」


@pytest.mark.parametrize("kind", ["open_fund_bug", "current_fields_bug"])
def test_S6b1_try範圍最小_page自己的bug照常浮出_不畫成取數失敗(kind):
    # `_open_fund` 與 `_current_fields` 兩支都在 try 外先算；任一支拋例外都要照常冒出。
    at = _run(kind)
    assert len(at.exception) == 1
    assert "ZeroDivisionError" in at.exception[0].value or "page 自己的 bug" in at.exception[0].value
    assert "⛔ 取數失敗" not in "\n".join(m.value for m in at.markdown)

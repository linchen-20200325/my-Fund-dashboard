# -*- coding: utf-8 -*-
"""S8 F7 驗收骨架（只加守衛、不降任何既有守衛；BL-0573 F7；R05-SLICE-PLAN-1 c7466849369 S8）。

補的缺口（既有 `test_ui_v3_cold_start_routes_browser.py` 只測 390／1280、只看例外／溢出／內部名／導覽目標）：
1. **寬度矩陣加 1440**（F7：390／1280／1440）：每個已註冊頁（路由由 registry 衍生；現為 `/`、`/ast`、`/exp`、`/ai`、`/set`）在三個寬度都無例外、無橫向溢出、無頁面錯誤、無外部請求。
2. **假值字面**：頁面可見文字不得出現 `nan`／`NaN`／`None`／`null`／`undefined`／`Infinity`（missing ≠ 0；缺值只能用規則表字樣，不可漏出程式內部值）。
3. **AI-off**：頁面可見文字不得出現 Provider／模型名稱與「AI 分析中」；**OneBrain 槽內**不得出現暗示有證據母集／已授權的字樣（「已核證」「來源 N 項」…；G c7471174093 v2 的不可呈現清單；只掃槽內，🤖 頁「沒有任何已核證的證據輸入」是合法否定句）；
   OneBrain 靜態槽（`role="note"` 且含「OneBrain」）**一頁最多一個**（去重）。
4. 判定邏輯是**純函式** `violations(snapshot)`：快速測試以合成快照＋**負控**（每一類違規都必須轉紅、乾淨快照必須綠）證明守衛真的會抓；
   慢速測試（真伺服器＋Chromium）另在真頁面注入 DOM 違規（寬元素、`nan` 字、第二個 OneBrain 槽、Provider 名），同一函式必須轉紅。

範圍（NOT）：本檔不涵蓋缺值／過期／撤回／衝突／重啟／兩 session 的**資料情境**（要各頁真資料或夾具；隨各頁切片補）；不改任何產品碼、規則表或既有守衛；
不放行任何頁、不取數。⚠️ 市場頁離線時如實顯示取數失敗（沿冷啟動測試），本檔不斷言資料內容。
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]

WIDTHS = (390, 1280, 1440)
def routes_from_registry(pages) -> tuple:
    """路由由 registry 的**已註冊且可進**頁衍生（`mkt` 為 `/`，其餘 `/{slug}`）；未註冊（可見不可進）頁沒有路由。
    不寫死頁清單：頁集合改變（例如 S0 把 ai 換成不可進的 my）時矩陣自動跟著 registry，不靠刪路由降低覆蓋。"""
    return tuple("/" if p.slug == "mkt" else f"/{p.slug}" for p in pages if p.registered)


if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from ui_v3.shell.registry import IA_PAGES  # noqa: E402

ROUTES = routes_from_registry(IA_PAGES)

_FAKE_VALUE = re.compile(r"(?<![A-Za-z0-9_])(nan|NaN|None|null|undefined|Infinity)(?![A-Za-z0-9_])")
_PROVIDER = re.compile(r"(OpenAI|Gemini|Claude|Anthropic|GPT|ChatGPT|LLM)")
_AI_ON_PHRASES_PAGE = ("AI 分析中", "分析中…", "權利已核")                       # 全頁禁用（AI 恆未啟用）
# 槽內禁用（G c7471174093 v2：暗示有證據母集／已授權的字樣）。⚠️ 只掃 OneBrain 槽自己的文字：🤖 頁的「沒有任何已核證的證據輸入」是合法的否定句，掃全頁會誤殺。
_SLOT_PHRASES = re.compile(r"(已核證|已授權|來源\s*\d+\s*項|\d+\s*項證據|已核\s*\d+\s*張)")
_ONEBRAIN_MARK = "OneBrain"


def violations(snap: dict) -> list:
    """純函式：一個頁面快照 → 違規清單（空＝通過）。快照鍵：`exc`、`ovf`、`body`、`pageerrors`、`external`、`onebrain_notes`、`onebrain_text`。"""
    bad: list = []
    if snap.get("exc"):
        bad.append(("streamlit_exception", snap["exc"]))
    if snap.get("ovf", 0) > 0:
        bad.append(("horizontal_overflow", snap["ovf"]))
    if snap.get("pageerrors"):
        bad.append(("page_errors", len(snap["pageerrors"])))
    if snap.get("external"):
        bad.append(("external_requests", len(snap["external"])))
    body = snap.get("body", "")
    for m in _FAKE_VALUE.finditer(body):
        bad.append(("fake_value_literal", m.group(1)))
        break
    for m in _PROVIDER.finditer(body):
        bad.append(("provider_name", m.group(1)))
        break
    # 核准設計更動（GPT 12/11 07:41Z）：「取得資料不代表來源使用或保存權利已核准」是否定句（資料健康度頁尾），不是宣稱權利已核；先剔除該核准整句再查
    body_ai = body.replace("取得資料不代表來源使用或保存權利已核准", "")
    for p in _AI_ON_PHRASES_PAGE:
        if p in body_ai:
            bad.append(("ai_on_phrase", p))
    m = _SLOT_PHRASES.search(snap.get("onebrain_text", ""))
    if m:
        bad.append(("onebrain_slot_implies_evidence", m.group(1)))
    if snap.get("onebrain_notes", 0) > 1:
        bad.append(("duplicate_onebrain_slot", snap["onebrain_notes"]))
    return bad


# ───────────── 快速：純函式＋負控（不需瀏覽器） ─────────────
_CLEAN = dict(exc=0, ovf=0, body="市場與趨勢 ◇ 資料未備 OneBrain 解釋：未啟用", pageerrors=[], external=[], onebrain_notes=1, onebrain_text="OneBrain 解釋：未啟用")


def test_clean_snapshot_passes():
    assert violations(_CLEAN) == []


@pytest.mark.parametrize("patch,kind", [
    ({"exc": 1}, "streamlit_exception"),
    ({"ovf": 12}, "horizontal_overflow"),
    ({"pageerrors": ["boom"]}, "page_errors"),
    ({"external": ["https://example.com/x.js"]}, "external_requests"),
    ({"body": "淨值 nan"}, "fake_value_literal"),
    ({"body": "報酬 None %"}, "fake_value_literal"),
    ({"body": "undefined"}, "fake_value_literal"),
    ({"body": "由 Gemini 生成"}, "provider_name"),
    ({"body": "GPT 判斷"}, "provider_name"),
    ({"body": "AI 分析中…"}, "ai_on_phrase"),
    ({"body": "權利已核"}, "ai_on_phrase"),
    ({"onebrain_text": "來源 3 項已核證"}, "onebrain_slot_implies_evidence"),
    ({"onebrain_text": "已授權"}, "onebrain_slot_implies_evidence"),
    ({"onebrain_notes": 2}, "duplicate_onebrain_slot"),
])
def test_negative_control_every_violation_class_turns_red(patch, kind):
    out = violations({**_CLEAN, **patch})
    assert kind in [k for k, _ in out], out


def test_negated_wording_outside_the_slot_is_not_a_violation():
    """🤖 頁合法句「目前沒有任何已核證的證據輸入」在槽外 → 不誤殺（全頁掃會誤殺；這是範圍負控）。"""
    assert violations({**_CLEAN, "body": "目前沒有任何已核證的證據輸入"}) == []


@pytest.mark.parametrize("body", ["manager", "Nancy", "nonexistent", "Nonetheless", "資料未備", "0.00%"])
def test_fake_literal_scan_does_not_misfire_on_ordinary_text(body):
    assert violations({**_CLEAN, "body": body}) == []          # 詞界：不誤殺含 nan／None 子字串的字；真 0 也不是違規（真 0 ≠ missing，兩者本來就要能區分）


def test_matrix_covers_three_widths_and_every_registered_route():
    assert WIDTHS == (390, 1280, 1440)
    assert ROUTES == routes_from_registry(IA_PAGES) and "/" in ROUTES and len(ROUTES) == sum(1 for p in IA_PAGES if p.registered) >= 4
    # 負控：registry 多一個已註冊頁→矩陣多一條；少一個→少一條（覆蓋跟著 registry 走，不被悄悄降低）
    from ui_v3.shell.registry import PageSlot
    extra = IA_PAGES + (PageSlot("zzz", "🧪 測試", True, None, "unwired"),)
    assert len(routes_from_registry(extra)) == len(ROUTES) + 1
    assert len(routes_from_registry(IA_PAGES[1:])) == len(ROUTES) - 1


# ───────────── 慢速：真伺服器＋Chromium ─────────────
pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")
sys.path.insert(0, str(_ROOT / "tests" / "ui_v2"))
import _ui_v2_chromium  # noqa: E402  瀏覽器解析（CI 找不到要 fail）

_ENTRY = _HERE / "preview_cold_entry.py"


def _snapshot(page, external: list, errors: list) -> dict:
    page.wait_for_timeout(2500)
    return dict(
        exc=page.locator('[data-testid="stException"]').count(),
        ovf=page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"),
        body=re.sub(r"\s+", " ", page.inner_text("body")),
        pageerrors=list(errors), external=list(external),
        onebrain_notes=page.locator('[role="note"]', has_text=_ONEBRAIN_MARK).count(),
        onebrain_text=" ".join(t for t in page.locator('[role="note"]', has_text=_ONEBRAIN_MARK).all_inner_texts()),
    )


@pytest.fixture(scope="module")
def server_and_browser():
    api = _ui_v2_chromium.import_sync_api()
    with _ui_v2_chromium.streamlit_server(_ENTRY) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _open(browser, base, route: str, width: int):
    ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="zh-TW", has_touch=width <= 768)
    page = ctx.new_page()
    page.set_default_timeout(60000)
    external, errors = [], []
    page.on("request", lambda r: external.append(r.url) if not re.match(r"^(http://127\.0\.0\.1|http://localhost|data:|blob:|about:)", r.url) else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + route)
    page.wait_for_selector("h1", timeout=45000)
    return ctx, page, external, errors


@pytest.mark.slow
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("route", ROUTES)
def test_every_registered_page_passes_the_f7_matrix(server_and_browser, route, width):
    base, browser = server_and_browser
    ctx, page, external, errors = _open(browser, base, route, width)
    try:
        snap = _snapshot(page, external, errors)
    finally:
        ctx.close()
    assert violations(snap) == [], (route, width, violations(snap))


@pytest.mark.slow
@pytest.mark.parametrize("inject,kind", [
    ("document.body.insertAdjacentHTML('beforeend','<div id=uv3-neg style=\"width:3000px;height:4px\"></div>')", "horizontal_overflow"),
    ("document.body.insertAdjacentHTML('beforeend','<p>淨值 nan</p>')", "fake_value_literal"),
    ("document.body.insertAdjacentHTML('beforeend','<p>由 Gemini 生成</p>')", "provider_name"),
    ("document.body.insertAdjacentHTML('beforeend','<div role=note>OneBrain 解釋：未啟用</div><div role=note>OneBrain 解釋：未啟用</div><div role=note>OneBrain 解釋：未啟用</div>')", "duplicate_onebrain_slot"),
    ("document.body.insertAdjacentHTML('beforeend','<div role=note>OneBrain 來源 3 項已核證</div>')", "onebrain_slot_implies_evidence"),
])
def test_negative_control_real_page_dom_violation_turns_the_same_function_red(server_and_browser, inject, kind):
    base, browser = server_and_browser
    ctx, page, external, errors = _open(browser, base, "/", 390)
    try:
        assert violations(_snapshot(page, external, errors)) == [], "注入前必須先是綠的"
        page.evaluate(inject)
        out = violations(_snapshot(page, external, errors))
    finally:
        ctx.close()
    assert kind in [k for k, _ in out], out

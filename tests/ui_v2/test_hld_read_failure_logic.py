# -*- coding: utf-8 -*-
"""hld「讀取失敗不說空」（客戶 2026-10-05 核准開工）：讀不到不是空。純函式測試，不需要 streamlit。

- 設定讀取失敗（`errors["user_setting"]` 有值、`user_setting` 為空列表）→ 不說「尚未設定區間」「尚未設定門檻」
  「門檻一列也沒有」，印「⛔ 取數失敗：<原文>」（客戶 2026-10-05 裁示）。
- 持倉表讀取失敗（`errors["holding"]` 有值、`holding` 為空列表）→ 不說「尚未建立任何持倉」
  （燈不說：失敗不等於空，說了就是造假 —— 客戶 2026-09-28 核准，alo 草稿第 16 題）。
- 示範模式輸出不得改變；修法沿用既有字句（客戶 2026-10-05 裁示）。

資料形狀照正式模式：一律走 `live.build_live_model`；假資料去掉示意字樣，掛在 `DIRECT_POLICY_ID` 下的持倉改掛到既有保單
（同 `test_hld_live_logic.py::_scenario_args`）。本檔不 import `services`、`repositories`：常數一律用 AST 讀。
"""

import ast
import copy
import functools
import hashlib
import json
import pathlib
import sys
import uuid
from datetime import date

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from ui_v2.hld import live, logic  # noqa: E402
from ui_v2_fixtures import hld as fixtures  # noqa: E402
from _py_baseline_guard import baseline_python_only  # noqa: E402  # BL-0342／BL-0453：基準 CPython 3.11，非基準 skip／CI fail
# BL-0250 批次 3-B：產生處新增的標記鍵（`ui_v2/page_health.py::MARK_KEYS`）與 `_missing_cells` 同一類，摘要時略過；
# 期望值一個都沒改（拿掉標記之後逐格仍與改動前相同）。
from ui_v2.page_health import MARK_KEYS as _BATCH3B_MARKS  # noqa: E402

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _module_constant(rel, name):
    """用 AST 從原始檔讀出一個常數（本檔不 import 那些模組，也不另抄一份字面）。"""
    path = _REPO_ROOT / rel
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} 不在 {rel}")


_DIRECT_ID = _module_constant("services/v2_tables/contract.py", "DIRECT_POLICY_ID")
_L1 = "repositories/policy_supplement_repository.py"
_POLICY_TAB = _module_constant(_L1, "POLICY_TAB_SOURCE")
_SOURCES = frozenset({
    _POLICY_TAB,
    _module_constant(_L1, "TAB_POLICY_PROFILE"),
    _module_constant(_L1, "TAB_HOLDING_SUPPLEMENT"),
})
_REHOME_POLICY = "P-001"
# ~~`_TODAY = date(2026, 10, 2)`~~ → 2026-10-13 客戶裁示（狀態更新，不是漏刪）：淨值日距今**大於** 10 天 → 資料未備、不再照算。
# 假資料最後一筆淨值是 2026-09-18，10-02 已是 14 天 ⇒ 本檔驗的事（取數組裝、讀取失敗不說空）會被整片資料未備蓋掉。
# 改用恰 10 天（照用）的 9/28；資料未備本身的驗證在 `test_hld_live_freshness.py`。
_TODAY = date(2026, 9, 28)

# 兩個讀取失敗的原文是資料，不是字句。設定那一句由解析器實際產生（正式模式寫進 `errors["user_setting"]` 的路之一）。
_S = live.parse_user_settings({
    "hld_window_start": {
        "setting_key": "hld_window_start", "setting_value": "2026/06/01", "value_kind": "date", "updated_at": None,
    },
})[1]
_H = "ConnectionError: 持倉表讀取逾時（測試用原文）"
_FF_S = logic.fetch_failed_text(_S)
_FF_H = logic.fetch_failed_text(_H)

_UNSET_PHRASES = ("尚未設定區間", "尚未設定門檻", "門檻一列也沒有")
_EMPTY_PHRASES = (logic.TEXT_NO_HOLDING, "holding 尚無資料")
_APPLIED = {
    "applied_window": (fixtures.WINDOW_START, fixtures.WINDOW_END),
    "applied_rules": [{"indicator": "最大回撤", "direction": "低於", "value": -10.0}],
}


def _scrub(node):
    """拿掉假資料本身帶的「（示意）」（同 `test_hld_live_logic.py::_scrub`）。"""
    if isinstance(node, str):
        return node.replace(logic.HINT, "")
    if isinstance(node, dict):
        return {k: _scrub(v) for k, v in node.items()}
    if isinstance(node, list):
        return [_scrub(v) for v in node]
    if isinstance(node, tuple):
        return tuple(_scrub(v) for v in node)
    return node


def _rehome(dataset):
    for holding in dataset.get("holding") or ():
        if holding["policy_id"] == _DIRECT_ID:
            holding["policy_id"] = _REHOME_POLICY
    return dataset


def _prov(dataset):
    """L2 `build_nav_table` 的 `provenance` 形狀：淨值表裡每一檔一筆，全部即時取回。"""
    return {
        row["fund_code"]: {
            "source": "MoneyDJ:x",
            "fetched_at": "2026-09-19T02:00:00+00:00",
            "ccy_source": "holding",
            "cache_fallback": False,
            "stale": None,
        }
        for row in dataset.get("nav") or ()
    }


def _build(dataset, **kw):
    return live.build_live_model(
        dataset, direct_policy_id=_DIRECT_ID, nav_provenance=_prov(dataset), today=_TODAY, **kw
    )


def _build_logic(dataset, **kw):
    """客戶 2026-10-16 裁示第 2 點：正式模式不再收「套用」的值（`live.build_live_model` 沒有那兩個參數、「套用」停用），
    「設定讀取失敗後按套用」這條路在正式模式已經不可達。`logic` 那幾支判定（空白套用仍算未知等）一字未改，
    原本經 `_build` 走正式模式驗它們的測試改成直接打 `logic.build_page_model`（`demo_hint=False`），
    驗的仍是同一段 `logic`；正式模式那一層另由 `test_hld_live_logic.py` 的第 2 點測試驗。"""
    return logic.build_page_model(dataset, demo_hint=False, **kw)


def _full():
    """`full` 情境的正式形狀。"""
    return _scrub(_rehome(copy.deepcopy(fixtures.dataset_full())))


def _s1():
    """只有設定讀取失敗：`user_setting` 空列表、`errors["user_setting"]` 帶原文（呼叫端契約）。"""
    ds = _full()
    ds["user_setting"] = []
    ds["errors"] = {"user_setting": _S}
    return ds


def _s2():
    """只有持倉表讀取失敗。形狀照 `live.assemble_live_load` 持倉讀取失敗那一支：
    持倉、保單、淨值都是空列表，`errors["holding"]` 帶原文；配息與基金資料照 `pending_tables` 尚未接上。"""
    ds = _full()
    for table in ("holding", "policy", "nav", "dividend", "fund_profile"):
        ds[table] = []
    ds["errors"] = {"holding": _H}
    ds["pending_tables"] = ["fund_profile", "dividend"]
    return ds


def _s3():
    """兩者同時。"""
    ds = _s2()
    ds["user_setting"] = []
    ds["errors"] = {"holding": _H, "user_setting": _S}
    return ds


def _unset():
    """真的沒設定：讀得到、三列的值都是空；沒有 `errors["user_setting"]`。"""
    ds = _full()
    ds["user_setting"] = fixtures.user_settings()
    ds["errors"] = {}
    return ds


def _empty():
    """真的沒有持倉：讀得到、零列；沒有 `errors["holding"]`。"""
    ds = _full()
    for table in ("holding", "policy", "nav", "dividend", "fund_profile"):
        ds[table] = []
    ds["errors"] = {}
    return ds


def _strings(node):
    return logic.collect_ui_strings(node)


def _hits(node, phrases):
    return [s for s in _strings(node) if any(p in s for p in phrases)]


def _block(model, code):
    return logic.find_block(model, code)


# ═══════════ 裁示 1：設定讀取失敗顯示「⛔ 取數失敗：<原文>」 ═══════════


def test_T1正_設定讀取失敗_讀設定的五塊印出原文_HLD1同一句只寫一次():
    assert _S, "解析器沒有回問題訊息 —— 這一組會變成空掃"
    model = _build(_s1())
    for code in ("HLD-1", "HLD-2", "HLD-3", "HLD-4", "HLD-8"):
        assert _FF_S in _block(model, code)["detail_lines"], code
    assert _block(model, "HLD-4")["summary_text"] == _FF_S
    hld1 = _block(model, "HLD-1")
    placeholder = hld1["_placeholder"]
    assert (placeholder["_state"], placeholder["text"], placeholder["reason_text"]) == (
        logic.STATE_ERROR, logic.ERR_TEXT, _S)
    assert (hld1["_state"], hld1["summary_text"]) == (logic.STATE_ERROR, _FF_S)
    assert hld1["detail_lines"] == [_FF_S, logic.PRINT_AS_IS_LINE]


def test_T1反_真的沒設定_不印取數失敗_照舊說未設定():
    model = _build(_unset())
    assert [s for s in _strings(model) if "⛔" in s] == []
    assert _block(model, "HLD-1")["_placeholder"]["text"] == logic.NA_NO_RULES
    assert _block(model, "HLD-4")["summary_text"] == "尚未設定區間；門檻一列也沒有；存檔停用"


# ═══════════ 裁示 2：`BLOCK_SOURCE_TABLES` 加 `user_setting` ═══════════


def test_T2a正_三塊的來源表最後一張是user_setting_兩支都回設定的原文_持倉表排在設定前面():
    s1 = _s1()
    empty_s1 = _empty()
    empty_s1["user_setting"] = []
    empty_s1["errors"] = {"user_setting": _S}
    for code in ("HLD-1", "HLD-2", "HLD-3"):
        assert logic.BLOCK_SOURCE_TABLES[code][-1] == "user_setting", code
        assert logic.unsurfaced_source_error(s1, code) == _S, code
        assert logic.source_error(empty_s1, code) == _S, code
    s3 = _s3()
    assert [logic.source_error(s3, code) for code in ("HLD-1", "HLD-2", "HLD-3")] == [_H, _S, _H]


def test_T2a反_只動那三塊_逐值清單不動():
    assert set(logic.BLOCK_SOURCE_TABLES) == {"HLD-1", "HLD-2", "HLD-3"}
    assert logic._SURFACED_PER_VALUE == ("nav", "dividend")


# ═══════════ 裁示 2：HLD-4／5／8 不得畫成「未設定」 ═══════════


def test_T2b正_設定讀取失敗_HLD4_5_8沒有任何未設定字句():
    model = _build(_s1())
    for code in ("HLD-4", "HLD-5", "HLD-8"):
        assert _hits(_block(model, code), _UNSET_PHRASES) == [], code


def test_T2b反_真的沒設定_HLD5與HLD8照舊印尚未設定區間():
    model = _build(_unset())
    assert logic.NA_NO_WINDOW in _block(model, "HLD-5")["detail_lines"]
    hld8 = _block(model, "HLD-8")
    assert logic.NA_NO_WINDOW in hld8["detail_lines"]
    assert {row[key]["text"] for row in hld8["_rows"] for key in ("drawdown", "principal")} == {logic.NA_NO_WINDOW}


# ═══════════ 總管 2026-10-05 裁定：「未設定」字句全面拿掉（HLD-0／1／2／3／7 也一樣） ═══════════


def test_全面正_設定讀取失敗_全頁沒有任何未設定字句_核心卡主值全是取數失敗():
    model = _build(_s1())
    assert _hits(model, _UNSET_PHRASES) == []
    for code in ("HLD-2", "HLD-3"):
        texts = {mv["text"] for group in _block(model, code)["fund_groups"] for mv in group["main_values"]}
        assert texts == {logic.ERR_TEXT}, code


def test_全面反_真的沒設定_全頁照舊說未設定():
    model = _build(_unset())
    assert _hits(model, ("尚未設定區間",)) and _hits(model, ("尚未設定門檻",))


def test_HLD7_設定讀取失敗_每一列的輸出與所在那一塊上的字串相同():
    model = _build(_s1())
    rows = _block(model, "HLD-7")["_rows"]
    assert rows, "一列也沒有 —— 這一條會變成空掃"
    for row in rows:
        shown = logic.value_shown_in_block(model, row["_owner_code"], row["_fund_code"], row["_indicator"])
        assert row["output_text"] == shown, (row["_indicator"], row["_fund_code"])


# ═══════════ HLD-0：兩句補述 ═══════════


def test_HLD0正_設定讀取失敗_紅燈不補述尚未設定門檻():
    lamp = _block(_build(_s1()), "HLD-0")
    assert lamp["_tone"] == "紅"
    assert [line for line in lamp["lines"] if logic.TEXT_NO_RULES in line] == []


def test_HLD0反_真的沒設門檻又有取數失敗_補述照留():
    ds = _unset()
    ds["errors"] = {"dividend": "ConnectionError: 配息讀取逾時（測試用原文）"}
    lamp = _block(_build(ds), "HLD-0")
    assert lamp["_tone"] == "紅"
    assert f"（另：{logic.TEXT_NO_RULES}。門檻由你自己輸入，這一頁不提任何候選值）" in lamp["lines"]


# ═══════════ 裁示 2：示範模式輸出不得改變 ═══════════
# 期望值在改動前的程式（`a43dd54`）上產生，**不從被測程式現撈** —— 現撈等於拿被測物當期望值，這一條就恆真。

_APPLIED_STATES = (
    {},
    {
        "applied_window": (fixtures.WINDOW_START, fixtures.WINDOW_END),
        "applied_rules": [{"indicator": "最大回撤", "direction": "低於", "value": -5.0}],
    },
    {"applied_window": (None, None), "applied_rules": []},
)


def _digest(obj) -> str:
    """與 `test_hld_logic.py::_cell_digest` 同一套正規化：dict 鍵排序、set 轉排序後的 list、tuple 轉 list、
    非 JSON 型別取 `repr`。"""
    def scrub(value):
        # ◆／◇ 小批（2026-10-17）：logic 新增的呈現標記鍵（`_missing_cells`、`_missing_fields`，只告訴正式模式哪幾格畫 ◇）
        # 不算進摘要 —— 本守衛釘的是判定與既有字面，標記本身的對錯由 `tests/ui_v2/test_symbols_logic.py` 驗。
        # 摘要期望值一個都沒改：拿掉標記之後逐格仍與改動前相同。
        # P1-④（2026-10-18）：HLD-1 正式模式新增的彙總鍵 `_unevaluated_count`（持倉體檢 ① 的 j，只彙總既有逐檔判定）同理不算進摘要；
        # 它的值由 `tests/ui_v2/test_sections_logic.py` 逐情境驗。期望值一個都沒改。
        if isinstance(value, dict):
            return {k: scrub(v) for k, v in sorted(value.items())
                    if k not in ("_missing_cells", "_missing_fields", "_unevaluated_count", *_BATCH3B_MARKS)}
        if isinstance(value, (list, tuple)):
            return [scrub(v) for v in value]
        if isinstance(value, set):
            return sorted(scrub(v) for v in value)
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        return repr(value)

    blob = json.dumps(scrub(obj), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


def _restore_old_page_title(node, new: str, old: str) -> int:
    """2026-10-27 BL-0478（`DEC-2026-10-27-02`，決策者：客戶）：頁名換成正式頁名後，模型頂層 `title` 是唯一改的一格。
    把等於新頁名的 `title` 原地還原成舊頁名，回傳還原了幾格；呼叫端斷言 > 0，再拿舊基準值比 —— 證明模型只差頁名這一格。"""
    count = 0
    if isinstance(node, dict):
        if node.get("title") == new:
            node["title"] = old
            count += 1
        for value in node.values():
            count += _restore_old_page_title(value, new, old)
    elif isinstance(node, (list, tuple)):
        for value in node:
            count += _restore_old_page_title(value, new, old)
    return count


def _demo_models(name):
    """示範模式：每一個展開狀態（不展開＋每一筆持倉）× 三種套用狀態 × 示意字樣開／關。"""
    args = fixtures.scenario(name)
    open_ids = [None] + [h["holding_id"] for h in args["dataset"].get("holding") or ()]
    return [
        logic.build_page_model(**copy.deepcopy(args), open_fund=open_id, demo_hint=hint, **applied)
        for open_id in open_ids
        for applied in _APPLIED_STATES
        for hint in (True, False)
    ]


def _live_models(name):
    """正式模式：去掉示意字樣、改掛保單之後，~~三種套用狀態~~ 一個模型。
    → 客戶 2026-10-16 裁示第 2 點（有意識的更正，不是漏刪）：正式模式不再收套用的值（`build_live_model` 沒有那兩個參數），
    三種套用狀態在正式模式是同一個輸入，只留一個（原本 `_APPLIED_STATES` 第一種 `{}` 那一個）。"""
    args = _scrub(copy.deepcopy(fixtures.scenario(name)))
    _rehome(args["dataset"])
    return [
        live.build_live_model(
            **copy.deepcopy(args), direct_policy_id=_DIRECT_ID, nav_provenance=_prov(args["dataset"]),
            today=_TODAY,
        )
    ]


# 情境名 → (示範模式那一組模型的摘要, 正式模式那一組模型的摘要)。
# 量測於改動前的 `a43dd54`（`logic.py` 與 `cfd0c97` 相同，兩者算出的值一致；換 `PYTHONHASHSEED` 重算不變）。
_BASELINE = {
    # ⚠️ 2026-10-19（客戶裁示 `DEC-2026-10-19-05`，BL-0250 批次 3-A U4：正式模式不畫永遠停用的「套用」，HLD-4 說明區最前面多一句
    #    `live.TEXT_APPLY_NOT_SHOWN`）：17 個情境的**正式模式**那一格全部換新值（有意識的更正，不是漏刪；各格行尾劃線保留舊值），
    #    示範模式 17 格一格未動。換之前先證明（量測日 2026-10-19，Python 3.11）：把新模型 `HLD-4` 的 `notes[0]`（那一句）拿掉重算，
    #    17 格舊值逐格原樣重現；也就是差異只來自那一句。「套用」那一枚按鈕照舊在模型裡（停用＋原因），只是畫面層不畫。
    # ⚠️ 2026-10-19（客戶裁示 `DEC-2026-10-19-04`，BL-0250 批次 1：正式模式拿掉開發沿革與元件說明句、改寫兩句）：17 個情境的
    #    **正式模式**那一格全部換新值（有意識的更正，不是漏刪；各格行尾劃線保留舊值），示範模式 17 格一格未動。
    #    換之前先證明（量測日 2026-10-19，Python 3.11）：把 `ui_v2/hld/live.py::LIVE_TEXT_EDITS` 清空重算，17 格舊值逐格原樣重現；
    #    也就是差異只來自那張整句替換表（HLD-1／HLD-2／HLD-3／HLD-4／HLD-5／HLD-6／HLD-7／HLD-8 的說明句）。
    # ⚠️ 2026-10-16（客戶裁示第 2 點：HLD-4 只有已存設定生效、正式模式「套用」停用、「存檔」接上）：17 個情境的**正式模式**
    #    那一格全部換新值（有意識的更正，不是漏刪；各格行尾劃線保留舊值），示範模式 17 格一格未動。
    #    換之前先證明（量測日 2026-10-16，Python 3.11）：以 `8bd6c6b`（`git archive` 舊程式）與本次程式，對 17 個情境
    #    產生同一組模型（示範模式 372 個 ＋ 正式模式「沒按套用」那一個）逐節點比對 —— 示範模式 0 處差異；
    #    正式模式差異全部落在 `HLD-4`（`blocks[4]`）：`buttons[1]`（套用）的 `_enabled` 15 處、`disabled_reason` 17 處，
    #    `buttons[2]`（存檔）的 `_enabled` 13 處、`disabled_reason` 17 處，`notes[0]` 17 處（套用那一句換成存檔範圍那一句），
    #    其他 0 處。正式模式每情境由三個模型改為一個（見 `_live_models`），所以舊值無法逐格重現於新函式，只能以上述比對歸因。
    # ⚠️ 2026-10-16（客戶裁示第 7 點：黃色「不適用」改中性灰）：本表 15 個情境的兩格換新值（有意識的更正，不是漏刪），
    #    舊值見 `bde5568`；`empty`、`emptyfail` 兩情境一格未動。換之前先證明：以 `bde5568` 的程式與本次程式對本表全部情境
    #    逐模型做結構比對，唯一的差異是 `_tone` 由黃改灰，而且全落在 `業務例外` 節點（3880 處）或同級哨符塊（36 處）上，
    #    其他差異 0 處（量測日 2026-10-16，Python 3.11；下一張表同一次比對）。
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"480956eb73ea"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "full": ("6976f8936c07", "da6869e4f9a1"),  # 正式模式舊值 ~~"7aeb7cbbd59b"~~（2026-10-16 第 2 點）、~~"623948256820"~~（2026-10-19 BL-0250 批次 1）、~~"94f0b42793d3"~~（2026-10-19 BL-0250 批次 2）、~~"e3c073fbf465"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-09（客戶裁示：S6b-3 正式畫面拿掉「重新取數」）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"0557ba93e77b"~~。
    #    17 個情境中只有示範模式掛得出「重新取數」的 srcmiss、fetchfail、tiedstate、twofail 四格的正式模式值改變；示範模式值一格不變（3.11）。
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"65245d17a65b"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "srcmiss": ("3155e155f675", "3dfec5d07839"),  # 正式模式舊值 ~~"9f9375265558"~~（2026-10-16 第 2 點）、~~"a01470bbd37a"~~（2026-10-19 BL-0250 批次 1）、~~"81c79cf68b1f"~~（2026-10-19 BL-0250 批次 2）、~~"cc8202995829"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-08（客戶裁示：結論燈兩句）：HLD-0／HLD-1 不再說「無偏離項」，換新值（有意識的更正，不是漏刪）；舊值 ~~("0bc089371169", "632657e86044")~~。
    #    換之前先證明：以 `1384e1b` 的 logic 重算，舊值原樣重現；17 個情境只有 bizexc、onenav、tiedstate 三格不同（3.11）。
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"be0d6f62850b"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "bizexc": ("e1b420100452", "c26b0881111a"),  # 正式模式舊值 ~~"937db0e1de08"~~（2026-10-16 第 2 點）、~~"9db4f8fbbbcb"~~（2026-10-19 BL-0250 批次 1）、~~"5d655bfdd6eb"~~（2026-10-19 BL-0250 批次 2）、~~"5ab9dfbcad61"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-09（客戶裁示：S6b-3 正式畫面拿掉「重新取數」）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"0803dd5d4def"~~。
    #    17 個情境中只有示範模式掛得出「重新取數」的 srcmiss、fetchfail、tiedstate、twofail 四格的正式模式值改變；示範模式值一格不變（3.11）。
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"50eee798b051"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "fetchfail": ("1f387643a060", "eda8106397c8"),  # 正式模式舊值 ~~"a76c8ed781c7"~~（2026-10-16 第 2 點）、~~"8038568a12e3"~~（2026-10-19 BL-0250 批次 1）、~~"d19addb55cb8"~~（2026-10-19 BL-0250 批次 2）、~~"b09e8f615463"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"4fd09632f697"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "nothr": ("c68b9f4e5146", "f28f364fc645"),  # 正式模式舊值 ~~"ec14e7c0a09e"~~（2026-10-16 第 2 點）、~~"47b377ca9adc"~~（2026-10-19 BL-0250 批次 1）、~~"acbe5e14190a"~~（2026-10-19 BL-0250 批次 2）、~~"5e7a791de948"~~（2026-10-19 BL-0250 批次 3-A）
    "empty": ("9fed2f3a1d0a", "f0dbc5e48f31"),  # 正式模式舊值 ~~"de19a6aaee05"~~（2026-10-16 第 2 點）、~~"449550161c02"~~（2026-10-19 BL-0250 批次 1）、~~"eba412d4a610"~~（2026-10-19 BL-0250 批次 2）、~~"9f7a9683b344"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-18（客戶裁示 BL-0373，`DEC-2026-10-18-01`）：emptyfail、twofail 兩格的正式模式值換新（有意識的更正，不是漏刪）；
    #    換之前先證明：同一份正式模式輸入只把 `strict_fetch_failure` 關掉重算，差異只在 emptyfail 的 HLD-6、twofail 的 HLD-7
    #    （`_state` 資料未備 → 系統錯誤、`_tone`、`summary_text`、`detail_lines`），其他 0 處；示範模式 17 格一格未動（Python 3.11）。
    # ⚠️ 同日第二次更正（44 第七節第三小節之九其二第 5 條統一規則）：emptyfail 沒有持倉、只有配息取數失敗 ⇒ 成因混合，
    #    HLD-6 改為資料未備那一句照留、另寫取數失敗原文（塊態回到資料未備）；差異只在 HLD-6 的 `_state`／`_tone`／`summary_text`／
    #    `detail_lines`，其他 0 處；示範模式一格未動。
    "emptyfail": ("87d83bb69775", "1528cf30c618"),  # 正式模式舊值 ~~"3231755732ce"~~（2026-10-16 第 2 點）、~~"2e66e55e29f0"~~、~~"3e7974d12e29"~~（2026-10-18 BL-0373）、~~"012a6b20fe22"~~（2026-10-19 BL-0250 批次 1）、~~"0a16744fcbf1"~~（2026-10-19 BL-0250 批次 2）、~~"520e0be9c2f0"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"7a6b9977ea59"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "noexceed": ("6e9dbb798c8a", "6e308ab74008"),  # 正式模式舊值 ~~"60450c9893a7"~~（2026-10-16 第 2 點）、~~"6efa64962fc3"~~（2026-10-19 BL-0250 批次 1）、~~"ac7198e02c4f"~~（2026-10-19 BL-0250 批次 2）、~~"8e5b572b3be6"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"a54793d3f167"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "other_window": ("ab60e0f82b0a", "c50916acc338"),  # 正式模式舊值 ~~"99bc4a8f2dbc"~~（2026-10-16 第 2 點）、~~"3f3851ba5d6c"~~（2026-10-19 BL-0250 批次 1）、~~"f68d2c715ba5"~~（2026-10-19 BL-0250 批次 2）、~~"3cbdbdcaa7f6"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-08（客戶裁示：結論燈兩句）：HLD-0／HLD-1 不再說「無偏離項」，換新值（有意識的更正，不是漏刪）；舊值 ~~("dcc5c9a80f00", "fbf120f7d7a3")~~。
    #    換之前先證明：以 `1384e1b` 的 logic 重算，舊值原樣重現；17 個情境只有 bizexc、onenav、tiedstate 三格不同（3.11）。
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"afc63319f5ec"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "onenav": ("232dc77f0e39", "5be9b1a8af2f"),  # 正式模式舊值 ~~"41374f22c5e9"~~（2026-10-16 第 2 點）、~~"9c213f2aab45"~~（2026-10-19 BL-0250 批次 1）、~~"3cfdb9153fae"~~（2026-10-19 BL-0250 批次 2）、~~"8944caf45dd2"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-08（客戶裁示：結論燈兩句）：HLD-0／HLD-1 不再說「無偏離項」，換新值（有意識的更正，不是漏刪）；舊值 ~~("ade666d29a29", "83911f05520d")~~。
    #    換之前先證明：以 `1384e1b` 的 logic 重算，舊值原樣重現；17 個情境只有 bizexc、onenav、tiedstate 三格不同（3.11）。
    # ⚠️ 2026-10-09（客戶裁示：S6b-3 正式畫面拿掉「重新取數」）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"20a402ef0d16"~~。
    #    17 個情境中只有示範模式掛得出「重新取數」的 srcmiss、fetchfail、tiedstate、twofail 四格的正式模式值改變；示範模式值一格不變（3.11）。
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"1ae8a608b7b5"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "tiedstate": ("d709a0a69eb0", "8692d5eb7171"),  # 正式模式舊值 ~~"a77ee9b3cb77"~~（2026-10-16 第 2 點）、~~"8a12f17ec5e3"~~（2026-10-19 BL-0250 批次 1）、~~"b31289d9cb66"~~（2026-10-19 BL-0250 批次 2）、~~"3dfa3a9198e0"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-09（客戶裁示：S6b-3 正式畫面拿掉「重新取數」）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"fdc3c45c05f8"~~。
    #    17 個情境中只有示範模式掛得出「重新取數」的 srcmiss、fetchfail、tiedstate、twofail 四格的正式模式值改變；示範模式值一格不變（3.11）。
    "twofail": ("9d25e1774901", "fad2f9452fb5"),  # 正式模式舊值 ~~"3a1a5c083b7a"~~（2026-10-16 第 2 點）、~~"c82712ae56a9"~~（2026-10-18 BL-0373）、~~"ea63fc5a4b58"~~（2026-10-19 BL-0250 批次 1）、~~"04dac617ab10"~~（2026-10-19 BL-0250 批次 2）、~~"d4325792b22c"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"6294a2551be9"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "holdfail": ("1e417571d326", "012d3d2b2ba5"),  # 正式模式舊值 ~~"e9b97bc4ba17"~~（2026-10-16 第 2 點）、~~"6efb0a8e9bbc"~~（2026-10-19 BL-0250 批次 1）、~~"ba6aa59b3356"~~（2026-10-19 BL-0250 批次 2）、~~"6cfa22ae68b7"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"b28c4f76b50c"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "profilefail": ("57235e6db261", "114abf0d9b53"),  # 正式模式舊值 ~~"7b6a2d75c1c4"~~（2026-10-16 第 2 點）、~~"54b74494ca73"~~（2026-10-19 BL-0250 批次 1）、~~"188a61ec3916"~~（2026-10-19 BL-0250 批次 2）、~~"9a245609bece"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"0a3e78075e81"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "holdfail_nothr": ("3e1d6274ac7f", "fb3cddd0aaf9"),  # 正式模式舊值 ~~"f74ff4a28a58"~~（2026-10-16 第 2 點）、~~"d783700b4e3b"~~（2026-10-19 BL-0250 批次 1）、~~"664853bfa13d"~~（2026-10-19 BL-0250 批次 2）、~~"eea0a7f9067a"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"f31b5ac86e6e"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "badrange": ("74345d2d70cc", "452c0fb5783c"),  # 正式模式舊值 ~~"7d06f403f469"~~（2026-10-16 第 2 點）、~~"e125b22901ab"~~（2026-10-19 BL-0250 批次 1）、~~"c7339a8fa063"~~（2026-10-19 BL-0250 批次 2）、~~"30608d4e963d"~~（2026-10-19 BL-0250 批次 3-A）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：只換正式模式那一格（有意識的更正，不是漏刪）；舊值 ~~"f09a6e57d685"~~。
    #    原因是本檔固定的 today 由 10-02 改 09-28（見 `_TODAY`），不是程式在 10 天以內那條路徑改了：
    #    以 `6e3f467`（裁示前）的程式在 today=09-28 重算，得到與本格逐字相同的值；在 today=10-02 重算，舊值原樣重現。
    #    示範模式值 17 格一格不變（Python 3.11，與 CI 同版）。
    "full_then_badrange": ("158329ea0fde", "bd106fb0f478"),  # 正式模式舊值 ~~"b5beebfece49"~~（2026-10-16 第 2 點）、~~"916daa605768"~~（2026-10-19 BL-0250 批次 1）、~~"be9e1acde093"~~（2026-10-19 BL-0250 批次 2）、~~"c53fd8e149e9"~~（2026-10-19 BL-0250 批次 3-A）
}


# ~~test_T2c正_十七個情境_示範與正式模式共423個模型_與改動前相同~~ → 客戶 2026-10-16 裁示第 2 點（有意識的更正，不是漏刪）：
# 正式模式每情境由三個模型改為一個（見 `_live_models`），總數 423 → 389（示範模式 372 個一個不少）。
@baseline_python_only
def test_T2c正_十七個情境_示範與正式模式共389個模型_與改動前相同():
    assert set(_BASELINE) == set(fixtures.ALL_SCENARIO_NAMES)
    count = 0
    for name in fixtures.ALL_SCENARIO_NAMES:
        demo, real = _demo_models(name), _live_models(name)
        count += len(demo) + len(real)
        # 2026-10-27 BL-0478：頁名「持倉體檢」→「💼 我的持股」（每個模型頂層 `title` 一格）；還原後比同一組基準值。
        assert _restore_old_page_title(demo, "💼 我的持股", "持倉體檢") == len(demo), name
        assert _restore_old_page_title(real, "💼 我的持股", "持倉體檢") == len(real), name
        assert (_digest(demo), _digest(real)) == _BASELINE[name], name
    assert count == 389, count


def test_T2c反_同一個情境注入設定讀取失敗_模型真的會變():
    args = copy.deepcopy(fixtures.scenario("full"))
    before = logic.build_page_model(**copy.deepcopy(args))
    args["dataset"]["user_setting"] = []
    args["dataset"]["errors"] = {"user_setting": _S}
    assert logic.build_page_model(**args) != before


# ═══════════ 裁示 2：呼叫端契約（總管 2026-10-05 裁定：`logic` 直接 raise） ═══════════


def test_T2d正_帶著設定列又帶著設定讀取失敗_raise_訊息照寫():
    ds = _s1()
    ds["user_setting"] = fixtures.user_settings(
        window=(fixtures.WINDOW_START, fixtures.WINDOW_END), rules=fixtures._RULES_DEFAULT
    )
    expected = f"errors 帶 user_setting 時，user_setting 必須是空列表，收到：{ds['user_setting']!r}"
    with pytest.raises(ValueError) as info:
        logic.build_page_model(copy.deepcopy(ds), demo_hint=False)
    assert str(info.value) == expected
    with pytest.raises(ValueError) as info:
        _build(ds)
    assert str(info.value) == expected


def test_T2d反_沒有讀取失敗_設定列照用():
    summary = _block(_build(_full()), "HLD-4")["summary_text"]
    assert summary.startswith(f"區間 {fixtures.WINDOW_START} 至 {fixtures.WINDOW_END}")


# ═══════════ 裁示 3：持倉表讀取失敗 —— 燈不說，全頁也不說「尚未建立任何持倉」 ═══════════


@pytest.mark.parametrize("make", (_s2, _s3), ids=("持倉讀取失敗", "兩者同時"))
def test_T3正_持倉讀取失敗_全頁不說空_四塊印出原文_HLD8不掛鈕(make):
    model = _build(make())
    assert _hits(model, _EMPTY_PHRASES) == []
    assert _hits(model, _UNSET_PHRASES) == []
    for code in ("HLD-1", "HLD-3", "HLD-5", "HLD-8"):
        assert _FF_H in _block(model, code)["detail_lines"], code
    for code in ("HLD-5", "HLD-8"):
        block = _block(model, code)
        assert (block["_state"], block["summary_text"]) == (logic.STATE_ERROR, _FF_H), code
    assert _block(model, "HLD-8")["buttons"] == []
    assert _block(model, "HLD-0")["_tone"] == "紅"


def test_T3正_持倉讀取失敗_HLD2_正式模式是取數失敗_示範模式照舊資料未備():
    """客戶 2026-10-18 裁示 BL-0373（`DEC-2026-10-18-01`）：持倉表讀不到是取數失敗，不判成資料未備（正式模式）。
    舊名「…HLD2照自己的來源欄畫灰_資料未備」在寫下當時照總管 2026-10-05 裁定；被推翻的是「讀不到可以畫成資料未備」。
    示範模式（`strict_fetch_failure` 預設 False）照舊。"""
    hld2 = _block(_build(_s2()), "HLD-2")
    assert (hld2["_state"], hld2["_tone"], hld2["summary_text"]) == (logic.STATE_ERROR, "紅", _FF_H)
    assert _FF_H in hld2["detail_lines"] and logic.ND_TEXT not in hld2["detail_lines"]
    demo = _block(logic.build_page_model(copy.deepcopy(_s2()), demo_hint=False), "HLD-2")
    assert (demo["_state"], demo["_tone"], demo["summary_text"]) == (logic.STATE_MISSING, "灰", logic.ND_TEXT)


def test_真的沒有持倉又設定讀取失敗_不說未設定_照說沒有持倉():
    ds = _empty()
    ds["user_setting"] = []
    ds["errors"] = {"user_setting": _S}
    model = _build(ds)
    assert _hits(model, _UNSET_PHRASES) == []
    lamp = _block(model, "HLD-0")
    assert lamp["_tone"] == "紅"
    assert f"（另：{logic.TEXT_NO_HOLDING}。{logic.TEXT_SHEETS_READONLY}）" in lamp["lines"]
    for code in ("HLD-1", "HLD-2", "HLD-3"):
        assert _block(model, code)["detail_lines"][:3] == [_FF_S, logic.PRINT_AS_IS_LINE, logic.TEXT_NO_HOLDING], code


def test_T3反_真的沒有持倉_照舊說():
    assert _block(_build(_empty()), "HLD-0")["text"] == logic.TEXT_NO_HOLDING
    ds = _empty()
    ds["errors"] = {"dividend": "ConnectionError: 配息讀取逾時（測試用原文）"}
    model = _build(ds)
    assert f"（另：{logic.TEXT_NO_HOLDING}。{logic.TEXT_SHEETS_READONLY}）" in _block(model, "HLD-0")["lines"]
    assert logic.TEXT_NO_HOLDING in _block(model, "HLD-3")["detail_lines"]
    assert _block(model, "HLD-2")["summary_text"] == logic.TEXT_NO_HOLDING
    assert _block(model, "HLD-5")["summary_text"] == logic.TEXT_NO_HOLDING
    assert _block(model, "HLD-8")["summary_text"] == f"{logic.ND_TEXT}：{logic.TEXT_NO_HOLDING}"


_PENDINGS = (
    frozenset(),
    frozenset({"dividend"}),
    frozenset({"fund_profile"}),
    frozenset({"nav", "dividend", "fund_profile"}),
)


@pytest.mark.parametrize("pending", _PENDINGS)
@pytest.mark.parametrize("rules", (True, False), ids=("有門檻", "沒有門檻"))
@pytest.mark.parametrize("window", (True, False), ids=("有區間", "沒有區間"))
def test_T3組合_持倉讀取失敗乘pending乘門檻乘區間_帶不帶direct清單都不說空(pending, rules, window):
    """接手 `test_hld_live_logic.py` 組合測試拿掉的 `holding` 那 16 組。"""
    ds = fixtures._dataset(
        holding=[],
        window=(fixtures.WINDOW_START, fixtures.WINDOW_END) if window else None,
        rules=fixtures._RULES_DEFAULT if rules else None,
        errors={"holding": _H},
    )
    if pending:
        ds["pending_tables"] = pending
    base = _build(copy.deepcopy(ds))
    rows = (3, 5, 9)
    with_direct = _build(
        ds,
        direct=[{"source": _POLICY_TAB, "tab": _DIRECT_ID, "row": row} for row in rows],
        policy_tab_source=_POLICY_TAB,
        direct_sources=_SOURCES,
    )
    for model in (base, with_direct):
        assert _hits(model, _EMPTY_PHRASES) == []
        assert _block(model, "HLD-5")["summary_text"] == _FF_H
    for b, g in zip(logic.all_blocks(base), logic.all_blocks(with_direct)):
        assert (g["_state"], g["_tone"]) == (b["_state"], b["_tone"]), g["code"]
    notes = _block(with_direct, "HLD-5")["tail_notes"]
    assert [note["text"] for note in notes] == [live.DIRECT_EXCLUDED_TEXT.format(n=len(rows))] + [
        live.DIRECT_LOCATION_TEXT.format(tab=_DIRECT_ID, row=row) for row in rows
    ]


# ═══════════ 裁示 4：修法沿用既有字句 ═══════════


@functools.lru_cache(maxsize=None)
def _known_strings():
    """改動前就出現過的字句：十七個情境、423 個模型的全部字串（這些模型不變由 T2c 守著）。"""
    known = set()
    for name in fixtures.ALL_SCENARIO_NAMES:
        for model in _demo_models(name) + _live_models(name):
            known.update(s for s in _strings(model) if isinstance(s, str))
    return frozenset(known)


# 總管 2026-10-16 判定（R3 回修，必修）：設定讀取失敗時 HLD-4「存檔」停用的原因句是**有意新增**的一句（只在讀取失敗時出現），
# 列進既有字句；其餘仍須是既有字句（有意識的更正，不是漏刪）。
_R3_NEW = {live.SAVE_BLOCKED_READ_FAILED_REASON}


def test_T4正_三種讀取失敗下的字句都是既有字句_只多了原文本身():
    known = _known_strings() | {_S, _H, _FF_S, _FF_H} | _R3_NEW
    new = set()
    for make in (_s1, _s2, _s3):
        new.update(s for s in _strings(_build(make())) if isinstance(s, str))
    assert sorted(new - known) == []


def test_T4反_掃描抓得到一句新字句():
    model = _build(_s1())
    fresh = "新字句-" + uuid.uuid4().hex
    _block(model, "HLD-4")["detail_lines"].append(fresh)
    known = _known_strings() | {_S, _H, _FF_S, _FF_H} | _R3_NEW
    assert sorted(set(_strings(model)) - known) == [fresh]


# ═══════════ ~~「未知」只在值取自存過的設定時成立；~~套用之後仍是紅（總管 2026-10-05 裁定） ═══════════
# 📌 劃線那半句是 2026-10-05 的更正（有意識的更正，不是漏刪；決策者：總管；稽核乙 M-1）：設定讀取失敗時，
#    空白套用仍算未知，見「設定讀取失敗時，空白套用仍算未知」那一節。下面兩條一條兩半都有值、一條沒按過「套用」，不受影響。


def test_套用正_設定讀取失敗後按套用_主值照套用的值算_三張卡仍是紅的():
    model = _build_logic(_s1(), **_APPLIED)
    states = {mv["_state"] for g in _block(model, "HLD-2")["fund_groups"] for mv in g["main_values"]}
    assert states == {logic.STATE_OK}
    for code in ("HLD-1", "HLD-2", "HLD-3"):
        block = _block(model, code)
        assert block["_state"] == logic.STATE_ERROR, code
        assert _FF_S in block["detail_lines"], code
    assert _block(model, "HLD-1")["_rows"], "套用的門檻應算出偏離列"
    hld4 = _block(model, "HLD-4")
    assert _FF_S in hld4["detail_lines"]
    assert hld4["summary_text"] == f"區間 {fixtures.WINDOW_START} 至 {fixtures.WINDOW_END} · 門檻 1 列"


def test_套用反_沒按套用_HLD8兩欄全是取數失敗():
    hld8 = _block(_build(_s1()), "HLD-8")
    assert {row[key]["text"] for row in hld8["_rows"] for key in ("drawdown", "principal")} == {logic.ERR_TEXT}


# ═══════════ HLD-5（總管 2026-10-05 裁定：說明區同一個位置換成原文；折線區印原文） ═══════════


def test_HLD5正_設定讀取失敗_說明區最前面是原文_折線區印原文():
    hld5 = _block(_build(_s1()), "HLD-5")
    assert hld5["detail_lines"][:2] == [_FF_S, logic.PRINT_AS_IS_LINE]
    assert logic.NA_NO_WINDOW not in hld5["detail_lines"]
    assert hld5["_items"], "一檔也沒有 —— 這一條會變成空掃"
    assert {item["nav_plot_text"] for item in hld5["_items"]} == {_FF_S}


def test_HLD5反_真的沒設定_說明區最前面照舊_折線區照舊是來源缺():
    hld5 = _block(_build(_unset()), "HLD-5")
    assert hld5["detail_lines"][0] == logic.NA_NO_WINDOW
    assert {item["nav_plot_text"] for item in hld5["_items"]} == {logic.empty_source_text(["nav"])}


# ═══════════ 有持倉、持倉表部分讀取失敗、設定也讀取失敗（正式資料會出現的組合） ═══════════


def test_有持倉又有兩種讀取失敗_HLD1兩句原文都印_各一次():
    """部分分頁讀不到時持倉照交、`errors["holding"]` 帶原文（`live.assemble_live_load`）。"""
    ds = _full()
    ds["user_setting"] = []
    ds["errors"] = {"holding": _H, "user_setting": _S}
    hld1 = _block(_build(ds), "HLD-1")
    assert hld1["_state"] == logic.STATE_ERROR
    assert hld1["detail_lines"] == [_FF_S, logic.PRINT_AS_IS_LINE, _FF_H, logic.PRINT_AS_IS_LINE]


# ═══════════ 設定讀取失敗時，空白套用仍算未知（總管 2026-10-05 裁定；稽核乙 M-1） ═══════════
# 設定讀不到時 HLD-4 的欄位帶不出存過的值，本來就是空的；按「套用」交出的空白不表示使用者沒有設定。
# 套用值一律經 `logic.applied_from_inputs` 產生（`page.py` 的「套用」回呼呼叫的就是它），
# 只用頁面產生得出來的形狀：區間兩格同空或同有值，門檻是列表（一列也沒有時是空列表）。

_BLANK_APPLY = logic.applied_from_inputs("", "", [("", "", "")])
_WINDOW_ONLY_APPLY = logic.applied_from_inputs(fixtures.WINDOW_START, fixtures.WINDOW_END, [("", "", "")])
_RULES_ONLY_APPLY = logic.applied_from_inputs("", "", [("最大回撤", "低於", "-10")])


def _apply(applied):
    return {"applied_window": applied["window"], "applied_rules": applied["rules"]}


def _assert_blank_apply_reads_as_unknown(model, failed):
    """(a) 的斷言：全頁沒有「未設定」字句；HLD-1、2、3、4、8 的說明區有原文；HLD-4 的摘要是原文。"""
    assert _hits(model, _UNSET_PHRASES) == []
    for code in ("HLD-1", "HLD-2", "HLD-3", "HLD-4", "HLD-8"):
        assert failed in _block(model, code)["detail_lines"], code
    assert _block(model, "HLD-4")["summary_text"] == failed


def test_空白套用a_設定讀取失敗_區間門檻都空白套用_全頁沒有未設定字句_五塊印出原文():
    assert _BLANK_APPLY == {"window": (None, None), "rules": []}, "頁面的空白套用不是這個形狀 —— 這一條會測錯東西"
    model = _build_logic(_s1(), **_apply(_BLANK_APPLY))
    _assert_blank_apply_reads_as_unknown(model, _FF_S)
    # 空白套用與沒按過「套用」畫出同一頁（兩者都是讀不到）；兩種讀取失敗同時發生時也一樣。
    assert model == _build_logic(_s1())
    assert _build_logic(_s3(), **_apply(_BLANK_APPLY)) == _build_logic(_s3())


def test_空白套用b_設定讀取失敗_只填區間_核心卡照區間出數_門檻那一半印原文():
    assert _WINDOW_ONLY_APPLY["rules"] == [] and all(_WINDOW_ONLY_APPLY["window"])
    model = _build_logic(_s1(), **_apply(_WINDOW_ONLY_APPLY))
    assert _hits(model, _UNSET_PHRASES) == []
    hld1 = _block(model, "HLD-1")
    assert (hld1["_state"], hld1["summary_text"]) == (logic.STATE_ERROR, _FF_S)
    assert hld1["detail_lines"] == [_FF_S, logic.PRINT_AS_IS_LINE]
    # 核心卡照區間出數：主值與「設定讀得到、同一組套用」時相同，而且都出數。
    same_apply = _build_logic(_full(), **_apply(_WINDOW_ONLY_APPLY))
    for code in ("HLD-2", "HLD-3"):
        nodes = [mv for g in _block(model, code)["fund_groups"] for mv in g["main_values"]]
        expected = [mv for g in _block(same_apply, code)["fund_groups"] for mv in g["main_values"]]
        assert [mv["text"] for mv in nodes] == [mv["text"] for mv in expected], code
        assert {mv["_state"] for mv in nodes} == {logic.STATE_OK}, code
    # 摘要只看區間時（稽核甲的突變 K15b），這裡會寫成「區間 … · 門檻 0 列」。
    assert _block(model, "HLD-4")["summary_text"] == _FF_S


def test_空白套用c_設定讀取失敗_只填門檻_核心卡印原文_不說尚未設定區間():
    assert _RULES_ONLY_APPLY["window"] == (None, None) and _RULES_ONLY_APPLY["rules"]
    model = _build_logic(_s1(), **_apply(_RULES_ONLY_APPLY))
    assert _hits(model, _UNSET_PHRASES) == []
    for code in ("HLD-2", "HLD-3"):
        block = _block(model, code)
        assert _FF_S in block["detail_lines"], code
        nodes = [mv for g in block["fund_groups"] for mv in g["main_values"]]
        assert {(mv["text"], mv["reason_text"]) for mv in nodes} == {(logic.ERR_TEXT, _S)}, code
    # 門檻照用；區間讀不到，沒有一檔評估得了 —— 不說「無偏離項」。
    hld1 = _block(model, "HLD-1")
    assert hld1["_state"] == logic.STATE_ERROR
    assert hld1["summary_text"] != logic.TEXT_NO_DEVIATION
    assert "目前這一組門檻下，沒有任何一檔超出。" not in hld1["detail_lines"]
    assert _block(model, "HLD-4")["summary_text"] == _FF_S


# (d) 的期望值在本條修正之前的程式（`6aa3c57`）上產生，不從被測程式現撈；換 `PYTHONHASHSEED` 重算不變。
_NO_SETTINGS_FAILURE_BASELINE = {
    # ⚠️ 2026-10-16（客戶裁示第 2 點）：12 格全部換新值（有意識的更正，不是漏刪；各格行尾劃線保留舊值）。
    #    原因不是程式改了，是本條改走 `_build_logic`（直接打 `logic.build_page_model(demo_hint=False)`）——
    #    正式模式不再收套用的值，原本經 `live.build_live_model` 帶套用值的呼叫已不可達。
    #    證明（量測日 2026-10-16，Python 3.11）：以 `8bd6c6b`（`git archive` 舊程式）走同一條 `logic` 呼叫，12 格逐格得到與新值相同的摘要。
    # ⚠️ 2026-10-16（客戶裁示第 7 點：黃色「不適用」改中性灰）：「真的沒設定」「設定照讀」兩組共 6 格換新值（有意識的更正，不是漏刪），
    #    舊值見 `bde5568`；證明同上一張表那一次結構比對（差異只有 `業務例外` 節點的黃改灰）。其餘 6 格一格未動。
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：舊值 ~~4abd24a85466~~（有意識的更正，不是漏刪）。
    #    原因同 T2c 表：固定的 today 由 10-02 改 09-28；`6e3f467` 在 09-28 重算得本值、在 10-02 重算得舊值（3.11）。
    ("真的沒設定", "空白套用"): "1dc3e7d7f045",  # 舊值 ~~"128887e7f0ca"~~（2026-10-16 第 2 點：改打 logic）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：舊值 ~~e0491f48a746~~（有意識的更正，不是漏刪）。
    #    原因同 T2c 表：固定的 today 由 10-02 改 09-28；`6e3f467` 在 09-28 重算得本值、在 10-02 重算得舊值（3.11）。
    ("真的沒設定", "只填區間"): "a9e70b99bb53",  # 舊值 ~~"1d28a5e3502c"~~（2026-10-16 第 2 點：改打 logic）
    # ⚠️ 2026-10-08（客戶裁示：結論燈兩句）：只填門檻、區間未設 ⇒ 各檔門檻指標「⬜ 不適用：尚未設定區間」，
    #    HLD-1 零列改進 `業務例外`（主值 `⬜ 不適用`）、燈改印它。舊值 ~~e7e24687badb~~（有意識的更正，不是漏刪）；
    #    以 `1384e1b` 的 logic 重算舊值原樣重現，本表 12 格只有這兩格不同（3.11）。
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：舊值 ~~2194cd857604~~（有意識的更正，不是漏刪）。
    #    原因同 T2c 表：固定的 today 由 10-02 改 09-28；`6e3f467` 在 09-28 重算得本值、在 10-02 重算得舊值（3.11）。
    ("真的沒設定", "只填門檻"): "1f41983b59b2",  # 舊值 ~~"2c8a85fa53b8"~~（2026-10-16 第 2 點：改打 logic）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：舊值 ~~4abd24a85466~~（有意識的更正，不是漏刪）。
    #    原因同 T2c 表：固定的 today 由 10-02 改 09-28；`6e3f467` 在 09-28 重算得本值、在 10-02 重算得舊值（3.11）。
    ("設定照讀", "空白套用"): "1dc3e7d7f045",  # 舊值 ~~"128887e7f0ca"~~（2026-10-16 第 2 點：改打 logic）
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：舊值 ~~e0491f48a746~~（有意識的更正，不是漏刪）。
    #    原因同 T2c 表：固定的 today 由 10-02 改 09-28；`6e3f467` 在 09-28 重算得本值、在 10-02 重算得舊值（3.11）。
    ("設定照讀", "只填區間"): "a9e70b99bb53",  # 舊值 ~~"1d28a5e3502c"~~（2026-10-16 第 2 點：改打 logic）
    # ⚠️ 2026-10-08（客戶裁示：結論燈兩句）：只填門檻、區間未設 ⇒ 各檔門檻指標「⬜ 不適用：尚未設定區間」，
    #    HLD-1 零列改進 `業務例外`（主值 `⬜ 不適用`）、燈改印它。舊值 ~~e7e24687badb~~（有意識的更正，不是漏刪）；
    #    以 `1384e1b` 的 logic 重算舊值原樣重現，本表 12 格只有這兩格不同（3.11）。
    # ⚠️ 2026-10-13（客戶裁示：淨值日距今 > 10 天 → 資料未備）：舊值 ~~2194cd857604~~（有意識的更正，不是漏刪）。
    #    原因同 T2c 表：固定的 today 由 10-02 改 09-28；`6e3f467` 在 09-28 重算得本值、在 10-02 重算得舊值（3.11）。
    ("設定照讀", "只填門檻"): "1f41983b59b2",  # 舊值 ~~"2c8a85fa53b8"~~（2026-10-16 第 2 點：改打 logic）
    ("真的沒有持倉", "空白套用"): "c8d2ff65c3bd",  # 舊值 ~~"047e6bb321bf"~~（2026-10-16 第 2 點：改打 logic）
    ("真的沒有持倉", "只填區間"): "80d7d03d8dee",  # 舊值 ~~"bf8542264b76"~~（2026-10-16 第 2 點：改打 logic）
    ("真的沒有持倉", "只填門檻"): "f44072cf3e23",  # 舊值 ~~"c99430bc7652"~~（2026-10-16 第 2 點：改打 logic）
    ("只有持倉讀取失敗", "空白套用"): "0423ade83ebd",  # 舊值 ~~"0211dc640591"~~（2026-10-16 第 2 點：改打 logic）
    ("只有持倉讀取失敗", "只填區間"): "b82968a69604",  # 舊值 ~~"7510a3ded358"~~（2026-10-16 第 2 點：改打 logic）
    ("只有持倉讀取失敗", "只填門檻"): "cde4d4fd0e93",  # 舊值 ~~"b4adfbfda7ad"~~（2026-10-16 第 2 點：改打 logic）
}


@baseline_python_only
def test_空白套用d反_設定讀得到_清空再套用照舊說未設定_本條修正不改這些頁面():
    makes = {"真的沒設定": _unset, "設定照讀": _full, "真的沒有持倉": _empty, "只有持倉讀取失敗": _s2}
    applies = {"空白套用": _BLANK_APPLY, "只填區間": _WINDOW_ONLY_APPLY, "只填門檻": _RULES_ONLY_APPLY}
    assert set(_NO_SETTINGS_FAILURE_BASELINE) == {(m, a) for m in makes for a in applies}
    for (make, applied), expected in _NO_SETTINGS_FAILURE_BASELINE.items():
        model = _build_logic(makes[make](), **_apply(applies[applied]))
        # 2026-10-27 BL-0478：頁名「持倉體檢」→「💼 我的持股」（頂層 `title` 一格）；還原後比同一個基準值。
        assert _restore_old_page_title(model, "💼 我的持股", "持倉體檢") == 1, (make, applied)
        assert _digest(model) == expected, (make, applied)
    # 正控：清空再套用時「未設定」字句真的在畫面上，上面的比對不是空比。
    for make in (_unset, _full):
        model = _build_logic(make(), **_apply(_BLANK_APPLY))
        assert _block(model, "HLD-4")["summary_text"] == "尚未設定區間；門檻一列也沒有；存檔停用"
        assert _hits(model, ("尚未設定區間",)) and _hits(model, ("尚未設定門檻",))


# (e) 經 `live.assemble_live_load` 組出的設定讀取失敗形狀。L2 的常數照本檔體例用 AST 讀。
_EMPTY_WITHOUT_REASON = _module_constant("services/v2_tables/market_indicator.py", "EMPTY_WITHOUT_REASON")
_NAV_UNAVAILABLE = tuple(
    _module_constant("services/v2_tables/nav_dividend.py", name)
    for name in (
        "WITHHELD_CCY_MISSING", "WITHHELD_CCY_CONFLICT", "WITHHELD_FETCHED_AT_MISSING", "WITHHELD_FETCHED_AT_FUTURE",
    )
)


def _l2_settings(*, start=fixtures.WINDOW_START, broken=(), rows_override=None):
    """L2 `load_user_settings(...)` 的形狀，只放 `assemble_live_load` 讀的四個鍵（同 `test_hld_live_assemble.py::_settings`；R-7 加 `tab_missing`、`bad_rows`）。"""
    def row(key, value, kind):
        return {"setting_key": key, "setting_value": value, "value_kind": kind, "updated_at": "2026-10-01T09:00:00+08:00"}

    rows = {
        "hld_window_start": row("hld_window_start", start, "date"),
        "hld_window_end": row("hld_window_end", fixtures.WINDOW_END, "date"),
        "hld_deviation_rules": row(
            "hld_deviation_rules", json.dumps(fixtures._RULES_DEFAULT, ensure_ascii=False), "rules"
        ),
    }
    return {"rows": rows if rows_override is None else rows_override, "broken_keys": sorted(broken),
            "tab_missing": False, "bad_rows": []}


def _assembled(**settings_kw):
    """`live.assemble_live_load` 的回傳值：持倉、代碼對照、淨值表照 `full` 情境讀成功，設定照 `settings_kw`。
    形狀照 `test_hld_live_assemble.py` 的 `_l2_holding_tables`、`_key_results`、`_nav_table`（本檔不 import 它）。"""
    ds = _full()
    holding = ds["holding"]
    codes = sorted({h["fund_code"] for h in holding})
    nav = ds["nav"]
    return live.assemble_live_load(
        holding_tables={
            "holding": holding,
            "policy": [p for p in ds["policy"] if p["policy_id"] != _DIRECT_ID],
            "direct": [],
            "skipped_tabs": [],
        },
        holding_error=None,
        key_results=[
            {
                "input": h["fund_code"], "ok": True, "full_key": "FK-" + h["fund_code"], "portal": "",
                "parsed_code": h["fund_code"], "mapping_hit": True, "error": None,
            }
            for h in holding
        ],
        nav_table={
            "rows": nav,
            "errors": {},
            "withheld": {},
            "skipped": {},
            "fetched": {code: sum(1 for r in nav if r["fund_code"] == code) for code in codes},
            "skipped_rows": {code: 0 for code in codes},
            "provenance": _prov(ds),
        },
        direct_policy_id=_DIRECT_ID,
        policy_tab_source=_POLICY_TAB,
        direct_sources=_SOURCES,
        empty_without_reason=_EMPTY_WITHOUT_REASON,
        nav_unavailable_withheld=_NAV_UNAVAILABLE,
        dividend_gate_open=False,
        mask=lambda text: text,
        dividend_table=None,   # 2026-10-13 新增參數；None ＝ 與先前逐鍵相同
        **settings_kw,
    )


# `assemble_live_load` 寫進 `errors["user_setting"]` 的路：呼叫端交來設定讀取失敗；或設定照交、解析不了
# （L1 標為壞鍵、值的形狀不對、`rows` 不是 dict）。
_SETTINGS_FAILURES = {
    "設定表讀取失敗": dict(settings=None, settings_error="ConnectionError: 設定表讀取逾時（測試用原文）"),
    "L1標為壞鍵": dict(settings=_l2_settings(broken=("hld_window_start",)), settings_error=None),
    "值的形狀不對": dict(settings=_l2_settings(start="2026/06/01"), settings_error=None),
    "rows不是dict": dict(settings=_l2_settings(rows_override=[]), settings_error=None),
}


@pytest.mark.parametrize("shape", sorted(_SETTINGS_FAILURES))
def test_空白套用e_經assemble組出的設定讀取失敗形狀_空白套用照樣不說未設定(shape):
    loaded = _assembled(**copy.deepcopy(_SETTINGS_FAILURES[shape]))
    dataset = loaded["dataset"]
    message = dataset["errors"].get("user_setting")
    assert isinstance(message, str) and message, "組裝沒有交出設定讀取失敗 —— 這一組會變成空掃"
    assert dataset["user_setting"] == []
    # 客戶 2026-10-16 裁示第 2 點（有意識的更正，不是漏刪）：~~`**_apply(_BLANK_APPLY)`~~ —— 正式模式不再收套用的值，
    # 正式模式的路徑一律是「沒按過套用」，與空白套用同屬「讀不到」，斷言一字未改。
    model = live.build_live_model(
        dataset, open_fund=None, fields=None, today=_TODAY, **loaded["live_args"]
    )
    _assert_blank_apply_reads_as_unknown(model, logic.fetch_failed_text(message))


# ═══════════ 設定讀取失敗時，套用過有值的區間後再清空欄位（總管裁定改法 (A)；M-2） ═══════════
# 套用過有值的區間之後 `window_unknown` 是 False；這時把區間兩格清空、還沒再按「套用」，
# 設定照樣讀不到，欄位空白不代表沒有設定 —— HLD-4 說明區不得印「尚未設定區間」。
# 走整頁模型的路（`live.build_live_model` → `logic.build_page_model` → `_build_hld4`），欄位的當下值經 `fields` 帶進去。

_CLEARED_WINDOW_FIELDS = {"window_start": "", "window_end": ""}


def test_M2正_設定讀取失敗_套用過有值的區間後清空欄位_HLD4不印尚未設定區間_印原文():
    assert all(_WINDOW_ONLY_APPLY["window"]), "套用的區間沒有值 —— window_unknown 不會是 False，這一條會測錯東西"
    model = _build_logic(_s1(), fields=_CLEARED_WINDOW_FIELDS, **_apply(_WINDOW_ONLY_APPLY))
    hld4 = _block(model, "HLD-4")
    assert [f["_value"] for f in hld4["inputs"]] == ["", ""], "欄位沒有清空 —— 這一條會變成空掃"
    assert logic.NA_NO_WINDOW not in hld4["detail_lines"]
    assert _FF_S in hld4["detail_lines"]


def test_M2反_設定讀得到_套用過有值的區間後清空欄位_HLD4照舊印尚未設定區間():
    model = _build_logic(_full(), fields=_CLEARED_WINDOW_FIELDS, **_apply(_WINDOW_ONLY_APPLY))
    hld4 = _block(model, "HLD-4")
    assert [f["_value"] for f in hld4["inputs"]] == ["", ""]
    assert logic.NA_NO_WINDOW in hld4["detail_lines"]
    assert [s for s in _strings(hld4) if "⛔" in s] == []


# ═══════════ 第②塊「結論燈兩句」：設定讀取失敗後套用（客戶 2026-10-08 裁示） ═══════════
# 設定讀不到、使用者套用了區間與門檻、這組門檻下零偏離 ⇒ HLD-1 已是系統錯誤，不得印「無偏離項」或
# 「沒有任何一檔超出」；主值比照 #898 M2 那一支：摘要印原文、主值 `⛔ 取數失敗`。燈照舊紅。
# （部分分頁讀取失敗那一種見 `test_hld_live_assemble.py::test_結論燈兩句_有持倉零偏離又有略過分頁時_…`。）

_NO_EXCEED_APPLY = logic.applied_from_inputs(fixtures.WINDOW_START, fixtures.WINDOW_END, [("最大回撤", "低於", "-99")])
_UNKNOWN_INDICATOR_APPLY = logic.applied_from_inputs(
    fixtures.WINDOW_START, fixtures.WINDOW_END, [("夏普值", "低於", "-99")]
)


def test_結論燈兩句_設定讀取失敗後套用_零偏離_HLD1不說無偏離項_主值取數失敗_燈照舊紅():
    # 正控：設定讀得到、同一組套用時，零偏離而兩句都是真話。
    ok_model = _build_logic(_full(), **_apply(_NO_EXCEED_APPLY))
    ok1 = _block(ok_model, "HLD-1")
    assert (ok1["_state"], ok1["_rows"], ok1["summary_text"]) == (logic.STATE_OK, [], logic.TEXT_NO_DEVIATION)
    assert "目前這一組門檻下，沒有任何一檔超出。" in ok1["detail_lines"]
    model = _build_logic(_s1(), **_apply(_NO_EXCEED_APPLY))
    hld1 = _block(model, "HLD-1")
    assert (hld1["_state"], hld1["_rows"], hld1["summary_text"]) == (logic.STATE_ERROR, [], _FF_S)
    assert hld1["_placeholder"]["text"] == logic.ERR_TEXT
    assert hld1["detail_lines"] == ["依 fund_code 字面值排列，不排序成優先順序。", _FF_S, logic.PRINT_AS_IS_LINE]
    assert _hits(hld1, (logic.TEXT_NO_DEVIATION, "沒有任何一檔超出")) == []
    hld0 = _block(model, "HLD-0")
    assert hld0["_tone"] == "紅"
    assert _hits(hld0, (logic.TEXT_NO_DEVIATION, "沒有任何一檔超出")) == []


def test_結論燈兩句_設定讀取失敗後套用_指標名不在清單內_HLD1主值取數失敗不是不適用():
    # 正控：設定讀得到時，同一組套用是 `業務例外`、主值 `⬜ 不適用`。
    assert _block(_build_logic(_full(), **_apply(_UNKNOWN_INDICATOR_APPLY)), "HLD-1")["summary_text"] == logic.NA_TEXT
    hld1 = _block(_build_logic(_s1(), **_apply(_UNKNOWN_INDICATOR_APPLY)), "HLD-1")
    assert (hld1["_state"], hld1["summary_text"]) == (logic.STATE_ERROR, _FF_S)
    assert hld1["_placeholder"]["text"] == logic.ERR_TEXT

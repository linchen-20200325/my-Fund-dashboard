# -*- coding: utf-8 -*-
"""TDCC 11641 Cloud session 讀出 → 找基金 exp_nav adapter 既有 loader dict 契約 的**最小純投影**（B｜M2 離線候選；#7330555418）。

⛔ 本檔**純函式**：不取數、不連網、不落盤、不讀環境變數／Secrets、不 import 任何 UI 層／streamlit／pandas；**沒有任何 caller、沒有可信 producer**。
⛔ **公開入口不收「任意 dict」**：唯一公開函式 `project_session_read(state, fund_code, *, trusted_source=None)` 自己呼叫 `cloud_session.read_session`
   （核證只來自呼叫端傳入的獨立 `AttestationProducer`；沒有＝固定扣值），再投影其回傳；**不把任何手造 dict 當權利**。回傳 dict 另經 `session_contract._validate_entry` 重驗。
✅ 沿用既有欄位與形狀，**不新增 schema／來源／引擎／信任介面**；輸出形狀＝exp_nav adapter 的 `adapt_exp_nav` 吃的 `{"nav","judgement","ai_usable"}`。
語意（fail-closed，缺／未知／撤回／竄改／偽造一律扣值，不給 NAV／幣別／日期）：
- `source_label`＝已核准固定顯名的資料集名稱；`nav_date`／`nav_value`／`cache_updated_at`（寫入時間）取自**重驗通過**的 entry。
- `retrieved_at_utc` 是**本方取得時間**，不是供應者原始擷取時間 → `supplier_fetched_at` 與 `ccy_declared_at` **一律 None**（缺獨立語義證明；不借 cache 時間補）。
- 幣別：只用同一列來源自報的 `payload.currency` 當 `ccy_declared`（不拿持倉標籤、不推斷）。`CCY_SAME_ROW_IS_NAV_CCY`（預設 **False**＝尚未裁示）：
  False → 顯示 `withheld_not_admitted`＋`ccy_source_unclear`（不給 `ccy`、不給 NAV）；True（僅供測試展示形狀）→ `verified` 並以同列自報幣別為 `ccy`。
- 新鮮度（SF-D-PROJ-1）：視圖沒有新鮮度欄、原因碼表沒有 stale 類碼 → 只有 FRESH 才可能 verified；AGING／STALE／新鮮度殘缺不顯示 NAV。
- 投影內聯在公開函式內，沒有任何可 import 的「吃 dict 的私有函式」（SF-D-PROJ-2）。
- 判定列恆 `undetermined`（本檔不算任何公式）；`ai_usable` 恆 False；`content_tier` 恆 `T0`（真實材料待裁）。
全函式不使用 `assert`。
"""
from __future__ import annotations

import copy
from typing import Any

import tdcc_11641_cloud_session as _cs
import tdcc_11641_session_contract as _sc

CCY_SAME_ROW_IS_NAV_CCY = False   # 尚未裁示：同列自報幣別可否當 NAV 幣別（NavSummaryView 的 VERIFIED 需要 ccy）。只有客戶／總管裁示後才可改這一處。

_UNDETERMINED = {"kind": "undetermined", "reason_code": "required_input_missing"}
_FIXED_DECISIONS = {"display": True, "derive": False, "ai": False}
_MISSING = "missing"
_WITHHELD = "withheld_not_admitted"
_VERIFIED = "verified"


def _judgement() -> dict[str, Any]:
    return {"three_three_three": dict(_UNDETERMINED), "eating_principal": dict(_UNDETERMINED), "dividend_status": "missing"}


def _wrap(nav: dict[str, Any]) -> dict[str, Any]:
    return {"nav": nav, "judgement": _judgement(), "ai_usable": False}


def _withheld(reason: str, **extra: Any) -> dict[str, Any]:
    return _wrap({"display": _WITHHELD, "reason_codes": [reason], "content_tier": "T0", **extra})


def project_session_read(state: Any, fund_code: Any, *, trusted_source: Any = None) -> dict[str, Any]:
    """讀本 session 的單檔 NAV 並投影成 exp_nav loader dict。`trusted_source`＝呼叫端傳入的獨立 `AttestationProducer`；沒有＝固定扣值。

    投影**內聯在本函式內**（沒有任何可被 import 的「吃 dict 的私有函式」；SF-D-PROJ-2）：輸入一律來自本函式自己呼叫的 `read_session`。
    新鮮度（SF-D-PROJ-1）：`NavSummaryView` 沒有新鮮度欄、`NAV_REASONS` 沒有 stale 類原因碼，故**非 FRESH（AGING／STALE）或新鮮度殘缺一律不顯示 NAV**
    （verified 路徑上改為 `missing`；不改任何時效門檻；缺口見 PR／回存，不另造原因碼）。
    """
    try:
        out = _cs.read_session(state, fund_code, trusted_source=trusted_source)
    except Exception:  # noqa: BLE001 —— 例如 state／fund_code 型別不符（CloudRefused 等）：不洩內容
        return _withheld("source_untraceable")
    if not isinstance(out, dict):
        return _withheld("source_untraceable")
    status = out.get("status")
    if status == "MISSING":
        return _wrap({"display": _MISSING, "content_tier": "T0"})
    if status == "WITHHELD":
        return _withheld("rights_unverified")
    if status != "OK":                                  # INVALID／未知值／缺鍵
        return _withheld("source_untraceable")
    try:
        latest = copy.deepcopy(out.get("latest"))
        _sc._validate_entry(latest)                     # 結構、摘要、顯名、權利快照一律重驗
        if latest["rights_snapshot"]["decisions"] != _FIXED_DECISIONS:
            return _withheld("rights_unverified")        # R3／R4 不得被投影成可用
        payload = latest["payload"]
        label = str(payload["attribution"]["dataset"])
        declared = str(payload["currency"])
        base = {"source_label": label[:120], "ccy_declared": declared, "cache_updated_at": latest["cached_at_utc"],
                "supplier_fetched_at": None, "ccy_declared_at": None, "time_sources_differ": False, "content_tier": "T0"}
        if not CCY_SAME_ROW_IS_NAV_CCY:
            return _withheld("ccy_source_unclear", **{k: base[k] for k in ("source_label", "ccy_declared", "cache_updated_at",
                                                                         "supplier_fetched_at", "ccy_declared_at")})
        fresh = out.get("freshness")                     # 只信 read_session 的新鮮度，並與 entry 的觀測日交叉核對
        if not (isinstance(fresh, dict) and type(fresh.get("band")) is str and fresh.get("as_of_date") == payload["nav_date"]):
            return _withheld("source_untraceable")       # 新鮮度殘缺／與觀測日不符＝無法追溯
        if fresh["band"] != "FRESH":
            return _wrap({"display": _MISSING, "content_tier": "T0"})   # AGING／STALE：無新鮮度欄可標 → 不顯示 NAV
        return _wrap({"display": _VERIFIED, "nav_value": str(payload["nav"]), "ccy": declared, "nav_date": str(payload["nav_date"]), **base})
    except Exception:  # noqa: BLE001 —— 任何缺鍵／型別／驗證失敗＝不可追溯（fail-closed），不洩內容
        return _withheld("source_untraceable")

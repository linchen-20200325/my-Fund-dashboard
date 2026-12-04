# -*- coding: utf-8 -*-
"""TDCC 11641 Cloud「單一 session 記憶體暫存」候選（B｜M2；r127；離線；零網路；零持久；預設不接任何 UI／driver）。

⛔ **不是持久層**：狀態只存在呼叫端傳入的 `SessionState` 物件（呼叫端自己放在自己的 session 內）；本模組**沒有任何模組全域的資料容器**，不用 st.cache_*、
   不寫檔、不寫外部 DB／Sheets／GitHub、不連網、不碰環境變數或 Secrets。重啟／新 session／空狀態＝`MISSING`（誠實缺值）。
⛔ **不跨日、不跨 session 重用**：狀態綁定建立當日（Asia/Taipei，以內部可信牆鐘）；日期一換，下一次任何存取都先清空整個狀態（NAV 與權利結論都不保留）。
   本模組無法分辨不同 session 的呼叫者——呼叫端**不得**把同一個 `SessionState` 交給多個 session，**也不得**用 st.cache_data 等機制快取本模組的輸出。
⛔ **時鐘只信內部牆鐘**：沒有任何 `now` 參數（r126 CLK 的結構性解法）；寫入時間＝牆鐘；每次讀取都用牆鐘重新驗核證時效。
⛔ **權利核證只來自呼叫端明確傳入的「獨立可信來源」**（`AttestationProducer` 實例）；**沒有傳入＝固定 `WITHHELD no_trusted_attestation_source`**。本模組不產生、不推導、
   不從快取內容／Secrets／URL／摘要自證權利；**不存在 install_attestation_producer（全域生產者）**；目前**不存在**任何正式可信來源，故正式路徑固定扣值。
✅ 沿用已驗鏈的純函式（現住 `tdcc_11641_session_contract`，單一權威；**不依賴 `local_cache`**）與同一信任錨：只收來源層封印放行的原 `Result`（`sealed_cache_record`）；項目結構、權利快照、顯名、日期一致性、身分綁定、新鮮度與核證比對一律重用 `tdcc_11641_local_cache`
   的驗證函式；輸出形狀與 `read_cache` 相同（latest／history／freshness／history_withheld）。**R3／R4 恆為 False**（輸出一律 derive=False、ai=False）。
✅ 同日同觀測日不同值＝衝突：拒寫並在**本 session 記憶體**留下不含任何值的標記，之後讀取扣值、不默選任一方。
全函式不使用 `assert`。`LIVE_ENABLED`（在 `tdcc_11641_min_fetch.py`）本檔不碰。
"""
from __future__ import annotations

import copy
import datetime as _dt
from typing import Any, Optional

import tdcc_11641_min_fetch as _mf
import tdcc_11641_session_contract as _lc

CloudRefused = _lc.CacheRefused
_TAIPEI = _lc.TAIPEI
_TOL = _lc.FUTURE_TOLERANCE


def _wall_now() -> _dt.datetime:
    """內部可信伺服器牆鐘（UTC）；測試以 monkeypatch 固定。呼叫端無法提供時間。"""
    return _dt.datetime.now(_dt.timezone.utc)


def _day(wall: _dt.datetime) -> _dt.date:
    return wall.astimezone(_TAIPEI).date()


class SessionState:
    """單一 session 的記憶體暫存；內部欄位僅供本模組使用（不提供序列化／匯出）。"""

    __slots__ = ("_funds", "_conflicts", "_day")

    def __init__(self) -> None:
        self._funds: dict[str, dict[str, dict[str, Any]]] = {}      # code -> nav_date -> entry
        self._conflicts: dict[str, dict[str, str]] = {}              # code -> nav_date -> detected_at（不含任何值）
        self._day: Optional[_dt.date] = None

    def __reduce__(self):                                            # 不可被 pickle／序列化落地
        raise TypeError("SessionState is not serializable")

    def __repr__(self) -> str:                                       # 不洩任何內容
        return "<SessionState>"


def new_session_state() -> SessionState:
    return SessionState()


def clear_session(state: Any) -> None:
    _check_state(state)
    state._funds.clear()
    state._conflicts.clear()
    state._day = None


def _check_state(state: Any) -> None:
    _lc._bad(not isinstance(state, SessionState), "state_type")


def _roll_day(state: SessionState, wall: _dt.datetime) -> bool:
    """日期一換就清空整個狀態（NAV 與權利結論都不跨日重用）；回傳是否剛清空過。"""
    today = _day(wall)
    if state._day is not None and state._day != today:
        state._funds.clear()
        state._conflicts.clear()
        state._day = today
        return True
    state._day = today
    return False


def _ordered(entries: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(entries.values(), key=_lc._order_key, reverse=True)[: _lc.HISTORY_MAX]


def store_result(state: Any, result: Any) -> dict[str, Any]:
    """把**原 Result 實例**（封印、放行、真實模式）存進本 session 記憶體。任何不合格一律 `CloudRefused`，且既有狀態不動（衝突標記除外）。
    寫入時間＝內部牆鐘。回傳脫敏摘要（不含 NAV）。"""
    _check_state(state)
    wall = _wall_now()
    sealed = _mf.sealed_cache_record(result)
    _lc._bad(sealed is None, "not_a_sealed_released_result")
    handoff = sealed["handoff"]
    snapshot = {"basis_ref": sealed["basis_ref"], "decisions": handoff["decisions"], "identity": sealed["identity"],
                "identity_binding": sealed["identity_binding"]}
    entry = _lc._make_entry(handoff["payload"], snapshot, wall)
    _lc._bad(_lc._stamp(entry["payload"]["retrieved_at_utc"], "payload_retrieved_at") > wall + _TOL, "retrieved_at_in_future")
    code, nav_date = entry["payload"]["fund_code"], entry["payload"]["nav_date"]
    _roll_day(state, wall)
    _lc._bad(nav_date in state._conflicts.get(code, {}), "same_day_conflict_marked")
    by_date = state._funds.get(code)
    if by_date:
        any_e = next(iter(by_date.values()))
        _lc._bad(any_e["payload"]["currency"] != entry["payload"]["currency"], "currency_changed")
        _lc._bad(any_e["rights_snapshot"]["identity_binding"] != entry["rights_snapshot"]["identity_binding"], "identity_binding_changed")
        cur = by_date.get(nav_date)
        if cur is not None:
            same = cur["payload"]["nav"] == entry["payload"]["nav"] and cur["payload"]["currency"] == entry["payload"]["currency"]
            if not same:
                state._conflicts.setdefault(code, {})[nav_date] = _lc._fmt(wall)                 # 非值標記；不默選
                raise CloudRefused("same_day_conflict")
            if cur["rights_snapshot"] == entry["rights_snapshot"]:
                return {"fund_code_stored": True, "became_latest": False, "duplicate": True, "history_len": len(by_date)}
            renewed = {"payload": cur["payload"], "rights_snapshot": entry["rights_snapshot"], "cached_at_utc": cur["cached_at_utc"]}
            renewed["payload_sha256"] = _lc._digest(renewed)
            _lc._validate_entry(renewed)
            by_date[nav_date] = renewed
            return {"fund_code_stored": True, "became_latest": False, "duplicate": True, "history_len": len(by_date)}
    merged = dict(by_date or {})
    merged[nav_date] = entry
    ordered = _ordered(merged)
    state._funds[code] = {h["payload"]["nav_date"]: h for h in ordered}
    return {"fund_code_stored": True, "became_latest": ordered[0] is entry, "duplicate": False, "history_len": len(ordered)}


def read_session(state: Any, fund_code: Any, *, trusted_source: Any = None) -> dict[str, Any]:
    """讀本 session 的暫存。回傳固定鍵 status（OK／WITHHELD／MISSING／INVALID）、reason、latest、history、freshness、history_withheld（與 `read_cache` 同形）。

    - 沒有 `now` 參數：時間一律是內部牆鐘。空狀態、新 session、重啟、跨日清空＝`MISSING`。
    - `trusted_source` 必須是獨立的 `AttestationProducer` 實例；沒有傳入／型別不符＝`WITHHELD no_trusted_attestation_source`；來源拋例外＝`attestation_producer_failed`。
      核證每次讀取都重新取得並重驗時效（日終）、撤回、依據、基金範圍與身分綁定；**不快取任何權利結論**。
    - 輸出一律 `derive=False`、`ai=False`；任何非 OK 都不含 NAV。回傳值是深拷貝：呼叫端改動不影響狀態。"""
    def out(status: str, reason: Optional[str], latest=None, history=None, fresh=None, withheld: int = 0) -> dict[str, Any]:
        return {"status": status, "reason": reason, "latest": latest, "history": history or [], "freshness": fresh, "history_withheld": withheld}

    try:
        _check_state(state)
        wall = _wall_now()
        _lc._bad(not isinstance(fund_code, str) or _lc._CODE.fullmatch(fund_code.strip(" ").upper()) is None, "fund_code_invalid")
        code = fund_code.strip(" ").upper()
        if _roll_day(state, wall):
            return out("MISSING", "session_state_expired_new_day")
        by_date = state._funds.get(code)
        if not by_date:
            return out("MISSING", "fund_not_in_session")
        hist = _ordered(by_date)
        for e in hist:
            _lc._validate_entry(e)                                                   # 結構、摘要、顯名、權利快照一律重驗（被竄改＝INVALID）
            _lc._bad(_lc._stamp(e["payload"]["retrieved_at_utc"], "x") > wall + _TOL, "retrieved_in_future")
            _lc._bad(_lc._stamp(e["cached_at_utc"], "x") > wall + _TOL, "cached_in_future")
        _lc._bad({h["payload"]["fund_code"] for h in hist} != {code}, "cache_fund_code_mismatch")
        _lc._bad(len({h["payload"]["currency"] for h in hist}) != 1 or len({h["rights_snapshot"]["identity_binding"] for h in hist}) != 1, "cache_identity_mixed")
        today = _day(wall)
        fresh = _lc._fresh(hist[0]["payload"]["nav_date"], today)
        for h in hist:
            _lc._fresh(h["payload"]["nav_date"], today)
        if not isinstance(trusted_source, _lc.AttestationProducer):
            return out("WITHHELD", "no_trusted_attestation_source")
        try:
            attestation = trusted_source.current_attestation(wall)
        except Exception:                                                            # noqa: BLE001  來源壞掉＝扣值，不洩例外內容
            return out("WITHHELD", "attestation_producer_failed")
        problem = _lc._attestation_problem(attestation, wall)
        if problem is not None:
            return out("WITHHELD", problem)
        conflicted = set(state._conflicts.get(code, {}))
        if hist[0]["payload"]["nav_date"] in conflicted:
            return out("WITHHELD", "same_day_conflict")
        why = _lc._entry_rights_problem(hist[0], attestation)
        if why is not None:
            return out("WITHHELD", why)
        kept = [h for h in hist if h["payload"]["nav_date"] not in conflicted and _lc._entry_rights_problem(h, attestation) is None]

        def shown(e: dict[str, Any]) -> dict[str, Any]:
            c = copy.deepcopy(e)
            c["rights_snapshot"]["decisions"] = {"display": True, "derive": False, "ai": False}      # R3／R4 未證：一律不衍生、不進 AI
            return c

        return out("OK", None, latest=shown(hist[0]), history=[shown(h) for h in kept], fresh=fresh, withheld=len(hist) - len(kept))
    except CloudRefused as e:
        return out("INVALID", e.reason)

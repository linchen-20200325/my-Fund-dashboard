# -*- coding: utf-8 -*-
"""r06 §8 站內提醒「事件層」純契約（隔離、**未掛載、無真 caller**；僅標準函式庫；輸入＝規則的歷次觀測序列＋注入參數，輸出＝事件列表）。

依據：#1296 c7479551058／c7479660590（B 契約草稿與補件）、c7479835466（GPT 產品語意 E1–E10）、c7480646034（客戶 A8：合成資料離線研究）。
**本檔不新增任何金融門檻／公式、不判燈、不定任何天數／小時為正式值；所有遲滯／確認次數／冷卻／有效窗數值一律由呼叫端注入、本檔沒有預設。**

## 契約重點（逐條有測試鎖）
1. **觀測 `Observation`**＝規則對一標的在一個資料日（`as_of`）的一次判定。**是否越線（`on`）與是否已低於解除線（`cleared`）由規則層給**（遲滯線 T_on／T_off 住在規則層，本檔看不到、不比數值）。
   只有 `status == "ok"` 且 `as_of` 為合法 ISO 日期者為**有效觀測**；其餘（missing／error／stale／proxy／source_not_approved、壞日期、同日互相矛盾）皆為**無效**。
2. **確認／解除**：確認＝連續 `confirm_count` 個**不同 `as_of`** 的有效且 `on` 的觀測；解除＝連續 `release_count` 個有效且 `cleared` 的觀測（遲滯帶內＝兩者皆否：不累計解除）。**休市日沒有觀測＝不累計**（本檔不需要交易日曆）。
3. **無效觀測不推進、不重置**（E2）；但**有效窗（`max_gap_days`）未核（`None`）時，進行中的確認／解除序列若夾有無效觀測，序列重新開始**（不跨不明間隔完成確認，GPT 答覆）；有效窗已注入且兩個有效觀測相隔超過窗 → 序列重新開始。
4. **事件**：確認成立才產生（`candidate` 不外露）；同一段連續成立＝**同一事件 ID**；嚴重度升降皆在同一事件內，**降級後再升級仍同 ID**（E10），每次升級記 `escalations`（含 `from`／`to`／`as_of`）；**解除（`released`）後再觸發＝新事件**（新 ID）。
5. **ID**＝穩定雜湊（namespace｜標的公開鍵｜規則 ID｜規則版本｜首次確認資料日）；**不含任何金額、數量、成本、損益、持有比例或使用者識別**；標的鍵含分隔符、過長或非字串＝建構時拒絕。
6. **規則版本變更**（E1）：呼叫端提供的 `rule_version` 即**實質身份**（純文案版號不應換版號）；新版本確認後，舊版本仍有效的事件標 `invalidated: rule_superseded`，新事件以 `supersedes` 指向舊事件；`current_and_history` 只把新的列為現行。
7. **未能核證 `unverified`**（旗標，非終態、**不是解除**）：最新觀測無效／有效窗未設／最近有效觀測距評估日超過有效窗／同組有無法排序的壞日期 → 事件仍有效但帶原因碼，**不得顯示為「已核證」**。
8. **無來源類別**（機會／正式風控）與未核來源：`coverage_status` 回 `not_enabled`（尚未啟用）或 `cannot_judge`（無法判定）；**沒有資料≠沒有事件、沒有提醒≠安全**；本檔**不**把任何現有模組升格為來源（含 `action_light`）。
9. **私性事件**（`private=True`，如依私人持倉的配置檢討）：只標旗標；**私值不進 ID、不進例外訊息**；同組內任一觀測為私性＝整組私性（fail closed）。**本檔沒有 log、沒有 print、沒有字串組裝。**
10. **冷卻只限制「同事件重複顯示」**：`surface_decision` 永遠放行新事件／升級／正式風控類別；冷卻值未注入（`None`）＝不實施冷卻（不擅換日曆日）；輸入不合法時**一律放行**（只會多顯示，不會把事件藏起來）。
11. **時間由呼叫端注入**（`evaluated_at`）；本檔不讀系統時間（AST 鎖：沒有 `now`／`today`／`time` 呼叫）。
12. **文案不在本檔**（Copy Gate）：只輸出原因碼與狀態碼。

## 不處理（誠實限制）
歷次觀測是否已被保存且為 PIT（NV；本檔只吃呼叫端給的序列）；各規則的 T_on／T_off／冷卻／有效窗數值（待歷史校準與金融 Gate）；交易日日曆；持久化與通知偏好儲存；任何外送（LINE／多管道原 Gate）；真實規則輸出。
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, replace as _dc_replace
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple

__all__ = (
    "CATEGORIES", "STATUSES", "STATE_ACTIVE", "STATE_RELEASED", "STATE_INVALIDATED",
    "COVERAGE_OK", "COVERAGE_NOT_ENABLED", "COVERAGE_CANNOT_JUDGE",
    "Observation", "Params", "Escalation", "Event", "SurfaceRecord", "SurfaceDecision",
    "build_events", "current_and_history", "invalidate", "coverage_status", "surface_decision",
)

CATEGORIES = ("general", "opportunity", "early_warning", "allocation", "formal_risk")
STATUSES = ("ok", "missing", "error", "stale", "proxy", "source_not_approved")
INVALIDATION_REASONS = ("rule_superseded", "rule_retired", "subject_removed", "source_rights_withdrawn", "evidence_withdrawn")

STATE_ACTIVE = "active"
STATE_RELEASED = "released"
STATE_INVALIDATED = "invalidated"

COVERAGE_OK = "ok"
COVERAGE_NOT_ENABLED = "not_enabled"
COVERAGE_CANNOT_JUDGE = "cannot_judge"

UNVERIFIED_BAD_AS_OF = "bad_as_of"
UNVERIFIED_WINDOW_NOT_SET = "validity_window_not_set"
UNVERIFIED_STALE = "stale"
UNVERIFIED_CONFLICT = "conflict"

_ID_NAMESPACE = "uv3-reminder-v1"
_KEY_MAX = 100


def _is_int(v: Any) -> bool:
    return type(v) is int


def _key_ok(v: Any) -> bool:
    return type(v) is str and 0 < len(v) <= _KEY_MAX and "|" not in v


def _parse_day(v: Any) -> Optional[date]:
    if type(v) is not str or len(v) != 10:
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        return None


@dataclass(frozen=True)
class Observation:
    """規則對一標的在一個資料日的一次判定。`on`／`cleared`／`severity` 由規則層（含遲滯線）給；本檔不比任何數值。"""
    subject_key: str = field(repr=False)  # 私人標的鍵不進 repr（日誌／例外字串）
    rule_id: str
    rule_version: str
    category: str
    as_of: str
    status: str
    on: bool
    cleared: bool
    severity: int
    private: bool = False

    def __post_init__(self) -> None:
        if not (_key_ok(self.subject_key) and _key_ok(self.rule_id) and _key_ok(self.rule_version)):
            raise ValueError("invalid key")
        if self.category not in CATEGORIES:
            raise ValueError("invalid category")
        if self.status not in STATUSES:
            raise ValueError("invalid status")
        if type(self.as_of) is not str:
            raise ValueError("invalid as_of type")
        if type(self.on) is not bool or type(self.cleared) is not bool or type(self.private) is not bool:
            raise ValueError("invalid flag type")
        if not _is_int(self.severity) or self.severity < 0:
            raise ValueError("invalid severity")
        if self.on and self.cleared:
            raise ValueError("on and cleared are exclusive")
        if self.on and self.severity < 1:
            raise ValueError("on requires severity")


@dataclass(frozen=True)
class Params:
    """注入參數；**無預設**。`max_gap_days=None`＝有效窗未核（見模組說明第 3、7 點）。"""
    confirm_count: int
    release_count: int
    max_gap_days: Optional[int]

    def __post_init__(self) -> None:
        if not _is_int(self.confirm_count) or self.confirm_count < 1:
            raise ValueError("invalid confirm_count")
        if not _is_int(self.release_count) or self.release_count < 1:
            raise ValueError("invalid release_count")
        if self.max_gap_days is not None and (not _is_int(self.max_gap_days) or self.max_gap_days < 0):
            raise ValueError("invalid max_gap_days")


@dataclass(frozen=True)
class Escalation:
    seq: int
    from_severity: int
    to_severity: int
    as_of: str


@dataclass(frozen=True)
class Event:
    event_id: str
    subject_key: str = field(repr=False)  # 同上：repr 不含標的鍵
    rule_id: str
    rule_version: str
    category: str
    state: str
    private: bool
    first_confirmed_asof: str
    last_verified_asof: str
    confirming_asofs: Tuple[str, ...]
    severity_current: int
    severity_max: int
    escalations: Tuple[Escalation, ...]
    unverified: bool
    unverified_reason: Optional[str]
    released_asof: Optional[str]
    invalidated_reason: Optional[str]
    supersedes: Optional[str]


def _make_id(subject: str, rule_id: str, version: str, first_asof: str) -> str:
    raw = "|".join((_ID_NAMESPACE, subject, rule_id, version, first_asof))
    return "rem_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


class _Ep:
    """演算中的事件草稿（可變、不外露）。"""

    def __init__(self, first_asof: str, confirming: List[str], severity: int) -> None:
        self.first_asof = first_asof
        self.confirming = list(confirming)
        self.last_verified = first_asof
        self.current = severity
        self.max = severity
        self.escalations: List[Escalation] = []
        self.released_asof: Optional[str] = None


def _collapse(group: List[Observation]) -> Tuple[List[Tuple[date, str, Optional[Observation]]], bool]:
    """同組觀測 → 依資料日排序的 [(日, as_of 字串, 有效觀測或 None)]；壞日期丟棄但回報旗標；同日矛盾＝無效（None）。"""
    bad = False
    by_day: Dict[date, List[Observation]] = {}
    for ob in group:
        d = _parse_day(ob.as_of)
        if d is None:
            bad = True
            continue
        by_day.setdefault(d, []).append(ob)
    rows: List[Tuple[date, str, Optional[Observation]]] = []
    for d in sorted(by_day):
        obs = by_day[d]
        first = obs[0]
        same = all((o.status, o.on, o.cleared, o.severity) == (first.status, first.on, first.cleared, first.severity) for o in obs)
        valid = first if (same and first.status == "ok") else None
        rows.append((d, first.as_of, valid))
        if not same:
            rows[-1] = (d, first.as_of, None)
    return rows, bad


def _tail_reason(group: List[Observation], rows: List[Tuple[date, str, Optional[Observation]]]) -> Optional[str]:
    if not rows:
        return None
    last_day = rows[-1][0]
    last_obs = [o for o in group if _parse_day(o.as_of) == last_day]
    if rows[-1][2] is not None:
        return None
    if any(o.status != "ok" for o in last_obs):
        for o in last_obs:
            if o.status != "ok":
                return o.status
    return UNVERIFIED_CONFLICT


def _run_version(group: List[Observation], params: Params, evaluated_at: date) -> List[Event]:
    first = group[0]
    if any(o.category != first.category for o in group):
        raise ValueError("inconsistent category")           # fail closed：不依輸入順序取第一筆（category 決定是否適用冷卻）
    private = any(o.private for o in group)
    rows, bad = _collapse(group)
    episodes: List[_Ep] = []
    ep: Optional[_Ep] = None
    on_run: List[str] = []
    off_run: List[str] = []
    prev_valid: Optional[date] = None
    saw_invalid = False
    for day, as_of, ob in rows:
        if ob is None:
            saw_invalid = True
            continue
        if on_run or off_run:
            broken = (
                (params.max_gap_days is None and saw_invalid)
                or (params.max_gap_days is not None and prev_valid is not None and (day - prev_valid).days > params.max_gap_days)
            )
            if broken:
                on_run, off_run = [], []
        saw_invalid = False
        prev_valid = day
        if ep is None:
            if ob.on:
                on_run.append(as_of)
                if len(on_run) >= params.confirm_count:
                    ep = _Ep(as_of, on_run, ob.severity)
                    episodes.append(ep)
                    on_run, off_run = [], []
            else:
                on_run = []
            continue
        ep.last_verified = as_of
        if ob.on:
            off_run = []
            if ob.severity > ep.current:
                ep.escalations.append(Escalation(len(ep.escalations) + 1, ep.current, ob.severity, as_of))
            ep.current = ob.severity
            ep.max = max(ep.max, ob.severity)
        elif ob.cleared:
            off_run.append(as_of)
            ep.current = ob.severity
            if len(off_run) >= params.release_count:
                ep.released_asof = as_of
                ep = None
                on_run, off_run = [], []
        else:
            off_run = []
            ep.current = ob.severity
    tail = _tail_reason(group, rows)
    events: List[Event] = []
    for e in episodes:
        released = e.released_asof is not None
        reason: Optional[str] = None
        if not released:
            if bad:
                reason = UNVERIFIED_BAD_AS_OF
            elif tail is not None:
                reason = tail
            elif params.max_gap_days is None:
                reason = UNVERIFIED_WINDOW_NOT_SET
            else:
                last = _parse_day(e.last_verified)
                if last is None or (evaluated_at - last).days > params.max_gap_days:
                    reason = UNVERIFIED_STALE
        events.append(Event(
            event_id=_make_id(first.subject_key, first.rule_id, first.rule_version, e.first_asof),
            subject_key=first.subject_key, rule_id=first.rule_id, rule_version=first.rule_version,
            category=first.category, state=STATE_RELEASED if released else STATE_ACTIVE, private=private,
            first_confirmed_asof=e.first_asof, last_verified_asof=e.last_verified,
            confirming_asofs=tuple(e.confirming), severity_current=e.current, severity_max=e.max,
            escalations=tuple(e.escalations), unverified=reason is not None, unverified_reason=reason,
            released_asof=e.released_asof, invalidated_reason=None, supersedes=None,
        ))
    return events


def _replace(ev: Event, **kw: Any) -> Event:
    return _dc_replace(ev, **kw)


def build_events(observations: Iterable[Observation], params: Params, evaluated_at: datetime) -> Tuple[Event, ...]:
    """觀測序列 → 事件列表（確定性、順序無關：輸入順序不影響結果）。`evaluated_at` 由呼叫端注入。"""
    if not isinstance(params, Params):
        raise ValueError("invalid params")
    if not isinstance(evaluated_at, datetime):
        raise ValueError("invalid evaluated_at")
    today = evaluated_at.date()
    groups: Dict[Tuple[str, str], Dict[str, List[Observation]]] = {}
    for ob in observations:
        if not isinstance(ob, Observation):
            raise ValueError("invalid observation")
        groups.setdefault((ob.subject_key, ob.rule_id), {}).setdefault(ob.rule_version, []).append(ob)
    out: List[Event] = []
    for key in sorted(groups):
        versions = groups[key]
        all_obs = [o for v in versions.values() for o in v]
        private = any(o.private for o in all_obs)

        def _order(ver: str) -> Tuple[str, str]:
            days = sorted(o.as_of for o in versions[ver] if _parse_day(o.as_of) is not None)
            return (days[0] if days else "9999-99-99", ver)

        built: List[List[Event]] = []
        for ver in sorted(versions, key=_order):
            group = [_replace_priv(o, private) for o in versions[ver]]
            built.append(_run_version(group, params, today))
        for idx in range(1, len(built)):
            if not built[idx]:
                continue
            newest = built[idx][0]
            for back in range(idx - 1, -1, -1):
                olds = [e for e in built[back] if e.state == STATE_ACTIVE]
                if not olds:
                    continue
                target = olds[-1]
                built[back] = [
                    _replace(e, state=STATE_INVALIDATED, invalidated_reason="rule_superseded", unverified=False, unverified_reason=None)
                    if e.event_id == target.event_id else e
                    for e in built[back]
                ]
                built[idx][0] = _replace(newest, supersedes=target.event_id)
                break
        for evs in built:
            out.extend(evs)
    out.sort(key=lambda e: (e.subject_key, e.rule_id, e.first_confirmed_asof, e.rule_version))
    return tuple(out)


def _replace_priv(ob: Observation, private: bool) -> Observation:
    if ob.private == private:
        return ob
    return Observation(ob.subject_key, ob.rule_id, ob.rule_version, ob.category, ob.as_of, ob.status, ob.on, ob.cleared, ob.severity, private)


def current_and_history(events: Iterable[Event]) -> Tuple[Tuple[Event, ...], Tuple[Event, ...]]:
    """現行＝active（含 unverified 旗標者）；歷史＝released＋invalidated。同一標的同規則只有最新有效版本會是 active。"""
    cur: List[Event] = []
    hist: List[Event] = []
    for e in events:
        (cur if e.state == STATE_ACTIVE else hist).append(e)
    return tuple(cur), tuple(hist)


def invalidate(event: Event, reason: str) -> Event:
    """事件失效（規則退役、標的移除、來源權利撤回、證據被撤）。**不是解除**；終態；原因碼限封閉集合。"""
    if not isinstance(event, Event) or reason not in INVALIDATION_REASONS:
        raise ValueError("invalid invalidation")
    if event.state == STATE_INVALIDATED:
        return event
    return _replace(event, state=STATE_INVALIDATED, invalidated_reason=reason, unverified=False, unverified_reason=None)


def coverage_status(category: str, observations: Iterable[Observation]) -> str:
    """某類別目前能不能判：沒有任何「來源已核」的觀測＝`not_enabled`；有但皆無效＝`cannot_judge`；否則 `ok`。

    **`ok` 只代表「有可核證的資料」，不代表「沒有提醒」或「安全」。**
    """
    if category not in CATEGORIES:
        raise ValueError("invalid category")
    approved = [o for o in observations if o.category == category and o.status != "source_not_approved"]
    if not approved:
        return COVERAGE_NOT_ENABLED
    if any(o.status == "ok" and _parse_day(o.as_of) is not None for o in approved):
        return COVERAGE_OK
    return COVERAGE_CANNOT_JUDGE


@dataclass(frozen=True)
class SurfaceRecord:
    """同一事件上次顯示／彈出的紀錄（呼叫端保存；本檔不保存）。"""
    event_id: str
    surfaced_at: datetime
    severity: int
    escalation_seq: int


@dataclass(frozen=True)
class SurfaceDecision:
    show: bool
    reason: str      # 封閉碼：new_event／escalated／formal_risk／no_cooldown／cooldown_elapsed／within_cooldown／input_invalid


def surface_decision(event: Event, last: Optional[SurfaceRecord], evaluated_at: datetime, cooldown_hours: Optional[int]) -> SurfaceDecision:
    """冷卻只限制「同事件、同嚴重度」的重複顯示；**新事件、升級、正式風控永遠放行；輸入不合法一律放行**。"""
    try:
        if last is None or last.event_id != event.event_id:
            return SurfaceDecision(True, "new_event")
        if event.category == "formal_risk":
            return SurfaceDecision(True, "formal_risk")
        if len(event.escalations) > last.escalation_seq or event.severity_current > last.severity:
            return SurfaceDecision(True, "escalated")
        if cooldown_hours is None:
            return SurfaceDecision(True, "no_cooldown")
        if not _is_int(cooldown_hours) or cooldown_hours < 0:
            return SurfaceDecision(True, "input_invalid")
        elapsed = (evaluated_at - last.surfaced_at).total_seconds()
        if elapsed < 0:
            return SurfaceDecision(True, "input_invalid")   # 顯示時間晚於評估時間（時鐘錯置）：不當作冷卻中
        if elapsed >= cooldown_hours * 3600:
            return SurfaceDecision(True, "cooldown_elapsed")
        return SurfaceDecision(False, "within_cooldown")
    except (TypeError, AttributeError, ValueError):
        return SurfaceDecision(True, "input_invalid")

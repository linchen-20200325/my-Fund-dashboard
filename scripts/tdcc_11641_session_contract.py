# -*- coding: utf-8 -*-
"""TDCC 11641 Cloud session 的**純契約**（B｜M2 離線候選；唯一權威）：entry／權利快照／核證型別與驗證、時效與新鮮度。

⛔ 本檔**純函式／純型別**：不取數、不連網、不落盤、不建目錄、不讀環境變數／Secrets、無任何模組層可變容器（唯一的模組層
   物件是不可變常量與 compile 後的正規表示式）、**沒有任何「安裝全域生產者」機制**；核證只能由呼叫端傳入獨立的 `AttestationProducer` 實例（見 cloud_session）。
✅ 內容抽離自已驗鏈的 `tdcc_11641_local_cache.py` 之純部分（逐字；**唯一偏離**：`_validate_payload` 新增 `nav_date` 只收 `YYYY-MM-DD` 的 fail-closed 一行；僅此一份權威，**不另造第二套型別**）；舊 local_cache 的落盤／鎖／fcntl／路徑／
   全域生產者**不在本檔**，也不被任何正式候選依賴。顯名檢查重用 `tdcc_11641_min_fetch._attribution_problem`（固定顯名文字＋純 str 比對，不複製）。
⚠️ `payload_sha256` 只防損毀，**不是簽章、不是權利證明**；核證輸入必須來自獨立來源（責任人＝G；B／P 不得自證或簽發）。
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from types import MappingProxyType
from typing import Any, Mapping, Optional

import tdcc_11641_min_fetch as _mf

EXPECTED_SOURCE = "TDCC OpenAPI／data.gov.tw 11641"

PURPOSE = "local_display_personal_research"

TAIPEI = _dt.timezone(_dt.timedelta(hours=8))

FUTURE_TOLERANCE = _dt.timedelta(minutes=5)

HISTORY_MAX = 30

FRESH_MAX_DAYS = 3                   # CLAUDE.md §2.4（每日指標）：≤3 日 FRESH

AGING_MAX_DAYS = 7                   # ≤7 日 AGING；其後 STALE

PAYLOAD_KEYS = frozenset({"fund_code", "nav", "currency", "nav_date", "fund_name", "source", "retrieved_at_utc", "attribution"})

DECISION_KEYS = frozenset({"display", "derive", "ai"})

IDENTITY_KEYS = frozenset({"class_verified", "isin_matched", "pairing_unambiguous"})

SNAPSHOT_KEYS = frozenset({"basis_ref", "decisions", "identity", "identity_binding"})

ENTRY_KEYS = frozenset({"payload", "rights_snapshot", "cached_at_utc", "payload_sha256"})

_CODE = re.compile(r"^[A-Z0-9]{3,30}(?:-[A-Z0-9]{2,20})?$")          # 與 min_fetch／UI 同一代碼文法

_CCY = re.compile(r"^[A-Z]{3}$")

_BASIS = re.compile(r"^[^\s\x00-\x1f]{1,200}$")                         # 識別字：不含空白／控制字元

_HEX64 = re.compile(r"^[0-9a-f]{64}$")

_EVIDENCE = re.compile(r"^https://[^\s\x00-\x1f]{4,300}$")

_STAMP = "%Y-%m-%dT%H:%MZ"
_NAV_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

class CacheRefused(Exception):
    """快取操作被拒；`reason` 為封閉原因碼（訊息不含任何 NAV／身份值）。"""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason

def _bad(cond: bool, reason: str) -> None:
    if cond:
        raise CacheRefused(reason)

def _stamp(s: Any, reason: str) -> _dt.datetime:
    """嚴格解析 `YYYY-MM-DDTHH:MMZ`（真實日期時間，不只是形狀）；回傳帶 UTC 時區的 datetime。"""
    _bad(not isinstance(s, str), reason)
    try:
        return _dt.datetime.strptime(s, _STAMP).replace(tzinfo=_dt.timezone.utc)
    except ValueError:
        raise CacheRefused(reason) from None

def _fmt(d: _dt.datetime) -> str:
    return d.astimezone(_dt.timezone.utc).strftime(_STAMP)

def _aware(d: Any, reason: str) -> _dt.datetime:
    _bad(not isinstance(d, _dt.datetime) or d.tzinfo is None, reason)
    return d

# ───────────────────────── 獨立權利核證輸入 ─────────────────────────
@dataclass(frozen=True)
class RightsAttestation:
    """**獨立於快取檔**的本機權利核證輸入（由正式契約／G 的核證流程產生；本檔只驗證、不產生）。
    只有經 `build_attestation` 驗證通過的實例才被接受（直接建構的實例，欄位不合法時 `__post_init__` 同樣拒絕）。
    `valid_through_taipei_day`：核證只到 `verified_at_utc` 當日（Asia/Taipei）結束；`fund_bindings`：基金代碼 → `identity_binding` 雜湊。"""

    basis_ref: str
    source: str
    purpose: str
    verified_at_utc: str
    expires_at_utc: str
    withdrawn: bool
    evidence_ref: str
    fund_bindings: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _check_attestation_policy(self)
        object.__setattr__(self, "fund_bindings", MappingProxyType(dict(self.fund_bindings)))     # 不可變：建構後原字典或本欄位都改不動核證範圍


def _check_attestation_policy(a: Any) -> None:
    """核證欄位的**單一**政策校驗（建構期與讀取期共用，不存在第二份政策）；不合格＝`CacheRefused`。純檢查、不改任何欄位。"""
    # SF-D-CS-3：政策欄位須為**精確 `str`**（`str` 子類可覆寫 `__eq__`／`__ne__` 騙過逐字比對）；其後的比對才可信。
    _bad(type(a.basis_ref) is not str or _BASIS.fullmatch(a.basis_ref) is None, "attestation_basis_ref")
    _bad(type(a.source) is not str or a.source != EXPECTED_SOURCE, "attestation_source")
    _bad(type(a.purpose) is not str or a.purpose != PURPOSE, "attestation_purpose")
    verified = _stamp(a.verified_at_utc, "attestation_verified_at")
    expires = _stamp(a.expires_at_utc, "attestation_expires_at")
    day_end = _taipei_day_end(verified)
    _bad(expires <= verified or expires > day_end, "attestation_expiry_exceeds_policy")      # 暫行政策：只到核證日當日結束
    _bad(type(a.withdrawn) is not bool, "attestation_withdrawn")
    _bad(type(a.evidence_ref) is not str or _EVIDENCE.fullmatch(a.evidence_ref) is None, "attestation_evidence_ref")
    _bad(not isinstance(a.fund_bindings, Mapping) or not a.fund_bindings, "attestation_fund_bindings")
    for code, binding in a.fund_bindings.items():
        _bad(type(code) is not str or _CODE.fullmatch(code) is None or type(binding) is not str or _HEX64.fullmatch(binding) is None,
             "attestation_fund_bindings")


class AttestationProducer:
    """**獨立核證生產者**的介面（r124）。正式 loader 以子類別實作 「current_attestation(now)」，**只從獨立於快取檔的本機核證記錄**取值
    （權威當期來源／證據日期／用途／基金身份綁定／撤回）；**絕不**從快取檔內容反推核證。沒有安裝生產者＝一律扣值。"""

    def current_attestation(self, now: _dt.datetime) -> Optional["RightsAttestation"]:  # pragma: no cover - 介面
        raise NotImplementedError

def _taipei_day_end(verified: _dt.datetime) -> _dt.datetime:
    local = verified.astimezone(TAIPEI)
    end_local = _dt.datetime.combine(local.date(), _dt.time(23, 59), tzinfo=TAIPEI)
    return end_local.astimezone(_dt.timezone.utc)

def build_attestation(*, basis_ref: str, verified_at: _dt.datetime, evidence_ref: str, fund_bindings: Mapping[str, str],
                      withdrawn: bool = False, expires_at: Optional[_dt.datetime] = None) -> RightsAttestation:
    """便利建構子：到期時間預設＝核證日（Asia/Taipei）當日結束；不得超過該時間（超過即拒）。"""
    verified = _aware(verified_at, "attestation_verified_at")
    expires = _aware(expires_at, "attestation_expires_at") if expires_at is not None else _taipei_day_end(verified.astimezone(_dt.timezone.utc))
    return RightsAttestation(basis_ref=basis_ref, source=EXPECTED_SOURCE, purpose=PURPOSE, verified_at_utc=_fmt(verified),
                             expires_at_utc=_fmt(expires), withdrawn=withdrawn, evidence_ref=evidence_ref, fund_bindings=fund_bindings)

def _attestation_problem(att: Any, now: _dt.datetime) -> Optional[str]:
    """對讀取當下 `now`：型別、時效、撤回。回傳原因碼或 None。"""
    if type(att) is not RightsAttestation:                      # 精確型別：子類（可覆寫 __post_init__ 跳過建構期政策）一律不收（SF-D-CS-1）
        return "attestation_missing_or_invalid"
    try:                                                        # 讀取期重驗同一份建構期政策（防建構後欄位被改、`__new__` 跳過 __init__ 等）
        _check_attestation_policy(att)
        _bad(type(att.fund_bindings) is not MappingProxyType, "attestation_fund_bindings")      # 建構後必為唯讀映射
    except Exception:  # noqa: BLE001 —— 任何缺欄／型別／政策問題＝不合格（fail-closed），不洩內容
        return "attestation_missing_or_invalid"
    verified, expires = _stamp(att.verified_at_utc, "x"), _stamp(att.expires_at_utc, "x")
    nowu = now.astimezone(_dt.timezone.utc)
    if att.withdrawn:
        return "rights_withdrawn"
    if verified > nowu + FUTURE_TOLERANCE:
        return "attestation_from_the_future"
    if nowu > expires:
        return "rights_attestation_expired"
    return None

# ───────────────────────── 項目驗證（寫入前與讀取時各一次）─────────────────────────
def _validate_payload(p: Any) -> dict[str, Any]:
    _bad(not isinstance(p, dict) or set(p) != PAYLOAD_KEYS, "payload_shape")
    for k in ("fund_code", "nav", "currency", "nav_date", "fund_name", "source", "retrieved_at_utc"):
        _bad(not isinstance(p[k], str) or not p[k].strip(), "payload_field_" + k)
    _bad(_CODE.fullmatch(p["fund_code"]) is None, "payload_fund_code")
    _bad(_CCY.fullmatch(p["currency"]) is None, "payload_currency")
    _bad(p["source"] != EXPECTED_SOURCE, "payload_source")
    try:
        nav = Decimal(p["nav"])
    except InvalidOperation:
        raise CacheRefused("payload_nav") from None
    _bad(not nav.is_finite() or nav <= 0, "payload_nav")               # missing≠0：0／負／NaN 一律拒絕
    _bad(_NAV_DATE.fullmatch(p["nav_date"]) is None, "payload_nav_date")    # 只收 YYYY-MM-DD（Python≥3.11 的 fromisoformat 也收 YYYYMMDD；字串排序依賴同一格式）
    try:
        nav_date = _dt.date.fromisoformat(p["nav_date"])
    except ValueError:
        raise CacheRefused("payload_nav_date") from None
    retrieved = _stamp(p["retrieved_at_utc"], "payload_retrieved_at")
    _bad(nav_date > retrieved.date(), "payload_nav_date_after_retrieval")  # 觀測日不可晚於取得日
    _bad(_mf._attribution_problem(p["attribution"]) is not None, "payload_attribution")   # 顯名結構與年份／版本載明（同來源層閘）
    return p

def _validate_snapshot(s: Any) -> dict[str, Any]:
    _bad(not isinstance(s, dict) or set(s) != SNAPSHOT_KEYS, "snapshot_shape")
    _bad(not isinstance(s["basis_ref"], str) or _BASIS.fullmatch(s["basis_ref"]) is None, "snapshot_basis_ref")
    d = s["decisions"]
    _bad(not isinstance(d, dict) or set(d) != DECISION_KEYS or any(type(v) is not bool for v in d.values()), "decisions_shape")
    _bad(d["display"] is not True, "display_not_allowed")                  # 只有 R2 允許本機顯示的值才可進快取
    _bad((d["derive"] and not d["display"]) or (d["ai"] and not d["derive"]), "decisions_inconsistent")
    i = s["identity"]
    _bad(not isinstance(i, dict) or set(i) != IDENTITY_KEYS or any(v is not True for v in i.values()), "identity_not_bound")
    _bad(not isinstance(s["identity_binding"], str) or _HEX64.fullmatch(s["identity_binding"]) is None, "identity_binding_invalid")
    return s

def _digest(entry: dict[str, Any]) -> str:
    """正規化 JSON 的 SHA-256（只防損毀；**不是簽章、不是權利證明**）。"""
    body = {"payload": entry["payload"], "rights_snapshot": entry["rights_snapshot"], "cached_at_utc": entry["cached_at_utc"]}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()

def _validate_entry(e: Any) -> dict[str, Any]:
    _bad(not isinstance(e, dict) or set(e) != ENTRY_KEYS, "entry_shape")
    _validate_payload(e["payload"])
    _validate_snapshot(e["rights_snapshot"])
    cached = _stamp(e["cached_at_utc"], "entry_cached_at")
    _bad(cached < _stamp(e["payload"]["retrieved_at_utc"], "payload_retrieved_at"), "cached_before_retrieved")   # 寫入不得早於取得
    _bad(not isinstance(e["payload_sha256"], str) or e["payload_sha256"] != _digest(e), "digest_mismatch")
    return e

def _make_entry(payload: dict[str, Any], snapshot: dict[str, Any], cached_at: _dt.datetime) -> dict[str, Any]:
    e = {"payload": json.loads(json.dumps(payload)), "rights_snapshot": json.loads(json.dumps(snapshot)), "cached_at_utc": _fmt(cached_at)}
    e["payload_sha256"] = _digest(e)
    return _validate_entry(e)

def _order_key(e: dict[str, Any]) -> tuple[str, str]:
    return (e["payload"]["nav_date"], e["payload"]["retrieved_at_utc"])

# ───────────────────────── 讀取 ─────────────────────────
def _fresh(nav_date: str, today: _dt.date) -> dict[str, Any]:
    age = (today - _dt.date.fromisoformat(nav_date)).days
    _bad(age < 0, "nav_date_in_future")
    band = "FRESH" if age <= FRESH_MAX_DAYS else "AGING" if age <= AGING_MAX_DAYS else "STALE"
    return {"band": band, "as_of_date": nav_date, "age_days": age, "stale": band == "STALE"}

def _entry_rights_problem(e: dict[str, Any], att: RightsAttestation) -> Optional[str]:
    """單筆項目對現行核證輸入：依據、基金範圍、身份綁定。"""
    snap, code = e["rights_snapshot"], e["payload"]["fund_code"]
    if snap["basis_ref"] != att.basis_ref:
        return "rights_not_current"
    if code not in att.fund_bindings:
        return "fund_not_in_attested_scope"
    if att.fund_bindings[code] != snap["identity_binding"]:
        return "identity_binding_mismatch"
    return None

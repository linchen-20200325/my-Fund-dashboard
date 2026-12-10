"""保單數值欄的「三態」解析（讀取側；4B）：`value`（可用）／`missing`（缺值）／`unknown`（不明）。

為什麼：真 Sheet 的歷史 0（與預設 100）有兩個來源——使用者真的填 0，或「空白被存檔寫成 0／100」
（`v2.py` 寫回路徑 `_normalize_float(...,0)`／`_normalize_div_cash_pct`）。兩者在檔案裡**無法分辨**。
規則（AI2 裁示＋P1 #1435 c7574955266「0 不可能」逐欄證明表＋GPT c7574517829 第 4B）：
- 只有「0 在業務上不可能」的欄、且滿足證明條件，才把 0 視為缺值（`missing`）；其餘 0 一律保留原值並標 `unknown`，
  **不當真 0、也不轉 None**。
- 保留原值（`raw`）與判定原因（`reason`）；**不覆寫、不改真 Sheet**；寫入側不動（仍走原 `_normalize_*`）。
- 消費端凡見 `state != "value"` 不得把 `value` 當數字參與公式。

逐欄結論（證據：P1 c7574955266）：
| 欄 | 結論 |
|---|---|
| avg_nav | A（附條件）：0 且 invest_twd>0（或經 Ledger 寫入）→ missing；單獨 0 → unknown；空白 → missing |
| avg_fx | 非 TWD＝A（同 avg_nav）；TWD＝計算時一律以 1 身份換算（GPT c7574517829 ④；不讀存檔值，存檔 0 不算資料遺失、不揭露成缺值） |
| units | B：空白 → missing；0 → unknown（贖回後 invest_twd／avg_nav／avg_fx 仍保留，故 0 可能是合法已出清列）；不轉 None |
| invest_twd | B：空白／無法解析 → missing（沿 #1553）；0 → unknown；不轉 None |
| div_cash_pct | B：缺／空白／None → missing（**不猜 100**）；0 < x < 100 → value；**恰為 0 或 100 且無確證 → unknown**（寫入側會把空白存成 100，讀回無法與使用者真設的 0／100 區分；GPT c7574800446 第 2 點，`confirmed=True` 才升為 value）；超界或無法解析 → unknown（不 clip） |
| cost_unit_with_div | A（附條件）：持有中且經 Ledger 寫入、0 → missing；其餘 0 → unknown |
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Optional

STATE_VALUE = "value"
STATE_MISSING = "missing"
STATE_UNKNOWN = "unknown"

_TWD_NAMES = frozenset({"TWD", "NTD", "NT", "台幣", "新台幣", "新臺幣", "臺幣"})


@dataclass(frozen=True)
class ParsedValue:
    value: Optional[float]      # state=value 才可用；missing 為 None；unknown 保留可解析的原數值（僅供診斷，不可參與公式）
    state: str
    raw: Any                    # 原始輸入，原樣保留
    reason: str = ""

    @property
    def usable(self) -> bool:
        return self.state == STATE_VALUE

    def as_dict(self) -> dict:
        return {"state": self.state, "raw": self.raw, "reason": self.reason}


def _classify_raw(raw: Any) -> tuple[Optional[float], str]:
    """原始輸入 → (數值或 None, 種類)；種類 ∈ blank／number／bad。"""
    if raw is None:
        return None, "blank"
    if isinstance(raw, bool):
        return None, "bad"
    if isinstance(raw, str):
        s = raw.replace(",", "").replace("%", "").strip()
        if not s:
            return None, "blank"
        try:
            f = float(s)
        except (TypeError, ValueError):
            return None, "bad"
    else:
        try:
            f = float(raw)
        except (TypeError, ValueError):
            return None, "bad"
    if math.isnan(f):
        return None, "blank"          # pandas 對空儲存格的表示
    if math.isinf(f):
        return None, "bad"
    return f, "number"


def _is_pos(v: Any) -> bool:
    f, kind = _classify_raw(v)
    return kind == "number" and f is not None and f > 0


def parse_invest_twd_state(raw: Any) -> ParsedValue:
    f, kind = _classify_raw(raw)
    if kind == "blank":
        return ParsedValue(None, STATE_MISSING, raw, "blank")
    if kind == "bad":
        return ParsedValue(None, STATE_MISSING, raw, "unparseable")
    if f > 0:
        return ParsedValue(f, STATE_VALUE, raw)
    return ParsedValue(f, STATE_UNKNOWN, raw, "zero_ambiguous_blank_saved_as_zero" if f == 0 else "negative")


def parse_units(raw: Any) -> ParsedValue:
    f, kind = _classify_raw(raw)
    if kind == "blank":
        return ParsedValue(None, STATE_MISSING, raw, "blank")
    if kind == "bad":
        return ParsedValue(None, STATE_UNKNOWN, raw, "unparseable")
    if f > 0:
        return ParsedValue(f, STATE_VALUE, raw)
    return ParsedValue(f, STATE_UNKNOWN, raw, "zero_ambiguous_redeemed_or_blank" if f == 0 else "negative")


def _parse_positive_only(raw: Any, *, invest_twd: Any, via_ledger: bool, zero_reason: str) -> ParsedValue:
    f, kind = _classify_raw(raw)
    if kind == "blank":
        return ParsedValue(None, STATE_MISSING, raw, "blank")
    if kind == "bad":
        return ParsedValue(None, STATE_UNKNOWN, raw, "unparseable")
    if f > 0:
        return ParsedValue(f, STATE_VALUE, raw)
    if f == 0 and (via_ledger or _is_pos(invest_twd)):
        return ParsedValue(None, STATE_MISSING, raw, zero_reason)       # 0 不可能（有證明條件）→ 缺值
    return ParsedValue(f, STATE_UNKNOWN, raw, "zero_without_proof" if f == 0 else "negative")


def parse_avg_nav(raw: Any, *, invest_twd: Any = None, via_ledger: bool = False) -> ParsedValue:
    """平均買入淨值：持有中不可能為 0（NAV>0）。0 且 invest_twd>0（或經 Ledger 寫入）→ missing；單獨 0 → unknown。"""
    return _parse_positive_only(raw, invest_twd=invest_twd, via_ledger=via_ledger,
                                zero_reason="zero_impossible_nav_with_invest")


def is_twd(currency: Any) -> bool:
    return str(currency or "").strip().upper() in {n.upper() for n in _TWD_NAMES}


def parse_avg_fx(raw: Any, currency: Any, *, invest_twd: Any = None, via_ledger: bool = False) -> ParsedValue:
    """平均買入匯率：TWD 計算時一律以 1 作身份換算（不讀存檔值；存檔 0 不算資料遺失）；非 TWD 同 avg_nav 規則。"""
    if is_twd(currency):
        return ParsedValue(1.0, STATE_VALUE, raw, "twd_identity")
    return _parse_positive_only(raw, invest_twd=invest_twd, via_ledger=via_ledger,
                                zero_reason="zero_impossible_fx_with_invest")


def parse_cost_unit_with_div(raw: Any, *, units: Any = None, via_ledger: bool = False) -> ParsedValue:
    """含息單位成本：持有中（units>0）且經 Ledger 寫入時 0 不可能 → missing；其餘 0 → unknown。"""
    holding_ledger = via_ledger and _is_pos(units)
    return _parse_positive_only(raw, invest_twd=None, via_ledger=holding_ledger,
                                zero_reason="zero_impossible_cost_with_div_holding")


def parse_div_cash_pct(raw: Any, *, confirmed: bool = False) -> ParsedValue:
    """配息現金給付%：缺／空白／None → missing（不猜 100）。

    - 0 < x < 100 → value（中間值不可能是寫入側的填充值）。
    - **恰為 0 或 100** → 預設 unknown（`indistinguishable_from_fill`）：寫入側會把空白存成 100（舊填充），
      讀回後無法區分「使用者真設 0%／100%」與「舊填充」，不進公式（GPT c7574800446 第 2 點）。
      呼叫端若握有確證（例如同一次操作中使用者剛明確輸入）才以 `confirmed=True` 升為 value。
    - 超界或無法解析 → unknown（不 clip）。
    """
    f, kind = _classify_raw(raw)
    if kind == "blank":
        return ParsedValue(None, STATE_MISSING, raw, "blank")
    if kind == "bad":
        return ParsedValue(None, STATE_UNKNOWN, raw, "unparseable")
    if f < 0.0 or f > 100.0:
        return ParsedValue(f, STATE_UNKNOWN, raw, "out_of_range")
    if f in (0.0, 100.0) and not confirmed:
        return ParsedValue(f, STATE_UNKNOWN, raw, "indistinguishable_from_fill")
    return ParsedValue(f, STATE_VALUE, raw)


def classify_policy_row(row: Any) -> dict:
    """一列 v2 保單（dict／Series，**未經 `_normalize_*` 的原始值**）→ `{欄: ParsedValue.as_dict()}`。"""
    g = row.get if hasattr(row, "get") else (lambda k, d=None: d)
    inv = parse_invest_twd_state(g("invest_twd"))
    inv_for_proof = inv.value if inv.usable else None
    out = {
        "invest_twd": inv,
        "units": parse_units(g("units")),
        "avg_nav": parse_avg_nav(g("avg_nav"), invest_twd=inv_for_proof),
        "avg_fx": parse_avg_fx(g("avg_fx"), g("currency"), invest_twd=inv_for_proof),
        "div_cash_pct": parse_div_cash_pct(g("div_cash_pct")),
    }
    return {k: v.as_dict() for k, v in out.items()}


def classify_policy_frame(df: Any) -> list[dict]:
    """原始 DataFrame（正規化之前）→ 逐列三態清單（與列位置對齊）；O(n)。"""
    return [classify_policy_row(r) for r in df.to_dict(orient="records")]

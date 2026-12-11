"""11642 境外基金配息資料集：離線解析候選（純函式；零取數）。

定位：
  * 只把「已在手的 CSV 文字」解析成既有配息事件 schema；本檔沒有任何網路、檔案、時鐘讀取，
    沒有 caller、沒有旗標、不動 registry。啟用與取數屬本人 Gate（11642 尚未登記／未核准）。
  * 欄名依 G1 已證清單；真實欄序／編碼／日期格式／金額語意（每單位或總額）皆 NV，
    解析一律「認得才收、不認得就缺＋原因」，不猜。
  * 資料集無級別欄 ⇒ 每筆事件 share_class=None、share_class_status="class_unknown"，
    與 P1 EXP／HLD 候選的 reason `share_class_unknown` 對接（不由基金名稱推級別）。
  * Missing ≠ 0：空白金額＝缺；非有限或 ≤0（合計）＝整列拒收；日期無效＝缺＋原因。
"""
from __future__ import annotations

import csv
import io
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

# ── G1 已證欄名（逐字） ─────────────────────────────────────────
COL_DATA_DATE = "資料日期"
COL_AGENT = "基金總代理名稱"
COL_ISSUER = "境外基金機構"
COL_FUND_CODE = "基金代碼"
COL_FUND_NAME = "基金名稱"
COL_CURRENCY = "基金幣別"
COL_RECORD_DATE = "配息基準日"
COL_EX_DATE = "除息日"
COL_UNITS = "單位數"
COL_PAY_DATE = "配息發放日"
COL_FREQ = "配息頻率"
COL_INCOME = "可分配淨利益/配息"
COL_PRINCIPAL = "本金/配息"

REQUIRED_COLUMNS = (COL_FUND_CODE, COL_CURRENCY, COL_EX_DATE, COL_INCOME, COL_PRINCIPAL)

# 與 P1 EXP／HLD 候選對齊的原因代碼（固定集合；不新增自由文字）。
R_CLASS_UNKNOWN = "share_class_unknown"
R_CCY_UNKNOWN = "dividend_currency_unknown"
R_AMOUNT_INVALID = "dividend_amount_invalid"
R_EX_DATE_MISSING = "dividend_ex_date_missing"
R_EX_DATE_OUT_OF_RANGE = "dividend_ex_date_out_of_range"
R_PAY_DATE_MISSING = "dividend_pay_date_missing"
R_FUND_CODE_MISSING = "dividend_fund_code_missing"
R_CONFLICT = "dividend_duplicate_conflict"
R_HEADER_MISSING = "dividend_header_missing"
R_TOO_MANY_ROWS = "dividend_too_many_rows"
R_INPUT_INVALID = "dividend_input_invalid"
R_FETCHED_AT_INVALID = "dividend_fetched_at_invalid"

MIN_VALID_DATE = date(1900, 1, 1)  # 與 services/v2_tables/nav_dividend.MIN_VALID_DATE 同值（測試守衛）
MAX_ROWS = 100_000
MAX_CHARS = 32 * 1024 * 1024

_CCY_RE = re.compile(r"^[A-Z]{3}$")
_ISO_RE = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$")
_COMPACT_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_ROC_SEP_RE = re.compile(r"^(\d{3})[-/](\d{1,2})[-/](\d{1,2})$")
_ROC_COMPACT_RE = re.compile(r"^(\d{3})(\d{2})(\d{2})$")


@dataclass(frozen=True)
class DividendParseResult:
    """events：可交給下游的事件；rejects：(來源列號, 原因代碼)；notes：非致命缺值 (列號, 代碼)。"""
    events: list = field(default_factory=list)
    rejects: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    fatal: Optional[str] = None  # 整檔無法解析的原因代碼；有值時 events 必為空


def parse_date(raw: object) -> Optional[date]:
    """認得的格式：YYYY-MM-DD／YYYY/M/D／YYYYMMDD／民國 yyy/m/d、yyymmdd。其餘或日曆不存在 → None。"""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    m = _ISO_RE.match(s) or _COMPACT_RE.match(s)
    year_offset = 0
    if not m:
        m = _ROC_SEP_RE.match(s) or _ROC_COMPACT_RE.match(s)
        year_offset = 1911
    if not m:
        return None
    try:
        return date(int(m.group(1)) + year_offset, int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


_AMOUNT_BAD = object()


def _parse_amount(raw: object):
    """None＝缺（空白）；_AMOUNT_BAD＝不可解析／非有限／負；否則 float（含 0）。"""
    if not isinstance(raw, str):
        return _AMOUNT_BAD
    s = raw.strip().replace(",", "")
    if not s or s in {"-", "--", "N/A", "NA", "n/a"}:
        return None
    try:
        v = float(s)
    except ValueError:
        return _AMOUNT_BAD
    if not math.isfinite(v) or v < 0:
        return _AMOUNT_BAD
    return v


def _fatal(code: str) -> DividendParseResult:
    return DividendParseResult(fatal=code)


def parse_dividend_csv(text: object, *, today: date, fetched_at: object) -> DividendParseResult:
    """解析 11642 CSV 文字。today／fetched_at 由呼叫端注入（本函式不讀時鐘）。

    fetched_at 須為帶時區的 datetime（缺／無時區 ⇒ fatal，與 nav_dividend 同口徑）。
    """
    if not isinstance(text, str) or not text.strip():
        return _fatal(R_INPUT_INVALID)
    if len(text) > MAX_CHARS:
        return _fatal(R_INPUT_INVALID)
    if not isinstance(today, date) or isinstance(today, datetime):
        return _fatal(R_INPUT_INVALID)
    if not isinstance(fetched_at, datetime) or fetched_at.tzinfo is None:
        return _fatal(R_FETCHED_AT_INVALID)
    if text.startswith("﻿"):
        text = text[1:]

    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except (StopIteration, csv.Error):
        return _fatal(R_INPUT_INVALID)
    header = [h.strip() for h in header]
    idx = {name: i for i, name in enumerate(header)}
    if any(c not in idx for c in REQUIRED_COLUMNS):
        return _fatal(R_HEADER_MISSING)

    def cell(row: list, name: str) -> str:
        i = idx.get(name)
        if i is None or i >= len(row):
            return ""
        return row[i]

    rejects: list = []
    notes: list = []
    candidates: list = []
    n = 0
    try:
        for lineno, row in enumerate(reader, start=2):
            if not any(c.strip() for c in row):
                continue
            n += 1
            if n > MAX_ROWS:
                return _fatal(R_TOO_MANY_ROWS)
            code = cell(row, COL_FUND_CODE).strip()
            if not code:
                rejects.append((lineno, R_FUND_CODE_MISSING))
                continue
            ccy = cell(row, COL_CURRENCY).strip().upper()
            if not _CCY_RE.match(ccy):
                rejects.append((lineno, R_CCY_UNKNOWN))
                continue
            ex = parse_date(cell(row, COL_EX_DATE))
            if ex is None:
                rejects.append((lineno, R_EX_DATE_MISSING))
                continue
            if ex < MIN_VALID_DATE or ex > today:
                rejects.append((lineno, R_EX_DATE_OUT_OF_RANGE))
                continue
            inc = _parse_amount(cell(row, COL_INCOME))
            pri = _parse_amount(cell(row, COL_PRINCIPAL))
            if inc is _AMOUNT_BAD or pri is _AMOUNT_BAD:
                rejects.append((lineno, R_AMOUNT_INVALID))
                continue
            total = (inc or 0.0) + (pri or 0.0)
            if (inc is None and pri is None) or not math.isfinite(total) or total <= 0:
                rejects.append((lineno, R_AMOUNT_INVALID))
                continue
            if (inc or 0.0) > 0 and (pri or 0.0) > 0:
                kind = "unknown"
            elif (pri or 0.0) > 0:
                kind = "principal"
            else:
                kind = "income"
            pay_raw = cell(row, COL_PAY_DATE)
            pay = parse_date(pay_raw)
            if pay is None:
                notes.append((lineno, R_PAY_DATE_MISSING))
            candidates.append((lineno, {
                "fund_code": code,
                "ex_date": ex.isoformat(),
                "pay_date": pay.isoformat() if pay else None,
                "amount": total,                 # 來源欄合計；每單位或總額語意 NV（見 amount_basis）
                "amount_basis": "unverified",
                "income_amount": inc,
                "principal_amount": pri,
                "currency": ccy,
                "ccy": ccy,
                "div_kind": kind,
                "share_class": None,
                "share_class_status": "class_unknown",
                "class_reason": R_CLASS_UNKNOWN,
                "fetched_at": fetched_at,
            }))
    except csv.Error:
        return _fatal(R_INPUT_INVALID)

    # 同鍵（基金碼＋除息日＋幣別）：完全相同 → 去重；金額不同 → 互相矛盾，整組拒收。
    groups: dict = {}
    for lineno, ev in candidates:
        groups.setdefault((ev["fund_code"], ev["ex_date"], ev["currency"]), []).append((lineno, ev))
    events: list = []
    for key in sorted(groups):
        items = groups[key]
        sigs = {(e["income_amount"], e["principal_amount"], e["pay_date"]) for _, e in items}
        if len(sigs) > 1:
            rejects.extend((ln, R_CONFLICT) for ln, _ in items)
        else:
            events.append(items[0][1])
    rejects.sort()
    return DividendParseResult(events=events, rejects=rejects, notes=notes)

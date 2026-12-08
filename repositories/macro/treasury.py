"""repositories/macro/treasury.py — 美國財政部「每日殖利率曲線（par yield）」Atom／OData XML 的**純解析**（離線候選）。

⛔ **沒有任何 I/O**：不取數、不開檔、不連網、沒有 client／URL／代理／快取；呼叫端把已取得的 XML（str 或 bytes）與**明示帶時區的取得時間**交進來。
⛔ **不是來源切換、不是權利放行**：本檔不宣稱 Treasury 與 FRED `DGS2／DGS10` 同值或等義，也不宣稱任何使用權利（四用途仍 UNKNOWN，見 #1296）。
   來源標籤是 `TREASURY_SOURCE`（**不冒用 FRED**）。**沒有任何呼叫端**：接進任何頁或 caller 是另案、須具名授權。

輸入（G #7281773773 §2 實測的結構摘要）：Atom／OData，每個 `<entry>` 的 `properties` 內有 `NEW_DATE`（`YYYY-MM-DDT00:00:00`）與
`BC_2YEAR`／`BC_10YEAR`（百分比數值，字串）。休市日**沒有列**（不是空值）。本檔只認這三個欄位（以**本地標籤名**比對，與命名空間 URI 無關，所以本檔不含任何 URL 字面值）。

輸出：`parse_treasury_par_yields(xml, *, fetched_at)` → `{"BC_2YEAR": (DataFrame, error), "BC_10YEAR": (DataFrame, error)}`，兩個序列**彼此獨立**。
`(DataFrame, error)` 與 `services.v2_tables.market_view.fred_yield_domain_from_l1(domain, frame, error, source_label=...)` 的契約同形：
欄位 `date`（Timestamp 或缺值）、`value`（float64，缺值是 NaN）、`source`（str）、`fetched_at`（UTC ISO 字串、有時區，整欄同值）；列依 `date` 由舊到新。
**沒有 `realtime_start` 欄**（Treasury 沒有此概念，也不拿現在時間補）。

缺值語意（missing ≠ 0）：
- 序列層**不補、不丟、不隨便挑**：日期缺／格式不符 → `date` 缺值的列；值缺／null／空白／非十進位數字／NaN／inf → `value=NaN` 的列；同一觀測日出現多列 → **全部保留**——
  這些都交給下游 `fred_yield_domain_from_l1` 依它的既有規則**計入略過數並不寫入**（它對重複日、未來日、缺值的處理已有契約），本檔不重複實作也不悄悄吞掉。
- **0 與負值是有效觀測**，照實保留。
- 文件層問題（不是 XML、含 DOCTYPE／ENTITY、過大、根元素不是 feed、沒有任何 entry、entry 過多、某序列欄位在所有列都不存在）→ 對應序列回 `(空表, 具名 error)`，不 raise、不補值。
- **程式錯誤才 raise**：`fetched_at` 不是 `datetime` 或沒有時區 → `ValueError`／`TypeError`（不以現在時間補）。
安全：**禁止 DTD／實體**——解析前先**嚴格以 UTF-8 解碼**（失敗、含 NUL［無 BOM 的 UTF-16／UTF-32］、或 XML 宣告非 UTF-8 編碼＝`ERR_NOT_XML`），再對**解碼後的文字**拒收 `<!DOCTYPE`／`<!ENTITY`（不分大小寫、不受空白影響）；
因此守衛看到的與解析器看到的是同一份 ASCII 相容文字（MF-P-TSY-1：舊版對原始位元組做 ASCII 正規式，UTF-16 可繞過）。既不會展開內部實體（billion laughs），也不會解析外部實體；輸入上限 `MAX_XML_BYTES`、entry 上限 `MAX_ENTRIES`。
全函式不使用 `assert`。
"""
from __future__ import annotations

import datetime as _dt
import math
import re
import xml.etree.ElementTree as _ET
from typing import Any

import pandas as pd

TREASURY_SOURCE = "U.S. Treasury Daily Par Yield Curve"      # 來源標籤；刻意不含 FRED／DGS 字樣
SERIES_COLUMNS = ("BC_2YEAR", "BC_10YEAR")
DATE_COLUMN = "NEW_DATE"
MAX_XML_BYTES = 2 * 1024 * 1024
MAX_ENTRIES = 5000

ERR_NOT_XML = "treasury_xml_not_parseable"
ERR_TOO_LARGE = "treasury_xml_too_large"
ERR_DTD = "treasury_xml_dtd_or_entity_rejected"
ERR_BAD_ROOT = "treasury_xml_root_not_feed"
ERR_NO_ENTRIES = "treasury_xml_no_entries"
ERR_TOO_MANY = "treasury_xml_too_many_entries"
ERR_NO_DATE_COLUMN = "treasury_xml_date_column_missing"
ERR_SERIES_MISSING = "treasury_xml_series_column_missing"

_DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})(?:T00:00:00(?:\.0+)?)?$")      # 只收 ASCII 數字（\d 會收全形等 Unicode 數字）
_NUM_RE = re.compile(r"^-?[0-9]+(?:\.[0-9]+)?$")
_DTD_RE = re.compile(r"<\s*!\s*(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST|NOTATION)", re.IGNORECASE)
_ENC_DECL_RE = re.compile(r"^\s*<\?xml[^>]*?\bencoding\s*=\s*[\"']([^\"']+)[\"']", re.IGNORECASE)
_UTF8_NAMES = frozenset({"utf-8", "utf8"})
_FRAME_COLUMNS = ("date", "value", "source", "fetched_at")


def _local(tag: Any) -> str:
    """命名空間無關的本地標籤名。"""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _empty_frame() -> pd.DataFrame:
    return pd.DataFrame({"date": pd.Series([], dtype="datetime64[ns]"), "value": pd.Series([], dtype="float64"),
                         "source": pd.Series([], dtype="object"), "fetched_at": pd.Series([], dtype="object")})


def _document_error(reason: str) -> dict:
    return {name: (_empty_frame(), reason) for name in SERIES_COLUMNS}


def _check_fetched_at(fetched_at: Any) -> str:
    if not isinstance(fetched_at, _dt.datetime):
        raise TypeError("fetched_at 必須是 datetime（明示帶時區）")
    if fetched_at.tzinfo is None or fetched_at.utcoffset() is None:
        raise ValueError("fetched_at 必須帶時區；不以現在時間補")
    return fetched_at.astimezone(_dt.timezone.utc).isoformat()


def _to_bytes(xml: Any) -> bytes | None:
    if isinstance(xml, (bytes, bytearray)):
        return bytes(xml)
    if isinstance(xml, str):
        return xml.encode("utf-8")
    return None


def _parse_date(text: Any) -> Any:
    """`YYYY-MM-DD` 或 `YYYY-MM-DDT00:00:00`；其他一律缺值（None）。不做時區轉換。"""
    if not isinstance(text, str):
        return None
    m = _DATE_RE.match(text.strip())
    if m is None:
        return None
    try:
        return pd.Timestamp(_dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
    except ValueError:
        return None


def _parse_value(text: Any) -> float:
    """十進位數字字串 → float；缺／空白／非十進位（含 nan、inf、千分位、科學記號）／非有限 → NaN（缺值，**不是 0**）。"""
    if not isinstance(text, str):
        return math.nan
    s = text.strip()
    if _NUM_RE.match(s) is None:
        return math.nan
    v = float(s)
    return v if math.isfinite(v) else math.nan


def _is_null(el: Any) -> bool:
    return any(_local(k) == "null" and str(v).strip().lower() == "true" for k, v in el.attrib.items())


def parse_treasury_par_yields(xml: Any, *, fetched_at: _dt.datetime) -> dict:
    """見模組說明。回傳 `{"BC_2YEAR": (frame, error), "BC_10YEAR": (frame, error)}`；error 為 None 表示文件層無問題。"""
    stamp = _check_fetched_at(fetched_at)
    raw = _to_bytes(xml)
    if raw is None:
        return _document_error(ERR_NOT_XML)
    if len(raw) > MAX_XML_BYTES:
        return _document_error(ERR_TOO_LARGE)
    try:
        text = raw.decode("utf-8")                                                # 嚴格 UTF-8：UTF-16／UTF-32 帶 BOM 者在此失敗
    except UnicodeDecodeError:
        return _document_error(ERR_NOT_XML)
    if "\x00" in text:
        return _document_error(ERR_NOT_XML)                                       # 無 BOM 的 UTF-16／UTF-32 的 ASCII 字元間夾 NUL：拒
    decl = _ENC_DECL_RE.match(text.lstrip("\ufeff"))
    if decl is not None and decl.group(1).strip().lower() not in _UTF8_NAMES:
        return _document_error(ERR_NOT_XML)                                       # 宣告非 UTF-8 編碼（可能讓守衛看到的位元組與解析器不同）：拒
    if _DTD_RE.search(text):
        return _document_error(ERR_DTD)                                           # 在「確定是 UTF-8 的文字」上檢查：不展開任何實體、不碰外部實體
    try:
        root = _ET.fromstring(raw)
    except (_ET.ParseError, ValueError):
        return _document_error(ERR_NOT_XML)
    if _local(root.tag) != "feed":
        return _document_error(ERR_BAD_ROOT)
    entries = [e for e in root if _local(e.tag) == "entry"]
    if not entries:
        return _document_error(ERR_NO_ENTRIES)
    if len(entries) > MAX_ENTRIES:
        return _document_error(ERR_TOO_MANY)

    rows = []                                                                      # [(date|None, {col: raw_text|None})]
    seen_cols: set = set()
    seen_date_col = False
    for entry in entries:
        props = None
        for el in entry.iter():
            if _local(el.tag) == "properties":
                props = el
                break
        fields: dict = {}
        if props is not None:
            for child in props:
                name = _local(child.tag)
                if name in fields:
                    continue                                                       # 同欄位重複出現：取第一個（決定性）
                fields[name] = None if _is_null(child) else (child.text if child.text is not None else "")
        if DATE_COLUMN in fields:
            seen_date_col = True
        seen_cols.update(c for c in SERIES_COLUMNS if c in fields)
        rows.append(fields)
    if not seen_date_col:
        return _document_error(ERR_NO_DATE_COLUMN)

    out = {}
    for col in SERIES_COLUMNS:
        if col not in seen_cols:
            out[col] = (_empty_frame(), f"{ERR_SERIES_MISSING}:{col}")
            continue
        recs = []
        for fields in rows:
            recs.append((_parse_date(fields.get(DATE_COLUMN)), _parse_value(fields.get(col))))
        dated = sorted((r for r in recs if r[0] is not None), key=lambda r: r[0])   # 穩定排序：同日列保持原順序
        undated = [r for r in recs if r[0] is None]                               # 日期缺的列放最後（交給下游計入略過）
        ordered = dated + undated
        frame = pd.DataFrame({"date": pd.to_datetime([r[0] for r in ordered]), "value": pd.Series([r[1] for r in ordered], dtype="float64"),
                              "source": TREASURY_SOURCE + ":" + col, "fetched_at": stamp})
        out[col] = (frame[list(_FRAME_COLUMNS)].reset_index(drop=True), None)
    return out

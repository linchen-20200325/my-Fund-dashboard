#!/usr/bin/env python3
"""export_fund_db.py — 把 my-Fund 的重點分析資料落地成 SQLite fund.db。

供下游 2026_strategy_0719 多智能體系統讀取。「各源專案各自 export」架構(my-Fund 段)。
抽取只**呼叫既有函式或讀既有 parquet,不重算**(SSOT)。

資料分兩層(對照盤點):
* 🟢 離線層（讀 `data_cache/` parquet + `config/` json,**免 API key、免網路**）
    - `global_index`   SPX / VIX / TWII 收盤（3 個 parquet union;schema date/symbol/close）
    - `fred_macro`     FRED 9 series 長格式（date/series_id/value:DGS10/2/3MO/CPI/M2/…）
    - `fund_universe`  預設基金清單（preset_funds.json:code/name）
* 🔴 live 層（需網路 / NAS proxy;**抓不到 → Fail-Loud 略過該表 + 警告,不造假**）
    - `us_market`      連動美股收盤（fetch_yf_close;**下游 2026 讀的對齊表** date/us_stock_id/close）
    - `fx`             USDTWD 匯率（fetch_usdtwd_series;單位 rate_twd_per_usd）

（`fund_metrics`（Sharpe/回撤/NAV,calc_metrics 逐檔）為下一增量,需逐檔 NAV 抓取管線,另接。）

用法:
    FUND_DB=/volume1/data/fund.db python scripts/export_fund_db.py
    US_STOCK_IDS="NVDA,AMD,TSM" 指定要落地的連動美股。

單位鐵則(對照 CLAUDE.md §4.1):指數=點數、FRED 各異、FX 一律 rate_twd_per_usd(禁倒數)。
Fail-Loud:離線層任一表讀不到 → raise;live 層抓不到 → 略過該表 + 警告(不寫假值)。

【公開閘（scope=public；2026-12-09 客戶核准 G 的 O-b）】
fund.db 會 force-push 到公開 `data` 分支。`--scope public`（CI 即 `GITHUB_ACTIONS=true` 時的預設）
只輸出 `config/source_license.json` 登記為可公開（open_attrib／own_content 且證據欄齊）的單位；
**未登記＝排除（fail-closed）**。被排除的單位與列數寫入 `export_meta` 表與 `<db>.metadata.json`
的 `excluded_by_license`（Fail Loud；排除≠0，不補值）。表結構不變：被排除到無列的表仍建立（零列），
讓下游 `SELECT` 不因缺表而炸，但「空」會被 `empty_by_license` 明示。
`--scope local`（本機／NAS 預設）**同為 fail-closed**（GPT c7553554243：本機預設舊行為不是合法豁免）：
只落地登記簿 `local_export_status_quo_classes` 內的單位（未登記／unknown／tos_restricted／third_party_licensed 不落地、
不抓取）；被排除者同樣寫入 `export_meta`／`<db>.metadata.json`（scope=local）。
**先閘後讀（S1）**：被排除單位的 parquet 內容（close／value）不進記憶體；`rows_excluded` 只用 parquet footer 列數
或 `series_id` 欄計數（不讀價值欄）。
**全核心表為空**（global_index／fred_macro／fund_universe 皆 0 列）→ metadata `all_core_tables_empty=true`、
summary 明示、**exit code 3**（不得靜默 exit 0）。
回滾：還原本檔與 `shared/source_license.py::is_local_exportable`（單 PR revert）；無資料遷移。
"""

from __future__ import annotations

import argparse
import re
from datetime import date, datetime, timezone
import json
import os
import sqlite3
import sys
from pathlib import Path

import pandas as pd

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

from shared.source_license import allowed_columns, attribution_for, classify, expiring_soon, is_local_exportable, is_public_allowed, load_registry  # noqa: E402
_DATA_CACHE = _ROOT / "data_cache"

# 連動美股預設清單（下游 TW 標的所連動的美股;可用 env US_STOCK_IDS 覆蓋）。
_DEFAULT_US_IDS = ["NVDA", "AMD", "TSM", "AAPL", "MSFT", "SPY", "QQQ"]


def _log(msg: str) -> None:
    from infra.source_backoff import mask_text   # Actions log 公開：例外文字可能夾帶試算表 ID／URL → 一律先遮（BL-0600 同一函式）
    print(mask_text(msg), file=sys.stderr, flush=True)


def _read_parquet(name: str, cols: list[str]) -> pd.DataFrame:
    path = _DATA_CACHE / f"{name}.parquet"
    if not path.exists():
        raise RuntimeError(f"離線快取不存在:{path}（請先在 my-Fund 跑 update_macro_history）")
    df = pd.read_parquet(path)
    return df[[c for c in cols if c in df.columns]].copy()


_SCOPES = ("local", "public")
# 固定欄型別：全排除時零列表亦須保有 TEXT／DATE／REAL（pandas 3 對空欄會推成 REAL；O F-1）
_TABLE_DTYPES: dict[str, dict[str, str]] = {
    "global_index": {"date": "DATE", "symbol": "TEXT", "close": "REAL"},
    "fred_macro": {"date": "DATE", "series_id": "TEXT", "value": "REAL"},
    "fund_universe": {"code": "TEXT", "name": "TEXT"},
}


def _to_sql(df: pd.DataFrame, table: str, conn: sqlite3.Connection) -> None:
    dt = {c: t for c, t in _TABLE_DTYPES.get(table, {}).items() if c in df.columns}
    df.to_sql(table, conn, if_exists="replace", index=False, dtype=dt or None)

EXIT_ALL_EMPTY = 3   # 核心表全空：明示狀態碼，不靜默 exit 0（Fail Loud）
_ACTIVE_REG: dict | None = None   # export_all 期間使用的登記簿（測試可注入；None＝讀 config/source_license.json）


def _unit_ok(unit: str, scope: str, reg: dict) -> bool:
    """單位可否在該 scope 落地：public＝`is_public_allowed`；local＝`is_local_exportable`（皆 fail-closed）。"""
    return is_public_allowed(unit, reg) if scope == "public" else is_local_exportable(unit, reg)


def _gate(df: pd.DataFrame, table: str, key_col: str | None, scope: str,
          excluded: list[dict] | None) -> pd.DataFrame:
    """逐 key 查登記簿，只留該 scope 可落地者；被排除者記入 `excluded`（含列數）。

    scope=public：只留可公開者，並做欄級白名單投影。

    scope=local：同為 fail-closed，但可放行集合為 `local_export_status_quo_classes`，且**不做欄級投影**。
    未登記＝排除；排除不補 0、不改其餘列。
    """
    reg = _ACTIVE_REG or load_registry()
    keys = [None] if key_col is None else sorted(df[key_col].astype(str).unique())
    drop: list[str] = []
    for k in keys:
        unit = f"{table}:{'*' if k is None else k}"
        if not _unit_ok(unit, scope, reg):
            cls, why = classify(unit, reg)
            n = len(df) if k is None else int((df[key_col].astype(str) == k).sum())
            if excluded is not None:
                excluded.append({"unit": unit, "class": cls, "reason": why, "rows_excluded": n})
            drop.append("*" if k is None else k)
    if key_col is None or "*" in drop:
        out = df.iloc[0:0] if drop else df
    else:
        out = df[~df[key_col].astype(str).isin(drop)] if drop else df
    if scope == "local":
        return out
    return _project_columns(out, table, key_col, reg, excluded)


def _project_columns(df: pd.DataFrame, table: str, key_col: str | None,
                     reg: dict, excluded: list[dict] | None) -> pd.DataFrame:
    """欄級白名單投影（fail-closed）：登記簿 columns_allowed 之外的欄一律剔除並記 excluded_by_license。

    各 key 單位若白名單不一致，取交集（保守）。無列時仍依白名單投影（結構一致）。
    """
    keys = [None] if key_col is None else sorted(out_keys(df, key_col))
    wl: set[str] | None = None
    for k in keys or [None]:
        cols = allowed_columns(f"{table}:{'*' if k is None else k}", reg)
        if cols is not None:
            wl = set(cols) if wl is None else wl & set(cols)
    if wl is None:
        return df
    dropped = [c for c in df.columns if c not in wl]
    if dropped and excluded is not None:
        excluded.append({"unit": f"{table}:*", "class": "column_excluded",
                         "reason": "欄未列於 columns_allowed（未登記欄＝排除）",
                         "columns_excluded": dropped})
    return df[[c for c in df.columns if c in wl]]


def out_keys(df: pd.DataFrame, key_col: str) -> list[str]:
    return list(df[key_col].astype(str).unique()) if key_col in df.columns else []


# ── 🟢 離線層 ────────────────────────────────────────────────────────────────
def _parquet_path(name: str) -> Path:
    path = _DATA_CACHE / f"{name}.parquet"
    if not path.exists():
        raise RuntimeError(f"離線快取不存在:{path}（請先在 my-Fund 跑 update_macro_history）")
    return path


def _record_excluded(unit: str, scope: str, reg: dict, rows: int | None, excluded: list[dict] | None) -> None:
    cls, why = classify(unit, reg)
    if excluded is not None:
        excluded.append({"unit": unit, "class": cls, "reason": why, "rows_excluded": rows})


def write_global_index(conn: sqlite3.Connection, scope: str = "local",
                       excluded: list[dict] | None = None) -> int:
    """先閘後讀（S1）：被排除的 symbol 其 parquet 內容不讀；列數只取 parquet footer（`num_rows`，不讀資料頁）。"""
    import pyarrow.parquet as pq
    reg = _ACTIVE_REG or load_registry()
    frames = []
    for symbol, name in (("SPX", "spx_history"), ("VIX", "vix_history"), ("TWII", "twii_history")):
        path = _parquet_path(name)
        unit = f"global_index:{symbol}"
        if not _unit_ok(unit, scope, reg):
            _record_excluded(unit, scope, reg, int(pq.ParquetFile(path).metadata.num_rows), excluded)
            continue
        df = _read_parquet(name, ["date", "close"])
        df["symbol"] = symbol
        frames.append(df[["date", "symbol", "close"]])
    base = (pd.concat(frames, ignore_index=True) if frames
            else pd.DataFrame({"date": [], "symbol": [], "close": []}))
    out = _gate(base, "global_index", "symbol", scope, excluded)   # 已放行者再過一次閘（欄投影＋雙保險）
    _to_sql(out, "global_index", conn)
    return len(out)


def write_fred_macro(conn: sqlite3.Connection, scope: str = "local",
                     excluded: list[dict] | None = None) -> int:
    """先閘後讀（S1）：只讀 `series_id` 欄決定單位；被排除序列的 value／date 不進記憶體，列數取 series_id 計數。"""
    path = _parquet_path("fred_indicators")
    reg = _ACTIVE_REG or load_registry()
    ids = pd.read_parquet(path, columns=["series_id"])["series_id"].astype(str)
    counts = ids.value_counts()
    allowed = sorted(k for k in counts.index if _unit_ok(f"fred_macro:{k}", scope, reg))
    for k in sorted(set(counts.index) - set(allowed)):
        _record_excluded(f"fred_macro:{k}", scope, reg, int(counts[k]), excluded)
    if allowed:
        df = pd.read_parquet(path, filters=[("series_id", "in", allowed)])
        df = df[[c for c in ("date", "series_id", "value") if c in df.columns]].copy()
    else:
        df = pd.DataFrame({"date": [], "series_id": [], "value": []})
    df = _gate(df, "fred_macro", "series_id", scope, excluded)     # 欄投影＋雙保險
    _to_sql(df, "fred_macro", conn)
    return len(df)


def write_fund_universe(conn: sqlite3.Connection, scope: str = "local",
                        excluded: list[dict] | None = None) -> int:
    path = _ROOT / "config" / "preset_funds.json"
    if not path.exists():
        raise RuntimeError(f"基金清單不存在:{path}")
    funds = json.loads(path.read_text(encoding="utf-8")).get("funds", [])
    rows = [{"code": f["code"], "name": f.get("name", "")} for f in funds if f.get("code")]
    if not rows:
        raise RuntimeError("基金清單為空 → 拒絕寫空表")
    out = _gate(pd.DataFrame(rows), "fund_universe", None, scope, excluded)
    _to_sql(out, "fund_universe", conn)
    return len(out)


# ── 🔴 live 層（pure transform 抽出以利單測；抓取失敗 → 略過 + 警告） ─────────────
def _us_market_rows(s, us_stock_id: str):
    """fetch_yf_close 的 Series（date index, close）→ (date, us_stock_id, close)。"""
    if s is None or len(s) == 0:
        return None
    ser = s.dropna()
    if ser.empty:
        return None
    return pd.DataFrame({
        "date": [str(d)[:10] for d in ser.index],
        "us_stock_id": us_stock_id,
        "close": [float(v) for v in ser.values],
    })


def write_us_market(conn: sqlite3.Connection, us_ids: list[str]) -> int:
    """連動美股收盤 → us_market（下游對齊表;抓不到 → 略過 + 警告）。"""
    from repositories.macro.yf import fetch_yf_close

    frames = []
    for tk in us_ids:
        try:
            s = fetch_yf_close(tk, range_="1y")
        except Exception as exc:  # noqa: BLE001 — 單檔抓取失敗不拖垮其他（網路/proxy）
            _log(f"  us_market：{tk} 抓取失敗（{exc}）跳過")
            continue
        part = _us_market_rows(s, tk)
        if part is not None and not part.empty:
            frames.append(part)
    if not frames:
        _log("⚠️ 略過 us_market：所有連動美股皆無資料（網路 / NAS proxy?）不造假")
        return -1
    out = pd.concat(frames, ignore_index=True)
    out.to_sql("us_market", conn, if_exists="replace", index=False)
    return len(out)


def _fx_rows(df: pd.DataFrame) -> pd.DataFrame:
    """fetch_usdtwd_series 的 df → (date, usdtwd)。單位 rate_twd_per_usd。"""
    if df is None or df.empty:
        raise RuntimeError("USDTWD 序列為空")
    d = df.copy()
    d.columns = [str(c).lower() for c in d.columns]
    if "date" not in d.columns or "usdtwd" not in d.columns:
        raise RuntimeError(f"USDTWD 欄位不齊:{list(d.columns)}")
    d = d[d["usdtwd"].notna()]
    d["date"] = d["date"].astype(str).str[:10]
    return d[["date", "usdtwd"]]


def write_fx(conn: sqlite3.Connection, days: int = 180) -> int:
    """USDTWD 匯率 → fx（抓不到 → 略過 + 警告）。"""
    from repositories.hot_money_repository import fetch_usdtwd_series

    try:
        df, err = fetch_usdtwd_series(days)
    except Exception as exc:  # noqa: BLE001
        _log(f"⚠️ 略過 fx：USDTWD 抓取失敗（{exc}）")
        return -1
    if df is None or df.empty:
        _log(f"⚠️ 略過 fx：{err or '空序列'}")
        return -1
    out = _fx_rows(df)
    out.to_sql("fx", conn, if_exists="replace", index=False)
    return len(out)


# ── 主流程 ───────────────────────────────────────────────────────────────────
_DURABLE = [
    ("global_index", write_global_index),
    ("fred_macro", write_fred_macro),
    ("fund_universe", write_fund_universe),
]
# live 層單位（public 閘需先於抓取判定：未登記＝不抓、不寫）
_LIVE_UNITS = {"us_market": "us_market:*", "fx": "fx:*"}


def _meta_path(db_path: Path) -> Path:
    """metadata 側檔路徑＝`<db 檔名>.metadata.json`（與 db 同目錄）。

    ⛔ 不得叫 `metadata.json`：`--output data_cache/fund.db` 時會覆寫既有的
    `data_cache/metadata.json`（update_macro_history 的 row_count／last_error 紀錄；O 實測）。
    """
    return db_path.with_name(db_path.name + ".metadata.json")


def _attributions(conn: sqlite3.Connection, reg: dict) -> list[dict]:
    """輸出中實際存在的 open_attrib 單位的顯名資訊（顯名可測試化；目前無放行項則為空）。"""
    out, seen = [], set()
    for tbl, col in (("global_index", "symbol"), ("fred_macro", "series_id")):
        for (k,) in conn.execute(f"SELECT DISTINCT {col} FROM {tbl}"):
            a = attribution_for(f"{tbl}:{k}", reg) or attribution_for(f"{tbl}:*", reg)
            if a and a["unit"] not in seen:
                seen.add(a["unit"]); out.append(a)
    if conn.execute("SELECT COUNT(*) FROM fund_universe").fetchone()[0]:
        a = attribution_for("fund_universe:*", reg)
        if a:
            out.append(a)
    return out


# fund.db 對外 schema 版本（下游讀取端契約）。v1＝無 export_meta／metadata 側檔的舊版；
# v2＝新增 exported_at、tables_last_data_date、schema_version（本次 bump；欄名／表結構本身未改）。
SCHEMA_VERSION = 2
_DATE_TABLES = ("global_index", "fred_macro", "us_market", "fx")


def _iso_or_none(v) -> str | None:
    """只接受 ISO `YYYY-MM-DD`（可帶時間尾）且年份合理者；NaT／epoch(1970)／非 ISO／空 → None（缺≠假日期）。"""
    if v is None:
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T].*)?$", str(v).strip())
    if not m:
        return None
    try:
        d = date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        return None
    return d.isoformat() if d.year > 1970 else None


def _last_data_dates(conn: sqlite3.Connection, now: datetime | None = None) -> dict[str, str | None]:
    """各含 date 欄之表的最後資料日（YYYY-MM-DD）；表不存在／零列／無有效日 → None（缺≠0，不補值）。

    先逐值驗證再取最大：'NaT'／epoch／非 ISO 不得遮蔽真日期（字串 MAX 下 'NaT' > '2026-…'）；
    晚於匯出時刻（UTC 當日）的未來日視為不可信 → 略過。"""
    today = (now or datetime.now(timezone.utc)).date().isoformat()
    have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    out: dict[str, str | None] = {}
    for t in _DATE_TABLES:
        if t not in have or "date" not in {r[1] for r in conn.execute(f"PRAGMA table_info({t})")}:
            out[t] = None          # 表不存在或無 date 欄（如空表／他種 schema）→ 缺（None），不拋例外、不補值
            continue
        valid = [d for (v,) in conn.execute(f"SELECT DISTINCT date FROM {t}")
                 if (d := _iso_or_none(v)) is not None and d <= today]
        out[t] = max(valid) if valid else None
    return out


def _expiring_soon() -> list[dict]:
    """review_by 30 天內到期的放行單位；有就大聲：log ⚠️ 並於 Actions 輸出 `::warning::`（不阻擋匯出）。"""
    items = expiring_soon(_ACTIVE_REG or load_registry())
    for it in items:
        msg = (f"review_by 將到期：{it['unit']} 於 {it['review_by']} 到期（剩 {it['days_left']} 天）"
               "；到期後自動排除出公開 DB，請提前複核更新登記簿")
        _log(f"⚠️ {msg}")
        if os.environ.get("GITHUB_ACTIONS", "").strip().lower() == "true":
            print(f"::warning::{msg}", flush=True)
    return items


_CORE_TABLES = tuple(name for name, _ in _DURABLE)


def _all_core_empty(result: dict[str, int]) -> bool:
    """核心表（離線層三表）全為 0 列＝無任何可落地資料；缺表／缺鍵不算空（保守，不誤報）。"""
    return all(k in result and int(result[k]) == 0 for k in _CORE_TABLES)


def _write_meta(conn: sqlite3.Connection, db_path: Path, scope: str, result: dict[str, int],
                excluded: list[dict]) -> dict:
    """把授權排除結果寫進 `export_meta` 表與側檔 `<db>.metadata.json`（Fail Loud；public／local 皆寫）。"""
    meta = {
        "scope": scope,
        "tables": {k: int(v) for k, v in result.items()},
        "all_core_tables_empty": _all_core_empty(result),
        "empty_by_license": sorted(k for k, v in result.items() if v == 0
                                   and any(e["unit"].startswith(f"{k}:") for e in excluded)),
        "excluded_by_license": excluded,
        "attribution": _attributions(conn, _ACTIVE_REG or load_registry()),
        "registry": "config/source_license.json",
        "schema_version": SCHEMA_VERSION,
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tables_last_data_date": _last_data_dates(conn),
        "review_by_expiring_soon": _expiring_soon(),
    }
    pd.DataFrame([{"key": k, "value": json.dumps(v, ensure_ascii=False)}
                  for k, v in meta.items()]).to_sql("export_meta", conn, if_exists="replace", index=False)
    _meta_path(db_path).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


def export_all(db_path: Path, *, live: bool = True, us_ids: list[str] | None = None,
               scope: str = "local", registry: dict | None = None) -> dict[str, int]:
    global _ACTIVE_REG
    if scope not in _SCOPES:
        raise ValueError(f"scope 只接受 {_SCOPES}，收到 {scope!r}")
    _ACTIVE_REG = registry
    try:
        return _export_all(db_path, live=live, us_ids=us_ids, scope=scope)
    finally:
        _ACTIVE_REG = None


def _export_all(db_path: Path, *, live: bool, us_ids: list[str] | None, scope: str) -> dict[str, int]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    result: dict[str, int] = {}
    excluded: list[dict] = []
    try:
        for name, fn in _DURABLE:                 # 離線層：任一失敗即 raise（Fail-Loud）
            result[name] = fn(conn, scope, excluded)
        for name, writer in (("us_market", lambda: write_us_market(conn, us_ids or _DEFAULT_US_IDS)),
                             ("fx", lambda: write_fx(conn))):
            unit = _LIVE_UNITS[name]
            reg = _ACTIVE_REG or load_registry()
            if not _unit_ok(unit, scope, reg):
                cls, why = classify(unit, reg)
                note = "" if live else "；本次 --no-live 未執行，仍明示授權缺"
                excluded.append({"unit": unit, "class": cls, "reason": f"{why}{note}", "rows_excluded": None})
                _log(f"⛔ 略過 {name}：{scope} 閘（{cls}；{why or '未登記'}）{'' if live else '（--no-live）'}— 不抓取、不寫入")
                result[name] = -2
            elif live:
                result[name] = writer()
        for e in excluded:
            _log(f"⛔ excluded_by_license: {e['unit']} class={e['class']} "
                 f"rows_excluded={e['rows_excluded']}")
        _write_meta(conn, db_path, scope, result, excluded)
        conn.commit()
    finally:
        conn.close()
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="產生 fund.db 供多智能體系統讀取")
    parser.add_argument("--output", help="fund.db 路徑（預設 env FUND_DB 或 ./fund.db）")
    parser.add_argument("--no-live", action="store_true", help="只產離線層（不抓美股 / 匯率）")
    parser.add_argument("--scope", choices=_SCOPES,
                        help="public＝只輸出登記簿可公開單位（fail-closed）；local＝完整。"
                             "預設：GITHUB_ACTIONS=true → public，否則 local")
    args = parser.parse_args(argv)
    scope = args.scope or ("public" if os.environ.get("GITHUB_ACTIONS", "").strip().lower() == "true"
                           else "local")

    out = Path(args.output or os.environ.get("FUND_DB") or "fund.db")
    ids = [s.strip().upper() for s in os.environ.get("US_STOCK_IDS", "").split(",") if s.strip()]
    result = export_all(out, live=not args.no_live, us_ids=ids or None, scope=scope)

    print(f"✅ fund.db 已更新 → {out}（scope={scope}）")
    for name, n in result.items():
        print(f"   {name}: " + ("略過(授權閘)" if n == -2 else
                                '略過(抓不到/離線)' if n < 0 else f'{n} 列'))
    if _all_core_empty(result):
        print("⚠️ 全部核心表（global_index／fred_macro／fund_universe）皆為 0 列：沒有任何可落地的授權資料；"
              "此為「空」不是「資料為 0」（見 metadata empty_by_license／excluded_by_license）。exit 3。")
        return EXIT_ALL_EMPTY
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
    from infra.source_backoff import install_masking_excepthook   # 未捕獲例外的 traceback 也先遮罩（BL-0600 第三批）
    install_masking_excepthook()
    sys.exit(main())

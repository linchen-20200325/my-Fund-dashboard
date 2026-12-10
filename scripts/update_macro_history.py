#!/usr/bin/env python3
"""scripts/update_macro_history.py — Fund-dashboard 全球總經 FRED 歷史資料快取.

User 需求：「兩邊都可以做回測來驗證台股的總經 tab 與基金（全球的）總經 tab」+
「直接抓取資料放在資料庫，之後每周定期更新」。Sister repo my-stock-dashboard
已用 Parquet 模式做台灣指標歷史 → 本 repo 鏡像對全球 FRED.

資料流（與 stock-dashboard/update_macro_history.py 同模式）
=========================================================
data_cache/fred_indicators.parquet   ← FRED 8 series 長格式 (date, series_id, value)
data_cache/vix_history.parquet       ← VIX 日線（Yahoo ^VIX）
data_cache/spx_history.parquet       ← S&P 500 日線（^GSPC，crisis 偵測對齊用）
data_cache/twii_history.parquet      ← TWII 日線（^TWII，Phase E 全球 vs 台股對照用）
data_cache/metadata.json             ← 各表 last_updated + row_count

FRED 11 series（v19.29 從 8 → 11，補對齊 macro_score_calibration 14-factor 中可從 FRED 取的 3 項）
=====================================================================================
- DGS10 / DGS2 / DGS3MO     殖利率（日頻；YIELD_10Y2Y / YIELD_10Y3M 由分析端 spread）
- BAMLH0A0HYM2              HY 信用利差（日頻）
- M2SL                      M2 貨幣供給（月頻；YoY 由分析端算）
- WALCL                     Fed 資產負債表（週頻；變化率由分析端算）
- CPIAUCSL                  CPI（月頻；YoY 由分析端算）
- UNRATE                    失業率（月頻）
- **DTWEXBGS**              廣義美元指數（日頻，DXY proxy；月變化% 由分析端算）— v19.29 新增
- **PPIACO**                PPI 全商品（月頻；YoY 由分析端算）— v19.29 新增
- **PCOPPUSDM**             銅價 USD/m.t.（月頻；月變化% 由分析端算）— v19.29 新增
- (PMI 暫不抓——FRED NAPM 2016 停更，需 OECD/Phil Fed 多源 proxy 留 Phase B.2)
- (BREADTH 暫不抓——需 RSP/SPY 月變化自算，非單一 FRED series)

每週跑一次（與 fetch_nav_cache.py daily 錯開）
- 對每個 Parquet：讀取 last_date → 抓 [last_date+1, today] → append + dedupe → 寫回
- FRED 全球可達不需 proxy；VIX/SPX 走 proxy_helper 解海外 IP 封鎖（如可用）
- 任一資料源失敗：log 警告但不中止；metadata 記 last_error 供後續排查

CLI
===
    python scripts/update_macro_history.py             # 增量更新
    python scripts/update_macro_history.py --bootstrap # 砍掉重抓全部 35 年（初次部署用，覆蓋 1991+ 2000/2008/COVID 全熊市）
    python scripts/update_macro_history.py --years 10  # 自訂歷史長度（預設 35）
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import time
from pathlib import Path

# v18.222 風格：scripts/ 下執行也能 import repositories.*
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import requests

CACHE_DIR = Path("data_cache")
META_PATH = CACHE_DIR / "metadata.json"

# v19.223 P1-2:URL 收口 — FRED_URL 走 L1 fetcher SSOT,YF_CHART_BASE 同
from repositories.macro.fred import FRED_BASE as FRED_URL  # noqa: E402
from repositories.macro.yf import YF_CHART_BASE  # noqa: E402
from shared.restricted_sources import REASON, isolation_on as _ISOLATION_ON  # noqa: E402

# FRED series：series_id 全部走同一個抓取邏輯
FRED_SERIES_IDS: tuple = (
    "DGS10", "DGS2", "DGS3MO",
    "BAMLH0A0HYM2",
    "M2SL", "WALCL",
    "CPIAUCSL", "UNRATE",
    # v19.29 新增 — 補對齊 macro_score_calibration 14-factor 中可從 FRED 取的 3 項
    "DTWEXBGS",   # DXY proxy: Trade Weighted U.S. Dollar Index (Broad)
    "PPIACO",     # PPI All Commodities
    "PCOPPUSDM",  # Global Price of Copper, USD per Metric Ton (Monthly)
)

DATASETS = ["fred_indicators", "vix_history", "spx_history", "twii_history"]

from shared import license_units as _LC  # noqa: E402  權利閘單位對應表（單一處）
from infra.source_backoff import mask_text as _mask_text  # noqa: E402  Actions log 公開：例外文字先遮試算表 ID／URL（BL-0600 同一函式）


# ════════════════════════════════════════════════════════════════
# I/O Helpers
# ════════════════════════════════════════════════════════════════
def _load_existing(name: str) -> pd.DataFrame | None:
    path = CACHE_DIR / f"{name}.parquet"
    if not path.exists():
        return None
    try:
        return pd.read_parquet(path)
    except Exception as e:
        print(f"[{name}] 讀現有 Parquet 失敗：{type(e).__name__}: {_mask_text(_scrub_exc(e))}")
        return None


def _write_parquet(name: str, df: pd.DataFrame) -> None:
    path = CACHE_DIR / f"{name}.parquet"
    df.to_parquet(path, compression="snappy", index=False)
    print(f"[{name}] ✅ 寫入 {len(df)} rows → {path}")


def _last_date(df: pd.DataFrame | None, col: str = "date") -> _dt.date | None:
    if df is None or df.empty or col not in df.columns:
        return None
    try:
        return pd.to_datetime(df[col]).max().date()
    except Exception:
        return None


def _merge_dedupe(old: pd.DataFrame | None, new: pd.DataFrame,
                  key: list[str]) -> pd.DataFrame:
    """合併 old + new，按 key（單欄或複合欄）去重保留最新；按第一個 key 排序。"""
    if old is None or old.empty:
        out = new
    else:
        out = pd.concat([old, new], ignore_index=True)
    out = (out.drop_duplicates(subset=key, keep="last")
              .sort_values(key)
              .reset_index(drop=True))
    return out


# 2026-11-10 資安最小修補:requests 的連線類例外訊息會含完整網址(含 ?api_key=...),
# 公開 Actions 日誌不得印出。此腳本刻意不依賴 infra,故用自含小函式。
_QUERY_RE = re.compile(r"\?[^\s'\"()<>]*")
_APIKEY_RE = re.compile(r"(?i)(api_key|token|key)=[^&\s'\"()<>]*")


def _scrub_exc(e: BaseException) -> str:
    """回傳已去除網址查詢字串與 api_key= 片段的例外訊息(只供 print)。"""
    msg = str(e)
    msg = _QUERY_RE.sub("?<redacted>", msg)
    return _APIKEY_RE.sub(lambda m: f"{m.group(1)}=<redacted>", msg)


def _fetch_url_via_proxy(url: str, params: dict | None = None,
                        timeout: int = 25) -> requests.Response | None:
    """走 infra/proxy fetch_url；缺 helper 時 fallback 直連。

    fund-dashboard 的 NAS proxy 模組位置與 stock-dashboard 不同，
    這裡用 try/except 兩條路徑：infra.proxy → 直連。
    """
    try:
        from infra.proxy_helper import fetch_url  # type: ignore
        return fetch_url(url, params=params, timeout=timeout, attempts=2)
    except Exception:
        pass
    try:
        from repositories.macro_repository import fetch_url as _fu  # type: ignore
        return _fu(url, params=params, timeout=timeout)
    except Exception:
        pass
    try:
        return requests.get(url, params=params, timeout=timeout,
                            headers={"User-Agent": "Mozilla/5.0"})
    except Exception as e:
        print(f"[fetch fallback] {url[:60]} ❌ {type(e).__name__}: {_mask_text(_scrub_exc(e))}")
        return None


# ════════════════════════════════════════════════════════════════
# FRED 抓取
# ════════════════════════════════════════════════════════════════
_FRED_429_BACKOFF_SEC: tuple = (2.0, 4.0, 8.0)  # exponential backoff 重試延遲


def _fred_get_single(series_id: str, start: _dt.date, end: _dt.date,
                     api_key: str) -> pd.DataFrame:
    """抓 FRED 單一 series，回 [date, value]；空資料/錯誤回空 DataFrame。

    FRED API 全球可達不需 proxy（直連）；印 HTTP status 方便 debug。
    遇 HTTP 429 rate limit 按 _FRED_429_BACKOFF_SEC 重試 3 次。
    """
    if not api_key:
        return pd.DataFrame()
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "observation_start": start.strftime("%Y-%m-%d"),
        "observation_end": end.strftime("%Y-%m-%d"),
    }
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    for attempt, sleep_sec in enumerate((0.0,) + _FRED_429_BACKOFF_SEC):
        if sleep_sec > 0:
            print(f"[FRED/{series_id}] 429 retry {attempt}/3 — sleep {sleep_sec}s")
            time.sleep(sleep_sec)
        try:
            r = requests.get(FRED_URL, params=params, timeout=30, headers=headers)
        except Exception as e:
            print(f"[FRED/{series_id}] ❌ {type(e).__name__}: {_mask_text(_scrub_exc(e))}")
            return pd.DataFrame()
        if r.status_code == 429:
            continue  # 重試
        if r.status_code != 200:
            print(f"[FRED/{series_id}] HTTP={r.status_code} body={r.text[:200]}")
            return pd.DataFrame()
        obs = r.json().get("observations", [])
        if not obs:
            print(f"[FRED/{series_id}] 無 observations")
            return pd.DataFrame()
        df = pd.DataFrame(obs)
        df = df[df["value"] != "."].copy()
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df["date"] = pd.to_datetime(df["date"]).dt.date
        df = df.dropna(subset=["value"]).reset_index(drop=True)
        print(f"[FRED/{series_id}] ✅ {len(df)} rows ({start}~{end})")
        return df[["date", "value"]]
    print(f"[FRED/{series_id}] ❌ 429 已重試 {len(_FRED_429_BACKOFF_SEC)} 次仍失敗")
    return pd.DataFrame()


_FRED_INTER_CALL_SLEEP_SEC: float = 1.0  # 順序呼叫間隔，避免觸發 rate limit


def fetch_fred_indicators(start: _dt.date, end: _dt.date,
                          api_key: str, series_ids: tuple | None = None) -> pd.DataFrame:
    """抓所有 FRED series → 長格式 (date, series_id, value).

    任一 series 失敗：log 警告，跳過該 series 但不中止其他 series。
    series 間插 _FRED_INTER_CALL_SLEEP_SEC 秒 sleep 避免 rate limit
    （8 series × 1 秒 = +8 秒 cron 時間，可接受換抓滿全 8 series）。
    """
    frames = []
    for i, sid in enumerate(FRED_SERIES_IDS if series_ids is None else series_ids):
        if i > 0:
            time.sleep(_FRED_INTER_CALL_SLEEP_SEC)
        df = _fred_get_single(sid, start, end, api_key)
        if df.empty:
            continue
        df = df.copy()
        df["series_id"] = sid
        frames.append(df[["date", "series_id", "value"]])
    if not frames:
        return pd.DataFrame(columns=["date", "series_id", "value"])
    return pd.concat(frames, ignore_index=True)


# ════════════════════════════════════════════════════════════════
# Yahoo Finance 抓取（VIX / SPX 日線）
# ════════════════════════════════════════════════════════════════
def _yf_fetch_close(ticker: str, start: _dt.date, end: _dt.date) -> pd.DataFrame:
    """Yahoo Chart API；回 [date, close]，空資料/錯誤回空 DataFrame."""
    period1 = int(_dt.datetime.combine(start, _dt.time(0, 0)).timestamp())
    period2 = int(_dt.datetime.combine(end + _dt.timedelta(days=1),
                                       _dt.time(0, 0)).timestamp())
    url = f"{YF_CHART_BASE}/{ticker}"
    params = {"period1": period1, "period2": period2,
              "interval": "1d", "events": "history"}
    r = _fetch_url_via_proxy(url, params=params, timeout=25)
    if r is None or getattr(r, "status_code", None) != 200:
        print(f"[yf/{ticker}] HTTP={getattr(r, 'status_code', 'None')}")
        return pd.DataFrame()
    try:
        j = r.json()
        result = j["chart"]["result"][0]
        ts = result["timestamp"]
        close = result["indicators"]["quote"][0]["close"]
        df = pd.DataFrame({
            "date": [_dt.datetime.fromtimestamp(t).date() for t in ts],
            "close": close,
        })
        df = df.dropna(subset=["close"]).reset_index(drop=True)
        print(f"[yf/{ticker}] ✅ {len(df)} rows ({start}~{end})")
        return df
    except Exception as e:
        print(f"[yf/{ticker}] parse error: {type(e).__name__}: {_mask_text(_scrub_exc(e))}")
        return pd.DataFrame()


def fetch_vix_history(start: _dt.date, end: _dt.date,
                      api_key: str = "") -> pd.DataFrame:
    """VIX 日線（^VIX）。api_key 簽名為一致性保留，VIX 不需要。"""
    _ = api_key
    return _yf_fetch_close("%5EVIX", start, end)


def fetch_spx_history(start: _dt.date, end: _dt.date,
                      api_key: str = "") -> pd.DataFrame:
    """S&P 500 日線（^GSPC，用於 crisis 對齊）."""
    _ = api_key
    return _yf_fetch_close("%5EGSPC", start, end)


def fetch_twii_history(start: _dt.date, end: _dt.date,
                       api_key: str = "") -> pd.DataFrame:
    """加權指數 TWII 日線（^TWII，Phase E 全球 macro_score vs 台股對照用）."""
    _ = api_key
    return _yf_fetch_close("%5ETWII", start, end)


FETCHERS = {
    # name: (fn, needs_fred_key, dedupe_keys)
    "fred_indicators": (fetch_fred_indicators, True, ["date", "series_id"]),
    "vix_history":     (fetch_vix_history,     False, ["date"]),
    "spx_history":     (fetch_spx_history,     False, ["date"]),
    "twii_history":    (fetch_twii_history,    False, ["date"]),
}


# ════════════════════════════════════════════════════════════════
# 主流程
# ════════════════════════════════════════════════════════════════
def update_one(name: str, today: _dt.date, bootstrap: bool, years: int,
               api_key: str) -> dict:
    """單一 dataset 增量更新；回傳 metadata 片段。"""
    fn, needs_key, dedupe_keys = FETCHERS[name]
    meta = {"name": name, "last_updated": None, "row_count": 0, "last_error": None}

    if _ISOLATION_ON():
        # 受限來源隔離（GPT c7553554243）：本批 dataset 全為 FRED／Yahoo 受限來源，停止新增擷取／更新／保存。
        # 不抓、不寫 parquet；既有檔案只讀其末日期／列數作為明示（不刪不改）。缺≠0：last_error 帶原因碼。
        existing = _load_existing(name)
        last = _last_date(existing)
        meta["last_updated"] = last.isoformat() if last else None
        meta["row_count"] = len(existing) if existing is not None else 0
        meta["last_error"] = REASON
        print(f"[{name}] ⛔ {REASON}：停止擷取／更新（既有檔不動）")
        return meta

    if needs_key and not api_key:
        meta["last_error"] = "FRED_API_KEY 未設定"
        print(f"[{name}] ⏭ 跳過：{meta['last_error']}")
        return meta

    # 2026-12-10 權利閘（G1 #1435 c7573777551 §3／§4；fail-closed）：data_cache/ 為 repo 可公開路徑，
    # 落地前讀 config/source_license.json；未登記／tos_restricted／third_party_licensed／NV → 不取數、不寫檔。
    # 受限來源恢復寫入的唯一路徑＝登記簿依 GPT 裁示更新（不在此繞道）。
    verdict = _LC.check_units(_LC.macro_units(name, FRED_SERIES_IDS))
    allowed_units = [u for u, (ok, _w) in verdict.items() if ok]
    blocked = {u: w for u, (ok, w) in verdict.items() if not ok}
    if not allowed_units:
        meta["skipped_by_license"] = blocked
        meta["all_blocked_no_fetch"] = True    # 僅此情況（全擋且完全沒取數）才可沿用前版 metadata
        print(f"[{name}] ⛔ 權利閘 fail-closed：{len(blocked)} 個單位皆不得寫入公開路徑，不取數、不寫檔")
        return meta
    if blocked:   # fred 逐 series：部分放行時，被擋者明列（缺值明示，不當 0 列）
        meta["skipped_by_license"] = blocked
    existing = None if bootstrap else _load_existing(name)
    last = _last_date(existing)
    if last is None or bootstrap:
        start = today - _dt.timedelta(days=years * 365)
    else:
        start = last + _dt.timedelta(days=1)
        if start > today:
            print(f"[{name}] 已是最新（last={last}），跳過抓取")
            meta["last_updated"] = last.isoformat()
            meta["row_count"] = len(existing) if existing is not None else 0
            return meta

    print(f"[{name}] 抓 {start} ~ {today} ...")
    try:
        if name == "fred_indicators":
            new = fn(start, today, api_key, series_ids=tuple(u.split(":", 1)[1] for u in allowed_units))
        else:
            new = fn(start, today, api_key)
    except Exception as e:
        meta["last_error"] = f"{type(e).__name__}: {e}"
        print(f"[{name}] ❌ {meta['last_error']}")
        return meta

    if new.empty:
        meta["last_error"] = "抓取結果為空"
        print(f"[{name}] ⚠️ 抓取結果為空，保留現有資料")
        if existing is not None and not existing.empty:
            meta["last_updated"] = _last_date(existing).isoformat()
            meta["row_count"] = len(existing)
        return meta

    merged = _merge_dedupe(existing, new, key=dedupe_keys)
    _write_parquet(name, merged)
    meta["last_updated"] = _last_date(merged).isoformat()
    meta["row_count"] = len(merged)
    return meta


def _keep_prev_meta_if_license_skipped(meta: dict, name: str) -> dict:
    """權利閘全擋的 dataset：不把 last_updated=None／row_count=0 寫進 metadata.json（那會讓下游把「未更新」讀成「0 列」）。

    保留原 metadata 的 last_updated／row_count（**不沿用 last_error**，本次錯誤狀態以本次為準）；原本就沒有 → 明確標 "unknown"（缺值，非 0）。
    """
    # 只在「所有單位皆被擋、且本次完全沒取數」時才動；部分放行（本次有取數）的 last_error／last_updated 一律保留本次值。
    if not meta.get("all_blocked_no_fetch"):
        return meta
    prev = {}
    try:
        prev = ((json.loads(META_PATH.read_text(encoding="utf-8")) or {}).get("datasets") or {}).get(name) or {}
    except (OSError, ValueError):
        prev = {}
    if prev.get("last_updated"):
        meta["last_updated"] = prev.get("last_updated")
        meta["row_count"] = prev.get("row_count")   # last_error 不沿用前版（本次沒有錯誤也不得被前版錯誤蓋掉或洗掉）
        meta["metadata_source"] = "preserved_from_previous"
    else:
        meta["last_updated"] = "unknown"
        meta["row_count"] = "unknown"
        meta["metadata_source"] = "unknown_no_previous"
    return meta


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bootstrap", action="store_true",
                   help="砍掉重抓全部歷史（初次部署用）")
    p.add_argument("--years", type=int, default=35,
                   help="歷史長度（bootstrap / 缺檔時用，預設 35 → 1991+ 覆蓋 2000/2008/COVID 全 4 大熊市）")
    p.add_argument("--only", default=None,
                   help="只更新指定 dataset（debug 用，逗號分隔）")
    args = p.parse_args()

    CACHE_DIR.mkdir(exist_ok=True)
    today = _dt.date.today()
    api_key = os.environ.get("FRED_API_KEY", "")
    if not api_key:
        print("⚠️ FRED_API_KEY 未設定，fred_indicators 跳過（僅 VIX/SPX）")

    datasets = args.only.split(",") if args.only else DATASETS

    print(f"\n📊 update_macro_history.py 起跑（today={today}, bootstrap={args.bootstrap}）\n")
    metadata = {}
    for name in datasets:
        if name not in FETCHERS:
            print(f"[main] 未知 dataset: {name}")
            continue
        print(f"\n── {name} ──")
        metadata[name] = _keep_prev_meta_if_license_skipped(
            update_one(name, today, args.bootstrap, args.years, api_key), name)

    if metadata and all(m.get("last_error") == REASON for m in metadata.values()):
        # 全數隔離：不改寫 metadata.json（避免以隔離狀態覆蓋既有 row_count／last_error 紀錄），Fail Loud 於 log。
        print(f"\n⛔ 全部 dataset 因 {REASON} 略過；未寫入任何檔案（不刪不改存量）。")
        return 0

    # 寫 metadata.json
    payload = {
        "updated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "datasets": metadata,
    }
    META_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    print(f"\n✅ metadata 寫入 → {META_PATH}")

    err_count = sum(1 for m in metadata.values() if m.get("last_error"))
    if err_count:
        print(f"⚠️ {err_count}/{len(metadata)} dataset 有錯誤，請查上方 log")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
    from infra.source_backoff import install_masking_excepthook   # 未捕獲例外的 traceback 也先遮罩（BL-0600 第三批）
    install_masking_excepthook()
    sys.exit(main())

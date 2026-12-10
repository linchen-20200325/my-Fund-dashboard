"""repositories/fund/fx_and_main.py — v19.200 P1-5 fetch_fund_by_* + FX/NAV helper。

從 fund_repository 主檔抽出(原 line 4547-5117):
- fetch_fund_by_key / fetch_fund_by_code
- get_latest_fx / _clear_fx_cache / diagnose_fx_sources / get_latest_nav
(v19.242 R10:fetch_fund_structure + _parse_pct_table dead chain 退役 0 production caller)
"""
from __future__ import annotations

import pandas as pd

from infra.cache import (  # noqa: F401
    _ttl_cache, register_cache, _CACHE_DIR, _FUND_SNAPSHOT, _cache_path,
    _cache_load_nav, _cache_save_nav, _cache_load_div, _cache_save_div,
    _cache_load_meta, _cache_save_meta,
)
from shared.fred_series import FRED_CHF_USD, FRED_CNH_USD, FRED_EUR_USD, FRED_JPY_USD
from shared.ttls import TTL_5MIN
from fund_fetcher import (  # noqa: F401
    safe_float, fetch_url_with_retry, is_valid_moneydj_page,
    HDR, HDR_JSON, PORTAL_CFG, TCB_BASE, _INSURANCE_SUBDOMAIN_HINTS,
    normalize_result_state, merge_non_empty, classify_fetch_status,
)
from infra.proxy import _proxies, _ssl_verify  # noqa: F401
# v3 憲法 §02 跨呼叫來源退避(L1 → L0,下行 import,不違 §8.2)。
# 只有本檔**不走 fetch_url** 的兩段(er-api / Frankfurter)需要手動接；
# 走 fetch_url 的來源(Yahoo via fetch_yf_close、FRED)已在 infra.proxy 內自動涵蓋。
# ⚠️ `diagnose_fx_sources` **刻意不接** —— 那是 Tab5 逐源診斷，
# 使用者按下去就是要知道「現在真的打得通嗎」，被退避跳過會給出誤導的診斷結果。
from infra import source_backoff as _sb_fx
# v19.240 R8 EX-L1ORCH-1 退役:calc_metrics + perf 注入 + reconcile 業務邏輯已上提
# 至 services.fund_service.finalize_fund_metrics + L2 enriched wrapper
# (fetch_fund_by_key_enriched)。本層只回 raw result(無 metrics key,caller 走 L2
# wrapper 才會 enrich)。

from repositories.fund.sources import *  # noqa: F401, F403
from repositories.fund.nav_metrics import *  # noqa: F401, F403


# ════════════════════════════════════════════════════════════
def fetch_fund_by_key(full_key: str, fund_name: str = "",
                      portal: str = "", source: str = "",
                      manual_nav_csv: str = "") -> dict:
    """用已知的 full_key 取完整分析資料"""
    result = dict(
        full_key=full_key, fund_name=fund_name, portal=portal,
        series=None, dividends=[], metrics={}, error=None,
    )
    # 先嘗試鉅亨網（Colab 友善），再 MoneyDJ
    s = pd.Series(dtype=float)
    if (source == 'cnyes') or (len(full_key) < 8 and '-' not in full_key):
        s = fetch_nav_cnyes(full_key)
    if len(s) < 20:
        s = fetch_nav(full_key, portal)
    if len(s) < 20 and manual_nav_csv.strip():
        rows = []
        for line in manual_nav_csv.strip().split("\n"):
            parts = line.strip().split(",")
            if len(parts) >= 2:
                try: rows.append((pd.to_datetime(parts[0].strip()),float(parts[1].strip())))
                except (ValueError, TypeError, AttributeError, IndexError, KeyError): pass  # smoke-allow-pass — parse best-effort,row invalid skip
        if len(rows) >= 20:
            s = pd.Series({r[0]:r[1] for r in rows}).sort_index()
    # 配息：cnyes 或 MoneyDJ
    if (source == 'cnyes') and len(full_key) < 8:
        divs = fetch_div_cnyes(full_key) if len(s) >= 5 else []
    else:
        divs = fetch_div(full_key, portal) if len(s) >= 5 else []
    if not divs and len(s) >= 5:
        divs = fetch_div(full_key, portal)
    if len(s) >= 20:
        result["series"]    = s
        result["dividends"] = divs
        # v19.240 R8 EX-L1ORCH-1 退役:metrics + perf 注入由 L2
        # services.fund_service.fetch_fund_by_key_enriched 統一處理。
        # F-PROV-1 phase 17 v19.103 — provenance(orchestrator-level;若 series 已有 attrs.source 則記錄)
        _s_src = s.attrs.get("source") if hasattr(s, "attrs") else None
        result["nav_source_used"] = _s_src or "unknown"
        result["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
    else:
        result["error"] = f"{full_key} 只取到 {len(s)} 筆淨值（需≥20）"
    return result


# 保留相容性（舊 main.py 呼叫）
def fetch_fund_by_code(insurance_code: str, gemini_key: str = "",
                       manual_full_key: str = "",
                       manual_nav_csv: str = "") -> dict:
    """相容舊介面：直接用 insurance_code 當 full_key

    Provenance(C2 v19.208 F-PROV-1):pass-through fetch_fund_by_key,結果
    dict 已含 'source' + 'nav_source_used' + 'fetched_at'(§2.2 schema-additive)。
    """
    key = manual_full_key.strip().upper() if manual_full_key.strip() else insurance_code.strip().upper()
    return fetch_fund_by_key(key, manual_nav_csv=manual_nav_csv)






# ════════════════════════════════════════════════════════════
# v11.0 B-9b-6：Universal Ledger: get_latest_fx / get_latest_nav (yfinance auto-FX/NAV)
# ════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════════
# Universal Ledger v1.0 — auto FX / NAV (yfinance 為主，舊來源 fallback)
# 對外契約：
#   get_latest_fx("USDTWD=X") -> float | None
#   get_latest_nav("VWO")     -> float | None
# ══════════════════════════════════════════════════════════════════════

# 匯率快取（現行行為）：手動字典，key＝(幣對, API key)，value＝(存入時間, rate, as_of, source)，TTL 見 `_FX_CACHE_TTL`。
# - 只快取「通過新鮮度上限的正值」：None（取數失敗）與 stale（報價日超過容忍，BL-0304）都不入快取，下次仍重試；
#   原因：@_ttl_cache 曾把早一次失敗的 None 鎖 5 分鐘，使 Tab2 顯示「暫無」（v18.275，Tab5 診斷證實 Yahoo／er-api 實際可取）。
# - 快取命中時仍重新套新鮮度上限（項目在 TTL 內跨過容忍天數即回 stale）。
_FX_CACHE: dict[tuple[str, str], tuple] = {}
_FX_CACHE_TTL = 300.0


class _FxCacheProxy:
    """v19.201 P2-6:把 `_FX_CACHE` raw dict 包裝為符合 `_CACHE_REGISTRY` 介面的 proxy。

    既保留 v18.275 positive-only 設計(None 不入 cache 避免 poisoning)又能受
    `clear_all_caches()` 一鍵清(過去 `_FX_CACHE` 漏網,只能個別呼叫 `_clear_fx_cache()`)。
    """
    __name__ = "_FX_CACHE"

    @staticmethod
    def cache_clear() -> None:
        _FX_CACHE.clear()

    @staticmethod
    def cache_info() -> dict:
        # 2026-08-31 欄位契約(infra.cache.CACHE_INFO_REQUIRED_KEYS):
        # entry 數的正式欄位名是 `size`;`currsize` 降為向後相容別名,保留不刪
        # (**有意識的更正,不是漏刪**;決策者:資料與計算組)。理由見 infra/cache.py
        # 的「cache_info() 欄位契約」段。
        # ⚠️ 本列**刻意不給** hits/misses/uncached_fail —— 這是個 raw dict 包裝,
        # 沒有攔截呼叫,命中率**不適用**。缺席即「不適用」,填 0 會是假數字(§1)。
        return {"name": "_FX_CACHE", "size": len(_FX_CACHE),
                "currsize": len(_FX_CACHE), "ttl": _FX_CACHE_TTL}


register_cache(_FxCacheProxy())


def _iso_date(v) -> "str | None":
    """各來源的報價日 → ISO `YYYY-MM-DD`；無法解析 → None（不猜日期）。

    吃 pandas Timestamp／datetime／date／'YYYY-MM-DD…' 字串；tz-aware 者取**其自身時區的日曆日**（不換算時區，
    以來源宣告為準）。
    """
    try:
        if v is None:
            return None
        import pandas as _pd
        if _pd.isna(v):      # NaT／NaN／pd.NA：不是日期 → None（避免 NaT.isoformat()＝"NaT" 字串）
            return None
        if hasattr(v, "date") and callable(v.date):
            d = v.date()
            return d.isoformat() if hasattr(d, "isoformat") else None
        t = str(v).strip()[:10]
        import datetime as _dtm
        return _dtm.date.fromisoformat(t).isoformat()
    except Exception:
        return None


def _series_last_date(s) -> "str | None":
    """序列最後一筆非 NaN 的日期（ISO）；失敗 → None。"""
    try:
        return _iso_date(s.dropna().index[-1])
    except Exception:
        return None


def _erapi_asof(payload) -> "str | None":
    """open.er-api 的 `time_last_update_utc`（如 'Wed, 10 Dec 2026 00:00:01 +0000'）→ 其宣告的 UTC 日期；失敗 → None。"""
    try:
        from email.utils import parsedate_to_datetime
        _raw = (payload or {}).get("time_last_update_utc")
        return parsedate_to_datetime(_raw).date().isoformat() if _raw else None
    except Exception:
        return None


def get_latest_fx(currency_pair: str, fred_api_key: str = "") -> "float | None":
    """抓最新匯率——數值包裝（簽名、回傳型別 `float | None` 不變）；as_of／來源請用 `get_latest_fx_with_meta`。

    回 None 的情況：幣對不完整、全部來源失敗，**以及（BL-0304 新增）所有可用來源的報價日都超過日頻容忍天數**
    （`shared.ffill_bounds.FREQ_TOLERANCE_DAYS["daily"]`）——過期報價不當現值。呼叫端需以 `is None` 判斷。"""
    return get_latest_fx_with_meta(currency_pair, fred_api_key)[0]


def _fx_today():
    """台灣日期的今天（獨立函式以便測試固定時鐘）。"""
    from repositories.fund.nav_metrics import _tw_today
    return _tw_today()


def _apply_fx_freshness_cap(rate, as_of, source):
    """BL-0304：報價日距今超過 `shared.ffill_bounds` 日頻容忍天數 → 不當現值（rate→None，as_of／source 保留供呈現 stale）。

    - 容忍天數＝`FREQ_TOLERANCE_DAYS["daily"]`（既有口徑，不新增常數）。
    - as_of 未知（None／無法解析）→ 無從判斷，維持原值（Missing≠0：不以猜測推翻來源數值）。
    - as_of 在未來 → 不視為過期（時區／來源宣告差異），維持原值。
    """
    if rate is None or not as_of:
        return (rate, as_of, source)
    try:
        import datetime as _d
        from shared.ffill_bounds import FREQ_TOLERANCE_DAYS
        _age = (_fx_today() - _d.date.fromisoformat(str(as_of)[:10])).days
    except Exception:
        return (rate, as_of, source)
    if _age > FREQ_TOLERANCE_DAYS["daily"]:
        print(f"[get_latest_fx] ⛔ 報價日 {as_of} 距今 {_age} 天 > 容忍 {FREQ_TOLERANCE_DAYS['daily']} 天"
              f"（{source}）→ 不當現值（stale）")
        return (None, as_of, source)
    return (rate, as_of, source)


def get_latest_fx_with_meta(currency_pair: str, fred_api_key: str = "") -> "tuple[float | None, str | None, str | None]":
    """抓最新匯率（v18.275 精簡版）；回 `(rate, as_of, source)`——**資料層單一權威實作**。

    - `as_of`：來源報價日，ISO `YYYY-MM-DD`（非抓取時間；解析失敗 → None，數值照回、不猜日期）。
      Yahoo＝序列最後一筆日期；FRED＝df 末列日期；open.er-api＝`time_last_update_utc`（RFC 1123，**取其宣告的 UTC 日期**，
      不另換時區）；Frankfurter＝`date`。
    - **新鮮度上限（BL-0304）**：`as_of` 距今 > `FREQ_TOLERANCE_DAYS["daily"]`（5 天）→ `rate=None`、`as_of`／`source` 保留（stale，不當現值）。
    - `source`：`yahoo_chart`／`fred:<SERIES_ID>`／`open.er-api`／`frankfurter`；全敗 → `(None, None, None)`。

    Chain：
        TWD pair (USDTWD / EURTWD / JPYTWD ...): Yahoo → open.er-api（兩個都實測可用）
        非 TWD pair (EURUSD / JPYEUR ...): Yahoo → FRED DEX* → open.er-api → Frankfurter

    User 反饋 v18.273 後 FRED DEXTWUS 已停發、Frankfurter ECB 無 TWD 報價，
    對主流 USD/TWD 場景全是 dead path。本版本對 TWD pair 直接跳過 FRED / Frankfurter
    （也呼應 user「移除無法用的連線，只保留能用的」）。

    None poisoning 防護：positive-only 手動快取。

    Args:
        currency_pair: 例 "USDTWD=X" 或 "USDTWD"（補 =X）
        fred_api_key: FRED API key（給非 TWD pair fallback 用）

    Returns:
        rate (float > 0) 或 None；None 不會被快取。
    """
    import time as _t_fx
    _NONE = (None, None, None)
    if not currency_pair:
        return _NONE
    pair = str(currency_pair).strip().upper()
    if not pair.endswith("=X"):
        pair = pair + "=X"
    # 2026-10-10 客戶裁示(未知幣別 ≠ USD):呼叫端以 f"{ccy}TWD" 組幣對時 ccy 為空
    # → 只剩 "TWD=X",而 Yahoo 慣例 `TWD=X` 是 USD/TWD —— 會靜默拿到美元匯率。
    # 不足 6 碼的幣對一律視為「幣別未知」:不查匯率,回 None(fail closed)。
    if len(pair.replace("=X", "")) < 6:
        print(f"[get_latest_fx] ⛔ 幣對 {currency_pair!r} 不完整(幣別未知)→ 不查匯率")
        return _NONE

    # positive-only cache 查詢
    _cache_key = (pair, fred_api_key or "")
    _hit = _FX_CACHE.get(_cache_key)
    if _hit and (_t_fx.time() - _hit[0]) < _FX_CACHE_TTL:
        return _apply_fx_freshness_cap(
            _hit[1], _hit[2] if len(_hit) > 2 else None, _hit[3] if len(_hit) > 3 else None)

    # 解 ccy_base / ccy_quote：前 3 / 後 3 碼
    _stripped = pair.replace("=X", "")
    _ccy_base = _stripped[:3] if len(_stripped) >= 6 else _stripped
    _ccy_quote = _stripped[3:] if len(_stripped) >= 6 else ""
    _is_twd = "TWD" in (_ccy_base, _ccy_quote)

    _stale: list = []   # BL-0304：被新鮮度上限擋下的候選 (as_of, source)；鏈上有更新的來源仍會往下試

    def _store(rate: float, as_of: "str | None" = None, source: "str | None" = None):
        """逐候選套新鮮度上限：新鮮 → 入快取並回 (rate, as_of, source)；stale → 記下並回 None（呼叫端續試下一來源）。"""
        _r = _apply_fx_freshness_cap(rate, as_of, source)
        if _r[0] is None:
            _stale.append((as_of, source))
            return None
        _FX_CACHE[_cache_key] = (_t_fx.time(), rate, as_of, source)
        return _r

    # 1. Yahoo Chart API (走 NAS proxy via fetch_yf_close 既有路徑)
    try:
        from repositories.macro_repository import fetch_yf_close as _yf_close
        _s = _yf_close(pair, range_="5d", interval="1d")
        if _s is not None and not _s.empty:
            v = float(_s.dropna().iloc[-1])
            if v > 0:
                _fresh = _store(v, _series_last_date(_s), "yahoo_chart")
                if _fresh:
                    return _fresh
    except Exception as _e:
        print(f"[get_latest_fx] Yahoo {pair}: {_e}")

    # 2. FRED DEX* — 只跑非 TWD pair（DEXTWUS 已停發，所有 TWD 終點都死了）
    if (not _is_twd) and fred_api_key:
        _FRED_FX_MAP = {
            ("JPY", "USD"): (FRED_JPY_USD, False),
            ("CHF", "USD"): (FRED_CHF_USD, False),
            ("CNH", "USD"): (FRED_CNH_USD, False),
            ("CNY", "USD"): (FRED_CNH_USD, False),
            ("EUR", "USD"): (FRED_EUR_USD, "inv"),  # series 是 USD per EUR
        }
        _spec = _FRED_FX_MAP.get((_ccy_base, _ccy_quote))
        if _spec:
            _series_id, _mode = _spec
            try:
                from repositories.macro_repository import fetch_fred as _fred
                _df = _fred(_series_id, fred_api_key, n=10)
                if _df is not None and not _df.empty:
                    _val = float(_df.iloc[-1]["value"])
                    if _val > 0:
                        _fred_asof = _iso_date(_df.iloc[-1].get("date")) if hasattr(_df.iloc[-1], "get") else None
                        if _mode == "inv":
                            _fresh = _store(1.0 / _val, _fred_asof, f"fred:{_series_id}")
                        else:
                            _fresh = _store(_val, _fred_asof, f"fred:{_series_id}")
                        if _fresh:
                            return _fresh
            except Exception as _e:
                print(f"[get_latest_fx] FRED {_series_id}: {_e}")

    # 3. open.er-api.com (TWD pair 與其他 pair 都支援，免 auth)
    import requests as _req_fx
    try:
        from infra.proxy import get_proxy_config as _gp_fx
        _proxies_fx = _gp_fx() or {}
    except Exception:
        _proxies_fx = {}

    # v3 憲法 §02:本段(與下面 Frankfurter 段)v18.273 起**刻意不走** `fetch_url`
    # (直打 proxy,同 sidebar 測試 path),所以拿不到 `fetch_url` 內建的退避 ——
    # 這裡手動接上同一套跨呼叫冷卻。`get_latest_fx` 是「T7 每 fund render 一次」的
    # 高頻路徑,少了退避就是憲法點名的「連續轟炸來源」。
    # ⚠️ 與 v18.275 positive-only `_FX_CACHE` **不衝突**:那個防的是「失敗值被快取成
    # 假答案」,本段只記「這個 host 何時可以再試」,**不存任何 rate**;冷卻期內走的是
    # `continue 到下一個來源`,與「打了但失敗」逐字相同(理由全文見 shared/backoff_policy.py)。
    _ERAPI_URL = f"https://open.er-api.com/v6/latest/{_ccy_base}"
    _erapi_key = _sb_fx.source_key(_ERAPI_URL)
    if _ccy_base and _ccy_quote and _ccy_base != _ccy_quote and \
            not _sb_fx.should_skip(_erapi_key)[0]:
        try:
            _r = _req_fx.get(
                _ERAPI_URL,
                proxies=_proxies_fx, timeout=15, verify=False,
            )
            if _r.status_code == 200:
                _d = _r.json()
                if _d.get("result") == "success":
                    _v = float(_d.get("rates", {}).get(_ccy_quote, 0) or 0)
                    if _v > 0:
                        _sb_fx.record_success(_erapi_key)
                        _fresh = _store(_v, _erapi_asof(_d), "open.er-api")
                        if _fresh:
                            return _fresh
                # HTTP 200 但 payload 不可用 → 來源活著,不是來源的錯,**不退避**
                # (同 404 的道理:再打一次可能就好了,退避只會把資料藏起來)
            else:
                _sb_fx.record_failure(_erapi_key,
                                      _sb_fx.kind_for_status(_r.status_code))
        except Exception as _e:
            print(f"[get_latest_fx] open.er-api {_ccy_base}: {_e}")
            _sb_fx.record_failure(_erapi_key, "unreachable")

    # 4. Frankfurter (ECB) — 非 TWD pair 才用（ECB 沒有 TWD）
    _FRANK_URL = "https://api.frankfurter.app/latest"
    _frank_key = _sb_fx.source_key(_FRANK_URL)
    if (not _is_twd) and _ccy_base and _ccy_quote and _ccy_base != _ccy_quote and \
            not _sb_fx.should_skip(_frank_key)[0]:
        try:
            _r = _req_fx.get(
                _FRANK_URL,
                params={"from": _ccy_base, "to": _ccy_quote},
                proxies=_proxies_fx, timeout=15, verify=False,
            )
            if _r.status_code == 200:
                _d = _r.json()
                _v = float(_d.get("rates", {}).get(_ccy_quote, 0) or 0)
                if _v > 0:
                    _sb_fx.record_success(_frank_key)
                    _fresh = _store(_v, _iso_date(_d.get("date")), "frankfurter")
                    if _fresh:
                        return _fresh
            else:
                _sb_fx.record_failure(_frank_key,
                                      _sb_fx.kind_for_status(_r.status_code))
        except Exception as _e:
            print(f"[get_latest_fx] Frankfurter {_ccy_base}/{_ccy_quote}: {_e}")
            _sb_fx.record_failure(_frank_key, "unreachable")
    if _stale:   # 全部候選皆 stale：回最新的 stale 報價日／來源，rate=None（不當現值、不入快取）
        _best = max(_stale, key=lambda t: t[0] or "")
        return (None, _best[0], _best[1])
    # 注意：None 不入 cache → 下次仍會 retry（v18.275 positive-only，未被退避推翻：
    # 退避不存值，chain 全敗仍是誠實的 None，§1 Fail Loud 不變）
    return _NONE


def _clear_fx_cache() -> None:
    """測試 / 強制刷新用：清空 positive-only cache。"""
    _FX_CACHE.clear()


def diagnose_fx_sources(currency_pair: str, fred_api_key: str = "") -> dict:
    """逐一試 FX 來源，回傳每個 source 的狀態（給 Tab5 資料診斷用）。

    v18.275 改動：對 TWD pair 只回傳 Yahoo + er_api（FRED DEXTWUS 停發 / ECB 無 TWD，
    對 TWD pair 兩個都是 dead path）— user 反饋「移除無法用的連線，只保留能用的」。

    Returns:
        dict — 各 source 一個 key（TWD pair 只含 yahoo + er_api；其他 pair 含 4 個）。
        每個 value 為 dict: {ok: bool, rate: float|None, error: str|None, note: str}
    """
    if not currency_pair:
        return {}
    pair = str(currency_pair).strip().upper()
    if not pair.endswith("=X"):
        pair = pair + "=X"
    _stripped = pair.replace("=X", "")
    _ccy_base = _stripped[:3] if len(_stripped) >= 6 else _stripped
    _ccy_quote = _stripped[3:] if len(_stripped) >= 6 else ""
    _is_twd = "TWD" in (_ccy_base, _ccy_quote)

    out: dict = {
        "yahoo":       {"ok": False, "rate": None, "error": None, "note": "Yahoo Chart API + NAS proxy"},
        "er_api":      {"ok": False, "rate": None, "error": None, "note": "open.er-api.com（免 auth，支援 150+ 幣別含 TWD）"},
    }
    if not _is_twd:
        out["fred"] = {"ok": False, "rate": None, "error": None, "note": "FRED DEX* series"}
        out["frankfurter"] = {"ok": False, "rate": None, "error": None, "note": "Frankfurter ECB"}

    # 1. Yahoo
    try:
        from repositories.macro_repository import fetch_yf_close as _yf_close
        _s = _yf_close(pair, range_="5d", interval="1d")
        if _s is not None and not _s.empty:
            v = float(_s.dropna().iloc[-1])
            if v > 0:
                out["yahoo"]["ok"] = True
                out["yahoo"]["rate"] = v
            else:
                out["yahoo"]["error"] = "series 空或值 ≤ 0"
        else:
            out["yahoo"]["error"] = "Yahoo Chart API 回空 series"
    except Exception as e:
        out["yahoo"]["error"] = str(e)[:80]

    # 2. FRED (僅非 TWD pair；TWD pair 不顯示此欄)
    if "fred" in out:
        if not fred_api_key:
            out["fred"]["error"] = "未設定 FRED_API_KEY"
        else:
            _FRED_FX_MAP = {
                ("JPY", "USD"): FRED_JPY_USD,
                ("CHF", "USD"): FRED_CHF_USD,
                ("CNH", "USD"): FRED_CNH_USD,
                ("CNY", "USD"): FRED_CNH_USD,
                ("EUR", "USD"): FRED_EUR_USD,
            }
            _series_id = _FRED_FX_MAP.get((_ccy_base, _ccy_quote))
            if not _series_id:
                out["fred"]["error"] = f"{_ccy_base}/{_ccy_quote} 未在 FRED FX map"
            else:
                try:
                    from repositories.macro_repository import fetch_fred as _fred
                    _df = _fred(_series_id, fred_api_key, n=10)
                    if _df is None or _df.empty:
                        out["fred"]["error"] = f"FRED {_series_id} 回空"
                    else:
                        out["fred"]["ok"] = True
                        out["fred"]["rate"] = float(_df.iloc[-1]["value"])
                except Exception as e:
                    out["fred"]["error"] = str(e)[:80]

    # v18.273: er-api / Frankfurter 改用 requests.get 直連 proxy（同 sidebar 測試 path）
    import requests as _req_dx
    try:
        from infra.proxy import get_proxy_config as _gp_dx
        _proxies_dx = _gp_dx() or {}
    except Exception:
        _proxies_dx = {}

    # 3. open.er-api.com
    if not _ccy_base or not _ccy_quote or _ccy_base == _ccy_quote:
        out["er_api"]["error"] = "pair 解析失敗"
    else:
        try:
            _r = _req_dx.get(
                f"https://open.er-api.com/v6/latest/{_ccy_base}",
                proxies=_proxies_dx, timeout=15, verify=False,
            )
            if _r.status_code != 200:
                out["er_api"]["error"] = f"HTTP {_r.status_code}"
            else:
                _d = _r.json()
                if _d.get("result") != "success":
                    out["er_api"]["error"] = f"API 回 result={_d.get('result')}"
                else:
                    _v = float(_d.get("rates", {}).get(_ccy_quote, 0) or 0)
                    if _v > 0:
                        out["er_api"]["ok"] = True
                        out["er_api"]["rate"] = _v
                    else:
                        out["er_api"]["error"] = f"{_ccy_quote} 不在 rates 或值為 0"
        except Exception as e:
            out["er_api"]["error"] = str(e)[:80]

    # 4. Frankfurter (僅非 TWD pair；TWD pair 不顯示此欄)
    if "frankfurter" in out:
        if not _ccy_base or not _ccy_quote:
            out["frankfurter"]["error"] = "pair 解析失敗"
        else:
            try:
                _r = _req_dx.get(
                    "https://api.frankfurter.app/latest",
                    params={"from": _ccy_base, "to": _ccy_quote},
                    proxies=_proxies_dx, timeout=15, verify=False,
                )
                if _r.status_code != 200:
                    out["frankfurter"]["error"] = f"HTTP {_r.status_code}"
                else:
                    _d = _r.json()
                    _v = float(_d.get("rates", {}).get(_ccy_quote, 0) or 0)
                    if _v > 0:
                        out["frankfurter"]["ok"] = True
                        out["frankfurter"]["rate"] = _v
                    else:
                        out["frankfurter"]["error"] = f"{_ccy_quote} 不在 rates 或值為 0"
            except Exception as e:
                out["frankfurter"]["error"] = str(e)[:80]

    return out


def _latest_nav_ccy_ok(code: str, s, expected_ccy: str, step: str,
                       non_native: bool) -> bool:
    """`get_latest_nav` 單一來源結果的幣別守門(2026-10-10 第五輪複驗必修 (b))。

    依序列自己的出處(`attrs["source"]`)判定是不是**非原生報價**
    (SSOT:`fund_orchestration._NAV_NON_NATIVE_PREFIXES`,Yahoo 代碼 / `{secId}.F` /
    晨星 / AlphaVantage):
      - `non_native=True`(呼叫端依來源**構造**即知是非原生:Yahoo 代碼、`{secId}.F`、
        晨星)→ 不論 attrs 一律回驗 —— 防 `attrs` 在快取 / 複製中掉失而被誤判成原生;
      - 原生來源 → 放行(不回驗;分類與其限制見該常數註解);
      - 非原生 → `shared.data_quality.assess_nav_series_swap`,**只有 match 放行**;
        幣別未知(任一邊)或不一致 → 拒用這個值(fail closed,不換算、不估值)。
    判定本身失敗 → 拒用(§1:判不出來不得靜默放行)。
    """
    try:
        from repositories.fund.fund_orchestration import _NAV_NON_NATIVE_PREFIXES
        from shared.data_quality import assess_nav_series_swap, nav_series_currency
        _prov = str((getattr(s, "attrs", None) or {}).get("source") or "")
        if not (non_native or _prov.startswith(_NAV_NON_NATIVE_PREFIXES)):
            return True
        _v = assess_nav_series_swap(expected_ccy=expected_ccy,
                                    candidate_ccy=nav_series_currency(s),
                                    candidate_source=_prov)
    except Exception as _ge:  # noqa: BLE001 — 判定壞掉 → 不放行
        print(f"[get_latest_nav/{step}] ⛔ {code}: 幣別判定失敗,不採用:"
              f"{type(_ge).__name__}: {_ge}")
        return False
    if not _v["safe"]:
        print(f"[get_latest_nav/{step}] ⛔ {code}: 不採用 —— {_v['reason']}")
        return False
    return True


def _latest_nav_expected_ccy(code: str) -> str:
    """`get_latest_nav` 呼叫端沒給預期幣別時,L1 自己判:~~選股池使用者幣別 →~~ 晨星硬編表。

    沿用 `fund_orchestration._span_extend_expected_ccy`(不帶宣告值 → 只剩晨星硬編表)。
    2026-10-10 客戶裁示 C1-3:選股池幣別不算可信證據,不再作為預期幣別。⚠️ L1 讀不到客戶 Sheet 上的幣別(已登記待裁示事項),故 Sheet 與選股池 /
    硬編表不一致時,本層偵測不到。判定失敗 → `""`(未知 → 非原生來源一律拒用)。
    """
    try:
        from repositories.fund.fund_orchestration import _span_extend_expected_ccy
        return _span_extend_expected_ccy(code)
    except Exception as _ee:  # noqa: BLE001
        print(f"[get_latest_nav] {code}: 預期幣別判定失敗 → 未知:"
              f"{type(_ee).__name__}: {_ee}")
        return ""


def get_latest_nav(fund_ticker: str, expected_ccy: "str | None" = None) -> "float | None":
    """抓基金最新淨值——數值相容包裝（簽名、回傳型別、None 語意與舊版相同）；as_of／來源請用 `get_latest_nav_with_meta`。"""
    return get_latest_nav_with_meta(fund_ticker, expected_ccy)[0]   # 只有 meta 層一份快取（TTL 5 分鐘），包裝層不另設快取


# 相容：舊呼叫端／測試對 get_latest_nav 呼叫 cache_clear → 轉清唯一那份快取
get_latest_nav.cache_clear = lambda: get_latest_nav_with_meta.cache_clear()


@register_cache
@_ttl_cache(ttl_sec=TTL_5MIN, maxsize=128)   # v18.58: T7 每 fund render 一次（唯一一層快取）
def get_latest_nav_with_meta(fund_ticker: str, expected_ccy: "str | None" = None) -> "tuple[float | None, str | None, str | None]":
    """抓基金最新淨值，回 `(nav, as_of, source)`——**資料層單一權威實作**。

    `as_of`：來源序列最後一筆的日期（ISO `YYYY-MM-DD`，非抓取時間；解析失敗 → None，數值照回、不猜日期）。
    `source`：實際命中層 `yahoo_chart`／`yahoo_finance`／`cnyes`／`morningstar`；全敗 → `(None, None, None)`。

    抓基金最新淨值。yfinance 為主，本檔既有 Morningstar / Cnyes 來源 fallback。

    回傳：最新淨值 (float)，全部失敗回 None。呼叫端不得自行偽造。

    2026-10-10 第五輪複驗必修 (b)(客戶裁示 Q4:跨來源 NAV 遇幣別未知 / 衝突 fail closed):
    本函式直接用於 T7 市值與 fee_deduction,而 Yahoo 代碼、`{secId}.F`、晨星都可能不是
    基金的計價幣別。非原生報價來源的值須與預期幣別一致(match)才採用,否則換下一個來源;
    全部不採用 → None(呼叫端既有「抓不到」路徑)。
    `expected_ccy`:呼叫端已確認的計價幣別;`None` → L1 自行判定(`_latest_nav_expected_ccy`);
    `""` → 呼叫端明示未知 / 衝突 → 非原生來源一律不採用。
    """
    _NONE = (None, None, None)
    if not fund_ticker:
        return _NONE
    code = str(fund_ticker).strip().upper()
    _exp = (_latest_nav_expected_ccy(code) if expected_ccy is None
            else str(expected_ccy or "").strip().upper())

    # 1) [Auto-Fixed v18.201] Yahoo Chart REST API + NAS proxy（取代直連 yfinance，
    #    避免 Cloud IP 403/限流）；lazy import 避免循環依賴。
    try:
        from repositories.macro_repository import fetch_yf_close as _yf_close
        _s = _yf_close(code, range_="5d", interval="1d")
        if (_s is not None and not _s.empty
                and _latest_nav_ccy_ok(code, _s, _exp, "yf", True)):
            v = float(_s.dropna().iloc[-1])
            if v > 0:
                return (v, _series_last_date(_s), "yahoo_chart")
    except Exception as _e:
        print(f"[get_latest_nav/yf] {code}: {_e}")

    # 2) Yahoo chart（_MORNINGSTAR_SECID_MAP 有 secId 才會命中）
    try:
        s = _src_yahoo_finance_nav(code)
        if (s is not None and len(s.dropna()) > 0
                and _latest_nav_ccy_ok(code, s, _exp, "yh", True)):
            return (float(s.dropna().iloc[-1]), _series_last_date(s), "yahoo_finance")
    except Exception as _e:
        print(f"[get_latest_nav/yh] {code}: {_e}")

    # 3) Cnyes（台灣境外/境內基金）
    try:
        s = _src_cnyes_nav(code)
        if (s is not None and len(s.dropna()) > 0
                and _latest_nav_ccy_ok(code, s, _exp, "cnyes", False)):
            return (float(s.dropna().iloc[-1]), _series_last_date(s), "cnyes")
    except Exception as _e:
        print(f"[get_latest_nav/cnyes] {code}: {_e}")

    # 4) Morningstar（最後一路）
    try:
        s = _src_morningstar_nav(code)
        if (s is not None and len(s.dropna()) > 0
                and _latest_nav_ccy_ok(code, s, _exp, "ms", True)):
            return (float(s.dropna().iloc[-1]), _series_last_date(s), "morningstar")
    except Exception as _e:
        print(f"[get_latest_nav/ms] {code}: {_e}")

    return _NONE

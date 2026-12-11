"""repositories/external_market_repository.py — 第三方公開市場資料(v19.197 P1-3)

從 services/risk_radar.py(+ services/valuation.py,v19.251 退役)下沉的 HTTP fetcher,
修 ARCHITECTURE_AUDIT V5+V7 違憲(L2 service 直 import yfinance / urllib + HTTP)。

對外 API:
- `fetch_stooq_csv(symbol, trace)` — stooq.com daily CSV + headerless fallback
- `fetch_cboe_csv(short_name, trace)` — CBOE daily_prices/{X}_History.csv(VIX3M 等)
- `fetch_cboe_pcratio_csv(kind, trace)` — CBOE 官方 Put/Call 比率 CSV(v19.277)

所有抓取統一走 `infra.proxy.fetch_url`(L0 NAS Squid 中繼)。

⚠️ 2026-08-28 退役(**有意識的移除,不是漏刪**):`fetch_yf_forward_pe` /
`fetch_multpl_pe` 兩個 fn 已整段刪除。兩者自 `services/valuation.py`
v19.251 退役後即 **production 0 caller**(全 repo 唯一提及處是 CLAUDE.md
§2.2 那筆 WONTFIX 紀錄本身),Forward P/E 現走
`shared/macro_buckets.py` 的 DESIGN literal。依 CLAUDE.md §-1.5.1c 判定 3
「未被任何模組引用(Orphaned)的過期代碼應實體刪除」處置;歷史留在 git。
"""
from __future__ import annotations

import io
import urllib.parse as _up

import pandas as pd

from infra.cache import _ttl_cache


def _validate_market_series(s: "pd.Series", src: str) -> "pd.Series":
    """F-SCHEMA-1 餘量輕量驗證(v19.369 8/8,§4.2 不變量;v19.189 輕量版同精神)。

    空序列放行(上游已 log);非空必須:DatetimeIndex 單調遞增 + 無重複日 + 全有限值。
    違反 → raise AssertionError(§1 Fail Loud)→ 外層 except 轉空序列 + log,
    fallback chain 自然走下一源(§4.6),壞資料不靜默流入計算。
    """
    if s is None or len(s) == 0:
        return s
    assert isinstance(s.index, pd.DatetimeIndex), f"{src}: index 非 DatetimeIndex"
    assert s.index.is_monotonic_increasing, f"{src}: 時序未排序"
    assert s.index.is_unique, f"{src}: 日期重複"
    assert s.notna().all() and (~s.isin([float("inf"), float("-inf")])).all(), \
        f"{src}: 含 NaN/inf 非有限值"
    return s


def fetch_stooq_csv(symbol: str, trace: list[str] | None = None) -> pd.Series:
    """stooq.com 公開歷史 CSV → 收盤 Series（key: symbol e.g. '^vix3m' / '^vxv' / '^cpc'）。

    URL pattern: https://stooq.com/q/d/l/?s={symbol}&i=d
    對 CBOE 系列指數的第 4 層備援（公開 CDN 不需登入),多數 NAS Squid 環境可直連。

    v19.197 P1-3:V7 修補,從 services/risk_radar.py:169-249 下沉。

    參數 trace:可選 list 收集失敗原因供 UI 顯示。失敗或無此 symbol 回空 Series。

    fallback:
    - 主路徑 read_csv 解析(Date + Close 欄)
    - 主路徑失敗加 headerless fallback(stooq 偶爾回 'YYYY-MM-DD,o,h,l,close,vol' 純資料)
    - 失敗時 trace 加入回應體首 80 字方便 user 看到實際長相
    """
    from infra.proxy import fetch_url

    def _t(msg: str) -> None:
        if trace is not None:
            trace.append(f"stooq {symbol}: {msg}")

    def _parse_standard(text: str) -> pd.Series:
        df = pd.read_csv(io.StringIO(text))
        if "Date" not in df.columns or "Close" not in df.columns or df.empty:
            return pd.Series(dtype=float)
        idx = pd.to_datetime(df["Date"], errors="coerce")
        vals = pd.to_numeric(df["Close"], errors="coerce")
        return pd.Series(vals.values, index=idx).dropna().sort_index()

    def _parse_headerless(text: str) -> pd.Series:
        """stooq 偶爾回的 'YYYY-MM-DD,open,high,low,close,volume\\n' 無 header 格式。"""
        rows = []
        for line in text.strip().split("\n"):
            line = line.strip()
            if not line or "," not in line:
                continue
            parts = line.split(",")
            if len(parts) < 5:
                continue
            try:
                dt = pd.to_datetime(parts[0].strip(), errors="raise")
                val = float(parts[4].strip())
                rows.append((dt, val))
            except (ValueError, TypeError):
                continue
        if not rows:
            return pd.Series(dtype=float)
        s = pd.Series([v for _, v in rows], index=[d for d, _ in rows])
        return s.sort_index().dropna()

    try:
        url = f"https://stooq.com/q/d/l/?s={_up.quote(symbol, safe='')}&i=d"
        r = fetch_url(url, timeout=15)
        if r is None or getattr(r, "status_code", 0) != 200:
            code = getattr(r, "status_code", None)
            _t(f"HTTP {code}")
            print(f"[external_market/stooq] {symbol} HTTP {code}")
            return pd.Series(dtype=float)
        text = r.text
        if "No data" in text or len(text) < 50:
            _t(f"No data / body 過短 (len={len(text)})")
            print(f"[external_market/stooq] {symbol} 無資料")
            return pd.Series(dtype=float)

        s = _parse_standard(text)
        if not s.empty:
            s.attrs["source"] = f"stooq:{symbol}"
            s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
            return _validate_market_series(s, f"stooq:{symbol}").tail(180)

        # headerless fallback
        s_hl = _parse_headerless(text)
        if not s_hl.empty:
            _t(f"headerless fallback hit ({len(s_hl)} rows)")
            s_hl.attrs["source"] = f"stooq:{symbol}:headerless"
            s_hl.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
            return _validate_market_series(s_hl, f"stooq:{symbol}:headerless").tail(180)

        sample = repr(text[:80])
        _t(f"無法解析 sample={sample}")
        print(f"[external_market/stooq] {symbol} 無法解析,sample={sample}")
        return pd.Series(dtype=float)
    except Exception as e:  # noqa: BLE001
        _t(f"exception {str(e)[:40]}")
        print(f"[external_market/stooq] {symbol} 失敗: {e}")
        return pd.Series(dtype=float)


def fetch_cboe_csv(short_name: str, trace: list[str] | None = None) -> pd.Series:
    """CBOE 官方每日 CSV → 收盤 Series(key: short_name 如 'VIX3M' / 'CPC' / 'CPCE')。

    URL pattern: https://cdn.cboe.com/api/global/us_indices/daily_prices/{short}_History.csv
    對 ^VIX3M、^CPC、^CPCE 等 Yahoo 已停供 ticker 的官方替代源。

    v19.221 P1-3 修補 N2(架構越權):從 services/risk_radar.py 下沉至 L1
    repository。trace list 可選收集失敗原因。失敗回空 Series。
    """
    import io

    from infra.proxy import fetch_url

    def _t(msg: str) -> None:
        if trace is not None:
            trace.append(f"CBOE {short_name}: {msg}")
    try:
        url = ("https://cdn.cboe.com/api/global/us_indices/"
               f"daily_prices/{short_name}_History.csv")
        r = fetch_url(url, timeout=15)
        if r is None or getattr(r, "status_code", 0) != 200:
            code = getattr(r, "status_code", None)
            _t(f"HTTP {code}")
            print(f"[external_market/cboe] {short_name} HTTP {code}")
            return pd.Series(dtype=float)
        df = pd.read_csv(io.StringIO(r.text))
        date_col = next((c for c in df.columns if "DATE" in c.upper()), None)
        close_col = next((c for c in df.columns if "CLOSE" in c.upper()), None)
        if not date_col or not close_col or df.empty:
            _t(f"欄位不符 {list(df.columns)[:3]}")
            print(f"[external_market/cboe] {short_name} 欄位不符: {list(df.columns)}")
            return pd.Series(dtype=float)
        idx = pd.to_datetime(df[date_col], errors="coerce")
        vals = pd.to_numeric(df[close_col], errors="coerce")
        s = pd.Series(vals.values, index=idx).dropna().sort_index()
        s.attrs["source"] = f"CBOE:cdn:daily_prices:{short_name}_History.csv"
        s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
        return _validate_market_series(s, f"cboe:{short_name}").tail(180)
    except Exception as e:  # noqa: BLE001
        _t(f"exception {str(e)[:40]}")
        print(f"[external_market/cboe] {short_name} 失敗: {e}")
        return pd.Series(dtype=float)


# Put/Call 為每日市場情緒指標;末筆超過此天數視為「非當期」→ 拒用(§1/§2.4)。
# 30 天遠大於任何交易假期間隔(最長連假 ~4 日),足以分辨「當期」vs「凍結歷史檔」。
_CBOE_PC_MAX_AGE_DAYS = 30


def fetch_cboe_pcratio_csv(
    kind: str = "total", trace: list[str] | None = None
) -> pd.Series:
    """CBOE 官方 Put/Call 比率每日 CSV → 比率收盤 Series。

    v19.277:Yahoo ^CPC/^CPCE + stooq ^cpc/^cpce 全失效後的官方替代源
    (user 2026-06-30 資料診斷回報「Put/Call 全源失敗」)。

    URL: https://cdn.cboe.com/resources/options/volume_and_call_put_ratios/{file}
      kind="total"  → totalpc.csv   (總和 P/C,語意對齊現有 ^CPC 閾值 >1.0/>1.2)
      kind="equity" → equitypc.csv  (股票 P/C,單欄乾淨,確定存在)
      kind="index"  → indexpc.csv   (指數 P/C)

    ⚠️ 此為 CBOE 公開現用目錄(MacroMicro / Alphacast 皆源於此),與 v19.141
       下架的 `daily_prices/CPC_History.csv`(index 風格 path,回 AccessDenied)
       為**不同 endpoint**,不要混淆。

    格式:2 行 preamble(PRODUCT/EXCHANGE)+ header(DATE,CALL,PUT,TOTAL,P/C Ratio)
    + 資料列。本 parser **不寫死 skiprows**,自動偵測含「P/C」或「RATIO」的 header 行
    (CBOE 偶調整 preamble 行數)。失敗回空 Series + trace。

    ⚠️ sandbox(local proxy 403)無法驗證真實 body → 防禦式解析;production
       NAS Squid 連得上(VIX3M 同 CDN 已成功)。失敗 = 跟現在一樣空,
       但多一條官方 fallback(§1 Fail Loud:不崩潰、不偽造)。
    """
    from infra.proxy import fetch_url

    _file = {"total": "totalpc.csv", "equity": "equitypc.csv",
             "index": "indexpc.csv"}.get(kind, "totalpc.csv")

    def _t(msg: str) -> None:
        if trace is not None:
            trace.append(f"CBOE {_file}: {msg}")

    try:
        url = ("https://cdn.cboe.com/resources/options/"
               f"volume_and_call_put_ratios/{_file}")
        r = fetch_url(url, timeout=15)
        if r is None or getattr(r, "status_code", 0) != 200:
            code = getattr(r, "status_code", None)
            _t(f"HTTP {code}")
            print(f"[external_market/cboe_pc] {_file} HTTP {code}")
            return pd.Series(dtype=float)
        text = r.text or ""
        if len(text) < 50:
            _t(f"body 過短 (len={len(text)})")
            print(f"[external_market/cboe_pc] {_file} body 過短")
            return pd.Series(dtype=float)

        # 自動偵測 header 行(含 'DATE' + ('P/C' 或 'RATIO'))— 不寫死 preamble 行數
        lines = text.splitlines()
        header_idx = next(
            (i for i, ln in enumerate(lines[:12])
             if "DATE" in ln.upper()
             and ("P/C" in ln.upper() or "RATIO" in ln.upper())),
            None)
        if header_idx is None:
            _t(f"找不到 header 行 sample={lines[:3]!r}")
            print(f"[external_market/cboe_pc] {_file} 找不到 header,sample={lines[:2]}")
            return pd.Series(dtype=float)

        df = pd.read_csv(io.StringIO(text), skiprows=header_idx)
        date_col = next((c for c in df.columns if "DATE" in str(c).upper()), None)
        ratio_col = next(
            (c for c in df.columns
             if "P/C" in str(c).upper() or "RATIO" in str(c).upper()), None)
        if not date_col or not ratio_col or df.empty:
            _t(f"欄位不符 cols={list(df.columns)[:6]}")
            print(f"[external_market/cboe_pc] {_file} 欄位不符: {list(df.columns)}")
            return pd.Series(dtype=float)
        idx = pd.to_datetime(df[date_col], errors="coerce")
        vals = pd.to_numeric(df[ratio_col], errors="coerce")
        s = pd.Series(vals.values, index=idx).dropna().sort_index()
        if s.empty:
            _t("解析後 0 筆有效")
            print(f"[external_market/cboe_pc] {_file} 解析後 0 筆")
            return pd.Series(dtype=float)
        s = s[~s.index.duplicated(keep="last")]
        # §1/§2.4 Freshness guard:CBOE 公開 CDN 的 volume_and_call_put_ratios
        # 部分檔為**凍結歷史檔**(實測 GitHub CI 抓 totalpc.csv 末筆停在 2019-10-04)。
        # Put/Call 為每日情緒指標,末筆過舊 = 不可當「當期」用 → 顯式拒絕回空,
        # 絕不把陳舊值當現值(§1 寧炸不假);亦讓 chain 由凍結 total 落到較新 equity。
        _last_dt = pd.Timestamp(s.index.max())
        _age_days = (pd.Timestamp.now().normalize() - _last_dt.normalize()).days
        if _age_days > _CBOE_PC_MAX_AGE_DAYS:
            _t(f"資料過舊 last={_last_dt.date()} ({_age_days}d>{_CBOE_PC_MAX_AGE_DAYS}d)")
            print(f"[external_market/cboe_pc] {_file} 過舊 last={_last_dt.date()} "
                  f"({_age_days}d),拒用(防陳舊當現值)")
            return pd.Series(dtype=float)
        s.attrs["source"] = f"CBOE:pcratio:{_file}"
        s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
        return s.tail(180)
    except Exception as e:  # noqa: BLE001
        _t(f"exception {str(e)[:40]}")
        print(f"[external_market/cboe_pc] {_file} 失敗: {e}")
        return pd.Series(dtype=float)


# ══════════════════════════════════════════════════════════════════════════════════
# F04：data.gov.tw 資料集 11755「發行量加權股價指數歷史資料」（OGDL v1；G1 權利核證 #1296 c7615978871）
# 約束（逐條對 G1 原文，違反即停）：
#  1) 只准下列「精確 URL」（含 `response=open_data`），不得改用同站其他端點／其他 response 變體；不以主機放行。
#  2) 每日至多 1 次取數（TTL 24h；只快取成功結果，失敗／空／欄位改變不快取，退避沿 `infra.proxy.fetch_url` 的 source_backoff）。
#  3) 唯讀、不落地：不寫 fund.db／Sheet／本機檔，不入公開資料；啟用旗標預設關（registry 升級屬 F05 本人 Gate）。
#  4) 只有「最新月份」每日 OHLC，**不是歷史**；缺＝缺，不補 0、不補歷史。
#  5) 新鮮度以回應內「最後資料日」判定（不用詮釋資料更新日、不用取得日冒充資料日）；過期＝「未更新」。
#  6) 顯名（OGDL §三(二)）：任何顯示／匯出此序列之處須附 `OGD_11755_ATTRIBUTION`。
#  7) 退場（任一即停，Fail Loud）：授權文字變更／資料集下架或換 URL；備註或 TWSE 條款加入禁止自動化；
#     回應非 CSV／欄位改變；詮釋資料標示授權非 OGDL。
# ══════════════════════════════════════════════════════════════════════════════════
OGD_11755_URL = "https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=open_data"
OGD_11755_ENABLED_ENV = "OGD_INDEX_11755_ENABLED"      # 預設關；僅 "1"/"true"/"yes" 才啟用
OGD_11755_ATTRIBUTION = (
    "金融監督管理委員會證券期貨局（臺灣證券交易所）｜發行量加權股價指數歷史資料（data.gov.tw 資料集 11755）｜"
    "上架 2017-05-23；詮釋資料更新日 2024-12-05（官方未載版本號）｜"
    "依政府資料開放授權條款－第1版釋出：https://data.gov.tw/license"
)
OGD_11755_COLUMNS = ("日期", "開盤指數", "最高指數", "最低指數", "收盤指數")
OGD_11755_MAX_STALE_DAYS = 10     # 最後資料日距今超過此日曆日 → 「未更新」（涵蓋最長連假；其餘判定見 status）


def _ogd_11755_enabled() -> bool:
    import os
    return os.environ.get(OGD_11755_ENABLED_ENV, "").strip().lower() in ("1", "true", "yes")


# 白名單的「獨立凍結字面值」：與上方 OGD_11755_URL 刻意各寫一次（不同源）。自檢比對的是這一個，
# 故 OGD_11755_URL 被改成同主機他路徑／http／相似網域時，自檢必不通過（測試斷言兩者相等並鎖定改動）。
_OGD_11755_URL_FROZEN = "https://www.twse.com.tw/indicesReport/MI_5MINS_HIST?response=open_data"


def _ogd_url_allowed(url: str) -> bool:
    """精確 URL 白名單（不是主機、不是前綴；大小寫與查詢參數都必須完全相同）；比對獨立凍結字面值，不與取數常數同源。"""
    return str(url) == _OGD_11755_URL_FROZEN


def _parse_ogd_date(raw) -> "pd.Timestamp | None":
    """日期欄 → Timestamp。接受 YYYY/MM/DD、YYYY-MM-DD、YYYYMMDD、民國 YYY/MM/DD 與 YYYMMDD（7 碼）；其餘＝None（不猜）。"""
    import re
    t = str(raw or "").strip().strip('"')
    m = re.fullmatch(r"(\d{2,4})[/\-.](\d{1,2})[/\-.](\d{1,2})", t)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif re.fullmatch(r"\d{8}", t):
        y, mo, d = int(t[:4]), int(t[4:6]), int(t[6:])
    elif re.fullmatch(r"\d{7}", t):
        y, mo, d = int(t[:3]), int(t[3:5]), int(t[5:])
    else:
        return None
    if y < 1911:
        y += 1911          # 民國年
    try:
        return pd.Timestamp(year=y, month=mo, day=d)
    except (ValueError, OverflowError):
        return None


def _ogd_result(status: str, **kw) -> dict:
    base = {"status": status, "series": pd.Series(dtype=float), "ohlc": pd.DataFrame(), "as_of": None,
            "fresh": False, "age_days": None, "attribution": OGD_11755_ATTRIBUTION, "source_url": OGD_11755_URL,
            "note": "", "fetched_at": None}
    base.update(kw)
    return base


def _ogd_cacheable(res) -> bool:
    """只快取成功取得且可解析的結果（ok／stale）；停用、失敗、空、欄位改變一律不快取。"""
    return isinstance(res, dict) and res.get("status") in ("ok", "stale")


def _ogd_decode(content: bytes) -> str:
    for enc in ("utf-8-sig", "cp950"):
        try:
            return content.decode(enc)
        except (UnicodeDecodeError, AttributeError):
            continue
    return content.decode("utf-8", errors="replace") if isinstance(content, (bytes, bytearray)) else str(content)


def _ogd_parse(text: str) -> dict:
    """CSV 文字 → 結果 dict；欄位須與 `OGD_11755_COLUMNS` 完全相符（否則 schema_changed＝退場條件）。"""
    t = (text or "").lstrip("﻿")
    head = t.lstrip()[:1]
    if not t.strip() or head in ("<", "{", "["):     # 空或 HTML／JSON → 非 CSV
        return _ogd_result("schema_changed" if t.strip() else "empty",
                           note="回應為空" if not t.strip() else "回應非 CSV（HTML／JSON）")
    try:
        df = pd.read_csv(io.StringIO(t), dtype=str)
    except Exception as e:  # noqa: BLE001 — 解析失敗＝結構不符，不吞成空
        return _ogd_result("schema_changed", note=f"CSV 解析失敗：{type(e).__name__}")
    cols = tuple(str(c).strip().strip('"') for c in df.columns)
    if cols != OGD_11755_COLUMNS:
        return _ogd_result("schema_changed", note="欄位與預期不符（退場條件：欄位改變）")
    if df.empty:
        return _ogd_result("empty", note="CSV 無資料列")
    df.columns = list(cols)
    idx = df["日期"].map(_parse_ogd_date)
    num = {k: pd.to_numeric(df[c].astype(str).str.replace(",", "", regex=False).str.strip(), errors="coerce")
           for k, c in (("open", "開盤指數"), ("high", "最高指數"), ("low", "最低指數"), ("close", "收盤指數"))}
    out = pd.DataFrame(num)
    out.index = pd.DatetimeIndex(idx)
    out = out[out.index.notna()]
    out = out[(out["close"] > 0)]                     # 缺／非正值不入（缺≠0）
    out = out[~out.index.duplicated(keep="last")].sort_index()
    if out.empty:
        return _ogd_result("empty", note="無可解析的有效資料列")
    return _ogd_result("ok", ohlc=out, series=out["close"].astype(float))


# 本人 2026-12-11 核准限定啟用條件（旗標預設仍 off；開啟屬 AI2 收口）：僅此精確 URL、全系統每日收盤後至多 1 次實際 GET、
# 不重試、不跟隨轉址、單次封包上限、完整顯名、不落地、不進公開庫。
# 全系統每日額度＝「共用日額帳本」介面（`OgdDailyLedger`）：**本模組不提供任何正式後端**。預設未設定後端 ⇒ fail-closed 不抓
# （現階段即永遠不抓）。後端須由本人 Gate 授權（AI2 評估既有 NAS／服務）後以 `configure_ogd_runtime` 注入；本地檔／記憶體實作只能作
# 測試替身，不得當正式後端（單機檔鎖不能證明跨機器／runner／重啟／兩案同額）。帳本只存：台北日期、attempted、固定結果碼、
# 非資料操作 ID（不存回應 hash／指數值／原文／私值）。流程＝原子先占額 → GET；失敗／逾時／崩潰／結果不明皆已消耗，不重試。
# 交易日須由已核日曆（`OgdTradingCalendar`）證明；無日曆／日曆答不出 ⇒ fail-closed。原始 CSV、解析值與衍生快照只在本次執行記憶體。
OGD_11755_WINDOW_START = (14, 0)       # 台北時間 14:00 起（收盤 13:30 後）才可取；之前不發 GET、不耗預算
OGD_11755_MAX_BYTES = 262144           # 單次回應上限（256 KiB；最新月份 CSV 僅數 KB）；超過即中止
OGD_11755_USER_AGENT = "FundDashboard-OpenDataClient/1.0"   # 誠實通用客戶端名：不仿瀏覽器、不含個人資訊
OGD_11755_TIMEOUT = (5, 15)            # (連線, 讀取) 秒；逾時即缺、不重試
OGD_11755_RESULT_CODES = frozenset({
    "ok", "stale", "data_doubtful", "empty", "schema_changed", "fetch_failed", "redirected", "oversize", "http_error"})
_OGD_RUNTIME: dict = {"ledger": None, "calendar": None}      # 預設皆無 ⇒ fail-closed


class OgdDailyLedger:
    """共用日額帳本介面（全系統同一份；以台北日期為鍵）。實作須保證 `claim` 跨機器／process／重啟原子且只成功一次。"""

    def latest_day(self) -> "str | None":          # 已占額的最大日期（ISO）；無則 None（防時鐘回撥）
        raise NotImplementedError

    def claim(self, day: str, op_id: str) -> bool:  # True＝本呼叫取得當日唯一額度；False＝已被占用；無法確認→raise
        raise NotImplementedError

    def record(self, day: str, op_id: str, code: str) -> None:   # 只寫固定結果碼（見 OGD_11755_RESULT_CODES）
        raise NotImplementedError


class OgdTradingCalendar:
    """已核交易日曆介面：True＝交易日、False＝非交易日、None／raise＝無法證明（fail-closed）。"""

    def is_trading_day(self, day) -> "bool | None":
        raise NotImplementedError


def configure_ogd_runtime(*, ledger=None, calendar=None) -> None:
    """注入帳本與交易日曆（本人 Gate 授權後才會有正式實作；測試用替身）。傳 None＝清除。"""
    _OGD_RUNTIME["ledger"], _OGD_RUNTIME["calendar"] = ledger, calendar


def _ogd_in_ci() -> bool:
    """GITHUB_ACTIONS 或 CI 環境變數為真值（非空且非 0／false／no／off）即視為 CI。"""
    import os
    return any(os.environ.get(k, "").strip().lower() not in ("", "0", "false", "no", "off")
               for k in ("GITHUB_ACTIONS", "CI"))


def _ogd_http_get(url: str):
    """單次 GET：不重試、不跟隨轉址、串流讀取並限制位元組。回 (response|None, body|None, status)。
    沿用 proxy 設定（有設 NAS proxy 時走之；**不降級直連**，故每次只會有一個封包）；TLS 一律 verify=True；不改共用層。"""
    import requests
    from infra.proxy import get_proxy_config
    proxy = get_proxy_config() or {}
    sess = requests.Session()
    sess.mount("https://", requests.adapters.HTTPAdapter(max_retries=0))
    sess.mount("http://", requests.adapters.HTTPAdapter(max_retries=0))
    r = None
    try:
        r = sess.get(url, timeout=OGD_11755_TIMEOUT, allow_redirects=False, stream=True,
                     proxies=proxy, verify=True,        # TLS 一律驗證（需自訂 CA 用 REQUESTS_CA_BUNDLE，不關驗證）
                     headers={"User-Agent": OGD_11755_USER_AGENT, "Accept-Language": "zh-TW,zh;q=0.9"})
        code = r.status_code
        if 300 <= code < 400:
            return r, None, "redirected"
        if code != 200:
            return r, None, f"http_{code}"
        try:
            if int(r.headers.get("Content-Length") or 0) > OGD_11755_MAX_BYTES:
                return r, None, "oversize"
        except (TypeError, ValueError):
            pass
        buf = bytearray()
        for chunk in r.iter_content(chunk_size=16384):
            buf.extend(chunk)
            if len(buf) > OGD_11755_MAX_BYTES:
                return r, None, "oversize"
        return r, bytes(buf), "ok"
    except Exception:  # noqa: BLE001 — 逾時／連線／TLS 一律＝缺；不重試
        return None, None, "fetch_failed"
    finally:
        try:
            if r is not None:
                r.close()
            sess.close()
        except Exception:  # noqa: BLE001
            pass


def _ogd_ledger_record(ledger, day: str, op_id: str, code: str) -> None:
    """結果碼回寫帳本（只固定碼）；失敗不影響本次結果（額度早已於 GET 前占用）。"""
    try:
        ledger.record(day, op_id, code if code in OGD_11755_RESULT_CODES else "fetch_failed")
    except Exception:  # noqa: BLE001
        pass


@_ttl_cache(ttl_sec=86400, maxsize=2, cache_if=_ogd_cacheable)
def _ogd_11755_fetch_cached() -> dict:
    from shared.tw_time import taipei_now
    if not _ogd_url_allowed(OGD_11755_URL):          # 自檢：常數被改動即拒（不依賴呼叫端）
        return _ogd_result("not_whitelisted", note="URL 不在精確白名單")
    if _ogd_in_ci():                                 # AI2 裁定：單一執行點＝Streamlit 應用程式；CI／Actions runner 一律不得 GET
        return _ogd_result("ci_blocked", note="CI／GitHub Actions 環境不得取數（單一執行點＝應用程式本體）；零封包")
    ledger, cal = _OGD_RUNTIME.get("ledger"), _OGD_RUNTIME.get("calendar")
    if ledger is None:                               # 預設無已授權共用後端 ⇒ 永遠不抓（fail-closed）
        return _ogd_result("ledger_unavailable", note="未設定已授權共用日額帳本：不發請求")
    if cal is None:
        return _ogd_result("calendar_unavailable", note="未設定已核交易日曆：不發請求")
    now = taipei_now()
    if (now.hour, now.minute) < OGD_11755_WINDOW_START:
        return _ogd_result("outside_window", note="未到收盤後取數時間窗（台北 14:00 起）；不發請求、不耗額度")
    try:
        trading = cal.is_trading_day(now.date())
    except Exception:  # noqa: BLE001
        trading = None
    if not isinstance(trading, bool):
        return _ogd_result("calendar_unavailable", note="交易日無法證明：不發請求")
    if trading is False:
        return _ogd_result("not_trading_day", note="非交易日：不發請求、不耗額度")
    day = now.date().isoformat()
    try:
        latest = ledger.latest_day()
        if isinstance(latest, str) and day < latest:    # 時鐘回撥：今日早於已占額日期
            return _ogd_result("clock_regression", note="本機時鐘早於帳本最新占額日：不發請求")
        import uuid
        op_id = uuid.uuid4().hex                          # 非資料操作 ID
        won = ledger.claim(day, op_id)
    except Exception:  # noqa: BLE001 — 後端不可用／寫入失敗：fail-closed，零封包
        return _ogd_result("ledger_unavailable", note="帳本不可用或占額失敗：不發請求")
    if won is not True:
        return _ogd_result("budget_used", note="今日全系統額度已用：不發請求（缺）")
    r, body, st = _ogd_http_get(OGD_11755_URL)
    if st != "ok":
        _ogd_ledger_record(ledger, day, op_id, "http_error" if st.startswith("http_") else st)
        return _ogd_result("fetch_failed" if st.startswith(("http_", "fetch_")) else st, note=st)
    res = _ogd_parse(_ogd_decode(body or b""))
    res["fetched_at"] = pd.Timestamp.now("UTC").isoformat()
    _ogd_ledger_record(ledger, day, op_id, res["status"])
    if res["status"] != "ok":
        return res
    last = pd.Timestamp(res["ohlc"].index.max()).normalize()
    age = (pd.Timestamp(now.date()).normalize() - last).days
    res["as_of"] = str(last.date())                   # 以回應內最後資料日為準（不是取得日、不是詮釋資料更新日）
    res["age_days"] = int(age)
    if age < 0:
        # 最後資料日晚於今日（未來日）＝資料疑義：不得當新鮮、不得快取為 ok；序列與 OHLC 一律清空（缺≠新鮮）。
        res.update(status="data_doubtful", fresh=False, series=pd.Series(dtype=float), ohlc=pd.DataFrame(),
                   note=f"資料疑義：最後資料日 {res['as_of']} 晚於今日（+{-age} 日）")
        return res
    res["series"].attrs.update({"source": "ogd_index:11755", "as_of": res["as_of"],
                                "attribution": OGD_11755_ATTRIBUTION})
    if age > OGD_11755_MAX_STALE_DAYS:
        res["status"], res["fresh"] = "stale", False
        res["note"] = f"最後資料日 {res['as_of']} 距今 {age} 日：未更新"
    else:
        res["fresh"] = True
    return res


def fetch_ogd_taiex_latest_month() -> dict:
    """加權指數「最新月份」每日 OHLC（OGDL v1，data.gov.tw 11755）。啟用旗標預設關；關閉時不發任何封包。

    回傳 dict：`status`（disabled／ok／stale／fetch_failed／redirected／data_doubtful／empty／schema_changed／not_whitelisted）、`series`（收盤，空＝缺）、
    `ohlc`、`as_of`（回應內最後資料日）、`fresh`、`age_days`、`attribution`（顯示／匯出必附）、`note`。
    ⚠️ 僅最新月份，不是 5 年歷史；不落地；呼叫端不得把結果寫入 fund.db／Sheet／公開資料。"""
    if not _ogd_11755_enabled():
        return _ogd_result("disabled", note=f"{OGD_11755_ENABLED_ENV} 未啟用（預設關；registry 升級屬 F05 Gate）")
    try:
        return _ogd_11755_fetch_cached()
    except Exception as e:  # noqa: BLE001 — Fail Loud：回帶狀態的缺值，不吞成 0
        return _ogd_result("fetch_failed", note=f"{type(e).__name__}")

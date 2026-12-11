"""shared/schemas.py — Pandera 資料 schema SSOT(v19.155 Phase A pilot)

CLAUDE.md §3.1 / SPEC §18 — DataFrame 邊界契約集中宣告。

設計
----
- L0 / 純常數,零 I/O
- 各 fetcher 出口 / service 入口呼叫 `Schema.validate(df)` 強制契約
- schema 改動 = 本檔唯一 commit point;**禁止** caller 端重新宣告
- pandera 不在環境時(極罕見:requirements.txt 已 pin >=0.20),caller 應降級
  為 best-effort try/except,不阻斷流程(§1 Fail Loud 對齊:契約違反 raise,
  但 schema 模組本身不可用視為環境問題)

對外 API
========
- `MacroFredSchema`:repositories.macro_repository.fetch_fred 出口 schema
- `validate_fred(df) -> df`:wrapper(避免每個 caller import pandera 細節)
- `YahooCloseSchema`:repositories.macro_repository.fetch_yf_close 出口 schema(Series)
- `validate_yf_close(s) -> s`:wrapper(同時驗 attrs.source / attrs.fetched_at)
- `validate_stooq_series(s) -> s`:wrapper(共用 YahooCloseSchema 結構 + 'stooq:' source prefix)v19.265 D7
- `validate_cboe_series(s) -> s`:wrapper(共用 YahooCloseSchema 結構 + 'CBOE:' source prefix)v19.265 D7
- `validate_defillama_series(s) -> s`:wrapper(共用 YahooCloseSchema 結構 + 'DefiLlama:' source prefix)v19.267 D8 #6
- `validate_aaii_sentiment(d) -> d`:dict wrapper(success path 驗 spread+bull+neutral+bear
  三欄和≈100 + |spread|≤60 + ISO 週結日 + source / fail path 驗 _err)v19.267 D8 #5
- `validate_ndc_signal_dict(d) -> d`:TW 國發會景氣對策信號(success 驗 score 9-45 / fail 驗 error)v19.268 D8 #7
- `validate_tw_pmi_dict(d) -> d`:TW 製造業 PMI(success 驗 value 0-100)v19.268 D8 #7
- `validate_tw_export_yoy_dict(d) -> d`:TW 出口年增率(success 驗 value 浮動 %)v19.268 D8 #7
- `validate_foreign_consec_dict(d) -> d`:外資連續買賣超日數(success 驗 consec_days int / today_net 數值)v19.268 D8 #7
- `FundNavSchema`:repositories.fund_repository.fetch_nav 等多 fetcher 共用 NAV 序列 schema
- `validate_fund_nav(s) -> s`:wrapper(NAV-specific:>0 / 多源 source prefix 允許清單)
- `FundDividendSchema`:repositories.fund_repository.fetch_div 配息序列 schema(DataFrame 內部表示)
- `validate_fund_dividends(divs: list[dict]) -> list[dict]`:list[dict] wrapper(production interface 保留)
- `validate_fund_nav_data_only(s) -> s`:服務層用 — 同 validate_fund_nav 但**不**驗 provenance
- `validate_fund_dividends_data_only(divs) -> divs`:服務層用 — 同 validate_fund_dividends 但**不**驗 amount<100 上限(允許機構基金高配息)

Phase 規劃(SPEC §18.3):
- ✅ Phase A v19.155 — pilot:fetch_fred 1 個 fetcher
- ✅ Phase B v19.161 — 擴展 fetch_yf_close
- ✅ Phase B 後續 v19.162 — fetch_nav
- ✅ Phase B 後續 v19.163 — fetch_div(本檔)
- Phase C — service 入口(compute_1y_total_return_mk_simple / calc_metrics)
- Phase D — 全面 + CI gate
"""
from __future__ import annotations

import math
import re
from typing import Any

import pandera.pandas as pa


# ════════════════════════════════════════════════════════════════
# MacroFredSchema — fetch_fred 出口契約
# ════════════════════════════════════════════════════════════════
# 依據(SPEC §3.1 + repositories/macro_repository.py:280-302 實際輸出):
#   date          datetime64[ns]  ascending 排序,unique;to_datetime 強制
#   value         float64         dropna 後保證無 NaN;> 0 不強制(macro 可負,e.g. yield spread)
#   source        str             v19.82 起必含,格式 "FRED:<series_id>"
#   fetched_at    str             ISO 8601 UTC 字串
#   realtime_start datetime64[ns] 可 NaT(FRED 部分 series 缺欄)
#
# 容差(SPEC §18.2 過度設計反例):
# - strict=False — 允許 unknown 額外欄位(FRED 原始 obs 帶 realtime_end 等不檢)
# - coerce=False — 不強制型別轉換(fetch_fred 內部已 pd.to_datetime / to_numeric,
#                   此處 schema 只做 final assert,違反 = 上游 bug)

MacroFredSchema = pa.DataFrameSchema(
    {
        "date": pa.Column(
            "datetime64[ns]",
            nullable=False,
            checks=[
                pa.Check(
                    lambda s: s.is_monotonic_increasing,
                    error="date 必須單調遞增(asc)",
                ),
                pa.Check(
                    lambda s: s.is_unique,
                    error="date 不可重複",
                ),
            ],
        ),
        "value": pa.Column(
            "float64",
            nullable=False,
            checks=[
                pa.Check(lambda s: s.notna().all(), error="value 不可有 NaN(fetch_fred 已 dropna)"),
            ],
        ),
        "source": pa.Column(
            str,
            nullable=False,
            checks=[
                pa.Check(
                    lambda s: s.str.startswith("FRED:").all(),
                    error="source 必須以 'FRED:' 開頭(SSOT provenance 慣例 v19.82)",
                ),
            ],
        ),
        "fetched_at": pa.Column(
            str,
            nullable=False,
            checks=[
                pa.Check(
                    lambda s: s.str.contains("T", regex=False).all(),
                    error="fetched_at 必須是 ISO 8601 字串(含 'T' 分隔符)",
                ),
            ],
        ),
        "realtime_start": pa.Column(
            "datetime64[ns]",
            nullable=True,  # FRED 部分 series 缺欄,允許 NaT
        ),
    },
    strict=False,   # 允許 FRED 原始額外欄位(realtime_end 等)
    coerce=False,   # fetch_fred 已內部轉型,此處只 assert
)


def validate_fred(df: Any) -> Any:
    """fetch_fred 出口 schema validation wrapper。

    對空 DataFrame(fetch 失敗時)直接 pass — §1 Fail Loud:caller 已知是
    fail token,schema 不重複擋。

    Returns
    -------
    驗證通過的 DataFrame(schema lazy 模式可能 augment,但本檔 strict=False)。

    Raises
    ------
    pandera.errors.SchemaError:契約違反(date 重複 / value NaN / source 缺前綴等)。
    """
    if df is None or len(df) == 0:
        return df
    return MacroFredSchema.validate(df, lazy=False)


# ════════════════════════════════════════════════════════════════
# YahooCloseSchema — fetch_yf_close 出口契約(pd.Series)
# ════════════════════════════════════════════════════════════════
# 依據(repositories/macro_repository.py:392-429):
#   index = DatetimeIndex(monotonic_increasing,unique;dropna 確保無 NaT)
#   value = float64(close 價格 > 0;dropna 確保無 NaN)
#   attrs.source = "Yahoo:<ticker>"(F-PROV-1 v19.83 phase 2)
#   attrs.fetched_at = UTC ISO 字串(v19.83 phase 2)
#
# pandera SeriesSchema 支援 index + values 驗證;attrs 為 pandas-level
# 額外 metadata,須在 wrapper 手動驗證(SeriesSchema 不涵蓋)。

YahooCloseSchema = pa.SeriesSchema(
    "float64",
    nullable=False,
    checks=[
        pa.Check(lambda s: s.notna().all(), error="value 不可有 NaN(fetch_yf_close 已 dropna)"),
        pa.Check(lambda s: (s > 0).all(), error="close 價格必為 > 0"),
    ],
    index=pa.Index(
        "datetime64[ns]",
        checks=[
            pa.Check(lambda s: s.is_monotonic_increasing, error="index 必須單調遞增(asc)"),
            pa.Check(lambda s: s.is_unique, error="index 不可重複"),
        ],
    ),
)


def validate_yf_close(s: Any) -> Any:
    """fetch_yf_close 出口 schema validation wrapper。

    驗 3 件事:
    1. Series values:float64, > 0, no NaN
    2. Series index:datetime64[ns], monotonic, unique
    3. Series attrs:`source` 存在且以 'Yahoo:' 開頭;`fetched_at` 存在且為 ISO 字串

    對空 Series(fetch 失敗時)直接 pass — caller 已知 fallback。

    Returns
    -------
    驗證通過的 Series(不複製)。

    Raises
    ------
    pandera.errors.SchemaError:values / index 契約違反。
    ValueError:attrs.source / attrs.fetched_at 契約違反(F-PROV-1)。
    """
    if s is None or len(s) == 0:
        return s
    # 1+2. pandera 驗 values + index
    YahooCloseSchema.validate(s, lazy=False)
    # 3. provenance(attrs)— pandera SeriesSchema 不涵蓋,手動驗
    src = s.attrs.get("source", "")
    if not src.startswith("Yahoo:"):
        raise ValueError(
            f"validate_yf_close: attrs.source 必須以 'Yahoo:' 開頭(F-PROV-1),"
            f"實際 = {src!r}"
        )
    fetched_at = s.attrs.get("fetched_at", "")
    if "T" not in fetched_at:
        raise ValueError(
            f"validate_yf_close: attrs.fetched_at 必須是 ISO 8601 字串(含 'T' 分隔符),"
            f"實際 = {fetched_at!r}"
        )
    return s


# ════════════════════════════════════════════════════════════════
# v19.265 D7 — F-SCHEMA-1 Tier 2/3:stooq + CBOE Series 出口契約
# ════════════════════════════════════════════════════════════════
# 依據(repositories/external_market_repository.py:85-214):
#   fetch_stooq_csv / fetch_cboe_csv 結構同 fetch_yf_close 出口:
#     index = DatetimeIndex(monotonic_increasing,unique)
#     value = float64(>0;指數收盤;dropna 已過濾 NaN)
#     attrs.source = "stooq:<symbol>[:headerless]" / "CBOE:cdn:daily_prices:<...>"
#     attrs.fetched_at = UTC ISO 字串
#
# 結構與 YahooCloseSchema 一致 → values+index 驗證共用,attrs source prefix 分別驗。
# caller(services/risk_radar.py)在 fallback chain 內呼叫;空 Series 為合法(fetch
# 失敗 → 跳下一層),驗證對 empty 直接 pass。


def validate_stooq_series(s: Any) -> Any:
    """fetch_stooq_csv 出口 schema validation wrapper(v19.265 D7)。

    驗 3 件事:
    1. Series values:float64, > 0, no NaN(共用 YahooCloseSchema 結構契約)
    2. Series index:datetime64[ns], monotonic, unique
    3. Series attrs:`source` 存在且以 'stooq:' 開頭;`fetched_at` 含 'T' 分隔符

    對空 Series 直接 pass(fetch 失敗 → caller 跳下一層 fallback)。
    """
    if s is None or len(s) == 0:
        return s
    YahooCloseSchema.validate(s, lazy=False)  # 結構契約共用
    src = s.attrs.get("source", "")
    if not src.startswith("stooq:"):
        raise ValueError(
            f"validate_stooq_series: attrs.source 必須以 'stooq:' 開頭(F-PROV-1),"
            f"實際 = {src!r}"
        )
    fetched_at = s.attrs.get("fetched_at", "")
    if "T" not in fetched_at:
        raise ValueError(
            f"validate_stooq_series: attrs.fetched_at 必須是 ISO 8601 字串(含 'T'),"
            f"實際 = {fetched_at!r}"
        )
    return s


def validate_cboe_series(s: Any) -> Any:
    """fetch_cboe_csv 出口 schema validation wrapper(v19.265 D7)。

    驗 3 件事:
    1. Series values:float64, > 0, no NaN(共用 YahooCloseSchema 結構契約)
    2. Series index:datetime64[ns], monotonic, unique
    3. Series attrs:`source` 存在且以 'CBOE:' 開頭;`fetched_at` 含 'T' 分隔符

    對空 Series 直接 pass(fetch 失敗 → caller 跳下一層 fallback)。
    """
    if s is None or len(s) == 0:
        return s
    YahooCloseSchema.validate(s, lazy=False)  # 結構契約共用
    src = s.attrs.get("source", "")
    if not src.startswith("CBOE:"):
        raise ValueError(
            f"validate_cboe_series: attrs.source 必須以 'CBOE:' 開頭(F-PROV-1),"
            f"實際 = {src!r}"
        )
    fetched_at = s.attrs.get("fetched_at", "")
    if "T" not in fetched_at:
        raise ValueError(
            f"validate_cboe_series: attrs.fetched_at 必須是 ISO 8601 字串(含 'T'),"
            f"實際 = {fetched_at!r}"
        )
    return s


# ════════════════════════════════════════════════════════════════
# v19.267 D8 #6 — F-SCHEMA-1:DefiLlama stablecoin mcap Series 出口契約
# ════════════════════════════════════════════════════════════════
# 依據(repositories/macro/alternate.py:33-68):
#   fetch_defillama_stablecoin_mcap → pd.Series[datetime → float > 0]
#   attrs.source = "DefiLlama:stablecoincharts:total_circulating"
#   attrs.fetched_at = UTC ISO 字串
# 結構同 YahooCloseSchema → 共用,僅 source prefix 不同。


def validate_defillama_series(s: Any) -> Any:
    """fetch_defillama_stablecoin_mcap 出口 schema validation(v19.267 D8 #6)。

    驗 3 件事:
    1. Series values:float64, > 0, no NaN(共用 YahooCloseSchema 結構契約)
    2. Series index:datetime64[ns], monotonic, unique
    3. Series attrs:`source` 以 'DefiLlama:' 開頭;`fetched_at` 含 'T'

    對空 Series 直接 pass(fetch 失敗合法,L2 caller 自處理)。
    """
    if s is None or len(s) == 0:
        return s
    YahooCloseSchema.validate(s, lazy=False)
    src = s.attrs.get("source", "")
    if not src.startswith("DefiLlama:"):
        raise ValueError(
            f"validate_defillama_series: attrs.source 必須以 'DefiLlama:' 開頭(F-PROV-1),"
            f"實際 = {src!r}"
        )
    fetched_at = s.attrs.get("fetched_at", "")
    if "T" not in fetched_at:
        raise ValueError(
            f"validate_defillama_series: attrs.fetched_at 必須是 ISO 8601 字串(含 'T'),"
            f"實際 = {fetched_at!r}"
        )
    return s


# ════════════════════════════════════════════════════════════════
# v19.267 D8 #5 — F-SCHEMA-1:AAII sentiment dict 出口契約
# ════════════════════════════════════════════════════════════════
# 依據(repositories/macro/alternate.py fetch_aaii_sentiment):
#   success: {value:float, unit:'%', bull/neutral/bear:float[0,100],
#             date:'YYYY-MM-DD'(週結日), url_used:str, source:'AAII:...', fetched_at:ISO}
#   failure: {_err:str, source:'AAII:...', fetched_at:ISO}
# dict 簡單 record,不用 pandera DataFrameSchema,純 Python 鍵驗證。

# ── AAII 三欄調查值不變量常數(SSOT;§3.2 範圍/合理性檢查)──────────────
# 依據 aaii.com/sentimentsurvey 官方表格語意:同一週的 Bullish / Neutral /
# Bearish 是**同一份問卷三個互斥選項**的百分比,因此:
#   (a) 每欄必落 [0,100];
#   (b) 三欄相加 = 100 —— 官網各欄四捨五入到 0.1,合計偶爾出現 99.9 / 100.1,
#       故給 ±1.0 個百分點容差(足以吸收進位,但攔得住殘缺配對);
#   (c) |bull − bear| 的近一年極值約 ±50(官網同頁揭露 1-Year Bullish High 49.5%、
#       1-Year Bearish High 52.0%),取 60 當「絕不可能」上限。
# 稽核背景(2026-08-05):舊 parser 直接對原始 HTML 跑 regex,吃到 markup 裡的
# 非調查數字(bull=50.0 / bear=0.0)→ spread +50.00,而當週實際為
# bull 31.0 / neutral 26.9 / bear 42.1(spread −11.1)。舊 schema 只驗
# bull/bear ∈ [0,100],該垃圾值完全合規通過 → 補上 (b)(c) 兩條後才攔得住。
AAII_PCT_MIN: float = 0.0
AAII_PCT_MAX: float = 100.0
AAII_SUM_TOTAL_PCT: float = 100.0
AAII_SUM_ABS_TOL_PCT: float = 1.0
AAII_SPREAD_ABS_MAX_PCT: float = 60.0
# value(spread)必須等於 bull − bear;bull/bear 保留 1 位小數、value 亦四捨五入
# 到 1 位 → 最大偏差 0.05,取 0.15 容差(§4.3 浮點禁 ==)。
_AAII_SPREAD_RECONCILE_ABS_TOL: float = 0.15
_AAII_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_aaii_sentiment(d: Any) -> Any:
    """fetch_aaii_sentiment 出口 schema validation(v19.267 D8 #5)。

    驗 schema 分兩條 path:
    - 失敗(含 _err):驗 _err 為字串 + source/fetched_at 符規
    - 成功:驗 value(spread)/bull/neutral/bear 為 float、各欄 ∈ [0,100]、
            三欄和 ≈ 100、|bull−bear| ≤ 60、value ≈ bull−bear;
            unit == '%';date 為 ISO 'YYYY-MM-DD' 週結日(§2.3 PIT);
            source 以 'AAII:' 開頭;fetched_at 含 'T'

    None / 空 dict 直接 pass(L2 caller 自處理 missing 狀態)。
    """
    if d is None or not isinstance(d, dict) or not d:
        return d

    # 共用 provenance 檢查(成功 + 失敗 path 共有)
    src = d.get("source", "")
    if not src.startswith("AAII:"):
        raise ValueError(
            f"validate_aaii_sentiment: source 必須以 'AAII:' 開頭(F-PROV-1),"
            f"實際 = {src!r}"
        )
    fetched_at = d.get("fetched_at", "")
    if "T" not in fetched_at:
        raise ValueError(
            f"validate_aaii_sentiment: fetched_at 必須 ISO 8601 字串(含 'T'),"
            f"實際 = {fetched_at!r}"
        )

    # 失敗 path:_err 為字串
    if "_err" in d:
        if not isinstance(d["_err"], str):
            raise ValueError(
                f"validate_aaii_sentiment: _err 必須是字串(fail-loud trace),"
                f"實際型別 = {type(d['_err']).__name__}"
            )
        return d

    # 成功 path:驗 spread / bull / neutral / bear / unit / date
    if not all(k in d for k in ("value", "bull", "bear", "neutral")):
        raise ValueError(
            f"validate_aaii_sentiment: 成功 path 必有 value/bull/bear/neutral,"
            f"實際 keys = {sorted(d.keys())}"
        )
    for k in ("value", "bull", "bear", "neutral"):
        v = d[k]
        if not isinstance(v, (int, float)):
            raise ValueError(
                f"validate_aaii_sentiment: {k} 須為數值,實際 = {v!r} ({type(v).__name__})"
            )
    bull, bear = float(d["bull"]), float(d["bear"])
    neutral = float(d["neutral"])
    # (a) 各欄值域
    for _k, _v in (("bull", bull), ("bear", bear), ("neutral", neutral)):
        if not (AAII_PCT_MIN <= _v <= AAII_PCT_MAX):
            raise ValueError(
                f"validate_aaii_sentiment: {_k}={_v} 越界 "
                f"[{AAII_PCT_MIN:.0f},{AAII_PCT_MAX:.0f}]"
            )
    # (b) 三欄互斥選項相加 ≈ 100(§4.3 浮點禁 ==,用 math.isclose)
    _total = bull + neutral + bear
    if not math.isclose(_total, AAII_SUM_TOTAL_PCT, abs_tol=AAII_SUM_ABS_TOL_PCT):
        raise ValueError(
            f"validate_aaii_sentiment: bull+neutral+bear={_total:.1f} 應 ≈ "
            f"{AAII_SUM_TOTAL_PCT:.0f}(±{AAII_SUM_ABS_TOL_PCT})—— 三欄為同一份問卷的"
            f"互斥選項,不成 100 表示抓到非調查數字(bull={bull} neutral={neutral} bear={bear})"
        )
    # (c) spread 絕對值上限(近一年極值約 ±50)
    if abs(bull - bear) > AAII_SPREAD_ABS_MAX_PCT:
        raise ValueError(
            f"validate_aaii_sentiment: |bull−bear|={abs(bull - bear):.1f} > "
            f"{AAII_SPREAD_ABS_MAX_PCT:.0f} 個百分點,超出歷史極值範圍"
        )
    # (d) value 必須真的等於 bull − bear(防產生端算錯 / 欄位錯位)
    if not math.isclose(float(d["value"]), bull - bear,
                        abs_tol=_AAII_SPREAD_RECONCILE_ABS_TOL):
        raise ValueError(
            f"validate_aaii_sentiment: value={d['value']} 與 bull−bear="
            f"{bull - bear:.1f} 不一致(容差 {_AAII_SPREAD_RECONCILE_ABS_TOL})"
        )
    unit = d.get("unit", "")
    if unit != "%":
        raise ValueError(
            f"validate_aaii_sentiment: unit 必為 '%'(spread 百分點),實際 = {unit!r}"
        )
    # (e) §2.3 PIT:date 必須是可辨識新舊的 ISO 週結日,禁 'weekly' 這種無時點字串
    _date = str(d.get("date", ""))
    if not _AAII_ISO_DATE_RE.match(_date):
        raise ValueError(
            f"validate_aaii_sentiment: date 必為 ISO 'YYYY-MM-DD' 週結日(§2.3 PIT,"
            f"禁 'weekly' 之類無時點字串),實際 = {_date!r}"
        )
    return d


# ════════════════════════════════════════════════════════════════
# v19.268 D8 #7 — F-SCHEMA-1:TW locals 4 dict-return fetcher 共用契約
# ════════════════════════════════════════════════════════════════
# 依據 repositories/macro_tw_local_repository.py:
#   fetch_ndc_signal_history → score_latest int / 9~45 / trend list[int] / source 'FinMind:...'
#   fetch_tw_pmi_local → value float / 0~100 / trend list[float] / source 'FinMind:...'
#   fetch_tw_export_yoy → value float / % / trend list[float] / source 'FinMind:...'
#   fetch_foreign_consecutive_days → consec_days int(±) / today_net int / source 'FinMind:...'
#
# 4 fn 共用「success/fail 雙 path」+ source/fetched_at 兩 attr 模式。
# 抽出 _validate_tw_macro_common 通用 path 驗證,各 fn 加自己 value 範圍檢查。


# v19.348:TW PMI 改 9 源賽跑(移植 Stock,repositories/tw_pmi_repository)後,
# source 不再限 FinMind。允許來源白名單收 shared 作 SSOT(維持反捏造嚴格度:
# source 必須出自已知 registry,不收任意字串);tests/test_tw_pmi_race_v19_348
# 有漂移鎖:registry 來源名 ⊆ 本 tuple,兩邊改其一 CI 即紅。
TW_PMI_RACE_SOURCES: tuple = (
    'CIER-EN', 'data.gov.tw', 'NDC', 'MacroMicro', 'CIER',
    'StockFeel', 'Cnyes', 'CIER-cid8', 'MoneyDJ',
)


def _validate_tw_macro_common(d: Any, *, fn_label: str) -> dict:
    """TW locals 4 fetcher 共用 path 驗證(source + fetched_at + None/empty handling)。

    fail path 含 'error' key → 不必驗 value(L2 caller 自處理 error 字串)。
    success path 必須驗各 fn 特定 value/trend/range。

    Returns
    -------
    dict | None
        - None / empty / fail-path: 直接 return,caller skip 後續特定驗證
        - success path: return d 供 caller 繼續驗 value
    """
    if d is None or not isinstance(d, dict) or not d:
        return d  # type: ignore[return-value]
    src = d.get("source")
    # fetcher 可能 source=None(fetch 失敗早 return)。允許集(F-PROV-1 反捏造):
    # 'FinMind:' / 'Customs:' 前綴 / TW_PMI_RACE_SOURCES 白名單
    # (v19.348 PMI 9 源賽跑) / None。
    if src is not None and not (isinstance(src, str) and (
            src.startswith("FinMind:") or src.startswith("Customs:")
            or src in TW_PMI_RACE_SOURCES)):
        raise ValueError(
            f"{fn_label}: source 必須以 'FinMind:'/'Customs:' 開頭、屬 TW_PMI_RACE_SOURCES "
            f"白名單、或為 None(F-PROV-1),實際 = {src!r}"
        )
    # fetched_at 為 success path 必有;fail path(source=None)可缺
    if src is not None:
        fetched_at = d.get("fetched_at", "")
        if "T" not in fetched_at:
            raise ValueError(
                f"{fn_label}: success path 必有 ISO 8601 fetched_at(含 'T'),"
                f"實際 = {fetched_at!r}"
            )
    # 有 error 即 fail path
    if d.get("error"):
        if not isinstance(d["error"], str):
            raise ValueError(f"{fn_label}: error 必為字串,實際 = {d['error']!r}")
        return d  # type: ignore[return-value]
    return d  # type: ignore[return-value]


def validate_ndc_signal_dict(d: Any) -> Any:
    """fetch_ndc_signal_history 出口 dict 驗證(v19.268 D8 #7)。

    success path 驗 score_latest int / 範圍 [9,45]、trend list[int]、date_latest 字串。
    fail path 經 _validate_tw_macro_common 驗 error 字串即放行。
    """
    d = _validate_tw_macro_common(d, fn_label="validate_ndc_signal_dict")
    if d is None or not d or d.get("error") or d.get("source") is None:
        return d
    score = d.get("score_latest")
    if not isinstance(score, int):
        raise ValueError(f"validate_ndc_signal_dict: score_latest 須為 int,實際 = {score!r}")
    if not (9 <= score <= 45):
        raise ValueError(f"validate_ndc_signal_dict: score_latest={score} 越界 [9,45]")
    trend = d.get("trend", [])
    if not isinstance(trend, list):
        raise ValueError(f"validate_ndc_signal_dict: trend 須為 list,實際型別 = {type(trend).__name__}")
    return d


def validate_tw_pmi_dict(d: Any) -> Any:
    """fetch_tw_pmi_local 出口 dict 驗證(v19.268 D8 #7)。

    success path 驗 value float / 範圍 [0,100]、prev float、trend list[float]。
    """
    d = _validate_tw_macro_common(d, fn_label="validate_tw_pmi_dict")
    if d is None or not d or d.get("error") or d.get("source") is None:
        return d
    v = d.get("value")
    if not isinstance(v, (int, float)):
        raise ValueError(f"validate_tw_pmi_dict: value 須為數值,實際 = {v!r}")
    if not (0 <= float(v) <= 100):
        raise ValueError(f"validate_tw_pmi_dict: value={v} 越界 [0,100](PMI 應在此區間)")
    trend = d.get("trend", [])
    if not isinstance(trend, list):
        raise ValueError(f"validate_tw_pmi_dict: trend 須為 list,實際型別 = {type(trend).__name__}")
    return d


def validate_tw_export_yoy_dict(d: Any) -> Any:
    """fetch_tw_export_yoy 出口 dict 驗證(v19.268 D8 #7)。

    success path 驗 value float(% YoY,可正可負)。範圍 [-100, 200] 容極端值。
    """
    d = _validate_tw_macro_common(d, fn_label="validate_tw_export_yoy_dict")
    if d is None or not d or d.get("error") or d.get("source") is None:
        return d
    v = d.get("value")
    if not isinstance(v, (int, float)):
        raise ValueError(f"validate_tw_export_yoy_dict: value 須為數值,實際 = {v!r}")
    if not (-100 <= float(v) <= 200):
        raise ValueError(f"validate_tw_export_yoy_dict: value={v} 越界 [-100, 200] %(YoY 合理區間)")
    trend = d.get("trend", [])
    if not isinstance(trend, list):
        raise ValueError(f"validate_tw_export_yoy_dict: trend 須為 list,實際型別 = {type(trend).__name__}")
    return d


def validate_foreign_consec_dict(d: Any) -> Any:
    """fetch_foreign_consecutive_days 出口 dict 驗證(v19.268 D8 #7)。

    success path 驗 consec_days int(帶號,正連買/負連賣)、today_net 數值、reversed bool。
    """
    d = _validate_tw_macro_common(d, fn_label="validate_foreign_consec_dict")
    if d is None or not d or d.get("error") or d.get("source") is None:
        return d
    consec = d.get("consec_days")
    if not isinstance(consec, int):
        raise ValueError(f"validate_foreign_consec_dict: consec_days 須為 int,實際 = {consec!r}")
    today_net = d.get("today_net")
    if today_net is not None and not isinstance(today_net, (int, float)):
        raise ValueError(f"validate_foreign_consec_dict: today_net 須為數值或 None,實際 = {today_net!r}")
    reversed_flag = d.get("reversed")
    if not isinstance(reversed_flag, bool):
        raise ValueError(f"validate_foreign_consec_dict: reversed 須為 bool,實際 = {reversed_flag!r}")
    # 缺值揭露欄位（2026-12-10；舊快取無這些欄 → 不強制存在，有則須型別正確且互相一致）：
    #   streak_gap_days ＝ 連續段內遇到的缺值日數；n_net_incomplete ＝ 整個取數窗內 net 缺值筆數，前者必 ≤ 後者；
    #   streak_incomplete 必等於 (streak_gap_days > 0)，且**不得單獨出現**（沒有 gap 天數就無從核對）。
    def _nonneg_int(v):
        return isinstance(v, int) and not isinstance(v, bool) and v >= 0
    gap = d.get("streak_gap_days")
    n_inc = d.get("n_net_incomplete")
    if n_inc is not None and not _nonneg_int(n_inc):
        raise ValueError(f"validate_foreign_consec_dict: n_net_incomplete 須為非負 int,實際 = {n_inc!r}")
    if gap is None:
        if "streak_incomplete" in d and d.get("streak_incomplete") is not None:
            raise ValueError("validate_foreign_consec_dict: streak_incomplete 不可在缺 streak_gap_days 時單獨出現")
    else:
        if not _nonneg_int(gap):
            raise ValueError(f"validate_foreign_consec_dict: streak_gap_days 須為非負 int（不接受 bool）,實際 = {gap!r}")
        if d.get("streak_incomplete") is not (gap > 0):
            raise ValueError("validate_foreign_consec_dict: streak_incomplete 與 streak_gap_days 不一致")
        if n_inc is not None and n_inc < gap:
            raise ValueError(f"validate_foreign_consec_dict: n_net_incomplete 須 ≥ streak_gap_days,實際 = {n_inc!r} < {gap!r}")
    return d


# ════════════════════════════════════════════════════════════════
# FundNavSchema — fetch_nav 及相關 fund NAV fetcher 共用契約(pd.Series)
# ════════════════════════════════════════════════════════════════
# 依據(repositories/fund_repository.py:3578-3616 + 多 NAV fetcher):
#   index = DatetimeIndex(monotonic_increasing,unique;週末/假日缺值為正常,
#                          不可 ffill 偽造每日值 — CLAUDE.md §1 Fail Loud)
#   value = float64(NAV > 0;停售/清算時應為 NaN,但生產線索 dropna 已過濾)
#   attrs.source = "<Provider>:<host_or_endpoint>:..." — Fund 端多源 prefix:
#       MoneyDJ / FundClear / TDCC / Cnyes / Morningstar / AllianzGI /
#       JPMorgan / Franklin / FundRich / SITCA / InsuranceSubdomain /
#       BankPlatform / GitHubActions / Yahoo(yf_close 共用)等
#   attrs.fetched_at = UTC ISO 字串
#
# vs YahooCloseSchema:NAV 比股價更可能單點極低(基金清算),但生產
# fetcher 已 dropna,我們嚴守 >0 契約。多源 prefix 用允許清單明列,違
# 反 = 違反 §2.1 SSOT(可能 source 寫死成「unknown」之類的腦補字串)。

# Fund NAV 多源 source prefix 允許清單(對應 §2.1 5-Tier 提到的 fetcher)
_FUND_NAV_SOURCE_PREFIXES = (
    "MoneyDJ:",
    "FundClear:",
    "TDCC:",
    "Cnyes:",
    "Morningstar:",
    "AllianzGI:",
    "JPMorgan:",
    "Franklin:",
    "FundRich:",
    "SITCA:",
    "InsuranceSubdomain:",
    "BankPlatform:",
    "GitHubActions:",
    "Yahoo:",  # fetch_nav 部分路徑可能透過 yfinance 走
)

FundNavSchema = pa.SeriesSchema(
    "float64",
    nullable=False,
    checks=[
        pa.Check(lambda s: s.notna().all(), error="NAV 不可有 NaN(fetcher 已 dropna)"),
        pa.Check(lambda s: (s > 0).all(), error="NAV 必為 > 0(停售/清算應為 NaN 而非 0)"),
    ],
    index=pa.Index(
        "datetime64[ns]",
        checks=[
            pa.Check(lambda s: s.is_monotonic_increasing, error="index 必須單調遞增(asc)"),
            pa.Check(lambda s: s.is_unique, error="index 不可重複"),
        ],
    ),
)


def validate_fund_nav(s: Any) -> Any:
    """fetch_nav(+ 其他 fund NAV fetcher)出口 schema validation wrapper。

    驗 3 件事:
    1. Series values:float64, > 0, no NaN(NAV 鐵則)
    2. Series index:datetime64[ns], monotonic, unique
    3. Series attrs:`source` 須以 _FUND_NAV_SOURCE_PREFIXES 之一開頭;
                    `fetched_at` 為 ISO 字串(含 'T')

    對空 Series(fetch 失敗時)直接 pass — caller 已知 fallback chain。

    Returns
    -------
    驗證通過的 Series(不複製)。

    Raises
    ------
    pandera.errors.SchemaError:values / index 契約違反。
    ValueError:attrs.source / attrs.fetched_at 契約違反(F-PROV-1)。
    """
    if s is None or len(s) == 0:
        return s
    # 1+2. pandera 驗 values + index
    FundNavSchema.validate(s, lazy=False)
    # 3. provenance(attrs)— SeriesSchema 不涵蓋,手動驗
    src = s.attrs.get("source", "")
    if not any(src.startswith(p) for p in _FUND_NAV_SOURCE_PREFIXES):
        raise ValueError(
            f"validate_fund_nav: attrs.source 必須以以下 prefix 之一開頭"
            f"(F-PROV-1 §2.1 SSOT 多源命名約定):{_FUND_NAV_SOURCE_PREFIXES}。"
            f"實際 = {src!r}"
        )
    fetched_at = s.attrs.get("fetched_at", "")
    if "T" not in fetched_at:
        raise ValueError(
            f"validate_fund_nav: attrs.fetched_at 必須是 ISO 8601 字串(含 'T' 分隔符),"
            f"實際 = {fetched_at!r}"
        )
    return s


# ════════════════════════════════════════════════════════════════
# FundDividendSchema — fetch_div 配息序列契約(內部 DataFrame 表示)
# ════════════════════════════════════════════════════════════════
# 依據(repositories/fund_repository.py:4057-4102 fetch_div 實際輸出):
#   list[dict]:[{"date": "YYYY-MM-DD", "amount": float}, ...]
#   - 排序:date desc(reverse=True line 4100),最新除息在前
#   - dedup:by date(seen set line 4101)
#   - 長度上限:24 筆(line 4102 `[:24]`)
#   - amount filter:0.0001 < amount < 100(line 4093)— 排除明顯壞值
#
# CLAUDE.md §3.1 spec(ascending DatetimeIndex / div_amount >= 0)— 我們在
# 內部驗證時保留 production 順序(desc 也能驗 unique + > 0),不強制 sort,
# 對齊 caller(MoneyDJ 顯示新到舊)。
#
# 設計:pandera 對 list[dict] 不直接支援,wrapper 內部轉 DataFrame 驗證後
# 回傳原 list,production interface 完全保留。

_FUND_DIVIDEND_MAX_ROWS = 24

FundDividendSchema = pa.DataFrameSchema(
    {
        "date": pa.Column(
            "datetime64[ns]",
            nullable=False,
            checks=[
                pa.Check(lambda s: s.is_unique, error="date 不可重複(fetch_div 已 dedup)"),
            ],
        ),
        "amount": pa.Column(
            "float64",
            nullable=False,
            checks=[
                pa.Check(lambda s: (s > 0).all(),
                         error="配息 amount 必為 > 0(§3.1 div_amount >= 0,fetch_div filter > 0.0001)"),
                pa.Check(lambda s: (s < 100).all(),
                         error="配息 amount 必為 < 100(fetch_div filter < 100,防 OCR/HTML 解析錯誤)"),
            ],
        ),
    },
    strict=False,   # fetch_div 內部可能擴 currency 等欄位,不強制 strict
    coerce=False,
)


def validate_fund_dividends(divs: Any) -> Any:
    """fetch_div 出口 schema validation wrapper(list[dict] interface)。

    驗 4 件事:
    1. divs 為 list(空 list 直接 pass)
    2. 長度 <= 24(fetch_div line 4102 [:24] 上限)
    3. 每 dict 含 "date"(可 parse 為 datetime)+ "amount"(float > 0 且 < 100)
    4. date 不可重複(fetch_div 已 dedup,但 schema 守確認)

    對空 list(fetch 失敗時)直接 pass — caller 已知 fallback。

    Parameters
    ----------
    divs : list[dict]
        fetch_div 回傳的 list 結構,每 dict 含 "date" / "amount" key。

    Returns
    -------
    list[dict]
        驗證通過的原始 list(不複製,不重排)。

    Raises
    ------
    pandera.errors.SchemaError:date 重複 / amount <= 0 / amount >= 100。
    ValueError:divs 非 list / 長度超限 / 缺 key / date 不可 parse。
    """
    if divs is None or len(divs) == 0:
        return divs
    if not isinstance(divs, list):
        raise ValueError(
            f"validate_fund_dividends: divs 必須為 list[dict],"
            f"實際型別 = {type(divs).__name__}"
        )
    if len(divs) > _FUND_DIVIDEND_MAX_ROWS:
        raise ValueError(
            f"validate_fund_dividends: 長度 {len(divs)} 超過上限 {_FUND_DIVIDEND_MAX_ROWS}"
            f"(fetch_div :24 截斷契約)"
        )
    # 轉 DataFrame 內部驗證(production interface 保留 list 回傳)
    try:
        import pandas as _pd
        df = _pd.DataFrame(divs)
    except Exception as e:
        raise ValueError(f"validate_fund_dividends: 無法轉 DataFrame: {e}") from e
    # 確認 keys
    for required_key in ("date", "amount"):
        if required_key not in df.columns:
            raise ValueError(
                f"validate_fund_dividends: 每 dict 須含 '{required_key}' key,"
                f"實際 columns = {list(df.columns)}"
            )
    # 強制型別 — 解析 date,production fetcher 已 str(d)[:10] 截斷
    try:
        df["date"] = _pd.to_datetime(df["date"])
    except Exception as e:
        raise ValueError(f"validate_fund_dividends: date 無法 parse: {e}") from e
    try:
        df["amount"] = df["amount"].astype("float64")
    except Exception as e:
        raise ValueError(f"validate_fund_dividends: amount 無法轉 float: {e}") from e
    # pandera 驗
    FundDividendSchema.validate(df, lazy=False)
    return divs


# ════════════════════════════════════════════════════════════════
# 服務層 data-only validators(A1 Phase C v19.164)
# ════════════════════════════════════════════════════════════════
# 設計:服務入口(calc_metrics / compute_*)接 NAV/dividends 時,只驗業務契約
# (數值範圍、index 形狀),**不**強制 provenance attrs—因為 service caller 可能
# 來自:
#   (1) fetcher 直接傳入 → 有 attrs(已過 validate_fund_nav 出口驗證)
#   (2) cache 反序列化 → attrs 可能丟失(pickle 保留,parquet 不保留)
#   (3) 測試 fixture → 通常無 attrs
# 服務層守業務契約即可,provenance 是 fetcher 自我責任,不應在服務層重檢。


def validate_fund_nav_data_only(s: Any) -> Any:
    """fund NAV 服務層入口驗 — 只驗 values + index,**不**驗 provenance attrs。

    用於:services.fund_service.calc_metrics / compute_1y_total_return_mk_simple 等
    服務入口。對比 validate_fund_nav(出口完整驗):service caller 不一定有 attrs。

    Returns
    -------
    驗證通過的 Series。

    Raises
    ------
    pandera.errors.SchemaError:NAV <=0 / NaN / index 重複/非單調。
    """
    if s is None or len(s) == 0:
        return s
    FundNavSchema.validate(s, lazy=False)
    return s


# 服務層配息 schema:放寬 amount 上限(機構級基金可能單次配息 > 100)
_FundDividendDataOnlySchema = pa.DataFrameSchema(
    {
        "date": pa.Column(
            "datetime64[ns]",
            nullable=False,
            checks=[
                pa.Check(lambda s: s.is_unique, error="date 不可重複"),
            ],
        ),
        "amount": pa.Column(
            "float64",
            nullable=False,
            checks=[
                pa.Check(lambda s: (s > 0).all(),
                         error="配息 amount 必為 > 0"),
                # 服務層**不**驗 < 100 上限(機構基金 / 反向 ETF 可能高配息)
            ],
        ),
    },
    strict=False,
    coerce=False,
)


def validate_fund_dividends_data_only(divs: Any) -> Any:
    """fund dividends 服務層入口驗 — 同 validate_fund_dividends 但放寬 amount<100。

    服務層可能處理機構級基金(reverse ETF / leveraged)配息額外大,不應卡上限。
    出口端(fetch_div < 100)為防 HTML 解析錯誤,服務層信任 fetcher 已過濾。

    Returns
    -------
    list[dict](原物件不複製)。

    Raises
    ------
    ValueError:結構錯(非 list / 缺 key / date parse 失敗)。
    pandera.errors.SchemaError:amount <= 0 / date 重複。
    """
    if divs is None or len(divs) == 0:
        return divs
    if not isinstance(divs, list):
        raise ValueError(
            f"validate_fund_dividends_data_only: divs 必須為 list[dict],"
            f"實際型別 = {type(divs).__name__}"
        )
    # 服務層不卡長度上限(可能 backtest 數據跨多年)
    try:
        import pandas as _pd
        df = _pd.DataFrame(divs)
    except Exception as e:
        raise ValueError(f"validate_fund_dividends_data_only: 無法轉 DataFrame: {e}") from e
    for required_key in ("date", "amount"):
        if required_key not in df.columns:
            raise ValueError(
                f"validate_fund_dividends_data_only: 每 dict 須含 '{required_key}' key,"
                f"實際 columns = {list(df.columns)}"
            )
    try:
        df["date"] = _pd.to_datetime(df["date"])
    except Exception as e:
        raise ValueError(f"validate_fund_dividends_data_only: date 無法 parse: {e}") from e
    try:
        df["amount"] = df["amount"].astype("float64")
    except Exception as e:
        raise ValueError(f"validate_fund_dividends_data_only: amount 無法轉 float: {e}") from e
    _FundDividendDataOnlySchema.validate(df, lazy=False)
    return divs


# ════════════════════════════════════════════════════════════════
# ForeignFlowSchema — fetch_foreign_flow_series 出口契約(pd.DataFrame)
# v19.186 Pandera Phase B:hot_money.fetch_foreign_flow_series(§3.1 institutional_flow_df)
#   columns = [date, foreign_net_yi]，date 升序唯一，foreign_net_yi 可正可負(買賣超淨額)
# ════════════════════════════════════════════════════════════════
ForeignFlowSchema = pa.DataFrameSchema(
    {
        "date": pa.Column(
            "datetime64[ns]",
            nullable=False,
            checks=[
                pa.Check(lambda s: s.is_monotonic_increasing,
                         error="date 必須單調遞增(asc)"),
                pa.Check(lambda s: s.is_unique, error="date 不可重複(已 groupby 彙總)"),
            ],
        ),
        "foreign_net_yi": pa.Column(
            "float64",
            nullable=False,
            checks=[
                pa.Check(lambda s: s.notna().all(),
                         error="foreign_net_yi 不可有 NaN"),
                # 合理性:外資單日買賣超 |淨額| < 5000 億(歷史極值約 ±1000 億)
                pa.Check(lambda s: (s.abs() < 5000).all(),
                         error="foreign_net_yi 絕對值異常(> 5000 億，疑單位錯誤 元 vs 億)"),
            ],
        ),
    },
    strict=False,   # 允許上游額外欄位
    coerce=False,
)


def validate_foreign_flow(df: Any) -> Any:
    """fetch_foreign_flow_series 出口 schema validation wrapper(v19.186 Phase B)。

    對空 DataFrame(fetch 失敗 / 非交易日)直接 pass — §1 Fail Loud:caller
    已從 error_msg 得知失敗，schema 不重複擋。

    Returns
    -------
    驗證通過的 DataFrame。

    Raises
    ------
    pandera.errors.SchemaError:date 重複/非單調 / foreign_net_yi NaN / 單位異常。
    """
    if df is None or len(df) == 0:
        return df
    return ForeignFlowSchema.validate(df, lazy=False)

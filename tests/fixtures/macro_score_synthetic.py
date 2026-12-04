"""測試夾具（僅 tests/ 可用）：14-factor 月序列 + SPX 的**合成**資料。

2026-12-03 No-Fake Hard Rule：原住在 `services/calibration/macro_score.py::generate_synthetic_demo`
（production 0 caller，僅 2 個測試使用），整段移出產品樹。本檔**不得被產品程式 import 或讀取**。
產出值為隨機合成，不是任何真實市場資料；僅用來驗證 `compute_historical_score` 等純函式的形狀與位階覆蓋。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from services.calibration.macro_score import compute_historical_score


def generate_synthetic_demo(n_months: int = 60, seed: int = 42
                            ) -> tuple[pd.DataFrame, pd.Series]:
    """產 14-factor 月序列 + SPX 月序列，內嵌 4 段壓力 / 反彈事件供 demo。

    v18.252 起調整：base_drift 0.005→0.003、σ 0.025→0.040，壓力事件
    擴為 3 段下殺 + 1 段強反彈，逼近真實 SPX 月報酬分佈以提升校準
    命中率（消除「合成資料只漲不跌」造成 Peak/Recession 永遠錯的假象）。

    Returns
    -------
    (df_factors, spx_series)
        df_factors: DataFrame, index=monthly, 14 columns
        spx_series: SPX 月底收盤，同 index
    """
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2020-01-31", periods=n_months, freq="ME")
    # 基準正常期：擴張到復甦間漂移
    rows = []
    for i in range(n_months):
        rows.append({
            "YIELD_10Y2Y": float(rng.normal(0.6, 0.3)),
            "YIELD_10Y3M": float(rng.normal(0.8, 0.3)),
            "PMI":         float(rng.normal(51, 3)),
            "HY_SPREAD":   float(rng.normal(4.0, 0.6)),
            "M2":          float(rng.normal(5, 2)),
            "BREADTH":     float(rng.normal(0.3, 0.6)),
            "DXY":         float(rng.normal(0.0, 1.0)),
            "FED_BS":      float(rng.normal(3.0, 2.0)),
            "VIX":         float(rng.normal(18, 4)),
            "CPI":         float(rng.normal(2.5, 0.8)),
            "FEDRATE":     float(rng.normal(3.0, 1.0)),
            "UNEMP":       float(rng.normal(4.0, 0.5)),
            "PPI":         float(rng.normal(2.5, 1.5)),
            "COPPER":      float(rng.normal(0.5, 3.0)),
        })
    # 壓力事件 1：第 12-18 月（高峰→衰退，6M）
    for i in range(12, 18):
        if i >= n_months: break
        rows[i].update({
            "YIELD_10Y2Y": -0.3, "YIELD_10Y3M": -0.4,
            "PMI": 44, "HY_SPREAD": 7.5, "VIX": 35,
            "M2": -1.0, "FED_BS": -8.0, "CPI": 5.5,
        })
    # 反彈段：第 18-22 月（復甦，FED 注入流動性 + PMI 反彈）
    for i in range(18, 22):
        if i >= n_months: break
        rows[i].update({
            "PMI": 53, "HY_SPREAD": 3.8, "VIX": 16,
            "M2": 8.0, "FED_BS": 12.0, "BREADTH": 1.5,
        })
    # 壓力事件 2：第 35-42 月（中段修正）
    for i in range(35, 42):
        if i >= n_months: break
        rows[i].update({
            "YIELD_10Y2Y": -0.5, "PMI": 42, "VIX": 38,
            "HY_SPREAD": 8.0, "UNEMP": 6.5,
            "CPI": 6.0, "M2": -2.0,
        })
    # 壓力事件 3：第 50-55 月（後期震盪）
    for i in range(50, 55):
        if i >= n_months: break
        rows[i].update({
            "PMI": 46, "VIX": 28, "HY_SPREAD": 6.5,
            "DXY": 3.5, "BREADTH": -1.5,
        })
    df = pd.DataFrame(rows, index=dates)

    # SPX：跟 Macro_Score 有訊號 + 加大噪音；關鍵是「score 先動、SPX 後動」（lead 3M）
    # 真實 SPX 月報酬約 N(0.6%, 4.5%)，年化 ~7%, σ ~15%
    # 領先機制：score 在 t 月觸發 → 影響 t+3 月起的 SPX 報酬
    score = compute_historical_score(df)
    base_drift = 0.003                        # 月 0.3% = 年 ~3.7%（保守）
    noise = rng.normal(0, 0.040, n_months)    # σ=4% 接近真實
    # score lead SPX by 3 months：用 shift(3) 把 score 影響推到未來
    score_lead = pd.Series(score.values, index=score.index).shift(3).fillna(5.0)
    score_effect = (score_lead.values - 5.0) * 0.012
    monthly_rets = base_drift + score_effect + noise
    # 壓力事件對 SPX 的衝擊延後 3 個月（讓 score 真的「領先」SPX 跌）
    for i in range(15, 21):    # score 12-18 → SPX 15-21
        if i < n_months: monthly_rets[i] = rng.normal(-0.05, 0.025)
    for i in range(38, 45):    # score 35-42 → SPX 38-45
        if i < n_months: monthly_rets[i] = rng.normal(-0.04, 0.025)
    for i in range(53, 58):    # score 50-55 → SPX 53-58
        if i < n_months: monthly_rets[i] = rng.normal(-0.03, 0.020)
    spx = pd.Series(4500.0 * np.exp(np.cumsum(monthly_rets)),
                    index=dates, name="SPX")
    return df, spx

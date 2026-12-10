# -*- coding: utf-8 -*-
"""BL-0520 Cross-View 特徵化測試 C10／C11／C14（規格 #1435 c7574391683；承 `tests/test_xview_characterization.py` 慣例）。

描述現況，不代表核准現況語意。

- 只鎖「現在程式實際做的事」，**不是**規格、**不是**核准口徑；並存的多套實作一律並列鎖住，**不判定哪個正確**。
- `test_char_agreement_*`：兩條路徑今天一致；`test_char_divergence_*`：今天分歧，斷言的就是分歧；
  `test_desired_*`：期望不變量，`xfail(strict=True)`（有人靜默修好會轉紅，逼人回來更新紀錄）。
- 硬約束：只新增 tests/、不改產品碼、全合成 fixture、不連網。數值以 `round`／`approx` 比對，不鎖浮點全位數。
- C14 的行為層（`calc_macro_phase` 的 HY 警報）為本檔作者實跑核實的結果，不是讀碼推論。
- 「calc_metrics 短窗 std=0」屬「缺值當零」（missing≠0），**不鎖 0 為預期值**：現況值以 `test_char_divergence_*` 描述事實，
  期望（None）以 `xfail(strict=True)` 表達；該缺陷與 #1548 D1（<20 點→None）為同一函式 `services/fund_service.calc_metrics`。
"""
from __future__ import annotations

import sys
import types

import pandas as pd
import pytest

import _xview_fixtures as X


@pytest.fixture(autouse=True)
def _clean_caches():
    from infra.cache import clear_all_caches
    clear_all_caches()
    yield
    clear_all_caches()


@pytest.fixture
def scipy_stub(monkeypatch):
    """`portfolio_frontier` 在 import 期要 scipy.optimize；本檔只測純函式（_sharpe／annualized_moments），
    缺 scipy 的環境以替身補上 `minimize`（CI 有真的 scipy 時不動它）。"""
    try:
        import scipy.optimize  # noqa: F401
    except ImportError:
        sc = types.ModuleType("scipy")
        so = types.ModuleType("scipy.optimize")
        so.minimize = lambda *a, **k: None
        sc.optimize = so
        monkeypatch.setitem(sys.modules, "scipy", sc)
        monkeypatch.setitem(sys.modules, "scipy.optimize", so)
        sys.modules.pop("services.portfolio_frontier", None)
    yield


def _vn():
    from services.v2_domain import nav_metrics as vn
    return vn


def _pp():
    from services import portfolio_performance as pp
    return pp


def _calc(series, divs=()):
    from services.fund_service import calc_metrics
    return calc_metrics(series, list(divs))


def _rets(s):
    return s.pct_change().dropna()


# ═════════════════════════════════════════════════════════════════════════════
# C10 σ／Sharpe／Sortino／rf（#3）
# ═════════════════════════════════════════════════════════════════════════════
def test_char_agreement_c10a_sigma_three_impls_within_005():
    """描述現況，不代表核准現況語意。F-NAV(300)：D-A calc_metrics／D-B vol_pct／D-C pp 的 σ 彼此差 <0.05pp。"""
    s = X.nav_series()
    a = _calc(s)["std_1y"]
    b = _vn().vol_pct(list(s.values))
    c = _pp().metrics_from_return_series(_rets(s))["ann_vol_pct"]
    assert round(a, 2) == 11.25
    assert round(b, 3) == 11.248
    assert round(float(c), 2) == 11.27
    assert abs(a - b) < 0.05 and abs(a - c) < 0.05 and abs(b - c) < 0.05


def test_char_divergence_c10b_sharpe_rf_default_vs_zero(monkeypatch):
    """描述現況，不代表核准現況語意。同序列 Sharpe：D-A 預設 rf=0.04 → 0.76；D-C rf=0 → 1.33；差 >0.5。"""
    import services.fund_service as fs
    s = X.nav_series()
    assert fs._RF_ANNUAL == 0.04                                   # 預設（不動全域；以下只在 monkeypatch 內改）
    da = _calc(s)
    dc = _pp().metrics_from_return_series(_rets(s), rf_annual=0.0)
    assert da["sharpe"] == pytest.approx(0.76, abs=0.005) and da["sharpe_source"] == "self_calc"
    assert float(dc["sharpe"]) == pytest.approx(1.33, abs=0.005)
    assert da["sharpe"] != dc["sharpe"] and abs(da["sharpe"] - dc["sharpe"]) > 0.5


def test_char_divergence_c10b_rf_sensitivity_inside_each_impl(monkeypatch):
    """描述現況，不代表核准現況語意。rf 的來源不同：D-A 讀模組全域 `_RF_ANNUAL`；D-C 讀參數。"""
    import services.fund_service as fs
    s = X.nav_series()
    monkeypatch.setattr(fs, "_RF_ANNUAL", 0.0)
    da0 = _calc(s)
    assert da0["sharpe"] == pytest.approx(1.12, abs=0.005) and da0["sortino"] == pytest.approx(1.68, abs=0.005)
    monkeypatch.setattr(fs, "_RF_ANNUAL", 0.04)
    da4 = _calc(s)
    assert da4["sharpe"] == pytest.approx(0.76, abs=0.005) and da4["sortino"] == pytest.approx(1.12, abs=0.005)
    r = _rets(s)
    assert float(_pp().metrics_from_return_series(r, 0.0)["sharpe"]) == pytest.approx(1.33, abs=0.005)
    assert float(_pp().metrics_from_return_series(r, 0.04)["sharpe"]) == pytest.approx(0.97, abs=0.005)


def test_char_divergence_c10c_ddof_three_points():
    """描述現況，不代表核准現況語意。[100,102,101]：vol_pct（ddof0）≈23.66 vs pp（ddof1）≈33.45，比值 √(1/2)。"""
    s = pd.Series([100.0, 102.0, 101.0], index=pd.bdate_range("2025-01-01", periods=3))
    vn_v = _vn().vol_pct(list(s.values))
    pp_v = float(_pp().metrics_from_return_series(_rets(s))["ann_vol_pct"])
    assert vn_v == pytest.approx(23.656, abs=0.01) and pp_v == pytest.approx(33.45, abs=0.01)
    assert vn_v / pp_v == pytest.approx(0.7072, abs=0.001)


def test_char_divergence_c10c_six_points_vol_pct_vs_pp():
    """描述現況，不代表核准現況語意。六點：vol_pct≈22.99、pp≈25.7（兩個實作的 σ 並存）。

    ⚠️ `calc_metrics.std_1y` 在此窗為「缺值當零」(missing≠0)，**不鎖其值**；期望見下方 xfail。"""
    s = pd.Series([100, 102, 101, 103, 102, 104], index=pd.bdate_range("2025-01-01", periods=6), dtype=float)
    assert _vn().vol_pct(list(s.values)) == pytest.approx(22.989, abs=0.01)
    assert float(_pp().metrics_from_return_series(_rets(s))["ann_vol_pct"]) == pytest.approx(25.7, abs=0.01)
    # 刻意不鎖 std_1y 的現況值：該值為「缺值當零」(missing≠0)，期望見 test_desired_std_short_window_is_none（xfail strict）


@pytest.mark.xfail(strict=True, reason="missing≠0 待修：calc_metrics 短窗(<20 點) std 應為 None 而非 0（同函式＝#1548 D1 修正範圍）")
def test_desired_std_short_window_is_none():
    """期望不變量（非核准語意）：資料不足以估 σ 時不得回 0。#1548 合併後此測試會 XPASS(strict) 轉紅，屆時移除 xfail 即可。"""
    s = pd.Series([100, 102, 101, 103, 102, 104], index=pd.bdate_range("2025-01-01", periods=6), dtype=float)
    assert _calc(s)["std_1y"] is None


def test_char_divergence_c10d_window_label_multi_cn_1y_2y_values():
    """描述現況，不代表核准現況語意。F-NAV(300)（<3 年）：std_multi_cn 的 1年／2年值與 5年 缺值；
    `std_3y` 此窗在輸出 dict 缺席。**不鎖 '3年' 欄的值**（見下方 xfail：以 2 年值冒充 3 年值屬 incomplete≠complete）。"""
    m = _calc(X.nav_series())
    mc = m["std_multi_cn"]
    assert m.get("std_3y") is None                       # 輸出 dict 沒有 std_3y key（缺席／None 皆「未取得」）
    assert round(float(mc["1年"]), 2) == 11.25 and round(float(mc["2年"]), 2) == 11.26
    assert mc["5年"] is None


@pytest.mark.xfail(strict=True, reason="incomplete≠complete 待修：<3 年資料時 std_multi_cn['3年'] 不應以 2 年窗值冒充，應為 None 或標示涵蓋不足")
def test_desired_std_multi_cn_3y_is_none_when_history_under_3y():
    """期望不變量（非核准語意）：300 點（~1.1 年）不足 3 年，'3年' 欄不得有數值。現況＝沿用 2 年窗值（fund_service.py:434-436）。"""
    mc = _calc(X.nav_series())["std_multi_cn"]
    assert mc["3年"] is None


# ═════════════════════════════════════════════════════════════════════════════
# C11 Calmar／MaxDD（#4）
# ═════════════════════════════════════════════════════════════════════════════
def test_char_divergence_c11a_calmar_threshold_300_points():
    """描述現況，不代表核准現況語意。F-NAV(300)：calc_metrics calmar=None（<756 日門檻）、pp calmar=5.65（無門檻）；MaxDD 各口徑約 −2.65。"""
    from services.portfolio_service import compute_max_drawdown
    s = X.nav_series()
    m = _calc(s)
    p = _pp().metrics_from_return_series(_rets(s))
    assert m["calmar"] is None and float(p["calmar"]) == pytest.approx(5.65, abs=0.005)
    assert m["max_drawdown"] == pytest.approx(-2.65, abs=0.005)
    assert compute_max_drawdown(s)["max_dd_pct"] == pytest.approx(-2.6481, abs=0.0001)
    assert _vn().drawdown_pct(list(s.values)) == pytest.approx(-2.6481, abs=0.0001)
    assert float(p["max_drawdown_pct"]) == pytest.approx(-2.65, abs=0.005)


def test_char_agreement_c11a_calmar_cagr_long_series():
    """描述現況，不代表核准現況語意。F-NAV-L(800)：calc_metrics 與 pp 的 calmar 皆 2.96、ret_3y_ann_tr＝pp cagr＝9.63；MaxDD 僅四捨五入差。"""
    from services.portfolio_service import compute_max_drawdown
    s = X.nav_series_long()
    m = _calc(s)
    p = _pp().metrics_from_return_series(_rets(s))
    assert m["calmar"] == pytest.approx(2.96, abs=0.005) and float(p["calmar"]) == pytest.approx(2.96, abs=0.005)
    assert m["ret_3y_ann_tr"] == pytest.approx(9.63, abs=0.005) and float(p["cagr_pct"]) == pytest.approx(9.63, abs=0.005)
    assert m["max_drawdown"] == pytest.approx(-3.25, abs=0.005)
    assert compute_max_drawdown(s)["max_dd_pct"] == pytest.approx(-3.2497, abs=0.0001)


def test_char_divergence_c11b_total_return_vs_price_maxdd():
    """描述現況，不代表核准現況語意。F-DIV-MDD：含息(TR 還原) MaxDD 0.0 vs 價格口徑 −4.92 並存；
    同組 ret_1y(價) −2.48 vs ret_1y_total(含息) 2.57。**不鎖該 fixture 的 sharpe（除零邊界人工值）**。"""
    from services.portfolio_service import compute_max_drawdown
    s, divs = X.nav_div_mdd()
    m = _calc(s, divs)
    assert m["max_drawdown"] == 0.0                                          # TR 還原後無回撤
    assert compute_max_drawdown(s)["max_dd_pct"] == pytest.approx(-4.9167, abs=0.0001)
    assert _vn().drawdown_pct(list(s.values)) == pytest.approx(-4.9167, abs=0.0001)
    assert float(_pp().metrics_from_return_series(_rets(s))["max_drawdown_pct"]) == pytest.approx(-4.92, abs=0.005)
    assert m["ret_1y"] == pytest.approx(-2.48, abs=0.005) and m["ret_1y_total"] == pytest.approx(2.57, abs=0.005)
    assert m["annual_div_rate"] == pytest.approx(5.1, abs=0.005)


def _fund_b():
    return X.nav_series(drift=0.0002, amp=0.008, w=1.3)


def test_char_agreement_c11c_frontier_moments_and_sharpe(scipy_stub):
    """描述現況，不代表核准現況語意。兩檔 A（預設）、B(drift 0.0002, amp 0.008, w 1.3)：年化 mu／vol 與 `_sharpe`(0.5/0.5, rf0)。"""
    import numpy as np
    from services import portfolio_frontier as pf
    rdf, codes, _exc, why = pf.aligned_returns_matrix({"A": X.nav_series(), "B": _fund_b()})
    assert why is None and codes == ["A", "B"]
    mu, sig, _ = pf.annualized_moments(rdf)
    assert mu == pytest.approx([0.14577731, 0.04938355], abs=1e-6)
    assert np.sqrt(np.diag(sig)) == pytest.approx([0.11266991, 0.09005691], abs=1e-6)
    ret, vol, sh = pf._sharpe(np.array([0.5, 0.5]), mu, sig, 0.0)
    assert (ret, vol, sh) == pytest.approx((0.09758042977285507, 0.07194234374612721, 1.3563699025041565), abs=1e-6)


def test_char_divergence_c11c_performance_metrics_twd_basis_vs_native():
    """描述現況，不代表核准現況語意。USD 基金 B + fx 30→33：TWD 換算口徑（含匯損益）與未換算口徑並存。"""
    a, b = X.nav_series(), _fund_b()
    fx = pd.Series([30.0 + 3.0 * i / (len(a) - 1) for i in range(len(a))], index=a.index)
    w = {"A": 0.5, "B": 0.5}
    with_fx = _pp().performance_metrics({"A": a, "B": b}, w, 0.0, ccy_by_code={"A": "TWD", "B": "USD"}, fx_series=fx)
    no_fx = _pp().performance_metrics({"A": a, "B": b}, w, 0.0)
    assert (with_fx["ann_return_pct"], with_fx["ann_vol_pct"], with_fx["sharpe"], with_fx["max_drawdown_pct"]) \
        == pytest.approx((14.47, 7.2, 2.01, -1.69), abs=0.011)
    assert (no_fx["ann_return_pct"], no_fx["ann_vol_pct"], no_fx["sharpe"], no_fx["max_drawdown_pct"]) \
        == pytest.approx((9.96, 7.19, 1.39, -1.74), abs=0.011)
    assert with_fx["ann_return_pct"] != no_fx["ann_return_pct"]


# ═════════════════════════════════════════════════════════════════════════════
# C14 HY／VIX 門檻（#1/#2）— 常數對常數
# ═════════════════════════════════════════════════════════════════════════════
def test_char_divergence_c14a_hy_yellow_two_constants():
    """描述現況，不代表核准現況語意。`macro_buckets._HY_YELLOW`=4.0 vs `services.macro._helpers._HY_YELLOW`=6.0；
    後者數值等於前者的紅線（helpers 的「yellow」變數實為 mb 的紅線值）。"""
    import shared.macro_buckets as mb
    from services.macro import _helpers as h
    assert mb._HY_YELLOW == 4.0 and mb._HY_RED == 6.0
    assert h._HY_YELLOW == 6.0
    assert h._HY_YELLOW != mb._HY_YELLOW and h._HY_YELLOW == mb._HY_RED
    assert h._HY_THR["stoplight"]["yellow_below"] == 6.0


def test_char_agreement_c14b_vix_constants_agree():
    """描述現況，不代表核准現況語意。VIX 黃/紅/panic 三處同值（防回歸）：22／30／30。"""
    import shared.macro_buckets as mb
    from services import risk_radar as rr
    from services.macro import action_light as al
    assert mb._VIX_YELLOW == rr.RADAR_VIX_YELLOW == 22.0
    assert mb._VIX_RED == rr.RADAR_VIX_RED == al._VIX_PANIC == 30.0


def test_char_divergence_c14c_vix_calm_vs_yellow_coexist():
    """描述現況，不代表核准現況語意。VIX「平靜」卡 18.0 與黃線 22.0 並存（語意不同、同卡出現；不判定口徑）。"""
    import shared.macro_buckets as mb
    from services.macro import us_indicators as ui
    assert ui._VIX_SNAPSHOT_CALM == 18.0 and mb._VIX_YELLOW == 22.0
    assert ui._VIX_SNAPSHOT_CALM != mb._VIX_YELLOW


def test_char_divergence_c14_behaviour_hy_spread_alert_threshold_is_helpers_6():
    """描述現況，不代表核准現況語意。**實跑核實（非讀碼）**：`calc_macro_phase` 的 HY 警報以 helpers 的 6.0 為界——
    HY=5.0（已高於 mb 黃線 4.0）不出「信用利差」警報；HY=6.5 才出。DangerSpec 規格表（mb）則把 4.0 標為黃線。"""
    import shared.macro_buckets as mb
    from services.macro.us_indicators import calc_macro_phase

    def _alerts(hy):
        ind = {"HY_SPREAD": {"value": hy, "score": 0, "weight": 1.0}}
        return [a for a in calc_macro_phase(ind)["alerts"] if "信用利差" in a]

    spec = next(d for d in mb.BUCKET_DANGER_SPECS if d.key == "hy_spread")
    assert spec.direction == "high_bad" and spec.yellow == 4.0 and spec.red == 6.0
    assert _alerts(5.0) == []
    assert len(_alerts(6.5)) == 1

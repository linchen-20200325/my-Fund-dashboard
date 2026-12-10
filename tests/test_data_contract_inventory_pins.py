"""資料契約盤點的釘子（離線、純讀、不取數、不增列舉）。

釘住四件「文件與程式必須同步」的事實，漂移即紅，讓缺口維持可見而不是靜默：
1. 八類鍵（`HEALTH_CATEGORY_KEYS`）＝ r06「基金八類」與 F5 §1 第 4 點所列名稱與順序。
2. 需求去重事實：`DOMAIN_ORDER`（12）與 `INDICATOR_SPECS`（7）以 (來源, 序列) 為需求身份，
   唯一重疊＝Yahoo `^VIX`（`vix`／`vol_index`；GPT c7500617473「1 個需求 ID」）→ 有來源需求 11、無來源 domain 7。
3. 類別對映現況：`DEFAULT_ROW_CATEGORY` 只涵蓋 5 個有來源 domain；其餘 7 個 domain 與 7 個 spec 鍵**沒有類別對映**
   （缺口登記於 #1435；本測只釘現況，不替它們指定類別）。
4. F5 §1 第 5 點的敘述（「其餘六類沒有任何應有項清單」）與程式現況的張力：fx／macro_cycle 對應的
   spec 鍵確實存在（fx_twd_per_usd、leading_index、coincident_index）→ 本測釘「它們存在且未被分類」，文件修訂屬 C／GPT。
"""
from __future__ import annotations

import re
from pathlib import Path

from services.v2_tables import market_indicator as mi
from services.v2_tables import market_view as mv
from ui_v3.viewmodels import settings_health as sh

_ROOT = Path(__file__).resolve().parent.parent
_R06 = _ROOT / "docs" / "design" / "new_ui2_current_target_r06_2026_12_07.md"
_F5 = _ROOT / "docs" / "design" / "new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md"

# domain 鍵 → 需求身份（來源, 序列）；無正式來源者為 None（取自 market_view 的來源常數，不手寫字串）
_DOMAIN_DEMAND = {
    mv.DOMAIN_VIX: ("Yahoo", mv.VIX_TICKER),
    mv.DOMAIN_TAIEX: ("Yahoo", mv.TAIEX_TICKER),
    mv.DOMAIN_SP500: ("Yahoo", mv.SP500_TICKER),
    mv.DOMAIN_US10Y: ("FRED", mv.US10Y_SERIES),
    mv.DOMAIN_US2Y: ("FRED", mv.US2Y_SERIES),
}


def _r06_category_names() -> tuple[str, ...]:
    line = next(ln for ln in _R06.read_text(encoding="utf-8").splitlines() if ln.startswith("基金八類："))
    body = line.split("：", 1)[1]
    return tuple(re.findall(r"(?:^|、)([a-z_]+)（", body))


def _f5_category_names() -> tuple[str, ...]:
    text = _F5.read_text(encoding="utf-8")
    m = re.search(r"（`HEALTH_CATEGORY_KEYS`：([a-z_／]+)）", text)
    assert m, "F5 §1 第 4 點的八類鍵列舉消失（文件漂移）"
    return tuple(m.group(1).split("／"))


def test_eight_categories_match_code_r06_and_f5_in_order():
    assert sh.HEALTH_CATEGORY_KEYS == _r06_category_names() == _f5_category_names()
    assert len(sh.HEALTH_CATEGORY_KEYS) == 8


def test_domain_order_and_indicator_specs_sizes():
    assert len(mv.DOMAIN_ORDER) == 12 and len(set(mv.DOMAIN_ORDER)) == 12
    assert len(mi.INDICATOR_SPECS) == 7


def test_demand_identity_overlap_is_exactly_yahoo_vix():
    spec_ids = {k: tuple(v["source"]) for k, v in mi.INDICATOR_SPECS.items()}
    assert len(set(spec_ids.values())) == 7                       # spec 之間無重複需求
    overlap = set(_DOMAIN_DEMAND.values()) & set(spec_ids.values())
    assert overlap == {("Yahoo", "^VIX")}
    assert spec_ids["vol_index"] == ("Yahoo", "^VIX") and _DOMAIN_DEMAND[mv.DOMAIN_VIX] == ("Yahoo", "^VIX")
    sourced = set(_DOMAIN_DEMAND.values()) | set(spec_ids.values())
    sourceless = [d for d in mv.DOMAIN_ORDER if d not in _DOMAIN_DEMAND]
    assert len(sourced) == 11                                     # 5 + 7 − 1（VIX 只計一次）
    assert sorted(sourceless) == sorted(mv._MISSING_DOMAINS)      # 無來源 domain 恰為 _MISSING_DOMAINS
    assert len(sourceless) == 7                                   # 已定義但無合法來源＝需求缺口，不縮分母（r06 §3）


def test_category_mapping_covers_only_five_sourced_domains_today():
    """KNOWN-GAP PIN：合法補類別時同步改本測。"""
    assert set(sh.DEFAULT_ROW_CATEGORY) == set(_DOMAIN_DEMAND)
    assert set(sh.DEFAULT_ROW_CATEGORY) <= set(mv.DOMAIN_ORDER)
    uncategorised_domains = set(mv.DOMAIN_ORDER) - set(sh.DEFAULT_ROW_CATEGORY)
    assert uncategorised_domains == set(mv._MISSING_DOMAINS)      # 7 個
    # INDICATOR_SPECS 七鍵（含 fx／NDC 領先同時指標）沒有任何類別對映（缺口；不在此替它們指定）
    assert not set(mi.INDICATOR_SPECS) & set(sh.DEFAULT_ROW_CATEGORY), (
        "KNOWN-GAP PIN：合法補類別時同步改本測")


def test_fx_and_macro_cycle_have_existing_spec_keys_though_f5_says_no_list():
    """F5 §1 第 5 點稱 fx／macro_cycle 沒有應有項清單；程式已有對應 spec 鍵（尚未歸類）→ 文件張力釘住。"""
    assert {"fx_twd_per_usd", "leading_index", "coincident_index"} <= set(mi.INDICATOR_SPECS)
    assert "fx" in sh.HEALTH_CATEGORY_KEYS and "macro_cycle" in sh.HEALTH_CATEGORY_KEYS
    assert sh.PHASE_1A_COVERAGE["fx"] == sh.COVERAGE_NOT_EVALUATED
    assert sh.PHASE_1A_COVERAGE["macro_cycle"] == sh.COVERAGE_NOT_EVALUATED, (
        "KNOWN-GAP PIN：合法補類別時同步改本測")

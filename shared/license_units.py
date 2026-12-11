"""公開路徑落地閘：腳本寫入 `data_cache/`、`cache/nav/` 前，依 `config/source_license.json` 判定（fail-closed）。

單一對應表（本檔唯一一處）：腳本的 dataset／來源名 → 登記簿單位 `<table>:<series／symbol>`。
判定一律沿用 `shared.source_license.is_public_allowed`（未登記／tos_restricted／third_party_licensed／NV／
證據欄缺／review_by 過期 ＝ 不得寫入）。上述兩個目錄屬 repo 可公開路徑，故只用 public 閘，不提供 local 繞道
（AI2 核可 #1435 c7573846070）。純函式；不讀不寫任何資料檔（除讀登記簿）。
"""
from __future__ import annotations

from typing import Any, Iterable

from shared.source_license import classify, is_public_allowed, load_registry

# update_macro_history：dataset → 單位（fred_indicators 依實際 series 展開）
_MACRO_FIXED_UNITS: dict[str, tuple[str, ...]] = {
    "vix_history": ("global_index:VIX",),
    "spx_history": ("global_index:SPX",),
    "twii_history": ("global_index:TWII",),
}
_FRED_DATASET = "fred_indicators"

# fetch_nav_cache：來源名 → 單位。MoneyDJ 兩種來源對應登記簿 `moneydj:*`；其餘來源未登記＝fail-closed（單位仍明列，
# 便於日後 GPT 裁示後在登記簿補登即可放行，無須改程式）。
NAV_SOURCE_UNITS: dict[str, str] = {
    "moneydj": "moneydj:nav",
    "moneydj_30d": "moneydj:nav",
    "tdcc": "tdcc:nav",
    "allianzgi": "allianzgi:nav",
    "yahoo_finance": "yahoo_finance:nav",
    "yahoo_chart": "yahoo_finance:nav",   # get_latest_nav_with_meta 的 source 標籤（Yahoo Chart REST，與 yahoo_finance 同源）：映射到 tos_restricted 單位＝只會擋、不放行（O1 N-2）
    "bank_platform": "bank_platform:nav",
    "cnyes": "cnyes:nav",
    "sitca": "sitca:nav",
    "morningstar": "morningstar:nav",
}

# 匯率來源（`get_latest_fx_with_meta` 回傳的 source 標籤）→ 單位。`fred:<SERIES>` 依實際 series 展開為 `fred_macro:<SERIES>`
# （逐 series 明列，不借萬用）。未列名來源 → `unlisted_source:<name>`（必判未登記＝擋）。
FX_SOURCE_UNITS: dict[str, str] = {
    "yahoo_chart": "fx_rate:yahoo_chart",
    "open.er-api": "fx_rate:open.er-api",
    "frankfurter": "fx_rate:frankfurter",
}


def macro_units(dataset: str, fred_series: Iterable[str] = ()) -> list[str]:
    """dataset → 登記簿單位清單；未知 dataset → 回含 `unknown_dataset:<name>`（必判未登記＝擋）。"""
    if dataset == _FRED_DATASET:
        return [f"fred_macro:{s}" for s in fred_series]
    return list(_MACRO_FIXED_UNITS.get(dataset, (f"unknown_dataset:{dataset}",)))


def nav_unit(source: str) -> str:
    """NAV 來源名 → 單位；未列名來源（含 cache_only／unknown／空字串）→ `unlisted_source:<name>`（必判未登記＝擋）。"""
    return NAV_SOURCE_UNITS.get(str(source or "").strip(), f"unlisted_source:{source}")


def fx_unit(source: str) -> str:
    """匯率來源標籤 → 單位（`fred:<S>` → `fred_macro:<S>`）；未列名／空 → `unlisted_source:<name>`（必判未登記＝擋）。"""
    src = str(source or "").strip()
    if src.startswith("fred:") and len(src) > len("fred:"):
        return f"fred_macro:{src[len('fred:'):]}"
    return FX_SOURCE_UNITS.get(src, f"unlisted_source:{source}")


def check_units(units: Iterable[str], reg: dict[str, Any] | None = None) -> dict[str, tuple[bool, str]]:
    """逐單位判定 → {unit: (可寫入, 理由)}；登記簿讀取失敗 → raise（Fail Loud，不靜默放行）。"""
    reg = reg or load_registry()
    out: dict[str, tuple[bool, str]] = {}
    for u in units:
        ok = is_public_allowed(u, reg)
        cls, why = classify(u, reg)
        out[u] = (ok, f"{cls}：{why}" if why else cls)
    return out

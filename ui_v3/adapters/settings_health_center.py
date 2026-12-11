# -*- coding: utf-8 -*-
"""⚙️ 資料健康中心的 view model 組裝（純函式、無 I/O、不取數）。

輸入：同 session 市場頁**已產生**的 `HealthSnapshot`（或 None＝這次還沒有快照）。輸出：`CenterModel`（健康度＋①取得完整度＋③新鮮度）。
- 沒有快照 → 八類全 `not_evaluated`、沒有任何列：同一個架構、誠實「尚未評估」；不要求先開市場、不自動取數。
- 有快照 → 只有市場／利率 covered（Phase 1A 現況 = 當前合法資料覆蓋邊界）；其餘六類 not_evaluated。
- 應有項清單（分母）一律 None：獨立母集尚未確定（F5 §2；r06 §3），故不造比例、不以已產生列或 193／37／8 當分母。
- 新鮮度延遲算式＝`services.v2_domain.freshness.delay_days`（SSOT；帶 `tz=` 台北，守衛 test_ui_v3_freshness_tz_guard）。
"""
from __future__ import annotations

import functools
from typing import Optional

from services.v2_domain.freshness import delay_days
from ui_v3.adapters.market_page import TAIPEI
from ui_v3.viewmodels import settings_health as sh
from ui_v3.viewmodels import settings_health_axes as ax
from ui_v3.viewmodels import settings_health_completeness as sc
from ui_v3.viewmodels import settings_health_freshness as sf
from ui_v3.viewmodels.settings_health_center import CenterModel

__all__ = ("build_center",)

_NONE_EVALUATED = {k: sh.COVERAGE_NOT_EVALUATED for k in sh.HEALTH_CATEGORY_KEYS}


def build_center(snapshot: Optional[sh.HealthSnapshot]) -> CenterModel:
    """快照（或 None）→ 健康中心模型。純函式：同輸入同輸出；不讀時間、不取數。"""
    if snapshot is not None and not isinstance(snapshot, sh.HealthSnapshot):
        raise TypeError(f"snapshot 型別錯誤：{type(snapshot).__name__}（不猜、不忽略）")
    if snapshot is None:
        health = sh.build_settings_health((), row_category=sh.DEFAULT_ROW_CATEGORY, coverage=_NONE_EVALUATED)
    else:
        health = sh.build_from_snapshot(snapshot)
    completeness = sc.build_completeness(health, expected_items={k: None for k in sh.HEALTH_CATEGORY_KEYS})
    freshness = sf.build_freshness(health, delay_fn=functools.partial(delay_days, tz=TAIPEI))
    # ②④：母集（應檢查／應分析項目鍵）與必要檢查清單皆未核＝None → population_undefined（無從計數≠0；不造比例）。P1 候選純函式，掛載前不改此規則。
    correctness = ax.build_correctness(None, ())
    onebrain = ax.build_onebrain_completeness(None, None, ())
    return CenterModel(health, completeness, freshness, snapshot is not None, correctness, onebrain)

# -*- coding: utf-8 -*-
"""⚙️ 資料健康中心的 view model（frozen、建構時驗證；純 Python、無 streamlit／services／I/O）。組裝見 `ui_v3/adapters/settings_health_center.py`。"""
from __future__ import annotations

from dataclasses import dataclass

from ui_v3.viewmodels import settings_health as sh
from ui_v3.viewmodels import settings_health_axes as ax
from ui_v3.viewmodels import settings_health_completeness as sc
from ui_v3.viewmodels import settings_health_freshness as sf

__all__ = ("CenterModel",)


@dataclass(frozen=True)
class CenterModel:
    health: sh.SettingsHealthModel
    completeness: sc.CompletenessModel
    freshness: sf.FreshnessModel
    has_snapshot: bool
    correctness: ax.CorrectnessAxis
    onebrain: ax.OneBrainAxis

    def __post_init__(self) -> None:
        if not isinstance(self.health, sh.SettingsHealthModel) or not isinstance(self.completeness, sc.CompletenessModel) \
                or not isinstance(self.freshness, sf.FreshnessModel):
            raise TypeError("CenterModel 的三個模型型別錯誤")
        if not isinstance(self.correctness, ax.CorrectnessAxis) or not isinstance(self.onebrain, ax.OneBrainAxis):
            raise TypeError("②④ 必須是 CorrectnessAxis／OneBrainAxis（P1 候選純函式）")
        if not isinstance(self.has_snapshot, bool):
            raise TypeError("has_snapshot 必須是 bool")
        if not self.has_snapshot and self.health.covered_keys:
            raise ValueError("沒有快照卻有 covered 類別（不得冒充已評估）")

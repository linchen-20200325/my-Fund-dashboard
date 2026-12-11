# -*- coding: utf-8 -*-
"""⚙️ 資料健康中心的 view model（frozen、建構時驗證；純 Python、無 streamlit／services／I/O）。組裝見 `ui_v3/adapters/settings_health_center.py`。"""
from __future__ import annotations

from dataclasses import dataclass

from ui_v3.viewmodels import settings_health as sh
from ui_v3.viewmodels import settings_health_axes as ax
from ui_v3.viewmodels import settings_health_completeness as sc
from ui_v3.viewmodels import settings_health_freshness as sf

__all__ = ("CenterModel", "PUBLISH_REASONS", "RIGHTS_REASONS", "REASON_PUBLISH_RULE_UNVERIFIED", "REASON_CALENDAR_NOT_COVERING",
           "REASON_RESTRICTED_SOURCE_ISOLATED", "REASON_SOURCE_RIGHTS_UNVERIFIED", "published_reason", "rights_reason")

# GPT c7581269117（12/11 最新資料版本與 NAV 事故差額裁定）：下列兩組原因碼各自分立、互不併用（有測試鎖）。
REASON_PUBLISH_RULE_UNVERIFIED = "publish_rule_unverified"      # 發布規則（週期／時區／日曆）未核
REASON_CALENDAR_NOT_COVERING = "calendar_not_covering"          # 規則已核但日曆未涵蓋該日（現況沒有任何來源走到這裡）
REASON_RESTRICTED_SOURCE_ISOLATED = "restricted_source_isolated"  # 來源已隔離（狀態；不是授權結論）
REASON_SOURCE_RIGHTS_UNVERIFIED = "source_rights_unverified"    # 來源權利未核（權利軸；與隔離分立）
PUBLISH_REASONS = (REASON_PUBLISH_RULE_UNVERIFIED, REASON_CALENDAR_NOT_COVERING)
RIGHTS_REASONS = (REASON_RESTRICTED_SOURCE_ISOLATED, REASON_SOURCE_RIGHTS_UNVERIFIED)


def published_reason(rule_verified: bool = False, calendar_covers: bool = True) -> str:
    """發布（可得）時點無法判定的原因：規則未核與日曆未涵蓋分立。fail-closed：現況無已核規則，且即使呼叫端宣稱規則已核且日曆涵蓋，
    本層仍沒有可顯示「已判定」的發布時點（發布時點只取來源自報值，本層沒有）→ 一律回 publish_rule_unverified，絕不回空字串。
    只有「規則已核但日曆未涵蓋」才回 calendar_not_covering。"""
    # ⚠️ (True, True)＝規則已核且日曆涵蓋：目前**不可達**（沒有任何來源有已核發布規則）。日後接線時必須改走時程判定（P1 assess_release_freshness），
    #    不得沿用本函式回 publish_rule_unverified 當結果。
    if rule_verified and not calendar_covers:
        return REASON_CALENDAR_NOT_COVERING
    return REASON_PUBLISH_RULE_UNVERIFIED


def rights_reason(reason_code) -> str:
    """列的來源權利面：隔離＝restricted_source_isolated；其餘＝source_rights_unverified。
    ⚠️「非隔離＝source_rights_unverified」是**保守預設**（fail-closed），不是逐源核證結果；皆為『狀態』，不是已授權／未授權結論。
    日後逐源權利以 `config/source_license.json`（SSOT）輸入為準；現況不接 registry（本層沒有權利資料，不自行推斷）。"""
    return REASON_RESTRICTED_SOURCE_ISOLATED if reason_code == REASON_RESTRICTED_SOURCE_ISOLATED else REASON_SOURCE_RIGHTS_UNVERIFIED


@dataclass(frozen=True)
class CenterModel:
    health: sh.SettingsHealthModel
    completeness: sc.CompletenessModel
    freshness: sf.FreshnessModel
    has_snapshot: bool
    correctness: ax.CorrectnessAxis
    onebrain: ax.OneBrainAxis
    diagnostics: tuple = ()      # 邊界隔離的診斷碼（類別名／代碼，不含原始訊息）

    def __post_init__(self) -> None:
        if not isinstance(self.health, sh.SettingsHealthModel) or not isinstance(self.completeness, sc.CompletenessModel) \
                or not isinstance(self.freshness, sf.FreshnessModel):
            raise TypeError("CenterModel 的三個模型型別錯誤")
        if not isinstance(self.diagnostics, tuple) or not all(isinstance(d, str) for d in self.diagnostics):
            raise TypeError("diagnostics 必須是 str tuple")
        if not isinstance(self.correctness, ax.CorrectnessAxis) or not isinstance(self.onebrain, ax.OneBrainAxis):
            raise TypeError("②④ 必須是 CorrectnessAxis／OneBrainAxis（P1 候選純函式）")
        if not isinstance(self.has_snapshot, bool):
            raise TypeError("has_snapshot 必須是 bool")
        if not self.has_snapshot and self.health.covered_keys:
            raise ValueError("沒有快照卻有 covered 類別（不得冒充已評估）")

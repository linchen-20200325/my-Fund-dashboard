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
import logging
from typing import Callable, List, Optional

from services.v2_domain.freshness import delay_days
from ui_v3.adapters.market_page import TAIPEI
from ui_v3.viewmodels import settings_health as sh
from ui_v3.viewmodels import settings_health_axes as ax
from ui_v3.viewmodels import settings_health_completeness as sc
from ui_v3.viewmodels import settings_health_freshness as sf
from ui_v3.viewmodels.settings_health_center import CenterModel

__all__ = ("build_center", "isolating_delay_fn")

_LOG = logging.getLogger(__name__)

_NONE_EVALUATED = {k: sh.COVERAGE_NOT_EVALUATED for k in sh.HEALTH_CATEGORY_KEYS}


def isolating_delay_fn(delay_fn: Callable[[str, str], int], diagnostics: List[str]) -> Callable[[str, str], int]:
    """UI 邊界：只隔離「單一項」的延遲算式失敗，不拖垮全頁，也不吞成 ok。
    - 預期失敗（ValueError／TypeError／OverflowError：格式、時區、值域）→ 診斷碼 `delay_fn_rejected@序號`，該項由 VM 標 `delay_unreadable`（無法判定）；
    - 意外例外（其他 Exception＝程式錯誤）→ 仍 **logging.exception 大聲記錄**＋診斷碼 `delay_fn_error:<類別>@序號`，只隔離該項（VM 當無法判定）；不回傳假的延遲值；
    - 回傳非 int／bool（呼叫端 bug）→ 診斷碼 `delay_fn_bad_return@序號`，同樣只隔離該項。診斷只放類別名／代碼／序號，不放原始訊息或 key（可能含私值）。MemoryError／RecursionError 不隔離（log 後重拋）。"""
    n = [0]   # 序號（第幾次呼叫＝第幾個被評估的列，從 1 起）：定位多項失敗，不放 key／代號等私值

    def wrapped(as_of: str, fetched_at: str) -> int:
        n[0] += 1
        at = f"@{n[0]}"
        try:
            days = delay_fn(as_of, fetched_at)
        except (MemoryError, RecursionError):
            _LOG.exception("delay_fn 資源型錯誤（不隔離，重新拋出）")
            raise                                  # 資源型錯誤不可被吞
        except (ValueError, TypeError, OverflowError):
            diagnostics.append(f"delay_fn_rejected{at}")
            raise ValueError("delay_fn 拒絕輸入") from None
        except Exception as exc:  # noqa: BLE001 — 邊界隔離單項，但不靜默：記 log＋診斷碼，絕不當作 ok
            _LOG.exception("delay_fn 意外錯誤（已隔離單一項）")
            diagnostics.append(f"delay_fn_error:{type(exc).__name__}{at}")
            raise ValueError("delay_fn 意外錯誤") from None
        if isinstance(days, bool) or not isinstance(days, int):
            diagnostics.append(f"delay_fn_bad_return{at}")
            raise ValueError("delay_fn 回傳型別錯誤")
        return days
    return wrapped


def build_center(snapshot: Optional[sh.HealthSnapshot], *, delay_fn: Optional[Callable[[str, str], int]] = None) -> CenterModel:
    """快照（或 None）→ 健康中心模型。純函式：同輸入同輸出；不讀時間、不取數。"""
    if snapshot is not None and not isinstance(snapshot, sh.HealthSnapshot):
        raise TypeError(f"snapshot 型別錯誤：{type(snapshot).__name__}（不猜、不忽略）")
    if snapshot is None:
        health = sh.build_settings_health((), row_category=sh.DEFAULT_ROW_CATEGORY, coverage=_NONE_EVALUATED)
    else:
        health = sh.build_from_snapshot(snapshot)
    completeness = sc.build_completeness(health, expected_items={k: None for k in sh.HEALTH_CATEGORY_KEYS})
    diagnostics: List[str] = []
    base_fn = delay_fn if delay_fn is not None else functools.partial(delay_days, tz=TAIPEI)
    freshness = sf.build_freshness(health, delay_fn=isolating_delay_fn(base_fn, diagnostics))
    # ②④：母集（應檢查／應分析項目鍵）與必要檢查清單皆未核＝None → population_undefined（無從計數≠0；不造比例）。P1 候選純函式，掛載前不改此規則。
    correctness = ax.build_correctness(None, ())
    onebrain = ax.build_onebrain_completeness(None, None, ())
    return CenterModel(health, completeness, freshness, snapshot is not None, correctness, onebrain, tuple(diagnostics))

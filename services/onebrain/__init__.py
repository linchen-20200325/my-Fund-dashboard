"""services/onebrain/ -- OneBrain OB-B 最小離線切片（僅型別、介面、純核心）。

授權依據：`DEC-2026-11-20-01`（客戶本人 2026-11-20 逐字確認；範圍以該逐字原文為準）。

本套件只含：Provider-neutral 型別、抽象介面、結構化錯誤／降級狀態、證據准入與頁面投影純核心。
本套件**不含任何假 Provider、假證據或示範資料**（No-Fake Hard Rule；測試替身只在 `tests/fixtures/`）。

本套件**不得**：
- 被任何 production 路徑、頁面或 UI import（由 `tests/test_onebrain_offline_guard.py` 守）；
- 使用真實 Provider、SDK、金鑰、環境變數、網路、檔案系統、prompt、Digest、Risk Cap 或投資行動。

本檔刻意只有這段說明：沒有 import、沒有 re-export、沒有執行期副作用。
"""

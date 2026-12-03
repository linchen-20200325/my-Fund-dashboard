# PRODUCT.md — 產品現況（控制器視角；只放現役、可連結的事實）

> 本檔**不是**第二個產品 SSOT。產品規格／授權／證據仍以 #1296 與 repo 既有 SSOT 為準；此處只放控制器需要的最小錨點，未核欄位標 **UNKNOWN**。

| 項目 | 現況 | 錨點 |
|---|---|---|
| 唯一正式任務狀態 | **#1296**（試行期暫為唯一；pilot 不生第二正式來源） | https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7378154265 |
| 改革核准 | 客戶 2026-12-03：產品交付優先暨 AI 無記憶依賴工程架構 | 同上 |
| 角色 | 產品總管＝ChatGPT（唯一裁決／驗收裁示）；工程主責＝Claude Code（唯一實作）；獨立驗收＝Work | 同上 |
| 隔離分支 | `pilot/delivery-controller`（起點 main `217dc3c7`） | 同上 |
| 原產品分支／四 Draft／資料權利／正式 Gate／No-Fake／安全／部署 HOLD | **不變**（控制器不放寬任何一項） | 同上 |
| 正式進度（總管 #7377721150 所記） | main 3/5 舊基線、No-Fake 1/5 FAIL、F1–F7 0/7、Cloud 0/3、真 NAV 未證；#1343 熔斷／相對序／#1344 凍結／F2 熔斷 HOLD | https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7377721150 |
| 試行真產品切片 | **PROD-A-P6** 空備份拒收保護（A 作者候選；P 發現的安全阻斷） | TASKS.yaml `PROD-A-P6` |

## 產品完成的定義（與工程完成分離）
- **工程完成** ＝ 施工者在有效租約內，於已 push 的 checkpoint 上，所有 cmd 證據有效 → `ENGINEERING_DONE`。
- **產品完成（DELIVERED）** ＝ 獨立驗收者（不在施工者之列）對**精確候選 SHA**給出證據連結 → 控制器才記 `DELIVERED`。正常使用路徑下，施工者沒有任何指令可把自己標 DELIVERED（`NOT_ACCEPTOR`／`SELF_ACCEPT`）；結構性帳本竄改可被重放驗證事後偵測，但合規外觀的偽造事件偵測不到，**預防需 GitHub 端設定（待 Decision Gate）**。
- 「至少一項真基金功能交付」須由 Work 獨立驗收；**未驗收不得 PASS**。目前 UNKNOWN。

## 試行期不做的事
- 不改根目錄憲法、產品程式、既有 workflows、正式分支、部署。
- 不發第二次真任務、不雙寫正式狀態、不另派第二 writer、不重寫 p6。
- 不建服務／管理 UI／付費 API／多專案框架；不宣稱能自動啟動其他 AI。

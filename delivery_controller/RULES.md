# RULES.md — 控制器規則（最小集；與根目錄憲法衝突時以憲法與客戶裁示為準，控制器只更嚴不更鬆）

1. **TASKS.yaml ＝ 唯一試行任務權威。** STATE.json 衍生、不可手改（`verify` 判 `STATE_DRIFT`；人工改 TASKS 後用 `verify --write-state` 重生再一併 commit）。LEDGER.jsonl 只附加事件、不是任務來源。
2. **mode**：`shadow`＝影子映射現役 #1296 切片，**唯讀、禁止 claim/complete**（禁止雙寫）；`trial`＝僅測試夾具；`product`＝`control.product_enabled=true` 後才可控制。**未切換即控制產品任務一律拒絕。**
3. **跨 Agent 鎖 ＝ Git 非強推 push（CAS）。** 讀以遠端 tip 為準；寫＝新 commit（LEDGER＋STATE 同一個）push 至 `pilot/delivery-controller`；非 fast-forward → `CONFLICT`（exit 3），零變更，由呼叫者重讀重試，**不自動合併**。禁止把本機 file lock 當跨 Agent 鎖。遠端不可達 → `CAS_UNAVAILABLE`（exit 4），寫入 fail closed。
4. **租約＋fencing token。** `claim` 新租約 fence+1；同持有者再 claim ＝續租（同 fence，可更新 checkpoint）；過期後他人 claim ＝接手（fence+1）。所有 checkpoint commit 須帶 trailer `DC-Task: <id>`、`DC-Fence: <n>`。
5. **失效持有者拒收的實際邊界 ＝ `verify --range BASE..HEAD [--require-trailers]`**：fence≠現行、或提交時間晚於租約結束／過期、或 shadow 任務之提交 → 非 0。**它只有被接成必過的合併檢查才是強制邊界**；`status.capabilities.merge_gate` 誠實顯示 `NOT_INSTALLED/INSTALLED`，未具備時**產品任務不得記 DELIVERED**（`CAPABILITY_MISSING`）。啟用方式見 ARCHITECTURE.md「合併閘門」。
6. **checkpoint** ＝ `branch ＋ commit`，必須已 push 且在遠端分支上；不得為保護分支（main/master）或控制器分支。中斷恢復＝新 Agent 用 `resume`（唯讀）取得封包，到期後 `claim` 接手。
7. **證據指紋**：每條 cmd 證據宣告 `fingerprint: {code, deps, config, spec: [paths]}`＋可選 `max_age_hours`。指紋＝checkpoint 遠端分支現況下各路徑 git tree 內容的雜湊；任一類別 UNKNOWN（宣告缺漏／路徑不存在）→ 視為無效（fail closed）。證據有效→不重驗；變更→精確標示失效類別（`STALE_code+config`…）；逾時→`EXPIRED`。證據只能由控制器實跑 `verify --run`（需有效租約＋fence）寫入，不接受自報。
8. **工程完成≠產品完成。** `complete`（engineer）需有效租約＋fence＋已 push checkpoint＋全部 cmd 證據有效 → `ENGINEERING_DONE`（同候選重複呼叫為 no-op，不重派）。`complete --role acceptor`：actor 必在任務 `acceptors` 名單（空名單 fail closed）、不得是任何曾持有租約者或工程完成者（`SELF_ACCEPT`）、`--accept-commit` 必須等於工程完成的精確候選 SHA、必附 `--evidence-ref`。新工程候選自動使舊驗收失效。
9. **局部 BLOCKED**：`complete --blocked 原因` 只標該任務；無相依者照派。相依任務須相依者 `DELIVERED` 才可派。`--unblock` 解除。
10. **身分限制（據實）**：`--actor` 為自報字串，控制器**無法**證明身分；真實權限隔離須靠 GitHub 帳號、CODEOWNERS／branch protection（`status` 顯示 `identity_binding: UNPROVEN`）。因此「獨立驗收」的**強制**部分＝名單＋施工者排除＋候選 SHA 綁定＋合併閘門；身分真偽屬 Work／總管的人工事實，**不得宣稱已由程式證明**。
11. **不啟動其他 AI。** 控制器只讀寫 Git；寫入 #1296 ≠ 啟動任何 Agent。
12. **範圍**：六命令 `status/next/claim/resume/verify/complete` 為終點；不再新增命令、服務、UI。

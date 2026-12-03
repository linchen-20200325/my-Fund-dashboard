# ARCHITECTURE.md — 最小施工控制器

```
delivery_controller/
  PRODUCT.md  RULES.md  ARCHITECTURE.md  README.md
  TASKS.yaml     ← 唯一任務權威（人工維護；改後 verify --write-state）
  LEDGER.jsonl   ← 附加式事件（claim/evidence/engineering_done/delivered/blocked/unblock），僅由 controller 寫
  STATE.json     ← 衍生：f(TASKS, LEDGER)；不含「現在時間」→ 可驗證是否被手改
  controller.py  ← 六命令；僅 stdlib＋PyYAML
  tests/         ← test_controller.py；資料僅 tests/fixtures
```

## 一致性模型（Git 即共享狀態機）
- 單一事實＝遠端分支 `origin/pilot/delivery-controller` 的 tip（常數，不可由 TASKS 改道）。每個命令先 `fetch`，**任務／事件／狀態只讀 tip 內的 TASKS/LEDGER/STATE**；能力偵測只讀遠端 `main` 的 git tree；證據指令只在 checkpoint commit 的臨時乾淨 worktree 跑。工作樹只是本機副本（唯一例外：`verify --write-state` 寫本機 STATE）。
- 寫入＝以 plumbing（臨時 index → `write-tree` → `commit-tree`，**不動工作樹**）建立「新 LEDGER＋重生 STATE」單一 commit，再 `git push <sha>:refs/heads/<branch>`（**無 `--force`**；作者以變異測試自驗：加上 `--force` 會使競態測試轉紅，未經第二組複驗）。遠端只接受 fast-forward ⇒ 兩個 Agent 在同一 tip 上競爭，**恰有一個成功**，另一個拿到 `CONFLICT` 且遠端無任何污染（測試 `test_competing_claim_race_is_rejected_by_git_cas`；`--force` 變異必被測試抓到）。
- **控制器寫入的** commit 中 LEDGER 與 STATE 同一個 commit；寫入前並自檢 `STATE == derive(TASKS, LEDGER)` 與帳的重放驗證（hash 鏈、事件轉移合法）。**一般 push 仍可繞過控制器**，故 tip 上的 `STATE_DRIFT`／`LEDGER_BROKEN` 只能由 `verify`／下次寫入**事後偵測並拒寫**，不是防止。

## 租約／fencing
`fence` 為每任務單調遞增整數，於「新租約」時 +1。持有者的所有寫入（`verify --run`、`complete`）必須帶 `--fence`；不符一律拒收。程式碼端的強制在**合併閘門**：

## 合併閘門（目前 NOT_INSTALLED — 未具備即 fail closed）
把下列步驟接成**必過的 PR 檢查**才具強制力（本輪依裁示不新增/修改任何 workflow，故僅提供範本，**未啟用**）。**閘門必須執行取自可信基底（base）的 controller.py，不能執行 PR 自帶的副本**，否則 PR 作者可改寫閘門本身（副本在 repo 外執行時以 cwd 定位 repo，已有測試；GitHub 端的 `pull_request_target`／checkout 行為**未實測**）：
```yaml
# 範本（未啟用）：.github/workflows/dc-merge-gate.yml（pull_request_target 或等價，base checkout）
- run: |
    git show "origin/${{ github.base_ref }}:delivery_controller/controller.py" > /tmp/dc.py
    python3 /tmp/dc.py verify --range "origin/${{ github.base_ref }}..${{ github.event.pull_request.head.sha }}" --require-trailers
```
`status` 只在**遠端 `main`** 的 workflow（排除註解行）同時含 `delivery_controller/controller.py verify` 與 `--range` 時視為 `PRESENT`；必須再由 TASKS `control.merge_gate_attestation`（總管核實 GitHub 已設為必過檢查後附的證據連結）才算 `INSTALLED_ATTESTED`。產品任務 DELIVERED 在非 `INSTALLED_ATTESTED` 時被拒。

## 能力邊界（誠實清單）
| 能力 | 狀態 |
|---|---|
| 跨 Agent 原子 claim（Git CAS） | ✅ 已實作＋測試（需遠端可達，否則 fail closed） |
| 租約過期接手／舊 writer 拒收（合併檢查指令） | ✅ 指令＋測試（接手流程與控制器自身 commit 不誤報，已有測試）；trailer／提交時間可偽造；**強制力待閘門安裝＋attestation** |
| checkpoint branch/commit、中斷後 `resume` | ✅ |
| 證據指紋（code/deps/config/spec）＋時效 | ✅ |
| 工程完成／產品完成分離、驗收者排除施工者 | ✅（名單＋精確候選 SHA＋證據綁候選內容；指紋涵蓋範圍內重驗不洗白）；身分真偽 ❌ UNPROVEN |
| 防竄改（server-side 驗證／CODEOWNERS／分支保護） | ❌ NOT_INSTALLED — 僅有限的事後偵測（結構性竄改；合規外觀偽造偵測不到）；待客戶 Decision Gate |
| 啟動其他 AI／服務／UI／付費 API | ❌ 不做 |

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
- 單一事實＝遠端分支 `origin/pilot/delivery-controller` 的 tip。每個命令先 `fetch`，**只讀 tip 內的 TASKS/LEDGER/STATE**（不信工作樹）。
- 寫入＝以 plumbing（臨時 index → `write-tree` → `commit-tree`，**不動工作樹**）建立「新 LEDGER＋重生 STATE」單一 commit，再 `git push <sha>:refs/heads/<branch>`（**無 `--force`**）。遠端只接受 fast-forward ⇒ 兩個 Agent 在同一 tip 上競爭，**恰有一個成功**，另一個拿到 `CONFLICT` 且遠端無任何污染（測試 `test_competing_claim_race_is_rejected_by_git_cas`；`--force` 變異必被測試抓到）。
- LEDGER 與 STATE 在同一 commit，故任何 tip 上 `STATE == derive(TASKS, LEDGER)`（否則 `STATE_DRIFT`）。

## 租約／fencing
`fence` 為每任務單調遞增整數，於「新租約」時 +1。持有者的所有寫入（`verify --run`、`complete`）必須帶 `--fence`；不符一律拒收。程式碼端的強制在**合併閘門**：

## 合併閘門（目前 NOT_INSTALLED — 未具備即 fail closed）
把下列步驟接成**必過的 PR 檢查**即具強制力（本輪依裁示不新增/修改任何 workflow，故僅提供範本，**未啟用**）：
```yaml
# 範本（未啟用）：.github/workflows/dc-merge-gate.yml
- run: python3 delivery_controller/controller.py verify --range "origin/${{ github.base_ref }}..HEAD" --require-trailers
```
`status` 以「工作樹內是否存在含 `delivery_controller/controller.py verify` 與 `--range` 的 workflow」判定 `INSTALLED`；產品任務 DELIVERED 在 `NOT_INSTALLED` 時被拒。⚠️ 偵測僅證明「檔案存在」，**不證明**它被設為 required status check（須在 GitHub 分支保護確認；UNKNOWN 直到有人核實）。

## 能力邊界（誠實清單）
| 能力 | 狀態 |
|---|---|
| 跨 Agent 原子 claim（Git CAS） | ✅ 已實作＋測試（需遠端可達，否則 fail closed） |
| 租約過期接手／舊 writer 拒收（合併檢查指令） | ✅ 指令＋測試；**強制力待閘門安裝** |
| checkpoint branch/commit、中斷後 `resume` | ✅ |
| 證據指紋（code/deps/config/spec）＋時效 | ✅ |
| 工程完成／產品完成分離、驗收者排除施工者 | ✅（名單＋SHA 綁定）；身分真偽 ❌ UNPROVEN |
| 啟動其他 AI／服務／UI／付費 API | ❌ 不做 |

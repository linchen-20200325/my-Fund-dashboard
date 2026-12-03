# delivery_controller（CTRL-01，隔離試行）
```
python3 delivery_controller/controller.py status            # 全局＋能力＋任務；--json 供機器讀
python3 delivery_controller/controller.py next              # 下一個可派任務（不重派已完成／被租／BLOCKED／相依未滿）
python3 delivery_controller/controller.py resume [TASK]     # 唯讀接手封包（無舊對話）
python3 delivery_controller/controller.py claim TASK --actor X [--checkpoint-branch B --checkpoint-commit C]
python3 delivery_controller/controller.py verify [TASK] [--run --actor X --fence N] [--range BASE..HEAD] [--write-state]
python3 delivery_controller/controller.py complete TASK --actor X --fence N          # 工程完成
python3 delivery_controller/controller.py complete TASK --actor W --role acceptor --accept-commit SHA --evidence-ref URL
```
`verify --run --force`：即使證據仍有效也重跑。測試時鐘覆寫：`DC_ALLOW_TEST_CLOCK=1 DC_NOW=...`（僅測試）。退出碼：0 成功／2 規則拒絕／3 CAS 衝突／4 不可用（fail closed）。詳見 RULES.md、ARCHITECTURE.md。測試：`python3 -m pytest delivery_controller/tests --noconftest -p no:cacheprovider`。

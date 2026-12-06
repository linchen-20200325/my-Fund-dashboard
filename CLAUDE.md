# CLAUDE.md — 專案 AI 入口（my-Fund-dashboard）

<!-- CONSTITUTION-FILE -->
<!-- 上面那一行是給機器看的：`tests/test_constitution_file_refs.py` 以它認定「哪些檔是憲法」。
     它刻意**不是**散文句式 —— 措辭會被改寫，標記不會。**搬檔或改名時請一起帶走。** -->

> **本檔是短入口，不含規則本文。** 專案 AI 工作規則與資料完整性憲法的**唯一規則本文**在 `PROJECT_RULES.md`（第 0～17 節＋附錄 A／B／C）。GOV-SINGLE-1（2026-12-06）已把原 `CLAUDE.md`、`PROCESS.md`、`EXCEPTIONS.md` 的正文併入該檔；舊檔內容回查 git（`8666d2df` 或其後 main 的對應路徑）。

## 開工必讀順序（Claude 唯一啟動入口原文）

本檔 → `PROJECT_RULES.md` → `docs/HANDOFF.md` → `docs/BACKLOG.md` → `docs/DECISIONS.md` → 本階段對應的正式 Constitution／SSOT／spec（治理第 11 項）。**〔2026-12-05：本行為 Claude 唯一啟動入口原文；`PROJECT_RULES.md` 之 11、`docs/HANDOFF.md` §0 第 4 點僅指向此處，不再複寫順序。〕**

`PROJECT_RULES.md` 體積大：**啟動不整讀附錄**，依下方「角色→條款」索引與該檔第 0.4 節文件地圖按需讀；新會話、版本變更、疑義或安全必要時重讀原文，摘要不能代替授權。

## 錨點宣告（舊稱怎麼讀；不改寫他人歷史）

| 舊稱（全 repo 他處：子法 `docs/v2/*`、`docs/evidence/**`、舊交接本、DEC 原文、程式與測試註解） | 現行位置 |
|---|---|
| `CLAUDE.md` §X（含 §-2／§-1.5／§-1／§0～§8、`§-1.5.1c` 判定等） | `PROJECT_RULES.md` **附錄 A §X** |
| `PROCESS.md` §X | `PROJECT_RULES.md` **附錄 B §X** |
| `EXCEPTIONS.md`、`8.2.A`（例外表）、`8.3.P`（待判定登記簿）、`EX-*`／`P-*`／`GAP-*` | `PROJECT_RULES.md` **附錄 C**（節號不變） |
| 各附錄內文的「本檔」 | 讀作所在附錄的原檔（附錄 C 另有消歧表）；不逐處改字 |

**節號體系**：`PROJECT_RULES.md` 本文用「第 N 節」，附錄 A／B 用「§N」；引用請帶前綴（「附錄 A §8」≠「第 8 節」）。

## 位階（單句）

附錄 A 的 `§-2`（總管派工）＋ `§-1.5`（運行規範）＋ `§-1`（停手／入口閘門）凌駕 `PROJECT_RULES.md` 其餘各節（含附錄 B／C）；`§-1.5` **不**凌駕 `§-1`。子法 1 `docs/v2/CONSTITUTION.md` 與凍結 SSOT 位階見 `PROJECT_RULES.md` 第 0.1 節。

## 角色→必讀條款短索引（只指向現有條號，不新增規則；同一規則只在原件留一處原文）

- **共用必讀底線（所有角色）**：附錄 A `§-2`＋`§-1.5`＋`§-1`（位階、派工、入口閘門）與附錄 A §1（Fail Loud、missing≠0）；`PROJECT_RULES.md` 第 0.1 節（位階）、第 1 節（SSOT 判定順序）、第 2 節（GitHub-first）、3.3 CURRENT（靜默口徑）、第 4 節（Stop／Decision Gate；含 REUSE-1）；`docs/HANDOFF.md` §0（無記憶恢復順序）。
- **GPT（產品總管）**：V2.0 `#7438210593`；產品藍圖與裁決＝第 4 節、第 5.1 節、`docs/DECISIONS.md` 最新有效裁示。**AI2（工程總管）**：第 17 節（自主派工與收口）、第 16 節（平行作業；上限依 PARALLEL-5）、第 10 節（Branch／PR；含 Auto-Ship）、第 8 節；附錄 B §4／§5／§7／§8；`DEC-2026-12-05-04`。
- **A（UI）**：附錄 A §-1.5.4（UI 草稿先行）、第 13 節（13.2／13.5／13.6 UI 與 New UI2）、第 9 節（最小改動）。**B（資料）**：附錄 A §1～§4、§8.2（分層）與附錄 C；第 13 節 13.1／13.3（資料先行、跨視圖一致）；`.claude/agents/fund-nav-data.md`。**G（權利）**：第 4 節（新來源／資料權利 Stop）、附錄 A §2.1（來源分級）；`.claude/agents/fund-nav-data.md`。
- **C（文件 writer）**：第 6 節（Safe Checkpoint）、第 7 節（DoD）、第 12 節（新發現落盤）、第 10 節；`docs/evidence/history/README.md`（搬移慣例）；治理守衛測試（`tests/test_canonical_rule_consistency.py` 等）。**O／D／P（非作者 QA／CI）**：第 8 節（Independent Audit）；附錄 B §4（QA 條）；附錄 A §-2.A 第 6 款 (a)～(d)（合併前清單）；`.claude/agents/fund-independent-qa.md`、`.claude/agents/fund-governance-auditor.md`。

## Governance Sync V1.0｜2026-12-05（索引；總管讀法，可被客戶推翻；不改任何條文與位階）

現行入口與讀序（逐則讀**原文**，不可只看摘要）：Claude 啟動＝本檔→上方「開工必讀順序」；GPT 首讀＝V2.0 `#7438210593`（非 Claude 入口）；r10 `#7409409677` 為原產品藍圖／Claude 工程恢復基底（歷史 HOT，非 GPT 固定首讀；GPT `#7438697547`）；並行實作線上限＝**五線**（PARALLEL-5-20261205，`#7439336251`；取代原「三線」數字上限，其餘條件不變）；角色與資源：`#7437386223`（O 優先獨立驗收／Work 僅額外支援）、`#7437440757`（產品交付優先）、`#7437656603`（資源比例）、`#7437737159`（Work 原日常職責移交現有基金 Claude AI）、`#7437956758`（Work 無固定職責）；索引 `#7437781388`、最新差額索引 `#7439095263`；全角色靜默 `#7439170692`、自主閉環解阻 `#7439062930`；登記見 `docs/DECISIONS.md` 的 `DEC-2026-12-05-02`～`-04`；記憶管理（已答不重問、已設定不重設、已提供不重索、已驗收不無差額重驗、已完成不重派；查證順序）規則原文僅在 `PROJECT_RULES.md` 第 4 節 REUSE-1（`DEC-2026-12-06-01`），索引見 `docs/HANDOFF.md`「記憶分層」與「問題 ID→現行權威索引」。**本機 checkout 可能不是 main（例如他人分支）：判斷現行內容時，權威讀法＝`git show origin/main:<path>`（先 `git fetch`），不以本機工作樹代替。**

定位：**只更新角色、資源、派工、跨專案溝通；不覆蓋產品藍圖、金融語意、資料權利、安全或既有 Gate。**

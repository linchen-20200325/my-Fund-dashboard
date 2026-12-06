# 探測報告保存：MoneyDJ 基本資料頁（`probe/moneydj-basic-results`）

保存日 2026-10-16（客戶 2026-10-16 核准「只保存、不刪除」）。推送保存用 tag 本環境被拒（HTTP 403），改把原始檔與來源資訊落盤到 main。**分支本身仍在、未刪。**

- 來源分支：`origin/probe/moneydj-basic-results`
- 分支 head（保存當下）：`39672f991b015b5996906ad8c4b24319d4690bfa`
- 該分支的檔案只有下表這一份報告（`git ls-tree -r --name-only 39672f991b015b5996906ad8c4b24319d4690bfa` 實跑，2026-10-16）。
- 產生方式：`.github/workflows/moneydj_basic_probe.yml` 執行 `scripts/probe_moneydj_basic_page.py`（#961），報告推到上述分支。
- 保存格式：`git show <引入 commit>:<原路徑>` 的輸出逐位元組不改，以 `gzip -9 -n` 壓縮。

## 檔案對照

| 本目錄檔名 | 原路徑（分支上） | 引入該檔的 commit | commit 時間 | GitHub run | 報告內 `generated_at_utc` | 報告內 `executed_sha` |
|---|---|---|---|---|---|---|
| `20261014T101710Z_run38548232056_report.json.gz` | `results/20261014T101710Z_run38548232056/report.json` | `39672f991b015b5996906ad8c4b24319d4690bfa` | 2026-10-14T10:17:10+00:00 | `38548232056` | 2026-10-14T10:15:44.812200+00:00 | `17840f312426a0251337790815d3ee072d03105e`（報告內 `trigger_sha` 同值；報告無 `github_sha` 欄） |

## 雜湊與大小（2026-10-16 實跑）

| 本目錄檔名 | 原始大小（bytes） | 原始 sha256 | gzip 後大小（bytes） | gzip 後 sha256 |
|---|---|---|---|---|
| `20261014T101710Z_run38548232056_report.json.gz`（2026-12-06 移除 `raw_html_gzip_b64` 與 `text_excerpt_own` 後） | 494115 | `6fb672bc93f13aa8d42ca4c7e228bf5cc38f424496467a8af48b249acd548e5a` | 297193 | `cce1a4181b3b2416def0f20bb2b36022bc59c612fbfda85af1ca9ae052021888` |
| ~~同檔（2026-10-16 保存當時，含原站整頁 HTML）~~ | ~~755719~~ | ~~`a6b5a126f4f0bbc1b31930b9a5b259fe68577922e32365c454078f7c4dbaa3ce`~~ | ~~493680~~ | ~~`7d797f32f5557f969c76133fe0b5694752370a740db5bb30c63d8182b177ccb9`~~ |

📌 **2026-12-06 MONEYDJ-RAW-1（方案 B；`#1296` AI2 派工，G 核條款、O 非作者 QA；有意識的變更，不是漏刪）**：本檔已移除報告內 36 個 `raw_html_gzip_b64` 欄位（原站整頁 HTML 的 base64），**保留** `raw_sha256`、`text_length`、`content_length_bytes` 等其餘欄位；JSON 以 `json.dumps(ensure_ascii=False, indent=1)` 加結尾換行重排（原檔格式即此，已逐項驗證）。**原站整頁文字因此不再存在於 main 目前的樹中**；歷史 commit 與 `probe/moneydj-basic-results` 分支**不動**（原保存格式「逐位元組不改」不再適用於本檔，上表舊列劃線保留）。
📌 **同日追加（AI2 裁決，併入同批）**：報告內 `parse.name_table.text_excerpt_own` 與 `parse.name_table_candidates[].text_excerpt_own`（共 16 處，各約 1,200 字的原站表格文字摘錄）已移除，改存 `text_excerpt_own_len`（字元數）與 `text_excerpt_own_sha256`（該摘錄字串 UTF-8 的 sha256），不留任何摘錄文字。新舊欄位對照：`text_excerpt_own` → `text_excerpt_own_len`＋`text_excerpt_own_sha256`；沒有任何測試或程式讀取該欄。
⚠️ **已知殘留（未處理，另報 AI2）**：`parse.title_tag_html`／`parse.title_text`（各 17 處，頁面 `<title>`：基金名稱＋投信名＋站名後綴）與 `fetch_log` 等程式紀錄仍在；TDCC 3-2 全清單屬另一來源，不在本批。
⚠️ 驗證指令的第二行（`git show 39672f9…`）現在**不再等於**本檔；本檔與原報告的差別僅在上述欄位。原 gzip 後 493680 bytes 的 `check-added-large-files` 餘裕註記（離 512000 約 18KB）已隨檔案縮小而失效。

## 驗證指令（repo 根目錄執行）

```
gzip -dc docs/evidence/probe_moneydj_basic/20261014T101710Z_run38548232056_report.json.gz | sha256sum
git show 39672f991b015b5996906ad8c4b24319d4690bfa:results/20261014T101710Z_run38548232056/report.json | sha256sum
```

~~兩行輸出應相同，且等於上表「原始 sha256」。~~ → 2026-12-06 起：**第一行**應等於上表新列的「原始 sha256」`6fb672bc…`；第二行（原分支上的原報告）仍為 `a6b5a126…`，兩者**刻意不同**（差別見上方 MONEYDJ-RAW-1 說明）。

## 被 main 哪些地方引用（2026-10-16 以 `git grep` 查 run ID 與分支名，量測時 main ＝ `cac7c00`；不宣稱窮舉）

- `docs/v2/49_data_integration_plan.md` 第 (aa) 條（約 :727，已行內補「保存於 main：本檔路徑」）；第 (r) 條（約 :681）描述的是報告推送位置的格式，未改。
- `repositories/fund/declared_profile.py`（約 :35、:469）：引 `results/20261014T101710Z_run38548232056`。**production 檔，未改**，內容保存於本目錄。
- `tests/test_declared_profile.py`（約 :947）：引 `origin/probe/moneydj-basic-results:results/20261014T101710Z_run38548232056/report.json`。**測試檔，未改**。
- `tests/fixtures/moneydj_basic/manifest.json` 的 `source_report` ＝ `origin/probe/moneydj-basic-results:results/20261014T101710Z_run38548232056/report.json`：**測試資料未改**。對應關係：該欄指向的報告即本目錄 `20261014T101710Z_run38548232056_report.json.gz`；manifest 內各頁的 `report_raw_sha256` 是報告內各頁原始 HTML 的雜湊，不是報告檔本身的雜湊（本檔上表那一個才是）。
- 分支名另見 `.github/workflows/moneydj_basic_probe.yml`、`tests/test_moneydj_basic_probe.py`、`scripts/probe_moneydj_basic_page.py`（寫入目標設定，不是引用報告內容）。

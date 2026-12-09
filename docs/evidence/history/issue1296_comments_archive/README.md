# #1296 舊留言逐字封存（NOT CURRENT）

> ⛔ Historical evidence only — not current contract。現行規則入口：`PROJECT_RULES.md` 0.4；現行狀態：`docs/HANDOFF.md`。

**來由**：本人 2026-12-09「雙專案 P0｜SSOT 舊留言安全瘦身」授權：#1296 達 GitHub 2500 則上限（新留言 HTTP 403），原則保留最新 500 則，先保全與引用遷移、非作者驗收後分批刪除（核准紀錄 #1435 c7550827860）。

**範圍（本封存＝第 1 期）**：#1296 全部 2500 則中，最新 500 則（自 `7453752855`／2026-12-06T07:33:06Z 起）以外的 2000 則裡，**未被任何引用**的 1650 則。引用掃描基準 main `33df3ee98682fcb3db704dfaeebc0facf01a125e`：repo 全樹、main 全部 commit 訊息、#1435 全部留言、#1296 保留的 500 則、在途 PR #1504／#1505／#1506 diff；以 10 位留言 id 比對（含 `c`／`#`／`issuecomment-` 前綴）。被引用的 350 則**不在本期**、不刪，待引用遷移後另期處理。

**格式**：每檔為 gzip JSONL，一行一則：`id`、`created_at`、`updated_at`、`user`、`html_url`（刪除後失效）、`body_sha256_original`／`body_bytes_original`（原文）、`session_urls_redacted`、`body`。**唯一改動**：`https://claude.ai/code/session_…` 網址以 `[session-url-redacted]` 取代（安全事件處置；全期 1 處，manifest 可查）；其餘逐字。`class` 欄為作者機械分類（標頭關鍵字：`routine` 例行回報／`ruling` 疑似裁示或治理），只供分批，不是語意判定。

**讀法**：`python3 -c "import gzip,json,sys;[print(r['body']) for p in sys.argv[2:] for r in map(json.loads,gzip.open(p,'rt')) if r['id']==int(sys.argv[1])]" <id> docs/evidence/history/issue1296_comments_archive/part-*.jsonl.gz`；以 id 查 `manifest.tsv` 得所在檔。

| 檔 | 則數 | bytes | sha256 |
|---|---|---|---|
| `part-01.jsonl.gz` | 275 | 491083 | `1d670df4e8469c9d9042e64d568372f510a6940c61d784e63a1e1b9bbd2c217f` |
| `part-02.jsonl.gz` | 262 | 489028 | `5ab681d5a956614359649ce7c7eebe45b3113d16049e32cbf04bba1776036b78` |
| `part-03.jsonl.gz` | 173 | 486287 | `3f5d46baa4556a8495203dc72f611f4b70836b99b89d2b0d88486984392e6750` |
| `part-04.jsonl.gz` | 138 | 489288 | `5643c56ab8f4c8b15c31b3c80c57ae6984711056f54a4773637ad78127fa3d83` |
| `part-05.jsonl.gz` | 124 | 490823 | `1f2dea48d4b57d792ef17f61693759352ebcb9e9e8a9e9305df03611850783a6` |
| `part-06.jsonl.gz` | 133 | 487751 | `eaf744880cd90ebf4edb09166c698840ed179e407b27fc20a5e795c7d07b4d60` |
| `part-07.jsonl.gz` | 122 | 489656 | `a5f0ef0fea18cf33d0380417570c299a5deae4968203fdf8195f01638737866e` |
| `part-08.jsonl.gz` | 187 | 490001 | `3361be87ce9f3bd445445a56242bc59d6e8bbb223b3590075f9338c052afea0c` |
| `part-09.jsonl.gz` | 123 | 487794 | `35252a2bc73cc354b382a9605e4a9149acdb5e7c390a2cb9b1ce32f7128b2fca` |
| `part-10.jsonl.gz` | 55 | 469074 | `5377eea127f3ed53792bcfbdc4bf2e5e6c59f16af24b6708a585137aaa5c5340` |
| `part-11.jsonl.gz` | 30 | 467899 | `178d6a08b5fcb39dcb13c8726d09f3b5538d5556ca008da4b53c3c8d2a0e3af9` |
| `part-12.jsonl.gz` | 28 | 101955 | `ec77b965f2344c51750e826d9da9652baae359667a831cba941d2304f3ca4d8f` |

**刪除批次與驗收**：依本串留言（#1435）逐批記錄：封存非作者核對（逐則 sha256 對 live API）→ 分批刪除 → 每批 GET 404 讀回與 #1296 計數。本檔不記執行結果。

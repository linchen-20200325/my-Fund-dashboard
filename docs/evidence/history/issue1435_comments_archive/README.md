# #1435 已取代管理留言封存（NOT CURRENT）

> ⛔ Historical evidence only — not current contract。現行規則入口：`PROJECT_RULES.md` 0.4；現行狀態：`docs/HANDOFF.md`；現行管理公版：#1296 c7506187123（#1435 接續候選）。

**來由**：AI2 依 GPT 具名清理清單第一批（#1296 c7587192452）要求，將 #1435 上五則已取代管理留言（前四則標「HISTORICAL / SUPERSEDED — NOT ACTIVE」：`7504774722`／`7505857816`／`7505903793`／`7506025969`；第五則 `7548495618` 為 GPT 對管理公版原位取代之通知，已被 c7506187123 現行版吸收；AI2 於 #1296 c7587192452 第二批累加）逐字保全；沿用 `issue1296_comments_archive` 同一格式與同一完整性機制（`tests/test_history_evidence_integrity.py`），不另立新規則。**封存不等於可刪**：實刪仍須本人逐批具名授權、刪前核引用、非作者驗收。`7574409131` 在 #1296 保護窗內且其義務由 #1592 承載，不在本封存範圍。

**逐字性**：5 則皆 `verbatim=true`（無 `https://claude.ai/code/session_…` 網址，未遮蔽）；原文 sha256 保留於 `body_sha256_original`。`class` 欄一律 `ruling`（本期為人工指定的已取代管理留言（第五則另含 GPT 通知），非語意分類）。

**公開資訊安全掃描（作者自掃，非作者驗收另見 PR）**：憑證樣式、`key/secret/password/token=` 長值、私鑰、電子郵件、私人試算表網址、私網 IP、session 網址識別值，5 則皆 0。掃描為樣式比對，不等於受過人工逐則審閱。

**格式與讀法**：gzip JSONL，一行一則：`id`、`created_at`、`updated_at`、`user`、`html_url`（刪除後失效）、`body_sha256_original`、`body_bytes_original`、`verbatim`、`session_urls_redacted`、`body`。以 id 查 `manifest.tsv` 得所在檔：`python3 -c "import gzip,json,sys;[print(r['body']) for p in sys.argv[2:] for r in map(json.loads,gzip.open(p,'rt')) if r['id']==int(sys.argv[1])]" <id> docs/evidence/history/issue1435_comments_archive/part-*.jsonl.gz`

| 檔 | 則數 | bytes | sha256 |
|---|---|---|---|
| `part-01.jsonl.gz` | 5 | 5232 | `83fb3604566b700713791b09f1c909af61735b62e07a594e3ed0c487099d06d1` |
| `part-02.jsonl.gz` | 211 | 366119 | `f359760bf2eb467482c7228ee21033f1c70ff8629aa2436a698d793a997e8dd9` |
| `part-03.jsonl.gz` | 96 | 277124 | `ae8bb44939cdad274a8b6d4492704261aec38a006f6e072251c8c7a489b4e6c7` |

**連結失效**：留言刪除後，任何指向這些留言的 `html_url`／`#issuecomment-<id>` 連結都會失效；以 id 查 `manifest.tsv` 取得所在檔後讀原文。

**範圍（第 2 期，2026-12-10）**：依本人 #1296 `7588298341` 一次性整併裁示，#1435 當時其餘 307 則留言（`part-02`、`part-03`，`class` 欄一律 `unclassified`，不作語意分類）逐字保全（1 則遮蔽〔`7568400119` 內 AI2 會話識別字遮為 `[session-url-redacted]`，`verbatim=False`、GitHub 原留言不動〕、其餘逐字；自掃無機密命中）。**封存不等於可刪**：實刪仍須本人逐批具名授權、刪前核引用、執行當下 H-0 重驗。

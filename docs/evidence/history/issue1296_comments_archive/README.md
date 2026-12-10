# #1296 舊留言封存（NOT CURRENT）

> ⛔ Historical evidence only — not current contract。現行規則入口：`PROJECT_RULES.md` 0.4；現行狀態：`docs/HANDOFF.md`。

**來由**：本人 2026-12-09「雙專案 P0｜SSOT 舊留言安全瘦身」授權（核准紀錄 #1435 c7550827860）：#1296 達 GitHub 2500 則上限（新留言 HTTP 403），原則保留最新 500 則；先保全、引用核對、有效裁示遷移與非作者驗收，後分批刪除。

**範圍（第 1 期）**：#1296 最新 500 則（自 `7453752855`／2026-12-06T07:33:06Z 起）以外的 2000 則中，**未被引用**的 1426 則。引用掃描（完整 clone，main 3993 commits）：main `33df3ee98682fcb3db704dfaeebc0facf01a125e` 全樹、全部 ref 的 commit 訊息、全 repo issue／PR 本文、全 repo issue／PR 留言（3328 則；待刪集合自身互引不計）、在途 PR #1504～#1506 diff；以 10 位留言 id 比對（含 `c`／`#`／`issuecomment-` 前綴）。被引用 574 則**不在本期**、不刪，依引用遷移計畫另期處理。（初版 1650 則因 shallow clone 與漏掃 issue 本文而偏多，O 於 PR #1508 指出，已更正。）

**逐字性**：每則以 `verbatim` 標記；`verbatim=false` 者僅 `https://claude.ai/code/session_…` 網址以 `[session-url-redacted]` 取代（本期 0 則），**遮蔽者不宣稱與原文完全相同**，原文 sha256 仍保留於 `body_sha256_original`。`class` 欄為作者依標頭關鍵字之機械分類（`routine`／`ruling`），只供分批，不是語意判定。

**公開資訊安全掃描（作者自掃，非作者驗收另見 PR #1508）**：憑證樣式（GitHub token、雲端 API key、`key/secret/password/token=` 長值、私鑰）0；身分證字號樣式 0；手機號 0；私人試算表網址 0；session 網址 0；私網 IP 0；個人持倉金額樣式 1 則經人工核為 API 端點編號（非個資）；序列傾印樣式 0；電子郵件僅 `noreply@anthropic.com`（已公開之違規 trailer 引述）、`opendata@moda.gov.tw`（官方公開窗口）、`*@example.invalid` 與程式碼裝飾器誤判。掃描為樣式比對，不等於受限金融資料之語意審查。

**格式與讀法**：gzip JSONL，一行一則：`id`、`created_at`、`updated_at`、`user`、`html_url`（刪除後失效）、`body_sha256_original`、`body_bytes_original`、`verbatim`、`session_urls_redacted`、`body`。以 id 查 `manifest.tsv` 得所在檔：`python3 -c "import gzip,json,sys;[print(r['body']) for p in sys.argv[2:] for r in map(json.loads,gzip.open(p,'rt')) if r['id']==int(sys.argv[1])]" <id> docs/evidence/history/issue1296_comments_archive/part-*.jsonl.gz`

| 檔 | 則數 | bytes | sha256 |
|---|---|---|---|
| `part-01.jsonl.gz` | 262 | 489568 | `100234194a484248f08968eeb1951e3ff5d72a73a6eb047f425b33e44496964a` |
| `part-02.jsonl.gz` | 277 | 490038 | `000eaa014aeb88faef7bcfc88cea70c0515c95214e71ba7bf46b17ff84ae01e0` |
| `part-03.jsonl.gz` | 138 | 490174 | `8bd794d8db37b87dd5d179f66e3ab2949587f04c872a9d1c129f45de02168368` |
| `part-04.jsonl.gz` | 122 | 478183 | `a59791be79f998e36e98a8d0fa4eeb0fa81c11b6e32a2d05a7bb4c173e3772e2` |
| `part-05.jsonl.gz` | 144 | 490782 | `2bd9e83bdd9a08bd712bcf2e88e609ab1a62239b249d03f6f1406536274ac9db` |
| `part-06.jsonl.gz` | 175 | 491204 | `9d790ff12b67404586d177ee76cb47b94ee849c7bef7ac8aee42b42c739f2f67` |
| `part-07.jsonl.gz` | 191 | 490413 | `45293e9812331090ea8b51cb3479856e4af9447116c7249476e309516aa8a5ec` |
| `part-08.jsonl.gz` | 64 | 485390 | `855f8c6acb624bb719d9cecb46057a89132a5cea1d895dd960135cd9934cd948` |
| `part-09.jsonl.gz` | 30 | 489982 | `e214a77641d48ad25a630fe7829291807c440050a1c59f7a8568287b77514dfa` |
| `part-10.jsonl.gz` | 23 | 54386 | `c441b18ef89a4173b6e1a984bf74f4bf5b4897eaa16ab975005548515bc34c2e` |
| `part-11.jsonl.gz` | 232 | 487595 | `6d1597d329cf38b0cf5697072e76d6d5b44185c70a6a09b0b54c7f8ed637d0fb` |
| `part-12.jsonl.gz` | 122 | 471457 | `5f83891158ee43df36b993e007704051933340c67291609801440425be56a7fd` |
| `part-13.jsonl.gz` | 128 | 489736 | `aef778bb40c0f17211f14ff4b4aef03f942ba89e8aa9f878017b5e8b4595c655` |
| `part-14.jsonl.gz` | 94 | 377200 | `898c081f5408d7b23e5283ab448b5671c9565f6c97f0e74f809e4d1b826460da` |
| `part-15.jsonl.gz` | 218 | 343112 | `a75bb00408378b00080ccd09e2136e3cf240d8688f59795bdcac2fbcc7cde493` |
| `part-16.jsonl.gz` | 300 | 376225 | `0b247b76bc45aee8da0b105351f9a76ccbfa5c73f8c346617580168a07c57931` |
| `part-17.jsonl.gz` | 31 | 74626 | `2698ec08b7244b96748ee5ec9b365454bd592415d4a347279d4ffa7b95500d44` |

**第 2 期（增量封存，part-11～part-14，576 則）**：#1296 live 2179 則（至 `7554259627`／2026-12-09T14:27:58Z），最新 500 則自 `7453925023`／2026-12-06T07:48:15Z 起；最新 500 以外且不在第 1 期 manifest 者 576 則（即第 1 期所列被引用 574 則及其後跌出最新 500 者）。**本期 576 則皆曾被 main 樹、issue／PR 本文、非 #1296 留言或保留集合引用，故全數封存以保全原文；封存不等於可刪**。引用對照見 `refs_period2.tsv`（只列、不改任何引用）：欄＝id、main 樹被引用檔數、commit 訊息、issue／PR 本文、非 #1296 留言（`#號 c留言id`）、open PR diff、#1296 保留集合（引用該 id 的保留留言 id）。無引用之欄一律填 `-`（避免行尾空白被 pre-commit 改寫）。掃描範圍：main `6dc70924` 全樹（排除本封存目錄）、全部 ref 的 commit 訊息、全 repo issue／PR 本文與標題（1525 筆）、非 #1296 issue 留言（975 則）、#1296 最新 500 則、在途 PR #1344／#1389／#1481／#1516／#1517／#1519／#1523／#1524／#1526 diff；以 10 位留言 id 比對。

**第 2 期逐字性與機械分類**：同第 1 期，`verbatim=false` 僅 `https://claude.ai/code/session_…` 網址以 `[session-url-redacted]` 取代（本期 1 則，其餘兩則僅含「session_…」說明字樣、無識別值）；遮蔽者不宣稱完全逐字，原文 sha256 保留於 `body_sha256_original`。**第 2 期 `class` 以首行關鍵字機械分類**（首行含 回存／CI／merged／已合併／回報／exact-head／接單／檢查點／QA／驗收／PASS／終態／更正 者為 `routine`，餘為 `ruling`；本期 `routine` 223、`ruling` 353）：此規則為本期重寫、與第 1 期作者腳本不保證逐則同結果，只供分批，不是語意判定。

**第 2 期公開資訊安全掃描（作者自掃，非作者驗收另見 PR）**：憑證樣式（GitHub token、雲端 API key、`key/secret/password/token=` 長值、私鑰）0；身分證字號樣式 0；手機號 0；私人試算表網址 0；私網 IP 0；session 網址識別值 1（已遮蔽）；電子郵件僅 `noreply@anthropic.com`（已公開之違規 trailer 引述）、`opendata@moda.gov.tw`（官方公開窗口）與程式碼裝飾器誤判。掃描為樣式比對，不等於受過人工逐則審閱。

**連結失效**：留言刪除後，任何指向這些留言的 `html_url`／`#issuecomment-<id>` 連結都會失效；以 id 查 `manifest.tsv` 取得所在檔後讀原文。

**刪除批次與驗收**：封存≠可刪；刪除前置＝本 PR 合併、刪前以當下 live 清單再比對引用、非作者列出之「須整併」項已落盤或明確排除。執行結果逐批記於 #1435；本檔不記執行結果。

**範圍（第 3 期，2026-12-10）**：依本人 #1296 `7588298341` 一次性整併裁示，不再逐則分類；#1296 當時仍存在的留言中、前期封存尚未收錄的 549 則（`part-15`～`part-17`，`class` 欄一律 `unclassified`，不作語意分類）逐字保全，作為日後分批清理前的集中保全前置。`verbatim=false` 者僅 session 網址以 `[session-url-redacted]` 取代（本期 1 則，原文 sha256 保留於 `body_sha256_original`）。自掃（憑證、私鑰、身分證樣式、私人試算表網址）僅命中 1 則內含測試用假樣例字串（`7584747780`，非真實憑證）。**封存不等於可刪**：實刪仍須本人逐批具名授權、刪前核引用、執行當下 H-0 重驗。

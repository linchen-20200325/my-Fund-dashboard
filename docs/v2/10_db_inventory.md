# 現有資料庫全盤點（my-Fund-dashboard）

**基準**：`origin/main = 9cbf03776f2a0ee6bdb5a649efb93352c40baba6`（全部以 `git show origin/main:<path>` 讀取）
**盤點日**：2026-09-15~16　**產出者**：盤點生產組（**非稽核組**；單組產出，沒有第二組看過）
**性質**：盤點本身零程式碼變動——未寫入 repo 任何程式檔、未連任何外部 API、未讀寫任何 Google Sheets、未觸發任何 workflow；git 只用唯讀動詞。文中所有列數、行號與狀態判定都是**該基準 commit 當時**的量測，**未於現行 main 重跑**（NV）。

> ## 📌 權威路徑宣告（客戶裁示 5，2026-09-16）
>
> **本檔的權威路徑 ＝ `docs/v2/10_db_inventory.md`。**
> 客戶原話（逐字）：「**兩份盤點表收斂成一份，路徑統一寫進 `docs/v2/`。舊的標「已過期」。**」
> **引用本盤點表時一律引這個路徑**，不要引 `scratchpad/` 底下的任何副本。
> 原始住所 `scratchpad/inv/DB_INVENTORY.md` 已標「已過期」並保留為過程紀錄；本檔是它的嚴格超集（舊有而本檔沒有的內容 0 項）。另有一份 `base/docs/v2/10_db_inventory.md` 與舊那份 byte 相同，是 before 快照、不是競爭版本。

## 客戶裁示（逐字）

| 日期 | 裁示 | 落在哪 |
|---|---|---|
| 2026-09-16 | 1.「有 production 讀取」= 資料到得了消費者。盤點表加一欄「位元組讀回？」（是／否）。 2. 說明書 .py 維持凍結，替換全文留在待施工區。 | §0.1、§0.2 |
| 2026-09-16 | 顆粒度：**看欄，不看表**。盤點表加一欄「**誰讀它**」（UI／內部／無）。 | §0.3 |
| 2026-09-16 | 盤點表 13 列重判：**誰讀它＝內部/無 → 只寫不讀。** | §0.4 (3) |
| 2026-09-16 | 盤點表裁示 4：**選 A**。**照字面翻，同輪補改 §0 定義。** | §0.4 |
| 2026-09-16 | `查不到` 桶 10 列：**一起翻，用同一把尺。** | §0.4 |
| 2026-09-16 | 4. **§2.15 標題 12 → 11，直接改，附出處。** 5. **兩份盤點表收斂成一份，路徑統一寫進 `docs/v2/`。舊的標「已過期」。** | §2.15、權威路徑宣告 |
| 2026-09-16 | 3. **M1：派盤點組查 `_t3_cur_sheet_title`，查出後更新盤點表與 ④-8 來源欄。** 4. **M2：兩處自述改 11，附出處。**（「④-8 來源欄」那一半由規格組做。） | §3.5、§2.15 |

## 現行計數（基準 `9cbf0377`；計數方法見 §5）

| 軸 | 分布 | 合計 |
|---|---|---|
| **狀態** | 活的 111／未落地 27／只寫不讀 112／只讀不寫 9／查不到 4／已停用 2 | **265** |
| **逐節** | §1 89／§2 82／§3 61／§4 33 | **265** |
| **誰讀它**（只填 §1～§3） | UI 114／內部 63／無 55 | **232**（覆蓋率 232/232） |
| **位元組讀回？**（只填 5 張表） | 見 §5.3 | 43 列 |

不變量：「活的」沒有任何一列的「誰讀它」是「內部」或「無」；狀態 ∉（只寫不讀, 查不到, 已停用）且「誰讀它」∈（內部, 無）的列＝0；表格形狀不符的列＝0。

## 0. 怎麼讀這張表

| 狀態 | 定義 |
|---|---|
| **活的** | 有 production 寫入 **且** 有 production 讀取 |
| **只寫不讀** | **有寫入端（不限 production），但查不到消費端**（客戶裁定讀法 A；完整條文見 §0.4） |
| **只讀不寫** | 有 production 讀取，查不到寫入端。本列的「寫入端」**仍是嚴格的 production 尺**，沒有跟著 `只寫不讀` 放寬——這是刻意的（見 §0.4 (2)） |
| **查不到** | 兩端都查不到。「寫入端」與 `只寫不讀` 共用同一把寬鬆尺（①～⑤ 任一即可）；留下來的 4 列（§2.6 ×1、§2.13 ×3）**寫入端本身是死碼**，死碼不是寫入路徑 |
| **已停用** | 程式碼中明文標記停用／退役 |
| **未落地** | 算得出來但沒有持久化（只活在 session）**且有消費端**。這是**單一欄位**的狀態，不是 §3 整節的性質：§3 共 61 列，其中 34 列不是本狀態（數法見 §3 標題）。沒有消費端的 session 欄位歸 `只寫不讀` |

- 「production」＝ 從 `app.py` 可達的 UI 路徑，或 `.github/workflows/` 有排程的 script。**手動 CLI script**（沒有 workflow 掛它）另行註明，不當 production。
- **行號產生方式**：一律 `git show origin/main:<path> | awk 'NR==N'` 直接印，**不經任何 `grep -v` 過濾**。
- **負控字串不得寫進本文件**（客戶 2026-09-16 裁示）。掃描時的負控（那個「應該 0 命中」的假符號）只准留在跑指令的終端機裡；文件裡一律寫成 `<負控串>` 並註明「負控為該輪自訂的隨機串，未列出」。理由：負控一旦被寫進文件，它自己就成了命中，下一個人拿同一個字串去掃文件會得到非 0，那條負控當場失效。不要換一個新字串寫進來；掃描時另須排除自身檔案，否則文件裡引用的符號名會讓正控也跟著假性命中。
- Google Sheets 的表分散在 **4 本不同的試算表**（＋1 個外部發佈 CSV），別混在一起看（見 §1 開頭）。
- **顆粒度：看欄，不看表**（客戶 2026-09-16 裁定，見 §0.3）：狀態以**一個欄位**為單位判。

### 0.1 「有 production 讀取」是什麼意思 —— 客戶 2026-09-16 裁定

> **客戶原話（逐字）**：「『有 production 讀取』＝ 資料到得了消費者。」

「讀取」指**資料到得了消費者**，不是「位元組被讀回記憶體」。這張表是拿來**重新設計 UI** 用的：對設計者而言，「Sheet 上有一張表、程式也把它讀進 DataFrame」如果沒有任何一個欄位上得了畫面，跟「沒有讀取端」在規劃上是同一件事——都得先做出消費端才看得到東西。

這條定義釘死後，「只寫不讀」會包含兩種完全不同的東西，而狀態欄分不出來，所以另立「位元組讀回？」一欄（§0.2）。

### 0.2 新增欄位：「位元組讀回？」（是／否）

**「位元組讀回？」與「狀態」是兩個不同的軸，不要當成同一件事的兩種寫法。**

| | 問的是什麼 | `_Ledgers` | `_持倉總覽` |
|---|---|---|---|
| **狀態** | 資料**到得了消費者**嗎？ | 只寫不讀 | 只寫不讀 |
| **位元組讀回？** | production 有沒有任何路徑，把存進去的**位元組真的讀回記憶體**？（不管讀回來後有沒有人用） | **是** | **否** |

- **「只寫不讀 ＋ 是」**：資料已完整讀回記憶體、只是沒人用，改個消費端就能用（`_Ledgers` 的 9 欄已整張進 DataFrame；`cache/fund_history.json` 的 `get_history_df()` 已寫好、零 caller）。
- **「只寫不讀 ＋ 否」**：連讀取路徑都不存在，要從零寫一條（`_持倉總覽` 全 repo 沒有任何 `load_*`；`data_cache/metadata.json` 沒有任何讀取端；`fund.db` 的讀取端在另一個 repo）。

**只填在「狀態 ＝ 只寫不讀」的 5 張表**：§1.4 `_Ledgers`、§1.5 `_持倉總覽`、§2.3 `cache/fund_history.json`、§2.9 `data_cache/metadata.json`、§2.18 `fund.db`，共 43 列（其中 41 列為「只寫不讀」，另 2 列為 §2.18 的「已停用」，同表欄位要對齊故一併填）。其餘狀態這一欄的值可由定義直接推出、不帶新資訊（活的／只讀不寫恆為「是」；未落地恆為「否」；已停用／查不到恆為「否」），硬填只會多出沒被查證過的格子，故刻意留白。只實測了那 43 列，其餘是從定義推的、不是量的。查不到答案的一律寫「**查不到**」，不猜。

### 0.3 顆粒度：看欄，不看表 —— 客戶 2026-09-16 裁定 ＋ 新增欄位「誰讀它」

> **客戶原話（逐字）**：「顆粒度：**看欄，不看表**。盤點表加一欄「**誰讀它**」（UI／內部／無）。」

判「活的／只寫不讀」的單位是**一個欄位**，要逐欄問：「這一欄的值，有沒有任何東西真的用到？」表層判準好維護，但會把「寫了 15 欄、只有 2 欄上得了畫面」說成「15 欄都是活的」；設計者照表層結論排版，會以為那 13 欄現成可用。實例：§1.8 `_portfolio_perf_history` 15 欄逐欄查後只有 `date` 與 `period_return_pct` 到得了畫面，另 13 欄只經 `getattr(self, h) for h in _HEADERS`（`repositories/portfolio_perf_repository.py:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，再由 `append_snapshot` 以 `asdict(s)`（`:192`）寫回。

**「誰讀它」與「狀態」是兩個不同的軸**（與「位元組讀回？」同理，三個軸互不取代）：

| 值 | 定義（客戶指定） | 本表的實例 |
|---|---|---|
| **UI** | 這一欄的值**到得了畫面**——被渲染，**或**被拿去算一個會渲染的值 | `Policies.*` 14 欄（`ui/helpers/portfolio/policy_admin_section.py:882` 的 `st.dataframe(_pdf_cached, …)` 整張渲染） |
| **內部** | 有程式讀它，但**只回流到儲存／計算中繼**，不上畫面 | `_portfolio_perf_history` 的 13 欄（`asdict()` 原樣寫回）；`cache/fred_release/*.cached_at`（只拿來算 30 天 TTL） |
| **無** | **沒有任何程式讀它** | `_T7_State.fund_code`／`.currency`／`.policy_id`（`load_all_ledgers_snapshot` 只取 `pk_str` 與 `ledger_json`） |
| **查不到** | 查了但答不出來 | 本表 232 列全部查得到，沒有用到這個值 |

**「畫面」的界線**：指使用者看得到的輸出（Streamlit 畫面；`watchlist.代號` 這種走 LINE 推播的也算，該列已就地註明）。`print()`／stderr log 不算畫面。理由：§1.4 `_Ledgers` 那 9 欄被讀進 DataFrame、只餵給一個 `len()`，結果進了沒有讀取端的 session key `_sheet_stats`，客戶已裁定那叫「只寫不讀」；開發者在 log 裡看得到，不等於資料到得了消費者。

**這一欄填在哪**：§1（89 列）＋ §2（82 列）＋ §3（61 列）＝ 232 列，覆蓋率 232/232。**§4 的 33 列（`st.secrets`／環境變數／`config.toml`）刻意不填**，兩個理由：(1) 密鑰與設定值依定義不該出現在畫面上，逐欄問「誰讀它」答案恆為「內部」，那是從欄位性質推出來的、不是查出來的；(2) 填了會誘發錯誤的機械翻轉——客戶的規則是「誰讀它＝內部或無 → 狀態不該叫活的」，§4 若照填，33 列會全部翻成「只寫不讀」，而 `secrets.FRED_API_KEY` 這種兩端都在 production、天天在用的東西被標成「只寫不讀」，會把要拿來做設計決策的表弄成假的。§4 盤的是「設定從哪來」，不是「資料到不到得了畫面」。

**群組列的已知限制**：本表有幾列**一列代表一整組欄位**（§5.1 列出清單）。群組列的「誰讀它」只能回答「這一組裡有沒有任何一欄到得了畫面」，回答不了逐欄的問題；一律取該組最強的值並在備註寫出內部組成，不翻狀態：
- §2.4 `pool.json[].{PoolEntry 10 欄}` → **UI**（8 欄 UI；`note`／`added_at` 為內部，見 §1.7）
- §2.5 `perf_history.json[].{PerfSnapshot 15 欄}` → **UI**（只有 2 欄 UI，13 欄為內部，見 §1.8）
- §2.16 最後一列（9 個 key）→ **UI**（只有 `verdict_cutoffs`／`phase_thresholds` 到得了畫面）
- §2.15 `config/macro_weights_active.json`（11-key 群組列）→ 歸 `只寫不讀`

不得把這幾列的「UI」讀成「這一組每一欄都到得了畫面」；要逐欄就得先拆開群組列，那會動到總數。

### 0.4 「只寫不讀」換定義 —— 客戶 2026-09-16 裁定讀法 A

> **客戶原話（逐字）**：「盤點表裁示 4：**選 A**。**照字面翻，同輪補改 §0 定義。**」
> **客戶原話（逐字）**：「`查不到` 桶 10 列：**一起翻，用同一把尺。**」

#### (1) 現行定義

| | **現行定義（客戶裁定讀法 A）** |
|---|---|
| **只寫不讀** ＝ | **有寫入端，但查不到消費端。** |
| 「寫入端」算到哪裡 | **不限 production。** 下列都算：① production 寫入路徑；② **手動 CLI script**（沒有 workflow 掛它）；③ **人工在 Google Sheets 上手填**；④ **人工編輯檔案 ＋ `git commit` 進 repo 的資料檔**；⑤ **寫進 `st.session_state`**。**②～⑤ 一律在該列就地註明是哪一種**（硬要求，不是建議） |
| 「查不到消費端」＝ | 依 §0.1：**資料到不了消費者**。位元組有沒有被讀回不算（那是 §0.2 另一欄在答的問題） |

為什麼：這張表是拿來重新設計 UI 的。若維持「只認 production 寫入」，沒有 production 寫入、但值確實存在檔案裡的列只能標「查不到」，設計者會讀成「這東西不存在」。實測：`cache/nav/TLZF9.json` 的 `code`／`fund_name`／`source`／`count` 四個鍵確實存在且已 commit；`config/preset_funds.json`、`services/config/macro_weights_active.json` 同理。「值在那裡、沒人用」與「連東西都沒有」是不同的施工量。

代價：「只寫不讀」這個桶子同時裝兩種東西——有 production 寫入的，與沒有 production 寫入的（目前 112 列中後者 23 列，約 20.5%；其中 ④ 人工編輯＋git commit 共 11 列、② 手動 CLI 共 4 列＋④ 產出後被 commit 之 4 列，餘為 ⑤ 等，逐列見各節）。**沒有 production 寫入的那些列，接了消費端也不會自己更新**，排版時要當成靜態內容或同時補一條寫入路徑。

#### (2) 放寬只發生在「沒有消費端」那一側（刻意的，不是漏改）

| 這一欄**有沒有**消費端 | 寫入端用哪把尺 | 可能落在哪幾個狀態 |
|---|---|---|
| **有**（誰讀它 ＝ UI） | **嚴格**：只認 production 寫入 | `活的`／`只讀不寫`（查不到 production 寫入）／`未落地`（只活在 session） |
| **沒有**（誰讀它 ＝ 內部／無） | **寬鬆**：①～⑤ 任一即可 | `只寫不讀`（值進得來）／`查不到`（值也進不來）／`已停用`（另依明文標記判） |

同一個「寫入端」在兩側回答的不是同一個問題：有消費端的列，寫入端回答「**這個值會不會自動更新**」——`只讀不寫` 存在的全部價值就是警告設計者「畫面已在用它、但沒有 production 寫入端，值只會靠人工／CLI 維護、會慢慢過期」，放寬就讓這個警告消失；沒有消費端的列，寫入端只在區分「**值在不在**」，值怎麼進去不影響設計者要做的事（都是接一個消費端）。

全域套寬鬆尺的後果（已實測）：現行 `只讀不寫` 的 9 列（`_macro_weights.B(payload_json)`、`watchlist.代號`、`cache/nav/*.history[]` 系列 3 列、`macro_thresholds_global.VIX_CRISIS/WARNING_THRESHOLD` 2 列、`services/config/macro_weights_active.json` 的 `.indicators{}` 與 9-key 群組列 2 列）會全部變成 `活的`，與客戶裁定的分布（`活的 111`／`只讀不寫 9`）不符。**這是已裁決的界線；要改它等於改本節規則，不屬盤點組自行擴充。**

#### (3) 各桶與這把尺的一致性（翻完後全桶重掃）

| 桶 | 列數 | 誰讀它分布 | 有沒有同型張力 |
|---|---|---|---|
| 活的 | 111 | UI 78（§4 的 33 列未填） | 沒有：有填的 78 列全是 UI，都有消費端 |
| 未落地 | 26 → 27（M1 補漏後） | UI | 沒有：沒有消費端的 2 列已翻走 |
| 只寫不讀 | 112 | 內部 63／無 49／UI 0 | 本來就是這個桶；UI 仍是 0 列 |
| 只讀不寫 | 9 | UI 9 | 有一個已知且刻意的分歧（見 (2)） |
| 查不到 | 4 | 無 4 | 沒有：4 列的寫入端本身是死碼，獨立重跑確認 |
| 已停用 | 2 | 無 2 | 沒有：依明文標記判，與兩端無關 |

「查不到」留下的 4 列：§2.6 `cache/fundclear/*`（整條 FundClear 回填鏈零入口）、§2.13 `/tmp/fund_cache/*`（三個 `_cache_save_*` 全 repo 零 CALL）。獨立重跑：`git grep -n "download_and_store\|find_fund_candidates\|list_classes_for" 9cbf0377 -- '*.py'` 與 `git grep -n "_cache_save_nav\|_cache_save_div\|_cache_save_meta" origin/main -- .` 的命中全是 `def`／`__all__`／`noqa: F401` re-export／註解，沒有一行是呼叫（正控：`save_holdings_overview` 在 `ui/helpers/cloud_io.py:289`、`ui/tab3_t7_ledger.py:461` 有真呼叫）。

13 列重判（§1.9 ×2、§2.1 ×5、§2.12 ×1、§2.14 ×2、§2.16 ×1、§3.4 ×2）與 10 列外溢候選（§2.14 ×1、§2.15 ×1、§2.17 ×4、§2.20 ×4）均已翻成 `只寫不讀`，**逐列的寫入端種類與「為什麼查不到消費端」寫在各節該列**。13 列的寫入端：§1.9／§2.16 無寫入函式（人工編輯，屬 ③／④）；§2.1 ×5 `scripts/fetch_nav_cache.py::save_cache`（無 workflow 掛它，② 手動 CLI）；§2.12 `scripts/calibrate_macro_score.py --emit-json`（② 手動 CLI）；§2.14 ×2 `services/fund_history.py::promote_to_preset`（production 零 caller）；§3.4 ×2 `st.session_state`（⑤）。

#### (4) 未涵蓋與限制（不寫全稱句）

- `只寫不讀` 現行 112 列的「誰讀它」＝內部 63／無 49／UI 0，沒有任何一列的值到得了畫面；橫跨 25 張表（含 §2.15／§2.17／§2.20）。寫入端有節層登記或列層「出處」欄登記；§1.9 與 §2.16 節層寫「寫：查不到」，因為沒有程式寫入函式，其寫入端是人工編輯（③／④，已就地註明）。
- 檢查只看**節層散文與列的出處欄**，**沒有回頭重追每一條寫入鏈**；若某表當初登記的寫入端本身寫錯，查不出來。
- 交叉表只看得到有填「誰讀它」的 232 列；§4 的 33 列未填、群組列藏得住逐欄層的張力。
- 沒有補「位元組讀回？」到翻進來的 13＋10 列，覆蓋率為 41/112（理由：那一欄問的是另一個量測，拿這次的證據去填等於拿 A 的證據填 B 的欄位）。
- 264 → 265 是 M1 補漏盤（§3.5 增 `_t3_cur_sheet_title` 一列），不是重數誤差；原 264 列的組成未增未減未合併。
- 本節與各翻轉均為單組產出，沒有第二組看過。

---

## 1. Google Sheets（11 張表，分屬 4 本 Sheet ＋ 1 個外部發佈 CSV）

**哪一本是哪一本**（這件事 `ui/tab6_manual.py` 的說明書沒講清楚，見 §6 發現 6）：

| Sheet 本 | 由誰決定 ID | 裡面有哪些分頁 |
|---|---|---|
| **持倉本** | `st.session_state["policy_sheet_id"]`／secret `POLICY_SHEET_ID` | `Policies`、各保單分頁、`_T7_State`、`_Ledgers`、`_持倉總覽` |
| **淨值本** | secret `NAV_SHEET_ID` → 程式內 baked 預設（`services/nav_history_gs.py:73`，**值不列出**） | `nav_history` |
| **選股池本** | secret `POOL_SHEET_ID` → baked 預設（`repositories/pool_repository.py:39`，**值不列出**） | `_fund_pool` |
| **總經本** | secret `macro_weights_sheet_id` | `_macro_weights`、`_portfolio_perf_history` |

### 1.1 `Policies`（v1 平面 schema・持倉本）
分頁名常數：`repositories/policy/_helpers.py:52` `DEFAULT_WORKSHEET = "Policies"`
欄位 SSOT：`ALL_COLS = REQUIRED_COLS + OPTIONAL_COLS`（`_helpers.py:50`）＝ **14 欄**

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `Policies.policy_id` | 活的 | **UI** | `repositories/policy/_helpers.py:26` | REQUIRED；複合主鍵之一 |
| `Policies.policy_name` | 活的 | **UI** | `repositories/policy/_helpers.py:27` | REQUIRED |
| `Policies.fund_url` | 活的 | **UI** | `repositories/policy/_helpers.py:28` | REQUIRED；**實際存的是基金代號**（`ui/helpers/cloud_io.py:244` 寫入 `"fund_url": _code`）；複合主鍵之一 |
| `Policies.invest_twd` | 活的 | **UI** | `repositories/policy/_helpers.py:29` | REQUIRED；TWD **金額**（非權重）；同 `(policy_id, fund_url)` 多筆 → 加總（`repositories/policy/v1.py:243`） |
| `Policies.invest_date` | 活的 | **UI** | `repositories/policy/_helpers.py:30` | REQUIRED；寫入端固定填 `""`（`ui/helpers/cloud_io.py:247`） |
| `Policies.currency` | 活的 | **UI** | `repositories/policy/_helpers.py:31` | REQUIRED |
| `Policies.fx_at_buy` | 活的 | **UI** | `repositories/policy/_helpers.py:32` | REQUIRED；寫入端固定填 `0.0`（`ui/helpers/cloud_io.py:249`） |
| `Policies.notes` | 活的 | **UI** | `repositories/policy/_helpers.py:33` | REQUIRED |
| `Policies.policy_tier` | 活的 | **UI** | `repositories/policy/_helpers.py:40` | OPTIONAL；`core`／`satellite`／`""` |
| `Policies.div_cash_pct` | 活的 | **UI** | `repositories/policy/_helpers.py:41` | OPTIONAL；配息現金給付 %（0~100） |
| `Policies.avg_nav_with_div` | 活的 | **UI** | `repositories/policy/_helpers.py:42` | OPTIONAL；平均買入含息單位成本 |
| `Policies.avg_nav` | 活的 | **UI** | `repositories/policy/_helpers.py:45` | OPTIONAL；平均買入淨值 |
| `Policies.fx_avg` | 活的 | **UI** | `repositories/policy/_helpers.py:46` | OPTIONAL；平均買入匯率 |
| `Policies.units` | 活的 | **UI** | `repositories/policy/_helpers.py:47` | OPTIONAL；持有單位數 |

讀：`repositories/policy/v1.py:39`（`load_policies`）→ `sync_policies_to_portfolio_funds`（`v1.py:201`）
寫：`repositories/policy/v1.py:139,155,157`
📌 **「誰讀它」＝ UI ×14 的出處（2026-09-16）**：`load_policies` 回的整張 DataFrame 進
`ss["policies_df"]`（`ui/helpers/cloud_io.py:459`），再由
`ui/helpers/portfolio/policy_admin_section.py:882` 的 **`st.dataframe(_pdf_cached, …)`** 整張渲染；
`:884-891` 的 `column_order` **逐字列出 v1 的 `policy_name` / `fund_url` / `invest_date` / `fx_at_buy` /
`notes` / `policy_tier`**，`:892-911` 的 `column_config` 給它們中文表頭。
⚠️ **`notes` 特別點名**：它是 14 欄中**唯一沒有被 `sync_policies_to_portfolio_funds` 帶進
`portfolio_funds` 的**（`v1.py:247-256` 的 dict 沒有它），但它**確實在這張表上看得到** ——
**這正是「看欄不看表」會抓到、而「看表」會漏掉的那種差異，方向剛好相反（表層會低估它）。**

### 1.2 各保單分頁（per-policy worksheet）— **同一張分頁有兩套 schema，看寫入端是誰**

⚠️ **這是本次盤點最重要的結構發現**：`repositories/policy/v2.py` 裡住著**兩套完全不同的欄位定義**，
兩套都在 production 寫同一種分頁（分頁名 = `policy_id`）：

#### 1.2a 舊路徑（v1 的 14 欄，主鍵 `fund_url`）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `<保單分頁>.(v1 14 欄同 §1.1)` | 活的 | **UI** | `repositories/policy/v2.py:282`（`cols = ALL_COLS`） | `upsert_fund_in_policy`（`v2.py:240`）以 **`fund_url` 為主鍵** upsert；表頭缺欄會自動升級（`v2.py:275`） |

production 寫入點：`ui/helpers/cloud_io.py:243`、`ui/tab3_portfolio.py:1575`、`ui/tab3_t7_ledger.py:1043`
production 讀取點：`ui/helpers/cloud_io.py:448`（`load_all_policy_worksheets`，`v2.py:179`）

#### 1.2b 新路徑（v2 的 10 欄，主鍵 `fund_code`）

欄位 SSOT：`ALL_COLS_V2`（`repositories/policy/v2.py:506`）＝ **10 欄**；中文表頭 `ZH_HEADERS_V2`（`v2.py:527`）；使用者輸入欄 `USER_INPUT_COLS`（`v2.py:550`，6 欄，跨到 `:554`）；自動欄 `AUTO_COLS`（`v2.py:556`，4 欄）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `<保單分頁v2>.policy_id` | 活的 | **UI** | `repositories/policy/v2.py:507` | 中文表頭「保單編號」；USER_INPUT |
| `<保單分頁v2>.fund_code` | 活的 | **UI** | `repositories/policy/v2.py:508` | 「基金代號」；USER_INPUT；**v2 偵測鍵**（`v2.py:499` 註） |
| `<保單分頁v2>.fund_name` | 活的 | **UI** | `repositories/policy/v2.py:509` | 「基金名稱」；AUTO（`v2.py:557`） |
| `<保單分頁v2>.currency` | 活的 | **UI** | `repositories/policy/v2.py:510` | 「幣別」；AUTO |
| `<保單分頁v2>.tier` | 活的 | **UI** | `repositories/policy/v2.py:511` | 「級別」；`core`／`satellite`／`""`；AUTO |
| `<保單分頁v2>.invest_twd` | 活的 | **UI** | `repositories/policy/v2.py:512` | 「淨投資金額」；USER_INPUT |
| `<保單分頁v2>.div_cash_pct` | 活的 | **UI** | `repositories/policy/v2.py:513` | 「現金給付%」0~100；USER_INPUT |
| `<保單分頁v2>.units` | 活的 | **UI** | `repositories/policy/v2.py:514` | 「持有單位數」；AUTO |
| `<保單分頁v2>.avg_nav` | 活的 | **UI** | `repositories/policy/v2.py:515` | 「平均買入單位成本」；USER_INPUT |
| `<保單分頁v2>.avg_fx` | 活的 | **UI** | `repositories/policy/v2.py:516` | 「平均買入匯率」；USER_INPUT |

寫：`ui/helpers/cloud_io.py:88,186`、`ui/helpers/v2_editor.py:455,529`（→ `write_policy_v2`，`v2.py:794`）
讀：`ui/helpers/cloud_io.py:156,325`、`ui/helpers/v2_editor.py:262`、`ui/helpers/portfolio/policy_admin_section.py:719`
退役但常數仍在：`item_type`／`avg_nav_with_div`／`amount`（中文別名 `_LEGACY_ZH_ALIASES_V2`，`v2.py:542`）→ **已停用**（`v2.py:501` 明文「v19.436 精簡：13 → 10 欄」；讀回時自動丟棄）

### 1.3 `_T7_State`（持倉本）
分頁名：`repositories/snapshot_repository.py:34`；欄位 `SNAPSHOT_COLS`（`:51`）＝ **6 欄**

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `_T7_State.pk_str` | 活的 | **UI** | `repositories/snapshot_repository.py:52` | 主鍵，格式 `"{policy_id}::{fund_code}"`（`repositories/policy/v1.py:221`） |
| `_T7_State.fund_code` | **只寫不讀** | **無** | `repositories/snapshot_repository.py:53` | `load_all_ledgers_snapshot`（`repositories/snapshot_repository.py:320-321`）只取 `pk_str` 與 `ledger_json`，本欄無任何讀取端 |
| `_T7_State.currency` | **只寫不讀** | **無** | `repositories/snapshot_repository.py:54` | 同上，`load_all_ledgers_snapshot` 不取本欄 |
| `_T7_State.policy_id` | **只寫不讀** | **無** | `repositories/snapshot_repository.py:55` | 同上，`load_all_ledgers_snapshot` 不取本欄 |
| `_T7_State.ledger_json` | 活的 | **UI** | `repositories/snapshot_repository.py:56` | **整本帳本的 JSON blob**（`snapshot_repository.py:152` = `json.dumps(Ledger.to_dict())`）。內含 `fund_code`／`currency`／`transactions[]`（8 欄）／`position`（5 欄）—— 見 §3.1 |
| `_T7_State.updated_at` | **只寫不讀** | **內部** | `repositories/snapshot_repository.py:57` | ISO ts（本機時區，`snapshot_repository.py:131`）　`get_state_metadata`（`:350-355`）讀本欄 → `_sheet_stats["last_sync"]`（`ui/helpers/portfolio/policy_admin_section.py:833`），而 `_sheet_stats` **全 repo 無讀取端**（該檔 `:843-845` 自陳「只有這一行寫、無人讀」） |

寫：`ui/helpers/cloud_io.py:282`、`ui/tab3_t7_ledger.py:457`（`save_all_ledgers_snapshot`，`:113`；**先 `ws.clear()` 再整批覆寫**，`:158`）
讀：`ui/helpers/cloud_io.py:477`、`ui/tab3_t7_ledger.py:476`（`load_all_ledgers_snapshot`，`:296`）
📌 **「誰讀它」的逐欄依據**：`load_all_ledgers_snapshot` 的迴圈
（`repositories/snapshot_repository.py:319-328`）**只碰兩個 key** ——
`rec.get("pk_str")`（`:320`）與 `rec.get("ledger_json")`（`:321`）。
`pk_str` 成為 `st.session_state["t7_ledgers"]` 的 key，被
`ui/tab3_t7_ledger.py:1937` 這種 `t7_ledgers[fund_pk_str(f)]` 的比對用來挑出要顯示的帳本 → **UI**；
`ledger_json` 反序列化成 `Ledger` 後直接上 T7 面板 → **UI**。
**其餘三欄（`fund_code` / `currency` / `policy_id`）只是給人看的冗餘欄，程式一次都沒讀。**
另一個讀取端 `get_state_metadata`（`:332`）只用 `updated_at`（`:350-352`）與 `len(df)`。

### 1.4 `_Ledgers`（持倉本）
分頁名：`repositories/ledger_repository.py:32`；欄位 `LEDGER_COLS`（`:34`）＝ **9 欄**

> 📌 **本表有「位元組讀回？」欄**（§0.2）：9 欄全部是「**是**」——
> `load_all_ledgers` 真的把整張表讀進 DataFrame、9 欄全部做過型別正規化，**只是結果沒人用**。

| 表 . 欄位 | 狀態 | 位元組讀回？ | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|---|
| `_Ledgers.policy_id` | 只寫不讀 | **是** | **內部** | `repositories/ledger_repository.py:35` | 複合主鍵之一 |
| `_Ledgers.date` | 只寫不讀 | **是** | **內部** | `repositories/ledger_repository.py:36` | `YYYY-MM-DD`（`:65` 正規化；讀回端 `:136` 再正規化一次） |
| `_Ledgers.code` | 只寫不讀 | **是** | **內部** | `repositories/ledger_repository.py:37` | 讀回端 `:137-138` `fillna("").astype(str).str.strip()` |
| `_Ledgers.action` | 只寫不讀 | **是** | **內部** | `repositories/ledger_repository.py:38` | 已知值 `buy`/`sell`/`dividend`/`fee`/`fx`（`:46`）；非列舉值不擋 |
| `_Ledgers.units` | 只寫不讀 | **是** | **內部** | `repositories/ledger_repository.py:39` | 讀回端 `:132` `_norm_float` |
| `_Ledgers.nav_at_action` | 只寫不讀 | **是** | **內部** | `repositories/ledger_repository.py:40` | 讀回端 `:133` `_norm_float` |
| `_Ledgers.twd` | 只寫不讀 | **是** | **內部** | `repositories/ledger_repository.py:41` | 讀回端 `:134` `_norm_float` |
| `_Ledgers.fee` | 只寫不讀 | **是** | **內部** | `repositories/ledger_repository.py:42` | 讀回端 `:135` `_norm_float` |
| `_Ledgers.note` | 只寫不讀 | **是** | **內部** | `repositories/ledger_repository.py:43` | |

寫：`ui/tab3_t7_ledger.py:699`（`append_ledger_row`）、`ui/tab3_t7_ledger.py:1030`（`replace_ledgers_for_policy`）
讀：`ui/helpers/portfolio/policy_admin_section.py:825`（`load_all_ledgers`，`ledger_repository.py:111`）
⚠️ 兩個寫入端都在 **OAuth 登入分支**內（`ui/tab3_t7_ledger.py:693,1027` 先建 OAuth client）

> **為什麼是「只寫不讀」**（依 §0.1：資料到得了消費者）：
> **事實 1：上面那個「讀」，取回的資料到不了任何畫面。** 逐行 `awk 'NR==N'` 實測：
> `ui/helpers/portfolio/policy_admin_section.py:825` `_led_df = load_all_ledgers(_cli, _sheet_id)`
> → `:826` `_led_ct = len(_led_df)` → `:829-834` 只把 `len()` 連同另外三個數字塞進
> `st.session_state["_sheet_stats"]`。**9 個欄位的內容一個都沒有被使用。**
> **事實 2：`_sheet_stats` 全 repo 零讀取端。** `git grep -n "_sheet_stats" origin/main -- .`
> → `.py` 內僅 `policy_admin_section.py` 的 `:819`（註解）／`:820`（`def _refresh_sheet_stats`）／
> `:829`（**唯一寫入**）／`:843`（註解）／`:871`（呼叫 `_refresh_sheet_stats`），**沒有任何讀取**；
> 另 3 筆在 `ARCHITECTURE.md:1046`、`SPEC.md:1312,1321`，屬文件。
> 該檔 `:843-848` 的註解自己寫著：「本處寫入的 `_sheet_stats` **全 repo 沒有任何讀取端**
> （AST + grep 窮舉：只有這一行寫、無人讀）—— 它的 3 個 `st.metric` 消費者已於 v18.169 隨
> 「📋 保單清單」區塊移除」。
> **事實 3：`ui/tab3_portfolio.py:42` 只 import、從未呼叫。** 該檔內 `load_all_ledgers`
> 這個 token **只出現 1 次**，就是 `:41-43` 那個 import 區塊本身。
>
> 與 §2.3 `cache/fund_history.json` 用**同一把尺**，兩節都是「只寫不讀」；兩節的「位元組讀回？」也都是「是」
> （§2.3 的位元組是被 `record_fund` 自己的 read-modify-write 讀回來的，見該節）。
>
> ⚠️ 「只寫不讀」只說沒有人把它讀回來用，不說沒有寫進去：
> 逐筆交易確實一列一列被 `append_ledger_row` 寫上雲（`repositories/ledger_repository.py:165`），**9 欄的資料在 Sheet 上是完整的**。
> 🔧 **對新 UI 的意思**：**「只寫不讀 ＋ 是」是最便宜的那一種** ——
> `load_all_ledgers` 已經把 9 欄整張讀成 DataFrame 並做完型別正規化（`:127-139`），
> 現在只被 `len()` 用掉。**要做「交易流水」畫面，不必新寫任何取數，接上那個 DataFrame 即可。**
> ⚠️ 兩個寫入端都在 OAuth 登入分支內（見上），**未登入時這張表不會累積**。

### 1.5 `_持倉總覽`（持倉本）— **只寫不讀**
分頁名：`repositories/snapshot_repository.py:39`；欄位 `HOLDINGS_COLS`（`:41`）＝ **13 欄**（中文表頭）

> 📌 **本表有「位元組讀回？」欄**（§0.2）：13 欄全部是「**否**」——
> **連讀取函式都不存在**（`repositories/snapshot_repository.py` 的 `def` 全列裡沒有任何 holdings 的 `load_*`）。
> **這就是它與 §1.4 `_Ledgers` 的差別**：兩者狀態同為「只寫不讀」，但這一張要**從零寫一條讀取路徑**。

| 表 . 欄位 | 狀態 | 位元組讀回？ | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|---|
| `_持倉總覽.保單號碼` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:42` | 來源 `funds_lookup[pk].policy_id` 或 pk 前綴（`:247`） |
| `_持倉總覽.基金代碼` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:42` | |
| `_持倉總覽.基金名稱` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:42` | 來源 `portfolio_funds[].name` |
| `_持倉總覽.幣別` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:42` | |
| `_持倉總覽.級別` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:42` | 值為中文「核心」／「衛星」／`""`（`:250`）**與別處的 `core`/`satellite` 不同字面** |
| `_持倉總覽.持有單位數` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:43` | round 4（`:258`） |
| `_持倉總覽.平均成本淨值` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:43` | round 4 |
| `_持倉總覽.平均含息成本` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:43` | round 4 |
| `_持倉總覽.平均匯率` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:43` | round 4 |
| `_持倉總覽.投資金額(TWD)` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:44` | int |
| `_持倉總覽.現金給付%` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:44` | |
| `_持倉總覽.累積已領配息(TWD)` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:44` | round 0 |
| `_持倉總覽.更新時間` | 只寫不讀 | 否 | **無** | `repositories/snapshot_repository.py:44` | `%Y-%m-%d %H:%M`（UTC+8，`:235`） |

寫：`ui/helpers/cloud_io.py:289`、`ui/tab3_t7_ledger.py:461`（`save_holdings_overview`，`:222`；**clear + 整批覆寫**）
讀：**查不到**。查法：`git grep -n '持倉總覽\|HOLDINGS_TAB\|HOLDINGS_COLS' origin/main -- '*.py'`，
命中 27 行逐一判讀，**沒有任何 `load_*` 函式**（對照組 `T7_STATE_TAB` 同一條指令有 `load_all_ledgers_snapshot`）。
這是 by design——`ui/tab6_manual.py:641` 自陳「給**人看**的完整成本帳本」。

> 📌 **「位元組讀回？＝ 否」的實測**：
> `git show origin/main:repositories/snapshot_repository.py | grep -n '^def '` → 全部 7 個 def：
> `_with_quota_retry`(`:67`) / `ensure_state_worksheet`(`:75`) / `save_all_ledgers_snapshot`(`:113`) /
> `_ensure_overview_worksheet`(`:192`) / **`save_holdings_overview`(`:222`)** /
> `load_all_ledgers_snapshot`(`:296`) / `get_state_metadata`(`:332`)。
> **holdings 只有 `save_*`，沒有 `load_*`；`_T7_State` 才有 `load_all_ledgers_snapshot`（同檔內的正對照）。**
> 負控：`<負控串>` 同型指令 → 0 命中（exit=1）。

### 1.6 `nav_history`（淨值本）
分頁名：`services/nav_history_gs.py:65`；欄位 `_NAV_HEADERS`（`:66`）＝ **7 欄**

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `nav_history.code` | 活的 | **UI** | `services/nav_history_gs.py:66` | 複合主鍵之一 |
| `nav_history.date` | 活的 | **UI** | `services/nav_history_gs.py:66` | 複合主鍵之一；去重靠 `(code, date)` |
| `nav_history.nav` | 活的 | **UI** | `services/nav_history_gs.py:66` | |
| `nav_history.fund_name` | **只寫不讀** | **內部** | `services/nav_history_gs.py:66` | 可留空，系統補（`ui/tab6_manual.py:638`）　`load_points`（`services/nav_history_gs.py:808`）把本欄讀進 dict，但 4 個消費端（`load_series` / `coverage_status` / `fundclear_backfill:188-190` / `nav_history_store:715`）**沒有一個取用它** |
| `nav_history.source` | **只寫不讀** | **內部** | `services/nav_history_gs.py:66` | 同上（`:809` 讀進 dict，無消費端取用） |
| `nav_history.recorded_at` | **只寫不讀** | **內部** | `services/nav_history_gs.py:66` | 同上（`:810` 讀進 dict，無消費端取用） |
| `nav_history.currency` | 活的 | **UI** | `services/nav_history_gs.py:67` | 第 7 欄，後加；舊分頁靠 `_ensure_grid_width`（`:316`）補欄寬 |

寫（production）：`ui/helpers/nav_history_hook.py:138`、`ui/tab_manage.py:615`（**別名匯入 `_gs_append`**，`:614`）、
`ui/tab5_data_guard.py:1851`（`import_csv_text`）
⚠️ `services/fundclear_backfill.py:303` 也呼叫 `append_points`，但它住在 `download_and_store`（`:237`）裡，
**那支零 caller**（見 §2.6）→ **這條寫入路徑目前打不開**
寫（CI 排程）：`scripts/weekly_nav_backfill.py`（`.github/workflows/weekly_nav_backfill.yml`）
寫（**使用者自己的 NAS／本機 crontab —— 不在本 repo 的 CI 內**）：`scripts/accumulate_nav_tw.py`
（`scripts/accumulate_nav_tw.py:73-74` `from services.nav_history_gs import append_points` / `append_fn = append_points`）

> ⚠️ **`scripts/accumulate_nav_tw.py` 不是 CI 排程**，它跑在使用者的 NAS／本機 crontab：
> `git grep -n "accumulate_nav_tw" origin/main -- '.github/workflows/*'` → **無輸出，exit=1（0 命中）**；
> **正控** `git grep -n "export_fund_db" origin/main -- '.github/workflows/*'` → `export_db.yml:39: run: python scripts/export_fund_db.py --no-live --output fund.db`；
> **負控** `git grep -n "<負控串>" origin/main -- '.github/workflows/*'` → **0 命中（exit=1）**。
> repo 內三處都說它跑在**使用者的 NAS／本機 crontab**，逐行 `awk 'NR==N'` 原文（未經任何 `grep -v`）：
> `docs/NAV_NAS_CRON_SETUP.md:89` → `30 18 * * 1-5  cd /path/to/my-Fund-dashboard && python scripts/accumulate_nav_tw.py >> /var/log/nav_accumulate.log 2>&1`
> `STATE.md:1404` → ``  `30 18 * * 1-5 cd <repo> && python scripts/accumulate_nav_tw.py`(台灣時間傍晚,NAV T+1 多傍晚更新)。 ``
> `scripts/accumulate_nav_tw.py:18` → 同一條 cron 行（在 module docstring 的「4. cron」段內）。
> GitHub Actions 在 repo 裡看得到、查得到上次執行時間；NAS crontab **不在 repo、也不在 Actions**。
> ⚠️ `nav_history` 是本表標為「**唯一不可再生**」的那張表（`ui/tab6_manual.py:652`）。
> 它每天有沒有在累積，**取決於使用者 NAS 上那條 crontab 有沒有在跑** —— **本盤點查不到它現在的狀態（NV）。**
> 本節 7 欄的「活的」不受此影響：`nav_history` 另有 3 個 production UI 寫入端
> （`ui/helpers/nav_history_hook.py:138`、`ui/tab_manage.py:615`、`ui/tab5_data_guard.py:1851`）
> ＋ 1 個真正掛 workflow 的 CI 寫入端（`scripts/weekly_nav_backfill.py`）。

讀：`services/fund_service.py:1095`（`load_series`）、`ui/tab5_data_guard.py:76`（**別名 `_c`**）、
`ui/views/page_05_settings.py:1313`（**別名 `fetch_nav_coverage`**）、`scripts/watchlist_push.py:167`
⚠️ **本表是唯一不可再生的資料**（`ui/tab6_manual.py:652` 明文）
📌 **「誰讀它」的逐欄依據**：`load_points`（`services/nav_history_gs.py:803-814`）
把 7 欄全部讀進 dict，但**四個消費端只取其中四欄** ——
`load_series`（`:832-833`）用 `date` / `nav`，`:848` 用 `currency`（→ `reconcile_row_currencies`
→ `s.attrs["currency"]` → `services/fund_service.py:1158` 決定 merged 序列的幣別宣告，**影響畫面上的
metrics**）；`coverage_status`（`:885-888`）用 `code` / `date`；
`services/fundclear_backfill.py:188-190` 用 `date` / `nav`；
`services/nav_history_store.py:717-718` 用 `code`（分組後整包傳給 `analyze_backfill_conflict`，
而那支也只讀 `date` / `nav`）。
→ **`fund_name` / `source` / `recorded_at` 讀得回來，但沒有一個消費端取用。**

### 1.7 `_fund_pool`（選股池本）
分頁名：`repositories/pool_repository.py:26`；欄位 `_HEADERS`（`:32`）＝ **10 欄**（＝ `PoolEntry` 欄位，`:46`）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `_fund_pool.code` | 活的 | **UI** | `repositories/pool_repository.py:47` | 主鍵 |
| `_fund_pool.name` | 活的 | **UI** | `repositories/pool_repository.py:48` | |
| `_fund_pool.category` | 活的 | **UI** | `repositories/pool_repository.py:49` | |
| `_fund_pool.type_override` | 活的 | **UI** | `repositories/pool_repository.py:50` | 合法值 `震盪`／`成長`／`""`（`:40`） |
| `_fund_pool.note` | **只寫不讀** | **內部** | `repositories/pool_repository.py:51` | 只在 `to_row`（`:70`）序列化與 `switch_advisor_section.py:591` 原值保留時出現；選股池表格（`:547-550`）**不含本欄**，新增表單（`:575-580`）也沒有輸入框 |
| `_fund_pool.added_at` | **只寫不讀** | **內部** | `repositories/pool_repository.py:52` | ISO date（UTC+8，`:89`）　只在 `to_row`（`:70`）、`upsert` 補預設（`:156-157`／`:434-435`）、`switch_advisor_section.py:592` 原值保留；表格不顯示 |
| `_fund_pool.status` | 活的 | **UI** | `repositories/pool_repository.py:53` | 狀態機 `WATCHING`/`TRIGGERED`/`HOLDING`/`CLOSED`（`:42`）；非法值強制回 `WATCHING`（`:63`） |
| `_fund_pool.isin` | 活的 | **UI** | `repositories/pool_repository.py:55` | v19.472 併入「代號對照表」；`resolve_isin`（`:665`）供補淨值用 |
| `_fund_pool.currency` | 活的 | **UI** | `repositories/pool_repository.py:56` | `resolve_currency`（`:671`） |
| `_fund_pool.morningstar_secid` | 活的 | **UI** | `repositories/pool_repository.py:57` | `resolve_secid`（`:656`）／`set_secid`（`:677`）回存 |

寫：`ui/helpers/fund_grp_health/switch_advisor_section.py:599,616,623,651`、`scripts/fill_pool_currency.py:88`（workflow `fill_pool_currency.yml`）
讀：`ui/tab_manage.py:152,227,346`、`ui/tab_fund_grp_health.py:489`、`ui/tab_batch_analysis.py:241`、
`ui/tab3_portfolio.py:1985`（**別名 `_lp_h`**）、`repositories/fund/sources.py:964,972,974,1696,1716,1718,1958,1971`（多處**別名匯入**）、
`repositories/fund/fund_orchestration.py:77,80,109`、`services/nav_history_store.py:551,790`、
`scripts/weekly_nav_backfill.py:73`、`scripts/weekly_switch_notify.py:305`
⚠️ **`_fund_pool` 是全站「code → ISIN／晨星 secId／幣別」的唯一對照表**（`repositories/pool_repository.py:31` 明文「退役獨立 id_map_repository」）
📌 **「誰讀它」的逐欄依據**：選股池表格
（`ui/helpers/fund_grp_health/switch_advisor_section.py:547-550` 的
`pd.DataFrame([{...} for e in pool])` ＋ `:551` `st.dataframe`）顯示
**代號／名稱(自動)／ISIN／幣別(自動)／補淨值／手動型態／狀態** 七格；
其中「補淨值」由 `_navfill(e)`（`:539-544`）依 `morningstar_secid` → `isin` 判讀，
`category` 則走 `_assemble_rows` 的 `基金類別`（`:78`／`:173`）。
→ **8 欄 UI。`note` / `added_at` 兩欄不在表格裡，新增表單（`:575-580`）也只收「基金代號」與「ISIN」，
它們只在 `to_row`（`:69-71`）序列化與 upsert 時原值保留（`:591-592`）。**

### 1.8 `_portfolio_perf_history`（總經本）
分頁名：`repositories/portfolio_perf_repository.py:38`；欄位 `_HEADERS`（`:39`）＝ **15 欄**
（`PerfSnapshot` 欄位順序由 `:365` 的 `assert` 鎖死）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `_portfolio_perf_history.date` | 活的 | **UI** | `repositories/portfolio_perf_repository.py:51` | ISO date（TW），唯一鍵 |
| `.period_return_pct` | 活的 | **UI** | `repositories/portfolio_perf_repository.py:52` | 缺值存空字串、讀回 `None`（`:30` 明文） |
| `.cagr_pct` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:53` | 唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.cagr_pct\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.ann_vol_pct` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:54` | 唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.ann_vol_pct\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.sharpe` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:55` | 唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。⚠️ **本欄的 grep 不是 0 行，是 5 行，逐行判讀後仍成立**：`git grep -n "\.sharpe\b" origin/main -- '*.py' ':!tests/*'` → **5 行**，全部是 `services/health/grade.py:201`／`ui/helpers/fund_grp_health/ai.py:126`／`quality.py:8`／`unified.py:36`／`ui/views/page_02_health.py:1396` 的**註解或 docstring**，講的是**單一基金的 `metrics.sharpe`**（`calc_metrics` 算的），**不是 `PerfSnapshot.sharpe`（投組層快照）**。**同名不同物，典型的子字串陷阱。****本表其餘 12 欄該指令確實回 0 行。** |
| `.max_drawdown_pct` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:56` | 唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.max_drawdown_pct\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.n_funds` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:57` | int　唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.n_funds\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.total_cost_twd` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:58` | 成本基礎 Σ `invest_twd`（**非市值**）　唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.total_cost_twd\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.is_equal_weight` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:59` | Σ invest_twd ≤ 0 時退等權的旗標　唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.is_equal_weight\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.weights_hash` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:60` | 唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.weights_hash\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.weights_json` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:61` | 歸一化權重 JSON　唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.weights_json\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.coverage_start` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:62` | 唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.coverage_start\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.coverage_end` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:63` | 唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.coverage_end\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.n_days` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:64` | int　唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.n_days\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |
| `.recorded_at` | **只寫不讀** | **內部** | `repositories/portfolio_perf_repository.py:65` | ISO ts（UTC）　唯一消費端 `ui/helpers/fund_grp_health/switch_advisor_section.py:474,480-481` 只用 `date` 與 `period_return_pct`；本欄只經 `getattr(self, h) for h in _HEADERS`（`:71`）與 `dict(zip(_HEADERS, row))`（`:78`）原樣往返，`append_snapshot` 再以 `asdict(s)`（`:192`）寫回。實測 `git grep -n "\.recorded_at\b" origin/main -- '*.py' ':!tests/*'` → **0 行** |

寫：`ui/helpers/fund_grp_health/switch_advisor_section.py:343`（`append_snapshot`，`:350`）
讀：`ui/helpers/fund_grp_health/switch_advisor_section.py:460`（`load_snapshots`，`:341`）
⚠️ 與 `_macro_weights` **同一本 Sheet**（`repositories/portfolio_perf_repository.py:213` 用 `macro_weights_sheet_id`）

> 📌 **本表 15 欄中 13 欄為「只寫不讀」**（依 §0.3「看欄，不看表」；這一張是該原則的示範案例，所以把鏈路完整寫出來）：
> **唯一的讀取端**是 `ui/helpers/fund_grp_health/switch_advisor_section.py:460` `load_snapshots()`，
> 回來之後**只有三處用到欄位值**（逐行 `awk 'NR==N'` 實測）：
> `:474` `f"…（最新 {_last.date}）"`、`:480` `[s.period_return_pct for s in _snaps]`、
> `:481` `index=[s.date for s in _snaps]`。**其餘 13 欄一次都沒有被取用。**
> 它們的來回路徑是**泛型的**、不碰個別欄名：
> 寫 `[_cell(getattr(self, h)) for h in _HEADERS]`（`repositories/portfolio_perf_repository.py:71`）、
> 讀 `dict(zip(_HEADERS, row))`（`:78`）、再寫回 `asdict(s)`（`:192`）。
> **在表層它們是「活的」；在欄層，13 欄是「只寫不讀」。**
>
> ⚠️ **這不代表那 13 欄沒有價值** —— 它們**真的被存下來了、也真的讀得回來**，
> 缺的只是一個用它們的畫面。對重新設計 UI 而言，這是**最便宜的一類**：
> 資料已經在了（每按一次快照鈕就多一列），**接個消費端就能畫**。
> ⚠️ 同一組欄位在 §2.5 `cache/portfolio_perf/perf_history.json`（本地後端）是「一列代表 15 欄」的群組列，
> 依 §0.3 的群組列規則標「UI」、狀態未翻 —— **兩節不是互相矛盾，是顆粒度不同。**

### 1.9 `_macro_weights`（總經本）— **只讀不寫**
分頁名：`services/macro/weights_store.py:34`；格線 `A1:C3`

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `_macro_weights.A(slot)` | **只寫不讀** | **無** | `services/macro/weights_store.py:29`（schema 註解） | 只有 `active` 一列（row 3，`:35`）　**值在哪**：`_macro_weights` 分頁的 **A3 儲存格**，由**使用者自己在 Google Sheets 上手填**（本節「寫：**查不到**」＝ 沒有程式寫入端；實測 `git grep -n "save_active" origin/main -- '*.py'` → **0 命中（exit=1）**，正控 `load_active` → 11 命中）。**為什麼沒有畫面消費者**：唯一讀取端 `_gs_load`（`:217`）只讀 `ws.acell(f"B{row}")` —— **只碰 B 欄**；`row` 由程式常數 `_GS_SLOT_ROWS`（`:213`）決定，**不是**從 A 欄查出來的，A 欄因此從未被讀回。 |
| `_macro_weights.B(payload_json)` | 只讀不寫 | **UI** | `services/macro/weights_store.py:217`（`ws.acell(f"B{row}")`） | JSON；必要鍵 `version`+`indicators`（`:25`、`:232`） |
| `_macro_weights.C(updated_at)` | **只寫不讀** | **無** | `services/macro/weights_store.py:29` | **值在哪**：`_macro_weights` 分頁的 **C3 儲存格**，同 A 欄 —— 人工在 Google Sheets 上手填，程式沒有寫入端。**為什麼沒有畫面消費者**：`_gs_load`（`:217`）只讀 B 欄，C 欄從未被讀回；模組內也沒有任何地方取用它。 |

讀：`services/macro/weights_store.py:206`（`_gs_load`）← `load_active`（`:239`）
← `apply_weight_overrides`（`services/macro/composite_score.py:124`、`services/macro/causal_sankey.py:606`、`services/realtime_signal.py:75`）、
`get_verdict_cutoffs`（`composite_score.py:270,300`、`services/macro/explain.py:242`）、
`get_phase_thresholds`（`services/calibration/macro_score.py:303`）
寫：**查不到。** 查法：`grep -rn '_gs_get_worksheet' --include=*.py .`（排除 tests）→
只有 `:124` 定義、`:209` 註解、`:214` 用 **`for_write` 預設 False** 呼叫。
`for_write=True` 的分支（`:197` `add_worksheet`）**零 call site**；模組也**沒有 `save_active`**
（`grep -n '^def ' services/macro/weights_store.py` 全列無）。
→ **payload 要使用者自己在 Google Sheets 上手填。**

### 1.10 追蹤清單 CSV（`WATCH_CSV_URL`，外部發佈 CSV，非本 repo 的 Sheet）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `watchlist.代號`（或 `code`/`ticker`…） | 只讀不寫 | **UI** | `scripts/watchlist_push.py:79`（表頭精確比對）、`:81`（substring 退路） | **只讀這一欄**；無表頭時退回全表 token 掃描（`:89`）。消費者：`scripts/weekly_switch_notify.py:314`、`scripts/dividend_calendar_notify.py:225`。workflow `weekly_switch_notify.yml`／`dividend_calendar_notify.yml`／`watchlist_verify.yml` |

---

## 2. 本地檔案（20 組）

### 2.1 `cache/nav/{CODE}.json` — GitHub Actions 預抓的 NAV 種子檔

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `cache/nav/*.code` | **只寫不讀** | **無** | `scripts/fetch_nav_cache.py:542` | **值在哪**：`cache/nav/TLZF9.json` —— **已 commit 進 repo**（實測頂層鍵恰為 `code`／`fund_name`／`updated_at`／`source`／`count`／`history` 六個，本欄真的在檔案裡）；寫入端 `scripts/fetch_nav_cache.py::save_cache` 是**手動 CLI**（8 個 workflow 無 `fetch_nav_cache.yml`）。**為什麼沒有畫面消費者**：唯一讀取端 `_src_cache_files`（`repositories/fund/sources.py:1221`）只取 `data.get("history", [])`（`:1236`）與 `data.get("updated_at", "")`（`:1246`）——**本欄從未被讀回**。 |
| `cache/nav/*.fund_name` | **只寫不讀** | **無** | `scripts/fetch_nav_cache.py:543` | 樣本檔實測為空字串　**值在哪**：`cache/nav/TLZF9.json` —— **已 commit 進 repo**（實測頂層鍵恰為 `code`／`fund_name`／`updated_at`／`source`／`count`／`history` 六個，本欄真的在檔案裡）；寫入端 `scripts/fetch_nav_cache.py::save_cache` 是**手動 CLI**（8 個 workflow 無 `fetch_nav_cache.yml`）。**為什麼沒有畫面消費者**：唯一讀取端 `_src_cache_files`（`repositories/fund/sources.py:1221`）只取 `data.get("history", [])`（`:1236`）與 `data.get("updated_at", "")`（`:1246`）——**本欄從未被讀回**。 |
| `cache/nav/*.updated_at` | **只寫不讀** | **內部** | `scripts/fetch_nav_cache.py:544` | UTC ISO；讀取端只取前 10 碼（`repositories/fund/sources.py:1247`）並掛進 `attrs["cache_updated_at"]`（`:1253`）　**值在哪**：`cache/nav/TLZF9.json` —— **已 commit 進 repo**（實測頂層鍵恰為 `code`／`fund_name`／`updated_at`／`source`／`count`／`history` 六個，本欄真的在檔案裡）；寫入端 `scripts/fetch_nav_cache.py::save_cache` 是**手動 CLI**（8 個 workflow 無 `fetch_nav_cache.yml`）。**為什麼沒有畫面消費者**：`_src_cache_files` 讀回它之後只做兩件事 —— `:1247` 把前 10 碼塞進一個 `print()`，`:1253` 掛進 `Series.attrs["cache_updated_at"]`。依 §0.3 的界線，**`print()`／stderr log 不算畫面**；`attrs` 那一條本組也查不到畫面消費端。**這是 §2.1 五列裡唯一被讀回記憶體的一欄**，故「誰讀它」是「內部」而非「無」。 |
| `cache/nav/*.source` | **只寫不讀** | **無** | `scripts/fetch_nav_cache.py:545` | **值在哪**：`cache/nav/TLZF9.json` —— **已 commit 進 repo**（實測頂層鍵恰為 `code`／`fund_name`／`updated_at`／`source`／`count`／`history` 六個，本欄真的在檔案裡）；寫入端 `scripts/fetch_nav_cache.py::save_cache` 是**手動 CLI**（8 個 workflow 無 `fetch_nav_cache.yml`）。**為什麼沒有畫面消費者**：唯一讀取端 `_src_cache_files`（`repositories/fund/sources.py:1221`）只取 `data.get("history", [])`（`:1236`）與 `data.get("updated_at", "")`（`:1246`）——**本欄從未被讀回**。 |
| `cache/nav/*.count` | **只寫不讀** | **無** | `scripts/fetch_nav_cache.py:546` | `len(history)`　**值在哪**：`cache/nav/TLZF9.json` —— **已 commit 進 repo**（實測頂層鍵恰為 `code`／`fund_name`／`updated_at`／`source`／`count`／`history` 六個，本欄真的在檔案裡）；寫入端 `scripts/fetch_nav_cache.py::save_cache` 是**手動 CLI**（8 個 workflow 無 `fetch_nav_cache.yml`）。**為什麼沒有畫面消費者**：唯一讀取端 `_src_cache_files`（`repositories/fund/sources.py:1221`）只取 `data.get("history", [])`（`:1236`）與 `data.get("updated_at", "")`（`:1246`）——**本欄從未被讀回**。 |
| `cache/nav/*.history[]` | 只讀不寫 | **UI** | `scripts/fetch_nav_cache.py:547` | 最多 750 筆、日期新→舊（`:562,563`） |
| `cache/nav/*.history[].date` | 只讀不寫 | **UI** | `scripts/fetch_nav_cache.py:562` | |
| `cache/nav/*.history[].nav` | 只讀不寫 | **UI** | `scripts/fetch_nav_cache.py:562` | |

寫：`scripts/fetch_nav_cache.py:539`（`save_cache`）—— ⚠️ **`.github/workflows/fetch_nav_cache.yml` 不存在**
（`git ls-tree -r --name-only origin/main | grep '^.github/workflows/'` 共 8 個，無此檔）→ **只剩手動觸發**
讀：`repositories/fund/sources.py:1221`（`_src_cache_files`）—— `fetch_nav` 全敗後的最終降級
repo 內實體檔：**只有 1 個**（`cache/nav/TLZF9.json`，`.gitignore` 白名單唯一例外）
品質閘：`shared/data_quality.assess_nav_cache_quality`（`sources.py:1273`）＋ `shared/schemas.validate_fund_nav`（`:1281`）

> ⚠️ **上表 8 列為「只讀不寫」**（依 §0 的定義，不是新標準）：§0 寫「**活的** ＝ 有 production 寫入 **且** 有 production 讀取」，
> 且「production ＝ 從 `app.py` 可達的 UI 路徑，或 `.github/workflows/` 有排程的 script；
> **手動 CLI script**（沒有 workflow 掛它）**不當 production**」。
>
> **實測（指令與真實輸出照抄）**：
> `git ls-tree -r --name-only origin/main | grep '^.github/workflows/'` → **8 個**：
> `dividend_calendar_notify.yml` / `export_db.yml` / `fill_pool_currency.yml` / `pr-check.yml` /
> `update_macro_history.yml` / `watchlist_verify.yml` / `weekly_nav_backfill.yml` / `weekly_switch_notify.yml`
> —— **無 `fetch_nav_cache.yml`**。
> `git grep -n "fetch_nav_cache" origin/main -- '.github/workflows/*'` → **1 行，而且是註解**：
> `update_macro_history.yml:4:  # 每週日 UTC 00:00（台灣時間 週日 08:00）— 與 fetch_nav_cache 每日 cron 錯開`。
> **正控** `git grep -n "export_fund_db" origin/main -- '.github/workflows/*'` → 命中 `export_db.yml:39`；
> **負控** `git grep -n "<負控串>" origin/main -- '.github/workflows/*'` → **0 命中（exit=1）**。
> → **寫入端不是 production；讀取端 `repositories/fund/sources.py:1221` 是 production** ⇒ 依 §0 ＝ **只讀不寫**。
>
> §2.12 `data_cache/macro_thresholds_global.json`（唯一寫入端是手動 CLI、production 有讀）與
> §2.14 `config/preset_funds.json`（只能人手改檔 ＋ git commit、production 有讀）用的是同一把尺。
>
> ⚠️ **這不代表這份快取沒在用。** `cache/nav/TLZF9.json` **已 commit 進 repo**，
> production 的 `fetch_nav` 全敗降級鏈**真的讀得到它**。這裡分類的是「它怎麼被寫進來」那一半。
> ⛔ **Gate**：若客戶／總管決定把「已 commit 進 repo 的資料檔」也算 production 寫入，那是 **§0 定義的修改**：
> 本列會翻回「活的」，**而且 §2.12 / §2.14 必須一起翻**。

**權利清點（只盤點、不刪）**：`cache/nav/TLZF9.json`——檔內 `source` 欄標示為 `cache_only`（快取標記，未記載原始來源），**registry 無對應 `cache_only` unit，原始來源鏈查不到（不猜）；registry 的 NAV 類登記為 `moneydj:*`（tos_restricted，c7551814231），但檔內 `cache_only` 與 MoneyDJ 鏈的關聯無證據、也未排除** → 權利類別「**無法判定（unknown）**」，不視為可公開；last commit `7b3da004`（2026-07-22）；處置：**待裁**（GPT／客戶 c7573784230）。

### 2.2 `cache/nav_history/{CODE}.json` — ⚠️ **同一個路徑有兩個寫入端**

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `cache/nav_history/*.timestamp` | **只寫不讀** | **內部** | 寫 A `repositories/fund/nav_metrics.py:192`／寫 B `services/nav_history_store.py:76` | **TTL 語意不同**：A 判 24h 過期（`nav_metrics.py:159,173`），B **無 TTL**（`nav_history_store.py:69` 明文「manual import 視為永久有效」）　`_nav_history_cache_load`（`repositories/fund/nav_metrics.py:173`）只拿它做 24h TTL 判斷，值本身不上畫面 |
| `cache/nav_history/*.dates[]` | 活的 | **UI** | `repositories/fund/nav_metrics.py:193`／`services/nav_history_store.py:77` | `str(d.date())` |
| `cache/nav_history/*.values[]` | 活的 | **UI** | `repositories/fund/nav_metrics.py:194`／`services/nav_history_store.py:78` | float |

寫 A：`repositories/fund/nav_metrics.py:191`（`_nav_history_cache_save`，目錄 `:155`）
寫 B：`services/nav_history_store.py:75`（`_save_cache_series`，目錄 `:34`）
讀 A：`repositories/fund/nav_metrics.py:162`（`_nav_history_cache_load`）；讀 B：`services/nav_history_store.py:50`
⚠️ **`_NAV_HISTORY_CACHE_TTL_SEC = 86400` 是寫死的**（`nav_metrics.py:159`），而 `shared/ttls.py` 最大只到 `TTL_1HOUR`

### 2.3 `cache/fund_history.json` — 「查過哪些基金」歷史

> 📌 **本表有「位元組讀回？」欄**（§0.2）：6 欄全部是「**是**」——
> `record_fund` 自己的 read-modify-write 每次都把整份 JSON 讀回記憶體（`:94` `data = _load()`
> → `:67` `_HIST_FILE.read_text(...)`），而且**讀回來的值真的被用到**
> （`:98` `count` 累加、`:99-101` `sources` 併集、`:103` 名稱保護）——
> **只是這些都只回流到檔案本身，沒有任何一個欄位上得了畫面。**

| 表 . 欄位 | 狀態 | 位元組讀回？ | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|---|
| `fund_history.{CODE}.code` | 只寫不讀 | **是** | **內部** | `services/fund_history.py:107` | 頂層 key 也是 code |
| `fund_history.{CODE}.name` | 只寫不讀 | **是** | **內部** | `services/fund_history.py:108` | 只在原本為空或等於 code 時才覆蓋（`:103`，**要先讀回舊值才判得出來**） |
| `fund_history.{CODE}.first_seen` | 只寫不讀 | **是** | **內部** | `services/fund_history.py:109` | ISO（秒）；已存在時**沿用讀回來的舊值**（`:95-104` 不覆寫） |
| `fund_history.{CODE}.last_seen` | 只寫不讀 | **是** | **內部** | `services/fund_history.py:110` | |
| `fund_history.{CODE}.count` | 只寫不讀 | **是** | **內部** | `services/fund_history.py:111` | 累計查詢次數；`:98` `int(entry.get("count", 0)) + 1` **靠讀回來的舊值累加** |
| `fund_history.{CODE}.sources[]` | 只寫不讀 | **是** | **內部** | `services/fund_history.py:112` | 集合，排序後存；`:99-101` **與讀回來的舊集合取併集** |

檔案常數 `services/fund_history.py:26`；寫 `:76`（`_save`）。
**唯一的寫入觸發點**：`record_fund`（`:82`）—— production 只有 2 處，**兩處都是別名匯入**：
`ui/tab2_single_fund.py:384`（`_rec_fh`，匯入於 `:383`）、`ui/tab3_portfolio.py:1566`（`_rec_fh3`，匯入於 `:1565`）。

**為什麼算「只寫不讀」**：唯一讀到檔案內容的是 `record_fund` 自己的 read-modify-write（`:94` `data = _load()`），
**沒有任何下游消費者**。本模組的顯示端 API `get_history_df`（`:158`）、`clear_history`（`:183`）、
`import_from_csv`（`:198`）、`promote_to_preset`（`:281`）、`export_preset_funds_json`（`:340`）、
`is_preset`（`:352`）**全部零 caller**。
**查法（兩種交叉）**：(a) AST refmap 7 個符號 → 只有 `record_fund` 有 CALL；
(b) `git grep -n 'export_preset_funds_json\|import_from_csv\|clear_history\|get_history_df\|is_preset\|from services.fund_history' origin/main -- '*.py'`（排除 tests）→ 9 行，
7 行是**定義或 docstring**，只有 2 行是真 import（都是 `record_fund`）。
⚠️ 模組 docstring `:10` 還寫著「Tab6 顯示時呼叫 `get_history_df()`」—— **那條線已經斷了**。
`_load_with_defaults`（`:120`）唯一 caller 是 `get_history_df`（`:161`），一併是死碼。

> 📌 **本節 6 列維持「只寫不讀」**。實測（`origin/main = 9cbf0377`；指令與真實輸出照抄，未經任何 `grep -v`）：
> 1. **先列別名 import**（字面掃 `get_history_df(` 會被 `from … import … as _x` 結構性繞過）：
>    `git grep -nE "^[[:space:]]*(from|import).*fund_history" origin/main -- '*.py'`
>    → **只有 2 行**，而且**兩行都是 `record_fund`**：
>    `ui/tab2_single_fund.py:383: from services.fund_history import record_fund as _rec_fh`
>    `ui/tab3_portfolio.py:1565: from services.fund_history import record_fund as _rec_fh3`
>    → **沒有任何檔案 import 過 `get_history_df`，所以它不可能有別名。**
> 2. **再掃符號本身（全檔案類型，不排除任何東西）**：`git grep -n "get_history_df" origin/main -- .`
>    → **29 行**：`services/fund_history.py:10`（docstring）、`:158`（`def`）、
>    其餘 **27 行全在 `tests/test_fund_history.py`**。**production `.py` 0 行。**
> 3. **正控**（證明這條指令會命中）：`git grep -n "record_fund\|_rec_fh" origin/main -- '*.py'`
>    → 命中 `ui/tab2_single_fund.py:383,384`、`ui/tab3_portfolio.py:1565,1566`（**import ＋ 真呼叫各 2 處**）。
>    **負控**：`git grep -n "<負控串>" origin/main -- .` → **0 命中（exit=1）**。
> → **`get_history_df` 是零 caller ⇒ 「只寫不讀」。**
>
> 🔧 **對新 UI 的意思**：本節與 §1.4 `_Ledgers` 是**同一類**（只寫不讀 ＋ 位元組讀回「是」）——
> **改個消費端就能用**，而且這一個更便宜：**現成的 `get_history_df()`（`:158`）已經寫好、回傳排序好的 DataFrame**，
> 缺的只是一個呼叫它的畫面。**模組 docstring `:10` 講的那條線（「Tab6 顯示時呼叫」）是斷掉、不是不存在。**

### 2.4 `cache/fund_pool/pool.json` — `_fund_pool` 的本地後端

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `pool.json[].{PoolEntry 10 欄}` | 活的 | **UI** | `repositories/pool_repository.py:135`（寫）；欄位同 §1.7 | 路徑 `:34`＋`:35`；`get_pool_store`（`:460`）在 GS 未啟用時回本地後端。**二擇一，不是同時寫** |

### 2.5 `cache/portfolio_perf/perf_history.json` — `_portfolio_perf_history` 的本地後端

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `perf_history.json[].{PerfSnapshot 15 欄}` | 活的 | **UI** | `repositories/portfolio_perf_repository.py:174`（寫）；欄位同 §1.8 | 路徑 `:45`＋`:46`；`get_perf_store`（`:333`）二擇一 |

### 2.6 `cache/fundclear/{md5}.json` — FundClear API 回應快取

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `cache/fundclear/*`（整份 API 回應，**無固定 schema**） | 查不到 | **無** | 寫 `repositories/fundclear_offshore.py:105`；讀 `:90`；目錄 `:46` | key ＝ `md5(path+body)[:16]`（`:85`）。**不是表格，是 opaque blob** |

**為什麼是「查不到」**：這層 cache 只在 `repositories/fundclear_offshore.py` 的 `list_organizes` /
`list_funds` / `list_classes`（`:277` `__all__`）被呼叫時才會動，而**那三支的唯一 caller**
是 `services/fundclear_backfill.py:83,90,101` 的 `find_fund_candidates`（`:68`）/ `list_classes_for`（`:98`），
**而那兩支本身零 caller**。
查法（兩種交叉）：(a) AST refmap 5 個符號 → 只有 `rank_candidates` 被同檔 `:95` 呼叫；
(b) `git grep -n 'download_and_store\|find_fund_candidates' origin/main -- '*.py'`（排除 tests）→ 5 行，
**全部是定義、`__all__` 或註解**，沒有一行是呼叫。
→ **FundClear 回填整條鏈（含 `download_and_store` `:237` 那條會寫 `nav_history` 的路）目前沒有入口。**
唯一還活著的是 `analyze_backfill_conflict`（`:104`），被 `services/nav_history_store.py:636,895` 用來做衝突偵測
—— **它不碰網路、也不碰這層 cache**。

### 2.7 `cache/fred_release/{SERIES_ID}.json` — FRED 下次發布日

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `fred_release/*.release_id` | **只寫不讀** | **無** | `repositories/macro/fred.py:136` | 只在寫入時存（`repositories/macro/fred.py:136`）；讀取路徑（`:82-91`）**只取 `next_release_date`**，本欄從未被讀回 |
| `fred_release/*.next_release_date` | 活的 | **UI** | `repositories/macro/fred.py:137` | ISO date；過期（< today）視同失效（`:88`） |
| `fred_release/*.cached_at` | **只寫不讀** | **內部** | `repositories/macro/fred.py:59` | 30 天 TTL（`:33,48`）　`_fred_release_cache_load`（`:47-49`）只拿它算 30 天 TTL |

目錄 `:32`；寫 `:55`；讀 `:40`；消費端 `fred_get_next_release_date`（`:66`）
→ `ui/helpers/io/data_registry.py:208`（函式內 lazy import，**別名 `_fred_next_rel`**）、
`ui/tab5_data_guard.py:1512`（lazy，**別名 `_diag_next_rel`**）
⚠️ **`CLAUDE.md` / `EXCEPTIONS.md` 的 `EX-PASSTHRU-1` 把這兩處記成 `data_registry.py:139` 與
`tab5_data_guard.py:1237` —— 兩個行號在 `origin/main` 上都已漂移**（實測 `:139` 是一個 `}`，
`:1237` 是 `where=_key_where)`）。本表用的是實測後的 `:208` / `:1512`。

### 2.8 `data_cache/*.parquet`（4 個）— cron 累積的歷史資料倉

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `fred_indicators.parquet.date` | **只寫不讀** | **內部** | `scripts/update_macro_history.py:220` | parquet footer 實測 `date/series_id/value`　parquet 的 production 讀取端只有兩支 workflow script —— `scripts/export_fund_db.py:61,70`（寫進 `fund.db`，其消費端在下游 repo，§0 射程外）與 `scripts/update_macro_history.py:87`（讀回舊檔做 append 去重）。`services/macro/validation.py::load_indicators_from_parquet` 的唯一上游是`scripts/calibrate_macro_score.py`（**手動 CLI，無 workflow**）。實測 `git grep -nE "data_cache\|parquet" origin/main -- 'ui/*'`（管線符在 md 表格內須跳脫）→ **1 行，且是註解** |
| `fred_indicators.parquet.series_id` | **只寫不讀** | **內部** | `scripts/update_macro_history.py:220` | **實測只有 9 種值**：`BAMLH0A0HYM2/CPIAUCSL/DGS10/DGS2/DGS3MO/DTWEXBGS/M2SL/UNRATE/WALCL`。程式宣告 11 種（`:65-74`）→ **`PPIACO`／`PCOPPUSDM` 兩支查不到任何一列**。⚠️ 這句只描述**這個離線倉**。**production 畫面上的 PPI 與銅價不從這裡來** —— PPI 走 FRED 即時 API （`services/macro/us_indicators.py:907`），銅價走 **Yahoo `HG=F`**（同檔 `:925`，**不是** `PCOPPUSDM`，單位也不同）。**兩支缺席擋住的是離線回測／校準，不是畫面。**完整拆解見 §6 發現 9。⚠️ 另補一筆：即使把這兩支補進 parquet，`services/macro/validation.py::load_indicators_from_parquet` 的對映也**只有 8 個 key，沒有 `PPI` / `COPPER` 分支**（本組逐行讀 `:170-231` 實測），**補了也讀不到**　parquet 的 production 讀取端只有兩支 workflow script —— `scripts/export_fund_db.py:61,70`（寫進 `fund.db`，其消費端在下游 repo，§0 射程外）與 `scripts/update_macro_history.py:87`（讀回舊檔做 append 去重）。`services/macro/validation.py::load_indicators_from_parquet` 的唯一上游是`scripts/calibrate_macro_score.py`（**手動 CLI，無 workflow**）。實測 `git grep -nE "data_cache\|parquet" origin/main -- 'ui/*'`（管線符在 md 表格內須跳脫）→ **1 行，且是註解** |
| `fred_indicators.parquet.value` | **只寫不讀** | **內部** | `scripts/update_macro_history.py:220` | parquet 的 production 讀取端只有兩支 workflow script —— `scripts/export_fund_db.py:61,70`（寫進 `fund.db`，其消費端在下游 repo，§0 射程外）與 `scripts/update_macro_history.py:87`（讀回舊檔做 append 去重）。`services/macro/validation.py::load_indicators_from_parquet` 的唯一上游是`scripts/calibrate_macro_score.py`（**手動 CLI，無 workflow**）。實測 `git grep -nE "data_cache\|parquet" origin/main -- 'ui/*'`（管線符在 md 表格內須跳脫）→ **1 行，且是註解** |
| `vix_history.parquet.date` | **只寫不讀** | **內部** | `scripts/update_macro_history.py:245` | parquet pandas metadata 實測 `date`(date)/`close`(float64)　parquet 的 production 讀取端只有兩支 workflow script —— `scripts/export_fund_db.py:61,70`（寫進 `fund.db`，其消費端在下游 repo，§0 射程外）與 `scripts/update_macro_history.py:87`（讀回舊檔做 append 去重）。`services/macro/validation.py::load_indicators_from_parquet` 的唯一上游是`scripts/calibrate_macro_score.py`（**手動 CLI，無 workflow**）。實測 `git grep -nE "data_cache\|parquet" origin/main -- 'ui/*'`（管線符在 md 表格內須跳脫）→ **1 行，且是註解** |
| `vix_history.parquet.close` | **只寫不讀** | **內部** | `scripts/update_macro_history.py:246` | `^VIX`（`:260`）　parquet 的 production 讀取端只有兩支 workflow script —— `scripts/export_fund_db.py:61,70`（寫進 `fund.db`，其消費端在下游 repo，§0 射程外）與 `scripts/update_macro_history.py:87`（讀回舊檔做 append 去重）。`services/macro/validation.py::load_indicators_from_parquet` 的唯一上游是`scripts/calibrate_macro_score.py`（**手動 CLI，無 workflow**）。實測 `git grep -nE "data_cache\|parquet" origin/main -- 'ui/*'`（管線符在 md 表格內須跳脫）→ **1 行，且是註解** |
| `spx_history.parquet.date` | **只寫不讀** | **內部** | `scripts/update_macro_history.py:245` | parquet 的 production 讀取端只有兩支 workflow script —— `scripts/export_fund_db.py:61,70`（寫進 `fund.db`，其消費端在下游 repo，§0 射程外）與 `scripts/update_macro_history.py:87`（讀回舊檔做 append 去重）。`services/macro/validation.py::load_indicators_from_parquet` 的唯一上游是`scripts/calibrate_macro_score.py`（**手動 CLI，無 workflow**）。實測 `git grep -nE "data_cache\|parquet" origin/main -- 'ui/*'`（管線符在 md 表格內須跳脫）→ **1 行，且是註解** |
| `spx_history.parquet.close` | **只寫不讀** | **內部** | `scripts/update_macro_history.py:246` | `^GSPC`（`:267`）　parquet 的 production 讀取端只有兩支 workflow script —— `scripts/export_fund_db.py:61,70`（寫進 `fund.db`，其消費端在下游 repo，§0 射程外）與 `scripts/update_macro_history.py:87`（讀回舊檔做 append 去重）。`services/macro/validation.py::load_indicators_from_parquet` 的唯一上游是`scripts/calibrate_macro_score.py`（**手動 CLI，無 workflow**）。實測 `git grep -nE "data_cache\|parquet" origin/main -- 'ui/*'`（管線符在 md 表格內須跳脫）→ **1 行，且是註解** |
| `twii_history.parquet.date` | **只寫不讀** | **內部** | `scripts/update_macro_history.py:245` | parquet 的 production 讀取端只有兩支 workflow script —— `scripts/export_fund_db.py:61,70`（寫進 `fund.db`，其消費端在下游 repo，§0 射程外）與 `scripts/update_macro_history.py:87`（讀回舊檔做 append 去重）。`services/macro/validation.py::load_indicators_from_parquet` 的唯一上游是`scripts/calibrate_macro_score.py`（**手動 CLI，無 workflow**）。實測 `git grep -nE "data_cache\|parquet" origin/main -- 'ui/*'`（管線符在 md 表格內須跳脫）→ **1 行，且是註解** |
| `twii_history.parquet.close` | **只寫不讀** | **內部** | `scripts/update_macro_history.py:246` | `^TWII`（`:274`）　parquet 的 production 讀取端只有兩支 workflow script —— `scripts/export_fund_db.py:61,70`（寫進 `fund.db`，其消費端在下游 repo，§0 射程外）與 `scripts/update_macro_history.py:87`（讀回舊檔做 append 去重）。`services/macro/validation.py::load_indicators_from_parquet` 的唯一上游是`scripts/calibrate_macro_score.py`（**手動 CLI，無 workflow**）。實測 `git grep -nE "data_cache\|parquet" origin/main -- 'ui/*'`（管線符在 md 表格內須跳脫）→ **1 行，且是註解** |

寫：`scripts/update_macro_history.py:93`（workflow `update_macro_history.yml`：schedule 已註解，只剩 workflow_dispatch 手動觸發）
讀：`services/macro/validation.py:33`（`DEFAULT_PARQUET_CACHE_DIR`）→ `load_indicators_from_parquet`（`:239`）；
`scripts/export_fund_db.py:61,70`；`scripts/calibrate_macro_score.py:97`
**已 commit 進 repo**（4 檔皆在 `git ls-tree origin/main`）

**權利清點（只盤點、不刪、不改檔；處置一律「待裁」）**——類別取自 `config/source_license.json`（G #1435 c7573777551 判斷，本 PR 不新增登記）；last commit 以 `git log -1 -- <path>` 實測；本節不讀 parquet 內容、不貼內容樣本：

| 檔案 | 對應登記 unit | 權利類別 | last commit | 處置 |
|---|---|---|---|---|
| `data_cache/vix_history.parquet` | `global_index:VIX`（Yahoo） | tos_restricted | `8aafdb13`（2026-12-06） | **待裁**（GPT／客戶 c7573784230） |
| `data_cache/spx_history.parquet` | `global_index:SPX`（Yahoo） | tos_restricted | `8aafdb13`（2026-12-06） | **待裁** |
| `data_cache/twii_history.parquet` | `global_index:TWII`（Yahoo） | tos_restricted | `8aafdb13`（2026-12-06） | **待裁** |
| `data_cache/fred_indicators.parquet` | `fred_macro:<series_id>`，9 種序列 | 8 種 tos_restricted；`BAMLH0A0HYM2` third_party_licensed | `8aafdb13`（2026-12-06） | **待裁**（單檔混合類別；是否整檔或分序列處置由裁決者定） |

上表 4 檔類別皆**不在** `public_allowed_classes`（open_attrib／own_content）內 → 依 fail-closed 不得視為可公開；**清點不刪**，既有檔案原樣保留。

### 2.9 `data_cache/metadata.json` — parquet 的 last_updated / row_count

> 📌 **本表有「位元組讀回？」欄**（§0.2）：5 欄全部是「**否**」—— 與 §1.5 `_持倉總覽` 同一類，
> **連讀取路徑都不存在**，要做「資料倉最後更新時間」畫面得**從零寫一條讀取路徑**。

| 表 . 欄位 | 狀態 | 位元組讀回？ | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|---|
| `metadata.updated_at` | 只寫不讀 | 否 | **無** | `scripts/update_macro_history.py:367` | repo 實測值 `2026-09-13T02:52:31` |
| `metadata.datasets.{name}.name` | 只寫不讀 | 否 | **無** | `scripts/update_macro_history.py:367` | 4 個 dataset（`:76`） |
| `metadata.datasets.{name}.last_updated` | 只寫不讀 | 否 | **無** | 同上 | |
| `metadata.datasets.{name}.row_count` | 只寫不讀 | 否 | **無** | 同上 | |
| `metadata.datasets.{name}.last_error` | 只寫不讀 | 否 | **無** | 同上 | |

讀：**查不到。** 查法：`git grep -n 'metadata.json\|META_PATH' origin/main -- '*.py'` → 只有 `update_macro_history.py:58,367,369` 與
`repositories/fundclear_offshore.py` 無關命中；對照組同一條指令對 `spx_history` 有 3 個外部讀取端。**已 commit 進 repo**（供人看）

> 📌 **「位元組讀回？＝ 否」的實測**：
> `git grep -nE "metadata\.json|META_PATH|META_FILE" origin/main -- '*.py'`（排除 `tests/`）
> → **5 行，全在生產者自己檔內**：`scripts/update_macro_history.py:14`（docstring）／`:58`（`META_PATH` 定義）／
> `:362`（註解）／`:367`（**唯一寫入**）／`:369`（`print`）。**沒有任何一行是讀。**
> **正控**（同型指令）：`git grep -n "spx_history" origin/main -- '*.py'` → 命中
> `scripts/calibrate_macro_score.py:97`、`scripts/export_fund_db.py:60`、`scripts/update_macro_history.py:263,281` 等
> —— **同一條指令找得到真讀取端**。**負控** `<負控串>` → **0 命中（exit=1）**。

**權利清點（只盤點、不刪）**：`data_cache/metadata.json` 為 pipeline 自身的 last_updated／row_count 紀錄，**registry 無對應 unit → 類別「未登記（unknown）」**，不得自行判為 own_content；last commit `8aafdb13`（2026-12-06）；處置：**待裁**（GPT／客戶 c7573784230）。

**同類資產（只列位置、不判定、不動；類別判斷出處＝G #1435 c7573777551；皆待裁）**：
- `.gitignore:29-34`：`cache/*` 白名單，`cache/nav/TLZF9.json` 為唯一入庫例外（對應 §2.1）。
- `snap.json`（repo 根目錄，**已入庫**，22,235 bytes，last commit `88c9d026`／2026-08-11）：`scripts/compare_inception_years.py` 的 `--live --dump` 產物，其 live 路徑走 production `auto_fetch_moneydj`（MoneyDJ 來源，registry `moneydj:*`＝tos_restricted）；本檔無自身 unit，類別「疑似受限（來源鏈為 MoneyDJ，未逐筆驗證）」；不讀內容、不動，**待裁**。
- 遠端 `data` 分支與 `probe/*` 分支：內容屬資料／探測產物，**本 PR 未讀取、未動**；是否含受限來源資料與其處置＝**待裁**。

> ⚠️ **c7573784230 是「請示」、不是裁決**：本文所有「待裁」均指該請示尚未獲回覆；GPT／客戶裁示後**必須回頭更新本節**（類別、處置欄）；在此之前不得把「待裁」當作可保留或可刪除的依據。

### 2.10 `data_cache/ai_cache.json` — AI 白話總結落地

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `ai_cache.{key}.text` | 活的 | **UI** | `repositories/ai_cache.py:59` | AI markdown 字串；**明禁從中萃取數字**（`:9`） |
| `ai_cache.{key}.updated_at` | **只寫不讀** | **內部** | `repositories/ai_cache.py:59` | `%Y-%m-%d %H:%M`（UTC+8）　`load()`（`repositories/ai_cache.py:47-53`）只回 `text`；本欄僅供 `save()` 的 LRU 汰舊排序（`:63-65`） |

key ＝ `f"{tab_key}:{sha1(snapshot)[:16]}"`（`:31,32`）；路徑 `:24`；上限 50 筆汰最舊（`:25,60`）
寫 `:56`；讀 `:47`。`.gitignore` 明列不入 repo

### 2.11 `data_cache/batch/batch_{run_id}.json` — 批次分析續存

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `batch_*.run_id` | 活的 | **UI** | `repositories/batch_checkpoint.py:61` | `sha1(sorted(codes))[:12]`（`:49,50`） |
| `batch_*.codes[]` | 活的 | **UI** | `repositories/batch_checkpoint.py:62` | |
| `batch_*.rows{}` | 活的 | **UI** | `repositories/batch_checkpoint.py:63` | `{code: row}`；row 的欄位見 §3.3 |
| `batch_*.updated_at` | 活的 | **UI** | `repositories/batch_checkpoint.py:64` | |
| `batch_*.n_done` | 活的 | **UI** | `repositories/batch_checkpoint.py:65` | |

目錄 `:29`；寫 `:57`；讀 `:81`；列表 `:105`（另產 `n_codes`／`mtime` 兩個**衍生欄，非落地欄**）；刪 `:97`
消費端：`ui/tab_batch_analysis.py`（EX-CRUD-1）、`scripts/audit_6d_coverage.py:143`

### 2.12 `data_cache/macro_thresholds_global.json` — VIX 校準門檻

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `macro_thresholds_global.VIX_CRISIS_THRESHOLD` | 只讀不寫 | **UI** | 讀 `services/macro/validation.py:95` | 越界守門 `[25,35]`（`:97`） |
| `macro_thresholds_global.VIX_WARNING_THRESHOLD` | 只讀不寫 | **UI** | 讀 `services/macro/validation.py:96` | 越界守門 `[18,26]`（`:97`） |
| `macro_thresholds_global.status` | **只寫不讀** | **無** | `scripts/calibrate_macro_score.py:582`（比對用） | **值在哪**：⚠️ **這是 13 列裡唯一「值不在 repo 檔案裡」的一列** —— `data_cache/macro_thresholds_global.json` **不在 repo**（實測 `git ls-tree -r --name-only 9cbf0377 -- data_cache/` 只有 4 個 parquet ＋ `metadata.json`），**要有人跑過那支手動 CLI 之後本機才會有值**（寫入端 `scripts/calibrate_macro_score.py:589`；`git grep -n "calibrate" 9cbf0377 -- '.github/workflows/*'` → **0 命中（exit=1）**，正控 `export_fund_db` → 命中 `export_db.yml:39`）。**為什麼沒有畫面消費者**：唯一讀它的是**同一支 CLI 自己**（`:582`，拿舊值比對決定要不要重寫），而 production 讀取端 `services/macro/validation.py:95,96` **只取兩個 VIX 門檻**，不取本欄。 |

**檔案不在 repo**（`git ls-tree origin/main -- data_cache/` 只有 4 parquet ＋ metadata.json）。
讀取在 **module import 時就執行**（`services/macro/validation.py:104`）→ 實務上永遠 fallback 到
`DEFAULT_VIX_CRISIS`／`DEFAULT_VIX_WARNING`。
唯一寫入端 `scripts/calibrate_macro_score.py:589`（`--emit-json` 預設值 `:685`）是**手動 CLI，沒有任何 workflow 掛它**
（8 個 workflow 逐一看過，無 calibrate）

### 2.13 `/tmp/fund_cache/{CODE}_{nav|div|meta}.csv` — **查不到**（死碼）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `{CODE}_nav.csv`（單欄 `nav`，index=date） | 查不到 | **無** | 寫 `infra/cache.py:888`；讀 `:870` | |
| `{CODE}_div.csv`（配息 list JSON，**副檔名是 .csv 但內容是 JSON**） | 查不到 | **無** | 寫 `infra/cache.py:919`；讀 `:903` | |
| `{CODE}_meta.csv`（13 個 key：`fund_name/currency/risk_level/dividend_freq/fund_scale/category/fund_region/nav_latest/nav_date/year_high_nav/year_low_nav/moneydj_div_yield/mgmt_fee`） | 查不到 | **無** | `infra/cache.py:947-950` | |

路徑 `infra/cache.py:845`（Colab → `/content/fund_cache`，否則 `/tmp/fund_cache`）＋ `:851`
**查法（兩種方法交叉）**：
(a) AST refmap（`_cache_save_nav` 等 7 個符號，含別名追蹤）→ `infra/cache.py` 內部以外**零 CALL**；
(b) `git grep -n '_cache_save_nav\|_cache_load_nav\|_cache_save_meta\|_cache_load_meta\|_cache_save_div\|_cache_load_div' origin/main -- .`
（**全檔案類型，不只 .py**）→ 19 行命中，全部是 **定義**（`infra/cache.py`）或 **`noqa: F401` re-export 匯入**
（`fund_fetcher.py:340-345`、`repositories/fund/{sources,nav_metrics,fx_and_main,fund_orchestration}.py`）。
對照組（同型指令）`save_holdings_overview` 在 `ui/` 有 2 處真呼叫。→ **這三種檔案從來沒被寫過、也沒被讀過。**

### 2.14 `config/preset_funds.json` — 預設基金清單

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `preset_funds._comment` | **只寫不讀** | **無** | 檔內 `config/preset_funds.json:2`；寫入端 `services/fund_history.py:320` | 寫入端零 caller（見下）；讀取端 `_load_default_funds` 也只取 `funds`（`:43`），**兩邊都不碰它**　**寫入端是哪一種**：**④ 人工編輯 ＋ `git commit` 進 repo 的資料檔** —— 實測 `git show origin/main:config/preset_funds.json` 解析後頂層鍵恰為 `_comment`／`funds`，**`_comment` 有值**，而且那個值本身就是一句「直接編輯此檔即可新增/移除……改完 git commit + push 即生效」，**自己說明了寫入方式**；程式寫入端 `promote_to_preset`（`:320` 的 `write_text`）**零 caller**，所以 ① 不成立、④ 成立。**為什麼查不到消費端**：唯一讀取端 `_load_default_funds`（`:37-50`）只取 `funds`，**從不觸碰 `_comment`**；`scripts/export_fund_db.py:80` 同樣只吃 `funds[]`。 |
| `preset_funds.funds[].code` | **只寫不讀** | **內部** | 讀 `services/fund_history.py:46`、`scripts/export_fund_db.py:80` | 強制大寫；空則跳過　**值在哪**：`config/preset_funds.json` —— **已 commit 進 repo**（實測頂層鍵為 `_comment`／`funds`）；**只能人手編輯 ＋ git commit** —— 實測 `git grep -n "promote_to_preset" origin/main -- '*.py'` → **只有 `services/fund_history.py:281` 的 `def` ＋ 2 行測試清單字串，production 零 caller**；它 docstring 指的 `export_preset_funds_json`（`:340`）同樣零 caller。**為什麼沒有畫面消費者**：兩條讀取鏈都不上畫面 —— (a) `_load_default_funds`（`:37-50`）→ `_DEFAULT_FUNDS`（`:59`）→ `_load_with_defaults`（`:120`）→ `get_history_df`（`:158`），而 `get_history_df` 實測 **production 零 caller**（`git grep -n "get_history_df" origin/main -- '*.py'` 的非 `tests/` 命中只有 `:158` 的 `def` 與 `:10` 的 docstring）；(b) `scripts/export_fund_db.py:80` 把它寫進 `fund.db::fund_universe`，而 `fund.db` 的消費端在**下游 repo**（同 §2.18 的判法）。 |
| `preset_funds.funds[].name` | **只寫不讀** | **內部** | 讀 `services/fund_history.py:49`、`scripts/export_fund_db.py:80` | 可空　**值在哪**：`config/preset_funds.json` —— **已 commit 進 repo**（實測頂層鍵為 `_comment`／`funds`）；**只能人手編輯 ＋ git commit** —— 實測 `git grep -n "promote_to_preset" origin/main -- '*.py'` → **只有 `services/fund_history.py:281` 的 `def` ＋ 2 行測試清單字串，production 零 caller**；它 docstring 指的 `export_preset_funds_json`（`:340`）同樣零 caller。**為什麼沒有畫面消費者**：兩條讀取鏈都不上畫面 —— (a) `_load_default_funds`（`:37-50`）→ `_DEFAULT_FUNDS`（`:59`）→ `_load_with_defaults`（`:120`）→ `get_history_df`（`:158`），而 `get_history_df` 實測 **production 零 caller**（`git grep -n "get_history_df" origin/main -- '*.py'` 的非 `tests/` 命中只有 `:158` 的 `def` 與 `:10` 的 docstring）；(b) `scripts/export_fund_db.py:80` 把它寫進 `fund.db::fund_universe`，而 `fund.db` 的消費端在**下游 repo**（同 §2.18 的判法）。 |

檔案常數：`services/fund_history.py:31`。**repo 內實測 8 檔基金**（`config/preset_funds.json:4-11`）。
**讀取端（兩個，都是 production）**：
(a) `_load_default_funds`（`:37`），在 **module import 時**就跑（`:59` `_DEFAULT_FUNDS = _load_default_funds()`）；
(b) `scripts/export_fund_db.py:79`（workflow `export_db.yml` 每日 cron）→ 產出 `fund.db::fund_universe`（§2.18）。
**寫入端：`promote_to_preset`（`services/fund_history.py:281`，`write_text` 在 `:326`）—— 零 caller。**
查法（兩種交叉）：(a) AST refmap → 無 CALL；
(b) `git grep -n 'promote_to_preset' origin/main -- '*.py'`（排除 tests）→ **只有 `:281` 的 `def` 一行**。
→ **這個檔目前只能靠人手動編輯 + git commit**，而這正是它自己的 docstring 寫的
（`services/fund_history.py:285`：「`export_preset_funds_json()` 下載新 JSON、git commit 回 repo 才真正持久化」），
但**那支下載函式同樣零 caller**（`:340`）—— UI 上按不到。

### 2.15 `config/macro_weights_active.json`（repo 根）— **只寫不讀**

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `config/macro_weights_active.json`（**11** 個 key：`version/calibrated_at/calibration_method/horizon_months/drawdown_threshold/indicators/verdict_cutoffs/phase_thresholds/oos_metrics/ai_explanation/notes`） | **只寫不讀** | **無** | 檔案本身 `config/macro_weights_active.json:1-13` | **沒有任何程式讀它或寫它**（這一句講的是**程式端**）　**寫入端是哪一種**：**④ 人工編輯 ＋ `git commit` 進 repo 的資料檔** —— 實測 `git ls-tree -r --name-only origin/main` 命中本檔；`git show origin/main:config/macro_weights_active.json` 解析後**頂層 11 個 key 全部有值**，不是空殼。**為什麼查不到消費端**：`services/macro/weights_store.py:21` 的 `_CONFIG_DIR` 由 `Path(__file__).resolve().parent.parent` 推出，`__file__` 在 `services/macro/` ⇒ 解出的是 **`services/config/`**（＝ §2.16 那一份）；實測 `git grep -n "macro_weights_active" origin/main -- .` 共 **5 行**（`ARCHITECTURE.md:104`、`weights_store.py:4,22,240`、`tests/test_macro_weights_store.py:26`），**沒有一行指向 repo 根這一份**。⚠️ 標題的 key 數為 11：`git show origin/main:config/macro_weights_active.json` 以 `json.load` 取 `list(d.keys())` 長度 ＝ 11（`version`／`calibrated_at`／`calibration_method`／`horizon_months`／`drawdown_threshold`／`indicators`／`verdict_cutoffs`／`phase_thresholds`／`oos_metrics`／`ai_explanation`／`notes`；該檔實體 13 行 ＝ 11 個 key ＋ 頭尾兩個大括號）；標題自己列出的名稱 11 個；§5.1 群組列清單寫 11。刻意用 JSON 解析取鍵，不用字串 grep —— 值裡面就含中文與斜線，grep 數不準。 |

**查法**：`services/macro/weights_store.py:21` `_CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"`
→ `__file__` 在 `services/macro/`，`parent.parent` ＝ **`services/`** → 實際讀的是 **`services/config/macro_weights_active.json`**（見 §2.16）。
`git grep -n 'macro_weights_active' origin/main -- .`（全檔案類型）共 5 行：`ARCHITECTURE.md:104`（文件）、
`weights_store.py:4,22,240`、`tests/test_macro_weights_store.py:26`（monkeypatch）。**沒有一行指向 repo 根的那一份。**

### 2.16 `services/config/macro_weights_active.json` — **只讀不寫**

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `.version` | **只寫不讀** | **內部** | `services/macro/weights_store.py:25`（`_REQUIRED_KEYS`） | 必填，缺則 `_validate` raise（`:232`）　**值在哪**：`services/config/macro_weights_active.json` —— **已 commit 進 repo**（實測該檔頂層鍵恰為 `version`／`indicators` 兩個）；模組**沒有 `save_active`**（實測 0 命中），所以它**只能人手編輯 ＋ git commit**。**為什麼沒有畫面消費者**：`_validate`（`:232`）只拿它做 `_REQUIRED_KEYS` 的**鍵存在檢查**（`missing = _REQUIRED_KEYS - set(payload.keys())`）—— **讀的是「這個 key 在不在」，值本身從未被取用**。 |
| `.indicators{}` | 只讀不寫 | **UI** | `services/macro/weights_store.py:25` | 必填 dict；repo 內實測只有一項 `VIX_DELTA_5D.weight = 0.8` |
| `.calibrated_at` / `.calibration_method` / `.horizon_months` / `.drawdown_threshold` / `.verdict_cutoffs` / `.phase_thresholds` / `.oos_metrics` / `.ai_explanation` / `.notes` | 只讀不寫 | **UI** | `services/macro/weights_store.py:41-53`（`_empty_active` 的同名 key） | 選填；repo 內那份**只有 version + indicators 兩個 key** |

讀：`services/macro/weights_store.py:254`（**只在 `_gs_enabled()` 為假時才走這條**，`:248`）
寫：**查不到**（模組無 `save_active`；`grep -n '^def ' services/macro/weights_store.py` 全列已看過）

### 2.17 `snap.json`（repo 根）— 離線重跑快照

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `snap.dumped_at` | **只寫不讀** | **無** | `snap.json:2` | 22,235 bytes，已 commit　**寫入端是哪一種**：**② 手動 CLI script**（`scripts/compare_inception_years.py` 的 `--live --dump snap.json`）**＋ ④ 產出後被 `git commit` 進 repo** —— 實測 `git ls-tree -r --long origin/main -- snap.json` → `100644 blob 63aed3e … 22235 snap.json`，解析後 `dumped_at` **有值**（一個 ISO8601 時間字串）。**為什麼查不到消費端**：實測 `git grep -n 'snap\.json' origin/main -- .` → **6 行，全部在那兩支 script 的 docstring／argparse**；`git grep -n 'compare_inception_years\|diagnose_ret_3y_fallback' origin/main -- .github/` → **0 命中（exit=1）**，**沒有任何 workflow 掛它們**（正控：同一個目錄下 `export_db.yml` 等 7 個 workflow 確實掛得到 `scripts/`）。 |
| `snap.funds.{CODE}.inception_date` | **只寫不讀** | **無** | `snap.json:5` | **寫入端 ② 手動 CLI ＋ ④ 已 commit**；實測 `snap.json` 內有 **8 檔基金**，每檔 `funds.{CODE}` 的子鍵為 `inception_date`／`metrics`／`perf`／`perf_source`／`fund_name`／`category`／`nav_points`，**本欄有值**。**消費端**：同第一列的兩條指令 —— 無 workflow、無 UI 路徑。 |
| `snap.funds.{CODE}.metrics.{inception_date,ret_3y_ann,ret_3y_cum,ret_3y,sharpe,std_1y,max_drawdown,ret_5y_ann,ret_5y_cum,ret_5y,nav}` | **只寫不讀** | **無** | `snap.json:6-18` | 11 個 metric key　**寫入端 ② 手動 CLI ＋ ④ 已 commit**；實測把 `snap.json` 解析後印出 `metrics` 的鍵，**11 個與本列標題逐字相符**。⚠️ **本列刻意用 JSON 解析取鍵、不用字串 grep** —— `.sharpe` 在本 repo 會命中「單一基金 `metrics.sharpe`」這個同名不同物（§5.4 自查登記的子字串陷阱）。**消費端**：同第一列 —— 無 workflow、無 UI 路徑。 |
| `snap.funds.{CODE}.perf` / `.perf_source` / `.fund_name` / `.category` | **只寫不讀** | **無** | `snap.json:19-22` | **寫入端 ② 手動 CLI ＋ ④ 已 commit**；實測四個鍵**全部在** `funds.{CODE}` 的子鍵清單裡。**消費端**：同第一列 —— 無 workflow、無 UI 路徑。 |

寫／讀：**只有兩支手動 CLI 診斷 script**——`scripts/compare_inception_years.py:48,49`（`--live --dump` / `--snapshot`）、
`scripts/diagnose_ret_3y_fallback.py:61`。**沒有任何 workflow、沒有任何 UI 路徑碰它。**
查法：`git grep -n 'snap\.json' origin/main -- .` → 6 行，全在那兩支 script 的 docstring／argparse。

### 2.18 `fund.db`（SQLite，在 `origin/data` 分支上）— **本 repo 唯一真正的關聯式資料庫**

分支 `origin/data`，單一檔案 `fund.db`（**實測 806,912 bytes**，`git ls-tree -r --long origin/data`）
產生：`scripts/export_fund_db.py`；發佈：`.github/workflows/export_db.yml`（cron `0 21 * * *`，force-push 到 `data` 分支）

> 📌 **本表有「位元組讀回？」欄**（§0.2），**而且這一張的欄義要特別看清楚**：
> 「否」指的是「**本 repo 內**沒有任何路徑把它讀回記憶體」——
> **不是**「這個檔沒人讀」。它真正的讀取端在**下游 repo `2026_strategy_0719`**，
> 那超出 §0 對 `production` 的界定（本 repo 之內），本盤點**射程外、查不到**。
> ⚠️ 所以這一張**不適用**「改個消費端就能用」那句話 —— 它的消費端本來就在別人家，**而且已經在用了**。

| 表 . 欄位 | 狀態 | 位元組讀回？ | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|---|
| `fund.db::global_index.date` (DATE) | 只寫不讀 | 否（本 repo 內） | **無** | `scripts/export_fund_db.py:63` | **實測 11,406 列**，`2011-06-07`~`2026-09-11` |
| `fund.db::global_index.symbol` (TEXT) | 只寫不讀 | 否（本 repo 內） | **無** | `scripts/export_fund_db.py:62,63` | **實測 3 種**：`SPX`／`VIX`／`TWII`（`:60`） |
| `fund.db::global_index.close` (REAL) | 只寫不讀 | 否（本 repo 內） | **無** | `scripts/export_fund_db.py:61,63` | |
| `fund.db::fred_macro.date` (DATE) | 只寫不讀 | 否（本 repo 內） | **無** | `scripts/export_fund_db.py:70` | **實測 13,654 列**，`2011-06-01`~`2026-09-10` |
| `fund.db::fred_macro.series_id` (TEXT) | 只寫不讀 | 否（本 repo 內） | **無** | `scripts/export_fund_db.py:70` | **實測 9 種**（同 §2.8） |
| `fund.db::fred_macro.value` (REAL) | 只寫不讀 | 否（本 repo 內） | **無** | `scripts/export_fund_db.py:70` | |
| `fund.db::fund_universe.code` (TEXT) | 只寫不讀 | 否（本 repo 內） | **無** | `scripts/export_fund_db.py:80` | **實測 8 列**（＝ `config/preset_funds.json`） |
| `fund.db::fund_universe.name` (TEXT) | 只寫不讀 | 否（本 repo 內） | **無** | `scripts/export_fund_db.py:80` | |
| `fund.db::us_market.{date,us_stock_id,close}` | 已停用 | 否 | **無** | `scripts/export_fund_db.py:96-98` | workflow 用 `--no-live`（`export_db.yml` 的 `run:` 行）→ **不產生**；`sqlite_master` 實測**無此表**。**這兩列的「否」比上面 8 列更絕對：表根本沒被建出來，沒有位元組可讀** |
| `fund.db::fx.{date,usdtwd}` | 已停用 | 否 | **無** | `scripts/export_fund_db.py:134` | 同上，實測無此表 |

⚠️ 消費者是**下游另一個 repo**（`export_fund_db.py:4` 明文「供下游 2026_strategy_0719 多智能體系統讀取」），
本 repo 的 UI **不讀它**。輸出路徑由 env `FUND_DB` 決定（`:184`）。

> ⛔⛔ **「只寫不讀」＝「本 repo 內沒有讀取端」，不是「沒人用」。它真正的消費者是下游 repo `2026_strategy_0719`，
> 那個消費者是真的、而且是這支 script 的存在理由。不得拿這三個字去刪東西。**
>
> **為什麼是「只寫不讀」**：§0 把「production」界定在**本 repo 之內**（「從 `app.py` 可達的 UI 路徑，
> 或 `.github/workflows/` 有排程的 script」），而 §0 的「活的」要求**兩端都是 production**。
> 寫入端 ✅（`.github/workflows/export_db.yml`，cron `0 21 * * *`）；讀取端 ❌（在別的 repo）。
> 本節第 2 段與 §6 發現 8 也寫著「本 repo 的 UI 不讀它」。
>
> **實測**：`git grep -nE "fund\.db|FUND_DB|sqlite3|sqlite" origin/main -- '*.py'`（排除 `tests/`）
> → 命中 **13 行**，全部在 `scripts/export_fund_db.py`（生產者，`:2,19,31,58,69,75,102,137,164,179,180,184,188`）
> 與 `infra/asset_publish.py:15`（**一行 docstring 註解**，講 force-push 慣例，不是讀取）。**沒有一行是讀。**
> **正控**（同型指令）：`git grep -ln "parquet" origin/main -- '*.py'` → **8 檔**，含
> `services/macro/validation.py`／`services/us_liquidity_engine.py`／`scripts/calibrate_macro_score.py` 等**真讀取端**。
> **負控** `<負控串>` → **0 命中（exit=1）**。
> ⛔ **Gate**：若客戶決定「production」要涵蓋下游 repo，那是 **§0 定義的修改**，本列會翻回「活的」，待裁。
> 「讀取」的定義（§0.1，資料到得了消費者）與「production」的邊界是兩個各自獨立的問題；客戶只裁了前者。

#### 2.18.1 資料契約補註（授權閘後的 `fund.db`／`<db>.metadata.json`；實測 main `43be777f`，`scripts/export_fund_db.py`）

> 本小節**原位補**上表（上表為「閘前」快照：列數、`export_db.yml` cron、`global_index`／`fred_macro`／`fund_universe` 「實測 N 列」皆為閘前舊值，現況以本小節為準）。只寫已實測行為；下游 repo 讀取端與身分＝**NV**，本節不宣稱其相容。

1. **`export_meta` 鍵集**（public／local **兩 scope 皆寫**，`_write_meta` `:342–359`；表 `export_meta(key,value)` 與側檔 `<db 檔名>.metadata.json`〔`_meta_path` `:298`〕鍵集相同）：`scope`、`tables`、`all_core_tables_empty`、`empty_by_license`、`excluded_by_license`、`attribution`、`registry`、`review_by_expiring_soon`（共 8 鍵；測試 pin：`tests/test_export_fund_db_license_gate.py::test_export_meta_keyset_is_pinned_*`，多／少鍵皆紅）。
2. **`tables`**：`{表名: 列數}`；`-2`＝該 live 單位被授權閘略過（`us_market`／`fx`，`--no-live` 時亦列入並於 `excluded_by_license` 註明「--no-live 未執行，仍明示授權缺」，`_export_all` `:375–398`）。
3. **`empty_by_license` 語意**：僅列「列數＝0 **且** `excluded_by_license` 內有該表前綴單位」的表（`:349–350`）＝「因授權被排除而空」，**不是**「資料為 0」；列數為 0 但無排除紀錄的表**不**列入（原因不明＝不得推定為授權）。`-2` 的表不在此列（以 `tables=-2` 判讀）。
4. **全核心表為空**（`global_index`／`fred_macro`／`fund_universe` 三表皆 0 列，`_all_core_empty` `:337`）：`all_core_tables_empty=true`、stdout 印明示 summary、`main()` **exit 3**（`EXIT_ALL_EMPTY` `:87`、`return` `:427`），不靜默 exit 0；（export_db.yml 靜態推論：Actions 手動 dispatch 的 Export 步驟會因非零 exit 轉紅、Publish 步驟不執行；**未實跑 workflow＝NV**）。
   以下為 `main()` exit 3／stdout 的本機實測（真登記簿，local 與 public 相同）：三表皆 0 列、`empty_by_license=["fred_macro","fund_universe","global_index"]`、`tables.us_market=-2`、`tables.fx=-2`、`attribution=[]`。
5. **零列表仍在、欄名＋型別固定**：`_TABLE_DTYPES` `:76`（`global_index(date DATE,symbol TEXT,close REAL)`、`fred_macro(date DATE,series_id TEXT,value REAL)`、`fund_universe(code TEXT,name TEXT)`），下游 `SELECT` 不因缺表而炸；零列＝「被排除」不是「缺 0」。
6. **local 亦 fail-closed**（S1／S2；#1531）：local 與 public 同為 fail-closed；受限／NV／未登記單位不落地、其 parquet 內容不進記憶體（`write_global_index` `:165`／`write_fred_macro` `:187`；`rows_excluded` 取 parquet footer／`series_id` 計數）。
7. **舊檔／無 metadata 不推定完整**：缺 `export_meta` 表或 `<db>.metadata.json` 的 `fund.db`（含閘前舊 `data` 分支檔與任何舊版 local 輸出）**無法判斷**「零列／缺列」是授權排除、未抓到或真無資料——消費端**不得**推定其合法或完整；缺≠0。
8. **未驗（NV）**：下游 `2026_strategy_0719` 讀取端是否依賴 `fund_universe`／舊鍵集；`data` 分支現存 fund.db 內容；本節不改任何程式行為。

### 2.19 使用者下載／上傳的 JSON 備份（`portfolio_backup`）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `backup.schema_version` | **只寫不讀** | **無** | `ui/helpers/io/json_backup.py:45`（值 `"1.0"`，`:14`） | `restore_from_json_bytes`（`ui/helpers/io/json_backup.py:61-106`）**沒有讀本欄**（`:66` 只檢查 `portfolio_funds` 在不在）；全 repo grep `schema_version` 的其餘命中都是 `detect_sheet_schema_version`（**子字串陷阱，不是本欄**） |
| `backup.exported_at` | **只寫不讀** | **無** | `ui/helpers/io/json_backup.py:46` | TW ISO（秒）　同上，restore 不讀本欄 |
| `backup.portfolio_funds[].{code,name,invest_twd,policy_id,policy_name,policy_tier,currency,is_core,invest_date,fx_at_buy,avg_nav_with_div,div_cash_pct}` | 活的 | **UI** | `ui/helpers/io/json_backup.py:28-39` | **12 欄**；刻意剝掉 `series`／`moneydj_raw`（`:22`） |
| `backup.t7_ledgers{}` | 活的 | **UI** | `ui/helpers/io/json_backup.py:48` | `{pk_str: Ledger.to_dict()}` |
| `backup.t7_scenarios[]` | 活的 | **UI** | `ui/helpers/io/json_backup.py:49` | 見 §3.4 |
| `backup.active_policy_id` | 活的 | **UI** | `ui/helpers/io/json_backup.py:50` | |
| `backup.policy_sheet_id` | 活的 | **UI** | `ui/helpers/io/json_backup.py:51` | ⚠️ 備份檔內含 Sheet ID |

寫 `build_export_payload`（`:17`）；讀回 `restore_from_json_bytes`（`:55`）
範本：`templates/portfolio_backup_sample.json`
⚠️ **不是自動落地**——靠使用者按下載／上傳。`ui/helpers/portfolio/policy_admin_section.py:490` 呼叫

### 2.20 範本 CSV／JSON（`templates/`，供使用者複製，程式不讀）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `templates/nav_history_sample.csv.{date,nav}` | **只寫不讀** | **無** | `templates/nav_history_sample.csv:1` | 西元日期　**寫入端是哪一種**：**④ 人工編輯 ＋ `git commit` 進 repo 的資料檔** —— 實測 `git ls-tree -r --long 9cbf0377 -- templates/` → **6 檔全在 repo**（本列這個 189 bytes）；`git show 9cbf0377:templates/nav_history_sample.csv \| awk 'NR==1'` 印出的表頭實測為 `date,nav`，**與本列標題相符**。**為什麼查不到消費端**：實測 `git grep -nE 'nav_history_sample\|preset_funds_sample\|portfolio_backup_sample\|fund_history_sample' 9cbf0377 -- '*.py'` → **只有 `tests/test_preset_funds_drift.py:13,30` 兩行，production `.py` 0 行**（正控：同型指令對 `preset_funds` 在 `.py` 命中 **20 行**）。 |
| `templates/nav_history_sample_roc.csv.{日期,單位淨值}` | **只寫不讀** | **無** | `templates/nav_history_sample_roc.csv:1` | 民國年；解析器 `services/nav_history_store.py:82`　**寫入端 ④ 人工編輯 ＋ git commit**；實測該檔 193 bytes、在 repo，`awk 'NR==1'` 表頭為 `日期,單位淨值`（含 BOM），**與本列標題相符**。**消費端**：同第一列的指令與正控 —— production `.py` 0 行。⚠️ **「解析器在 `nav_history_store.py:82`」不是本檔的消費端** —— 那支解析的是**使用者上傳的檔**，不是 repo 裡這個範本。 |
| `templates/fund_history_sample.csv.{代號,名稱,來源,查詢次數,首次查詢,最近查詢}` | **只寫不讀** | **無** | `templates/fund_history_sample.csv:1` | ＝ §2.3 的匯出版（`services/nav_history_store.py:387` 產 CSV bytes）　**寫入端 ④ 人工編輯 ＋ git commit**；實測該檔 326 bytes、在 repo，`awk 'NR==1'` 表頭為 `代號,名稱,來源,查詢次數,首次查詢,最近查詢`（含 BOM），**六個欄名與本列標題逐字相符**。**消費端**：同第一列 —— production `.py` 0 行。 |
| `templates/preset_funds_sample.json` / `templates/portfolio_backup_sample.json` | **只寫不讀** | **無** | 檔案本身 | 同 §2.14／§2.19 schema　**寫入端 ④ 人工編輯 ＋ git commit**；實測兩檔在 repo（882／1,280 bytes），解析後頂層鍵分別為 `_comment`／`funds` 與 `schema_version`／`exported_at`／`portfolio_funds`／`t7_ledgers`／`t7_scenarios`／`active_policy_id`／`policy_sheet_id`，**皆有值**。**消費端**：同第一列 —— production `.py` 0 行；`tests/test_preset_funds_drift.py:30` 讀 `preset_funds_sample.json` 是**漂移守衛測試，不是 production 消費端**。 |

> ⚠️ **上表 4 列為「只寫不讀」，「誰讀它」＝ 無**。依據：
> **(1) 這四個檔沒有 production 讀取。** 實測：`git grep -nE "nav_history_sample|preset_funds_sample|portfolio_backup_sample|fund_history_sample" origin/main -- .`
> → 命中 **7 行**：`templates/README.md:10,11,12,13,14`（**文件表格**）
> ＋ `tests/test_preset_funds_drift.py:13,30`（**測試**）。**`.py` production 端 0 行。**
> **正控**：同型指令對 `preset_funds.json` 在 `.py` 命中 **15 行**（含 `services/fund_history.py:31,38`、
> `scripts/export_fund_db.py:76` 等真讀取端）。**負控** `<負控串>` → 0 命中。
> **(2) 寫入端屬 §0.4 (1) 的 ④（人工編輯 ＋ `git commit` 進 repo 的資料檔）**：5 個範本檔都實測在 repo、都有真內容，
> 所以「兩端都查不到」不成立，歸 `只寫不讀`（不歸 `只讀不寫`，因為沒有 production 讀取端）。
>
> ⚠️ **這四個檔沒有變沒用** —— 節標題寫的「**供使用者複製，程式不讀**」本來就是對的，
> `templates/README.md:10-14` 逐檔標明它對應 App 裡的哪個上傳入口。**狀態欄描述的是「程式端」，不是「有沒有價值」。**
> ⛔ **Gate**：若客戶／總管要為「給人複製的樣板」另立狀態值（例如 `人讀`），那是 **§0 封閉集合的修改**，
> 屆時這 4 列改用新狀態；不得自行擴充。

---

## 3. 走 `st.session_state` 的表格狀結構（**61** 列中 **32 列另有落地**、**27** 列未落地）

> **各小節的狀態分布**（逐列計數；數法見 §5.5）：
>
> | 小節 | 列數 | 活的 | 只寫不讀 | 未落地 |
> |---|---|---|---|---|
> | §3.1 `t7_ledgers` | 15 | **5** | **10** | 0 |
> | §3.2 `portfolio_funds` | 22 | **13** | **1** | 8 |
> | §3.3 `batch_codes` / `batch_rows` | 6 | **3** | 0 | 3 |
> | §3.4 `t7_scenarios` | 8 | 0 | **2** | **6** |
> | §3.5 其他 session 表 | **10** | 0 | 0 | **10** |
> | **合計** | **61** | **21** | **13** | **27** |
>
> 5 ＋ 13 ＋ 3 ＝ **21**；10 ＋ 1 ＋ 2 ＝ **13**；21 ＋ 13 ＋ 27 ＝ **61** ✅
>
> - **「落地」與「有人用」是兩件事。** §3.1 那 10 列**真的落到 `_T7_State.ledger_json`**、也真的被 `from_dict` 讀回來，
>   但讀回來之後沒有任何畫面用到它們（`transactions[]` 在 `ui/**` 零消費端，逐列依據見 §3.1），所以歸「只寫不讀」。
> - **標「未落地」的 27 列重繪即消失**；`t7_scenarios[].id` 與 `.nav_fx_cache` 也**只活在 session**，
>   它們歸「只寫不讀」是因為**沒有畫面消費端**（見 §3.4 該列），不是因為變得持久了。
>   §0 的分界：沒有消費端的 session 欄位歸「只寫不讀」；有消費端、只活在 session 的才歸「未落地」。
> - **「32 列另有落地」**＝ §3.1 的 15 ＋ §3.2 的 14 ＋ §3.3 的 3；**§3.2 `portfolio_funds` 的 14 列**
>   （`code` / `invest_twd` / `policy_id` / `policy_name` / `currency` / `invest_date` / `fx_at_buy` /
>   `policy_tier` / `div_cash_pct` / `avg_nav_with_div` / `avg_nav` / `fx_avg` / `units` / `is_core`）
>   出處指向 `repositories/policy/v1.py:248-255,262,265` 與 `ui/helpers/portfolio/load.py:126,128,130,242`，**全是真的落到 Sheet 的欄位**；
>   §3.2 的小標寫「未落地：只有部分欄位落地」，它本來就是混合的。
>   這個數字是「落地」的列數，**不能再用「數幾列標活的」導出**（標活的是 21 列）。
> - **本表寫了幾列 ≠ repo 裡實際有幾個 session 結構**：本節只列「表格狀」的那幾個；
>   至少 2 個表格狀 session key（`tdcc_results`／`phase_history`）與屬性式寫法（`st.session_state.prev_phase`）**不在本表內**（未盤，NV）。

實測 **82 個**不同的 session key（AST 掃 `st.session_state[...]` / `.get` / `.setdefault` / `.pop`，
排除 `tests/`）。以下只列**表格狀**的那幾個 —— 它們才是畫 UI 會用到的資料。

### 3.1 `t7_ledgers` — **有落地**（`_T7_State.ledger_json`）

成本基礎權威來源：`ui/helpers/cloud_io.py:225` 註解逐字「成本基礎權威來源」（`_t7 = ss.get("t7_ledgers", {}) or {}   # v18.198：成本基礎權威來源`）；`:235-241` 有帳本用算的、沒有才退手抄（三個 `_pos and ... else _f.get(...)` 三元式）。

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `t7_ledgers{pk_str}.fund_code` | **只寫不讀** | **內部** | `services/ledger_service.py:161` | 只出現在 `to_dict`（`services/ledger_service.py:161`）、`FundPosition(fund_code=…)`（`:63`）與換股 note 字串（`:418`／`:444`）；畫面上的「代碼」來自 `portfolio_funds`，不是本欄 |
| `t7_ledgers{pk_str}.currency` | 活的（有落地） | **UI** | `services/ledger_service.py:162` | |
| `t7_ledgers{pk_str}.transactions[].txn_type` | **只寫不讀** | **內部** | `services/ledger_service.py:165`；型別 `models/ledger.py:44` | 合法值 `_TXN_TYPES`（`models/ledger.py:8`）　`transactions[]` 在 `ui/**` **零消費端** —— `git grep -n "transactions" origin/main -- '*.py' ':!tests/*'` 命中 15 行，全在 `services/ledger_service.py`（`to_dict`／`from_dict`／append）、`scripts/migrate_v149_schema.py` 與 `ui/helpers/cloud_io.py:316`（**註解**）。唯一會逐筆讀它的 `calculate_xirr`（`:465`）**零 caller**；`position` 是由 `subscribe()` 等方法**當場更新**，不靠回讀 transactions |
| `.transactions[].txn_date` | **只寫不讀** | **內部** | `services/ledger_service.py:166`；`models/ledger.py:45` | ISO　`transactions[]` 在 `ui/**` **零消費端** —— `git grep -n "transactions" origin/main -- '*.py' ':!tests/*'` 命中 15 行，全在 `services/ledger_service.py`（`to_dict`／`from_dict`／append）、`scripts/migrate_v149_schema.py` 與 `ui/helpers/cloud_io.py:316`（**註解**）。唯一會逐筆讀它的 `calculate_xirr`（`:465`）**零 caller**；`position` 是由 `subscribe()` 等方法**當場更新**，不靠回讀 transactions |
| `.transactions[].amount_twd` | **只寫不讀** | **內部** | `services/ledger_service.py:167`；`models/ledger.py:46` | `transactions[]` 在 `ui/**` **零消費端** —— `git grep -n "transactions" origin/main -- '*.py' ':!tests/*'` 命中 15 行，全在 `services/ledger_service.py`（`to_dict`／`from_dict`／append）、`scripts/migrate_v149_schema.py` 與 `ui/helpers/cloud_io.py:316`（**註解**）。唯一會逐筆讀它的 `calculate_xirr`（`:465`）**零 caller**；`position` 是由 `subscribe()` 等方法**當場更新**，不靠回讀 transactions |
| `.transactions[].fx_rate` | **只寫不讀** | **內部** | `services/ledger_service.py:168`；`models/ledger.py:47` | `transactions[]` 在 `ui/**` **零消費端** —— `git grep -n "transactions" origin/main -- '*.py' ':!tests/*'` 命中 15 行，全在 `services/ledger_service.py`（`to_dict`／`from_dict`／append）、`scripts/migrate_v149_schema.py` 與 `ui/helpers/cloud_io.py:316`（**註解**）。唯一會逐筆讀它的 `calculate_xirr`（`:465`）**零 caller**；`position` 是由 `subscribe()` 等方法**當場更新**，不靠回讀 transactions |
| `.transactions[].nav` | **只寫不讀** | **內部** | `services/ledger_service.py:169`；`models/ledger.py:48` | `transactions[]` 在 `ui/**` **零消費端** —— `git grep -n "transactions" origin/main -- '*.py' ':!tests/*'` 命中 15 行，全在 `services/ledger_service.py`（`to_dict`／`from_dict`／append）、`scripts/migrate_v149_schema.py` 與 `ui/helpers/cloud_io.py:316`（**註解**）。唯一會逐筆讀它的 `calculate_xirr`（`:465`）**零 caller**；`position` 是由 `subscribe()` 等方法**當場更新**，不靠回讀 transactions |
| `.transactions[].div_per_unit` | **只寫不讀** | **內部** | `services/ledger_service.py:170`；`models/ledger.py:49` | `transactions[]` 在 `ui/**` **零消費端** —— `git grep -n "transactions" origin/main -- '*.py' ':!tests/*'` 命中 15 行，全在 `services/ledger_service.py`（`to_dict`／`from_dict`／append）、`scripts/migrate_v149_schema.py` 與 `ui/helpers/cloud_io.py:316`（**註解**）。唯一會逐筆讀它的 `calculate_xirr`（`:465`）**零 caller**；`position` 是由 `subscribe()` 等方法**當場更新**，不靠回讀 transactions |
| `.transactions[].new_units` | **只寫不讀** | **內部** | `services/ledger_service.py:171`；`models/ledger.py:50` | `transactions[]` 在 `ui/**` **零消費端** —— `git grep -n "transactions" origin/main -- '*.py' ':!tests/*'` 命中 15 行，全在 `services/ledger_service.py`（`to_dict`／`from_dict`／append）、`scripts/migrate_v149_schema.py` 與 `ui/helpers/cloud_io.py:316`（**註解**）。唯一會逐筆讀它的 `calculate_xirr`（`:465`）**零 caller**；`position` 是由 `subscribe()` 等方法**當場更新**，不靠回讀 transactions |
| `.transactions[].note` | **只寫不讀** | **內部** | `services/ledger_service.py:172`；`models/ledger.py:51` | `transactions[]` 在 `ui/**` **零消費端** —— `git grep -n "transactions" origin/main -- '*.py' ':!tests/*'` 命中 15 行，全在 `services/ledger_service.py`（`to_dict`／`from_dict`／append）、`scripts/migrate_v149_schema.py` 與 `ui/helpers/cloud_io.py:316`（**註解**）。唯一會逐筆讀它的 `calculate_xirr`（`:465`）**零 caller**；`position` 是由 `subscribe()` 等方法**當場更新**，不靠回讀 transactions |
| `.position.units` | 活的（有落地） | **UI** | `services/ledger_service.py:177`；`models/ledger.py:64` | |
| `.position.cost_unit` | 活的（有落地） | **UI** | `services/ledger_service.py:178`；`models/ledger.py:65` | |
| `.position.fx_avg` | 活的（有落地） | **UI** | `services/ledger_service.py:179`；`models/ledger.py:66` | |
| `.position.cost_unit_with_div` | 活的（有落地） | **UI** | `services/ledger_service.py:180`；`models/ledger.py:67` | |
| `.position.dividends_received_twd` | **只寫不讀** | **內部** | `services/ledger_service.py:181`；`models/ledger.py:68` | 三個用途都到不了畫面 —— 寫進 `_持倉總覽.累積已領配息(TWD)`（該表本身只寫不讀，§1.5）、`Ledger.compare()`（`:227-228`，**零 caller**）、`FundPosition.roi_total_cashflow()`（`models/ledger.py:106`，**零 caller**） |

**落地在哪**：`Ledger.to_dict()`（`services/ledger_service.py:158`）**含完整 `transactions[]`**，
被 `json.dumps` 整串寫進 `_T7_State.ledger_json`（`repositories/snapshot_repository.py:152`），
再由 `load_all_ledgers_snapshot`（`:296`）→ `Ledger.from_dict`（`services/ledger_service.py:186`）**原樣還原**（`:192-193`）。
另一份落地在 `_Ledgers` 分頁（每筆一列，§1.4）。
⚠️ **§3.1 的「活的（有落地）」靠的是
`_T7_State` 那條路**（寫進去 → `load_all_ledgers_snapshot` 讀回來 → `st.session_state["t7_ledgers"]`
→ T7 面板顯示，實測 `ui/helpers/cloud_io.py:477-490`、`ui/tab3_t7_ledger.py:476-494`）。
**`_Ledgers` 那一份是「寫得進去、讀不回來用」**（「只寫不讀」，見 §1.4）——
**兩份落地不是同一個性質，做畫面時要從 `_T7_State` 那條取，不要從 `_Ledgers`**（除非你自己接消費端，
那也很便宜，因為它的「位元組讀回？」是「是」）。
⚠️ **`FundPosition` 有 7 個欄位（`models/ledger.py:62-68`），`to_dict()["position"]` 只帶 5 個** ——
少的是 `fund_code`（`:62`）與 `currency`（`:63`），但那兩個在 **Ledger 層**另存
（`services/ledger_service.py:161,162`），**所以來回一趟不掉資料**。
`Transaction.txn_type` 的合法值鎖在 `models/ledger.py:24` `_TXN_TYPES`，非法值在 `:55` 直接 raise。

> 📌 **本節 15 列中 10 列為「只寫不讀」**（依 §0.3）：
> `transactions[]` **確實**整串進了 `_T7_State.ledger_json`，也**確實**被 `Ledger.from_dict`
> （`services/ledger_service.py:186-193`）原樣還原；**還原回來之後沒有人用。**
>
> **實測（指令與輸出照抄）**：
> `git grep -n "transactions" origin/main -- '*.py' ':!tests/*'` → **15 行**，
> 全在 `services/ledger_service.py`（`:59` 欄位定義、`:91`／`:127`／`:152`／`:414`／`:440` append、
> `:163,174` `to_dict`、`:192-193` `from_dict`、`:466,485` `calculate_xirr`、`:291` 註解）、
> `scripts/migrate_v149_schema.py:91`、以及 `ui/helpers/cloud_io.py:316`（**一行註解**）。
> **`ui/**` 沒有任何一行是真的讀它。**
> **唯一會逐筆走訪 `transactions` 的 `calculate_xirr`（`:465`）本身零 caller**
> （`git grep -n "calculate_xirr" origin/main -- '*.py' ':!tests/*'` → 2 行：`:465` 的 `def`
> ＋ `models/ledger.py:4` 的 docstring）。
> **正控**：同型指令對 `position.cost_unit` → `ui/tab3_t7_ledger.py:3038,3081` 真的畫在「平均買入淨值 NAV」。
> **負控**：`git grep -n "<負控串>" origin/main -- '*.py'` → **0 命中（exit=1）**。
>
> **為什麼 `position` 那 4 欄是 UI，`transactions` 卻不是**：`position` 是被
> `subscribe()` / `dividend_*()` **當場就地更新**的（`:74-90`、`:113-125`），
> **不是靠回讀 `transactions` 重算出來的** —— 所以交易明細少一筆，畫面也不會有任何反應。
> **這條帳等於一本沒有人翻的流水帳。**

### 3.2 `portfolio_funds` — 中央持倉清單（**未落地：只有部分欄位落地**）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `portfolio_funds[].code` | 活的 | **UI** | `repositories/policy/v1.py:248`；新增骨架 `ui/helpers/portfolio/add_entry.py:142` | |
| `portfolio_funds[].invest_twd` | 活的 | **UI** | `repositories/policy/v1.py:249` | |
| `portfolio_funds[].policy_id` | 活的 | **UI** | `repositories/policy/v1.py:250` | |
| `portfolio_funds[].policy_name` | 活的 | **UI** | `repositories/policy/v1.py:251` | |
| `portfolio_funds[].currency` | 活的 | **UI** | `repositories/policy/v1.py:252` | |
| `portfolio_funds[].invest_date` | 活的 | **UI** | `repositories/policy/v1.py:253` | |
| `portfolio_funds[].fx_at_buy` | **只寫不讀** | **內部** | `repositories/policy/v1.py:254` | `portfolio_funds` 這一份只被 `ui/helpers/io/json_backup.py:34` 讀去寫備份檔；三個寫入端（`cloud_io.py:249`／`tab3_portfolio.py:1581`／`tab3_t7_ledger.py:1049`）**固定填 `0.0`**。⚠️ 畫面上看得到的「買入匯率」是 §1.1 `Policies.fx_at_buy` 經 `policies_df` 渲染，**不是本欄** |
| `portfolio_funds[].policy_tier` | 活的 | **UI** | `repositories/policy/v1.py:255` | |
| `portfolio_funds[].div_cash_pct` | 活的 | **UI** | `repositories/policy/v1.py:262` | 只在 Sheet 欄非空時才帶回（`:261`） |
| `portfolio_funds[].avg_nav_with_div` | 活的 | **UI** | `repositories/policy/v1.py:265` | 同上（`:264`） |
| `portfolio_funds[].avg_nav` | 活的 | **UI** | `ui/helpers/portfolio/load.py:126` | 缺值時從 ledger position 補（`:106,125`） |
| `portfolio_funds[].fx_avg` | 活的 | **UI** | `ui/helpers/portfolio/load.py:128` | 同上 |
| `portfolio_funds[].units` | 活的 | **UI** | `ui/helpers/portfolio/load.py:130` | 同上 |
| `portfolio_funds[].name` | **未落地** | **UI** | `ui/helpers/portfolio/load.py:236` | 抓回來的基金名；只在 JSON 備份會被帶走（§2.19） |
| `portfolio_funds[].series` | **未落地** | **UI** | `ui/helpers/portfolio/load.py:237` | NAV 序列；`json_backup.py:22` 明文剝掉 |
| `portfolio_funds[].dividends` | **未落地** | **UI** | `ui/helpers/portfolio/load.py:238` | |
| `portfolio_funds[].metrics` | **未落地** | **UI** | `ui/helpers/portfolio/load.py:239` | |
| `portfolio_funds[].moneydj_raw` | **未落地** | **UI** | `ui/helpers/portfolio/load.py:240` | 整包原始回應；`json_backup.py:22` 明文剝掉 |
| `portfolio_funds[].risk_metrics` | **未落地** | **UI** | `ui/helpers/portfolio/load.py:241` | |
| `portfolio_funds[].is_core` | 活的 | **UI** | `ui/helpers/portfolio/load.py:242` | `load.py` 不以基金名稱推 `is_core`，級別只沿用從 Sheet 讀回的三態〔核心／衛星／未設定〕（`shared/policy_tier.py::resolve_tier`；客戶 2026-10-10 裁示「不猜級別」，出處 #922）；本列出處行號 `:242` 已不指該欄（NV，未重指）；落地時轉成 `_持倉總覽.級別` 中文（`repositories/snapshot_repository.py:250`） |
| `portfolio_funds[].loaded` | **未落地** | **UI** | `ui/helpers/portfolio/load.py:245`；`ui/helpers/portfolio/add_entry.py:146` | |
| `portfolio_funds[].load_error` | **未落地** | **UI** | `ui/helpers/portfolio/load.py:232,245`；`add_entry.py:147` | |

### 3.3 `batch_codes` / `batch_rows` — 批次分析（**有落地**，見 §2.11）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `batch_codes[]` | 活的 | **UI** | `ui/tab_batch_analysis.py:55` | 落地成 `batch_*.codes`（`repositories/batch_checkpoint.py:62`） |
| `batch_rows{code}` | 活的 | **UI** | `ui/tab_batch_analysis.py:56` | 落地成 `batch_*.rows`；row 欄位 SSOT ＝ `BATCH_UNIFIED_COLUMNS`（`ui/helpers/fund_grp_health/unified.py`，由 `ui/tab_batch_analysis.py:49,50` 匯入） |
| `batch_run_at` | **未落地** | **UI** | `ui/tab_batch_analysis.py:57` | |
| `batch_run_id` | 活的 | **UI** | `ui/tab_batch_analysis.py:58` | 落地成 `batch_*.run_id` |
| `batch_disk_off` | **未落地** | **UI** | `ui/tab_batch_analysis.py:59` | 磁碟續存失敗的降級旗標 |
| `v03_research_batch_rows` | **未落地** | **UI** | `ui/views/page_03_research.py:669` | 新 ③ 的批次列；**與舊 `batch_rows` 是兩個鍵** |

### 3.4 `t7_scenarios` — 再平衡方案快照（**未落地到 Sheet，只進 JSON 備份**）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `t7_scenarios[].id` | **只寫不讀** | **內部** | `ui/tab3_t7_ledger.py:1179` | `sc_{epoch_ms}`　**值在哪**：`st.session_state.t7_scenarios[]`（寫入 `ui/tab3_t7_ledger.py:1179`、append `:1188`）—— **這一條是 production UI 路徑**（不是 CLI、不是人工），只是**不持久化**。**為什麼沒有畫面消費者**：唯一用到它的是 `:2932` 的 `key=f"t7_commit_sc_{_sc['id']}"` —— `st.button` 的 **widget key**，**值本身不顯示**（畫面上顯示的是 `:2926` 的 `name`／`action_type`／`created_at`）。⚠️ **這一列與另 11 列不同族**：它離開的是「未落地」而不是「只讀不寫」，理由見 §0.4 的分流規則。 |
| `t7_scenarios[].name` | 未落地 | **UI** | `ui/tab3_t7_ledger.py:1180` | |
| `t7_scenarios[].action_type` | 未落地 | **UI** | `ui/tab3_t7_ledger.py:1181` | |
| `t7_scenarios[].details` | 未落地 | **UI** | `ui/tab3_t7_ledger.py:1182` | 截斷 200 字 |
| `t7_scenarios[].snapshot` | 未落地 | **UI** | `ui/tab3_t7_ledger.py:1183` | 當下 `t7_ledgers` 的 dict 快照 |
| `t7_scenarios[].summary` | 未落地 | **UI** | `ui/tab3_t7_ledger.py:1184` | |
| `t7_scenarios[].nav_fx_cache` | **只寫不讀** | **內部** | `ui/tab3_t7_ledger.py:1185` | **值在哪**：同上，`st.session_state.t7_scenarios[]`（`:1185` `dict(nav_fx_cache or {})`），production UI 路徑、不持久化。**為什麼沒有畫面消費者**：實測 `git grep -n "nav_fx_cache" origin/main -- '*.py'` → **11 行**，逐行判讀後**全部是函式參數宣告、docstring／註解，或呼叫時的傳參**，**沒有任何一行從 scenario dict 取回 `_sc["nav_fx_cache"]`**；`:1172` 的註解自陳「存進 scenario 供之後重算」，但那個「之後」在本 repo 不存在。⚠️ **同上一列，它離開的是「未落地」**，理由見 §0.4。 |
| `t7_scenarios[].created_at` | 未落地 | **UI** | `ui/tab3_t7_ledger.py:1186` | `%H:%M:%S`（**只有時間，沒有日期**） |

⚠️ 上限 `_T7_SCENARIO_LIMIT`，超過砍最舊（`ui/tab3_t7_ledger.py:1189-1191`）。
唯一的持久化管道是使用者手動下載 JSON 備份（`ui/helpers/io/json_backup.py:49`）。

### 3.5 其他未落地的 session 表（重繪即消失）

| 表 . 欄位 | 狀態 | **誰讀它** | 出處（`file:line`） | 備註 |
|---|---|---|---|---|
| `indicators` | 未落地 | **UI** | `app.py:378` 等 14 處 | 總經指標全集，Tab ① 的資料源 |
| `news_items` | 未落地 | **UI** | `ui/tab1_macro.py:2270` 等 8 處 | RSS 新聞列 |
| `fund_data` / `current_fund` | 未落地 | **UI** | `ui/tab5_data_guard.py:247` | 單檔深掘結果 |
| `data_registry` | 未落地 | **UI** | `ui/tab5_data_guard.py:520` | 資料新鮮度註冊表 |
| `phase_info` / `composite_score` / `systemic_risk_data` / `macro_last_update` | 未落地 | **UI** | `ui/tab_fund_grp_health.py:165` / `ui/tab1_macro.py:2282,2400,1805` | |
| `api_latency_log` | 未落地 | **UI** | `ui/tab1_macro.py:2118` | |
| `_hm_card_fetch_tried` / `_hm_card_frames` | 未落地 | **UI** | `shared/session_keys.py:31,34`（SSOT，元組 `:38`） | 熱錢卡 stash |
| `gsheet_tokens` / `gsheet_email` / `_oauth_state` / `custom_oauth_cfg` | 未落地 | **UI** | `ui/sidebar.py:235,238` / `ui/helpers/io/oauth_state.py:90` | OAuth 狀態 |
| `policy_sheet_id` / `active_policy_id` / `policy_tabs` / `_schema_ver` | 未落地 | **UI** | `ui/tab_manage.py:66` / `ui/tab3_portfolio.py:1427,1012` | 有進 JSON 備份（`json_backup.py:50,51`） |
| `_t3_cur_sheet_title` | 未落地 | **UI** | 寫 `ui/helpers/portfolio/policy_admin_section.py:181`；讀 `ui/views/page_04_portfolio.py:1697`（`_book_title()`）與 `policy_admin_section.py:174`（寫入端自己的快取讀） | 成因見本表下方「`_t3_cur_sheet_title` 為什麼是獨立一列」。**值 ＝ Google Sheet 的標題字串**（`repositories/policy/v2.py:371 get_sheet_title()` 的回傳；`:180` 有 `if _sheet_title_q:` 守著，**空字串不入 session**）。**不落地**：`ui/helpers/io/json_backup.py:44-52` 匯出的 7 個鍵實測**沒有它**（有的是 `active_policy_id` `:50` 與 `policy_sheet_id` `:51`），所以它**重繪即消失**，與同節其餘各列同性質。**誰讀它 ＝ UI 的依據**：`_book_title()` 由 `page_04_portfolio.py:1894` 呼叫，結果進 `:1904` 的 `STATUS_BOOK_LABEL`（`:649`「📒 目前帳本」）狀態格 —— **使用者看得到的輸出**（§0.3 的畫面定義）。**失效有三條路**：切帳本 `policy_admin_section.py:326`、自動建帳本 `:461` 各 `pop` 一次；側欄「全域刷新」走 `infra/cache.py:728` 的 `_GLOBAL_REFRESH_SESSION_KEYS`。⚠️ **另有一個同名前綴、但不是同一個鍵**：`ui/sidebar.py:274` 的 `f"_t3_cur_sheet_title:{_sid_sb}"` 是**每本帳本一個**的動態鍵（側欄 `:284` 顯示帳本名用），**`infra/cache.py:728` 清不到它**（那條清的是不帶後綴的這一個）。**本列登記的是不帶後綴的那一個**，帶後綴的那一族**未盤（見 §9），也不併進本列**。 |

（完整 82 鍵清單可用同一支 AST 腳本重跑；本表只列會影響 UI 資料呈現的那些。）

> ### `_t3_cur_sheet_title` 為什麼是獨立一列
>
> `ui/views/page_04_portfolio.py:1697-1700` 的 `_book_title()` **先讀 session `_t3_cur_sheet_title`、讀不到才退 `policy_sheet_id`**，
> 同檔 `:1873` 的 docstring 也自寫來源是那兩個鍵。
>
> 1. **它沒有被任何群組列涵蓋。** 本表最像的一列是同節的
>    `policy_sheet_id` / `active_policy_id` / `policy_tabs` / `_schema_ver` ——
>    **那四個鍵裡沒有它**，而且該列的出處（`ui/tab_manage.py:66` / `ui/tab3_portfolio.py:1427,1012`）
>    **與本鍵的寫入／讀取端完全不重疊**。把它塞進那一列，會讓那一列的出處欄變成假的。
> 2. **它在本節自陳的掃描範圍內。** 本節開頭寫「實測 82 個不同的 session key
>    （AST 掃 `st.session_state[...]` / `.get` / `.setdefault` / `.pop`，排除 `tests/`）」——
>    它同時以 `.get` / `[...]` / `.pop` 三種形態出現。
>
> ⚠️ **NV：後來自寫的一支 AST 掃描回的是 81，不是 82** —— 差 1，原因未查；本表沿用 82，未重建該數字。
> ⚠️ **不宣稱「本節沒有第 11 列該補」** —— 本節只查了這一個鍵，沒有把 81/82 個 session key 全部回頭盤一次。

---

## 4. 設定／密鑰來源（**只列欄位名，一律不列任何實際值**）

### 4.1 `st.secrets`（`.streamlit/secrets.toml`）

| 表 . 欄位 | 狀態 | 出處（`file:line`） | 備註 |
|---|---|---|---|
| `secrets.FRED_API_KEY` | 活的 | `app.py:316`；`ui/helpers/io/data_registry.py:214` | |
| `secrets.GEMINI_API_KEY` | 活的 | `app.py:317`；`ui/helpers/fund_grp_health/ai.py:222` | |
| `secrets.FINMIND_TOKEN` | 活的 | `ui/helpers/macro/ndc.py:65`；`ui/tab1_macro.py:893` | |
| `secrets.POLICY_SHEET_ID` | 活的 | `scripts/weekly_nav_backfill.py:103` | 持倉本 |
| `secrets.NAV_SHEET_ID` | 活的 | `services/nav_history_gs.py:84` | 淨值本；未設 → baked 預設（`:73`） |
| `secrets.POOL_SHEET_ID` | 活的 | `repositories/pool_repository.py:179` | 選股池本；未設 → baked 預設（`:39`） |
| `secrets.macro_weights_sheet_id` | 活的 | `services/macro/weights_store.py:67`；`repositories/portfolio_perf_repository.py:213` | 總經本 |
| `secrets.google_service_account.*`（`type/project_id/private_key_id/private_key/client_email/client_id/auth_uri/token_uri/auth_provider_x509_cert_url/client_x509_cert_url`，**10 個子欄**） | 活的 | `.streamlit/secrets.toml.example`；`repositories/pool_repository.py:186` | |
| `secrets.NAV_GATE0_MODE` | 活的 | `services/nav_history_store.py:494` | 合法值 `enforce`/`observe`/`off`（`:473`） |
| `secrets.PROXY_URL` | 活的 | `infra/proxy.py:56` | NAS Squid |
| `secrets.proxy.{username,password,endpoint}` | 活的 | `infra/proxy.py:58`；`secrets.toml.example` | |
| `secrets.client_id` / `secrets.client_secret` / `secrets.redirect_uri` | 活的 | `ui/helpers/io/oauth_state.py:46,47,48` | Google OAuth |
| `secrets.ALPHAVANTAGE_API_KEY` | 活的 | `repositories/fund/sources.py:2068` | |

### 4.2 環境變數（CI／腳本）

| 表 . 欄位 | 狀態 | 出處（`file:line`） | 備註 |
|---|---|---|---|
| `env.GOOGLE_SERVICE_ACCOUNT_JSON` / `env.GSPREAD_SA_JSON` | 活的 | `scripts/fetch_nav_cache.py:49` | 二擇一 |
| `env.GOOGLE_APPLICATION_CREDENTIALS` | 活的 | `scripts/migrate_v149_schema.py:276` | |
| `env.POLICY_SHEET_ID` / `env.SHEET_ID` | 活的 | `scripts/fetch_nav_cache.py:50` | |
| `env.NAV_SHEET_ID` / `env.POOL_SHEET_ID` / `env.MACRO_WEIGHTS_SHEET_ID` | 活的 | `weekly_nav_backfill.yml` / `fill_pool_currency.yml` / `weekly_switch_notify.yml` | |
| `env.FRED_API_KEY` | 活的 | `ui/tab5_data_guard.py:1110`；`update_macro_history.yml` | |
| `env.FINMIND_TOKEN` | 活的 | `ui/views/page_01_macro.py:328` | |
| `env.GEMINI_API_KEY` / `env.GEMINI_API_KEYS` | 活的 | `ui/tab3_t7_ledger.py:315`；`services/ai_service.py:369` | 後者為多把輪替 |
| `env.PROXY_URL` | 活的 | `scripts/fetch_nav_cache.py:109` | |
| `env.WATCH_CSV_URL` | 活的 | `scripts/weekly_switch_notify.py:129` | §1.10 的來源 |
| `env.LINE_CHANNEL_TOKEN`（別名 `LINE_CHANNEL_ACCESS_TOKEN`） | 活的 | `infra/line_push.py:52` | |
| `env.LINE_USER_ID` | 活的 | `infra/line_push.py:57` | |
| `env.NAV_CODES` | 活的 | `scripts/accumulate_nav_tw.py:48` | |
| `env.FUND_DB` / `env.US_STOCK_IDS` | 活的 | `scripts/export_fund_db.py:184,185` | |
| `env.CHROMIUM_EXECUTABLE_PATH` | 活的 | `infra/html_to_png.py:31` | |
| `env.ALPHAVANTAGE_API_KEY` | 活的 | `repositories/fund/sources.py:2072` | |
| `env.GITHUB_STEP_SUMMARY` / `env.GITHUB_TOKEN` | 活的 | `scripts/weekly_nav_backfill.py:156`；各 workflow | CI 內建 |
| `env.ANTHROPIC_API_KEY` / `env.OPENAI_API_KEY` | **活的** | 寫 `app.py:335-338`；讀 `infra/llm.py:71,72` | **兩端都在 production（逐段實測）**：寫入端 `app.py:335-338` `for _llm_key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY"): _v = _secret(_llm_key); if _v: os.environ[_llm_key] = _v`，而 `app.py:341` `FRED_KEY, GEMINI_KEY = _load_keys()` 在 **module top-level 無條件執行**；讀取端 `infra/llm.py:69-73` 在 `call_llm` 內**每次呼叫都執行**（`:71` anthropic、`:72` openai）。**UI 可達鏈（逐段實測）**：`app.py:673 render_portfolio_tab()` → `ui/tab3_portfolio.py`（`app.py:157` import）→ `ui/tab3_t7_ledger.py:3355 analyze_portfolio_mk_advisor(...)`（`:59` import）→ `services/ai_service.py:341 return call_llm(prompt, max_tokens=5000, gemini_key=api_key)`（def ＠`:130`；`:22` `from infra.llm import _call_gemini, call_llm`）→ `infra/llm.py:71,72`。`_DEFAULT_CHAIN = ["gemini", "anthropic", "openai"]`（`infra/llm.py:33`）——gemini 失敗且該 key 有值時**真的會輪到** anthropic／openai（`:76-93` 的 chain 迴圈）。⚠️ **「key 沒設定」與「沒有消費路徑」是兩件事。**⚠️ **漏盤（待補，NV）**：§4.1 `st.secrets` 沒有列 `secrets.ANTHROPIC_API_KEY` / `secrets.OPENAI_API_KEY` —— `app.py:336` 的 `_secret()` 讀的就是它們，屬**漏盤**。本表未列這兩列，登記於此待補 |

### 4.3 `.streamlit/config.toml`（非機密，值可列）

| 表 . 欄位 | 狀態 | 出處（`file:line`） | 備註 |
|---|---|---|---|
| `config.theme.{base,primaryColor,backgroundColor,secondaryBackgroundColor,textColor}` | 活的 | `.streamlit/config.toml:1-6` | `base = "dark"`，底色 `#0e1117` |
| `config.server.{headless,enableCORS}` | 活的 | `.streamlit/config.toml:8-10` | |
| `config.browser.gatherUsageStats` | 活的 | `.streamlit/config.toml:11-12` | |

---

## 5. 統計

### 5.1 盤點單位

| 分類 | 單位數 | 資料列數 |
|---|---|---|
| §1 Google Sheets 分頁（4 本 Sheet ＋ 1 個外部發佈 CSV） | **11** | 89 |
| §2 本地檔案 / SQLite / 使用者備份 | **20 組** | 82 |
| §3 走 `session_state` 的表格狀結構（61 列中 32 列另有落地，數法見 §3 標題下） | **6** | 61 |
| §4 設定／密鑰欄位名 | **3 組** | 33 |
| **合計** | **40** | **265** |

**§1 的 11 張**：`Policies`、保單分頁(v1 14 欄)、保單分頁(v2 10 欄)、`_T7_State`、`_Ledgers`、
`_持倉總覽`、`nav_history`、`_fund_pool`、`_portfolio_perf_history`、`_macro_weights`、watchlist CSV。
**§2 的 20 組**＝ §2.1～§2.20（其中 §2.8 一組含 4 個 parquet 檔、§2.18 一組含 3 張 SQLite 表、
§2.20 一組含 5 個範本檔）。
**§3 的 6**＝ `t7_ledgers`／`portfolio_funds`／`batch_codes`＋`batch_rows`／`t7_scenarios`／
`v03_research_batch_rows`／其他 session 鍵（§3.5 彙整）。

⚠️ **「資料列數」不等於「欄位數」**：有些列刻意用一列代表一整組
（例：§1.2a 那一列 ＝ v1 的 14 欄；§2.4 那一列 ＝ `PoolEntry` 10 欄；
§2.13 的 `_meta.csv` 那一列 ＝ 13 個 key；§2.15 那一列 ＝ 11 個 key；
§2.16 最後一列 ＝ 9 個 key；§2.19 的 `portfolio_funds[]` 那一列 ＝ 12 欄）。
把這些展開後，實際欄位數約 340。本表不宣稱精確欄位總數 —— 那要看「一個 JSON blob 算幾欄」怎麼定義。

### 5.2 狀態分布（**265** 列）

| 狀態 | 列數 | 佔比 | 備註 |
|---|---|---|---|
| **活的** | **111** | 41.9% | 含「活的（有落地）」5 列；§1 41／§2 16／§3 21／§4 33 |
| **只寫不讀** | **112** | 42.3% | 誰讀它 ＝ 內部 63／無 49／UI 0；其中**沒有 production 寫入**的 23 列（見 §0.4 (1)） |
| **未落地** | **27** | 10.2% | 全為 session 級；§3.5 `_t3_cur_sheet_title` 為其中 1 列 |
| **只讀不寫** | **9** | 3.4% | §1 2、§2 7；誰讀它 ＝ UI 9 |
| **查不到** | **4** | 1.5% | §2.6 ×1、§2.13 ×3；寫入端本身是死碼 |
| **已停用** | **2** | 0.8% | §2.18 `fund.db::us_market`／`::fx` |
| **合計** | **265** | 100.0% | 111＋112＋27＋9＋4＋2 ＝ 265 ✅（百分比四捨五入，直欄加總 100.1%） |

**逐節**：

| 節 | 列數 | 活的 | 只寫不讀 | 只讀不寫 | 未落地 | 查不到 | 已停用 |
|---|---|---|---|---|---|---|---|
| §1 | 89 | 41 | 46 | 2 | 0 | 0 | 0 |
| §2 | 82 | 16 | 53 | 7 | 0 | 4 | 2 |
| §3 | 61 | 21 | 13 | 0 | 27 | 0 | 0 |
| §4 | 33 | 33 | 0 | 0 | 0 | 0 | 0 |
| **合計** | **265** | **111** | **112** | **9** | **27** | **4** | **2** |

「只寫不讀」按節拆：§1 46（`_Ledgers` 9、`_持倉總覽` 13、`_T7_State` 4、`nav_history` 3、`_fund_pool` 2、`_portfolio_perf_history` 13、§1.9 `_macro_weights` 2）、
§2 53、§3 13（§3.1 10、§3.2 1、§3.4 2）。逐列依據在各節該列。

⚠️ 「只讀不寫」9 列與「只寫不讀」中**沒有 production 寫入**的 23 列，寫入端種類（② 手動 CLI／③ 人工填 Sheets／④ 人工編輯＋git commit／⑤ session）一律在該列就地註明。

### 5.3 「位元組讀回？」的分布（只填 5 張表 43 列）

| 狀態 ／ 位元組讀回？ | 列數 | 是哪幾張 | 對新 UI 的意思 |
|---|---|---|---|
| **只寫不讀 ／ 是** | **15** | §1.4 `_Ledgers` 9 ＋ §2.3 `cache/fund_history.json` 6 | **最便宜的一類**：資料已經完整讀回記憶體了，**只是沒人用** → 接個消費端即可 |
| **只寫不讀 ／ 否** | **26** | §1.5 `_持倉總覽` 13 ＋ §2.9 `metadata.json` 5 ＋ §2.18 `fund.db` 8 | 要**從零寫一條讀取路徑**（`fund.db` 例外：它的讀取端在下游 repo，見該節） |
| **已停用 ／ 否** | **2** | §2.18 `fund.db::us_market`／`::fx` | 表根本沒被建出來，沒有位元組可讀 |
| **合計** | **43** | **5 張表** | 41 列為「只寫不讀」＋ 2 列「已停用」 |

「查不到」0 列 —— 43 列全部查得到答案。
**覆蓋率 41/112（只寫不讀）。** 其餘 71 列（顆粒度翻進來的 48、讀法 A 翻進來的 13、`查不到` 桶翻進來的 10）**刻意留白**：
「位元組讀回？」要逐列實測「有沒有任何路徑把位元組讀回記憶體」，與「有沒有人用它的值」是兩個不同的量測，
用後者的證據去填前者等於拿 A 的證據填 B 的欄位；而且方向在同一張表內就兩種都有
（例：`cache/nav/*.updated_at` 是「是」——`_src_cache_files:1246` 真的把它讀回記憶體；同表的 `code`／`fund_name`／`source`／`count` 連讀都沒讀）。
**要補就得逐列量，不得整批推定**；§0.2 的推論表（已停用／查不到 → 否）是對舊狀態下的，翻成「只寫不讀」後不能沿用。其餘 221 列的值可由 §0.2 的定義直接推出，不帶新資訊，故不填。

### 5.4 「誰讀它」的分布（§1～§3 共 **232** 列；§4 的 33 列刻意留白，理由見 §0.3）

| 誰讀它 | 列數 | 佔比 | 對新 UI 的意思 |
|---|---|---|---|
| **UI** | **114** | 49.1% | 這一欄現在就看得到，重新設計時可以直接排版 |
| **內部** | **63** | 27.2% | 資料讀得回來，**但沒有任何畫面用它** → 要用就得接一個消費端（多半便宜） |
| **無** | **55** | 23.7% | **連讀取端都沒有** → 要用得從零寫一條讀取路徑 |
| **查不到** | **0** | 0% | — |
| **合計** | **232** | 100% | |

**狀態 × 誰讀它**：

| 狀態 | UI | 內部 | 無 | 小計 |
|---|---|---|---|---|
| 活的 | 78（§4 的 33 列未填） | 0 | 0 | 78 |
| 只寫不讀 | 0 | **63** | **49** | **112** |
| 只讀不寫 | **9** | 0 | 0 | 9 |
| 查不到 | 0 | 0 | **4** | 4 |
| 已停用 | 0 | 0 | **2** | 2 |
| 未落地 | **27** | 0 | 0 | 27 |
| **合計** | **114** | **63** | **55** | **232** |

78＋9＋27 ＝ **114**；63＋49＋4＋2 ＝ 118 ＝ 63＋55 ✅；114＋63＋55 ＝ **232** ✅

**不變量**：狀態 ∉（只寫不讀, 查不到, 已停用）且「誰讀它」∈（內部, 無）的列＝0；「活的」沒有任何一列的「誰讀它」是「內部」或「無」；表格形狀不符的列＝0。

**§0.4 (3) 的各桶一致性檢查**只看**節層散文與列的出處欄**，沒有回頭重追每一條寫入鏈；若某表登記的寫入端本身寫錯，查不出來。
交叉表只看得到有填「誰讀它」的 232 列；§4 的 33 列未填、群組列藏得住逐欄層的張力（群組列清單見 §0.3）。

### 5.5 計數方法與限制

**(a) 狀態計數**：以 markdown 表格列 parser 逐列取**第 2 欄**，先整段丟掉 `~~…~~`（若有）、再去 `**`／反引號／全形括號補語，
**只認 §0 那六個封閉狀態值**（不在集合內的一律跳過，因此 §1 開頭的「4 本 Sheet」表、本節統計表、§3 標題下的分節計數表都不會被誤計）；只掃 §1～§4 四節。
「位元組讀回？」欄刻意放在第 3 欄，讓這支數法不必改就能跑。
**(b) 新欄計數**：同一個 parser，但只認表頭第 3 欄為「位元組讀回？」的表，取資料列第 3 欄，只認 `{是, 否, 查不到}`。
**(c) 「誰讀它」計數**：只認表頭中名為「誰讀它」的那一欄（位置隨表而異），取值 `{UI, 內部, 無, 查不到}`。
**(d) 死碼判定**（`查不到` 留下的 4 列）：`git grep -n "download_and_store\|find_fund_candidates\|list_classes_for" 9cbf0377 -- '*.py'` 與
`git grep -n "_cache_save_nav\|_cache_save_div\|_cache_save_meta" origin/main -- .` 的命中全是 `def`／`__all__`／`noqa: F401` re-export／註解，沒有一行是呼叫；
正控：`save_holdings_overview` 在 `ui/helpers/cloud_io.py:289`、`ui/tab3_t7_ledger.py:461` 有真呼叫。

**射程**（不寫全稱句）：以上數字是**讀 `origin/main = 9cbf0377` 當時的程式碼與本表現有文字**得到的**靜態**結果，**未於現行 main 重跑（NV）**；
沒有跑 app、沒有跑 pytest、沒有 runtime trace、沒有讀任何真實 Google Sheets；
「活的」111 列與「未落地」27 列在 §0.4 的寫入端寬鬆尺下**未逐列重驗**。
**可重現現行計數的程式本體**（純 stdlib；對本檔跑，應回 §5.2／§5.3／§5.4 的數字）：

```python
import re, sys, collections
S = {'活的', '只寫不讀', '只讀不寫', '查不到', '已停用', '未落地'}
sec, hdr = None, None
status, who, byt = collections.Counter(), collections.Counter(), collections.Counter()
for line in open(sys.argv[1], encoding='utf-8').read().split('\n'):
    m = re.match(r'## (\d)\.', line)
    if m:
        sec = int(m.group(1))
    if sec not in (1, 2, 3, 4) or not line.startswith('|'):
        continue
    c = [x.strip() for x in line.strip().strip('|').split('|')]
    if c[0] == '表 . 欄位':
        hdr = c
        continue
    if len(c) < 2 or set(c[0]) <= set('-'):
        continue
    s = re.sub(r'（.*?）', '', re.sub(r'~~.*?~~', '', c[1])).replace('**', '').replace('`', '').strip()
    if s not in S:
        continue
    status[(sec, s)] += 1
    for k, h in enumerate(hdr or []):
        h = h.replace('*', '')
        if h == '誰讀它':
            who[c[k].replace('**', '').strip()] += 1
        if h == '位元組讀回？':
            byt[(s, c[k].replace('**', '').strip())] += 1
print(status, who, byt)
```

**已知射程限制**：只認「表 . 欄位」表頭的表格列，所以 §1.1 以後凡表頭不同的表（§1 開頭的本子對照表、§4 的密鑰表若表頭改名）不會被數；
群組列一列只算一列；狀態格若同時含兩個狀態詞，先丟掉刪除線內容再取剩餘（本檔現無刪除線狀態格）；
「位元組讀回？」值「否（本 repo 內）」會被算成獨立一類（§2.18 `fund.db` 的 8 列），合計時併入「否」。
**正控／負控的做法**：正控 ＝ 對已知答案的版本（本檔編輯前）跑，應回基準值；負控 ＝ 把任一列狀態改成非封閉值後再跑，該列應從計數消失、總數少 1。負控用的假值不寫進本文件。

## 6. 給 UI 重新設計用的重點發現

**發現 1｜同一種分頁有兩套 schema，而且主鍵不同。**
保單分頁被 `upsert_fund_in_policy`（`repositories/policy/v2.py:240`）以 **`fund_url` 為主鍵**寫 14 欄，
也被 `write_policy_v2`（`:794`）以 **`fund_code` 為主鍵**寫 10 欄。
`ALL_COLS_V2`（`:506`）**沒有 `fund_url`**，`ALL_COLS`（`_helpers.py:50`）**沒有 `fund_code`**。
`detect_sheet_schema_version`（`v2.py:627`）決定走哪條；兩條路徑在 production 都活著。

**發現 2｜`_持倉總覽` 寫了沒人讀。** 13 欄成本資料每次 T7 落帳都整張覆寫，但 repo 內沒有任何讀取端。
要做「持倉總覽」畫面的話，資料要從 `_T7_State.ledger_json` 或 session 的 `t7_ledgers` 取，不是從這張表。

**發現 2b｜「寫了沒人讀」有兩種，成本差很多 —— 「位元組讀回？」欄就是在分這個。**
（詳見 §0.2 與 §5.3；下表是給設計用的摘要）

| 這一類 | 是哪幾張 | 列數 | 要做畫面的話 |
|---|---|---|---|
| **只寫不讀 ＋ 位元組讀回「是」** | §1.4 `_Ledgers`（9）、§2.3 `cache/fund_history.json`（6） | **15** | **最便宜**：資料已經完整讀回記憶體了，只是沒人用。`_Ledgers` 已經是整張 DataFrame（9 欄型別都正規化好）；`fund_history` 連 `get_history_df()` 都寫好了、只是零 caller。**接個消費端即可，不必新寫取數。** |
| **只寫不讀 ＋ 位元組讀回「否」** | §1.5 `_持倉總覽`（13）、§2.9 `metadata.json`（5）、§2.18 `fund.db`（8） | **26** | **要從零寫一條讀取路徑。**（`fund.db` 是例外：它的讀取端在**下游 repo**，本 repo 射程外） |

⚠️ **這一欄只填了這 5 張表 43 列**，其餘 221 列刻意留白（理由見 §0.2）。

**發現 3｜`_fund_pool` 同時是選股池 ＋ 全站唯一的「code → ISIN / 晨星 secId / 幣別」對照表。**
（`repositories/pool_repository.py:31`）。它被 `repositories/fund/sources.py` 8 處呼叫、多半是**別名匯入**。
任何「找不到淨值」的畫面，缺的很可能是這張表的 `isin` / `morningstar_secid`。

**發現 4｜`_macro_weights` 與 `services/config/macro_weights_active.json` 都是唯讀。**
總經權重校準要生效，使用者得**自己去 Google Sheet 手填 B3 那一格**——UI 上沒有任何寫入入口。
（`_gs_get_worksheet(for_write=True)` 零 call site；模組無 `save_active`。）

**發現 5｜`nav_history` 是唯一不可再生的。** 其餘分頁都能從 App 重生（`ui/tab6_manual.py:652`）。

**發現 6｜說明書寫「6 種分頁、同一本 Sheet」，實際是「9 種分頁、4 本 Sheet」。**

`ui/tab6_manual.py:631`（`awk 'NR==631'` 原文）：
「系統目前會讀寫**這 6 種分頁**，平時各動作（批次加入、T7 套用、CSV 匯入）會自動同步到對應分頁。」
下方 `:634-641` 的表格列出 6 列：📋 保單分頁 ／ 📄 `Policies` ／ 🗂️ `nav_history` ／
📸 `_T7_State` ／ 📜 `_Ledgers` ／ 📊 `_持倉總覽`。

**實際是 9 種、分屬 4 本**（本組逐檔實測，Sheet ID 一律**值不列出**）：

| # | 分頁 | 哪一本 | 本子的 ID 由誰決定（出處） | 說明書有列嗎 |
|---|---|---|---|---|
| 1 | **保單分頁**（分頁名 ＝ `policy_id`） | 持倉本 | `st.session_state["policy_sheet_id"]`／secret `POLICY_SHEET_ID` | ✅ |
| 2 | **`Policies`** | 持倉本 | 同上 | ✅ |
| 3 | **`_T7_State`** | 持倉本 | 同上 | ✅ |
| 4 | **`_Ledgers`** | 持倉本 | 同上 | ✅ |
| 5 | **`_持倉總覽`** | 持倉本 | 同上 | ✅ |
| 6 | **`nav_history`** | **淨值本（另一本）** | secret `NAV_SHEET_ID` → baked 預設（`services/nav_history_gs.py:76-85` `_nav_sheet_id()`；`:68-72` 註解自陳「v19.472：NAV 淨值存進**獨立一本**」） | ✅（但被寫成同一本） |
| 7 | **`_fund_pool`** | **選股池本（第三本）** | secret `POOL_SHEET_ID` → baked 預設（`repositories/pool_repository.py:178-180`；`:36-38` 註解自陳「與持倉 `POLICY_SHEET_ID` **不同本**」） | ❌ **漏列** |
| 8 | **`_portfolio_perf_history`** | **總經本（第四本）** | secret `macro_weights_sheet_id`（`repositories/portfolio_perf_repository.py:213` `require_secret("macro_weights_sheet_id")`） | ❌ **漏列** |
| 9 | **`_macro_weights`** | **總經本（第四本）** | secret `macro_weights_sheet_id`（`services/macro/weights_store.py:67` `get_secret("macro_weights_sheet_id")`） | ❌ **漏列** |

**兩個錯，不是一個**：
1. **數量**：漏列 `_fund_pool`（§1.7）／`_portfolio_perf_history`（§1.8）／`_macro_weights`（§1.9）三張。
2. **本數**：說明書的行文把那 6 張講成同一本；**實際上 `nav_history` 自 v19.472 起就住在獨立一本**。
   加上漏列的 3 張之後，**9 張分屬 4 本**。

⚠️ **為什麼這件事會咬到新 UI**：說明書那一節的功能是「**刪分頁前先看這裡**」（`:624-629` 的常駐橘框）。
一份只列 6 張的清單，等於**默許使用者把另外 3 張當成可以刪的**。
其中 `_fund_pool` 是全站唯一的「code → ISIN／晨星 secId／幣別」對照表（§1.7、發現 3），刪掉會讓補淨值整條線斷掉。

⛔ **本盤點沒有動 `ui/tab6_manual.py`**；改它屬待施工項，須客戶 UI 草稿 OK 後才可動（客戶凍結令）。
**可直接套用的替換表格全文**已寫進 `docs/v2/11_contradictions_resolution.md` §5「待施工的更正」。

**發現 7｜兩個模組共用 `cache/nav_history/{CODE}.json`，但 TTL 語意相反。**
`repositories/fund/nav_metrics.py` 認 24h 過期；`services/nav_history_store.py` 認永久有效。
同一個檔案被兩邊輪流覆寫（欄位完全相同，所以不會炸，但「這份快取多新」沒有單一答案）。

**發現 8｜`fund.db` 是給別的 repo 用的，本 repo UI 不讀。** 而且 `--no-live` 讓 `us_market` / `fx` 兩張表
根本沒被建出來（實測 `sqlite_master` 只有 3 張表）。

**發現 9｜`fred_indicators` 宣告 11 支 FRED series、實際只有 9 支有資料 —— 但這只擋住「歷史值」，擋不住「即時值」。**

| 拆成兩列 | 判定 | 實測依據（本組逐行讀出，未經 `grep -v`） | 對新 UI 的意思 |
|---|---|---|---|
| **① 即時值** | ✅ **畫得出來，而且已經有活的消費者與權重** | **PPI**：`services/macro/us_indicators.py:907` `df = _fred_iso(FRED_PPI, fred_api_key, 144)`（`FRED_PPI = "PPIACO"`，`shared/fred_series.py:42`）→ `:910` 算 YoY → `:911` `s24 = yoy.dropna().tail(120)` → `:914-922` `R["PPI"] = dict(name="PPI 生產者物價 (YoY)", value, prev, unit="%", type="領先", date, desc, trend, signal, color, score, weight=0.5, series=s24)` ＝ **值 ＋ 前值 ＋ 趨勢 ＋ 燈號 ＋ 顏色 ＋ 120 個月序列**。<br>**銅價**：`:925` `s_cu = _yf_iso("HG=F","5y")` → `:930-937` `R["COPPER"] = dict(name="銅博士（月漲跌）", value=chg, unit="% MoM", …, weight=0.5, series=monthly.dropna().tail(60))` ＝ **值 ＋ 60 個月月變化序列**。<br>兩者都在 `fetch_all_indicators` 內（def `:399`、`return R` `:1199`），輸出即 `st.session_state["indicators"]`（§3.5）。<br>**權重端**：`services/calibration/macro_score.py:216` `("PPI", 0.5, _s_ppi, False)`、`:217` `("COPPER", 0.5, _s_copper, False)`；`services/macro/evidence.py:49` `"PPI": 0.5`、`:57` `"COPPER": 0.5`。 | **要在畫面上放 PPI / 銅價，資料現成就有**，不必新寫抓取。**PPI 需要 `FRED_API_KEY`；銅價走 Yahoo，不需 key。** |
| **② 歷史值（離線倉）** | ⛔ **畫不出來** | **(a) 倉裡沒有**：`data_cache/fred_indicators.parquet` 與 `fund.db::fred_macro` 對 `PPIACO` / `PCOPPUSDM` **各 0 列**（稽核組以自寫 parquet Thrift／snappy 解碼器實查：字典頁 `num_values=9`、資料頁只有一個 `RLE_DICTIONARY` 頁、**無 PLAIN 回退** ⇒ 字典即該欄全集；SQLite 端 `=` 與 `LIKE '%PPI%'`／`'%COPP%'` 四種查法皆 0，同批正控 `CPIAUCSL` → **178**、`WALCL` → **797**）。<br>**(b) 就算補進去也讀不到**：`services/macro/validation.py:146` `load_indicators_from_parquet` 的對映**只有 8 個 key** —— `YIELD_10Y2Y`(`:190`) / `YIELD_10Y3M`(`:192`) / `HY_SPREAD`(`:195`) / `M2`(`:200`) / `FED_BS`(`:205`) / `CPI`(`:210`) / `UNEMPLOYMENT`(`:213`) / `VIX`(`:227`)，**沒有 `PPI` / `COPPER` 分支**（本組逐行讀 `:170-231`）。 | 任何**吃離線倉**的路徑取不到 PPI / 銅價：`calc_macro_score_series`（`validation.py:234`，`prefer_parquet=True` 預設）、`scripts/calibrate_macro_score.py:691-692`、以及下游 repo 讀的 `fund.db`。→ **回測 / 權重校準 / 不靠 API key 的長序列重算，畫不出來。** |

⚠️ **一個必須一起講的單位陷阱（實測）**：
production 畫的「銅價」**不是** `PCOPPUSDM`。後者是 FRED 的「Global Price of Copper，**USD per Metric Ton**、月頻」
（`scripts/update_macro_history.py:73` 自己的註解就這樣寫）；而 `R["COPPER"]` 走的是
**Yahoo `HG=F`（COMEX 銅期貨、USD/lb、日頻）**，`desc` 直接印 `現價 {now:.3f} USD/lb`
（`services/macro/us_indicators.py:933`）。**不同序列、不同單位、不同頻率** ——
即使哪天把 `PCOPPUSDM` 補進 parquet，**也不能直接接到畫面上那條線**（§4.1 單位陷阱）。
⚠️ **本段為本組單組實測**，指令與行號如上、可逐條複跑；
**「PPI / 銅價沒有第三條取數路徑」本組未查證、也不宣稱。**

**發現 10｜`/tmp/fund_cache/*` 那一整組 disk cache 是死碼。** 6 個函式、3 種檔案，零呼叫。

**發現 11｜`config/macro_weights_active.json`（repo 根）是孤兒檔。**
程式讀的是 `services/config/` 那一份。兩份長得像，內容不同（根目錄那份 `indicators` 是空 dict）。

**發現 12｜`services/fund_history.py` 只剩 `record_fund` 還活著，其餘 6 支公開函式全是死碼。**
`cache/fund_history.json`（「查過哪些基金」）**每次查基金都在寫，但沒有任何畫面讀它**
（`get_history_df` `:158` 零 caller，模組 docstring `:10` 卻還寫著「Tab6 顯示時呼叫」）。
要在新 UI 做「最近查過的基金」，資料**現成就有**，只要接上 `get_history_df()` 即可 —— 不必新寫抓取。

**發現 13｜`config/preset_funds.json` 在 UI 上改不了。**
唯一的寫入端 `promote_to_preset`（`services/fund_history.py:281`）與下載端
`export_preset_funds_json`（`:340`）**都零 caller**。現在只能手動改檔 + git commit。
而這 8 檔基金同時是 `fund.db::fund_universe` 的內容（`scripts/export_fund_db.py:79`）。

**發現 14｜FundClear 回填整條鏈沒有入口。**
`services/fundclear_backfill.py` 的 `find_fund_candidates`（`:68`）／`list_classes_for`（`:98`）／
`download_and_store`（`:237`）零 caller → `cache/fundclear/` 這層快取從來不會被寫到，
`download_and_store` 裡那條會寫 `nav_history` 的路徑也打不開。
唯一還活著的是 `analyze_backfill_conflict`（`:104`，被 `services/nav_history_store.py:636,895` 用），
**它不碰網路**。

**發現 15｜同一份資料在 Sheet 上有兩種「級別」字面值。**
`portfolio_funds[].is_core`（bool）→ 落到 `Policies.policy_tier` / `保單分頁v2.tier` 是
英文 `core`/`satellite`（`repositories/policy/v1.py:246`、`repositories/policy/v2.py:511`），
但落到 `_持倉總覽.級別` 是中文「核心」/「衛星」（`repositories/snapshot_repository.py:250`）。
**新 UI 如果要從 Sheet 直接讀級別，要知道自己讀的是哪一張表。**

---

## 7. 我用了什麼方法（含正對照）

| 方法 | 指令 | 正對照（證明它會命中） |
|---|---|---|
| AST 參考圖（含 `import ... as` 別名鏈追蹤） | `/home/user/fund-inv-work/refmap.py <root> <symbols...>` | `ALL_COLS_V2` → 10 個 `.py` 檔命中；負對照 `v2_holdings` / `v2_transactions` → **0** |
| 全檔案類型字串掃描 | `git grep -n '<sym>' origin/main -- .` | `load_all_ledgers` 有命中；`append_ledger_row` 的 production 端也是靠這條補回 AST 漏的 |
| 行號驗證 | `git show origin/main:<path> \| awk 'NR==N'` | 全部 50 個引用行號逐一印出核對（無 `grep -v`） |
| parquet schema | 讀檔尾 pandas metadata（`tail -c 3000 \| strings`） | `spx_history` 回 `date`/`close`；`fred_indicators` 回 `date`/`series_id`/`value` |
| SQLite schema | `sqlite3_master` + `count(*)` + `select distinct` | 3 張表、25,068 列全部實數 |
| session key 列舉 | AST 掃 `Subscript`/`get`/`setdefault`/`pop` on `session_state` | `portfolio_funds` 26 處命中（最高頻） |

**我踩過的坑（自己記一筆）**：第一次跑 AST refmap 時把 `append_ledger_row` 打成 `append_ledger_rows`、
`replace_ledgers_for_policy` 打成 `replace_ledger_for_policy`，得到「0 個寫入端」的**錯誤結論**，
被 `git grep` 交叉對照抓回來。**單一方法 + 手打符號名 = 會出錯**，所以每一條「查不到」都跑了兩種方法。

---

## 8. 既有文件的已知錯誤（逐條實測）

| 哪裡 | 錯什麼 | 實測 |
|---|---|---|
| `CLAUDE.md` / `EXCEPTIONS.md` 的 `EX-PASSTHRU-1` | 把 `fred_get_next_release_date` 的 UI 呼叫點記成 `ui/helpers/io/data_registry.py:139` 與 `ui/tab5_data_guard.py:1237` | 兩個行號都漂了。`awk 'NR==139'` → `    }`；`awk 'NR==1237'` → `where=_key_where)`。實際在 `:208`（其餘見該列原始量測；本列為盤點當時的量測，未於現行 main 重跑，NV） |
| `ui/tab6_manual.py:631`（表格在 `:634-641`） | 宣稱「系統目前會讀寫**這 6 種分頁**」 | **實際 9 種、分屬 4 本**（見 §6 發現 6；Sheet ID 值不列出） |
| `services/fund_history.py:10` | 模組 docstring 寫「Tab6 顯示時呼叫 `get_history_df()` 取最新排序」 | `get_history_df`（`:158`）**零 caller**（AST ＋ `git grep` 兩法交叉）。那條線已經斷了 |
| `.gitignore` 的 cache 白名單註解 | 列了 `cache/autosearch/`（自動搜尋工單） | 該模組已於 2026-08-31 整檔刪除（`repositories/pool_repository.py:3` 明文）；`grep -rn 'autosearch' --include=*.py` 只剩 4 行歷史註解 |

另兩條與本表直接相關的既有說法：
- 「逐筆帳本 `t7_ledgers` 只活在 session 記憶體、持久化後只剩 fold 完的結果」**不成立**：`Ledger.to_dict()`（`services/ledger_service.py:158`）含完整 `transactions[]`（8 欄 × N 筆，`:163-175`），並經 `repositories/snapshot_repository.py` 存進 `_T7_State.ledger_json`（見 §3.1、§1.3）；只是還原回來之後沒有人用。
- `repositories/policy/v2.py` 的 `upsert_fund_in_policy` 操作的是 **v1 的 `ALL_COLS`**（`v2.py:282` `cols = ALL_COLS`、`:265` `header.index("fund_url")`、`:272-278` 表頭自動升級成 v1 14 欄），v2 十欄裡**沒有** `fund_url`（見 §1.2、§6 發現 1）。

---

## 9. 未涵蓋與限制（誠實劃界）

- **沒有連任何外部 API、沒有讀寫任何 Google Sheets（連唯讀都沒有）。** 所有 Sheets 欄位都是**讀程式碼**推出來的，**不是**去看真實試算表。
  → 「真實 Sheet 上有沒有多出來的手工欄位」，本盤點**答不出來**。
- **沒有跑 app、沒有跑 pytest。** 所有「可達性」判斷都是靜態的（import 鏈 ＋ AST call site），**不是 runtime trace**。
  → 有 `if` 分支保護的呼叫（例如 `_Ledgers` 的兩個寫入端都在 OAuth 登入分支內）只能說「程式碼路徑存在」，不能說「使用者一定走得到」。
- **盤點本身只用 git 唯讀動詞**（`show`／`grep`／`ls-tree`／`cat-file`／`for-each-ref`／`rev-parse`／`archive`），未改 repo 任何檔案。
  例外：為了讀 `origin/data` 分支上的 `fund.db`，跑過一次 `git fetch origin data --depth=1`（只更新 remote-tracking ref `origin/data`，不動工作樹、index 與本地分支）。
- **單組產出，沒有第二組驗過。**
- **未於現行 main 重跑。** 全文的列數、行號與狀態判定都是 `origin/main = 9cbf0377`（2026-09-16）當時的量測；之後 main 已有變動，要用於施工前須重驗。
- **沒有把 §0.4 的寫入端寬鬆尺回頭套到「活的」111 列與「未落地」27 列**；「其餘列在新定義下也都對」這句話**不宣稱**。
- **「位元組讀回？」只填 5 張表 43 列**（覆蓋 41/112，見 §5.3）。
- **群組列限制**：群組列的「誰讀它」只能回答「這一組裡有沒有任何一欄到得了畫面」，不能讀成逐欄結論（§0.3）。
- **§3 不是全部 session key 的清單**：只列表格狀的那幾個；掃描數字 82 與後來自寫掃描的 81 差 1，原因未查（NV）；
  `f"_t3_cur_sheet_title:{_sid_sb}"` 那一族動態鍵（`ui/sidebar.py:274`，每本帳本一個）未盤成任何一列，
  只在 §3.5 該列點名它的存在、以及 `infra/cache.py:728` 的全域刷新清不到它。
- **未重數的群組列欄數**：§2.13 的「13 個 key」、§2.16 的「9 個 key」、§2.19 的「12 欄」沒有重數，也不宣稱它們對；§2.15 的「11 個 key」已實測。
- **`ui/tab6_manual.py` 的說明書錯誤（§6 發現 6）屬待施工項**：本盤點未改 `.py`；可直接套用的替換表格全文在 `docs/v2/11_contradictions_resolution.md` §5「待施工的更正」。
- **其他文件仍引舊路徑**：盤點期間另有 8 個產出檔以舊路徑 `inv/DB_INVENTORY.md` 指路（合計約 50 行），且多處引的是舊檔行號；
  這些檔不在本 repo，本盤點不代改。**引用本盤點表時一律引 `docs/v2/10_db_inventory.md`。**

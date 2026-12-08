# 驗收手冊：ui_v2 五頁

本檔寫給要驗收 `ui_v2/` 五頁的人：照哪幾條指令跑、怎樣算有效的一次驗收、哪幾種跑法無效；以及五頁各自「與凍結的 `docs/v2/44_fund_ui_ssot.md` 不同、且已有客戶裁示或總管裁定」的驗收規則。

- 本檔所稱「ui_v2 五頁」指舊的 MKT／HLD／EXP／ALO／SET 實作頁；產品藍圖以 r06 五頁（市場／標的／持有／我的／資料與設定）為準，見 `docs/design/new_ui2_current_target_r06_2026_12_07.md`。
- 根目錄的 `ACCEPTANCE_L1_L4.md` 管的是別的東西，與本檔無關。
- **本檔不載歷史實測數字**（測試總條數、各檔條數、耗時、通過數）。這些數字會漂移，要用請照第二節的指令現場重跑，並把「量測日＋基底 SHA」寫進你自己的 PR 或驗收記錄。需要「現值」而本檔沒有的地方，一律標 **NV**（未驗證）。
- `docs/v2/44_fund_ui_ssot.md` 已凍結，不得加附註；`44` 與實作不同之處，登記在本檔（理由見 7.1）。本檔與 `44` 衝突時，各節已寫明的客戶裁示優先於 `44` 原文，其餘照 `44`。
- 本檔引用的規則條號（`CLAUDE.md` §-1、§-2 等）現位於 `PROJECT_RULES.md` 附錄 A；舊稱照該檔的錨點宣告讀。
- 本檔的節號（第二～十二節、7.1～7.8、8.1～8.5、9.1～9.4、10.1～10.2、12.0～12.8）被程式與測試的註解引用；改節號會讓那些引用失效。

---

## 一、建一個專用 venv

系統 python（`python3`）與系統 pytest 都不能拿來跑 `tests/ui_v2/`，原因見第四節。請另建一個 venv：

```bash
python3 -m venv <venv 路徑>
<venv 路徑>/bin/pip install -r requirements.txt pytest playwright
```

`requirements.txt` 對 streamlit 宣告的範圍是 `>=1.59.1,<1.60.0`，驗收以該範圍內的版本為準（相容性基準見 `PROJECT_RULES.md` 附錄 A §-1.5.1c 00 的 Streamlit 基準）。

瀏覽器不必另外下載，**不要**跑 `playwright install`。把環境變數 `UI_V2_CHROMIUM` 指向本機現成的 Chromium 執行檔：

```bash
export UI_V2_CHROMIUM=<chromium 執行檔路徑>
```

以下指令都在 repo 根目錄執行，`<venv>/bin/python` 指上面建好的 venv 的 python。

---

## 二、基線

### 2.1 `tests/ui_v2/` 全跑

```bash
UI_V2_CHROMIUM=<chromium 執行檔路徑> <venv>/bin/python -m pytest tests/ui_v2/ -q -p no:cacheprovider -rs
```

**怎樣算有效的一次驗收**（三條同時成立）：

1. 結束碼 0，輸出最後一行沒有 failed、error。
2. **沒有任何因環境而來的 skipped**：缺 streamlit、缺 playwright、找不到瀏覽器造成的跳過一律無效（來源見 4.3）。
3. 通過條數等於同一環境下 `--collect-only -q` 收到的條數扣掉有具名理由的測試內跳過（見下方「已知的測試內跳過」）。總條數**不在本檔寫死**，由當次 `--collect-only` 決定。

畫面測試是 `tests/ui_v2/` 裡標了 `slow` 的那一批，單獨列出來數：

```bash
<venv>/bin/python -m pytest tests/ui_v2/ --collect-only -q -m slow -p no:cacheprovider
```

CI 的 slow lane（`.github/workflows/pr-check.yml`）設了 `continue-on-error: true`，它紅了不擋合併，要點進那一條 job 看結果才知道。

**已知的測試內跳過（待確認，非環境跳過）**：`tests/ui_v2/test_hld_live_logic.py` 的 `test_示範模式_同一份去字資料_照舊帶示意字樣` 對 `[empty]`、`[emptyfail]` 兩組參數呼叫 `pytest.skip`（原因字串「空持倉：畫面上沒有數字，示範模式本來就沒有字尾」）。它不是缺 streamlit／playwright 的環境跳過。這種「依參數排除情境」的 skip 算不算違反上面第 2 條，**待協作助手（非作者驗收）確認**；確認前，驗收記錄要把它單獨列出，不得併入「0 skipped」。現行 main 上是否仍是這兩組、是否仍跳過：**NV**。

### 2.2 文件守衛

```bash
<venv>/bin/python -m pytest tests/test_doc_counters.py tests/test_canonical_rule_consistency.py tests/test_constitution_file_refs.py tests/test_retired_exception_ids.py -q -p no:cacheprovider
```

本檔（repo 根目錄的 `.md`）不在 `tests/test_doc_counters.py` 的掃描範圍（它只掃 `docs/v2/` 底下的文件），所以改本檔不會改變守衛的結果或條數，也不需要 `tests/doc_counters_baseline.json` 的項目。其餘守衛只讀 `CLAUDE.md`、`PROJECT_RULES.md`、`*.py` 等，也不讀本檔。**沒有任何測試讀本檔**；本檔被引用的方式只有程式與測試註解裡的節號（見上方檔頭說明）。

### 2.3 改完之後的重跑

任何改動 `ui_v2/` 或 `tests/ui_v2/` 的 PR，交付前用同一個 venv 把 2.1 與 2.2 各重跑一次，把結果寫進 PR（量測日、基底 SHA、通過／跳過／失敗條數）。本檔不另存結果。

---

## 三、正控：確認這套測試真的會紅

一套永遠綠的測試等於沒有測試。驗收時請做一次正控：

1. 把一條斷言改反。例：`tests/ui_v2/test_mkt_logic.py` 的 `test_四狀態的字面值就是SSOT卡片那四個` 裡那一行 `assert logic.STATE_OK == "ok"`，把 `==` 改成 `!=`。行號會漂移，**用內容找那一行**，不要照抄行號：
   ```bash
   grep -n 'assert logic.STATE_OK == "ok"' tests/ui_v2/test_mkt_logic.py
   ```
2. 跑那一檔，預期轉紅：
   ```bash
   <venv>/bin/python -m pytest tests/ui_v2/test_mkt_logic.py -q -p no:cacheprovider
   ```
3. 改回來，確認 `git diff --stat -- tests/ui_v2/test_mkt_logic.py` 沒有輸出。
4. 再跑一次，確認回到綠燈。

---

## 四、無效的跑法

下面兩種跑法**不算驗收**。它們不是「比較慢的正確跑法」，是根本沒跑到畫面測試。

### 4.1 系統 pytest（例如 uv tool 裝的獨立 pytest）

它自己的 python 裡沒有 streamlit、playwright，可能連 `requests` 都沒有。兩種結果都無效：

- 不加 `--noconftest`：載入 `tests/conftest.py` 時 `ImportError`，整批沒開跑。
- 加了 `--noconftest`：最危險。**結束碼 0、畫面上一片綠點**，但畫面測試一條都沒跑到。

跳過不會讓結束碼變成非 0，只看結束碼或只看綠點的人會把「沒跑」讀成「全過」。

### 4.2 `python3 -m pytest`

系統 python 若沒有裝 pytest，直接回 `No module named pytest`，一條都沒跑。

### 4.3 為什麼這些跑法無效

- 畫面測試要 streamlit 與 playwright；系統環境兩者都沒有。
- 找不到 streamlit 時，skip 有兩個來源：(a) `tests/ui_v2/*_page.py` 檔頭的模組層 `pytest.importorskip("streamlit", ...)`，整檔跳過；(b) `tests/ui_v2/test_ui_v2_lane_guards.py` 的 `_need_streamlit()`（呼叫同一個 `importorskip`），由標 slow 的測試呼叫。兩者都不分本機或 CI。
- `tests/ui_v2/_ui_v2_chromium.py` 只管 playwright 與瀏覽器：本機（環境變數 `CI` 不是 `true`）找不到時 **skip**，CI（`CI=true`）上則 fail。
- **判斷一次跑法有沒有效**：看輸出最後一行與 `-rs` 列出的 skipped 原因，套用 2.1 的三條。出現任何環境跳過，或通過條數對不上當次 `--collect-only`，就不是有效的驗收。

---

## 五、五頁對照表

| 頁名 | 代號 | ui_v2 進入點 | HTML 原型檔 | 畫面測試檔 |
|---|---|---|---|---|
| 市場總覽 | MKT | `ui_v2/app_mkt_live.py` | `docs/v2/prototype/ui_prototype_today.html` | `tests/ui_v2/test_mkt_live_page.py` |
| 持倉體檢 | HLD | `ui_v2/app_hld_live.py` | `docs/v2/prototype/ui_prototype_hld.html` | `tests/ui_v2/test_hld_live_page.py` |
| 標的探索 | EXP | `ui_v2/app_exp_live.py` | `docs/v2/prototype/ui_prototype_exp.html` | `tests/ui_v2/test_exp_live_page.py` |
| 資產配置 | ALO | `ui_v2/app_alo_live.py` | `docs/v2/prototype/ui_prototype_alo.html` | `tests/ui_v2/test_alo_live_page.py` |
| 設定與診斷 | SET | `ui_v2/app_set_live.py` | `docs/v2/prototype/ui_prototype_set.html` | `tests/ui_v2/test_set_live_page.py` |

- 五頁只有正式入口（`app_<代號小寫>_live.py`）；原先的示範入口 `app_<代號小寫>.py` 已於 `1cdaaa9e`（A5-p4）退役，不再驗收。
- ⚠️ **市場總覽的原型檔是 `ui_prototype_today.html`，不是 `ui_prototype_mkt.html`**（後者不存在；前者頁面標題是「今天頁線框原型」）。市場總覽頁的程式與測試註解引用的線框是文字版 `docs/v2/47_fund_wireframe_mkt.md`；兩份都可以對。
- 各頁的規格以 `docs/v2/44_fund_ui_ssot.md` 為準；原型與 `44` 不一致時照 `44`；本檔各節登記的偏離除外。
- 各頁啟動：`<venv>/bin/streamlit run ui_v2/app_<代號小寫>_live.py`（進入點檔案的 docstring 第一行寫的就是這一條指令）。
- 每頁的邏輯測試在 `tests/ui_v2/` 同目錄的 `test_<代號小寫>_*logic.py`。
- 配息頻率對照表：見 `docs/v2/49_data_integration_plan.md` §6.1 Q6 下的「配息頻率對照表（客戶 2026-09-26 定案）」。左欄寫法為推測、未實測（repo 內沒有 MoneyDJ「配息頻率」欄的真實樣本），每季回查一次並補表。

---

## 六、維護規則

1. **每次驗收，把量測日與基底 SHA 一起寫下**（寫「量測日 YYYY-MM-DD，基底 `<SHA>`」；不要寫「目前」「現在」「HEAD」這種會移動的字）。本檔不存實測數字；若某一節確實要引用一個實測值，必須同時帶量測日與 SHA，並在下次改該節時重跑或改標 NV。
2. 驗收條數變少時，先查是不是有人把測試刪了或標成 skip，再解釋；不要只改數字讓它對上。
3. 本檔不得帶進禁用詞、工作階段識別碼或模型名。改完用下面兩條自檢確認。
4. 被取代的舊規則直接改成現行寫法，不在本檔留劃線或舊值（舊文字在 Git 歷史查）。

### 本檔自身的兩條檢查

禁用詞共 8 個。為了不讓本檔自己命中，詞表用 Unicode 跳脫碼寫，不寫字面：

⚠️ **2026-10-15 客戶裁示 Phase 1.5（A+ 修正版；決策者：客戶）**：詞表後四個（`W[4]`～`W[7]`，方向詞）**不是永久禁詞**——方向性判斷改為「目前 B 線 v1 尚未授權」的現況，日後經正式規格核准、證據足夠、新鮮度與出處合格可以實作（`docs/v2/44_fund_ui_ssot.md` 第七節第三小節之四）。前四個（`W[0]`～`W[3]`）照舊是禁詞。**本檔的自身檢查照舊掃八個**：本檔是驗收手冊、不輸出方向性內容，八個一起掃不影響判讀，也與交接本第 7 節同一份詞表不分岔。B 線五頁畫面的方向詞掃描，意義改為現況守衛（「目前沒有未授權方向性輸出」，不是永久封死）：測試名為 `test_現況守衛_目前B線v1沒有未授權方向性輸出_…` 的一批、以及其他呼叫 `scan_forbidden` 驗同樣斷言的測試，名稱或斷言訊息裡若還寫「禁詞」，讀作現況守衛。清單以現場 `git grep -n scan_forbidden -- tests` 為準（本檔不存計數）。

```bash
python3 -c "import sys;W=['\u4e00\u9375','\u6700\u4f73','\u63a8\u85a6','\u6700\u9069','\u8cb7\u9032','\u8ce3\u51fa','\u52a0\u78bc','\u6e1b\u78bc'];t=open(sys.argv[1],encoding='utf-8').read();print(sum(t.count(w) for w in W))" ACCEPTANCE.md
```

預期輸出 0。

正控（確認這條指令會命中）：拿同一份詞表在你自己的暫存目錄（下面寫成 `<暫存目錄>`，不要用共用的 `/tmp`）產生一個含禁用詞的檔，用同一條指令掃它，做完刪掉：

```bash
python3 -c "W=['\u4e00\u9375','\u6700\u4f73','\u63a8\u85a6','\u6700\u9069','\u8cb7\u9032','\u8ce3\u51fa','\u52a0\u78bc','\u6e1b\u78bc'];open('<暫存目錄>/acc_ctl.txt','w',encoding='utf-8').write('x'.join(W))"
python3 -c "import sys;W=['\u4e00\u9375','\u6700\u4f73','\u63a8\u85a6','\u6700\u9069','\u8cb7\u9032','\u8ce3\u51fa','\u52a0\u78bc','\u6e1b\u78bc'];t=open(sys.argv[1],encoding='utf-8').read();print(sum(t.count(w) for w in W))" <暫存目錄>/acc_ctl.txt
rm <暫存目錄>/acc_ctl.txt
```

識別碼：

```bash
grep -cE 'session_[0-9A-Za-z]{16,}|claude\.ai/code/session' ACCEPTANCE.md
grep -ciE 'O[p]us|S[o]nnet|H[a]iku' ACCEPTANCE.md   # 模型名，不分大小寫
```

兩條預期都是 0。正控：把一個假的識別碼（`session_` 後接 16 個以上英數字）與一個全小寫的模型名寫進 `<暫存目錄>` 的暫存檔，用同樣兩條指令掃它，兩條都應該命中；做完刪掉。正控字串現編，**不寫進本檔**（否則本檔自己會命中）。

**這兩條是本檔自己的手動檢查，不是 CI 守衛**（`tests/` 與 `.github/` 沒有任何守衛在掃本檔的禁用詞）。任何非 0 都是真的帶進了禁用詞或識別碼，要修文件；不要為了閃避檢查改寫引用的規格原詞——引用凍結規格的欄位術語時，用不含禁用詞的寫法指稱它（見 8.4）。

---

## 七、失敗訊息遮蔽規則（客戶 2026-09-26 裁示 Q13）

本節是**實作的驗收規則**，不是動工授權（`CLAUDE.md` §-1）。出處：`docs/v2/49_data_integration_plan.md` §4.9（風險）與 §6.1 Q13（裁示與附帶條件）。

### 7.1 為什麼寫在本檔、不寫進 `44`

`docs/v2/44_fund_ui_ssot.md` 已凍結，不得加附註。`44` 的 `fetch_log` 表（§4.5）規定 `message`「存來源回傳的原始字串，不換成安撫語句，也不截斷」，而原始字串可能帶 API 金鑰或代理帳密（見 7.6）。客戶裁示：**遮蔽規則的落點改為實作時寫進本檔**。本節就是那個落點；`44` 一個字都沒有動。

讀法：本節只在「原文」這一條上加一道**替換**，其餘仍照 `44`：不改寫、不換成安撫語句、不截斷。

### 7.2 遮蔽對象：已知 secrets 的值

只遮**值**，不遮鍵名。下表是已知讀點的**分類敘述，不是窮舉**（查法與沒查到的形態見 7.7）。「路徑＋符號」指讀取該值的位置；**本表不寫任何值**。

讀點清單由 `7f564aa`（2026-09-26）靜態讀碼判定；表中每一個「路徑＋符號」在 `bd63726c`（2026-12-08）仍存在，已用字串比對核對過（只證明路徑與符號還在，不是行為驗證）。後續新增的讀點不在表內：**NV**。

**甲、App（Streamlit）執行期會讀到的憑證 —— 一律遮蔽**

| 鍵名 | 遮哪些值 | 讀取位置（路徑＋符號） |
|---|---|---|
| `FRED_API_KEY` | 整個值 | `app.py::_load_keys`（鏡射到環境變數）；`ui/views/page_01_macro.py::render_market_overview` 讀環境變數（同檔 `_load_everything` 讀的是 `FINMIND_TOKEN`）；`mcp_server/tools_macro.py::build_macro_snapshot` |
| `FINMIND_TOKEN` | 整個值 | `ui/helpers/macro/ndc.py::_fetch_ndc_score`；`ui/tab1_macro.py::_render_top_card_grid`；`ui/tab1_macro_longterm.py::render_long_term_section`；`ui/tab5_data_guard.py::render_data_guard_tab`；`ui/views/page_01_macro.py::_load_everything` |
| `ALPHAVANTAGE_API_KEY` | 整個值 | `repositories/fund/sources.py::_src_alphavantage_nav` |
| `GEMINI_API_KEY`、`GEMINI_API_KEYS`（逗號分隔多把）、`GEMINI_API_KEY_1`～`GEMINI_API_KEY_10` | 每一把各自的值（`GEMINI_API_KEYS` 拆開後逐把） | `app.py::_load_keys`；`services/ai_service.py::get_gemini_keys` |
| `ANTHROPIC_API_KEY`、`OPENAI_API_KEY` | 整個值 | `app.py::_load_keys`；`infra/llm.py::call_llm` |
| `PROXY_URL` | 網址裡的**帳號**與**密碼**兩段（`http://帳號:密碼@主機:埠` 的 userinfo）；主機與埠不遮 | `infra/proxy.py::get_proxy_config` |
| `[proxy]` 區段 | `username`、`password` 兩個值；`endpoint` 不遮 | `infra/proxy.py::get_proxy_config`（`PROXY_URL` 不存在時的舊格式） |
| `[google_service_account]`（TOML 表格或 JSON 字串兩種寫法都收） | `private_key`、`private_key_id` | `repositories/pool_repository.py::_sa_present`；`services/nav_history_gs.py::status`、`services/nav_history_gs.py::_sa_to_dict`；`services/macro/weights_store.py::_gs_enabled`；`ui/helpers/io/oauth_state.py` 模組層的 `_gsa_secret`；`repositories/policy/_helpers.py::get_gspread_client` |
| `[google_oauth]` 區段，以及同形的 `st.session_state["custom_oauth_cfg"]` | `client_secret` | `ui/helpers/io/oauth_state.py::_resolve_oauth_cfg` |
| OAuth 執行期權杖（不在 secrets 檔，登入後才有） | `access_token`、`refresh_token`、`id_token` | 產生：`infra/oauth.py::exchange_code_for_tokens`、`infra/oauth.py::refresh_access_token`；存放：`st.session_state["gsheet_tokens"]`（`ui/helpers/io/oauth_state.py` 讀寫） |
| `SETTINGS_SHEET_ID`（設定與取數紀錄試算表的 ID；決策者：總管自決，客戶核准） | 整個值 | `repositories/settings_sheet_repository.py::settings_sheet_id`；遮蔽鍵表 `services/v2_tables/masking.py::MASKED_WHOLE_VALUE_KEYS`。理由：`docs/v2/50_settings_sheet_design.md` 第 2 節定案這一本的 ID 只放 secret、不寫進 repo（repo 公開，寫出 ID 等於公開客戶會被寫入的那本試算表位址）；它與下方丙類其餘五個試算表 ID 的處置刻意不同 |

**乙、推播與發佈用的憑證 —— 一律遮蔽**

| 鍵名 | 讀取位置（路徑＋符號） |
|---|---|
| `LINE_CHANNEL_TOKEN`、`LINE_CHANNEL_ACCESS_TOKEN` | **App 執行期**：`ui/tab_manage.py::_sec_notify`（經 `infra/line_push.py::_resolve`，判斷 LINE 是否已設定）；推播時：`infra/line_push.py::_post_messages`（經同檔 `_resolve`） |
| `GITHUB_TOKEN` | `infra/asset_publish.py::publish_asset`（經同檔 `_resolve`） |

**乙之二、只在排程腳本讀的憑證 —— 同樣遮蔽（它們若進入同一支遮蔽函式的輸入，也要被遮）**

| 鍵名 | 讀取位置（路徑＋符號） |
|---|---|
| `GOOGLE_SERVICE_ACCOUNT_JSON`、`GSPREAD_SA_JSON`（服務帳戶 JSON 字串；遮其中 `private_key`、`private_key_id`） | `scripts/fetch_nav_cache.py::_codes_from_sheet` |
| `PROXY_URL`（環境變數版） | `scripts/fetch_nav_cache.py` 模組層的 `_PROXY_URL` |

**丙、讀到了、但本規則不遮的值（處置在本檔定案，不另送客戶）**

| 鍵名 | 處置 |
|---|---|
| `POLICY_SHEET_ID`、`NAV_SHEET_ID`、`POOL_SHEET_ID`、`macro_weights_sheet_id`、`SHEET_ID` | **不遮**（決策者：總管自決，客戶核准）。理由：它們不是憑證，沒有被分享的人拿到 ID 也打不開；`49` §4.1 要求設定頁顯示「目前讀的是哪一本」，遮掉就無法除錯。⚠️ **不遮的範圍只到這五個鍵名，不是「試算表 ID 一律不遮」**：`SETTINGS_SHEET_ID` 列在甲表遮蔽。日後新增的試算表 ID 鍵，不得援引本列預設為不遮，要逐鍵決定。 |
| `google_service_account.client_email`、`client_id`；`google_oauth.client_id`、`redirect_uri` | **不遮**。理由：這些不是憑證；「權限不足」時使用者要知道該把試算表分享給哪一個服務帳戶信箱，遮掉 `client_email` 就給不出這個指引。 |
| `WATCH_CSV_URL` | **不在 Q13 射程內，不送客戶。** 讀值的是 `scripts/watchlist_push.py::main` 與 `scripts/weekly_switch_notify.py::_read_watchlist`（`scripts/dividend_calendar_notify.py` 經匯入後者使用；值由 `.github/workflows/` 的工作流程注入環境變數）；`ui/tab_manage.py` 的命中只在註解與說明字串裡，不讀值。App 執行期不讀它，它也不經過 `fetch_log` 與 ui_v2 的畫面——Q13 管的是寫進 `fetch_log` 與上畫面的失敗訊息，碰不到它。⚠️ 若日後 App 或 ui_v2 開始讀它，性質接近憑證（公開 CSV 連結，知道網址就讀得到），屆時改列甲類遮蔽。 |
| `LINE_USER_ID`、`GITHUB_REPOSITORY`、`NAV_GATE0_MODE`、`NAV_CODES`、`US_STOCK_IDS`、`FUND_DB`、`GOOGLE_APPLICATION_CREDENTIALS`（檔案路徑）、`CHROMIUM_EXECUTABLE_PATH`、`GITHUB_STEP_SUMMARY` | 不遮：設定值或路徑，不是可單獨拿去呼叫服務的憑證。 |

### 7.3 替換記號與替換規則

- **固定記號**：`‹已遮蔽›`（前後是單書名號 U+2039、U+203A，中間三個字）。一個秘密值被換成**一個**記號，不論原值多長。
- **其餘字元逐字保留**：不刪、不改寫、不截斷、不調整空白與換行。遮蔽前後，只有秘密值那幾段字元不同。
- **每一次出現都換**：同一個值在訊息裡出現幾次，就換幾次。
- **要一併遮的寫法**（同一個值在錯誤訊息裡常以別的形態出現）：
  1. 原值；
  2. 網址百分比編碼後的值（`urllib.parse.quote(值, safe="")` 與 `quote_plus(值)` 兩種）——金鑰進了查詢字串，例外訊息印的是編碼後的網址；
  3. 換行等字元被跳脫後的寫法：**凡秘密值皆遮**（不只服務帳戶 `private_key`），含只跳脫換行的寫法，以及「`\n`、`\r`、`\t` 一起跳脫」的寫法（`\r\n` 結尾的私鑰會出現這種形態；JSON 字串內的私鑰就是這個形態）；
  4. **Python repr 形態**：`repr(值)` 去掉頭尾引號的內容，以及「強制以單引號定界」的 repr 內容（值只含 `'` 時 Python 改用雙引號、不跳脫 `'`；別處以單引號定界時寫成 `\'`）。理由：值含反斜線、引號、`\t` `\r` `\n`、不可印字元（如 `\x7f`）時，經 `repr(值)`、list／tuple 字串化（`str([值])`）、多參數例外（`str(Exception(值, 1))`）帶進訊息就與原值不同。實證：`repositories/settings_sheet_repository.py::_check_header`、`repositories/policy_supplement_repository.py::_check_header` 的訊息 `試算表 {header}` 是 list repr，整句遮蔽前會漏出；
  5. **JSON 字串內容**：`json.dumps(值)` 去掉頭尾引號（預設 `ensure_ascii=True`：反斜線與 `"` 加跳脫，`\x7f` 與非 ASCII 寫成 `\uXXXX`）。
- **仍遮不到的已知形態（本組推導、非窮舉、未經第二組驗證）**：repr 再套一層 repr（反斜線再加倍）；`json.dumps(值, ensure_ascii=False)`（值含非 ASCII 時與上列第 5 點不同）；`ascii(值)` 與 f-string `!a`（含其 list 形態）：值含 U+0080～U+00FF 字元時寫成 `\xNN`、含 BMP 以外字元時寫成 `\UXXXXXXXX`，第 4、5 點都對不上（紅隊以替身在四頁重現，grep 未找到正式路徑產生此形態）；`requote_uri` 等只部分百分比編碼的網址；網址解析失敗、或以別的切法才出現的帳密片段；bytes 的 repr（`b'…'`）；秘密值被截斷或折行；base64 與 HTTP Basic 授權標頭。（強制以雙引號定界的 repr 經 Python repr 不可達：repr 只在字串含 `'` 且不含 `"` 時才用雙引號定界；其他語言或函式庫自行以雙引號跳脫的寫法不在此推論內。）客戶 2026-10-09 裁示：正式路徑未發現可達前不動。
- **非字串型秘密值不遮**：`services/v2_tables/masking.py::secret_values` 只收 `str`。TOML 裡寫成數值的秘密（例如 `[proxy] password = 98765432101`）經 `tomllib` 讀成 `int`，`secret_values` 回空清單，訊息裡的那串數字原樣保留。只登記，不改程式。
- **由長到短替換**：多個秘密值互為子字串時，先換長的，避免短的先換掉一半、長的就對不上。
- **空值不參與**：鍵存在但值為空字串的，不拿去替換（否則會在每個字元之間插記號）。
- **比對大小寫敏感、完全相同才換**：不做模糊比對，不猜「看起來像金鑰的字串」。沒有列在 7.2 的值，本規則不處理。
- **遮蔽只在寫出點做一次**：寫進 `fetch_log.message` 之前、送上畫面之前。畫面與 `fetch_log` 用**同一份**遮蔽後的字串，不各自遮。

### 7.4 「已遮蔽」要同時進 `fetch_log` 與畫面

- **`fetch_log`**：`message` 欄存**遮蔽後**的字串，記號 `‹已遮蔽›` 本身就留在字串裡。這樣不必在 `44` 的七個欄位之外另加一欄，也保住 `44` §4.5 `fetch_log` 的表判準：把 `message` 與 `SET-2` 畫面上顯示的字串逐字比對，兩者相同。
- **畫面**：`SET-2`（來源健康卡，顯示各層級最近一次的 `message`）與 `SET-6`（取數紀錄，顯示 `fetch_log` 全欄，含 `message`）兩處都顯示同一份字串（含記號），並在訊息**旁邊**（不是訊息字串裡面）加一行註記「已遮蔽憑證」。只有字串裡確實含記號時才加；沒有遮任何東西時不加。
- 沒有秘密值出現的訊息，遮蔽前後逐字相同，也不出現記號與註記。

**7.4-a　延伸到市場總覽（MKT）的正式入口**（決策者：客戶（核准正式入口文字線框草稿第 2 處）／AI 總管（延伸射程））

同一條規則也套用到市場總覽正式入口 `ui_v2/app_mkt_live.py` 的下列區塊：

| 區塊 | 顯示位置 | 註記位置 |
|---|---|---|
| `MKT-1` 風險情緒卡 | 主值 `系統錯誤` 那一格：`⛔ 取數失敗：<遮蔽後的訊息>` | 同一格的**下一行**，灰色小字「已遮蔽憑證」 |
| `MKT-2` 景氣位置卡 | 同上 | 同上 |
| `MKT-3` 資金與匯率卡 | 同上 | 同上 |

- `MKT-0`（結論燈只寫卡名與狀態字面值）、`MKT-4`～`MKT-7` 不顯示失敗訊息原文，所以不在射程內。
- 寫出點：`ui_v2/mkt/source.py::load_live` 在交給頁面之前遮一次（秘密值在這一層從 `st.secrets`、環境變數與登入權杖讀出）；遮蔽函式是 `services/v2_tables/masking.py::mask_message`（L2，不讀秘密、不 import streamlit）。
- MKT 這一條是否已有 `fetch_log` 寫出點：**NV**；若有，`fetch_log.message` 必須與畫面用同一份遮蔽後的字串。

**7.4-a 續　射程補含持倉體檢（HLD）的正式入口**（決策者：AI 總管（延伸射程））

持倉體檢正式入口 `ui_v2/app_hld_live.py` 同樣把失敗訊息原文印上畫面，一併套用 7.3 的遮蔽規則。

- **畫面上印原文的地方**：`ui_v2/hld/logic.py` 以「⛔ 取數失敗：<訊息原文>」模板寫出的各處（表層級、逐檔、設定讀取失敗），以及入口層例外的整頁錯誤畫面（`ui_v2/hld/page.py::_render_live_error`）。
- **寫出點**：
  - `ui_v2/hld/source.py::load_live`：持倉讀表失敗（`holding_error`）、設定讀表失敗（`settings_error`）在本層以 `alo_holdings.masker(秘密值)` 遮過再交出；
  - `ui_v2/hld/live.py::assemble_live_load`：逐檔淨值取數失敗（放進 `fund_errors["nav"]` 的那幾筆）與部分分頁讀不到（`skipped_tabs` → `errors["holding"]`）由本函式以同一個 `mask` 遮；
  - `ui_v2/hld/source.py::mask_error`：整頁錯誤畫面的例外型別名與訊息，經 `page.render(mask_error=...)` 遮過才上畫面。
  - 秘密值來源與 alo 相同（`masking.secret_values`：`st.secrets`、環境變數、`gsheet_tokens`、`custom_oauth_cfg`）。
- ⚠️ **與 7.4 第二點的差距（據實登記）**：7.4 要求訊息含記號時在**旁邊**加一行「已遮蔽憑證」；hld 正式版沒有這一行（`ui_v2/hld/` 底下沒有該字串）。加這一行屬新增畫面元素，客戶 2026-10-09 裁示維持待辦，待另送客戶。現行 main 是否仍如此：**NV**。
- 驗收：`tests/ui_v2/test_hld_source.py` 的 `test_持倉與設定讀取失敗_各進對應錯誤_訊息經遮蔽`、`test_淨值取數失敗訊息經遮蔽`、`test_mask_error遮掉秘密值`、`test_正式入口_讀取拋例外_畫錯誤畫面_秘密值經遮蔽_不是示範模式`、`test_秘密值來源_st_secrets以外三處也收進遮蔽`；`tests/ui_v2/test_hld_live_assemble.py::test_T4a_某檔取數失敗_fund_errors放遮蔽後的原文_端到端全頁印出同一句且不含原文`。

### 7.5 驗收：實作時必須有的測試

以下每一條都是要寫出來、且要在 CI 跑的測試。它們**不打外部網路**：需要真實例外字串的，一律連本機迴路位址（`127.0.0.1`）。

| # | 測試 | 輸入 | 通過條件 |
|---|---|---|---|
| M1 | 含金鑰的網址，連線失敗的例外字串 | 對本機一個沒有在聽的埠發請求，查詢字串帶一把假金鑰（當作 `FRED_API_KEY` 的值），取 `str(例外)` | 遮蔽後不含假金鑰；含 `‹已遮蔽›`；把記號換回假金鑰後與原字串逐字相同 |
| M2 | 407 代理驗證失敗 | 在本機起一個一律回 407 的假代理，`PROXY_URL` 帶假帳號與假密碼，經它發 HTTPS 請求（查詢字串帶假金鑰），取 `str(例外)` | 遮蔽後不含假密碼、假帳號、假金鑰；其餘字元逐字保留 |
| M3 | 代理帳密直接出現在訊息裡 | 一段含完整 `PROXY_URL` 的字串（含帳密的原值與百分比編碼兩種） | 帳號、密碼兩段都被換掉；主機與埠保留 |
| M4 | 金鑰以百分比編碼出現 | 假金鑰含 `+`、`/`、`=` 等字元，以 `quote` 與 `quote_plus` 各編一次後放進訊息 | 兩種編碼形態都被換掉 |
| M5 | 服務帳戶私鑰 | 訊息含假 `private_key`（真實換行版與反斜線加 n 版）與假 `private_key_id` | 三者都被換掉 |
| M6 | OAuth 敏感欄 | 訊息含假 `client_secret`、`access_token`、`refresh_token` | 都被換掉；`client_id`、`redirect_uri` 保留（依 7.2 丙） |
| M7 | 沒有秘密值的訊息 | 一段不含任何 7.2 值的錯誤字串（含全形字、換行、很長） | 輸出與輸入逐字相同；不出現記號；畫面不出現「已遮蔽憑證」 |
| M8 | 空值 | 某鍵存在但值為空字串 | 輸出與輸入逐字相同 |
| M9 | 互為子字串 | 兩把假金鑰，一把是另一把的前綴 | 長的整段被換成一個記號，不殘留尾巴 |
| M10 | 多次出現 | 同一把假金鑰在訊息裡出現三次 | 三次都被換掉 |
| M11 | `fetch_log` 與畫面逐字相同 | 以 M1 的例外走完「寫 `fetch_log` → `SET-2` 顯示」與「寫 `fetch_log` → `SET-6` 顯示」兩條路 | 兩處畫面上的訊息字串都與 `fetch_log.message` 逐字相同，且都含 `‹已遮蔽›`；兩處訊息旁都出現「已遮蔽憑證」 |
| M12 | 突變（正控） | 把遮蔽函式換成「原樣回傳」 | M1～M6、M9～M11 必須轉紅。沒有轉紅就代表測試沒有守到東西 |

**7.5-a　測試落點**

| # | 在哪裡 |
|---|---|
| M1～M10 | `tests/test_v2_tables_masking.py`（fast lane；M1、M2 只連 `127.0.0.1`，M2 是本機起的回 407 假代理） |
| M11 | MKT 版：`tests/ui_v2/test_mkt_live_page.py::test_M11_MKT版_畫面上的訊息與遮蔽後字串逐字相同_下一行加註`；SET 版：`tests/ui_v2/test_set_live_page.py::test_M11_SET版_取數失敗訊息與fetch_log逐字相同_SET2與SET6下一行加註` |
| M12 | 突變腳本（把 `mask_message` 換成原樣回傳，再跑 `test_v2_tables_masking.py`、`test_mkt_source.py`、`test_mkt_live_page.py`）；**不是常駐測試**，每次驗收照上述做一次 |
| 鍵名表比對範本 | `tests/test_v2_tables_masking.py::test_兩張範本的每個鍵都落在遮或不遮的表裡` |

- 假金鑰、假帳密一律在測試裡**現場隨機產生**，不寫死成固定字串，也不寫進任何文件（`CLAUDE.md` §-2.A 第 8 款）。
- M1、M2 要放行本機迴路位址；`49` §4.7 第 3 點的網路阻斷 fixture 同樣要放行 loopback。

### 7.6 實測：金鑰確實會出現在例外字串裡

量測條件：基底 `7f564aa`、2026-09-26；requests 2.34.2、urllib3 2.8.0，驗收用 venv；只連本機迴路位址。這是**該套件版本下**的觀察，不隨本檔更新；現行版本重測：**NV**。

| 情境 | 例外型別 | 假金鑰在 `str(例外)` 裡 | 假代理密碼在 `str(例外)` 裡 |
|---|---|---|---|
| 對本機沒在聽的埠發請求，查詢字串帶假金鑰 | `ConnectionError` | **在**（例外字串含 `...?api_key=<假金鑰>`） | 不適用 |
| 經回 407 的本機假代理發 HTTPS 請求 | `ProxyError` | **在** | **不在** |
| 經同一個假代理發 HTTP 請求 | 沒有例外，回應狀態 407 | 回應物件的 `url` 屬性含假金鑰 | 不適用 |

- `infra/proxy.py::fetch_url` 在其他錯誤分支直接印例外物件，而例外字串帶完整查詢字串；金鑰外洩路徑成立。
- 代理密碼在這一版套件、這一種情境下不會出現在例外字串，但這**不是**不遮的理由：別的套件版本、別的錯誤路徑（例如自己組字串把代理網址印出來）仍可能帶出來，所以 7.2 照樣遮。
- 另一個已知的外洩形態（讀程式碼看到、**未實測**）：`infra/oauth.py::exchange_code_for_tokens` 在回應缺 `access_token` 時把整個回應內容放進例外訊息。

### 7.7 7.2 是怎麼查的、查不到什麼

在 `7f564aa` 上用兩條指令列出 `*.py`（不含 `tests/`）裡的讀點，再逐一讀上下文判定：

```bash
git grep -nE 'st\.secrets|os\.environ|os\.getenv|get_secret\(|_secret\(' <SHA> -- '*.py' ':!tests/**'
git grep -nE '_resolve\("[A-Z_]+"' <SHA> -- '*.py'
```

- 第一條在 `7f564aa` 上命中 142 行、39 檔；**正控**：`infra/proxy.py::get_proxy_config` 讀 `PROXY_URL` 的那幾行在命中裡。
- 第二條補第一條抓不到的間接讀法：`LINE_*` 與 `GITHUB_TOKEN` 是經 `_resolve` 讀的，第一條的字表不含它們的鍵名。第二條在 `7f564aa` 上命中 7 行，其中 3 行在 `ui/tab_manage.py`（它以別名 `_line_resolve` 匯入，字串照樣含 `_resolve("`），所以 LINE 憑證在 App 執行期就會被讀（乙表第一列）。
- 另有兩類是**讀程式碼補上、不是指令掃出來的**：`GEMINI_API_KEY_1`～`_10`（鍵名由 f-string 組出）、`[proxy]` 區段的 `username`／`password`（以下標讀取）。
- **查不到的形態**（誠實揭露）：鍵名由變數動態組出、經別的包裝函式轉手、或在 `tests/` 以外但不是 `.py` 的檔（例如工作流程 YAML 注入的環境變數）讀取的，這兩條指令都掃不到。**「7.2 就是全部」這句話沒有查證，也不宣稱。**
- 實作時遮蔽函式的輸入**不應**是一份寫死的鍵名表，而應在執行期從 secrets 與環境變數讀出這些鍵的**值**；鍵名表本身要有一條測試比對 `secrets.toml.example` 與 `.streamlit/secrets.toml.example` 的鍵，範本多了新鍵而表沒跟上就紅（落點見 7.5-a 最後一列）。

### 7.8 已知限制：秘密值很短時會連帶遮到一般字元（只登記，不改程式）

- 7.3 規定「完全相同才換」，所以遮蔽函式（`services/v2_tables/masking.py::mask_message`）把訊息裡**每一段**與秘密值相同的字元都換成記號，不看它在訊息裡是不是真的是那把金鑰。
- 秘密值很短時（例如代理帳號只有幾個字、或剛好是常見英文字），訊息裡碰巧出現同樣的一般字元也會被換掉——錯誤類型、主機名、狀態碼裡的片段可能因此變成 `‹已遮蔽›`，除錯資訊變少。
- 方向上是**多遮不漏遮**（不會外洩），代價是可讀性。若要處理（例如只在查詢字串、網址 userinfo 等位置比對，或對過短的值另訂規則），屬規則變更，要先改本節 7.3 再改程式。

⚠️ **本節（第七節）由文件組單組產出，未經第二組獨立複驗**（`CLAUDE.md` §-2 規則 6）。7.6 的實測是本組自己跑的；7.2 的分類是本組讀程式碼判定的。

---

## 八、資產配置頁讀表：推定值與已知差異

本節是**讀表程式的驗收規則**，不是動工授權（`CLAUDE.md` §-1）。程式：`repositories/policy_supplement_repository.py`（L1）、`services/v2_tables/alo_holdings.py`（L2）。寫在本檔而不寫進 `44` 的理由同 7.1。

**出處逐項分開標註**（交接本＝`docs/handover_2026_09_26_latest.md` 在分支 `docs/handover-latest` 的 `885b71a` 版，行號在該 SHA 上核對；逐位元組保存於 main：`docs/evidence/branch_archive/docs-handover-latest/885b71a_handover_2026_09_26_latest.md`，行號不變）：

| 項目 | 性質 | 出處 |
|---|---|---|
| 最後核對日換成當日 12:00 台灣時間 | **客戶裁示**（R1＝B，2026-09-27） | 交接本 :38；scratchpad 規格 `alo_sheet_tabs_spec.md` 6.2 節 R1 |
| DIRECT 列照讀；這三欄不寫入；警示字樣「DIRECT 列暫不支援，該筆不計入配置」 | **客戶裁示**（U9，2026-09-27） | 交接本 :129～:134（U9 原文只寫「這三欄」，沒有列出欄名） |
| 「這三欄」所指為 `policy` 的 `issuer`、`ccy`、`opened_on`（`44` 4.4 沒有給 `DIRECT` 值的三欄） | **規格組讀法**，已由 `49` 2.2 節客戶裁示 U9 與 6.1 Q4 更正 | scratchpad 規格 `alo_sheet_tabs_spec.md` 2.2 節；`49` 2.2 節 U9、6.1 Q4（repo 內查得到） |
| `44` HLD-5「直接持有」與 ALO 的 DIRECT 列不是同一件事、不可混用 | **客戶裁示紀錄**（U9） | 交接本 :133 |
| 「DIRECT 列」兩種都算：`_保單資料` 的 DIRECT 列＋保單分頁 `policy_id` 為 DIRECT 的持倉列 | **R2 總管裁定** | 交接本 :42 |
| DIRECT 不進 `ALO-2` 的分子與分母 | **R2 總管裁定** | 交接本 :42（原文「不計入 ALO-2」） |
| 判斷 DIRECT 大小寫敏感：只有去掉前後空白後恰為 `DIRECT` 才算，`direct`、`Direct` 當一般保單編號 | **第 2 輪總管裁定 8**（與 R2 分開） | alo 讀表第 2 輪總管派工單（不在交接本）；測試 `test_裁定8_` 開頭 |
| `44` 4.4「`DIRECT` 這一列固定存在」那條表判準暫停驗收 | **總管依 R2 推導**（規格 6.2 R2 建議方案 (1)；規格原文用詞屬本檔禁用詞，此處改寫） | 交接本 :42 的 R2 原文只寫「把『DIRECT 列暫不開放、不計入 ALO-2』這兩處與 44 的差異寫進 ACCEPTANCE」，沒有逐字寫「暫停驗收」；「暫停驗收」出自規格 6.2 R2 建議方案 (1)；交接本 :95 另登記「U9 與 44 第 4.4 節衝突，待 44 解凍時處理」 |
| DIRECT 持倉不產生 `holding` 列 | **總管暫定**（2026-09-27 第 2 輪，**不是客戶裁示**） | 見 8.3 |

⚠️ 上表凡寫 scratchpad 規格 `alo_sheet_tabs_spec.md` 的格子，**repo 內查不到那份檔案**（它是總管工作區草稿，不在任何分支上），repo 內無法查證。repo 內查得到的出處是：`49` 本身、`44`、交接本分支 `docs/handover-latest` 的 `885b71a` 版（保存於 main，路徑見上）。

### 8.1 R1：最後核對日換算時刻為推定（12:00 台灣時間），非真實對帳時刻

- `44` 4.1 規定 `holding.last_synced_at` 是**時間**（世界協調時間），而客戶在 `_持倉補充` 手填的是**日期**（U5「核對日」）。
- 讀表時把 `最後核對日` 換成**當日 12:00 台灣時間**，存 `YYYY-MM-DDT04:00:00Z`（例：填 `2001-02-03` → 存 `2001-02-03T04:00:00Z`）。
- **最後核對日換算時刻為推定（12:00 台灣時間），非真實對帳時刻。** 客戶實際核對的時刻不知道，`04:00Z` 是規則補上的。`44` 的 `holding` 沒有推估旗標欄，所以登記在這裡。
- 只收 `YYYY-MM-DD`；其他格式（`2001/02/03`、`2001-2-3`、帶時間、帶時區、沒有時區的時間、不存在的日期、全形數字）一律拒收，該列不收並寫出分頁名、列號與原文，不猜。U6（時間欄的時區規則）在 R1 下沒有套用對象，只保留為裁示紀錄。
- 不以讀取時間冒充（`49` 2.6）。
- 驗收：`tests/test_v2_tables_alo_holdings.py` 以 `test_R1_` 開頭的測試（換算邊界：月底、年底、閏年 2/29、非閏年 2/29、帶時間）；`tests/test_policy_supplement_repository.py` 以 `test_R1_` 開頭的測試（格式錯的列不收）。
- **畫面顯示（持倉體檢正式入口 `ui_v2/app_hld_live.py`；客戶 2026-10-02 裁示 4-C）**：經 `ui_v2/hld/live.py::_relabel_sync_field`，欄名為「最後核對日（只記日期）」，值由 `live.sync_date` 換算成**台灣日期**（帶時區的時間先轉 UTC+8 再取日期，不是截前 10 個字）；值不合格或晚於台灣的今天 → 那一格進 `系統錯誤`，整頁照常。R1 換算出的 `T04:00:00Z` 在台灣仍是同一天，所以畫面上的日期與客戶填的相同；12:00 仍是推定值。驗收：`tests/ui_v2/test_hld_live_logic.py::test_正式模式_HLD5欄名改為最後核對日只記日期_值只有日期`、`test_最後核對日_合格值換成台灣日期`、`test_最後核對日一格不合格_整頁不崩_那一格進系統錯誤`。

### 8.2 R2：U9 與 `44` 4.4／ALO-2 的差異

| | `44` 的規定 | 本頁讀表（U9 客戶裁示＋R2 總管裁定＋總管推導） |
|---|---|---|
| `44` 4.4 保留列 | 「`DIRECT` 這一列固定存在」，表判準「新環境初始化後，表上存在 `policy_id` 為 `DIRECT` 的那一列」 | 不產生 `DIRECT` 的 `policy` 列（U9「這三欄」不寫入 ⇒ 依 `44` 第四節開頭「不可空欄取不到值，該筆不寫入」，這一列寫不進去）。**該條表判準暫停驗收**（總管依 R2 推導）；`44` 原文不動 |
| `44` ALO-2 | 規則沒有排除 DIRECT | DIRECT 名下的持倉不進 `ALO-2` 的分子與分母（R2 總管裁定；U9 原文「該筆不計入配置」） |
| 讀到 DIRECT 列時 | — | 照讀，逐筆警示「DIRECT 列暫不支援，該筆不計入配置」（U9 客戶裁示，逐字） |
| 哪些列算 DIRECT 列 | — | 兩種都算：`_保單資料` 保單編號為 `DIRECT` 的列、保單分頁 `policy_id` 為 `DIRECT` 的持倉列（R2 總管裁定）。另，大小寫敏感（第 2 輪總管裁定 8，不屬 R2）：只有去掉前後空白後恰為 `DIRECT` 才算 |

- **另一件事，不可混用**（出自交接本 :133 的 U9 裁示紀錄）：`44` HLD-5 的「`policy_id` 為 `DIRECT` → 保單欄位顯示『直接持有』」是 HLD-5 保單欄的顯示方式，與上表 ALO 的 DIRECT 列不是同一件事。讀表程式不產生任何「直接持有」字樣。HLD-5 那條判準由 `tests/ui_v2/test_hld_logic.py::test_DIRECT保單欄位顯示直接持有而不是空白` 驗。
- 驗收：`tests/test_v2_tables_alo_holdings.py` 以 `test_U9_`、`test_裁定8_` 開頭的測試（含「非 `DIRECT` 列不產生警示、且輸出不含『直接持有』字樣」與「小寫 `direct` 不算」的反例）。

### 8.3 總管暫定：DIRECT 持倉不產生 `holding` 列

- **客戶只裁了「不計入配置」（U9）**，沒有裁「不產生 `holding` 列」。讀表程式不產生 DIRECT 的 `holding` 列，是**總管暫定**（2026-09-27 第 2 輪）。
- **暫定理由（DIRECT 獨有、一般保單不會發生）**：`44` HLD-5 的空狀態規則是「`policy_id` 為 `DIRECT` → 保單欄位顯示『直接持有』」（`ui_v2/hld/logic.py::TEXT_DIRECT_HOLD`）。DIRECT 的 `holding` 列一旦產生，HLD-5 就會把它顯示成「直接持有」——那正是 8.2 末段「另一件事，不可混用」禁止的混用，也是 `services/v2_tables/alo_holdings.py` 檔頭自訂的界線（「本檔不產生任何『直接持有』字樣」）。一般保單缺 `_保單資料` 列時不會觸發這條顯示規則，所以這個理由分得出 DIRECT 與一般保單。
- ⚠️ **懸空參照不是 DIRECT 獨有、不能當理由**：非 DIRECT 的保單若 `_保單資料` 缺該列，`holding` 照樣產生、`policy` 為空、`missing_profile` 記該保單編號——同樣懸空，且照樣產生 `holding` 列。這個行為本身不違反 `49`：`49` §2.6 該列寫明「掛在那些保單下的持倉如何顯示，由 `logic.py` 既有規則決定」。
- ⚠️ **這仍然是總管暫定，不是客戶裁示**。
- **持倉體檢正式版的呈現（客戶 2026-10-02 裁示 3-B (ii)；出處：`docs/wireframes/draft_hld_live.html` §G；交接本第 5 節〈已裁示（2026-10-02）〉）**：DIRECT 持倉**另外列出、不計入體檢**：仍不產生 `holding` 列、不進任何計算；HLD-5 卡尾一行「⚠ DIRECT 列暫不支援，該筆不計入體檢（N 筆）」加逐筆位置，有持倉時收合摘要尾端加「 · DIRECT N 筆未列入」（`DIRECT_SUMMARY_SUFFIX`），持倉全空時 HLD-5 摘要整句換成「DIRECT N 筆未列入」（`DIRECT_SUMMARY_ONLY`）；N 只數保單分頁的 DIRECT 持倉列（`ui_v2/hld/live.py::direct_holding_rows`、`_apply_direct`）。客戶這次裁的是 hld 畫面怎麼呈現，不是讀表要不要產生該列。驗收：`tests/ui_v2/test_hld_live_logic.py` 以 `test_DIRECT_` 開頭的測試。
- 驗收：`tests/test_v2_tables_alo_holdings.py::test_裁定4_總管暫定_DIRECT持倉不產生holding列`。

### 8.4 `44` 4.1「同鍵分多列時顯示時才加總」：讀表層沒有做，接 UI 的那一輪要補

登記 ≠ 動工授權（`CLAUDE.md` §-1）。

- **`44` 4.1 的現行規定（客戶 2026-09-21 裁示，已改過一次）**：該表的業務鍵是（`policy_id`, `fund_code`）（欄位術語照 `44` 4.1，本節不抄字面，理由見第六節末段）。「**來源端分多次投入而登記成多列時，儀表板在顯示時把金額與單位數加總成一列，不在畫面上列出第二列**」。表判準：「在 Sheets 端把同一張保單同一檔基金登記成兩列，儀表板讀進來之後畫面上該組合為 1 列且 `cost_twd` 顯示為兩列金額之和」。
- **讀表層的實際行為**：L2 `services/v2_tables/alo_holdings.py` **同鍵分多列時各自一列**（`holding_id` 以出現序號區分），**不加總**（也寫在該檔 docstring）。
- **為什麼讀表層不算違規**：`44` 4.1 的義務落在「**顯示時**」，而 L1 讀取與 L2 轉換不是顯示層。
- ⚠️ **接 UI 的人必須知道這裡欠一個加總**。本節刻意不寫成「`git grep 加總` → N 命中」：本節自己就在談它，一寫下計數，存檔的當下就被自己推翻。
- **接 UI 時要補的**：(a) 顯示層依（`policy_id`, `fund_code`）合併，`cost_twd` 與 `units_shares` 加總；(b) 補一條對得上 `44` 4.1 表判準的測試；(c) 一併決定合併後 `holding_id`、`opened_on`、`last_synced_at`、`bucket` 取哪一列的值——**那是尚未裁示的部分，`44` 4.1 沒有寫**。
- 持倉體檢（HLD）正式版目前也是各列各算一列、不加總，與本條同一件事，見 10.1 第 6 列。

### 8.5 讀取量：`read_estimate` 是軟性提醒，「每分鐘 60 次」不是驗收標準

（客戶裁示三-1 ＋ 紅隊 B-M1。）

- **關係**：沒有任何分頁讀取失敗時，**每分鐘上游讀取數 ＝ 保單分頁數 ＋ 5**（5 ＝ 補充分頁 `open_by_key`／`worksheets`／`values_batch_get` 各 1 ＋ 保單分頁清單 `open_by_key`／`worksheets` 各 1）。與畫面重跑頻率無關（三種快取都是 60 秒）。有分頁讀取失敗時更高（重試與探測另計）。
- **⚠️ 那個「每使用者每專案每分鐘 60 次」未經一手查證**：讀不到一手官方頁面，數值取自搜尋摘要。**客戶 2026-09-28 明令：不得當硬門檻、不得當驗收標準。**
- **實作的做法**：`load_policy_holding_rows()["read_estimate"]`（`load_alo_tables` 原樣轉交）交出分頁數、預估每分鐘讀取數、參考配額值與 `reference_verified: False`。**不 raise、不拒讀**——分頁數再多也照讀。
- **驗收**：`tests/test_policy_supplement_repository.py::test_第14輪BM1_*`（參數化 n ∈ {50,55,56,60,70}，斷言的是**關係**不是門檻）、`tests/test_v2_tables_alo_holdings.py::test_第14輪BM1_整條路_*`。
- ⚠️ 分頁數寫死在固定值的讀取量守衛，看不見「客戶多開幾張保單分頁就超過那個參考值」；上面的驗收補的就是這一軸。
- 📌 **待辦（一）**：`tests/test_policy_supplement_repository.py` 裡還有數條 `max(per_minute) <= 60` 形式的上限檢查。它們是失敗情境下的「讀取量不得失控」sanity check，**不是**讀取量的驗收標準；尚未改寫成實測 ratchet、也沒有改測試名。這裡刻意不寫「共 N 處」（寫下計數會被本段自己推翻）；要查請現場跑 `git grep -nE "assert.*<= *60" -- tests/test_policy_supplement_repository.py`。
- 📌 **待辦（二）——其他把「60 reads/min」寫成事實的地方**（範圍：`git grep -cE "60 reads|每分鐘 60|60 次讀取|reads/min" -- '*.py'`，只掃 `.py`，所以本檔自己不在母體內；下表為 `bd63726c`（2026-12-08）現場掃描列出的檔，行數不載，以現場重掃為準）：

  | 檔案 | 性質 |
  |---|---|
  | **`ui/helpers/v2_editor.py`** | ⭐ **使用者看得到的畫面文字**（「（每 user 每分鐘 60 reads 上限）。」）——優先序高於其餘各處 |
  | `repositories/snapshot_repository.py` | 註解 |
  | `services/fundclear_backfill.py` | docstring |
  | `services/nav_history_gs.py` | 註解／docstring |
  | `services/nav_history_store.py` | docstring／註解 |
  | `ui/helpers/cloud_io.py` | 註解 |
  | `tests/test_backfill_to_gs_gate0.py` | docstring |

  已揭露、不在待辦內的三處：`infra/gspread_retry.py`（自陳沒讀到一手頁面）、`repositories/policy_supplement_repository.py`、`repositories/policy/_helpers.py`（兩者已改寫成帶「未經查證」的說法；現場重掃仍會命中，是已揭露而非漏改）。上表檔案不在讀表那幾輪的檔案邊界內，登記待派。

⚠️ **本節（第八節）由資料工程組單組產出，未經第二組獨立複驗**（`CLAUDE.md` §-2 規則 6）。

---

## 九、持倉體檢頁：結論燈的 N 改數「檔」，與 `44` 的偏離（客戶 2026-10-03 裁示）

本節是**驗收規則**，不是動工授權（`CLAUDE.md` §-1）。寫在本檔而不寫進 `44` 的理由同 7.1。
客戶原話（2026-10-03）：「`44` 已凍結不能改，偏離必須留在正式驗收文件；只寫交接本 = 藏起來。」

### 9.1 `44` 原文（`docs/v2/44_fund_ui_ssot.md`；行號以 `a5fc092` 為準，會漂移，要用請現場重讀）

| 行 | 位置 | 原文（逐字摘錄） |
|---|---|---|
| :489 | `HLD-0` 規則欄 | 「偏離筆數大於零 → 燈為黃，文案「有 N 檔超出你設定的門檻」，N 為 `HLD-1` 算出的筆數。」 |
| :493 | `HLD-0` 判準 | 「把門檻調到兩檔超出，文案中的 N 為 2，且與 `HLD-1` 列出的列數相等；再把其中一檔的淨值整個抽掉，……N 隨之變為 1，而 N 與 `HLD-1` 的列數仍然相等」 |
| :503 | `HLD-0` 判準下方的更正註記 | 「依客戶對 `H-01` 的裁示「修 `HLD-1` 規則，缺淨值檔不計入列數，讓 N ＝ 列數」。」（同段 :502 標明日期 2026-09-22、決策者客戶） |
| :515 | `HLD-1` 空狀態欄（2026-09-22 客戶改寫） | 「某檔缺淨值 → 該檔不進本表、不佔一列、不計入列數，於是 `HLD-0` 文案裡的 N 等於本卡的列數。」 |
| :518 | `HLD-1` 判準 | 「……且 `HLD-0` 文案裡的 N 與本塊的列數相等」 |

- **:488（`HLD-0` 來源欄）**：「不自取數。只讀 `HLD-1`、`HLD-2`、`HLD-3` 三塊的狀態值與 `HLD-1` 的偏離筆數」——這條規定的是**來源**：`HLD-0` 不自取數，只讀 `HLD-1` 等三塊。實作的 N 仍只由 `HLD-1` 的偏離列算出，故這條來源規定照舊成立、照舊驗收；N 怎麼數，由 9.2 管（本條不重新解讀「筆數」的詞義）。

### 9.2 偏離內容

**可自證的事實**（`ui_v2/hld/logic.py`）：
- 結論燈文案的 N ＝ `HLD-1` 偏離表裡**不重複的 `fund_code` 個數**（`_build_page_model` 的 `deviation_count`）。
- `HLD-1` 偏離表**逐持倉、逐門檻各一列**（`deviation_rows` 對每一筆持倉的指標、每一條門檻各判一次，超出就一列）。
- 因此 **N 不大於列數**。**兩者在何種情形相等，本文不作保證。**（反例：同一檔掛兩張保單、門檻只設一條，每一檔都只超出一條，但 `HLD-1` 有 2 列、燈寫「有 1 檔」。）

| | `44` 的規定 | 本頁實作（客戶 2026-10-03 裁示） |
|---|---|---|
| 結論燈文案的 N | :489「N 為 `HLD-1` 算出的筆數」 | **不重複的檔數**。文案字面「有 N 檔超出你設定的門檻」一字不改——改成數檔之後，字面說的「檔」才是真的 |
| `HLD-1` 偏離表 | 逐持倉、逐門檻各一列 | **不變** |
| 「N 與列數相等」 | :493、:515、:518 三處都寫 N 與 `HLD-1` 的列數相等 | **這三處的「N 與列數相等」一律不驗收**；只保證 N 不大於列數。:515 同一格的其餘規定（缺淨值的檔不進本表、不佔一列、不計入列數、卡尾另寫一行）照舊驗收 |
| 畫面上 `HLD-1` 卡尾那一句 | — | 原為「未列入的檔不進上表、也不進偏離筆數；燈上的 N 與本卡列數因此相等。」——後半子句不再成立，**只刪「；燈上的 N 與本卡列數因此相等」**，前半句一字不改，現為「未列入的檔不進上表、也不進偏離筆數。」（客戶授權的唯一畫面差異） |

**兩次客戶裁示，出處分開寫**：
- **2026-09-22（`H-01`）**：「修 `HLD-1` 規則，缺淨值檔不計入列數，讓 N ＝ 列數」（`44` :503 轉述；同日改寫的 :515 寫成「於是 `HLD-0` 文案裡的 N 等於本卡的列數」）。
- **2026-10-03**：燈改數不重複的檔（N1：持倉 3 檔，燈卻寫「有 4 檔超出」），並刪畫面上「N 與列數相等」那一句。
- **後一次取代前一次的範圍，只限「N 與列數是否相等」這一點**：`H-01` 那句「讓 N ＝ 列數」**不再作為判準**；`H-01` 的其餘內容（缺淨值檔不進本表、不佔一列、不計入列數）**不受影響、照舊有效**。舊裁示在 `44` 原文不刪、不改。
- **決策者**：客戶（2026-10-03）。**理由**：文案說的是「檔」，數的卻是列（N1）。`44` 已凍結，不改 `44`、改實作，偏離登記在本節。

### 9.3 驗收

- `tests/ui_v2/test_hld_live_logic.py`：
  `test_S6a2_第2項_N1_結論燈數不重複的檔_偏離表列數不變`（3 檔各超出兩條：表 6 列、燈寫 3 檔）、
  `test_S6a2_第2項_N1_一檔一列時燈數仍與列數相等`（只驗假資料 `full` 這一組的現況，不是相等條件的保證）、
  `test_S6a2追加_一檔超出兩條門檻_燈寫1檔_表2列_畫面沒有列數相等`、
  `test_S6a2追加_HLD1卡尾那一句_只刪後半子句_前半句一字不改`。
- 原兩條畫面層（slow）測試（燈寫不重複的檔數、一檔超出兩條門檻）在現行 `tests/ui_v2/test_hld_live_page.py` 是否仍以原名存在：**NV**（原名在 `bd63726c` 的 `tests/` 找不到；以現場 `git grep -n "N1\|S6a2" -- tests/ui_v2/test_hld_live_page.py` 為準）。
- ⚠️ 既有測試 `tests/ui_v2/test_hld_logic.py::test_結論燈的N等於HLD1的列數` 只驗 `full`、`srcmiss` 兩組假資料在現況下 N 與列數剛好相等，**它不是在驗 `44` :493 的全稱判準，不得被引用為「該判準仍成立」的證據。**
- `tests/ui_v2/test_hld_logic.py::test_第2件反向控制_十二情境乘九塊一百零八格逐格未變` 的 `("srcmiss", "HLD-1")` 那一格摘要隨卡尾那一句換新值；換之前先證明差異只有這一句（把現行模型裡的新句換回舊句再算摘要，舊值逐格重現）。

### 9.4 登記、本節不處理

以下兩檔仍寫著「N 與列數相等」一類的字句。**只登記、不改字**：改字屬草稿／原型變更，要先回客戶。行號會漂移，要用請現場重讀；下列範圍不是窮舉保證（換一種寫法掃不到，字表選錯掃再多次都一樣，見 `CLAUDE.md` §-1.5.1c 判定 2）。

- `docs/wireframes/draft_hld_live.html`：卡片上的原句 4 處、說明文字裡引用那一句 2 處（`a5fc092` 上行號 :354、:442、:529、:763；:740、:791）。
- `docs/v2/prototype/ui_prototype_hld.html`：`a5fc092` 上行號 :501、:740、:991、:994、:1809、:1846、:1849（:740 是「N 等於本卡的列數」、:994 是「N ＝ 列數」，與「列數相等」不同寫法，要用不同字表才掃得到）。

⚠️ **本節（第九節）由架構與前端組單組產出，未經第二組獨立複驗**（`CLAUDE.md` §-2 規則 6）。

---

## 十、持倉體檢頁正式版（`app_hld_live.py`）與 `44` 的偏離

**基底 `main` @ `51ae661`（2026-10-09）的讀碼核對。** 本節是**驗收規則與偏離登記**，不是動工授權（`CLAUDE.md` §-1）。寫在本檔而不寫進 `44` 的理由同 7.1。`44` 行號同一基底，會漂移，要用請現場重讀。

**現行 main 逐列重驗：NV**。已知有一列與現況不符，見 10.1 第 1 列。

### 10.1 偏離清單

| # | 項目 | `44` 的規定 | 正式版現況（`51ae661`） | 決策 | 程式出處 | 驗收 |
|---|---|---|---|---|---|---|
| 1 | HLD-4「存檔」 | :583 `HLD-4` 規則欄：本塊掛「存檔」，寫回 `user_setting` | **已過期**：原為按鈕照掛、停用（原因「存檔寫入端尚未接上，這一輪只讀不寫」）；**客戶 2026-10-16 裁示第 2 點**（出處：`ui_v2/hld/live.py` 檔頭註解）：正式模式「存檔」已接上 `user_setting`，停用常數 `SAVE_DISABLED_REASON` 已移除。現行行為與驗收：**NV** | 客戶 2026-10-16 裁示第 2 點 | `ui_v2/hld/live.py`：`apply_live_notes`、`_DISABLED_BY_KIND`、`_LIVE_DROPS` | 原三條測試（`test_存檔一律停用_原因逐字`、`test_存檔停用原因_與alo頁逐字相同`、`test_S6a第三輪_正式版HLD4不印存檔那一句_示範版照印_其餘照舊`）在 `bd63726c` 已改名或不存在，現行對應測試：**NV** |
| 2 | 「重新取數」按鈕：**正式畫面拿掉** | :2009、:2011、:2323、:2326 的空狀態與錯誤模板都掛「重新取數」；:762 `HLD-8` 取數失敗時掛 | 正式版各塊的「取數」類按鈕一律不呈現，整頁錯誤畫面也不建這顆按鈕；該不該掛仍由 `logic` 判斷。**不是停用＋原因** | 客戶 2026-10-09 裁示（PR #905） | `ui_v2/hld/live.py::apply_live_notes`（把 `_action_kind` 為「取數」的按鈕從各塊移除）；`ui_v2/hld/page.py::_render_live_error` | `tests/ui_v2/test_hld_live_logic.py::test_HLD1到3不掛重新取數_HLD8依值狀態掛_正式模式不呈現`；`tests/ui_v2/test_hld_source.py::test_代碼對照拋L1例外_正式入口畫錯誤畫面_不印Traceback_不帶秘密值_沒有按鈕` |
| 3 | `fund_profile` 未接，成立日改用推定 | :531 `HLD-2`、:760 `HLD-8` 來源欄宣告 `fund_profile.inception_on`；:533 成立日晚於區間起點 → `⬜ 不適用：成立日晚於區間起點` | `fund_profile` 列在 `pending_tables`，`logic` **不讀**它；改用推定：該檔在 `nav` 表裡（不限區間）最早的 `nav_date` 晚於區間起點 → 區間報酬率、期間波動、最大回撤判 `⬜ 資料未備`，**不寫**「不適用：成立日晚於區間起點」（分不出是成立日晚、還是來源只給到那麼舊）。`ui_v2/hld/live.py` 較新的註解顯示 `fund_profile` 可由呼叫端提供而讓 `pending_tables` 只剩 `fund_profile`／配息：現行行為 **NV** | 總管 2026-10-02 S2 裁定 | `ui_v2/hld/logic.py::fund_metrics`（`nav_starts_late`）；`ui_v2/hld/live.py::assemble_live_load`（`pending_tables`） | `tests/ui_v2/test_hld_logic.py::test_S2_必修1_區間起點那天沒有淨值但更早還有_不觸發推定`、`test_S2_必修1_最早淨值等於區間起點_不觸發推定`；`tests/ui_v2/test_hld_live_assemble.py::test_T3a_配息閘門是關的_pending_tables固定為fund_profile與dividend` |
| 4 | HLD-5 展開區的圖是佔位 | :707 `HLD-5` 規則欄：展開內容為持倉欄位、淨值折線、配息長條，共用同一條時間軸 | 兩格都是文字框（`hld-plot`），不畫真圖：淨值那一格寫「〔淨值折線〕與〔配息長條〕共用同一條時間軸」（無淨值或設定讀取失敗時改印對應訊息），配息那一格寫「〔配息長條〕照畫 · 本輪以佔位框代替，不畫真圖」 | 總管 S6a 第二輪裁定：佔位框那一句保留（圖表確實還沒做，是真實資訊） | `ui_v2/hld/logic.py::_build_hld5`（`nav_plot_text`、`div_plot_text`）；`ui_v2/hld/page.py`（`hld-plot`） | `tests/ui_v2/test_hld_live_logic.py::test_S6a_HLD5佔位框照留`（斷言配息那一格；淨值那一格的字句沒有專屬斷言） |
| 5 | HLD-0「前往 Sheets 維護持倉」按了不動 | :490 持倉表為空時掛這一枚（`導覽` 類）；:493 判準「按下那枚按鈕，畫面離開本儀表板前往 Sheets」 | 按鈕照掛、**可按**，但沒有接任何動作（`page.py` 畫 HLD-0 時不給 `on_click`），按下只重跑本頁，不離開 | 尚無裁示 | `ui_v2/hld/logic.py`（`TEXT_GOTO_SHEETS`，`導覽` 類）；`ui_v2/hld/page.py::_render_lamp` → `_buttons(block, block["code"])` | 無（`44` :493 那一步目前驗不到） |
| 6 | 同保單同基金分多列時未加總 | :1771 `44` 4.1：來源端分多次投入而登記成多列時，顯示時把金額與單位數加總成一列 | 每一筆持倉列各算一列（逐 `holding_id`），不合併、不加總；`source.py` 組 L2 輸入時也刻意不去重（去重會吃掉 `ccy_conflict`）。與 8.4 是同一件事在 hld 的落點 | 未裁（8.4 已登記，合併後各欄取哪一列尚未裁示） | `ui_v2/hld/logic.py::all_metrics`、`_build_hld5`（展開鍵用 `holding_id`）；`ui_v2/hld/source.py` 檔頭第 2 條 | `tests/ui_v2/test_hld_source.py::test_每一筆持倉列對應一筆fund_帶holding_ccy_不去重`（驗的是不去重，不是驗 `44` 4.1 的加總判準） |

「12:00 推定」「DIRECT 另列」兩項另見 8.1、8.3，不重複列入本表；「結論燈的 N 數檔」見第九節。

### 10.2 資料格式登記（內部自決，非畫面文案）

1. **`user_setting` 的 `hld_deviation_rules`**（總管 2026-10-03 裁定；`docs/v2/50_settings_sheet_design.md` :86 把字串格式交給各頁序列化決定）：
   - 值是 **JSON 陣列**，每個元素是**恰好**三個欄位的物件 `{"indicator", "direction", "value"}`：`indicator` 非空字串（照原字收，不去空白）；`direction` 只收「低於」「高於」（`logic.RULE_DIRECTIONS`）；`value` 是有限的數（`bool` 不算數；讀進來一律轉 `float`）。空陣列＝零條門檻，不是錯誤。
   - 值前後有空白、不是 JSON、不是陣列、元素欄位多一個少一個、JSON 物件裡同一個鍵出現兩次、`NaN`／`Infinity` → **讀取失敗**（畫面走設定讀取失敗那一支，不說「尚未設定門檻」）。
   - 程式：`ui_v2/hld/live.py::_parse_rules`、`_json_array`、`parse_user_settings`。驗收：`tests/ui_v2/test_hld_live_settings.py`。
2. **hld `dataset["pending_tables"]`**：基底 `51ae661` 的規則是固定為 `["fund_profile", "dividend"]`（客戶 2026-10-05 S6b-2 規則：至少列 `fund_profile`，配息閘門關閉時也列 `dividend`）；配息閘門（`nav_dividend.DIV_DATE_IS_EX_DATE_VERIFIED`）被打開 → 整頁報錯。**現行 `ui_v2/hld/live.py` 較新的註解已把「固定為」改成「呼叫端有提供 `fund_profile` 時只剩 `fund_profile`」等情形；現行規則：NV。** 程式：`ui_v2/hld/live.py::assemble_live_load`。
   - **同名不同物**：`services/v2_tables/settings_store.py` 的 `PENDING_TABLES`（現為 `("dividend",)`；客戶裁示 Q1：不存 NAV，各頁需要時即時取得）是 set 頁與 alo 頁用的；alo 頁仍寫死 `nav: []`（alo 取淨值未獲授權）。hld 的那一份不讀它。
3. **hld `dataset["fund_errors"]`**：形狀 `{"nav": {fund_code: 遮蔽後的訊息原文}}`；沒有失敗時是空字典。**放進去的**：L1 淨值取數真的失敗的那幾檔，訊息原文以 `mask` 遮過後放入（含 L1 回傳型別不符）。**不放進去的**（畫面印「⬜ 資料未備」）：淨值被扣下（`ccy_missing`、`ccy_conflict`、`fetched_at_missing`、`fetched_at_in_future` 四碼）、代碼對照查不到、來源回空（訊息恰為 `EMPTY_WITHOUT_REASON` 且未取到任何列）、L1 有回但 L2 全數拒收。扣下代碼不在四碼內（含 `input_conflict`）→ raise。程式：`ui_v2/hld/live.py::assemble_live_load`；四碼清單：`ui_v2/hld/source.py::_NAV_UNAVAILABLE_WITHHELD`。驗收：`tests/ui_v2/test_hld_live_assemble.py` 以 `test_T4` 開頭的測試、`tests/ui_v2/test_hld_source.py::test_常數注入_扣下清單恰為四碼_不含input_conflict_其餘照L2`。

⚠️ **第十、十一節由執行組單組產出，未經第二組獨立複驗**（`CLAUDE.md` §-2 規則 6）。

---

## 十一、設定與診斷頁 SET-0／SET-1／SET-2／SET-5：淨值已即時取得、配息尚未接

客戶 2026-10-09 裁示 Q1～Q4（文案依 `docs/v2/53_nav_source_plan.md` §7 核准）。`SET-0`／`SET-1`／`SET-2`／`SET-5` 一次一致處理：

- `SET-0` 印「配息尚未接取數來源；淨值即時取得」（`ui_v2/set/live.py::TEXT_PENDING_DIVIDEND`；配息仍待接就印，不再看 `nav`）。
- `SET-1` 淨值列不再印「尚未接上」原因；時間取 `fetch_log` 淨值層最近一次 `ok` **且 `row_count` 大於 0** 的 `started_at`（0 列的 `ok` 沒有取得任何淨值；之後的失敗紀錄不覆蓋這個時間；出處：`ui_v2/set/logic.py::latest_ok_started_at`、`docs/v2/53_nav_source_plan.md` §7）。有時間時下一行印「這個時間是 set 頁最近一次重新取數淨值的時間，不是持倉頁畫面上那一份的時間」；從未成功 → 「⬜ 資料未備」。
- `SET-2` 淨值層不再印「尚未接上」原因；配息、其他層照舊。`SET-5` 說明行換句、淨值層可按。
- 持倉有分頁讀取失敗或未讀（`alo_holdings.load_alo_tables` 回傳的 `skipped_tabs`，例如冷卻中、讀取預算用完）→ 持倉不完整，本次淨值層記 `failed`，`message` 每張分頁一段「分頁名: L1 原文」（經遮蔽）。出處：`services/v2_tables/settings_store.py::refetch_nav`。驗收：`tests/test_v2_tables_settings_store.py::test_淨值層_持倉部分分頁讀取失敗_記failed_每張一段分頁名與L1原文_已遮蔽`。
- **L1 `fetch_nav` 即時網址全敗、退回 `cache/nav` 預存序列時**（客戶裁示 M-1 採 A、授權 L1 最小修改）：L1 把既有的即時網址失敗原文掛在 `attrs["live_fetch_error"]`（`fetch_nav_with_error` 回傳不變，舊值照常交給 hld）；L2 `nav_dividend` 的 `provenance` 帶 `live_error`；`refetch_nav` 把該檔記為失敗、`message` 用該原文（經遮蔽），整筆 `failed`，`SET-1` 時間不前進。驗收：`tests/ui_v2/test_set_live_logic.py` 以 `test_M1_` 開頭的測試、`tests/test_v2_l1_error_sidecars.py` 以 `test_m1_` 開頭的測試。
- 驗收：`tests/ui_v2/test_set_live_logic.py` 以 `test_淨值` 開頭的測試、`tests/ui_v2/test_set_live_page.py::test_重新取數_淨值層按下後只記一筆fetch_log_SET1淨值列印時間與新句`、`tests/test_v2_tables_settings_store.py` 以 `test_淨值層_` 開頭的測試。
- **仍在的條件式文案**：`SET-1` 淨值以外的類別沒有資料時、`SET-2` 該層沒有紀錄且不在 `settings_store.WIRED_TIERS`（目前含市場指標與淨值層）、且該層無對應表或對應表在 `pending_tables` 裡，才印「原因：……尚未接上」（`ui_v2/set/live.py` 的 `TEXT_REASON_KIND_PENDING`、`TEXT_REASON_TIER_PENDING`）。

---

## 十二、五頁驗收清單

本節**只彙整**第二～十一節與交接本已有的條目，每列引用原節號；**不新增驗收標準、不寫畫面文案、不寫使用說明**。條文內容以原節為準，本節與原節不一致時照原節。本節是驗收清單，不是動工授權（`CLAUDE.md` §-1）。

**本節不載任何「通過」結論**：某條測試現在是不是綠的，只能由當次現場重跑決定（2.1），不由本檔宣稱。「現行是否綠」在本節一律是 **NV**，直到驗收人重跑並把結果寫進自己的驗收記錄（量測日＋基底 SHA）。

### 12.0 盤點：既有驗收條目放在哪裡

| 位置 | 內容 | 本節怎麼用 |
|---|---|---|
| 本檔第二～六節 | 基線、正控、無效跑法、五頁對照表、維護規則 | 列入「跨頁」 |
| 本檔第七節 | 失敗訊息遮蔽（MKT、HLD、SET 的畫面落點；M1～M12） | 依頁拆入各表；M1～M10 列入「跨頁」 |
| 本檔第八節 | alo 讀表（R1、U9、R2、總管暫定、加總、讀取量） | 列入 ALO；8.1 畫面顯示段、8.2 末段、8.3 呈現段屬 hld 正式版的部分列入 HLD |
| 本檔第九～十節 | 持倉體檢頁的 N 數檔與正式版偏離 | 列入 HLD |
| 本檔第十一節 | SET 淨值／配息文案 | 列入 SET |
| `docs/v2/44_fund_ui_ssot.md` §3.1～§3.5 各塊「判準」 | 五頁各塊的規格驗收（凍結檔） | 只引用節號；逐條判準與測試的對照**沒做**，每頁一列標「未查證」 |
| 交接本 `docs/handover_2026_09_26_latest.md` | 總藍圖 #1 小步表、第 5 節裁示、〈登記待辦〉 | 只引用已合併小步與已裁示的待辦 |
| `docs/v2/51_cleanup_plan.md` §3（驗收 A／B／C） | 死碼清理的驗收，不是頁面驗收 | 不列入 |
| `docs/v2/04_design_grp_S3-S4-S5-S7.md` 第 5 節 | 舊 `ui/tab*.py` 雙軌的驗收標準，不是 `ui_v2/` 五頁 | 不列入 |
| `docs/v2/49_data_integration_plan.md` 第 8 節 (l) | 「時刻為推定」待補 | 已由本檔 8.1 補上，不重列 |

⚠️ 上表是以 `grep -n '驗收'` 掃 `docs/v2/*.md`、`docs/*.md` 與本檔後逐處判讀的**分類敘述**，不是窮舉；字表選錯就掃不到（`CLAUDE.md` §-1.5.1c 判定 2）。

### 12.1 類別用語

- **有測試**：原節列有對應測試；是否綠＝NV（見本節開頭）。
- **偏離已登記**：與 `44` 不同、已有裁示或裁定並登記在原節。
- **待辦**：原節或交接本登記為尚未做。
- **未查證**：查不到測試或實跑記錄，不推論成通過。

### 12.2 市場總覽（MKT）

| # | 驗收項目（原節） | 對應測試 | 類別 |
|---|---|---|---|
| 1 | 正式入口 `ui_v2/app_mkt_live.py`（第五節） | `tests/ui_v2/test_mkt_live_logic.py`、`tests/ui_v2/test_mkt_live_page.py`、`tests/ui_v2/test_mkt_source.py` 整檔 | 有測試 |
| 2 | `MKT-1`～`MKT-3` 失敗訊息遮蔽、同格下一行「已遮蔽憑證」（7.4-a） | `tests/ui_v2/test_mkt_live_page.py::test_M11_MKT版_畫面上的訊息與遮蔽後字串逐字相同_下一行加註` | 有測試 |
| 3 | M12 突變正控（7.5-a） | 突變腳本，非常駐測試 | 每次驗收照做一次 |
| 4 | `44` §3.1 `MKT-0`～`MKT-7` 各塊判準 | — | 未查證 |

### 12.3 持倉體檢（HLD）

| # | 驗收項目（原節） | 對應測試 | 類別 |
|---|---|---|---|
| 1 | 正式入口 `ui_v2/app_hld_live.py`（交接本總藍圖 #1 小步表，各列「依據」欄的合併提交） | `tests/ui_v2/` 底下 `test_hld_live_*.py`、`test_hld_read_failure_logic.py`、`test_hld_source.py` 整檔；合併與協作助手複驗以交接本小步表為準 | 有測試 |
| 2 | 失敗訊息遮蔽（7.4-a 續） | `tests/ui_v2/test_hld_source.py` 的 `test_持倉與設定讀取失敗_各進對應錯誤_訊息經遮蔽`、`test_淨值取數失敗訊息經遮蔽`、`test_mask_error遮掉秘密值`、`test_正式入口_讀取拋例外_畫錯誤畫面_秘密值經遮蔽_不是示範模式`、`test_秘密值來源_st_secrets以外三處也收進遮蔽`；`tests/ui_v2/test_hld_live_assemble.py::test_T4a_某檔取數失敗_fund_errors放遮蔽後的原文_端到端全頁印出同一句且不含原文` | 有測試 |
| 3 | 訊息旁「已遮蔽憑證」那一行（7.4-a 續，與 7.4 第二點的差距） | 無 | 偏離已登記；待辦（客戶 2026-10-09 裁示維持待辦） |
| 4 | 正式版「最後核對日」換算台灣日期（8.1 畫面顯示段） | `tests/ui_v2/test_hld_live_logic.py` 的 `test_正式模式_HLD5欄名改為最後核對日只記日期_值只有日期`、`test_最後核對日_合格值換成台灣日期`、`test_最後核對日一格不合格_整頁不崩_那一格進系統錯誤` | 有測試 |
| 5 | `HLD-5` 保單欄 DIRECT 顯示「直接持有」（8.2 末段） | `tests/ui_v2/test_hld_logic.py::test_DIRECT保單欄位顯示直接持有而不是空白` | 有測試 |
| 6 | DIRECT 持倉另列、不計入體檢（8.3 呈現段，客戶 2026-10-02 裁示 3-B (ii)） | `tests/ui_v2/test_hld_live_logic.py` 以 `test_DIRECT_` 開頭的測試 | 有測試 |
| 7 | 結論燈 N 數不重複的檔（9.2、9.3） | 9.3 所列測試 | 有測試；偏離已登記（9.2：`44` :493、:515、:518 的「N 與列數相等」不驗收） |
| 8 | 草稿與原型仍寫「N 與列數相等」（9.4） | — | 待辦（只登記、不改字；改字要先回客戶） |
| 9 | `HLD-4` 存檔（10.1 第 1 列） | 10.1 第 1 列所列測試 | 偏離已登記；現行行為 NV（客戶 2026-10-16 裁示已接上寫入） |
| 10 | 「重新取數」正式畫面拿掉（10.1 第 2 列） | 10.1 第 2 列所列測試 | 有測試；偏離已登記 |
| 11 | `fund_profile` 未接、成立日推定（10.1 第 3 列） | 10.1 第 3 列所列測試 | 有測試；偏離已登記 |
| 12 | `HLD-5` 展開區圖是佔位（10.1 第 4 列） | `tests/ui_v2/test_hld_live_logic.py::test_S6a_HLD5佔位框照留`（淨值那一格的字句沒有專屬斷言） | 有測試；偏離已登記 |
| 13 | `HLD-0`「前往 Sheets 維護持倉」按了不動（10.1 第 5 列） | 無（`44` :493 那一步目前驗不到） | 未查證；偏離已登記（尚無裁示） |
| 14 | 同保單同基金分多列未加總（10.1 第 6 列；與 8.4 同一件事） | `tests/ui_v2/test_hld_source.py::test_每一筆持倉列對應一筆fund_帶holding_ccy_不去重`（驗的是不去重，不是 `44` 4.1 的加總判準） | 偏離已登記；待辦（未裁） |
| 15 | 資料格式：`hld_deviation_rules`、`pending_tables`、`fund_errors`（10.2） | `tests/ui_v2/test_hld_live_settings.py` 整檔；`tests/ui_v2/test_hld_live_assemble.py::test_T3a_配息閘門是關的_pending_tables固定為fund_profile與dividend`；同檔以 `test_T4` 開頭的測試；`tests/ui_v2/test_hld_source.py::test_常數注入_扣下清單恰為四碼_不含input_conflict_其餘照L2` | 有測試；`pending_tables` 現行規則 NV（10.2 第 2 點） |
| 16 | `44` §3.2 `HLD-0`～`HLD-8` 各塊判準 | — | 未查證 |

### 12.4 標的探索（EXP）

| # | 驗收項目（原節） | 對應測試 | 類別 |
|---|---|---|---|
| 1 | 正式入口 `ui_v2/app_exp_live.py`（第五節） | `tests/ui_v2/test_exp_live_logic.py`、`tests/ui_v2/test_exp_live_page.py`、`tests/ui_v2/test_exp_live_wiring_logic.py`、`tests/ui_v2/test_exp_source.py` | 有測試；逐項驗收範圍 NV（本檔 2026-10 版寫「尚無正式入口、暫緩」，現行 main 已有入口與測試，驗收範圍尚未重做） |
| 2 | `44` §3.3 `EXP-0`～`EXP-7` 各塊判準 | — | 未查證 |

### 12.5 資產配置（ALO）

| # | 驗收項目（原節） | 對應測試 | 類別 |
|---|---|---|---|
| 1 | 正式入口 `ui_v2/app_alo_live.py`（交接本總藍圖依賴欄 #1） | `tests/ui_v2/test_alo_live_logic.py`、`tests/ui_v2/test_alo_live_page.py` 整檔 | 有測試 |
| 2 | 讀表：最後核對日換成當日 12:00 台灣時間，推定值（8.1） | `tests/test_v2_tables_alo_holdings.py`、`tests/test_policy_supplement_repository.py` 以 `test_R1_` 開頭的測試 | 有測試 |
| 3 | 讀表：DIRECT 列照讀、逐筆警示、大小寫敏感（8.2） | `tests/test_v2_tables_alo_holdings.py` 以 `test_U9_`、`test_裁定8_` 開頭的測試 | 有測試 |
| 4 | `44` 4.4「`DIRECT` 這一列固定存在」表判準（8.2 表） | — | 偏離已登記（暫停驗收，總管依 R2 推導） |
| 5 | DIRECT 持倉不產生 `holding` 列（8.3） | `tests/test_v2_tables_alo_holdings.py::test_裁定4_總管暫定_DIRECT持倉不產生holding列` | 有測試；總管暫定，不是客戶裁示 |
| 6 | 同鍵分多列時顯示才加總（8.4） | — | 待辦（接 UI 的那一輪要補；合併後各欄取哪一列未裁） |
| 7 | 讀取量是關係不是門檻（8.5） | `tests/test_policy_supplement_repository.py` 以 `test_第14輪BM1_` 開頭的測試、`tests/test_v2_tables_alo_holdings.py` 以 `test_第14輪BM1_整條路_` 開頭的測試 | 有測試 |
| 8 | 其他檔把「60 reads/min」寫成事實（8.5 待辦二） | — | 待辦 |
| 9 | 讀表秘密值在 L3 讀、遮蔽在寫出點做一次（7.3 末條） | `tests/ui_v2/test_alo_source.py` 整檔 | 有測試 |
| 10 | `ALO-1`／`ALO-4` 存檔（總藍圖 #5） | — | 待辦（客戶 2026-10-09 已裁兩鍵部分失敗的處理，待實作；交接本第 5 節〈已裁示（2026-10-09）〉）；現行狀態 NV |
| 11 | `44` §3.4 `ALO-0`～`ALO-7` 各塊判準 | — | 未查證 |

### 12.6 設定與診斷（SET）

| # | 驗收項目（原節） | 對應測試 | 類別 |
|---|---|---|---|
| 1 | 正式入口 `ui_v2/app_set_live.py` | `tests/ui_v2/test_set_live_logic.py`、`tests/ui_v2/test_set_live_page.py` 整檔 | 有測試 |
| 2 | `SET-2`／`SET-6` 失敗訊息遮蔽、下一行「已遮蔽憑證」，與 `fetch_log.message` 逐字相同（7.4、7.5 M11） | `tests/ui_v2/test_set_live_page.py::test_M11_SET版_取數失敗訊息與fetch_log逐字相同_SET2與SET6下一行加註`；`tests/ui_v2/test_set_live_logic.py::test_讀取失敗_訊息遮蔽_各處下一行加已遮蔽憑證` | 有測試 |
| 3 | `SET-0`／`SET-1`／`SET-2`／`SET-5` 淨值已即時取得、配息尚未接（十一） | 第十一節所列測試 | 有測試 |
| 4 | `44` §3.5 `SET-0`～`SET-7` 各塊判準 | — | 未查證 |

### 12.7 跨頁

| # | 驗收項目（原節） | 對應測試 | 類別 |
|---|---|---|---|
| 1 | `tests/ui_v2/` 全跑基線（2.1） | 2.1 指令 | 現場重跑 |
| 2 | 文件守衛（2.2） | 2.2 指令 | 現場重跑 |
| 3 | 正控：改反一條斷言會轉紅（第三節） | 第三節步驟 | 每次驗收照做一次 |
| 4 | 遮蔽 M1～M10（7.5） | `tests/test_v2_tables_masking.py` 整檔 | 有測試 |
| 5 | 遮蔽仍遮不到的形態、非字串秘密值（7.3 登記） | — | 待辦（客戶 2026-10-09 裁示：正式路徑未發現可達前不動） |
| 6 | 秘密值很短時連帶遮到一般字元（7.8） | — | 待辦（只登記，不改程式） |
| 7 | 本檔禁用詞與識別碼自檢（第六節） | 第六節兩條指令 | 現場重跑 |
| 8 | 測試內跳過是否違反 2.1 第 2 條（2.1「已知的測試內跳過」） | `tests/ui_v2/test_hld_live_logic.py` 的 `test_示範模式_同一份去字資料_照舊帶示意字樣` | 待協作助手確認 |

### 12.8 驗收記錄怎麼寫

每次驗收，在 PR 或驗收記錄裡寫下：量測日、基底 SHA、驗收用 venv 的 Python／streamlit／pytest／playwright 版本、2.1 與 2.2 指令的輸出最後一行、`-rs` 列出的所有 skipped 與原因、第三節正控與 M12 突變的結果、第六節兩條自檢的結果、本節各列引用的具名測試是否都存在（以腳本對照 `tests/` 的 `def` 與當次 JUnit 結果）。**本檔不存這份記錄。**

⚠️ **第十二節由執行組單組產出，未經第二組獨立複驗**（`CLAUDE.md` §-2 規則 6）。本節**不宣稱**任何一頁的規格已全部驗收：`44` 各塊判準的逐條對照沒有做。

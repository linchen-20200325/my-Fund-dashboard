# 53｜`nav` 表接來源（「重新取數」淨值層）：盤點與規劃

> 總藍圖 #3（交接本 `docs/handover_2026_09_26_latest.md` 總藍圖 #3 列）。基準 commit：**`c15073d`**；本檔的 `檔案:行號` 以 `git show c15073d:<path>` 量測，行號會漂移，引用前請現場重跑。#946 之後的事實列另釘 **`224f233`**，§7 的字句與印出條件釘 **`7397360`**；上述基準 commit（`c15073d`、`224f233`、`7397360`）皆為 main 祖先（GitHub compare）；其後的現況未對現行 main 重驗。
> 本檔的頁面描述是當時規格；現行產品頁集合以 `docs/design/new_ui2_current_target_r06_2026_12_07.md` §2 為準；某 DEC 是否被逐筆取代一律標 NV。

## §0 性質與授權邊界

- **本檔只是盤點＋規劃，不是動工授權**（`CLAUDE.md §-1`）。授權範圍以客戶裁示為準：客戶 2026-10-09 授權 #3 依 Q1～Q4（§4 Q-A～Q-D）與 §7 文案動工（L2／L3，`47406e2`）；紅隊 M-1 另經客戶裁示採 A，授權**最小** L1 修改（`nav_metrics.fetch_nav` 退回預存時掛即時失敗原文，`b1e4bbf`；不改來源、不改 fallback 策略、不新增文案或來源、不重構 L1）。**接新資料來源與不可逆變更未授權。** 出處：Q-A～Q-D 裁示，客戶 2026-10-09，經協作助手轉達，repo 內無原文；§7 文案核准與動工授權，客戶 2026-10-09，經總管轉達，repo 內無原文。
- §3 步 2～6 依客戶 2026-10-09 裁示已實作於 `47406e2`（稽核修正見 §7 開頭）；步 1（44 字面就地更正）未做，44 凍結、字句須客戶核准。步 4 後半「alo `nav` 是否改即時取」是**決定不做**：alo 仍不取淨值、市值基準仍無基準值（見 `47406e2` 訊息「alo 仍不取淨值」與 `ui_v2/alo/source.py` 註解；此為當時決定，現況＝`ui_v2/alo/source.py:193-256` 已取淨值〔`build_nav_table`／`assemble_nav`，10 天門檻〕，B1 稽核 2026-12-11、單組未經第二組驗證）；步 4 前半（set `refetch()` 接淨值層、SET-1 淨值列時間）已實作。§4 Q-A～Q-D 客戶已裁 A；Q-E 依裁示出草稿，見 §7（新文案須客戶核准，不得自行實作；§7 文案客戶已核准）。出處：Q-A～Q-D 裁示，客戶 2026-10-09，經協作助手轉達，repo 內無原文；§7 文案核准與動工授權，客戶 2026-10-09，經總管轉達，repo 內無原文。
- 本檔不提議任何新資料來源。客戶 2026-10-13 裁示「B 線沿用既有多來源淨值鏈」後，#946（merge `224f233`）把 `services/v2_tables/nav_dividend.py::build_nav_table` 的淨值取數改為 `fetch_nav_chain_with_error` → A 鏈 `services.moneydj_fetcher.auto_fetch_moneydj`（來源、優先序、頁型迴圈、停止條件不改），不再直接呼叫 L1 `fetch_nav_with_error`；A 鏈用的仍是 repo 內既有來源。依據：讀 `224f233` 的 `nav_dividend.py`，`build_nav_table` 迴圈呼叫 `fetch_nav_chain_with_error`，後者呼叫 `auto_fetch_moneydj(chain_code, return_page_type=True)`。

## §1 現況盤點

§1.2 標 `224f233` 的列反映 #946 之後的狀態；未標的列是 `c15073d` 盤點時的狀態，淨值層實作（`47406e2`）之後的現況未對現行 main 重驗（基準 `47406e2`；該 SHA 為 main 祖先，GitHub compare）。

### 1.1 規格面（`docs/v2/44_fund_ui_ssot.md`）

| 項目 | 現況 | 出處 |
|---|---|---|
| `nav` 表欄位 | 7 欄：`fund_code`、`nav_date`、`nav_orig_ccy`（>0）、`ccy`（ISO 4217）、`source_tier`（`淨值`／`配息`／`市場指標`／`其他`）、`is_estimated`、`fetched_at`（世界協調時間）；主鍵（`fund_code`, `nav_date`）；不補列 | 44:1791-1805；程式鏡像 `services/v2_tables/contract.py::NAV_FIELDS`（contract.py:92） |
| 讀 `nav` 的塊 | HLD-1/2/3/5/6/8；EXP-2/3/6；ALO-2、ALO-6；SET-1（mkt 無） | 各塊「來源」列：44:513、531、542、706、717、760、1066、1089、1189、1321、1455、1629（指令見 §6） |
| SET-5 重新取數 | 層級可選 `淨值`／`配息`／`市場指標`／`其他`；「取數只寫入資料表與 `fetch_log`」；但同塊「來源」欄只寫「寫入對象為 `fetch_log` 全欄」 | 44:1707-1716 |
| §5.3 按鈕禁令 | 「持倉、淨值、配息、保單四張表的內容不由本儀表板產生，本儀表板只讀它們」；元件判準：沒有按鈕的 `action_kind` 會寫入 `holding`、`policy`、`nav`、`dividend` | 44:2288-2294 |
| §3.5 set 頁 | 「本頁可以重新取一次來源，把取回的列寫進資料表與 `fetch_log`」 | 44:1584-1590 |

### 1.2 程式面

| 項目 | 現況 | 出處 |
|---|---|---|
| L2 接線狀態 | `PENDING_TABLES = ("nav", "dividend")`；`WIRED_TIERS = (mi.SOURCE_TIER,)`（只有市場指標）（`c15073d` 時狀態；現況 2026-12-11：`services/v2_tables/settings_store.py:63` `PENDING_TABLES = ("dividend",)`、`:66` `WIRED_TIERS = (mi.SOURCE_TIER, nav_dividend.SOURCE_TIER_NAV)`） | `services/v2_tables/settings_store.py:69`、`:71`；註記「`nav`、`dividend` 等到 hld 階段再裁」:66-67 |
| hld | 每次開頁即時取淨值、不寫表：`ui_v2/hld/source.py:71` 解代碼 → `:73` `nav_dividend.build_nav_table`；`224f233` 起 `build_nav_table` 經 `fetch_nav_chain_with_error` 走 A 鏈 `auto_fetch_moneydj`（見 §0 第三點）；檔頭明寫「不另疊快取、不寫任何試算表」 | nav_dividend.py:7-8、:14（`224f233` 量測） |
| L1 快取 | `fetch_nav` 掛 `@_daily_cache`（台灣日曆日為界）。B 線經 A 鏈取數，A 鏈主入口 `repositories/fund/fund_orchestration.py::fetch_fund_from_moneydj_url` 另掛 L1 15 分鐘快取（`cache_if=_moneydj_url_result_cacheable`：序列、名稱、wb07、wb01、持股、配息都成功才存；回傳一律深拷貝），`fetch_nav` 的日快取是 A 鏈的 legacy 最終備援；set 頁重新取數清的是 `nav_dividend.CHAIN_CACHED_FUNCTIONS` 所列各快取 | nav_metrics.py:162-163（`224f233` 量測） |
| 幣別 | nav_dividend 檔頭：「`fetch_nav` 目前**從不**自報幣別，實務上 `nav.ccy` 只會來自持倉列」；A 鏈回的幣別一律不採用（檔頭註記非逐字），`nav.ccy` 仍只來自持倉列（此為 `224f233` 量測；現況 2026-12-11：`nav_dividend.py:28-31,146-149` 已支援 meta 自報〔`declared_ccy`／`declared_ccy_source`〕，`ui_v2/exp/source.py`、`ui_v2/exp/live.py` 使用 `declared_ccy`，hld／alo 仍持倉手填）。分工：持倉手填互相矛盾的情形由 `resolve_nav_ccy` 判 `ccy_conflict`；序列宣告的幣別與持倉手填意思不同、或非原生報價來源（晨星／Yahoo／AlphaVantage）序列未宣告幣別，由 `_chain_ccy_gate` 擋下，整檔不寫 | nav_dividend.py:19-20（`224f233` 量測）；`resolve_nav_ccy`、`_chain_ccy_gate` 同檔 |
| 舊序列退回 | 即時網址全敗退回預存序列時，`fetched_at` 改取 `attrs["cache_updated_at"]`，無則整批不寫；不寫進 `is_estimated`（`c15073d` 時狀態） | nav_dividend.py:22-26 |
| alo | `nav` 寫死空列表（`c15073d` 時狀態；現況：`ui_v2/alo/source.py:193-256` 已取淨值） | `ui_v2/alo/source.py:116` |
| set | `nav` 寫死空列表；`refetch()` 非 `WIRED_TIERS` 一律 `ValueError`（`c15073d` 時狀態；set 的 `refetch` 現況未逐行驗＝待驗） | `ui_v2/set/source.py:120`、`:149-152` |
| exp | 只有假資料入口，無 `ui_v2/exp/source.py`（`c15073d` 時狀態；現況：`ui_v2/exp/source.py` 已存在） | `ui_v2/app_exp.py:4`；`git ls-tree -r --name-only c15073d ui_v2 \| grep exp` |
| 寫表端 | 設定試算表 `TAB_SPECS` 為四個分頁（`user_setting_log`、`market_indicator`、`fetch_log`、`fetch_log_open`），無 nav 分頁；`git show c15073d:repositories/settings_sheet_repository.py \| grep -n "^def "` 的清單內無 nav 寫入函式；`SOURCE_TIER_VALUES` 含「淨值」 | `repositories/settings_sheet_repository.py:61-64`、`:97-102`、`:105` |
| 淨值層 fetch_log | `open_fetch_log` 已支援任何 `SOURCE_TIER_VALUES` 值（:699-705）；非測試呼叫點只有 `settings_store.py:312`，傳的是 `mi.SOURCE_TIER` | `git grep -n "open_fetch_log(" c15073d -- '*.py'`，排除 `tests/` 後 2 行（定義＋該呼叫點） |
| 既有累積本 | `services/nav_history_gs.py`（`NAV_SHEET_ID`）；A 鏈本身會併入累積表，B 線逐點分辨。累積表出處閘門 `NAV_HISTORY_PROVENANCE_VERIFIED = False` 關閉中：`build_nav_table` 在 `nav_history_shared_reads(skip_reads=True)` 範圍內執行，本次 build 不讀累積表、累積點一律不寫；閘門待客戶裁示才可開 | nav_history_gs.py:103-111（`224f233` 量測）；nav_dividend.py 檔頭 |
| 匯率 | `FX_OBS_DATE_RULE_VERIFIED = False` ⇒ `fx_twd_per_usd` 不取數、不寫列；alo 市值基準就算有 nav 也缺匯率（`c15073d` 時狀態） | `services/v2_tables/market_indicator.py:63-68` |
| set 文案 | SET-0 `TEXT_PENDING_NAV_DIVIDEND`（:28，只在 nav 與 dividend 都 pending 時印，:348-349）；SET-1 `TEXT_REASON_KIND_PENDING`（:29）；SET-2 `TEXT_REASON_TIER_PENDING`（:30）；SET-5 `TEXT_TIER_NOT_WIRED`（:47）、`TEXT_SET5_NOTE`「目前只有市場指標可以重新取數…」（:54）（`c15073d` 時狀態） | `ui_v2/set/live.py` |
| 驗收登記 | `ACCEPTANCE.md` 第十一節（設定與診斷頁 SET-0）：SET-0 暫留，等 #3 後 SET-0 與 SET-1／SET-2 一起處理；**未點名 SET-5**（`c15073d` 時）。該節於現行 main 的現況與節號未重驗（基準 `c15073d`；該 SHA 為 main 祖先，GitHub compare） | `ACCEPTANCE.md` 第十一節（依標題定位，不用行號） |

### 1.3 決策紀錄面

| 項目 | 現況 | 出處 |
|---|---|---|
| 49 Q12 | 客戶 2026-09-26 同意：`market_indicator`、`fetch_log` 先落地；`nav`、`dividend` 等到 hld 階段再裁 | `docs/v2/49_data_integration_plan.md:510` |
| 50 | 設定試算表只有三張表，明寫「`nav`、`dividend` 不在本本試算表裡」 | `docs/v2/50_settings_sheet_design.md:26` |
| 交接本 Q12 | 「選 A（不另存，每次開頁即時抓，有快取）」，自陳「repo 內無原文」 | 交接本:2177 |
| B 句 | 客戶核准 set 頁改成「配息尚未接取數來源；淨值即時取得」；在本機分支 `e7f05bd`，未 push；`c15073d` 內查無此句（見 §6） | 交接本:2176 |
| hld 重新取數鈕 | 客戶 2026-10-09 裁示正式畫面拿掉，隨 #905 合併 | 交接本:332 |
| #1 | 已完成（100%） | 交接本:293 |

## §2 未裁缺口

| 代號 | 缺口 | 依據 | 裁定 |
|---|---|---|---|
| G1 | `nav` 要不要落地、落在哪，規格與決策紀錄都沒有可引用的原文 | 49:510「等到 hld 階段再裁」；之後無裁示原文 | **已由 Q-A 裁定**：不存 NAV，各頁需要時即時抓取 |
| G1′ | 交接本「Q12 選 A」是唯一的「不落地」紀錄，但自陳 repo 內無原文；nav_dividend.py:7 已把它當依據寫進程式 | 交接本:2177；nav_dividend.py:7 | **已由 Q-A 裁定**：客戶 2026-10-09 明裁 A，與 nav_dividend.py:7 的依據一致；裁示原文仍在對話中，書面紀錄為本檔 §4 與交接本第 5 節 |
| G2 | 44 內部衝突：SET-5／§3.5「取回的列寫進資料表」vs §5.3「不寫入 `nav`」；SET-5 自己的「來源」欄又只寫 `fetch_log` | 44:1712、1584、2288-2294、1711 | **方向已由 Q-A、Q-B 裁定**（淨值層不寫 `nav`，只寫 `fetch_log`）；44 字面的就地更正仍待做，44 凍結，字句須客戶核准（§3 步 1） |
| G3 | 若落地，存哪一本試算表沒有規格（50 明文不收） | 50:26 | 隨 Q-A 不落地，本缺口不需再定（本組推論） |
| G4 | 不落地時，set 頁拿不到 hld 行程內的即時值 ⇒ SET-1 淨值列結構上永遠空，除非 set 自己取 | 推論，見 §4 Q-C | **已由 Q-C 裁定**：SET-1 淨值列的最近取得時間用 set 頁本次重新取數的取得時間 |
| G5 | 淨值層重新取數要對哪些基金取，沒定 | 44 SET-5 只定層級 | **已由 Q-C 裁定**：只取持倉基金，不擴張到選股池 |
| G6 | 淨值層 `fetch_log` 的顆粒度（一次一列或一檔一列）與部分失敗時的 `outcome` 沒定 | 44 SET-5 判準只要求「新增一列」 | **已由 Q-D 裁定**：一次淨值層取數只記一筆；任何一檔失敗則本次記 `failed`，`message` 保留逐檔原文 |
| G7 | 重新取數後端用 `clear_all_caches` 還是 `global_refresh_all` 未定，兩者都會解除來源冷卻 | 49:539（T5）、49:398 | 未裁（總管自決）；Q-B 只定「清快取後重抓」 |
| G8 | 舊序列（`cache_updated_at`）的列若寫入或上畫面，怎麼標示 | 49:537（T3）；nav_dividend.py:22-26 | 未裁（總管自決；要加畫面字樣時才送草稿） |
| G9 | #867（`nav`／`dividend` L2 轉換層）算不算 #3 進度，未判定 | 交接本:339 | 未裁 |
| G10 | 總藍圖 #3 依賴欄「卡在 #1」已過時（#1 已完成） | 交接本:295、293 | 已於交接本第三十五次更新改為「無」 |

裁定欄出處：客戶 2026-10-09，經協作助手轉達，repo 內無原文。

## §3 實作步驟（依依賴排序）

| 步 | 內容 | L1 | L2 | L3 | 動 44 | 新來源 | 需客戶裁 |
|---|---|---|---|---|---|---|---|
| 0 | 客戶裁 Q-A～Q-D（§4） | — | — | — | — | 否 | 已裁：Q-A～Q-D 皆 A（客戶 2026-10-09） |
| 1 | 依 Q-A／Q-B 把 44 的 G2 衝突就地更正（SET-5 規則與來源欄、§5.3 禁令、§3.5 一句）；交接本 G10 依賴欄更正 | 否 | 否 | 否 | **是** | 否 | 依裁示落字（方向已定為不寫 `nav`；44 凍結，字句仍須客戶核准；G10 已於交接本第三十五次更新改完） |
| 2 | L2 新增淨值層重新取數（依 Q-B／Q-C／Q-D 裁示）：清 `nav_dividend.CHAIN_CACHED_FUNCTIONS` 所列的 A 鏈 L1 快取（含 `fetch_nav`） → **只取持倉基金**（經 `fund_keys::resolve_full_keys` 解代碼，現成，hld/source.py:71）→ `nav_dividend.build_nav_table` 重取（走 A 鏈，見 §0 第三點）→ 寫**一筆** `淨值` 層 `fetch_log`（`open_fetch_log("淨值")`）；任一檔失敗則該筆 `outcome` 記 `failed`、`message` 逐檔保留原文（經遮蔽）；**不寫 `nav` 表**。清快取的實作細節（G7／T5）仍屬總管自決 | **是**（M-1 最小修改：`nav_metrics.fetch_nav` 退回預存時掛即時失敗原文，`b1e4bbf`） | **是** | 否 | 否 | 否 | 已裁（Q-C、Q-D 皆 A） |
| 3 | L2：`WIRED_TIERS` 加淨值；`PENDING_TABLES` 是否移除 `nav` 由總管依 Q-A 決定（連動 alo，見 §5） | 否 | **是** | 否 | 否 | 否 | 否（總管自決） |
| 4 | L3：set `refetch()` 接淨值層；SET-1 淨值列依 Q-C 用本次取得時間；alo `nav` 是否改即時取（市值基準仍缺匯率）：決定不做（見 §0） | 否 | 否 | **是**（已授權，`47406e2`） | 否 | 否 | 否（L3 授權已於客戶 2026-10-09 取得） |
| 5 | SET-0/1/2/5 新文案出草稿送客戶（Q-E） | 否 | 否 | **是** | 否 | 否 | **是**（草稿見 §7，客戶 2026-10-09 已核准） |
| 6 | 改測試（§5）＋獨立稽核 | 否 | — | — | 否 | 否 | 否 |

表內狀態依客戶 2026-10-09 裁示；出處：客戶 2026-10-09，經協作助手轉達，repo 內無原文。授權與實作狀態見 §0 第二點。

## §4 客戶裁示（2026-10-09 已裁）

> 客戶 2026-10-09 裁示 Q-A～Q-D 皆 A、Q-E 依裁示出草稿（出處：客戶 2026-10-09，經協作助手轉達，repo 內無原文）。下列各題的「A」即總管推薦案（裁示字句與推薦內容逐點相符，對照由本組判讀）；裁示補在每題第一行。

### Q-A　淨值存不存、存哪

- **已裁：A（客戶 2026-10-09）** —— 不存 NAV，各頁需要時即時抓取
- **為何 SSOT 決定不了**：44 自相矛盾（G2）；49 Q12 把它延到 hld 階段（49:510）；交接本的「選 A」無 repo 原文（G1′）。
- **總管推薦 (1) 不落地，各頁需要時即時取（L1 有日快取）**。理由：與 hld 現況一致（nav_dividend.py:7-9）、不觸發 §5.3 禁令、不必新開試算表分頁、不必定 G3／G8。代價：G4（set 頁要自己取）、無歷史累積。
- (2) 落地到設定試算表新分頁 —— 要改 50:26 的明文排除。
- (3) 落地到其他試算表 —— G3 無規格。

### Q-B　淨值層「重新取數」寫不寫 `nav`

- **已裁：A（客戶 2026-10-09）** ——「重新取數」不寫 `nav`；清快取後重抓，並記一次取數紀錄
- **為何 SSOT 決定不了**：SET-5 規則寫「寫入資料表」，SET-5 來源欄與 §5.3 只容許 `fetch_log`（G2）。
- **總管推薦 (a) 不寫 `nav`，只清快取重取並寫 `fetch_log`**。理由：與 Q-A (1) 一致；SET-5 判準（44:1716：`fetch_log` 新增一列、`user_setting` 列數不變）在 (a) 下可驗。
- (b) 寫入 `nav` —— 前提是 Q-A 選落地。

### Q-C　set 頁淨值層對哪些基金取、SET-1 從哪讀

- **已裁：A（客戶 2026-10-09）** —— 淨值層只抓持倉基金；SET 對應最近取得時間使用本次取得時間；不擴張到選股池
- **為何 SSOT 決定不了**：44 SET-5 只定層級，沒定對象（G5）；不落地時 SET-1 無表可讀（G4）。
- **總管推薦 (i) 取持倉表上的基金；SET-1 淨值列填該次重新取數的 `fetched_at`**（未按過則照現況顯示未取得）。理由：持倉是 hld 已在用的清單，代碼解析現成。
- (ii) 取持倉＋關注清單 —— exp 尚無正式入口，清單來源未定。

### Q-D　部分失敗的燈號語意

- **已裁：A（客戶 2026-10-09）** —— 一次淨值層取數只記一筆；任何一檔失敗則本次記失敗，訊息保留逐檔原文
- **為何 SSOT 決定不了**：44 只要求失敗原文寫進 `fetch_log.message`（44:1712），沒定一次取多檔時部分失敗怎麼記（G6）。
- **總管推薦：一次重新取數記一列；任一檔失敗 `outcome` 記 `failed`，`message` 逐檔列原文（經遮蔽）**。理由：與市場指標層一次一列的現行寫法同形；記 `failed` 不會把部分失敗講成成功。
- 另一選項：一檔一列 —— 列數隨持倉數放大，SET-2 顯示也要跟著改。

### Q-E　SET-0/1/2/5 新文案

- **已裁（客戶 2026-10-09）** —— 依 Q-A～Q-D 裁示提出 SET-0／SET-1／SET-2／SET-5 文案草稿；涉及 44 新文案仍須客戶核准，不能自行實作。草稿見 **§7**（客戶 2026-10-09 已核准；經總管轉達，repo 內無原文；出處：交接本 2026-10-09 已裁示第 28 點〔索引編號 `H5-1009-28`，要點轉述；無 DEC 編號〕）
- **為何 SSOT 決定不了**：`c15073d` 時四塊文案都是「尚未接上」語意（set/live.py:28-30、47、54）；B 句後半「淨值即時取得」只在 Q-A 選 (1) 時為真；ACCEPTANCE 十一節只點名 SET-0/1/2，但 SET-5 兩句（`TEXT_TIER_NOT_WIRED`、`TEXT_SET5_NOTE`）同樣會受影響。
- **總管推薦：Q-A、Q-B 裁定後，四塊文案一次出草稿送審**（含 SET-5），不分批改，避免同頁互相矛盾。

### 屬總管自決（不送客戶）

G7 清快取方式（T5）；G8 舊序列標示（只有要加畫面字樣時才送草稿）；`PENDING_TABLES` 與 alo 連動處理；代碼→`full_key` 沿用 `fund_keys`。

## §5 測試連動清單（歷史；靜態推論，未實跑；行號已漂移，不作現行清單——現況：`tests/ui_v2/test_alo_source.py:195` 已劃掉 `"nav" in pending_tables`；`tests/ui_v2/test_set_live_logic.py:851` 現斷言 `"淨值" in WIRED_TIERS and "nav" not in PENDING_TABLES and PENDING_TABLES == ("dividend",)`；`:207`／`:214`／`:219` 現況未核）

拿掉 `PENDING_TABLES` 的 `nav` 或改變 set 文案時會連動：

| 測試 | 斷言 |
|---|---|
| `tests/ui_v2/test_alo_source.py:133` | `"nav" in out["notes"]["pending_tables"]` |
| `tests/ui_v2/test_hld_live_assemble.py:526` | `"nav" in _PENDING_TABLES` |
| `tests/ui_v2/test_set_live_logic.py:207`、`:214`、`:219` | SET-0／SET-1／SET-2 的 pending 文案 |
| `tests/ui_v2/test_set_live_page.py:168` | 頁面含上列文案 |

另有 `tests/ui_v2/test_alo_live_logic.py:286`、`tests/ui_v2/test_alo_live_page.py:160` 在說明字串提到 `PENDING_TABLES` 含 `nav`，是否會因此失敗**未判讀**。SET-5 文案若改，相關斷言**未盤點**。

## §6 本檔由誰產出、誰驗過、未查證處（`CLAUDE.md §-2` 規則 6）

- **產出**：文件組單組撰寫；素材來自總管轉述的兩組調查（程式碼角度、規格角度），兩組皆為單組判讀，**未經第二組驗證**。
- **本組以 `git show c15073d:<path>`／`git grep … c15073d` 抽查的 6 點**：
  - (a) 44 §4.2 `nav` 欄位：**對上**，44:1791（標題）-1805（判準）。
  - (b) `PENDING_TABLES`、`WIRED_TIERS`：**對上**，settings_store.py:69、71。
  - (c) hld 即時取、不寫表：**對上**，hld/source.py:73 → nav_dividend.py:487 → nav_metrics.py:257；nav_dividend.py 內查無試算表寫入呼叫（`grep -n "write\|gspread\|open_fetch_log\|sheet"` 只命中字串處理的 `append`）。
  - (d) 設定試算表無 nav 分頁／寫入函式、`SOURCE_TIER_VALUES` 含「淨值」：**對上**，settings_sheet_repository.py:61-64、97-102、105。
  - (e) 44 衝突：**對上，補一處**。§5.3 原文不是「淨值唯讀」字樣，而是「四張表的內容不由本儀表板產生，本儀表板只讀它們」（44:2289）與元件判準（44:2294）；另 SET-5 自己的來源欄只寫 `fetch_log`（44:1711），與同塊規則欄（44:1712）也不一致。
  - (f) 49 Q12 與交接本：**對上**，49:510、交接本:2177。
- **與調查回報不符、以實測為準處**：
  - 調查組 A 稱「Morningstar/Yahoo/FundClear 路徑可自報幣別」。本組抽查 `repositories/fund/sources.py:169`、`:236`、`:507`、`:974`（`c15073d`），幣別欄在缺值時填預設值（`"USD"`／`"TWD"`）；#923（merge `4cd7bf8`，2026-10-10「幣別未知不等於 USD」；分別在 `e3e4d78`（:171、:238 與 screener 的 fail-closed）、`6375679`（:511）、`ce3b731`（:983 幣別只信硬編表），本組以 `git blame 224f233 -- repositories/fund/sources.py` 實查）之後，那四行所在的 `_src_fundclear_meta`、`_src_fundclear_div`、`_src_allianzgi_meta` 缺值改填空字串，`_pool_secid_lookup` 改為幣別未知就不呼叫晨星 screener（本組讀 `224f233` 的 sources.py，四處約在 :171、:238、:511、:983，行號會漂移）；結論不變，且 #946 起 B 線連 A 鏈回的幣別也一律不採用。依 nav_dividend.py:11-13「預設值一律不收」不能當來源自報；且 `fetch_nav` 本身不帶幣別（nav_dividend.py:14）。**本檔未採用該說法。**
  - 客戶核准的 B 句「淨值即時取得」在 `c15073d` 的 `.py` 內查無（`git grep -n "淨值即時取得" c15073d -- '*.py'` 無輸出）；分支 `e7f05bd` 在本機不存在（`git show e7f05bd` 報 bad object），本組無法查證其內容。
- **讀 `nav` 的塊清單**以下列指令得出 12 塊（repo 根執行）。只抓「來源」列寫法，其他欄提到 `nav` 的塊不在其內：

  ```
  git show c15073d:docs/v2/44_fund_ui_ssot.md | awk '/^#### 塊 /{b=$3} /^\| \*\*來源\*\*/{ if ($0 ~ /`nav[.`]/) print NR": "b}'
  ```
- **未查證**：G4 為推論；§5 測試連動未實跑；`TEXT_SET5_NOTE` 等文案改動的測試面未盤點；`services/nav_history_gs.py` 的欄位語意與 44 是否對得上、是否屬未登錄的 L2 直呼 gspread 負債，本組未讀，沿用調查組 A 的說法、**不作結論**；`fetch_nav` 失敗退避與「清快取會解除冷卻」只引 49:398 原文，未實測。

## §7 SET-0／SET-1／SET-2／SET-5 文案草稿（已核准 2026-10-09，實作 `47406e2`）

> 客戶 2026-10-09 核准本節文案，並授權 #3 淨值層 L2／L3 實作（經總管轉達，repo 內無原文）。實作 commit `47406e2`；第 4 列的時間取 `fetch_log` 淨值層最近一次 `ok` **且 `row_count` 大於 0** 那一筆的 `started_at`（0 列的 `ok` 沒有取得任何淨值；之後的失敗紀錄不取代它；從未成功 → 「⬜ 資料未備」）。即時網址全敗、L1 退回預存舊序列的那一檔記為本次失敗：客戶裁示 M-1 採 A、授權 L1 最小修改（`b1e4bbf`），`message` 用 L1 既有的即時網址失敗原文（經遮蔽），舊值仍照常交給 hld，SET-1 時間不因此前進。

> **性質**：本節是 Q-E 的草稿，客戶已核准；涉及 44 新文案仍須客戶核准，不能自行實作（客戶 2026-10-09 明示）。
> **基準**：現行字句與印出條件讀自 `7397360`（`ui_v2/set/live.py`、`ui_v2/set/logic.py`；該兩檔在 `c15073d` 與 `7397360` 之間無變更，本組以 `git diff --stat c15073d 7397360 -- ui_v2/set` 實查，無輸出）。行號會漂移，引用前請現場重跑。
> **前提**：Q-A～Q-D 皆 A（見 §4）。下表「印出條件」以語意寫（例：「淨值已接上」＝`淨值` 在 `wired_tiers`），不綁 `PENDING_TABLES` 是否移除 `nav`（那是 §3 步 3 的總管自決，連動 alo）。

| # | 塊 | 常數（`7397360` 行號） | 現行字句 → 現行印出條件 | 草稿字句 | 草稿印出條件 | 標記 | 理由 |
|---|---|---|---|---|---|---|---|
| 1 | SET-0 | `TEXT_PENDING_NAV_DIVIDEND`（live.py:28；條件 :348） | 「淨值、配息尚未接取數來源」→ `nav` 與 `dividend` 皆在 `pending_tables` 才印 | 「配息尚未接取數來源；淨值即時取得」 | 配息尚未接上（`dividend` 在 `pending_tables`）就印，不再看 `nav` | **沿用**（客戶 2026-10-02 核准的 B 句；交接本第 5 節〈已裁示（2026-10-02）〉B 那一條；原分支 `e7f05bd` 的條件同此） | Q-A 裁不存、即時取，B 句後半「淨值即時取得」自此為真；配息仍待接，前半照留 |
| 2 | SET-1 淨值列 | `TEXT_REASON_KIND_PENDING`（live.py:29；條件 :357） | 「原因：這一類的存放處尚未接上，暫無取得時間」→ 該類無列且其表在 `pending_tables` | **不印** | 淨值列一律不印；尚未取過時由 44 既有空狀態接手：三欄皆「⬜」並掛「資料未備」徽章（logic.py:641-643） | **不印**（44 既有模板接手） | 淨值已接上，「尚未接上」為假；空狀態 44 已有模板，不寫新句 |
| 3 | SET-1 配息列 | 同上 | 同上 | 原句不變 | 同現行 | **沿用**（★2，客戶 2026-09-26 核准草稿） | 配息仍待接 |
| 4 | SET-1 淨值列 | 新常數（暫名，比照 `TEXT_MI_TIME_SCOPE`，live.py:32） | 無 | 「這個時間是 set 頁最近一次重新取數淨值的時間，不是持倉頁畫面上那一份的時間」 | 淨值列有時間（非空、非讀取失敗）才印 | **新字（客戶 2026-10-09 已核准；經總管轉達，repo 內無原文；出處 `H5-1009-28`，無 DEC 編號）** | Q-C：SET-1 淨值列用 set 頁本次取得時間；淨值不存表，持倉頁每次開頁自己取，兩個時間不是同一份。句型比照已核准的 ★4（市場指標），只把「取數存入」改成「重新取數淨值」（淨值不存入） |
| 5 | SET-2 淨值層 | `TEXT_REASON_TIER_PENDING`（live.py:30；條件 :375-377） | 「原因：這一層級的取數尚未接上」→ 該層無紀錄且未接上 | **不印** | 淨值已接上後條件自然不成立；無紀錄時由 44 既有空狀態接手：「⬜」並掛「資料未備」徽章（logic.py:762-764） | **不印**（44 既有模板接手） | 同第 2 列 |
| 6 | SET-2 配息層、其他層 | 同上 | 同上 | 原句不變 | 同現行 | **沿用**（★2） | 配息與其他仍待接 |
| 7 | SET-2 淨值層失敗 | 無常數（顯示 `fetch_log.message`） | — | 不擬新字：訊息欄照現行顯示 `fetch_log.message` 原文；逐檔原文的串接格式建議沿用現行 `masked_errors` 的「鍵: 值」逐行寫法（live.py:181-182） | Q-D：任一檔失敗 `outcome` 記 `failed` | **沿用**（現行格式；串接格式屬 L2 實作，未定） | Q-D 要求逐檔保留原文；串接用的符號會原樣上畫面，若實作時要加任何說明字樣，須另送草稿 |
| 8 | SET-5 | `TEXT_TIER_NOT_WIRED`（live.py:47；條件 :156-157） | 「這一層級的取數尚未接上」→ 選到的層級不在 `wired_tiers` | 原句不變 | 同現行；選「淨值」時因已接上而不再印 | **沿用**（★8） | 配息、其他仍未接上 |
| 9 | SET-5 | `TEXT_SET5_NOTE`（live.py:54；恆印，:459） | 「目前只有市場指標可以重新取數；取回的列存進設定試算表，市場總覽頁不會因此重新整理。」→ 恆印 | 「目前市場指標與淨值可以重新取數。市場指標取回的列存進設定試算表，市場總覽頁不會因此重新整理；淨值只取持倉基金，除了記一筆取數紀錄，不寫入任何表。」 | 恆印（同現行） | **新字（客戶 2026-10-09 已核准；經總管轉達，repo 內無原文；出處 `H5-1009-28`，無 DEC 編號）**；其中「取回的列存進設定試算表，市場總覽頁不會因此重新整理」沿用現行字句 | 「目前只有市場指標」自淨值接上起為假；後半照 Q-B（不寫 `nav`、記一次取數紀錄）、Q-C（只取持倉基金）、Q-D（只記一筆）寫成事實句；不新增按鈕或元件 |
| 10 | SET-5 結果行 | `TEXT_RUNNING`／`TEXT_DONE`／`TEXT_DONE_NOT_LOGGED`／`TEXT_DONE_EMPTY`（live.py:48-52）；失敗行 `logic.fetch_failed_text` | 「取數中：{tier}」等 → 依結果 | 原句不變，`{tier}` 帶「淨值」 | 同現行 | **沿用**（★8；失敗行為 44 既有「⛔ 取數失敗：<訊息原文>」） | 不需新字 |

**新字合計 2 句**（第 4、9 列），未超過 6 句上限。草稿字句內不含命令句（交接本第 5 節〈已裁示（2026-10-02）〉A 那一條：不准用「請…」）。

**總管推薦理由**：整批採用 —— 新字只 2 句，其餘沿用已核准字句或交給 44 既有空狀態模板，同頁不再並存「淨值尚未接上」與「淨值即時取得」兩種互相矛盾的說法。

**待定、不在本草稿內**（登記，不作決定）：
- 持倉基金為空時，若 L2 以「回空」回報，現行結果行會印「取數完成：淨值，回應為空」、SET-2 訊息欄會印「回應為空」；這兩句是否貼切，實作時由總管判定，要改字須另送草稿。

**實作時已定**：
- SET-1 淨值列「本次取得時間」在頁面重新整理後讀 `fetch_log` 淨值層最近一次 `ok` 且 `row_count` 大於 0 那一筆的 `started_at`；沒有這樣的紀錄 → 44 既有「⬜ 資料未備」。
- 部分失敗（記 `failed`）的那一次不更新 SET-1，淨值列保留上一次有列的 `ok` 時間；失敗由 SET-2 顯示。

**本節由誰產出、誰驗過**（`CLAUDE.md §-2` 規則 6）：文件組單組撰寫，**未經第二組驗證**。現行字句、常數行號與印出條件為本組實讀 `ui_v2/set/live.py`、`ui_v2/set/logic.py`（`7397360`）；B 句字句與「不准用「請…」」裁示為本組在交接本內以字面搜尋確認；「原分支 `e7f05bd` 的條件同此」引交接本記載，`e7f05bd` 本機不存在，本組無法查證其內容。

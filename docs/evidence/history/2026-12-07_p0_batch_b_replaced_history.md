# P0 批 B：r06 取代整合前原文（逐字搬移；NOT CURRENT）

來源：各檔 @ main `d672b9a7`。逐字搬移；sha256／bytes 見區塊標記。**NOT CURRENT**：現行條文見原位；依據 `DEC-2026-12-07-08`。


<!-- BLOCK-BEGIN id=B17-R06-F5 source=docs/design/new_ui2_current_target_r06_2026_12_07.md@d672b9a7 lines=8-8 sha256=3e5b004a3b2693123097fb54eac1ac93267c1ceb36a682752620753b297329c4 bytes=1218 -->
基金八類：market（指數/基準/波動/資產）、rates（政策利率/公債）、fund（識別/級別/類型/風險/費用/基準）、nav（歷史NAV/日期/幣別/報酬/回撤）、holdings（底層持倉/區域/產業/配置及本人持有）、dividend（日期/金額/幣別/級別）、fx（原幣/計價幣/換算日/匯率）、macro_cycle（通膨/成長/循環/領先）。保留三主題風險防禦/現金流/趨勢觀察。基金保單 CHUBB 11欄及現金流/XIRR/再投入保留自身算法，不套ETF；Q05等現行門檻待裁。F5 B c7478777131/G c7478810655/AI2 c7478815481：六類精確母集、去重、來源權利、發布節奏待核；以私人持倉清單作四類分母仍是具名私人資料用途待裁，本次不放行（不落repo/cache/外送）。既有 market/rates VM 語意不擅改，D2/G2/Phase7/E producer/R2 UNKNOWN/R3 R4 False/LIVE_ENABLED=False/白名單、Gate-M、#1344/#1389 HOLD 不變。D3 c7471411671、D1–D5 c7477770308（12具名色值、S1+S2 八條件、資料健康下方外觀區、scoped CSS）、有限授權c7477618770、統一c7477858953仍有效；不將新目標當新權利/未核色碼/Copy/儲存。frozen44/57與原在途C writer不動。
<!-- BLOCK-END id=B17-R06-F5 -->

<!-- BLOCK-BEGIN id=B17-S132P1 source=PROJECT_RULES.md@d672b9a7 lines=829-829 sha256=d3f08a751417f1b358d63d575def3be26bbad830a2556a7da4e70a7c6a59ad76 bytes=1956 -->
1. **五頁資訊架構與職責（現行）**：已核產品目標頁集合＝📊 市場／🎯 標的／💼 持有／👤 我的／🗂 資料與設定（依序；客戶 [`7471691818`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7471691818)、`DEC-2026-12-07-03`；r05 [`7454800534`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7454800534)；S0 amendment `docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md`）；基金原獨立 AI 總結頁整併至各投資頁的單頁級分析與「我的」綜合決策區；「我的」＝可見不可進＋既有「開發中」。**runtime 事實（辨識未落地狀態，不是施工命令）**：main 實碼 `ui_v3/shell/registry.py::IA_PAGES` 目前為 🌍 市場與趨勢、💼 我的資產、🔍 找基金、🤖 AI 投資總結（Phase 7 前導覽可見但不可點，不註冊頁面；`docs/v2/80` 第 7.4 節）、⚙️ 設定（順序 `mkt／ast／exp／ai／set`；`DEC-2026-10-29-06`、`DEC-2026-10-29-07`；`docs/v2/80` 第 7 節）；A 的頁名實作合併後以 registry 為準並更新本句。資產配置與持股能力整合進持有頁為頁內區段，**不是 top-level page**；舊「資產配置」「我的持股」頁名不得作現行頁名。新功能優先歸入既有五頁的正確職責，不因單一新功能輕易增加第六頁（客戶原字；「不輕易」非絕對禁止，絕對禁止為執行組讀法、可被客戶推翻）；頁面名稱與主要責任保持穩定；不以 API／資料源／模型限制或「程式比較好接」改造資訊架構。（`superseded:` `DEC-2026-10-27-02` 舊五頁敘述、`DEC-2026-10-24-02` 舊頁序；舊句逐字見 `docs/evidence/history/2026-11-03_project_rules_and_v2_81_superseded.md` 區塊 P1；「Phase 7 前不掛導覽」舊句見 `docs/evidence/history/2026-11-04_after_1136_handoff_backlog_superseded.md` 區塊 P3，NOT CURRENT。）
<!-- BLOCK-END id=B17-S132P1 -->

<!-- BLOCK-BEGIN id=B17-HO source=docs/HANDOFF.md@d672b9a7 lines=74-74 sha256=7b566b40f5681b407a723905c3009547213aa09a41a7ec6e454ff02f7bffd3da bytes=975 -->
- 唯一下一個全域 NEXT 仍為 BL-0545（BLOCKED，不要求客戶提供真實資料）。**五頁現況（2026-11-17；快照，目標頁集合已由 CURRENT_TARGET r05 [`7454800534`](https://github.com/linchen-20200325/my-Fund-dashboard/issues/1296#issuecomment-7454800534) 取代，見 `PROJECT_RULES.md` 13.2 第 1 點目標更新註；[A] 未完成，不宣稱 UI 已變更）**：🌍 已掛 registry／`app_preview`（Preview-only）；💼 僅 poc FAKE（A00～A60）未掛；🔍 僅 S0 純函式 `exp_counts`，S2-T0 暫緩（`DEC-2026-11-14-08`），無頁（2026-11-18：另有 `poc/fund_search_fixture_preview` 離線 FAKE〔#1267／#1268 已合併〕；B2 S2-T0 內部切片已建於 PR #1270〔draft〕但未接線、未掛頁）；🤖 Phase 7 前不可進、無核准線框、registry 程式強制擋；⚙️ 僅 `poc/nas_diag_preview` 離線 FAKE，掛載／探測待 BL-0550；逐頁對照見 `docs/evidence/new_ui2_five_page_status_2026_11_17.md`。
<!-- BLOCK-END id=B17-HO -->

<!-- BLOCK-BEGIN id=B17-S0-R1 source=docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md@d672b9a7 lines=11-11 sha256=7a5269551f549667b9584e1d188dc675972dd00f7e5e50558c9c94071f2f542a bytes=605 -->
| 1 | 頁集合 | 市場／標的／持有／我的／資料與設定 五頁；移除獨立 AI 頁方向，改由各投資頁頁底承接；「我的」採 G1：可見不可進＋既有「開發中」，不造空殼 | 現行 `ui_v3/shell/registry.py` 頁集合與短標（A 彙整所列，本檔未重驗） | 頁可見≠已掛載；帳號放「我的」僅放置題，不改 Auth／OAuth／Active Sheet／私人資料隔離；不得以頁名暗示資料可用；改契約須先於改守衛，守衛改後須負控、不得刪 | 導覽名稱／圖示／短標已核（見下節）；其餘依 Copy Gate |
<!-- BLOCK-END id=B17-S0-R1 -->

<!-- BLOCK-BEGIN id=B17-F5-1 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@d672b9a7 lines=19-19 sha256=4681d7f7f65261ea4f68dfc3dbbe582668c5f455efa32f5cdc1ecd4d44a60233 bytes=1014 -->
| ① 取得完整度 | 分兩層：(a) 類別層＝既有八類；(b) 項目層＝每類「應有項」清單，以該類 L1／L2 已登記 domain／series 鍵為母集（market／rates 取 `DOMAIN_ORDER` 與 `INDICATOR_SPECS` 去重後；去重規則 NV）。分子＝`status==ok` 的項目數；「ok 但證據缺口」（`GAP_FIELDS`＝source／as_of／fetched_at）**另列**，現碼維持「算 ok、另列缺口」 | 無清單的類別，分母顯示「◇ 資料未備」，**不得寫成 0／0 或 100%**；`failed`／`not_configured`／`undetermined` 各自獨立，不合併成單一「未取得」 | ① 六類應有項清單內容；② 已知無核准來源的 domain 是否計入分母；③ 八類以外來源（Cboe／Stooq、FinMind 外資、新聞 RSS、AAII／DefiLlama）是否入分母；④「ok 但缺證據」是否算分子；⑤ 清單內無狀態列（實作暫記 `no_row`）是否獨立計、如何呈現（2026-12-07 登記，O c7473234027／#1400；只登記待裁，不定義） |
<!-- BLOCK-END id=B17-F5-1 -->

<!-- BLOCK-BEGIN id=B17-F5-3 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@d672b9a7 lines=21-21 sha256=bf58e82c39c52857106c053337d7d3d120747cca76491eeba99a597cb64c36de bytes=1065 -->
| ③ 新鮮度 | 分母＝有 `as_of`（資料日）的 ok 列；無 `as_of` 者不判新鮮度。現行僅有 `services/v2_domain/freshness.py::delay_days`（取得日−資料日；**延遲，不是距今**），且現行**新鮮度判定**不讀現在時間（〔文字校正，O nit 2〕：`ui_v3/pages/chrome.py` 另有 `datetime.now` 僅用於顯示日期、非新鮮度判定） | 無 `as_of`＝「◇ 資料未備」；有 `as_of` 無門檻＝只顯示天數與「⬜ 門檻待裁示」，**不判新舊、不寫「正常」** | 新鮮度門檻整組（Q-05）待裁；採「延遲」或「距今」待裁；既有數字（CLAUDE §2.4 三／七日、四五／七五日等）僅為**候選**，不得自動採用，亦不得與快取 TTL（`shared/ttls.py`）混用；實作暫記原因碼 `fetched_at_missing`／`delay_unreadable` 與異常 `negative_delay` 是否成立及字樣；已評估但無可判列（分母 0）如何呈現（不得 0／0、不得「0 項新鮮」）（2026-12-07 登記，O c7473327467／#1401；只登記待裁，不定義） |
<!-- BLOCK-END id=B17-F5-3 -->

<!-- BLOCK-BEGIN id=B17-F5-4 source=docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md@d672b9a7 lines=22-22 sha256=cd5dde601f56c840435f521c73ab729fd7ad2c9d961cf1ca521b3e8be05e2ee1 bytes=542 -->
| ④ OneBrain 分析完整度 | **現況無分母**：`EvidenceBundle` 只有 approved／refused；real＝`admit([])`；無「應讀」母集、無版本、無有效期。分母須待 OneBrain 證據母集與 Digest／版本契約（BL-0527）定義後才成立 | producer 前＝「◇ 資料未備」；`card_status` 只有 partial／insufficient，**沒有「完整」**；反證覆蓋無分母 | 整軸分母與「未讀」狀態待裁；依賴 D2-G2／Digest schema HOLD 與權利核定；**不得先於它們宣稱可顯示完整度** |
<!-- BLOCK-END id=B17-F5-4 -->

# 2026-12-11 GPT 總管核准：BL-0614／設定頁骨架一般文案 11 鍵（逐字）

- **來源**：#1296 comment `7581269117`（2026-12-11 04:40Z【本人正式授權：GPT統一裁定與核准｜12/11｜現行】段）。本人 2026-12-11 正式授權 GPT 總管核准符合正式藍圖、既有核准範圍且不涉及新增風險的一般文案與版面；GPT 於該段核准下列 11 鍵一般文字，不再送本人。
- **性質**：presentation wording（不改資料、來源、公式、門檻、狀態判定或投資語意）。
- **限制（逐項保留）**：「前移句」只在已證真因與日期時顯示；「來源已隔離」不把所有隔離都說權利未證、不把歷史 cache 說成本次取得；設定頁兩區無控件、無真資料、無數字。原非作者 QA／CI／Visual 及其他 Gate 保留。
- **健康中心 8 句（同一核准段「本人發現基金健康未集中」）**：GPT 核准一般字樣「取得完整度」「正確性」「新鮮度」「OneBrain 分析完整度」「尚未評估」「無法判定」「應取得項目尚未確定，無法計算比例」「本次僅有市場與利率的資料狀態」（「無法判定」沿規則表既有 `undetermined`，不另入此表）。
- **落地位置**：`shared/ui_semantics/rules.py`（`APPROVED_WORDING`）；`ui_v3/pages/mkt.py`；`ui_v3/pages/chrome.py`；`ui_v3/pages/settings_health.py`
- **決策登記**：待 C 線於 `docs/DECISIONS.md` 登記（本檔為字樣逐字錨點，不取代 DEC）。

```text
核准字樣（11 鍵）：
1 missing_group_title_named｜▸ 尚未取得（{n} 項）：{names}
2 missing_names_sep｜、
3 reason_nonpositive_excluded｜原值 ≤ 0 已剔除，不納入歸一化
4 note_last_obs_shifted｜{label}：最新一筆（{latest}）為非正值已剔除，改用 {used}
5 flow_title｜決策流
6 reason_source_isolated｜來源已隔離，暫停取數
7 source_isolated_line｜{label}：來源已隔離，本次未取得資料
8 zone_filter_title｜逐項篩選
9 zone_filter_empty｜篩選條件尚未開放
10 zone_log_title｜取數與分析紀錄
11 zone_log_empty｜紀錄功能尚未開放

健康中心核准字樣（7 鍵；「無法判定」沿規則表既有 undetermined）：
12 axis_completeness_title｜取得完整度
13 axis_correctness_title｜正確性
14 axis_freshness_title｜新鮮度
15 axis_onebrain_title｜OneBrain 分析完整度
16 hc_not_evaluated｜尚未評估
17 axis_no_list｜應取得項目尚未確定，無法計算比例
18 hc_partial_scope｜本次僅有市場與利率的資料狀態

健康中心／版面核准字樣（07:41Z 段；SSOT issue 1296 comment 7581269117【12/11 健康中心Copy及NAV混合批次最新裁定】）：
19 hc_filter_category｜類別
20 hc_filter_state｜狀態
21 hc_filter_none｜沒有符合條件的項目
22 hc_diag_title｜進階診斷
23 hc_diag_note｜僅顯示必要狀態代碼，不顯示原始錯誤訊息
24 hc_prefs_title｜通知與外觀偏好
25 hc_notify_unavailable｜通知偏好尚未開放
26 health_field_published｜發布（可得）時點
27 axis_freshness_fields_note｜觀測日、發布時點、取得時點各自獨立，不互相代填；發布規則未核時不判新舊，快取期限不當作新鮮度。
28 axis_delay｜取得日與資料日相差 {d} 天
29 axis_footer_rights｜取得資料不代表來源使用或保存權利已核准
30 shell_status_scope_prefix｜市場與利率（局部）
31 shell_status_local_note｜本次局部狀態
32 health_title｜資料健康度
33 exp_page_title｜🎯 標的
```

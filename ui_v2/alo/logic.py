# -*- coding: utf-8 -*-
"""資產配置純邏輯。零 streamlit import、零網路；舊 repo import：直接 import 為零；經 ui_v2/v2_domain_shim.py 間接使用 services.v2_domain／shared（DEC-2026-11-02-05 NG-2 A）。

所有判定住在這裡；page.py 只負責把 build_page_model() 產出的模型畫出來。
模型慣例：底線開頭的鍵是**機器用**（狀態、色調、層號…），不開頭底線的鍵是**畫面文字**。

規格來源只有 `44` 第三節第四小節（`ALO-0`～`ALO-7`）、它引用的第四節資料表與第五節元件規則。
**`44` 與已拍板線框 `ui_prototype_alo.html` 不一致處一律照 `44`**，逐處登記在 `GAPS`。
`44` 沒寫、不決定就畫不出來的地方，照最保守的畫法做，同樣登記在 `GAPS`，
**不自行發明規格、按鈕、欄位或資料源**。

⚠️ 本頁只呈現**使用者自己輸入的目標**與**算術差距**。不給方向、不排先後、不標哪一組較好（G1†／G3†）。
   2026-10-15 客戶裁示（Phase 1.5）：「不給方向、不排先後」是目前 B 線 v1 的現況（尚未授權方向性輸出），
   不是永久禁令；「不標哪一組較好」照舊。准入條件見 `44` 第七節第三小節之四。
"""

from __future__ import annotations

import csv
import io
import math
from datetime import date, datetime, timedelta, timezone

from .. import page_health, status_class
# 2026-11-02 PORT（`docs/v2/80` 第 3.3 節 (a) a2；客戶 `DEC-2026-11-02-05` NG-2 A）：同鍵加總、最近一筆淨值、
# 匯率對齊、類別歸屬、容許帶判定、目標合計的本體搬到 `services/v2_domain/holdings.py`；本檔原位置保留同名公開符號
# （re-export 或薄包裝），行為不變。經 ui_v2 唯一的 L2 口子 `ui_v2/v2_domain_shim.py` 取用，本檔不直接 import 舊樹。
from .. import v2_domain_shim as _v2d

# ───────────────────────── 缺口與矛盾登記（`44` 沒寫或與線框不一致） ─────────────────────────
#
# ⛔ 每一筆都是**登記，不是動工授權**；本頁照每一筆寫的畫法做，不替 `44` 補規格。
#    代號在程式碼裡被引用的地方，就是那個畫法落地的地方（`test_缺口登記表每一筆都在原始碼裡被引用`）。
GAPS = {
    "ALO-GAP-線框導覽鈕": (
        "線框把 ALO-4 那一枚「前往 Sheets 維護持倉」畫成持倉表不為空時才出現；"
        "44 現行規則欄（2026-09-24 第二十一輪客戶裁示）是持倉表空或不空都出現，線框缺的是持倉表為空的那一種，"
        "44 已登記線框待重繪。本頁照 44。"
    ),
    "ALO-GAP-取數失敗": (
        "資產配置頁八塊的空狀態欄沒有一塊寫出取數失敗那一句；本頁照 44 第五節第五小節「系統錯誤」的通用模板"
        "（⛔ 取數失敗：<訊息原文>，紅）畫在受影響的塊。模板帶的那一枚「重新取數」依同小節「空狀態欄整格為準」不畫。"
        "本頁處理 holding／nav／market_indicator／policy／user_setting 五張表的取數失敗，"
        "依各塊的來源（44 來源欄，加上本頁判讀的依賴，例如 ALO-6 跟著 ALO-4 的基準）判定受影響的塊；其餘表收到才炸。"
    ),
    "ALO-GAP-失敗時導覽鈕": (
        "holding 取數失敗時持倉表是空還是有資料不知道，44 沒寫這一種。本頁判讀：44 現行規則欄空與不空兩種都掛，"
        "不論是哪一種都掛，所以 ALO-4 照掛導覽鈕；但不把它當成空 —— 燈不說尚未建立任何持倉、ALO-4 摘要不寫缺 holding。"
    ),
    "ALO-GAP-燈狀態字": (
        "取數失敗時燈維持灰（44 燈沒有紅），但狀態字不寫「中性」——那會與失敗的文案打架。"
        "本頁改印「狀態：取數失敗」這句事實描述，圖示用 ⛔（與 44 系統錯誤模板同一個圖示，FETCH_FAIL_GLYPH）；這一句是本頁擬的，44 沒寫。"
    ),
    "ALO-GAP-設定取數失敗": (
        "user_setting 取數失敗時，讀它的塊（ALO-1／2／3／4／6／7，ALO-0 經 ALO-2）該長什麼樣 44 沒寫。"
        "本頁照 5.5 系統錯誤模板畫，並且不畫那幾個輸入欄與「⬜ 未設定」——值是取不到，不是沒設定。存檔鈕照舊（其一）。"
        "存檔寫入失敗後下一輪恰逢讀取冷卻時，那一輪同樣不畫輸入欄；使用者打的字由 page.py 暫存，"
        "輸入欄重新出現時帶回（客戶 2026-10-16 裁示方案 B；規則見 live.py「暫存帶回」段）。"
        "讀不到表（raw 為空，含冷卻）只保留暫存；讀得到表但結構有問題時，照表比對（以表為準）；解析不過的鍵也暫存打的字，失敗行同時照舊顯示。"
    ),
    "ALO-GAP-缺匯率從嚴": (
        "market_indicator 取數失敗時，本頁讓整張 ALO-2 進系統錯誤，連只含新臺幣的類別也不算；"
        "44 對缺匯率寫的是只影響含外幣的那一類（其餘類別照算）。本頁對取數失敗從嚴，與缺匯率的畫法不同，據實登記。"
    ),
    "ALO-GAP-深色主題前提": (
        "~~本頁的對比是在 repo 根的 .streamlit/config.toml（base = dark、textColor #e6edf3）之下量的；~~"
        "（2026-10-27 更正，`DEC-2026-10-27-09`，決策者：客戶；有意識的政策變更，不是漏刪：舊句在寫下當時為真，被權衡掉的是「主內容區也深色」）"
        "本頁的對比現在是在 repo 根的 .streamlit/config.toml（base = light、backgroundColor #f6f8fa、textColor #1f2328；側欄另有深色一組）之下量的；"
        "Streamlit 元件（輸入欄、展開區標題、按鈕）的字色來自那份設定，不在本頁檔案裡。換成淺色主題，對比守衛的結論不成立。"
    ),
    "ALO-GAP-燈圖示共用": (
        "已裁結案（2026-09-24，決策者：客戶）：取數失敗改用 ⛔（44 第五節第五小節系統錯誤模板已同步），黃燈仍用 ⚠，"
        "兩者不再共用。舊登記「⚠ 同時用於黃燈與取數失敗、待客戶裁」寫下時為真。"
    ),
    "ALO-GAP-存檔失敗圖示": (
        "44 對存檔寫入失敗只寫「卡上顯示失敗訊息原文」，沒寫失敗框帶什麼圖示。"
        "客戶 2026-09-25 裁示：存檔寫入失敗的框用 ⛔（與取數失敗同一個圖示，SAVE_FAIL_GLYPH ＝ FETCH_FAIL_GLYPH），⚠ 只留給黃燈。"
        "舊畫法（失敗框寫死 ⚠）寫下時是本頁自擬，已依裁示改掉。"
    ),
    "ALO-GAP-保單失敗從嚴": (
        "policy 取數失敗時本頁讓整張 ALO-6 進系統錯誤（紅）；44 ALO-6 來源欄裡 policy 只供保單名一欄。"
        "本頁從嚴，不只把那一欄標失敗，據實登記。"
    ),
    "ALO-GAP-無紅燈": (
        "ALO-0 規則欄只給灰與黃兩色（線框 A-01），燈沒有紅。紅只出現在受取數失敗影響的卡與展開區，燈維持灰、文案照抄 ALO-2 的失敗字串。"
    ),
    "ALO-GAP-燈讀不到差距": (
        "基準未選、或某個有目標的類別差距算不出來（缺匯率、目標比重留空）時，ALO-0 該出哪一句，44 沒寫。"
        "本頁燈為灰，文案取 ALO-2 那一格已經顯示的空狀態字串；不宣稱「各類別皆在容許帶內」。"
    ),
    "ALO-GAP-燈的正負號": (
        "ALO-0 的「差 N 個百分點」帶不帶正負號 44 沒寫（線框 A-22）。"
        "來源欄取的是絕對值、規則欄寫燈不指出方向，本頁印絕對值。"
    ),
    "ALO-GAP-端點": (
        "差距剛好等於容許帶算內還是外，44 沒寫（線框 A-31）。本頁判讀：44 ALO-0 寫「超出容許帶 → 燈為黃」，"
        "相等不算超出，算帶內（燈灰、內外欄寫內）。"
    ),
    "ALO-GAP-同差並列": (
        "帶外有兩個以上類別並列最大絕對差距時，燈的點名方式 44 未寫，本頁全列：依 alo_bucket_names 的順序以頓號列出，"
        "不另造評語。皆在帶內時照 44 寫各類別皆在容許帶內。"
    ),
    "ALO-GAP-灰字落點": (
        "「目標合計 X%」那一行灰字的落點 44 自己登記為待裁（本檔四層結構沒有頁首）。"
        "本頁照規則欄現行字面「頁面頂端」畫在層 1 之上；X 取合計乘以一百（44 標為可推翻）。"
    ),
    "ALO-GAP-新增類別": (
        "ALO-1 要使用者新增與命名類別，規則欄又寫本塊只掛「存檔」一枚；新增一列的元件 44 沒有宣告（線框 A-18）。"
        "本頁不畫新增鈕，目標列只呈現已存的那幾列。"
    ),
    "ALO-GAP-當下值或已存值": (
        "ALO-2 吃 ALO-1 的當下值還是已存值，44 塊下方登記為待裁（其二）。本頁讀已存值，並寫在 ALO-2 卡上。"
    ),
    "ALO-GAP-存檔停用": "「存檔」什麼時候停用 44 沒訂（其一）。本頁三枚存檔都不宣告停用條件。",
    "ALO-GAP-留空列存不存": "比重或金額留空的那一列存不存得下來 44 沒訂（其三）。本頁的假資料照已存的樣子呈現。",
    "ALO-GAP-未分類無目標": (
        "「未分類」那一列沒有目標比重（線框 A-07）。本頁三格畫 ⬜，不當成目標 0，燈也不讀它。"
    ),
    "ALO-GAP-分母": (
        "某類別缺匯率被排除時，其餘類別的分母 44 沒寫（線框 A-09）。本頁分母不含被排除的類別，卡上寫合計未涵蓋。"
    ),
    "ALO-GAP-非美元幣別": (
        "44 全檔唯一的匯率鍵是 fx_twd_per_usd（線框 A-08），而 holding.ccy 不限美元。"
        "~~市值基準碰到新臺幣與美元以外的幣別時本頁炸掉，不自行發明匯率鍵。~~"
        "→ 2026-10-13 狀態更新（有意識的更正，不是漏刪；依據：49 §6.1 Q9 客戶 2026-09-26 同意「新增對應幣別的匯率鍵」）："
        "非美元幣別的匯率鍵為 fx_twd_per_ 加 ISO 代碼小寫（fx_key_for，L2 market_indicator.fx_indicator_key 的字面鏡像），"
        "取 obs_date 規則同美元；缺匯率時該類別照 44 ALO-2 空狀態的既有字面寫「⬜ 資料未備：缺換算匯率 <鍵>」，不炸。"
        "舊句寫下時為真（當時 Q9 未裁）；被推翻的是它的前提。鍵名本身不是 44 原文，44 仍只列 fx_twd_per_usd。"
    ),
    "ALO-GAP-匯率對齊鍵": (
        "ALO-2 來源欄寫取 obs_date 不晚於淨值日的最近一筆，而 market_indicator 表規則寫跨期間對齊一律用 release_date。"
        "本頁照塊規則（obs_date），兩句不一致登記在此。"
    ),
    "ALO-GAP-類別名不符": (
        "holding.bucket 有值、卻不在 alo_bucket_names 裡時怎麼歸，44 沒寫。本頁併入「未分類」並在 ALO-4 另列出來。"
    ),
    "ALO-GAP-內外不著色": "容許帶內外欄著不著色 44 沒寫（線框 A-19）。本頁不著色，純文字。",
    "ALO-GAP-容許帶未設內外欄": "ALO-2 沒有「容許帶未設」這一種空狀態（線框 A-20）。本頁內外欄畫 ⬜ 未設定，差額照算。",
    "ALO-GAP-ALO3目標": "ALO-3 來源欄沒有宣告目標，規則欄卻要算新差額（線框 A-17）。本頁取 ALO-1 的已存目標。",
    "ALO-GAP-ALO3上游": (
        "ALO-2 因持倉表為空或基準未選而沒有列時，ALO-3 該顯示什麼 44 只寫了目標未設那一種。"
        "本頁 ALO-3 照抄 ALO-2 那一格的空狀態字串。"
    ),
    "ALO-GAP-ALO3類別不在清單": (
        "試算輸入點名一個 ALO-2 沒有的類別時 44 沒寫。本頁照 44 第五節「算不出來」模板在該列列尾寫不適用，那一列不生效，不自己開一列。"
    ),
    "ALO-GAP-試算總額": (
        "試算後各類別合計為零或負時比重算不出來，44 沒寫。本頁在 ALO-3 卡上照「算不出來」模板寫不適用，不出任何比重。"
    ),
    "ALO-GAP-新增假設與只掛一枚": (
        "ALO-3 空狀態欄要一枚「新增假設」，規則欄寫本塊只掛「存檔」一枚。本頁照空狀態欄：輸入零列時兩枚都在。"
    ),
    "ALO-GAP-提示文字": "ALO-3 輸入零列時的「提示文字」44 沒給字面。本頁印第四節未設定鍵的字面「⬜ 未設定」。",
    "ALO-GAP-金額標籤": "ALO-3 只給欄名 amount_twd，沒有畫面標籤（線框 A-30）。本頁標籤寫欄名本身。",
    "ALO-GAP-指派欄": "ALO-4 判準點名的「指派欄」44 沒有宣告（44 已登記）。本頁把每檔的類別畫成唯讀表格的一欄。",
    "ALO-GAP-導覽目的地": "「前往 Sheets 維護持倉」要開哪一個位址 44 沒給。本頁的按鈕不接任何連結。",
    "ALO-GAP-導覽改指派": (
        "已裁結案（2026-09-24，決策者：客戶）：44 規則欄把那一枚的用途改為去 Sheets 維護持倉與指派；"
        "同日第二十一輪再裁出現條件為持倉表空或不空都出現（有持倉＝改的場景因此有入口）。"
        "舊登記「出現時沒有指派可改」寫下時為真；按鈕標籤與下方說明都不變。"
    ),
    "ALO-GAP-缺匯率不帶鍵": "ALO-4 的缺換算匯率沒有帶鍵名、ALO-2 的有（線框 A-27）。本頁兩塊各照各自的字面。",
    "ALO-GAP-分母全缺":
        "每一檔都缺基準值時 ALO-2 的分母是 0，44 沒有寫這種情形的畫法。"
        "本頁判讀：缺的理由只有一種時，分母不是「零」而是「沒有」，照 44 5.5「來源缺」模板畫，"
        "理由字串沿用 basis_value 交出來的那一句，不新編。"
        "有值卻加起來不為正~~、或缺值理由不只一種~~ → ~~兩者~~ 44 沒有畫法，照舊 raise。"
        "→ 2026-10-13 更正（有意識的更正，不是漏刪；依據：總管 2026-10-13 派工「非美元不崩頁、缺淨值或缺匯率照實呈現資料未備」）："
        "每一檔都缺基準值而理由不只一種（例：一類缺 nav、一類缺 fx_twd_per_usd、一類缺 fx_twd_per_eur）時，"
        "照 44 ALO-2 空狀態「該類別顯示缺值字面、合計未涵蓋該類」逐類別各寫自己的理由，不再炸；"
        "沒有持倉的目標類別目前比重算不出來，只印 ⬜（不寫 0%，不新編字句）。"
        "舊句寫下時為真（當時真資料走不到這一種）；被推翻的是它的前提 —— 接上淨值後，"
        "美元與非美元匯率都還在閘門後面，這一種在真資料裡會出現，炸掉等於整頁不能用。"
        "2026-09-28 接真資料時才走得到：~~nav 在 L2 是 PENDING_TABLES~~，市值基準下每一檔都沒有基準值。"
        "→ 2026-10-09 狀態更新（不是漏刪）：L2 已把 nav 移出 PENDING_TABLES，但本頁不取淨值（未獲授權），"
        "所以照樣走得到。→ 2026-10-13：本頁已接淨值（客戶 2026-10-13 裁示），只剩淨值缺或匯率缺時走得到。",
    "ALO-GAP-value_kind": "alo_basis 的值在 44 第四節 value_kind 六種裡對不上任何一種。假資料那一列放空，不補第七種。"
        "2026-09-26 客戶裁示，實作層定 alo_basis 為 list 枚舉（成本／市值）；示範模式那一列 value_kind 仍放 None。",
    "ALO-GAP-匯出兩組欄名": (
        "ALO-5 匯出「一份」表格檔，而 ALO-2 與 ALO-3 欄名不同（線框 A-23）。本頁一份檔內兩段，各帶自己的欄名列。"
    ),
    "ALO-GAP-無列判定": "ALO-2 只有一格空狀態時算不算「畫面上無列」44 沒寫（線框 A-24）。本頁判為無列，匯出停用。",
    "ALO-GAP-ALO6基準": "ALO-6 來源欄沒有宣告用誰的基準設定（線框 A-15）。本頁跟著 ALO-4 的已存基準。",
    "ALO-GAP-ALO6幣別": (
        "44 ALO-6 規則欄未列幣別欄（線框 A-16），本頁不顯示幣別欄；基準值一律是新臺幣，格內寫出 TWD。"
    ),
    "ALO-GAP-ALO6表尾": "「各類別內的佔比合計」有幾個類別就有幾個（線框 A-14）。本頁表尾逐類別各印一個，再加總體一個。",
    "ALO-GAP-排除顆粒": (
        "缺基準值時 ALO-2 排除整個類別、ALO-6 只排除那一檔，兩塊的佔總體比例因此不同。本頁照各塊字面，不統一。"
    ),
    "ALO-GAP-來源缺按鈕": (
        "第五節來源缺的模板帶一枚「重新取數」；ALO-2／ALO-6 的空狀態欄沒有寫那一枚，"
        "44 第五節第五小節「空狀態欄整格為準」→ 本頁不畫。"
    ),
    "ALO-GAP-ALO7值格": "alo_target_weights 那一列的當前值怎麼印 44 沒寫（線框 A-13）。本頁印「類別 比重」以全形斜線串起。",
    "ALO-GAP-ALO7兩句相撞": (
        "某鍵從未設定過時，值為空與 updated_at 為空兩句同時命中（線框 A-10）。本頁取值為空那一句（值格未設定、時間格 ⬜）。"
    ),
    "ALO-GAP-ALO7重疊": "ALO-7 與 ALO-1 回答同一件事，44 已登記待裁。本頁兩塊都照畫。",
    "ALO-GAP-時區": "第四節寫顯示時才轉當地時區，當地是哪一區 44 沒寫。本頁顯示 UTC+8 並把時區寫出來。",
    "ALO-GAP-輸入元件": "這一頁的輸入欄與基準二選一不屬第五節五類元件的任何一類（線框 A-26）。本頁照實畫，不硬塞成按鈕。",
    "ALO-GAP-示意標記": (
        "ui_v2/hld 與 ui_v2/exp 在每個數字後面加（示意）（ui_v2/mkt 沒有）；ALO-2 判準要求差額欄只有數字、小數點、正負號與百分點符號，"
        "本頁因此改為頁首一行涵蓋全頁，另在每一塊畫面上有數字的塊各加一行「本塊數字皆為示意值」，不逐數加註。"
    ),
    "ALO-GAP-窄寬度表格": "卡內表格在窄寬度怎麼塌 44 沒寫（線框 A-33）。本頁讓格內文字換行，不出橫向捲動、不藏欄。",
    "ALO-GAP-節判準鏈": (
        "第二節節判準（抽掉被燈讀的卡、其餘核心卡數值不變）在本頁跑不過：燈只讀 ALO-2，ALO-3 也讀 ALO-2（44 已登記）。"
    ),
    "ALO-GAP-來源徽章": (
        "第五節卡片 ok 態要掛來源與新鮮度徽章，而本頁的來源 holding 與 user_setting 沒有 source_tier 與 fetched_at 欄。"
        "本頁不掛，不自己編一個層級。"
    ),
    "ALO-GAP-同類別兩列": "同一張保單同一檔基金登記成兩列而 bucket 不同時該歸哪一類 44 沒寫。本頁炸掉。",
    # ── 以下 2026-10-13 補登（總管同日技術裁定，接真淨值與非美元匯率鍵之後；有意識的登記，不是漏刪）──
    "ALO-GAP-單檔淨值失敗升整表": (
        "本頁沒有逐檔畫取數失敗的位置（hld 有 fund_errors，本頁沒有），44 也沒寫。"
        "任一檔淨值取數失敗，各檔失敗原文遮蔽後以「代碼：原文」串成一句放進 errors[nav]，"
        "照 ALO-GAP-取數失敗走表層失敗：市值基準下 ALO-2／ALO-4／ALO-6 整張畫 ⛔，成本基準不受影響。比 hld 嚴，據實登記。"
    ),
    "ALO-GAP-匯率單位待裁": (
        "非美元匯率鍵的 value_unit 44 沒有宣告；L2 暫寫「新臺幣／<ISO 代碼>」（美元沿用 MKT-3 的「新臺幣／美元」）。"
        "本頁不讀 value_unit。匯率閘門打開前送客戶裁示。"
    ),
    "ALO-GAP-全缺兩種畫法": (
        "每一類都缺基準值時，理由只有一種 → 整塊一個「來源缺」placeholder；理由不只一種 → 逐類別各寫自己的理由（見 ALO-GAP-分母全缺）。"
        "同一種情形兩種畫法，是因為 44 只給了單一理由的模板、沒給多理由的畫法。"
    ),
    "ALO-GAP-全缺合計未涵蓋": (
        "逐類別那一種畫法下，表尾「合計未涵蓋」會列出每一個有持倉的類別 —— 語意是「沒有任何一類被涵蓋、本卡沒有合計」，"
        "不是「其餘類別照算」。44 這一句是為部分缺寫的，全缺時沿用字面，語意據實登記。"
    ),
    "ALO-GAP-多理由並列": (
        "ALO-3 照 ALO-2 那一格的空狀態字串（ALO-GAP-ALO3上游）；ALO-2 逐類別而理由不只一種時，44 沒寫 ALO-3 怎麼並列。"
        "各理由都是 5.5「來源缺」、嚴重度相同，本頁取 ALO-2 列序最先的那一種畫一個來源缺 placeholder，不並列、不新編句子。"
    ),
    "ALO-GAP-ALO4缺匯率字面": (
        "ALO-4 缺換算匯率的那一句不帶鍵名（ALO-GAP-缺匯率不帶鍵），缺歐元等非美元匯率時沿用同一句；"
        "缺的是哪幾個鍵寫在 ALO-4 摘要「缺 …」裡。"
    ),
    "ALO-GAP-基準標籤只寫美元": (
        "BASIS_LABELS 的市值標籤寫「美元依 fx_twd_per_usd 換算」，沒有涵蓋非美元幣別（例 fx_twd_per_eur）。"
        "本輪不得改文案，照舊；待客戶定字。"
    ),
    "ALO-GAP-過期淨值不納入": (
        "本頁沒有淨值新鮮度的位置（加位置要先出線框）。過期或預存淨值（provenance 帶 cache_fallback 或 stale、"
        "~~或淨值列 is_estimated 為真~~ → 或淨值列 is_estimated 不是 False（含缺欄或 None）、"
        "或最新淨值日距今（台灣日曆日）超過 ~~shared/signal_thresholds.py 的 MJ_FRESH_DAYS_YELLOW〔經 contract.NAV_MAX_AGE_DAYS〕~~"
        " → 10 天〔ui_v2/alo/live.py::NAV_MAX_AGE_DAYS；出處 ui_v2/hld/live.py::NAV_FRESH_DAYS_YELLOW，"
        "客戶 2026-10-02 裁示原話「門檻 10 天，非 44 規定，是本輪依長假實況訂的」；第三輪總管裁定，有意識的更正，不是漏刪〕）"
        "目前一律不納入市值：該檔視為缺淨值，畫既有字面「⬜ 資料未備：nav 尚無資料」"
        "（→ 總管 2026-10-13 裁決，狀態更新，不是漏刪：其中因淨值日超過門檻而不納入的那幾檔，"
        "改畫「⬜ 資料未備：最近淨值已超過 10 日」〔天數取 NAV_MAX_AGE_DAYS〕，與持倉體檢頁同一句；"
        "預存序列與推估淨值照舊畫「nav 尚無資料」）"
        "（CLAUDE.md §2.4 禁止靜默返回，fail closed）。新鮮度呈現與理由字面待線框。"
        "淨值日期門檻：44 與 49 都沒有替 ALO 市值基準訂，~~本頁引用既有 SSOT，不自訂數字（總管 2026-10-13 第二輪裁定）~~"
        " → 本頁沿用 B 線既有的客戶裁示 10 天（第三輪）。"
        "殘餘風險：長假超過 10 天時仍會排除；畫面字面「尚無資料」與實況（有資料、只是過舊）不符，待線框。"
    ),
    # ── 2026-10-13 第二輪補登（只登記、不改行為；兩者在 224f233 就已存在）──
    "ALO-GAP-部分缺的內外判讀": (
        "已裁結案（客戶 2026-10-16）：有基準值的類別照常判斷帶內／帶外，缺基準值的類別顯示「⬜ 資料未備」，"
        "不因一個缺值就整張都不判。本頁現行畫法即如此，程式行為未改：缺值列比重格寫「⬜ 資料未備：…」、"
        "差額與內外格寫「⬜」，其餘列照算，卡上註明「合計未涵蓋」；ALO-0 結論燈照舊在有目標的類別缺差距時灰燈不判"
        "（ALO-GAP-燈讀不到差距）。原登記（在寫下當時為真）：部分類別缺基準值時，分母不含被排除的類別（ALO-GAP-分母），"
        "「有目標、沒持倉」的類別畫成 0.0%、差額與容許帶內外照算（常標「外」）—— 那個內外是用不完整的分母算出來的；"
        "44 沒寫這種情形，本頁照舊畫，據實登記。"
    ),
    "ALO-GAP-同類別多理由": (
        "同一個類別內有兩檔以上缺基準值、而且理由不同（例：一檔缺 nav、一檔缺換算匯率）時，"
        "ALO-2 那一格只顯示依持倉順序遇到的第一種理由。44 沒寫並列畫法，本頁照舊，據實登記。"
    ),
}


# ───────────────────────── 常數（逐字引 `44`） ─────────────────────────

STATE_OK = "ok"
STATE_MISSING = "資料未備"
STATE_BIZ = "業務例外"

# `44` 5.2 徽章 `狀態` 那一列的七個字面值（封閉列舉）。
STATUS_BADGE_LITERALS = ("資料未備", "不適用", "取數失敗", "推估", "修正過", "部分缺", "未定義")

# `44` 5.3 按鈕：八類之外沒有第九類。
BUTTON_KINDS = ("取數", "套用", "展開", "匯出", "新增列", "清除", "導覽", "存檔")
# `44` 5.3 禁止欄：這四張表由 Sheets 維護，本儀表板唯讀。
READONLY_TABLES = ("holding", "policy", "nav", "dividend")
_BUTTON_WRITES = {
    "取數": frozenset({"fetch_log"}),
    "套用": frozenset(),
    "展開": frozenset(),
    "匯出": frozenset(),
    "新增列": frozenset(),
    "清除": frozenset(),
    "導覽": frozenset(),
    "存檔": frozenset({"user_setting"}),
}

# `44` 1.2「禁方向詞」—— 2026-10-15 客戶裁示（Phase 1.5）改寫為現況：目前 B 線 v1 沒有授權任何方向性輸出，
# 本字表是**現況守衛**（掃畫面文字，驗「沒有未授權方向性輸出」），不是永久產品禁令。
# 日後經正式規格核准、證據足夠、新鮮度與出處合格的方向性輸出塊，走帶證據的准入路徑
# （`44` 第七節第三小節之四），不是把字從這裡拿掉了事。字表內容與掃描行為本輪一字未改。
FORBIDDEN_DIRECTION_WORDS = (
    "買進",
    "賣出",
    "加碼",
    "減碼",
    "調升",
    "調降",
    "汰弱留強",
    "逢低",
    "停利",
    "停損",
)
# `44` 1.2：禁箭頭（2026-10-15 照舊保留：不得用箭頭偷偷取代尚未核准的方向性模型）。
FORBIDDEN_ARROWS = ("↑", "↓", "▲", "▼")
# 比 `44` 1.2 更嚴的補充（總管 2026-09-24 裁定加入，只能更嚴、不能更鬆）；2026-10-15 起同屬現況守衛，語意同上。
FORBIDDEN_ADVICE_WORDS = ("應該調整", "應調", "該調整", "宜調")
# `44` 1.1 節判準：按鈕標籤四個禁詞（2026-10-15 照舊保留：評比語意與這類按鈕動作皆未解禁）。
FORBIDDEN_BUTTON_WORDS = ("一鍵", "最佳", "推薦", "最適")

# 塊名逐字引 `44` 3.4 的八個 `#### 塊 ALO-n｜…` 標題。
BLOCK_TITLES = {
    "ALO-0": "差距結論燈",
    "ALO-1": "目標輸入卡",
    "ALO-2": "目標對照卡",
    "ALO-3": "情境試算卡",
    "ALO-4": "分組定義",
    "ALO-5": "試算結果匯出",
    "ALO-6": "歸屬明細",
    "ALO-7": "目標修改紀錄",
}
BLOCK_LAYERS = {
    "ALO-0": 1,
    "ALO-1": 2,
    "ALO-2": 2,
    "ALO-3": 2,
    "ALO-4": 3,
    "ALO-5": 3,
    "ALO-6": 4,
    "ALO-7": 4,
}
# 各塊「回答什麼」。ALO-7 取的是現行那一句（舊那一句在 `44` 已劃線退役）。
ANSWERS = {
    "ALO-0": "我這一季需不需要打開這一頁細看",
    "ALO-1": "我自己寫下的目標比重是多少",
    "ALO-2": "各類別現在離我的目標差幾個百分點",
    "ALO-3": "如果我照自己想的數字動一筆，比重會變成多少",
    "ALO-4": "這些檔是怎麼被歸到那幾個類別的",
    "ALO-5": "我剛才看到的這張對照表，怎麼帶走",
    "ALO-6": "ALO-2 那幾個比重，是哪幾檔加起來的",
    "ALO-7": "現在的目標配置是什麼",
}

PAGE_TITLE = "⚖️ 資產配置"
# 44 逐字「我目前的分布，和我自己寫下的目標，差多少」
PAGE_ANSWERS = "我目前的分布，和我自己寫下的目標，差多少"
# `44` 3.4 頁首「不負責什麼」那一行，拆成三句。
NOT_RESPONSIBLE = (
    "不挑標的（那是標的探索）",
    "不產生再平衡動作（G1†）",
    "不談單檔績效好壞（那是持倉體檢）",
)
REDLINE_MARKS = ("G1†", "G2†", "G3†")

# ── 畫面文案（每一句都逐字取自 `44` 現行文字；`test_44逐字的文案常數每一句都在現行文字裡`） ──
TEXT_NO_HOLDING = "尚未建立任何持倉"
TEXT_NO_TARGET = "尚未設定目標"
TEXT_NO_TOLERANCE = "尚未設定容許帶"
TEXT_ALL_IN_BAND = "各類別皆在容許帶內"
# 「配置差距無法判定」：BL-0525 Batch D 合併頁一句主判讀既有的字（原定義在 `ui_v2/asset/overview.py`，D-10 C2），
# 自客戶 2026-10-30 裁示（`DEC-2026-10-30-04` F-13／F-14／F-19）起 `ALO-0` 也用它（字面不變，只把定義搬到這裡，overview 改引用）。
TEXT_UNDECIDABLE_GAP = "配置差距無法判定"
TEXT_INTRO = "以下依序：目標 → 對照 → 試算"
TEXT_GOTO_SHEETS = "前往 Sheets 維護持倉"
TEXT_SHEETS_READONLY = "持倉資料在 Sheets 維護，本儀表板唯讀"
TEXT_UNSET = "⬜ 未設定"
TEXT_NOT_READY = "⬜ 資料未備"
# D-3 第三輪補（總管派工；`DEC-2026-10-30-04` F-18）：有持倉列被略過時，各處「N 檔」的件數那一段改這一句 —— 既有字型
# 「⬜ 資料未備：‹資料類›」（正式模式 ◇），資料類取 `page_health.DATA_CLASSES["holding"]`；同 `ui_v2/hld/logic.py::OMITTED_SUMMARY`。
TEXT_OMITTED_COUNT = f"{TEXT_NOT_READY}：{page_health.DATA_CLASSES['holding']}"
# 部分缺揭露句（暫擬；揭露字樣交 GPT 最終驗收，可原位改字）：接在 ALO-2 卡尾「合計未涵蓋 …」之後。N＝有值類別數、M＝全部類別數。
# GPT #1296 c7574517829（2026-12-10）：N＝該口徑下有「完整合格值」的持有類別（確證為 0 的可計入；只有部分金額＝該類算缺，不計入）；
# M＝全部實際已識別、有持倉的類別（含未分類）。母集本身未知（有持倉列被略過／整個保單分頁被略過）→ 不給比例或計數。
# 字樣為暫擬，交 GPT 最終驗收，可原位改字。
PARTIAL_DISCLOSURE = "；僅含已確認 {n}／{m} 類，占比不代表全部；其餘金額無法計算（不是 0）"
PARTIAL_DISCLOSURE_UNKNOWN_BASE = "；僅含已確認的類別，占比不代表全部（部分持倉未納入，總類別數未知）；其餘金額無法計算（不是 0）"
TEXT_NA_NO_TARGET = "⬜ 不適用：尚未設定目標"
TEXT_NA_NO_BASIS = "⬜ 不適用：尚未選定比重基準"
TEXT_NA_OVERFLOW = "⬜ 不適用：假設金額超出該類別現值"
TEXT_FX_MISSING_ALO2 = "⬜ 資料未備：缺換算匯率 fx_twd_per_usd"
TEXT_FX_MISSING_ALO4 = "⬜ 資料未備：缺換算匯率"  # ALO-GAP-缺匯率不帶鍵
TEXT_NO_EXPORT_ROWS = "目前沒有可匯出的列"
TEXT_NO_SCENARIO_IN_EXPORT = "未含試算"
TEXT_NEVER_SET = "⬜ 資料未備：尚未設定過"
TEXT_SAVE_FAILED = "存檔寫入失敗"
TEXT_ADD_SCENARIO = "新增假設"
PAGE_HINT_NOTE = "資料為假資料，每一個數字都是示意值"
TEXT_NA_UNKNOWN_BUCKET = "⬜ 不適用：這一列的類別不在目標對照卡的類別清單內"
TEXT_NA_ZERO_TOTAL = "⬜ 不適用：試算後各類別合計不為正，比重算不出來"
TEXT_SAVE = "存檔"
TEXT_IN = "內"
TEXT_OUT = "外"
UNCLASSIFIED = "未分類"

VERBATIM_TEXTS = {
    "TEXT_NO_HOLDING": TEXT_NO_HOLDING,
    "TEXT_NO_TARGET": TEXT_NO_TARGET,
    "TEXT_NO_TOLERANCE": TEXT_NO_TOLERANCE,
    "TEXT_ALL_IN_BAND": TEXT_ALL_IN_BAND,
    "TEXT_INTRO": TEXT_INTRO,
    "TEXT_GOTO_SHEETS": TEXT_GOTO_SHEETS,
    "TEXT_SHEETS_READONLY": TEXT_SHEETS_READONLY,
    "TEXT_UNSET": TEXT_UNSET,
    "TEXT_NOT_READY": TEXT_NOT_READY,
    "TEXT_NA_NO_TARGET": TEXT_NA_NO_TARGET,
    "TEXT_NA_NO_BASIS": TEXT_NA_NO_BASIS,
    "TEXT_NA_OVERFLOW": TEXT_NA_OVERFLOW,
    "TEXT_FX_MISSING_ALO2": TEXT_FX_MISSING_ALO2,
    "TEXT_FX_MISSING_ALO4": TEXT_FX_MISSING_ALO4,
    "TEXT_NO_EXPORT_ROWS": TEXT_NO_EXPORT_ROWS,
    "TEXT_NO_SCENARIO_IN_EXPORT": TEXT_NO_SCENARIO_IN_EXPORT,
    "TEXT_NEVER_SET": TEXT_NEVER_SET,
    "TEXT_SAVE_FAILED": TEXT_SAVE_FAILED,
    "TEXT_ADD_SCENARIO": TEXT_ADD_SCENARIO,
    "UNCLASSIFIED": UNCLASSIFIED,
    "PAGE_ANSWERS": PAGE_ANSWERS,
}

# 44 逐字「燈不指出該往哪個方向調」—— 本頁的燈只寫類別名與差距大小（ALO-GAP-燈的正負號）。
# 44 逐字「差額只寫數字與正負號，不配箭頭、不著紅綠」
# 44 逐字「容許帶內外欄只寫「內」或「外」兩個字」
# 44 逐字「卡片不產生任何金額的候選值、不排出「先動哪一個」、不標示哪一組假設較好」
# 44 逐字「持倉表不為空時本塊同樣掛這一枚」

HINT_NOTE = "本塊數字皆為示意值"  # ALO-GAP-示意標記
DISPLAY_TZ = timezone(timedelta(hours=8))  # ALO-GAP-時區
DISPLAY_TZ_LABEL = "UTC+8"

# 比重基準的存值（2026-09-27 對齊）：與 set 頁 L2 `services/v2_tables/settings_store.py::ENUM_SETTING_VALUES["alo_basis"]`
# 同一份（客戶 2026-09-26 裁示「成本／市值」）。ui_v2 不得 import services（tests/ui_v2/test_ui_v2_live_import_guard.py），
# 所以這裡是字面鏡像，由 tests/test_v2_tables_settings_store_page.py 的跨頁守衛逐字比對。畫面文字住在 BASIS_LABELS，一字未動。
# alo 頁與 L2 已對齊；set 頁示範假資料仍存 cost，屬示範值，正式模式不讀它，另案處理（ui_v2/set/fixtures.py）。
BASIS_COST = "成本"
BASIS_MV = "市值"
# ALO-GAP-基準標籤只寫美元：市值標籤沒有涵蓋非美元幣別；本輪不改文案。
BASIS_LABELS = {BASIS_COST: "成本（cost_twd）", BASIS_MV: "市值（淨值 × 單位數，美元依 fx_twd_per_usd 換算）"}
FX_KEY = "fx_twd_per_usd"
# 非美元幣別的匯率鍵（49 §6.1 Q9；ALO-GAP-非美元幣別）。L2 `services/v2_tables/market_indicator.py::fx_indicator_key`
# 的字面鏡像（ui_v2 不得 import services），由 tests/test_v2_tables_market_indicator_fx_ccy.py 逐幣比對。
FX_KEY_PREFIX = "fx_twd_per_"


def fx_key_for(ccy) -> str:
    """幣別 → 匯率鍵：`USD` → `fx_twd_per_usd`（即 `FX_KEY`）；`EUR` → `fx_twd_per_eur`。
    `nav.ccy` 依契約恆為 ISO 4217 三個大寫英文字母；不是 → 契約被破壞，當場炸（fixtures 不會走到）。"""
    if not (isinstance(ccy, str) and len(ccy) == 3 and all("A" <= ch <= "Z" for ch in ccy)) or ccy == "TWD":
        raise ValueError(f"{ccy!r} 沒有對應的換算匯率鍵（nav.ccy 須為新臺幣以外的 ISO 4217 代碼）")
    return FX_KEY_PREFIX + ccy.lower()


def fx_missing_text(key) -> str:
    """ALO-2 缺匯率那一格：44 ALO-2 空狀態的既有字面「⬜ 資料未備：缺換算匯率 <鍵>」（美元即 `TEXT_FX_MISSING_ALO2`）。"""
    return f"{TEXT_FX_MISSING_ALO4} {key}"


# ⛔ 本頁畫「取數失敗」用的圖示只住在這一個常數裡（客戶 2026-09-24 裁示：取數失敗 ⛔、黃燈 ⚠）。
# 44 逐字「`⛔ 取數失敗：<訊息原文>`」
FETCH_FAIL_GLYPH = "⛔"
# 「存檔寫入失敗」框的圖示（客戶 2026-09-25 裁示：存檔寫入失敗 ⚠ → ⛔；⚠ 只留給黃燈）。
# 刻意綁在 FETCH_FAIL_GLYPH 上、不另寫字面：兩種失敗框用同一個圖示，改一處兩處跟著走。
# ALO-GAP-存檔失敗圖示：44 只寫「卡上顯示失敗訊息原文」，沒寫圖示；本頁照客戶裁示用 ⛔。
SAVE_FAIL_GLYPH = FETCH_FAIL_GLYPH
# 黃燈的圖示（客戶裁示黃燈仍用 ⚠）。
WARN_GLYPH = "⚠"

# BL-0345（2026-10-19）：純開發註記。示範模式照印；正式模式由 `live.apply_live_notes` 拿掉（只刪不改寫）。
DEV_NOTE_ALO2 = "⚠ 44 沒有寫本卡吃的是當下值還是已存值；本頁讀已存值（目標取 ALO-1、基準取 ALO-4 最後一次存檔的內容）。"
DEV_NOTE_ALO0 = "⚠ 44 沒有寫燈上的差距帶不帶正負號；本頁寫絕對值。"
TEXT_ALO0_READS = "本燈只讀 ALO-2 算出的差距，不指出方向。"
DEV_NOTE_ALO6 = "⚠ 44 兩塊的字面不同：本塊佔總體的分母只排除缺基準值的那幾檔，ALO-2 排除整個類別；本頁照各塊字面。"
DEV_NOTE_ALO7 = "⚠ 44 已登記本塊與 ALO-1 回答同一件事、待客戶裁決；本頁兩塊都照畫。"
# 正式模式的替換表：整句等於鍵 → 換成值（None ＝ 整句拿掉）。
LIVE_DEV_NOTE_EDITS = {
    DEV_NOTE_ALO2: None,
    DEV_NOTE_ALO0 + TEXT_ALO0_READS: TEXT_ALO0_READS,
    DEV_NOTE_ALO6: None,
    DEV_NOTE_ALO7: None,
}
# ALO-GAP-燈圖示共用：已裁結案，取數失敗 ⛔、黃燈 ⚠，不再共用。
_LAMP_LOOK = {
    "灰": ("⬜", "狀態：中性"),
    "黃": (WARN_GLYPH, "狀態：要多看一眼"),
}
# ALO-GAP-燈狀態字：取數失敗時燈仍灰，但不寫「中性」。
_LAMP_LOOK_FAILED = (FETCH_FAIL_GLYPH, "狀態：取數失敗")
# `44` 5.5 空狀態四種的顏色（本頁只用到其中三種）。
# 客戶 2026-10-16 裁示第 7 點：`算不出來`（文案為「⬜ 不適用：…」）由黃改灰；`部分缺` 的黃不動。
_EMPTY_TONE = {"來源缺": "灰", "算不出來": "灰", "部分缺": "黃", "系統錯誤": "紅"}


# ───────────────────────── 格式 ─────────────────────────


def format_number(value: float) -> str:
    """最多四位小數、去掉尾零（`0.9000000000000001` → `0.9`；`1.0` → `1`）。"""
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def format_share(pct: float) -> str:
    return f"{pct:.1f}%"


def format_pp(diff: float) -> str:
    """`44` 1.2：以正負號與數字寫出，不配箭頭。"""
    return f"{diff:+.1f} pp"


def format_twd(value: float) -> str:
    """新臺幣金額，逐格寫出幣別字面值（客戶設計引導第三條）。"""
    return f"{round(value):,} TWD"


def format_time(utc_text) -> str:
    """`44` 第四節：時間欄以世界協調時間存放，顯示時才轉當地時區（ALO-GAP-時區）。"""
    moment = datetime.strptime(utc_text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    local = moment.astimezone(DISPLAY_TZ)
    return f"{local:%Y-%m-%d %H:%M}（{DISPLAY_TZ_LABEL}）"


def empty_source_text(source_keys) -> str:
    """`44` 5.5 `來源缺` 的文案模板。"""
    return "⬜ 資料未備：" + " 與 ".join(source_keys) + " 尚無資料"


# 總管 2026-10-13 裁決（客戶同日裁示「淨值日距觀測日 > 10 天 → 資料未備」的字面細節；客戶 MKT-5 裁示要求狀態語意可區分）：
# 淨值日超過門檻而不納入的檔（`live.assemble_nav` 的 `too_old`），~~畫「⬜ 資料未備：nav 尚無資料」~~ →
# 畫這一句（狀態更新，不是漏刪）：那幾檔有淨值、只是過期，「尚無資料」不實。天數由正式模式從
# `ui_v2/thresholds.py::NAV_NOT_READY_DAYS` 交進來（dataset 的 `nav_not_ready`），本檔不寫死。
# ⚠️ 與 `ui_v2/hld/logic.py::NAV_NOT_READY_TEXT` 逐字相同（兩頁不互相 import，由測試逐字比對）。
# ⚠️ 只換字面：計算行為一格未動（那幾檔照舊不納入市值、照舊走缺值路徑）。
#    預存序列與推估淨值（`not_fresh` 的其餘部分）不在 `too_old` 裡，照舊畫「nav 尚無資料」—— 那一部分不在本次裁決射程。
NAV_NOT_READY_TEXT = "⬜ 資料未備：最近淨值已超過 {days} 日"


# 客戶 2026-10-14 裁示「舊淨值要標示實際資料日期；超過既定 10 天門檻 →『⬜ 資料未備』，不得參與相關計算」：
# 上一句沒有日期 ⇒ 正式模式（dataset 的 `nav_not_ready` 帶 `last`）改畫這一句，逐檔帶自己最後一筆淨值日。
# ⚠️ 後半段（「最近一筆淨值 {day}，已超過 … 日」）與 `ui_v2/hld/live.py::NAV_NOTE_NOT_READY` 逐字相同
#    （兩頁不互相 import，由 tests/ui_v2/test_alo_live_logic.py 以字串格式化比對）。
# ⚠️ 上面的 `NAV_NOT_READY_TEXT` 保留不動：`tests/ui_v2/test_hld_live_freshness.py` 鎖它與 hld 那一句逐字相等，
#    且舊形狀（沒有 `last`）的呼叫端照舊畫它。計算行為一格未動（過期的檔照舊不交進 `nav`、照舊走缺值路徑）。
NAV_NOT_READY_DATED_TEXT = "⬜ 資料未備：最近一筆淨值 {day}，已超過 {days} 日"


def nav_not_ready(dataset):
    """`dataset["nav_not_ready"]` → (代碼集合, 天數, 最後淨值日 `{代碼: "YYYY-MM-DD"}` 或 None)。

    沒有這個鍵（示範模式、舊呼叫端）＝ 沒有過期的檔。形狀不對 → raise（不猜）：
    - 鍵只能是 `{"codes", "days", "last"}`；代碼要是字串的清單；有代碼時天數要是非負整數。
    - `last`（客戶 2026-10-14 裁示）：要是 dict（None 也不行），鍵必須與 `codes` 一致，值必須是 ISO 日期字串
      （`date.fromisoformat(v).isoformat() == v`，擋 `20260901`、`2026/09/01`、`2026-9-1`）。
    - ⚠️ 相容：只有 `{"codes", "days"}` 兩個鍵的舊形狀照收，回 `last=None` ⇒ 畫舊的無日期字面
      （`NAV_NOT_READY_TEXT`）。理由：示範模式 `fixtures.py` 與既有測試 `tests/ui_v2/test_alo_logic.py`
      交的是舊形狀，兩者都不在本次可改範圍；正式模式 `source.py` 一律交 `last`（測試鎖住）。
    """
    value = dataset.get("nav_not_ready")
    if value is None:
        return frozenset(), None, None
    if not isinstance(value, dict) or set(value) not in ({"codes", "days"}, {"codes", "days", "last"}):
        raise TypeError(f"nav_not_ready 應為 {{'codes', 'days', 'last'}}：{value!r}")
    codes, days = value["codes"], value["days"]
    if isinstance(codes, (str, bytes)) or not isinstance(codes, (list, tuple, set, frozenset)) or not all(
        isinstance(c, str) and c for c in codes
    ):
        raise TypeError(f"nav_not_ready 的 codes 應為代碼字串的清單：{codes!r}")
    if codes and (isinstance(days, bool) or not isinstance(days, int) or days < 0):
        raise ValueError(f"nav_not_ready 有代碼卻沒有合格的天數：{days!r}")
    if "last" not in value:
        return frozenset(codes), days, None
    last = value["last"]
    if not isinstance(last, dict):
        raise TypeError(f"nav_not_ready 的 last 應為 {{代碼: 'YYYY-MM-DD'}}：{last!r}")
    if set(last) != set(codes):
        raise ValueError(f"nav_not_ready 的 last 與 codes 不一致：多 {sorted(set(last) - set(codes), key=str)!r}、"
                         f"少 {sorted(set(codes) - set(last))!r}")
    for code, day in last.items():
        try:
            canonical = isinstance(day, str) and date.fromisoformat(day).isoformat() == day
        except ValueError:
            canonical = False
        if not canonical:
            raise ValueError(f"nav_not_ready 的 last 應為 ISO 日期（YYYY-MM-DD）：{code!r} → {day!r}")
    return frozenset(codes), days, dict(last)


def nav_not_ready_dated_text(entries, days) -> str:
    """類別層（ALO-2 的列、整塊空狀態）的那一句：一個類別可能有好幾檔過期，句子裡逐檔寫「日期（代碼）」，
    不只寫一個日期 —— 只寫日期看不出是哪一檔、也會把同類別其他檔的日期吞掉。
    `entries`：[(代碼, "YYYY-MM-DD"), …]，依持倉順序；版型同 `NAV_NOT_READY_DATED_TEXT`，不另編句子。"""
    return NAV_NOT_READY_DATED_TEXT.format(day="、".join(f"{day}（{code}）" for code, day in entries), days=days)


def not_applicable_text(reason: str) -> str:
    """`44` 5.5 `算不出來` 的文案模板。"""
    return "⬜ 不適用：" + reason


def fetch_failed_text(message: str) -> str:
    """`44` 5.5 `系統錯誤` 的文案模板。訊息原文照印，不改寫、不截斷。"""
    return f"{FETCH_FAIL_GLYPH} 取數失敗：" + message


# 本頁處理得了的取數失敗來源（ALO-GAP-取數失敗）。
FETCHABLE_TABLES = ("holding", "nav", "market_indicator", "policy", "user_setting")


def fetch_error(dataset, tables):
    """回第一張取數失敗的表的訊息原文，或 `None`。"""
    errors = dataset.get("errors") or {}
    for table in tables:
        if errors.get(table):
            return errors[table]
    return None


# ALO-GAP-單檔淨值失敗升整表：正式模式下任一檔淨值取數失敗都會以表層失敗進 errors["nav"]（ui_v2/alo/live.py）。
# ALO-GAP-過期淨值不納入：過期或預存淨值在進 dataset 之前就被拿掉（ui_v2/alo/live.py::assemble_nav）。
# ALO-GAP-匯率單位待裁：本頁不讀 market_indicator.value_unit。
def _source_tables(basis):
    """ALO-2 的來源：holding（市值基準再加 nav 與匯率）＋ user_setting（目標、容許帶、基準、類別名稱）。
    ALO-GAP-缺匯率從嚴：market_indicator 失敗時整塊進系統錯誤。"""
    base = ("holding", "nav", "market_indicator") if basis == BASIS_MV else ("holding",)
    return base + ("user_setting",)


def settings_failure(dataset):
    return fetch_error(dataset, ("user_setting",))


def _fetch_error_table(dataset, tables):
    """`fetch_error` 回的那一句訊息是哪一張表的（同一個「第一張取數失敗的表」；沒有 → None）。"""
    errors = dataset.get("errors") or {}
    for table in tables:
        if errors.get(table):
            return table
    return None


def _failure_placeholder(dataset, tables) -> dict:
    """`系統錯誤` 佔位（`44` 5.5 通用模板），並在產生處記下這一句屬哪一類資料（BL-0250 批次 3-B，總管第二輪裁定第 4 點；
    畫面字不變，見 `ui_v2/page_health.py::tag_fetch_class`）。呼叫端已確認 `fetch_error(dataset, tables)` 不是 None。"""
    table = _fetch_error_table(dataset, tables)
    message = dataset["errors"][table]
    return page_health.tag_fetch_class(_placeholder(fetch_failed_text(message), "系統錯誤"), message,
                                       page_health.class_of(page_health.DATA_CLASSES, table))


# ───────────────────────── 斷點 ─────────────────────────


def columns_for_width(width_px: int) -> int:
    """`44` 2.1 客戶最終版：≤768 單欄／769-1279 兩欄／≥1280 三欄。"""
    if width_px <= 768:
        return 1
    if width_px <= 1279:
        return 2
    return 3


def layer_columns(layer: int, width_px: int) -> int:
    if layer in (1, 4):
        return 1
    if layer == 2:
        return columns_for_width(width_px)
    return min(2, columns_for_width(width_px))


# ───────────────────────── 元件工廠 ─────────────────────────


def status_badge(text: str) -> dict:
    if text not in STATUS_BADGE_LITERALS:
        raise ValueError(f"狀態徽章 {text!r} 不在 `44` 5.2 那七個之內")
    # 客戶 2026-10-16 裁示第 7 點：「不適用」徽章與「資料未備」同為中性灰；其餘五個不動。
    return {"_kind": "狀態", "text": text, "_tone": "灰" if text in ("資料未備", "不適用") else "黃"}


def _redline_badge(mark: str) -> dict:
    return {"_kind": "紅線", "text": mark, "_tone": "中性"}


def _button(label, kind, *, enabled=True, disabled_reason="", keys=()) -> dict:
    if kind not in BUTTON_KINDS:
        raise ValueError(f"按鈕類別 {kind!r} 不在 `44` 5.3 的八類之內")
    for word in FORBIDDEN_BUTTON_WORDS:
        if word in label:
            raise ValueError(f"按鈕標籤 {label!r} 含禁詞 {word!r}（`44` 1.1）")
    return {
        "_action_kind": kind,
        "_writes": set(_BUTTON_WRITES[kind]),
        "_keys": tuple(keys),
        "_enabled": bool(enabled),
        "label": label,
        "disabled_reason": disabled_reason,
    }


def _field(name, label, value, *, options=None) -> dict:
    """一個輸入欄。`_value` 是已存值，沒有就是 `None` —— 不放任何候選值（`44` 1.1 節判準）。"""
    # 畫面上的字串：浮點數走同一支格式（`4.0` 顯示為 `4`），與 ALO-7 的當前值同一個寫法。
    shown = "" if value is None else (format_number(value) if isinstance(value, float) else str(value))
    node = {"_input": True, "name": name, "label": label, "_value": value, "value_text": shown}
    if options is not None:
        node["_options"] = tuple(options)
    return node


def _placeholder(text: str, kind: str) -> dict:
    return {"text": text, "_empty_kind": kind, "_tone": _EMPTY_TONE[kind]}


# ───────────────────────── 讀資料 ─────────────────────────


def _setting_row(dataset, key):
    for row in dataset["user_setting"]:
        if row["setting_key"] == key:
            return row
    if settings_failure(dataset) is not None:
        # 取數失敗：值取不到。回一列空的，由各塊自己畫失敗框（ALO-GAP-設定取數失敗），不在這裡說成未設定。
        return {"setting_key": key, "setting_value": None, "value_kind": None, "updated_at": None}
    raise KeyError(f"user_setting 沒有 {key!r} 這一列")


def setting_value(dataset, key):
    return _setting_row(dataset, key)["setting_value"]


def setting_updated_at(dataset, key):
    return _setting_row(dataset, key)["updated_at"]


# 2026-11-02 PORT：以下三支的本體搬到 `services/v2_domain/holdings.py`（判定一字未改）；本頁只把 `dataset` 拆成表列交給 L2。
# 同鍵衝突時 L2 丟中性的 `HoldingKeyConflict`，這裡換回原本的 `ValueError` 原字訊息（型別、字面不變）。
_AGGREGATE_CONFLICT_TEXT = {
    "bucket": "{key} 兩列的 bucket 不同（ALO-GAP-同類別兩列）",
    # 客戶 2026-10-16 裁示第 8 點（護欄：同一個鍵、同一語意才能加總）：幣別不同的原幣成本不得相加（`CLAUDE.md` §4.1）。
    # 呈現方式與上一行 bucket 衝突相同（raise）。
    "ccy": "{key} 兩列的 ccy 不同（不同幣別的原幣成本不得相加）",
}


def aggregated_holdings(dataset) -> list:
    """`44` 4.1：業務唯一鍵（`policy_id`, `fund_code`）；來源端登記成多列時顯示時加總成一列。"""
    try:
        return _v2d.holdings.aggregate_holding_rows(dataset["holding"])
    except _v2d.holdings.HoldingKeyConflict as exc:
        raise ValueError(_AGGREGATE_CONFLICT_TEXT[exc.columns[0]].format(key=exc.key)) from None


def latest_nav(dataset, fund_code):
    """`44` ALO-6 來源欄：`nav.nav_orig_ccy` 最近一筆。"""
    return _v2d.holdings.latest_nav_row(dataset["nav"], fund_code)


def fx_for_date(dataset, nav_date, key=FX_KEY):
    """44 逐字「取 `obs_date` 不晚於 `nav.nav_date` 的最近一筆」（ALO-GAP-匯率對齊鍵）。
    `key`：美元為 `FX_KEY`；其餘幣別同一條規則換鍵（ALO-GAP-非美元幣別）。"""
    return _v2d.holdings.fx_rate_as_of(dataset["market_indicator"], nav_date, key)


def basis_value(dataset, holding, basis):
    """回 (新臺幣值 或 None, 缺值原因字串 或 None)。"""
    value, reason, _key = basis_value_with_key(dataset, holding, basis)
    return value, reason


def basis_value_with_key(dataset, holding, basis):
    """同 `basis_value`，另回缺值那一支屬哪一類資料（淨值或市場指標；有值時 None）。BL-0250 批次 3-B（總管第二輪裁定第 1、3 點）：
    資料未備的資料類在判定分支就地寫明（畫面字不變）。
    BL-0542 G1-②（最小 PORT）：數值與缺值判定的本體搬到 `services/v2_domain/holdings.py::basis_value_with_reason`
    （缺值原因是英文代碼）；這裡是薄包裝，只負責把代碼換回原本的中文句子與資料類，回傳形狀、鍵序、字面一字不變。
    `nav_not_ready`、`fx_key_for` 留在本頁、由包裝注入（它們的中文 TypeError／ValueError 訊息與丟出時機不變）。"""
    value, missing, kind = _v2d.holdings.basis_value_with_reason(
        holding, dataset, market=(basis != BASIS_COST), fx_key_of=fx_key_for,
        stale_provider=lambda: nav_not_ready(dataset))
    return value, _missing_text(missing), _class_of_kind(kind)


def _missing_text(missing):
    """L2 的缺值原因 → 本頁原本的中文句子（`MissingReason`／`StaleMerge`；None ＝ 沒有缺值）。未知代碼 → raise（不猜）。"""
    if missing is None:
        return None
    if isinstance(missing, _v2d.holdings.StaleMerge):
        return nav_not_ready_dated_text(list(missing.entries), missing.days)
    code = missing.code
    if code == _v2d.holdings.REASON_NAV_ABSENT:
        return empty_source_text(["nav"])
    if code == _v2d.holdings.REASON_NAV_STALE_UNDATED:
        return NAV_NOT_READY_TEXT.format(days=missing.stale_days)
    if code == _v2d.holdings.REASON_NAV_STALE:
        return NAV_NOT_READY_DATED_TEXT.format(day=missing.stale_day, days=missing.stale_days)
    if code == _v2d.holdings.REASON_FX_ABSENT:
        return fx_missing_text(missing.fx_key)
    raise ValueError(f"未知的缺值原因代碼：{code!r}")


def _class_of_kind(kind):
    """L2 的缺值資料類代碼 → `page_health.DATA_CLASSES` 的字樣（None ＝ 沒有缺值）。"""
    if kind is None:
        return None
    if kind == _v2d.holdings.KIND_NAV:
        return _CLASS_NAV
    if kind == _v2d.holdings.KIND_FX:
        return _CLASS_FX
    raise ValueError(f"未知的缺值資料類代碼：{kind!r}")


# BL-0250 批次 3-B（總管第二輪裁定第 1、2、3 點）：本頁 ◇ 的鍵。換算匯率住在市場指標表（`fx_twd_per_<幣別>`）。
_CLASS_NAV = page_health.DATA_CLASSES["nav"]
_CLASS_FX = page_health.DATA_CLASSES["market_indicator"]
_CLASS_HOLDING = page_health.DATA_CLASSES["holding"]
_KEY_TARGET = page_health.SETTING_TARGET_WEIGHTS
_ALO7_KEY_NAMES = {"alo_target_weights": page_health.SETTING_TARGET_WEIGHTS,
                   "alo_tolerance_pp": page_health.SETTING_TOLERANCE}
_KEY_SCENARIO = page_health.SETTING_SCENARIO_INPUT


def category_of(holding, bucket_names) -> str:
    """`44` 4.1：`bucket` 空值表示未分類；不在類別名稱裡的也併入未分類（ALO-GAP-類別名不符）。"""
    # 2026-11-02 PORT：判定本體在 `services/v2_domain/holdings.py::bucket_category`（未分類回 None）；「未分類」字樣留在本頁。
    category = _v2d.holdings.bucket_category(holding["bucket"], bucket_names)
    return UNCLASSIFIED if category is None else category


# ───────────────────────── ALO-2（其餘幾塊都從這裡讀） ─────────────────────────


def _band_text(diff, tolerance):
    if tolerance is None:
        return TEXT_UNSET  # ALO-GAP-容許帶未設內外欄
    return TEXT_OUT if exceeds(diff, tolerance) else TEXT_IN


# 44 逐字「超出容許帶 → 燈不著色」（~~燈為黃~~ 已於 ◆／◇ 小批劃線；判定照舊，只換燈的顏色與符號：
# 正式模式由 `ui_v2/symbols.py` 換成 ◆、示範模式照舊黃燈）。相等不算超出（ALO-GAP-端點，本頁判讀）。
# 2026-11-02 PORT：本體搬到 `services/v2_domain/holdings.py::exceeds`（判定一字未改），此處 re-export 同一個函式物件。
exceeds = _v2d.holdings.exceeds


def _category_values(dataset, basis, bucket_names, stale_out=None):
    """回 {類別: {"value": float|None, "reason": str|None, "count": int}}，依持倉出現順序。
    ALO-GAP-同類別多理由：同一類別遇到的第一種缺值理由就定案，後面的理由不再記。

    客戶 2026-10-14 裁示（舊淨值標實際日期）：定案的那一種若是「淨值過期」（帶日期的正式形狀），
    同類別後面同為過期的檔**不算另一種理由**，而是把它的日期併進同一句（`nav_not_ready_dated_text`），
    否則畫面只看得到第一檔的日期。其他種理由照舊「第一種定案」。
    `stale_out`（選填 dict）：回填 {類別: [(代碼, 日期), …]}，只含定案理由為過期的類別（給 ALO-2 整塊空狀態用）。"""
    # BL-0542 G1-②：加總與「第一種缺值定案／過期併日期」的本體搬到 `services/v2_domain/holdings.py::category_values`。
    track_stale = basis == BASIS_MV
    if track_stale:
        nav_not_ready(dataset)   # 形狀檢查提前（結果不用）：維持原本「先驗名單形狀、再碰持倉」的例外先後
    slots, stale = _v2d.holdings.category_values(
        aggregated_holdings(dataset), dataset, market=(basis != BASIS_COST), track_stale=track_stale,
        category_of=lambda holding: category_of(holding, bucket_names), fx_key_of=fx_key_for,
        stale_provider=lambda: nav_not_ready(dataset))
    values = {}
    for cat, slot in slots.items():
        values[cat] = {"value": slot.value, "reason": _missing_text(slot.reason), "count": slot.count}
        if slot.reason is not None:
            values[cat]["_missing_key"] = _class_of_kind(slot.kind)   # BL-0250 批次 3-B：定案的那一種缺值理由屬哪一類資料
    if stale_out is not None:
        stale_out.update({cat: list(merge.entries) for cat, merge in stale.items()})
    return values


def _row_order(targets, bucket_names, values):
    order = []
    for target in targets or ():
        if target["bucket"] not in order:
            order.append(target["bucket"])
    for name in bucket_names or ():
        if name in values and name not in order:
            order.append(name)
    if UNCLASSIFIED in values and UNCLASSIFIED not in order:
        order.append(UNCLASSIFIED)
    return order


def alo2_tail_lines(block: dict) -> list:
    """ALO-2 卡尾的**顯示用**行：占比只涵蓋「已確認」的部分時，補揭露句，使用者不會把部分歸一的占比讀成全體。
    - (a) 已識別類別裡有缺值（部分缺，0＜N＜M）：已識別母集 → 接在「合計未涵蓋 …」行後「；僅含已確認 N／M 類，占比不代表全部；其餘金額無法計算（不是 0）」；
    - (b) 母集未知（持倉列被略過／保單分頁被略過）且 N＞0：不給 N／M，改句「僅含已確認的類別，占比不代表全部（部分持倉未納入，總類別數未知）；其餘金額無法計算（不是 0）」，
      **不論已識別類別是否全有值**（N＝M 也要揭露）；
    - 沒有「合計未涵蓋 …」行可接時（例：已識別類別全有值、母集未知），揭露句另成一行放在卡尾行區最後（同一個卡尾機制，不是新元件）；
    - N＝0（沒有任何已確認值）、全缺／無分母／整塊空狀態、真完整（N＝M 且母集已知）→ 回原樣，不聲稱有確認值、不加揭露。

    只讀 block（`_values`、`_no_denominator`、`placeholder`、`_omitted_rows`、`_skipped_tabs`），**不回寫、不改 `build_page_model` 的輸出**（黃金檔不動）；
    有值列的占比、差額、容許帶內外一字不改。
    """
    lines = list(block.get("tail_lines") or ())
    values = block.get("_values") or {}
    if block.get("placeholder") is not None or block.get("_no_denominator") or not values:
        return lines
    n = sum(1 for v in values.values() if v.get("value") is not None)   # 完整合格值（含確證 0）；部分金額的類別 value 為 None，不計入
    m = len(values)
    # 母集未知（持倉列被略過／保單分頁被略過）→ m 只是「已識別」類別數、不是全部 → 不給 N／M
    unknown_base = bool(block.get("_omitted_rows")) or bool(block.get("_skipped_tabs"))
    partial = 0 < n < m
    # 要揭露的兩種情形：(a) 已識別類別裡有缺值（部分缺）；(b) 已識別類別全有值、但母集未知（有持倉沒納入）—— 占比仍只涵蓋已識別的部分。
    # n＝0（沒有任何已確認值）不揭露：沒有可歸一的占比，也不能聲稱有確認值（全缺另走整塊空狀態／逐類別理由）。
    if not (partial or (unknown_base and n > 0)):
        return lines
    sentence = PARTIAL_DISCLOSURE_UNKNOWN_BASE if unknown_base else PARTIAL_DISCLOSURE.format(n=n, m=m)
    if any(line.startswith("合計未涵蓋") for line in lines):
        return [line + sentence if line.startswith("合計未涵蓋") else line for line in lines]
    # 沒有「合計未涵蓋 …」行可接（例：已識別類別全有值、母集未知）→ 揭露句不依賴那一行存在：以同一句（去掉接在別句後面用的
    # 開頭分號）另成一行，放在既有卡尾行區的最後；同一個卡尾機制（與「未分類」「合計未涵蓋」行相同），不是新元件、不動版面。
    return lines + [sentence.removeprefix("；")]


def _build_alo2(dataset) -> dict:
    """ALO-GAP-來源徽章：本塊的來源沒有 source_tier／fetched_at 欄，不掛來源與新鮮度徽章。
    ALO-GAP-節判準鏈：燈只讀本塊、ALO-3 也讀本塊，第二節那一行節判準在本頁跑不過（44 已登記）。
    """
    holdings = aggregated_holdings(dataset)
    targets = setting_value(dataset, "alo_target_weights")
    tolerance = setting_value(dataset, "alo_tolerance_pp")
    basis = setting_value(dataset, "alo_basis")
    bucket_names = setting_value(dataset, "alo_bucket_names")

    placeholder = None
    failure = fetch_error(dataset, _source_tables(basis))
    # `44` 5.5：四種同時成立時取最嚴的一種，`系統錯誤` ＞ `來源缺` ＞ `算不出來`。
    if failure is not None:
        # ALO-GAP-取數失敗：通用模板，不畫重新取數。
        placeholder = _failure_placeholder(dataset, _source_tables(basis))
    elif not holdings:
        # ALO-GAP-來源缺按鈕：本塊空狀態欄沒有寫那一枚「重新取數」，本頁不畫。
        placeholder = page_health.tag_missing(_placeholder(empty_source_text(["holding"]), "來源缺"), _CLASS_HOLDING)
    elif not targets:
        placeholder = _placeholder(TEXT_NA_NO_TARGET, "算不出來")
    elif basis is None:
        placeholder = _placeholder(TEXT_NA_NO_BASIS, "算不出來")

    rows, tail_lines, uncovered = [], [], []
    values = {}
    denominator = None
    if placeholder is None:
        stale_by_cat = {}
        values = _category_values(dataset, basis, bucket_names, stale_by_cat)
        denominator = sum(v["value"] for v in values.values() if v["value"] is not None)
        if denominator <= 0:
            # ALO-GAP-分母全缺：每一檔都缺基準值、而且缺的理由是同一個（例：市值基準，
            # 而 ~~`nav` 這張表在 L2 還沒接上~~ 本頁不取淨值〔2026-10-09 狀態更新：L2 已把 nav 移出
            # PENDING_TABLES，但 alo 取淨值未獲授權〕）→ 分母不是「零」，是「沒有」。
            # 照 `44` 5.5「來源缺」模板走既有的缺值路徑；理由字串由 `basis_value` 產生，這裡不新編。
            reasons = {v["reason"] for v in values.values()}
            if None not in reasons and stale_by_cat and set(stale_by_cat) == set(values):
                # 客戶 2026-10-14 裁示（舊淨值標實際日期）：每一類都只因淨值過期而缺 —— 理由是同一種，
                # 只是各檔日期不同；照舊畫整塊一句（不因日期不同改走逐類別），句子裡逐檔列「日期（代碼）」。
                order = [h["fund_code"] for h in aggregated_holdings(dataset)]
                entries = dict(e for cat in values for e in stale_by_cat[cat])
                merged = sorted(entries.items(), key=lambda e: order.index(e[0]))
                placeholder = page_health.tag_missing(
                    _placeholder(nav_not_ready_dated_text(merged, nav_not_ready(dataset)[1]), "來源缺"), _CLASS_NAV)
                values = {}
            elif len(reasons) == 1 and None not in reasons:
                placeholder = page_health.tag_missing(_placeholder(reasons.pop(), "來源缺"),
                                                      *dict.fromkeys(v["_missing_key"] for v in values.values()))
                values = {}
            elif None in reasons:
                # 有值卻加起來不為正 —— `44` 沒有畫法，照舊炸掉。
                # ~~有值卻加起來不為正、或缺值的理由不只一種 —— 兩者 `44` 都沒有畫法，照舊炸掉。~~
                # → 2026-10-13（ALO-GAP-分母全缺）：理由不只一種時逐類別各寫自己的理由（下面 denominator=None 那一支）。
                raise ValueError("目前比重的分母為零或負，44 沒有這種情形的畫法（fixtures 不會走到）")
            else:
                denominator = None   # 「沒有分母」：每一類都缺值，逐類別照 44 ALO-2 空狀態寫理由
    if placeholder is None:
        target_of = {t["bucket"]: t["weight_ratio"] for t in targets}
        for bucket in _row_order(targets, bucket_names, values):
            slot = values.get(bucket, {"value": 0.0, "reason": None, "count": 0})
            has_target = bucket in target_of
            weight = target_of.get(bucket)
            row = {
                "_bucket": bucket,
                "bucket_text": bucket,
                "_count": slot["count"],
                "_value": slot["value"],
                "_band_tone": "中性",  # ALO-GAP-內外不著色
                "_gap_text": None,
            }
            # ◆／◇ 小批（44 第七節第三小節之七其四第 2 條）：這一格的 ⬜ 出自資料未備那一支 → 記在 `_missing_cells`，正式模式畫 ◇（`ui_v2/symbols.py`）；判定不變。
            # 差額與內外兩格：有目標而缺的是資料（基準值或目標比重）→ 資料未備；沒有目標 → 不適用，照舊 ⬜；
            # 沒有目標而且基準值也缺 → 兩種成因並存，不記（照舊 ⬜）。
            missing_cells, current_missing, target_missing = [], False, False
            current_keys = ()   # BL-0250 批次 3-B（總管第二輪裁定第 3 點）：基準值缺的那一邊屬哪一類資料
            if slot["value"] is None:
                current_missing = True
                current_keys = (slot["_missing_key"],)
                uncovered.append(bucket)  # ALO-GAP-分母
                row["_current_pct"] = None
                row["current_text"] = slot["reason"]
                row["_gap_text"] = slot["reason"]
            elif denominator is None:
                # ALO-GAP-分母全缺：每一類都缺值 ⇒ 沒有分母；沒有持倉的目標類別比重算不出來，只印 ⬜。
                row["_current_pct"] = None
                row["current_text"] = "⬜"
                current_missing = True
                current_keys = tuple(dict.fromkeys(v["_missing_key"] for v in values.values() if v["value"] is None))
                missing_cells.append("current_text")
            else:
                # ALO-GAP-部分缺的內外判讀：部分缺時分母不完整，有目標、沒持倉的類別照算 0.0% 與內外。
                row["_current_pct"] = slot["value"] / denominator * 100.0
                row["current_text"] = format_share(row["_current_pct"])
            if not has_target:
                # ALO-GAP-未分類無目標：不當成目標 0。
                row["_target_pct"] = None
                row["target_text"] = "⬜"
            elif weight is None:
                target_missing = True
                row["_target_pct"] = None
                row["target_text"] = TEXT_NOT_READY
                row["_gap_text"] = row["_gap_text"] or TEXT_NOT_READY
            else:
                row["_target_pct"] = weight * 100.0
                row["target_text"] = format_share(row["_target_pct"])
            if row["_current_pct"] is None or row["_target_pct"] is None:
                row["_diff"] = None
                row["diff_text"] = "⬜"
                row["band_text"] = "⬜"
                if has_target and (current_missing or target_missing):
                    missing_cells += ["diff_text", "band_text"]
            else:
                # 44 逐字「差額的算式逐字釘死：當前值減目標值」—— 逐列各自相減，不先歸一。
                row["_diff"] = row["_current_pct"] - row["_target_pct"]
                row["diff_text"] = format_pp(row["_diff"])
                row["band_text"] = _band_text(row["_diff"], tolerance)
            row["_has_target"] = has_target
            if missing_cells:
                row["_missing_cells"] = tuple(missing_cells)
            # BL-0250 批次 3-B（總管第二輪裁定第 2、3 點）：一格兩種成因時兩邊各記一個鍵 —— 基準值缺記它的資料類，
            # 目標比重留空記「目標比重」（使用者設定留空，畫面現況是 ◇；~~本批照頁面現況計數~~ → 客戶 2026-10-20 裁示 Q1
            # `DEC-2026-10-20-01`：照舊記下，收集那一步不計數，見 `ui_v2/health.py::collect_page_items`）。只記、不改任何一格。
            row["_current_keys"] = current_keys
            keys = (current_keys if current_missing else ()) + ((_KEY_TARGET,) if target_missing else ())
            if keys:
                page_health.tag_missing(row, *keys)
            # 有目標、卻因缺基準值算不出差距的那一列，燈不得跳過它（ALO-GAP-燈讀不到差距）。
            # 目標比重留空的那一列不算：它不計入合計，與「未分類」同樣沒有可比的目標。
            row["_blocks_lamp"] = row["_current_pct"] is None and row["_target_pct"] is not None
            rows.append(row)
        if UNCLASSIFIED in values:
            # D-3 第三輪補（總管派工；同 `ALO-4`；`DEC-2026-10-30-04` F-18）：有持倉列被略過時 ~~「未分類 N 檔」~~ 的件數只數被接受的持倉
            # （略過的列沒有進來，有沒有類別無從得知）→ 件數那一段改 `TEXT_OMITTED_COUNT`。有意識的更正，不是漏刪；決策者：AI 總管。
            unclassified_count = (TEXT_OMITTED_COUNT if page_health.omitted_rows(dataset)
                                  else f"{values[UNCLASSIFIED]['count']} 檔")
            tail_lines.append(f"{UNCLASSIFIED} {unclassified_count}")
            tail_lines.append("⚠ 44 沒有寫「未分類」的目標比重；本頁目標、差額、內外三格不算。")
        if uncovered:
            # ALO-GAP-全缺合計未涵蓋：全缺（沒有分母）時這一句列出每一個有持倉的類別。
            tail_lines.append("合計未涵蓋 " + "、".join(uncovered))

    # BL-0411／F-18、F-13 條件 (3)（客戶 2026-10-30 裁示 `DEC-2026-10-30-04`）：資料承載層轉交的略過列與略過分頁。
    # 本塊只記、不改任何一格（列、分母、表尾一個都不動）；`ALO-0` 讀這兩個鍵（燈照舊只讀 `ALO-2`）。沒有 → 不加鍵。
    source_marks = {}
    omitted = page_health.omitted_rows(dataset)
    if omitted:
        source_marks["_omitted_rows"] = omitted
    if dataset.get("skipped_tabs"):
        source_marks["_skipped_tabs"] = tuple(dataset["skipped_tabs"])
    cell_tones = set()
    for row in rows:
        # 缺匯率（任何一個鍵；美元即 TEXT_FX_MISSING_ALO2）那一格灰（ALO-GAP-非美元幣別）。
        if (row["_gap_text"] or "").startswith(TEXT_FX_MISSING_ALO4) or row["target_text"] == TEXT_NOT_READY:
            cell_tones.add("灰")
    tone = placeholder["_tone"] if placeholder else ("灰" if cell_tones else "中性")
    block = {
        "code": "ALO-2",
        "title": BLOCK_TITLES["ALO-2"],
        "answers": ANSWERS["ALO-2"],
        "_layer": 2,
        "_default_open": True,
        "_tone": tone,
        "_holdings_empty": not holdings,
        "_failed": failure is not None,
        "_bucket_names": tuple(bucket_names or ()),
        "_target_unset": not targets,
        "_tolerance": tolerance,
        "_values": values,
        # ALO-GAP-全缺兩種畫法：每一類都缺值而理由不只一種 → 逐類別畫（沒有分母）；ALO-3 讀這兩個鍵（ALO-GAP-多理由並列）。
        "_no_denominator": placeholder is None and bool(values) and denominator is None,
        "_missing_reasons": list(dict.fromkeys(r["current_text"] for r in rows if r["_value"] is None)),
        "column_labels": ["類別", "目前比重", "目標比重", "差額", "容許帶內外"],
        "_rows": rows,
        "placeholder": placeholder,
        "tail_lines": tail_lines,
        "detail_lines": [
            # ALO-GAP-當下值或已存值（上畫面的體例同 ui_v2/exp：「⚠ 44 …；本頁…」）
            DEV_NOTE_ALO2,
            HINT_NOTE,
        ],
        "buttons": [],
        "badges": [],
        **source_marks,
    }
    if omitted and any(TEXT_OMITTED_COUNT in line for line in tail_lines):   # 「未分類」件數那一格的 ◇ 屬持倉（D-3 第三輪補）
        page_health.tag_missing(block, _CLASS_HOLDING)
    return block


# ───────────────────────── ALO-0 ─────────────────────────


def conclusion_light(alo2) -> dict:
    """`44` ALO-0。**只讀 ALO-2 已經算出來的值**，不自取數。

    空狀態三句的先後照 `44` 空狀態欄：持倉表為空 → 目標未設 → 容許帶未設，取到第一句就停。

    客戶 2026-10-30 裁示（`docs/DECISIONS.md` `DEC-2026-10-30-04`；74 第 5 節 F-13／F-14／F-18／F-19）：
    - **F-13／F-19**：只要任何配置類別沒有成功評估（`ALO-2` 任一列 `_diff` 為 None：目標比重留空、基準值缺、
      有值卻沒有目標的類別〔「未分類」、類別名不在名單內、名單內卻沒有目標列〕），或持倉集合本身不完整
      （`ALO-2` 記的 `_skipped_tabs`：保單分頁被略過；`_omitted_rows`：保單分頁上有列沒寫進持倉，BL-0411），
      ~~「各類別皆在容許帶內」~~ 改寫既有的「配置差距無法判定」（`TEXT_UNDECIDABLE_GAP`）；已評估類別的結果（`ALO-2` 各列、
      超出容許帶時點名的那一句）照留，不從已評估子集合推論整體正常。並記 `_incomplete`（頁級規則讀這個鍵，不比對字面）。
    - **F-14**：燈不得有狀態而沒有字。有目標的類別讀不到差距、而第一個被擋下的那一列沒有字（74 A5c：市值基準、沒有分母、
      該類沒有持倉）→ 同樣寫「配置差距無法判定」，不補成帶內、正常或無偏離。
    - **F-18（BL-0411）**：`_omitted_rows` 非空時另寫每一列略過的持倉一行（`page_health.omitted_row_lines`，放在燈下
      說明行的最前面），並記 `_omitted_rows`；持倉全數被略過時「尚未建立任何持倉」不成立 → 「配置差距無法判定」。
    兩組略過紀錄都由 `ALO-2` 帶（`_build_alo2` 從 dataset 讀；本燈照舊只讀 `ALO-2`）。沒有上述任何一種情形時，回傳逐鍵與動手前相同。

    D-3 阻擋項修正第二輪（獨立稽核 B1；`DEC-2026-10-30-04` F-18「必須先讓 omitted rows／未納入集合的事實可被辨識」）：
    - ~~持倉為空時只看 `_omitted_rows`~~ → 有保單分頁被略過（`_skipped_tabs`）而持倉為空時，「尚未建立任何持倉」同樣不成立 →
      「配置差距無法判定」（有意識的更正，不是漏刪：舊寫法在寫下當時只想到略過的列，漏了略過的分頁）。
    - 被略過的分頁在燈下寫成一行，字照持倉體檢同一件事的既有寫法：「⛔ 取數失敗：<分頁>：<L2 原因>」（多張以「；」相接；
      `ui_v2/hld/live.py::assemble_live_load` 組 `errors["holding"]`、`HLD-1` 以 `fetch_failed_text` 印出的那一句），放在略過的列之前，
      並記 `_skipped_tab_text`（`_build_alo0` 依它記資料類「持倉」）。燈色與燈句的規則不變（`ALO-0` 照舊沒有紅燈，ALO-GAP-無紅燈）。
    """
    omitted_rows = alo2.get("_omitted_rows") or ()
    skipped_tabs = alo2.get("_skipped_tabs") or ()
    light = _conclusion_light(alo2, source_incomplete=bool(omitted_rows) or bool(skipped_tabs),
                              omitted=bool(omitted_rows))
    lines = []
    tab_message = skipped_tab_message(skipped_tabs)
    if tab_message:
        lines.append(fetch_failed_text(tab_message))
        light = {**light, "_skipped_tab_text": tab_message}
    if omitted_rows:
        lines += page_health.omitted_row_lines(omitted_rows)
        light = {**light, "_omitted_rows": tuple(omitted_rows)}
    if lines:
        light = {**light, "lines": lines}
    return light


def skipped_tab_message(skipped_tabs) -> str:
    """被略過的保單分頁 → 「<分頁>：<原因>」（沒有原因 → 只寫分頁），多張以「；」相接；沒有 → 空字串。
    組法逐字同 `ui_v2/hld/live.py::assemble_live_load` 組 `errors["holding"]` 那一段（兩頁同一件事一個寫法）。
    分頁名不是非空文字 → 當場炸（§1；同該處 `_require_text`）。"""
    parts = []
    for entry in skipped_tabs or ():
        tab = entry.get("tab") if isinstance(entry, dict) else None
        if not isinstance(tab, str) or not tab.strip():
            raise ValueError(f"skipped_tabs 的 tab 應為非空文字：{entry!r}")
        error = entry.get("error")
        parts.append(f"{tab}：{error}" if isinstance(error, str) and error.strip() else tab)
    return "；".join(parts)


def _conclusion_light(alo2, *, source_incomplete=False, omitted=False) -> dict:
    if alo2["_failed"]:
        # ALO-GAP-無紅燈：燈沒有紅；燈為灰，文案照抄 ALO-2 那一格的失敗字串（不說成尚未建立持倉）。
        return {"_tone": "灰", "text": alo2["placeholder"]["text"], "_max_bucket": None, "_page_class": status_class.ERROR}
    if alo2["_holdings_empty"]:
        if omitted or source_incomplete:
            # BL-0411／F-18：持倉列全數在載入時被略過 —— 不是「沒有持倉」（DEC-2026-10-30-04）。
            # 第二輪（稽核 B1）：~~`if omitted:`~~ → 保單分頁被略過（`source_incomplete`）同理（有意識的更正，不是漏刪）。
            return {"_tone": "灰", "text": TEXT_UNDECIDABLE_GAP, "_max_bucket": None, "_incomplete": True,
                    "_page_class": status_class.MISSING}
        return {"_tone": "灰", "text": TEXT_NO_HOLDING, "_max_bucket": None, "_page_class": status_class.NO_HOLDING}
    # 頁級分類（獨立稽核 S1；F-18「略過列歸資料未備」）：未設定那幾支在持倉來源有略過的分頁或列時，頁級分類歸資料未備
    # （字樣、色、旗標一字不動；只有 `_page_class` 不同）。
    unset_class = status_class.MISSING if source_incomplete else status_class.UNSET
    if alo2["_target_unset"]:
        return {"_tone": "灰", "text": TEXT_NO_TARGET, "_max_bucket": None, "_page_class": unset_class}
    if alo2["_tolerance"] is None:
        return {"_tone": "灰", "text": TEXT_NO_TOLERANCE, "_max_bucket": None, "_page_class": unset_class}
    if alo2["placeholder"] is not None:
        # ALO-GAP-燈讀不到差距：基準未選。
        # 頁級分類讀佔位自己記的 `_empty_kind`（`_placeholder` 的明示欄位，不比對字面）：「算不出來」＝不適用／未設定（A5b），
        # 「來源缺」「部分缺」＝資料未備（A5a）。
        kind = alo2["placeholder"].get("_empty_kind")
        page_class = unset_class if kind == "算不出來" else status_class.MISSING
        return {"_tone": "灰", "text": alo2["placeholder"]["text"], "_max_bucket": None, "_page_class": page_class}
    computed = [r for r in alo2["_rows"] if r["_diff"] is not None]
    blocked = [r for r in alo2["_rows"] if r["_blocks_lamp"]]
    # F-13／F-19（DEC-2026-10-30-04）：有任何一列沒評估到差距、或持倉集合本身不完整 → 不得推論整體在帶內。
    incomplete = source_incomplete or len(computed) < len(alo2["_rows"])
    flag = {"_incomplete": True} if incomplete else {}
    if blocked:
        # ALO-GAP-燈讀不到差距：44 逐字「取絕對值最大者」—— 有一個有目標的類別差距算不出來時，
        # 最大者是哪一個就不知道；本頁不拿其餘類別的差距去點名，也不宣稱皆在帶內。
        # F-14（DEC-2026-10-30-04）：~~`blocked[0]["_gap_text"]`~~ 在 74 A5c 那一條路是 None（燈有狀態沒有字）→ 既有「配置差距無法判定」。
        return {"_tone": "灰", "text": blocked[0]["_gap_text"] or TEXT_UNDECIDABLE_GAP, "_max_bucket": None,
                "_page_class": status_class.MISSING, **flag}
    outside = [r for r in computed if exceeds(r["_diff"], alo2["_tolerance"])]
    if not outside:
        # 含全部差 0、以及差距剛好等於容許帶（ALO-GAP-端點）。
        if incomplete:
            # F-13／F-19：~~「各類別皆在容許帶內」~~（44 `ALO-0` 規則欄；44 待依 DEC-2026-10-30-04 增修〔44 凍結，未改〕）。
            return {"_tone": "灰", "text": TEXT_UNDECIDABLE_GAP, "_max_bucket": None,
                    "_page_class": status_class.MISSING, **flag}
        return {"_tone": "灰", "text": TEXT_ALL_IN_BAND, "_max_bucket": None, "_page_class": status_class.NORMAL}
    top = max(abs(r["_diff"]) for r in outside)
    leaders = [r["_bucket"] for r in outside if math.isclose(abs(r["_diff"]), top, abs_tol=1e-9)]
    # ALO-GAP-同差並列：全列，依 alo_bucket_names 的順序；不在名單裡的照 ALO-2 的列序排在後面。
    names = alo2["_bucket_names"]
    row_order = list(leaders)
    leaders = sorted(row_order, key=lambda b: (0, names.index(b)) if b in names else (1, row_order.index(b)))
    # ALO-GAP-燈的正負號：印絕對值。
    text = f"{'、'.join(leaders)} 與目標差 {top:.1f} 個百分點"
    # 已評估類別的結果照留（F-13：「已成功評估的類別結果可以保留」）；不完整時只記 `_incomplete`，字樣不動。
    return {"_tone": "黃", "text": text, "_max_bucket": leaders[0], "_leaders": tuple(leaders),
            "_page_class": status_class.ATTENTION, **flag}


def _build_alo0(alo2) -> dict:
    light = conclusion_light(alo2)
    if not isinstance(light["text"], str) or not light["text"]:
        # F-14（DEC-2026-10-30-04）：任何正式狀態不得有狀態而沒有字 —— 走到這裡是本檔 bug，不畫一枚沒有字的燈。
        raise AssertionError(f"ALO-0 沒有字：{light!r}")
    glyph, state_word = _LAMP_LOOK_FAILED if alo2["_failed"] else _LAMP_LOOK[light["_tone"]]
    block = {
        "code": "ALO-0",
        "title": BLOCK_TITLES["ALO-0"],
        "answers": ANSWERS["ALO-0"],
        "_layer": 1,
        "_default_open": True,
        "_reads": ("ALO-2",),
        "_tone": light["_tone"],
        "_max_bucket": light["_max_bucket"],
        # BL-0525 Batch D：並列最大絕對差距的全部類別（`conclusion_light` 已算出、已依名單順序；一句主判讀只讀這個鍵，不重算）。
        "_leaders": tuple(light.get("_leaders", ())),
        # 頁級分類（P3；ui_v2/status_class.py）：由判定分支明示，頁級 aggregation 只讀它，不比對字面或 `_tone`。
        "_page_class": light["_page_class"],
        "glyph": glyph,
        "state_word": state_word,
        "text": light["text"],
        # BL-0411／F-18：略過的持倉列各一行，放在說明行最前面（沒有 → 與動手前相同）；第二輪（稽核 B1）：被略過的分頁那一行排在它們之前。
        "detail_lines": list(light.get("lines") or ()) + [
            DEV_NOTE_ALO0 + TEXT_ALO0_READS,
            HINT_NOTE,
        ],
        "buttons": [],
        "badges": [],
        # 頁級規則（DEC-2026-10-30-04 P3，尚未實作）讀的分類欄位：只在成立時加鍵。
        **{key: light[key] for key in ("_incomplete", "_omitted_rows") if light.get(key)},
        # 頁級容器（P3）照印這一枚燈「自己的附行」（略過的分頁、略過的持倉列）＝ `detail_lines` 最前面這幾行（其後是固定說明句，不屬附行）。
        # 只記**行數**、不另存一份字：一般畫面管線（`plain` 換字）只對 `detail_lines` 本身換字，另存的副本會帶著未換字的原文。只在有附行時加鍵。
        **({"_attached_n": len(light["lines"])} if light.get("lines") else {}),
    }
    # BL-0250 批次 3-B（總管第二輪裁定第 1、4 點）：燈照抄 ALO-2 那一格的失敗字串時，資料類一併照抄；燈的 ◇ 是衍生狀態。
    if alo2["_failed"]:
        page_health.copy_fetch_classes(block, alo2["placeholder"])
    # D-3 第二輪（稽核 B1）：被略過的保單分頁那一句「⛔ 取數失敗：…」屬持倉（同持倉體檢 `errors["holding"]`）。
    page_health.tag_fetch_class(block, light.get("_skipped_tab_text"), page_health.DATA_CLASSES["holding"])
    return page_health.tag_derived(block, page_health.DERIVED_LAMP)


# ───────────────────────── ALO-1 ─────────────────────────


def _save_error_lines(dataset, keys) -> list:
    errors = dataset.get("save_errors") or {}
    for key in keys:
        if errors.get(key):
            # 44 逐字「存檔寫入失敗 → 卡上顯示失敗訊息原文」—— 原文照印，不改寫、不截斷。
            return [TEXT_SAVE_FAILED + "：" + errors[key]]
    return []


def _save_error_parts(dataset, keys) -> tuple:
    """一枚存檔寫兩鍵的塊（ALO-1、ALO-4）用：回 `(卡片層 error_lines, 逐鍵 key_error_lines)`。

    客戶 2026-10-09 裁示：兩鍵**恰好一鍵**寫失敗 → 已成功的那一鍵保留（不 rollback），
    失敗的那一鍵在**它自己的輸入欄原位**顯示 `44` 既有的「⛔ 取數失敗：<訊息原文>」（`fetch_failed_text`），
    卡片層不再印一次（同一件事不印兩次）。兩鍵都失敗 → 照舊只走卡片層 `_save_error_lines`，一字不變。
    """
    errors = dataset.get("save_errors") or {}
    failed = [key for key in keys if errors.get(key)]
    if len(keys) == 2 and len(failed) == 1:
        return [], {failed[0]: [fetch_failed_text(errors[failed[0]])]}
    return _save_error_lines(dataset, keys), {}


# `44` ALO-1：留空的那一列不計入合計。
# 2026-11-02 PORT：本體搬到 `services/v2_domain/holdings.py::target_sum`（判定一字未改），此處 re-export 同一個函式物件。
target_sum = _v2d.holdings.target_sum


def _build_alo1(dataset) -> dict:
    targets = setting_value(dataset, "alo_target_weights")
    tolerance = setting_value(dataset, "alo_tolerance_pp")
    keys = ("alo_target_weights", "alo_tolerance_pp")
    failure = settings_failure(dataset)
    inputs, rows = [], []
    # ALO-GAP-留空列存不存：留空的那一列照已存的樣子呈現。
    for index, target in enumerate(targets or ()):
        inputs.append(_field(f"alo_target_{index}_bucket", "類別", target["bucket"]))
        inputs.append(_field(f"alo_target_{index}_weight", "目標比重 weight_ratio", target["weight_ratio"]))
        weight = target["weight_ratio"]
        rows.append(
            {
                "_bucket": target["bucket"],
                "_weight": weight,
                "bucket_text": target["bucket"],
                "weight_text": "" if weight is None else format_number(weight),
                "tail_text": TEXT_NOT_READY if weight is None else "",
                # BL-0250 批次 3-B（總管第二輪裁定第 2 點）：目標比重留空，列尾畫 ◇；鍵寫這一個設定的中文名。
                **({page_health.MISSING_KEYS_KEY: (_KEY_TARGET,)} if weight is None else {}),
            }
        )
    if failure is None:
        inputs.append(_field("alo_tolerance_pp", "容許帶（百分點）", tolerance))
    sum_lines = []
    if targets:
        total = target_sum(targets)
        if not math.isclose(total, 1.0, abs_tol=1e-9):
            # 44 逐字「合計不等於 1 時卡上顯示合計值與差額，不自動歸一」
            sum_lines = [f"合計 {format_number(total)}", f"差額 {format_number(total - 1.0)}"]
    unset_lines = []
    if not targets and failure is None:
        unset_lines.append(TEXT_UNSET)
    if failure is not None:
        tolerance_text = ""  # 值取不到，不寫「未設定」（ALO-GAP-設定取數失敗）
    else:
        tolerance_text = TEXT_UNSET if tolerance is None else format_number(tolerance)
    error_lines, key_error_lines = _save_error_parts(dataset, keys)
    return {
        "code": "ALO-1",
        "title": BLOCK_TITLES["ALO-1"],
        "answers": ANSWERS["ALO-1"],
        "_layer": 2,
        "_default_open": True,
        "_tone": "紅" if failure is not None else "中性",
        # ALO-GAP-設定取數失敗
        "placeholder": _failure_placeholder(dataset, ("user_setting",)) if failure is not None else None,
        "intro_line": TEXT_INTRO,
        "inputs": inputs,
        "_rows": rows,
        "column_labels": ["類別", "目標比重 weight_ratio"],
        "tolerance_text": tolerance_text,
        "tolerance_lines": [] if failure is not None else ["容許帶：" + tolerance_text],
        "sum_lines": sum_lines,
        "unset_lines": unset_lines,
        "error_lines": error_lines,
        "key_error_lines": key_error_lines,
        # ALO-GAP-存檔停用：不宣告停用條件。ALO-GAP-新增類別：不畫新增鈕。
        "buttons": [_button(TEXT_SAVE, "存檔", keys=keys)],
        "detail_lines": [HINT_NOTE],
        "badges": [],
    }


def top_lines(dataset) -> list:
    """頁面頂端那一行灰字（ALO-GAP-灰字落點）。44 逐字「目標合計 X%」。"""
    targets = setting_value(dataset, "alo_target_weights")
    if not targets:
        return []
    total = target_sum(targets)
    if math.isclose(total, 1.0, abs_tol=1e-9):
        return []
    return [f"目標合計 {format_number(total * 100.0)}%"]


# ───────────────────────── ALO-3 ─────────────────────────


def _build_alo3(dataset, alo2) -> dict:
    scenario_rows = setting_value(dataset, "alo_scenario_input") or []
    keys = ("alo_scenario_input",)
    placeholder = None
    if alo2["placeholder"] is not None:
        # 目標未設那一種是 44 ALO-1 空狀態欄逐字寫的；另外兩種是 ALO-GAP-ALO3上游。
        placeholder = dict(alo2["placeholder"])
    elif alo2["_no_denominator"]:
        # ALO-GAP-多理由並列：ALO-2 沒有分母（每一類都缺值、理由不只一種）。不算試算總額 ——
        # 那不是「合計不為正」，是「沒有合計」；照 44 5.5「來源缺」畫列序最先的那一個理由（各理由嚴重度相同），不新編句子。
        first = next(r for r in alo2["_rows"] if r["_value"] is None)   # `_missing_reasons[0]` 那一列
        placeholder = page_health.tag_missing(_placeholder(alo2["_missing_reasons"][0], "來源缺"), *first["_current_keys"])

    rows_by_bucket = {r["_bucket"]: r for r in alo2["_rows"]}
    accepted = {}
    inputs, input_rows = [], []
    for index, item in enumerate(scenario_rows):
        amount = item["amount_twd"]
        inputs.append(_field(f"alo_scenario_{index}_bucket", "類別", item["bucket"]))
        # ALO-GAP-金額標籤
        inputs.append(_field(f"alo_scenario_{index}_amount", "金額 amount_twd", amount))
        tail, effective = "", False
        missing_keys = ()   # BL-0250 批次 3-B（總管第二輪裁定第 2、3 點）：這一列 ◇ 的成因，在判定分支就地記下
        if amount is None:
            tail = TEXT_NOT_READY
            missing_keys = (_KEY_SCENARIO,)
        elif placeholder is None:
            base = rows_by_bucket.get(item["bucket"])
            if base is None:
                # ALO-GAP-ALO3類別不在清單：那一列不生效，列尾照「算不出來」模板寫。
                tail = TEXT_NA_UNKNOWN_BUCKET
            elif base["_value"] is None:
                tail = base["current_text"]
                missing_keys = base["_current_keys"]
            elif base["_value"] + accepted.get(item["bucket"], 0.0) + amount < 0:
                tail = TEXT_NA_OVERFLOW
            else:
                accepted[item["bucket"]] = accepted.get(item["bucket"], 0.0) + amount
                effective = True
        input_rows.append(
            {
                "bucket_text": item["bucket"],
                "amount_text": "⬜" if amount is None else format_twd(amount),
                "tail_text": tail,
                "_effective": effective,
                # 金額留空 → 列尾照 44 寫資料未備，金額格同一個成因（其四第 2 條；正式模式畫 ◇）。
                **({"_missing_cells": ("amount_text",)} if amount is None else {}),
                **({page_health.MISSING_KEYS_KEY: tuple(missing_keys)} if missing_keys else {}),
            }
        )

    result_rows = []
    total_note = None
    if placeholder is None and scenario_rows:
        new_values = {
            r["_bucket"]: r["_value"] + accepted.get(r["_bucket"], 0.0)
            for r in alo2["_rows"]
            if r["_value"] is not None
        }
        total = sum(new_values.values())
        if total <= 0:
            # ALO-GAP-試算總額：不出任何比重，卡上照「算不出來」模板寫。
            total_note = _placeholder(TEXT_NA_ZERO_TOTAL, "算不出來")
        for base in (alo2["_rows"] if total_note is None else ()):
            row = {"_bucket": base["_bucket"], "bucket_text": base["bucket_text"]}
            if base["_value"] is None:
                row["_share_pct"], row["share_text"] = None, base["current_text"]
                row["_new_diff"], row["new_diff_text"] = None, "⬜"
                if base["_has_target"]:   # 基準值缺 ＝ 資料未備（其四第 2 條）；沒有目標又缺基準值 ＝ 兩種成因並存，照舊 ⬜
                    row["_missing_cells"] = ("new_diff_text",)
                # BL-0250 批次 3-B（總管第二輪裁定第 3 點）：試算後差額缺 —— 基準值缺那一邊必記；目標比重也留空時兩邊都記。
                page_health.tag_missing(row, *base["_current_keys"],
                                        *((_KEY_TARGET,) if base["_has_target"] and base["_target_pct"] is None else ()))
            else:
                row["_share_pct"] = new_values[base["_bucket"]] / total * 100.0
                row["share_text"] = format_share(row["_share_pct"])
                if base["_target_pct"] is None:
                    row["_new_diff"], row["new_diff_text"] = None, "⬜"
                    if base["_has_target"]:   # 目標比重留空 ＝ 資料未備；沒有目標 ＝ 不適用，照舊 ⬜
                        row["_missing_cells"] = ("new_diff_text",)
                        page_health.tag_missing(row, _KEY_TARGET)   # BL-0250 批次 3-B（裁定第 2、3 點）
                else:
                    # ALO-GAP-ALO3目標：目標取 ALO-1 的已存值（經 ALO-2）。
                    row["_new_diff"] = row["_share_pct"] - base["_target_pct"]
                    row["new_diff_text"] = format_pp(row["_new_diff"])
            result_rows.append(row)

    buttons = []
    unset_lines = []
    if not scenario_rows and settings_failure(dataset) is None:
        # ALO-GAP-提示文字；ALO-GAP-新增假設與只掛一枚
        unset_lines.append(TEXT_UNSET)
        buttons.append(_button(TEXT_ADD_SCENARIO, "新增列"))
    buttons.append(_button(TEXT_SAVE, "存檔", keys=keys))
    if total_note is not None:
        placeholder = total_note
    tones = {placeholder["_tone"]} if placeholder else set()
    # 客戶 2026-10-16 裁示第 7 點：列尾「⬜ 不適用：…」推導出的卡片色由黃改灰（與同卡總額為零的 `算不出來` placeholder 一致）。
    if any(r["tail_text"] == TEXT_NA_UNKNOWN_BUCKET for r in input_rows):
        tones.add("灰")
    if any(r["tail_text"] == TEXT_NA_OVERFLOW for r in input_rows):
        tones.add("灰")
    if any(r["tail_text"].startswith("⬜ 資料未備") for r in input_rows):
        tones.add("灰")
    tone = next((c for c in ("紅", "黃", "灰") if c in tones), "中性")
    return {
        "code": "ALO-3",
        "title": BLOCK_TITLES["ALO-3"],
        "answers": ANSWERS["ALO-3"],
        "_layer": 2,
        "_default_open": True,
        "_tone": tone,
        "inputs": inputs,
        "input_labels": ["類別", "金額 amount_twd", ""],
        "input_rows": input_rows,
        "column_labels": ["類別", "試算後比重", "與目標的新差額"],
        "_rows": result_rows,
        "placeholder": placeholder,
        "unset_lines": unset_lines,
        "error_lines": _save_error_lines(dataset, keys),
        "buttons": buttons,
        "detail_lines": [HINT_NOTE, "試算只是算術結果，列的順序照 ALO-2，不代表先後"],
        "badges": [],
    }


# ───────────────────────── ALO-4 ─────────────────────────


def _fx_missing_for_mv(dataset) -> list:
    """市值基準下缺換算匯率的鍵（依持倉順序、不重複）。~~只看美元~~ → 2026-10-13 新臺幣以外一律換鍵檢查
    （ALO-GAP-非美元幣別）；空列表＝不缺。"""
    missing = []
    for holding in aggregated_holdings(dataset):
        nav = latest_nav(dataset, holding["fund_code"])
        if nav is None or nav["ccy"] == "TWD":
            continue
        key = fx_key_for(nav["ccy"])
        if fx_for_date(dataset, nav["nav_date"], key) is None and key not in missing:
            missing.append(key)
    return missing


def _build_alo4(dataset) -> dict:
    holdings = aggregated_holdings(dataset)
    basis = setting_value(dataset, "alo_basis")
    bucket_names = setting_value(dataset, "alo_bucket_names")
    keys = ("alo_basis", "alo_bucket_names")

    setting_failed = settings_failure(dataset) is not None
    inputs = (
        []
        if setting_failed
        else [_field("alo_basis", "比重基準", basis, options=(BASIS_COST, BASIS_MV))]
    )
    for index, name in enumerate(bucket_names or ()):
        inputs.append(_field(f"alo_bucket_name_{index}", f"類別名稱 {index + 1}", name))

    assign_rows, unassigned, mismatched = [], [], []
    for holding in holdings:
        fund_text = f"{holding['fund_name']}（{holding['fund_code']}）"
        bucket = holding["bucket"]
        # ALO-GAP-指派欄：唯讀，畫面上沒有任何可以改它的輸入元件。
        assign_rows.append(
            {
                "_fund_code": holding["fund_code"],
                "_readonly": True,
                "fund_text": fund_text,
                "bucket_text": bucket if bucket is not None else TEXT_UNSET,
                "category_text": category_of(holding, bucket_names),
            }
        )
        if bucket is None:
            unassigned.append(f"未指派：{fund_text}")
        elif bucket not in (bucket_names or ()):
            mismatched.append(f"類別名稱裡沒有「{bucket}」：{fund_text} 併入{UNCLASSIFIED}")

    detail_lines = []
    failure = fetch_error(dataset, _source_tables(basis))
    fail_nodes = [_failure_placeholder(dataset, _source_tables(basis))] if failure is not None else []
    fx_missing_keys = (
        _fx_missing_for_mv(dataset) if failure is None and basis == BASIS_MV and holdings else []
    )
    fx_missing = bool(fx_missing_keys)
    if fx_missing:
        # 44 ALO-4 空狀態：基準不自動退回成本。ALO-GAP-缺匯率不帶鍵。
        detail_lines.append(TEXT_FX_MISSING_ALO4)   # ALO-GAP-ALO4缺匯率字面：非美元同一句，鍵名寫在摘要
    detail_lines.append("每一檔的類別在 Sheets 維護，本塊唯讀呈現；本塊的存檔只寫比重基準與類別名稱兩鍵")
    detail_lines.append(HINT_NOTE)

    buttons = []
    goto_note = None
    holdings_empty = not holdings and fetch_error(dataset, ("holding",)) is None
    # 44 逐字「持倉表為空或不為空，本塊都掛一枚「前往 Sheets 維護持倉」按鈕」
    # ALO-GAP-失敗時導覽鈕：holding 取數失敗時是空是滿不知道；兩種都掛，所以照掛，但不把它當成空。
    # ALO-GAP-線框導覽鈕：線框缺持倉表為空的那一種，照 44。ALO-GAP-導覽目的地：不接連結。
    # ALO-GAP-導覽改指派：已裁結案（用途改為去 Sheets 維護持倉與指派；出現條件第二十一輪改為空或不空都出現）。
    buttons.append(_button(TEXT_GOTO_SHEETS, "導覽"))
    goto_note = TEXT_SHEETS_READONLY
    buttons.append(_button(TEXT_SAVE, "存檔", keys=keys))

    missing = []
    if holdings_empty:
        missing.append("holding")
    if basis is None and not setting_failed:
        missing.append("alo_basis")
    if not bucket_names and not setting_failed:
        missing.append("alo_bucket_names")
    missing.extend(fx_missing_keys)   # ~~missing.append(FX_KEY)~~ → 2026-10-13：缺哪幾個鍵就列哪幾個
    summary = "基準 " + (BASIS_LABELS[basis] if basis else ("取不到" if setting_failed else "未設定"))
    # D-3 第三輪（獨立稽核 should-fix 1；客戶 2026-10-30 裁示 `DEC-2026-10-30-04` F-18）：保單分頁上有持倉列沒寫進持倉時，
    # ~~「未指派 N 檔」~~ 會讀成整組持倉的未指派數 —— 那幾列根本沒有進來，有沒有指派類別無從得知，也不得算成未指派。
    # ⇒ 件數那一格改既有 `⬜ 資料未備`（正式模式畫成 ◇，同 `ALO-6` 件數與合併頁件數 chip）；已知未指派的那幾檔照舊逐檔列在
    # `unassigned_lines`。略過的是哪幾列由 `ALO-0` 燈下與 `ALO-6` 表尾寫出（本塊不重寫一份）。有意識的更正，不是漏刪。
    omitted = page_health.omitted_rows(dataset)
    # ~~`TEXT_NOT_READY`~~ → `TEXT_OMITTED_COUNT`（D-3 第三輪補：帶資料類「持倉」，與持股側一致；有意識的更正，不是漏刪）
    unassigned_count = TEXT_OMITTED_COUNT if omitted else f"{len(unassigned)} 檔"
    summary += f"；類別 {len(bucket_names or ())} 個；未指派 {unassigned_count}"
    if missing:
        summary += "；缺 " + "、".join(missing)
    if failure is not None:
        summary += "；取數失敗"
    error_lines, key_error_lines = _save_error_parts(dataset, keys)
    block = {
        "code": "ALO-4",
        "title": BLOCK_TITLES["ALO-4"],
        "answers": ANSWERS["ALO-4"],
        "_layer": 3,
        "_default_open": False,
        "_tone": "紅" if failure is not None else ("灰" if fx_missing else "中性"),
        "summary_text": summary,
        "fail_nodes": fail_nodes,
        "inputs": inputs,
        "basis_line": "" if setting_failed else "目前基準：" + (BASIS_LABELS[basis] if basis else TEXT_UNSET),
        "basis_option_labels": dict(BASIS_LABELS),
        "bucket_unset_lines": [] if (bucket_names or setting_failed) else [TEXT_UNSET],
        "assign_labels": ["基金", "Sheets 上的類別", "本頁歸入"],
        "_assign_rows": assign_rows,
        "unassigned_lines": unassigned,
        "mismatch_lines": mismatched,
        "goto_note": goto_note,
        "error_lines": error_lines,
        "key_error_lines": key_error_lines,
        "buttons": buttons,
        "detail_lines": detail_lines,
        "badges": [],
    }
    if fx_missing:   # BL-0250 批次 3-B（裁定第 1 點）：「缺換算匯率」那一句屬市場指標（畫面字不變）
        page_health.tag_missing(block, _CLASS_FX)
    if omitted:      # D-3 第三輪：件數那一格的 ◇ 屬持倉（沒寫進持倉的列）
        page_health.tag_missing(block, _CLASS_HOLDING)
    return block


# ───────────────────────── ALO-5 ─────────────────────────


def export_text(alo2, alo3) -> str:
    """一份表格檔。內容與畫面上的列逐格相同，欄名沿畫面欄名（ALO-GAP-匯出兩組欄名）。"""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    if not alo3["_rows"]:
        # 44 逐字「匯出只含 `ALO-2` 的列，並在檔首註明未含試算」
        writer.writerow([TEXT_NO_SCENARIO_IN_EXPORT])
    writer.writerow(alo2["column_labels"])
    for row in alo2["_rows"]:
        writer.writerow(
            [row["bucket_text"], row["current_text"], row["target_text"], row["diff_text"], row["band_text"]]
        )
    if alo3["_rows"]:
        writer.writerow([])
        writer.writerow(alo3["column_labels"])
        for row in alo3["_rows"]:
            writer.writerow([row["bucket_text"], row["share_text"], row["new_diff_text"]])
    return buffer.getvalue()


def _build_alo5(alo2, alo3) -> dict:
    has_rows = bool(alo2["_rows"])  # ALO-GAP-無列判定
    button = _button(
        "匯出",
        "匯出",
        enabled=has_rows,
        disabled_reason="" if has_rows else TEXT_NO_EXPORT_ROWS,
    )
    parts = ["ALO-2 的列"] + (["ALO-3 的列"] if alo3["_rows"] else [])
    return {
        "code": "ALO-5",
        "title": BLOCK_TITLES["ALO-5"],
        "answers": ANSWERS["ALO-5"],
        "_layer": 3,
        "_default_open": False,
        "_tone": "中性",
        "summary_text": (f"可匯出 {len(alo2['_rows'])} 列" if has_rows else TEXT_NO_EXPORT_ROWS),
        "_export_text": export_text(alo2, alo3) if has_rows else "",
        "file_name": "alo_export.csv",
        "detail_lines": [
            ("匯出檔會含：" + "、".join(parts)) if has_rows else TEXT_NO_EXPORT_ROWS,
            "匯出不寫入任何資料表",
            HINT_NOTE,
        ],
        "buttons": [button],
        "badges": [],
    }


# ───────────────────────── ALO-6 ─────────────────────────


def _build_alo6(dataset) -> dict:
    holdings = aggregated_holdings(dataset)
    basis = setting_value(dataset, "alo_basis")  # ALO-GAP-ALO6基準
    bucket_names = setting_value(dataset, "alo_bucket_names")
    policy_name = {p["policy_id"]: p["policy_name"] for p in dataset["policy"]}
    # ALO-GAP-ALO6幣別：44 規則欄沒有幣別欄，本頁不顯示。
    labels = ["基金", "保單", "類別", "基準值", "佔所屬類別", "佔總體"]
    # ALO-GAP-保單失敗從嚴：policy 失敗整塊進系統錯誤。
    failure = fetch_error(dataset, _source_tables(basis) + ("policy",))
    if failure is not None or not holdings:
        # 44 ALO-6 空狀態「無任何持倉 → `來源缺`」；ALO-GAP-來源缺按鈕：不畫重新取數。
        # 取數失敗照 44 5.5 系統錯誤通用模板（ALO-GAP-取數失敗）。
        node = (
            _failure_placeholder(dataset, _source_tables(basis) + ("policy",))
            if failure is not None
            else page_health.tag_missing(_placeholder(empty_source_text(["holding"]), "來源缺"), _CLASS_HOLDING)
        )
        empty = {
            "code": "ALO-6",
            "title": BLOCK_TITLES["ALO-6"],
            "answers": ANSWERS["ALO-6"],
            "_layer": 4,
            "_default_open": False,
            "_tone": node["_tone"],
            "summary_text": "取數失敗" if failure is not None else "缺 holding",
            "column_labels": labels,
            "_rows": [],
            "placeholder": node,
            # D-3 第三輪（稽核 should-fix 1；F-18）：持倉列全數被略過時，略過的是哪幾列接在表尾位置（~~`[]`~~；沒有 → 照舊空）。
            # 取數失敗那一支不加（整塊照舊只寫系統錯誤；略過的列照舊由 `ALO-0` 燈下寫出）。有意識的更正，不是漏刪。
            "footer_lines": [] if failure is not None else page_health.omitted_row_lines(page_health.omitted_rows(dataset)),
            "detail_lines": [HINT_NOTE],
            "buttons": [],
            "badges": [],
        }
        if empty["footer_lines"]:   # 略過列那幾行的 ◇ 屬持倉（D-3 第三輪）
            page_health.tag_missing(empty, _CLASS_HOLDING)
        return empty

    rows = []
    for holding in holdings:
        cat = category_of(holding, bucket_names)
        missing_key = None
        if basis is None:
            value, reason = None, TEXT_NA_NO_BASIS
        else:
            value, reason, missing_key = basis_value_with_key(dataset, holding, basis)
        rows.append(
            {
                "_fund_code": holding["fund_code"],
                "_bucket": cat,
                "_value": value,
                "_reason": reason,
                "fund_text": f"{holding['fund_name']}（{holding['fund_code']}）",
                "policy_text": policy_name.get(holding["policy_id"], "⬜"),
                "bucket_text": cat,
                # 44 ALO-6 空狀態「某檔缺基準值 → 該列基準值格 `⬜`」
                "value_text": "⬜" if value is None else format_twd(value),
            }
        )
        # ◆／◇ 小批（44 第七節第三小節之七其四第 2 條）：這一格的 ⬜ 出自資料未備那一支 → 記在 `_missing_cells`，正式模式畫 ◇（`ui_v2/symbols.py`）；判定不變。
        # 保單名查不到 ＝ 保單表沒有這一列；基準值缺而且基準已選 ＝ `basis_value` 的缺值那幾支（皆為資料未備）；
        # 基準未選 ＝ 不適用，照舊 ⬜。
        # 直接持有（`DIRECT`）不記，比照持倉體檢單檔展開（獨立稽核回修）。
        missing_cells = [] if holding["policy_id"] in policy_name or holding["policy_id"] == "DIRECT" else ["policy_text"]
        if value is None and basis is not None:
            missing_cells.append("value_text")
        if missing_cells:
            rows[-1]["_missing_cells"] = tuple(missing_cells)
            # BL-0250 批次 3-B（總管第二輪裁定第 1、3 點）：保單名那一格屬保單；基準值那幾格屬缺值那一支的資料類。
            page_health.tag_missing(rows[-1], *(
                ([page_health.DATA_CLASSES["policy"]] if "policy_text" in missing_cells else [])
                + ([missing_key] if "value_text" in missing_cells else [])))
    included = [r for r in rows if r["_value"] is not None]
    total = sum(r["_value"] for r in included)
    by_bucket = {}
    for row in included:
        by_bucket[row["_bucket"]] = by_bucket.get(row["_bucket"], 0.0) + row["_value"]
    for row in rows:
        if row["_value"] is None or total <= 0:
            row["_in_bucket"], row["_in_total"] = None, None
            row["in_bucket_text"], row["in_total_text"] = "⬜", "⬜"
            if row["_value"] is None and basis is not None:   # 同列基準值格的成因；合計不為正那一支 ＝ 不適用，照舊 ⬜
                row["_missing_cells"] = tuple(row.get("_missing_cells", ())) + ("in_bucket_text", "in_total_text")
        else:
            row["_in_bucket"] = row["_value"] / by_bucket[row["_bucket"]]
            row["_in_total"] = row["_value"] / total
            row["in_bucket_text"] = format_number(row["_in_bucket"])
            row["in_total_text"] = format_number(row["_in_total"])

    footer = []
    if included and total > 0:
        # ALO-GAP-ALO6表尾：逐類別各一個，再加總體一個。
        for bucket in by_bucket:
            subtotal = sum(r["_in_bucket"] for r in rows if r["_bucket"] == bucket and r["_in_bucket"] is not None)
            footer.append(f"類別內佔比合計（{bucket}） {format_number(subtotal)}")
        footer.append(f"總體佔比合計 {format_number(sum(r['_in_total'] for r in included))}")
    excluded = len(rows) - len(included)
    if excluded:
        footer.append(f"被排除 {excluded} 檔")
    # D-3 第三輪（獨立稽核 should-fix 1；客戶 2026-10-30 裁示 `DEC-2026-10-30-04` F-18「頁燈、持有 N 檔、配置／持股整體判定
    # 都不能假裝覆蓋完整集合」）：保單分頁上有持倉列沒寫進持倉時，~~摘要「N 檔」~~ 與表尾「總體佔比合計 100.0%」都只涵蓋被接受的持倉
    # ⇒ 摘要的件數改既有 `⬜ 資料未備`（正式模式畫成 ◇，同合併頁件數 chip `P.missing_chip`），表尾各合計之後接略過的列各一行
    # （`page_health.omitted_row_lines`，字同 `ALO-0` 燈下）。合計的數字照舊（量的不變式：被接受的那幾檔合計照舊是 100%），
    # 列、分母、「被排除 N 檔」一個都不動。單頁與合併頁「基金占比」都讀本塊的表尾，不各寫一份。沒有略過的列 → 逐鍵與動手前相同。
    # 有意識的更正，不是漏刪。
    omitted = page_health.omitted_rows(dataset)
    footer += page_health.omitted_row_lines(omitted)
    detail = [HINT_NOTE, DEV_NOTE_ALO6]
    if basis is None:
        detail.insert(0, TEXT_NA_NO_BASIS)
    block = {
        "code": "ALO-6",
        "title": BLOCK_TITLES["ALO-6"],
        "answers": ANSWERS["ALO-6"],
        "_layer": 4,
        "_default_open": False,
        "_tone": "灰" if excluded else "中性",
        # ~~`TEXT_NOT_READY`~~ → `TEXT_OMITTED_COUNT`（D-3 第三輪補：帶資料類「持倉」，與持股側一致；有意識的更正，不是漏刪）
        "summary_text": (TEXT_OMITTED_COUNT if omitted else f"{len(rows)} 檔") + (f"；被排除 {excluded} 檔" if excluded else ""),
        "column_labels": labels,
        "_rows": rows,
        "placeholder": None,
        "footer_lines": footer,  # ALO-GAP-排除顆粒
        "detail_lines": detail,
        "buttons": [],
        "badges": [],
    }
    if omitted:      # 件數那一格與略過列那幾行的 ◇ 屬持倉
        page_health.tag_missing(block, _CLASS_HOLDING)
    return block


# ───────────────────────── ALO-7 ─────────────────────────


def _setting_text(key, value) -> str:
    if key == "alo_target_weights":
        # ALO-GAP-ALO7值格
        return "／".join(
            f"{t['bucket']} {'⬜' if t['weight_ratio'] is None else format_number(t['weight_ratio'])}"
            for t in value
        )
    return format_number(value)


def _build_alo7(dataset) -> dict:
    """ALO-GAP-ALO7重疊：本塊與 ALO-1 回答同一件事，兩塊照畫，不替 44 消除。"""
    keys = ("alo_target_weights", "alo_tolerance_pp")
    values = {key: setting_value(dataset, key) for key in keys}
    labels = ["鍵名", "當前值", "最後修改時間"]
    base = {
        "code": "ALO-7",
        "title": BLOCK_TITLES["ALO-7"],
        "answers": ANSWERS["ALO-7"],
        "_layer": 4,
        "_default_open": False,
        "column_labels": labels,
        "detail_lines": [
            "本塊只有一個時間點，不依時間排序。",
            DEV_NOTE_ALO7,
            HINT_NOTE,
        ],
        "buttons": [],
        "badges": [],
    }
    failure = settings_failure(dataset)
    if failure is not None:
        # ALO-GAP-設定取數失敗
        node = _failure_placeholder(dataset, ("user_setting",))
        return {**base, "_tone": "紅", "summary_text": "取數失敗", "_rows": [], "placeholder": node}
    missing = [key for key in keys if values[key] in (None, [])]
    if len(missing) == len(keys):
        # 44 ALO-7 空狀態：兩鍵皆為空 → `來源缺`，文案「尚未設定目標」。
        return {
            **base,
            "_tone": "灰",
            "summary_text": "缺 " + "、".join(keys),
            "_rows": [],
            # BL-0250 批次 3-B（總管第二輪裁定第 2 點）：「尚未設定目標」畫成 ◇；鍵寫「目標比重」（畫面那一句說的是目標）。
            "placeholder": {"text": TEXT_NO_TARGET, "glyph": "⬜", "_empty_kind": "來源缺", "_tone": "灰",
                            page_health.MISSING_KEYS_KEY: (_KEY_TARGET,)},
        }
    rows = []
    for key in keys:
        value = values[key]
        updated = setting_updated_at(dataset, key)
        if value in (None, []):
            # ALO-GAP-ALO7兩句相撞：取值為空那一句。
            value_text, time_text = TEXT_UNSET, "⬜"
        else:
            value_text = _setting_text(key, value)
            time_text = TEXT_NEVER_SET if updated is None else format_time(updated)
        row = {"_key": key, "key_text": key, "value_text": value_text, "time_text": time_text}
        if time_text == TEXT_NEVER_SET:   # BL-0250 批次 3-B（總管第二輪裁定第 2 點；判讀第 7 點）：鍵寫這一個設定的中文名
            page_health.tag_missing(row, page_health.class_of(_ALO7_KEY_NAMES, key))
        rows.append(row)
    return {
        **base,
        "_tone": "灰" if missing else "中性",
        "summary_text": ("缺 " + "、".join(missing)) if missing else "兩鍵皆有值",
        "_rows": rows,
        "placeholder": None,
    }


# ───────────────────────── 整頁 ─────────────────────────


def build_page_model(dataset: dict) -> dict:
    """`dataset` 的形狀見 `fixtures._dataset`。本函式不改動 `dataset`（ALO-5 判準）。"""
    unknown = sorted(set(dataset.get("errors") or {}) - set(FETCHABLE_TABLES))
    if unknown:
        # ALO-GAP-取數失敗：本頁只處理三張表的取數失敗；其餘的不假裝成空資料，炸掉。
        raise ValueError(f"資料集帶本頁沒有畫法的取數失敗 {unknown}")
    alo2 = _build_alo2(dataset)
    alo3 = _build_alo3(dataset, alo2)
    blocks = [
        _build_alo0(alo2),
        _build_alo1(dataset),
        alo2,
        alo3,
        _build_alo4(dataset),
        _build_alo5(alo2, alo3),
        _build_alo6(dataset),
        _build_alo7(dataset),
    ]
    return {
        "title": PAGE_TITLE,
        "answers": PAGE_ANSWERS,
        "top_lines": top_lines(dataset),
        "hint_note": PAGE_HINT_NOTE,
        "blocks": blocks,
        "footer_lines": list(NOT_RESPONSIBLE),
        "footer_badges": [_redline_badge(m) for m in REDLINE_MARKS],
    }


def find_block(model: dict, code: str) -> dict:
    for block in model["blocks"]:
        if block["code"] == code:
            return block
    raise KeyError(code)


def codes_in_layer(model: dict, layer: int) -> list:
    return [b["code"] for b in model["blocks"] if b["_layer"] == layer]


def _walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, (list, tuple, set)):
        for value in node:
            yield from _walk(value)


def collect_badges(model) -> list:
    return [n for n in _walk(model) if "_kind" in n and "text" in n]


def collect_buttons(model) -> list:
    return [n for n in _walk(model) if "_action_kind" in n]


def collect_inputs(model) -> list:
    return [n for n in _walk(model) if n.get("_input") is True]


def collect_ui_strings(model) -> list:
    """把介面全頁文字抓成一份清單（`44` 1.2 節判準）。連機器用的鍵一起走 —— 寧可多抓。"""
    out = []

    def walk(node):
        if isinstance(node, str):
            out.append(node)
        elif isinstance(node, dict):
            for key, value in node.items():
                # BL-0250 批次 3-B：產生處的資料類標記（`page_health.MARK_KEYS`）是給各頁資料狀態總表讀的簿記，不會上畫面，不收。
                if key in page_health.MARK_KEYS:
                    continue
                walk(value)
        elif isinstance(node, (list, tuple, set)):
            for value in node:
                walk(value)

    walk(model)
    return out


def scan_forbidden(strings) -> dict:
    """現況守衛（2026-10-15 起）：方向詞、箭頭與語氣詞。回 `{命中的詞: [那幾句]}`。

    目前 B 線 v1 沒有授權任何方向性輸出，所以全清才對；這不是永久禁令（`44` 第七節第三小節之四）。
    """
    hits = {}
    for word in FORBIDDEN_DIRECTION_WORDS + FORBIDDEN_ARROWS + FORBIDDEN_ADVICE_WORDS:
        found = [s for s in strings if word in s]
        if found:
            hits[word] = found
    return hits

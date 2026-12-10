# -*- coding: utf-8 -*-
"""各頁資料狀態的原因項目、件數、主要原因與總表列（BL-0250 批次 3-B；`docs/v2/44_fund_ui_ssot.md` 第七節第三小節之十三其七；
線框第六版 `docs/v2/61_bl0250_batch3_wireframe.md` 1.1、1.2、6.3；總管 2026-10-19 裁定 (a)(b)(c)）。

純函式模組：**不 import streamlit、不 import 舊樹、不 import 任何同樹模組**（`tests/ui_v2/test_ui_v2_live_import_guard.py`），
只用標準庫。不取數、不寫入、不讀時鐘（記錄時間由呼叫端給）。

~~⚠️ **本批狀態：純函式已落地、尚未接線。** 四頁「在產生 ⛔／◇／◷／尚未設定的那個地方交出原因項目」那一步，有幾處 ◇ 不改資料
語意就寫不出資料類（逐處見本批回報與 44 之十三其五），依總管裁定 (a) 的停止條件停下；接線、設定與診斷頁的總表塊等那幾處裁定後一起做。~~
→ 2026-10-19 總管第二輪裁定後已接線（狀態更新，不是漏刪；44 之十三其五之四、其七）：四頁在產生處用本檔的 `tag_*` 記下資料類，
`ui_v2/health.py::collect_page_items` 收集、`ui_v2/health_view.py::record_page_health` 記錄，設定與診斷頁 ② 畫總表。

**一項＝一個原因**（線框 1.1）：
- 尚未設定：鍵＝哪一個設定；取數失敗、資料未備：鍵＝哪一類資料；不是最新：整頁只算一項。
- 同一個原因影響幾張卡，都只算一項（同種類同鍵的項目合併，受影響清單取聯集）。
- 尚未設定與取數失敗永遠分開數，即使兩者在卡上都是 ⛔。
- 頁首「另有」＝全部項數扣掉主要原因那一項；總表「狀態」欄＝全部項數（含主要原因）。

**主要原因**（線框 1.2 新設計 A；總管裁定 (c)：3-C 的頁首主要原因一行必須呼叫 `main_reason`，兩邊在建構上逐字相同）：
第一個成立的順位就是主要原因 —— 1 整頁載不出來；2 尚未設定而且因此有主值讀不到；3 取數失敗（含改用預存淨值）；4 資料未備；
5 不是最新；6 只有「只影響比較值的尚未設定」這一種問題；都沒有 → 沒有主要原因。同順位比：(a) 讓比較多張核心卡有值讀不到的；
(b) 影響結論燈的；(c) 該頁固定的順序 —— 本模組**不訂**那一份順序，由交出項目的那一頁在產生處寫進 `order`（數字小的在前）。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

# ───────────────────────── 種類與符號 ─────────────────────────

KIND_UNCONFIGURED = "尚未設定"
KIND_FETCH = "取數失敗"
KIND_MISSING = "資料未備"
KIND_STALE = "不是最新"
KINDS = (KIND_UNCONFIGURED, KIND_FETCH, KIND_MISSING, KIND_STALE)

SYMBOL_ERROR = "⛔"
SYMBOL_MISSING = "◇"
SYMBOL_STALE = "◷"
# 「另有」行與總表件數：尚未設定一律不加符號（線框 1.2 統一規則；客戶核准「另有 N 項」不加符號），其餘照各自符號。
COUNT_SYMBOLS = {KIND_UNCONFIGURED: "", KIND_FETCH: SYMBOL_ERROR, KIND_MISSING: SYMBOL_MISSING, KIND_STALE: SYMBOL_STALE}
STALE_KEY = "整頁"

PAGE_ORDER = ("mkt", "hld", "exp", "alo")
PAGE_NAMES = {"mkt": "🌍 市場與趨勢", "hld": "💼 我的持股", "exp": "🔍 找基金", "alo": "⚖️ 資產配置"}

TEXT_NOT_OPENED = "本次尚未開過這一頁"
AS_OF_LABEL = "資料截至"
AS_OF_UNKNOWN = "—"
NO_VALUE = "—"
TEXT_COUNT = "{kind} {n} 項"
TEXT_MAIN_PAGE_FAILED = "⛔ 本頁暫時無法判定：{cls}取數失敗"
TEXT_MAIN_UNCONFIGURED = "⛔ 主要原因：{key}尚未設定"
TEXT_MAIN_FETCH = "⛔ 主要原因：{key}取數失敗"
TEXT_MAIN_RETREAT = "⛔ 主要原因：{key}取數失敗，改用 {day} 的預存淨值（{codes}）"   # 單一日期時，下面三段拼出的就是這一句
TEXT_MAIN_RETREAT_HEAD = "⛔ 主要原因：{key}取數失敗，改用 {parts}"
TEXT_RETREAT_PART = "{day} 的預存淨值（{codes}）"
TEXT_NO_RETREAT = "；{codes} 沒有預存淨值"
TEXT_MAIN_MISSING = "◇ 主要原因：{key}資料未備"
TEXT_MAIN_STALE = "◷ 主要原因：部分只顯示最後有效資料"
TEXT_MAIN_COMPARE_ONLY = "尚未設定：{keys}（只影響比較值）"
TEXT_CARDS_UNREADABLE = "（{n} 張卡有值讀不到）"

DETAIL_LABELS = ("資料類", "項目", "狀態", "最近觀測日或資料日期", "最近取得時間（台北時間）", "延遲天數", "來源層級")
SUMMARY_LABELS = ("頁", "狀態", "主要原因", "記錄時間")

# 設定與診斷 ② 的那一塊（44 第七節第三小節之十三其七；線框 6.3）。字面照線框；塊代號 `SET-8` 只在 44 與本檔，不上一般畫面。
BLOCK_CODE = "SET-8"
BLOCK_TITLE = "各頁資料狀態總表"
TEXT_SCOPE = "只收本次瀏覽開過的頁；每次開頁更新。"
TEXT_RECORDED_AT = "記錄於 {at}"
UNDETERMINED_TEXT = "⬜ 無法判定"   # ui_v2 內唯一定義（exp/live 取用此枚）；與 shared/ui_semantics ENTRIES["undetermined"].wording 同值由測試鎖（ui_v2 不得 import shared）
TIME_UNDETERMINED_TEXT = UNDETERMINED_TEXT   # 時間格用的別名（同一枚；#1566）
TEXT_PICK_LABEL = "看哪一頁的明細"
TEXT_GOTO = "前往{page}"
TEXT_NO_NAV = "這個入口只有這一頁，沒有換頁連結。"
TEXT_WHOLE_PAGE = "整頁"
TEXT_DETAIL_EMPTY = "這一頁本次尚未開過，沒有明細。"
TEXT_DETAIL_NONE = "這一頁沒有可列的項目。"
# 可信度結論燈的說明補一句（線框 6.3「與結論燈的關係」）：總表不影響燈。
TEXT_LAMP_NOTE = "各頁資料狀態總表不計入本燈"
# 收集那一步本身出錯（3-B 稽核回修第 3 條；頁面照原樣畫完，只有這一頁的總表記錄改寫成這一句）。總表「狀態」欄與明細都寫這一句。
# 3-B 第二輪稽核回修 C：一般畫面不露出例外類別名（~~「⛔ 本頁狀態無法彙整（{cls}）」~~；有意識的更正，不是漏刪）。
# 例外類別只寫進 log；進階診斷沒有放收集錯誤的位置，不新增。記錄裡照舊留著類別（`collect_error`），畫面不讀。
TEXT_COLLECT_FAILED = "⛔ 本頁狀態無法彙整"

TAIPEI = timezone(timedelta(hours=8))
# 跨頁留著的記錄（每頁每次渲染整格覆寫）。⛔ 不得列入 `ui_v2/app_preview.py::_PAGE_STATE_TO_DROP`（同 `plain.RAW_STATE`）。
STATE_KEY = "_ui_v2_page_health"


# ───────────────────────── 產生處的標記（總管 2026-10-19 第二輪裁定第 1、2、3、4 點） ─────────────────────────
# 各頁 `logic`／`live` 在**產生** ⛔／◇ 的那個地方，把「這是哪一類資料」寫在同一個 dict 上（`_` 開頭的鍵，畫面不讀，
# 正式畫面與示範模式一個字都不變）。收集的那一步（`ui_v2/health.py::collect_page_items`）只讀這些標記，不從塊的來源推。

# 取數失敗：`((<交給 fetch_failed_text 的那一段訊息>, <中文資料類>), ...)`。⛔ 鍵名與 `ui_v2/plain.py::FETCH_CLASSES_KEY` 相同（測試比對）。
FETCH_CLASSES_KEY = "_fetch_classes"
# 不以「⛔ 取數失敗：<訊息>」字串呈現、而以結構標記呈現的那一種（例：`MKT-7` 那一列四格 ⛔＋「取數失敗」徽章）：
# 標記本身就是失敗，資料類直接寫在這個鍵（字串）。
FETCH_CLASS_KEY = "_fetch_class"
# 尚未設定的結構標記（既有鍵，`ui_v2/health.py::UNCONFIGURED_KEY`；值是尚未設定的對象）。
UNCONFIGURED_KEY = "_unconfigured"
# 資料未備：`(<鍵>, ...)` —— 一般是中文資料類；使用者設定留空時是那一個設定的中文名（裁定第 2 點，例「目標比重」）。
# ⚠️ 使用者設定留空的那幾個鍵（`SETTING_KEYS`）照舊在產生處記下，但自客戶 2026-10-20 裁示 Q1（`DEC-2026-10-20-01`）起
# 收集那一步不計數、不進主要原因、不列明細（`ui_v2/health.py::collect_page_items`）；頁上那一格照舊畫 ◇。
# 一格兩種成因（裁定第 3 點）在判定分支就地記兩個鍵，兩類各算一項。
MISSING_KEYS_KEY = "_missing_keys"
# 衍生的 ◇／⛔（裁定第 1 點）：由同頁別的塊或別的格推出來的狀態（例：結論燈、`HLD-7`「四塊沒有一塊出數」），不另算一項；
# 理由寫在 `DERIVED_REASON_KEY`。**只有**帶這個標記的節點（連同它底下）不計數 —— 找不到類別的 ◇ 照樣報錯，不靠略過。
DERIVED_KEY = "_derived"
DERIVED_REASON_KEY = "_derived_reason"

# 本批在產生處新增的標記鍵（全在 `_` 開頭，畫面不讀）。既有的整頁逐格摘要守衛釘的是判定與字面，這幾個鍵與
# `_missing_cells` 同一類（只是給下一步讀的標記），摘要時一併略過；標記本身的對錯由本批的測試驗。
# `_current_keys`（資產配置目標對照卡每一列：基準值缺那一邊的資料類）、`_missing_key`（資產配置各類別的缺值理由屬哪一類）、
# `_data_key`（標的探索接線結果的每一格：產生處寫的資料類）是同一批的同一種標記。
MARK_KEYS = ("_fetch_classes", "_fetch_class", "_missing_keys", "_derived", "_derived_reason",
             "_current_keys", "_missing_key", "_data_key", "_shadowed", "_missing_lines",
             # P3 頁級狀態（`DEC-2026-10-30-04`）：`HLD-0`／`ALO-0` 的分類標記與 `ALO-0` 的附行行數，只給 `ui_v2/asset/page_status.py` 讀，
             # 不是判定、不改任何字樣；摘要時略過（同上一類）。
             "_page_class", "_attached_n")

# BL-0250 批次 3-C（44 第七節第三小節之十三其八第 22 條「3-C 搬遷時改成產生處明確標記，不靠字首」；之十四）：
# 一串說明行（`tail_lines`、`detail_lines` 這類欄位）裡畫成 ◇ 的句子，由產生處在同一個節點上寫明是哪一個欄位
# （`(<欄位名>, ...)`）；收集那一步只在被寫明的欄位裡認 ◇ 起頭的句子。~~以 ◇ 起頭的字串一律當成畫成 ◇ 的地方~~
# （3-B 第二輪稽核回修可選 2 的做法；有意識的更正，不是漏刪）。含「◇ 資料未備」的字照舊認（那是狀態字，不是字首）。
MISSING_LINES_KEY = "_missing_lines"

# 同一塊被兩個成因擋住、畫面只寫得下其中一句時，另一個成因（3-B 稽核回修第 5 條：「成因只記到部分卡」的根因）：
# `((<失敗原文>, <中文資料類>), ...)`。只記、不上畫面；收集那一步依原文判斷它是「尚未設定」那一族還是取數失敗。
SHADOWED_KEY = "_shadowed"

# 衍生理由（寫在產生處；字面為本組擬定，不上畫面）。
DERIVED_LAMP = "結論燈不自己取數，狀態由同頁核心卡推出"
DERIVED_BLOCK_STATE = "塊的狀態取自本塊各值的狀態"


def copy_fetch_classes(target, source):
    """`target` 照抄 `source` 的失敗字串時，一併照抄產生處記的資料類（就地；回 `target`）。"""
    if isinstance(target, dict) and isinstance(source, dict):
        for message, data_class in source.get(FETCH_CLASSES_KEY) or ():
            tag_fetch_class(target, message, data_class)
    return target


# 表鍵 → 中文資料類（鏡像 `ui_v2/plain.py::TABLE_NAMES`；本模組不 import 它，由測試逐字比對）。
DATA_CLASSES = {
    "holding": "持倉", "nav": "淨值", "dividend": "配息", "policy": "保單",
    "market_indicator": "市場指標", "user_setting": "使用者設定", "fetch_log": "取數紀錄",
    "fund_profile": "基金基本資料",
}
# 選股池（標的探索的母體；鏡像 `ui_v2/plain.py::_KNOWN_MESSAGES` 選股池那兩列的資料類）。
DATA_CLASS_POOL = "選股池"
# 使用者設定留空時當鍵用的中文名（鏡像 `ui_v2/plain.py::SETTING_NAMES` 的值；測試比對是它的子集）。
SETTING_TARGET_WEIGHTS = "目標比重"
SETTING_SCENARIO_INPUT = "情境試算金額"
SETTING_TOLERANCE = "容許帶"
SETTING_FILTER_RULES = "篩選條件"
SETTING_KEYS = (SETTING_TARGET_WEIGHTS, SETTING_SCENARIO_INPUT, SETTING_TOLERANCE, SETTING_FILTER_RULES)


# 查表記資料類時遇到表裡沒有的鍵（3-B 稽核回修第 2 條）：不在產生處拋 `KeyError`（那會讓整頁崩潰），改記一個「未收錄」標記；
# 收集那一步（`ui_v2/health.py::collect_page_items`）見到它就報 `MissingClassError`，由各頁的錯誤邊界接住（第 3 條）——
# 頁面照原樣畫完，總表那一列寫「⛔ 本頁狀態無法彙整（‹例外類別›）」。不猜類別。
UNMAPPED_PREFIX = "\0未收錄："


def class_of(mapping, key) -> str:
    """查 `mapping[key]`（表鍵 → 中文資料類）；表裡沒有 → 「未收錄」標記（見 `UNMAPPED_PREFIX`），不拋例外、不猜。"""
    value = mapping.get(key) if isinstance(mapping, dict) else None
    if isinstance(value, str) and value:
        return value
    return f"{UNMAPPED_PREFIX}{key}"


def is_unmapped(value) -> bool:
    return isinstance(value, str) and value.startswith(UNMAPPED_PREFIX)


def tag_fetch_class(node, message, data_class: str):
    """在 `node` 上記「這一句取數失敗的訊息是 `message`，屬 `data_class`」（就地；回 `node`）。只記，不改任何畫面字。
    `message` 是交給 `fetch_failed_text` 的那一段（逐檔的那一種是「<代碼>：<訊息>」整段）。`message` 為空或 `node` 不是 dict → 不記。"""
    if message is None or message == "" or not isinstance(node, dict):
        return node
    if not isinstance(data_class, str) or not data_class:
        raise ValueError("取數失敗的資料類不得為空（不猜）")
    pairs = list(node.get(FETCH_CLASSES_KEY) or ())
    pair = (str(message), data_class)
    if pair not in pairs:
        pairs.append(pair)
    node[FETCH_CLASSES_KEY] = tuple(pairs)
    return node


def tag_missing(node, *keys):
    """在 `node` 上記「這一處的資料未備屬 `keys`」（就地；回 `node`；同鍵不重記）。`keys` 不得為空。"""
    keys = tuple(k for k in keys if k)
    if not keys:
        raise ValueError("資料未備的鍵不得為空（不猜）")
    if not isinstance(node, dict):
        return node
    have = list(node.get(MISSING_KEYS_KEY) or ())
    for key in keys:
        if key not in have:
            have.append(key)
    node[MISSING_KEYS_KEY] = tuple(have)
    return node


def tag_missing_lines(node, *fields):
    """在 `node` 上記「這幾個欄位的說明行裡，◇ 起頭的那幾句是畫成 ◇ 的資料未備」（就地；回 `node`；同欄位不重記）。
    資料類照舊用 `tag_missing` 另記。`fields` 不得為空。"""
    fields = tuple(f for f in fields if f)
    if not fields:
        raise ValueError("說明行的欄位不得為空（不猜）")
    if not isinstance(node, dict):
        return node
    have = list(node.get(MISSING_LINES_KEY) or ())
    for field in fields:
        if field not in have:
            have.append(field)
    node[MISSING_LINES_KEY] = tuple(have)
    return node


def tag_shadowed(node, message, data_class: str):
    """在 `node` 上記「這一塊另有一個沒畫出來的成因 `message`（屬 `data_class`）」（就地；回 `node`）。`message` 為空 → 不記。"""
    if not message or not isinstance(node, dict):
        return node
    if not isinstance(data_class, str) or not data_class:
        raise ValueError("被蓋住的成因要寫資料類（不猜）")
    pairs = list(node.get(SHADOWED_KEY) or ())
    if (str(message), data_class) not in pairs:
        pairs.append((str(message), data_class))
    node[SHADOWED_KEY] = tuple(pairs)
    return node


def tag_derived(node, reason: str):
    """在 `node` 上記「這一處的狀態是衍生的」與理由（就地；回 `node`）。理由不得為空。"""
    if not isinstance(reason, str) or not reason:
        raise ValueError("衍生狀態要寫理由")
    if isinstance(node, dict):
        node[DERIVED_KEY] = True
        node[DERIVED_REASON_KEY] = reason
    return node


# ───────────────────────── 持倉列未列入（BL-0411／F-18）─────────────────────────
# 客戶 2026-10-30 裁示（`docs/DECISIONS.md` `DEC-2026-10-30-04`，F-18）：「如果部分列目前被略過但 UI 沒揭露：頁燈、持有 N 檔、
# 配置／持股整體判定都不能假裝覆蓋完整集合。必須先讓 omitted rows／未納入集合的事實可被辨識。」
# 資料：L2 `services/v2_tables/alo_holdings.py::build_alo_tables` 的 `skipped_holdings`（保單分頁上沒寫進持倉的列與原因），
# 由兩頁的資料承載層原樣轉交（`ui_v2/hld/live.py::assemble_live_load`、`ui_v2/alo/source.py::load_live`；原因字已遮蔽），
# 放在 dataset 的 `skipped_holdings`：`[{"tab", "row", "fund_code", "reasons": [str, …]}]`。沒有略過的列時 dataset 不帶這個鍵
# （模型逐鍵與動手前相同）。原因字逐字沿用 L2 的字（例「缺持倉補充」），本檔不改寫、不歸納、不計數。
# ⚠️ 下面兩個句型是本批由既有字（`⬜ 資料未備`〔正式模式畫成 ◇〕、「未列入」、「第 N 列」）組成的最小字樣，**待客戶確認字樣**。
OMITTED_ROW_TEXT = "⬜ 資料未備：{where} 未列入：{reasons}"
OMITTED_ROW_WHERE = "{tab} 第 {row} 列"
OMITTED_DATASET_KEY = "skipped_holdings"


def omitted_rows(dataset) -> tuple:
    """dataset 帶的「沒寫進持倉的列」（`OMITTED_DATASET_KEY`）→ tuple（沒有 → 空 tuple）。形狀不對當場炸（不猜、不靜默略過）。"""
    rows = (dataset or {}).get(OMITTED_DATASET_KEY) or ()
    if isinstance(rows, (str, bytes, dict)) or not isinstance(rows, (list, tuple)):
        raise TypeError(f"{OMITTED_DATASET_KEY} 應為 list：{type(rows).__name__}")
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("reasons"), (list, tuple)):
            raise TypeError(f"{OMITTED_DATASET_KEY} 的每一項要是帶 reasons 的 dict：{row!r}")
    return tuple(rows)


def omitted_row_lines(rows) -> list:
    """每一列略過的持倉一行：「⬜ 資料未備：<分頁> 第 <列> 列（<基金代號>） 未列入：<L2 原因，以「；」相接>」。
    分頁或列號沒有 → 寫 `NO_VALUE`（不猜）；基金代號不是非空文字 → 不寫括號（不拿數字去猜原字串，同 L2 U11）。"""
    lines = []
    for row in rows:
        tab = row.get("tab")
        number = row.get("row")
        where = OMITTED_ROW_WHERE.format(tab=tab if isinstance(tab, str) and tab else NO_VALUE,
                                         row=number if number not in (None, "") else NO_VALUE)
        code = row.get("fund_code")
        if isinstance(code, str) and code.strip():
            where = f"{where}（{code.strip()}）"
        reasons = "；".join(str(r) for r in row["reasons"] if str(r)) or NO_VALUE
        lines.append(OMITTED_ROW_TEXT.format(where=where, reasons=reasons))
    return lines


# ───────────────────────── 原因項目 ─────────────────────────


def affected(card: str, item: str = "", *, core: bool = False, unreadable: bool = False, data_class=None,
             obs=None, fetched=None, delay=None, tier=None, status=None) -> dict:
    """受影響的一張卡或一個項目。`core`：是不是該頁的核心卡；`unreadable`：這一處的值讀不到（⛔ 或 ◇，不是只有比較值 ⬜）——
    不論是不是核心卡都照實記（3-B 稽核回修第 4 條：移到 ④ 的塊讀不到，仍是「有主值讀不到」；件數只數核心卡）。
    `data_class`：這一處資料的資料類（由產生處寫明；不知道就留 None，明細表寫「—」，不猜）。其餘四個是明細表的來源與延遲欄。
    `status`：只給「沒有異常的項目」用 —— 卡上畫出的「⬜ 不適用」那一句放狀態欄（3-B 稽核回修第 7 條），其餘留 None（寫「—」）。"""
    return {"card": card, "item": item, "core": bool(core), "unreadable": bool(unreadable), "data_class": data_class,
            "obs": obs, "fetched": fetched, "delay": delay, "tier": tier, "status": status}


def _retreat_groups(retreat) -> list:
    """改用預存淨值 → `[{"day": 日期, "codes": [代碼…]}, …]`。收單筆 `{"day", "codes"}` 或已分組的 `{"groups": [...]}`。"""
    if retreat is None:
        return []
    if "groups" in retreat:
        return [{"day": g["day"], "codes": list(g["codes"])} for g in retreat["groups"]]
    return [{"day": retreat["day"], "codes": list(retreat["codes"])}]


def _merge_groups(groups, more) -> list:
    """依日期分組合併（3-B 第二輪稽核回修 A：同一類各檔退回預存的日期不同時，不能只留第一個日期）。"""
    out = [{"day": g["day"], "codes": list(g["codes"])} for g in groups]
    for g in more:
        hit = next((x for x in out if x["day"] == g["day"]), None)
        if hit is None:
            out.append({"day": g["day"], "codes": list(g["codes"])})
        else:
            hit["codes"].extend(c for c in g["codes"] if c not in hit["codes"])
    return out


def make_item(kind: str, key: str, entries=(), *, lamp: bool = False, order: int = 0, retreat=None,
              no_retreat=()) -> dict:
    """一個原因項目。`kind` 四種之一；`key` 尚未設定寫哪一個設定、取數失敗與資料未備寫哪一類資料、不是最新一律 `STALE_KEY`。
    `lamp`：這個原因有沒有影響結論燈；`order`：該頁固定順序（產生處給）；`retreat`：改用預存淨值時 `{"day": 日期, "codes": [代碼…]}`
    （或已依日期分組的 `{"groups": [...]}`）；`no_retreat`：同一類裡沒有預存可退的那幾檔取數失敗的代碼。"""
    if kind not in KINDS:
        raise ValueError(f"不認得的種類：{kind!r}")
    if kind == KIND_STALE:
        key = STALE_KEY
    if not isinstance(key, str) or not key:
        raise ValueError(f"{kind} 的項目沒有鍵（不猜）")
    if (retreat is not None or no_retreat) and kind != KIND_FETCH:
        raise ValueError("改用預存淨值只屬取數失敗")
    groups = _retreat_groups(retreat)
    return {"kind": kind, "key": key, "affected": [dict(e) for e in entries], "lamp": bool(lamp), "order": int(order),
            "retreat": {"groups": groups} if groups else None, "no_retreat": list(dict.fromkeys(no_retreat))}


def main_unreadable_cards(item: dict) -> list:
    """這個原因讓哪幾張核心卡有值讀不到（依出現順序、不重複）。"""
    out = []
    for entry in item["affected"]:
        if entry["core"] and entry["unreadable"] and entry["card"] not in out:
            out.append(entry["card"])
    return out


def blocks_main(item: dict) -> bool:
    """有沒有讓值讀不到（不限核心卡；3-B 稽核回修第 4 條）。~~`bool(main_unreadable_cards(item))`~~（只看核心卡）——
    標的探索的結果清單、資產配置的目標輸入移到 ④ 之後不算卡，只看核心卡會把「讓結果清單讀不到的尚未設定」誤歸成
    「只影響比較值」（有意識的更正，不是漏刪）。「（N 張卡有值讀不到）」的 N 照舊只數核心卡（`main_unreadable_cards`）。"""
    return any(entry["unreadable"] for entry in item["affected"])


def merge_items(items) -> list:
    """同種類、同鍵的項目合併成一項（同一個原因影響幾張卡都只算一項）：受影響清單取聯集（同卡同項目只留一筆）、
    `lamp` 取或、`order` 取小、改用預存淨值的代碼取聯集。依第一次出現的順序回傳。"""
    merged: dict = {}
    for item in items:
        key = (item["kind"], item["key"])
        if key not in merged:
            merged[key] = make_item(item["kind"], item["key"], (), lamp=item["lamp"], order=item["order"],
                                    retreat=item["retreat"], no_retreat=item.get("no_retreat") or ())
            item = dict(item, retreat=None, no_retreat=())   # 第一筆的預存與沒有預存已放進去，下面不再合併一次
        target = merged[key]
        seen = {(e["card"], e["item"]) for e in target["affected"]}
        for entry in item["affected"]:
            if (entry["card"], entry["item"]) not in seen:
                target["affected"].append(dict(entry))
                seen.add((entry["card"], entry["item"]))
        target["lamp"] = target["lamp"] or item["lamp"]
        target["order"] = min(target["order"], item["order"])
        if item["retreat"]:
            groups = _merge_groups(_retreat_groups(target["retreat"]), _retreat_groups(item["retreat"]))
            target["retreat"] = {"groups": groups}
        for code in item.get("no_retreat") or ():
            if code not in target["no_retreat"]:
                target["no_retreat"].append(code)
    return list(merged.values())


def counts(items) -> dict:
    """依線框 1.1 的件數：種類 → 項數（合併後；不是最新整頁最多 1 項）。只回項數大於零的種類，依 `KINDS` 的順序。"""
    out = {}
    for item in merge_items(items):
        out[item["kind"]] = out.get(item["kind"], 0) + 1
    return {kind: out[kind] for kind in KINDS if out.get(kind)}


def count_parts(by_kind: dict) -> list:
    """件數那一串的每一段：`[(種類, 「⛔ 取數失敗 1 項」), ...]`，依 `KINDS` 的順序；尚未設定不加符號（線框 1.2 統一規則）。
    總表「狀態」欄（`count_text`）與頁首「另有」行（`header_view`）都由這一支組字，兩邊逐字相同（BL-0250 批次 3-C）。"""
    parts = []
    for kind in KINDS:
        n = by_kind.get(kind)
        if n:
            symbol = COUNT_SYMBOLS[kind]
            parts.append((kind, ((symbol + " ") if symbol else "") + TEXT_COUNT.format(kind=kind, n=n)))
    return parts


def count_text(by_kind: dict):
    """件數那一串（總表「狀態」欄、頁首「另有」行共用）：「尚未設定 2 項　⛔ 取數失敗 1 項　◇ 資料未備 1 項」。
    尚未設定不加符號。一項都沒有 → None（呼叫端改寫資料截至日，不寫「正常」）。"""
    return "　".join(text for _kind, text in count_parts(by_kind)) or None


# ───────────────────────── 主要原因（新設計 A） ─────────────────────────


def _rank(item: dict, only_compare_unconfigured: bool):
    if item["kind"] == KIND_UNCONFIGURED:
        if blocks_main(item):
            return 2
        return 6 if only_compare_unconfigured else None
    return {KIND_FETCH: 3, KIND_MISSING: 4, KIND_STALE: 5}[item["kind"]]


def only_compare_unconfigured(items) -> bool:
    """順位 6：整頁只有「只影響比較值的尚未設定」這一種問題（`main_reason`、`other_counts`、`header_view` 共用這一個判斷）。"""
    merged = merge_items(items)
    return bool(merged) and all(i["kind"] == KIND_UNCONFIGURED and not blocks_main(i) for i in merged)


def pick_main(items):
    """依新設計 A 的順位與同順位比法挑出唯一一項；沒有主要原因 → None。順位 6 那一種另由 `main_reason` 處理（它可能不只一項）。"""
    merged = merge_items(items)
    only_compare = only_compare_unconfigured(merged)
    ranked = [(r, i) for i in merged if (r := _rank(i, only_compare)) is not None and r != 6]
    if not ranked:
        return None
    return min(ranked, key=lambda pair: (pair[0], -len(main_unreadable_cards(pair[1])), not pair[1]["lamp"],
                                         pair[1]["order"]))[1]


def main_reason(items, *, page_failure=None):
    """主要原因那一句（總表「主要原因」欄；3-C 頁首主要原因一行呼叫同一個函式）。沒有主要原因 → None。

    `page_failure`：整頁載不出來時那一類資料（例「淨值」；不知道是哪一類就寫「資料」，同 `plain.DATA_CLASS_DEFAULT`）——
    順位 1，其他項目一律不看。"""
    if page_failure is not None:
        return TEXT_MAIN_PAGE_FAILED.format(cls=page_failure)
    merged = merge_items(items)
    if only_compare_unconfigured(merged):
        keys = sorted(merged, key=lambda i: i["order"])
        return TEXT_MAIN_COMPARE_ONLY.format(keys="、".join(i["key"] for i in keys))
    item = pick_main(merged)
    if item is None:
        return None
    n = len(main_unreadable_cards(item))
    tail = TEXT_CARDS_UNREADABLE.format(n=n) if n else ""
    if item["kind"] == KIND_UNCONFIGURED:
        return TEXT_MAIN_UNCONFIGURED.format(key=item["key"]) + tail
    if item["kind"] == KIND_FETCH:
        if item["retreat"]:
            return retreat_text(item)
        return TEXT_MAIN_FETCH.format(key=item["key"]) + tail
    if item["kind"] == KIND_MISSING:
        return TEXT_MAIN_MISSING.format(key=item["key"]) + tail
    return TEXT_MAIN_STALE


def retreat_text(item) -> str:
    """改用預存淨值那一句（3-B 第二輪稽核回修 A）。只有一個日期 → 線框 3.2 原句型；多個日期 → 每一組「‹日期› 的預存淨值（‹代碼›）」
    以「、」接，日期新的在前、同日期的代碼依代碼排序；同一類裡另有沒預存可退的取數失敗 → 句尾「；‹代碼› 沒有預存淨值」（依代碼排序）。"""
    groups = sorted(_retreat_groups(item["retreat"]), key=lambda g: g["day"], reverse=True)
    parts = "、".join(TEXT_RETREAT_PART.format(day=g["day"], codes="、".join(sorted(g["codes"]))) for g in groups)
    text = TEXT_MAIN_RETREAT_HEAD.format(key=item["key"], parts=parts)
    retreated = {c for g in groups for c in g["codes"]}
    without = sorted(c for c in item.get("no_retreat") or () if c not in retreated)
    return text + (TEXT_NO_RETREAT.format(codes="、".join(without)) if without else "")


def other_counts(items, *, page_failure=None) -> dict:
    """頁首「另有」行的件數：全部項數扣掉主要原因那一項（線框 1.1）。順位 6（只影響比較值）時主要原因那一句已點名全部，回空。"""
    merged = merge_items(items)
    if page_failure is not None:
        return counts(merged)
    if only_compare_unconfigured(merged):
        return {}
    main = pick_main(merged)
    skip = None if main is None else (main["kind"], main["key"])
    return counts([i for i in merged if (i["kind"], i["key"]) != skip])


# ───────────────────────── 四頁頁首（U9；BL-0250 批次 3-C） ─────────────────────────
# 線框第六版 1.2（客戶核准新設計 A、F）；44 第七節第三小節之十四。頁首的主要原因一行與總表「主要原因」欄是**同一支**
# `main_reason`、讀**同一份**記錄（`record` 寫進跨頁記錄的那一格）；「另有」行與總表「狀態」欄是同一支 `count_parts`。
# 本段不重新判一次符號、不另排順位（總管 2026-10-19 裁定 (c) 的約束：不另寫一份）。

TEXT_OTHERS = "另有：{parts}"
HEADER_SEP = "　"


def header_view(entry, *, as_of) -> dict:
    """四頁頁首的內容（給 `ui_v2/health_view.py::render_page_header` 畫）：`entry` 是本頁剛記下的那一格（`recorded(...)`）。

    回 `{"main": 主要原因那一句或 None, "main_kind": 種類或 None, "others": [(種類, 件數字), ...], "as_of": "資料截至 ‹日期›",
    "inline": 是否一行寫完, "lines": 純文字各行}`：
    - 有主要原因（順位 1～5）→ 主要原因一行；「另有」（扣掉主要原因那一項）有東西才一行；最後一行資料截至日。
    - 順位 6（只影響比較值的尚未設定）→ 一行「尚未設定：‹哪一項›（只影響比較值）　資料截至 ‹日期›」，不加符號。
    - 都沒有 → 只寫「資料截至 ‹日期›」（不寫「正常」）。
    - 收集那一步出錯（`collect_error`）→ 主要原因那一行寫總表同一句「⛔ 本頁狀態無法彙整」（總表的主要原因欄此時寫「—」，
      頁首不寫「—」；實作組判讀，可推翻）。"""
    if entry is None:
        raise ValueError("頁首要讀本頁剛記下的那一格；沒有記錄（不猜）")
    tail = f"{AS_OF_LABEL} {as_of or AS_OF_UNKNOWN}"
    if entry.get("collect_error"):
        main, kind, others, inline = TEXT_COLLECT_FAILED, KIND_FETCH, [], False
    else:
        items, failure = entry["items"], entry.get("page_failure")
        main = main_reason(items, page_failure=failure)
        others = count_parts(other_counts(items, page_failure=failure))
        inline = main is None or (failure is None and only_compare_unconfigured(items))
        if main is None or inline:
            kind = None
        elif failure is not None:
            kind = KIND_FETCH
        else:
            kind = pick_main(items)["kind"]
    if inline:
        lines = [HEADER_SEP.join(part for part in (main, tail) if part)]
    else:
        lines = [main] + ([TEXT_OTHERS.format(parts=HEADER_SEP.join(t for _k, t in others))] if others else []) + [tail]
    return {"main": main, "main_kind": kind, "others": others, "as_of": tail, "inline": inline, "lines": lines}


# ───────────────────────── 跨頁記錄與總表 ─────────────────────────


def _stamp(now) -> str:
    if isinstance(now, datetime):
        if now.tzinfo is None:
            raise ValueError("記錄時間要帶時區（不猜）")
        return now.astimezone(timezone.utc).isoformat(timespec="seconds")
    return str(now)


def record_collect_failure(session_state, slug: str, error_class: str, *, now) -> None:
    """收集那一步出錯時記這一頁（**整格覆寫**，不留上一次的記錄）：總表那一列寫 `TEXT_COLLECT_FAILED`，記錄時間照寫。"""
    if slug not in PAGE_NAMES:
        raise ValueError(f"不認得的頁：{slug}")
    store = dict(session_state.get(STATE_KEY) or {})
    store[slug] = {"at": _stamp(now), "items": [], "as_of": None, "page_failure": None, "normal": [],
                   "collect_error": str(error_class)}
    session_state[STATE_KEY] = store


def collect_failure_text(entry):
    """那一格是收集失敗 → 那一句（總表「狀態」欄、明細都寫它）；不是 → None。"""
    if entry and entry.get("collect_error"):
        return TEXT_COLLECT_FAILED
    return None


def record(session_state, slug: str, items, *, as_of, now, page_failure=None, normal=()) -> None:
    """記下這一頁這一次渲染的資料狀態（**整格覆寫**）。`now`：記錄時間（帶時區的 `datetime` 或 ISO 字串），由呼叫端給。
    `normal`：明細表裡沒有異常的那幾項（`affected()` 的清單；總管裁定 (b)）。"""
    if slug not in PAGE_NAMES:
        raise ValueError(f"不認得的頁：{slug}")
    store = dict(session_state.get(STATE_KEY) or {})
    store[slug] = {"at": _stamp(now), "items": merge_items(items), "as_of": as_of, "page_failure": page_failure,
                   "normal": [dict(e) for e in normal or ()]}
    session_state[STATE_KEY] = store


def recorded(session_state, slug: str):
    """這一頁記下的那一格；沒開過 → None。"""
    return (session_state.get(STATE_KEY) or {}).get(slug)


def recorded_time_text(stamp) -> str:
    """記錄時間 →「時:分」台北時間（線框 6.3「記錄於 ‹時:分›」）。讀不懂、或沒有時區 → 「⬜ 無法判定」（不猜；
    2026-12-10 標示更正：舊式原樣放回＝把時區不明的字串標成台北時間）。可解析（含時區）的輸出逐字不變。"""
    try:
        when = datetime.fromisoformat(str(stamp))
    except ValueError:
        return TIME_UNDETERMINED_TEXT
    if when.tzinfo is None:
        return TIME_UNDETERMINED_TEXT
    return when.astimezone(TAIPEI).strftime("%H:%M")


def _band(entry) -> int:
    """總表排序（線框 6.3）：有尚未設定或 ⛔ → 只有 ◇ → 只有 ◷ → 沒有異常 → 本次尚未開過。"""
    # 收集失敗那一格在 `summary_rows` 先處理掉、不會走到這裡（3-B 複驗可選 3：拿掉那一支死碼）。
    if entry.get("page_failure") is not None:
        return 0
    by_kind = counts(entry["items"])
    if by_kind.get(KIND_UNCONFIGURED) or by_kind.get(KIND_FETCH):
        return 0
    if by_kind.get(KIND_MISSING):
        return 1
    if by_kind.get(KIND_STALE):
        return 2
    return 3


def summary_rows(store) -> list:
    """總表第一層：一頁一列，依線框 6.3 排序（同級依固定頁序）。每列 `{"slug", "page", "status", "main", "at"}`；
    沒開過的頁「狀態」「主要原因」寫「—」與「本次尚未開過這一頁」，不給符號（沒評估不等於正常）。"""
    store = store or {}
    rows = []
    for index, slug in enumerate(PAGE_ORDER):
        entry = store.get(slug)
        if entry is None:
            rows.append(((4, index), {"slug": slug, "page": PAGE_NAMES[slug], "status": NO_VALUE,
                                      "main": TEXT_NOT_OPENED, "at": NO_VALUE}))
            continue
        failed = collect_failure_text(entry)
        if failed:
            rows.append(((0, index), {"slug": slug, "page": PAGE_NAMES[slug], "status": failed, "main": NO_VALUE,
                                      "at": recorded_time_text(entry["at"])}))
            continue
        by_kind = counts(entry["items"])
        if entry.get("page_failure") is not None:
            by_kind = dict(by_kind)
            by_kind[KIND_FETCH] = by_kind.get(KIND_FETCH, 0) + (0 if any(
                i["kind"] == KIND_FETCH and i["key"] == entry["page_failure"] for i in entry["items"]) else 1)
        status = count_text(by_kind) or f"{AS_OF_LABEL} {entry.get('as_of') or AS_OF_UNKNOWN}"
        main = main_reason(entry["items"], page_failure=entry.get("page_failure")) or NO_VALUE
        rows.append(((_band(entry), index), {"slug": slug, "page": PAGE_NAMES[slug], "status": status, "main": main,
                                             "at": recorded_time_text(entry["at"])}))
    return [row for _key, row in sorted(rows, key=lambda pair: pair[0])]


def _status_cell(item: dict) -> str:
    if item["kind"] == KIND_UNCONFIGURED:
        return f"{SYMBOL_ERROR} {KIND_UNCONFIGURED}：{item['key']}"
    if item["kind"] == KIND_FETCH:
        return f"{SYMBOL_ERROR} {KIND_FETCH}"
    if item["kind"] == KIND_MISSING:
        return f"{SYMBOL_MISSING} {KIND_MISSING}"
    return f"{SYMBOL_STALE} {KIND_STALE}"


def _cell(value) -> str:
    return NO_VALUE if value is None or value == "" else str(value)


def detail_rows(entry, normal=None) -> list:
    """「看哪一頁的明細」那一張表（總管裁定 (b)）：一列＝「一項 × 受影響的卡或項目」；沒有異常的項目（`normal`，`affected()` 的清單）
    也列，狀態欄寫「—」（不寫「正常」；卡上畫出「⬜ 不適用」那一句的，狀態欄照抄那一句）。欄序 `DETAIL_LABELS`。
    沒開過的頁、收集失敗的頁 → 空清單（收集失敗那一句由呼叫端照 `collect_failure_text` 寫）。

    3-B 稽核回修第 6、7 條：
    - 塊層的成因（項目欄為空的那一筆）涵蓋該卡底下**畫成 ⛔／◇、又沒有被別的項目點名**的各值：每一個值各列一列、狀態寫這個成因，
      不另列一列空項目名；該卡底下一個這樣的值都沒有時，才照舊列空項目名那一列。
    - 有異常的項目與「沒有異常」那幾列講的是同一個值（項目欄相同，或是那一檔底下的某一格）→ 不另列「沒有異常」那一列，
      它的觀測日、取得時間、延遲、來源層級補進有異常的那幾列（只補空格），狀態欄與延遲欄不會一列寫「—」一列寫 ◇。"""
    if entry is None or entry.get("collect_error"):
        return []
    if normal is None:
        normal = entry.get("normal") or ()
    normal = [dict(e) for e in normal or ()]
    out = []
    if entry.get("page_failure") is not None:   # 整頁載不出來：只有這一列（頁首也只寫這一句）
        out.append((_cell(entry["page_failure"]), TEXT_WHOLE_PAGE, f"{SYMBOL_ERROR} {KIND_FETCH}", NO_VALUE, NO_VALUE,
                    NO_VALUE, NO_VALUE))
    named = [(e["card"], e["item"]) for item in entry["items"] for e in item["affected"] if e["item"]]

    def same_value(card, label, other_card, other_label):
        return card == other_card and (other_label == label or other_label.startswith(label + " "))

    def owner(e):
        """這一筆有異常的項目講的是哪一列「沒有異常」的值（同卡、項目相同或屬那一檔）；沒有 → None。"""
        return next((n for n in normal if n["item"] and same_value(n["card"], n["item"], e["card"], e["item"])), None)

    def named_elsewhere(n):
        return any(same_value(n["card"], n["item"], card, label) for card, label in named)

    covered = set()

    def row(e, status, base=None):
        def pick(key):
            # 3-B 第二輪稽核回修可選 1：日期、時間、延遲、來源層級四欄只放值；畫面上那一格是狀態字（⛔／◇／⬜／◷ 起頭）時寫「—」，
            # 狀態只在狀態欄。
            for value in (e.get(key), (base or {}).get(key)):
                if value not in (None, "") and not _is_status_text(value):
                    return value
            return None
        return (_cell(e["data_class"]), _join(e), status, _cell(pick("obs")), _cell(pick("fetched")),
                _cell(pick("delay")), _cell(pick("tier")))

    for item in entry["items"]:
        status = _status_cell(item)
        for e in item["affected"]:
            if not e["item"]:
                targets = [n for n in normal if n["card"] == e["card"] and n["item"] and n.get("unreadable")
                           and not named_elsewhere(n)]
                if targets:
                    for n in targets:
                        covered.add((n["card"], n["item"]))
                        out.append(row(dict(n, data_class=e["data_class"]), status))
                    continue
            base = owner(e)
            if base is not None:
                covered.add((base["card"], base["item"]))
            out.append(row(e, status, base))
    flagged = {(e["card"], e["item"]) for item in entry["items"] for e in item["affected"]}
    for e in normal:
        if (e["card"], e["item"]) in flagged or (e["card"], e["item"]) in covered:
            continue
        out.append(row(e, _cell(e.get("status"))))
    return out


_STATUS_SYMBOLS = (SYMBOL_ERROR, SYMBOL_MISSING, SYMBOL_STALE, "⬜")


def _is_status_text(value) -> bool:
    text = str(value)
    return any(text == s or text.startswith(s + " ") for s in _STATUS_SYMBOLS)


def _join(entry) -> str:
    return "　".join(part for part in (entry["card"], entry["item"]) if part) or NO_VALUE

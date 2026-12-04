# -*- coding: utf-8 -*-
"""畫面層內部備註外露守衛的**單一常數檔**（禁詞表＋整句白名單）。#1296 `NOTE-LEAK-1364`／`NOTE-LEAK-GUARD`。

只放常數與資料，不放檢查邏輯（邏輯在 `screen_text_checks.py`）。**禁詞表只准在這裡改**；其他檔不得另存一份。
放 `tests/` 內、不動 `shared/`（總管2 派工限制）。

三個類別（白名單一律「整句逐字」，不做詞級放行，否則一個詞級白名單會放過所有新備註）：

1. `FORBIDDEN`：任何畫面文字都不得命中（除非該句整句在 `MAINTAINED` 或 `PENDING_RULING`）。
2. `MAINTAINED`（維持類）：GPT／客戶已核定或已核准規則表字樣，維持現狀、僅登記。要動須走客戶。
3. `PENDING_RULING`（待 GPT 裁決，**暫列類**）：出處 #1296 comment 7426933290（NOTE-LEAK-1364）N1–N6、N11、N12。
   ⚠️ **裁決並改字後，必須把對應列從這裡刪掉**——有 `render_required=True` 的列，字樣一消失本守衛就會紅（「過期白名單」檢查），
   這是刻意的：逼著裁決後清單同步，不讓暫列類變成永久豁免。
   **靜態放行綁「位置＋整句」（`Entry.locs`，見 `LOCS`）**：同一句出現在未登記的字樣表／鍵＝仍然判外露；過期檢查逐一檢查已登記位置
   （#1296 NOTE-LEAK-GUARD-SF2）。
4. `PENDING_RULING_TERMS`：不在 `FORBIDDEN` 內、但屬待裁決用語的詞（「尚未接線」「PREVIEW」「已核准的」）。只准出現在 `PENDING_RULING`
   的整句裡——**凍結現狀、不讓這些用語擴散到新句子**。
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional, Tuple

#: (名稱, regex, 正控樣本, 負控樣本)。正控＝必須命中；負控＝必須不命中（防詞表寬到誤傷正常字樣）。
FORBIDDEN: Tuple[Tuple[str, str, str, str], ...] = (
    ("issue_ref", r"#\d{3,}", "見 #1296", "第 3 名"),
    ("dec_code", r"DEC-\d", "依 DEC-1", "決策"),
    ("bl_code", r"BL-\d", "BL-0345", "BL"),
    ("pr_word", r"\bPR\b", "PR 已合併", "PROJECT"),
    ("poc_word", r"\bPOC\b", "POC 頁", "POCKET"),
    ("hold_word", r"\bHOLD\b", "建議 HOLD", "HOLDINGS"),
    ("nv_word", r"\bNV\b", "NV 狀態", "NVDA"),
    ("phase_word", r"Phase\s*\d", "Phase 7 前", "Phases"),
    ("gate_word", r"\bGate\b", "Decision Gate", "Gateway"),
    ("section_sign", r"§", "§11.9", "段落"),
    ("docs_path", r"docs/v2", "docs/v2/82", "docs/"),
    ("ssot_word", r"SSOT", "44 是 SSOT", "SST"),
    ("fixture_word", r"fixture", "fixture 資料", "夾具資料"),
    ("no_fake_word", r"No-Fake", "No-Fake 規則", "No Fake"),
    ("not_wired_code", r"not_wired", "not_wired 狀態", "not wired"),
    ("provisional_wording", r"暫行字樣", "暫行字樣，尚未核准", "暫時"),
    ("pending_customer", r"待客戶", "待客戶定字", "客戶"),
    ("provider_runtime", r"Provider／Runtime", "不呼叫 Provider／Runtime", "Provider"),
)
#: 守衛必須涵蓋的名稱（刪掉任何一個詞，`check_controls` 就紅——對應「刪一個禁詞 → 負控紅」）。
REQUIRED_FORBIDDEN_NAMES = frozenset({
    "issue_ref", "dec_code", "bl_code", "pr_word", "poc_word", "hold_word", "nv_word", "phase_word", "gate_word", "section_sign",
    "docs_path", "ssot_word", "fixture_word", "no_fake_word", "not_wired_code", "provisional_wording", "pending_customer", "provider_runtime",
})   # 刻意寫死成字面集合（不從 FORBIDDEN 推導）：否則刪一個詞時這份必備清單會跟著縮、刪除就偵測不到

#: (名稱, regex)：待裁決用語，只准出現在 `PENDING_RULING` 整句內。
PENDING_RULING_TERMS: Tuple[Tuple[str, str, str], ...] = (
    ("not_wired_phrase", r"尚未接線", "資料來源尚未接線"),
    ("preview_caps", r"PREVIEW", "PREVIEW · AI 未啟用"),
    ("approved_status", r"已核准的", "沒有已核准的來源"),
)

REF = "#1296 comment 7426933290（NOTE-LEAK-1364）"


@dataclass(frozen=True)
class Entry:
    id: str
    sentence: str                      # 畫面上整句逐字（子字串比對）
    note: str
    render_required: bool = True       # True＝掃描到的畫面文字裡必須找得到（找不到＝過期白名單，須刪列）
    table_text: Optional[str] = None   # 靜態（字樣表）整句比對用；None 時等於 sentence
    where: str = "ui_v3"               # "ui_v3"（字樣表／規則表）或 "ui_v2"（原始碼字串常數）
    source_text: Optional[str] = None  # where="ui_v2" 時：原始碼字串常數裡的寫法（畫面經 `ui_v2/plain.py` 換字後與原始碼不同）
    rendered_regex: Optional[str] = None  # 畫面上句子夾著動態內容時用（優先於 sentence 做移除與「畫面上找得到」的比對）
    locs: Tuple[Tuple[str, str], ...] = ()  # 靜態放行**綁位置**（由下方 `LOCS` 填入）：where="ui_v3"＝(表名 `模組.表`, 鍵)；where="ui_v2"＝(檔案路徑, 函式名)

    @property
    def static_text(self) -> str:
        return self.table_text if self.table_text is not None else self.sentence


#: U1：ui_v2 EXP-4 揭露句。**原始碼寫法**（`ui_v2/exp/logic.py::_build_exp4`，相鄰字串常數串接）與**畫面寫法**不同：
#: 正式模式經 `ui_v2/plain.py` 把塊代號換成塊名（`EXP-2`→`候選清單卡`、`44 EXP-4`→`44 欄位與排序設定`），白名單必須用畫面寫法。
U1_SOURCE = (
    "⚠ 這份可選欄位是五項，而客戶已拍板的線框草稿畫的是四項（草稿原字樣為 可選欄位四項，"
    "是 EXP-2 那五欄扣掉「基金名」）。多出來的「基金名」進入勾選集，"
    "相對於客戶拍板的那張圖是一次視覺元件增加；它的依據是 44 EXP-4 規則欄 2026-09-23 那一句，"
    "而那一句 44 自己標的決策者是「AI 總管，本輪派工指定」，不是客戶裁示。"
    "本頁照 44 做（44 是 SSOT），但這個差異讓客戶看得到，不寫成「草稿沒跟上」。"
)
U1_RENDERED = (
    "⚠ 這份可選欄位是五項，而客戶已拍板的線框草稿畫的是四項（草稿原字樣為 可選欄位四項，"
    "是 候選清單卡 那五欄扣掉「基金名」）。多出來的「基金名」進入勾選集，"
    "相對於客戶拍板的那張圖是一次視覺元件增加；它的依據是 44 欄位與排序設定 規則欄 2026-09-23 那一句，"
    "而那一句 44 自己標的決策者是「AI 總管，本輪派工指定」，不是客戶裁示。"
    "本頁照 44 做（44 是 SSOT），但這個差異讓客戶看得到，不寫成「草稿沒跟上」。"
)

MAINTAINED: Tuple[Entry, ...] = (
    Entry("N7", "尚未載入真資料（missing ≠ 0）", "exp_lookup_wording.browse_not_loaded；客戶核定原文（逐字）"),
    Entry("N8", "此預覽不提供匯率換算或跨幣別合計", "assets_page.limit_no_fx_conversion；客戶 DEC 指定字樣"),
    Entry("N9a", "⬜ 門檻待裁示", "rules.threshold_pending；已核准規則表"),
    Entry("N9b", "Preview｜非正式頁面", "rules.shell_preview_tip；已核准規則表"),
    Entry("N9c", "預覽版尚未開放更新資料", "rules.shell_refresh_unavailable；已核准規則表"),
    Entry("N9d", "PREVIEW 更新：", "rules.shell_preview_tag（表內全文 `PREVIEW`）；已核准規則表；畫面是 `PREVIEW <狀態> 更新：<時間>`，狀態文字動態",
          table_text="PREVIEW", rendered_regex=r"\APREVIEW (?=.*更新：\d\d-\d\d \d\d:\d\d)"),
    Entry("U1", U1_RENDERED, "ui_v2/exp/logic.py::_build_exp4；BL-0345 白名單保留的對客戶揭露句（內容含內部詞，見 #1296 更正註）",
          where="ui_v2", source_text=U1_SOURCE),
)

PENDING_RULING: Tuple[Entry, ...] = (
    Entry("N1-a20", "四格標籤為暫行字樣，尚未核准", "assets_preview_wording.a20_labels_note；" + REF),
    Entry("N1-a50", "欄名與單位數顯示為暫行字樣，尚未核准", "assets_preview_wording.a50_labels_note；有資料路徑才渲染；" + REF, render_required=False),
    Entry("N1-a60", "標題、欄名與說明句為暫行字樣，尚未核准", "assets_preview_wording.a60_labels_note；" + REF),
    Entry("N2", "Preview 預覽（非正式頁面）：字樣標有虛線底線者為暫時字樣，待客戶定字", "preview_wording.preview_banner；" + REF),
    Entry("N3", "設定頁無 AI。不呼叫 Provider／Runtime，不產生任何 AI 文字。", "preview_wording.ai_no_ai_note；" + REF),
    Entry("N4", "PREVIEW · AI 未啟用 · 資料來源尚未接線", "ai_demo.UNWIRED_WORDING.unwired_footer；" + REF),
    Entry("N5-a00", "資料來源尚未接線：這裡沒有讀取任何持倉或設定，也不是未登入或讀取失敗", "assets_page.a00_not_wired；" + REF),
    Entry("N5-ai-note", "資料來源尚未接線：目前沒有任何已核證的證據輸入，三個主題都尚未評估。這不代表沒有風險，只是沒有可供評估的證據；AI 未啟用，也不呼叫任何 AI。",
          "ai_demo.UNWIRED_WORDING.unwired_note；" + REF),
    Entry("N5-ai-summary", "總結｜資料來源尚未接線｜三個主題尚未評估", "ai_demo.UNWIRED_WORDING.unwired_summary；" + REF),
    Entry("N5-ai-gap", "資料來源尚未接線：沒有任何可評估的證據。這是缺口，不是「沒有缺口」。", "ai_demo.UNWIRED_WORDING.unwired_gap；" + REF),
    Entry("N5-exp-banner", "資料來源尚未接線：目前只檢查輸入格式，不查詢任何來源、不顯示任何基金資料", "exp_lookup_wording.page_unwired_banner；" + REF),
    Entry("N5-exp-impact", "資料來源尚未接線：這次沒有查詢任何來源，不顯示任何基金欄位", "exp_lookup_wording.not_wired_impact；查詢送出後才渲染；" + REF, render_required=False),
    Entry("N6", "ISIN：尚未啟用（目前沒有已核准的 ISIN 對照來源）", "exp_lookup_wording.isin_note；" + REF),
    Entry("N11", "暫行字樣，尚未核准", "nas_diag_wording.pending_notice；NAS 診斷頁未掛主導覽，本次未渲染；本守衛靜態掃描新增發現；" + REF, render_required=False),
    Entry("N12", "判定規則待客戶裁示", "preview_wording.health_cov_pending_ruling；⚙️ 有快照路徑才渲染；本守衛靜態掃描新增發現；" + REF, render_required=False),
)

#: 字樣太短、做子字串移除會誤傷的白名單句（只允許整句等於表內文字時放行，不做畫面子字串移除）。
SHORT_EXACT_ONLY = frozenset({"N11"})


#: 每一列白名單登記的**位置**（靜態放行與過期檢查都只認這裡）。ui_v3＝(`模組.公開表名`, 鍵)；ui_v2＝(檔案, 函式)。
#: 新增／搬移字樣所在的表或鍵時，必須同步改這裡——這是刻意的：同一句話換了地方就是新的一筆，要重新被看見。
LOCS = {
    "N7": (("exp_lookup_wording.FUND_LOOKUP_PENDING", "browse_not_loaded"),),
    "N8": (("assets_page.ASSETS_PENDING_WORDING", "limit_no_fx_conversion"),),
    "N9a": (("rules.ENTRIES", "threshold_pending"),),
    "N9b": (("rules.APPROVED_WORDING", "shell_preview_tip"),),
    "N9c": (("rules.APPROVED_WORDING", "shell_refresh_unavailable"),),
    "N9d": (("rules.APPROVED_WORDING", "shell_preview_tag"),),
    "U1": (("ui_v2/exp/logic.py", "_build_exp4"),),
    "N1-a20": (("assets_preview_wording.ASSETS_PREVIEW_WORDING", "a20_labels_note"),),
    "N1-a50": (("assets_preview_wording.ASSETS_PREVIEW_WORDING", "a50_labels_note"),),
    "N1-a60": (("assets_preview_wording.ASSETS_PREVIEW_WORDING", "a60_labels_note"),),
    "N2": (("preview_wording.PREVIEW_PENDING_WORDING", "preview_banner"),),
    "N3": (("preview_wording.PREVIEW_PENDING_WORDING", "ai_no_ai_note"),),
    "N4": (("ai_demo.UNWIRED_WORDING", "unwired_footer"),),
    "N5-a00": (("assets_page.ASSETS_PENDING_WORDING", "a00_not_wired"),),
    "N5-ai-note": (("ai_demo.UNWIRED_WORDING", "unwired_note"),),
    "N5-ai-summary": (("ai_demo.UNWIRED_WORDING", "unwired_summary"),),
    "N5-ai-gap": (("ai_demo.UNWIRED_WORDING", "unwired_gap"),),
    "N5-exp-banner": (("exp_lookup_wording.FUND_LOOKUP_PENDING", "page_unwired_banner"),),
    "N5-exp-impact": (("exp_lookup_wording.FUND_LOOKUP_PENDING", "not_wired_impact"),),
    "N6": (("exp_lookup_wording.FUND_LOOKUP_PENDING", "isin_note"),),
    "N11": (("nas_diag_wording.NAS_DIAG_WORDING", "pending_notice"),),
    "N12": (("preview_wording.PREVIEW_PENDING_WORDING", "health_cov_pending_ruling"),),
}

MAINTAINED = tuple(replace(e, locs=LOCS.get(e.id, ())) for e in MAINTAINED)
PENDING_RULING = tuple(replace(e, locs=LOCS.get(e.id, ())) for e in PENDING_RULING)

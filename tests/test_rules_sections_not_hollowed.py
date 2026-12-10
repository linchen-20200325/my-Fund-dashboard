# -*- coding: utf-8 -*-
"""BL-0569：掏空／改寫偵測守衛（只加測試；不改任何文件）。

保護位置：PROJECT_RULES.md 附錄 B §2／§3／§4／§6／§8、附錄 A §2.1（表與其後註記）、第 4 節各則本文。
方法：每個位置 ①原文錨點（逐字片段，須各出現一次以上）②最低內容量（現行位元組 × 0.6 取整；掏空必低於）。
錨點取自現行 main 的原件句首／表列首；基準 commit 8666d2df 在淺 clone 取不到，故以現行原件為錨，
並刻意避開 #1505 改寫中的句子（第 3.3 節、3.2 L267、16.1 READY 首句、取嚴句、附錄 B §3 的 File Boundary 子點）。
允許合法精簡：改寫時請同步更新本表（舊錨點必須有對應新句），不得單向放寬下限。
已知缺陷（見下方 xfail(strict)）：×0.6 容量判準會把「合法精簡到低於 60% 但義務錨點完整」的改寫誤判為紅。
替代方案 `check_obligations`（只認義務逐字錨點集合，遺失任一必紅，不看容量）已實作並以兩控證明，
但**是否以它取代 0.6 容量判準＝待 O（非作者）＋G（治理）核的具名守衛 Gate 項**；未經 PASS 前保留原 0.6 斷言，不得降。
負控：以記憶體臨時副本掏空（刪錨點行／截去內文／改錨點一字）必紅；不改真檔。
"""
from __future__ import annotations

import pathlib
import re

import pytest

RULES = pathlib.Path(__file__).resolve().parents[1] / "PROJECT_RULES.md"

# 名稱 → (起始標題 regex, 結束層級（遇到 ≤ 此層級的標題即止）, 現行位元組下限, 錨點)
_SPEC = {
    "B2": (r"^### 附錄 B §2 ", 3, 287, ("精準讀寫與檢索", "大檔案防截斷", "動工前大掃除", "局部編輯")),
    "B3": (r"^### 附錄 B §3 ", 3, 1195, ("規劃與多線程", "嚴格三步法", "契約內的模組、合法取數路徑", "正式門檻、業務定義與投資語意")),
    "B4": (r"^### 附錄 B §4 ", 3, 5108, ("鋼鐵自省與交付", "強制驗證機制", "接線驗證 (Wiring Test)", "測試自身的可執行性", "線上驗收 (Deployment", "註解錨點陷阱", "環境與效能")),
    "B6": (r"^### 附錄 B §6 ", 3, 1309, ("動態重規劃與條件分支", "先盤點再動 (§8.4)", "條件分支", "一次一單元 + 分開提案")),
    "B8": (r"^### 附錄 B §8 ", 3, 906, ("多 Agent 分工與 UAT 閉環", "角色鏈", "退回閘門", "獨立性", "就地執行原則已撤銷")),
    "A21": (r"^### 2\.1 SSOT", 3, 5476, ("5-Tier 權威分級", "| **T1** |", "| **T2** |", "| **T3** |", "| **T4** |", "| **T5** |", "FundClear SmartFundAPI", "守衛限制:")),
    "R4": (
        r"^## 第 4 節｜Stop／Decision Gate", 2, 8944,
        ("可以自行處理", "必須停下問客戶", "1. 新／替換 production data source", "2. 正式公式或投資語意", "3. data identity 規則",
         "4. 正式 threshold 的值或語意", "5. frozen Constitution", "6. 產品方向", "7. 會改變投資判斷的 AI 行為", "8. destructive migration",
         "9. 無法證明安全的資料", "10. 多個合理方案", "與其他請示場景的關係", "反向禁令", "請示格式", "客觀停手門檻", "同一個報錯連續重試 2 次", "同檔回修超過 2 輪"),
    ),
}


# 句級有效義務錨點：取各節內文義務句的逐字片段（非標題、非表格列首）；與 _SPEC 錨點合用。
# 任何一段被掏空／改寫（只留標題殼或換掉義務句）即紅。合法改寫時須同步更新本表，不得單向刪減。
_OBLIGATIONS = {'B2': ('500 行的檔案，強制使用 `offset` 與 `li', '清理 Dead code 與 Unused import', 'o-Yapping)。嚴禁整檔覆蓋，僅針對特定函數或行數'),
 'B3': ('gent 唯讀 Explore，提出 3 句話 Plan',
        '欄位映射與相容修復由 AI2 決定；門檻綁定與唯一安全修',
        '、新／替換正式資料源、不可逆操作等依第 4 節全部 St',
        'DE.md §-2` 規則 4 派工；稽核組數以第 8 '),
 'B4': ('通過 Type check 與 Lint，確認無誤後輸出',
        'est) — v19.428 新增**：新增**側車容器',
        '缺陷通過 lint 與既有單元測試卻完全沒效果 —— `',
        '付（本波只產生、下波才接線），必須在 PR 描述**明寫',
        '具移除後，測試應該**變紅**。若只是變 skip 而總',
        'efined_name_scan.py` 已示範，v19',
        'nError(f"exit={proc.returnco',
        ' 了」寫進報告當作「測試通過」。統計行的 `skippe',
        'n 後驗及正式部署後驗收。由 AI2 負責安排；不得以 ',
        '*（Streamlit Cloud → Manage a',
        '寫 `stderr`。** Streamlit Clou',
        ' 列表取短 SHA，再 `raw.githubuserc',
        '未生效（reboot 後同一份 code 立刻見效）誤判',
        't Anchor) — 2026-08-11 新增**：'),
 'B6': ('：批次任務逐項**查證**現況再執行；驗證推翻假設時（例',
        '結果走三態 —— ✅ 確定可改（改）／⚠️ 需設計或風險',
        '*：「⚠️ 需設計或風險（分開提案，**等核准**）」的',
        '：每個邏輯單元獨立 commit + 自審；「為這次必須'),
 'B8': ('收斂，不獨攬全部實作；**每一次任務都適用**（非 op',
        'tect（唯讀掃描 → 規格書）→ 💻 Coder（精準',
        ' → **強制退回 Coder 重寫**直到 Pass；',
        '既有適任且真正獨立的非作者角色執行，依風險分級及原具名驗',
        '26-08-25 user 決策，由 `CLAUDE.m',
        '**：本條措辭正當、理由真實，這正是它危險的地方 —— '),
 'A21': ('`shared/fred_series.py`(v19.',
         'idence,須把該格內每一條 `檔案:行號` 與常數值',
         'ce 一律用「檔案路徑 ＋ 符號名 ＋ 模式描述」,不寫',
         '路徑與括號內常數值須一併實測,不得只換路徑。VIX 現行',
         '依保單發行商選對應子網域(合庫→tcbbankfund ',
         '.348 接 **9 源並行賽跑**(移植 Stock ',
         'etch_tw_export_yoy` 走**海關 op'),
 'R4': ('第 8 節稽核）**：已確認 bug 的最小修復；tes',
        '封閉列舉（「唯一允許」「僅限以下 N 種」「只有三類」「',
        ' 停手九條與〈交接本自主執行模式〉停手 11 條與本清單',
        '果 → 立即停該任務／該線並上報 AI2（範圍唯一定義見',
        '威入口；GOV-NOTE-1；即他處指標所稱「第 4 節',
        '：UI 草稿先行（`CLAUDE.md` §-1.5.4',
        '*（客戶 [`7477618770`](https://',
        'w、原失敗／新通過與負控／變異、原保護案例不退化、O＋D',
        '切換、具名色票、新控制項、刷新後偏好記憶對 G2 的部分',
        '**：四投資頁統一頁底全寬唯一槽（8:4 適用時位於兩欄',
        '法替代、最小差額與恢復條件，不被動等待、不重試拒絕、不重',
        '醒**：以合成資料及合法已授權歷史資料離線研究、校準、驗',
        '管理取代制；客戶核准 [`7440765685`](ht',
        '歷史證據／現況驗證分開：已操作或已提供但證據未找回＝**')}


def extract(text: str, start_pat: str, level: int) -> str:
    m = re.search(start_pat, text, re.M)
    assert m, f"找不到標題 {start_pat}"
    nxt = re.compile(r"^#{1,%d} " % level, re.M).search(text, m.end())
    return text[m.start(): nxt.start() if nxt else len(text)]


def check(text: str, name: str) -> list:
    start, level, min_bytes, anchors = _SPEC[name]
    try:
        body = extract(text, start, level)
    except AssertionError as e:
        return [str(e)]
    errs = [f"{name}: 錨點缺失「{a}」" for a in anchors if a not in body]
    if len(body.encode("utf-8")) < min_bytes:
        errs.append(f"{name}: 內容量 {len(body.encode('utf-8'))} < 下限 {min_bytes}")
    return errs


def check_obligations(text: str, name: str) -> list:
    """替代判準（待 O＋G 核；與 0.6 容量判準 AND 疊加，不取代、不放寬）：
    每節「標題／列首錨點＋句級義務逐字錨點」遺失任一即紅；不看容量。標題殼（只留標題）必紅。"""
    start, level, _min_bytes, anchors = _SPEC[name]
    try:
        body = extract(text, start, level)
    except AssertionError as e:
        return [str(e)]
    return [f"{name}: 義務錨點缺失「{a}」" for a in (*anchors, *_OBLIGATIONS[name]) if a not in body]


def _slim(rules_text: str, name: str) -> str:
    """合法精簡的模擬：只保留標題與每個義務錨點（含句級）各一行（義務完整、文字大幅縮短）。"""
    start, level, _, anchors = _SPEC[name]
    body = extract(rules_text, start, level)
    head = body.split("\n", 1)[0]
    return rules_text.replace(body, head + "\n" + "\n".join(f"- {a}" for a in (*anchors, *_OBLIGATIONS[name])) + "\n\n", 1)


@pytest.fixture(scope="module")
def rules_text() -> str:
    return RULES.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", list(_SPEC))
def test_section_anchors_and_minimum_size_hold(rules_text, name):
    assert check(rules_text, name) == []


@pytest.mark.parametrize("name", list(_SPEC))
def test_negative_control_hollowing_out_the_section_is_caught(rules_text, name):
    start, level, _, _ = _SPEC[name]
    body = extract(rules_text, start, level)
    head = body.split("\n", 1)[0]
    hollow = rules_text.replace(body, head + "\n\n（略）\n\n", 1)        # 只留標題＝掏空
    assert check(hollow, name), f"{name} 掏空未被攔截"


@pytest.mark.parametrize("name", list(_SPEC))
def test_negative_control_editing_each_anchor_is_caught(rules_text, name):
    start, level, _, anchors = _SPEC[name]
    body = extract(rules_text, start, level)
    for a in anchors:
        mutated = rules_text.replace(body, body.replace(a, a[:-1] + "〓", 1), 1)
        assert check(mutated, name), f"{name} 錨點改一字未被攔截：{a}"


def test_negative_control_deleting_a_whole_decision_gate_item_is_caught(rules_text):
    body = extract(rules_text, _SPEC["R4"][0], 2)
    cut = "\n".join(ln for ln in body.split("\n") if not ln.startswith("7. 會改變投資判斷的 AI 行為"))
    assert check(rules_text.replace(body, cut, 1), "R4")


def test_spec_covers_exactly_the_required_locations():
    assert set(_SPEC) == {"B2", "B3", "B4", "B6", "B8", "A21", "R4"}


# ───────── 判準對照（O 補控；0.6 容量判準的已知缺陷與替代方案證據） ─────────
_LARGE = ("B4", "A21", "R4")        # 這些節精簡到只剩義務錨點時，確實低於 60% 容量下限


@pytest.mark.xfail(strict=True, reason="已知缺陷：×0.6 容量判準誤判『合法精簡到 <60% 但義務完整』為紅；替代判準待 O＋G 核（具名守衛 Gate）")
@pytest.mark.parametrize("name", _LARGE)
def test_known_defect_legit_slimming_below_60_percent_is_misjudged_by_the_size_rule(rules_text, name):
    assert check(_slim(rules_text, name), name) == []          # 理想：義務完整就不該紅；現判準會紅 → xfail(strict)


@pytest.mark.parametrize("name", _LARGE)
def test_alternative_obligation_rule_accepts_legit_slimming(rules_text, name):
    slim = _slim(rules_text, name)
    assert any("內容量" in e for e in check(slim, name)), "前提：此縮減確實低於 60% 容量下限"
    assert check_obligations(slim, name) == []


@pytest.mark.parametrize("name", list(_SPEC))
def test_true_loss_of_an_obligation_is_caught_by_both_rules(rules_text, name):
    """真正遺失義務（刪掉一個錨點但以等長填充維持容量，容量判準單獨抓不到）：錨點判準（現判準含錨點檢查）與替代判準皆必紅。"""
    start, level, _, anchors = _SPEC[name]
    body = extract(rules_text, start, level)
    for a in anchors[1:]:                                       # 首個錨點是標題，另測
        lost = body.replace(a, "〓" * len(a), 1)
        assert check_obligations(rules_text.replace(body, lost, 1), name), f"{name} 遺失義務未被錨點判準抓到：{a}"
        assert check(rules_text.replace(body, lost, 1), name), f"{name} 遺失義務未被現判準抓到：{a}"


def test_alternative_rule_passes_on_the_real_file(rules_text):
    for name in _SPEC:
        assert check_obligations(rules_text, name) == []


@pytest.mark.parametrize("name", list(_SPEC))
def test_negative_control_heading_shell_is_caught_by_the_obligation_rule(rules_text, name):
    """G 的「標題殼」負控：各節只留標題（內文整段掏空）→ 替代判準必紅（且不靠容量）。"""
    start, level, _, _ = _SPEC[name]
    body = extract(rules_text, start, level)
    shell = rules_text.replace(body, body.split("\n", 1)[0] + "\n\n", 1)
    errs = check_obligations(shell, name)
    assert errs and len(errs) >= len(_OBLIGATIONS[name]), f"{name} 標題殼未被義務判準抓到"


@pytest.mark.parametrize("name", list(_SPEC))
def test_negative_control_replacing_each_obligation_sentence_is_caught(rules_text, name):
    start, level, _, _ = _SPEC[name]
    body = extract(rules_text, start, level)
    for a in _OBLIGATIONS[name]:
        mutated = rules_text.replace(body, body.replace(a, "〓" * len(a), 1), 1)
        assert check_obligations(mutated, name), f"{name} 義務句被換掉未被抓到：{a}"


def test_both_rules_stack_with_and_semantics_on_the_real_file(rules_text):
    """AND 疊加：0.6 容量判準＋義務判準都必須過；任一紅即整體紅（不取代、不放寬）。"""
    for name in _SPEC:
        assert check(rules_text, name) == [] and check_obligations(rules_text, name) == []

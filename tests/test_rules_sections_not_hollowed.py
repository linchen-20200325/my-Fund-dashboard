# -*- coding: utf-8 -*-
"""BL-0569：掏空／改寫偵測守衛（只加測試；不改任何文件）。

保護位置：PROJECT_RULES.md 附錄 B §2／§3／§4／§6／§8、附錄 A §2.1（表與其後註記）、第 4 節各則本文。
方法：每個位置 ①原文錨點（逐字片段，須各出現一次以上）②最低內容量（現行位元組 × 0.6 取整；掏空必低於）。
錨點取自現行 main 的原件句首／表列首；基準 commit 8666d2df 在淺 clone 取不到，故以現行原件為錨，
並刻意避開 #1505 改寫中的句子（第 3.3 節、3.2 L267、16.1 READY 首句、取嚴句、附錄 B §3 的 File Boundary 子點）。
允許合法精簡：改寫時請同步更新本表（舊錨點必須有對應新句），不得單向放寬下限。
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

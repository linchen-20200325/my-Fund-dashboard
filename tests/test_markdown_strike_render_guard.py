"""BL-0020：文件守衛不檢查 markdown 渲染，刪除線（`~~`）錯位照樣綠燈。

背景
----
`tests/test_doc_counters.py`、`tests/test_constitution_file_refs.py` 的 `strike_mask` 是**文字層**配對：
把「相距 ≤ 2 個換行、≤ 1500 字」的兩個 `~~` 當成一對，其間文字視為「已退役、不檢查」。
但 GFM（GitHub 實際渲染）的行內刪除線**只在同一個行內脈絡（inline context）內配對**：

* 空白行（段落分隔）、標題、清單項起點、表格列／表格儲存格、引用區塊分隔，都會把脈絡切開；
* 脈絡內 `~~` 個數為奇數 ⇒ 至少有一個沒配到伴，GitHub 上會**原樣印出 `~~`**，
  而 `strike_mask` 仍可能把它與相鄰脈絡的 `~~` 配成一對 ⇒ 該段文字被當成「已劃線」而**不被檢查**（假綠）。

本守衛（tests-only，不改既有 `strike_mask`）用「依 GFM 區塊規則切脈絡、逐脈絡數 `~~` 奇偶」補上這一層：
**每個脈絡的 `~~`（去掉 fenced code 與行內 code 之後）必須是偶數**，不在 `_BASELINE` 的一律紅燈。

⚠️ 本守衛是**近似** GFM（無 markdown 渲染器依賴；repo 與 CI 都沒有）：只實作上列切脈絡規則，
不處理 `~~` 的 flanking 規則、HTML 區塊、巢狀引用的 lazy continuation 細節。誤報走 baseline 白名單、
漏報由 `test_control_*` 的負向控制固定住已知形態；不宣稱等同真實渲染。

baseline
--------
`_BASELINE` ＝已存在的歷史奇數脈絡（key＝sha256(路徑＋"\\0"＋脈絡內去空白後的文字)[:16]，**刻意不用行號**，
同 `tests/test_doc_counters.py` 的理由）。每一組都標明來源理由。**新增的奇數脈絡一律紅燈**；
baseline 內條目若已不再出現（被修好或搬走）也紅燈，要求同步移除，避免白名單腐爛。
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

_LIST_START = re.compile(r"^\s{0,3}(?:[-*+]|\d{1,9}[.)])\s")
_HEADING = re.compile(r"^\s{0,3}#{1,6}(?:\s|$)")
_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_TABLE_ROW = re.compile(r"^\s{0,3}\|")
_INLINE_CODE = re.compile(r"`[^`\n]*`")
_THEMATIC = re.compile(r"^\s{0,3}(?:(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,})$")


def _split_table_cells(row: str) -> list[str]:
    """表格列依未跳脫的 `|` 切成儲存格（行內 code 內的 `|` 在 GFM 仍會切格，但文件裡幾乎都已跳脫；此處照 GFM 規則：
    先剝行內 code 再切會漏切，故保留 code 原樣直接依 `|` 切）。"""
    cells = re.split(r"(?<!\\)\|", row.strip())
    return cells


def inline_contexts(text: str) -> list[str]:
    """把 markdown 文字切成 GFM 的行內脈絡（每個脈絡內的 `~~` 才可能互相配對）。

    規則（近似）：fenced code 整段略過；空白行、標題、分隔線切開；清單項起點開新脈絡；
    表格列每個儲存格各自一個脈絡；引用前綴 `>` 先剝除（空的引用行切開）。其餘相鄰行屬同一段落。
    """
    contexts: list[str] = []
    buf: list[str] = []
    fence: str | None = None

    def flush() -> None:
        if buf:
            contexts.append("\n".join(buf))
            buf.clear()

    for raw in text.split("\n"):
        line = raw
        while True:                                   # 剝引用前綴（可巢狀）；fenced code 可以放在引用裡，所以先剝再判斷
            stripped = line.lstrip()
            if stripped.startswith(">") and len(line) - len(stripped) <= 3:
                line = stripped[1:]
                if line.startswith(" "):
                    line = line[1:]
            else:
                break
        m = _FENCE.match(line)
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and line.strip() == m.group(1):
                fence = None
            continue
        if m:
            flush()
            fence = m.group(1)
            continue
        if not line.strip():
            flush()
            continue
        if _HEADING.match(line) or _THEMATIC.match(line):
            flush()
            continue
        if _TABLE_ROW.match(line):
            flush()
            contexts.extend(c for c in _split_table_cells(line) if c.strip())
            continue
        if _LIST_START.match(line):
            flush()
        buf.append(line)
    flush()
    return contexts


def odd_strike_contexts(text: str) -> list[str]:
    """回傳 `~~` 個數（去掉行內 code 後）為奇數的脈絡文字。"""
    out = []
    for ctx in inline_contexts(text):
        if _INLINE_CODE.sub("", ctx).count("~~") % 2:
            out.append(ctx)
    return out


def _key(path: str, ctx: str) -> str:
    norm = re.sub(r"\s+", " ", ctx).strip()
    return hashlib.sha256(f"{path}\0{norm}".encode("utf-8")).hexdigest()[:16]


def _tracked_markdown() -> list[str]:
    out = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return sorted(p for p in out.split("\n") if p)


# ── baseline：key → 來源理由（見模組 docstring）。由 `_scan_repo()` 於 2026-12-10 量得；新增者一律紅燈。
_BASELINE: dict[str, str] = {
    # `docs/DECISIONS.md` 兩個表格儲存格：客戶逐字引文「好~~就這方案」「好~~聽你的建議」，波浪號屬客戶原文，
    # 不得改成全形（AI2 裁示 2026-12-10，BL-0020）；GFM 表格儲存格各自成脈絡，所以這裡的 `~~` 不會與相鄰列配對。
    "3882ffb53d223868": "客戶逐字引文（DECISIONS 卡一「好~~就這方案」）",
    "2ad1cefdd133906d": "客戶逐字引文（DECISIONS 卡二「好~~聽你的建議」）",
}


def _scan_repo() -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}
    for rel in _tracked_markdown():
        body = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
        for ctx in odd_strike_contexts(body):
            found[_key(rel, ctx)] = (rel, re.sub(r"\s+", " ", ctx).strip()[:100])
    return found


def test_repo_markdown_has_no_new_odd_strike_context():
    found = _scan_repo()
    new = {k: v for k, v in found.items() if k not in _BASELINE}
    assert not new, (
        "下列 markdown 脈絡的 `~~` 個數為奇數（GitHub 上會原樣印出 `~~`，且文字層 strike_mask 可能把它與相鄰脈絡"
        "誤配成一對而讓該段不被檢查）。請讓 `~~` 成對且不跨段落／清單項／表格儲存格；"
        "若是客戶逐字引文裡的波浪號或歷史檔，才加入 _BASELINE 並註明理由：\n"
        + "\n".join(f"  {k}  {p}: {s}" for k, (p, s) in sorted(new.items(), key=lambda kv: kv[1])))


def test_baseline_has_no_stale_entries_and_every_entry_has_a_reason():
    found = _scan_repo()
    stale = sorted(k for k in _BASELINE if k not in found)
    assert not stale, f"baseline 內這些條目已不再出現（已修好或搬走），請同步移除：{stale}"
    assert all(reason.strip() for reason in _BASELINE.values()), "baseline 每一筆都要寫來源理由"


def test_guard_still_sees_the_documents_it_claims_to_check():
    files = _tracked_markdown()
    for must in ("PROJECT_RULES.md", "CLAUDE.md", "docs/DECISIONS.md", "docs/BACKLOG.md", "docs/HANDOFF.md"):
        assert must in files, f"{must} 不在掃描範圍"


# ───────────────────────── 負向／正向控制（固定住已知形態；拿掉對應規則必須轉紅） ─────────────────────────
def test_control_balanced_strike_in_one_paragraph_is_fine():
    assert odd_strike_contexts("前文 ~~舊句~~ 後文\n~~第二句~~") == []


def test_control_multiline_strike_inside_one_paragraph_is_fine():
    assert odd_strike_contexts("~~第一行\n第二行~~ 之後") == []


def test_control_lone_tildes_are_flagged():
    assert odd_strike_contexts("只有一個 ~~ 的行") == ["只有一個 ~~ 的行"]


def test_control_strike_does_not_pair_across_a_blank_line():
    assert len(odd_strike_contexts("~~開頭\n\n結尾~~")) == 2


def test_control_strike_does_not_pair_across_list_items():
    assert len(odd_strike_contexts("- ~~項目一\n- 項目二~~")) == 2


def test_control_strike_does_not_pair_across_table_rows():
    assert len(odd_strike_contexts("| a | 好~~就這方案 |\n| b | 好~~聽你的 |")) == 2


def test_control_strike_does_not_pair_across_table_cells():
    assert len(odd_strike_contexts("| ~~甲 | 乙~~ |")) == 2


def test_control_strike_does_not_pair_across_a_heading():
    assert len(odd_strike_contexts("~~開頭\n## 標題\n結尾~~")) == 2


def test_control_inline_code_and_fenced_code_tildes_are_not_counted():
    assert odd_strike_contexts("說明 `~~` 這個符號") == []
    assert odd_strike_contexts("```\n~~\n```\n正文") == []
    assert odd_strike_contexts("~~~\n~~\n~~~\n正文") == []


def test_control_fenced_code_inside_a_blockquote_is_skipped():
    assert odd_strike_contexts("> ```\n> grep -c '~~'\n> ```\n> 正文") == []


def test_control_blockquote_prefix_is_stripped_and_empty_quote_line_splits():
    assert odd_strike_contexts("> ~~引用內\n> 兩行~~") == []
    assert len(odd_strike_contexts("> ~~引用內\n>\n> 兩段~~")) == 2


def test_control_list_continuation_line_joins_its_item():
    assert odd_strike_contexts("- ~~項目\n  續行~~") == []


def test_control_key_ignores_whitespace_and_line_numbers():
    assert _key("a.md", "x  ~~\n y") == _key("a.md", "x ~~ y")
    assert _key("a.md", "x ~~ y") != _key("b.md", "x ~~ y")


@pytest.mark.parametrize("text", ["~~a~~~~b~~", "~~a~~ ~~b~~ ~~c~~"])
def test_control_several_pairs_in_one_context_are_fine(text):
    assert odd_strike_contexts(text) == []

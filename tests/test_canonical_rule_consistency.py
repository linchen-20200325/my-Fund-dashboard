# -*- coding: utf-8 -*-
"""Canonical Rule Convergence 機械守衛（`DEC-2026-11-03-08`；唯讀掃文件，頁序只讀 ui_v3 登錄表）。

守什麼：
1. `docs/HANDOFF.md` 只有一個未劃線的「唯一下一接手點」；體積有上限（覆蓋、不累加）。
2. 現行頁名：`PROJECT_RULES.md` 13.2 第 1 點的頁名集合與順序＝`ui_v3.shell.registry.IA_PAGES`；舊頁名不得出現在該現行點。
3. 現行區（HANDOFF、BACKLOG 的 BL-0536 列、`PROJECT_RULES.md` 13.5、`docs/v2/80` 第 16 節）不得殘留暫時／待定字樣。
4. history 搬移無遺失：每個 `MOVED-BEGIN` 區塊的 sha256／位元組數與標記一致、README 清冊有登記；
   可取得基準 commit 時，與該 commit 原文比對（取不到則 skip 並明示，不假裝驗過）。

負控（假違規字串）全部在測試內現編，不落文件（`CLAUDE.md` §-2.A 第 8 款）。
已知未守：`docs/v2/81` 內尚存的劃線舊句與未核准字樣（BL-0541）；`PROJECT_RULES.md` 其餘章節的劃線舊句（BL-0541）。
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
KNOWN_BASES = ("82ba783f", "d6173220", "875b1955", "f07acd44", "21296a0d", "66a09ed2", "b9595833", "e6ff1902", "1f260bfc", "d4eabb35", "81827057", "6e021744")  # 已知基準清單；區塊 source 的 `@sha` 必須屬於此
BASE_COMMIT = "82ba783f"  # 預設基準；每個區塊的實際基準記在其 source 的 `@<sha>`（H2、B2 為 d6173220；S1～S3 為 875b1955；H3～H5、B3 為 f07acd44；H6、H7 為 21296a0d；H8 為 66a09ed2；H9 為 b9595833；H10 為 e6ff1902；H11 為 1f260bfc；H12 為 d4eabb35；H13 為 81827057）
HANDOFF_MAX_LINES = 120
BL0536_ROW_MAX_BYTES = 8000


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def strip_struck(text: str) -> str:
    """移除劃線段（現行區判讀只看未劃線文字）。"""
    return re.sub(r"~~.*?~~", "", text, flags=re.S)


def count_unstruck(text: str, phrase: str) -> int:
    return strip_struck(text).count(phrase)


STALE_MARKERS = ("PENDING", "擬：", "待客戶定字")


def strip_struck_inline(text: str) -> str:
    """只移除「同一行內」成對的 ~~…~~ 劃線段（不跨行）。
    跨行配對會讓相距很遠的兩個落單 ~~ 吞掉中間整片現行內文，掩蓋殘留字樣；現行區的合法劃線都在單行內。"""
    return re.sub(r"~~[^\n]*?~~", "", text)


def stale_hits(text: str) -> list:
    t = strip_struck_inline(text)
    return [m for m in STALE_MARKERS if m in t]


_BLOCK_RE = re.compile(
    r"<!-- MOVED-BEGIN id=(?P<id>\S+) source=(?P<source>\S+) sha256=(?P<sha>[0-9a-f]{64}) bytes=(?P<n>\d+) -->\n"
    r"(?P<body>.*?)\n<!-- MOVED-END id=(?P=id) -->\n",
    re.S,
)


def parse_blocks(text: str) -> list:
    return [m.groupdict() for m in _BLOCK_RE.finditer(text)]


def block_ok(b: dict) -> bool:
    body = b["body"].encode("utf-8")
    return hashlib.sha256(body).hexdigest() == b["sha"] and len(body) == int(b["n"])


# ---------------------------------------------------------------- 1 HANDOFF
def test_handoff_single_live_next_point():
    assert count_unstruck(_read("docs/HANDOFF.md"), "唯一下一接手點") == 1


def test_handoff_is_not_accumulating():
    n = len(_read("docs/HANDOFF.md").splitlines())
    assert n <= HANDOFF_MAX_LINES, f"HANDOFF 應覆蓋、不累加（{n} 行）"


_PARALLEL_RE = re.compile(r"\(\d\)|（\d）|(?:^|\s)\d[.、)]\s")


def has_parallel_numbering(line: str) -> bool:
    return bool(_PARALLEL_RE.search(line))


def test_handoff_next_point_is_one_sentence_not_parallel_list():
    lines = [l for l in _read("docs/HANDOFF.md").splitlines() if "唯一下一接手點" in strip_struck(l)]
    assert len(lines) == 1
    assert not has_parallel_numbering(lines[0]), "唯一下一接手點不得用 (1)(2) 或 1. 2. 並列"


def test_parallel_numbering_negative_control():
    assert has_parallel_numbering("唯一下一接手點：(1) 甲 (2) 乙")
    assert has_parallel_numbering("唯一下一接手點：1. 甲 2. 乙")
    assert not has_parallel_numbering("唯一下一接手點：先完成甲批的 CI 與合併")


def test_handoff_guard_negative_control():
    fake = "唯一下一接手點 A\n唯一下一接手點 B\n~~唯一下一接手點 C~~"
    assert count_unstruck(fake, "唯一下一接手點") == 2


# ---------------------------------------------------------------- 2 頁名
def _ia_titles() -> list:
    from ui_v3.shell.registry import IA_PAGES

    return [p.title for p in IA_PAGES]


def _rules_132_point1() -> str:
    for line in _read("PROJECT_RULES.md").splitlines():
        if line.startswith("1. **五頁資訊架構與職責"):
            return line
    raise AssertionError("找不到 PROJECT_RULES.md 13.2 第 1 點")


def test_132_point1_page_names_match_registry_in_order():
    line = strip_struck(_rules_132_point1())
    pos = []
    for t in _ia_titles():
        assert t in line, f"13.2 第 1 點缺現行頁名：{t}"
        pos.append(line.index(t))
    assert pos == sorted(pos), "13.2 第 1 點頁名順序與 IA_PAGES 不一致"


def test_132_point1_has_no_old_top_level_pages():
    line = strip_struck(_rules_132_point1())
    assert "⚖️ 資產配置" not in line
    assert "💼 我的持股" not in line


OLD_PAGE_NAMES = ("⚖️", "💼 我的持股")
# 豁免只認「結構化歷史區」，**行內關鍵詞（superseded／NOT CURRENT／歷史）一律不豁免現行行**：
#   (a) 位於「標題含 NOT CURRENT／superseded 的區段」之下（到下一個同級或更高層標題為止）；
#   (b) 整行（移除單行內成對 ~~…~~ 後）不再含舊頁名＝整行劃線取代。
# 偽標「請前往 ⚖️ 資產配置（superseded）」這類現行操作句因此必紅。
# 歷史區標題：標題文字須**以**「歷史」「HISTORICAL」「NOT CURRENT」「SUPERSEDED」**開頭**（可前置 ⛔／⚠️／📜 等符號）；
# 標題中段夾字樣（例：「## 現行操作（superseded）」「## 說明 NOT CURRENT 欄位」）不構成歷史區。英文前綴不分大小寫（re.I）。
_HISTORY_HEADING = re.compile(
    r"^(#{1,6})\s+[⛔⚠️📜🗄️\s]*(?:歷史|(?:HISTORICAL|NOT CURRENT|SUPERSEDED)(?![A-Za-z]))", re.I
)
_ANY_HEADING = re.compile(r"^(#{1,6})\s")


def _strip_struck_keep_lines(text: str) -> str:
    """移除單行內成對的 ~~…~~ 劃線段（不跨行；行號不變）。"""
    return strip_struck_inline(text)


def old_page_hits(text: str) -> list:
    """整檔掃舊頁名；只豁免明確歷史區段內的行與整行劃線取代；局部劃線、行內關鍵詞、「歷史」字樣皆不豁免。"""
    hits = []
    history_level = None                       # 目前所處歷史區段的標題層級；None＝現行區
    for n, line in enumerate(_strip_struck_keep_lines(text).splitlines(), 1):
        m = _ANY_HEADING.match(line)
        if m:
            level = len(m.group(1))
            if history_level is not None and level <= history_level:
                history_level = None
            if history_level is None and _HISTORY_HEADING.match(line):
                history_level = level
                continue
        if history_level is not None:
            continue
        if any(o in line for o in OLD_PAGE_NAMES):
            hits.append(n)
    return hits


@pytest.mark.parametrize("rel", ["PROJECT_RULES.md", "docs/HANDOFF.md"])
def test_current_files_have_no_unmarked_old_page_names(rel):
    assert old_page_hits(_read(rel)) == [], f"{rel} 有現行區的舊頁名行（未位於歷史區段、未整行劃線）"


def test_page_name_guard_negative_control():
    assert "⚖️ 資產配置" in strip_struck("🌍 市場與趨勢、⚖️ 資產配置、💼 我的持股")
    assert old_page_hits("新五頁 🌍 → ⚖️資產配置 → 💼 我的持股") == [1]
    assert old_page_hits("### NOT CURRENT 舊頁序\n⚖️資產配置\n### 現行\n🌍 市場") == []


# ---- 負控：偽標歷史／局部劃線不得掩蓋現行區的舊頁名操作句 ----
def test_page_name_guard_history_word_does_not_exempt_a_current_line():
    assert old_page_hits("請前往 ⚖️ 資產配置 頁操作（歷史）") == [1]
    assert old_page_hits("歷史上曾叫 ⚖️資產配置，現行仍請點 ⚖️資產配置 設定") == [1]


def test_page_name_guard_partial_strike_does_not_exempt_a_current_line():
    assert old_page_hits("~~舊稱~~ 請點 💼 我的持股 進入") == [1]            # 劃線段在別處、舊頁名在未劃線處
    assert old_page_hits("先看 ~~⚖️ 資產配置~~ 再點 ⚖️ 資產配置") == [1]      # 一處劃線、一處仍現行


def test_page_name_guard_stray_cross_line_strike_does_not_mask_current_lines():
    assert old_page_hits("落單 ~~\n請點 ⚖️ 資產配置 設定\n落單 ~~") == [2]


# ---- 負控（F-2）：行內 superseded／NOT CURRENT 偽標不得整行豁免現行行 ----
def test_page_name_guard_inline_superseded_or_not_current_keyword_does_not_exempt():
    assert old_page_hits("請前往 ⚖️ 資產配置（superseded）") == [1]
    assert old_page_hits("請前往 💼 我的持股 設定（NOT CURRENT）") == [1]
    assert old_page_hits("## 現行操作\n請前往 ⚖️ 資產配置（superseded: DEC-1）") == [2]       # 現行標題下的偽標
    assert old_page_hits("## 歷史搬出\n舊\n## 現行\n⚖️ 現行（NOT CURRENT）") == [4]   # 離開歷史區後偽標仍紅


# ---- 負控：偽標題（標題中段夾字樣／不以固定前綴開頭）不構成歷史區 ----
@pytest.mark.parametrize("heading", [
    "## 現行操作（superseded）", "## 說明 NOT CURRENT 欄位", "### 本節非歷史區（NOT CURRENT）", "## 前言：歷史上曾…", "## NOT CURRENTLY 使用", "## Historically 的做法",
])
def test_page_name_guard_fake_history_heading_does_not_exempt(heading):
    assert old_page_hits(f"{heading}\n請前往 ⚖️ 資產配置 操作") == [2]


# ---- re.I 行為：英文前綴大小寫變體皆認；非前綴／黏字不認 ----
@pytest.mark.parametrize("heading", [
    "## NOT CURRENT", "## not current", "## Not Current：舊頁序", "### historical", "## HISTORICAL 搬出", "## Superseded 舊稿", "## ⛔ NOT CURRENT 區", "## 歷史搬出", "## 📜 歷史區",
])
def test_page_name_guard_real_history_heading_prefix_is_case_insensitive(heading):
    assert old_page_hits(f"{heading}\n舊 ⚖️ 資產配置\n") == []


# ---- 正控：合法歷史例外保留，不誤報 ----
def test_page_name_guard_legit_history_exceptions_are_not_flagged():
    assert old_page_hits("~~⚖️ 資產配置 → 💼 我的持股~~") == []                    # 整行劃線取代
    assert old_page_hits("~~舊：⚖️ 資產配置~~\n~~💼 我的持股~~\n新：🌍 市場") == []        # 逐行劃線
    assert old_page_hits("## 歷史搬出\n舊 ⚖️ 資產配置\n- 💼 我的持股") == []   # 明確歷史區段內
    assert old_page_hits("## SUPERSEDED A\n⚖️ 舊\n### A1\n⚖️ 仍在歷史區\n## 現行\n⚖️ 現行誤用") == [6]   # 到同級標題止；行號對應原檔


# ---------------------------------------------------------------- 3 現行區殘留
def _bl0536_row() -> str:
    rows = [l for l in _read("docs/BACKLOG.md").splitlines() if l.startswith("| BL-0536 |")]
    assert len(rows) == 1
    return rows[0]


def _section(text: str, start_prefix: str, end_prefix=None) -> str:
    lines = text.splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith(start_prefix))
    j = len(lines)
    if end_prefix:
        j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith(end_prefix))
    return "\n".join(lines[i:j])


@pytest.mark.parametrize(
    "name,getter",
    [
        ("docs/HANDOFF.md", lambda: _read("docs/HANDOFF.md")),
        ("BACKLOG BL-0536 列", _bl0536_row),
        ("PROJECT_RULES 13.5", lambda: _section(_read("PROJECT_RULES.md"), "### 13.5 ", "## ")),
        ("docs/v2/80 第 16 節", lambda: _section(_read("docs/v2/80_new_ui2_architecture_proposal.md"), "## 16. ")),
    ],
)
def test_current_areas_have_no_stale_markers(name, getter):
    assert stale_hits(getter()) == [], f"{name} 現行區殘留暫時／待定字樣"


def test_bl0536_row_stays_slim():
    assert len(_bl0536_row().encode("utf-8")) <= BL0536_ROW_MAX_BYTES


def test_stale_marker_negative_control():
    assert stale_hits("字樣 PENDING 中") == ["PENDING"]
    assert stale_hits("~~擬：舊字~~ 新字") == []


def test_stale_marker_partial_or_stray_strike_does_not_mask_current_text():
    assert stale_hits("~~舊~~ 但現行仍寫 PENDING") == ["PENDING"]                 # 局部劃線，殘留字樣在未劃線處
    assert stale_hits("開頭落單 ~~\n現行 待客戶定字 內文\n結尾落單 ~~") == ["待客戶定字"]   # 跨行落單 ~~ 不得吞掉中間現行內文
    assert stale_hits("歷史上曾 PENDING") == ["PENDING"]                          # 「歷史」字樣不豁免
    assert stale_hits("~~擬：舊字~~\n~~PENDING~~") == []                          # 逐行整段劃線仍合法


# ---------------------------------------------------------------- 4 history 無遺失
HISTORY = [p for p in sorted((ROOT / "docs/evidence/history").glob("*.md")) if p.name != "README.md"]


def test_history_files_exist_and_marked_not_current():
    assert HISTORY, "docs/evidence/history/ 沒有搬出檔"
    for p in HISTORY:
        assert "NOT CURRENT" in p.read_text(encoding="utf-8")[:600]


def test_history_blocks_hash_and_manifest():
    readme = _read("docs/evidence/history/README.md")
    seen = 0
    for p in HISTORY:
        for b in parse_blocks(p.read_text(encoding="utf-8")):
            seen += 1
            assert block_ok(b), f"{p.name} 區塊 {b['id']} 與標記的 sha256／bytes 不符（搬移後被改動或遺失）"
            assert b["id"] in readme, f"README 清冊缺區塊 {b['id']}"
    assert seen >= 12


def block_base(b: dict) -> str:
    """區塊自己的基準 commit：source 的 `@<sha>`；沒寫才退回預設基準。"""
    m = re.search(r"@([0-9a-f]{7,40})$", b["source"])
    return m.group(1) if m else BASE_COMMIT


def base_known(sha: str) -> bool:
    """`@sha` 是否屬已知基準（完整 sha 或前綴皆可，至少 7 碼）。"""
    return len(sha) >= 7 and any(k.startswith(sha) or sha.startswith(k) for k in KNOWN_BASES)


def test_history_block_bases_are_known():
    for p in HISTORY:
        for b in parse_blocks(p.read_text(encoding="utf-8")):
            sha = block_base(b)
            assert base_known(sha), f"{p.name} 區塊 {b['id']} 的基準 @{sha} 不在已知基準清單 {KNOWN_BASES}"


def test_base_known_negative_control():
    assert base_known("82ba783f") and base_known("d6173220")
    assert base_known("d6173220" + "0" * 32)
    assert not base_known("deadbee")
    assert not base_known("ffffffff")
    assert not base_known("82ba78")


def _git_show(path: str, commit: str = BASE_COMMIT):
    try:
        r = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True, timeout=60)
    except Exception:
        return None
    return r.stdout.decode("utf-8") if r.returncode == 0 else None


def test_history_blocks_match_base_commit_when_available():
    bases = {block_base(b) for p in HISTORY for b in parse_blocks(p.read_text(encoding="utf-8"))}
    avail = {c for c in bases if _git_show("docs/HANDOFF.md", c) is not None}
    if not avail:
        pytest.skip(f"取不到任何基準 commit {sorted(bases)}（淺 clone）；僅驗了 sha256／清冊，未與原文比對")
    for p in HISTORY:
        for b in parse_blocks(p.read_text(encoding="utf-8")):
            base = block_base(b)
            if base not in avail:
                continue  # 該區塊的基準取不到：僅驗 sha256／清冊
            path = b["source"].split("@")[0].split("#")[0]
            orig = _git_show(path, base)
            assert orig is not None, (base, path)
            if b["id"] == "H1":
                assert orig == b["body"]
            else:
                for line in b["body"].split("\n"):
                    assert line in orig, f"區塊 {b['id']} 有不在基準 {base} 原文的行"


def test_block_base_parsing():
    assert block_base({"source": "docs/HANDOFF.md#x@d6173220"}) == "d6173220"
    assert block_base({"source": "docs/HANDOFF.md@82ba783f"}) == "82ba783f"
    assert block_base({"source": "docs/HANDOFF.md"}) == BASE_COMMIT


def test_history_guard_negative_control():
    body = "原文一行\n第二行"
    ok = {"body": body, "sha": hashlib.sha256(body.encode()).hexdigest(), "n": str(len(body.encode()))}
    assert block_ok(ok)
    assert not block_ok({**ok, "body": body + "x"})
    assert not block_ok({**ok, "body": "原文一行"})


# ---------------------------------------------------------------- DECISIONS 結構
def decisions_structure_problems(text: str) -> list:
    """DECISIONS.md 結構：第五節標題恰好 1 個；`### DEC-` 標題的編號不重複。"""
    lines = text.splitlines()
    problems = []
    n5 = [l for l in lines if l.startswith("## 五、歷史索引")]
    if len(n5) != 1:
        problems.append(f"「## 五、歷史索引」標題行應恰好 1 個，實際 {len(n5)}")
    ids = []
    for l in lines:
        m = re.match(r"### (DEC-\d{4}-\d{2}-\d{2}-\d+)", l)
        if m:
            ids.append(m.group(1))
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        problems.append(f"DEC 標題編號重複：{dup}")
    return problems


def test_decisions_md_structure_no_duplicate_headings():
    assert decisions_structure_problems(_read("docs/DECISIONS.md")) == []


def test_decisions_structure_negative_control():
    good = "## 五、歷史索引（x）\n### DEC-2026-11-03-11｜a\n### DEC-2026-11-03-12｜b\n"
    assert decisions_structure_problems(good) == []
    assert decisions_structure_problems(good + "## 五、歷史索引（x）\n")
    assert decisions_structure_problems(good + "### DEC-2026-11-03-12｜b\n")
    # 行中引文不算標題行（真實事故：反引號引文被誤取代成標題）
    assert decisions_structure_problems(good + "- 原文 `## 五、歷史索引（x）` 逐字恢復\n") == []


# ---------------------------------------------------------------- 2026-11-15 現行入口回歸（歷史本文不當現行）
def current_block(text: str, name: str) -> str:
    """只取顯式 CURRENT 入口；缺標記／重複入口直接失敗。"""
    begin, end = f"<!-- CURRENT-{name}-BEGIN -->", f"<!-- CURRENT-{name}-END -->"
    assert text.count(begin) == text.count(end) == 1, name
    return text.split(begin, 1)[1].split(end, 1)[0]


_OBLIGATIONS_JSON = Path(__file__).resolve().parent / "governance_obligations.json"


def _block_obligation(name: str) -> dict:
    """義務清單中 locator＝CURRENT 區塊 `name` 的那一筆（恰好一筆，否則大聲失敗）。"""
    data = json.loads(_OBLIGATIONS_JSON.read_text("utf-8"))
    found = [o for o in data["obligations"] if o["locator"].get("block") == name]
    assert len(found) == 1, f"義務清單中 CURRENT-{name} 區塊應恰好 1 筆，實際 {len(found)}"
    return found[0]


def operation_entry_problems(text: str, name: str) -> list[str]:
    # 語意不變量（P0 根源糾正 c7499492820：B 類守衛不得綁死層疊原句，否則合法全文取代必紅）：
    # 只要求「真 Stop Gate 仍指向第 4 節」「靜默固定行仍由唯一本文承載」＋區塊不被掏空；
    # 舊規則復活（forbidden／revived）照舊必紅。層疊句（3.3／第 8～11 點等）不再逐字鎖定。
    # O #1440 c7500008366：短語意記號（只鎖關鍵詞、不鎖整句；允許改寫／合併層疊句）。
    # 合法全文取代若真改了某規則，須在同 PR 更新本清單並走 Gate（AI2／客戶核可）；不得為轉綠而逕自刪記號。
    # 記號／語意樣式／反義樣式／舊規則禁字改由義務清單 fixture 承載（掛在義務 ID 下；客戶 2026-12-08 授權移除固定位元組下限）：
    # `tests/governance_obligations.json` 的 `OB-R-3.3-02`（SILENT）、`OB-R-5.1-02`（EFFORT）。
    # 合法全文取代若真改了某規則，須在同 PR 更新該 fixture 並走 Gate（AI2／客戶核可、G 獨立稽核）；不得為轉綠而逕自刪記號。
    ob = _block_obligation(name)
    requirements = {name: tuple(ob["markers"])}
    semantic = {name: tuple((l, r) for l, r in ob.get("must_regex", ()))}
    antonyms = {name: tuple((l, r) for l, r, _ex in ob.get("must_not_regex", ()))}
    forbidden = {name: tuple(ob.get("must_not_literal", ()))}
    # 引述舊句並明寫其 superseded／不得適用，仍為合法保留。
    # 另增「現行規則」宣告不能靠保留正向 required 字串繞過。
    revived = []
    for sentence in re.split(r"[。\n]", text):
        old_rule = any(old in sentence for old in (
            "調低只標示、不停工", "等待期間不受影響的安全工作照常進行", "能力不足仍先收尾", "途中能力不足先收尾"
        ))
        historical = any(marker in sentence for marker in ("舊", "歷史", "superseded", "不得用於"))
        if old_rule and ("現行規則：" in sentence or not historical):
            revived.append(sentence)
    # 「途中能力不足」與「立即停止」須同句（以 。；換行 為句界）
    clause_problems = []
    if name == "EFFORT":
        n_trigger = text.count("途中能力不足")
        n_paired = len(re.findall(r"途中能力不足[^。；\n]{0,12}立即停止", text))
        if n_trigger == 0 or n_paired != n_trigger:
            clause_problems.append("clause:途中能力不足須與立即停止同句且相鄰（12 字內）")
    sem_missing = [f"semantic-missing:{label}" for label, rx in semantic[name] if not re.search(rx, text)]
    sem_anto = [f"antonym:{label}" for label, rx in antonyms[name] if re.search(rx, text)]
    return ([f"missing:{s}" for s in requirements[name] if s not in text] + clause_problems + sem_missing + sem_anto
            + [f"revived:{s}" for s in forbidden[name] if s in text]
            + revived)


def test_operation_entries_and_mutants():
    rules = _read("PROJECT_RULES.md")
    for name in ("SILENT", "EFFORT"):
        block = current_block(rules, name)
        assert operation_entry_problems(block, name) == []
    silent = current_block(rules, "SILENT")
    effort = current_block(rules, "EFFORT")
    for mutant in (silent + "3.3 完全取代 3.1／3.2",
                   silent + "允許回報 CI 等待進度",
                   silent.replace("固定行處置（唯一本文", "固定行說明"),  # 唯一本文承載被拿掉
                   silent[:200],  # 區塊被掏空
                   ):
        assert operation_entry_problems(mutant, "SILENT")
    # 合法全文取代：層疊句改寫成單一定義（仍保有不變量）不得誤紅
    merged = silent.replace("收緊而不取代 3.1／3.2", "統一定義").replace("3.2 第 3 點格式", "固定格式")
    assert operation_entry_problems(merged, "SILENT") == []
    assert operation_entry_problems(
        effort + "歷史引文『等待期間不受影響的安全工作照常進行』已 superseded，不作現行。", "EFFORT"
    ) == []
    assert operation_entry_problems(effort[:200], "EFFORT")  # 區塊被掏空
    # M2 反義突變（G c7499945209）：與 DEC-2026-12-07-01 相反的意思不得全綠
    for mutant in (effort.replace("**只停受影響角色／任務**", "**全線停止**"),
                   effort.replace("只停受影響角色／任務", "所有角色一律停工"),
                   effort.replace("**能力足夠靜默續行**，不因高於最低需求而強制降級停工；可建議降級，", "**能力足夠即強制降級**；"),
                   effort.replace("可建議降級", "必須降級"),
                   effort.replace("不因高於最低需求而強制降級停工", "高於最低需求即強制降級")):
        assert operation_entry_problems(mutant, "EFFORT"), mutant[-80:]
    # 正控：合併層疊句、改寫非記號措辭但記號與語意仍在 → 不誤紅（合法全文取代）
    reworded = (effort.replace("先依第 8 點判斷完整階段／風險變化 Gate，依第 9 點及第 10 點矩陣評估最低足夠配置；", "先判斷完整階段／風險變化並評估最低足夠配置；")
                      .replace("；第 10 點為 Model × Effort 本體，第 11 點 Hard-Stop 同向收緊、不取代", ""))
    assert reworded != effort and operation_entry_problems(reworded, "EFFORT") == [], operation_entry_problems(reworded, "EFFORT")
    for mutant in (effort.replace("只停受影響角色／任務", "Gate 後仍可工作"),
                   effort + "調低不停工。",
                   effort + "降級亦停手。",
                   effort + "送出後全面停手。",
                   effort + "任一需變更，升級或降級皆在下一完整階段停手。",
                   effort + "為省 token 降低必要 High",
                   effort + "現行規則：調低只標示、不停工。",
                   effort + "調低只標示、不停工。",
                   effort + "現行規則：等待期間不受影響的安全工作照常進行。",
                   effort + "現行規則：能力不足仍先收尾。",
                   effort + "現行規則：途中能力不足先收尾。"):
        assert operation_entry_problems(mutant, "EFFORT")
    with pytest.raises(AssertionError):
        current_block(rules + "<!-- CURRENT-SILENT-BEGIN -->", "SILENT")


def test_operation_entries_o_semantic_mutants_and_marker_deletion():
    """O #1440 c7500008366：13 組語意突變與逐記號刪除，皆須紅；基準與合併改寫須綠。"""
    rules = _read("PROJECT_RULES.md")
    silent, effort = current_block(rules, "SILENT"), current_block(rules, "EFFORT")
    assert operation_entry_problems(silent, "SILENT") == [] and operation_entry_problems(effort, "EFFORT") == []
    cases = [
        ("SILENT", silent.replace("三類", "任意類")),
        ("SILENT", silent.replace("主動出聲僅三類", "輸出三類與其他任意內容")),  # R2
        ("EFFORT", effort.replace("真 Stop Gate 依第 4 節立即停止", "真 Stop Gate 可忽略")),  # R1
        ("EFFORT", effort.replace("真 Stop Gate 依第 4 節立即停止", "真 Stop Gate 依第 4 節可延後停止")),  # R1
        ("EFFORT", effort + "高於最低需求即強制降級停工。"),  # R3：不再有「停工」後綴豁免
        ("SILENT", silent.replace("平台不強制時一個字也不輸出", "平台不強制時可輸出任何內容")),
        ("SILENT", silent.replace("靜默巡航中。", "（空）")),
        ("SILENT", silent.replace("真 blocker 先向 AI2（總管2）上報", "真 blocker 直接問客戶")),
        ("SILENT", silent.replace("每批最多 3 項", "每批項數不限")),
        ("EFFORT", effort.replace("能力足夠靜默續行", "隨時停工")),
        ("EFFORT", effort.replace("只停受影響角色／任務", "全線停止")),
        ("EFFORT", effort.replace("必要 High correctness 驗證不得降級", "必要 High correctness 驗證可降級")),
        ("EFFORT", effort.replace("途中能力不足依第 9 點立即停止", "途中能力不足可續作")),
        ("EFFORT", effort.replace("不降任何 Gate", "可降 Gate")),
        ("EFFORT", effort.replace("已切換／可以開始", "任何時候")),
        ("EFFORT", "固定行處置（唯一本文 第 4 節 Gate " + "填充" * 700),  # 只留錨點詞＋填充至下限
        ("EFFORT", effort.replace("途中能力不足依第 9 點立即停止", "途中能力不足；依第 9 點立即停止")),  # 不同句
    ]
    assert len(cases) == 17
    for name, mutant in cases:
        assert operation_entry_problems(mutant, name), (name, mutant[:60])
    markers = {
        "SILENT": ("主動出聲僅三類", "固定行處置（唯一本文", "靜默巡航中。", "一個字也不輸出", "每批最多 3 項", "向 AI2（總管2）上報", "方案B已核；非受保護失效副本"),
        "EFFORT": ("能力足夠靜默續行", "只停受影響角色／任務", "必要 High correctness 驗證不得降級", "已切換／可以開始", "立即停止", "第 4 節", "不降任何 Gate"),
    }
    for name, base in (("SILENT", silent), ("EFFORT", effort)):
        for m in markers[name]:
            assert m in base, (name, m)
            assert operation_entry_problems(base.replace(m, ""), name), f"刪除記號「{m}」未轉紅"
    merged = silent.replace("收緊而不取代 3.1／3.2", "統一定義").replace("3.2 第 3 點格式", "固定格式")
    assert operation_entry_problems(merged, "SILENT") == []


def wireframe_index_problems(text: str) -> list[str]:
    """輸入為 PROJECT_RULES 全文去除劃線段後的現行文字（語意不變量，不依賴 0.4／0.5／13.6／第 14 節標題）。"""
    required = ("Stage 1 最小切片線框基準已核准", "DEC-2026-11-14-06",
                "U／D／L 線框基準已核准", "DEC-2026-11-14-04", "S2-T0 採 B 暫緩")
    bad = ("💼 尚無核准線框", "🔍 尚無核准線框")
    return [s for s in required if s not in text] + [s for s in bad if s in text]


def test_wireframe_index_tracks_approved_decisions_with_negative_controls():
    index = strip_struck(_read("PROJECT_RULES.md"))
    assert wireframe_index_problems(index) == []
    for approved, stale in (("Stage 1 最小切片線框基準已核准", "💼 尚無核准線框"),
                            ("U／D／L 線框基準已核准", "🔍 尚無核准線框")):
        assert wireframe_index_problems(index.replace(approved, stale))
    # 舊「尚無核准線框」不得在現行文字復活（任何位置；不綁章節標題）
    assert wireframe_index_problems(index + "\n💼 尚無核准線框")
    assert wireframe_index_problems(index + "\n🔍 尚無核准線框")
    # 兩個核准裁示必須仍被現行文字引用（刪光引用即紅）
    for dec in ("DEC-2026-11-14-04", "DEC-2026-11-14-06"):
        assert wireframe_index_problems(index.replace(dec, "DEC-X"))
    # 正式裁示存在，防止只新增自說自話的入口。
    decisions = _read("docs/DECISIONS.md")
    for decision in ("DEC-2026-11-14-04", "DEC-2026-11-14-06"):
        assert f"### {decision}｜" in decisions


def nav_target_problems(text: str) -> list[str]:
    required = ("S1", "頁首", "五格")
    return [s for s in required if s not in text] + (["bottom revived"] if "現行手機採底部" in text else [])


def test_mobile_navigation_current_targets_reject_old_bottom_rule():
    architecture = _read("docs/v2/80_new_ui2_architecture_proposal.md")
    # 只檢查兩處現行設計目標；§17 舊版實作與 §18 歷史敘事保留。
    targets = [line for line in architecture.splitlines() if line.startswith(("  shell/", "| mobile navigation |"))]
    assert len(targets) == 2
    for line in targets:
        assert nav_target_problems(line) == []
        assert nav_target_problems(line.replace("頁首", "底部").replace("S1", "舊版"))
    assert "DEC-2026-11-07-02" in architecture
    assert 'TOP_KEY = "uv3-top-nav"' in _read("ui_v3/shell/nav.py")  # 既有 Shell／Visual 守衛另驗行為。


def chip_current_problems(text: str) -> list[str]:
    """B5：要求與禁用句讀自義務清單 OB-R-13.6-90（tests/governance_obligations.json）。"""
    ob = next(o for o in json.loads(_OBLIGATIONS_JSON.read_text("utf-8"))["file_obligations"] if o["id"] == "OB-R-13.6-90")
    return [s for s in ob["required"] if s not in text] + (["historical rule revived"] if any(m in text for m in ob["must_not"]) else [])


def test_market_current_chip_pointer_rejects_merged_chip_mutant():
    doc = _read("docs/v2/81_new_ui2_wireframe_01_market.md")
    header = doc.split("- **狀態**", 1)[0]
    assert chip_current_problems(header) == []
    assert chip_current_problems(header.replace("採 C：兩個獨立欄位、各一枚", "採 B：共用一枚"))
    assert chip_current_problems(header.replace("不再是目前 New UI2 首屏的執行判準", "仍是目前 New UI2 首屏的執行判準"))
    assert chip_current_problems(header.replace("基準日移到 Primary 圖旁的純文字揭露行", "基準日保留 chip"))
    # 負向斷言：舊判準不得復活；不再要求保留歷史字串「共用一枚 chip」（P0 根源糾正）。
    assert "仍是目前 New UI2 首屏的執行判準" not in header
    assert chip_current_problems(header + "仍是目前 New UI2 首屏的執行判準")


# ---------------------------------------------------------------- 2026-12-06 靜默固定行單一本文回歸（DEDUP-RULES-2 第 5 批）
_STRIKE = re.compile(r"~~.*?~~", re.S)
_FIXED_LINE_RE = re.compile(r"[只僅]輸出(?:這|那|固定)?一行|固定一行|靜默巡航中")
_CURRENT_AUTHORITY = "固定行處置（唯一本文"


def _strip_current_and_strikes(text: str) -> str:
    begin, end = "<!-- CURRENT-SILENT-BEGIN -->", "<!-- CURRENT-SILENT-END -->"
    assert begin in text and end in text, "CURRENT-SILENT 標記缺失"
    assert text.count("~~") % 2 == 0, "劃線 ~~ 不成對（會吞掉後文造成假綠）"
    outside = text.split(begin, 1)[0] + text.split(end, 1)[1]
    return _STRIKE.sub("", outside)


def silent_fixed_line_problems(rules: str, others: tuple[str, ...] = ()) -> list[str]:
    """固定行處置只准寫在 CURRENT-SILENT 區塊；其他位置（劃線歷史除外）不得再有同義主動規則，
    且 CURRENT 區塊內「固定行處置（唯一本文」恰 1 次（不得有第二權威）。others＝CLAUDE.md、HANDOFF 等不含 CURRENT 標記的檔。"""
    begin, end = "<!-- CURRENT-SILENT-BEGIN -->", "<!-- CURRENT-SILENT-END -->"
    problems = [f"outside-current:{m}" for m in _FIXED_LINE_RE.findall(_strip_current_and_strikes(rules))]
    block = rules.split(begin, 1)[1].split(end, 1)[0]
    if block.count(_CURRENT_AUTHORITY) != 1:
        problems.append(f"current-authority-count:{block.count(_CURRENT_AUTHORITY)}")
    for t in others:
        assert t.count("~~") % 2 == 0, "劃線 ~~ 不成對"
        stripped = _STRIKE.sub("", t)
        problems += [f"other:{m}" for m in _FIXED_LINE_RE.findall(stripped)]
    return problems


def section17_chat_output_problems(rules: str) -> list[str]:
    """第 17 節不得再要求在客戶聊天「回應開頭明示」版本／固定極簡回報格式（劃線歷史除外）。"""
    assert rules.count("~~") % 2 == 0, "劃線 ~~ 不成對"
    start = rules.index("## 第 17 節｜")
    nxt = rules.find("\n## ", start + 1)
    section = _STRIKE.sub("", rules[start:nxt if nxt != -1 else len(rules)])
    return [f"sec17:{p}" for p in ("回應開頭明示", "固定極簡回報格式") if p in section]


def test_silent_fixed_line_single_authority_and_sec17_with_negative_controls():
    rules = _read("PROJECT_RULES.md")
    others = (_read("CLAUDE.md"), _read("docs/HANDOFF.md"))
    assert silent_fixed_line_problems(rules, others) == []
    assert section17_chat_output_problems(rules) == []
    # 負控：非 CURRENT 位置新增未劃線的舊句型／同義句須紅
    for extra in ("回合結束時同樣只輸出這一行。", "平台要求時只輸出固定一行。", "3.1 第 2 點固定一行「靜默巡航中。」照舊有效。", "平台要求時僅輸出固定一行。", "只輸出一行「靜默巡航中。」", "是被動輸出，仍只輸出那一行。"):
        assert silent_fixed_line_problems(rules + "\n- " + extra + "\n")
        assert silent_fixed_line_problems(rules, (others[0] + "\n- " + extra, others[1]))
    # 負控：不成對 ~~ 須紅（不得被吞成假綠）
    with pytest.raises(AssertionError):
        silent_fixed_line_problems(rules + "\n~~孤立劃線\n只輸出這一行\n")
    # 負控：標記缺失須明確失敗，不是 IndexError
    with pytest.raises(AssertionError):
        silent_fixed_line_problems("沒有標記的文字")
    # 負控：CURRENT 內出現第二個權威須紅
    two = rules.replace("<!-- CURRENT-SILENT-END -->", _CURRENT_AUTHORITY + "<!-- CURRENT-SILENT-END -->", 1)
    assert silent_fixed_line_problems(two)
    # 負控：第 17 節恢復未劃線的舊要求須紅
    # GPT c7548171648 取代 §17 第 2 點後，錨點改指新句開頭；強度不變（加回「回應開頭明示」須紅）
    _s17_anchor = "2. 接續與執行中的增量核證："
    assert rules.count(_s17_anchor) == 1 and "CURRENT" in rules.split(_s17_anchor, 1)[1].split("\n", 1)[0]
    mutant = rules.replace(_s17_anchor, _s17_anchor + "**回應開頭明示讀取版本與 `main`／PR `head_sha`**；")
    assert mutant != rules and section17_chat_output_problems(mutant)
    mutant2 = rules.replace("6. 總管每輪必列**立即／條件式／暫不接續**角色；角色分配", "6. 總管每輪必列**立即／條件式／暫不接續**角色；固定極簡回報格式（首行燈號＋讀取版本＋`main` SHA；①～⑤＋接續通知）；角色分配")
    assert mutant2 != rules and section17_chat_output_problems(mutant2)


# ---------------------------------------------------------------- 2026-12-10 反證兩義分名（GPT c7579910103；docs/v2/75 §10）
_FALSIFICATION_REQUIRED = (
    "「最大反證／失效條件」＝未來何種可觀測事實會推翻本判讀",
    "「窗內反面證據」＝已核搜索窗內是否找到與判讀相反的證據",
    "不可替代前者",
    "找不到不等於沒有、不代表有效",
    "未搜索、窗不明或證據不足不可稱「未找到」",
    "`docs/v2/67` §8.7",
)


def falsification_two_senses_problems(text: str) -> list[str]:
    return [s for s in _FALSIFICATION_REQUIRED if s not in text]


def test_onebrain_falsification_two_senses_named_and_mutation_red():
    doc = _read("docs/v2/75_onebrain_ai_architecture.md")
    assert falsification_two_senses_problems(doc) == []
    for needle in _FALSIFICATION_REQUIRED:      # 刪任一句／任一關鍵片段都必須轉紅
        assert falsification_two_senses_problems(doc.replace(needle, "", 1)), needle
    assert falsification_two_senses_problems(doc.replace("不可替代前者", "可替代前者"))


# --- Cloud 入口設定現況（本人截圖：原 Old UI 設定已改為 Preview 入口 ui_v3/app_preview.py）----------
_CLOUD_ENTRY_RULES_REQUIRED = (
    "目前 Cloud 已設定新版 Preview 入口，證據範圍及未驗項見 §0.4 CURRENT (4)。",
    "不得新增新舊 UI 切換器、不得公開已停用 Old UI 或新增暴露 ui_v2。",
    "設定入口不等於驗收完成，不因此改動正式 URL、OAuth 或回滾能力。",
)
_CLOUD_ENTRY_HANDOFF_REQUIRED = (
    "已由本人截圖確認改為 Preview 入口 `ui_v3/app_preview.py`",
    "部署 SHA／runtime／分享範圍 NV",
    "入口設定≠驗收",
)
_CLOUD_ENTRY_STALE = ("現況推定為 Old UI", "客戶已設定（沿用）")


def cloud_entry_problems(rules: str, handoff: str) -> list[str]:
    out = [f"RULES 缺：{n}" for n in _CLOUD_ENTRY_RULES_REQUIRED if n not in rules]
    out += [f"HANDOFF 缺：{n}" for n in _CLOUD_ENTRY_HANDOFF_REQUIRED if n not in handoff]
    out += [f"殘留舊推定：{n}" for n in _CLOUD_ENTRY_STALE if n in rules or n in handoff]
    return out


def test_cloud_entry_not_presumed_old_ui_and_mutation_red():
    rules, handoff = _read("PROJECT_RULES.md"), _read("docs/HANDOFF.md")
    assert cloud_entry_problems(rules, handoff) == []
    for needle in _CLOUD_ENTRY_RULES_REQUIRED:      # 刪任一句必須轉紅
        assert cloud_entry_problems(rules.replace(needle, "", 1), handoff), needle
    for needle in _CLOUD_ENTRY_HANDOFF_REQUIRED:
        assert cloud_entry_problems(rules, handoff.replace(needle, "", 1)), needle
    assert cloud_entry_problems(rules + "現況推定為 Old UI", handoff)       # 回寫舊推定必須轉紅
    assert cloud_entry_problems(rules, handoff + "客戶已設定（沿用）")

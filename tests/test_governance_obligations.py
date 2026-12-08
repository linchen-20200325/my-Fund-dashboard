# -*- coding: utf-8 -*-
"""治理文件「義務完整性」守衛（客戶 2026-12-08 授權：以等強或更強的義務驗證，取代固定容量／字數／行數／引用數／原文保留比例）。

三層，且每條斷言都有負控（刪義務、改反義、搬到兩處、改原件，都必須轉紅）：

① 義務清單（`tests/governance_obligations.json`；08 CODE，不是台帳）
   每筆義務 ID → 唯一權威位置（檔案＋標題錨點或 CURRENT 區塊）＋語意判定（markers／must_regex／must_not_*）。
   斷言：每個 ID 恰好解析到一個權威位置、該處含判定語意、反義樣式不出現、unique 定義句在權威語料中只出現一次（不得在第二處重複定義）。
   `structure`：每個標題錨點恰好一個；標明 `must_state_obligation` 的節，非劃線本文仍須含義務語氣（防掏空成空殼）。
② 受保護逐字原件以 hash／位元組鎖：凍結契約檔（`protected_files`）、`docs/DECISIONS.md` 既有裁示列（`tests/decisions_block_hashes.json`；只增不改）。
   CLAUDE.md 受保護原文與 CONSTITUTION 存檔由既有守衛（`test_client_verbatim_blocks_unchanged`、`test_constitution_archive_integrity`）鎖。
③ B3 語意標記／B5 保留掛在義務 ID 下（`OB-R-3.3-02`、`OB-R-5.1-02`；`test_canonical_rule_consistency.py` 讀同一份 fixture）。

⚠️ 誠實限制：義務清單是人工策展的最小判定集合，不等於逐句鎖定；清單外的敘述被改寫不會紅。
   合法全文取代必須在**同一 PR**更新本 fixture（新增／改寫／移除義務），並經 G 獨立稽核與 AI2／客戶 Gate；不得為轉綠而刪判定句。
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = json.loads((Path(__file__).resolve().parent / "governance_obligations.json").read_text("utf-8"))
DEC_HASHES = json.loads((Path(__file__).resolve().parent / "decisions_block_hashes.json").read_text("utf-8"))
CORPUS = tuple(FIXTURE["authority_corpus"])
ID_RE = re.compile(r"^OB-[RABC]-[^\s]+-\d{2}$")
FORCE = re.compile(r"不得|禁止|嚴禁|必須|一律|唯一|永遠|只能|不准|不可|不構成|不等於|不能|嚴格|須先|須經")
_HOW = ("合法修訂：在同一 PR 更新 `tests/governance_obligations.json`（義務清單，ID 不重用）並走 Gate（AI2／客戶核可、G 獨立稽核）；"
        "⛔ 不得為轉綠而刪判定句或放寬樣式。")


# ───────────────────────── 解析 ─────────────────────────
def strip_struck(text: str) -> str:
    return re.sub(r"~~.*?~~", "", text, flags=re.S)


def _heads(lines: list[str]) -> list[tuple[int, int]]:
    out, fence = [], False
    for i, line in enumerate(lines):
        if line.startswith("```"):
            fence = not fence
        m = re.match(r"^(#{2,4}) ", line)
        if m and not fence:
            out.append((i, len(m.group(1))))
    return out


def _prefix_re(prefix: str) -> re.Pattern:
    # 前綴以字母數字或 . - 結尾時要求詞界（「之 1」不得吃到「之 10」）；以空白／標點結尾者本身已是界
    tail = r"(?![0-9A-Za-z.\-])" if re.match(r"[0-9A-Za-z.\-]", prefix[-1]) else ""
    return re.compile(re.escape(prefix) + tail)


def find_headings(text: str, prefix: str) -> list[int]:
    lines = text.split("\n")
    rx = _prefix_re(prefix)
    return [i for i, _ in _heads(lines) if rx.match(lines[i])]


def section_text(text: str, prefix: str, own_only: bool = False) -> str | None:
    """標題 prefix 恰好 1 個才回內容（含子節；own_only＝只到下一個任何標題），否則 None。劃線文字不計。"""
    hs = find_headings(text, prefix)
    if len(hs) != 1:
        return None
    lines = text.split("\n")
    heads = _heads(lines)
    i = hs[0]
    lv = dict(heads)[i]
    if own_only:
        end = next((j for j, _ in heads if j > i), len(lines))
    else:
        end = next((j for j, l2 in heads if j > i and l2 <= lv), len(lines))
    return strip_struck("\n".join(lines[i:end]))


def block_text(text: str, name: str) -> str | None:
    b, e = f"<!-- CURRENT-{name}-BEGIN -->", f"<!-- CURRENT-{name}-END -->"
    if text.count(b) != 1 or text.count(e) != 1:
        return None
    return strip_struck(text.split(b, 1)[1].split(e, 1)[0])


# ───────────────────────── 判定 ─────────────────────────
def obligation_problems(ob: dict, texts: dict[str, str]) -> list[str]:
    oid, loc = ob["id"], ob["locator"]
    text = texts.get(ob["file"])
    if text is None:
        return [f"{oid}: 權威檔 {ob['file']} 不存在"]
    if "heading" in loc:
        body = section_text(text, loc["heading"])
        where = f"標題「{loc['heading']}」"
    else:
        body = block_text(text, loc["block"])
        where = f"CURRENT-{loc['block']} 區塊"
    if body is None:
        return [f"{oid}: {where} 在 {ob['file']} 中找不到或不是恰好 1 個（義務未落到唯一權威位置）"]
    problems = [f"{oid}: {where} 缺判定語意「{m}」" for m in ob["markers"] if m not in body]
    problems += [f"{oid}: {where} 缺語意樣式「{l}」" for l, rx in ob.get("must_regex", ()) if not re.search(rx, body)]
    problems += [f"{oid}: {where} 出現反義樣式「{item[0]}」" for item in ob.get("must_not_regex", ()) if re.search(item[1], body)]
    problems += [f"{oid}: {where} 出現已撤銷的舊規則字樣「{s}」" for s in ob.get("must_not_literal", ()) if s in body]
    for m in ob.get("unique", ()):
        n = sum(strip_struck(texts[f]).count(m) for f in CORPUS if f in texts)
        if n != 1:
            problems.append(f"{oid}: 定義句「{m}」在權威語料中出現 {n} 次（須恰好 1 次，不得在第二處重複定義）")
    return problems


def structure_problems(texts: dict[str, str]) -> list[str]:
    text = texts["PROJECT_RULES.md"]
    problems = []
    for item in FIXTURE["structure"]:
        key = item["heading"]
        n = len(find_headings(text, key))
        if n != 1:
            problems.append(f"structure: 標題「{key}」應恰好 1 個，實際 {n}")
            continue
        if item["must_state_obligation"]:
            body = "\n".join((section_text(text, key, own_only=True) or "").split("\n")[1:])   # 不含標題行本身
            if not FORCE.search(body):
                problems.append(f"structure: 「{key}」節本文已不含任何義務語氣（疑被掏空）")
    return problems


def hash_problems(read) -> list[str]:
    """`read(path)` 回 bytes 或 None。凍結檔 sha256 全等；DECISIONS 既有裁示列逐筆 hash 全等（只增不改不刪）。"""
    problems = []
    for path, want in FIXTURE["protected_files"].items():
        data = read(path)
        if data is None:
            problems.append(f"protected: {path} 不存在")
        elif hashlib.sha256(data).hexdigest() != want:
            problems.append(f"protected: {path} 的 sha256 與凍結時不同（受保護原件不得改）")
    raw = read("docs/DECISIONS.md")
    if raw is None:
        return problems + ["protected: docs/DECISIONS.md 不存在"]
    blocks = decision_blocks(raw.decode("utf-8"))
    for did, want in DEC_HASHES.items():
        if did not in blocks:
            problems.append(f"decisions: 既有裁示 {did} 不見了（DECISIONS 只增不刪）")
        elif blocks[did] != want:
            problems.append(f"decisions: 既有裁示 {did} 的內容被改（DECISIONS 只增不改）")
    return problems


def decision_blocks(text: str) -> dict[str, str]:
    blocks, cur, buf = {}, None, []

    def flush():
        if cur:
            blocks[cur] = hashlib.sha256("\n".join(buf).rstrip("\n").encode()).hexdigest()[:16]
    for line in text.split("\n"):
        m = re.match(r"### (DEC-\d{4}-\d{2}-\d{2}-\d+)", line)
        if m or re.match(r"#{1,3} ", line):
            flush()
            cur, buf = (m.group(1) if m else None), ([line] if m else [])
        elif cur:
            buf.append(line)
    flush()
    return blocks


def _texts() -> dict[str, str]:
    return {f: (ROOT / f).read_text("utf-8") for f in CORPUS}


def _read(path: str):
    p = ROOT / path
    return p.read_bytes() if p.is_file() else None


# ───────────────────────── 基準：現行檔全綠 ─────────────────────────
def test_fixture_is_well_formed():
    ids = [o["id"] for o in FIXTURE["obligations"]]
    assert len(ids) == len(set(ids)), "義務 ID 重複"
    assert all(ID_RE.match(i) for i in ids), [i for i in ids if not ID_RE.match(i)]
    for o in FIXTURE["obligations"]:
        assert o["markers"], f"{o['id']} 沒有判定語意"
        assert o["file"] in CORPUS
        assert ("heading" in o["locator"]) != ("block" in o["locator"])
        for item in o.get("must_not_regex", ()):
            assert re.search(item[1], item[2]), f"{o['id']} 反義樣式「{item[0]}」的範例不符合自己的樣式"
    assert set(FIXTURE["protected_files"]) and DEC_HASHES


def test_every_obligation_resolves_to_exactly_one_authority_location_with_its_semantics():
    texts = _texts()
    problems = [p for o in FIXTURE["obligations"] for p in obligation_problems(o, texts)]
    assert not problems, "義務完整性未過：\n" + "\n".join(problems) + "\n" + _HOW


def test_structure_headings_are_unique_and_not_hollowed():
    problems = structure_problems(_texts())
    assert not problems, "\n".join(problems) + "\n" + _HOW


def test_protected_originals_are_byte_locked():
    problems = hash_problems(_read)
    assert not problems, "\n".join(problems) + "\n" + _HOW


# ───────────────────────── 負控 ─────────────────────────
def _mutate_in_section(texts: dict, ob: dict, fn) -> dict:
    """在義務所在區段內套用 fn(section_text)->new_section_text，其餘不動。"""
    out = dict(texts)
    t = texts[ob["file"]]
    loc = ob["locator"]
    if "heading" in loc:
        hs = find_headings(t, loc["heading"])
        lines = t.split("\n")
        heads = _heads(lines)
        i, lv = hs[0], dict(heads)[hs[0]]
        end = next((j for j, l2 in heads if j > i and l2 <= lv), len(lines))
        seg = "\n".join(lines[i:end])
        out[ob["file"]] = "\n".join(lines[:i] + fn(seg).split("\n") + lines[end:])
    else:
        b, e = f"<!-- CURRENT-{loc['block']}-BEGIN -->", f"<!-- CURRENT-{loc['block']}-END -->"
        pre, rest = t.split(b, 1)
        seg, post = rest.split(e, 1)
        out[ob["file"]] = pre + b + fn(seg) + e + post
    return out


_OPP = (("不得", "可以"), ("禁止", "允許"), ("必須", "不必"), ("嚴禁", "可以"), ("一律", "可選"), ("唯一", "任一"),
        ("不構成", "構成"), ("不能", "可以"), ("不准", "可以"), ("不可", "可以"), ("不等於", "等於"), ("不是", "就是"))
OBLIGATIONS = FIXTURE["obligations"]


@pytest.mark.parametrize("ob", OBLIGATIONS, ids=[o["id"] for o in OBLIGATIONS])
def test_obligation_negative_controls(ob):
    texts = _texts()
    assert obligation_problems(ob, texts) == []

    # 1) 刪義務：逐一刪掉每個判定語意 → 必紅
    for m in ob["markers"]:
        mutated = _mutate_in_section(texts, ob, lambda seg, m=m: seg.replace(m, ""))
        assert any("缺判定語意" in p and m in p for p in obligation_problems(ob, mutated)), (ob["id"], m)

    # 2) 改反義：把判定語意裡的義務詞換成相反詞 → 必紅（含義務詞的標記才測）
    flipped = 0
    for m in ob["markers"]:
        for a, b in _OPP:
            if a in m:
                mutated = _mutate_in_section(texts, ob, lambda seg, m=m, a=a, b=b: seg.replace(m, m.replace(a, b, 1)))
                assert obligation_problems(ob, mutated), (ob["id"], m, a)
                flipped += 1
                break
    for item in ob.get("must_not_regex", ()):
        mutated = _mutate_in_section(texts, ob, lambda seg, ex=item[2]: seg + "\n" + ex)
        assert any(item[0] in p for p in obligation_problems(ob, mutated)), (ob["id"], item[0])
    for s in ob.get("must_not_literal", ()):
        mutated = _mutate_in_section(texts, ob, lambda seg, s=s: seg + "\n" + s)
        assert any(s in p for p in obligation_problems(ob, mutated)), (ob["id"], s)
    for l, rx in ob.get("must_regex", ()):
        probe = re.search(rx, _section_of(ob, texts))
        assert probe, (ob["id"], l)
        mutated = _mutate_in_section(texts, ob, lambda seg, rx=rx: re.sub(rx, "", seg))
        assert any(l in p for p in obligation_problems(ob, mutated)), (ob["id"], l)

    # 3) 搬到兩處：權威位置重複（再出現一個同標題／同區塊）→ 必紅
    loc = ob["locator"]
    dup = dict(texts)
    if "heading" in loc:
        line = texts[ob["file"]].split("\n")[find_headings(texts[ob["file"]], loc["heading"])[0]]
        dup[ob["file"]] = texts[ob["file"]] + "\n" + line + "\n（第二處）\n"
    else:
        b, e = f"<!-- CURRENT-{loc['block']}-BEGIN -->", f"<!-- CURRENT-{loc['block']}-END -->"
        dup[ob["file"]] = texts[ob["file"]] + f"\n{b}\n（第二處）\n{e}\n"
    assert any("不是恰好 1 個" in p for p in obligation_problems(ob, dup)), ob["id"]

    # 3b) unique 定義句被複製到第二處（同檔別處或他檔）→ 必紅
    for m in ob.get("unique", ()):
        other = dict(texts)
        other["docs/HANDOFF.md"] = texts["docs/HANDOFF.md"] + "\n" + m + "\n"
        assert any("權威語料中出現" in p and m in p for p in obligation_problems(ob, other)), (ob["id"], m)

    # 4) 義務位置消失（標題改名／區塊標記被刪）→ 必紅
    gone = dict(texts)
    if "heading" in loc:
        gone[ob["file"]] = texts[ob["file"]].replace(loc["heading"], loc["heading"] + "（改名）X", 1) if False else \
            texts[ob["file"]].replace(loc["heading"], "（已移除）" + loc["heading"].lstrip("# "), 1)
    else:
        gone[ob["file"]] = texts[ob["file"]].replace(f"<!-- CURRENT-{loc['block']}-BEGIN -->", "", 1)
    assert any("找不到" in p for p in obligation_problems(ob, gone)), ob["id"]


def _section_of(ob, texts):
    loc = ob["locator"]
    t = texts[ob["file"]]
    return section_text(t, loc["heading"]) if "heading" in loc else block_text(t, loc["block"])


def test_whole_section_replaced_by_a_stub_turns_red():
    """整節被換成不含判定語意的空殼（標題還在）→ 義務清單必紅（取代舊「標題在就過」的缺口）。"""
    texts = _texts()
    for ob in OBLIGATIONS:
        mutated = _mutate_in_section(texts, ob, lambda seg: seg.split("\n")[0] + "\n（略）")
        assert obligation_problems(ob, mutated), ob["id"]


@pytest.mark.parametrize("item", [s for s in FIXTURE["structure"] if s["must_state_obligation"]],
                         ids=[s["heading"] for s in FIXTURE["structure"] if s["must_state_obligation"]])
def test_structure_negative_controls(item):
    texts = _texts()
    key = item["heading"]
    # 掏空：本文換成不含義務語氣的空殼 → 紅
    lines = texts["PROJECT_RULES.md"].split("\n")
    i = find_headings(texts["PROJECT_RULES.md"], key)[0]
    heads = _heads(lines)
    end = next((j for j, _ in heads if j > i), len(lines))
    stub = dict(texts)
    stub["PROJECT_RULES.md"] = "\n".join(lines[:i + 1] + ["（略）"] + lines[end:])
    assert any(key in p for p in structure_problems(stub)), key
    # 標題消失 → 紅
    gone = dict(texts)
    gone["PROJECT_RULES.md"] = texts["PROJECT_RULES.md"].replace(key, "（已移除）", 1)
    assert any(key in p and "實際 0" in p for p in structure_problems(gone)), key
    # 重複標題 → 紅
    dup = dict(texts)
    dup["PROJECT_RULES.md"] = texts["PROJECT_RULES.md"] + "\n" + lines[i] + "\n"
    assert any(key in p and "實際 2" in p for p in structure_problems(dup)), key


def test_structure_allows_legit_rewrite_of_body_wording():
    """正控：節內措辭改寫但義務語氣仍在 → 不誤紅（合法全文取代）。"""
    texts = _texts()
    t = texts["PROJECT_RULES.md"].replace("不得偷改其中一方", "不得私自改動其中任何一方", 1)
    assert t != texts["PROJECT_RULES.md"]
    assert structure_problems({**texts, "PROJECT_RULES.md": t}) == []


# ── 受保護原件的負控 ──
def _fake_read(overrides: dict):
    def read(path):
        if path in overrides:
            return overrides[path]
        return _read(path)
    return read


def test_protected_files_negative_controls():
    assert hash_problems(_read) == []
    for path in FIXTURE["protected_files"]:
        data = _read(path)
        assert hash_problems(_fake_read({path: data + b"\n"})), path          # 改原件（加一行）
        assert hash_problems(_fake_read({path: data[:-1]})), path             # 改原件（少一位元組）
        assert hash_problems(_fake_read({path: None})), path                  # 刪原件
        assert hash_problems(_fake_read({path: data.replace(b"\xe7", b"\xe8", 1)})) or b"\xe7" not in data, path


def test_decisions_are_append_only():
    raw = _read("docs/DECISIONS.md").decode("utf-8")
    assert hash_problems(_read) == []
    some = next(iter(DEC_HASHES))
    changed = raw.replace(f"### {some}", f"### {some}\n（竄改）", 1)
    assert any(some in p and "被改" in p for p in hash_problems(_fake_read({"docs/DECISIONS.md": changed.encode()})))
    removed = re.sub(rf"### {re.escape(some)}.*?(?=\n### |\n## |\Z)", "", raw, count=1, flags=re.S)
    assert any(some in p and "不見了" in p for p in hash_problems(_fake_read({"docs/DECISIONS.md": removed.encode()})))
    appended = raw + "\n### DEC-2099-01-01-01｜新增\n- 新裁示只增不改\n"          # 正控：新增不誤紅
    assert hash_problems(_fake_read({"docs/DECISIONS.md": appended.encode()})) == []


def test_negative_controls_do_not_mutate_inputs():
    texts = _texts()
    before = copy.deepcopy(texts)
    _mutate_in_section(texts, OBLIGATIONS[0], lambda seg: "x")
    assert texts == before

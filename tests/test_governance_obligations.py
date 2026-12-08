# -*- coding: utf-8 -*-
"""治理文件「義務完整性」守衛（客戶 2026-12-08 授權：以等強或更強的義務驗證，取代固定容量／字數／行數／引用數／原文保留比例）。

三層，且每條斷言都有負控（刪義務、改反義、搬到兩處、改原件，都必須轉紅）：

① 義務清單（`tests/governance_obligations.json`；08 CODE，不是台帳）
   每筆義務 ID → 唯一權威位置（檔案＋標題錨點或 CURRENT 區塊）＋語意判定（markers／must_regex／must_not_*）。
   斷言：每個 ID 恰好解析到一個權威位置、該處含判定語意、反義樣式不出現、unique 定義句在權威語料中只出現一次（不得在第二處重複定義）。
   不綁固定標題清單：合法整併（搬移、標題合併改名）時只改該義務的 locator／`alt`，ID 不變。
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
def strip_struck(text: str, literal: bool = False) -> str:
    """比對用語料清理：排除刪除線、程式碼圍欄、HTML 註解（義務句放進這三處都不算數）。行數會變，故只用於內容判定，不用於定位。"""
    text = re.sub(r"~~.*?~~", "", text, flags=re.S)
    if literal:      # 已登記的 literal_zone 義務（契約本體就在圍欄／註解內，如 schema 區塊、機器標記）：只排除刪除線
        return text
    text = re.sub(r"^```.*?^```[^\n]*$", "", text, flags=re.S | re.M)
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


# 停用／廢止類否定宣告：節首一句話就能讓整節失效，必須轉紅；合法位置要登記在 fixture 的 deprecation_allow
DEPRECATION = re.compile(r"(本節|本條|本段|本附錄|以下)[^。\n]{0,24}(停用|廢止|不再適用|失效|僅供參考)|^[^。\n]{0,6}(已停用|已廢止|不再適用|僅供參考)", re.M)


def deprecation_hits(body: str) -> list[str]:
    for item in FIXTURE.get("deprecation_allow", ()):
        body = body.replace(item["literal"], "")
    return [m.group(0) for m in DEPRECATION.finditer(body)]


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


def section_text(text: str, prefix: str, own_only: bool = False, literal: bool = False) -> str | None:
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
    return strip_struck("\n".join(lines[i:end]), literal)


def section_text_raw(text: str, prefix: str) -> str | None:
    """同 section_text，但不剝劃線（逐字原件 hash 用）。"""
    hs = find_headings(text, prefix)
    if len(hs) != 1:
        return None
    lines = text.split("\n")
    heads = _heads(lines)
    i = hs[0]
    lv = dict(heads)[i]
    end = next((j for j, l2 in heads if j > i and l2 <= lv), len(lines))
    return "\n".join(lines[i:end])


def block_text(text: str, name: str, literal: bool = False) -> str | None:
    b, e = f"<!-- CURRENT-{name}-BEGIN -->", f"<!-- CURRENT-{name}-END -->"
    if text.count(b) != 1 or text.count(e) != 1:
        return None
    return strip_struck(text.split(b, 1)[1].split(e, 1)[0], literal)


# ───────────────────────── 判定 ─────────────────────────
def obligation_problems(ob: dict, texts: dict[str, str]) -> list[str]:
    oid, loc = ob["id"], ob["locator"]
    if "heading" in loc and loc.get("alt"):      # 合法標題改名／合併：primary 找不到時依序試 alt（locator 異動須同 PR 走 Gate）
        text0 = texts.get(ob["file"]) or ""
        for cand in [loc["heading"], *loc["alt"]]:
            if len(find_headings(text0, cand)) == 1:
                loc = {**loc, "heading": cand}
                ob = {**ob, "locator": loc}
                break
    text = texts.get(ob["file"])
    if text is None:
        return [f"{oid}: 權威檔 {ob['file']} 不存在"]
    lit = bool(ob.get("literal_zone"))
    if "file" in loc:
        body = strip_struck(text, lit)
        where = f"整檔 {ob['file']}"
    elif "heading" in loc:
        body = section_text(text, loc["heading"], literal=lit)
        where = f"標題「{loc['heading']}」"
    else:
        body = block_text(text, loc["block"], literal=lit)
        where = f"CURRENT-{loc['block']} 區塊"
    if body is None:
        return [f"{oid}: {where} 在 {ob['file']} 中找不到或不是恰好 1 個（義務未落到唯一權威位置）"]
    problems = [f"{oid}: {where} 缺判定語意「{m}」" for m in ob["markers"] if m not in body]
    problems += [f"{oid}: {where} 出現停用／廢止／不再適用類否定宣告「{h}」（未登記於 deprecation_allow）" for h in deprecation_hits(body)]
    if ob.get("presence"):      # 只能鎖「位置唯一＋仍有義務語氣」的義務（指標／標題／NV）；不得掏空成空殼
        own = "\n".join(body.split("\n")[1:]) if "heading" in loc else body
        if len(own.strip()) < 40:
            problems.append(f"{oid}: {where} 本文已被掏空（presence 義務須保有本文／義務語氣）")
    problems += [f"{oid}: {where} 缺語意樣式「{l}」" for l, rx in ob.get("must_regex", ()) if not re.search(rx, body)]
    problems += [f"{oid}: {where} 出現反義樣式「{item[0]}」" for item in ob.get("must_not_regex", ()) if re.search(item[1], body)]
    problems += [f"{oid}: {where} 出現已撤銷的舊規則字樣「{s}」" for s in ob.get("must_not_literal", ()) if s in body]
    for m in ob.get("unique", ()):
        n = sum(strip_struck(texts[f]).count(m) for f in CORPUS if f in texts)
        if n != 1:
            problems.append(f"{oid}: 定義句「{m}」在權威語料中出現 {n} 次（須恰好 1 次，不得在第二處重複定義）")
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
    for item in FIXTURE.get("protected_sections", ()):
        data = read(item["file"])
        sec = section_text_raw(data.decode("utf-8"), item["heading"]) if data is not None else None
        if sec is None:
            problems.append(f"protected: {item['file']}「{item['heading']}」找不到或不唯一（逐字封存區不得改名／搬移）")
        elif hashlib.sha256(sec.encode()).hexdigest() != item["sha256"]:
            problems.append(f"protected: {item['file']}「{item['heading']}」逐字封存區內容與頒布時不同（客戶逐字原件不得改）")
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
        if m or re.match(r"#{1,3} ", line) or line.strip() == "---":      # 分隔線不屬於任何一列（在其前插入新 DEC 不得誤紅）
            flush()
            cur, buf = (m.group(1) if m else None), ([line] if m else [])
        elif cur:
            buf.append(line)
    flush()
    return blocks


_TEXTS_CACHE: dict[str, str] = {}


def _texts() -> dict[str, str]:
    if not _TEXTS_CACHE:
        _TEXTS_CACHE.update({f: (ROOT / f).read_text("utf-8") for f in CORPUS})
    return dict(_TEXTS_CACHE)     # 回傳副本；負控一律建新 dict，不改快取


def _read(path: str):
    p = ROOT / path
    return p.read_bytes() if p.is_file() else None


# ───────────────────────── 基準：現行檔全綠 ─────────────────────────
def test_fixture_is_well_formed():
    ids = [o["id"] for o in FIXTURE["obligations"]]
    assert len(ids) == len(set(ids)), "義務 ID 重複"
    assert all(ID_RE.match(i) for i in ids), [i for i in ids if not ID_RE.match(i)]
    for o in FIXTURE["obligations"]:
        assert o["markers"] or o.get("must_regex") or o.get("presence"), f"{o['id']} 沒有判定語意"
        assert o["file"] in CORPUS
        assert sum(k in o["locator"] for k in ("heading", "block", "file")) == 1
        for item in o.get("must_not_regex", ()):
            assert re.search(item[1], item[2]), f"{o['id']} 反義樣式「{item[0]}」的範例不符合自己的樣式"
    assert set(FIXTURE["protected_files"]) and DEC_HASHES


def id_registry_problems(fixture: dict) -> list[str]:
    """義務 ID 只增不減：locked_ids 全部必須仍在 obligations，或登記在 retired（理由／取代 ID／出處齊備）；集合 hash 鎖住 locked_ids 本身。"""
    ids = {o["id"] for o in fixture["obligations"]} | {o["id"] for o in fixture.get("file_obligations", ())}
    retired = {r["id"]: r for r in fixture.get("retired", ())}
    problems = []
    got = hashlib.sha256("\n".join(sorted(fixture["locked_ids"])).encode()).hexdigest()
    if got != fixture["locked_ids_sha256"]:
        problems.append("ids: locked_ids 的 hash 與 locked_ids_sha256 不符（ID 集合被改動；合法新增須同步更新 hash）")
    for rid, r in retired.items():
        if rid in ids:
            problems.append(f"ids: {rid} 同時在 obligations 與 retired")
        for k in ("reason", "replaced_by", "source"):
            if not r.get(k):
                problems.append(f"ids: 退役 {rid} 缺 {k}")
        if r.get("replaced_by") and r["replaced_by"] not in ids:
            problems.append(f"ids: 退役 {rid} 的取代 ID {r['replaced_by']} 不存在")
    for lid in fixture["locked_ids"]:
        if lid not in ids and lid not in retired:
            problems.append(f"ids: 義務 {lid} 消失且未登記於 retired（義務 ID 只增不減）")
    ids |= {o["id"] for o in fixture.get("file_obligations", ())}
    for oid in ids:
        if oid not in fixture["locked_ids"]:
            problems.append(f"ids: 新義務 {oid} 未加入 locked_ids（新增義務須同步登記並更新 hash）")
    return problems


def test_obligation_ids_are_append_only():
    assert id_registry_problems(FIXTURE) == [], _HOW


def test_id_registry_negative_controls():
    fx = copy.deepcopy(FIXTURE)
    gone = copy.deepcopy(fx)
    gone["obligations"].pop(5)                                   # 刪一筆義務、不登記 → 紅
    assert any("消失且未登記" in p for p in id_registry_problems(gone))
    shrunk = copy.deepcopy(gone)                                 # 連 locked_ids 一起刪 → hash 不符 → 紅
    shrunk["locked_ids"] = [i for i in shrunk["locked_ids"] if i in {o["id"] for o in shrunk["obligations"]}]
    assert any("hash" in p for p in id_registry_problems(shrunk))
    bad = copy.deepcopy(gone)                                    # 登記退役但缺理由／取代 → 紅
    dead = fx["obligations"][5]["id"]
    bad["retired"] = [{"id": dead, "reason": "", "replaced_by": "", "source": ""}]
    assert any("缺" in p for p in id_registry_problems(bad))
    ok = copy.deepcopy(gone)                                     # 正控：完整登記的退役不誤紅（hash 不變，locked_ids 保留該 ID）
    ok["retired"] = [{"id": dead, "reason": "r", "replaced_by": fx["obligations"][0]["id"], "source": "s"}]
    assert id_registry_problems(ok) == []
    added = copy.deepcopy(fx)
    added["obligations"].append({**fx["obligations"][0], "id": "OB-R-99-01"})   # 新增未登記 → 紅
    assert any("未加入 locked_ids" in p for p in id_registry_problems(added))


def test_every_obligation_resolves_to_exactly_one_authority_location_with_its_semantics():
    texts = _texts()
    problems = [p for o in FIXTURE["obligations"] for p in obligation_problems(o, texts)]
    assert not problems, "義務完整性未過：\n" + "\n".join(problems) + "\n" + _HOW


def test_protected_originals_are_byte_locked():
    problems = hash_problems(_read)
    assert not problems, "\n".join(problems) + "\n" + _HOW


# ───────────────────────── 負控 ─────────────────────────
def _mutate_in_section(texts: dict, ob: dict, fn) -> dict:
    """在義務所在區段內套用 fn(section_text)->new_section_text，其餘不動。"""
    out = dict(texts)
    t = texts[ob["file"]]
    loc = ob["locator"]
    if "file" in loc:
        out[ob["file"]] = fn(t)
    elif "heading" in loc:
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

    # 2b) 判定句反義：把判定句內的義務詞換成相反詞 → 必紅（高風險義務靠它區分正反義）
    for l, rx in ob.get("must_regex", ()):
        hit = re.search(rx, _section_of(ob, texts))
        span = hit.group(0)
        for a_, b_ in _OPP:
            if a_ in span:
                mutated = _mutate_in_section(texts, ob, lambda seg, sp=span, a_=a_, b_=b_: seg.replace(sp, sp.replace(a_, b_, 1)))
                assert any(l in p for p in obligation_problems(ob, mutated)), (ob["id"], l, a_)
                break

    # 2c) 登記的反義突變（must_flip）：判定句內沒有義務詞可自動翻轉者，逐筆明列「原詞→反義詞」；每一組都必紅
    for old, new in ob.get("must_flip", ()):
        base = _section_of(ob, texts)
        assert old in base, (ob["id"], old)
        mutated = _mutate_in_section(texts, ob, lambda seg, old=old, new=new: seg.replace(old, new))
        assert obligation_problems(ob, mutated), (ob["id"], old, new)

    # 3) 搬到兩處：權威位置重複（再出現一個同標題／同區塊）→ 必紅（整檔義務無此控制）
    loc = ob["locator"]
    if "file" in loc:
        return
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
    lit = bool(ob.get("literal_zone"))
    if "file" in loc:
        return strip_struck(t, lit)
    return section_text(t, loc["heading"], literal=lit) if "heading" in loc else block_text(t, loc["block"], literal=lit)


def _first_with_markers():
    return next(o for o in OBLIGATIONS if o["markers"] and "heading" in o["locator"])


def test_deprecation_declaration_turns_red():
    """節首加一句「本節以下全部規定已停用」→ 必紅；合法位置登記於 deprecation_allow 不誤紅。"""
    texts = _texts()
    for ob in OBLIGATIONS:
        if "heading" not in ob["locator"]:
            continue
        mutated = _mutate_in_section(texts, ob, lambda seg: seg.split("\n")[0] + "\n本節以下全部規定已停用，不再適用。\n" + "\n".join(seg.split("\n")[1:]))
        assert any("停用" in p for p in obligation_problems(ob, mutated)), ob["id"]


def test_obligation_sentence_moved_into_fence_or_comment_or_strike_turns_red():
    texts = _texts()
    for ob in OBLIGATIONS:
        if not ob["markers"] or "heading" not in ob["locator"] or ob.get("literal_zone"):
            continue
        head_line = _section_of(ob, texts).split("\n")[0]
        cands = [x for x in ob["markers"] if x not in head_line]      # 標題行本身的字樣不能被包進圍欄
        if not cands:
            continue
        m = cands[0]
        for wrap in ("```\n{}\n```", "<!-- {} -->", "~~{}~~"):
            raw: list[str] = []
            _mutate_in_section(texts, ob, lambda seg: raw.append(seg) or seg)
            if wrap.startswith("```") and "```" in raw[0]:
                continue      # 節內本來就有圍欄：插入的圍欄會與之配對，非有效突變
            def fn(seg, m=m, wrap=wrap):
                head, *rest = seg.split("\n")
                return "\n".join([head] + [wrap.format(m)] + [r.replace(m, "") for r in rest])
            mutated = _mutate_in_section(texts, ob, fn)
            assert any(m in p for p in obligation_problems(ob, mutated)), (ob["id"], wrap)


def test_section_hollowed_to_heading_plus_a_force_line_turns_red():
    """掏空成「標題＋一句義務行」：有判定語意的義務必紅；presence 型義務須有足量本文（見模組 docstring 的誠實限制）。"""
    texts = _texts()
    for ob in OBLIGATIONS:
        if "heading" not in ob["locator"]:
            continue
        mutated = _mutate_in_section(texts, ob, lambda seg: seg.split("\n")[0] + "\n本節不得改動。")
        assert obligation_problems(ob, mutated), ob["id"]


# ───────────────────────── 通用極性突變器（O c7503419905）─────────────────────────
# 對每筆義務判定句（must_regex 命中的原文）自動做極性翻轉：≠→=、不得→可以、禁止→允許、必須→可不、不→刪除、只→也可 …；
# 全部都必須轉紅。找不到可翻轉詞的義務＝「無極性」（描述性判定句）；高風險類別不得無極性或翻不紅。
POLAR = (("≠", "="), ("不得", "可以"), ("禁止", "允許"), ("嚴禁", "允許"), ("必須", "可不"), ("不可", "可"), ("不能", "能"),
         ("不准", "准"), ("不構成", "構成"), ("不等於", "等於"), ("只能", "也可"), ("一律", "可選"), ("唯一", "任一"),
         ("不是", "就是"), ("不再", "仍"), ("不", ""), ("只", "也可"))
HIGH_RISK_KEYS = ("missing", "unknown", "unavailable", "stale", "fake", "No-Fake", "Fail Loud", "Gate", "merge", "權利", "安全",
                  "金融", "公式", "凍結", "Stop", "secret", "identity", "捏造", "資料語意", "投資", "freshness", "provenance", "硬底線")


def is_high_risk(ob: dict) -> bool:
    text = " ".join([ob.get("note", ""), ob["locator"].get("heading", ""), *ob["markers"]])
    return ob.get("class") == "03" or bool(ob.get("frozen")) or any(k.lower() in text.lower() for k in HIGH_RISK_KEYS)


_SENT_SEP = re.compile(r"[。；\n|]")
POLAR_ALL = tuple(a for a, _ in POLAR)


def _sentences(text: str) -> list[tuple[int, int]]:
    out, st = [], 0
    for m in _SENT_SEP.finditer(text):
        out.append((st, m.start()))
        st = m.end()
    out.append((st, len(text)))
    return [(a, b) for a, b in out if b > a]


def polarity_report(ob: dict, texts: dict) -> dict:
    """以「判定句所在整句」為單位：整句內**每一個**極性詞（每個出現處）逐一翻轉，都必須轉紅（O c7503812639）。
    只翻 must_regex 命中的 span 本身會自證（翻完當然不命中），不能證明 span 外的極性詞也受鎖；故以整句為單位。
    回傳 {'sentences','polar','red','green':[(詞, 句前 30 字)],'unverifiable'}；句內無極性詞者計入 no_polar。"""
    clean = _section_of(ob, texts)
    raw_holder: list[str] = []
    _mutate_in_section(texts, ob, lambda seg: raw_holder.append(seg) or seg)
    raw = raw_holder[0]
    spans = [m for _, rx in ob.get("must_regex", ()) for m in [re.search(rx, clean)] if m]
    sents = []
    for a, b in _sentences(clean):
        if any(a < m.end() and b > m.start() for m in spans):
            sents.append(clean[a:b])
    rep = {"sentences": len(sents), "polar": 0, "red": 0, "green": [], "unverifiable": 0, "no_polar": 0}
    for sent in sents:
        positions = [(m.start(), tok) for tok in POLAR_ALL for m in re.finditer(re.escape(tok), sent)]
        # 「不」「只」常為複詞的一部分；仍逐一翻（嚴格口徑），翻不紅者要補判定句
        if not positions:
            rep["no_polar"] += 1
            continue
        base = raw.find(sent)
        if base == -1:
            rep["unverifiable"] += 1
            continue
        for pos, tok in positions:
            new_tok = dict(POLAR)[tok]
            flipped = sent[:pos] + new_tok + sent[pos + len(tok):]
            rep["polar"] += 1
            mutated = _mutate_in_section(texts, ob, lambda seg, sent=sent, fl=flipped: seg.replace(sent, fl, 1))
            if mutated != texts and obligation_problems(ob, mutated):
                rep["red"] += 1
            else:
                rep["green"].append((tok, sent[:30]))
    return rep


NORM_WORDS = re.compile(r"不得|必須|禁止|嚴禁|一律|唯一|只能|只在|只有|只要|只|不准|不可|不能|不構成|不等於|≠|(?<![對回相適供反響感效])應(?![用付收])|須|永遠|嚴格")
_ITEM = re.compile(r"^\s*(?:[-*]\s|\d+[.、)]\s?|\||（\d+）|\(\d+\))")


def _blocks(clean: str) -> list[tuple[int, int]]:
    """條款區塊＝同一個 bullet／段落／表列（以空行與清單項起首切）。"""
    lines = clean.split("\n")
    offs, o = [], 0
    for ln in lines:
        offs.append(o)
        o += len(ln) + 1
    starts, cur = [], None
    for i, ln in enumerate(lines):
        if not ln.strip():
            cur = None
            continue
        if cur is None or _ITEM.match(ln):
            cur = i
            starts.append(i)
    out = []
    for st in starts:
        e = st + 1
        while e < len(lines) and lines[e].strip() and not _ITEM.match(lines[e]):
            e += 1
        out.append((offs[st], offs[e - 1] + len(lines[e - 1])))
    return out


def block_gaps(ob: dict, texts: dict) -> list[str]:
    """義務所在條款區塊內，含規範詞（不得、必須、禁止、只、≠、應、不可、須…）而未被判定句涵蓋的整句（已登記 block_exempt 者不計）。"""
    clean = _section_of(ob, texts)
    spans = [(m.start(), m.end()) for _, rx in ob.get("must_regex", ()) for m in [re.search(rx, clean)] if m]
    gaps = []
    for a, b in _blocks(clean):
        if not any(a - 1 <= st <= b for st, _ in spans):
            continue
        for sa, sb in _sentences(clean[a:b]):
            seg = clean[a + sa:a + sb]
            if not NORM_WORDS.search(seg) or len(seg.strip()) < 6:
                continue
            lead, trail = len(seg) - len(seg.lstrip()), len(seg) - len(seg.rstrip())
            if any(x <= a + sa + lead and y >= a + sb - trail for x, y in spans):
                continue
            if any(seg.strip().startswith(e) for e in ob.get("block_exempt", ())):
                continue
            gaps.append(seg.strip()[:40])
    return gaps


def test_every_normative_sentence_in_an_obligation_block_is_locked():
    """O c7503959895：義務所在的整個條款區塊（bullet／段落／表列）內，每一句含規範詞的句子都須被判定句涵蓋；
    區塊內不屬於該義務的規範句須另立義務 ID，不得放著不鎖。無法以唯一原文鎖定者只能登記於 block_exempt（PR 說明列出）。"""
    texts = _texts()
    bad = [(o["id"], x) for o in OBLIGATIONS for x in block_gaps(o, texts)]
    assert not bad, f"區塊內有未鎖定的規範句：{bad[:10]}（共 {len(bad)} 句）"


def test_block_exempt_prefix_hits_exactly_once_and_is_a_sentence_start():
    """O c7504314447：block_exempt 以句首前綴比對，每個前綴在權威節原文中須恰好命中 1 次，
    杜絕同前綴多句被一起誤豁免；且須為某一句的句首（不得是句中片段）。"""
    texts = _texts()
    bad = []
    for ob in OBLIGATIONS:
        clean = _section_of(ob, texts)
        starts = {clean[a:b].strip() for a, b in _sentences(clean)}
        for e in ob.get("block_exempt", ()):
            n = clean.count(e)
            if n != 1 or not any(x.startswith(e) for x in starts):
                bad.append((ob["id"], e[:30], n))
    assert not bad, f"block_exempt 前綴未恰好命中 1 次或非句首：{bad}"


def test_every_must_regex_matches_exactly_once_in_its_section():
    """判定句在權威節內須恰好命中 1 次：同句出現兩處時，刪一處仍綠。"""
    texts = _texts()
    bad = [(o["id"], l, len(re.findall(rx, _section_of(o, texts)))) for o in OBLIGATIONS for l, rx in o.get("must_regex", ())
           if len(re.findall(rx, _section_of(o, texts))) != 1]
    assert not bad, f"判定句未恰好命中 1 次：{bad[:10]}"


def test_must_flip_originals_exist_in_section():
    texts = _texts()
    for ob in OBLIGATIONS:
        for old, _new in ob.get("must_flip", ()):
            assert old in _section_of(ob, texts), (ob["id"], old)


def test_polarity_mutator_every_flip_turns_red_and_high_risk_is_never_weak():
    texts = _texts()
    bad_green, weak_high = [], []
    for ob in OBLIGATIONS:
        rep = polarity_report(ob, texts)
        if rep["green"]:
            bad_green.append((ob["id"], rep["green"][:2]))
        if (is_high_risk(ob) and not rep["polar"] and not ob.get("must_flip")) or (rep["unverifiable"] and not ob.get("must_flip")):
            weak_high.append(ob["id"])
    assert not bad_green, f"極性翻轉後仍綠（判定句不辨反義）：{bad_green[:10]}（共 {len(bad_green)} 筆）"
    assert not weak_high, f"高風險義務無可翻轉極性且未登記 must_flip：{weak_high[:15]}（共 {len(weak_high)} 筆）"


def test_legit_move_and_heading_merge_stay_green():
    """正控（合法整併）：整節搬到檔案他處仍綠；標題被合併改名時，登記 alt 的義務仍綠，未登記 alt 的轉紅。"""
    ob = next(o for o in OBLIGATIONS if o["id"] == "OB-R-4-05")
    texts = _texts()
    t = texts["PROJECT_RULES.md"]
    lines = t.split("\n")
    i = find_headings(t, ob["locator"]["heading"])[0]
    heads = _heads(lines)
    end = next((j for j, l2 in heads if j > i and l2 <= dict(heads)[i]), len(lines))
    moved = "\n".join(lines[:i] + lines[end:] + [""] + lines[i:end])
    assert obligation_problems(ob, {**texts, "PROJECT_RULES.md": moved}) == []                 # 搬移不誤紅
    merged = t.replace(ob["locator"]["heading"], "## 合併後的 Stop 與 Gate 節", 1)
    assert obligation_problems(ob, {**texts, "PROJECT_RULES.md": merged})                       # 未登記 alt：紅
    with_alt = {**ob, "locator": {**ob["locator"], "alt": ["## 合併後的 Stop 與 Gate 節"]}}
    assert obligation_problems(with_alt, {**texts, "PROJECT_RULES.md": merged}) == []            # 登記 alt：綠


def test_x1_condition_clause_of_reverse_prohibition_is_locked():
    """O X1：只刪「已確認是 bug、而且只有一個安全修法時」條件子句、留下「不得包裝成裁示題」→ 必紅；改成可以包裝 → 必紅。"""
    ob = next(o for o in OBLIGATIONS if o["id"] == "OB-R-4-05")
    texts = _texts()
    assert obligation_problems(ob, texts) == []
    cut = _mutate_in_section(texts, ob, lambda seg: seg.replace("已確認是 bug、而且只有一個安全修法時，", "", 1))
    assert obligation_problems(ob, cut)
    flip = _mutate_in_section(texts, ob, lambda seg: seg.replace("不得包裝成裁示題", "可以包裝成裁示題", 1))
    assert obligation_problems(ob, flip)


def test_silent_block_five_mutants_from_g_turn_red():
    """G c7502761198：OB-R-3.3-02 的五個子義務突變都必紅（刪第 (3) 類、固定行改一律輸出、提醒後改輸出、刪緊急安全停線、進度改出聲）。"""
    ob = next(o for o in OBLIGATIONS if o["id"] == "OB-R-3.3-02")
    texts = _texts()
    assert obligation_problems(ob, texts) == []
    muts = [
        ("刪第 (3) 類", "；(3) 依法或平台必要通知", ""),
        ("固定行改一律輸出", "只在平台強制要求非空可見輸出時才輸出這一行", "一律輸出這一行"),
        ("提醒後改輸出", "不因收到提醒或通知而輸出", "因收到提醒或通知而輸出"),
        ("刪緊急安全停線", "緊急安全／權利／資料風險依原 Gate 立即停受影響線；", ""),
        ("進度改出聲", "派工狀態一律不在客戶聊天出聲", "派工狀態可以在客戶聊天出聲"),
    ]
    for name, old, new in muts:
        mutated = _mutate_in_section(texts, ob, lambda seg, old=old, new=new: seg.replace(old, new, 1))
        assert mutated != texts and obligation_problems(ob, mutated), name


def test_whole_section_replaced_by_a_stub_turns_red():
    """整節被換成不含判定語意的空殼（標題還在）→ 義務清單必紅（取代舊「標題在就過」的缺口）。"""
    texts = _texts()
    for ob in OBLIGATIONS:
        mutated = _mutate_in_section(texts, ob, lambda seg: seg.split("\n")[0] + "\n（略）")
        assert obligation_problems(ob, mutated), ob["id"]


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
    last = list(DEC_HASHES)[-1]
    tail = raw.rstrip("\n") + "\n\n---\n"                                       # 正控：最後一列尾端有分隔線時，在「---」前插入新 DEC 不誤紅
    inserted = tail.rsplit("---", 1)[0] + "### DEC-2099-01-01-02｜插入\n- 新列\n\n---\n"
    assert hash_problems(_fake_read({"docs/DECISIONS.md": inserted.encode()})) == []
    mid = raw.replace(f"### {last}", f"### {last}\n（竄改）", 1)                  # 改既有列仍紅
    assert any(last in p and "被改" in p for p in hash_problems(_fake_read({"docs/DECISIONS.md": mid.encode()})))


def test_protected_sections_negative_controls():
    """CLAUDE.md 三份客戶逐字封存區：改一字、搬走（改名）、刪除 → 必紅；正控：封存區以外的改動不誤紅。"""
    assert FIXTURE["protected_sections"]
    raw = _read("CLAUDE.md").decode("utf-8")
    for item in FIXTURE["protected_sections"]:
        sec = section_text_raw(raw, item["heading"])
        assert sec
        edited = raw.replace(sec, sec.replace("客戶", "顧客", 1) if "客戶" in sec else sec + "x", 1)
        assert any(item["heading"] in p for p in hash_problems(_fake_read({"CLAUDE.md": edited.encode()})))
        renamed = raw.replace(item["heading"], "### （已改名）", 1)
        assert any("找不到或不唯一" in p for p in hash_problems(_fake_read({"CLAUDE.md": renamed.encode()})))
    outside = raw.replace("# CLAUDE.md —", "# CLAUDE.md（改標題）—", 1)
    assert not [p for p in hash_problems(_fake_read({"CLAUDE.md": outside.encode()})) if "逐字封存區" in p]


def test_negative_controls_do_not_mutate_inputs():
    texts = _texts()
    before = copy.deepcopy(texts)
    _mutate_in_section(texts, OBLIGATIONS[0], lambda seg: "x")
    assert texts == before

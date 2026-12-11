# -*- coding: utf-8 -*-
"""BL-0574：history 逐字搬移檔的機器守衛（只加測試；不改任何文件）。

(1) docs/evidence/history/*.md 的 ROW-BEGIN／BLOCK-BEGIN 標註 sha256／bytes 對區塊內文重算比對。
    慣例（以實測 338 區塊確認）：ROW＝該列＋結尾 LF；BLOCK＝內文不含最後一個 LF。
(2) issue1296_comments_archive：manifest.tsv 每列對 part 檔讀回（id 齊全、verbatim 記錄 sha256／bytes 重算一致）。
(3) PROJECT_RULES.md 第 3 節導言「限定（缺一不可）」1–5 逐點錨點存在且依序。
負控：以臨時副本改一字／刪一點，守衛必紅（不改真檔）。
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HIST = ROOT / "docs" / "evidence" / "history"
ARCH = HIST / "issue1296_comments_archive"
ARCH_1435 = HIST / "issue1435_comments_archive"   # 同一機制：GPT 具名清理清單第一批（#1296 c7587192452）之 #1435 已取代管理留言封存
RULES = ROOT / "PROJECT_RULES.md"

_PAT = re.compile(
    r"^<!-- (ROW|BLOCK)-BEGIN id=(\S+) .*?sha256=([0-9a-f]{64}) bytes=(\d+) -->\n(.*?)^<!-- \1-END id=\2 -->$",
    re.S | re.M,
)
_BEGIN = re.compile(r"^<!-- (?:ROW|BLOCK)-BEGIN ", re.M)


def check_blocks(text: str, label: str) -> list:
    """回傳違規清單（空＝全部一致）。BEGIN 標記數必須等於成功配對數（防標記被改壞而漏驗）。"""
    errs = []
    matches = list(_PAT.finditer(text))
    n_begin = len(_BEGIN.findall(text))
    if n_begin != len(matches):
        errs.append(f"{label}: BEGIN 標記 {n_begin} ≠ 成功配對 {len(matches)}")
    for m in matches:
        kind, bid, sha, nbytes, body = m.groups()
        raw = body if kind == "ROW" else (body[:-1] if body.endswith("\n") else body)
        b = raw.encode("utf-8")
        if hashlib.sha256(b).hexdigest() != sha:
            errs.append(f"{label}:{bid} sha256 不符")
        if len(b) != int(nbytes):
            errs.append(f"{label}:{bid} bytes {len(b)}≠{nbytes}")
    return errs


BLOCK_FLOOR = 366   # 現況區塊數；新增區塊時才調升（須註明理由），不得調降。2026-12-10 甲27 新增 3 列（BL-0557／BL-0102／BL-0194 取代前原列）：338→341；BL-0570／BL-0017 結案新增 2 列：341→343；BL-0005／0007／0090／0016 結案新增 4 列：343→347；BL-0188／0148／0238 結案新增 3 列：347→350；BL-0412／0606 結案新增 2 列：350→352；BL-0346／0490／0540 現行欄取代新增 6 區塊：352→358；BACKLOG 狀態詞分類改標新增 2 區塊：358→360；BL-0597 私人化句取代新增 1 區塊：360→361；RULES L79／L813／L870 與 DEC-03 R-2 句取代新增 4 區塊：361→365；BL-0486 AL-5 句取代新增 1 區塊：365→366


def block_total(files, override=None) -> int:
    override = override or {}
    return sum(len(_PAT.findall(override.get(p) if p in override else p.read_text(encoding="utf-8"))) for p in files)


def _history_files():
    return sorted(HIST.glob("*.md"))


def test_history_block_hashes_match_inline_text():
    total = 0
    errs = []
    for f in _history_files():
        text = f.read_text(encoding="utf-8")
        errs += check_blocks(text, f.name)
        total += len(_PAT.findall(text))
    assert not errs, errs[:10]
    assert total >= BLOCK_FLOOR, f"區塊總數 {total} 低於下限 {BLOCK_FLOOR}（不得被刪減）"
    assert total == block_total(_history_files())


def test_negative_control_one_char_change_in_a_block_is_caught(tmp_path):
    f = next(p for p in _history_files() if "BLOCK-BEGIN" in p.read_text(encoding="utf-8"))
    text = f.read_text(encoding="utf-8")
    m = _PAT.search(text)
    body = m.group(5)
    i = next(k for k, ch in enumerate(body) if ch not in "\n ")
    tampered = text[: m.start(5)] + body[:i] + ("甲" if body[i] != "甲" else "乙") + body[i + 1 :] + text[m.end(5) :]
    copy = tmp_path / f.name
    copy.write_text(tampered, encoding="utf-8")
    assert check_blocks(copy.read_text(encoding="utf-8"), "copy"), "改一字未被攔截"


def test_negative_control_deleting_a_whole_block_is_caught_by_the_floor():
    f = next(p for p in _history_files() if _PAT.search(p.read_text(encoding="utf-8")))
    text = f.read_text(encoding="utf-8")
    m = _PAT.search(text)
    start = text.rfind("<!-- ", 0, m.start(5))                    # 該區塊 BEGIN 標記行起點
    end = text.index("-->", m.end(5)) + 3                         # 到 END 標記行尾（整塊含標記）
    without = text[:start] + text[end:]
    assert check_blocks(without, "copy") == []                    # 刪整塊後剩餘區塊仍自洽 → 只有下限能攔
    assert block_total(_history_files(), override={f: without}) < BLOCK_FLOOR


def test_negative_control_bytes_label_and_broken_marker_are_caught(tmp_path):
    f = next(p for p in _history_files() if "ROW-BEGIN" in p.read_text(encoding="utf-8"))
    text = f.read_text(encoding="utf-8")
    m = re.search(r"(ROW-BEGIN id=\S+ .*?bytes=)(\d+)", text)
    bumped = text[: m.start(2)] + str(int(m.group(2)) + 1) + text[m.end(2) :]
    assert check_blocks(bumped, "copy"), "bytes 改值未被攔截"
    broken = text.replace("<!-- ROW-END id=", "<!-- ROW-EN id=", 1)
    assert check_blocks(broken, "copy"), "END 標記被改壞未被攔截"


# ───────── (2) 評論封存 ─────────
def _load_archive(manifest: pathlib.Path, parts_dir: pathlib.Path):
    rows = list(csv.DictReader(manifest.open(encoding="utf-8", newline=""), delimiter="\t"))
    recs = {}
    for part in sorted(parts_dir.glob("part-*.jsonl.gz")):
        with gzip.open(part, "rt", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                recs.setdefault(str(r["id"]), (part.name, r))
    return rows, recs


def check_archive(rows, recs) -> list:
    errs = []
    if len({r["id"] for r in rows}) != len(rows):
        errs.append("manifest id 重複")
    for r in rows:
        cid = r["id"]
        if cid not in recs:
            errs.append(f"{cid}: part 檔查無此 id")
            continue
        part, rec = recs[cid]
        if part != r["part"]:
            errs.append(f"{cid}: part 欄 {r['part']}≠實際 {part}")
        if str(rec.get("verbatim")) == "True":
            b = rec["body"].encode("utf-8")
            if hashlib.sha256(b).hexdigest() != r["body_sha256_original"] or hashlib.sha256(b).hexdigest() != rec["body_sha256_original"]:
                errs.append(f"{cid}: body sha256 不符")
            if len(b) != int(r["body_bytes_original"]):
                errs.append(f"{cid}: body bytes 不符")
    extra = set(recs) - {r["id"] for r in rows}
    if extra:
        errs.append(f"part 檔有 manifest 未列的 id：{sorted(extra)[:3]}")
    return errs


def test_comments_archive_manifest_matches_parts():
    rows, recs = _load_archive(ARCH / "manifest.tsv", ARCH)
    assert len(rows) >= 2551, f"manifest 列數 {len(rows)} 低於下限 2551（不得被刪減）"
    errs = check_archive(rows, recs)
    assert not errs, errs[:10]


def test_comments_archive_1435_manifest_matches_parts():
    rows, recs = _load_archive(ARCH_1435 / "manifest.tsv", ARCH_1435)
    assert {r["id"] for r in rows} >= {"7504774722", "7505857816", "7505903793", "7506025969", "7548495618"}, "#1435 封存缺必留 id"
    assert len(rows) >= 312, f"#1435 manifest 列數 {len(rows)} 低於下限 312（不得被刪減）"
    assert not check_archive(rows, recs), check_archive(rows, recs)[:10]
    for r in rows:   # 全列：manifest 標未遮蔽（session_urls_redacted=0）者必須逐字；遮蔽者須標 verbatim=False 且計數一致
        rec = recs[r["id"]][1]
        redacted = int(r["session_urls_redacted"])
        assert (str(rec.get("verbatim")) == "True") == (redacted == 0), r["id"]
        assert int(rec.get("session_urls_redacted", 0)) == redacted, r["id"]


def test_negative_control_archive_1435_changed_body_and_missing_id_are_caught():
    rows, recs = _load_archive(ARCH_1435 / "manifest.tsv", ARCH_1435)
    cid = rows[0]["id"]
    part, rec = recs[cid]
    assert check_archive(rows, {**recs, cid: (part, {**rec, "body": rec["body"] + "x"})}), "body 改一字未被攔截"
    dropped = dict(recs)
    dropped.pop(cid)
    assert check_archive(rows, dropped), "part 檔缺 id 未被攔截"


def test_negative_control_archive_missing_id_and_changed_body_are_caught():
    rows, recs = _load_archive(ARCH / "manifest.tsv", ARCH)
    dropped = dict(recs)
    dropped.pop(rows[0]["id"])
    assert check_archive(rows, dropped), "part 檔缺 id 未被攔截"
    cid = next(r["id"] for r in rows if str(recs[r["id"]][1].get("verbatim")) == "True")
    part, rec = recs[cid]
    mutated = dict(recs)
    mutated[cid] = (part, {**rec, "body": rec["body"] + "x"})
    assert check_archive(rows, mutated), "body 改一字未被攔截"


# ───────── (3) PROJECT_RULES 第 3 節導言「限定」1–5 ─────────
_ANCHORS = (
    "巡航只在已指派或已核准的範圍內",
    "「自行處理」仍須派工",
    "本批次外的新發現只登記、不夾帶",
    "靜默與精簡不吃掉揭露義務",
    "客戶語言",
)


def limit_section(text: str) -> str:
    m = re.search(r"^## 第 3 節｜Silent Autonomous Cruise.*?\n(.*?)^### 3\.1 ", text, re.S | re.M)
    assert m, "找不到第 3 節導言"
    lim = re.search(r"\*\*限定（缺一不可）\*\*：\n(.*?)\n\*\*既有錨點\*\*", m.group(1), re.S)
    assert lim, "找不到「限定（缺一不可）」段"
    return lim.group(1)


def check_limits(section: str) -> list:
    errs = []
    pos = -1
    for n, anchor in enumerate(_ANCHORS, 1):
        mm = re.search(rf"^{n}\. \*\*{re.escape(anchor)}", section, re.M)
        if not mm:
            errs.append(f"限定第 {n} 點（{anchor}）缺失或編號／順序錯")
            continue
        if mm.start() < pos:
            errs.append(f"限定第 {n} 點順序顛倒")
        pos = mm.start()
    if len(re.findall(r"^\d+\. ", section, re.M)) != 5:
        errs.append("限定點數不是恰好 5")
    return errs


def test_rules_section3_limits_1_to_5_present():
    assert check_limits(limit_section(RULES.read_text(encoding="utf-8"))) == []


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5])
def test_negative_control_deleting_any_limit_point_is_caught(n):
    sec = limit_section(RULES.read_text(encoding="utf-8"))
    kept = [ln for ln in sec.split("\n") if not ln.startswith(f"{n}. ")]
    assert check_limits("\n".join(kept)), f"刪第 {n} 點未被攔截"


def test_negative_control_editing_an_anchor_word_is_caught():
    sec = limit_section(RULES.read_text(encoding="utf-8"))
    assert check_limits(sec.replace("客戶語言", "客戶用語", 1))


def _readme_part_table(readme: pathlib.Path) -> dict:
    """解析 README 的 part 表：`part-NN.jsonl.gz` | 則數 | bytes | sha256。"""
    out = {}
    for m in re.finditer(r"\|\s*`(part-\d+\.jsonl\.gz)`\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*`([0-9a-f]{64})`", readme.read_text(encoding="utf-8")):
        out[m.group(1)] = (int(m.group(2)), int(m.group(3)), m.group(4))
    return out


def check_readme_part_table(arch: pathlib.Path) -> list:
    """README 表列的各 part 檔則數／bytes／sha256 須與實檔及 manifest 一致（遮蔽或重寫 part 後 README 必須同步）。"""
    errs = []
    table = _readme_part_table(arch / "README.md")
    rows = list(csv.DictReader((arch / "manifest.tsv").open(encoding="utf-8", newline=""), delimiter="\t"))
    counts: dict = {}
    for r in rows:
        counts[r["part"]] = counts.get(r["part"], 0) + 1
    for part in sorted(arch.glob("part-*.jsonl.gz")):
        raw = part.read_bytes()
        if part.name not in table:
            errs.append(f"{part.name}: README 未列")
            continue
        n, size, sha = table[part.name]
        if size != len(raw):
            errs.append(f"{part.name}: README bytes {size}≠實檔 {len(raw)}")
        if sha != hashlib.sha256(raw).hexdigest():
            errs.append(f"{part.name}: README sha256 與實檔不符")
        if n != counts.get(part.name, 0):
            errs.append(f"{part.name}: README 則數 {n}≠manifest {counts.get(part.name, 0)}")
    return errs


def test_readme_part_table_matches_files_and_manifest():
    for arch in (ARCH, ARCH_1435):
        assert not check_readme_part_table(arch), (arch.name, check_readme_part_table(arch)[:5])


def test_negative_control_readme_part_table_changed_value_is_caught(tmp_path):
    import shutil
    for arch in (ARCH_1435,):
        dst = tmp_path / arch.name
        shutil.copytree(arch, dst)
        assert not check_readme_part_table(dst)
        txt = (dst / "README.md").read_text(encoding="utf-8")
        m = re.search(r"\| `part-02\.jsonl\.gz` \| \d+ \| (\d+) \|", txt)
        (dst / "README.md").write_text(txt[: m.start(1)] + str(int(m.group(1)) + 1) + txt[m.end(1):], encoding="utf-8")
        assert check_readme_part_table(dst), "README bytes 改值未被攔截"

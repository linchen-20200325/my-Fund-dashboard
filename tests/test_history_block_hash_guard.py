"""守衛 R-2（BL-0574）：`docs/evidence/history/` 的 ROW／BLOCK 區塊 sha256／bytes 一致性。

既有 `tests/test_canonical_rule_consistency.py` 只重算 `MOVED-BEGIN` 區塊；2026-12-06／07 批的
`ROW-BEGIN`／`BLOCK-BEGIN` 區塊原本無守衛，內文被改而標記不動時不會轉紅。本檔補上：

- 每個 BEGIN 標記必有同 id 的 END，且 id 檔內不重複、BEGIN／END 數量一致；
- 區塊內文的 sha256 與 bytes 必須等於標記所載。
  計算口徑（由現有 236 個區塊逆推並全數吻合）：
  ROW＝BEGIN 行與 END 行之間的原文（整列＋LF）；BLOCK＝同範圍去掉最後一個 LF。
- 只比對標記與內文，不比對 main 或來源 commit（淺層 clone 也能跑）。

只新增守衛，不改任何既有守衛、不改任何文件。僅檢查「標記與內文是否仍一致」，
不檢查內容對不對（歷史封存本來就不得更正）。
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HISTORY_DIR = REPO_ROOT / "docs" / "evidence" / "history"

_BEGIN = re.compile(
    r"<!-- (?P<kind>ROW|BLOCK)-BEGIN id=(?P<id>\S+) source=\S+ "
    r"(?:lines?=\S+ |line=\d+ )?sha256=(?P<sha>[0-9a-f]{64}) bytes=(?P<n>\d+) -->\n"
)
_ANY_BEGIN = re.compile(r"^<!-- (ROW|BLOCK)-BEGIN\b", re.M)
_ANY_END = re.compile(r"^<!-- (ROW|BLOCK)-END\b", re.M)

MANIFEST = Path(__file__).resolve().parent / "history_block_manifest.json"
_HOW = (
    "合法修訂（新增／搬移／刪除區塊）時，請在同一 PR 更新 tests/history_block_manifest.json "
    "並走 Gate（AI2／客戶核可）；不得為了轉綠而逕自改清單。"
)

# 現況下限（防止整批標記被刪而守衛靜默通過）；實測 ROW 56＋BLOCK 180。
_MIN_ROWS = 50
_MIN_BLOCKS = 170


def _body_for(kind: str, raw: str) -> str:
    """ROW 原樣；BLOCK 去掉最後一個 LF（與寫入端口徑一致）。"""
    if kind == "BLOCK" and raw.endswith("\n"):
        return raw[:-1]
    return raw


def check_text(text: str, name: str = "<text>") -> list[str]:
    """回傳違規描述；空 list＝一致。純函式，供負控直接餵篡改後文字。"""
    problems: list[str] = []
    seen: set[tuple[str, str]] = set()
    matched = 0
    for m in _BEGIN.finditer(text):
        kind, bid = m["kind"], m["id"]
        if (kind, bid) in seen:
            problems.append(f"{name}: {kind} id 重複 {bid}")
        seen.add((kind, bid))
        end_tag = f"<!-- {kind}-END id={bid} -->"
        end = text.find(end_tag, m.end())
        if end < 0:
            problems.append(f"{name}: {kind} {bid} 缺少 END 標記")
            continue
        matched += 1
        body = _body_for(kind, text[m.end():end]).encode("utf-8")
        if len(body) != int(m["n"]):
            problems.append(f"{name}: {kind} {bid} bytes 標記 {m['n']} ≠ 實際 {len(body)}")
        digest = hashlib.sha256(body).hexdigest()
        if digest != m["sha"]:
            problems.append(f"{name}: {kind} {bid} sha256 標記 {m['sha'][:12]}… ≠ 實際 {digest[:12]}…")
    n_begin = len(_ANY_BEGIN.findall(text))
    n_end = len(_ANY_END.findall(text))
    if n_begin != matched or n_end != matched:
        problems.append(
            f"{name}: BEGIN {n_begin}／可解析 {matched}／END {n_end} 不一致（標記格式損壞或孤立標記）"
        )
    return problems


def _history_files() -> list[Path]:
    return sorted(HISTORY_DIR.glob("*.md"))


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def test_row_and_block_hashes_match_content():
    problems: list[str] = []
    rows = blocks = 0
    for f in _history_files():
        text = _read(f)
        problems += check_text(text, f.name)
        rows += len(re.findall(r"<!-- ROW-BEGIN ", text))
        blocks += len(re.findall(r"<!-- BLOCK-BEGIN ", text))
    assert not problems, "history 區塊標記與內文不一致：\n" + "\n".join(problems) + "\n" + _HOW
    assert rows >= _MIN_ROWS and blocks >= _MIN_BLOCKS, (
        f"ROW／BLOCK 區塊數量低於現況下限（ROW {rows}<{_MIN_ROWS}？BLOCK {blocks}<{_MIN_BLOCKS}？）；"
        "疑似整批標記被刪。"
    )


def check_manifest(texts: dict[str, str], manifest: dict[str, list[str]]) -> list[str]:
    """清單內每個「檔／類型:id」都必須仍存在（刪 1 個區塊即紅，不靠數量閾值）。"""
    problems: list[str] = []
    for fname, entries in manifest.items():
        text = texts.get(fname)
        if text is None:
            problems.append(f"清單內的 history 檔消失：{fname}")
            continue
        present = {f"{k}:{i}" for k, i in re.findall(r"<!-- (ROW|BLOCK)-BEGIN id=(\S+) ", text)}
        problems += [f"{fname} 缺區塊 {e}" for e in entries if e not in present]
    return problems


def check_completeness(texts: dict[str, str], manifest: dict[str, list[str]]) -> list[str]:
    """實際區塊集合須＝清單：任何 history 檔（含新增檔）內出現清單沒列的 ROW／BLOCK 都算違規
    （AI2 裁定：強度優先；每新增 history 檔／區塊須同步更新 manifest）。"""
    problems: list[str] = []
    for fname, text in texts.items():
        present = {f"{k}:{i}" for k, i in re.findall(r"<!-- (ROW|BLOCK)-BEGIN id=(\S+) ", text)}
        listed = set(manifest.get(fname, ()))
        if present and fname not in manifest:
            problems.append(f"history 檔未進清單：{fname}（{len(present)} 個區塊）")
        else:
            problems += [f"{fname} 有區塊未列入清單 {e}" for e in sorted(present - listed)]
    return problems


def _texts() -> dict[str, str]:
    return {f.name: _read(f) for f in _history_files()}


def test_every_manifest_block_still_present():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert sum(len(v) for v in manifest.values()) >= _MIN_ROWS + _MIN_BLOCKS, "清單本身被縮減"
    problems = check_manifest(_texts(), manifest)
    assert not problems, "history 區塊被刪除或改 id：\n" + "\n".join(problems) + "\n" + _HOW


def test_negative_control_deleting_one_block_turns_manifest_red():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    texts = _texts()
    assert check_manifest(texts, manifest) == []
    for kind in ("ROW", "BLOCK"):
        fname = next(f for f, es in manifest.items() if any(e.startswith(kind + ":") for e in es))
        entry = next(e for e in manifest[fname] if e.startswith(kind + ":"))
        bid = entry.split(":", 1)[1]
        text = texts[fname]
        i = text.index(f"<!-- {kind}-BEGIN id={bid} ")
        j = text.index(f"<!-- {kind}-END id={bid} -->", i)
        j = text.index("\n", j) + 1
        cut = dict(texts, **{fname: text[:i] + text[j:]})  # 只刪 1 個區塊（含標記）
        assert check_manifest(cut, manifest), f"刪 1 個 {kind} 區塊守衛未轉紅"
    assert check_manifest({k: v for k, v in texts.items() if k != fname}, manifest)


import pytest  # noqa: E402


@pytest.mark.parametrize("fname", sorted(json.loads(MANIFEST.read_text(encoding="utf-8"))))
def test_negative_control_every_manifest_file_is_guarded(fname):
    """O c7506540264：清單內每一個 history 檔都要有效——刪該檔任一區塊、或整檔消失，皆須轉紅
    （避免像 2026-12-07_p0_batch_g 那樣整檔沒進清單、刪了守衛也不紅）。"""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    texts = _texts()
    assert check_manifest(texts, manifest) == []
    entry = manifest[fname][0]
    kind, bid = entry.split(":", 1)
    text = texts[fname]
    i = text.index(f"<!-- {kind}-BEGIN id={bid} ")
    j = text.index(f"<!-- {kind}-END id={bid} -->", i)
    j = text.index("\n", j) + 1
    assert check_manifest(dict(texts, **{fname: text[:i] + text[j:]}), manifest), f"刪 {fname} 的 {entry} 未轉紅"
    assert check_manifest({k: v for k, v in texts.items() if k != fname}, manifest), f"整檔 {fname} 消失未轉紅"


def test_actual_blocks_equal_manifest():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    problems = check_completeness(_texts(), manifest)
    assert not problems, "history 區塊未列入 manifest：\n" + "\n".join(problems) + "\n" + _HOW


def test_negative_control_unlisted_new_history_file_or_block_turns_red():
    """在 history 目錄新增一個不在 manifest 的檔、或在既有檔新增一個沒列的區塊，皆須轉紅。"""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    texts = _texts()
    assert check_completeness(texts, manifest) == []
    new_file = dict(texts, **{"2099-01-01_unlisted_history.md": "<!-- BLOCK-BEGIN id=X1 source=x lines=1-1 sha256=0 bytes=1 -->\nx\n<!-- BLOCK-END id=X1 -->\n"})
    assert check_completeness(new_file, manifest), "新增未列檔未轉紅"
    fname = next(iter(manifest))
    extra = dict(texts, **{fname: texts[fname] + "\n<!-- BLOCK-BEGIN id=X2 source=x lines=1-1 sha256=0 bytes=1 -->\nx\n<!-- BLOCK-END id=X2 -->\n"})
    assert check_completeness(extra, manifest), "既有檔新增未列區塊未轉紅"


# ───────────────────────── 負控：篡改後必須轉紅 ─────────────────────────

def _sample(kind: str) -> tuple[str, str]:
    for f in _history_files():
        text = _read(f)
        if f"<!-- {kind}-BEGIN " in text:
            return f.name, text
    raise AssertionError(f"找不到含 {kind} 區塊的 history 檔")


def test_negative_control_body_tamper_is_detected():
    for kind in ("ROW", "BLOCK"):
        name, text = _sample(kind)
        assert check_text(text, name) == [], "基準檔應先為綠"
        m = _BEGIN.search(text)
        pos = m.end() + 3  # 改區塊內文一個字，標記不動
        tampered = text[:pos] + ("X" if text[pos] != "X" else "Y") + text[pos + 1:]
        assert check_text(tampered, name), f"{kind} 內文被改但守衛未轉紅"


def test_negative_control_block_deletion_and_marker_damage_detected():
    name, text = _sample("BLOCK")
    m = _BEGIN.search(text)
    end_tag = f"<!-- BLOCK-END id={m['id']} -->"
    # 1) 整個區塊內文被掏空（保留標記）
    hollow = text[:m.end()] + text[text.find(end_tag, m.end()):]
    assert check_text(hollow, name), "區塊被掏空但守衛未轉紅"
    # 2) END 標記被刪
    no_end = text.replace(end_tag, "", 1)
    assert check_text(no_end, name), "END 標記被刪但守衛未轉紅"
    # 3) bytes 標記被改
    bad_n = text[:m.start("n")] + str(int(m["n"]) + 1) + text[m.end("n"):]
    assert check_text(bad_n, name), "bytes 標記被改但守衛未轉紅"
    # 4) sha256 標記被改
    flipped = ("0" if m["sha"][0] != "0" else "1") + m["sha"][1:]
    bad_sha = text[:m.start("sha")] + flipped + text[m.end("sha"):]
    assert check_text(bad_sha, name), "sha256 標記被改但守衛未轉紅"

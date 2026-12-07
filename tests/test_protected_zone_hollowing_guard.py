"""守衛 R-3（BL-0569）：受保護區「被掏空」偵測（只增守衛，不改任何文件或既有守衛）。

既有守衛多半只釘「標題／關鍵句還在」；整段內文被大量刪減而標題留著時不會轉紅。本檔用
**結構錨點**（標題文字、段落開頭字樣、表格列數）加**位元組下限**偵測掏空，不用固定行號
（C 批次正在編修附錄，行號會漂移）：

1. 附錄 A／B／C 三區：區塊存在、總 bytes 下限、必備標題錨點、關鍵小節 bytes 下限；
2. 附錄 A §2.1 來源分級表：表格列數下限＋T1～T? 列錨點；
3. 第 4 節：各項主體段落（開頭字樣錨點）都在，且各自 bytes 不低於下限；
4. 第 3 節導言「限定（缺一不可）」1–5 條（K1 範圍補強）；
5. 凍結檔 `docs/v2/44`、`docs/v2/57`：bytes／行數不得低於原始錨點 `8666d2df` 時的量；
6. 若本機有 `8666d2df`（淺層 CI clone 可能沒有）：另比對原始 CLAUDE／PROCESS／EXCEPTIONS
   的實質行在對應附錄中仍保留的數量不低於下限；取不到時只略過這一項（其餘照跑）。

下限取現況約 85–90%：正常小幅編修不會誤紅，大量刪減會紅；下限只准在客戶／AI2 核可、
並附證據時調整，不得為了讓測試變綠而調低。
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
RULES = REPO_ROOT / "PROJECT_RULES.md"
ORIGIN_ANCHOR = "8666d2df"

_H = re.compile(r"^(#{1,6}) ")


def _lines(text: str) -> list[str]:
    return text.split("\n")


def _find(lines: list[str], prefix: str, start: int = 0) -> int:
    for i in range(start, len(lines)):
        if lines[i].startswith(prefix):
            return i
    return -1


def _section(lines: list[str], prefix: str, start: int = 0) -> str | None:
    """自以 prefix 開頭的標題，到下一個同級或更高階標題前；找不到回 None。"""
    i = _find(lines, prefix, start)
    if i < 0:
        return None
    level = len(_H.match(lines[i]).group(1))
    j = len(lines)
    for k in range(i + 1, len(lines)):
        m = _H.match(lines[k])
        if m and len(m.group(1)) <= level:
            j = k
            break
    return "\n".join(lines[i:j])


def _zones(text: str) -> dict[str, str]:
    lines = _lines(text)
    a = _find(lines, "## 附錄 A｜")
    b = _find(lines, "## 附錄 B｜")
    c = _find(lines, "## 附錄 C｜")
    if min(a, b, c) < 0 or not (a < b < c):
        return {}
    return {
        "A": "\n".join(lines[a:b]),
        "B": "\n".join(lines[b:c]),
        "C": "\n".join(lines[c:]),
    }


def _n(s: str) -> int:
    return len(s.encode("utf-8"))


# ── 下限（現況實測值的約 85–90%；見模組 docstring）──
ZONE_MIN_BYTES = {"A": 150_000, "B": 22_000, "C": 185_000}
A_HEADINGS = [
    "## §-2. ", "## §-1.5. ", "## §-1. ", "## §0. ", "## §1. ", "## §2. ", "## §3. ",
    "## §4. ", "## §5. ", "## §6. ", "## §7. ", "## §8. ",
]
A_SECTION_MIN = {  # 以 `##` 為界（含其下 `###`）
    "## §-2. ": 20_000, "## §-1.5. ": 56_000, "## §1. ": 900, "## §6. ": 1_800,
    "## §7. ": 2_300, "## §2. ": 30_000, "### 2.2 ": 2_500, "### 2.3 ": 4_400, "### 2.4 ": 1_050, "## §3. ": 1_250, "## §4. ": 1_600,
}
B_SECTION_MIN = {  # 以 `###` 為界
    "### 附錄 B §1": 900, "### 附錄 B §2": 400, "### 附錄 B §3": 1_800,
    "### 附錄 B §4": 8_800, "### 附錄 B §5": 1_400, "### 附錄 B §6": 1_800,
    "### 附錄 B §7": 3_400, "### 附錄 B §8": 1_100,
}
S21_MIN_BYTES = 20_500
S21_MIN_TABLE_ROWS = 7
S21_TIERS = ["**T1**", "**T2**"]
S4_ITEMS = {  # 開頭字樣 → 該段 bytes 下限
    "**可以自行處理": 200, "**必須停下問客戶": 280, "**反向禁令": 120,
    "**請示格式": 300, "**客觀停手門檻": 50, "**既有錨點": 330,
    "📌 **自主裁決": 7_000, "📌 **2026-12-06 REUSE-1": 2_200,
}
S4_MIN_TOTAL = 14_000
S3_LIMIT_MIN_BYTES = 1_200
FROZEN = {  # 相對路徑 → (原始錨點時 bytes, 行數)
    "docs/v2/44_fund_ui_ssot.md": (939_823, 5_660),
    "docs/v2/57_amendment_8_directional_judgment.md": (38_032, 611),
}
ORIGIN_RETAINED_MIN = {"A": 1_100, "B": 80, "C": 195}  # 原始實質行仍保留數
ORIGIN_FILE = {"A": "CLAUDE.md", "B": "PROCESS.md", "C": "EXCEPTIONS.md"}


def check_rules_text(text: str) -> list[str]:
    """對 PROJECT_RULES.md 全文做結構＋bytes 檢查；回傳違規描述（空＝綠）。純函式。"""
    problems: list[str] = []
    zones = _zones(text)
    if not zones:
        return ["找不到附錄 A／B／C 的標題錨點（`## 附錄 A｜`／`B｜`／`C｜`）或其順序被改"]
    for z, floor in ZONE_MIN_BYTES.items():
        if _n(zones[z]) < floor:
            problems.append(f"附錄 {z} 總量 {_n(zones[z])} bytes < 下限 {floor}（疑似被掏空）")
    lines_a = _lines(zones["A"])
    for h in A_HEADINGS:
        if _find(lines_a, h) < 0:
            problems.append(f"附錄 A 缺標題錨點 `{h}`")
    for h, floor in A_SECTION_MIN.items():
        s = _section(lines_a, h)
        if s is None:
            problems.append(f"附錄 A 缺小節 `{h}`")
        elif _n(s) < floor:
            problems.append(f"附錄 A `{h}` {_n(s)} bytes < 下限 {floor}")
    lines_b = _lines(zones["B"])
    for h, floor in B_SECTION_MIN.items():
        s = _section(lines_b, h)
        if s is None:
            problems.append(f"附錄 B 缺小節 `{h}`")
        elif _n(s) < floor:
            problems.append(f"附錄 B `{h}` {_n(s)} bytes < 下限 {floor}")
    s21 = _section(lines_a, "### 2.1 SSOT")
    if s21 is None:
        problems.append("附錄 A 缺 `### 2.1 SSOT` 小節（來源分級表）")
    else:
        rows = [l for l in _lines(s21) if l.startswith("|")]
        if _n(s21) < S21_MIN_BYTES:
            problems.append(f"附錄 A §2.1 {_n(s21)} bytes < 下限 {S21_MIN_BYTES}")
        if len(rows) < S21_MIN_TABLE_ROWS:
            problems.append(f"附錄 A §2.1 表格列 {len(rows)} < 下限 {S21_MIN_TABLE_ROWS}")
        for t in S21_TIERS:
            if not any(t in r for r in rows):
                problems.append(f"附錄 A §2.1 表缺 {t} 列")
    lines_all = _lines(text)
    s4 = _section(lines_all, "## 第 4 節")
    if s4 is None:
        problems.append("缺 `## 第 4 節`")
    else:
        if _n(s4) < S4_MIN_TOTAL:
            problems.append(f"第 4 節總量 {_n(s4)} bytes < 下限 {S4_MIN_TOTAL}")
        paras = [p for p in s4.split("\n") if p.strip()]
        for lead, floor in S4_ITEMS.items():
            hit = [p for p in paras if p.startswith(lead)]
            if not hit:
                problems.append(f"第 4 節缺項目主體 `{lead}`")
            elif max(_n(p) for p in hit) < floor:
                problems.append(f"第 4 節 `{lead}` 主體 {max(_n(p) for p in hit)} bytes < 下限 {floor}")
    s3 = _section(lines_all, "## 第 3 節")
    if s3 is None:
        problems.append("缺 `## 第 3 節`")
    else:
        head = s3.split("\n### 3.1", 1)[0]
        m = re.search(r"\*\*限定（缺一不可）\*\*：(.*?)(?=\n\*\*既有錨點\*\*|\Z)", head, re.S)
        if not m:
            problems.append("第 3 節導言缺「**限定（缺一不可）**：」段（K1）")
        else:
            items = re.findall(r"^([1-5])\. \*\*", m.group(1), re.M)
            if items != ["1", "2", "3", "4", "5"]:
                problems.append(f"第 3 節導言限定條目應為 1–5 全在，實際 {items}（K1）")
            if _n(m.group(1)) < S3_LIMIT_MIN_BYTES:
                problems.append(f"第 3 節導言限定 1–5 共 {_n(m.group(1))} bytes < 下限 {S3_LIMIT_MIN_BYTES}（K1）")
    return problems


def check_frozen(read_bytes) -> list[str]:
    """read_bytes(relpath) → bytes|None；凍結檔不得短於原始錨點時的量。"""
    problems: list[str] = []
    for rel, (min_b, min_l) in FROZEN.items():
        data = read_bytes(rel)
        if data is None:
            problems.append(f"凍結檔消失 {rel}")
            continue
        if len(data) < min_b:
            problems.append(f"{rel} {len(data)} bytes < 原始 {min_b}（凍結檔被刪減）")
        n_lines = data.count(b"\n") + 1
        if n_lines < min_l:
            problems.append(f"{rel} 行數 {n_lines} < 原始 {min_l}")
    return problems


_HOW = (
    "合法修訂時，請在同一 PR 更新本檔常數（附證據）並走 Gate（AI2／客戶核可）；"
    "不得為了轉綠而逕自調低。"
)


def _read_rules() -> str:
    return RULES.read_bytes().decode("utf-8")


def _read_repo(rel: str) -> bytes | None:
    p = REPO_ROOT / rel
    return p.read_bytes() if p.is_file() else None


def test_protected_zones_not_hollowed():
    problems = check_rules_text(_read_rules())
    assert not problems, "受保護區疑似被掏空：\n" + "\n".join(problems) + "\n" + _HOW


def test_frozen_v2_files_not_shortened():
    problems = check_frozen(_read_repo)
    assert not problems, "\n".join(problems) + "\n" + _HOW


def _git_show(path: str) -> str | None:
    try:
        r = subprocess.run(
            ["git", "show", f"{ORIGIN_ANCHOR}:{path}"], cwd=REPO_ROOT,
            capture_output=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode("utf-8") if r.returncode == 0 and r.stdout else None


def retained_original_lines(zone_text: str, original_text: str) -> int:
    """原始檔實質行（≥20 字元，忽略空白差異）仍出現在該附錄內的數量。"""
    squeeze = lambda s: re.sub(r"\s+", "", s)
    hay = squeeze(zone_text)
    return sum(1 for l in original_text.split("\n") if len(l.strip()) >= 20 and squeeze(l) in hay)


def test_original_anchor_lines_still_retained():
    originals = {z: _git_show(f) for z, f in ORIGIN_FILE.items()}
    if any(v is None for v in originals.values()):
        pytest.skip(f"本環境取不到原始錨點 {ORIGIN_ANCHOR}（淺層 clone）；結構與 bytes 守衛仍照跑")
    zones = _zones(_read_rules())
    bad = []
    for z, floor in ORIGIN_RETAINED_MIN.items():
        n = retained_original_lines(zones[z], originals[z])
        if n < floor:
            bad.append(f"附錄 {z} 保留原始 {ORIGIN_FILE[z]} 實質行 {n} < 下限 {floor}")
    assert not bad, "\n".join(bad) + "\n" + _HOW


# ───────────────────────── 負控：掏空後必須轉紅 ─────────────────────────

def _cut_between(text: str, start_marker: str, end_marker: str) -> str:
    i = text.index(start_marker)
    j = text.index(end_marker, i + len(start_marker))
    return text[:i] + start_marker + "\n\n（已刪）\n\n" + text[j:]


def test_baseline_is_green_before_negative_controls():
    assert check_rules_text(_read_rules()) == []


def test_nc_appendix_b_section_hollowed():
    t = _read_rules()
    cut = _cut_between(t, "### 附錄 B §4 ", "### 附錄 B §5 ")
    assert any("附錄 B" in p for p in check_rules_text(cut))


def test_nc_appendix_a_s21_table_hollowed():
    t = _read_rules()
    i = t.index("### 2.1 SSOT")
    j = t.index("\n### ", i + 10)
    seg = t[i:j]
    stripped = "\n".join(l for l in seg.split("\n") if not l.startswith("|"))
    assert any("§2.1" in p for p in check_rules_text(t[:i] + stripped + t[j:]))


def test_nc_section4_item_removed():
    t = _read_rules()
    lines = t.split("\n")
    kept = [l for l in lines if not l.startswith("**反向禁令**")]
    assert len(kept) < len(lines)
    assert any("反向禁令" in p for p in check_rules_text("\n".join(kept)))


def test_nc_section3_limit_items_removed_k1():
    t = _read_rules()
    kept = [l for l in t.split("\n") if not re.match(r"^[1-5]\. \*\*(巡航只在|「自行處理」仍須|本批次外|≤5 行|客戶語言)", l)]
    assert len(kept) < len(t.split("\n"))
    assert any("K1" in p for p in check_rules_text("\n".join(kept)))


def test_nc_whole_appendix_c_truncated():
    t = _read_rules()
    i = t.index("## 附錄 C｜")
    assert any("附錄 C" in p for p in check_rules_text(t[: i + 4000]))


def test_nc_anchor_heading_renamed_or_order_changed():
    t = _read_rules()
    assert check_rules_text(t.replace("## 附錄 B｜", "## 附錄 X｜", 1))


def test_nc_frozen_file_truncated_or_missing():
    def truncated(rel):
        d = _read_repo(rel)
        return d[: len(d) // 2] if d else d
    assert check_frozen(truncated)
    assert check_frozen(lambda rel: None)


def test_nc_original_anchor_retention_counts_drop_when_zone_gutted():
    orig = _git_show("PROCESS.md")
    if orig is None:
        pytest.skip(f"本環境取不到原始錨點 {ORIGIN_ANCHOR}")
    zone = _zones(_read_rules())["B"]
    assert retained_original_lines(zone, orig) >= ORIGIN_RETAINED_MIN["B"]
    assert retained_original_lines(zone[: len(zone) // 4], orig) < ORIGIN_RETAINED_MIN["B"]


def test_nc_appendix_a_s2_subsection_hollowed():
    """O 7499259430(B)：§2 子節（§2.2–2.4）各自掏空也要紅，不被 §2.1 的量掩蓋。"""
    t = _read_rules()
    for head, nxt in (("### 2.2 ", "### 2.3 "), ("### 2.3 ", "### 2.4 ")):
        cut = _cut_between(t, head, nxt)
        assert any(head.strip("# ").strip() in p or "§2" in p for p in check_rules_text(cut)), head
    i = t.index("### 2.4 ")
    j = t.index("\n## ", i)
    assert check_rules_text(t[: i + 20] + t[j:])

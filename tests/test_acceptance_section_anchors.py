"""程式碼註解／docstring 引用 `ACCEPTANCE.md` 節號的錨點守衛（B6 之後第二批；AI2 派工）。

問題：許多 `.py` 在註解或 docstring 裡寫「`ACCEPTANCE.md` 7.2 丙」「ACCEPTANCE 七」「第八節 8.1」之類的指標，
目前沒有任何測試驗證這些節號存在；`ACCEPTANCE.md` 改號或刪節時，指標會靜默斷鏈。

做法：不寫死引用數量或檔案清單，每次現場掃描全部追蹤中的 `.py`，把「ACCEPTANCE 後面緊跟的節號」逐個解析：

* 中文大節（`七`、`第九節`）→ 必須有 `## 七、…` 標題；
* 小節（`7.2`、`8.3`）→ 必須有 `### 7.2 …` 標題（或同號加後綴如 `7.4-a` 的粗體段首）；
* 子項（`7.2 甲／乙／乙之二／丙`）→ 該小節內必須有 `**丙、…` 這類子項段首。

解析不到就紅，並印出檔案、行號、引用字樣。負控：刪掉一個被引用的節標題、改掉大節標題、
拿掉子項段首、塞一個假引用，守衛都要轉紅。
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCEPTANCE = ROOT / "ACCEPTANCE.md"

_CN = "一二三四五六七八九十"
# ACCEPTANCE（可帶 .md、反引號、括號、空白）後面緊跟的節號：大節（中文）或小節（N.M）；其後可再有小節與子項。
_REF = re.compile(
    r"ACCEPTANCE(?:\.md)?[\s`（(]{0,3}"
    r"(?:第\s*(?P<cn_sec>[" + _CN + r"]{1,3})\s*節|(?P<cn>[" + _CN + r"]{1,3})(?![" + _CN + r"\w])|(?P<num>\d+\.\d+(?:-[a-z])?))"
    r"(?:\s*(?P<num2>\d+\.\d+(?:-[a-z])?))?"
    r"(?:\s*(?P<sub>乙之二|[甲乙丙丁戊己]))?"
)


def tracked_py_files() -> list[Path]:
    try:
        out = subprocess.run(["git", "ls-files", "*.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        files = [ROOT / p for p in out.splitlines() if p]
    except Exception:  # noqa: BLE001 — 無 git 時退回掃描，不可靜默少看
        files = [p for p in ROOT.rglob("*.py") if ".venv" not in p.parts and "node_modules" not in p.parts]
    me = Path(__file__).resolve()
    return [p for p in files if p.resolve() != me]  # 本檔講解用的字樣不算引用


def find_refs(text: str) -> list[tuple[int, str, dict]]:
    refs = []
    for ln, line in enumerate(text.splitlines(), 1):
        for m in _REF.finditer(line):
            refs.append((ln, m.group(0).strip(), {k: v for k, v in m.groupdict().items() if v}))
    return refs


def _section_body(doc: str, num: str) -> str | None:
    """`### N.M …` 標題起到下一個 `##`／`###` 標題前；找不到回 None。"""
    m = re.search(r"^###\s+" + re.escape(num) + r"(?=[\s　])", doc, re.M)
    if not m:
        return None
    nxt = re.search(r"^#{2,3}\s", doc[m.end():], re.M)
    return doc[m.start(): m.end() + nxt.start()] if nxt else doc[m.start():]


def unresolved(ref: dict, doc: str) -> str | None:
    """回傳無法解析的原因；可解析回 None。"""
    cn = ref.get("cn_sec") or ref.get("cn")
    if cn and not re.search(r"^##\s+" + re.escape(cn) + r"、", doc, re.M):
        return f"缺大節標題 `## {cn}、`"
    for key in ("num", "num2"):
        num = ref.get(key)
        if not num:
            continue
        body = _section_body(doc, num)
        if body is None:
            # 後綴小節（如 7.4-a）以粗體段首登記，不是標題
            if not re.search(r"^\*\*" + re.escape(num) + r"(?=[\s　])", doc, re.M):
                return f"缺小節標題 `### {num}`"
            body = doc
        if key == ("num2" if ref.get("num2") else "num") and ref.get("sub"):
            if not re.search(r"\*\*" + re.escape(ref["sub"]) + r"、", body):
                return f"小節 {num} 內缺子項段首 `**{ref['sub']}、`"
    return None


def problems(files: dict[str, str], doc: str) -> list[str]:
    out = []
    for name, text in files.items():
        for ln, raw, ref in find_refs(text):
            why = unresolved(ref, doc)
            if why:
                out.append(f"{name}:{ln} 「{raw}」→ {why}")
    return out


def _real_files() -> dict[str, str]:
    return {str(p.relative_to(ROOT)): p.read_text("utf-8", errors="replace") for p in tracked_py_files()}


def test_every_acceptance_reference_in_python_comments_resolves():
    doc = ACCEPTANCE.read_text("utf-8")
    files = _real_files()
    refs = [r for text in files.values() for r in find_refs(text)]
    assert refs, "掃不到任何 ACCEPTANCE 節號引用：掃描範圍或樣式失效（守衛不可靜默空掃）"
    bad = problems(files, doc)
    assert not bad, "程式碼引用的 ACCEPTANCE.md 節號解析不到（改號／刪節時要同步改指標）：\n" + "\n".join(bad)


# ───────────────────────── 負控：必須轉紅 ─────────────────────────

def _doc() -> str:
    return ACCEPTANCE.read_text("utf-8")


def test_control_baseline_is_green_before_mutations():
    assert problems(_real_files(), _doc()) == []


def test_control_deleting_a_referenced_subsection_heading_turns_red():
    doc = _doc()
    files = _real_files()
    # 取現行引用中出現的第一個小節號當目標，不寫死節號
    target = next(ref["num"] for text in files.values() for _, _, ref in find_refs(text) if ref.get("num"))
    mutated = re.sub(r"^###\s+" + re.escape(target) + r"(?=[\s　]).*$", "", doc, count=1, flags=re.M)
    assert mutated != doc
    assert problems(files, mutated), f"刪掉 `### {target}` 標題守衛未轉紅"


def test_control_renaming_a_referenced_chapter_heading_turns_red():
    doc = _doc()
    files = _real_files()
    target = next(ref.get("cn") or ref["cn_sec"] for text in files.values() for _, _, ref in find_refs(text) if ref.get("cn") or ref.get("cn_sec"))
    mutated = re.sub(r"^##\s+" + re.escape(target) + r"、", "## 零、", doc, count=1, flags=re.M)
    assert mutated != doc
    assert problems(files, mutated), f"改掉 `## {target}、` 大節標題守衛未轉紅"


def test_control_removing_a_referenced_subitem_marker_turns_red():
    doc = _doc()
    files = _real_files()
    sub = next(ref["sub"] for text in files.values() for _, _, ref in find_refs(text) if ref.get("sub"))
    mutated = doc.replace("**" + sub + "、", "**（已刪）", 1)
    assert mutated != doc
    assert problems(files, mutated), f"拿掉子項段首 `**{sub}、` 守衛未轉紅"


def test_control_a_bogus_reference_is_flagged_and_a_good_one_is_not():
    doc = _doc()
    assert problems({"fake.py": "# 見 ACCEPTANCE.md 7.99 規則"}, doc), "不存在的小節未被抓到"
    assert problems({"fake.py": "# 見 ACCEPTANCE.md 第九十節"}, doc), "不存在的大節未被抓到"
    assert problems({"fake.py": "# 見 ACCEPTANCE 7.2 戊"}, doc), "不存在的子項未被抓到"
    assert problems({"fake.py": "# 見 ACCEPTANCE.md 7.2 丙"}, doc) == []
    assert problems({"fake.py": "# ACCEPTANCE.md 七、第八節 8.1"}, doc) == []

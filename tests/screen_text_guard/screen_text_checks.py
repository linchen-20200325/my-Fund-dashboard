# -*- coding: utf-8 -*-
"""畫面層內部備註外露守衛的檢查函式（純標準庫＋ repo 的 viewmodels／rules；**不 import streamlit**）。禁詞表在 `screen_text_terms.py`。"""

from __future__ import annotations

import ast
import importlib
import pathlib
import pkgutil
import re
from collections.abc import Mapping
from typing import Iterable, List, Sequence

import screen_text_terms as T

ROOT = pathlib.Path(__file__).resolve().parents[2]

_FORBIDDEN = tuple((n, re.compile(p)) for n, p, _pos, _neg in T.FORBIDDEN)
_PENDING_TERMS = tuple((n, re.compile(p)) for n, p, _pos in T.PENDING_RULING_TERMS)


# ───────────────────────── 檢查核心 ─────────────────────────

def _strip_whitelist(text: str, entries: Sequence[T.Entry]) -> str:
    """把整句逐字在白名單內的句子從畫面文字中拿掉（長句先；`SHORT_EXACT_ONLY` 的短句不做子字串移除）。"""
    for e in sorted(entries, key=lambda e: -len(e.sentence)):
        if e.id in T.SHORT_EXACT_ONLY:
            continue
        text = re.sub(e.rendered_regex, " ", text) if e.rendered_regex else text.replace(e.sentence, " ")
    return text


def on_screen(entry: T.Entry, blob: str) -> bool:
    """這一列白名單在畫面文字 `blob` 裡找得到嗎（有 `rendered_regex` 用它，否則逐字子字串）。"""
    return bool(re.search(entry.rendered_regex, blob, re.M)) if entry.rendered_regex else entry.sentence in blob


def find_leaks(text: str, *, maintained=T.MAINTAINED, pending=T.PENDING_RULING, forbidden=_FORBIDDEN, pending_terms=_PENDING_TERMS) -> List[str]:
    """回傳命中的名稱（空 list＝乾淨）。整句白名單先拿掉再掃。"""
    rest = _strip_whitelist(text, tuple(maintained) + tuple(pending))
    hits = [n for n, rx in forbidden if rx.search(rest)]
    hits += [n for n, rx in pending_terms if rx.search(rest)]
    return hits


def find_table_leaks(table: str, key: str, text: str, *, maintained=T.MAINTAINED, pending=T.PENDING_RULING, forbidden=_FORBIDDEN, pending_terms=_PENDING_TERMS) -> List[str]:
    """字樣表的單一格：**整句等於白名單 `static_text`、且 (表, 鍵) 是該列登記的位置**才放行（SF-2：同一句出現在未登記位置＝照樣判外露）。"""
    for e in tuple(maintained) + tuple(pending):
        if e.static_text == text and (table, key) in e.locs:
            return []
    hits = [n for n, rx in forbidden if rx.search(text)]
    hits += [n for n, rx in pending_terms if rx.search(text)]
    return hits


def stale_locations(rows, entries=T.MAINTAINED + T.PENDING_RULING, ui_v2_consts=None) -> List[tuple]:
    """逐一檢查每一列**已登記的位置**（不看全表）：該位置現在的文字必須等於 `static_text`；位置不存在、或已改字＝過期。
    `ui_v3` 列看 (表, 鍵)；`ui_v2` 列看 (檔案, 函式) 內的字串常數。`locs` 為空的列＝登記不完整，也算過期。"""
    where = {(table, key): text for table, key, text, _s, _n in rows}
    stale = []
    for e in entries:
        if not e.locs:
            stale.append((e.id, "未登記位置"))
            continue
        for loc in e.locs:
            if e.where == "ui_v2":
                consts = ui_v2_consts(*loc) if ui_v2_consts else function_constants(ROOT / loc[0], loc[1])
                if not any((e.source_text or e.sentence) in c for c in consts):
                    stale.append((e.id, loc))
            elif where.get(loc) != e.static_text:
                stale.append((e.id, loc))
    return stale


def check_controls(terms=T.FORBIDDEN, required=T.REQUIRED_FORBIDDEN_NAMES) -> None:
    """詞表自檢：每個詞的正控樣本必須命中、負控樣本必須不命中；`required` 內的名稱一個都不能少。不合 → AssertionError。"""
    names = {n for n, *_ in terms}
    missing = sorted(required - names)
    assert not missing, f"禁詞表少了必備詞：{missing}"
    for n, pattern, pos, neg in terms:
        rx = re.compile(pattern)
        assert rx.search(pos), f"{n}：正控樣本沒命中（詞表失效）"
        assert not rx.search(neg), f"{n}：負控樣本誤命中（詞表過寬）"


# ───────────────────────── 字樣表收集（執行期內省；不需要 streamlit） ─────────────────────────

def _wording_like(obj) -> bool:
    return all(hasattr(obj, a) for a in ("key", "text", "source"))


def collect_wording(*, include_private=False):
    """回傳 (表名, key, text, source_or_None, note_or_None) 清單：`ui_v3.viewmodels.*` 內所有 PendingWording 型表／`*WORDING*` 字串表／UNLOADED_TEXT，
    加上 `shared.ui_semantics.rules` 的規則表（`.text`／`.wording`、`.source`、`.note`）。"""
    import ui_v3.viewmodels as vm
    from shared.ui_semantics import rules

    out = []
    for m in pkgutil.iter_modules(vm.__path__):
        mod = importlib.import_module(f"ui_v3.viewmodels.{m.name}")
        for name, value in vars(mod).items():
            if name.startswith("__") or (name.startswith("_") and not include_private):
                continue   # 私有原始清單（`_LIST` 等）由公開表 `_index(...)` 建出，位置只登記公開表；孤兒檢查見 `private_orphans`
            if isinstance(value, Mapping):
                for k, x in value.items():
                    if _wording_like(x):
                        out.append((f"{m.name}.{name}", x.key, x.text, x.source, None))
                    elif "WORDING" in name and isinstance(x, str):
                        out.append((f"{m.name}.{name}", k, x, None, None))
            elif isinstance(value, tuple) and value and all(_wording_like(x) for x in value):
                out.extend((f"{m.name}.{name}", x.key, x.text, x.source, None) for x in value)
            elif name == "UNLOADED_TEXT" and isinstance(value, str):
                out.append((f"{m.name}.{name}", name, value, None, None))
    for key, x in rules.APPROVED_WORDING.items():
        out.append(("rules.APPROVED_WORDING", key, x.text, x.source, None))
    for name in dir(rules):
        value = getattr(rules, name)
        if isinstance(value, Mapping) and value and all(hasattr(x, "wording") and hasattr(x, "source") for x in value.values()):
            for key, x in value.items():
                out.append((f"rules.{name}", key, x.wording, x.source, getattr(x, "note", None)))
    return [r for r in out if isinstance(r[2], str)]   # `wording=None`（刻意不寫字的規則列）沒有畫面文字


def private_orphans():
    """私有清單裡、但公開表沒有同 (鍵, 文字) 的列（＝掃描會漏的東西）。正常為空。"""
    public = {(k, x) for _t, k, x, *_ in collect_wording()}
    return [(t, k, x[:40]) for t, k, x, *_ in collect_wording(include_private=True) if (k, x) not in public]


def function_constants(path: pathlib.Path, func: str) -> List[str]:
    """`path` 內名為 `func` 的函式裡所有字串常數（找不到函式回空 list）。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == func:
            out.extend(c.value for c in ast.walk(n) if isinstance(c, ast.Constant) and isinstance(c.value, str))
    return out


def dedupe_texts(rows) -> List[tuple]:
    seen, out = set(), []
    for table, key, text, _src, _note in rows:
        if (table.split(".")[-1], key, text) in seen:
            continue
        seen.add((table.split(".")[-1], key, text))
        out.append((table, key, text))
    return out


def source_strings(rows, *, min_len=8) -> List[str]:
    """所有 `source`／`note` 字串（去重、過短者略過）：這些是給審稿者看的，**不得出現在畫面**。"""
    s = set()
    for _t, _k, _x, src, note in rows:
        for v in (src, note):
            if isinstance(v, str) and len(v) >= min_len:
                s.add(v)
    return sorted(s)


# ───────────────────────── 靜態輔助（頁面層硬寫字串） ─────────────────────────

def page_string_constants(root=ROOT) -> List[tuple]:
    """`ui_v3/pages/*.py` 的非 docstring 字串常數：(檔名, 字串)。頁面層不該自己寫文案（文案住在 viewmodels 的字樣表）。"""
    out = []
    for path in sorted((root / "ui_v3" / "pages").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        doc = set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body \
                    and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant) \
                    and isinstance(n.body[0].value.value, str):
                doc.add(id(n.body[0].value))
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc \
                    and not re.fullmatch(r"[a-z][a-z0-9_]*", n.value):   # 字樣表的鍵（snake_case 識別字）不是畫面文字
                out.append((path.name, n.value))
    return out


def source_constants(path: pathlib.Path) -> List[str]:
    """某個 .py 的所有字串常數（含 docstring；相鄰字面值已由 parser 串接）。給白名單「必須對得回原始碼」用。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]

"""來源授權登記簿讀取與公開閘（fail-closed）。單一真相＝`config/source_license.json`。

規則：
* 單位 `unit`＝`<table>:<series／symbol>`；允許 `<table>:*` 表級登記（精確登記優先於萬用）。
* 未登記、class 不在 `public_allowed_classes`、或 allowed 項缺證據欄 → **unknown＝不得公開**。
* open_attrib 另須 `attribution_text`／`required_in`（顯名可測試化）。
本模組只做判定，不讀不寫任何資料。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REGISTRY_PATH = Path(__file__).resolve().parent.parent / "config" / "source_license.json"


def load_registry(path: Path | None = None) -> dict[str, Any]:
    """讀登記簿；檔缺／壞 → raise（Fail Loud，不靜默放行）。"""
    p = path or _REGISTRY_PATH
    reg = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(reg, dict) or "entries" not in reg:
        raise ValueError(f"來源授權登記簿格式錯誤：{p}")
    return reg


def _find_entry(reg: dict[str, Any], unit: str) -> dict[str, Any] | None:
    table = unit.split(":", 1)[0]
    exact = wildcard = None
    for e in reg.get("entries", []):
        u = e.get("unit")
        if u == unit:
            exact = e
        elif u == f"{table}:*":
            wildcard = e
    return exact or wildcard


def classify(unit: str, reg: dict[str, Any] | None = None) -> tuple[str, str]:
    """回 (有效 class, 理由)。缺證據 → 回落 unknown。"""
    reg = reg or load_registry()
    e = _find_entry(reg, unit)
    if e is None:
        return reg.get("default_class", "unknown"), "未登記"
    cls = str(e.get("class") or reg.get("default_class", "unknown"))
    if cls in reg.get("public_allowed_classes", []):
        need = list(reg.get("entry_required_for_allowed", []))
        if cls == "open_attrib":
            need += list(reg.get("entry_required_for_open_attrib", []))
        missing = [k for k in need if not str(e.get(k) or "").strip()]
        if missing:
            return "unknown", f"已登記為 {cls} 但缺證據欄 {missing} → 回落 unknown"
    return cls, str(e.get("basis") or "")


def is_public_allowed(unit: str, reg: dict[str, Any] | None = None) -> bool:
    reg = reg or load_registry()
    cls, _ = classify(unit, reg)
    return cls in reg.get("public_allowed_classes", [])

"""來源授權登記簿讀取與公開閘（fail-closed）。單一真相＝`config/source_license.json`。

規則：
* 單位 `unit`＝`<table>:<series／symbol>`；允許 `<table>:*` 表級登記（精確登記優先於萬用）。
* 未登記、class 不在 `public_allowed_classes`、或 allowed 項缺證據欄 → **unknown＝不得公開**。
* open_attrib 另須 `attribution_text`／`required_in`（顯名可測試化）。
本模組只做判定，不讀不寫任何資料。
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any
from shared.tw_time import taipei_today as _taipei_today  # 台北今日 SSOT（P1 PR-5b）

_REGISTRY_PATH = Path(__file__).resolve().parent.parent / "config" / "source_license.json"


def load_registry(path: Path | None = None) -> dict[str, Any]:
    """讀登記簿；檔缺／壞 → raise（Fail Loud，不靜默放行）。"""
    p = path or _REGISTRY_PATH
    reg = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(reg, dict) or "entries" not in reg:
        raise ValueError(f"來源授權登記簿格式錯誤：{p}")
    seen: set[str] = set()
    for e in reg["entries"]:
        u = e.get("unit")
        if not u or u in seen:                      # 同 unit 重複登記＝歧義 → Fail Loud，不取其一
            raise ValueError(f"來源授權登記簿 unit 缺漏或重複：{u!r}")
        seen.add(u)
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


UNKNOWN = "unknown"   # 硬編：未登記／缺證據／過期一律此值，不讀登記簿的任何「預設」欄（防被改成放行）


def allowed_columns(unit: str, reg: dict[str, Any] | None = None) -> list[str] | None:
    """登記簿 `columns_allowed`（欄級白名單）；未設回 None（None＝不做欄投影；own_content 另由 classify 強制必填）。"""
    reg = reg or load_registry()
    e = _find_entry(reg, unit)
    cols = (e or {}).get("columns_allowed")
    if not isinstance(cols, list):
        return None
    return [str(c) for c in cols if str(c).strip()]


def classify(unit: str, reg: dict[str, Any] | None = None, today: date | None = None) -> tuple[str, str]:
    """回 (有效 class, 理由)。未登記、缺證據欄、`review_by` 過期或格式不可解析 → 回落 unknown（fail-closed）。"""
    reg = reg or load_registry()
    e = _find_entry(reg, unit)
    if e is None:
        return UNKNOWN, "未登記"
    cls = str(e.get("class") or UNKNOWN)
    if cls in reg.get("public_allowed_classes", []):
        need = list(reg.get("entry_required_for_allowed", []))
        if cls == "open_attrib":
            need += list(reg.get("entry_required_for_open_attrib", []))
        missing = [k for k in need if not str(e.get(k) or "").strip()]
        if missing:
            return UNKNOWN, f"已登記為 {cls} 但缺證據欄 {missing} → 回落 unknown"
        if cls == "own_content" and not allowed_columns(unit, reg):
            return UNKNOWN, "own_content 缺 columns_allowed（欄級白名單；未登記欄＝排除）→ 回落 unknown"
        try:
            due = date.fromisoformat(str(e["review_by"]).strip())
        except (ValueError, KeyError):
            return UNKNOWN, f"已登記為 {cls} 但 review_by 無法解析為 YYYY-MM-DD → 回落 unknown"
        if due < (today or _taipei_today()):
            return UNKNOWN, f"已登記為 {cls} 但 review_by={due} 已過期（須重新複核）→ 回落 unknown"
    return cls, str(e.get("basis") or "")


def is_public_allowed(unit: str, reg: dict[str, Any] | None = None, today: date | None = None) -> bool:
    reg = reg or load_registry()
    cls, _ = classify(unit, reg, today)
    return cls in reg.get("public_allowed_classes", [])


# 永不得進入「本機維持現況」清單的類別（程式硬編，不讀登記簿；防被改成放行受限來源）
NEVER_STATUS_QUO = frozenset({"tos_restricted", "third_party_licensed", "unknown", "third_party_identifier_nv"})


def _never_status_quo(c: str) -> bool:
    """受限／未判定類，以及一切 `*_nv`（NV 風險類）：本機亦不得以『維持現況』名義落地（不創設本機例外）。"""
    return c in NEVER_STATUS_QUO or c.endswith("_nv")


def local_status_quo_classes(reg: dict[str, Any] | None = None) -> list[str]:
    """本機匯出『維持現況』可落地的 class（**非權利授予**；NV 風險照記）。

    登記簿 `local_export_status_quo_classes` 未設 → 回落 `public_allowed_classes`（fail-closed）。
    程式硬編濾除 `NEVER_STATUS_QUO` 與任何 `*_nv` 類：即使登記簿被誤加，也不會落地（縱深防禦）。
    """
    reg = reg or load_registry()
    cls = reg.get("local_export_status_quo_classes")
    base = cls if isinstance(cls, list) else reg.get("public_allowed_classes", [])
    return [str(c) for c in base if not _never_status_quo(str(c))]


def is_local_exportable(unit: str, reg: dict[str, Any] | None = None, today: date | None = None) -> bool:
    """本機匯出閘：與公開閘同為 fail-closed（未登記／unknown／tos_restricted／third_party_licensed 一律不落地）。

    差別只在可放行的 class 集合（`local_status_quo_classes`）：登記簿明列的類別維持本機現況落地、**不得公開**；
    列入不構成任何本機權利授予或合法宣稱（NV 風險照記，GPT c7567881660）。證據欄／review_by 規則沿用 `classify`。
    """
    reg = reg or load_registry()
    cls, _ = classify(unit, reg, today)
    return cls in local_status_quo_classes(reg)


def expiring_soon(reg: dict[str, Any] | None = None, today: date | None = None,
                  within_days: int = 30) -> list[dict[str, Any]]:
    """目前仍可公開、但 `review_by` 在 `within_days` 天內到期的單位（到期前預警；O #1511 c7552905976 第 12 點(b)）。

    只列「現在仍放行」者（已過期者已被 classify 排除，另由 excluded_by_license 揭露）；
    `days_left` 為 0 表示今天最後一天。結果依到期日、unit 排序（穩定可測）。
    """
    reg = reg or load_registry()
    t = today or _taipei_today()
    out: list[dict[str, Any]] = []
    for e in reg.get("entries", []):
        unit = str(e.get("unit") or "")
        if not unit or not is_public_allowed(unit, reg, t):
            continue
        try:
            due = date.fromisoformat(str(e["review_by"]).strip())
        except (ValueError, KeyError):
            continue
        left = (due - t).days
        if 0 <= left <= within_days:
            out.append({"unit": unit, "review_by": due.isoformat(), "days_left": left})
    return sorted(out, key=lambda r: (r["review_by"], r["unit"]))


def attribution_for(unit: str, reg: dict[str, Any] | None = None) -> dict[str, str] | None:
    """open_attrib 單位的顯名資訊（供匯出寫入 export_meta）；非 open_attrib 回 None。"""
    reg = reg or load_registry()
    e = _find_entry(reg, unit)
    if not e or e.get("class") != "open_attrib":
        return None
    return {k: str(e.get(k) or "") for k in ("unit", "attribution_text", "license_id", "dataset_url", "required_in")}

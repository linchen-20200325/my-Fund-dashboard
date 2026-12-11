# -*- coding: utf-8 -*-
"""append_points 必帶來源（AI2 12/11）：與回填鏈同一個 persist_gate；缺來源／未核來源 fail-closed；
手動 CSV＝使用者自有資料可寫私有儲存；隔離關閉（回滾）行為同舊版。合成資料、全離線。"""
from __future__ import annotations

import pytest

from services import nav_history_gs as M
from shared import restricted_sources as RS
from tests.test_nav_history_gs import _FakeSheet, _FakeWS


def _pts(n=3, **extra):
    return [{"code": "AAA11", "nav": 10.0 + i, "nav_date": f"2024-01-0{i + 1}", "fund_name": "X", **extra}
            for i in range(n)]


def _rows(sh):
    return len(sh._ws.rows) - 1   # 扣表頭


@pytest.mark.isolation_default
@pytest.mark.parametrize("src", [None, "", "some_new_source", "cache_migration"])
def test_missing_or_unknown_source_is_refused_fail_closed(src):
    sh = _FakeSheet()
    out = M.append_points(_pts(), source=src, _sheet=sh)
    assert out["written"] == 0 and _rows(sh) == 0
    assert list(out["refused"].values())[0]["reason_code"] == RS.SOURCE_RIGHTS_UNVERIFIED
    assert out["skipped"] == 3


@pytest.mark.isolation_default
@pytest.mark.parametrize("src", ["moneydj", "fundclear", "yahoo(ISIN)", "tcb_moneydj"])
def test_isolated_sources_refused_with_isolation_code(src):
    sh = _FakeSheet()
    out = M.append_points(_pts(), source=src, _sheet=sh)
    assert out["written"] == 0 and _rows(sh) == 0
    assert all(v["reason_code"] == RS.REASON for v in out["refused"].values())


@pytest.mark.isolation_default
def test_user_upload_is_allowed_private_store_only():
    sh = _FakeSheet()
    out = M.append_points(_pts(), source="user_upload", _sheet=sh)
    assert out["written"] == 3 and _rows(sh) == 3 and "refused" not in out


@pytest.mark.isolation_default
def test_per_point_label_overrides_batch_and_mixed_batch_writes_only_allowed():
    sh = _FakeSheet()
    pts = _pts(2, src_label="user_upload") + [dict(p, src_label="moneydj", nav_date=f"2024-02-0{i + 1}")
                                              for i, p in enumerate(_pts(2))]
    out = M.append_points(pts, source="moneydj", _sheet=sh)
    assert out["written"] == 2 and _rows(sh) == 2
    assert out["refused"]["moneydj"]["n"] == 2 and out["skipped"] >= 2


@pytest.mark.isolation_default
def test_csv_import_uses_user_upload_label():
    sh = _FakeSheet()
    r = M.import_csv_text("AAA11", "日期,淨值\n2024/01/02,10.5\n2024/01/03,10.6\n", _sheet=sh)
    assert r["written"] == 2 and _rows(sh) == 2


@pytest.mark.isolation_default
def test_append_point_single_needs_label_too():
    sh = _FakeSheet()
    assert M.append_point("AAA11", 10.0, "2024-01-02", _sheet=sh) is False
    assert M.append_point("AAA11", 10.0, "2024-01-02", src_label="user_upload", _sheet=sh) is True


def test_rollback_switch_keeps_old_behavior(monkeypatch):
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    sh = _FakeSheet()
    out = M.append_points(_pts(), _sheet=sh)          # 不帶來源也照舊寫入
    assert out["written"] == 3 and "refused" not in out


@pytest.mark.isolation_default
def test_all_production_callers_pass_a_source_label():
    """靜態守衛：生產碼的 append_points 呼叫都帶 source=（或 append_fn 包裝），不靠預設。"""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    files = ["ui/helpers/nav_history_hook.py", "ui/tab_manage.py", "services/fundclear_backfill.py",
             "scripts/migrate_nav_caches_to_sheet.py", "scripts/accumulate_nav_tw.py"]
    for f in files:
        txt = (root / f).read_text(encoding="utf-8")
        assert re.search(r"(?:_gs_append|append_points)\([^)]*source=", txt), f
    store = (root / "services/nav_history_store.py").read_text(encoding="utf-8")
    assert '"src_label": src' in store


# ── G1 should-fix①：user_upload 維持程式常數、放行集合與呼叫點不得擴充 ──────────────────────────
def test_user_upload_allow_set_is_frozen_and_call_sites_are_exactly_two():
    import re
    from pathlib import Path
    assert RS._PERSIST_OWN_DATA == frozenset({"user_upload"})      # 放行集合不得擴充（擴充須走 registry Gate）
    root = Path(__file__).resolve().parents[1]
    hits = []
    for p in root.rglob("*.py"):
        rel = p.relative_to(root).as_posix()
        if rel.startswith(("tests/", ".git/")) or "/.venv/" in rel or rel.startswith(("venv/", ".venv/")):
            continue
        n = len(re.findall(r"source\s*=\s*[\"']user_upload[\"']|src_label\s*=\s*[\"']user_upload[\"']",
                           p.read_text(encoding="utf-8", errors="ignore")))
        if n:
            hits.append((rel, n))
    assert sorted(hits) == [("services/nav_history_gs.py", 1), ("ui/tab_manage.py", 1)], hits

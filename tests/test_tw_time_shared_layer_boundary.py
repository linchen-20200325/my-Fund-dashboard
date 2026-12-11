"""共用層兩處原 naive now() 的台北時區邊界測試（UTC 16:00–24:00＝台北已隔日）。

- repositories/snapshot_repository.save_all_ledgers_snapshot 的 updated_at
- repositories/fund/fund_orchestration.fetch_fund_from_moneydj_url 的 _moneydj_fetched_at
雲端 Streamlit 跑 UTC；naive now() 在此區間會比台北慢一天。
"""
from __future__ import annotations

import pytest
from freezegun import freeze_time

UTC_BOUNDARY_CASES = [
    ("2026-12-10T16:00:00+00:00", "2026-12-11T00:00:00"),
    ("2026-12-10T16:30:00+00:00", "2026-12-11T00:30:00"),
    ("2026-12-10T23:59:59+00:00", "2026-12-11T07:59:59"),
]


class _WS:
    def __init__(self):
        self.updates = []

    def clear(self):
        return None

    def update(self, range_name=None, values=None, value_input_option=None):
        self.updates.append(values)


class _Led:
    def to_dict(self):
        return {"fund_code": "TLZF9", "currency": "USD"}


def _snapshot_updated_at(monkeypatch) -> str:
    from repositories import snapshot_repository as sr

    ws = _WS()
    monkeypatch.setattr(sr, "ensure_state_worksheet", lambda c, s, *a, **k: ws)
    n = sr.save_all_ledgers_snapshot(object(), "sid", {"p1::TLZF9": _Led()})
    assert n == 1
    return ws.updates[-1][1][-1]


@pytest.mark.parametrize("utc,expect", UTC_BOUNDARY_CASES)
def test_snapshot_updated_at_is_taipei(monkeypatch, utc, expect):
    with freeze_time(utc):
        got = _snapshot_updated_at(monkeypatch)
    assert got == expect + "+08:00"


@pytest.mark.parametrize("utc,expect", UTC_BOUNDARY_CASES)
def test_moneydj_fetched_at_is_taipei(utc, expect):
    from repositories.fund.fund_orchestration import fetch_fund_from_moneydj_url

    with freeze_time(utc):
        r = fetch_fund_from_moneydj_url("")  # 空輸入走無法解析分支，不連外
    assert r["_moneydj_fetched_at"] == expect.replace("T", " ")


def test_mutation_naive_would_be_red(monkeypatch):
    """突變：若退回 naive now()（UTC），同一固定時刻會落在台北前一天 → 斷言必紅。"""
    import datetime as dt

    with freeze_time("2026-12-10T16:30:00+00:00"):
        naive = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    assert naive != "2026-12-11 00:30:00"

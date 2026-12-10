"""BL-0298 重現：部分來源取數（`requests.get`／`urlopen` 直呼）不經 `infra.source_backoff` 主機冷卻，
同一來源回 403 之後，每次重跑仍會再打一次；走 `infra.proxy.fetch_url` 的路徑則第二次一個封包都不發。

形狀：沿用 xview 特徵化測試——「現況」以一般測試釘住（對照組＝走冷卻的路徑），「期望」以 strict xfail 記下，
修好後 xfail 轉 XPASS(strict)→紅，逼修的人把它改成一般測試。不連網（requests.get／fetch_url 皆以假函式替換）。
"""
import pytest

import repositories.fund.sources as S
from infra import source_backoff as SB


class _R403:
    status_code = 403
    text = ""

    def json(self):
        raise ValueError("no json")


@pytest.fixture(autouse=True)
def _clean_backoff():
    SB.reset_all()
    yield
    SB.reset_all()


def _fake_session(calls):
    class _Sess:
        headers = {}

        def get(self, url, *a, **k):
            calls.append(url)
            return _R403()

        def close(self):
            pass

        def mount(self, *a, **k):
            pass

    return _Sess()


def test_control_group_fetch_url_path_skips_when_host_in_cooldown(monkeypatch):
    """對照組：經 `infra.proxy.fetch_url` 的路徑，host 在冷卻 → 一個封包都不發。
    注入點是 fetch_url 真正送出的 `_get_thread_session().get`（raising=True，符號不存在會直接報錯，
    不會空轉）；下一個測試用 bypass_backoff=True 證明注入確實會被呼叫到。"""
    import infra.proxy as P
    calls = []
    monkeypatch.setattr(P, "_get_thread_session", lambda: _fake_session(calls), raising=True)
    url = "https://example-cooldown.test/x"
    SB.record_failure(SB.source_key(url), "blocked")
    assert SB.should_skip(SB.source_key(url))[0] is True
    assert P.fetch_url(url, retries=1) is None
    assert calls == []


def test_control_group_injection_is_effective_when_cooldown_bypassed(monkeypatch):
    """防空轉：同一注入點，bypass_backoff=True（等同「fetch_url 忽略冷卻」突變）→ 假 session 被呼叫，
    所以上一條的 calls==[] 真的是冷卻造成，不是注入無效。全程假 session，0 連線。"""
    import infra.proxy as P
    calls = []
    monkeypatch.setattr(P, "_get_thread_session", lambda: _fake_session(calls), raising=True)
    url = "https://example-cooldown.test/x"
    SB.record_failure(SB.source_key(url), "blocked")
    P.fetch_url(url, retries=1, bypass_backoff=True)
    assert len(calls) >= 1


def _count_cnyes_calls(monkeypatch):
    calls = []

    def fake_get(url, *a, **k):
        calls.append(url)
        return _R403()

    monkeypatch.setattr(S.requests, "get", fake_get)
    S.fetch_div_cnyes("TLZF9")
    S.fetch_div_cnyes("TLZF9")
    return calls


def test_current_behaviour_direct_requests_get_is_called_every_rerun(monkeypatch):
    """現況（釘住，不代表正確）：`fetch_div_cnyes` 直呼 `requests.get`，403 之後下一次仍會再打。"""
    host_key = SB.source_key(S._CNYES_FUND_API)
    calls = _count_cnyes_calls(monkeypatch)
    assert len(calls) == 2
    assert SB.should_skip(host_key)[0] is False     # 沒有任何東西把它打進冷卻


@pytest.mark.xfail(strict=True, reason="BL-0298：直呼來源未經主機冷卻；修好（改走 fetch_url 或記錄冷卻）後此條 XPASS→請改一般測試")
def test_desired_second_call_is_skipped_after_403(monkeypatch):
    calls = _count_cnyes_calls(monkeypatch)
    assert len(calls) == 1

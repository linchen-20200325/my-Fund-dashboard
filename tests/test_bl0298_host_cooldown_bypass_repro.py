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


def test_control_group_fetch_url_path_skips_second_call_after_403(monkeypatch):
    """對照組：經 `infra.proxy.fetch_url` 的路徑，403 後同 host 進入冷卻，第二次不發請求。"""
    import infra.proxy as P
    calls = []

    class _Sess:
        def get(self, *a, **k):
            calls.append(a[0] if a else k.get("url"))
            return _R403()

        def close(self):
            pass

        headers = {}

        def mount(self, *a, **k):
            pass

    try:
        monkeypatch.setattr(P, "_build_session", lambda *a, **k: _Sess(), raising=False)
    except Exception:
        pytest.skip("infra.proxy 內部 session 建構點與預期不同；對照組不適用")
    SB.record_failure(SB.source_key("https://example-cooldown.test/x"), "blocked_403")
    assert SB.should_skip(SB.source_key("https://example-cooldown.test/x"))[0] is True
    assert P.fetch_url("https://example-cooldown.test/x", retries=1) is None
    assert calls == []          # 冷卻中一個封包都不發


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

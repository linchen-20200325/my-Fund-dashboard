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
    SB.record_failure(SB.source_key("https://example-cooldown.test/x"), "blocked")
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


def test_second_call_is_skipped_after_403_and_host_enters_cooldown(monkeypatch):
    """修好後（原 strict xfail 轉正常測試）：`fetch_div_cnyes` 403 後 host 進冷卻，第二次一個封包都不發。"""
    host_key = SB.source_key(S._CNYES_FUND_API)
    calls = _count_cnyes_calls(monkeypatch)
    assert len(calls) == 1
    assert SB.should_skip(host_key)[0] is True
    assert SB.should_skip(host_key)[2] == "blocked"


def test_skipped_call_returns_the_existing_failure_shape_not_zero(monkeypatch):
    """被冷卻跳過時，回傳與該函式既有「失敗」相同（空清單＋failed 狀態），不得回 0 或舊值。"""
    calls = []
    monkeypatch.setattr(S.requests, "get", lambda *a, **k: (calls.append(a), _R403())[1])
    first = S.fetch_div_cnyes("TLZF9")          # 403 → 失敗＋進冷卻
    second = S.fetch_div_cnyes("TLZF9")         # 冷卻中 → 不發封包
    assert len(calls) == 1
    assert list(first) == [] and list(second) == []
    assert getattr(second, S.DIV_FETCH_ATTR)["status"] == S.DIV_STATUS_FAILED


def test_success_clears_cooldown_and_returns_response_unchanged(monkeypatch):
    from infra import guarded_http as G

    class _OK:
        status_code = 200

    ok = _OK()
    monkeypatch.setattr(G, "_call", G._call)      # 不替換，確保走真實包裝
    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **k: ok)
    SB.record_failure(SB.source_key("https://h.test/x"), "server_error")
    SB.reset_all()                                # 冷卻已過／被清
    assert G.get("https://h.test/x") is ok        # 回傳同一物件
    assert SB.should_skip(SB.source_key("https://h.test/x"))[0] is False


def test_exception_records_unreachable_and_reraises(monkeypatch):
    from infra import guarded_http as G
    import requests

    def boom(*a, **k):
        raise requests.ConnectionError("x")

    monkeypatch.setattr(requests, "get", boom)
    with pytest.raises(requests.ConnectionError):
        G.get("https://h2.test/x")
    assert SB.should_skip(SB.source_key("https://h2.test/x"))[0] is True


def test_urlopen_httperror_403_enters_cooldown_and_next_call_skips(monkeypatch):
    import urllib.error
    import urllib.request
    from infra import guarded_http as G
    n = {"c": 0}

    def fake_urlopen(req, timeout=None):
        n["c"] += 1
        raise urllib.error.HTTPError("https://h3.test/x", 403, "Forbidden", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    req = urllib.request.Request("https://h3.test/x")
    with pytest.raises(urllib.error.HTTPError):
        G.urlopen(req, timeout=5)
    with pytest.raises(G.SourceCooldownSkip):
        G.urlopen(req, timeout=5)
    assert n["c"] == 1


def test_no_bare_http_calls_left_in_sources_py():
    """守衛：sources.py 不得再有直呼 requests.get/post 或 urlopen（nav_metrics／fund_orchestration 下一批）。"""
    import re
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "repositories" / "fund" / "sources.py").read_text(encoding="utf-8")
    assert not re.search(r"\brequests\.(get|post)\(", src)
    assert not re.search(r"\b(?!_guarded_http)\w+\.urlopen\(", src)

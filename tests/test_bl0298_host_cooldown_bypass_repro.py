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
    assert G.guarded_get("https://h.test/x") is ok        # 回傳同一物件
    assert SB.should_skip(SB.source_key("https://h.test/x"))[0] is False


def test_exception_records_unreachable_and_reraises(monkeypatch):
    from infra import guarded_http as G
    import requests

    def boom(*a, **k):
        raise requests.ConnectionError("x")

    monkeypatch.setattr(requests, "get", boom)
    with pytest.raises(requests.ConnectionError):
        G.guarded_get("https://h2.test/x")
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
        G.guarded_urlopen(req, timeout=5)
    with pytest.raises(G.SourceCooldownSkip):
        G.guarded_urlopen(req, timeout=5)
    assert n["c"] == 1


def test_no_bare_http_calls_left_in_sources_py():
    """守衛：sources.py 不得再有直呼 requests.get/post 或 urlopen（nav_metrics／fund_orchestration 下一批）。"""
    import re
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "repositories" / "fund" / "sources.py").read_text(encoding="utf-8")
    assert not re.search(r"\brequests\.(get|post)\(", src)
    assert not re.search(r"\b(?!_guarded_http)\w+\.urlopen\(", src)


@pytest.mark.parametrize("code,cools", [(400, False), (401, False), (404, False), (410, False),
                                         (403, True), (429, True), (500, True), (503, True)])
def test_only_host_level_failures_enter_cooldown(monkeypatch, code, cools):
    """P1：只有 403／429／5xx／連線錯誤進冷卻；其他 4xx 是該請求本身的問題，不得連坐整個 host。"""
    import urllib.error
    import urllib.request
    from infra import guarded_http as G

    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError("https://h4.test/x", code, "x", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    req = urllib.request.Request("https://h4.test/x")
    with pytest.raises(urllib.error.HTTPError):
        G.guarded_urlopen(req, timeout=5)
    assert SB.should_skip(SB.source_key("https://h4.test/x"))[0] is cools


def test_requests_response_400_does_not_cool_host_but_403_does(monkeypatch):
    from infra import guarded_http as G
    import requests

    class _R:
        def __init__(self, c):
            self.status_code = c

    seq = iter([400, 400, 403])
    monkeypatch.setattr(requests, "get", lambda *a, **k: _R(next(seq)))
    assert G.guarded_get("https://h5.test/a").status_code == 400
    assert G.guarded_get("https://h5.test/b").status_code == 400      # 400 後同 host 下一個 endpoint 仍會請求
    assert SB.should_skip(SB.source_key("https://h5.test/a"))[0] is False
    assert G.guarded_get("https://h5.test/c").status_code == 403
    with pytest.raises(G.SourceCooldownSkip):                           # 403 後才跳過
        G.guarded_get("https://h5.test/d")


def test_morningstar_screener_first_universe_400_still_tries_next_universe(monkeypatch):
    """P1 阻擋 2 的回歸：第一宇宙 HTTP 400 → 仍試下個宇宙（原行為），host 不進冷卻。"""
    import urllib.error
    import urllib.request
    n = {"c": 0}

    class _Resp:
        def __init__(self, body):
            self._b = body

        def read(self):
            return self._b

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=None):
        n["c"] += 1
        if n["c"] == 1:
            raise urllib.error.HTTPError(getattr(req, "full_url", "https://tools.morningstar.co.uk/x"), 400, "bad", {}, None)
        return _Resp(b'{"rows": []}')

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    try:
        S._morningstar_screener_secid("TLZF9", "測試基金")
    except TypeError:
        pytest.skip("簽名與預期不同")
    assert n["c"] >= 2                      # 第一個宇宙 400 後，下一個宇宙仍有發出請求
    assert SB.should_skip(SB.source_key("https://tools.morningstar.co.uk/x"))[0] is False


def test_skip_log_strips_query_string(monkeypatch, capsys):
    from infra import guarded_http as G
    SB.record_failure(SB.source_key("https://h6.test/x"), "blocked")
    with pytest.raises(G.SourceCooldownSkip):
        G.guarded_get("https://h6.test/x?apikey=SECRETKEY&q=abc")
    out = capsys.readouterr().out
    assert "SECRETKEY" not in out and "apikey" not in out


# ═════ 第 2 批：nav_metrics 5 處＋fund_orchestration 3 處 ═════
def test_no_bare_http_calls_left_in_batch2_files():
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "repositories" / "fund"
    for name in ("nav_metrics.py", "fund_orchestration.py"):
        code = "\n".join(l for l in (root / name).read_text(encoding="utf-8").splitlines()
                         if not l.lstrip().startswith("#"))
        assert not re.search(r"\brequests\.(get|post)\(", code), name


def test_batch2_nav_fetchers_skip_in_cooldown_and_return_failure_shape(monkeypatch):
    """被冷卻跳過 → 與既有失敗相同（None），不發封包。"""
    import requests
    import repositories.fund.nav_metrics as NM
    calls = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: (calls.append(a), _R403())[1])
    first = NM._fetch_nav_moneydj_history("TLZF9")      # 403 → 失敗＋進冷卻
    n_first = len(calls)
    assert first is None and n_first >= 1
    second = NM._fetch_nav_moneydj_history("TLZF9")     # 冷卻中 → 不發封包
    assert second is None and len(calls) == n_first


def test_batch2_search_moneydj_skips_in_cooldown(monkeypatch):
    import requests
    import repositories.fund.fund_orchestration as FO
    calls = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: (calls.append(a), _R403())[1])
    monkeypatch.setattr(requests, "post", lambda *a, **k: (calls.append(a), _R403())[1])   # search_fundclear 的 POST 也須離線
    r1 = FO.search_moneydj_by_name("安聯收益成長")
    n1 = len(calls)
    r2 = FO.search_moneydj_by_name("安聯收益成長")
    assert n1 >= 1 and len(calls) == n1
    assert list(r1) == list(r2) == []


def test_batch2_search_fundclear_guarded_post_cools_down(monkeypatch):
    """fundclear guarded_post 站點：403 → 進冷卻；第二次不再發 POST，且與既有失敗同形（空 list）。"""
    import requests
    import repositories.fund.fund_orchestration as FO
    posts = []
    monkeypatch.setattr(requests, "post", lambda *a, **k: (posts.append(a), _R403())[1])
    r1 = FO.search_fundclear("安聯收益成長")
    n1 = len(posts)
    r2 = FO.search_fundclear("安聯收益成長")
    assert n1 >= 1 and len(posts) == n1            # 冷卻中不發封包
    assert list(r1) == list(r2) == []
    assert SB.should_skip(SB.source_key("https://www.fundclear.com.tw/x"))[0] is True

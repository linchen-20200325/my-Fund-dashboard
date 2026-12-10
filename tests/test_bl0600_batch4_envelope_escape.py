# -*- coding: utf-8 -*-
"""BL-0600 第四批：① MCP `error_envelope` 整合（例外文字 → 回給 AI caller 的 `error` 與 stderr log 皆已遮罩）；
② `re.escape` 鎖：PROXY_URL 的 host／帳號含正則特殊字元（`+` `(` `)` `.`）時仍須被精確遮罩，
   且不得把特殊字元當正則誤殺或崩潰（拿掉 `re.escape` 必須轉紅）。"""
from __future__ import annotations

import json

import pytest

from infra import source_backoff as sb
from mcp_server._serialize import error_envelope

_CRED = ("FRED_API_KEY", "FINMIND_TOKEN", "ALPHAVANTAGE_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY",
         "LINE_CHANNEL_TOKEN", "LINE_CHANNEL_ACCESS_TOKEN", "LINE_USER_ID", "GITHUB_TOKEN", "PROXY_URL", "WATCH_CSV_URL",
         "GOOGLE_SERVICE_ACCOUNT", "GOOGLE_SERVICE_ACCOUNT_JSON", "GSPREAD_SA_JSON", "GSHEET_ID", "SHEET_ID")


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for n in tuple(sb._ENV_CREDENTIAL_NAMES) + _CRED:
        monkeypatch.delenv(n, raising=False)


_SID = "1" + "AbCdEfGhIj" * 4 + "K"            # 41 字元試算表 ID（含大小寫）


def _boom(msg):
    def f():
        raise RuntimeError(msg)
    return f


# ───────────── ① MCP 信封整合 ─────────────

def test_envelope_error_masks_sheet_url_and_logs_masked(capsys):
    url = f"https://docs.google.com/spreadsheets/d/{_SID}/edit#gid=0"
    out = error_envelope(_boom(f"cannot open {url}"))
    assert out["ok"] is False and out["error_type"] == "RuntimeError"
    assert _SID not in json.dumps(out, ensure_ascii=False)
    assert sb._sheet_digest(_SID) in out["error"]
    err = capsys.readouterr().err
    assert _SID not in err and "RuntimeError" in err and sb._sheet_digest(_SID) in err


def test_envelope_error_masks_configured_secret_and_credential_forms(monkeypatch, capsys):
    monkeypatch.setenv("FRED_API_KEY", "fredSECRETvalue123456")
    out = error_envelope(_boom("401 key=fredSECRETvalue123456 Authorization: Bearer abcdefghijklmnop1234567890"))
    blob = json.dumps(out) + capsys.readouterr().err
    assert "fredSECRETvalue123456" not in blob and "abcdefghijklmnop1234567890" not in blob
    assert sb._CRED_MASK in out["error"]


def test_envelope_error_masks_proxy_url_fragments(monkeypatch, capsys):
    monkeypatch.setenv("PROXY_URL", "http://svcacct:pXy-S3cret9@proxy.corp.example.com:3128")
    out = error_envelope(_boom("ProxyError via PROXY.CORP.EXAMPLE.COM:3128 user svcacct pw pXy-S3cret9"))
    blob = json.dumps(out) + capsys.readouterr().err
    for leak in ("pXy-S3cret9", "proxy.corp.example.com", "PROXY.CORP.EXAMPLE.COM"):
        assert leak.lower() not in blob.lower()


def test_envelope_success_unchanged_and_non_string_exception_safe(capsys):
    assert error_envelope(lambda: {"a": 1}) == {"ok": True, "data": {"a": 1}}
    class Weird(Exception):
        def __str__(self):                      # __str__ 自己丟例外 → 仍不得外洩／崩潰
            raise ValueError("no str")
    out = error_envelope(lambda: (_ for _ in ()).throw(Weird()))
    assert out["ok"] is False and out["error"] == "<masked>" and out["error_type"] == "Weird"
    capsys.readouterr()


# ───────────── ② re.escape 特殊字元鎖 ─────────────

@pytest.mark.parametrize("proxy,leaks", [
    ("http://john+proxy.99:Passw0rd!x@px(1).corp.example.com:8080", ("px(1).corp.example.com", "john+proxy.99")),
    ("http://acct[1]:Passw0rd!x@h*st.corp.example.com:8080", ("h*st.corp.example.com", "acct[1]")),
    ("http://a.b+c@host.name.example.com:3128", ("host.name.example.com",)),
])
def test_proxy_special_chars_masked_verbatim_and_case_insensitive(monkeypatch, proxy, leaks):
    monkeypatch.setenv("PROXY_URL", proxy)
    for leak in leaks:
        if len(leak) < 8:
            continue
        for variant in (leak, leak.upper(), leak.title()):
            out = sb.mask_text(f"tunnel failed: {variant} refused")
            assert variant.lower() not in out.lower(), (variant, out)
            assert sb._CRED_MASK in out


def test_regex_metachars_not_treated_as_pattern(monkeypatch):
    """`px(1).corp…` 若不 escape：`(1)` 變群組、`.` 通配 → 會漏遮（原文 `px(1)` 被當成 `px1`）或誤殺（`pxX1Ycorp…` 被遮）。"""
    monkeypatch.setenv("PROXY_URL", "http://u12345678:Passw0rd!x@px(1).corp.example.com:8080")
    harmless = "pxA1Bcorp-example-com stays"
    assert sb.mask_text(harmless) == harmless                # 不得把 metachar 當正則而誤殺無關文字
    assert "px(1).corp.example.com" not in sb.mask_text("via px(1).corp.example.com")


def test_unbalanced_metachar_host_does_not_crash(monkeypatch):
    monkeypatch.setenv("PROXY_URL", "http://acct+x9:Passw0rd!x@(unbal.corp.example.com:8080")
    out = sb.mask_text("err (unbal.corp.example.com:8080 down")
    assert out != "<masked>" and "(unbal.corp.example.com" not in out    # 未 escape 會 re.error → 退回 "<masked>"


# ───────────── 密碼含原始 `@`：以最後一個 `@` 分隔 userinfo／host（rpartition 負控） ─────────────

@pytest.mark.parametrize("proxy,secret_parts,host", [
    ("http://svcuser:p@ssw0rd99@gateway.corp.example.com:3128", ("p@ssw0rd99", "ssw0rd99"), "gateway.corp.example.com"),
    ("http://svcuser:a@b@c-Secret77@gateway.corp.example.com:3128/path", ("a@b@c-Secret77", "c-Secret77"), "gateway.corp.example.com"),
])
def test_password_with_raw_at_sign_fully_masked(monkeypatch, proxy, secret_parts, host):
    monkeypatch.setenv("PROXY_URL", proxy)
    text = f"ProxyError: {secret_parts[0]} rejected by {host}:3128"
    out = sb.mask_text(text)
    for leak in (*secret_parts, host):
        assert leak not in out, (leak, out)
    out_env = error_envelope(_boom(text))
    assert all(x not in json.dumps(out_env) for x in (*secret_parts, host))


def test_password_with_colon_fully_masked(monkeypatch):
    monkeypatch.setenv("PROXY_URL", "http://svcuser:pa:ss-Word88@gateway.corp.example.com:3128")   # 密碼含 `:`（以第一個冒號分帳號／密碼）
    out = sb.mask_text("rejected pa:ss-Word88 / ss-Word88 via gateway.corp.example.com")
    assert "ss-Word88" not in out and "gateway.corp.example.com" not in out


# ───────────── G1 三種殘餘：密碼含未編碼 / ? #、scheme-less、密碼含 :// ─────────────

@pytest.mark.parametrize("proxy,leaks", [
    # ① 密碼含未編碼的 `/` `?` `#`
    ("http://svcuser:pa/ss?Word#Secret99@gateway.corp.example.com:3128", ("pa/ss?Word#Secret99", "Secret99", "Word", "gateway.corp.example.com")),
    # ② 無 `://` 的 user:pass@host
    ("svcuser:Plain-Secret77@gateway.corp.example.com:3128", ("Plain-Secret77", "gateway.corp.example.com")),
    # ③ 密碼含 `://`
    ("http://svcuser:pw://Inner-Secret55@gateway.corp.example.com:3128", ("Inner-Secret55", "gateway.corp.example.com")),
    # ②＋③：scheme-less 且密碼含 `://`
    ("svcuser:pw://Inner-Secret66@gateway.corp.example.com:3128", ("Inner-Secret66", "gateway.corp.example.com")),
])
def test_proxy_url_residual_forms_fully_masked(monkeypatch, proxy, leaks):
    monkeypatch.setenv("PROXY_URL", proxy)
    text = "ProxyError: " + proxy + " | " + " | ".join(leaks)
    out = sb.mask_text(text)
    for leak in leaks:
        if len(leak) >= 6:
            assert leak not in out, (leak, out)
    env = json.dumps(error_envelope(_boom(text)), ensure_ascii=False)
    assert all(x not in env for x in leaks if len(x) >= 6)


def test_non_credential_text_with_at_sign_not_overmasked(monkeypatch):
    monkeypatch.setenv("PROXY_URL", "http://px.corp.example.com:3128")        # 無 userinfo：不得因 `@` 啟動保守拆法
    assert sb.mask_text("mail me at someone@example.org about it") == "mail me at someone@example.org about it"


# ───────────── O1 S-1：極短憑證不得退為 `ab:cd@‹已遮蔽›`（整段 userinfo@host 候選） ─────────────

@pytest.mark.parametrize("proxy,text", [
    ("http://ab:cd@gateway.corp.example.com:3128", "via ab:cd@gateway.corp.example.com:3128 failed"),
    ("ab:cd@gateway.corp.example.com:3128", "via ab:cd@gateway.corp.example.com:3128 failed"),
    ("http://ab:cd@gateway.corp.example.com:3128", "via ab:cd@GATEWAY.corp.example.com:3128 failed"),
])
def test_short_credentials_not_left_beside_masked_host(monkeypatch, proxy, text):
    monkeypatch.setenv("PROXY_URL", proxy)
    out = sb.mask_text(text)
    assert "ab:cd" not in out and "gateway.corp.example.com" not in out.lower(), out


@pytest.mark.parametrize("text", ["via ab:cd@gateway.corp.example.com failed", "via AB:CD@GATEWAY.CORP.EXAMPLE.COM failed"])
def test_short_credentials_without_port_not_left_beside_masked_host(monkeypatch, text):
    monkeypatch.setenv("PROXY_URL", "http://ab:cd@gateway.corp.example.com:3128")
    out = sb.mask_text(text)
    assert "ab:cd" not in out.lower() and "gateway.corp.example.com" not in out.lower(), out


def test_long_and_short_fragments_coexist_longest_wins(monkeypatch):
    """host 與 host:port 並存：同一位置必須取最長（連埠號一起遮）；「短者在前」的排序變異會殘留 `:3128`。"""
    monkeypatch.setenv("PROXY_URL", "http://acct12345:pw-Secret99@gateway.corp.example.com:3128")
    out = sb.mask_text("via gateway.corp.example.com:3128 and gateway.corp.example.com only")
    assert "3128" not in out and "gateway.corp.example.com" not in out.lower(), out
    out2 = sb.mask_text("via acct12345:pw-Secret99@gateway.corp.example.com:3128")
    assert "3128" not in out2 and "acct12345" not in out2 and "pw-Secret99" not in out2, out2


# ───────────── ③ URL query 機密參數值（O1 #1610 c7597518428）─────────────

_QNAMES = ("token", "key", "secret", "password", "sig", "code", "auth", "X-Goog-Signature", "sid", "pw", "credential", "TOKEN", "Sig")


@pytest.mark.parametrize("name", _QNAMES)
def test_query_secret_value_masked_when_bare(monkeypatch, name):
    sec = "Zq9xKd2LmN7pR4"
    monkeypatch.setenv("WATCH_CSV_URL", f"https://example.org/feed.csv?a=1&{name}={sec}&b=2")
    out = sb.mask_text(f"upstream said {sec} was rejected")          # 裸值（無 name= 前綴）
    assert sec not in out


def test_query_nonsecret_param_not_overmasked(monkeypatch):
    monkeypatch.setenv("WATCH_CSV_URL", "https://example.org/feed.csv?format=csvvalue&token=Zq9xKd2LmN7pR4")
    assert "csvvalue" in sb.mask_text("format csvvalue ok")


def test_query_secret_url_encoded_value_masked(monkeypatch):
    monkeypatch.setenv("WATCH_CSV_URL", "https://example.org/f?token=ab%2Bcd%2Fef12345")
    assert "ab+cd/ef12345" not in sb.mask_text("bad ab+cd/ef12345")


def test_query_secret_case_is_exact_known_tradeoff(monkeypatch):
    """已知取捨（AI2 裁定）：值採精確（區分大小寫）比對，不擴大誤遮；僅標註、不視為缺陷。"""
    monkeypatch.setenv("WATCH_CSV_URL", "https://example.org/f?token=Zq9xKd2LmN7pR4")
    assert "zq9xkd2lmn7pr4" in sb.mask_text("zq9xkd2lmn7pr4")


_NEWNAMES = ("X-Amz-Signature", "X-Amz-Credential", "refresh_token", "id_token", "access_token", "private_key", "bearer")


@pytest.mark.parametrize("name", _NEWNAMES)
def test_query_new_param_names_masked(monkeypatch, name):
    sec = "Zq9xKd2LmN7pR4"
    monkeypatch.setenv("WATCH_CSV_URL", f"https://example.org/f?x=1&{name.upper()}={sec}")
    assert sec not in sb.mask_text(f"rejected {sec}")


@pytest.mark.parametrize("url,leak", [
    ("https://e.org/f#access_token=Zq9xKd2LmN7pR4", "Zq9xKd2LmN7pR4"),                  # fragment
    ("https://e.org/f?a=1#token=Zq9xKd2LmN7pR4", "Zq9xKd2LmN7pR4"),                    # query＋fragment
    ("https://e.org/f?a=1;token=Zq9xKd2LmN7pR4", "Zq9xKd2LmN7pR4"),                    # 分號分隔
    ("https://e.org/f?a=1#x=2;sig=Zq9xKd2LmN7pR4", "Zq9xKd2LmN7pR4"),                  # fragment 內分號
])
def test_query_fragment_and_semicolon_masked(monkeypatch, url, leak):
    monkeypatch.setenv("WATCH_CSV_URL", url)
    assert leak not in sb.mask_text(f"err {leak} end")


@pytest.mark.parametrize("raw,shown", [
    ("ab%2Bcd%2Fef12345", "ab+cd/ef12345"),        # %2B／%2F → 解碼形
    ("ab%2Bcd%2Fef12345", "ab%2Bcd%2Fef12345"),    # 原樣形
    ("ab+cd+ef12345", "ab cd ef12345"),            # '+'（unquote_plus）→ 空白
    ("ab+cd+ef12345", "ab+cd+ef12345"),            # '+' 原樣
    ("ab%20cd%20ef12345", "ab cd ef12345"),        # %20
    ("ab%252Bcd%252Fef1234", "ab+cd/ef1234"),      # 雙重編碼再解一層
])
def test_query_value_all_forms_masked(monkeypatch, raw, shown):
    monkeypatch.setenv("WATCH_CSV_URL", f"https://e.org/f?token={raw}")
    assert shown not in sb.mask_text(f"x {shown} y")


def test_query_nonsecret_in_fragment_not_overmasked(monkeypatch):
    monkeypatch.setenv("WATCH_CSV_URL", "https://e.org/f?a=1#section=longvalue1;token=Zq9xKd2LmN7pR4")
    assert "longvalue1" in sb.mask_text("see longvalue1")


def test_query_under_min_len_not_masked_known_tradeoff(monkeypatch):
    """已知取捨（AI2 裁定）：<6 碼不遮（門檻防誤殺一般文字）。"""
    monkeypatch.setenv("WATCH_CSV_URL", "https://e.org/f?token=ab12c")
    assert "ab12c" in sb.mask_text("ab12c")


def test_mutant_param_set_cleared_turns_red(monkeypatch):
    monkeypatch.setattr(sb, "_SECRET_QUERY_PARAMS", frozenset())
    monkeypatch.setenv("WATCH_CSV_URL", "https://example.org/f?token=Zq9xKd2LmN7pR4")
    assert "Zq9xKd2LmN7pR4" in sb.mask_text("x Zq9xKd2LmN7pR4 y")


def test_mutant_min_len_1_turns_red_on_short_value(monkeypatch):
    """突變：門檻 6→1，短值被遮；原門檻下 `ab12c` 必不遮，故門檻被改小時 known-tradeoff 測試轉紅。"""
    monkeypatch.setattr(sb, "_SECRET_QUERY_MIN_LEN", 1)
    monkeypatch.setenv("WATCH_CSV_URL", "https://e.org/f?token=ab12c")
    assert "ab12c" not in sb.mask_text("ab12c")


def test_mutant_fragment_parsing_removed_turns_red(monkeypatch):
    """突變：還原為舊行為（只取 `?` 後並截斷於 `#`）→ fragment 內機密外洩；證明 fragment 必遮測試有咬合。"""
    real = sb._query_secret_values

    def old_style(v):
        return real(v.split("#", 1)[0]) if "?" in v.split("#", 1)[0] else []

    monkeypatch.setattr(sb, "_query_secret_values", old_style)
    monkeypatch.setenv("WATCH_CSV_URL", "https://e.org/f#access_token=Zq9xKd2LmN7pR4")
    assert "Zq9xKd2LmN7pR4" in sb.mask_text("x Zq9xKd2LmN7pR4 y")

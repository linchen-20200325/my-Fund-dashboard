# -*- coding: utf-8 -*-
"""BL-0600 遮罩第三批（G1：mask_text 不遮 `api_key=<FRED 金鑰>`；#1606 既登記殘餘；D1：MCP error_envelope 裸 Sheet ID）。

①query／header／JSON／repr 形的憑證：`api_key=`、`apikey=`、`token=`、`access_token=`、`refresh_token=`、`id_token=`、`client_secret=`、`password=`、
  `secret=`、`Authorization: Bearer …`、`X-Api-Key: …`、裸 `Bearer <token>`；值（≥8 碼）換成固定記號，名稱與其餘文字保留。
②只存在 `st.secrets`（或 env）的裸試算表 ID：`mask_text` 以 `infra.config.get_secret` 取已設定的 ID 精確取代（取不到就當沒有，絕不 raise）。
③雙重編碼：`%252F`／`%253D`／`%253F`／`%2526`。
④MCP `error_envelope` 的裸 ID：該信封遮罩在 #1552（尚未合併）；#1552 與本批皆合併後自動受益於 ②（同一 `mask_text`），屆時補整合測試（見 PR 說明）。
負控：過短值、`max_tokens=100`、`tokenizer=…`、`token: expired`、`secret_santa: …` 原樣；突變見 PR 說明。
"""
from __future__ import annotations

import pytest

from infra import source_backoff as sb

M = "‹已遮蔽›"
KEY = "abcdEFGH1234ijklMNOP5678qrst"          # 28 碼：FRED 風格金鑰
SID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789SECRET"


@pytest.mark.parametrize("name", ["api_key", "apikey", "api-key", "API_KEY", "token", "access_token", "refresh_token", "id_token",
                                  "client_secret", "password", "secret", "auth_token", "FRED_API_KEY", "x-api-key"])
@pytest.mark.parametrize("fmt", ["https://x/y?{n}={v}&b=1", "https://x/y?a=1&{n}={v}", "{n}={v}", "{n}: {v}", '{{"{n}": "{v}"}}',
                                 "{{'{n}': '{v}'}}", "https://x/y?{n}={v}"])
def test_credential_forms_masked(name, fmt):
    raw = fmt.format(n=name, v=KEY)
    out = sb.mask_text(raw)
    assert KEY not in out and M in out
    assert name.lower() in out.lower()          # 名稱保留，便於除錯


@pytest.mark.parametrize("raw", [
    f"Authorization: Bearer {KEY}", f"authorization=Bearer {KEY}", f"Authorization: Basic {KEY}", f"Authorization: {KEY}",
    f"curl -H 'Authorization: Bearer {KEY}' https://x", f"Bearer {KEY}", f"got header Bearer {KEY}, retry",
])
def test_authorization_and_bearer_forms_masked(raw):
    out = sb.mask_text(raw)
    assert KEY not in out and M in out


def test_surrounding_text_preserved():
    assert sb.mask_text(f"GET /fred?series=GDP&api_key={KEY}&file_type=json 403") == f"GET /fred?series=GDP&api_key={M}&file_type=json 403"
    assert sb.mask_text(f'{{"access_token": "{KEY}", "expires_in": 3600}}') == f'{{"access_token": "{M}", "expires_in": 3600}}'


@pytest.mark.parametrize("raw", [
    "max_tokens=100", "tokenizer=abcdefghijklmnop", "token: expired", "token=short", "api_key=short1", "secret_santa: abcdefghijklmnop",
    "password_hint: abcdefghijklmnop", "tokens_count=12345678", "keyboard=abcdefghijklmnop", "Bearer short",
])
def test_negative_controls_untouched(raw):
    assert sb.mask_text(raw) == raw


def test_masking_is_idempotent_and_never_raises():
    once = sb.mask_text(f"api_key={KEY}")
    assert sb.mask_text(once) == once
    assert sb.mask_text(None) == "None"


# ── ② 設定檔／secrets 中的裸 ID ──
def test_bare_id_from_secrets_getter_masked(monkeypatch):
    import infra.config as cfg
    for n in sb._ENV_SHEET_ID_NAMES:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setattr(cfg, "get_secret", lambda k, d=None: SID if k == "POLICY_SHEET_ID" else d)
    out = sb.mask_text(f"worksheet not found in {SID}")
    assert SID not in out and sb._sheet_digest(SID) in out


def test_secrets_getter_failure_is_ignored_not_raised(monkeypatch):
    import infra.config as cfg
    for n in sb._ENV_SHEET_ID_NAMES:
        monkeypatch.delenv(n, raising=False)

    def boom(*a, **k):
        raise RuntimeError("secrets 壞了")
    monkeypatch.setattr(cfg, "get_secret", boom)
    assert sb.mask_text("plain text") == "plain text"
    assert sb.mask_text(f"/spreadsheets/d/{SID}/edit") != f"/spreadsheets/d/{SID}/edit"      # 其他形式照常遮


def test_unconfigured_bare_id_is_caught_by_the_heuristic_but_odd_shapes_are_a_documented_residual(monkeypatch):
    import infra.config as cfg
    for n in sb._ENV_SHEET_ID_NAMES:
        monkeypatch.delenv(n, raising=False)
    monkeypatch.setattr(cfg, "get_secret", lambda k, d=None: d)
    out = sb.mask_text(f"not found: {SID}")
    assert SID not in out and sb._sheet_digest(SID) in out                     # 啟發式（1 開頭、33–60 碼、大小寫＋數字混合）
    odd = "x" * 10 + "Ab1" + "y" * 30                                          # 不以 1 開頭的怪形：殘餘（PR 說明列出），不猜
    assert sb.mask_text(f"not found: {odd}") == f"not found: {odd}"


# ── ③ 雙重編碼 ──
@pytest.mark.parametrize("raw", [
    f"https%253A%252F%252Fdocs.google.com%252Fspreadsheets%252Fd%252F{SID}%252Fedit",
    f"x%253Fkey%253D{SID}", f"x%253Fa%253D1%2526id%253D{SID}",
    f"%252Fspreadsheets%252Fu%252F0%252Fd%252F{SID}",
])
def test_double_encoded_forms_masked(raw):
    out = sb.mask_text(raw)
    assert SID not in out and sb._sheet_digest(SID) in out


def test_double_encoded_short_untouched():
    assert sb.mask_text("x%253Fkey%253Dshort") == "x%253Fkey%253Dshort"


# ════════ G1 一級出口稽核 c7584747780 驗收基準（11 形＋env 擴充＋traceback＋誤遮負控）════════
import subprocess
import sys
import textwrap
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
BARE = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"          # G1 #1 負控字串（38 碼）
FRED = "abcd1234abcd1234abcd1234abcd1234"
TOK = "ya29.A0ARrdaM-abcdefghijklmnopqrstuvwxyz0123456789"
GHP = "ghp_" + "aB3dE5gH7jK9mN1pQ3rS5tU7vW9xY1zA3bC5"
PEM = "-----BEGIN PRIVATE KEY-----\\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\\nabcdEFGH1234\\n-----END PRIVATE KEY-----\\n"


@pytest.mark.parametrize("raw,secret", [
    (f"not found: {BARE}", BARE),                                                                   # #1 裸 ID（env／secrets 未設）
    (f"?series_id=X&api_key={FRED}", FRED),                                                         # #2
    (f"?series_id=X&apikey={FRED}", FRED),
    ("client_secret=Zx9Yw8Vu7Ts6Rq5Po4Nm3Lk2Ji1Hg0Fe&refresh_token=" + TOK, TOK),                    # #3
    (f"Authorization: Bearer {TOK}", TOK),                                                          # #4
    (f"{{'Authorization': 'Bearer {TOK}'}}", TOK),
    (f'{{"Authorization": "Bearer {TOK}"}}', TOK),
    (f"x-api-key: {FRED}", FRED),                                                                   # #5
    (f"X-API-Key: {FRED}", FRED),
    (f"oops {TOK} oops", TOK),                                                                      # #6 無前綴長權杖
    (f"oops {GHP} oops", GHP),
    ("github_pat_11ABCDEFG0123456789_abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGHIJKLMNOPQRSTUV", "github_pat_11ABCDEFG0123456789"),
    ("key AIzaSyA1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q", "AIzaSyA1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q"),
    ("http://user1:p4ssW0rd!x@proxy.example:8080", "p4ssW0rd!x"),                                    # #7 URL userinfo
    ("PROXY_URL=https://svc:s3cretPass@10.0.0.1:3128/", "s3cretPass"),
    (f"bad key {PEM}", "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC"),                                         # #8 PEM
    ('{"private_key": "-----BEGIN RSA PRIVATE KEY-----\\nMIIEowIBAAKCAQEA0123456789\\n-----END RSA PRIVATE KEY-----\\n"}', "MIIEowIBAAKCAQEA0123456789"),
    ("-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\nZZZZ", "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC"),   # 截斷（無 END）
    ("LINE push to U0123456789abcdef0123456789abcdef failed", "U0123456789abcdef0123456789abcdef"),   # #10
    ("sa@proj.iam.gserviceaccount.com denied", "sa@proj.iam.gserviceaccount.com"),                   # #11
    (f"https://x/y?sig={FRED}", FRED), (f"https://x/y?signature={FRED}", FRED),                     # G1 建議 1 含 sig
])
def test_G1_baseline_forms_masked(monkeypatch, raw, secret):
    for n in sb._ENV_SHEET_ID_NAMES:
        monkeypatch.delenv(n, raising=False)
    out = sb.mask_text(raw)
    assert secret not in out, out


@pytest.mark.parametrize("raw", [
    "?keyword=abcdefghijklmnop", "monkey=abcdefghijklmnopq", "tokenizer=abcdefghijklmnop", "sig", "sig=", "signature without value",
    "sig=short", "2026-12-10", "2026-12-10T08:30:00+08:00", "NAV 12.3456 TWD", "1234567890123456789012345678901234567890",
    "d41d8cd98f00b204e9800998ecf8427e", "da39a3ee5e6b4b0d3255bfef95601890afd80709", "1da39a3ee5e6b4b0d3255bfef95601890afd80709",
    "123e4567-e89b-12d3-a456-426614174000", "http://example.com:8080/path?x=1", "https://host/a@b", "U12345", "contact: sa@example.com",
    "基金代碼 ACDD01 近三年報酬 12.3%",
])
def test_G1_false_positive_negative_controls(raw):
    assert sb.mask_text(raw) == raw


def test_G1_env_exact_replacement_of_workflow_secret_names(monkeypatch):
    for n in sb._ENV_SHEET_ID_NAMES:
        monkeypatch.delenv(n, raising=False)
    vals = {"FRED_API_KEY": "fredKEY0123456789", "LINE_CHANNEL_TOKEN": "lineTOKENaaaaaaaaaa", "LINE_CHANNEL_ACCESS_TOKEN": "lineACCESSbbbbbbbbb",
            "LINE_USER_ID": "Uffffffffffffffffffffffffffffffff", "PROXY_URL": "http://proxy.internal:3128", "WATCH_CSV_URL": "https://x/pub?output=csv&k=zz1234567890",
            "GOOGLE_SERVICE_ACCOUNT": '{"client_email":"a@b"}', "GITHUB_TOKEN": "tokenGHxxxxxxxxxx"}
    for n, v in vals.items():
        monkeypatch.setenv(n, v)
    text = " | ".join(f"saw {v}" for v in vals.values())
    out = sb.mask_text(text)
    assert all(v not in out for v in vals.values()), out
    assert sb.mask_text("saw nothing special") == "saw nothing special"


def test_G1_env_names_store_names_only_not_values():
    assert all(n.replace("_", "").isalnum() for n in sb._ENV_CREDENTIAL_NAMES)
    assert {"FRED_API_KEY", "LINE_CHANNEL_TOKEN", "LINE_CHANNEL_ACCESS_TOKEN", "LINE_USER_ID", "PROXY_URL", "WATCH_CSV_URL", "GOOGLE_SERVICE_ACCOUNT"} <= set(sb._ENV_CREDENTIAL_NAMES)


# ── ③ 未捕獲例外 traceback：excepthook 遮罩＋子行程負控 ──
_CHILD = textwrap.dedent("""
    import sys
    sys.path.insert(0, {root!r})
    {install}
    raise RuntimeError("worksheet missing in {sid} ; GET /fred?api_key={key} ; Bearer {tok}")
""")


def _run_child(install: bool):
    code = _CHILD.format(root=str(_ROOT), sid=SID, key=FRED, tok=TOK,
                         install="from infra.source_backoff import install_masking_excepthook; install_masking_excepthook()" if install else "pass")
    return subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)


def test_G1_uncaught_traceback_is_masked_in_a_real_subprocess():
    r = _run_child(True)
    assert r.returncode == 1
    assert "RuntimeError" in r.stderr and "Traceback" in r.stderr
    assert SID not in r.stderr and FRED not in r.stderr and TOK not in r.stderr, r.stderr


def test_G1_negative_control_without_the_hook_the_traceback_leaks():
    r = _run_child(False)
    assert SID in r.stderr and FRED in r.stderr          # 證明子行程負控真的能看見外洩（沒裝 hook 就洩）


def test_G1_threading_excepthook_also_masked():
    code = textwrap.dedent(f"""
        import sys, threading
        sys.path.insert(0, {str(_ROOT)!r})
        from infra.source_backoff import install_masking_excepthook; install_masking_excepthook()
        def boom():
            raise RuntimeError("leak api_key={FRED} id {SID} /spreadsheets/d/{SID}")
        t = threading.Thread(target=boom); t.start(); t.join()
    """)
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)
    assert "RuntimeError" in r.stderr and FRED not in r.stderr and SID not in r.stderr, r.stderr


def test_G1_every_workflow_script_installs_the_excepthook_in_its_main_block():
    import ast
    import re
    used = set()
    for f in (_ROOT / ".github" / "workflows").glob("*.yml"):
        used |= set(re.findall(r"scripts/([A-Za-z0-9_]+)\.py", f.read_text(encoding="utf-8")))
    assert used
    # 這兩支是刻意「不 import infra」的獨立探針（各自有守衛測試鎖定；只讀公開端點、無金鑰），不安裝 hook。
    _INFRA_FREE_PROBES = {"probe_twse_eps", "probe_yahoo_indices_sp"}
    missing = []
    for name in sorted(used - _INFRA_FREE_PROBES):
        tree = ast.parse((_ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8"))
        mains = [n for n in tree.body if isinstance(n, ast.If) and isinstance(n.test, ast.Compare)
                 and isinstance(n.test.left, ast.Name) and n.test.left.id == "__name__"]
        ok = any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "install_masking_excepthook"
                 for m in mains for c in ast.walk(m))
        if not ok:
            missing.append(name)
    assert missing == [], f"這些 workflow 腳本的 __main__ 沒有安裝遮罩 excepthook：{missing}"


def test_G1_hook_never_raises_and_still_exits_nonzero():
    code = textwrap.dedent(f"""
        import sys
        sys.path.insert(0, {str(_ROOT)!r})
        from infra import source_backoff as sb
        sb.install_masking_excepthook()
        sb.mask_text = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("mask broke"))
        raise ValueError("secret api_key={FRED}")
    """)
    r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 1
    assert FRED not in r.stderr          # 遮罩函式壞掉時 fail closed：不印原文


def test_G1_complete_pem_block_keeps_text_after_end_marker():
    out = sb.mask_text("k=-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\n-----END PRIVATE KEY-----\nfailed: HTTP 403 on fetch")
    assert "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC" not in out
    assert "failed: HTTP 403 on fetch" in out and "END PRIVATE KEY" in out   # 完整區塊規則只吃到 END，不吞後續診斷文字


# ───────────── 複合機密分解片段（PROXY_URL／服務帳號 JSON）：只洩漏任一片段就等同洩漏 ─────────────
_PX = "http://nasuser:S3cretPassw0rd@nas.example.internal:31288"
_BODY1, _BODY2 = "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSj", "AgEAAoIBAQC7VJTUt9Us8cKjMzEfYyjiWA4R4/M2"
_SA = ('{"type":"service_account","private_key_id":"0123456789abcdef0123456789abcdef01234567",'
       '"client_email":"bot-1@proj-123.iam.gserviceaccount.com","client_id":"123456789012345678901",'
       f'"private_key":"-----BEGIN PRIVATE KEY-----\\n{_BODY1}\\n{_BODY2}\\n-----END PRIVATE KEY-----\\n"}}')


@pytest.mark.parametrize("frag", ["S3cretPassw0rd", "nasuser:S3cretPassw0rd", "nas.example.internal", "nas.example.internal:31288", _PX])
def test_G1b_proxy_url_fragments_are_masked(monkeypatch, frag):
    monkeypatch.setenv("PROXY_URL", _PX)
    out = sb.mask_text(f"ProxyError: cannot connect via {frag} (timeout)")
    assert frag not in out and "S3cretPassw0rd" not in out and "cannot connect via" in out


@pytest.mark.parametrize("frag", ["0123456789abcdef0123456789abcdef01234567", "bot-1@proj-123.iam.gserviceaccount.com",
                                  "123456789012345678901", _BODY1, _BODY2])
def test_G1b_service_account_fragments_masked_without_pem_markers(monkeypatch, frag):
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT", _SA)
    out = sb.mask_text(f"auth failed near {frag} end")                  # 無 PEM 標記、無欄位名：只靠 exact-replace
    assert frag not in out and "auth failed near" in out


def test_G1b_service_account_secret_getter_and_decompose_negative_controls(monkeypatch):
    for n in ("PROXY_URL", "GOOGLE_SERVICE_ACCOUNT", "GOOGLE_SERVICE_ACCOUNT_JSON"):
        monkeypatch.delenv(n, raising=False)
    txt = f"x {_BODY1} y nas.example.internal z S3cretPassw0rd"
    assert sb.mask_text(txt) == txt        # 負控：未設定時這些片段無從辨識、不憑空遮（證明上面的遮罩來自已設定值的分解）
    monkeypatch.setenv("PROXY_URL", "http://u:pw@h:3128")                # 太短的片段（帳號／密碼<6／host<8）不當機密：不誤殺一般文字
    assert sb.mask_text("user u pw h and port 3128 ok") == "user u pw h and port 3128 ok"
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT", "{not json")            # 壞 JSON：不 raise、不遮
    assert sb.mask_text("hello world") == "hello world"
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT", '["not","a","dict"]')
    assert sb.mask_text("hello world") == "hello world"


# ───────────── O1 M-1／S-1：無界回溯（效能負控）與 PEM 遮罩冪等 ─────────────
import time


def _timed(s: str) -> float:
    t = time.perf_counter()
    sb.mask_text(s)
    return time.perf_counter() - t


_ADVERSARIAL_100K = {
    "long_id_run": "a" * 100_000,                      # SA email 無左界時：每個起點掃整段＝二次方（原 ≈7–10s）
    "digits_run": "1" * 100_000,
    "dotted_run": "a." * 50_000,
    "dashed_run": "a-" * 50_000,
    "mixed_case_id_run": "1aA" * 33_333,
    "email_tail": "a" * 100_000 + "@x.iam.gserviceaccount.co",
    "many_pem_begin": "-----BEGIN PRIVATE KEY-----" * 3_700,     # 多個 BEGIN 都找不到 END：原 `.*?` 每個掃到字串尾
    "many_pem_begin_b64": "-----BEGIN PRIVATE KEY-----AAAA" * 3_200,
    "token_space": "token" + " " * 100_000,
    "repeated_keys": "api_key=" * 12_500,
}


@pytest.mark.parametrize("name", sorted(_ADVERSARIAL_100K))
def test_M1_adversarial_100k_inputs_stay_linear(name):
    assert _timed(_ADVERSARIAL_100K[name]) < 3.0       # 線性實測 ≤0.4s；二次方版本 ≥7s（突變：拿掉左界／改回 .*? 轉紅）


def test_M1_1M_long_id_run_is_bounded():
    assert _timed("a" * 1_000_000) < 10.0              # 二次方版本 1M≈12 分鐘


def test_M1_env_decomposed_fragments_do_not_add_backtracking(monkeypatch):
    monkeypatch.setenv("PROXY_URL", _PX)
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT", _SA)
    assert _timed("a" * 200_000 + _BODY1 * 1000) < 3.0


_PEM_FULL = "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\n-----END PRIVATE KEY-----"
_PEM_CUT = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA0123456789\nabcDEFghiJKL"


@pytest.mark.parametrize("raw", [_PEM_FULL, _PEM_CUT, f"x {_PEM_FULL} y {_PEM_CUT}", _PEM_FULL + "\n" + _PEM_FULL, "-----BEGIN PRIVATE KEY-----"])
def test_S1_pem_masking_is_idempotent(raw):
    once = sb.mask_text(raw)
    assert "MIIEv" not in once and "MIIEow" not in once and "abcDEF" not in once
    assert sb.mask_text(once) == once                       # 重複遮罩不累加記號
    assert sb.mask_text(sb.mask_text(once)) == once
    assert once.count(M + M) == 0


def test_S1_complete_block_masked_once_and_text_between_blocks_preserved():
    out = sb.mask_text(f"a {_PEM_FULL} mid {_PEM_FULL} z")
    assert out.count("-----END PRIVATE KEY-----") == 2 and " mid " in out and out.startswith("a ") and out.endswith(" z")


# ───────────── G1 標準：最壞輸入族 × 倍增耗時比（套用 #1611 全部新增 regex）─────────────
def _family(n: int) -> dict:
    return {
        "long_id_run": "a" * n, "digits_run": "1" * n, "dotted_run": "a." * (n // 2), "dashed_run": "a-" * (n // 2),
        "mixed_case_id_run": "1aA" * (n // 3), "at_signs": "a@" * (n // 2), "email_tail": "a" * n + "@x.iam.gserviceaccount.co",
        "many_pem_begin": "-----BEGIN PRIVATE KEY-----" * (n // 27), "many_pem_b64": "-----BEGIN PRIVATE KEY-----AAAA" * (n // 31),
        "token_space": "token" + " " * n, "repeated_keys": "api_key=" * (n // 8), "repeated_auth": "authorization:" * (n // 14),
        "repeated_bearer": "bearer " * (n // 7), "repeated_sig": "?sig=" * (n // 5), "userinfo_slashes": "://a:b" * (n // 6),
        "pct": "%2F" * (n // 3), "spreadsheets": "/spreadsheets/" * (n // 14), "ya29": "ya29." + "a" * n, "line_uid": "U" + "0" * n,
        "ghp": "ghp_" * (n // 4), "aiza": "AIza" * (n // 4), "ascii_ws": " \t" * (n // 2),
    }


def _best(s: str, k: int = 3) -> float:
    best = 1e9
    for _ in range(k):
        t = time.perf_counter()
        sb.mask_text(s)
        best = min(best, time.perf_counter() - t)
    return best


@pytest.mark.parametrize("name", sorted(_family(1000)))
def test_G1_doubling_ratio_and_absolute_bounds(name):
    t20, t40 = _best(_family(20_000)[name]), _best(_family(40_000)[name])
    assert t40 < 0.3, f"{name}: 40k took {t40:.3f}s"
    assert t40 <= 3 * max(t20, 0.01), f"{name}: 20k={t20:.4f}s 40k={t40:.4f}s（倍增比≥3＝非線性）"


def test_G1_whole_mask_text_on_1MB_inputs_under_2s():
    for name, s in _family(1_000_000).items():
        assert _timed(s) < 2.0, name


# ───────────── O1 S-2／S-3：URL 編碼／解碼形密碼、混合大小寫 host ─────────────
_PX2 = "http://Nas_User:p%40ssw0rd9@NAS-Gateway.Example.Internal:31288"


@pytest.mark.parametrize("frag", ["p%40ssw0rd9", "p@ssw0rd9", "NAS-Gateway.Example.Internal", "nas-gateway.example.internal",
                                  "NAS-Gateway.Example.Internal:31288", "Nas_User:p%40ssw0rd9", "Nas_User:p@ssw0rd9", _PX2])
def test_S2_S3_proxy_url_encoded_decoded_and_mixed_case_forms(monkeypatch, frag):
    monkeypatch.setenv("PROXY_URL", _PX2)
    out = sb.mask_text(f"ProxyError via {frag} failed")
    assert frag not in out and "p@ssw0rd9" not in out and "p%40ssw0rd9" not in out
    assert "NAS-Gateway.Example.Internal" not in out and "nas-gateway.example.internal" not in out
    assert "ProxyError via" in out and "failed" in out


def test_S2_S3_negative_controls_unconfigured_and_unrelated(monkeypatch):
    monkeypatch.delenv("PROXY_URL", raising=False)
    txt = "via p@ssw0rd9 and NAS-Gateway.Example.Internal ok"
    assert sb.mask_text(txt) == txt                        # 未設定＝無從辨識，不憑空遮
    monkeypatch.setenv("PROXY_URL", _PX2)
    assert sb.mask_text("example internal gateway nas") == "example internal gateway nas"   # 無關文字不誤殺


# ───────────── G1／O1：host／netloc／信箱等字面比對一律不分大小寫（S-3 同根因集中修）─────────────
_HOST = "NAS-Gateway.Example.Internal"


@pytest.mark.parametrize("form", [_HOST, _HOST.lower(), _HOST.upper(), _HOST.title(), "nAs-gAtEwAy.eXaMpLe.iNtErNaL",
                                  _HOST.upper() + ":31288", _HOST.lower() + ":31288", "NAS_USER@" + _HOST.upper()])
def test_G1c_host_netloc_case_insensitive_all_casings(monkeypatch, form):
    monkeypatch.setenv("PROXY_URL", _PX2)
    out = sb.mask_text(f"ProxyError connecting {form} failed")
    assert _HOST.lower() not in out.lower() and "ProxyError connecting" in out and "failed" in out


def test_G1c_username_case_insensitive_but_password_case_sensitive(monkeypatch):
    monkeypatch.setenv("PROXY_URL", _PX2)
    assert "nas_user" not in sb.mask_text("who: NAS_USER / nas_user / Nas_User").lower()
    assert "P%40SSW0RD9" in sb.mask_text("p%40ssw0rd9 vs P%40SSW0RD9")      # 密碼區分大小寫：不同大小寫是不同字串，不誤遮（負控）
    assert "p%40ssw0rd9" not in sb.mask_text("p%40ssw0rd9 vs P%40SSW0RD9")


def test_G1c_service_account_email_domain_and_env_email_case_insensitive(monkeypatch):
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT", raising=False)
    assert "iam.gserviceaccount" not in sb.mask_text("BOT-1@PROJ-123.IAM.GSERVICEACCOUNT.COM denied").lower()   # 正則形
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT", _SA)
    out = sb.mask_text("denied for Bot-1@Proj-123.Iam.GServiceAccount.com")
    assert "proj-123" not in out.lower()


@pytest.mark.parametrize("raw", ["-----begin private key-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC\n-----end private key-----",
                                 "-----Begin Rsa Private Key-----\nMIIEowIBAAKCAQEA0123456789\nabc"])
def test_G1c_pem_markers_case_insensitive(raw):
    out = sb.mask_text(raw)
    assert "MIIEv" not in out and "MIIEow" not in out and sb.mask_text(out) == out


def test_G1c_sheet_url_path_segments_case_insensitive():
    sid = "2" + "abcdefghij" * 3          # 全小寫：裸 ID 啟發式認不得，只能靠 URL 路徑規則（避免被其他防線掩蓋）
    for url in (f"https://docs.google.com/SpreadSheets/D/{sid}/edit", f"https://x/SPREADSHEETS/d/E/{sid}"):
        assert sid not in sb.mask_text(url)


def test_G1c_line_uid_uppercase_hex():
    assert "U" + "A" * 32 not in sb.mask_text("uid U" + "A" * 32 + " bad")

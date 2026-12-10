# -*- coding: utf-8 -*-
"""repositories/policy_supplement_repository.py 的單元測試（fast lane；假 gspread，不打網路）。

依據：scratchpad 規格 `alo_sheet_tabs_spec.md`（定稿版）2.1、2.2 節；`49` 6.2 T6、§6.3 N-4。
假物件沿用 tests/_fake_settings_sheet.py（`values_batch_get` 仿 Sheets API 去尾端空格）。
每個測試名前綴標出它守的裁示（T6、R1、U6、U11、C4 …）。
"""

from __future__ import annotations

import pathlib
import secrets as _secrets

import pytest

from _fake_settings_sheet import FakeClient, FakeSpreadsheet, FakeWorksheet
from infra import cache as C
from infra import gspread_retry as GR
from infra import source_backoff as SB
from repositories import policy_supplement_repository as R

MASK = "‹已遮蔽›"
def _random_without_429(prefix: str, nbytes: int) -> str:
    """現場隨機產生（ACCEPTANCE 7.5），但排除含「429」的值（第 7 輪 1）：
    共用的 `is_quota_error` 以字串比對「429」，隨機值碰巧含它時約 1% 的機率造成隨機紅燈。"""
    while True:
        value = prefix + _secrets.token_hex(nbytes)
        if "429" not in value:
            return value


SECRET = _random_without_429("k", 12)
SHEET = _random_without_429("policy", 10)       # 不落任何真實 ID

HS_HEAD = ["保單編號", "基金代號", "持有起始日", "最後核對日", "類別"]
PP_HEAD = ["保單編號", "保單名稱", "發行單位", "計價幣別", "累計已繳保費（新臺幣元）", "生效日", "狀態"]


def _api_error(status: int, msg: str = "boom"):
    """帶真實 HTTP 狀態碼的 gspread APIError（仿 tests/test_gspread_source_backoff.py::_api_error）。"""
    import requests
    from gspread.exceptions import APIError
    response = requests.Response()
    response.status_code = status
    response._content = ('{"error":{"code":%d,"message":"%s","status":"X"}}' % (status, msg)).encode()
    return APIError(response)


def mask(text: str) -> str:
    return text.replace(SECRET, MASK)


class Clock:
    def __init__(self):
        self.mono = 1000.0

    def advance(self, seconds):
        self.mono += seconds


@pytest.fixture
def env(monkeypatch):
    book = FakeSpreadsheet()
    clock = Clock()
    secrets = {"POLICY_SHEET_ID": SHEET,
               "google_service_account": {"client_email": "sa@example.iam.gserviceaccount.com"},
               # 負控：別的試算表 ID 設了也不得被拿去用（T6：不 fallback）
               "macro_weights_sheet_id": "other-book-a", "SHEET_ID": "other-book-b",
               "policy_sheet_id": "other-book-c"}
    monkeypatch.setattr(R, "get_secret", lambda key, default=None: secrets.get(key, default))
    monkeypatch.setattr(R, "_make_client", lambda creds: FakeClient(book))
    monkeypatch.setattr(R, "_clock", lambda: clock.mono)
    monkeypatch.setattr(SB, "_clock", lambda: clock.mono)      # 分頁短冷卻與配額冷卻走同一個測試時鐘
    monkeypatch.setattr(GR.time, "sleep", lambda _s: None)
    R.clear_cache()
    SB.reset_all()
    yield book, clock, secrets
    R.clear_cache()
    SB.reset_all()


def _put(book, title, rows):
    book.tabs[title] = FakeWorksheet(book, title, rows)


def _hs(*rows):
    return [HS_HEAD] + [list(r) for r in rows]


def _pp(*rows):
    return [PP_HEAD] + [list(r) for r in rows]


# ═══════════════════════ T6：只讀 POLICY_SHEET_ID，沒設就 fail loud ═══════════════════════

@pytest.mark.parametrize("value", [None, "", "   "])
def test_T6_反例_沒設POLICY_SHEET_ID_報錯且不退回別本也不打上游(env, value):
    book, _c, secrets = env
    if value is None:
        secrets.pop("POLICY_SHEET_ID")
    else:
        secrets["POLICY_SHEET_ID"] = value
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_supplement_tabs(mask=mask)
    assert err.value.code == "not_configured"
    assert err.value.details == {"secret_key": "POLICY_SHEET_ID"}
    with pytest.raises(R.PolicySupplementError) as err2:
        R.load_policy_holding_rows(mask=mask)
    assert err2.value.code == "not_configured"
    assert book.calls == []          # 沒有打開任何一本（含 other-book-*）


def test_T6_正例_讀的是POLICY_SHEET_ID那一本(env):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", ""]))
    R.load_supplement_tabs(mask=mask)
    opened = [c[1] for c in book.calls if c[0] == "open_by_key"]
    assert opened == [SHEET]


def test_沒有服務帳戶_報錯不打上游(env):
    book, _c, secrets = env
    secrets.pop("google_service_account")
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_supplement_tabs(mask=mask)
    assert err.value.code == "no_service_account"
    assert book.calls == []


def test_mask是必填參數():
    with pytest.raises(TypeError):
        R.load_supplement_tabs()  # noqa


# ═══════════════════════ 標頭 ═══════════════════════

def test_標頭_正例_逐字相符且尾端空格不算(env):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, [HS_HEAD + ["", ""],
                                          ["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", "甲"]])
    out = R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]
    assert out["tab_missing"] is False and len(out["records"]) == 1


@pytest.mark.parametrize("header", [
    ["保單編號", "基金代號", "持有起始日", "最後對帳時間", "類別"],       # 改字
    ["基金代號", "保單編號", "持有起始日", "最後核對日", "類別"],         # 調換順序
    ["保單編號", "基金代號", "持有起始日", "最後核對日"],                 # 少一欄
    ["保單編號", "基金代號", "持有起始日", "最後核對日", "類別", "備註"],   # 多一欄
    ["保單編號 ", "基金代號", "持有起始日", "最後核對日", "類別"],        # 多餘空白
])
def test_標頭_反例_不符就raise不猜欄位也不改寫(env, header):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, [header, ["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", "甲"]])
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_supplement_tabs(mask=mask)
    assert err.value.code == "header_mismatch"
    assert err.value.details["tab"] == R.TAB_HOLDING_SUPPLEMENT
    assert err.value.details["expected"] == HS_HEAD
    assert book.data(R.TAB_HOLDING_SUPPLEMENT)[0] == header   # 沒被改寫
    assert book.writes() == []


def test_標頭_反例_保單資料標頭不符同樣raise(env):
    book, _c, _s = env
    _put(book, R.TAB_POLICY_PROFILE, [PP_HEAD[:-1] + ["status"]])
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_supplement_tabs(mask=mask)
    assert err.value.code == "header_mismatch"


def test_標頭不符不登記冷卻_修好後立刻讀得到(env):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, [["錯"]])
    with pytest.raises(R.PolicySupplementError):
        R.load_supplement_tabs(mask=mask)
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs())
    assert R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]["tab_missing"] is False


# ═══════════════════════ C4：只讀，不寫 ═══════════════════════

def test_C4_分頁不存在_尚未建立且不建分頁不寫標頭(env):
    book, _c, _s = env
    out = R.load_supplement_tabs(mask=mask)
    assert out[R.TAB_HOLDING_SUPPLEMENT]["tab_missing"] is True
    assert out[R.TAB_POLICY_PROFILE]["tab_missing"] is True
    assert book.writes() == []
    assert R.TAB_HOLDING_SUPPLEMENT not in book.tabs


def test_C4_分頁存在但零列_尚未建立且不代寫標頭(env):
    book, _c, _s = env
    _put(book, R.TAB_POLICY_PROFILE, [])
    out = R.load_supplement_tabs(mask=mask)
    assert out[R.TAB_POLICY_PROFILE]["tab_missing"] is True
    assert book.data(R.TAB_POLICY_PROFILE) == []
    assert book.writes() == []


def test_C4_模組沒有任何寫入函式():
    public = [n for n in dir(R) if not n.startswith("_")]
    for word in ("write", "save", "append", "update", "delete", "put"):
        assert not [n for n in public if word in n.lower()], word


# ═══════════════════════ 儲存格解析（型別層）═══════════════════════

def test_讀取用FORMATTED_VALUE(env):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs())
    R.load_supplement_tabs(mask=mask)
    batch = [c for c in book.calls if c[0] == "values_batch_get"]
    assert batch and batch[0][2] == {"valueRenderOption": "FORMATTED_VALUE"}


def test_U11_正例_純數字基金代號以字串交回前導0保留(env):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["00123", "0050", "2001-01-01", "2001-02-03", ""]))
    rec = R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]["records"][0]
    assert rec["fund_code"] == "0050" and rec["policy_id"] == "00123"
    assert isinstance(rec["fund_code"], str)


def test_持倉補充_正例_五欄解析與列號(env):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(
        ["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", "測試類別甲"],
        ["", "", "", "", ""],
        [" PX-TEST-002 ", "ZZ8888", " 2001-01-02 ", "2001-02-04", ""]))
    out = R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]
    assert out["blank_rows"] == 1 and out["bad_rows"] == []
    first, second = out["records"]
    assert first["_row"] == 2 and first["bucket"] == "測試類別甲"
    assert first["last_checked_on"] == "2001-02-03"
    assert second["_row"] == 4 and second["policy_id"] == "PX-TEST-002"   # 只去前後空白
    assert second["opened_on"] == "2001-01-02" and second["bucket"] is None


@pytest.mark.parametrize("cell", [
    "2001/02/03", "2001-2-3", "20010203", "2001-02-03 10:00", "2001-02-03T04:00:00Z",
    "2001-02-30", "2001-13-01", "36925", "２００１-０２-０３", "2001-02-03T10:20:30",
    "2001-02-03T10:20:30+08:00", "民國90-02-03",
])
def test_R1_反例_最後核對日格式錯一律不收並寫出列號與原文(env, cell):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", cell, ""]))
    out = R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]
    assert out["records"] == []
    (bad,) = out["bad_rows"]
    assert bad["row"] == 2 and "最後核對日" in bad["reason"] and cell in bad["cells"]


@pytest.mark.parametrize("cell", ["2001-01-01", "2000-02-29", "2024-02-29", "2001-12-31"])
def test_R1_正例_合格日期照收(env, cell):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", cell, ""]))
    (rec,) = R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]["records"]
    assert rec["last_checked_on"] == cell


@pytest.mark.parametrize("cell", ["2001-02-29", "1900-02-29"])
def test_R1_反例_非閏年的2月29日不收(env, cell):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", cell, ""]))
    out = R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]
    assert out["records"] == [] and len(out["bad_rows"]) == 1


@pytest.mark.parametrize("col", [0, 1, 2, 3])
def test_持倉補充_反例_不可空欄空白該列不收(env, col):
    book, _c, _s = env
    row = ["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", "甲"]
    row[col] = ""
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(row))
    out = R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]
    assert out["records"] == [] and "不可空" in out["bad_rows"][0]["reason"]


def test_持倉補充_反例_超出欄數有值該列不收(env):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", "", "備註"]))
    out = R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]
    assert out["records"] == [] and "超出" in out["bad_rows"][0]["reason"]


def test_保單資料_正例_七欄解析(env):
    book, _c, _s = env
    _put(book, R.TAB_POLICY_PROFILE, _pp(["PX-TEST-001", "測試保單甲", "測試人壽", "USD", "123456",
                                          "2001-01-01", "paid_up"]))
    (rec,) = R.load_supplement_tabs(mask=mask)[R.TAB_POLICY_PROFILE]["records"]
    assert rec["premium_paid_twd"] == 123456 and rec["status"] == "paid_up" and rec["ccy"] == "USD"


@pytest.mark.parametrize("col,cell", [
    (3, "usd"), (3, "US"), (3, "美元"), (3, "XYZ"), (3, "ABC"),   # BL-0211：三碼字母但非 ISO 4217
    (4, "123,456"), (4, "-1"), (4, "12.5"), (4, "NT$100"), (4, "１２３"),
    (5, "2001/01/01"),
    (6, "Active"), (6, "繳費中"), (6, "lapsed"),
])
def test_保單資料_反例_格式不符該列不收(env, col, cell):
    book, _c, _s = env
    row = ["PX-TEST-001", "測試保單甲", "測試人壽", "USD", "123456", "2001-01-01", "active"]
    row[col] = cell
    _put(book, R.TAB_POLICY_PROFILE, _pp(row))
    out = R.load_supplement_tabs(mask=mask)[R.TAB_POLICY_PROFILE]
    assert out["records"] == [] and len(out["bad_rows"]) == 1


# ═══════════════════════ 失敗處理、遮蔽（第 2 輪：ID 不遮，`ACCEPTANCE.md` 7.2 丙）═══════════════════════

def test_遮蔽_上游失敗訊息_試算表ID原樣保留_秘密值被遮(env):
    book, _c, _s = env
    book.fail_next("open_by_key", PermissionError(f"no access to {SHEET} (ID {SHEET[:12]}…) key={SECRET}"),
                   times=10)
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_supplement_tabs(mask=mask)
    text = str(err.value)
    assert err.value.code == "api"
    assert SHEET in text                        # 7.2 丙：POLICY_SHEET_ID 不遮
    assert SECRET not in text and MASK in text  # 秘密值照舊交給呼叫端的 mask
    assert err.value.__cause__ is None and err.value.__context__ is None


def test_遮蔽_標頭不符訊息_ID原樣保留_秘密值被遮(env):
    book, _c, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, [[SHEET, SECRET]])
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_supplement_tabs(mask=mask)
    assert SHEET in str(err.value) and SECRET not in str(err.value)
    assert err.value.details["actual"] == [SHEET, MASK]


def test_遮蔽_未設ID的訊息不含任何別本ID(env):
    _book, _c, secrets = env
    secrets.pop("POLICY_SHEET_ID")
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_supplement_tabs(mask=mask)
    assert "other-book" not in str(err.value)


def test_遮蔽_本檔不再自帶ID遮蔽():
    assert not hasattr(R, "_hide_id") and not hasattr(R, "SHEET_ID_MASK")


def test_上游失敗登記冷卻_冷卻中不再打上游(env):
    book, _c, _s = env
    book.fail_next("open_by_key", Exception("APIError: [429]: Quota exceeded for quota metric 'Read requests'"))
    with pytest.raises(R.PolicySupplementError):
        R.load_supplement_tabs(mask=mask)
    before = len(book.calls)
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_supplement_tabs(mask=mask)
    assert err.value.code == "cooling"
    assert len(book.calls) == before


# ═══════════════════════ 快取 ═══════════════════════

def test_快取_成功讀取60秒內不重打_過期才重讀(env):
    book, clock, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs())
    R.load_supplement_tabs(mask=mask)
    n = len(book.calls)
    R.load_supplement_tabs(mask=mask)
    assert len(book.calls) == n
    clock.advance(61)
    R.load_supplement_tabs(mask=mask)
    assert len(book.calls) > n


def test_快取_失敗不快取(env):
    book, _clock, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, [["錯"]])
    with pytest.raises(R.PolicySupplementError):
        R.load_supplement_tabs(mask=mask)
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", ""]))
    assert len(R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]["records"]) == 1


def test_快取_登記進CACHE_REGISTRY且全域清除會清掉(env):
    book, _clock, _s = env
    proxies = [f for f in C._CACHE_REGISTRY if getattr(f, "__name__", "") == "_POLICY_SUPPLEMENT_CACHE"]
    assert len(proxies) == 1
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs())
    R.load_supplement_tabs(mask=mask)
    assert proxies[0].cache_info()["size"] == 1
    C.clear_all_caches()
    assert proxies[0].cache_info()["size"] == 0


def test_快取_換一本POLICY_SHEET_ID不會讀到舊本(env, monkeypatch):
    book, _clock, secrets = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", ""]))
    assert len(R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]["records"]) == 1
    other = FakeSpreadsheet()                      # 第二本：分頁不存在
    books = {SHEET: book, SHEET + "-second": other}

    class Router:
        def open_by_key(self, key):
            return FakeClient(books[key]).open_by_key(key)

    monkeypatch.setattr(R, "_make_client", lambda creds: Router())
    secrets["POLICY_SHEET_ID"] = SHEET + "-second"
    out = R.load_supplement_tabs(mask=mask)[R.TAB_HOLDING_SUPPLEMENT]
    assert out["tab_missing"] is True and out["records"] == []
    assert ("open_by_key", SHEET + "-second") in other.calls


def test_快取_命中時交副本_呼叫端改不到快取(env):
    book, _clock, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", "甲"]))
    first = R.load_supplement_tabs(mask=mask)
    first[R.TAB_HOLDING_SUPPLEMENT]["records"][0]["bucket"] = "被改掉"
    first[R.TAB_HOLDING_SUPPLEMENT]["records"].clear()
    second = R.load_supplement_tabs(mask=mask)
    second[R.TAB_HOLDING_SUPPLEMENT]["records"][0]["bucket"] = "又被改"
    third = R.load_supplement_tabs(mask=mask)
    assert third[R.TAB_HOLDING_SUPPLEMENT]["records"][0]["bucket"] == "甲"


def test_快取登記_reload後只有一份且清得到新模組的快取():
    """在子行程裡真的 reload（同一行程 reload 會換掉例外類別，污染其他測試）。"""
    import subprocess
    import sys
    code = (
        "import importlib\n"
        "from infra import cache as C\n"
        "import repositories.policy_supplement_repository as R\n"
        "n = lambda m: sum(1 for f in C._CACHE_REGISTRY if m._registry_name(f) == m.CACHE_PROXY_NAME)\n"
        "assert n(R) == 1, n(R)\n"
        "M = importlib.reload(R)\n"
        "assert n(M) == 1, n(M)\n"
        "M._CACHE[('x', 'y')] = (0.0, {})\n"
        "C.clear_all_caches()\n"
        "assert M._CACHE == {}, M._CACHE\n"
        "print('ok')\n"
    )
    root = pathlib.Path(__file__).resolve().parents[1]
    done = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True)
    assert done.returncode == 0 and done.stdout.strip().endswith("ok"), done.stderr[-2000:]


def test_快取登記_同名舊登記會被換掉(monkeypatch):
    class Stale:
        cleared = False

        def cache_clear(self):
            Stale.cleared = True

        def cache_info(self):
            return {"name": R.CACHE_PROXY_NAME, "size": 0}

    monkeypatch.setattr(C, "_CACHE_REGISTRY", list(C._CACHE_REGISTRY) + [Stale()])
    R._register_cache_proxy()
    entries = [f for f in C._CACHE_REGISTRY if R._registry_name(f) == R.CACHE_PROXY_NAME]
    assert len(entries) == 1 and not isinstance(entries[0], Stale)


def test_快取登記_名稱比對看實例():
    (entry,) = [f for f in C._CACHE_REGISTRY if R._registry_name(f) == R.CACHE_PROXY_NAME]
    assert entry.cache_info()["name"] == "_POLICY_SUPPLEMENT_CACHE"
    assert R._registry_name(object()) == ""


# ═══════════════════════ 保單分頁持倉列 ═══════════════════════

from gspread.worksheet import Worksheet as _GspreadWorksheet  # noqa: E402


class FakePolicyTab(_GspreadWorksheet):
    """假保單分頁：**用 gspread 真的 `Worksheet.get_all_records`**，只替換它底下的 `.get`
    （第 4 輪 A-5）。`__init__` 沒走 gspread 的（它要真的 HTTP client），只放 `title` 需要的 `_properties`。
    `.get` 照 `pad_values=True` 的語意把每列補齊到最寬那一列；空表回 `[[]]`（gspread 自己的空表形狀）。"""

    def __init__(self, title, rows):  # noqa: D401 —— 刻意不呼叫 super().__init__
        self._properties = {"title": title, "sheetId": 0, "index": 0}
        self.rows = rows
        self.calls = 0

    def get(self, *args, **kwargs):
        self.calls += 1
        width = max((len(r) for r in self.rows), default=0)
        return [list(r) + [""] * (width - len(r)) for r in self.rows] or [[]]


class FakePolicyBook:
    def __init__(self, tabs):
        self.tabs = tabs
        self.fail = {}          # 方法名 → 還要失敗幾次（用 ConnectionError 模擬 5xx／連線層）
        self.calls = []

    def _maybe_fail(self, name):
        self.calls.append(name)
        if self.fail.get(name, 0) > 0:
            self.fail[name] -= 1
            raise ConnectionError(f"{name}: 503 backend unavailable")

    def open_by_key(self, key):
        self._maybe_fail("open_by_key")
        return self

    def worksheets(self):
        self._maybe_fail("worksheets")
        return self.tabs


def _good_tab(title="PX-TEST-002"):
    return FakePolicyTab(title, [POLICY_HEAD,
        [title, "ZZ9999", "測試基金甲", "USD", "", "1", "", "1", "1", ""]])


POLICY_HEAD = ["保單編號", "基金代號", "基金名稱", "幣別", "級別", "淨投資金額", "現金給付%",
               "持有單位數", "平均買入單位成本", "平均買入匯率"]


@pytest.fixture
def policy_env(env, monkeypatch):
    book, clock, secrets = env
    holder = {}
    monkeypatch.setattr(R, "_make_client", lambda creds: holder["book"])
    return holder, clock, secrets


def test_保單分頁_真的讀取函式_每列帶分頁名與列號_本金空白與解析失敗分開(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([
        FakePolicyTab("_持倉補充", [["x"]]),                       # 底線分頁不讀
        FakePolicyTab("PX-TEST-001", [POLICY_HEAD,
                                     ["PX-TEST-001", "ZZ9999", "測試基金甲", "USD", "", "300,000", "", "1000", "10", "30"],
                                     ["", "", "", "", "", "", "", "", "", ""],
                                     ["PX-TEST-001", "ZZ8888", "測試基金乙", "USD", "", "", "", "1", "1", ""],
                                     ["PX-TEST-001", "ZZ7777", "測試基金丙", "USD", "", "NT$1,000", "", "1", "1", ""]]),
    ])
    out = R.load_policy_holding_rows(mask=mask)
    rows = out["rows"]
    assert [(r["_tab"], r["_row"]) for r in rows] == [("PX-TEST-001", n) for n in (2, 3, 4, 5)]
    assert rows[0]["invest_twd"] == 300000 and type(rows[0]["invest_twd"]) is int
    assert rows[2]["invest_twd"] is None                       # 空白 → None，不是 0
    assert rows[3]["invest_twd"] is None
    assert out["invest_twd_parse_errors"] == [
        {"tab": "PX-TEST-001", "row": 5, "raw": "NT$1,000",
         "reason": "只收整數（千分位須三位一組、小數部分只能是 0、不收科學記號或其他字元）（原始值：NT$1,000）"}]


def test_U11_真的讀取函式_純數字保單編號與代號被轉成數字_L2擋下並寫明原因(policy_env):
    from services.v2_tables import alo_holdings as A
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([FakePolicyTab("12345", [POLICY_HEAD,
        ["12345", "0050", "測試基金甲", "TWD", "", "300000", "", "1000", "10", ""]])])
    rows = R.load_policy_holding_rows(mask=mask)["rows"]
    assert rows[0]["policy_id"] == 12345 and rows[0]["fund_code"] == 50   # numericise 的結果，前導 0 已失
    empty = {"records": [], "bad_rows": [], "blank_rows": 0, "tab_missing": False}
    sup = {"_row": 2, "_raw": (), "policy_id": "12345", "fund_code": "0050", "opened_on": "2001-01-01",
           "last_checked_on": "2001-02-03", "bucket": None}
    out = A.build_alo_tables(rows, {R.TAB_HOLDING_SUPPLEMENT: dict(empty, records=[sup]),
                                    R.TAB_POLICY_PROFILE: empty})
    assert out["holding"] == []
    (skip,) = out["skipped_holdings"]
    assert skip["tab"] == "12345" and skip["row"] == 2
    assert "前導 0" in skip["reasons"][0]


def test_保單分頁_單一分頁讀失敗_略過並交出分頁名_ID不遮秘密值遮_整頁結果不快取(policy_env):
    holder, _c, _s = policy_env

    class Broken(FakePolicyTab):
        def get_all_records(self, **_kw):
            self.calls += 1
            raise ValueError(f"boom {SHEET} {SECRET}")

    broken = Broken("PX-TEST-009", [])
    holder["book"] = FakePolicyBook([broken, _good_tab()])
    out = R.load_policy_holding_rows(mask=mask)
    (sk,) = out["skipped_tabs"]
    assert sk["tab"] == "PX-TEST-009" and SHEET in sk["error"] and SECRET not in sk["error"]
    assert len(out["rows"]) == 1
    again = R.load_policy_holding_rows(mask=mask)          # 整頁結果不快取；壞分頁進 60 秒短冷卻（第 7 輪 2）
    (sk2,) = again["skipped_tabs"]
    assert sk2["error"].startswith("冷卻中（還剩 60 秒），上次失敗：ValueError: boom")
    assert SECRET not in sk2["error"] and broken.calls == 1


def test_保單分頁_整本打不開轉成api錯誤(policy_env, monkeypatch):
    def boom(client, sheet_id):
        raise RuntimeError(f"列保單分頁失敗：PermissionError (ID {sheet_id[:12]}…) {SECRET}")

    monkeypatch.setattr(R, "_policy_loader", boom)
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    assert err.value.code == "api" and SECRET not in str(err.value)


def test_保單分頁_快取命中交副本_換本不讀舊本(policy_env):
    holder, _c, secrets = policy_env
    holder["book"] = FakePolicyBook([FakePolicyTab("PX-TEST-001", [POLICY_HEAD,
        ["PX-TEST-001", "ZZ9999", "測試基金甲", "USD", "", "1", "", "1", "1", ""]])])
    first = R.load_policy_holding_rows(mask=mask)
    first["rows"][0]["fund_code"] = "被改掉"
    assert R.load_policy_holding_rows(mask=mask)["rows"][0]["fund_code"] == "ZZ9999"
    holder["book"] = FakePolicyBook([])
    secrets["POLICY_SHEET_ID"] = SHEET + "-second"
    assert R.load_policy_holding_rows(mask=mask)["rows"] == []


def test_numpy純量轉原生型別():
    import numpy as np
    assert type(R._native(np.int64(3))) is int and type(R._native(np.float64(1.5))) is float
    assert R._native("x") == "x"


# ═══════════════════════ 第 3 輪 ═══════════════════════

def _eq_book():
    from repositories.policy.v2 import ALL_COLS_V2, ZH_HEADERS_V2
    zh = [ZH_HEADERS_V2[c] for c in ALL_COLS_V2]
    en = list(ALL_COLS_V2)

    class Broken(FakePolicyTab):
        def get_all_records(self, **_kw):
            raise RuntimeError("boom")

    v2zh = [zh,
            ["PX-1", "ZZ9999", "基金甲", "USD", "core", "300,000", "80", "1,234.5", "10.2", "30.1"],
            ["PX-1", "0050", "基金乙", "TWD", "", "", "", "", "", ""],
            ["PX-1", "AB1", "基金丙", "USD", "satellite", "NT$1,000", "abc", "x", "", ""],
            ["", "", "", "", "", "", "", "", "", ""],
            ["12345678", "ZZ1", "基金丁", "USD", "core", "1000.9", "150", "5", "1", "1"],
            ["PX-1", "ZZ2", "基金戊", "USD", "core", "1e3", "", "1", "1", ""],
            ["PX-1", "ZZ3", "基金己", "USD", "core", "0", "", "1", "1", ""],
            ["PX-1", "ZZ4", "基金庚", "USD", "core", "1,00,0", "", "1", "1", ""],          # B-D 分組錯
            ["PX-1", "ZZ5", "基金辛", "USD", "core", "1" + "0" * 18, "", "1", "1", ""],    # B-D 19 位
            ["PX-1", "ZZ6", "基金壬", "USD", "core", "1,000.00", "", "1", "1", ""]]        # B-C 兩路都 1000
    v2en = [en, ["PX-2", "EN1", "英文基金", "USD", "core", "500", "100", "1", "1", "1"]]
    both = [zh + ["invest_twd"],                                                          # B-E 兩個本金標頭並存
            ["PX-5", "BO1", "雙欄基金", "USD", "core", "111", "", "1", "1", "", "222"]]
    legacy = [zh[:4] + ["類型", "平均買入含息單位成本", "金額"] + zh[4:],
              ["PX-3", "LG1", "舊基金", "USD", "fund", "9", "8", "core", "700", "50", "2", "3", "4"]]
    v1 = [["policy_id", "fund_url", "invest_date", "currency", "invest_twd", "policy_tier", "fx_avg",
           "units", "avg_nav", "notes"],
          ["PX-4", "https://www.moneydj.com/funddj/ya/yp010000.djhtm?a=ACTI71", "2020-01-01", "USD",
           "1000", "core", "31", "2", "3", ""],
          ["fund_url", "fund_url", "invest_date", "currency", "", "", "", "", "", ""],   # 鬼列
          ["PX-4", "ZZ7", "2020-01-01", "TWD", "", "satellite", "", "", "", ""]]
    return FakePolicyBook([
        FakePolicyTab("甲", v2zh), FakePolicyTab("乙", v2en), FakePolicyTab("丙", legacy),
        FakePolicyTab("戊", both),
        FakePolicyTab("丁", v1), Broken("壞分頁", []), FakePolicyTab("_持倉補充", [["x"], ["y"]]),
        FakePolicyTab("Policies", [en, ["PX-9"] + [""] * 9]), FakePolicyTab("空", [en])])


def _assert_equivalent(new_loader):
    import math

    from repositories.policy.v2 import ALL_COLS_V2, load_all_policies_v2_with_error
    book = _eq_book()
    df, old_skipped = load_all_policies_v2_with_error(book, "sid", cache_user=None)
    old = [{k: R._native(v) for k, v in r.items()} for r in df.to_dict(orient="records")]
    new, new_skipped, parse_errors, _tab_count, _read_ok = new_loader(book, "sid")
    assert [t["tab"] for t in old_skipped] == [t["tab"] for t in new_skipped] == ["壞分頁"]
    assert len(old) == len(new) == 15
    assert [r["_tab"] for r in new] == ["甲"] * 10 + ["乙", "丙", "戊", "丁", "丁"]
    assert [r["invest_twd"] for r in new if r["_tab"] == "戊"] == [222]      # B-E：英文欄優先，與舊路同
    assert [r["_row"] for r in new if r["_tab"] == "丁"] == [2, 4]   # 鬼列被濾掉，列號照舊
    failed = {(e["tab"], e["row"]) for e in parse_errors}
    invest_diffs = []
    for o, n in zip(old, new):
        for col in ALL_COLS_V2:
            a, b = o[col], n[col]
            same = (a == b and type(a) is type(b)) or (
                isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))
            if same:
                continue
            if col == "div_cash_pct":
                # 刻意差異（2026-12-10 P1 A1，Missing≠0）：舊路把缺值／無法解析填成 100（clip 超界）；新路只讓 state=value 給數值，
                # 其餘（缺值、恰為 0／100 無確證、超界、無法解析）→ None＋state，不再捏造「全部現金給付」。
                assert b is None and n["div_cash_pct_state"] in ("missing", "unknown"), (n["_tab"], n["_row"], a, b)
                continue
            assert col == "invest_twd", (n["_tab"], n["_row"], col, a, b)
            # 刻意差異（2026-12-10 起舊路空白／解析失敗亦回 None，兩路在這些格已相同，不再列為差異）：
            # 只剩新路「更嚴」的拒收（新 None，且列在清單上）
            assert b is None, (n["_tab"], n["_row"], a, b)
            assert a == 0 or (n["_tab"], n["_row"]) in failed, (n["_tab"], n["_row"], a)
            invest_diffs.append((n["_tab"], n["_row"]))
    # 刻意差異逐格說明（其餘每一格兩路完全相同）：
    #   （甲3 空白、甲4 `NT$1,000`、甲5 整列空白、丁4 空白：2026-12-10 起舊路亦回 None，兩路相同，不再是差異。）
    #   甲6 `1000.9`（舊捨去成 1000 → 新拒收，第 3 輪裁定 5）；
    #   甲7 `1e3`（舊 1000 → 新拒收，第 3 輪裁定 5）；甲9 `1,00,0`（舊刪逗號成 1000 → 新拒收，第 4 輪 B-D）；
    #   甲10 19 位數（舊照收 → 新拒收，第 4 輪 B-D）。
    #   甲8 `0` 兩路都 0；甲11 `1,000.00` 兩路都 1000（第 4 輪 B-C）；戊2 兩欄並存兩路都取英文欄 222（B-E）。
    assert sorted(invest_diffs) == sorted([("甲", 6), ("甲", 7), ("甲", 9), ("甲", 10)])
    # div_cash_pct：新路 state=value 的格必與舊路相同（不改正常值）；其餘格由上面迴圈驗證為 None＋state
    for o, n in zip(old, new):
        if n["div_cash_pct_state"] == "value":
            assert n["div_cash_pct"] == o["div_cash_pct"], (n["_tab"], n["_row"])
        else:
            assert n["div_cash_pct"] is None
    assert sorted(failed) == [("甲", 4), ("甲", 6), ("甲", 7), ("甲", 9), ("甲", 10)]


def test_第3輪裁定1_等價鎖定_新舊兩條讀取路徑逐列逐欄相同_只差本金欄的刻意差異():
    """`P-POLICYREADDUPE-1`：兩條路重複約 25 行。任一邊改了欄名對映或分頁過濾而另一邊沒改，這裡轉紅。
    涵蓋：v2 中文標頭、英文標頭、舊中文別名（13 欄分頁）、兩個本金標頭並存、v1 分頁、鬼列、
    讀取失敗分頁、`_` 開頭分頁、`Policies` 分頁、只有標頭的空分頁。假分頁用 gspread 真的 `get_all_records`。"""
    _assert_equivalent(R._default_policy_loader)


@pytest.mark.parametrize("mutate", ["drop_row", "rename_value", "extra_tab_filter"])
def test_第3輪裁定1_等價鎖定的負控_新路任一處走樣就轉紅(mutate):
    def loader(book, sid):
        rows, skipped, errors, count, read_ok = R._default_policy_loader(book, sid)
        if mutate == "drop_row":
            rows = rows[:-1]
        elif mutate == "rename_value":
            rows[0] = dict(rows[0], fund_name="走樣")
        else:
            rows = [r for r in rows if r["_tab"] != "乙"]
        return rows, skipped, errors, count, read_ok

    with pytest.raises(AssertionError):
        _assert_equivalent(loader)


def test_第3輪裁定3_分頁持續429_連跑會進入冷卻_不會每次都打上游(policy_env):
    holder, _c, _s = policy_env

    class Quota(FakePolicyTab):
        def get_all_records(self, **_kw):
            self.calls += 1
            raise _api_error(429, f"Quota exceeded for quota metric 'Read requests' {SECRET}")

    tab = Quota("PX-TEST-001", [])
    holder["book"] = FakePolicyBook([_good_tab(), tab])   # 好分頁先讀；429 之後的分頁不讀（第 8 輪 2）
    reached, cooling = 0, 0
    for _ in range(21):
        try:
            R.load_policy_holding_rows(mask=mask)
            reached += 1
        except R.PolicySupplementError as err:
            assert err.code == "cooling"
            cooling += 1
            # 第 6 輪 B 組 3：冷卻訊息附最後一次被略過的分頁名與原因（經 mask）
            assert "最後一次被略過的分頁：PX-TEST-001" in str(err) and "429" in str(err)
            assert SECRET not in str(err) and MASK in str(err)
    assert reached <= 3 and cooling >= 18, (reached, cooling)
    assert SB.should_skip(GR.quota_key(R.ACTOR))[0]                    # 429 → 配額鑰匙
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]          # 不另登記 sheet 冷卻


def test_第3輪裁定3_部分分頁失敗不解除既有冷卻(policy_env, monkeypatch):
    holder, _c, _s = policy_env
    called = []
    monkeypatch.setattr(GR, "record_gspread_success", lambda *a: called.append(a))

    class Broken(FakePolicyTab):
        def get_all_records(self, **_kw):
            raise ValueError("boom")

    holder["book"] = FakePolicyBook([Broken("PX-TEST-009", []), _good_tab()])
    R.load_policy_holding_rows(mask=mask)
    assert called == []
    _c.advance(60)     # 分頁清單快取 60 秒
    holder["book"] = FakePolicyBook([_good_tab()])
    R.load_policy_holding_rows(mask=mask)
    assert len(called) == 1                      # 全部分頁都讀到才算成功


def test_第3輪裁定4_open_by_key與worksheets遇5xx會重試(policy_env):
    holder, _c, _s = policy_env
    book = FakePolicyBook([FakePolicyTab("PX-TEST-001", [POLICY_HEAD,
        ["PX-TEST-001", "ZZ9999", "測試基金甲", "USD", "", "1", "", "1", "1", ""]])])
    book.fail = {"open_by_key": 1, "worksheets": 1}
    holder["book"] = book
    out = R.load_policy_holding_rows(mask=mask)
    assert len(out["rows"]) == 1
    assert book.calls.count("open_by_key") == 2 and book.calls.count("worksheets") == 2


# ⚠️ 第 4 輪總管裁定 B-C 改寫本測試：「小數部分全為 0」（`1000.0`、`1,000.00`）改為接受 → 1000；
#    其餘小數照舊拒收。第 3 輪原本把 `1000.0` 釘成拒收（有意識的更正，不是漏刪；決策者 AI 總管）。
# 第 4 輪 B-D 另加：千分位分組不合法、超過 18 位數 → 解析失敗。
@pytest.mark.parametrize("text,expected", [
    ("1,000.7", None), ("1000.5", None), ("1e3", None), ("1E3", None), ("1000.01", None),
    ("1000.0", 1000), ("1,000.00", 1000), ("1000.000", 1000),
    ("1,000", 1000), ("12,345,678", 12345678), ("300000", 300000), (" 42 ", 42), ("-5", -5),
    ("", None), ("   ", None),
    ("1,00,0", None), (",1000", None), ("1000,", None), ("1,0000", None), ("10,00", None),
    ("1000.", None), (".0", None), ("１０００", None),
    ("9" * 18, int("9" * 18)), ("9" * 19, None), ("0" + "9" * 18, int("9" * 18)),
    ("999,999,999,999,999,999", int("9" * 18)), ("1,000,000,000,000,000,000", None),
])
def test_第3輪裁定5_本金小數與科學記號列為解析失敗_不捨去(text, expected):
    value, reason = R._invest_twd_from_text(text)
    assert value == expected
    if text.strip() and expected is None:
        assert reason is not None and text in reason     # 原文，不截斷
    else:
        assert reason is None


def test_第3輪裁定5_原文不截斷(policy_env):
    holder, _c, _s = policy_env
    raw = "1000." + "5" * 60
    holder["book"] = FakePolicyBook([FakePolicyTab("PX-TEST-001", [POLICY_HEAD,
        ["PX-TEST-001", "ZZ9999", "測試基金甲", "USD", "", raw, "", "1", "1", ""]])])
    (err,) = R.load_policy_holding_rows(mask=mask)["invest_twd_parse_errors"]
    assert err["raw"] == raw and raw in err["reason"]


def test_第3輪裁定6_空白列旗標只看每一欄都空白(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([FakePolicyTab("PX-TEST-001", [POLICY_HEAD,
        [""] * 10, ["", "", "測試基金甲", "", "", "", "", "", "", ""]])])
    rows = R.load_policy_holding_rows(mask=mask)["rows"]
    assert [r["_blank"] for r in rows] == [True, False]


def test_第3輪裁定7_標頭重複_轉成中文且保留例外類別名稱(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([FakePolicyTab("PX-TEST-001", [["保單編號", "保單編號"], ["a", "b"]]),
                                     _good_tab()])
    (sk,) = R.load_policy_holding_rows(mask=mask)["skipped_tabs"]
    assert sk["error"] == "GSpreadException: 第 1 列不是標頭，或標頭有空白或重複的欄位"
    assert "expected_headers" not in sk["error"]


def test_第3輪裁定7_反例_其他例外照原文():
    assert R._tab_error_text(ValueError("x y")) == "ValueError: x y"


# ═══════════════════════ 第 4 輪 ═══════════════════════

def _bad_and_good_book():
    bad = FakePolicyTab("PX-TEST-001", [["保單編號", "保單編號"], ["a", "b"]])     # 永久性錯誤
    good = FakePolicyTab("PX-TEST-002", [POLICY_HEAD,
        ["PX-TEST-002", "ZZ9999", "測試基金甲", "USD", "", "1", "", "1", "1", ""]])
    return bad, good


def test_第7輪_永久壞分頁連跑_每次都有好分頁資料與壞分頁原因_壞分頁60秒內只讀1次(policy_env):
    holder, clock, _s = policy_env
    bad, good = _bad_and_good_book()
    holder["book"] = FakePolicyBook([bad, good])
    for _ in range(12):                       # 0、20、40 … 220 秒
        out = R.load_policy_holding_rows(mask=mask)
        assert len(out["rows"]) == 1 and out["rows"][0]["_tab"] == "PX-TEST-002"
        assert [t["tab"] for t in out["skipped_tabs"]] == ["PX-TEST-001"]
        assert "第 1 列不是標頭" in out["skipped_tabs"][0]["error"]    # 冷卻中也照樣帶上次原因
        clock.advance(20)
    assert bad.calls == 4                     # 第 7 輪 2：壞分頁 60 秒短冷卻 → 0、60、120、180 秒各讀一次
    assert good.calls == 4                    # 好分頁 0、60、120、180 秒各讀一次
    # 分頁清單：60 秒快取，但每次有分頁讀取失敗就作廢（第 7 輪 4）→ 0、20、80、140、200 秒各重列一次
    assert holder["book"].calls.count("worksheets") == 5


def test_第6輪_快取長度釘住60秒(policy_env):
    holder, clock, _s = policy_env
    assert R.CACHE_TTL_SEC == 60.0
    good = _good_tab()
    holder["book"] = FakePolicyBook([good])
    R.load_policy_holding_rows(mask=mask)
    clock.advance(59.9)
    R.load_policy_holding_rows(mask=mask)
    assert good.calls == 1
    clock.advance(0.1)
    R.load_policy_holding_rows(mask=mask)
    assert good.calls == 2


def test_第7輪_暫時性5xx_60秒內列為冷卻_到期後恢復(policy_env):
    holder, clock, _s = policy_env

    class Flaky(FakePolicyTab):
        fail_once = True

        def get(self, *args, **kwargs):
            if Flaky.fail_once:
                Flaky.fail_once = False
                self.calls += 1
                raise ConnectionError("503 backend unavailable")
            return super().get(*args, **kwargs)

    flaky = Flaky("PX-TEST-003", [POLICY_HEAD,
        ["PX-TEST-003", "ZZ1", "測試基金丙", "USD", "", "1", "", "1", "1", ""]])
    holder["book"] = FakePolicyBook([flaky, _good_tab()])
    first = R.load_policy_holding_rows(mask=mask)
    assert [t["tab"] for t in first["skipped_tabs"]] == ["PX-TEST-003"]
    second = R.load_policy_holding_rows(mask=mask)        # 時鐘沒動 → 仍在短冷卻
    assert [t["tab"] for t in second["skipped_tabs"]] == ["PX-TEST-003"]
    assert second["skipped_tabs"][0]["error"].startswith("冷卻中（還剩 60 秒），上次失敗：ConnectionError")
    assert flaky.calls == 1 and len(second["rows"]) == 1
    clock.advance(60)
    third = R.load_policy_holding_rows(mask=mask)
    assert third["skipped_tabs"] == [] and len(third["rows"]) == 2


def test_第6輪_分頁快取命中交副本(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_good_tab()])
    first = R.load_policy_holding_rows(mask=mask)
    first["rows"][0]["fund_code"] = "被改掉"
    first["rows"].clear()
    second = R.load_policy_holding_rows(mask=mask)        # 快取命中
    assert second["rows"][0]["fund_code"] == "ZZ9999"
    second["rows"][0]["fund_code"] = "又被改掉"
    third = R.load_policy_holding_rows(mask=mask)
    assert third["rows"][0]["fund_code"] == "ZZ9999"


def test_第6輪_換ID_同名分頁不讀舊本的分頁快取(policy_env):
    holder, _c, secrets = policy_env
    holder["book"] = FakePolicyBook([_good_tab("PX-SAME")])
    assert R.load_policy_holding_rows(mask=mask)["rows"][0]["fund_name"] == "測試基金甲"
    other = FakePolicyTab("PX-SAME", [POLICY_HEAD,
        ["PX-SAME", "ZZ8888", "另一本的基金", "USD", "", "1", "", "1", "1", ""]])
    holder["book"] = FakePolicyBook([other])
    secrets["POLICY_SHEET_ID"] = SHEET + "-second"
    (row,) = R.load_policy_holding_rows(mask=mask)["rows"]
    assert row["fund_name"] == "另一本的基金" and other.calls == 1


def test_第6輪_全域清除會清掉分頁快取(policy_env):
    holder, _c, _s = policy_env
    good = _good_tab()
    holder["book"] = FakePolicyBook([good])
    R.load_policy_holding_rows(mask=mask)
    R.load_policy_holding_rows(mask=mask)
    assert good.calls == 1
    C.clear_all_caches()
    R.load_policy_holding_rows(mask=mask)
    assert good.calls == 2


def test_第6輪_所有分頁都失敗_拋api錯誤帶各分頁原因_不回空表(policy_env):
    holder, _c, _s = policy_env

    class Broken(FakePolicyTab):
        def get_all_records(self, **_kw):
            raise ValueError(f"boom-{self.title} {SECRET}")

    holder["book"] = FakePolicyBook([Broken("PX-A", []), Broken("PX-B", [])])
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    text = str(err.value)
    assert err.value.code == "api"
    assert "所有保單分頁都讀取失敗" in text and "boom-PX-A" in text and "boom-PX-B" in text
    assert SECRET not in text
    assert [t["tab"] for t in err.value.details["skipped_tabs"]] == ["PX-A", "PX-B"]


def test_第6輪_反例_沒有保單分頁不算全部失敗_回空表(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([])
    assert R.load_policy_holding_rows(mask=mask)["rows"] == []


def test_第6輪B4_略過原因前綴不重複():
    class APIError(Exception):
        pass

    assert R._tab_error_text(APIError("APIError: [500]: boom")) == "APIError: [500]: boom"
    assert R._tab_error_text(APIError("[500]: boom")) == "APIError: [500]: boom"


def test_第5輪改判_反例_非429的部分失敗不登記任何冷卻(policy_env):
    holder, _c, _s = policy_env
    bad, good = _bad_and_good_book()
    holder["book"] = FakePolicyBook([bad, good])
    R.load_policy_holding_rows(mask=mask)
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert not SB.should_skip(GR.quota_key(R.ACTOR))[0]


def test_第5輪改判_反例_沒有分頁失敗也不登記冷卻(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([FakePolicyTab("PX-TEST-002", [POLICY_HEAD,
        ["PX-TEST-002", "ZZ9999", "測試基金甲", "USD", "", "1", "", "1", "1", ""]])])
    R.load_policy_holding_rows(mask=mask)
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]


def test_第4輪BE_兩個本金標頭並存時取英文欄_與舊路相同(policy_env):
    from repositories.policy.v2 import ALL_COLS_V2, ZH_HEADERS_V2
    holder, _c, _s = policy_env
    zh = [ZH_HEADERS_V2[c] for c in ALL_COLS_V2]
    holder["book"] = FakePolicyBook([FakePolicyTab("PX-5", [zh + ["invest_twd"],
        ["PX-5", "BO1", "雙欄基金", "USD", "", "111", "", "1", "1", "", "222"]])])
    (row,) = R.load_policy_holding_rows(mask=mask)["rows"]
    assert row["invest_twd"] == 222


def test_第4輪A5_假分頁走的是gspread真的get_all_records():
    from gspread.worksheet import Worksheet
    assert FakePolicyTab.get_all_records is Worksheet.get_all_records


def test_第5輪A6_兩個本金欄並存_英文欄空白_L2原因寫明讀的是invest_twd欄(policy_env):
    from repositories.policy.v2 import ALL_COLS_V2, ZH_HEADERS_V2
    from services.v2_tables import alo_holdings as A
    holder, _c, _s = policy_env
    zh = [ZH_HEADERS_V2[c] for c in ALL_COLS_V2]
    holder["book"] = FakePolicyBook([FakePolicyTab("PX-5", [zh + ["invest_twd"],
        ["PX-5", "BO1", "雙欄基金", "USD", "", "111", "", "1", "1", "", ""]])])
    rows = R.load_policy_holding_rows(mask=mask)["rows"]
    assert rows[0]["invest_twd"] is None and rows[0]["_invest_both"] is True
    empty = {"records": [], "bad_rows": [], "blank_rows": 0, "tab_missing": False}
    sup = {"_row": 2, "_raw": (), "policy_id": "PX-5", "fund_code": "BO1", "opened_on": "2001-01-01",
           "last_checked_on": "2001-02-03", "bucket": None}
    out = A.build_alo_tables(rows, {R.TAB_HOLDING_SUPPLEMENT: dict(empty, records=[sup]),
                                    R.TAB_POLICY_PROFILE: empty})
    (skip,) = out["skipped_holdings"]
    assert "讀的是 invest_twd 欄" in skip["reasons"][0]


def test_第5輪A6_反例_只有一個本金欄時_原因不提兩欄(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([FakePolicyTab("PX-TEST-001", [POLICY_HEAD,
        ["PX-TEST-001", "ZZ9999", "測試基金甲", "USD", "", "", "", "1", "1", ""]])])
    (row,) = R.load_policy_holding_rows(mask=mask)["rows"]
    assert row["_invest_both"] is False


# ═══════════════════════ 第 7 輪 ═══════════════════════

class _Raising(FakePolicyTab):
    """每次讀取都拋同一個例外的假分頁。"""

    def __init__(self, title, exc):
        super().__init__(title, [])
        self.exc = exc

    def get(self, *args, **kwargs):
        self.calls += 1
        raise self.exc


def test_第7輪1_分頁名含429_實際回400_不算配額_只冷卻那一張(policy_env):
    holder, _c, _s = policy_env
    bad = _Raising("PX-429", _api_error(400, "Unable to parse range: 'PX-429'!A1"))
    holder["book"] = FakePolicyBook([bad, _good_tab()])
    out = R.load_policy_holding_rows(mask=mask)
    assert [t["tab"] for t in out["skipped_tabs"]] == ["PX-429"]
    assert not SB.should_skip(GR.quota_key(R.ACTOR))[0]
    assert R.tab_cooling(SHEET, "PX-429")[0]
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]


def test_第7輪1_ID含429的連線錯誤_不登記配額冷卻(policy_env):
    holder, _c, secrets = policy_env
    secrets["POLICY_SHEET_ID"] = "sheet-with-429-inside"
    bad = _Raising("PX-A", ConnectionError("connect to sheet-with-429-inside failed"))
    holder["book"] = FakePolicyBook([bad, _good_tab()])
    R.load_policy_holding_rows(mask=mask)
    assert not SB.should_skip(GR.quota_key(R.ACTOR))[0]
    assert R.tab_cooling("sheet-with-429-inside", "PX-A")[0]


def test_第7輪1_真429照登記配額冷卻_不登記分頁冷卻(policy_env):
    holder, _c, _s = policy_env
    bad = _Raising("PX-A", _api_error(429, "Quota exceeded"))
    holder["book"] = FakePolicyBook([_good_tab(), bad])
    R.load_policy_holding_rows(mask=mask)
    assert SB.should_skip(GR.quota_key(R.ACTOR))[0]
    assert not R.tab_cooling(SHEET, "PX-A")[0]


@pytest.mark.parametrize("exc,expected", [
    (_api_error(429, "x"), True), (_api_error(400, "429"), False), (_api_error(500, "x"), False),
    (ConnectionError("429"), False), (Exception("APIError: [429]: Quota exceeded"), False),
])
def test_第7輪1_配額判斷只看狀態碼(exc, expected):
    assert R.is_rate_limited(exc) is expected


def test_第7輪2_全部分頁都在失敗或冷卻_照樣拋api(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError("a")), _Raising("PX-B", ValueError("b"))])
    for _ in range(2):                  # 第 1 次：都讀失敗；第 2 次：都在冷卻
        with pytest.raises(R.PolicySupplementError) as err:
            R.load_policy_holding_rows(mask=mask)
        assert err.value.code == "api"
    assert "冷卻中" in str(err.value)


def test_第7輪2_好分頁不受壞分頁冷卻影響(policy_env):
    holder, clock, _s = policy_env
    good = _good_tab()
    holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError("a")), good])
    for _ in range(3):
        assert len(R.load_policy_holding_rows(mask=mask)["rows"]) == 1
        clock.advance(61)
    assert good.calls == 3


def test_第7輪3_最後被略過的分頁_存入前已遮蔽_整頁成功時清除(policy_env):
    holder, clock, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError(f"boom {SECRET}")), _good_tab()])
    R.load_policy_holding_rows(mask=mask)
    stored = R._LAST_SKIPPED[SHEET]
    assert stored == [("PX-A", f"ValueError: boom {MASK}", False, True)]   # 第 11 輪 3：多記「實際讀取失敗」
    assert SECRET not in repr(R._LAST_SKIPPED)
    clock.advance(60)
    holder["book"] = FakePolicyBook([_good_tab()])
    R.load_policy_holding_rows(mask=mask)
    assert SHEET not in R._LAST_SKIPPED


@pytest.mark.parametrize("how", ["clear_cache", "clear_all_caches"])
def test_第7輪3_清快取時一併清除最後被略過的分頁(policy_env, how):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError("a")), _good_tab()])
    R.load_policy_holding_rows(mask=mask)
    assert SHEET in R._LAST_SKIPPED
    R.clear_cache() if how == "clear_cache" else C.clear_all_caches()
    assert R._LAST_SKIPPED == {}


def test_第7輪3_冷卻訊息列出全部被略過的分頁_標出觸發冷卻的那張(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_good_tab(), _Raising("PX-A", ValueError(f"a {SECRET}")),
                                     _Raising("PX-B", _api_error(429, "Quota exceeded"))])
    R.load_policy_holding_rows(mask=mask)
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    text = str(err.value)
    assert err.value.code == "cooling"
    assert "PX-A：ValueError: a" in text and "PX-B（觸發冷卻）：" in text
    assert "PX-A（觸發冷卻）" not in text and SECRET not in text


def test_第7輪4_任一分頁讀取失敗就作廢分頁清單快取(policy_env):
    holder, clock, _s = policy_env
    book = FakePolicyBook([_Raising("PX-A", ValueError("a")), _good_tab()])
    holder["book"] = book
    R.load_policy_holding_rows(mask=mask)
    assert book.calls.count("worksheets") == 1
    R.load_policy_holding_rows(mask=mask)        # 清單已作廢 → 重列；PX-A 在冷卻中，不算讀取失敗
    assert book.calls.count("worksheets") == 2
    R.load_policy_holding_rows(mask=mask)        # 上一次沒有讀取失敗 → 清單快取命中
    assert book.calls.count("worksheets") == 2


def test_第7輪4_反例_沒有讀取失敗時分頁清單快取照用(policy_env):
    holder, _c, _s = policy_env
    book = FakePolicyBook([_good_tab()])
    holder["book"] = book
    for _ in range(3):
        R.load_policy_holding_rows(mask=mask)
    assert book.calls.count("worksheets") == 1


def test_第7輪6_等價鎖定_快取版連跑兩次_第二次命中快取_兩次都與舊路等價(monkeypatch):
    R.clear_cache()
    SB.reset_all()
    try:
        _assert_equivalent(R._cached_policy_loader)
        fetched = []
        real = R._fetch_policy_tab
        monkeypatch.setattr(R, "_fetch_policy_tab",
                            lambda ws, *a, **k: (fetched.append(ws.title), real(ws, *a, **k))[1])
        _assert_equivalent(R._cached_policy_loader)
        assert fetched == ["壞分頁"]          # 只有讀失敗的那張重讀，其餘全命中分頁快取
    finally:
        R.clear_cache()
        SB.reset_all()


# ═══════════════════════ 第 7b 輪：本檔自己的 429 重試 ═══════════════════════

@pytest.fixture
def slept(monkeypatch):
    record = []
    monkeypatch.setattr(GR.time, "sleep", lambda s: record.append(s))
    return record


def test_第7b輪_分頁名含429_實際回400_只試1次不睡(slept):
    tab = _Raising("PX-429", _api_error(400, "Unable to parse range: 'PX-429'!A1"))
    with pytest.raises(Exception):
        R._fetch_policy_tab(tab)
    assert tab.calls == 1 and slept == []


def test_第7b輪_連線錯誤含429字樣_只試1次不睡(slept):
    tab = _Raising("PX-A", ConnectionError("connect to sheet-with-429 failed"))
    with pytest.raises(ConnectionError):
        R._fetch_policy_tab(tab)
    assert tab.calls == 1 and slept == []


def test_第7b輪_真429照退避重試_用完才拋(slept):
    tab = _Raising("PX-A", _api_error(429, "Quota exceeded"))
    with pytest.raises(Exception):
        R._fetch_policy_tab(tab)
    assert tab.calls == len(GR.DEFAULT_QUOTA_BACKOFFS)
    assert slept == list(GR.DEFAULT_QUOTA_BACKOFFS[:-1])


def test_第7b輪_真429後恢復_回傳資料(slept):
    class Recovering(FakePolicyTab):
        attempts = 0

        def get(self, *args, **kwargs):
            Recovering.attempts += 1
            if Recovering.attempts <= 2:
                raise _api_error(429, "Quota exceeded")
            return super().get(*args, **kwargs)

    tab = Recovering("PX-B", [["a"], ["1"]])
    assert R._fetch_policy_tab(tab) == [{"a": "1"}]
    assert Recovering.attempts == 3 and slept == list(GR.DEFAULT_QUOTA_BACKOFFS[:2])


def test_第7b輪_不再經過共用的_with_quota_retry(monkeypatch):
    from repositories.policy import _helpers as H

    def forbidden(*_a, **_k):
        raise AssertionError("不得呼叫共用的 _with_quota_retry")

    monkeypatch.setattr(H, "_with_quota_retry", forbidden)
    assert R._fetch_policy_tab(_good_tab()) != []


# ═══════════════════════ 第 8 輪 ═══════════════════════

def test_第8輪2_五十張分頁同時429_打上游與睡眠都有上限_其餘分頁不讀(policy_env, slept):
    holder, _c, _s = policy_env
    tabs = [_Raising(f"PX-{i:02d}", _api_error(429, "Quota exceeded")) for i in range(50)]
    holder["book"] = FakePolicyBook(tabs)
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    assert err.value.code == "api"                                     # 沒有任何資料 → 不回空表
    upstream = sum(t.calls for t in tabs) + len(holder["book"].calls)
    assert upstream <= 6, upstream                                    # 4 次重試＋open_by_key＋worksheets
    assert sum(slept) <= 7.0, slept                                  # 1＋2＋4
    skipped = err.value.details["skipped_tabs"]
    assert len(skipped) == 50
    assert [t["error"] for t in skipped[1:]] == [R.QUOTA_UNREAD_TEXT] * 49
    assert SB.should_skip(GR.quota_key(R.ACTOR))[0]


def test_第8輪2_配額耗盡後_已在快取的分頁照用_要打上游的才不讀(policy_env, slept):
    holder, clock, _s = policy_env
    good, later = _good_tab("PX-GOOD"), _good_tab("PX-LATER")
    holder["book"] = FakePolicyBook([good])
    R.load_policy_holding_rows(mask=mask)                             # PX-GOOD 進分頁快取
    SB.reset_all()
    quota = _Raising("PX-429", _api_error(429, "Quota exceeded"))
    R._CACHE.pop((SHEET, "policy_tab_list"), None)
    holder["book"] = FakePolicyBook([quota, good, later])
    out = R.load_policy_holding_rows(mask=mask)
    assert [r["_tab"] for r in out["rows"]] == ["PX-GOOD"] and good.calls == 1
    assert {t["tab"]: t["error"] for t in out["skipped_tabs"]}["PX-LATER"] == R.QUOTA_UNREAD_TEXT
    assert later.calls == 0


def test_第8輪3_暫時性5xx先用本檔重試吃掉_不進分頁冷卻(policy_env, slept):
    holder, _c, _s = policy_env

    class Once5xx(FakePolicyTab):
        attempts = 0

        def get(self, *args, **kwargs):
            Once5xx.attempts += 1
            if Once5xx.attempts == 1:
                raise _api_error(503, "backend unavailable")
            return super().get(*args, **kwargs)

    tab = Once5xx("PX-B", [POLICY_HEAD, ["PX-B", "ZZ1", "測試基金", "USD", "", "1", "", "1", "1", ""]])
    holder["book"] = FakePolicyBook([tab])
    out = R.load_policy_holding_rows(mask=mask)
    assert out["skipped_tabs"] == [] and len(out["rows"]) == 1
    assert slept == [GR.DEFAULT_QUOTA_BACKOFFS[0]] and not R.tab_cooling(SHEET, "PX-B")[0]


def test_第8輪3_5xx重試用完仍失敗_才登記分頁冷卻(policy_env, slept):
    holder, _c, _s = policy_env
    bad = _Raising("PX-B", _api_error(503, "backend unavailable"))
    holder["book"] = FakePolicyBook([_good_tab(), bad])
    out = R.load_policy_holding_rows(mask=mask)
    assert bad.calls == len(GR.DEFAULT_QUOTA_BACKOFFS)
    assert [t["tab"] for t in out["skipped_tabs"]] == ["PX-B"]
    assert R.tab_cooling(SHEET, "PX-B")[0]


@pytest.mark.parametrize("status", [403, 404])
def test_第8輪4_實際讀取的分頁全部同一類HTTP錯誤_改登記整本鑰匙(policy_env, slept, status):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(status, "x")),
                                     _Raising("PX-B", _api_error(status, "y"))])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert not R.tab_cooling(SHEET, "PX-A")[0] and not R.tab_cooling(SHEET, "PX-B")[0]
    assert not SB.should_skip(GR.quota_key(R.ACTOR))[0]


def test_第8輪4_反例_只有部分分頁失敗_仍逐分頁登記(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(403, "x")), _good_tab()])
    R.load_policy_holding_rows(mask=mask)
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert R.tab_cooling(SHEET, "PX-A")[0]


def test_第8輪4_反例_錯誤類別不同_仍逐分頁登記(policy_env, slept):
    holder, _c, _s = policy_env
    # 第 10 輪更正：原用 403＋500，500 會觸發第 10 輪 1 的 5xx 升級；改用 403（blocked）＋404（unreachable），
    # 仍是「類別不同、沒有 5xx」。
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(403, "x")),
                                     _Raising("PX-B", _api_error(404, "y"))])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert R.tab_cooling(SHEET, "PX-A")[0] and R.tab_cooling(SHEET, "PX-B")[0]


def test_第8輪4_反例_沒有狀態碼的錯誤不升級成整本(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError("a")), _Raising("PX-B", ValueError("b"))])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert R.tab_cooling(SHEET, "PX-A")[0]


def test_第8輪5_分頁冷卻存在本檔_不佔source_backoff的鑰匙(policy_env):
    holder, _c, _s = policy_env
    tabs = [_Raising(f"PX-{i:03d}", ValueError("bad")) for i in range(200)] + [_good_tab()]
    holder["book"] = FakePolicyBook(tabs)
    R.load_policy_holding_rows(mask=mask)
    assert len(R._TAB_COOLDOWN) == 200
    assert not [s for s in SB.get_backoff_state() if "tab" in s["source"]]
    SB.record_failure(GR.quota_key(R.ACTOR), "rate_limited")
    for i in range(300):                                   # 再多的壞分頁也擠不掉配額鑰匙
        R._record_tab_cooldown(SHEET, f"PX-X{i}", "x")
    assert SB.should_skip(GR.quota_key(R.ACTOR))[0]


@pytest.mark.parametrize("how", ["clear_cache", "clear_all_caches"])
def test_第8輪6_清快取時一併清掉分頁冷卻與上次原因(policy_env, how):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError("a")), _good_tab()])
    R.load_policy_holding_rows(mask=mask)
    assert R._TAB_COOLDOWN and R._TAB_LAST_ERROR
    R.clear_cache() if how == "clear_cache" else C.clear_all_caches()
    assert R._TAB_COOLDOWN == {} and R._TAB_LAST_ERROR == {}
    assert not R.tab_cooling(SHEET, "PX-A")[0]


def test_第8輪7_換一本試算表不繼承同名分頁的冷卻(policy_env):
    holder, _c, secrets = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError("a")), _good_tab()])
    R.load_policy_holding_rows(mask=mask)
    assert R.tab_cooling(SHEET, "PX-A")[0]
    same_name = FakePolicyTab("PX-A", [POLICY_HEAD, ["PX-A", "ZZ1", "另一本", "USD", "", "1", "", "1", "1", ""]])
    holder["book"] = FakePolicyBook([same_name])
    secrets["POLICY_SHEET_ID"] = SHEET + "-second"
    out = R.load_policy_holding_rows(mask=mask)
    assert out["skipped_tabs"] == [] and same_name.calls == 1


def test_第8輪7_分頁上次原因存入時不含秘密值(policy_env):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError(f"boom {SECRET}")), _good_tab()])
    R.load_policy_holding_rows(mask=mask)
    stored = R._TAB_LAST_ERROR[R.tab_cooldown_key(SHEET, "PX-A")]
    assert SECRET not in stored and MASK in stored


# ═══════════════════════ 第 9 輪 ═══════════════════════

class _Sequence(FakePolicyTab):
    """依序回應：清單裡的例外依序拋出，用完之後回正常資料。"""

    def __init__(self, title, errors):
        super().__init__(title, [POLICY_HEAD, [title, "ZZ1", "測試基金", "USD", "", "1", "", "1", "1", ""]])
        self.errors = list(errors)
        self.attempts = 0

    def get(self, *args, **kwargs):
        self.attempts += 1
        if self.errors:
            raise self.errors.pop(0)
        return super().get(*args, **kwargs)


def test_第9輪1_五十張分頁全部5xx_打上游與睡眠有上限_其餘分頁不讀(policy_env, slept):
    holder, _c, _s = policy_env
    tabs = [_Raising(f"PX-{i:02d}", _api_error(503, "backend unavailable")) for i in range(50)]
    holder["book"] = FakePolicyBook(tabs)
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    upstream = sum(t.calls for t in tabs) + len(holder["book"].calls)
    assert upstream <= 7, upstream           # 第 11 輪 1：多 1 次探測（原上限 6）
    assert sum(slept) <= 7.0, slept
    skipped = err.value.details["skipped_tabs"]
    # 第 12b 輪：探測的那張改為未讀分頁的中間那張（PX-01～49 的索引 24 → PX-25）
    probe = [t for t in skipped if t["tab"] == "PX-25"]
    assert probe[0]["error"].startswith("APIError") and tabs[25].calls == 1
    others = [t["error"] for t in skipped[1:] if t["tab"] != "PX-25"]
    assert others == [R.UPSTREAM_5XX_UNREAD_TEXT] * 48
    # 第 10 輪 1 改判（原斷言「實際讀取失敗只有 1 張，不升級」）：5xx 短路且沒有分頁產出資料 → 升級整本
    skip, left, kind = SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))
    assert skip and kind == "server_error" and left == SB.cooldown_for("server_error")
    assert R.tab_cooling(SHEET, "PX-00") == (True, R.escalated_tab_cooldown_sec())   # 第 12 輪 1：600 秒


def test_第9輪1_依序回503_500_429_好_503_第一張用完重試就短路_快取分頁照用(policy_env, slept):
    holder, _c, _s = policy_env
    good = _good_tab("PX-4")
    holder["book"] = FakePolicyBook([good])
    R.load_policy_holding_rows(mask=mask)                              # PX-4 先進分頁快取
    R._CACHE.pop((SHEET, "policy_tab_list"), None)
    t1 = _Raising("PX-1", _api_error(503, "a"))
    t2 = _Raising("PX-2", _api_error(500, "b"))
    t3 = _Raising("PX-3", _api_error(429, "c"))
    t5 = _Raising("PX-5", _api_error(503, "d"))
    holder["book"] = FakePolicyBook([t1, t2, t3, good, t5])
    out = R.load_policy_holding_rows(mask=mask)
    assert t1.calls == len(GR.DEFAULT_QUOTA_BACKOFFS) and t2.calls == t3.calls == t5.calls == 0
    assert [r["_tab"] for r in out["rows"]] == ["PX-4"] and good.calls == 1
    reasons = {t["tab"]: t["error"] for t in out["skipped_tabs"]}
    assert reasons["PX-2"] == reasons["PX-3"] == reasons["PX-5"] == R.UPSTREAM_5XX_UNREAD_TEXT
    assert reasons["PX-1"].startswith("APIError")
    assert not SB.should_skip(GR.quota_key(R.ACTOR))[0]              # 429 那張根本沒被讀


def test_第9輪1_總睡眠預算用完_其餘分頁不讀(policy_env, slept):
    holder, _c, _s = policy_env
    assert R.PER_CALL_SLEEP_BUDGET_SEC == 10.0
    tabs = [_Sequence(f"PX-{i}", [_api_error(503, "x"), _api_error(503, "y")]) for i in range(6)]
    holder["book"] = FakePolicyBook(tabs)
    out = R.load_policy_holding_rows(mask=mask)
    assert sum(slept) <= R.PER_CALL_SLEEP_BUDGET_SEC, slept
    assert [r["_tab"] for r in out["rows"]] == ["PX-0", "PX-1", "PX-2"]     # 各睡 1＋2 秒後成功
    reasons = {t["tab"]: t["error"] for t in out["skipped_tabs"]}
    assert reasons["PX-3"].startswith("APIError")                        # 預算在這張用完
    assert reasons["PX-4"] == reasons["PX-5"] == R.BUDGET_UNREAD_TEXT
    assert tabs[4].attempts == tabs[5].attempts == 0


def test_第9輪2_V5_只有一張實際讀取失敗_不升級整本(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(403, "x"))])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert R.tab_cooling(SHEET, "PX-A")[0]


def test_第9輪2_V7_有快取分頁產出資料_就不升級整本(policy_env, slept):
    holder, _c, _s = policy_env
    good = _good_tab("PX-GOOD")
    holder["book"] = FakePolicyBook([good])
    R.load_policy_holding_rows(mask=mask)
    R._CACHE.pop((SHEET, "policy_tab_list"), None)
    holder["book"] = FakePolicyBook([good, _Raising("PX-A", _api_error(403, "x")),
                                     _Raising("PX-B", _api_error(403, "y"))])
    out = R.load_policy_holding_rows(mask=mask)
    assert len(out["rows"]) == 1 and good.calls == 1                  # 快取命中
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert R.tab_cooling(SHEET, "PX-A")[0] and R.tab_cooling(SHEET, "PX-B")[0]


def test_第9輪2_時相錯開_失敗分散時暫不升級_對齊之後才升級(policy_env, slept):
    holder, clock, _s = policy_env

    class TurnsBad(FakePolicyTab):
        bad = False

        def get(self, *args, **kwargs):
            self.calls += 1
            if TurnsBad.bad:
                raise _api_error(403, "x")
            return super().get(*args, **kwargs)

    b = TurnsBad("PX-B", [POLICY_HEAD, ["PX-B", "ZZ1", "測試基金", "USD", "", "1", "", "1", "1", ""]])
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(403, "x")), b])
    R.load_policy_holding_rows(mask=mask)                              # t=0：A 失敗、B 成功 → A 分頁冷卻
    TurnsBad.bad = True
    clock.advance(30)                                                   # B 的快取還在 → 產出資料
    R.load_policy_holding_rows(mask=mask)
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]        # 錯開時不升級（已知限制）
    clock.advance(31)                                                   # t=61：B 快取過期、A 冷卻剛到期
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    # A、B 這次都實際讀取且都 403、沒有分頁產出資料 → 此時才升級整本
    assert SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]


def test_第9輪2_時相錯開_一張在冷卻中另一張失敗_不升級(policy_env, slept):
    holder, clock, _s = policy_env
    a = _Raising("PX-A", _api_error(403, "x"))
    good = _good_tab("PX-B")
    holder["book"] = FakePolicyBook([a, good])
    R.load_policy_holding_rows(mask=mask)                              # A 進分頁冷卻
    clock.advance(59)
    R._CACHE.pop((SHEET, "policy_tab", "PX-B"), None)
    holder["book"] = FakePolicyBook([a, _Raising("PX-B", _api_error(403, "y"))])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]        # 實際讀取失敗只有 B 一張


def test_第9輪3_換20本_時鐘推進40分鐘_分頁冷卻dict大小有上限(policy_env):
    holder, clock, secrets = policy_env
    for i in range(20):
        secrets["POLICY_SHEET_ID"] = f"{SHEET}-{i}"
        holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError("a")), _good_tab()])
        R.load_policy_holding_rows(mask=mask)
        clock.advance(120)
    assert len(R._TAB_COOLDOWN) <= 1 and len(R._TAB_LAST_ERROR) <= 1


def test_第9輪3_冷卻到期被移除時_上次原因一起移除(policy_env):
    _holder, clock, _s = policy_env
    R._record_tab_cooldown(SHEET, "PX-A", "x")
    clock.advance(60)
    assert R.tab_cooling(SHEET, "PX-A") == (False, 0.0)
    assert R.tab_cooldown_key(SHEET, "PX-A") not in R._TAB_LAST_ERROR


# ═══════════════════════ 第 10 輪 ═══════════════════════

def test_第10輪1_5xx短路且沒有分頁產出資料_升級整本server_error_不登記那張分頁冷卻(policy_env, slept):
    holder, _c, _s = policy_env
    header_bad = _Raising("PX-A", ValueError("header broken"))
    bad = _Raising("PX-B", _api_error(503, "backend unavailable"))
    later = _Raising("PX-C", _api_error(503, "still down"))   # 第 11 輪 1：探測的那張也壞 → 才升級
    holder["book"] = FakePolicyBook([header_bad, bad, later])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    skip, left, kind = SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))
    assert skip and kind == "server_error" and left == SB.cooldown_for("server_error") == 300
    assert R.tab_cooling(SHEET, "PX-B") == (True, 600)                # 第 12 輪 1：升級時這張冷卻 600 秒
    assert R.tab_cooling(SHEET, "PX-A") == (True, 60)                 # 分頁自身錯誤照登記 60 秒
    assert later.calls == 1 and R.tab_cooling(SHEET, "PX-C") == (True, 600)   # 探測一次、不重試；第 12 輪 1
    assert not SB.should_skip(GR.quota_key(R.ACTOR))[0]


def test_第10輪1_不設兩張門檻_一張403加一張500_也升級(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(403, "x")),
                                     _Raising("PX-B", _api_error(500, "y"))])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[2] == "server_error"
    assert R.tab_cooling(SHEET, "PX-A") == (True, 60) and R.tab_cooling(SHEET, "PX-B") == (True, 600)


def test_第10輪1_反例_有新讀分頁產出資料_不升級_5xx那張冷卻300秒(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_good_tab(), _Raising("PX-B", _api_error(503, "x"))])
    out = R.load_policy_holding_rows(mask=mask)
    assert len(out["rows"]) == 1
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert R.tab_cooling(SHEET, "PX-B") == (True, 300)
    again = R.load_policy_holding_rows(mask=mask)
    assert {t["tab"]: t["error"] for t in again["skipped_tabs"]}["PX-B"].startswith("冷卻中（還剩 300 秒）")


def test_第10輪1_反例_快取分頁產出資料也算_不升級(policy_env, slept):
    holder, _c, _s = policy_env
    good = _good_tab("PX-GOOD")
    holder["book"] = FakePolicyBook([good])
    R.load_policy_holding_rows(mask=mask)
    R._CACHE.pop((SHEET, "policy_tab_list"), None)
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(503, "x")), good])
    out = R.load_policy_holding_rows(mask=mask)
    assert len(out["rows"]) == 1 and good.calls == 1
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert R.tab_cooling(SHEET, "PX-A") == (True, 300)


def test_第10輪1_升級之後下一次回冷卻_不打上游(policy_env, slept):
    holder, _c, _s = policy_env
    tabs = [_Raising(f"PX-{i}", _api_error(503, "x")) for i in range(3)]
    holder["book"] = FakePolicyBook(tabs)
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    before = (sum(t.calls for t in tabs), len(holder["book"].calls))
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    assert err.value.code == "cooling" and "PX-0" in str(err.value)
    assert (sum(t.calls for t in tabs), len(holder["book"].calls)) == before


@pytest.mark.parametrize("exc", [ValueError("header"), _api_error(403, "x"), _api_error(400, "bad range")])
def test_第10輪2_非5xx的分頁自身錯誤維持60秒(policy_env, slept, exc):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", exc), _good_tab()])
    R.load_policy_holding_rows(mask=mask)
    assert R.tab_cooling(SHEET, "PX-A") == (True, 60)


def test_第10輪2_分頁冷卻長度取自backoff_policy():
    assert R.TAB_COOLDOWN_KIND == "unreachable" and R.TAB_COOLDOWN_KIND_5XX == "server_error"


def test_第10輪5_預算用完的那一張不登記分頁冷卻_下一次照讀(policy_env, slept):
    holder, clock, _s = policy_env
    tabs = [_Sequence(f"PX-{i}", [_api_error(503, "x"), _api_error(503, "y")]) for i in range(6)]
    holder["book"] = FakePolicyBook(tabs)
    out = R.load_policy_holding_rows(mask=mask)
    assert {t["tab"]: t["error"] for t in out["skipped_tabs"]}["PX-4"] == R.BUDGET_UNREAD_TEXT
    assert not R.tab_cooling(SHEET, "PX-3")[0]
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    tried = tabs[3].attempts
    R.load_policy_holding_rows(mask=mask)
    assert tabs[3].attempts > tried


# ─────────────── 第 10 輪 3：跨呼叫情境（每 1 秒重跑，持續 5 分鐘）───────────────

class _LoggedTab(FakePolicyTab):
    def __init__(self, title, log, clock, bad):
        super().__init__(title, [POLICY_HEAD, [title, "ZZ9999", "測試基金", "USD", "", "1", "", "1", "1", ""]])
        self.log, self.clock, self.bad = log, clock, bad

    def get(self, *args, **kwargs):
        self.log.append((self.clock.mono, self.title))
        if self.bad:
            self.calls += 1
            raise _api_error(503, "backend unavailable")
        return super().get(*args, **kwargs)


class _WholeBook(FakePolicyBook):
    """同一本：保單分頁＋兩張補充分頁（`values_batch_get`）。每一次打上游都記下（時間, 名稱）。"""

    def __init__(self, tabs, log, clock):
        super().__init__(tabs)
        self.log, self.clock = log, clock
        self.supplement = {R.TAB_HOLDING_SUPPLEMENT: _hs(), R.TAB_POLICY_PROFILE: _pp()}

    def _maybe_fail(self, name):
        self.log.append((self.clock.mono, name))
        super()._maybe_fail(name)

    def worksheets(self):
        self._maybe_fail("worksheets")
        return self.tabs + [FakePolicyTab(n, rows) for n, rows in self.supplement.items()]

    def values_batch_get(self, ranges, params=None):
        self._maybe_fail("values_batch_get")
        return {"valueRanges": [{"values": self.supplement[r[1:-1]]} for r in ranges]}


def _five_minutes(policy_env, monkeypatch, bad_indices, *, seconds=300, every=1, n_tabs=50):
    """每 `every` 秒重跑一次（上一次還沒跑完就接著跑），持續 `seconds` 秒。回傳 (每次結果, 打上游紀錄, 起點)。"""
    holder, clock, _s = policy_env
    monkeypatch.setattr(GR.time, "sleep", lambda s: clock.advance(s))   # 退避等待也推進時鐘
    log = []
    tabs = [_LoggedTab(f"PX-{i:02d}", log, clock, i in bad_indices) for i in range(n_tabs)]
    holder["book"] = _WholeBook(tabs, log, clock)
    start = clock.mono
    results = []
    while clock.mono - start < seconds:
        began = clock.mono
        try:
            R.load_supplement_tabs(mask=mask)
            out = R.load_policy_holding_rows(mask=mask)
            results.append((began - start, "ok", len(out["rows"])))
        except R.PolicySupplementError as exc:
            results.append((began - start, exc.code, 0))
        if clock.mono < began + every:
            clock.advance(began + every - clock.mono)
    return results, log, start


# ⚠️ **本檔多處寫著 `max(per_minute) <= 60`，那個 60 的性質要先講清楚（客戶 2026-09-28 裁示三-1）**：
# 它是一個**未經一手查證的參考值**（見 `R.REFERENCE_READ_QUOTA_NOTE`；2026-09-28 再查仍讀不到
# 一手官方頁面，egress proxy 擋掉 developers.google.com），**不是**已查證的 Google 配額。
# 那些斷言的作用是「失敗情境下讀取量不得失控」的上限 sanity check，**不是**讀取量的驗收標準；
# 讀取量真正的驗收標準是第 14 輪 B-M1 的**關係式**（每分鐘 ＝ 分頁數 ＋ `R.FIXED_READS_PER_CYCLE`），
# 見 `test_第14輪BM1_*`（那幾支刻意不寫任何 `<= 60`）。
# 📌 **本輪沒有把那些 `<= 60` 改寫成實測 ratchet** —— 那超出第 14 輪派工單的射程，已登記回報總管。
def _per_minute(log, start, minutes=5):
    counts = [0] * minutes
    for t, _name in log:
        minute = int((t - start) // 60)
        if minute < minutes:
            counts[minute] += 1
    return counts


def test_第10輪3a_五十張全5xx_補充分頁正常_第2次起回冷卻_5分鐘讀取有上限(policy_env, monkeypatch):
    results, log, start = _five_minutes(policy_env, monkeypatch, set(range(50)))
    per_minute = _per_minute(log, start)
    print(f"\n[3a] 呼叫 {len(results)} 次；5 分鐘總讀取 {sum(per_minute)}；每分鐘 {per_minute}")
    assert results[0][1] == "api"
    assert {code for _t, code, _n in results[1:]} == {"cooling"}
    assert sum(per_minute) <= 12, per_minute


@pytest.mark.parametrize("where", ["bad_first", "bad_last"])
def test_第10輪3b_45好5壞_第2分鐘起每分鐘讀取不超過60(policy_env, monkeypatch, where):
    bad = set(range(5)) if where == "bad_first" else set(range(45, 50))
    results, log, start = _five_minutes(policy_env, monkeypatch, bad)
    per_minute = _per_minute(log, start)
    codes = {}
    for _t, code, _n in results:
        codes[code] = codes.get(code, 0) + 1
    print(f"\n[3b {where}] 呼叫 {len(results)} 次；結果 {codes}；每分鐘讀取 {per_minute}")
    assert max(per_minute[1:]) <= 60, per_minute
    if where == "bad_last":
        assert all(code == "ok" and n == 45 for _t, code, n in results), results[:10]
    else:
        # 第 11 輪 1：第 2 分鐘起，有資料的呼叫比例 ≥ 90%
        later = [(code, n) for t, code, n in results if t >= 60]
        with_data = sum(1 for code, n in later if code == "ok" and n > 0)
        print(f"[3b bad_first] 第 2 分鐘起有資料 {with_data}/{len(later)}")
        # ~~`>= 0.9`~~ → 第 14 輪收緊（紅隊：改成 1.0 也不轉紅 ＝ 死餘裕）。
        # 2026-09-28 實測 240/240（100%）。⚠️ **此處餘裕為 0，實測值一變動即轉紅。**
        assert later and with_data == len(later), (with_data, len(later))



# ═══════════════════════ 第 11 輪 ═══════════════════════

def test_第11輪1_探測成功_不升級_觸發短路那張冷卻300秒_其餘未讀(policy_env, slept):
    holder, _c, _s = policy_env
    bad = _Raising("PX-A", _api_error(503, "down"))
    middle = _good_tab("PX-B")
    last = _good_tab("PX-C")
    holder["book"] = FakePolicyBook([bad, middle, last])
    out = R.load_policy_holding_rows(mask=mask)
    assert [r["_tab"] for r in out["rows"]] == ["PX-C"] and last.calls == 1
    assert middle.calls == 0
    reasons = {t["tab"]: t["error"] for t in out["skipped_tabs"]}
    assert set(reasons) == {"PX-A", "PX-B"} and reasons["PX-B"] == R.UPSTREAM_5XX_UNREAD_TEXT
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert R.tab_cooling(SHEET, "PX-A") == (True, 300)
    assert (SHEET, "policy_tab", "PX-C") in R._CACHE                     # 探測成功照常入快取


@pytest.mark.parametrize("exc", [_api_error(503, "still"), ValueError("header"), _api_error(404, "gone")])
def test_第11輪1_探測失敗_任何錯誤都照升級(policy_env, slept, exc):
    holder, _c, _s = policy_env
    probe = _Raising("PX-C", exc)
    middle = _good_tab("PX-B")
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(503, "down")), middle, probe])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert probe.calls == 1 and middle.calls == 0                      # 探測只讀一次、不重試
    assert SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[2] == "server_error"
    assert R.tab_cooling(SHEET, "PX-A") == R.tab_cooling(SHEET, "PX-C") == (True, 600)   # 第 12 輪 1


def test_第11輪1_冷啟動五十張全5xx_第1次呼叫就升級_最多多1次讀取(policy_env, slept):
    holder, _c, _s = policy_env
    tabs = [_Raising(f"PX-{i:02d}", _api_error(503, "down")) for i in range(50)]
    holder["book"] = FakePolicyBook(tabs)
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    tab_reads = sum(t.calls for t in tabs)
    assert tab_reads == len(GR.DEFAULT_QUOTA_BACKOFFS) + 1, tab_reads    # 觸發短路的 4 次＋探測 1 次
    assert sum(slept) == 7.0 and SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]


def test_第11輪1_沒有可探測的分頁_照甲案升級(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(503, "down"))])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]


def test_第11輪1_已有分頁產出資料_不探測(policy_env, slept):
    holder, _c, _s = policy_env
    last = _good_tab("PX-C")
    holder["book"] = FakePolicyBook([_good_tab("PX-0"), _Raising("PX-A", _api_error(503, "down")), last])
    R.load_policy_holding_rows(mask=mask)
    assert last.calls == 0


def test_第11輪2_B組重現_400加503加預算截斷_不升級_也不探測(policy_env, slept):
    holder, _c, _s = policy_env
    a = _Sequence("PX-A", [_api_error(503, "x"), _api_error(503, "x"), _api_error(503, "x"),
                           _api_error(400, "bad range")])
    b = _Raising("PX-B", _api_error(503, "down"))
    c = _good_tab("PX-C")
    holder["book"] = FakePolicyBook([a, b, c])
    # ~~第 12 輪 3：C 因預算未讀 → 不算全部失敗，回部分結果~~ → 第 13 輪 2 撤回（第 12 輪第 3 項為總管派工錯誤）：
    # 0 列就照舊拋 api，訊息附「有 N 張因重試等待上限未讀」
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    assert err.value.code == "api" and err.value.details["unread_by_budget"] == 1
    assert [t["tab"] for t in err.value.details["skipped_tabs"]] == ["PX-A", "PX-B", "PX-C"]
    assert R.BUDGET_UNREAD_COUNT_TEXT.format(n=1) in str(err.value)
    assert sum(slept) <= R.PER_CALL_SLEEP_BUDGET_SEC and c.calls == 0
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]
    assert R.tab_cooling(SHEET, "PX-A") == (True, 60) and not R.tab_cooling(SHEET, "PX-B")[0]


@pytest.mark.parametrize("statuses, escalate", [((400, 409), False), ((400, 400), True),
                                                ((404, 404), True), ((403, 404), False)])
def test_第11輪2_同類升級看HTTP狀態碼_4xx各碼各自一類(policy_env, slept, statuses, escalate):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(statuses[0], "x")),
                                     _Raising("PX-B", _api_error(statuses[1], "y"))])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0] is escalate


def test_第11輪2_狀態碼分類():
    assert R._status_class(500) == R._status_class(503) == "5xx"
    assert R._status_class(400) != R._status_class(409) and R._status_class(404) == 404
    assert R._status_class(None) is None


def test_第11輪3_冷卻訊息截斷_只列觸發那張加最多3張實際錯誤(policy_env, slept):
    holder, _c, _s = policy_env
    tabs = [_Raising(f"PX-{c}", ValueError(f"bad {c}")) for c in "ABCDE"]
    tabs += [_Raising("PX-Q", _api_error(429, "Quota exceeded")), _good_tab("PX-G")]
    holder["book"] = FakePolicyBook(tabs)
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    text = str(err.value)
    assert err.value.code == "cooling"
    assert "PX-Q（觸發冷卻）：" in text
    assert "PX-A：ValueError: bad A" in text and "PX-C：ValueError: bad C" in text
    assert "PX-D" not in text and "PX-G" not in text
    assert text.endswith("另有 3 張未讀或未列出")


def test_第11輪3_整本升級時_觸發那張標出_五十張只列少數(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising(f"PX-{i:02d}", _api_error(503, "down")) for i in range(50)])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    text = str(err.value)
    # 第 12b 輪：探測改挑未讀分頁的中間那張（未讀 PX-01～49 共 49 張，索引 24 → PX-25）
    assert "PX-00（觸發冷卻）：APIError" in text and "PX-25：APIError" in text
    assert "PX-10" not in text and text.endswith("另有 48 張未讀或未列出")


def test_第11輪3_沒有要省略的就不寫另有(policy_env):
    assert R._cooling_skip_summary([("PX-A", "x", True, True), ("PX-B", "y", False, True)]) == \
        "PX-A（觸發冷卻）：x；PX-B：y"


def test_第11輪2_預算截斷那張不影響同類判定_兩張實際404照升級(policy_env, slept):
    holder, _c, _s = policy_env
    a = _Sequence("PX-A", [_api_error(429, "q"), _api_error(429, "q"), _api_error(429, "q"),
                           _api_error(404, "gone")])
    b = _Raising("PX-B", _api_error(404, "gone"))
    c = _Raising("PX-C", _api_error(429, "Quota exceeded"))          # 睡到預算用完 → 截斷
    holder["book"] = FakePolicyBook([a, b, c, _good_tab("PX-D")])
    # ~~第 12 輪 3：有預算截斷／未讀 → 回部分結果~~ → 第 13 輪 2 撤回：0 列照舊拋 api
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    assert len(err.value.details["skipped_tabs"]) == 4 and err.value.details["unread_by_budget"] == 1
    assert c.calls == 3 and sum(slept) <= R.PER_CALL_SLEEP_BUDGET_SEC
    # 實際讀取失敗只有 A、B（都 404）→ 同類升級；C 是預算截斷，不計入
    assert SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[2] == "unreachable"


# ═══════════════════════ 第 12 輪 ═══════════════════════

def test_第12輪1_升級時兩張分頁冷卻_整本加分頁5xx_600秒(policy_env, slept):
    holder, _c, _s = policy_env
    assert R.escalated_tab_cooldown_sec() == SB.cooldown_for("server_error") * 2 == 600
    middle = _good_tab("PX-B")
    holder["book"] = FakePolicyBook([_Raising("PX-A", _api_error(503, "a")), middle,
                                     _Raising("PX-C", _api_error(503, "c"))])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert R.tab_cooling(SHEET, "PX-A") == R.tab_cooling(SHEET, "PX-C") == (True, 600)
    assert not R.tab_cooling(SHEET, "PX-B")[0]


def test_第12輪1_整本冷卻結束後_跳過那兩張改讀別張(policy_env, slept):
    holder, clock, _s = policy_env
    a, c = _Raising("PX-A", _api_error(503, "a")), _Raising("PX-C", _api_error(503, "c"))
    middle = _good_tab("PX-B")
    holder["book"] = FakePolicyBook([a, middle, c])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    clock.advance(SB.cooldown_for("server_error"))
    out = R.load_policy_holding_rows(mask=mask)
    assert [r["_tab"] for r in out["rows"]] == ["PX-B"]
    assert a.calls == len(GR.DEFAULT_QUOTA_BACKOFFS) and c.calls == 1          # 兩張都沒再被讀


def _data_ratio(results, from_sec, to_sec=None):
    picked = [(code, n) for t, code, n in results if t >= from_sec and (to_sec is None or t < to_sec)]
    return sum(1 for code, n in picked if code == "ok" and n > 0), len(picked)


_ENDS = {"5壞+40好+5壞": set(range(5)) | set(range(45, 50)), "1壞+48好+1壞": {0, 49}}


@pytest.mark.parametrize("name", list(_ENDS))
def test_第12輪1_十二分鐘每3秒_兩端壞_讀取有上限(policy_env, monkeypatch, name):
    results, log, start = _five_minutes(policy_env, monkeypatch, _ENDS[name], seconds=720, every=3)
    per_minute = _per_minute(log, start, 12)
    ok, total = _data_ratio(results, 360)
    print(f"\n[12-1 {name}] 每分鐘讀取 {per_minute}；第 7 分鐘起有資料 {ok}/{total}")
    # ~~第 12b 輪實測：5壞+40好+5壞 最高 80（冷啟動那分鐘）、76／72（……屬已登記的 2c 冷卻抖動工單）；
    # 1壞+48好+1壞 最高 61。上限只擋失控，不是配額門檻。~~
    # → 第 13 輪 3（A-M2）：≤80 是放寬，改回 ≤60。冷啟動那分鐘的超量來源是「逐次發現壞分頁、每張重試 4 次」，
    # 不是冷卻同時到期，**不屬 2c**。第 13 輪 1 降級模式實施後實測兩種排列最高都是 58，≤60 直接成立。
    assert max(per_minute) <= 60, per_minute


def test_第12輪1_一壞48好一壞_整本冷卻結束後好分頁出現(policy_env, monkeypatch):
    results, _log, _start = _five_minutes(policy_env, monkeypatch, _ENDS["1壞+48好+1壞"], seconds=720, every=3)
    # ~~第 1 輪：頭尾兩張都壞 → 整本冷卻 300 秒；整本冷卻結束後改讀別張（實測 98/100）~~
    # → 第 12b 輪探測改挑中間那張：頭尾兩張壞不再觸發升級，全程都有資料，也不再有「每 10 分鐘暗 5 分鐘」的週期
    ok, total = _data_ratio(results, 0)
    # ~~`>= 0.9`~~ → 第 15 輪收緊（紅隊建議 1：第 14 輪收了三處、漏了這一處，
    # 留著會讓下一輪讀的人以為那是刻意的門檻）。2026-09-28 實測 **239/239（100%）**。
    # ⚠️ **此處餘裕為 0，實測值一變動即轉紅。** 總管門檻 90% 仍是驗收下限，收緊的是守衛的解析度。
    assert total and ok == total, (ok, total)


# 第 12b 輪：探測改挑中間那張後，拿掉 xfail(strict)，改成一般斷言（門檻照總管原訂 ≥ 90%）
@pytest.mark.parametrize("name", list(_ENDS))
def test_第12輪1_總管門檻_第7分鐘起有資料比例至少九成(policy_env, monkeypatch, name):
    results, log, start = _five_minutes(policy_env, monkeypatch, _ENDS[name], seconds=720, every=3)
    ok, total = _data_ratio(results, 360)
    print(f"\n[12b {name}] 每分鐘讀取 {_per_minute(log, start, 12)}；第 7 分鐘起有資料 {ok}/{total}")
    # ~~`>= 0.9`（總管原訂門檻）~~ → 第 14 輪收緊：2026-09-28 實測兩種排列皆 120/120（100%）。
    # ⚠️ **此處餘裕為 0，實測值一變動即轉紅。** 總管門檻 90% 仍然是驗收下限，只是守衛貼著實測值走。
    assert total and ok == total, (ok, total)


def test_第12輪1_全部5xx_十二分鐘每3秒_每輪只多讀固定次數(policy_env, monkeypatch):
    results, log, start = _five_minutes(policy_env, monkeypatch, set(range(50)), seconds=720, every=3)
    per_minute = _per_minute(log, start, 12)
    print(f"\n[12-1 全部5xx] 每分鐘讀取 {per_minute}")
    # ~~每輪（約 5 分鐘）10 次：總計 ≤ 30、每分鐘 ≤ 10~~ → 第 13 輪 1 降級模式：升級過後 5xx 不短路，
    # 每張分頁各讀 1 次後冷卻 300 秒 → 保單分頁的讀取每 5 分鐘最多 N（＝分頁數 50）次；另加每分鐘至多
    # 分頁清單 2 次＋補充分頁 3 次（兩者快取 60 秒）。每分鐘總讀取 ≤ 60。
    tab_reads = [0] * 12
    for t, name in log:
        if name.startswith("PX-") and int((t - start) // 60) < 12:
            tab_reads[int((t - start) // 60)] += 1
    for i in range(12):
        # ~~`<= 50 + 4`（+4：第一輪觸發短路那張的重試）~~ → 第 14 輪收緊（紅隊：那 4 是死餘裕）。
        # 2026-09-28 實測：12 分鐘內任一 5 分鐘視窗的保單分頁讀取
        # 為 `[5,0,0,0,0,48,0,0,0,0,50,0]` → 最大恰為 **50 ＝ N**，「+4」從來沒有被用到。
        # ⚠️ **此處餘裕為 0，實測值一變動就轉紅**（這正是要的：13 輪來沒有人看得見這條線在哪）。
        assert sum(tab_reads[i:i + 5]) <= 50, tab_reads
    assert max(per_minute) <= 60, per_minute
    assert {code for _t, code, _n in results} <= {"api", "cooling"}


@pytest.mark.parametrize("status, invalidates", [(503, False), (500, False), (429, False),
                                                 (404, True), (400, True), (None, True)])
def test_第12輪2_只有非HTTP錯誤或4xx才作廢分頁清單快取(policy_env, slept, status, invalidates):
    holder, _c, _s = policy_env
    exc = ValueError("header") if status is None else _api_error(status, "x")
    holder["book"] = FakePolicyBook([_good_tab(), _Raising("PX-B", exc)])
    R.load_policy_holding_rows(mask=mask)
    assert ((SHEET, "policy_tab_list") not in R._CACHE) is invalidates


def test_第12輪2_單雙交錯25壞25好_每1秒重跑_第2分鐘起每分鐘讀取(policy_env, monkeypatch):
    results, log, start = _five_minutes(policy_env, monkeypatch, set(range(0, 50, 2)))
    per_minute = _per_minute(log, start)
    ok, total = _data_ratio(results, 0)
    print(f"\n[12-2 單雙交錯] 每分鐘讀取 {per_minute}；有資料 {ok}/{total}")
    assert ok == total
    assert max(per_minute[1:]) <= 65, per_minute        # 實測最高 61（見下一支 xfail）


# ~~xfail(strict)：第 12 輪實測第 3 分鐘 61 次，併入 2c 工單~~ → 第 13 輪 1 降級模式實施後實測已不超過 60，改一般斷言
def test_第12輪2_總管門檻_單雙交錯第2分鐘起每分鐘讀取不超過60(policy_env, monkeypatch):
    _results, log, start = _five_minutes(policy_env, monkeypatch, set(range(0, 50, 2)))
    assert max(_per_minute(log, start)[1:]) <= 60


def test_第13輪2_有分頁因預算未讀且0列_照舊拋api_附未讀張數(policy_env, slept):
    """第 13 輪 2 改判（原名 `test_第12輪3_有分頁因預算未讀_不拋全部失敗_回部分結果`；第 12 輪第 3 項為總管派工錯誤）。"""
    holder, _c, _s = policy_env
    a = _Sequence("PX-A", [_api_error(429, "q")] * 3 + [ValueError("header")])
    b = _Raising("PX-B", _api_error(429, "Quota exceeded"))
    c = _good_tab("PX-C")
    holder["book"] = FakePolicyBook([a, b, c])
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    reasons = {t["tab"]: t["error"] for t in err.value.details["skipped_tabs"]}
    assert err.value.code == "api" and reasons["PX-C"] == R.BUDGET_UNREAD_TEXT and c.calls == 0
    assert str(err.value).endswith(R.BUDGET_UNREAD_COUNT_TEXT.format(n=1))


def test_第12輪3_反例_沒有預算未讀_全部失敗照拋(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising("PX-A", ValueError("a")), _Raising("PX-B", ValueError("b"))])
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    assert err.value.code == "api"


def test_第13輪2_預算截斷的是最後一張且0列_照舊拋api_沒有未讀張數(policy_env, slept):
    """第 13 輪 2 改判（原名 `test_第12輪3_預算截斷的是最後一張_也不拋全部失敗`）。截斷那張是讀了才失敗，不算「未讀」。"""
    holder, _c, _s = policy_env
    a = _Sequence("PX-A", [_api_error(429, "q")] * 3 + [ValueError("header")])
    b = _Raising("PX-B", _api_error(429, "Quota exceeded"))
    holder["book"] = FakePolicyBook([a, b])
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    assert err.value.details["unread_by_budget"] == 0 and "因重試等待上限未讀" not in str(err.value)



# ═══════════════════════ 第 12b 輪 ═══════════════════════

def test_第12b輪1_探測挑未讀分頁的中間那張(policy_env, slept):
    holder, _c, _s = policy_env
    tabs = [_Raising("PX-00", _api_error(503, "down"))] + [_good_tab(f"PX-{i:02d}") for i in range(1, 6)]
    holder["book"] = FakePolicyBook(tabs)
    out = R.load_policy_holding_rows(mask=mask)
    # 未讀 5 張（PX-01～05），中間那張是索引 5 // 2 ＝ 2 → PX-03
    assert [r["_tab"] for r in out["rows"]] == ["PX-03"]
    assert [t.calls for t in tabs[1:]] == [0, 0, 1, 0, 0]


def test_第12b輪1_壞分頁集中在中段_照實量測(policy_env, monkeypatch):
    bad = set(range(20, 30))                      # 20 好＋10 壞＋20 好
    results, log, start = _five_minutes(policy_env, monkeypatch, bad, seconds=720, every=3)
    per_minute = _per_minute(log, start, 12)
    ok, total = _data_ratio(results, 360)
    ok_all, total_all = _data_ratio(results, 0)
    print(f"\n[12b 20好+10壞+20好] 每分鐘讀取 {per_minute}；全程有資料 {ok_all}/{total_all}；"
          f"第 7 分鐘起有資料 {ok}/{total}")
    # ⛔ **80 是刻意的「失控天花板」，不是實測門檻 —— 不要順手收成 60**（第 16 輪總管裁定，就地寫明）。
    # (a) **用途**：本條測試名就是「照實量測」，它的工作是把這個排列的行為印出來、並擋住**失控**；
    #     隔壁 `test_第12輪2_總管門檻_…` 那條 `<= 60` 是**門檻測試**，用途不同，**兩者刻意不對齊**。
    # (b) **本輪實測（2026-09-28，基底 `b8a590e`）**：`max(per_minute)` ＝ **58**
    #     （每分鐘讀取 `[58, 45, 45, 45, 45, 55, 45, 45, 45, 45, 55, 45]`）—— 所以看起來有 22 點餘裕。
    # (c) **為什麼不收到 60**：收緊會把「照實量測」變成門檻測試，等於改掉它的性質；
    #     這個排列的門檻由隔壁那幾條負責，本條只負責「不要失控」。
    # ⚠️ **這行看起來跟漏網的死餘裕一模一樣，紅隊已照抓過一次** —— 註解寫在這裡就是為了讓下一輪不必再抓。
    # ⛔ 同性質的 `test_第12b輪1_頭壞加中段壞_照實量測` 本輪刻意不碰。
    assert max(per_minute) <= 80, per_minute       # 只量測、不修（總管裁定）；上限只擋失控



def test_第12b輪1_頭壞加中段壞_照實量測(policy_env, monkeypatch):
    """已知限制的實例：頭（觸發短路）與中位（探測）都壞 → 仍會升級，且 600 秒後重演。只量測、不修。"""
    bad = {0} | set(range(20, 30))
    results, log, start = _five_minutes(policy_env, monkeypatch, bad, seconds=720, every=3)
    per_minute = _per_minute(log, start, 12)
    ok, total = _data_ratio(results, 0)
    print(f"\n[12b 頭1壞+中段20~29壞] 每分鐘讀取 {per_minute}；全程有資料 {ok}/{total}")
    assert _data_ratio(results, 0, 300)[0] == 0                  # 第 1 輪升級，整本冷卻
    assert _data_ratio(results, 330, 600)[0] > 0                 # 整本冷卻結束後改讀別張
    assert max(per_minute) <= 60, per_minute



# ═══════════════════════ 第 13 輪 ═══════════════════════

def test_第13輪1_降級觀察期_三倍server_error冷卻():
    assert R.DEGRADED_WINDOW_FACTOR == 3
    assert R.degraded_window_sec() == 3 * SB.cooldown_for("server_error") == 900


def test_第13輪1_5xx短路後進入降級模式_900秒後解除(policy_env, slept):
    holder, clock, _s = policy_env
    holder["book"] = FakePolicyBook([_good_tab("PX-A"), _Raising("PX-B", _api_error(503, "x")), _good_tab("PX-C")])
    R.load_policy_holding_rows(mask=mask)
    assert R.is_degraded(SHEET)
    clock.advance(R.degraded_window_sec() - 1)
    assert R.is_degraded(SHEET)
    clock.advance(1)
    assert not R.is_degraded(SHEET) and SHEET not in R._DEGRADED


def test_第13輪1_反例_沒有5xx短路也沒有升級_不進降級(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_good_tab("PX-A"), _Raising("PX-B", ValueError("header"))])
    R.load_policy_holding_rows(mask=mask)
    assert not R.is_degraded(SHEET)


def test_第13輪1_降級模式_5xx只讀1次不睡_不短路_不升級_好分頁照讀入快取(policy_env, slept):
    holder, _c, _s = policy_env
    R._mark_degraded(SHEET)
    bad1, bad2 = _Raising("PX-A", _api_error(503, "a")), _Raising("PX-C", _api_error(500, "c"))
    good1, good2 = _good_tab("PX-B"), _good_tab("PX-D")
    holder["book"] = FakePolicyBook([bad1, good1, bad2, good2])
    out = R.load_policy_holding_rows(mask=mask)
    assert bad1.calls == bad2.calls == 1 and slept == []                 # (a) 只讀 1 次、不睡
    assert good1.calls == good2.calls == 1                               # (b) 不短路：每張都讀
    assert [r["_tab"] for r in out["rows"]] == ["PX-B", "PX-D"]
    assert (SHEET, "policy_tab", "PX-D") in R._CACHE                     # (d) 照常入快取
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]           # (c) 不升級
    assert R.tab_cooling(SHEET, "PX-A") == R.tab_cooling(SHEET, "PX-C") == (True, 300)


def test_第13輪1_降級模式_全部5xx也不升級_只登記分頁冷卻_照舊拋api(policy_env, slept):
    holder, _c, _s = policy_env
    R._mark_degraded(SHEET)
    tabs = [_Raising(f"PX-{i}", _api_error(503, "x")) for i in range(4)]
    holder["book"] = FakePolicyBook(tabs)
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    assert err.value.code == "api"
    assert [t.calls for t in tabs] == [1, 1, 1, 1]
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]           # 兩種升級都不做
    assert all(R.tab_cooling(SHEET, f"PX-{i}") == (True, 300) for i in range(4))


def test_第13輪1_降級模式_429照舊重試與配額短路(policy_env, slept):
    holder, _c, _s = policy_env
    R._mark_degraded(SHEET)
    q = _Raising("PX-A", _api_error(429, "Quota exceeded"))
    later = _good_tab("PX-B")
    holder["book"] = FakePolicyBook([q, later])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert q.calls == len(GR.DEFAULT_QUOTA_BACKOFFS) and later.calls == 0


def test_第13輪1_非降級模式_冷啟動全部5xx仍升級整本(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising(f"PX-{i}", _api_error(503, "x")) for i in range(5)])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[2] == "server_error" and R.is_degraded(SHEET)


# ⚠️ **這 7 種排列是本組（實作組）自訂的測試排列，`44` 與 `49` 都沒有規定任何一種**
# （客戶 2026-09-28 裁示三-2）。2026-09-28 實測：`docs/v2/49_data_integration_plan.md` 全檔
# 無「排列」字樣；`docs/v2/44_fund_ui_ssot.md` 的 9 處「排列」逐處判讀後全是 UI 欄位排序與狀態列舉，
# 沒有一處在講分頁讀取失敗的排列。⇒ 它們是**回歸用的實測情境**，不是規格判準。
_R13 = {
    "B-M1 頭2+第20~29張壞": ({0, 1} | set(range(20, 30)), 50),
    "B-M1 頭3+第15~34張壞": ({0, 1, 2} | set(range(15, 35)), 50),
    "B-M1 頭5+第20~29張壞": (set(range(5)) | set(range(20, 30)), 50),
    "B-M1 頭10+第25~34張壞": (set(range(10)) | set(range(25, 35)), 50),
    "頭1+第20~29張壞": ({0} | set(range(20, 30)), 50),
    "頭尾各5張壞": (set(range(5)) | set(range(45, 50)), 50),
    "51張單雙交錯": (set(range(0, 51, 2)), 51),
}
# ~~第 13 輪：6 種排列實測 79.3%（降級 900 秒後自動解除 → 再升級，每 15 分鐘暗 5 分鐘），以 xfail(strict) 標記~~
# → 第 13b 輪總管採用「降級期間 5xx 讀取失敗也延長降級」，6 支 xfail 移除、改一般斷言（門檻維持 0.9）


def _r13_run(policy_env, monkeypatch, name):
    bad, n_tabs = _R13[name]
    results, log, start = _five_minutes(policy_env, monkeypatch, bad, seconds=1800, every=3, n_tabs=n_tabs)
    per_minute = _per_minute(log, start, 30)
    ok, total = _data_ratio(results, 330)
    print(f"\n[13-1 {name}] 每分鐘讀取 {per_minute}；330 秒起有資料 {ok}/{total}")
    return per_minute, ok, total


@pytest.mark.parametrize("name", list(_R13))
def test_第13輪1_三十分鐘每3秒_每分鐘讀取不超過60(policy_env, monkeypatch, name):
    per_minute, _ok, _total = _r13_run(policy_env, monkeypatch, name)
    assert max(per_minute) <= 60, per_minute


@pytest.mark.parametrize("name", list(_R13))
def test_第13輪1_三十分鐘每3秒_第一次整本冷卻結束後有資料全部命中(policy_env, monkeypatch, name):
    """~~原名 `…有資料至少九成`、門檻 `>= 0.9`~~ → 第 14 輪收緊（紅隊：改成 1.0 也不轉紅 ＝ 死餘裕）。

    2026-09-28 實測：7 種排列 330 秒起**全部 490/490（100%）**。
    ⚠️ **此處餘裕為 0，實測值一變動即轉紅** —— 13b 輪撤掉 6 支 `xfail` 的理由正是
    「從 79.3% 提到 ≥90%」，而守衛的解析度（90%）比它要守的那個差距還粗。
    總管門檻 90% 仍然是驗收下限，收緊的是守衛的解析度，不是驗收標準。
    """
    _per_minute_, ok, total = _r13_run(policy_env, monkeypatch, name)
    assert total and ok == total, (ok, total)


def test_第13輪1_全部5xx_三十分鐘每3秒_讀取有上限(policy_env, monkeypatch):
    results, log, start = _five_minutes(policy_env, monkeypatch, set(range(50)), seconds=1800, every=3)
    per_minute = _per_minute(log, start, 30)
    tab_reads = [0] * 30
    for t, name in log:
        if name.startswith("PX-") and int((t - start) // 60) < 30:
            tab_reads[int((t - start) // 60)] += 1
    print(f"\n[13-1 全部5xx] 每分鐘讀取 {per_minute}")
    assert max(per_minute) <= 60, per_minute
    for i in range(30):
        # ~~`<= 50 + 4`~~ → 第 14 輪收緊：2026-09-28 實測 30 分鐘內任一 5 分鐘視窗最大恰為 **50 ＝ N**。
        # ⚠️ **此處餘裕為 0，實測值一變動就轉紅。**
        assert sum(tab_reads[i:i + 5]) <= 50, tab_reads
    assert {code for _t, code, _n in results} <= {"api", "cooling"}


def test_第13輪4_clear_cache_解除整本鑰匙與降級狀態_修好後立刻重讀(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising(f"PX-{i}", _api_error(503, "x")) for i in range(3)])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    assert SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0] and R.is_degraded(SHEET)
    SB.record_failure(GR.quota_key(R.ACTOR), "rate_limited")
    R.clear_cache()
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0] and not R.is_degraded(SHEET)
    assert SB.should_skip(GR.quota_key(R.ACTOR))[0]                      # 配額鑰匙不碰
    SB.record_success(GR.quota_key(R.ACTOR))
    holder["book"] = FakePolicyBook([_good_tab("PX-0")])
    assert len(R.load_policy_holding_rows(mask=mask)["rows"]) == 1


def test_第13輪4_全域清除同樣解除整本鑰匙(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising(f"PX-{i}", _api_error(503, "x")) for i in range(3)])
    with pytest.raises(R.PolicySupplementError):
        R.load_policy_holding_rows(mask=mask)
    C.clear_all_caches()
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0] and not R.is_degraded(SHEET)


def test_第13輪5_略過清單區分讀取失敗與本次未讀(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_good_tab("PX-A"), _Raising("PX-B", _api_error(503, "x")), _good_tab("PX-C")])
    out = R.load_policy_holding_rows(mask=mask)
    assert {t["tab"]: t["unread"] for t in out["skipped_tabs"]} == {"PX-B": False, "PX-C": True}
    again = R.load_policy_holding_rows(mask=mask)                         # PX-B 冷卻中 → 本次未讀
    assert {t["tab"]: t["unread"] for t in again["skipped_tabs"]}["PX-B"] is True



# ═══════════════════════ 第 13b 輪 ═══════════════════════

def test_第13b輪_持續部分5xx時一直停在降級_5xx停止後900秒解除(policy_env, slept):
    holder, clock, _s = policy_env
    bad = _Raising("PX-B", _api_error(503, "down"))
    holder["book"] = FakePolicyBook([_good_tab("PX-A"), bad, _good_tab("PX-C")])
    R.load_policy_holding_rows(mask=mask)                       # 非降級：短路 → 進入降級
    assert R.is_degraded(SHEET)
    for _ in range(4):                                          # 20 分鐘，每 5 分鐘（PX-B 冷卻到期）重讀一次仍 5xx
        clock.advance(SB.cooldown_for("server_error"))
        R.load_policy_holding_rows(mask=mask)
        assert R.is_degraded(SHEET)                             # 超過 900 秒仍在降級：被延長
    assert bad.calls == len(GR.DEFAULT_QUOTA_BACKOFFS) + 4      # 降級期間每次只讀 1 次
    assert not SB.should_skip(GR.sheet_key(R.ACTOR, SHEET))[0]  # 一直不升級整本
    holder["book"] = FakePolicyBook([_good_tab("PX-A"), _good_tab("PX-B"), _good_tab("PX-C")])
    clock.advance(SB.cooldown_for("server_error"))
    R.load_policy_holding_rows(mask=mask)                       # 5xx 停止：這次沒有 5xx，不延長
    clock.advance(R.degraded_window_sec() - SB.cooldown_for("server_error") - 1)
    assert R.is_degraded(SHEET)                                 # 距最後一次 5xx 未滿 900 秒
    clock.advance(1)
    assert not R.is_degraded(SHEET)                             # 最後一次 5xx 之後滿 900 秒 → 解除


def test_第13b輪_反例_降級期間只有非5xx錯誤_不延長(policy_env, slept):
    holder, clock, _s = policy_env
    R._mark_degraded(SHEET)
    start = R._DEGRADED[SHEET]
    clock.advance(10)
    holder["book"] = FakePolicyBook([_good_tab("PX-A"), _Raising("PX-B", ValueError("header"))])
    R.load_policy_holding_rows(mask=mask)
    assert R._DEGRADED[SHEET] == start


# ═══════════════════════ 第 14 輪 ═══════════════════════

# ── B-M1：讀取量隨分頁數線性成長，前 13 輪的守衛把分頁數寫死在 50／51，結構上掃不到 ──
#
# 為什麼要參數化「分頁數」這一軸：前 13 輪把「壞分頁的排列」打得很細（7 種排列 × 30 分鐘），
# 但**分頁數從頭到尾只有 50 與 51 兩個值**。客戶多開幾張保單分頁就會讓每分鐘讀取超過那個
# 參考配額值，而 CI 不會有任何反應 —— 那正是「只鎖一個門檻值、不鎖關係」的失效形狀。
#
# 本組斷言的是**關係**，不是門檻：穩態每分鐘讀取 ＝ 分頁數 ＋ `R.FIXED_READS_PER_CYCLE`。
# ⛔ 刻意**不**斷言「≤ 60」：客戶 2026-09-28 明令 60 不得當硬門檻、不得當驗收標準，
#    而且 60 這個數字本身未經一手查證（見 `R.REFERENCE_READ_QUOTA_NOTE`）。
_BM1_TAB_COUNTS = [50, 55, 56, 60, 70]


@pytest.mark.parametrize("n", _BM1_TAB_COUNTS)
def test_第14輪BM1_穩態每分鐘讀取等於分頁數加固定數(policy_env, monkeypatch, n):
    """零壞分頁、每秒重跑 5 分鐘：第 2 分鐘起每分鐘讀取**恰等於** n ＋ `FIXED_READS_PER_CYCLE`。

    同時鎖住三件事必須一致（任一邊改了就轉紅）：
    (1) 模擬器實際量到的每分鐘讀取；
    (2) 實作宣告的算式 `R.estimated_reads_per_minute(n)`；
    (3) `load_policy_holding_rows` 交出去的 `read_estimate["reads_per_minute"]`。
    """
    _results, log, start = _five_minutes(policy_env, monkeypatch, set(), seconds=300, every=1, n_tabs=n)
    per_minute = _per_minute(log, start)
    expected = n + R.FIXED_READS_PER_CYCLE
    print(f"\n[14-BM1 n={n}] 每分鐘讀取 {per_minute}；預期 {expected}")
    assert per_minute[1:] == [expected] * (len(per_minute) - 1), per_minute
    assert R.estimated_reads_per_minute(n) == expected
    assert R.load_policy_holding_rows(mask=mask)["read_estimate"]["reads_per_minute"] == expected


@pytest.mark.parametrize("n", _BM1_TAB_COUNTS)
def test_第14輪BM1_診斷欄位把分頁數與預估讀取數交給呼叫端(policy_env, monkeypatch, n):
    """實作端**不擋、不拋**，只把數字與不確定性交出去（客戶 2026-09-28 裁示：60 不得當硬門檻）。"""
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_good_tab(f"PX-{i:02d}") for i in range(n)])
    out = R.load_policy_holding_rows(mask=mask)          # n 再大也照讀、不 raise
    est = out["read_estimate"]
    assert len(out["rows"]) == n and out["skipped_tabs"] == []
    assert est["tab_count"] == n
    assert est["reads_per_minute"] == n + R.FIXED_READS_PER_CYCLE
    assert est["over_reference"] is (est["reads_per_minute"] > R.REFERENCE_READ_QUOTA_PER_MINUTE)
    assert est["reference_verified"] is False
    # 訊息三件事缺一不可：分頁數、預估每分鐘讀取數（附算式出處）、參考配額值未經查證
    assert f"{n} 張" in est["message"] and f"{est['reads_per_minute']} 次" in est["message"]
    assert "＝分頁數" in est["message"] and "固定" in est["message"]
    assert "未經一手查證" in est["message"] and "不是硬門檻" in est["message"]


def test_第14輪BM1_反例_分頁數超過參考值時照讀不拋錯_只標記(policy_env):
    """56 張 → 每分鐘 61 次，超過那個參考值。**不得**因此拒讀（⛔ 反例：raise 擋掉）。"""
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_good_tab(f"PX-{i:02d}") for i in range(56)])
    est = R.load_policy_holding_rows(mask=mask)["read_estimate"]
    assert est["reads_per_minute"] == 61 > R.REFERENCE_READ_QUOTA_PER_MINUTE
    assert est["over_reference"] is True


def test_第14輪BM1_預估讀取數與重跑頻率無關(policy_env, monkeypatch):
    """`CACHE_TTL_SEC` ＝ 60 綁死了它：每 3 秒重跑與每 1 秒重跑，每分鐘讀取相同。"""
    fast = _per_minute(*_five_minutes(policy_env, monkeypatch, set(), seconds=300, every=1, n_tabs=56)[1:])
    R.clear_cache()
    SB.reset_all()
    slow = _per_minute(*_five_minutes(policy_env, monkeypatch, set(), seconds=300, every=30, n_tabs=56)[1:])
    print(f"\n[14-BM1 頻率] every=1 {fast}；every=30 {slow}")
    assert fast[1:] == slow[1:] == [61] * 4


def test_第14輪BM1_錯誤路徑的details也帶讀取量(policy_env, slept):
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_Raising(f"PX-{i}", _api_error(503, "x")) for i in range(3)])
    with pytest.raises(R.PolicySupplementError) as err:
        R.load_policy_holding_rows(mask=mask)
    assert err.value.details["read_estimate"]["tab_count"] == 3


# ── B-M2：快取世代守衛（讀取途中被清過的結果不得存進快取）──
#
# 紅隊第 14 輪實測：`_cached` 與 `_cache_put` 的 `_CACHE_GEN == generation` 兩處各自拿掉，
# 377 條**一條都不轉紅**。它不是死碼 —— 使用者在讀取途中按「全域刷新」就會走到。

def test_第14輪BM2_補充分頁讀取途中被清快取_結果不得存進快取(env):
    """`_cached` 的世代守衛。`clear_cache` docstring 明文承諾「讀取期間被清過的結果不存快取」。"""
    book, _clock, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", "甲"]))
    book.on_batch_get = R.clear_cache                # 讀取途中有人按全域刷新
    out = R.load_supplement_tabs(mask=mask)          # 這一次照常交出結果（行為不變）
    assert out[R.TAB_HOLDING_SUPPLEMENT]["records"][0]["bucket"] == "甲"
    assert R._CACHE == {}, R._CACHE                  # 但**不得**留在快取裡供應 60 秒
    book.on_batch_get = None
    book.calls.clear()
    R.load_supplement_tabs(mask=mask)                # 下一次必須真的重讀（不是吃到過期快取）
    assert any(c[0] == "values_batch_get" for c in book.calls), book.calls


def test_第14輪BM2_保單分頁讀取途中被清快取_該分頁不得存進快取(policy_env):
    """`_cache_put` 的世代守衛（逐分頁快取走的是這一支，不是 `_cached`）。"""
    holder, _c, _s = policy_env
    good = _good_tab("PX-A")
    original_get = good.get

    def get_then_clear(*args, **kwargs):
        value = original_get(*args, **kwargs)
        R.clear_cache()                              # 讀到一半有人按全域刷新
        return value

    good.get = get_then_clear
    holder["book"] = FakePolicyBook([good])
    out = R.load_policy_holding_rows(mask=mask)
    assert len(out["rows"]) == 1                     # 這一次照常交出結果（行為不變）
    assert R._CACHE == {}, R._CACHE                  # 分頁結果與分頁清單都不得留下


def test_第14輪BM2_反例_沒有人清快取時照常存入(policy_env):
    """正例對照（`CLAUDE.md` §-2.A 第 3 款：禁令要同時寫出正例）—— 沒被清過就該進快取。"""
    holder, _c, _s = policy_env
    holder["book"] = FakePolicyBook([_good_tab("PX-A")])
    R.load_policy_holding_rows(mask=mask)
    assert (SHEET, "policy_tab", "PX-A") in R._CACHE and (SHEET, "policy_tab_list") in R._CACHE


# ── B-M3：`clear_cache` 讀不到設定時的 except 分支（零測試、無留痕）──

def test_第14輪BM3_clear_cache讀不到設定時_不拋錯但留痕(env, monkeypatch, capsys):
    """`CLAUDE.md` §3.3：`except Exception` 至少要 log。**行為不變**：照舊不拋、照舊清完快取。"""
    book, _clock, _s = env
    _put(book, R.TAB_HOLDING_SUPPLEMENT, _hs(["PX-TEST-001", "ZZ9999", "2001-01-01", "2001-02-03", ""]))
    R.load_supplement_tabs(mask=mask)
    assert R._CACHE                                   # 先讓快取有東西

    def boom(_key, default=None):
        raise RuntimeError("secrets backend down")

    monkeypatch.setattr(R, "get_secret", boom)
    R.clear_cache()                                   # 不得拋錯
    assert R._CACHE == {}                             # 快取照樣清乾淨
    err = capsys.readouterr().err
    assert "policy_supplement_repository" in err and R.SECRET_KEY in err
    assert "RuntimeError" in err                      # 留下例外型別
    assert "secrets backend down" not in err          # 但不印訊息：這裡沒有 mask 可用


def test_第14輪BM3_反例_讀得到設定時不留痕(env, capsys):
    """正例對照：正常路徑不得因為補了 log 就變成每次清快取都吐一行。"""
    R.clear_cache()
    assert capsys.readouterr().err == ""

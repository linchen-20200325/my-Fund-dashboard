# -*- coding: utf-8 -*-
"""settings_sheet_repository 為 set 頁正式模式補的三件事（fast lane；假 gspread，不打網路）：

1. `load_sheet_title`：試算表標題（線框草稿 ★10）。取自打開試算表那一次呼叫，不另加一次讀取；
   沒記到才自己打開一次，走 `_run`（冷卻、失敗登記、遮蔽照舊）。
2. `gate_status`：寫入閘門（不打上游）—— 缺 ID／缺服務帳戶／冷卻中／可寫。
3. 上游失敗時 `details["client_email"]`（`50` 第 8 節 404 提示用；ACCEPTANCE 7.2 丙不遮）。
"""

from __future__ import annotations

import secrets as _secrets

import pytest

from _fake_settings_sheet import FakeClient, FakeSpreadsheet
from infra import gspread_retry as GR
from infra import source_backoff as SB
from repositories import settings_sheet_repository as R

MASK = "‹已遮蔽›"
SECRET = "k" + _secrets.token_hex(12)
SHEET = "sheet-" + _secrets.token_hex(6)


def mask(text: str) -> str:
    return text.replace(SECRET, MASK).replace(SHEET, MASK)


class TitledSpreadsheet(FakeSpreadsheet):
    def __init__(self, title="客戶的設定本", **kw):
        super().__init__(**kw)
        self._title = title

    @property
    def title(self):
        self.calls.append(("title",))
        return self._title


@pytest.fixture
def env(monkeypatch):
    book = TitledSpreadsheet()
    secrets = {"SETTINGS_SHEET_ID": SHEET,
               "google_service_account": {"client_email": "sa@example.iam.gserviceaccount.com"}}
    monkeypatch.setattr(R, "get_secret", lambda key, default=None: secrets.get(key, default))
    monkeypatch.setattr(R, "_make_client", lambda creds: FakeClient(book))
    monkeypatch.setattr(R, "_TITLES", {})
    monkeypatch.setattr(GR.time, "sleep", lambda _s: None)
    R.clear_cache()
    SB.reset_all()
    yield book, secrets
    R.clear_cache()
    SB.reset_all()


def _opens(book):
    return [c for c in book.calls if c[0] == "open_by_key"]


def test_標題取自讀設定那一次打開_不另加一次打開(env):
    book, _s = env
    R.load_user_settings(mask=mask)
    assert len(_opens(book)) == 1
    assert R.load_sheet_title(mask=mask) == "客戶的設定本"
    assert len(_opens(book)) == 1          # 沒有為了標題再打開一次


def test_沒記到標題時自己打開一次(env):
    book, _s = env
    assert R.load_sheet_title(mask=mask) == "客戶的設定本"
    assert len(_opens(book)) == 1
    assert R.load_sheet_title(mask=mask) == "客戶的設定本"
    assert len(_opens(book)) == 1          # 第二次用記下的


def test_讀標題失敗_訊息過遮蔽_登記冷卻_不帶出原例外(env):
    book, _s = env
    book.fail_next("open_by_key", Exception(f"APIError: [404]: https://docs.google.com/spreadsheets/d/{SHEET} key={SECRET}"),
                   times=4)
    with pytest.raises(R.SettingsSheetError) as err:
        R.load_sheet_title(mask=mask)
    text = str(err.value)
    assert SHEET not in text and SECRET not in text and MASK in text
    assert err.value.__cause__ is None and err.value.__context__ is None
    assert err.value.details["client_email"] == "sa@example.iam.gserviceaccount.com"
    assert R.gate_status(mask=mask)["state"] == "cooling"   # 沿用冷卻機制
    before = len(book.calls)
    with pytest.raises(R.SettingsSheetError) as again:
        R.load_sheet_title(mask=mask)
    assert again.value.code == "cooling" and len(book.calls) == before   # 冷卻中不打上游


def test_標題為空視為讀不到(env):
    book, _s = env
    book._title = ""
    with pytest.raises(R.SettingsSheetError) as err:
        R.load_sheet_title(mask=mask)
    # BL-0005：標題為空是「內容條件」（試算表打開成功），不是上游失敗 → code 為 title_empty，不再走通用 api 路徑；畫面字樣不變。
    assert err.value.code == "title_empty" and str(err.value) == "RuntimeError: 試算表標題為空"


def test_標題為空_不登記冷卻_閘門仍可寫_下一次照常打上游(env):
    """BL-0005：空標題不得讓整本設定試算表進入「暫停重試」。"""
    book, _s = env
    book._title = ""
    for _ in range(3):                                       # 連續多次（超過任何冷卻門檻）仍不冷卻
        with pytest.raises(R.SettingsSheetError) as err:
            R.load_sheet_title(mask=mask)
        assert err.value.code == "title_empty"
    gate = R.gate_status(mask=mask)
    assert gate["state"] != "cooling", gate
    assert len(_opens(book)) == 3                            # 每次都真的打了上游（沒有被冷卻擋下）
    # 同一本試算表的其他讀寫不受影響
    book._title = "客戶的設定本"
    assert R.load_sheet_title(mask=mask) == "客戶的設定本"      # 標題補上後立即恢復


def test_標題為空_退避鍵未被登記失敗(env):
    """直接問退避層：空標題後 `should_skip_gspread` 不得 skip（試算表鍵與憑證鍵都沒有失敗紀錄）。"""
    book, _s = env
    book._title = ""
    with pytest.raises(R.SettingsSheetError):
        R.load_sheet_title(mask=mask)
    skip, left, kind = GR.should_skip_gspread(R.ACTOR, SHEET)
    assert skip is False and left == 0 and kind in ("", None), (skip, left, kind)


def test_沒設ID_標題與閘門都是同一句(env):
    _book, secrets = env
    secrets.pop("SETTINGS_SHEET_ID")
    with pytest.raises(R.SettingsSheetError) as err:
        R.load_sheet_title(mask=mask)
    assert err.value.code == "not_configured" and str(err.value) == "未設定試算表 ID，暫停寫入"
    assert R.gate_status(mask=mask) == {"state": "not_configured", "message": "未設定試算表 ID，暫停寫入",
                                        "remaining_sec": None}


def test_閘門_缺服務帳戶_可寫_都不打上游(env):
    book, secrets = env
    assert R.gate_status(mask=mask)["state"] == "ok"
    secrets.pop("google_service_account")
    gate = R.gate_status(mask=mask)
    assert gate["state"] == "no_service_account" and gate["message"] == R.NO_SERVICE_ACCOUNT_MESSAGE
    assert book.calls == []


def test_閘門_冷卻中帶剩餘秒數(env):
    book, _s = env
    book.fail_next("open_by_key", Exception("APIError: [429]: Quota exceeded"), times=4)
    with pytest.raises(R.SettingsSheetError):
        R.load_user_settings(mask=mask)
    gate = R.gate_status(mask=mask)
    assert gate["state"] == "cooling" and gate["remaining_sec"] > 0
    assert gate["message"].startswith("設定試算表暫停重試，還剩 ")


def test_不同sheet_id的標題不串用(env):
    """標題依試算表 ID 分開記：換一本（ID 改了）要讀新那一本的標題，不得沿用上一本記下的。"""
    book, secrets = env
    R.load_user_settings(mask=mask)
    assert R.load_sheet_title(mask=mask) == "客戶的設定本"
    secrets["SETTINGS_SHEET_ID"] = SHEET + "-other"
    book._title = "另一本"
    assert R.load_sheet_title(mask=mask) == "另一本"
    secrets["SETTINGS_SHEET_ID"] = SHEET
    assert R.load_sheet_title(mask=mask) == "客戶的設定本"


def test_上游錯誤字串已帶型別名_不重複前綴(env):
    book, _s = env

    class APIError(Exception):
        pass

    book.fail_next("open_by_key", APIError("APIError: [500]: backend error"), times=4)
    with pytest.raises(R.SettingsSheetError) as err:
        R.load_user_settings(mask=mask)
    assert str(err.value) == "APIError: [500]: backend error"


def test_上游錯誤字串沒帶型別名_照舊加前綴(env):
    book, _s = env
    book.fail_next("open_by_key", ConnectionError("reset by peer"), times=4)
    with pytest.raises(R.SettingsSheetError) as err:
        R.load_user_settings(mask=mask)
    assert str(err.value) == "ConnectionError: reset by peer"


# ─── 客戶 2026-10-18 裁示 C1／S1（`docs/DECISIONS.md` `DEC-2026-10-18-01`）：`service_account_status` ───


@pytest.mark.parametrize("has_id", [True, False])
@pytest.mark.parametrize("has_sa", [True, False])
def test_服務帳戶狀態_只讀設定_不建client_不打上游(env, monkeypatch, has_id, has_sa):
    """`service_account_status` 不建 client（`_make_client` 一被呼叫就炸）、不打開試算表；ID 沒設時照樣看得到服務帳戶缺不缺。"""
    book, secrets = env
    if not has_id:
        secrets.pop("SETTINGS_SHEET_ID")
    if not has_sa:
        secrets.pop("google_service_account")

    def _boom(creds):
        raise AssertionError("service_account_status 不得建 client")

    monkeypatch.setattr(R, "_make_client", _boom)
    out = R.service_account_status(mask=mask)
    assert out == {"configured": has_sa, "message": R.NO_SERVICE_ACCOUNT_MESSAGE}
    assert book.calls == []

# -*- coding: utf-8 -*-
"""設定與診斷正式模式（`ui_v2/set/source.py` ＋ `ui_v2/set/live.py`）的邏輯測試（fast lane）。

走真的 L2（`services/v2_tables/settings_store`）與真的 L1（`repositories/settings_sheet_repository`），
只把 gspread 換成假試算表（tests/_fake_settings_sheet.py）、把 L1 取數換成替身、把 `st` 換成假物件。
遮蔽用真的 `masking.mask_message`；秘密值一律現場隨機產生（ACCEPTANCE 7.5 末段）。

草稿 = 客戶 2026-09-26 核准的「設定與診斷（SET）正式模式」線框草稿第二版；★n／✂n 為該稿的位置編號。
"""

from __future__ import annotations

import pathlib
import secrets as _rnd
import sys
import types

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "tests"))

from ui_v2.set import live, logic  # noqa: E402
from ui_v2_fixtures import set as fixtures  # noqa: E402

source = pytest.importorskip("ui_v2.set.source")  # 需要 L1 的相依（pandas、streamlit 等）

import pandas as pd  # noqa: E402

from _fake_settings_sheet import FakeClient, FakeSpreadsheet  # noqa: E402
from infra import gspread_retry as GR  # noqa: E402
from infra import source_backoff as SB  # noqa: E402
from repositories import settings_sheet_repository as R  # noqa: E402
from services.v2_tables import market_indicator as mi  # noqa: E402
from services.v2_tables import settings_store as S  # noqa: E402
from services.v2_tables.masking import MASK  # noqa: E402

KEY = "k" + _rnd.token_hex(12)                   # 假的 FRED 金鑰（遮蔽對象）
SHEET = "sheet" + _rnd.token_hex(8)              # 假的試算表 ID（遮蔽對象，ACCEPTANCE 7.2 甲）
EMAIL = "sa@example.iam.gserviceaccount.com"


class Book(FakeSpreadsheet):
    title = "客戶的設定本"


def _fred_pending_specs():
    """FRED 三鍵改回 pending 的規格複本（只給測試用；正式碼不動）。"""
    specs = dict(mi.INDICATOR_SPECS)
    for key in ("credit_spread_pct", "term_spread_pct", "policy_rate_pct"):
        specs[key] = {**specs[key], "phase1": "pending", "pending_reason": "測試：本檔以 VIX 為樣本",
                      "pending_code": mi.PENDING_FRED_RELEASE_DATE}
    return specs


def test_FRED金鑰_重新取數從secrets讀好交給L2(monkeypatch):
    """2026-10-13：set 頁「重新取數」市場指標層，金鑰在 L3 讀（L2 不讀 secrets），以關鍵字交下去；淨值層不帶。"""
    seen = {}
    fake = {"table": {"fetched": {}}, "persist": {"log_message": None, "masked_errors": {}, "empty": {},
                                                  "stage": "done", "message": None, "ok": True}}
    monkeypatch.setattr(source, "st", types.SimpleNamespace(secrets={"FRED_API_KEY": KEY}, session_state={}))
    monkeypatch.setitem(S.REFETCH_BY_TIER, mi.SOURCE_TIER,
                        lambda values, **kw: (seen.update(mi=kw) or fake))
    monkeypatch.setitem(S.REFETCH_BY_TIER, S.nav_dividend.SOURCE_TIER_NAV,
                        lambda values, **kw: (seen.update(nav=kw) or fake))
    source.refetch(mi.SOURCE_TIER)
    source.refetch(S.nav_dividend.SOURCE_TIER_NAV)
    # ~~assert seen == {"mi": {"fred_api_key": KEY}, "nav": {}}~~ → 2026-10-26 裁示第 6 節：兩層都多交本次工作階段的
    # `runtime`（同一份，放在 session）；金鑰只交市場指標層這一條不變。
    runtime = S.session_runtime(source.st.session_state)
    assert seen == {"mi": {"fred_api_key": KEY, "runtime": runtime}, "nav": {"runtime": runtime}}


@pytest.fixture
def env(monkeypatch):
    book = Book()
    cfg = {"SETTINGS_SHEET_ID": SHEET, "FRED_API_KEY": KEY,
           "google_service_account": {"client_email": EMAIL}}
    monkeypatch.setattr(R, "get_secret", lambda key, default=None: cfg.get(key, default))
    monkeypatch.setattr(R, "_make_client", lambda creds: FakeClient(book))
    monkeypatch.setattr(R, "_TITLES", {})
    monkeypatch.setattr(GR.time, "sleep", lambda _s: None)
    monkeypatch.setattr(source, "st", types.SimpleNamespace(secrets=cfg, session_state={}))
    monkeypatch.setattr(source.market_indicator, "source_cooldowns", lambda: [])
    for name in ("FRED_API_KEY", "SETTINGS_SHEET_ID"):
        monkeypatch.delenv(name, raising=False)
    # 2026-10-13：FRED 三鍵接上後，本檔 cfg 裡的 FRED_API_KEY（原本只當遮蔽對象）會被「重新取數」交下去、
    # 真的去打 FRED。本檔驗的是 VIX 那一條的畫面與寫表，故 FRED 三鍵在本檔改回 pending（只在測試內）；
    # 金鑰有往下交的那一條另見 `test_FRED金鑰_重新取數從secrets讀好交給L2`。
    monkeypatch.setattr(mi, "INDICATOR_SPECS", _fred_pending_specs())
    R.clear_cache()
    SB.reset_all()
    book.cfg = cfg
    yield book
    R.clear_cache()
    SB.reset_all()


def _vix(values=(17.0, 18.5), dates=("2026-09-22", "2026-09-23")):
    s = pd.Series(list(values), index=pd.to_datetime(list(dates)), dtype=float, name="^VIX")
    s.attrs["fetched_at"] = "2026-09-25T06:00:00+00:00"
    # 2026-10-13：L1 改帶來源自報的交易所時區（客戶裁示；缺時區整鍵不寫）。本檔測的是畫面文案，
    # 替身寫 `Etc/UTC`（`exchange_zone` 不收不含 `/` 的 `UTC`），讓以世界協調時間午夜表示的既有例子觀測日不變。
    s.attrs["exchange_tz"] = "Etc/UTC"
    return s


def _stub_fetch(monkeypatch, series=None, error=None):
    monkeypatch.setattr(mi, "fetch_yf_close_with_error", lambda ticker, *a, **k: (series, error))


def _rt():
    """本次工作階段的取數紀錄（2026-10-26 裁示第 6 節：重新取數不寫試算表，記在 `st.session_state`）。
    ~~讀回試算表 `S.load_fetch_log([])`~~ → 讀 `source.st.session_state` 裡那一份（有意識的行為變更，不是漏刪）。"""
    return S.session_runtime(source.st.session_state)


def _page(save_results=None):
    """source.load_live → 與 page.render 正式路徑相同的組裝（不需要 streamlit 執行期）。"""
    data = source.load_live()
    dataset = live.dataset_with_save_results(data["dataset"], save_results)
    model = live.apply_live_notes(logic.build_page_model(dataset), dataset, data["notes"],
                                  save_results=save_results)
    return data, model


def _b(model, code):
    return logic.find_block(model, code)


def _strings(model):
    return "\n".join(logic.collect_ui_strings(model))


# ═══════════════════════ 狀態一：SETTINGS_SHEET_ID 未設（草稿 7.1） ═══════════════════════


def test_ID未設_燈照44外框_其餘位置統一一句_不重複印(env):
    env.cfg.pop("SETTINGS_SHEET_ID")
    data, model = _page()
    assert data["notes"]["gate"]["state"] == "not_configured"
    one = "⛔ 未設定試算表 ID，暫停寫入"
    # ~~讀取情境各處同一句 `one`~~ → BL-0250 批次 1（客戶 2026-10-19 裁示，`DEC-2026-10-19-04`；有意識的更正，不是漏刪）：
    # 讀取情境寫「⛔ 尚未設定：試算表 ID」；`SET-2`、`SET-6` 照印原文（44 SET-2）、存檔與重新取數的停用原因（寫入情境）照舊。
    shown = "⛔ 尚未設定：試算表 ID"
    assert _b(model, "SET-0")["text"] == "⛔ 取數失敗：未設定試算表 ID，暫停寫入"      # `44` 5.5 外框不動
    set1 = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}
    assert set1["市場指標"]["at_text"] == shown
    assert [n["text"] for n in _b(model, "SET-1")["fail_nodes"]] == [shown]
    assert _b(model, "SET-2")["placeholder"]["text"] == one
    assert [n["text"] for n in _b(model, "SET-3")["head_lines"]] == [shown]            # ★10
    assert _b(model, "SET-3")["placeholder"] is None                                   # 同一句不重複印
    set4 = _b(model, "SET-4")
    assert [n["text"] for n in set4["fail_nodes"]] == [shown] and set4["top_lines"] == []
    assert set4["buttons"][0]["_enabled"] is False
    assert set4["buttons"][0]["disabled_reason"] == "未設定試算表 ID，暫停寫入"
    assert _b(model, "SET-6")["placeholder"]["text"] == one
    btn = live.refetch_button("市場指標", data["notes"])
    assert btn["_enabled"] is False and btn["disabled_reason"] == "未設定試算表 ID，暫停寫入"
    assert "取數失敗：未設定試算表 ID" not in _strings(model).replace(_b(model, "SET-0")["text"], "")
    assert SHEET not in _strings(model)


def test_ID未設_說法與L1是同一句():
    assert live.TEXT_NO_SHEET_ID == R.NOT_CONFIGURED_MESSAGE


def test_缺服務帳戶_存檔停用_同一件事只印一行_去重比對錯誤碼(env):
    env.cfg.pop("google_service_account")
    data, model = _page()
    set4 = _b(model, "SET-4")
    assert data["notes"]["table_errors"]["user_setting"]["code"] == "no_service_account"
    assert set4["top_lines"] == []                                  # 讀設定已因同一件事失敗：不再多印
    # ~~["⛔ 取數失敗：未設定 Google 服務帳戶"]~~（BL-0250 批次 1）→ BL-0250 批次 3-A（`DEC-2026-10-19-05` 第 3 點；有意識的更正，不是漏刪）：
    # 缺 Google 服務帳戶統一「⛔ 尚未設定：Google 服務帳戶」；停用原因 ~~「未設定服務帳戶」~~ → 存檔「…，暫停寫入」、取數「…，暫停取數」。
    assert [n["text"] for n in set4["fail_nodes"]] == ["⛔ 尚未設定：Google 服務帳戶"]
    assert set4["buttons"][0]["disabled_reason"] == "尚未設定 Google 服務帳戶，暫停寫入"
    assert live.refetch_button("市場指標", data["notes"])["disabled_reason"] == "尚未設定 Google 服務帳戶，暫停取數"
    assert set4["summary_text"] == "⛔ 尚未設定：Google 服務帳戶" and "user_setting" not in set4["summary_text"]


# ═══════════════════════ 狀態二：讀取失敗且訊息被遮蔽 ═══════════════════════


def test_讀取失敗_訊息遮蔽_各處下一行加已遮蔽憑證(env):
    env.fail_next("open_by_key", ConnectionError(f"GET https://x/{SHEET}?api_key={KEY} refused"), times=4)
    data, model = _page()
    text = _strings(model)
    assert KEY not in text and SHEET not in text and MASK in text
    # 第一次讀（user_setting）失敗後同一本進入冷卻，另兩張表的讀取被冷卻擋下（`50` 第 8 節），訊息是冷卻那一句。
    assert data["notes"]["table_errors"]["fetch_log"]["code"] == "cooling"
    head = [n["text"] for n in _b(model, "SET-3")["head_lines"]]
    assert head[0].startswith("⛔ 讀不到試算表名稱：") and MASK in head[0]              # ★10
    assert head[1] == live.MASKED_NOTE                                                # ★5
    for node in (_b(model, "SET-3")["placeholder"], _b(model, "SET-1")["fail_nodes"][0]):
        assert MASK in node["text"] and [n["text"] for n in node["note_lines"]] == [live.MASKED_NOTE]
    assert [n["text"] for n in _b(model, "SET-2")["placeholder"]["note_lines"]] == []  # 沒遮東西就不出


def test_燈文含遮蔽記號_下一行加已遮蔽憑證_外框照44(env, monkeypatch):
    def broken(values):
        raise R.SettingsSheetError(f"ConnectionError: https://x/{MASK} refused", code="api")
    monkeypatch.setattr(source.settings_store, "load_fetch_log", broken)
    _data, model = _page()
    set0 = _b(model, "SET-0")
    assert set0["text"] == f"⛔ 取數失敗：ConnectionError: https://x/{MASK} refused"
    assert set0["note_lines"] == [live.MASKED_NOTE]


def test_設定試算表冷卻中_SET3與SET4改黃燈暫停_存檔停用(env):
    env.fail_next("open_by_key", Exception("APIError: [429]: Quota exceeded"), times=4)
    with pytest.raises(S.SettingsSheetError):
        S.load_user_settings([])
    data, model = _page()
    assert data["notes"]["gate"]["state"] == "cooling"
    for code in ("SET-3", "SET-4"):
        block = _b(model, code)
        node = block["placeholder"] if code == "SET-3" else block["fail_nodes"][0]
        assert node["_tone"] == "黃" and node["text"].startswith("⚠ 設定試算表暫停重試，約剩 ")
    head = _b(model, "SET-3")["head_lines"]                           # ★10 同一句黃色暫停（B4）
    assert [(n["text"], n["_tone"]) for n in head] == [(_b(model, "SET-3")["placeholder"]["text"], "黃")]
    reason = _b(model, "SET-4")["buttons"][0]["disabled_reason"]
    assert reason.startswith("設定試算表暫停重試，約剩 ") and reason.endswith(" 秒")
    assert live.refetch_button("市場指標", data["notes"])["disabled_reason"] == reason


def test_標頭不符_塊上寫出分頁與兩邊差異(env):
    from _fake_settings_sheet import FakeWorksheet
    env.tabs["fetch_log"] = FakeWorksheet(env, "fetch_log", [["log_id", "tier"]])
    _data, model = _page()
    node = _b(model, "SET-2")["placeholder"]
    assert node["text"] == "⛔ 標頭與規格不符：fetch_log"
    lines = [n["text"] for n in node["note_lines"]]
    assert lines[0].startswith("規格：log_id、source_tier") and lines[1] == "試算表：log_id、tier"


# ═══════════════════════ 狀態三：正常（ID 已設、從 set 頁取過一次） ═══════════════════════


def test_正常_新文案都在_示範字樣都拿掉(env, monkeypatch):
    # 「現在」固定在假資料 fetched_at（2026-09-25 14:00 UTC+8）的隔天，不讀牆上時鐘，避免過了 14 天上限後轉紅
    monkeypatch.setattr(source, "_now_utc", lambda: "2026-09-26T04:00:00Z")      # = 2026-09-26 12:00 UTC+8
    _stub_fetch(monkeypatch, _vix())
    source.refetch("市場指標")
    S.save_setting_for_page("mkt_window_days", "90", "int", [])
    S.save_setting_for_page("set_max_age_days", "14", "int", [])
    data, model = _page()
    text = _strings(model)
    # ✂2～✂4
    for demo in (logic.HINT_NOTE, "本頁沒有後端"):
        assert demo not in text, demo
    # ★1、★3（三處）
    # ~~assert live.TEXT_PENDING_NAV_DIVIDEND in _b(model, "SET-0")["detail_lines"]~~
    # → 2026-10-09 客戶裁示 Q1（不存 NAV、即時取得）＋ 53 §7 第 1 列核准：★1 換成 B 句（有意識的更正，不是漏刪）。
    assert live.TEXT_PENDING_DIVIDEND in _b(model, "SET-0")["detail_lines"]
    assert "淨值、配息尚未接取數來源" not in text
    # ~~★3 在 SET-0、SET-2、SET-6 各印一次~~ → BL-0250 批次 1（`DEC-2026-10-19-04`；有意識的更正，不是漏刪）：只留 SET-6。
    for code in ("SET-0", "SET-2", "SET-6"):
        assert (live.TEXT_LOG_SCOPE in _b(model, code)["detail_lines"]) is (code == "SET-6"), code
    # ★2、★4
    set1 = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}
    for kind in ("淨值", "配息"):
        assert set1[kind]["badges"][0]["text"] == "資料未備" and set1[kind]["at_text"] == "⬜"
    # ~~淨值列也印 ★2~~ → 2026-10-09（53 §7 第 2 列）：淨值列不再印「尚未接上」；從未成功取過 → 44 既有空狀態。
    assert set1["配息"]["note_lines"] == [live.TEXT_REASON_KIND_PENDING]
    assert set1["淨值"]["note_lines"] == []
    assert set1["市場指標"]["note_lines"] == [live.TEXT_MI_TIME_SCOPE]
    assert set1["市場指標"]["at_text"] == "2026-09-25 14:00"                          # fetched_at 轉 UTC+8
    set2 = {r["_tier"]: r for r in _b(model, "SET-2")["_rows"]}
    # ~~淨值層也印 ★2~~ → 2026-10-09（53 §7 第 5 列）：淨值層已接上，不再印「尚未接上」。
    for tier in ("配息", "其他"):
        assert set2[tier]["note_lines"] == [live.TEXT_REASON_TIER_PENDING], tier
    assert set2["淨值"]["note_lines"] == [] and set2["淨值"]["result_text"] == "⬜"
    assert set2["市場指標"]["result_text"] == "取數完成" and set2["市場指標"]["note_lines"] == []  # BL-0250 批次 3-A（`DEC-2026-10-19-05`）：結果欄不寫英文原值
    # ★10
    assert [n["text"] for n in _b(model, "SET-3")["head_lines"]] == ["設定試算表：客戶的設定本"]
    assert SHEET not in text
    # ★7
    fields = {f["name"]: f for f in _b(model, "SET-4")["inputs"]}
    # ~~assert fields["mkt_window_days"]["used_by_text"] == "設定已存，MKT-4 接上後生效"~~
    # → 2026-10-13 mkt 列入讀設定的頁（客戶裁示：市場總覽設定存檔接上；狀態更新，不是漏刪）：改印 logic 原行。
    assert fields["mkt_window_days"]["used_by_text"] == "改這個鍵會影響：MKT-4"
    # ~~assert fields["hld_window_start"]["used_by_text"] is None                          # 未設定：不出 ★7~~
    # → S6b-3 hld 列入讀設定的頁（客戶已核准計畫）：hld_ 鍵改印 logic 原行（同 alo 自 09-28 列入後）；
    #   「未設定：不出 ★7」改由不在 PAGES_READING_SETTINGS 的 mkt 鍵測（有意識的更正，不是漏刪）。
    assert fields["hld_window_start"]["used_by_text"] == "改這個鍵會影響：HLD-1、HLD-2、HLD-3、HLD-4、HLD-8"
    assert fields["hld_window_start"]["unset_lines"] == [logic.TEXT_UNSET]
    # ~~assert "mkt" not in S.PAGES_READING_SETTINGS~~（2026-10-13 mkt 已列入；「未設定：不出 ★7」改由 exp 鍵測，
    #   exp 頁仍未讀設定。狀態更新，不是漏刪）
    # ~~assert "mkt" in S.PAGES_READING_SETTINGS and "exp" not in S.PAGES_READING_SETTINGS~~
    # ~~assert fields["exp_watchlist"]["used_by_text"] is None                             # 未設定：不出 ★7~~
    # → 2026-10-13 exp 也列入讀設定的頁（客戶裁示：B 線標的探索正式模式第一批；狀態更新，不是漏刪）：
    #   五頁的前綴自此全在清單上，exp_ 鍵改印 logic 原行；「未設定：不出 ★7」那條分支沒有真實的鍵可測了，
    #   改由下方把清單換掉 exp 再組一次頁面來驗（分支本身仍在 `ui_v2/set/live.py`，不讓它變成沒人驗的死角）。
    assert "mkt" in S.PAGES_READING_SETTINGS and "exp" in S.PAGES_READING_SETTINGS
    assert fields["exp_watchlist"]["used_by_text"] == "改這個鍵會影響：EXP-5"
    assert fields["exp_watchlist"]["unset_lines"] == [logic.TEXT_UNSET]
    monkeypatch.setattr(S, "PAGES_READING_SETTINGS", tuple(p for p in S.PAGES_READING_SETTINGS if p != "exp"))
    _data2, model2 = _page()
    fields2 = {f["name"]: f for f in _b(model2, "SET-4")["inputs"]}
    assert fields2["exp_watchlist"]["used_by_text"] is None                            # 未設定：不出 ★7
    assert fields2["exp_watchlist"]["unset_lines"] == [logic.TEXT_UNSET]
    assert fields["set_max_age_days"]["used_by_text"] == "改這個鍵會影響：SET-1"          # set_ 鍵維持原行
    # ★8 說明行
    assert _b(model, "SET-5")["detail_lines"][-1] == live.TEXT_SET5_NOTE
    assert _b(model, "SET-0")["text"] == logic.TEXT_ALL_CLEAR == ""   # 客戶 2026-10-18 裁示 BL-0371
    assert logic.scan_forbidden(logic.collect_ui_strings(model)) == {}


def test_星7_多塊以頓號串():
    blocks = dict(fixtures.SPEC_KEY_USED_BY)
    assert live.TEXT_SETTING_PENDING.format(codes="、".join(blocks["hld_window_start"])) == \
        "設定已存，HLD-1、HLD-2、HLD-3、HLD-4、HLD-8 接上後生效"
    assert live.TEXT_SETTING_PENDING.format(codes="、".join(blocks["alo_target_weights"])) == \
        "設定已存，ALO-1、ALO-7 接上後生效"


def test_結構檢查計數_大於0才出(env):
    from _fake_settings_sheet import FakeWorksheet
    head = [n for n, _k, _nl in R.USER_SETTING_SPEC]
    env.tabs["user_setting_log"] = FakeWorksheet(env, "user_setting_log", [
        head, ["set_max_age_days", "14", "int", "2026-09-20T00:00:00Z"],
        ["set_max_age_days", "x", "int", "壞時間"]])
    _data, model = _page()
    assert [n["text"] for n in _b(model, "SET-3")["live_lines"]] == ["⚠ 1 列格式不符，未採用"]
    row = [r for r in _b(model, "SET-3")["_rows"] if r["_key"] == "set_max_age_days"][0]
    assert row["value_text"] == "⚠ 1 列格式不符，未採用"                                 # 不是 ⬜ 未設定
    assert _b(model, "SET-6")["live_lines"] == [] and _b(model, "SET-1")["live_lines"] == []


# ═══════════════════════ 存檔（★6） ═══════════════════════


def _save(env, key, value, kind):
    return {**source.save_setting(key, value, kind), "attempted": value}


def test_存檔成功_已存檔_讀回新值(env):
    result = _save(env, "set_max_age_days", "21", "int")
    assert result["status"] == "saved"
    _d, model = _page({"set_max_age_days": result})
    field = {f["name"]: f for f in _b(model, "SET-4")["inputs"]}["set_max_age_days"]
    assert field["saved_lines"] == ["已存檔"] and field["value_text"] == "21" and field["fail_lines"] == []
    _d, again = _page()                                                              # 下一次互動後消失
    assert {f["name"]: f for f in _b(again, "SET-4")["inputs"]}["set_max_age_days"]["saved_lines"] == []


def test_存檔_唯讀開關擋下_不再靜默_顯示原因_輸入留著_不印可能已寫入(env, monkeypatch):
    S.save_setting_for_page("set_max_age_days", "14", "int", [])
    monkeypatch.setattr(S.store, "is_read_only", lambda: True)
    result = _save(env, "set_max_age_days", "21", "int")
    assert result["status"] == "read_only" and result["message"]
    _d, model = _page({"set_max_age_days": result})
    field = {f["name"]: f for f in _b(model, "SET-4")["inputs"]}["set_max_age_days"]
    assert field["fail_lines"] == ["⛔ 存檔寫入失敗：" + result["message"], logic.TEXT_KEEP_INPUT]
    assert field["value_text"] == "21" and field["saved_lines"] == []


def test_存檔失敗_403_當下讀設定被冷卻擋下_失敗框掛在塊上_不印上面這一欄(env):
    S.save_setting_for_page("set_max_age_days", "14", "int", [])
    env.fail_next("append_rows", PermissionError(f"no permission on {SHEET}"), title="user_setting_log")
    result = _save(env, "set_max_age_days", "21", "int")
    _d, model = _page({"set_max_age_days": result})
    set4 = _b(model, "SET-4")
    assert set4["inputs"] == []
    assert set4["orphan_fail_lines"] == [[
        "⛔ 存檔寫入失敗：" + result["message"], live.MASKED_NOTE,
        "服務帳戶可能只有檢視權限，需要編輯者"]]                          # 403：根本沒寫，不印「可能其實已寫入」


def test_存檔失敗_403_冷卻過後_失敗框四行加遮蔽註記_輸入留著_SET3不變(env):
    S.save_setting_for_page("set_max_age_days", "14", "int", [])
    env.fail_next("append_rows", PermissionError(f"no permission on {SHEET}"), title="user_setting_log")
    result = _save(env, "set_max_age_days", "21", "int")
    assert result["status"] == "failed" and SHEET not in result["message"]
    SB.reset_all()                                                   # 冷卻結束（60 秒後）再開頁
    _d, model = _page({"set_max_age_days": result})
    field = {f["name"]: f for f in _b(model, "SET-4")["inputs"]}["set_max_age_days"]
    assert field["fail_lines"] == [
        "⛔ 存檔寫入失敗：" + result["message"], live.MASKED_NOTE, logic.TEXT_KEEP_INPUT,
        "服務帳戶可能只有檢視權限，需要編輯者"]
    assert field["value_text"] == "21" and field["saved_lines"] == []
    row = [r for r in _b(model, "SET-3")["_rows"] if r["_key"] == "set_max_age_days"][0]
    assert row["value_text"] == "14"


def test_存檔失敗_404_提示寫出服務帳戶信箱(env):
    class SpreadsheetNotFound(Exception):
        pass
    env.fail_next("open_by_key", SpreadsheetNotFound("not found"), times=4)
    result = _save(env, "set_max_age_days", "21", "int")
    lines = live._save_fail_lines(result, MASK)
    assert lines[-1] == f"請確認試算表 ID，以及已分享給服務帳戶 {EMAIL}"


def test_存檔_冷卻中_失敗框寫冷卻原文_不印可能已寫入(env):
    env.fail_next("open_by_key", Exception("APIError: [429]: Quota exceeded"), times=4)
    with pytest.raises(S.SettingsSheetError):
        S.load_user_settings([])
    result = _save(env, "set_max_age_days", "21", "int")
    assert result["status"] == "failed" and result["code"] == "cooling"
    lines = live._save_fail_lines(result, MASK)
    assert lines[0].startswith("⛔ 存檔寫入失敗：設定試算表暫停重試")
    assert live.TEXT_SAVE_MAYBE_WRITTEN not in lines


def test_存檔_一般失敗才印可能已寫入(env):
    S.save_setting_for_page("set_max_age_days", "14", "int", [])      # 先有標頭列
    env.fail_next("append_rows", ConnectionError("reset by peer"), title="user_setting_log", delivered=True)
    result = _save(env, "set_max_age_days", "21", "int")
    assert result["status"] == "failed" and result["code"] == "api" and result["http_status"] is None
    assert live._save_fail_lines(result, MASK) == [
        "⛔ 存檔寫入失敗：" + result["message"], logic.TEXT_KEEP_INPUT, live.TEXT_SAVE_MAYBE_WRITTEN]
    assert env.data("user_setting_log")[-1][:2] == ["set_max_age_days", "21"]      # 真的可能已寫入


@pytest.mark.parametrize("code, status, hint", [
    ("not_configured", None, None), ("no_service_account", None, None),
    ("header_mismatch", None, None), ("cooling", None, None),
    ("api", 404, None), ("api", 403, None),
    ("api", None, "服務帳戶可能只有檢視權限，需要編輯者"), ("api", None, "請確認試算表 ID，以及已分享給服務帳戶 `x`"),
])
def test_存檔_根本沒寫的失敗不印可能已寫入(code, status, hint):
    result = {"status": "failed", "message": "m", "code": code, "http_status": status, "hint": hint}
    assert live.TEXT_SAVE_MAYBE_WRITTEN not in live._save_fail_lines(result, MASK)


def test_存檔_型別不符_不存_欄位下方型別說明(env):
    S.save_setting_for_page("set_max_age_days", "14", "int", [])
    result = _save(env, "set_max_age_days", "ninety", "int")
    assert result["status"] == "kind_mismatch"
    _d, model = _page({"set_max_age_days": result})
    field = {f["name"]: f for f in _b(model, "SET-4")["inputs"]}["set_max_age_days"]
    assert field["hint_lines"] and field["hint_lines"][0].startswith("型別說明：") and field["fail_lines"] == []
    assert field["value_text"] == "ninety" and field["saved_lines"] == []
    row = [r for r in _b(model, "SET-3")["_rows"] if r["_key"] == "set_max_age_days"][0]
    assert row["value_text"] == "14"                                                  # SET-3 不變
    assert len(env.data("user_setting_log")) == 2                                     # 沒有多寫


def test_存檔_要寫的只有被改的那幾鍵_清空為None():
    inputs = [{"name": "a", "_value": "1", "_kind": "int"}, {"name": "b", "_value": None, "_kind": "int"},
              {"name": "c", "_value": "3", "_kind": "int"}]
    got = live.changed_settings(inputs, {"a": "1", "b": "  ", "c": ""})
    assert got == [("c", None, "int")]


# ═══════════════════════ 重新取數（★8） ═══════════════════════


def test_重新取數按鈕_各狀態停用原因(env, monkeypatch):
    notes = source.load_live()["notes"]
    assert live.refetch_button(None, notes)["disabled_reason"] == "尚未選定來源層級"
    # ~~淨值也是「尚未接上」~~ → 2026-10-09 淨值層接上（客戶裁示 Q2～Q4）。
    for tier in ("配息", "其他"):
        assert live.refetch_button(tier, notes)["disabled_reason"] == "這一層級的取數尚未接上"
    assert live.refetch_button("市場指標", notes)["_enabled"] is True
    assert live.refetch_button("淨值", notes)["_enabled"] is True
    cool = dict(notes, source_cooldowns=[{"source": "query1.finance.yahoo.com", "remaining_sec": 41.2},
                                         {"source": "b", "remaining_sec": 3}])
    assert live.refetch_button("市場指標", cool)["disabled_reason"] == \
        "來源冷卻中：query1.finance.yahoo.com，約剩 42 秒，另有 1 個來源冷卻中"
    running = live.refetch_button("市場指標", notes, running=True)
    assert running["_enabled"] is False and running["disabled_reason"] == "取數中：市場指標"


def test_來源冷卻文案與mkt已核准的逐字相同():
    from ui_v2.mkt import live as mkt_live
    for cds in ([], [{"source": "a", "remaining_sec": 5.1}],
                [{"source": "a", "remaining_sec": 5.1}, {"source": "b", "remaining_sec": 80}]):
        assert live.cooldown_reason(cds) == mkt_live.cooldown_reason(cds)


def _lines(result):
    return [n["text"] for n in live.refetch_result_lines(result, MASK)]


def test_取數成功_結果行(env, monkeypatch):
    _stub_fetch(monkeypatch, _vix())
    result = source.refetch("市場指標")
    assert _lines(result) == ["取數完成：市場指標，取回 2 列；結果記在取數紀錄（層 4）"]
    assert "error" not in str(result) or KEY not in str(result)


def test_取數回空_結果行(env, monkeypatch):
    _stub_fetch(monkeypatch, pd.Series([], dtype=float), None)
    result = source.refetch("市場指標")
    assert _lines(result) == ["取數完成：市場指標，回應為空"]
    log = _rt().load_fetch_log()["rows"][-1]
    assert log["outcome"] == "ok" and log["row_count"] == 0


def test_取數失敗_遮蔽後與fetch_log_message逐字相同_畫面同一份(env, monkeypatch):
    _stub_fetch(monkeypatch, None, f"HTTPSConnectionPool: /chart?api_key={KEY} refused")
    result = source.refetch("市場指標")
    lines = _lines(result)
    stored = _rt().load_fetch_log()["rows"][-1]["message"]
    assert lines == ["⛔ 取數失敗：" + stored, live.MASKED_NOTE]                      # `44` SET-5 判準
    assert KEY not in "".join(lines) and MASK in stored
    _d, model = _page()
    set2 = {r["_tier"]: r for r in _b(model, "SET-2")["_rows"]}["市場指標"]
    assert set2["message_text"] == stored and set2["message_note_lines"] == [live.MASKED_NOTE]
    row6 = _b(model, "SET-6")["_rows"][0]
    assert row6["cells"][5] == stored and row6["cell_notes"] == {5: [live.MASKED_NOTE]}  # BL-0250 批次 3-A（`DEC-2026-10-19-05`）：紀錄編號欄只在進階診斷，訊息退到第 6 欄
    assert _b(model, "SET-0")["text"] == "失敗的來源層級：市場指標"


def test_部分失敗_寫表主鍵矛盾_失敗行照fetch_log(env, monkeypatch):
    _stub_fetch(monkeypatch, _vix())
    source.refetch("市場指標")
    _stub_fetch(monkeypatch, _vix(values=(99.0, 18.5)))
    result = source.refetch("市場指標")
    stored = _rt().load_fetch_log()["rows"][-1]["message"]
    assert result["log_message"] == stored and "主鍵矛盾 1 筆" in stored
    assert _lines(result) == ["⛔ 取數失敗：" + stored]


# ~~test_寫表失敗_取數紀錄寫入失敗並列／test_取數紀錄寫不進去_成功行不說結果記在取數紀錄（stage 參數化）／
#   test_開始紀錄寫不進去_真的取數成功時_成功行只印前半／test_開始紀錄寫不進去_仍顯示取數結果並列寫入失敗~~
# → 2026-10-26 客戶裁示第 6 節（Google Sheet 零寫入；有意識的行為變更，不是漏刪）：取數紀錄改記在本次工作階段，
#   「取數紀錄寫入失敗」與「成功行只印前半」不可能發生（`live.TEXT_DONE_NOT_LOGGED`／`TEXT_LOG_WRITE_FAILED` 已移除）。
#   改守：試算表寫入會失敗時，重新取數照常完成、結果記在取數紀錄、試算表零寫入。
def test_試算表寫入會失敗_重新取數照常完成_試算表零寫入(env, monkeypatch):
    _stub_fetch(monkeypatch, _vix())
    env.fail_next("append_rows", ConnectionError(f"reset by peer {SHEET}"), title="market_indicator", times=4)
    env.fail_next("append_rows", ConnectionError("boom"), title="fetch_log_open", times=4)
    result = source.refetch("市場指標")
    assert result["stage"] == "done" and result["message"] is None and result["ok"] is True
    assert _lines(result) == ["取數完成：市場指標，取回 2 列；結果記在取數紀錄（層 4）"]
    assert env.writes() == [] and _rt().load_fetch_log()["rows"][-1]["outcome"] == "ok"


def test_結果行不再有取數紀錄寫入失敗這一態():
    assert not hasattr(live, "TEXT_DONE_NOT_LOGGED") and not hasattr(live, "TEXT_LOG_WRITE_FAILED")
    result = {"tier": "市場指標", "fetched": 3, "log_message": None, "masked_errors": {}, "empty": {},
              "stage": "done", "message": None, "ok": True}
    assert [n["text"] for n in live.refetch_result_lines(result, MASK)] == [
        "取數完成：市場指標，取回 3 列；結果記在取數紀錄（層 4）"]


def test_重新取數後_SET1_SET2_SET6標本次工作階段來源_試算表零寫入(env, monkeypatch):
    _stub_fetch(monkeypatch, _vix())
    _d, before = _page()
    assert live.TEXT_RUNTIME_SOURCE not in _strings(before)
    source.refetch("市場指標")
    data, model = _page()
    assert data["notes"]["runtime"] == {"fetch_log": True, "market_indicator": True, "conflicts": 0}
    for code in ("SET-1", "SET-2", "SET-6"):
        assert live.TEXT_RUNTIME_SOURCE in _b(model, code)["detail_lines"], code
    assert [r["indicator_key"] for r in data["dataset"]["market_indicator"]] == ["vol_index", "vol_index"]
    assert env.writes() == []


# ~~test_讀試算表取數紀錄失敗_有本次工作階段紀錄時優先用它（斷言 errors 裡沒有 fetch_log）~~
# → 2026-10-26 獨立稽核必修 1（有意識的行為變更，不是漏刪）：試算表讀取錯誤照留、照既有方式顯示；本次資料照併，標來源換句。
def test_讀試算表取數紀錄失敗_錯誤照留_本次紀錄照併_標來源寫試算表讀取失敗(env, monkeypatch):
    _stub_fetch(monkeypatch, _vix())
    source.refetch("市場指標")

    def broken(values):
        raise S.SettingsSheetError("讀不到", code="api")
    monkeypatch.setattr(source.settings_store, "load_fetch_log", broken)
    data, model = _page()
    assert data["dataset"]["errors"]["fetch_log"] == "讀不到"
    assert [r["outcome"] for r in data["dataset"]["fetch_log"]] == ["ok"]
    assert _b(model, "SET-6")["placeholder"]                             # 照既有讀取失敗呈現
    for code in ("SET-2", "SET-6"):
        lines = _b(model, code)["detail_lines"]
        assert live.TEXT_RUNTIME_SOURCE_SHEET_FAILED in lines and live.TEXT_RUNTIME_SOURCE not in lines, code


def test_本次市場指標與試算表同主鍵不同值_不覆蓋_計入主鍵矛盾(env, monkeypatch):
    """2026-10-26 獨立稽核必修 2：讀取端沿用 `merge_market_indicator` 的規則，留試算表值、本次那列不採用。"""
    from _fake_settings_sheet import FakeWorksheet
    head = [n for n, _k, _nl in R.MARKET_INDICATOR_SPEC]
    env.tabs["market_indicator"] = FakeWorksheet(env, "market_indicator", [
        head, ["vol_index", "2026-09-22", "2026-09-22", "16", "index", "市場指標", "FALSE",
               "2026-09-24T06:00:00Z"]])
    _stub_fetch(monkeypatch, _vix())                                    # 本次 09-22＝17.0、09-23＝18.5
    source.refetch("市場指標")
    R.clear_cache()
    data, model = _page()
    rows = {(r["obs_date"]): r["value_num"] for r in data["dataset"]["market_indicator"]}
    assert rows == {"2026-09-22": 16.0, "2026-09-23": 18.5}              # 矛盾那筆留試算表值
    assert data["notes"]["runtime"]["conflicts"] == 1
    assert data["notes"]["structure"]["market_indicator"]["conflicts"] == 1
    assert live.TEXT_PK_CONFLICT.format(n=1) in _strings(model)
    assert env.writes() == []


def test_未接上的層級_source直接拒絕():
    # ~~source.refetch("淨值")~~ → 2026-10-09 淨值層接上，改以仍未接上的兩層驗（有意識的更正，不是漏刪）。
    for tier in ("配息", "其他"):
        with pytest.raises(ValueError):
            source.refetch(tier)


def test_source交出去的東西沒有未遮蔽的原文(env, monkeypatch):
    _stub_fetch(monkeypatch, None, f"api_key={KEY}")
    result = source.refetch("市場指標")
    assert KEY not in repr(result)
    assert set(result) == {"tier", "fetched", "log_message", "masked_errors", "empty", "stage", "message", "ok"}


# ═══════════════════════ 其他守衛 ═══════════════════════


def _full_word_list():
    """與既有原始碼禁詞守衛同一份完整字表（tests/ui_v2/test_set_logic.py::_source_forbidden_words，
    含「建議」「目標價」），另加客戶點名的八個詞。「一鍵」只在按鈕標籤禁（`44` 1.1），
    SET-4 的 `44` 逐字「一鍵一個輸入欄」不是禁詞 —— 故按鈕標籤另掃含「一鍵」的完整按鈕禁詞。"""
    import test_set_logic as guard
    return tuple(dict.fromkeys(guard._source_forbidden_words()
                               + ("最佳", "推薦", "最適", "買進", "賣出", "加碼", "減碼")))


def _live_models(env, monkeypatch):
    """正式模式各狀態的整頁模型（含存檔結果、取數結果行）。"""
    out = []
    _stub_fetch(monkeypatch, _vix())
    source.refetch("市場指標")
    S.save_setting_for_page("mkt_window_days", "90", "int", [])
    out.append(_page()[1])
    _stub_fetch(monkeypatch, None, f"api_key={KEY} refused")
    source.refetch("市場指標")
    results = {"set_max_age_days": {**source.save_setting("set_max_age_days", "x", "int"), "attempted": "x"},
               "alo_basis": {**source.save_setting("alo_basis", "cost", "list"), "attempted": "cost"}}
    out.append(_page(results)[1])
    env.cfg.pop("SETTINGS_SHEET_ID")
    R.clear_cache()
    out.append(_page()[1])
    return out


def test_正式模式整頁畫面字串零禁詞_完整字表(env, monkeypatch):
    words = _full_word_list()
    assert "建議" in words and "目標價" in words and len(words) >= 20
    models = _live_models(env, monkeypatch)
    strings = [s for m in models for s in logic.collect_ui_strings(m)]
    notes = source.load_live()["notes"]
    for tier in (None,) + logic.TIERS:
        strings += logic.collect_ui_strings(live.refetch_button(tier, notes))
    for result in ({"tier": "市場指標", "fetched": 2, "stage": "done"},
                   {"tier": "市場指標", "fetched": 0, "empty": {"vol_index": "x"}, "stage": "done"},
                   {"tier": "市場指標", "fetched": 2, "stage": "fetch_log", "message": "m"}):
        strings += [n["text"] for n in live.refetch_result_lines(result, MASK)]
    strings += [v for k, v in vars(live).items() if k.startswith("TEXT_") and isinstance(v, str)]
    assert len(strings) >= 500
    hits = [(w, s) for s in strings for w in words if w in s]
    assert hits == []
    for button in (b for m in models for b in logic.collect_buttons(m)):
        assert not any(w in button["label"] for w in logic.FORBIDDEN_BUTTON_WORDS), button


def test_禁詞掃描本身會咬_負控():
    words = _full_word_list()
    assert {w for w in words if w in "這裡有建議與目標價，最佳加碼"} == {"目標價", "建議", "最佳", "加碼"}


def test_不帶任何正式模式鍵的模型_logic照舊_fixture模式不受影響():
    for name in fixtures.ALL_SCENARIO_NAMES:
        model = logic.build_page_model(fixtures.scenario(name))
        for key in ("head_lines", "top_lines", "live_lines", "note_lines", "saved_lines", "cell_notes"):
            assert not any(key in node for node in logic._walk(model)), (name, key)


# ═══════════════════════ 2026-09-26 回修：同一秒平手（SET-GAP-同秒平手） ═══════════════════════

def _log(log_id, outcome, finished, started="2026-09-26T03:00:00Z", row_count=None, message=None):
    return {"log_id": log_id, "source_tier": "市場指標", "started_at": started, "finished_at": finished,
            "outcome": outcome, "row_count": row_count if outcome == "ok" else None,
            "message": message if outcome == "failed" else None}


@pytest.mark.parametrize("order", [0, 1])
def test_同一秒平手_失敗優先於成功_不論先後(order):
    ok = _log("a", "ok", "2026-09-26T03:00:05Z", row_count=2)
    bad = _log("b", "failed", "2026-09-26T03:00:01Z", message="boom")
    logs = [ok, bad] if order == 0 else [bad, ok]
    assert logic.latest_per_tier(logs)["市場指標"]["log_id"] == "b"


@pytest.mark.parametrize("order", [0, 1])
def test_同一秒平手_同狀態比結束時間_None視為最新(order):
    early = _log("a", "failed", "2026-09-26T03:00:01Z", message="x")
    late = _log("b", "failed", "2026-09-26T03:00:09Z", message="y")
    open_ = _log("c", "failed", None, message="取數沒有結束紀錄")
    pair = [early, late] if order == 0 else [late, early]
    assert logic.latest_per_tier(pair)["市場指標"]["log_id"] == "b"
    trio = pair + [open_] if order == 0 else [open_] + pair
    assert logic.latest_per_tier(trio)["市場指標"]["log_id"] == "c"


def test_不同秒照舊取較晚開始的():
    old_bad = _log("a", "failed", "2026-09-26T03:00:01Z", message="x")
    new_ok = _log("b", "ok", "2026-09-26T03:00:09Z", started="2026-09-26T03:00:02Z", row_count=1)
    assert logic.latest_per_tier([old_bad, new_ok])["市場指標"]["log_id"] == "b"


def test_同一秒平手_燈照失敗那一筆轉紅():
    dataset = fixtures.scenario("ok")
    dataset["fetch_log"] = [_log("a", "ok", "2026-09-22T03:00:05Z", started="2026-09-22T03:00:00Z", row_count=2),
                            _log("b", "failed", "2026-09-22T03:00:01Z", started="2026-09-22T03:00:00Z",
                                 message="boom")]
    model = logic.build_page_model(dataset)
    assert _b(model, "SET-0")["text"] == "失敗的來源層級：市場指標"


# ═══════════════════════ 2026-09-26 客戶裁示：alo_basis 定為 list（枚舉：成本／市值） ═══════════════════════


def _field(model, key):
    return {f["name"]: f for f in _b(model, "SET-4")["inputs"]}[key]


def test_alo_basis_正式模式型別為list_單行輸入欄(env):
    _d, model = _page()
    field = _field(model, "alo_basis")
    assert field["_kind"] == "list" and field["_multiline"] is False and field["label"] == "計算基礎"  # BL-0250 批次 1（`DEC-2026-10-19-04`）：標籤改中文設定名
    row = [r for r in _b(model, "SET-3")["_rows"] if r["_key"] == "alo_basis"][0]
    assert row["kind_text"] == "清單"  # BL-0250 批次 3-A（`DEC-2026-10-19-05`）：資料型態寫中文


@pytest.mark.parametrize("value", ["成本", "市值"])
def test_alo_basis_兩個可選值照存_讀回照印(env, value):
    result = _save(env, "alo_basis", value, "list")
    assert result["status"] == "saved" and result["row"]["setting_value"] == value
    _d, model = _page({"alo_basis": result})
    assert _field(model, "alo_basis")["saved_lines"] == [live.TEXT_SAVED]
    row = [r for r in _b(model, "SET-3")["_rows"] if r["_key"] == "alo_basis"][0]
    assert row["value_text"] == value.strip() and row["raw_text"] == ""


@pytest.mark.parametrize("value", ["cost", "mv", '["成本"]', "成本、市值", "成 本", "市值 成本", " 市值", "成本\n"])
def test_alo_basis_其他值一律型別不符_不寫_畫可選值說明(env, value):
    result = _save(env, "alo_basis", value, "list")
    assert result["status"] == "kind_mismatch"
    assert "user_setting_log" not in env.tabs
    _d, model = _page({"alo_basis": result})
    assert _field(model, "alo_basis")["hint_lines"] == [
        "型別說明：這個鍵的 value_kind 是 list，可選值：成本、市值。" + logic.TEXT_NOT_SAVED]
    assert "要輸入其中之一" not in _strings(model)


def test_alo_basis_試算表上已存的舊值不在可選值內_SET3照印型別不符(env):
    from _fake_settings_sheet import FakeWorksheet
    head = [n for n, _k, _nl in R.USER_SETTING_SPEC]
    env.tabs["user_setting_log"] = FakeWorksheet(env, "user_setting_log", [
        head, ["alo_basis", "cost", "list", "2026-09-20T00:00:00Z"]])
    _d, model = _page()
    row = [r for r in _b(model, "SET-3")["_rows"] if r["_key"] == "alo_basis"][0]
    assert row["value_text"] == logic.TEXT_NA_BAD_KIND and row["raw_text"] == "原始字面值：cost"


def test_示範模式_alo_basis仍放空_畫面不變():
    model = logic.build_page_model(fixtures.scenario("ok"))
    row = [r for r in _b(model, "SET-3")["_rows"] if r["_key"] == "alo_basis"][0]
    assert row["kind_text"] == "⬜" and row["value_text"] == "cost"
    assert dict(fixtures.SPEC_SETTING_KEYS)["alo_basis"] is None


def test_正式模式不再有型別未定的鍵():
    from ui_v2.set import spec
    kinds = dict(spec.dataset_spec(live=True)["setting_keys"])
    assert None not in kinds.values() and kinds["alo_basis"] == "list"



def test_存檔_比對原值不strip_前後帶空白算改過_只有空白算清除():
    inputs = [{"name": "a", "_value": "1", "_kind": "int"}, {"name": "b", "_value": "2", "_kind": "int"},
              {"name": "c", "_value": "3", "_kind": "int"}, {"name": "d", "_value": "4", "_kind": "int"}]
    got = live.changed_settings(inputs, {"a": " 1 \n", "b": "\t3 ", "c": "   ", "d": "4"})
    assert got == [("a", " 1 \n", "int"), ("b", "\t3 ", "int"), ("c", None, "int")]


def test_存檔_前後帶空白_型別不符不存_型別說明照既有模板(env):
    S.save_setting_for_page("set_max_age_days", "14", "int", [])
    result = _save(env, "set_max_age_days", " 30 ", "int")
    assert result["status"] == "kind_mismatch"
    assert env.data("user_setting_log")[-1][:2] == ["set_max_age_days", "14"]      # 沒有多寫
    _d, model = _page({"set_max_age_days": result})
    field = _field(model, "set_max_age_days")
    assert field["value_text"] == " 30 "                                          # 輸入欄內容逐字留著
    assert field["hint_lines"] == [
        f"型別說明：這個鍵的 value_kind 是 int，{logic.KIND_HINTS['int']}。{logic.TEXT_NOT_SAVED}"]


def test_超長整數_從頁面存檔路徑_不寫_畫型別說明_頁面不崩(env):
    S.save_setting_for_page("set_max_age_days", "14", "int", [])
    value = "1" * 4301
    result = _save(env, "set_max_age_days", value, "int")
    assert result["status"] == "kind_mismatch"
    assert env.data("user_setting_log")[-1][:2] == ["set_max_age_days", "14"]
    _d, model = _page({"set_max_age_days": result})
    assert _field(model, "set_max_age_days")["hint_lines"][0].startswith("型別說明：")
    assert _b(model, "SET-1")["_limit_state"] == "ok"


def test_超長整數_試算表裡已經有_正式模式整頁不崩(env):
    from _fake_settings_sheet import FakeWorksheet
    head = [n for n, _k, _nl in R.USER_SETTING_SPEC]
    env.tabs["user_setting_log"] = FakeWorksheet(env, "user_setting_log", [
        head, ["set_max_age_days", "1" * 4301, "int", "2026-09-20T00:00:00Z"]])
    _d, model = _page()
    assert _b(model, "SET-1")["_limit_state"] == "bad"
    row = [r for r in _b(model, "SET-3")["_rows"] if r["_key"] == "set_max_age_days"][0]
    assert row["value_text"] == logic.TEXT_NA_BAD_KIND


# ═══════════════════════ 淨值層重新取數（客戶 2026-10-09 裁示 Q1～Q4；53 §7） ═══════════════════════

from datetime import datetime  # noqa: E402

from services.v2_tables import nav_dividend as ND  # noqa: E402

_NAV_A, _NAV_B = "ZZNAVTESTA1", "ZZNAVTESTB2"


def _nav_series():
    s = pd.Series([10.0, 10.5], index=pd.to_datetime(["2026-09-23", "2026-09-24"]), dtype=float)
    s.attrs["fetched_at"] = "2026-09-25T06:00:00+00:00"
    return s


def _stub_nav(monkeypatch, by_code):
    """持倉＝`by_code` 的鍵（幣別 USD）；L1 `fetch_nav_with_error` 依代碼回 `(序列, 錯誤)`。不打網路。"""
    monkeypatch.setattr(S.alo_holdings, "load_alo_tables",
                        lambda values: {"holding": [{"fund_code": c, "ccy": "USD"} for c in by_code]})
    # 2026-10-13：淨值改走 A 鏈，替身換成 `fetch_nav_chain_with_error`（有意識的更正，不是漏刪）
    monkeypatch.setattr(ND, "fetch_nav_chain_with_error", lambda chain_code, full_key: by_code[chain_code])


def _clock(monkeypatch, text):
    monkeypatch.setattr(R, "_utcnow", lambda: datetime.fromisoformat(text.replace("Z", "+00:00")))


def test_淨值文案逐字_客戶2026_10_09核准():
    assert live.TEXT_PENDING_DIVIDEND == "配息尚未接取數來源；淨值即時取得"
    # ~~「set 頁」~~ → 「本頁」（BL-0250 批次 1，`DEC-2026-10-19-04`；有意識的更正，不是漏刪；其餘字一字未改）。
    assert live.TEXT_NAV_TIME_SCOPE == "這個時間是本頁最近一次重新取數淨值的時間，不是持倉頁畫面上那一份的時間"
    # ~~「市場指標取回的列存進設定試算表……除了記一筆取數紀錄，不寫入任何表」~~ → 2026-10-26 客戶裁示第 6 節
    # （Google Sheet 零寫入；有意識的更正，不是漏刪）：結果只留在本次工作階段。
    # ~~「市場總覽頁」~~ → 「市場與趨勢頁」（2026-10-27 BL-0478，`DEC-2026-10-27-02`，決策者：客戶；只換頁名；有意識的政策變更，不是漏刪）。
    assert live.TEXT_SET5_NOTE == ("目前市場指標與淨值可以重新取數。結果與取數紀錄只留在本次工作階段，不存入試算表；"
                                   "市場與趨勢頁不會因此重新整理；淨值只取持倉基金。")
    assert not hasattr(live, "TEXT_PENDING_NAV_DIVIDEND")      # 舊句不再有任何地方印


def test_淨值層_接線旗標_L2與source一致():
    assert "淨值" in S.WIRED_TIERS and "nav" not in S.PENDING_TABLES and S.PENDING_TABLES == ("dividend",)
    assert set(S.REFETCH_BY_TIER) == set(S.WIRED_TIERS)
    assert S.LOG_TIMED_TABLES == {"nav": "淨值"}


def test_淨值層_重新取數成功_結果行_SET1印本次時間與新句(env, monkeypatch):
    _stub_nav(monkeypatch, {_NAV_A: (_nav_series(), None), _NAV_B: (_nav_series(), None)})
    _clock(monkeypatch, "2026-09-25T02:00:00Z")
    result = source.refetch("淨值")
    assert _lines(result) == ["取數完成：淨值，取回 4 列；結果記在取數紀錄（層 4）"]
    monkeypatch.setattr(source, "_now_utc", lambda: "2026-09-26T04:00:00Z")
    _d, model = _page()
    nav = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}["淨值"]
    assert nav["at_text"] == "2026-09-25 10:00" and nav["days_text"] == "1"
    assert nav["note_lines"] == [live.TEXT_NAV_TIME_SCOPE] and nav["badges"] == []
    set2 = {r["_tier"]: r for r in _b(model, "SET-2")["_rows"]}["淨值"]
    assert set2["result_text"] == "取數完成" and set2["note_lines"] == []  # BL-0250 批次 3-A（`DEC-2026-10-19-05`）：結果欄不寫英文原值
    assert live.TEXT_REASON_KIND_PENDING not in nav["note_lines"]


def test_淨值層_ok之後再失敗_SET1仍顯示ok那筆時間_SET2顯示失敗(env, monkeypatch):
    _stub_nav(monkeypatch, {_NAV_A: (_nav_series(), None)})
    _clock(monkeypatch, "2026-09-25T02:00:00Z")
    source.refetch("淨值")
    _stub_nav(monkeypatch, {_NAV_A: (None, f"HTTP 503 /nav?api_key={KEY}")})
    _clock(monkeypatch, "2026-09-25T05:00:00Z")
    result = source.refetch("淨值")
    stored = _rt().load_fetch_log()["rows"][-1]["message"]
    assert _lines(result) == ["⛔ 取數失敗：" + stored, live.MASKED_NOTE]
    assert stored.startswith(f"{_NAV_A}: HTTP 503") and KEY not in stored and MASK in stored
    monkeypatch.setattr(source, "_now_utc", lambda: "2026-09-26T04:00:00Z")
    _d, model = _page()
    nav = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}["淨值"]
    assert nav["at_text"] == "2026-09-25 10:00"                      # ok 那筆；後來的失敗不覆蓋
    assert nav["note_lines"] == [live.TEXT_NAV_TIME_SCOPE]
    set2 = {r["_tier"]: r for r in _b(model, "SET-2")["_rows"]}["淨值"]
    assert set2["result_text"] == "⛔ 取數失敗" and set2["time_text"] == "2026-09-25 13:00"  # BL-0250 批次 3-A（`DEC-2026-10-19-05`）：真的取數失敗照寫取數失敗
    assert set2["message_text"] == stored
    assert _b(model, "SET-0")["text"] == "失敗的來源層級：淨值"


def test_淨值層_只有失敗紀錄_SET1為取數失敗_不是資料未備_不印尚未接上(env, monkeypatch):
    """客戶 2026-10-18 裁示 BL-0373（`DEC-2026-10-18-01`）：只有失敗紀錄的取數紀錄 ＝ 取數失敗（⛔），不判成資料未備。
    （舊名「…SET1為資料未備…」在寫下當時照的是 44 基底判讀；被推翻的是它的前提 —— 客戶已裁成因要分開。）"""
    _stub_nav(monkeypatch, {_NAV_A: (None, "HTTP 503 upstream")})
    source.refetch("淨值")
    _d, model = _page()
    nav = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}["淨值"]
    log = [r for r in _rt().load_fetch_log()["rows"] if r["source_tier"] == "淨值"][-1]
    assert log["outcome"] == "failed"
    assert nav["_failed"] is True and nav["at_text"] == f"⛔ 取數失敗：{log['message']}"
    assert [b["text"] for b in nav["badges"]] == ["取數失敗"]
    assert "資料未備" not in nav["at_text"] and nav["days_text"] == "⬜" and nav["compare_text"] == "⬜"
    assert nav["note_lines"] == []


def test_淨值層_fetch_log讀不到_SET1淨值列照讀取失敗_不說成資料未備(env):
    env.cfg.pop("SETTINGS_SHEET_ID")
    _d, model = _page()
    nav = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}["淨值"]
    assert nav["_failed"] is True and nav["at_text"] == "⛔ 尚未設定：試算表 ID"  # BL-0250 批次 1（`DEC-2026-10-19-04`）
    assert nav["badges"] == [] and nav["note_lines"] == []


def test_淨值層_持倉為空_結果行回應為空_fetch_log記ok_0列(env, monkeypatch):
    _stub_nav(monkeypatch, {})
    result = source.refetch("淨值")
    assert _lines(result) == ["取數完成：淨值，回應為空"]
    log = _rt().load_fetch_log()["rows"][-1]
    assert log["source_tier"] == "淨值" and log["outcome"] == "ok" and log["row_count"] == 0


def test_淨值層_來源冷卻清單只屬市場指標_淨值不印冷卻原因(env):
    notes = source.load_live()["notes"]
    cool = dict(notes, source_cooldowns=[{"source": "query1.finance.yahoo.com", "remaining_sec": 41.2}])
    assert live.refetch_button("淨值", cool)["_enabled"] is True
    assert live.refetch_button("市場指標", cool)["disabled_reason"].startswith("來源冷卻中：")


def test_淨值層_設定試算表冷卻照樣停用(env):
    notes = dict(source.load_live()["notes"], gate={"state": "cooling", "remaining_sec": 12})
    assert live.refetch_button("淨值", notes)["disabled_reason"] == "設定試算表暫停重試，約剩 12 秒"


def test_淨值層_source交出去的東西沒有未遮蔽的原文(env, monkeypatch):
    _stub_nav(monkeypatch, {_NAV_A: (None, f"api_key={KEY}")})
    result = source.refetch("淨值")
    assert KEY not in repr(result)
    assert set(result) == {"tier", "fetched", "log_message", "masked_errors", "empty", "stage", "message", "ok"}


# ── 2026-10-09 稽核回修（紅隊 S-2、測試缺口） ──


def _nav_log(started, outcome="ok", row_count=1, tier="淨值"):
    return {"log_id": started, "source_tier": tier, "started_at": started, "finished_at": started,
            "outcome": outcome, "row_count": row_count if outcome == "ok" else None,
            "message": None if outcome == "ok" else "x"}


def test_淨值時間_兩筆ok取較新_0列的ok與失敗都不算():
    logs = [_nav_log("2026-09-25T01:00:00Z", row_count=3), _nav_log("2026-09-25T05:00:00Z", row_count=2),
            _nav_log("2026-09-25T06:00:00Z", row_count=0), _nav_log("2026-09-25T07:00:00Z", outcome="failed"),
            _nav_log("2026-09-25T08:00:00Z", row_count=9, tier="市場指標")]
    assert logic.latest_ok_started_at(logs, "淨值") == "2026-09-25T05:00:00Z"
    assert logic.latest_ok_started_at(logs[2:4], "淨值") is None


def test_淨值層_持倉為空的ok_SET1不印時間也不印新句(env, monkeypatch):
    _stub_nav(monkeypatch, {})
    source.refetch("淨值")
    assert _rt().load_fetch_log()["rows"][-1]["row_count"] == 0
    _d, model = _page()
    nav = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}["淨值"]
    assert nav["at_text"] == "⬜" and nav["badges"][0]["text"] == "資料未備" and nav["note_lines"] == []


def test_淨值層_先有列的ok_後來0列的ok_SET1保留有列那筆時間(env, monkeypatch):
    _stub_nav(monkeypatch, {_NAV_A: (_nav_series(), None)})
    _clock(monkeypatch, "2026-09-25T02:00:00Z")
    source.refetch("淨值")
    _stub_nav(monkeypatch, {})
    _clock(monkeypatch, "2026-09-25T05:00:00Z")
    source.refetch("淨值")
    monkeypatch.setattr(source, "_now_utc", lambda: "2026-09-26T04:00:00Z")
    _d, model = _page()
    nav = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}["淨值"]
    assert nav["at_text"] == "2026-09-25 10:00" and nav["note_lines"] == [live.TEXT_NAV_TIME_SCOPE]


# ── 2026-10-09 客戶裁示 M-1 採 A：走真的 L1 `fetch_nav`，只換掉它往外的兩個出口 ──

from repositories.fund import nav_metrics as NM  # noqa: E402


class _HtmlResp:
    status_code = 200

    def __init__(self, text):
        self.text = text


def _nav_page(n=12):
    rows = "".join(f"<tr><td>2026/09/{i + 1:02d}</td><td>{10 + i * 0.1:.2f}</td></tr>" for i in range(n))
    return f"<html><body><table>{rows}</table></body></html>"


def _l1(monkeypatch, live_ok=(), cached=(), holding=None, secret=""):
    """真的 L1 `fetch_nav`：代碼在 `live_ok` → 即時網址回一頁 12 筆；否則即時全敗（原文帶 `secret`）。
    代碼在 `cached` → 預存檔回一份舊序列（`cache_updated_at` 2026-09-20）；否則預存檔無。不打網路。"""
    codes = list(holding if holding is not None else dict.fromkeys(list(live_ok) + list(cached)))
    monkeypatch.setattr(S.alo_holdings, "load_alo_tables",
                        lambda values: {"holding": [{"fund_code": c, "ccy": "USD"} for c in codes]})

    def fake_url(url, *a, **k):
        if any(f"a={c}" in url for c in live_ok):
            return _HtmlResp(_nav_page())
        if secret:
            raise ConnectionError(f"proxy {secret} refused")
        return None

    def fake_cache(code):
        if code not in cached:
            return None
        # ~~2 筆~~ → 2026-10-13（有意識的更正，不是漏刪）：A 鏈 legacy 最終備援只採用 ≥10 筆的序列
        # （真的 `_src_cache_files` 也擋掉不足 10 筆的預存檔），2 筆的替身在 A 鏈下根本到不了 B 線。
        s = pd.Series([9.0 + i / 10 for i in range(12)],
                      index=pd.date_range("2026-09-08", periods=12, freq="D"), dtype=float)
        s.attrs.update(source=f"GitHubActions:cache/nav/{code}.json", cache_updated_at="2026-09-20T06:00:00+00:00")
        return s

    monkeypatch.setattr(NM, "fetch_url_with_retry", fake_url)
    monkeypatch.setattr(NM, "_src_cache_files", fake_cache)
    # 2026-10-13：淨值改走 A 鏈（有意識的更正，不是漏刪）。A 鏈其他來源一律換成回空的替身（不打網路），
    # 只留 legacy 最終備援的真 `fetch_nav`（上面兩個出口已換成替身）—— 本組測試守的就是那一支。
    import _a_chain_stub as H
    import repositories.fund.fund_orchestration as FO
    H.install(monkeypatch, {})
    monkeypatch.setattr(FO, "fetch_nav", NM.fetch_nav)
    NM.fetch_nav.cache_clear()


def _set1_nav(monkeypatch):
    monkeypatch.setattr(source, "_now_utc", lambda: "2026-09-26T04:00:00Z")
    return {r["_kind_label"]: r for r in _b(_page()[1], "SET-1")["_rows"]}["淨值"]


def test_M1_1_即時成功_記ok_SET1顯示該時間(env, monkeypatch):
    _l1(monkeypatch, live_ok=[_NAV_A])
    _clock(monkeypatch, "2026-09-25T02:00:00Z")
    result = source.refetch("淨值")
    assert _lines(result) == ["取數完成：淨值，取回 12 列；結果記在取數紀錄（層 4）"]
    nav = _set1_nav(monkeypatch)
    assert nav["at_text"] == "2026-09-25 10:00" and nav["note_lines"] == [live.TEXT_NAV_TIME_SCOPE]


def test_M1_2_即時失敗退回預存_舊值照交_本次failed含原文已遮蔽_SET1不前進(env, monkeypatch):
    _l1(monkeypatch, live_ok=[_NAV_A])
    _clock(monkeypatch, "2026-09-25T02:00:00Z")
    source.refetch("淨值")                                          # 先有一次真正成功
    _l1(monkeypatch, cached=[_NAV_A], secret=KEY)
    _clock(monkeypatch, "2026-09-25T05:00:00Z")
    out = S.refetch_nav([KEY], runtime=_rt())
    assert len(out["table"]["rows"]) == 12                           # 舊值照常交給呼叫端（hld 用的同一支；2026-10-13 替身 2→12 筆）
    assert out["table"]["provenance"][_NAV_A]["cache_fallback"] is True
    log = _rt().load_fetch_log()["rows"][-1]
    assert log["outcome"] == "failed" and log["row_count"] is None
    assert log["message"].startswith(f"{_NAV_A}: ") and "ConnectionError: proxy" in log["message"]
    assert KEY not in log["message"] and MASK in log["message"]
    assert log["message"] == out["persist"]["log_message"]
    nav = _set1_nav(monkeypatch)
    assert nav["at_text"] == "2026-09-25 10:00"                      # 停在上一次真正成功，不前進到 13:00


def test_M1_3_部分基金失敗_整筆failed_逐檔原文(env, monkeypatch):
    _l1(monkeypatch, live_ok=[_NAV_A], cached=[_NAV_B], holding=[_NAV_A, _NAV_B, "ZZNAVTESTC3"])
    S.refetch_nav([], runtime=_rt())
    log = _rt().load_fetch_log()["rows"][-1]
    assert log["outcome"] == "failed"
    msg = log["message"]
    assert f"{_NAV_A}: " not in msg                                  # 即時成功那一檔不列
    assert msg.startswith(f"{_NAV_B}: ")                             # 退回預存：即時網址失敗原文
    # ~~assert "\nZZNAVTESTC3: fetch_nav('ZZNAVTESTC3') 即時網址與預存檔皆失敗:" in msg~~
    # → 2026-10-13（有意識的更正，不是漏刪）：全敗原文改由 A 鏈逐頁型、逐來源列出；
    #   `fetch_nav` 自己的逐網址原文照樣在裡面（legacy 最終備援那一行）。
    assert "\nZZNAVTESTC3: A 鏈（auto_fetch_moneydj('ZZNAVTESTC3')）沒有取得淨值序列" in msg
    assert "fetch_nav('ZZNAVTESTC3') 即時網址與預存檔皆失敗:" in msg   # 全敗：L1 既有原文仍在


def test_M1_4_全部即時失敗_不產生假的最新成功時間(env, monkeypatch):
    _l1(monkeypatch, cached=[_NAV_A], holding=[_NAV_A, _NAV_B])     # A 退回預存、B 連預存都沒有
    _clock(monkeypatch, "2026-09-25T05:00:00Z")
    result = source.refetch("淨值")
    assert _lines(result)[0].startswith("⛔ 取數失敗：")
    assert [r["outcome"] for r in _rt().load_fetch_log()["rows"]] == ["failed"]
    nav = _set1_nav(monkeypatch)
    # 客戶 2026-10-18 裁示 BL-0373：只有失敗紀錄 ＝ 取數失敗（⛔），不是資料未備；照舊不產生假的最新成功時間。
    assert nav["_failed"] is True and nav["at_text"].startswith("⛔ 取數失敗：")
    assert [b["text"] for b in nav["badges"]] == ["取數失敗"] and nav["note_lines"] == []


def test_M1_5_兩檔以上即時全敗退回預存_整筆failed_每檔各一段原文_SET1不前進(env, monkeypatch):
    # 2026-10-09 紅隊：在 `refetch_nav` 的退回預存迴圈裡 `masked[...] = mask(prov["live_error"])` 之後加 `break`，
    # 既有 M1_1～M1_4 全綠（它們每次最多只有一檔退回預存）。本條守「每一檔各一段」，不是只守「整筆 failed」。
    _l1(monkeypatch, live_ok=[_NAV_A])
    _clock(monkeypatch, "2026-09-25T02:00:00Z")
    source.refetch("淨值")                                          # 先有一次真正成功
    _l1(monkeypatch, cached=[_NAV_A, _NAV_B], secret=KEY)           # 兩檔皆即時全敗、皆退回預存
    _clock(monkeypatch, "2026-09-25T05:00:00Z")
    out = S.refetch_nav([KEY], runtime=_rt())
    prov = out["table"]["provenance"]
    assert prov[_NAV_A]["cache_fallback"] is True and prov[_NAV_B]["cache_fallback"] is True
    assert len(out["table"]["rows"]) == 24                           # 兩檔舊值照常交給呼叫端（2026-10-13 替身 2→12 筆）
    log = _rt().load_fetch_log()["rows"][-1]
    assert log["outcome"] == "failed" and log["row_count"] is None
    msg = log["message"]
    assert msg == out["persist"]["log_message"]
    assert set(out["persist"]["masked_errors"]) == {_NAV_A, _NAV_B}
    assert msg.startswith(f"{_NAV_A}: ") and f"\n{_NAV_B}: " in msg  # 每一檔各一段
    for code in (_NAV_A, _NAV_B):
        seg = msg.split(f"{code}: ", 1)[1].split(f"\n{_NAV_B}: ", 1)[0]
        assert "ConnectionError: proxy" in seg and MASK in seg       # 各段都是該檔的即時原文，已遮蔽
    assert KEY not in msg
    nav = _set1_nav(monkeypatch)
    assert nav["at_text"] == "2026-09-25 10:00"                      # 停在上一次真正成功，不前進到 13:00


# ═══════════════════════ 客戶 2026-10-18 裁示（`DEC-2026-10-18-01`）：S1／S4／C1 的優先序、BL-0373 ═══════════════════════


def _reshaped_page():
    """`_page()` 再走正式模式的 `sections.set_reshape`（`plain`／`symbols` 只換字與符號，這幾條驗的是燈的判定與優先序）。"""
    from ui_v2 import sections

    data, model = _page()
    notes = data["notes"]
    sections.set_reshape(model, sheet_configured=live.sheet_configured(notes),
                         service_account_configured=live.service_account_configured(notes))
    return data, model


def test_S1_只缺設定試算表_第三句優先於由此衍生的讀取失敗(env):
    env.cfg.pop("SETTINGS_SHEET_ID")
    data, model = _reshaped_page()
    assert data["notes"]["service_account"]["configured"] is True
    light = _b(model, "SET-0")
    assert light["_tone"] == "灰" and light["text"] == "⬜ 無法判定：尚未設定設定試算表"


def test_C1_只缺服務帳戶_燈維持紅_取數失敗_不改成第三句(env):
    env.cfg.pop("google_service_account")
    data, model = _reshaped_page()
    assert data["notes"]["gate"]["state"] == "no_service_account"
    light = _b(model, "SET-0")
    assert light["_tone"] == "紅" and light["glyph"] == "⛔" and light["state_word"] == "狀態：取數失敗"
    # BL-0250 批次 1（`DEC-2026-10-19-04`）：一般畫面不印鍵名 `google_service_account`；C1 的 ⛔ 取數失敗語意照舊。
    assert light["text"] == "⛔ 取數失敗：" + R.NO_SERVICE_ACCOUNT_MESSAGE.replace("服務帳戶（google_service_account）", " Google 服務帳戶")
    assert "尚未設定設定試算表" not in light["text"]


def test_S1C1_兩者皆未設定_取保守紅燈_與只缺服務帳戶同一盞(env):
    """設定試算表與服務帳戶同時未設定：取數能力失敗不是由設定試算表未設定衍生的 → 維持 ⛔（總管指定的保守讀法）。"""
    env.cfg.pop("google_service_account")
    _d, only_sa = _reshaped_page()
    env.cfg.pop("SETTINGS_SHEET_ID")
    R.clear_cache()
    data, both = _reshaped_page()
    assert data["notes"]["gate"]["state"] == "not_configured"
    assert data["notes"]["service_account"] == {"configured": False, "message": R.NO_SERVICE_ACCOUNT_MESSAGE}
    keys = ("_tone", "_state", "glyph", "state_word", "text")
    assert {k: _b(both, "SET-0")[k] for k in keys} == {k: _b(only_sa, "SET-0")[k] for k in keys}
    assert _b(both, "SET-0")["_tone"] == "紅"


def test_S4_正式模式燈下說明行寫三個輸入_示範模式照舊兩個(env):
    _d, model = _page()
    lines = _b(model, "SET-0")["detail_lines"]
    assert live.TEXT_SET0_INPUTS in lines and live.TEXT_SET0_INPUTS_DEMO not in lines
    assert "設定試算表是否已設定" in live.TEXT_SET0_INPUTS
    demo = _b(logic.build_page_model(fixtures.scenario("ok")), "SET-0")["detail_lines"]
    assert live.TEXT_SET0_INPUTS_DEMO in demo and live.TEXT_SET0_INPUTS not in demo


def test_BL0373_淨值層_失敗之後又回空_最近一次是回空_照舊資料未備(env, monkeypatch):
    """取數回空（`ok` 且 0 列）不是取數失敗：最近一次是回空時照舊資料未備（實作組判讀，與 SET-2「最近一次」同一筆）。"""
    _stub_nav(monkeypatch, {_NAV_A: (None, "HTTP 503 upstream")})
    _clock(monkeypatch, "2026-09-25T02:00:00Z")
    source.refetch("淨值")
    _stub_nav(monkeypatch, {})
    _clock(monkeypatch, "2026-09-25T05:00:00Z")
    source.refetch("淨值")
    _d, model = _page()
    nav = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}["淨值"]
    assert nav["_failed"] is False and nav["at_text"] == "⬜" and nav["badges"][0]["text"] == "資料未備"


def test_BL0373_淨值層_先成功後失敗_時間照舊取成功那一次_不改判取數失敗(env, monkeypatch):
    _l1(monkeypatch, live_ok=[_NAV_A])
    _clock(monkeypatch, "2026-09-25T02:00:00Z")
    source.refetch("淨值")
    _stub_nav(monkeypatch, {_NAV_A: (None, "HTTP 503 upstream")})
    _clock(monkeypatch, "2026-09-25T05:00:00Z")
    source.refetch("淨值")
    _d, model = _page()
    nav = {r["_kind_label"]: r for r in _b(model, "SET-1")["_rows"]}["淨值"]
    assert nav["_failed"] is False and nav["at_text"] != "⬜" and not nav["at_text"].startswith("⛔")


# ───────── 新 B UI 第一階段唯讀下的休眠寫入路徑（2026-10-26） ─────────
@pytest.fixture(autouse=True)
def _dormant_write_path(monkeypatch):
    """本檔驗的是**休眠中的寫入路徑**（存檔怎麼寫、結果怎麼顯示、或以 L2 存檔佈置測試資料）。第一階段唯讀
    （客戶 2026-10-26 裁示第 7 節；`DEC-2026-10-25-04` J-6、2026-10-26 J-14 補記）下 `is_read_only()` 恆為 True、
    五頁正式模式不畫「存檔」與 `SET-4`；這裡把兩道開關同時打開再驗，**不是**宣稱 production 可寫。
    第一階段的真實行為（不畫、短路、零呼叫）見 `tests/ui_v2/test_readonly_write_surface_guard.py`。"""
    import pathlib as _pathlib
    import sys as _sys

    _sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parent))
    import _dormant_writes

    _dormant_writes.enable(monkeypatch)

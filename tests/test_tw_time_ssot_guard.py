# -*- coding: utf-8 -*-
"""P1 PR-5a-1：台北時間 SSOT。(1) `shared.tw_time` 與舊式內嵌寫法逐點等價；(2) ratchet：
repositories／services／infra／shared／app.py 不得再自建 +8 時區（只准 `shared/tw_time.py`）。
"""
from __future__ import annotations

import ast
import datetime as dt
from pathlib import Path

import pytest

from shared.tw_time import TAIPEI_TZ, taipei_date_of, taipei_now, taipei_today

ROOT = Path(__file__).resolve().parent.parent
SCOPE = ["repositories", "services", "infra", "shared", "core", "app.py"]
ALLOWED = {"shared/tw_time.py"}


def _legacy_today(now_utc: dt.datetime) -> dt.date:                 # 內嵌參考實作（舊寫法）
    return now_utc.astimezone(dt.timezone(dt.timedelta(hours=8))).date()


@pytest.mark.parametrize("iso", ["2026-01-01T15:59:59+00:00", "2026-01-01T16:00:00+00:00",
                                 "2026-02-28T16:00:00+00:00", "2024-02-28T16:00:00+00:00",
                                 "2026-12-31T23:59:59+00:00"])
def test_taipei_today_equals_legacy_across_day_boundary(iso):
    now = dt.datetime.fromisoformat(iso)
    assert taipei_today(now) == _legacy_today(now) == taipei_date_of(now)


def test_taipei_now_rejects_naive_and_defaults_to_aware_plus8():
    with pytest.raises(ValueError):
        taipei_now(dt.datetime(2026, 1, 1))
    assert taipei_now().utcoffset() == dt.timedelta(hours=8)
    assert TAIPEI_TZ.utcoffset(None) == dt.timedelta(hours=8)


@pytest.mark.parametrize("bad", [None, "2026-01-01", dt.date(2026, 1, 1), dt.datetime(2026, 1, 1)])
def test_taipei_date_of_never_guesses(bad):
    assert taipei_date_of(bad) is None


_TZ_STRINGS = {"Asia/Taipei", "Asia/Taiwan", "Etc/GMT-8"}      # "ROC" 太常見（民國年等字樣），只在「當 tz 引數」時才判，見 _is_tz_arg
_TD_FIELDS = ("days", "seconds", "microseconds", "milliseconds", "minutes", "hours", "weeks")
_TD_SECONDS = {"days": 86400, "seconds": 1, "microseconds": 1e-6, "milliseconds": 1e-3,
               "minutes": 60, "hours": 3600, "weeks": 604800}


def _const_num(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        return n.value
    return None


def _td_seconds(call: ast.Call):
    """`timedelta(...)` 的常數總秒數；含位置參數／關鍵字；非常數 → None。"""
    total = 0.0
    for i, a in enumerate(call.args):
        v = _const_num(a)
        if v is None or i >= len(_TD_FIELDS):
            return None
        total += v * _TD_SECONDS[_TD_FIELDS[i]]
    for kw in call.keywords:
        v = _const_num(kw.value)
        if kw.arg not in _TD_SECONDS or v is None:
            return None
        total += v * _TD_SECONDS[kw.arg]
    return total


def _offending(src: str) -> list[int]:
    """偵測私建 UTC+8 的拼法：timedelta(hours=8／seconds=28800／minutes=480／位置參數…，含 `as td` 別名與
    `dt.timedelta`)、任何 "Asia/Taipei" 類時區字串（ZoneInfo(key=…)／pytz.timezone／tz_convert 皆中）。
    ⚠️ 已知限制（ratchet 不是萬能；不是安全邊界）：
    (1) 只看「常數總秒數 == 28800」→ 合法的 8 小時 TTL／視窗／班別長度也會被判中。遇到合法的 8 小時用途：
        把該檔相對路徑加進 `ALLOWED`（逐檔豁免，並在 PR 寫明理由）；不要為了過守衛而改寫成非常數運算式。
    (2) 仍漏網的拼法：屬性別名（`td = d.timedelta; td(hours=8)`——賦值右側是屬性而非裸名；直接 `d.timedelta(hours=8)`／`from … import timedelta as td` 有偵測）、
        運算式（`timedelta(hours=4*2)`／`seconds=3600*8`）、f-string 內插（`f"Asia/{x}"`）、
        變數（`H = 8; timedelta(hours=H)`）、`**{"hours": 8}` 展開、字串拼接（`"Asia/" + "Taipei"`）。
    (3) 不涵蓋 naive `date.today()`／`datetime.now()`（5b 範圍；**目前沒有機械守衛**）。
    (4) 範圍不含 `ui/`、`ui_v2`、`ui_v3`、scripts、tests、docs（ui_v2 另受 import 隔離守衛限制，不得 import shared）。"""
    tree = ast.parse(src)
    td_names = {"timedelta"}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "datetime":
            td_names |= {a.asname for a in n.names if a.name == "timedelta" and a.asname}
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Name) and n.value.id in td_names:
            td_names |= {t.id for t in n.targets if isinstance(t, ast.Name)}      # td = timedelta
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name in td_names and _td_seconds(n) == 28800:
                out.append(n.lineno)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in _TZ_STRINGS:
            out.append(n.lineno)
    for call in ast.walk(tree):                     # "ROC"：僅當作 ZoneInfo／pytz.timezone／tz= 的引數才判
        if isinstance(call, ast.Call) and _is_tz_call(call):
            for a in list(call.args[:1]) + [kw.value for kw in call.keywords if kw.arg in ("key", "tz", "zone")]:
                if isinstance(a, ast.Constant) and a.value == "ROC":
                    out.append(a.lineno)
    return out


def _is_tz_call(call: ast.Call) -> bool:
    f = call.func
    name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
    return name in {"ZoneInfo", "timezone", "tz_localize", "tz_convert", "gettz"} \
        or any(kw.arg == "tz" for kw in call.keywords)


def test_ratchet_no_private_utc8_in_non_ui_layers():
    bad = {}
    for scope in SCOPE:
        base = ROOT / scope
        files = [base] if base.is_file() else sorted(base.rglob("*.py")) if base.exists() else []
        for p in files:
            rel = p.relative_to(ROOT).as_posix()
            if rel in ALLOWED:
                continue
            hit = _offending(p.read_text(encoding="utf-8"))
            if hit:
                bad[rel] = hit
    assert not bad, f"請改用 shared.tw_time：{bad}"


@pytest.mark.parametrize("src", [
    "import datetime as d\nx = d.timezone(d.timedelta(hours=8))",                      # 原拼法
    "from datetime import timedelta\nx = timedelta(seconds=28800)",                    # seconds
    "from datetime import timedelta as td\nx = td(hours=8)",                           # 別名
    "from datetime import timedelta\ntd = timedelta\nx = td(minutes=480)",            # 賦值別名＋minutes
    "from datetime import timedelta\nx = timedelta(0, 28800)",                          # 位置參數(days, seconds)
    "from datetime import timedelta\nx = timedelta(0, 0, 0, 0, 0, 8)",                  # 位置參數 hours
    "from zoneinfo import ZoneInfo\nx = ZoneInfo('Asia/Taipei')",                       # 原拼法
    "from zoneinfo import ZoneInfo\nx = ZoneInfo(key='Asia/Taipei')",                   # key=
    "import pytz\nx = pytz.timezone('Asia/Taipei')",                                    # pytz
    "import pandas as pd\nx = pd.Timestamp.now().tz_localize('Asia/Taipei')",           # 字串直傳
])
def test_ratchet_negative_control_detects_every_spelling(src):
    """負向對照（突變）：每一種拼法都必須被偵測；偵測器若退化成只認舊拼法，這裡轉紅。"""
    assert _offending(src)


def test_ratchet_roc_only_as_tz_argument():
    """'ROC' 收窄：只有當作 tz 引數（ZoneInfo／tz=／tz_localize…）才判；一般字串不誤報。"""
    assert _offending("from zoneinfo import ZoneInfo\nx = ZoneInfo('ROC')")
    assert _offending("import pandas as pd\nx = pd.Timestamp.now(tz='ROC')")
    assert not _offending("x = {'era': 'ROC'}")


@pytest.mark.parametrize("src", [
    "from zoneinfo import ZoneInfo\nx = ZoneInfo(key='ROC')",                          # key=
    "import pandas as pd\nx = pd.Timestamp.now(tz='ROC')",                              # tz= 關鍵字
    "import pytz\nx = pytz.timezone('ROC')",                                            # pytz.timezone
    "import pandas as pd\nx = pd.Timestamp.now().tz_localize('ROC')",                   # tz_localize
    "import pandas as pd\nx = pd.Timestamp.now(tz='UTC').tz_convert('ROC')",            # tz_convert
    "from dateutil.tz import gettz\nx = gettz('ROC')",                                  # gettz
    "from zoneinfo import ZoneInfo\nx = ZoneInfo(zone='ROC')",                          # zone= 關鍵字
])
def test_ratchet_roc_positive_controls_each_branch(src):
    """'ROC' 收窄後，每一種「當 tz 引數」的分支都要有正向對照；拿掉 `_is_tz_call` 任一名單項或 key／tz／zone 關鍵字，這裡轉紅。"""
    assert _offending(src)


@pytest.mark.parametrize("src", [
    "from datetime import timedelta\nx = timedelta(hours=4*2)",                          # 運算式
    "from datetime import timedelta\nx = timedelta(seconds=3600*8)",                     # 運算式（3600*8）
    "from datetime import timedelta\nH = 8\nx = timedelta(hours=H)",                    # 變數
    "from datetime import timedelta\nx = timedelta(**{'hours': 8})",                     # ** 展開
    "import datetime as d\ntd = d.timedelta\nx = td(hours=8)",                          # 屬性別名（賦值右側為屬性）
    "from zoneinfo import ZoneInfo\nx = ZoneInfo('Asia/' + 'Taipei')",                   # 字串拼接
    "from zoneinfo import ZoneInfo\nn = 'x'\nx = ZoneInfo(f'Asia/{n}')",                # f-string 內插
    "import pandas as pd\nx = pd.Timestamp.now('ROC')",                                  # tz 位置參數（now 不在名單）
    "import os\nos.environ['TZ'] = 'UTC-8'",                                             # 行程 TZ 環境變數
    "from zoneinfo import ZoneInfo\nimport cfg\nx = ZoneInfo(cfg.TZ_NAME)",             # 變數再傳
    "import arrow\nx = arrow.now('+08:00')",                                             # 其他函式庫
    "from zoneinfo import ZoneInfo\nnames = ['Asia/' + 'Taipei']\nx = ZoneInfo(*names)", # *args
])
def test_ratchet_known_leaks_documented(src):
    """已知漏網（文件化，不是期望）：這些拼法目前**不被偵測**；若有人補強偵測，對應項會轉紅提醒更新限制說明。"""
    assert not _offending(src)


@pytest.mark.parametrize("src", [
    "from datetime import timedelta\nx = timedelta(hours=9)",
    "from datetime import timedelta\nx = timedelta(seconds=3600)",
    "x = 'Asia/Tokyo'",
    "label = 'ROC'",                                   # "ROC" 非 tz 引數 → 不誤報
    "from datetime import timedelta\nx = timedelta(hours=8, minutes=1)",   # 8h1m（非 28800）
    "import datetime\nx = datetime.date.today()",   # naive today：本守衛刻意不管（5b；目前沒有機械守衛）
])
def test_ratchet_does_not_flag_unrelated(src):
    assert not _offending(src)


# ═════════════════════════════════════════════════════════════════════════════
# P1 PR-5b（G-TZ-3）：禁止 naive `today()`／`now()`（無 tz 引數）——語意是「台北今天」者必須走 shared.tw_time
# ═════════════════════════════════════════════════════════════════════════════
def _naive_clock_calls(src: str) -> list[int]:
    """偵測：`<x>.date.today()`／`date.today()`／`datetime.today()`／`datetime.now()`（無引數）／`utcnow()`／
    `Timestamp.now()`／`Timestamp.today()`（無引數）。帶 tz 引數（`now(tz)`、`now(timezone.utc)`）＝語意明確，不算。
    ⚠️ 已知限制：函式別名（`now = datetime.now; now()`）、`from datetime import date as d; d.today()` 的別名名稱、
    `getattr`、動態呼叫不偵測；`time.time()`／`.timestamp()` 為 epoch 語意，不在本守衛範圍。"""
    out = []
    for n in ast.walk(ast.parse(src)):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)) or n.args or n.keywords:
            continue                                   # 帶引數（tz）＝語意明確，不算 naive
        if n.func.attr not in {"today", "now", "utcnow"}:
            continue
        owner = n.func.value
        name = (owner.attr if isinstance(owner, ast.Attribute) else getattr(owner, "id", "")).lower()
        if any(key in name for key in ("dt", "date", "time", "pd", "pandas")):    # datetime／date／Timestamp／pd 及其常見別名（_dt_mj…）
            out.append(n.lineno)
    return out


# 現存例外：逐檔「最多幾處」＋理由。數量只能降不能升（ratchet）；新增 naive 呼叫必須先判定語意再來這裡登記。
NAIVE_CLOCK_ALLOWED: dict[str, tuple[int, str]] = {
    "repositories/macro/fred.py": (3, "FRED 發布日快取：對照美國發布日、cached_at 為持久化的 naive ISO；語意未裁示，改動會動儲存格式"),
    "repositories/snapshot_repository.py": (1, "持久化時間戳字串（naive ISO）；改 tz-aware 會改儲存格式，需另案（含既存資料相容）"),
    "services/fund_history.py": (1, "持久化時間戳字串（naive ISO）；同上，需另案"),
    "repositories/fund/fund_orchestration.py": (1, "`_moneydj_fetched_at` 顯示／下游解析用的 naive 時間字串；消費端格式未驗證，保留"),
    "services/macro/turning_points.py": (1, "美國總經序列的窗口終點（US 資料日曆）；『台北今天』不是其語意，保留並待 GPT 定語意"),
    "services/macro/validation.py": (1, "同上：美國總經序列驗證的窗口終點"),
    "repositories/macro/alternate.py": (2, "AAII 週結日／ISM PMI 新鮮度（美國資料日曆）；『台北今天』不是其語意，與 turning_points 同類，保留並待 GPT 定語意"),
    "services/risk_radar.py": (1, "CBOE Put/Call（美國市場）新鮮度：以美國資料日曆比對，保留"),
    "repositories/external_market_repository.py": (1, "CBOE Put/Call（美國市場）新鮮度，同上"),
    "infra/cache.py": (3, "檔案 mtime 年齡：`datetime.now().timestamp()` 與 `getmtime`（epoch）比對，與時區無關"),
}


def test_ratchet_no_new_naive_today_or_now_in_non_ui_layers():
    bad = {}
    for scope in SCOPE:
        base = ROOT / scope
        files = [base] if base.is_file() else sorted(base.rglob("*.py")) if base.exists() else []
        for p in files:
            rel = p.relative_to(ROOT).as_posix()
            hits = _naive_clock_calls(p.read_text(encoding="utf-8"))
            allowed = NAIVE_CLOCK_ALLOWED.get(rel, (0, ""))[0]
            if len(hits) > allowed:
                bad[rel] = (len(hits), allowed, hits)
    assert not bad, f"naive today()/now() 出現（檔: (實際, 允許, 行)）：{bad}；台北今天請用 shared.tw_time，語意確為 UTC／本地者登記 NAIVE_CLOCK_ALLOWED 並寫理由"


def test_allowed_entries_are_tight_no_stale_exemptions():
    """例外表不得過寬：登記的數量必須等於實際數量（修掉一處就要同步下修，否則留下可被新增濫用的空位）。"""
    stale = {}
    for rel, (n, _why) in NAIVE_CLOCK_ALLOWED.items():
        actual = len(_naive_clock_calls((ROOT / rel).read_text(encoding="utf-8")))
        if actual != n:
            stale[rel] = (actual, n)
    assert not stale, f"NAIVE_CLOCK_ALLOWED 與實際不符（實際, 登記）：{stale}"
    assert all(why for _n, why in NAIVE_CLOCK_ALLOWED.values())


@pytest.mark.parametrize("src", [
    "import datetime as _dt\nx = _dt.date.today()",
    "from datetime import date\nx = date.today()",
    "import datetime\nx = datetime.datetime.now()",
    "import datetime\nx = datetime.datetime.today()",
    "import datetime\nx = datetime.datetime.utcnow()",
    "import pandas as pd\nx = pd.Timestamp.now()",
    "import pandas as pd\nx = pd.Timestamp.today().normalize()",
    "from datetime import datetime as _dt_mj\nx = _dt_mj.now()",
])
def test_naive_clock_detector_negative_control(src):
    assert _naive_clock_calls(src)


@pytest.mark.parametrize("src", [
    "import datetime as _dt\nx = _dt.datetime.now(_dt.timezone.utc)",
    "from shared.tw_time import taipei_today\nx = taipei_today()",
    "import time\nx = time.time()",
    "x = obj.now_text()",
])
def test_naive_clock_detector_does_not_flag_aware_or_epoch(src):
    assert not _naive_clock_calls(src)


def test_naive_clock_known_leaks_documented():
    """已知漏網（文件化）：函式別名、getattr。補強偵測時此測試轉紅提醒更新限制說明。"""
    assert not _naive_clock_calls("from datetime import datetime\nnow = datetime.now\nx = now()")
    assert not _naive_clock_calls("import datetime\nx = getattr(datetime.date, 'today')()")
    # D1 退修 1 列的漏網寫法（2026-12-10；文件化、不宣稱涵蓋）：
    assert not _naive_clock_calls("from datetime import date as d\nx = d.today()")                 # 別名名稱不含 dt/date/time/pd 字樣
    assert not _naive_clock_calls("import datetime\nx = datetime.datetime.now(tz=None)")           # 帶 tz=None 關鍵字＝仍是 naive，但被「有引數」放行
    assert not _naive_clock_calls("import pandas as pd\nx = pd.Timestamp('today')")                # 字串引數形式
    # arrow／pendulum：repo 未使用（`git grep -E "import (arrow|pendulum)"` 為空），不適用，不另設偵測。
    # scripts/：9 處 naive 呼叫（fetch_nav_cache 3、compare_inception_years 2、calibrate_macro_score 2、diagnose_ret_3y_fallback 1、
    #   update_macro_history 1）**不在本棘輪掃描範圍**（`SCOPE` 只含 repositories／services／infra／shared／app.py）：
    #   scripts/ 是本機／CI 腳本，執行時區由執行者決定（日誌時間戳、校準紀錄），不屬 Streamlit Cloud 的「台北今天」語意；另案處理。


# ── 跨午夜等價：UTC 15:59／16:00 對應台北 23:59／00:00（converge 後的呼叫點確實依「台北今天」換日）──
class _FrozenClock:
    """替身 `datetime` 模組：只供 `shared.tw_time` 取「現在」。"""

    def __init__(self, utc_iso: str):
        real = dt.datetime.fromisoformat(utc_iso)

        class _DT(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return real if tz is None else real.astimezone(tz)

        self.datetime, self.date, self.timezone, self.timedelta = _DT, dt.date, dt.timezone, dt.timedelta


@pytest.mark.parametrize("utc_iso,expect_expired", [
    ("2025-12-31T15:59:00+00:00", False),    # 台北 12-31 23:59：due(12-31) < today(12-31)? 否
    ("2025-12-31T16:00:00+00:00", True),     # 台北 01-01 00:00：due(12-31) < today(01-01)？是
])
def test_midnight_boundary_source_license_flips_exactly_at_taipei_midnight(monkeypatch, utc_iso, expect_expired):
    import shared.tw_time as tw
    from shared import source_license as sl
    monkeypatch.setattr(tw, "_dt", _FrozenClock(utc_iso))
    reg = {"public_allowed_classes": ["own_content"], "entry_required_for_allowed": [],
           "entries": [{"unit": "U", "class": "open_attrib", "review_by": "2025-12-31", "basis": "b"}]}
    reg["public_allowed_classes"] = ["open_attrib"]
    reg["entry_required_for_open_attrib"] = []
    cls, _why = sl.classify("U", reg)
    assert (cls == sl.UNKNOWN) is expect_expired


@pytest.mark.parametrize("utc_iso,days", [("2025-12-31T15:59:00+00:00", 0), ("2025-12-31T16:00:00+00:00", 1)])
def test_midnight_boundary_inception_years_follow_taipei_day(monkeypatch, utc_iso, days):
    import shared.tw_time as tw
    from services import fund_screening as fs
    monkeypatch.setattr(tw, "_dt", _FrozenClock(utc_iso))
    fn = fs.fund_inception_years
    got = fn("2025-12-31")
    assert got == pytest.approx(days / 365.25)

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

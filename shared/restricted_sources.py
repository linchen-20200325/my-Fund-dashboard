"""受限／NV 來源的可逆 fail-closed 隔離開關（單一真相＝`config/source_license.json`）。

背景（GPT c7553554243）：條款禁止或未證權利的來源（FRED 序列、Yahoo 三 symbol、MoneyDJ 衍生），
不得再新增擷取／更新／保存／依賴運算。本模組只判定「此單位是否被隔離」，各取數／讀存檔入口自行呼叫。

* 預設隔離（`RESTRICTED_SOURCES_ISOLATION` 未設或為 `on`）；只有明確設為 `off` 才解除（回滾用，可逆）。
* 缺值明示：被隔離的入口回傳既有的「失敗／缺」形狀（空 DataFrame／Series、`last_error`），
  並帶機器可讀原因 `REASON`；顯示字樣一律走既有規則表（`missing`「◇ 資料未備」），本模組不新增字樣。
* 缺≠0：絕不回 0、不填補、不沿用舊值。
"""
from __future__ import annotations

import os

from shared.source_license import load_registry

ENV_SWITCH = "RESTRICTED_SOURCES_ISOLATION"
REASON = "restricted_source_isolated"
_ISOLATED_CLASSES = ("tos_restricted", "third_party_licensed")


def isolation_on() -> bool:
    """預設 True；僅 `RESTRICTED_SOURCES_ISOLATION=off`（不分大小寫）才解除。"""
    return os.environ.get(ENV_SWITCH, "on").strip().lower() != "off"


def _registry_units(prefix: str) -> dict[str, str]:
    reg = load_registry()
    return {e["unit"]: str(e.get("class")) for e in reg["entries"] if e["unit"].startswith(prefix)}


def restricted_fred_series() -> frozenset[str]:
    """登記簿中被隔離類別的 FRED 序列 id。"""
    return frozenset(u.split(":", 1)[1] for u, c in _registry_units("fred_macro:").items()
                     if c in _ISOLATED_CLASSES and not u.endswith(":*"))


def restricted_yahoo_tickers() -> frozenset[str]:
    """登記簿中被隔離類別的 Yahoo ticker（經 `isolation.yahoo_symbol_map` 對映）。"""
    reg = load_registry()
    mp = reg.get("isolation", {}).get("yahoo_symbol_map", {})
    cls = _registry_units("global_index:")
    return frozenset(t for u, t in mp.items() if cls.get(u) in _ISOLATED_CLASSES)


def _norm_ticker(t: str) -> str:
    return str(t).strip().replace("%5E", "^").replace("%5e", "^").upper()


def is_isolated_fred(series_id: str) -> bool:
    """FRED：主機層（api.stlouisfed.org）被隔離即『任何序列』皆隔離（含未登記序列，如 liquidity_engine 用的）。
    登記簿序列另列在 `restricted_fred_series()`（匯出閘用）。"""
    return bool(blocked_host_status("https://api.stlouisfed.org/")) or (
        isolation_on() and str(series_id).strip().upper() in restricted_fred_series())


def is_isolated_yahoo(ticker: str) -> bool:
    """Yahoo：主機層（finance.yahoo.com）被隔離即『任何 ticker』皆隔離（含 HG=F、USDTWD=X、個股）。"""
    return bool(blocked_host_status("https://query1.finance.yahoo.com/")) or (
        isolation_on() and _norm_ticker(ticker) in restricted_yahoo_tickers())


def is_isolated_unit(unit: str) -> bool:
    """`<table>:<key>` 單位（匯出用）是否被隔離：精確登記優先，其次 `<table>:*`；未登記不在此判（由公開閘 fail-closed）。"""
    if not isolation_on():
        return False
    entries = {e["unit"]: e for e in load_registry()["entries"]}
    e = entries.get(unit) or entries.get(f"{unit.split(':', 1)[0]}:*")
    return bool(e) and e.get("class") in _ISOLATED_CLASSES


def is_isolated_moneydj_persist() -> bool:
    """MoneyDJ 衍生的『持久化』路徑（cache/nav 讀寫、雲端 Sheet 回填、本機增量更新）是否隔離。"""
    return isolation_on() and any(
        c in _ISOLATED_CLASSES for u, c in _registry_units("moneydj:").items())


def isolation_message(what: str) -> str:
    return f"{REASON}: {what}（RESTRICTED_SOURCES_ISOLATION=on；缺≠0，未取得）"


# ── 主機層出口守衛（涵蓋全部 raw requests／urllib 路徑，免逐點改 40+ 取數入口）──────────
class RestrictedSourceIsolated(OSError):
    """連線目標屬受限／NV 來源且隔離開啟。繼承 OSError：既有取數路徑多已 `except Exception` → 回缺值（缺≠0）。"""


def blocked_hosts() -> dict[str, str]:
    """登記簿 `isolation.blocked_hosts` → {host_suffix: status}。"""
    items = load_registry().get("isolation", {}).get("blocked_hosts", [])
    return {str(i["host_suffix"]).lower(): str(i.get("status", "NV")) for i in items}


def blocked_host_status(url: str) -> str | None:
    """網址主機命中隔離清單 → 回 status（tos_restricted／NV）；否則 None。隔離關閉恆 None。"""
    if not isolation_on():
        return None
    from urllib.parse import urlparse
    host = (urlparse(str(url)).hostname or "").lower()
    for suf, st in blocked_hosts().items():
        if host == suf or host.endswith("." + suf):
            return st
    return None


def check_url(url: str) -> None:
    st = blocked_host_status(url)
    if st:
        from urllib.parse import urlparse
        raise RestrictedSourceIsolated(isolation_message(f"{urlparse(str(url)).hostname}［{st}］"))


_GUARD_FLAG = "_restricted_egress_guard"


def install_egress_guard() -> None:
    """冪等：包 `requests.Session.send` 與 `urllib.request.OpenerDirector.open`。每次呼叫即時讀開關（可逆）。"""
    import urllib.request as _ur
    import requests
    if not getattr(requests.Session.send, _GUARD_FLAG, False):
        _orig_send = requests.Session.send

        def _send(self, request, **kw):  # type: ignore[no-untyped-def]
            check_url(request.url)
            return _orig_send(self, request, **kw)
        setattr(_send, _GUARD_FLAG, True)
        requests.Session.send = _send  # type: ignore[method-assign]
    if not getattr(_ur.OpenerDirector.open, _GUARD_FLAG, False):
        _orig_open = _ur.OpenerDirector.open

        def _open(self, fullurl, *a, **kw):  # type: ignore[no-untyped-def]
            check_url(fullurl.full_url if hasattr(fullurl, "full_url") else fullurl)
            return _orig_open(self, fullurl, *a, **kw)
        setattr(_open, _GUARD_FLAG, True)
        _ur.OpenerDirector.open = _open  # type: ignore[method-assign]

"""repositories/fund/nav_metrics.py — v19.200 P1-5 NAV history + perf/risk/holdings/div。

從 fund_repository 主檔抽出(原 line 3555-4546):
- fetch_nav / fetch_nav_history_long / _fetch_nav_* (multi-source NAV)
- fetch_div / _fetch_domestic_perf / fetch_performance_wb01
- fetch_risk_metrics / fetch_holdings
"""
from __future__ import annotations

import re
import datetime as _dt_mod
import requests
from infra import guarded_http as _guarded_http   # BL-0298：直呼來源也走主機冷卻
import pandas as pd
from bs4 import BeautifulSoup

from infra.cache import (  # noqa: F401
    _ttl_cache, _daily_cache, register_cache, _CACHE_DIR, _FUND_SNAPSHOT, _cache_path,
    _cache_load_nav, _cache_save_nav, _cache_load_div, _cache_save_div,
    _cache_load_meta, _cache_save_meta,
)
from fund_fetcher import (  # noqa: F401
    safe_float, fetch_url_with_retry, is_valid_moneydj_page,
    HDR, HDR_JSON, PORTAL_CFG, TCB_BASE, _INSURANCE_SUBDOMAIN_HINTS,
    normalize_result_state, merge_non_empty, classify_fetch_status,
)
from infra.proxy import _proxies, _ssl_verify  # noqa: F401

from repositories.fund.sources import *  # noqa: F401, F403


# ══════════════════════════════════════════════════════════════════
# 錯誤旁路(docs/v2/49 §6.3 E-5 / E-8,2026-09-26)
# ══════════════════════════════════════════════════════════════════
# `fetch_nav` 全敗回空 Series、`fetch_div` 全敗回空 list,原因只 print 到 stdout
# (49 §1.4 乙類)。兩者都只新增旁路、不改回傳型別與值:
#   · fetch_nav(Series)→ 原因掛在全敗那一個空 Series 的 `.attrs[_FETCH_ERROR_ATTR]`
#     (與 repositories/macro/fred.py、yf.py 同名同義;測試釘住三者一致);
#   · fetch_div(list)→ list 沒有 `.attrs`,改用**本執行緒**的旁路 `_FETCH_DIV_TLS`;
#     只在「回空 list」時讀 —— 空 list 依 `_daily_cache` 預設判準**永不入快取**,
#     所以回空 list 的那一次,本體一定在本執行緒剛跑完(測試釘住這個前提)。
#   公開讀法只有 `fetch_nav_with_error` / `fetch_div_with_error`。
import threading as _threading_sidecar

_FETCH_ERROR_ATTR = "fetch_error"
_FETCH_DIV_TLS = _threading_sidecar.local()
# 2026-10-09 客戶裁示（M-1 採 A）：即時網址全敗、退回預存舊序列時，本次即時取得的失敗原文
# （`_attempts` 逐網址那幾行，原樣）掛在回傳序列的這個鍵上。**刻意不用 `_FETCH_ERROR_ATTR`**：
# 那個鍵一有值，`fetch_nav_with_error` 就會回錯誤、下游當成整檔失敗而丟掉舊值；舊值仍要照常交出。
LIVE_FETCH_ERROR_ATTR = "live_fetch_error"


def _fail_kind_text() -> str:
    """緊接在 `fetch_url_with_retry(...)` 回 None 之後呼叫:取出本執行緒的失敗分類。

    `fund_fetcher.fetch_url_with_retry` 內部就是 `infra.proxy.fetch_url`,後者失敗時經
    `_note_failure` 把分類寫進本執行緒(進場先清;退避跳過時沿用冷卻分類)。這裡用
    `pop_last_fail_kind()`(取出即清掉)讀它,滿足該函式要求的「緊接在自己的 fetch_url
    之後讀、中間沒有其他分支」。**不影響任何快取判斷**:fetch_nav / fetch_div 走
    `_daily_cache`,它依回傳值是否為空決定入不入快取,從不讀這個分類。
    分類為空字串 = `fetch_url` 本身成功(已清掉分類),但 `fetch_url_with_retry`
    因回應內容為空白而回 None。
    """
    from infra.proxy import pop_last_fail_kind
    _k = pop_last_fail_kind()
    if _k:
        return f"kind={_k}"
    return "kind=(無:fetch_url 有回應,但內容為空白,fetch_url_with_retry 回 None)"


def _tw_today():
    """台灣日期(UTC+8)的今天 — 與 sources.py `_src_nav_30day` /
    fund_orchestration legacy 近30日取法一致(§4.5)。獨立成函式以便測試固定日期。"""
    from shared.tw_time import taipei_today
    # 以模組內 `_dt_mod` 取 UTC 現在再換台北日：保留測試固定時鐘的注入縫（monkeypatch `_dt_mod`）
    return taipei_today(_dt_mod.datetime.now(_dt_mod.timezone.utc))


def _mmdd_nearest_candidate(mo: int, da: int, today):
    """MM/DD 以 today.year−1 / today.year / today.year+1 組三個候選,取離 today 最近者。

    不存在的日期(例如非閏年的 02/29、04/31)略過該候選;三個都不存在 → None。
    距離相同時(理論上只在相隔整整半年附近才可能)取較早的候選。
    """
    cands = []
    for y in (today.year - 1, today.year, today.year + 1):
        try:
            cands.append(_dt_mod.date(y, mo, da))
        except ValueError:
            continue
    if not cands:
        return None
    return min(cands, key=lambda c: (abs((c - today).days), c))


def _parse_nav_html(html: str) -> pd.Series:
    """解析 MoneyDJ 淨值 HTML，回傳 pd.Series (date→float)

    MM/DD 條目補年份採「最近候選」規則(`_mmdd_nearest_candidate`):
    以台灣今天的前一年／今年／下一年組三個候選,取離台灣今天最近的那個;
    若它晚於今天 → 此筆不寫、print 一行原因並計數,計數放在回傳 Series 的
    `attrs["mmdd_rejected"]`。淨值為 T+1 公布,頁面不應出現未來日期。
    三個候選年都沒有該日期時，只有 02/29 計入拒收；其他不合法的 MM/DD（例如 13/45、04/31）照舊略過、不計數。
    YYYY/MM/DD 條目不經此推斷,行為不變:值不變;回傳的 Series 一律多帶
    attrs['mmdd_rejected'](YYYY/MM/DD 時為 0)。

    sources.py 的 `_infer_year_for_mmdd`(`_src_nav_30day` 與 fund_orchestration legacy 近30日路徑使用)
    自 2026-12-10(D7)起改為取同一個 `_mmdd_nearest_candidate`、晚於今天即 raise,與本函式同一規則;
    舊規則「晚於今天一律推回去年」會把未來條目變成去年假歷史、12/30 讀到 01/02 補成今年 01/02,已移除。

    已知代價:條目若早於今天約半年以上,最近候選會落在下一年(未來)而被拒收 ——
    那筆會少列,但不會造假。MoneyDJ 的 MM/DD 頁實際涵蓋多少天,未查證。
    """
    soup = BeautifulSoup(html, "lxml")
    rows_data = []
    _today = None
    _rejected = 0
    for tbl in soup.find_all("table"):
        txt = tbl.get_text()
        if not re.search(r"\d{2}/\d{2}", txt):
            continue
        for row in tbl.find_all("tr"):
            cols = [td.get_text(strip=True) for td in row.find_all("td")]
            if len(cols) < 2: continue
            try:
                ds = cols[0].strip()
                if re.match(r"^\d{2}/\d{2}$", ds):
                    if _today is None:
                        _today = _tw_today()
                    _cand = _mmdd_nearest_candidate(int(ds[:2]), int(ds[3:]), _today)
                    if _cand is None:
                        if ds != "02/29":
                            raise ValueError(f"MM/DD {ds} 無合法日期")
                        # 三個候選年都不是閏年:不靜默略過,計入拒收(§1)
                        _rejected += 1
                        print(f"[nav_html] MM/DD {ds} 在 {_today.year - 1}～"
                              f"{_today.year + 1} 皆無此日期 → 此筆不寫")
                        continue
                    if _cand > _today:
                        _rejected += 1
                        print(f"[nav_html] MM/DD {ds} 最近候選 {_cand} 晚於台灣今天 "
                              f"{_today},頁面不應有未來日期 → 此筆不寫")
                        continue
                    d = pd.Timestamp(_cand)
                else:
                    d = pd.to_datetime(ds)
                v = float(cols[1].replace(",", ""))
                if 0.01 < v < 100000:
                    rows_data.append((d, v))
            except (ValueError, TypeError, AttributeError, IndexError, KeyError): pass  # smoke-allow-pass — parse best-effort,row invalid skip
    if rows_data:
        out = pd.Series({r[0]: r[1] for r in rows_data}).sort_index().dropna()
    else:
        out = pd.Series(dtype=float)
    out.attrs["mmdd_rejected"] = _rejected
    return out


def _fetch_nav_cache_if(result) -> bool:
    """`fetch_nav` 的日快取入庫條件（53 §1.2「只有成功才存」）：
    ① 空／None 不存（同 `_daily_cache` 預設）；
    ② live 全敗後從 GitHub Actions 預存檔（cache/nav）退回的序列帶 `LIVE_FETCH_ERROR_ATTR` → **不存**：
       否則同一台灣日內 live 恢復後仍整日拿到舊序列（過期被誤當同日有效）。退回序列本身仍照常回給呼叫端
       （帶 cache_fallback／nav_quality 標記，缺≠0 不變），只是不被快取，下次呼叫重試 live。"""
    if result is None:
        return False
    try:
        if len(result) == 0:
            return False
    except Exception:  # noqa: BLE001 — 無 __len__：不擋
        pass
    attrs = getattr(result, "attrs", None)
    if isinstance(attrs, dict) and attrs.get(LIVE_FETCH_ERROR_ATTR):
        return False
    return True


@register_cache
@_daily_cache(cache_if=_fetch_nav_cache_if)  # v19.337 review F:NAV T+1 公布,日內序列不變;退回預存檔者不入快取（見 _fetch_nav_cache_if）
def fetch_nav(full_key: str, portal: str = "") -> pd.Series:
    """
    取基金淨值歷史。

    v19.337:原每次即時抓(逐 URL 序列 25s timeout,無快取)。@_daily_cache 失敗
    結果(空 Series)不入 cache(R23 cache_if),不會複製「失敗黑洞」;「全域刷新」
    經 register_cache 可強制清。與 §2.4 TTL_30MIN 的 trade-off:daily 語意更貼
    資料真實更新頻率(T+1),且失敗過濾 > TTL 精度(_ttl_cache 會快取空結果)。
    portal 子網域 → tcbbankfund（境內/境外通用）→ moneydj 主站（境外用 yp004001）
    """
    # DG-2 §10 缺陷 B(docs/v2/70 §14 第 2 點):原有 `mj_short = full_key.split("-")[-1]`
    # (`TLZF9-AL001` → `AL001`)把平台後綴當基金代碼重試(yp004001 網址與預存檔),
    # 無任何來源證據顯示後綴是 MoneyDJ 基金代碼 → 整段拔除;只用呼叫端給的 full_key。
    _is_dom = _is_domestic_code(full_key)
    urls = []
    if portal in PORTAL_CFG:
        base = PORTAL_CFG[portal]["base_url"]
        urls.append(f"{base}/w/wf/wf01.djhtm?a={full_key}")
    urls += [
        f"{TCB_BASE}/w/wb/wb02.djhtm?a={full_key}",
        f"{TCB_BASE}/w/wf/wf01.djhtm?a={full_key}",
    ]
    # yp004001 = 境外基金淨值歷史頁（無日期 param 的簡單路徑）
    # 境內基金無此頁，靠 wf01/wb02 子網域 或 _src_tcb_nav 的 yp004002 段
    if not _is_dom:
        urls += [
            f"https://www.moneydj.com/funddj/yf/yp004001.djhtm?a={full_key}",
        ]
    # E-8 旁路:逐一記下每個網址與預存檔的結果,全敗時掛到回傳的空 Series 上。
    _attempts: list[str] = []
    for url in urls:
        try:
            # v19.346(第九份 review):raw requests.get(無重試/無 403 降級直連/無
            # Big5 解碼)→ fetch_url_with_retry(infra 統一鏈,同檔 wb01 v14.1 慣例)。
            # helper 僅 200 回 Response,失敗/重試耗盡回 None。
            r = fetch_url_with_retry(url, headers=HDR, timeout=25, retries=2)
            if r is None:
                print(f"[fetch_nav] {url[:65]} → 失敗(重試耗盡/非 200)")
                _attempts.append(f"{url} → 取數失敗({_fail_kind_text()})")
                continue
            print(f"[fetch_nav] {url[:65]} → {r.status_code}")
            s = _parse_nav_html(r.text)
            # v2026-08-27:原為 inline `>= 10`。該值同時出現在本分支、
            # fund_orchestration 最終備援、與新加的快取閘 → 收進
            # shared/data_quality.NAV_CACHE_MIN_POINTS 當 SSOT(§3.3),
            # 行為與原本逐字相同(值就是 10)。
            from shared.data_quality import NAV_CACHE_MIN_POINTS as _MIN_PTS
            if len(s) < _MIN_PTS:
                # §8 (c):頁面有回來但解析不到足夠筆數 —— 「查無此基金」與
                # 「頁面改版、解析不到」在這裡分辨不出來,據實寫明,不替來源下結論。
                _attempts.append(f"{url} → 頁面已取得(HTTP {r.status_code}),"
                                 f"解析出 {len(s)} 筆(< {_MIN_PTS});"
                                 f"MM/DD 晚於台灣今天或無合法年份拒收 "
                                 f"{s.attrs.get('mmdd_rejected', 0)} 筆;"
                                 f"無法分辨查無此基金或頁面改版")
            if len(s) >= _MIN_PTS:
                print(f"[fetch_nav] ✅ {len(s)} 筆"
                      f"(MM/DD 未來或無合法年份拒收 {s.attrs.get('mmdd_rejected', 0)} 筆)")
                # F-PROV-1 phase 16 v19.102 — provenance(Series.attrs;動態 host:endpoint)
                _host_fn = url.split("/")[2] if "://" in url else "moneydj"
                _ep_fn = url.split("?")[0].rsplit("/", 1)[-1]
                s.attrs["source"] = f"MoneyDJ:{_host_fn}:{_ep_fn}:fetch_nav"
                s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
                # v19.162 A1 Phase B 後續:pandera schema 驗 final contract
                # (NAV-specific:>0 / 多源 source prefix);schema 違反 = 上游 bug,
                # 不掩蓋(§1 Fail Loud)
                from shared.schemas import validate_fund_nav
                validate_fund_nav(s)
                return s
        except Exception as e:
            print(f"[fetch_nav] ERR: {e}")
            _attempts.append(f"{url} → {type(e).__name__}: {e}")
    # v19.319:全部 live URL 失敗（常見 = Streamlit Cloud IP 被 MoneyDJ 子網域封鎖）→
    # 退回 GitHub Actions 每日預存快取 cache/nav/{code}.json（§4.6 proxy/直連降級的最終保障）。
    # 只在 live 全敗時觸發、不覆蓋任何 live 資料;快取自帶 source/fetched_at provenance（§2.2）。
    try:
        # DG-2 §10 B:含 `-` 的鍵(平台後綴)過去讀的是 `cache/nav/{後綴}.json`(讀不到別檔 → 實質無備援);
        # 後綴不再當代碼,且本批不改備援語意 → 含 `-` 的鍵略過預存檔(不新增讀取;是否改讀完整鍵須另案決策)。
        _cache_code = full_key.strip().upper()
        _cs = None if "-" in _cache_code else _src_cache_files(_cache_code)
        if _cs is not None and not _cs.empty:
            # v2026-08-27:_src_cache_files 現在會擋掉筆數不足 / schema 違反的快取
            # (與 live 分支同一把尺),並把密度 / 空窗 / 新鮮度的疑義掛在 attrs。
            # 這裡把 supports_annualized 直接印出來 —— §1:序列放行,但「這份資料
            # 不足以算 Sharpe / σ / 最大回撤」必須是**大聲的**,不是躺在 attrs 裡
            # 等下游自己發現。
            _sa = _cs.attrs.get("supports_annualized", True)
            print(f"[fetch_nav] ⚠️ live 全敗 → 退回 GitHub Actions 快取 {len(_cs)} 筆"
                  + ("" if _sa else " ⛔ 此序列稀疏/過期,年化指標(Sharpe/σ/回撤)不可信"))
            _cs.attrs[LIVE_FETCH_ERROR_ATTR] = "\n".join(_attempts)   # 2026-10-09:見 LIVE_FETCH_ERROR_ATTR
            return _cs
        if "-" in _cache_code:
            _attempts.append(f"預存檔 cache/nav/{_cache_code}.json → 未查(含 '-' 的鍵不查預存檔,見 DG-2 §10 B)")
        else:
            from shared.restricted_sources import REASON as _ISO_REASON, is_isolated_moneydj_persist as _iso_persist
            if _iso_persist():
                # Q3＝A／TLZF9 R-1：隔離開啟時 cache_only 讀取端回缺值並帶原因碼（不刪檔、可逆）
                _attempts.append(f"預存檔 cache/nav/{_cache_code}.json → {_ISO_REASON}（MoneyDJ 衍生持久化已隔離；缺≠0）")
            else:
                _attempts.append(f"預存檔 cache/nav/{_cache_code}.json → 無可用序列"
                                 f"(檔案不存在,或未通過 _src_cache_files 的筆數/schema 檢查)")
    except Exception as e:
        print(f"[fetch_nav] cache fallback ERR: {e}")
        _attempts.append(f"預存檔 cache/nav/ 讀取失敗 → {type(e).__name__}: {e}")
    _empty = pd.Series(dtype=float)
    _empty.attrs[_FETCH_ERROR_ATTR] = (
        f"fetch_nav({full_key!r}) 即時網址與預存檔皆失敗:\n" + "\n".join(_attempts))
    return _empty


def fetch_nav_with_error(full_key: str, portal: str = "") -> "tuple[pd.Series, str | None]":
    """同 `fetch_nav`,另外交出全敗原因(docs/v2/49 §6.3 E-8)。

    走同一個 `fetch_nav`(同一層 `_daily_cache`,不另疊快取),回傳 `(Series, error)`:
    - 即時網址成功 → `(序列, None)`;
    - 即時網址全敗、退回預存舊序列 → `(預存序列, None)` —— 這一支**不是失敗**,
      由 `attrs["source"]` / `attrs["nav_quality"]` 辨識(49 §4.3),本旁路不動它;
      本次即時網址的失敗原文掛在 `attrs[LIVE_FETCH_ERROR_ATTR]`(2026-10-09),本函式不讀它;
    - 即時網址與預存檔**都**失敗 → `(空 Series, 原因)`,原因逐行列出每個網址與預存檔
      各自的結果(取數失敗 / 解析出 N 筆 / 例外原文)。⚠️「解析出 0 筆」同時涵蓋
      查無此基金與頁面改版,**本層分辨不出來**,原文據實寫「無法分辨」(49 §8 (c))。
    """
    s = fetch_nav(full_key, portal)
    return s, s.attrs.get(_FETCH_ERROR_ATTR)


# ══════════════════════════════════════════════════════════════════
# v18.283: 長期 NAV 歷史抓取 — CnYES + MoneyDJ 歷史頁面
# fetch_nav 只給 ~30-400 天，對危機回測（2018/2020/2022）資料不夠
# ══════════════════════════════════════════════════════════════════

# v19.424:刪除前置的
#   `_NAV_HISTORY_CACHE_DIR = Path("cache") / "nav_history" if False else None`
# —— 該行為**死碼 + NameError 地雷**:
#   (a) 條件是 `if False`,`Path(...)` 分支永遠不求值 → 執行期不炸,所以躲過了
#       所有既有測試;
#   (b) 但 `Path` **確實不在本模組命名空間**(頂部只 import re/requests/pandas/
#       BeautifulSoup,`from repositories.fund.sources import *` 也沒帶進 Path)
#       → 任何人把 `False` 改成別的條件、或把這行複製到他處,立刻 NameError;
#   (c) 它也完全多餘 —— 下方 try/except 無論成功或失敗都會重新賦值。
# 由 `tests/test_undefined_name_scan.py`(ruff F405/F821)抓出;該測試因 Windows
# 缺 ruff 執行檔而長期未真正執行,這顆雷才得以潛伏。
try:
    from pathlib import Path as _Path_nh
    _NAV_HISTORY_CACHE_DIR = _Path_nh("cache") / "nav_history"
except Exception:
    _NAV_HISTORY_CACHE_DIR = None

_NAV_HISTORY_CACHE_TTL_SEC = 86400  # 24 小時（NAV 日頻）


def _nav_history_cache_load(code: str) -> "pd.Series | None":
    """從本地 JSON cache 讀取（24h TTL）。"""
    if _NAV_HISTORY_CACHE_DIR is None:
        return None
    import json
    import time
    from shared.cache_code import safe_cache_code
    p = _NAV_HISTORY_CACHE_DIR / f"{safe_cache_code(code)}.json"   # 格式不合格 → ValueError（Fail Loud，不拼路徑片段）
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if (time.time() - float(data["timestamp"])) > _NAV_HISTORY_CACHE_TTL_SEC:
            return None
        dates = pd.to_datetime(data["dates"])
        return pd.Series(data["values"], index=dates, dtype=float).sort_index()
    except Exception:
        return None


def _nav_history_cache_save(code: str, s: "pd.Series") -> None:
    """寫到本地 disk cache。"""
    if s is None or s.empty or _NAV_HISTORY_CACHE_DIR is None:
        return
    import json
    import time
    from shared.cache_code import safe_cache_code
    _fname = f"{safe_cache_code(code)}.json"          # 在 try 之外：格式不合格 → ValueError（Fail Loud，不被下方 except 吞掉）
    try:
        _NAV_HISTORY_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        p = _NAV_HISTORY_CACHE_DIR / _fname
        s = s.dropna().sort_index()
        p.write_text(json.dumps({
            "timestamp": time.time(),
            "dates": [str(d.date()) for d in s.index],
            "values": [float(v) for v in s.values],
        }, ensure_ascii=False), encoding="utf-8")
    except (ValueError, TypeError, AttributeError, IndexError, KeyError): pass  # smoke-allow-pass — parse best-effort,row invalid skip
def _parse_nav_json_items(items: list) -> "pd.Series":
    """從 JSON list of {date/value} dict 解析成 NAV Series。寬容多種欄位名 + Unix timestamp。"""
    if not items:
        return pd.Series(dtype=float)
    dates, values = [], []
    for item in items:
        if not isinstance(item, dict):
            continue
        d = (item.get("date") or item.get("nav_date") or item.get("publishDate")
             or item.get("trade_date") or item.get("d") or item.get("Date")
             or item.get("time") or item.get("ts") or item.get("timestamp"))
        v = (item.get("nav") or item.get("netAssetValue") or item.get("value")
             or item.get("price") or item.get("close") or item.get("v")
             or item.get("Nav") or item.get("Price"))
        if d is None or v is None:
            continue
        try:
            # v18.284: Unix timestamp 處理（CnYES 等 API 用 ms epoch）
            if isinstance(d, (int, float)):
                # 13 位數 = ms；10 位數 = sec
                _d_num = float(d)
                if _d_num > 1e12:
                    dt = pd.to_datetime(_d_num, unit="ms")
                elif _d_num > 1e9:
                    dt = pd.to_datetime(_d_num, unit="s")
                else:
                    dt = pd.to_datetime(d)
            else:
                dt = pd.to_datetime(d)
            vf = float(v)
            if vf > 0:
                dates.append(dt)
                values.append(vf)
        except Exception:
            continue
    if not dates:
        return pd.Series(dtype=float)
    s = pd.Series(values, index=pd.DatetimeIndex(dates), dtype=float)
    s = s[~s.index.duplicated(keep="last")]
    return s.sort_index()


def _walk_for_nav_items(obj, depth: int = 0, max_depth: int = 10) -> list:
    """遞迴在 nested JSON 中找 NAV items list（含 date + nav 欄位的 dict 陣列）。"""
    if depth > max_depth:
        return []
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        keys = set(obj[0].keys())
        date_keys = {"date", "nav_date", "publishDate", "trade_date", "Date",
                     "d", "time", "ts", "timestamp"}
        val_keys = {"nav", "netAssetValue", "value", "price", "close",
                    "Nav", "Price", "v"}
        if (keys & date_keys) and (keys & val_keys):
            return obj
    if isinstance(obj, dict):
        for v in obj.values():
            r = _walk_for_nav_items(v, depth + 1, max_depth)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _walk_for_nav_items(v, depth + 1, max_depth)
            if r:
                return r
    return []


def _fetch_nav_cnyes(code: str) -> "pd.Series | None":
    """CnYES（鉅亨網）NAV 歷史抓取 — v18.284 修成 user 提供的正確 URL pattern。

    User 反饋：CnYES 實際 API 是 `api.cnyes.com/media/api/v1/fund/...` 而不是
    invest/fund.cnyes 之類。多年歷史，**台灣境外基金主要來源**。

    Tries (in order):
      1. https://api.cnyes.com/media/api/v1/fund/{code}/nav            （已知端點）
      2. https://api.cnyes.com/media/api/v1/fund/nav/history?code={code}
      3. https://api.cnyes.com/fund/v1/funds/{code}/nav
      4. https://fund.cnyes.com/detail/{code}/Nav （HTML，__NEXT_DATA__ 或 table 解析）
    """
    import json
    import re
    _referer = f"https://fund.cnyes.com/detail/{code}/Nav"
    _hdr_json = {**HDR_JSON, "Referer": _referer}
    api_urls = [
        f"https://api.cnyes.com/media/api/v1/fund/{code}/nav",
        f"https://api.cnyes.com/media/api/v1/fund/{code}/nav-history",
        f"https://api.cnyes.com/media/api/v1/fund/nav/history?code={code}",
        f"https://api.cnyes.com/fund/v1/funds/{code}/nav",
    ]
    for url in api_urls:
        try:
            r = _guarded_http.guarded_get(url, headers=_hdr_json, timeout=20,
                             proxies=_proxies(), verify=_ssl_verify())
            print(f"[_fetch_nav_cnyes] {url[:80]} → {r.status_code}")
            if r.status_code != 200:
                continue
            data = r.json()
            items = _walk_for_nav_items(data)
            s = _parse_nav_json_items(items)
            if not s.empty and len(s) >= 50:
                # F-PROV-1 phase 16 v19.102 — provenance(Series.attrs)
                _ep_cn = url.split("?")[0].rsplit("/", 1)[-1]
                s.attrs["source"] = f"Cnyes:api:v1/fund:{_ep_cn}"
                s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
                return s
        except Exception as e:
            print(f"[_fetch_nav_cnyes] API {url[:60]} ERR: {e}")
    # HTML fallback
    try:
        html_url = f"https://fund.cnyes.com/detail/{code}/Nav"
        _hdr_html = {**HDR, "Referer": "https://fund.cnyes.com/"}
        r = _guarded_http.guarded_get(html_url, headers=_hdr_html, timeout=20,
                         proxies=_proxies(), verify=_ssl_verify())
        print(f"[_fetch_nav_cnyes] HTML {html_url[:80]} → {r.status_code}")
        if r.status_code != 200:
            return None
        m = re.search(r'<script[^>]*id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
                      r.text, re.DOTALL)
        if m:
            try:
                data = json.loads(m.group(1))
                items = _walk_for_nav_items(data)
                s = _parse_nav_json_items(items)
                if not s.empty and len(s) >= 50:
                    s.attrs["source"] = "Cnyes:html:__NEXT_DATA__"
                    s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
                    return s
            except Exception as _e_j:
                print(f"[_fetch_nav_cnyes] __NEXT_DATA__ JSON ERR: {_e_j}")
        s_tbl = _parse_html_nav_table(r.text)
        if isinstance(s_tbl, pd.Series) and not s_tbl.empty:
            s_tbl.attrs["source"] = "Cnyes:html:nav_table"
            s_tbl.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
        return s_tbl
    except Exception as e:
        print(f"[_fetch_nav_cnyes] HTML ERR: {e}")
    return None


def _fetch_nav_moneydj_history(code: str) -> "pd.Series | None":
    """MoneyDJ 多年歷史 NAV 頁面 — v18.284 加 DataDetail（user 提到的嘉實核心 URL）。

    Tries:
      1. fund/djhtm/DataDetail.djhtm?a={code} — user 提到的嘉實標準歷史頁
      2. yp012000 / yp008000 — 境外基金歷史
      3. wb04 — 詳情頁
    """
    _referer = "https://www.moneydj.com/funddj/"
    _hdr = {**HDR, "Referer": _referer}
    urls = [
        f"https://www.moneydj.com/fund/djhtm/DataDetail.djhtm?a={code}",
        f"https://www.moneydj.com/funddj/yp/yp012000.djhtm?a={code}",
        f"https://www.moneydj.com/funddj/yp/yp008000.djhtm?a={code}",
        f"https://tcbbankfund.moneydj.com/funddj/yp/yp012000.djhtm?a={code}",
        f"https://www.moneydj.com/w/wb/wb04.djhtm?a={code}",
        f"https://tcbbankfund.moneydj.com/w/wb/wb04.djhtm?a={code}",
    ]
    for url in urls:
        try:
            r = _guarded_http.guarded_get(url, headers=_hdr, timeout=20,
                             proxies=_proxies(), verify=_ssl_verify())
            print(f"[_fetch_nav_moneydj_history] {url[:80]} → {r.status_code}")
            if r.status_code != 200:
                continue
            r.encoding = "big5"
            s = _parse_html_nav_table(r.text)
            if s is not None and not s.empty and len(s) >= 50:
                # F-PROV-1 phase 16 v19.102 — provenance(動態 host:endpoint)
                _host_mh = url.split("/")[2] if "://" in url else "moneydj"
                _ep_mh = url.split("?")[0].rsplit("/", 1)[-1]
                s.attrs["source"] = f"MoneyDJ:{_host_mh}:{_ep_mh}:nav_history_long"
                s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
                return s
        except Exception as e:
            print(f"[_fetch_nav_moneydj_history] {url[:60]} ERR: {e}")
    return None


def _fetch_nav_fundrich(code: str) -> "pd.Series | None":
    """基富通 FundRich 平台 — v18.284 新增（user 提到）。

    後端 API 串接，前端是 ISIN code 或平台自訂代碼。先試 code 直接打。
    """
    _referer = f"https://www.fundrich.com.tw/fund/{code}"
    _hdr = {**HDR_JSON, "Referer": _referer}
    urls = [
        f"https://www.fundrich.com.tw/api/v1/funds/{code}/nav-history",
        f"https://www.fundrich.com.tw/api/v1/funds/{code}/nav",
        f"https://api.fundrich.com.tw/v1/funds/{code}/nav-history",
    ]
    for url in urls:
        try:
            r = _guarded_http.guarded_get(url, headers=_hdr, timeout=20,
                             proxies=_proxies(), verify=_ssl_verify())
            print(f"[_fetch_nav_fundrich] {url[:80]} → {r.status_code}")
            if r.status_code != 200:
                continue
            data = r.json()
            items = _walk_for_nav_items(data)
            s = _parse_nav_json_items(items)
            if not s.empty and len(s) >= 50:
                # F-PROV-1 phase 16 v19.102 — provenance(Series.attrs)
                _ep_fr = url.split("?")[0].rsplit("/", 1)[-1]
                s.attrs["source"] = f"FundRich:api:v1/funds:{_ep_fr}"
                s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
                return s
        except Exception as e:
            print(f"[_fetch_nav_fundrich] {url[:60]} ERR: {e}")
    return None


def _fetch_nav_fundclear(code: str) -> "pd.Series | None":
    """基金資訊觀測站（FundClear / 投信投顧公會 / 集保）— v18.284 新增（user 提到）。

    台灣所有合法上架基金的官方資料庫。歷史資料是公開 CSV / API。
    """
    _hdr = {**HDR_JSON, "Referer": "https://www.fundclear.com.tw/"}
    urls = [
        # 投信投顧公會 REST endpoints（不同年代 + 端點）
        f"https://announce.fundclear.com.tw/MoPSFundWeb/api/v1/fund/{code}/nav",
        f"https://www.fundclear.com.tw/api/v1/funds/{code}/nav-history",
        f"https://www.fundclear.com.tw/api/v1/funds/{code}/nav",
    ]
    for url in urls:
        try:
            r = _guarded_http.guarded_get(url, headers=_hdr, timeout=20,
                             proxies=_proxies(), verify=_ssl_verify())
            print(f"[_fetch_nav_fundclear] {url[:80]} → {r.status_code}")
            if r.status_code != 200:
                continue
            try:
                data = r.json()
                items = _walk_for_nav_items(data)
                s = _parse_nav_json_items(items)
                if not s.empty and len(s) >= 50:
                    # F-PROV-1 phase 16 v19.102 — provenance(Series.attrs)
                    _host_fc = url.split("/")[2] if "://" in url else "fundclear"
                    s.attrs["source"] = f"FundClear:{_host_fc}:nav_history_long:json"
                    s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
                    return s
            except Exception:
                # CSV fallback
                import io
                try:
                    df = pd.read_csv(io.BytesIO(r.content), encoding="utf-8-sig")
                    items = df.to_dict("records")
                    s = _parse_nav_json_items(items)
                    if not s.empty and len(s) >= 50:
                        _host_fc = url.split("/")[2] if "://" in url else "fundclear"
                        s.attrs["source"] = f"FundClear:{_host_fc}:nav_history_long:csv"
                        s.attrs["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
                        return s
                except Exception as _e_c:
                    print(f"[_fetch_nav_fundclear] CSV parse ERR: {_e_c}")
        except Exception as e:
            print(f"[_fetch_nav_fundclear] {url[:60]} ERR: {e}")
    return None


def _parse_html_nav_table(html: str) -> "pd.Series | None":
    """從 HTML 找含日期 + NAV 數字的 table。寬容多種欄位順序。"""
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return None
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for table in soup.find_all("table"):
        for tr in table.find_all("tr"):
            tds = tr.find_all(["td", "th"])
            if len(tds) < 2:
                continue
            txt_list = [td.get_text(strip=True) for td in tds]
            # 找第一個能解析成日期的 cell + 第一個能解析成 0.01-100000 數字的 cell
            dt = None
            for t in txt_list:
                try:
                    _dt = pd.to_datetime(t)
                    if pd.Timestamp("1990-01-01") < _dt < pd.Timestamp("2100-01-01"):
                        dt = _dt
                        break
                except Exception:
                    continue
            if dt is None:
                continue
            vf = None
            for t in txt_list:
                t2 = t.replace(",", "").replace("元", "").strip()
                try:
                    v = float(t2)
                    if 0.01 < v < 100000:
                        vf = v
                        break
                except Exception:
                    continue
            if vf is not None:
                rows.append((dt, vf))
    if not rows:
        return None
    s = pd.Series([v for _, v in rows], index=pd.DatetimeIndex([d for d, _ in rows]))
    s = s[~s.index.duplicated(keep="last")]
    return s.sort_index() if not s.empty else None


def fetch_nav_history_long(code: str, min_years: int = 10) -> pd.Series:
    """v18.283/284：抓取長期 NAV 歷史（多年）給危機回測等需要長序列的場景。

    Fallback chain (v18.284 加 FundRich + FundClear，CnYES URL 修正)：
      0. 本地 disk cache (cache/nav_history/{code}.json, 24h TTL)
      1. CnYES api.cnyes.com/media/api/v1/fund/{code}/nav  ← 正確 URL
      2. MoneyDJ DataDetail.djhtm + yp012000 等多年歷史頁
      3. 基富通 FundRich API
      4. 投信投顧公會 / FundClear（官方基金資訊觀測站）
      5. 退回 fetch_nav（短期，~30-400 天）

    Returns:
        pd.Series with DatetimeIndex; 空 Series 表示全部來源失敗。
        即使比 min_years 短也回傳（caller 自己判斷涵蓋率）。
    """
    code = str(code or "").strip().upper()
    if not code:
        return pd.Series(dtype=float)

    # 0. Disk cache
    cached = _nav_history_cache_load(code)
    if cached is not None and len(cached) >= 100:
        print(f"[fetch_nav_history_long] {code} cache hit ({len(cached)} 筆)")
        # v19.226 F-PROV-1 B3:disk cache load 後 attrs 不存,補 source(§2.2)
        cached.attrs.setdefault("source", f"Fund:fetch_nav_history_long:disk_cache:{code}")
        cached.attrs.setdefault("fetched_at", pd.Timestamp.now('UTC').isoformat())
        return cached

    # 1. CnYES（user 提到的正確 URL pattern）
    try:
        s = _fetch_nav_cnyes(code)
        if s is not None and not s.empty:
            print(f"[fetch_nav_history_long] {code} CnYES → {len(s)} 筆")
            if len(s) >= 100:
                _nav_history_cache_save(code, s)
                return s
    except Exception as e:
        print(f"[fetch_nav_history_long] CnYES ERR: {e}")

    # 2. MoneyDJ 歷史頁（DataDetail + yp012000 等）
    try:
        s = _fetch_nav_moneydj_history(code)
        if s is not None and not s.empty:
            print(f"[fetch_nav_history_long] {code} MoneyDJ history → {len(s)} 筆")
            if len(s) >= 100:
                _nav_history_cache_save(code, s)
                return s
    except Exception as e:
        print(f"[fetch_nav_history_long] MoneyDJ history ERR: {e}")

    # 3. v18.284: 基富通 FundRich
    try:
        s = _fetch_nav_fundrich(code)
        if s is not None and not s.empty:
            print(f"[fetch_nav_history_long] {code} FundRich → {len(s)} 筆")
            if len(s) >= 100:
                _nav_history_cache_save(code, s)
                return s
    except Exception as e:
        print(f"[fetch_nav_history_long] FundRich ERR: {e}")

    # 4. v18.284: 投信投顧公會 / FundClear（官方）
    try:
        s = _fetch_nav_fundclear(code)
        if s is not None and not s.empty:
            print(f"[fetch_nav_history_long] {code} FundClear → {len(s)} 筆")
            if len(s) >= 100:
                _nav_history_cache_save(code, s)
                return s
    except Exception as e:
        print(f"[fetch_nav_history_long] FundClear ERR: {e}")

    # 5. Fallback：既有 fetch_nav（短期）
    print(f"[fetch_nav_history_long] {code} 長期來源都失敗，退回 fetch_nav 短期")
    s = fetch_nav(code)
    if not s.empty:
        _nav_history_cache_save(code, s)
        # v19.226 F-PROV-1 B3:fallback path 補 source(§2.2 schema-additive,
        # 不蓋過 fetch_nav 已 set 的 source)
        s.attrs.setdefault("source", f"Fund:fetch_nav_history_long:fallback_fetch_nav:{code}")
        s.attrs.setdefault("fetched_at", pd.Timestamp.now('UTC').isoformat())
    return s

class _FetchedDivList(list):
    """`fetch_div` 的回傳（list 子類，形狀不變）；`.skipped`＝被略過列的計數
    （`date_unparsed`／`mmdd_rejected`／`no_amount`），讓呼叫端分得出「頁面沒配息」與「有列被略過」（BL-0071）。"""
    skipped: dict = {}


@register_cache
@_daily_cache  # v19.337 review F:配息為歷史型資料(月/季更),日內不變;空 list 不入 cache
def fetch_div(full_key: str, portal: str = "") -> list:
    _FETCH_DIV_TLS.error = None          # E-5 旁路:本次呼叫的原因,先清掉
    _div_failures: list[str] = []        # E-5 旁路:各網址的失敗原文
    _div_page_ok = False                 # E-5 旁路:至少一個頁面有取回來
    divs = []
    _skipped = {"date_unparsed": 0, "mmdd_rejected": 0, "no_amount": 0}   # BL-0071
    urls = []
    if portal in PORTAL_CFG:
        base = PORTAL_CFG[portal]["base_url"]
        urls.append(base + PORTAL_CFG[portal]["div_path"].format(fk=full_key))
    # DG-2 §10 缺陷 B:同 fetch_nav,不再以 `split("-")[-1]` 的後綴當代碼重試。
    _is_dom = _is_domestic_code(full_key)
    # yp004003 = 境外基金配息頁；境內基金使用 funddividend（子網域通用）
    if not _is_dom:
        urls += [
            f"https://www.moneydj.com/funddj/yf/yp004003.djhtm?a={full_key}",
        ]
    else:
        urls += [
            f"https://tcbbankfund.moneydj.com/funddj/yp/funddividend.djhtm?a={full_key}",
            f"https://www.moneydj.com/funddj/yp/funddividend.djhtm?a={full_key}",
        ]
    for url in urls:
        try:
            # v19.346(第九份 review):同 fetch_nav — raw requests.get 改走
            # fetch_url_with_retry(重試 + 403 降級 + Big5 解碼),None=失敗跳下一源。
            r = fetch_url_with_retry(url, headers=HDR, timeout=20, retries=2)
            if r is None:
                _div_failures.append(f"{url} → 取數失敗({_fail_kind_text()})")
                continue
            soup = BeautifulSoup(r.text, "lxml")
            for tbl in soup.find_all("table"):
                if not any(k in tbl.get_text() for k in ["配息","除息","配發"]): continue
                for row in tbl.find_all("tr")[1:]:
                    cols = [td.get_text(strip=True) for td in row.find_all("td")]
                    if len(cols) >= 2:
                        # BL-0071：不再靜默略過——日期解析失敗／MM/DD 拒收／缺金額各自計數，結尾 log＋掛在回傳 list 的 `.skipped`
                        #（`_FetchedDivList`，list 子類，形狀不變）；不猜日期（含民國年：解析不出就是不收並計數）。
                        _c0 = cols[0].strip()
                        d = None
                        try:
                            if re.match(r"^\d{2}/\d{2}$", _c0):
                                # BL-0061：配息列若只有 MM/DD，pandas 會以「系統今年」補年份（UTC、跨年錯置、可能是未來日）；
                                # 與淨值同一規則（`_mmdd_nearest_candidate`＋台灣今天）；未來／無合法年份 → 該筆不收
                                _today_dv = _tw_today()
                                _cand = _mmdd_nearest_candidate(int(_c0[:2]), int(_c0[3:]), _today_dv)
                                if _cand is None or _cand > _today_dv:
                                    _skipped["mmdd_rejected"] += 1
                                    print(f"[div] MM/DD {_c0} 晚於台灣今天或無合法年份 → 此筆不收")
                                    continue
                                d = pd.Timestamp(_cand)
                            elif re.match(r"^\d{3}/\d{1,2}/\d{1,2}$", _c0):
                                # 民國年（3 位數年份，如 113/12/10）：不猜、不轉換，且不依賴 pandas 版本對它是否拋例外
                                _skipped["date_unparsed"] += 1
                                continue
                            else:
                                d = pd.to_datetime(cols[0])
                        except (ValueError, TypeError, AttributeError, IndexError, KeyError):
                            _skipped["date_unparsed"] += 1
                            continue
                        amt = 0.0
                        try:
                            for c in cols[1:]:
                                nums = re.findall(r"[\d.]+",c.replace(",",""))
                                if nums:
                                    v = float(nums[0])
                                    if 0.0001 < v < 100: amt=v; break
                        except (ValueError, TypeError):
                            amt = 0.0
                        if amt > 0:
                            divs.append({"date":str(d)[:10],"amount":amt})
                        else:
                            _skipped["no_amount"] += 1
            # E-5:頁面取回**且整頁解析跑完沒有拋例外**才算「頁面有取回」;
            # 解析途中拋例外 → 落到下方 except 記原文,不能被當成「不配息」。
            _div_page_ok = True
            if divs: break
        except Exception as e:
            print(f"[div] {e}")
            _div_failures.append(f"{url} → {type(e).__name__}: {e}")
    seen=set(); out=[]
    for d in sorted(divs, key=lambda x:x["date"], reverse=True):
        if d["date"] not in seen: seen.add(d["date"]); out.append(d)
    out = out[:24]
    # v19.163 A1 Phase B 後續 part 2:pandera schema 驗 final contract
    # (list[dict] / 長度 <= 24 / amount > 0 且 < 100 / date unique)
    # schema 違反 = 上游 HTML 解析 bug,當場 raise(§1 Fail Loud)
    from shared.schemas import validate_fund_dividends
    validate_fund_dividends(out)
    # v19.226 F-PROV-1 B2:list-of-dict 每 element 加 source + fetched_at(§2.2)
    # schema-additive,在 validate 後加避免 pandera schema 不認得
    if out:
        _fa = pd.Timestamp.now('UTC').isoformat()
        for _d in out:
            _d["source"] = f"MoneyDJ:fetch_div:{full_key}"
            _d["fetched_at"] = _fa
    elif not _div_page_ok:
        # 沒有任何頁面「取回且解析跑完」→ 是「抓失敗」,不是「這檔沒有配息」(E-5)
        _FETCH_DIV_TLS.error = (f"fetch_div({full_key!r}) 所有配息網址取數或解析失敗:\n"
                                + "\n".join(_div_failures))
    # BL-0071：被略過的列不再沉默——有任何一種就 log 並掛在回傳 list 的 `.skipped`（list 子類，形狀不變）
    out = _FetchedDivList(out)
    out.skipped = dict(_skipped)
    if any(_skipped.values()):
        print(f"[div] {full_key} 略過配息列：日期無法解析 {_skipped['date_unparsed']}、MM/DD 拒收 "
              f"{_skipped['mmdd_rejected']}、無金額 {_skipped['no_amount']}（配息可能不完整，不等於「沒有配息」）")
    return out


def fetch_div_with_error(full_key: str, portal: str = "") -> "tuple[list, str | None]":
    """同 `fetch_div`,另外交出失敗原文(docs/v2/49 §6.3 E-5)。

    走同一個 `fetch_div`(同一層 `_daily_cache`,不另疊快取),回傳 `(list, error)`:
    - 有配息列 → `(list, None)`(可能來自快取命中);
    - 所有網址都**取數失敗或解析拋例外**→ `([], 原因)`,逐行列出每個網址
      (取數失敗附 `kind=` 失敗分類;例外附原文);
    - 至少一個頁面取回且整頁解析跑完、但沒有任何配息列 → `([], None)`。
      ⚠️ 這一種同時涵蓋「這檔真的不配息」與「頁面改版、解析不到」,**本層分辨不出來**;
      `None` 只表示「沒有取數失敗」,不是「確認不配息」。

    讀旁路的前提:空 list 依 `_daily_cache` 預設判準永不入快取,所以回空 list 的
    那一次,`fetch_div` 本體一定在本執行緒剛跑完,`_FETCH_DIV_TLS` 是這一次的值。
    """
    _FETCH_DIV_TLS.error = None          # 先清掉本執行緒殘值,避免讀到上一次的
    out = fetch_div(full_key, portal)
    if out:
        return out, None
    return out, getattr(_FETCH_DIV_TLS, "error", None)



# ════════════════════════════════════════════════════════════
# v11.0 B-9b-6：perf/risk/holdings: _fetch_domestic_perf / fetch_performance_wb01 / fetch_risk_metrics / fetch_holdings
# ════════════════════════════════════════════════════════════

# ════════════════════════════════════════════════════════════
# 指標計算
# ════════════════════════════════════════════════════════════

# ════════════════════════════════════════════════════════════
# 績效評比（wb07.djhtm）: 標準差/Sharpe/Beta/同類排名
# ════════════════════════════════════════════════════════════
def _fetch_domestic_perf(code: str) -> dict:
    """境內基金官方績效 —— **2026-08-11 user 拍板：功能凍結，不再嘗試抓取。**

    ── 為什麼凍結（這段是這個函式原本自己的 docstring 寫的，不是新發現）──
    - `yp020000.djhtm?a=BFxxxx` 要的是**公司代碼**，回的是整家公司旗下**所有基金
      的清單**，Sharpe 欄全顯示 N/A；
    - 境內基金頁**根本沒有 wb01 / wb05 / wb07** → 含息報酬率 / Sharpe 不存在。

    而舊實作卻拿**基金代碼**去打那個需要公司代碼的頁，兩個 base 各一次 ——
    **每檔境內基金每次抓取固定浪費 2 次 MoneyDJ 請求，結果注定是空的**。
    （MoneyDJ 的 robots.txt 明文禁止 LLM/AI 用途，這種註定落空的請求尤其不該送。）

    ── 影響範圍（誠實說明，避免下一個人重新開挖）──
     3-3-3 的 C2 要的是**含息**3 年年化，全站只有 MoneyDJ wb01 提供，而境內頁沒有。
    因此 user 的 5 檔境內持倉（ACCP138 / ACDD01 / ACDD19 / ACTI71 / ACTI94）
    在 3-3-3 顯示 ⬜ **不是暫時性抓取失敗，是這條路本來就不通**。
    `nav_history` 每日累積也救不了 —— 它累的是**純 NAV**，不含息。

    ── 解凍條件（找到任一即可重啟）──
    1. 找到境內基金的**含息**報酬來源（投信官網 / TDCC / SITCA / 投信投顧公會）；
    2. 或改用「NAV + 配息還原」自算含息總報酬，並在 3-3-3 明確標示為自算口徑
       （與境外的 MoneyDJ 官方值不同源，§2.2 須可分辨）；
    3. 或由 user 用對帳單 CSV 匯入含配息的還原淨值。

    Returns:
        `{}` —— 恆定。呼叫端（`fetch_performance_wb01`）行為與凍結前完全一致
        （舊實作實測也一律回空），差別只在**不再送出那 2 次請求**。
    """
    import sys as _sys_dp
    # stderr:Streamlit Cloud 的 log 面板只顯示 stderr(PROCESS.md §4 線上驗收)
    print(f"[domestic_perf] ⏸ {code} 境內官方績效已凍結（MoneyDJ 境內頁無 wb01 "
          f"含息報酬；見本函式 docstring 的解凍條件）→ 不發請求，回空",
          file=_sys_dp.stderr)
    return {}


def _wb_page_urls(code: str, page: str) -> list:
    """MoneyDJ wb 頁(``wb01`` 績效 / ``wb07`` 風險)候選 URL 清單。

    v19.310 Bug B:原本 ``fetch_performance_wb01`` / ``fetch_risk_metrics`` 只試
    ``tcbbankfund`` + ``www.moneydj.com`` 兩個 host,**非合庫的保單基金**(JF/TL/ANZ/FL
    等前綴,以及走安達/Chubb 平台的 AC* 代碼)全 miss → 3Y/5Y/Sortino/同儕排名 連鎖空。

    比照 ``fetch_holdings``(本檔 L906+,已驗證)的保單子網域展開:
    - 基線 host(比照 holdings baseline):``tcbbankfund``(www 在 Cloud 被封,優先它)
      / ``chubb`` / ``taishinlife`` + www;
    - 依 ``_INSURANCE_SUBDOMAIN_HINTS`` 代碼前綴展開 portal 子網域。

    路徑用 ``tcbbankfund`` 既有已驗證的 ``/w/wb/{page}.djhtm`` pattern(www 走
    ``/yp/{page}.djhtm``)。**不發明新 URL**,只把 proven pattern 套到 proven host 集。
    """
    BASE = "https://www.moneydj.com/funddj"
    _cu = (code or "").upper().strip()
    hosts = ["tcbbankfund", "chubb", "taishinlife"]
    for _pfx, _ports in _INSURANCE_SUBDOMAIN_HINTS.items():
        if _cu.startswith(_pfx):
            hosts.extend(_ports)
    _seen: set = set()
    hosts = [h for h in hosts if not (h in _seen or _seen.add(h))]
    urls = [f"https://{h}.moneydj.com/w/wb/{page}.djhtm?a={code}" for h in hosts]
    urls.append(f"{BASE}/yp/{page}.djhtm?a={code}")  # www 走 /yp/(既有 pattern)
    urls.append(  # tcbbankfund 小寫變體(wb01 既有)
        f"https://tcbbankfund.moneydj.com/w/wb/{page}.djhtm?a={(code or '').lower()}")
    return urls


@register_cache
@_daily_cache  # v19.337 review F:MoneyDJ 績效頁月更,日內不變;空/failed dict 不入 cache
def fetch_performance_wb01(code: str) -> dict:
    """
    v13.9: 境外基金用 wb01（含息報酬率），境內基金用 yp020000（績效頁）。
    境內基金 MoneyDJ 根本沒有 wb01 頁面，必須改走不同路徑。
    """
    # 境內基金：用 yp020000 績效頁取代 wb01
    if _is_domestic_code(code):
        return _fetch_domestic_perf(code)
    # 境外基金：正常走 wb01（含息報酬率）
    out = {}
    BASE = "https://www.moneydj.com/funddj"
    # v19.310 Bug B:比照 fetch_holdings 展開保單子網域(原只 tcbbankfund+www)
    urls = _wb_page_urls(code, "wb01")
    PERIOD_MAP = {
        "一個月":"1M","三個月":"3M","六個月":"6M",
        "一年":"1Y","二年":"2Y","三年":"3Y","五年":"5Y",
        "1個月":"1M","3個月":"3M","6個月":"6M",
        "1M":"1M","3M":"3M","6M":"6M","1Y":"1Y","3Y":"3Y","5Y":"5Y",
        "1月":"1M","3月":"3M","6月":"6M",
    }
    for url in urls:
        try:
            hdr_ref = {**HDR, "Referer": f"{BASE}/yp/wb01.djhtm"}
            # v14.1: 用 fetch_url_with_retry，統一 Big5 解碼
            r = fetch_url_with_retry(url, headers=hdr_ref, timeout=25, retries=2)
            if r is None: continue
            soup = BeautifulSoup(r.text, "lxml")

            # ── Strategy 1: row label contains period name ──────
            for tbl in soup.find_all("table"):
                txt = tbl.get_text()
                if "報酬率" not in txt and "績效" not in txt: continue
                for row in tbl.find_all("tr"):
                    cols = [td.get_text(strip=True) for td in row.find_all(["td","th"])]
                    if len(cols) < 2: continue
                    label = cols[0]
                    for period_cn, period_key in PERIOD_MAP.items():
                        if period_cn in label and period_key not in out:
                            for c in cols[1:]:
                                c_c = c.replace("%","").replace(",","").strip()
                                try:
                                    v = float(c_c)
                                    if -99 < v < 500:
                                        out[period_key] = v; break
                                except (ValueError, TypeError, AttributeError, IndexError, KeyError): pass  # smoke-allow-pass — parse best-effort,row invalid skip
            # ── Strategy 2: column headers contain period names ──
            if not out:
                for tbl in soup.find_all("table"):
                    txt = tbl.get_text()
                    if not any(p in txt for p in ["一年","三年","1Y","六個月"]): continue
                    rows = tbl.find_all("tr")
                    if len(rows) < 2: continue
                    # First try last header row
                    for hi in range(min(3, len(rows))):
                        header = [td.get_text(strip=True) for td in rows[hi].find_all(["th","td"])]
                        period_idx = {}
                        for ci, h in enumerate(header):
                            for period_cn, period_key in PERIOD_MAP.items():
                                if period_cn in h and ci not in period_idx:
                                    period_idx[ci] = period_key
                        if len(period_idx) >= 3:
                            # Next row(s) are data
                            for row in rows[hi+1:hi+4]:
                                cells = [td.get_text(strip=True) for td in row.find_all("td")]
                                for ci, period_key in period_idx.items():
                                    if ci < len(cells) and period_key not in out:
                                        c_c = cells[ci].replace("%","").replace(",","").strip()
                                        try:
                                            v = float(c_c)
                                            if -99 < v < 500:
                                                out[period_key] = v
                                        except (ValueError, TypeError, AttributeError, IndexError, KeyError): pass  # smoke-allow-pass — parse best-effort,row invalid skip
                            if out: break

            if out:
                print(f"[wb01 perf] ✅ {out}")
                # F-PROV-1 phase 13 v19.99 — provenance(schema-additive)
                _host_wb = url.split("/")[2] if "://" in url else "moneydj"
                out["source"] = f"MoneyDJ:{_host_wb}:wb01"
                out["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
                break
        except Exception as e:
            print(f"[fetch_perf_wb01] {url[:50]} ERR: {e}")
    return out


@register_cache
@_daily_cache  # v19.337 review F:wb07 風險表月更,日內不變;空/failed dict 不入 cache
def fetch_risk_metrics(code: str) -> dict:
    """
    抓取 MoneyDJ 績效評比頁（wb07.djhtm），回傳：
    {
      "risk_table":   {期間: {標準差, Sharpe, Alpha, Beta, R-squared, Tracking Error, Variance}}
      "peer_compare": {項目: {年平均報酬率, Sharpe, Beta, 標準差, 同類排名...}}
      "yearly_stats": {年份: {年化標準差, Beta, Sharpe Ratio, ...}}
    }
    """
    try:
        BASE = "https://www.moneydj.com/funddj"
        # v19.292: tcbbankfund 優先（www.moneydj.com 在 Streamlit Cloud 被封 → 25s×3 stall）
        # v19.310 Bug B: 比照 fetch_holdings 展開保單子網域(原只 tcbbankfund+www)
        urls = _wb_page_urls(code, "wb07")
        out = {}

        for url in urls:
            # v14.2: Big5 統一解碼
            r = fetch_url_with_retry(url, headers={**HDR, "Referer": f"{BASE}/yp/wb07.djhtm"}, timeout=25, retries=2)
            if r is None: continue
            soup = BeautifulSoup(r.text, "lxml")
            tables = soup.find_all("table")

            for tbl in tables:
                txt = tbl.get_text()
                rows = tbl.find_all("tr")
                if len(rows) < 2: continue

                # ─── 主風險指標表（六個月/一年/三年/五年/十年 × 標準差/Sharpe/Alpha…）──
                # v14.3: 條件擴充 — 近三月/近3月 都算，且 Sharpe 是數字不受 Big5 影響
                if ("標準差" in txt or "Sharpe" in txt) and (
                    "一年" in txt or "三年" in txt or
                    "近三月" in txt or "近3月" in txt or "六個月" in txt
                ):
                    # v14.3: 加入所有實際出現的期間名稱（Big5 解碼後確認）
                    PERIODS = [
                        "近三月","近3月","三個月","六個月","近六月",  # 短期
                        "一年","二年","三年","五年","十年",            # 長期
                        "近一年","近三年","近五年",                    # 另一種寫法
                        "一個月","三個月","六個月",                   # 全寫
                    ]
                    # Find the header row that contains period names
                    hdr_idx = None
                    for ri, row in enumerate(rows):
                        cells_txt = [td.get_text(strip=True) for td in row.find_all(["th","td"])]
                        if any(p in cells_txt for p in PERIODS):
                            hdr_idx = ri; break
                    if hdr_idx is None: continue
                    hdr_cells = [td.get_text(strip=True) for td in rows[hdr_idx].find_all(["th","td"])]
                    # Map column index → period name
                    col_period = {}
                    for ci, h in enumerate(hdr_cells):
                        if h in PERIODS: col_period[ci] = h
                    if not col_period: continue
                    periods_found = list(col_period.values())
                    risk_table = {p: {} for p in periods_found}
                    for row in rows[hdr_idx+1:]:
                        cols = [td.get_text(strip=True) for td in row.find_all("td")]
                        if not cols or len(cols) < 2: continue
                        metric = cols[0]
                        if not metric: continue
                        for ci, period in col_period.items():
                            if ci < len(cols):
                                v_s = cols[ci].replace(",","").strip()
                                # v13: 用 safe_float 取代裸 float()
                                _sf = safe_float(v_s)
                                risk_table[period][metric] = _sf if _sf is not None else cols[ci]
                    if any(risk_table[p] for p in periods_found):
                        out["risk_table"] = risk_table
                        print(f"[risk_metrics] 風險指標 {periods_found}")
                        # v19.346(第九份 review):metric 鍵直取 cols[0] 無預期集
                        # 驗證 — MoneyDJ 改 row 標籤時 clean_risk_table NUMERIC 集
                        # 與 UI 查「標準差/Sharpe」會靜默落空。不 raise(其餘指標
                        # 仍可用),缺核心鍵時掛旗標 + loud log(§1)。
                        _metrics_seen = {m for p in periods_found
                                         for m in risk_table[p]}
                        if not (_metrics_seen & {"標準差", "Sharpe", "夏普值"}):
                            out["risk_table_missing_core"] = True
                            print(f"[risk_metrics] ⚠️ 解析到 {len(_metrics_seen)} 個指標"
                                  f"但無核心鍵(標準差/Sharpe)— 版型可能已變,"
                                  f"實得: {sorted(_metrics_seen)[:6]}")

                # ─── 同類比較表（peer_compare）─────────────────────────
                elif ("同投資類型" in txt or "同投資區域" in txt or "同類" in txt) and "報酬" in txt:
                    # Try to find header row (3+ cells)
                    hdr_idx = None
                    for ri, row in enumerate(rows):
                        cells = row.find_all(["th","td"])
                        if len(cells) >= 3:
                            hdr_idx = ri; break
                    if hdr_idx is None: continue
                    hdr = [td.get_text(strip=True) for td in rows[hdr_idx].find_all(["th","td"])]
                    peer = {}
                    for row in rows[hdr_idx+1:]:
                        cols = [td.get_text(strip=True) for td in row.find_all("td")]
                        if not cols or len(cols) < 2: continue
                        row_key = cols[0]
                        if not row_key: continue
                        row_data = {}
                        for i in range(1, len(cols)):
                            h = hdr[i] if i < len(hdr) else f"col{i}"
                            v_s = cols[i].replace(",","").strip()
                            try: row_data[h] = float(v_s.replace("%",""))
                            except Exception: row_data[h] = cols[i]
                        if row_data: peer[row_key] = row_data
                    if peer:
                        out["peer_compare"] = peer
                        print(f"[risk_metrics] 同類比較 {list(peer.keys())[:3]}")

                # ─── 年度統計（2020-2025）────────────────────────────
                elif "年化標準差" in txt and any(str(y) in txt for y in range(2019,2027)):
                    hdr_idx = None
                    for ri, row in enumerate(rows):
                        cells = [td.get_text(strip=True) for td in row.find_all(["th","td"])]
                        if any(c.isdigit() and 2018 <= int(c) <= 2030 for c in cells):
                            hdr_idx = ri; break
                    if hdr_idx is None: continue
                    hdr = [td.get_text(strip=True) for td in rows[hdr_idx].find_all(["th","td"])]
                    years = [h for h in hdr if h.isdigit() and 2018 <= int(h) <= 2030]
                    yearly = {}
                    for row in rows[hdr_idx+1:]:
                        cols = [td.get_text(strip=True) for td in row.find_all("td")]
                        if not cols or len(cols) < 2: continue
                        metric_name = cols[0]
                        if not metric_name: continue
                        for i, yr in enumerate(years):
                            if yr not in yearly: yearly[yr] = {}
                            if i+1 < len(cols):
                                try: yearly[yr][metric_name] = float(cols[i+1])
                                except Exception: yearly[yr][metric_name] = cols[i+1]
                    if yearly:
                        out["yearly_stats"] = yearly
                        print(f"[risk_metrics] 年度統計 {list(yearly.keys())}")

            if out:
                # F-PROV-1 phase 13 v19.99 — provenance(schema-additive)
                _host_wb07 = url.split("/")[2] if "://" in url else "moneydj"
                out["source"] = f"MoneyDJ:{_host_wb07}:wb07"
                out["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
                break  # Got data from first working URL
        return out
    except Exception as e:
        print(f"[fetch_risk_metrics] {e}")
        return {}




# ════════════════════════════════════════════════════════════
# 持股（yp013001.djhtm）: 產業配置 + 前10大持股
# ════════════════════════════════════════════════════════════
@register_cache
@_daily_cache  # v19.250 R20:MoneyDJ 持股月更新,改日 cache(保存當日,隔日 TW 午夜 miss 重抓)
def fetch_holdings(code: str) -> dict:
    """
    抓取 MoneyDJ 持股頁，回傳：
    {
      "data_date":   "2026/01",
      "sector_alloc": [{"name": str, "pct": float, "amount": float}],
      "top_holdings": [{"name": str, "sector": str, "pct": float}],
    }
    """
    import sys as _sys_h
    try:
        # v14.5 + v19.251 R21 + v19.252 R22:擴大 fallback chain + 保險平台子網域
        # User 反饋(R22):R21 6 URL 對保險平台代碼(JFZN3/TLZF9/FLFM1 等)仍空,
        # 比照 _src_insurance_subdomain_nav(sources.py L2406-2473)依代碼前綴展開
        # _INSURANCE_SUBDOMAIN_HINTS portal,套到 yp013xxx 頁。
        # NAS proxy 已內建於 fetch_url_with_retry → infra.proxy.fetch_url。
        _code_up = (code or "").upper().strip()
        # v19.500:不再單猜境內/境外 → **兩變體都試**(prefix 分類對組合/保單基金會猜錯:
        # ACCP∈_DOMESTIC_PREFIXES→yp013000,但實際持股頁確認為 yp013001,見
        # tests/test_fetch_holdings_multi_asset.py。NAV 早就兩頁都試(get_page_types_to_try),
        # 持股卻只試一個 → user 2026-08-21 回報 ACCP138/ALZF9/PYZW3 持股全空)。較可能的
        # 變體排前、命中即 break → happy-path 無延遲增加;失敗才多試另一變體。
        _primary = "yp013000" if _is_domestic_code(_code_up) else "yp013001"
        _hold_pages = [_primary, "yp013001" if _primary == "yp013000" else "yp013000"]
        # 基線:4 host × 2 變體(變體外層,故 primary 的 4 host 先試)+ wq06 替代頁 × 2
        _hold_urls = []
        for _hp in _hold_pages:
            _hold_urls.append(f"https://tcbbankfund.moneydj.com/funddj/yp/{_hp}.djhtm?a={code}")
            _hold_urls.append(f"https://chubb.moneydj.com/funddj/yp/{_hp}.djhtm?a={code}")
            _hold_urls.append(f"https://www.moneydj.com/funddj/yp/{_hp}.djhtm?a={code}")
            _hold_urls.append(f"https://taishinlife.moneydj.com/funddj/yp/{_hp}.djhtm?a={code}")
        _hold_urls.append(f"https://www.moneydj.com/funddj/wq/wq06.djhtm?a={code}")
        _hold_urls.append(f"https://tcbbankfund.moneydj.com/funddj/wq/wq06.djhtm?a={code}")
        # v19.252 R22:依 _INSURANCE_SUBDOMAIN_HINTS 前綴展開 portal 子網域 yp013xxx 頁
        # JF→jpmorgan/jpmf/jpmfund;TL→tlife/twlife/taiwanlife;FL→franklintem/franklin;
        # CT→cathaylife/ctbclife/ctlife;NS→nanshan;FS→fubonlife;...
        # 同時對 wq06 替代頁也展開(部分 fund 走 /w/wq 路徑)。
        _ins_portals: list = []
        for _pfx, _portals in _INSURANCE_SUBDOMAIN_HINTS.items():
            if _code_up.startswith(_pfx):
                _ins_portals.extend(_portals)
        # 去重保序
        _seen_p: set = set()
        _ins_portals = [p for p in _ins_portals if not (p in _seen_p or _seen_p.add(p))]
        for _p in _ins_portals:
            for _hp in _hold_pages:                       # v19.500:子網域也兩變體都試
                _hold_urls.append(
                    f"https://{_p}.moneydj.com/funddj/yp/{_hp}.djhtm?a={code}")
            _hold_urls.append(
                f"https://{_p}.moneydj.com/w/wq/wq06.djhtm?a={code}")
        r = None
        _winning_url = ""
        _attempts: list = []  # 診斷:每個 URL 試了什麼結果
        for _hu in _hold_urls:
            try:
                _r = fetch_url_with_retry(_hu, headers=HDR, timeout=20, retries=2)
                _len = len(_r.text) if _r is not None else 0
                _attempts.append({"url": _hu, "status": "ok" if _r else "no_resp", "len": _len})
                if _r is not None and _len > 500:
                    r = _r
                    _winning_url = _hu
                    print(f"[holdings:{code}] ✅ {_hu[:60]}... len={_len}",
                          file=_sys_h.stderr)
                    break
            except Exception as _e:
                _attempts.append({"url": _hu, "status": f"err:{type(_e).__name__}", "len": 0})
                print(f"[holdings:{code}] ❌ {_hu[:60]}... {type(_e).__name__}: {_e}",
                      file=_sys_h.stderr)
        if r is None:
            # Fail Loud(§1):列出全部嘗試的 URL 給 audit
            print(f"[holdings:{code}] 全 {len(_hold_urls)} 候選 URL 失敗:"
                  f"{[(a['status'], a['len']) for a in _attempts]}",
                  file=_sys_h.stderr)
            # v19.285:逐 URL 明細(原本只留一行摘要,attempts 算出來卻沒進 diag,
            # UI 看不到「哪個 host 回什麼」→ 補進 diag,banner 才有 audit 價值)
            _diag = [f"MoneyDJ｜{len(_hold_urls)} 候選 URL 全失敗:"]
            for _a in _attempts:
                _host = _a["url"].split("/")[2] if "://" in _a["url"] else _a["url"]
                _diag.append(f"  · {_host} → {_a['status']} (len={_a['len']})")
            # v19.276 fallback:MoneyDJ 全失敗 → 試 cnyes 持股 API
            _cy = fetch_holdings_cnyes(code, diag=_diag)
            if _cy.get("top_holdings") or _cy.get("sector_alloc"):
                _cy["diag"] = _diag
                print(f"[holdings:{code}] ↩ cnyes fallback 命中(MoneyDJ 全失敗)",
                      file=_sys_h.stderr)
                return _cy
            # v19.278 fallback:cnyes 也空 → 試 Morningstar(保單/FoF 代碼專用)
            _ms = fetch_holdings_morningstar(code, diag=_diag)
            if _ms.get("top_holdings") or _ms.get("sector_alloc"):
                _ms["diag"] = _diag
                print(f"[holdings:{code}] ↩ Morningstar fallback 命中(MoneyDJ+cnyes 全失敗)",
                      file=_sys_h.stderr)
                return _ms
            return {"source": "MoneyDJ:all_failed",
                    "attempts": _attempts,
                    "diag": _diag,
                    "fetched_at": pd.Timestamp.now('UTC').isoformat()}
        soup = BeautifulSoup(r.text, "lxml")
        out = {}

        for tbl in soup.find_all("table"):
            txt = tbl.get_text()

            # ── 產業配置 ──
            # v19.249 R18 bug fix:原寫死 keyword 「資訊科技/工業/金融」只覆蓋股票型 sector,
            # multi-asset fund(ACCP138 等)的 asset class「全球股票/投資等級債券/現金與約當現金」
            # 完全 0 命中 → sector_alloc 沒抓 → out 空 → AI 顯示「MoneyDJ 未提供持股」。
            # 改用結構性偵測:含 sector 類 header(產業/資產類別/類別/地區)+ 比例 + 無投資名稱
            # column(避免吃到 top_holdings table)。對齊 SSOT 結構契約而非 hardcoded names。
            _SECTOR_HEADER_KW = ("產業", "産業", "資產類別", "類別", "地區")  # 涵蓋股票/多重資產/區域
            _has_sector_header = any(kw in txt for kw in _SECTOR_HEADER_KW)
            _has_pct_header = "比例" in txt
            _has_top_holdings_marker = "投資名稱" in txt
            if _has_sector_header and _has_pct_header and not _has_top_holdings_marker:
                rows = tbl.find_all("tr")
                sectors = []
                # MoneyDJ table rule: row0=title(colspan), row1=colheader, row2+=data
                # MUST skip row0 (title) AND row1 (column headers) → start from rows[2:]
                _SKIP_KW = ("資料日期","産業","投資名稱","比例","投資金額","名稱",
                            "Fund","月份","持股","類別","資料月份","日期")
                for row in rows[2:]:
                    cols = [td.get_text(strip=True) for td in row.find_all("td")]
                    if len(cols) >= 2:
                        name = cols[0].strip()
                        # Skip header-like or empty rows
                        if not name or any(kw in name for kw in _SKIP_KW): continue
                        if len(name) > 25: continue   # real sector names ≤ 25 chars
                        # Find pct: last column containing a number
                        pct = 0.0
                        amount = 0.0
                        for c in reversed(cols[1:]):
                            try:
                                pct = float(c.replace("%","").replace(",","").strip())
                                if 0 < pct < 100: break
                            except (ValueError, TypeError, AttributeError, IndexError, KeyError): pass  # smoke-allow-pass — parse best-effort,row invalid skip
                        if len(cols) >= 3:
                            try: amount = float(cols[1].replace(",","").replace("%",""))
                            except (ValueError, TypeError, AttributeError, IndexError, KeyError): pass  # smoke-allow-pass — parse best-effort,row invalid skip
                        if pct > 0 and name:
                            sectors.append({"name": name, "amount": amount, "pct": pct})
                if sectors:
                    out["sector_alloc"] = sectors
                    print(f"[holdings] 產業 {len(sectors)} 類")
                    # v19.346(第九份 review):rows[2:] 定位法解析無總和 sanity —
                    # 版型漂移(吃錯欄/漏列)時比例悄悄失真。Σpct 合理帶 [95,105]%
                    # (容忍現金截尾/四捨五入)。超帶**不丟資料**(§1 不掩蓋也不誤殺:
                    # 多重資產/部分揭露基金可合法超帶),掛旗標+log 供診斷/AI 端判讀。
                    _pct_sum = sum(s["pct"] for s in sectors)
                    if not (95.0 <= _pct_sum <= 105.0):
                        out["sector_alloc_sum_pct"] = round(_pct_sum, 2)
                        out["sector_alloc_sum_suspect"] = True
                        print(f"[holdings] ⚠️ 產業比例總和 {_pct_sum:.1f}% 超出 [95,105]"
                              f" — 版型可能漂移或僅部分列,pct 判讀保留")

            # ── 前10大持股 ──
            # v19.249 R18:加「目前無資料」explicit skip 避免日後 parser 誤吃空表 garbage
            if "目前無資料" in txt and "投資名稱" in txt:
                print("[holdings] top_holdings 表存在但顯示「目前無資料」(multi-asset / 透明度不足 fund 常態)")
                continue
            if "投資名稱" in txt and "比例" in txt:
                rows = tbl.find_all("tr")
                holdings = []
                # MoneyDJ: row0=title, row1=column headers, row2+=data → rows[2:]
                _SKIP_H = ("資料日期","投資名稱","比例","産業","持股","金額","名稱",
                           "月份","資料月份","日期","Fund","순위","排名")
                for row in rows[2:]:
                    cols = [td.get_text(strip=True) for td in row.find_all("td")]
                    if len(cols) >= 2:
                        raw = cols[0].strip()
                        # Skip header-like rows
                        if not raw: continue
                        if any(kw in raw for kw in _SKIP_H): continue
                        if len(raw) > 60: continue    # long = still a header or garbage
                        # Find pct: last numeric column
                        pct_txt = ""
                        for c in reversed(cols):
                            c2 = c.replace("%","").strip()
                            try:
                                v = float(c2)
                                if 0 < v < 100:
                                    pct_txt = c2; break
                            except (ValueError, TypeError, AttributeError, IndexError, KeyError): pass  # smoke-allow-pass — parse best-effort,row invalid skip
                        # 格式: "NVIDIA CORP,資訊科技" or just "NVIDIA CORP"
                        parts = raw.split(",", 1)
                        name   = parts[0].strip()
                        sector = parts[1].strip() if len(parts) > 1 else ""
                        # Also try splitting by known sector keywords for TW domestic funds
                        if not sector and len(parts) == 1:
                            for _sk in ["資訊科技","金融","工業","非必需消費","健康護理",
                                        "通訊服務","能源","必需消費","材料","公用事業",
                                        "房地產","流動資金","原物料","其他"]:
                                if _sk in name:
                                    idx_sk = name.index(_sk)
                                    sector = name[idx_sk:]
                                    name   = name[:idx_sk].strip()
                                    break
                        try:
                            pct = float(pct_txt)
                            if name and pct > 0:
                                holdings.append({"name": name, "sector": sector, "pct": pct})
                        except (ValueError, TypeError, AttributeError, IndexError, KeyError): pass  # smoke-allow-pass — parse best-effort,row invalid skip
                if holdings:
                    out["top_holdings"] = holdings[:10]
                    print(f"[holdings] 前10大持股 {len(out['top_holdings'])} 筆")

        # 資料日期
        import re as _re
        full_txt = soup.get_text()
        dm = _re.search(r"資料月份[:：]\s*(\d{4}/\d{2})", full_txt)
        if dm: out["data_date"] = dm.group(1)

        # F-PROV-1 phase 13 v19.99 — provenance(schema-additive,僅實際拿到資料時寫入)
        if out:
            # v19.500:兩變體都試後,provenance 記**實際命中**的那頁(_hold_page 已移除)
            _won_page = ("yp013000" if "yp013000" in _winning_url
                         else "yp013001" if "yp013001" in _winning_url else "wq06")
            out["source"] = f"MoneyDJ:yp:{_won_page}"
            out["fetched_at"] = pd.Timestamp.now('UTC').isoformat()
        # v19.276 fallback:MoneyDJ 頁抓到但無持股(multi-asset / FoF 透明度不足 /
        # parser 0 命中)→ 試 cnyes 持股 API。命中則整包以 cnyes 為準(provenance
        # 一致),不與 MoneyDJ 空殼合併以免血緣混淆(§2.2)。
        if not (out.get("top_holdings") or out.get("sector_alloc")):
            _host = _winning_url.split("/")[2] if "://" in _winning_url else _winning_url
            _n_tbl = len(soup.find_all("table"))
            _diag2 = [
                f"MoneyDJ｜{_host} 抓到頁(len={len(r.text)}, {_n_tbl} 個 table)"
                "但 parser 0 命中(multi-asset / FoF / 透明度不足 / 表格結構未涵蓋)",
            ]
            _cy = fetch_holdings_cnyes(code, diag=_diag2)
            if _cy.get("top_holdings") or _cy.get("sector_alloc"):
                _cy["diag"] = _diag2
                print(f"[holdings:{code}] ↩ cnyes fallback 命中(MoneyDJ 頁無持股)",
                      file=_sys_h.stderr)
                return _cy
            # v19.278:cnyes 也空 → 試 Morningstar(保單/FoF 代碼專用)
            _ms = fetch_holdings_morningstar(code, diag=_diag2)
            if _ms.get("top_holdings") or _ms.get("sector_alloc"):
                _ms["diag"] = _diag2
                print(f"[holdings:{code}] ↩ Morningstar fallback 命中(MoneyDJ 頁無持股)",
                      file=_sys_h.stderr)
                return _ms
            # v19.280:全鏈空 → diag 掛回 out,讓 UI 看得到「試了哪些源、各回什麼」
            out["diag"] = _diag2
        return out
    except Exception as e:
        # v19.286:原本 bare return {} 讓整條 diag 機制失去意義 —— UI 只看到
        # 「來源=—、無 diag」,user 會誤判成「線上仍為舊版」,實際是這裡拋了例外
        # 被吞掉。改帶 diag,讓例外本身變成可 audit 的訊息(§1 Fail Loud)。
        print(f"[fetch_holdings] {e}", file=_sys_h.stderr)
        return {"source": "MoneyDJ:exception",
                "diag": [f"MoneyDJ｜抓取過程拋出例外:{type(e).__name__}: {e}"],
                "fetched_at": pd.Timestamp.now('UTC').isoformat()}



# ════════════════════════════════════════════════════════════
# v11.0 B-9b-6：fetch_fund_by_key / fetch_fund_by_code
# ════════════════════════════════════════════════════════════

# ════════════════════════════════════════════════════════════
# 主入口：full_key → 淨值 + 配息 +

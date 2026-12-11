"""repositories/policy/_helpers.py — 共用 helpers(B2 拆自 policy_repository v19.206).

從原 1372 LOC god module 拆出 v1 + v2 共用的 module-level constants / 例外 /
gspread retry helper / Google client 建立 / `_*` normalization helpers。

v1.py + v2.py 都從本檔 import,規避 P2-4 v19.199 revert 主因(`from X import *`
不取 `_*`,v2 用到 v1 的 `_normalize_*` 私函必須 explicit import — 集中後省解耦)。
"""
from __future__ import annotations

import math
import sys
from typing import Any, Iterable, Optional

import pandas as pd

# v19.385 T2a:gspread 429 偵測 + 退避迴圈收 L0 infra(與 snapshot_repository 去重)。
# 保留私名 `_is_quota_error` 供既有 caller / test(from policy_repository import _is_quota_error)。
from infra.gspread_retry import (
    is_quota_error as _is_quota_error,
    with_quota_retry as _shared_quota_retry,
)


REQUIRED_COLS: tuple[str, ...] = (
    "policy_id",
    "policy_name",
    "fund_url",
    "invest_twd",
    "invest_date",
    "currency",
    "fx_at_buy",
    "notes",
)

# P3：選填欄，舊 Sheet 沒這欄也能讀寫
# v18.183：新增 div_cash_pct / avg_nav_with_div —— 接在尾端（既有欄位位置不變、
# 純追加），讓 T7 設定的「現金給付%」「含息成本」也能存進 v1 保單分頁 + 全部讀回不掉。
OPTIONAL_COLS: tuple[str, ...] = (
    "policy_tier",       # "core" / "satellite" / ""，控制保單級配置統計
    "div_cash_pct",      # v18.183: 配息現金給付% (0~100)
    "avg_nav_with_div",  # v18.183: 平均買入含息單位成本（對帳單欄(10)）
    # v18.198：把完整成本基礎也存進保單分頁（寫入時從 t7_ledgers 帶出），讓保單分頁
    # 自成完整、不再「存檔資料沒有全部」（原本這三欄只在 _T7_State / _持倉總覽）。
    "avg_nav",           # v18.198: 平均買入淨值（cost_unit）
    "fx_avg",            # v18.198: 平均買入匯率（fx_avg）
    "units",             # v18.198: 持有單位數
)

ALL_COLS: tuple[str, ...] = REQUIRED_COLS + OPTIONAL_COLS

DEFAULT_WORKSHEET = "Policies"

_SCOPES = (
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
)


class PolicySheetError(Exception):
    """所有 policy_store 對外丟出的錯誤都用這個 class。"""


def describe_sheet_exc(e: BaseException, sheet_id: str = "") -> str:
    """§1:把 gspread 例外轉成**永不空白且可行動**的訊息。

    gspread 6.x `Client.open_by_key` 對 HTTP **403 FORBIDDEN** 會 `raise PermissionError`
    (**無參數**)→ `str(PermissionError())` 為空字串 → 呼叫端 `f"...：{e}"` 訊息全白,
    使用者只看到「列 worksheets 失敗:」後面沒東西,不知道發生什麼、也不知道怎麼修
    (2026-08-11 線上事故;三 AI 對抗查證 byte-for-byte 重現)。本函式一律帶出型別名 +
    對 403/404/429 給可行動指示,永不空白。
    """
    _name = type(e).__name__
    _base = f"{_name}: {e}".rstrip("：: ").strip() or _name    # str(e) 空 → 只留型別名(不留孤冒號)
    try:
        from infra.gspread_retry import is_quota_error as _iq
        _is_quota = _iq(e)
    except Exception:  # noqa: BLE001
        _s = str(e)
        _is_quota = "429" in _s or "Quota exceeded" in _s
    if isinstance(e, PermissionError) or "PermissionError" in _name:
        _hint = "(403 權限不足:把這張 Sheet 分享給 Service Account 的 client_email(檢視即可),或確認登入帳號有存取權)"
    elif "SpreadsheetNotFound" in _name or "NotFound" in _name:
        _hint = "(404 找不到:確認 sheet_id 是否正確、或該檔已被刪除/移動)"
    elif _is_quota:
        _hint = "(429 配額超載:等 30~60 秒待配額重置再試)"
    else:
        _hint = ""
    _sid = f"(ID {sheet_id[:12]}…)" if sheet_id else ""
    return f"{_base}{_hint}{_sid}"


# v18.152：Google Sheets API 429 配額退避。v2 編輯介面進場一次就 1 + 2N reads（N=保單數），
# 容易爆配額。本層所有 gspread 呼叫應走 _with_quota_retry。
# ⚠️ 2026-09-28 措辭更正（客戶裁示；只改措辭，程式邏輯一個字沒動）：本行原寫
# ~~「每 user 每分鐘 60 reads」~~，把一個**未經一手查證**的數字寫成了事實。
# 現行讀法：「每使用者每專案每分鐘 60 次讀取」**未經一手查證，僅供參考**，不是硬門檻、不是驗收標準
# —— 2026-09-28 再查仍沒讀到一手官方頁面（本環境 egress proxy 擋掉 developers.google.com），
# 數值取自搜尋摘要。同一則揭露另見 `infra/gspread_retry.py` 的配額維度註記
# 與 `repositories/policy_supplement_repository.py::REFERENCE_READ_QUOTA_NOTE`。
# v18.253：起點 1→2s（給 Google quota 視窗多一拍 reset），總等待 15s→30s。
# v19.385 T2a：偵測 + 迴圈收 infra.gspread_retry；退避節奏 _QUOTA_BACKOFFS 仍本層專屬
# （30s，snapshot 為 15s，值不同不合併，§8.4）。
_QUOTA_BACKOFFS: tuple[float, ...] = (2.0, 4.0, 8.0, 16.0)


def _is_worksheet_not_found(exc: BaseException) -> bool:
    """v18.253：偵測 gspread WorksheetNotFound（duck-typed，避免依賴
    gspread.exceptions 容版差）。配合 write_policy_v2 區分「分頁不存在」與
    「429 quota」: 後者重試，前者才 add_worksheet — 杜絕「429 誤判成不存在
    → addSheet 撞 400 Invalid」連鎖崩潰。

    同時吃 class name 與 message string，相容 gspread 真實例外與測試環境的
    `Exception("WorksheetNotFound")` 模擬慣例。"""
    return (type(exc).__name__ == "WorksheetNotFound"
            or "WorksheetNotFound" in str(exc))


def _with_quota_retry(call, *args, **kwargs):
    """policy 層 gspread 退避（節奏 _QUOTA_BACKOFFS=30s）；邏輯委派 infra.gspread_retry。"""
    return _shared_quota_retry(call, *args, backoffs=_QUOTA_BACKOFFS, **kwargs)


# ──────────────────────────────────────────────────────────────────────
# 連線：lazy import，避免測試環境/未安裝套件時 import 失敗
# ──────────────────────────────────────────────────────────────────────
def _coerce_sa_credentials(credentials: Any) -> dict:
    """把 secrets 讀到的 Service Account 憑證正規化成 dict。

    secrets 實務上會出現兩種寫法,兩種都要吃:
      1. **TOML 表格**(建議):`[google_service_account]` 底下逐欄 → Mapping
      2. **JSON 字串**:整份 service-account JSON 塞給一個 key → str

    ⚠️ 本函式的所有錯誤訊息**不得帶出 credentials 內容**(裡面有 private_key)。
       只講「形狀不對」與「該怎麼改」。
    """
    import json as _json

    if credentials is None or credentials == "":
        raise PolicySheetError(
            "找不到 Service Account 憑證 —— secrets 的 `google_service_account` 是空的。")

    # 字串形狀先攔:`dict("...")` 對字串會拋 ValueError,那正是本次線上事故的來源。
    if isinstance(credentials, str):
        try:
            _parsed = _json.loads(credentials)
        except ValueError as e:
            raise PolicySheetError(
                "`google_service_account` 是字串,但不是合法 JSON。"
                "建議改成 TOML 表格:第一行寫 `[google_service_account]`,"
                "下面逐欄列 type / project_id / private_key / client_email 等;"
                "private_key 用三引號並保留 \\n 換行。"
            ) from e
        if not isinstance(_parsed, dict):
            raise PolicySheetError(
                "`google_service_account` 解析後不是 JSON 物件,無法當成憑證。")
        return _parsed

    # 其餘一律交給 `dict()` —— 刻意**不用** `isinstance(..., Mapping)`:
    # Streamlit 的 `st.secrets[...]` 回的是自家 AttrDict,是否註冊為
    # `collections.abc.Mapping` 子類屬其內部實作、無公開契約。改用 isinstance
    # 會讓「設定正確的 TOML 表格」使用者反而壞掉。呼叫端原本就是 `dict(...)`,
    # 沿用同一條路 = 對既有正確設定零行為改變。
    try:
        return dict(credentials)
    except (TypeError, ValueError) as e:
        raise PolicySheetError(
            f"`google_service_account` 的型別是 {type(credentials).__name__},"
            "無法當成 Service Account 憑證 —— 請改成 TOML 表格 "
            "`[google_service_account]`,或整份 service-account JSON 字串。"
        ) from e


def get_gspread_client(credentials: Any) -> Any:
    """
    用 Service Account 憑證換一個已授權的 gspread Client。

    credentials: `st.secrets["google_service_account"]` 的原值。
                 Mapping 或 JSON 字串皆可(見 `_coerce_sa_credentials`);
                 必含 type / project_id / private_key / client_email 等欄位。

    ⚠️ 為什麼形狀正規化要收在這裡(§1 Fail Loud):
       呼叫端原本寫 `get_gspread_client(dict(_gsa_secret))` —— secrets 若是字串形狀,
       `dict("...")` 會在**進入本函式之前**就拋 ValueError,而 Streamlit Cloud 為防洩密
       會把例外訊息整段遮蔽,使用者只看到一個沒有任何線索的紅框、也不知道該去改哪裡。
       收進來才給得出可行動的訊息,且訊息本身不含任何憑證內容。
    """
    creds_map = _coerce_sa_credentials(credentials)
    if not creds_map.get("client_email"):
        raise PolicySheetError(
            "Service Account credentials 缺 client_email 欄位 —— "
            "請確認貼進 secrets 的是完整的 service-account JSON(不是 OAuth client 的那份)。")

    try:
        import gspread  # type: ignore
        from google.oauth2.service_account import Credentials  # type: ignore
    except ImportError as e:
        raise PolicySheetError(
            f"gspread / google-auth 未安裝：{e}；請 `pip install gspread google-auth`"
        ) from e

    try:
        creds = Credentials.from_service_account_info(creds_map, scopes=list(_SCOPES))
        return gspread.authorize(creds)
    except Exception as e:
        raise PolicySheetError(f"Service Account 授權失敗：{e}") from e


def get_gspread_client_from_oauth(user_credentials: Any) -> Any:
    """
    P4: 從 oauth_helper.build_credentials_from_tokens() 拿到的 google.oauth2.credentials.Credentials
    建一個 gspread Client。

    user_credentials: google.oauth2.credentials.Credentials 物件（已含 access_token + refresh_token）
    """
    if user_credentials is None:
        raise PolicySheetError("user_credentials 為 None；先完成 OAuth flow")

    try:
        import gspread  # type: ignore
    except ImportError as e:
        raise PolicySheetError(f"gspread 未安裝：{e}；請 `pip install gspread`") from e

    try:
        return gspread.authorize(user_credentials)
    except Exception as e:
        raise PolicySheetError(f"OAuth Credentials 授權失敗：{e}") from e


# ──────────────────────────────────────────────────────────────────────
# 內部工具
# ──────────────────────────────────────────────────────────────────────
def _open_worksheet(client: Any, sheet_id: str, worksheet: str = DEFAULT_WORKSHEET) -> Any:
    try:
        sh = client.open_by_key(sheet_id)
        return sh.worksheet(worksheet)
    except Exception as e:
        raise PolicySheetError(f"開啟 Sheet/{worksheet} 失敗：{e}") from e


# ──────────────────────────────────────────────────────────────────────
# invest_twd（保單投入本金）解析 — §1 Fail Loud：不可靜默歸零
#
# 背景：本欄原本「無法解析一律回 0」，Sheet 打成 `NT$1,000` / `1000元` 等寫法
# 時，該檔基金會在「投入本金」「核心%」「月配息」「回撤權重」全數消失，而畫面
# 上零提示 —— 使用者只能一格一格對才找得出是哪一列。
#
# 現行處置（維持 int 回傳型別，零 caller 破壞）：
#   1. `parse_invest_twd()` 純函式回 (值, 失敗原因)，可單測、可被上層決定 fallback
#   2. `_normalize_invest_twd()` 失敗時 stderr log + 記進 module registry，再回 0
#   3. `normalize_invest_twd_column()` 逐列解析並帶列號/主鍵，供 UI 彙總揭露
# ──────────────────────────────────────────────────────────────────────

# 最近一次載入的解析失敗紀錄（replace 語意：每次 loader 進場先 reset）。
# 上限防呆：壞掉的整張表也不至於把記憶體吃光。
_INVEST_TWD_PARSE_ERRORS: list[dict] = []
_INVEST_TWD_ERR_CAP = 200


def parse_invest_twd(v: Any) -> tuple[Optional[int], Optional[str]]:
    """解析保單投入本金欄 → `(值, 失敗原因)`。

    - `None` / 空字串 / 純空白 / NaN → `(None, None)`：這列沒填本金＝**缺值**（2026-12-10：
      不再回 0——0 會被當成「本金為零」；附錄 A §1 missing≠0），但**不是**解析失敗（NaN 幾乎都來自
      pandas 對空儲存格的表示，報成錯誤會製造大量假警報，反而讓真正的格式錯誤被淹沒）
    - 可解析 → `(int, None)`；⚠️ 小數**無條件捨去**（1000.9 → 1000，沿用既有行為）
    - 無法解析（含 ±inf、`NT$1,000`、`1000元`、中文數字）→ `(None, 原因字串)`：
      呼叫端**必須**顯式決定 fallback 並向使用者揭露，禁止當成 0 靜默吞掉（§1）

    單位：TWD 整數（`amount_twd`），非百分比、非原幣。
    """
    if v is None or v == "":
        return None, None
    raw = v
    if isinstance(v, str):
        v = v.replace(",", "").strip()
        if not v:
            return None, None
    try:
        f = float(v)
    except (ValueError, TypeError):
        return None, f"非數值（原始值：{str(raw)[:40]}）"
    if math.isnan(f):
        return None, None       # 空儲存格＝缺值
    if math.isinf(f):
        return None, f"數值無界（原始值：{str(raw)[:40]}）"
    return int(f), None


def _err_category(err: str) -> str:
    """失敗理由 → 只留類別（去掉「（原始值：…）」尾巴）。公開 Actions log 不得印儲存格原值（G1 #1296 c7605537883 L1）；
    registry（`reason`）供 UI 私有畫面顯示，維持原樣。"""
    return str(err).split("（原始值", 1)[0]


def reset_invest_twd_parse_errors() -> None:
    """loader 進場時呼叫；registry 為 replace 語意（只反映最近一次載入）。"""
    _INVEST_TWD_PARSE_ERRORS.clear()


def get_invest_twd_parse_errors() -> list[dict]:
    """回最近一次載入的本金解析失敗清單（copy，呼叫端改不到內部狀態）。"""
    return list(_INVEST_TWD_PARSE_ERRORS)


def _record_invest_twd_parse_error(rec: dict) -> None:
    if len(_INVEST_TWD_PARSE_ERRORS) < _INVEST_TWD_ERR_CAP:
        _INVEST_TWD_PARSE_ERRORS.append(dict(rec))


def _normalize_invest_twd(v: Any) -> int:
    """容錯：'1,000' / 1000.0 / '' → int。

    ⚠️ 無法解析時仍回 0（維持既有 caller 契約），但**不再靜默**：
    寫 stderr + 記進 registry，供 `get_invest_twd_parse_errors()` 彙總給使用者。
    需要區分「填了 0」與「解析失敗」的呼叫端請改用 `parse_invest_twd()`。
    """
    val, err = parse_invest_twd(v)
    if err is not None:
        print(f"[policy/_helpers] invest_twd 解析失敗 → 以 0 計：{_err_category(err)}（欄位 invest_twd）",
              file=sys.stderr)
        _record_invest_twd_parse_error({"raw": str(v)[:40], "reason": err})
        return 0
    return val or 0


def _normalize_invest_twd_or_none(v: Any) -> Optional[int]:
    """讀取端用：空白／無法解析 → `None`（缺值，不以 0 冒充）；可解析 → int。

    無法解析時仍寫 stderr＋registry（同 `_normalize_invest_twd`）。**寫入 Sheet 的路徑不要用本函式**
    （Sheet 寫入端 0 哨兵待 GPT c7573592554，維持 `_normalize_invest_twd`）。
    """
    val, err = parse_invest_twd(v)
    if err is not None:
        print(f"[policy/_helpers] invest_twd 解析失敗 → 缺值(None)：{_err_category(err)}（欄位 invest_twd）", file=sys.stderr)
        _record_invest_twd_parse_error({"raw": str(v)[:40], "reason": err})
        return None
    return val


def normalize_invest_twd_column(
    df: pd.DataFrame,
    *,
    source: str = "",
    id_cols: Iterable[str] = (),
) -> list[dict]:
    """就地把 `df['invest_twd']` 逐列解析成 int，並回報無法解析的列（§1）。

    - 逐列（非 `.map`）是為了取得**列號與主鍵**，讓使用者知道要去 Sheet 改哪一格
    - `row` 為 Google Sheet 的實際列號（header 佔第 1 列 → DataFrame index 0 = 第 2 列）
    - 失敗列與空白列以 `None`（缺值）記錄、**不再寫 0**（欄為 object dtype；不用 NaN——NaN 為 truthy，
      下游 `int(x or 0)` 會丟 ValueError）；失敗另同時寫入 `df.attrs['invest_twd_parse_errors']` 與 module registry

    回傳：失敗清單（空 list = 全部可解析）。
    """
    if "invest_twd" not in df.columns:
        return []
    _ids = [c for c in id_cols if c in df.columns]
    bad: list[dict] = []
    vals: list[int] = []
    for _pos, _raw in enumerate(df["invest_twd"].tolist()):
        _v, _err = parse_invest_twd(_raw)
        if _err is not None:
            rec = {
                "row": _pos + 2,
                "source": source,
                "raw": str(_raw)[:40],
                "reason": _err,
            }
            for c in _ids:
                rec[c] = str(df[c].iloc[_pos])
            bad.append(rec)
            _record_invest_twd_parse_error(rec)
            print(f"[policy/{source or 'sheet'}] invest_twd 第 {rec['row']} 列"
                  f"無法解析 → 缺值(None)：{_err_category(_err)}", file=sys.stderr)
            _v = None
        vals.append(_v)
    df["invest_twd"] = pd.Series(vals, index=df.index, dtype=object)
    df.attrs["invest_twd_parse_errors"] = bad
    return bad


def _normalize_fx(v: Any) -> Optional[float]:
    """G3 帳本 FX 正式修正：bool／NaN／±inf／≤0／非數值／空 → None（缺值≠0、不當 1）；合法正有限值（含數值字串）不變。
    原因碼請改用 `shared.converters.fx_rate_or_reason`。"""
    from shared.converters import fx_rate_or_reason
    return fx_rate_or_reason(v)[0]

def _normalize_float(v: Any, default: float = 0.0) -> float:
    """容錯：'1,234.56' / '' / None → float（失敗回 default）。"""
    if v is None or v == "":
        return default
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").strip()
    if not s:
        return default
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def _row_to_list(row: dict, cols: tuple[str, ...] = REQUIRED_COLS) -> list:
    """B2 v19.206:從 v1.py 搬上來,v1+v2 共用(upsert row 序列化)。"""
    return [row.get(c, "") for c in cols]

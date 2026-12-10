"""ISO 4217 現行幣別碼白名單（全站唯一一份；BL-0211／BL-0061）。

為什麼：只驗「三個大寫字母」會把 `XYZ`、`ABC` 當成幣別接受，之後匯率查詢／換算會以假幣別運作。
規則：不在白名單 → 一律當「未知」（呼叫端自行 Missing／拒收，不猜、不當 TWD、不改寫）。
- 純函式、零依賴（L0）；不讀檔、不連網。
- 來源：ISO 4217 現行有效碼。**不收**資金碼／貴金屬／特別提款權（XAU、XDR 等）：它們不是基金計價幣別，故不列入名單。
- `CNH`（離岸人民幣）非 ISO 碼，但本專案資料源（境外基金）會自報；列入 `EXTRA_ACCEPTED`，不混進 ISO 名單。
白名單權威版本／來源（GPT #1296 c7576682714 要求保留）：名單依 ISO 4217（維護機構 SIX，List One「現行有效碼」）整理，
**本檔未對照官方原文逐碼核驗＝NV**；異動（增刪幣別）須附官方公告版本與日期於本段，未附者不得宣稱已核。
分層（本模組只做第 1 層）：① 合法代碼辨識（本檔）→ ② 別名解析（RMB／NTD 等；僅在有權威來源證實時才映射，否則未知）
→ ③ 交易／估值適用性 → ④ FX instrument 映射（CNH 與 CNY 為不同 instrument，不得收斂或共用匯率）。
未知≠通過、≠中性：換匯／估值／比較須 fail-closed；保留原字串與診斷，不猜 ticker（含 RMBTWD／NTDTWD），不新增外部取數。
更新方式：ISO 公告新增／廢止幣別時只改本檔 `ISO_4217_CODES`，並更新 tests/test_iso4217_whitelist.py 的計數釘。
"""
from __future__ import annotations

ISO_4217_CODES: frozenset[str] = frozenset("""
AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL BSD BTN BWP BYN BZD
CAD CDF CHF CLP CNY COP CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD
GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT
LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK NPR
NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP
STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD UYU UZS VED VES VND VUV WST XAF XCD
XCG XOF XPF YER ZAR ZMW ZWG
""".split())

EXTRA_ACCEPTED: frozenset[str] = frozenset({"CNH"})


def is_valid_ccy(code: object) -> bool:
    """`code` 必須已是大寫三碼且在白名單（不做大小寫／空白寬容，寬容由呼叫端先正規化）。"""
    return isinstance(code, str) and (code in ISO_4217_CODES or code in EXTRA_ACCEPTED)


def known_or_empty(raw: object) -> str:
    """寬容正規化（去前後空白、大寫）後，在白名單 → 回碼；否則回 ""（未知）。"""
    t = str(raw or "").strip()
    if not t.isascii():           # 先對原字串判 ASCII：避免 "ſEK"／"ıDR" 經 upper() 變成 SEK／IDR 而誤判已知
        return ""
    u = t.upper()
    return u if is_valid_ccy(u) else ""


def diagnose_ccy(raw: object) -> dict:
    """辨識診斷（純函式）：保留原字串，回 `{"raw", "code", "status", "reason"}`。

    status：`known`（ISO 4217 現行碼）／`offshore_extra`（CNH：非 ISO、資料源自報，與 CNY 為不同 instrument）／`unknown`。
    unknown 時 `code==""`，**不猜、不映射別名**（RMB／NTD 在無權威來源前一律 unknown）；`raw` 原樣保留供呼叫端揭露。
    """
    t = str(raw or "").strip()
    u = t.upper() if t.isascii() else ""          # 非 ASCII 一律未知（upper() 會把 ſ／ı 折成 S／I）
    if u and u in ISO_4217_CODES:
        return {"raw": raw, "code": u, "status": "known", "reason": ""}
    if u and u in EXTRA_ACCEPTED:
        return {"raw": raw, "code": u, "status": "offshore_extra",
                "reason": "非 ISO 4217；與 CNY 為不同 instrument，不得收斂或共用匯率"}
    return {"raw": raw, "code": "", "status": "unknown",
            "reason": "不在 ISO 4217 現行碼／已登錄境外標識內；別名未獲權威來源證實，不映射、不猜 ticker"}


def ccy_relation(a: object, b: object) -> str:
    """兩個幣別宣告的關係：`match`／`mismatch`／`unknown`（純函式）。

    只有**兩邊都可辨識**才下 match／mismatch；任一邊未知 → `unknown`（**不得**因兩邊字串相等，如 RMB／RMB、XYZ／XYZ，
    就視為同幣別；也不因單邊未知宣稱確定衝突）。CNH 與 CNY 為不同碼 → mismatch，不收斂。
    """
    ca, cb = known_or_empty(a), known_or_empty(b)
    if not ca or not cb:
        return "unknown"
    return "match" if ca == cb else "mismatch"

"""ISO 4217 現行幣別碼白名單（全站唯一一份；BL-0211／BL-0061）。

為什麼：只驗「三個大寫字母」會把 `XYZ`、`ABC` 當成幣別接受，之後匯率查詢／換算會以假幣別運作。
規則：不在白名單 → 一律當「未知」（呼叫端自行 Missing／拒收，不猜、不當 TWD、不改寫）。
- 純函式、零依賴（L0）；不讀檔、不連網。
- 來源：ISO 4217 現行有效碼（含資金碼 XAU 等貴金屬／特別提款權不收：它們不是基金計價幣別，故不列入）。
- `CNH`（離岸人民幣）非 ISO 碼，但本專案資料源（境外基金）會自報；列入 `EXTRA_ACCEPTED`，不混進 ISO 名單。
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
    u = str(raw or "").strip().upper()
    return u if (u.isascii() and is_valid_ccy(u)) else ""

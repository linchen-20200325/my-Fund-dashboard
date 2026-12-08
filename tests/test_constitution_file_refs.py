"""憲法（`CLAUDE.md`）檔案引用守衛 —— 讓「引用了不存在的檔案／指到檔尾之外的行號」在 CI 轉紅燈。

**為什麼要有這支測試**
`CLAUDE.md` 是本 repo 唯一沒有機器守衛的 SSOT：在本檔出現之前，全 repo 只有
`tests/test_retired_exception_ids.py` 會打開它，而那支只解析表格第一格的 `EX-` ID。
於是憲法可以無聲地過期 —— 一次重構把檔案搬走／改名，憲法不會有任何反應，
直到幾個月後某個人偶然讀到。§2.1「TW 出口 YoY」那一條就是這樣連續兩輪被當成事實派工。

**本守衛守的是未來，不是現在。** 它抓到的現存違規只是副產品；真正的價值是
「下一次搬檔案時，憲法會當場紅燈」。

---
## 檢查什麼

對 `CLAUDE.md` 內**活的**（見下）路徑引用：

* **(A) 存在性** —— 被引用的檔案必須存在。
* **(B) 行號界內** —— `路徑:行號` 的行號不得超過該檔實際行數（`起-迄` 取迄，逗號串取最大）。

## 「活的」是什麼意思 —— 本檔最重要的一條

本 repo 的核心慣例是「**舊條文保留不刪 ＋ 加刪除線**」（見 `CLAUDE.md` §-1.5 各處）。
因此檔內大量 `~~repositories/fund_repository.py~~` 是**已經被正確退役的紀錄**，
它們指向不存在的檔案**是正常的、是對的**。

**本守衛只檢查沒有被 `~~` 包住的引用。** 若不這樣做，這條守衛會逼著後人去刪歷史紀錄，
正好摧毀本 repo 最重要的那條慣例 —— 那是**不可逆**的傷害，遠大於漏抓一筆。

## 兩層嚴格度（為什麼 bare 檔名只給 warning，不紅燈）

* **Tier 1（紅燈）**：含 `/` 的路徑，例如 `services/fund_service.py`。
  這種寫法是明確的 repo 相對路徑，對錯可判定。
* **Tier 2（只印 warning，永不紅燈）**：不含 `/` 的裸檔名，例如 `sources.py`。

Tier 2 刻意不紅燈，理由**不是**「太吵」，而是**它在本 repo 結構上無法被滿足**：
`CLAUDE.md` §-1.5.1c 收錄了 user 的 v3 逐字頒布原文，該區塊明文規定
「**不得刪改或「優化」**」；而那段原文裡就寫著 `tab1_macro.py`、`tab3_portfolio.py`
（那是姊妹 repo `my-Fund-dashboard` 以外的檔名，本 repo 沒有這兩個檔）。
**一條要求修改 user 逐字封存才能變綠的守衛，是壞掉的守衛**，
它只會逼人去做憲法明文禁止的事。故裸檔名一律降為可見的 warning。

---
## ⚠️ 射程外：兩個**已知漏抓**（是「還沒解決」，不是「已解決」）

⛔ 下面兩項**不得**被讀成「守衛已經涵蓋」。它們是刻意留下的缺口，就地登記在這裡，
   免得後人從綠燈推論出「憲法的檔案引用已經全部查過了」——**那個推論是錯的**。

### 缺口 1｜Tier 2 裸檔名只印 warning，其中混著真違規

* **量測（量測日 2026-09-05）**：活的裸檔名 **200** 筆，其中 repo 根目錄找不到的 **78** 筆
  只會印 warning。裡面確實有真違規（例：`crisis_strategy_grid.py`、`auto_search_store_gs.py`
  ——都是已刪除的檔，卻以裸檔名活在憲法裡）。
* **為什麼不現在補**：降級理由是**結構性**的（見上方 Tier 2 段：v3 逐字頒布原文禁改，
  而那段原文內就有 `tab1_macro.py` / `tab3_portfolio.py`）。**先把它變紅是做不到的**，
  必須先解決「怎麼在不動逐字封存的前提下區分兩者」。
* **要擴 Tier 2 的人，從這裡開始（觸發點）**：
  1. 先決定**逐字封存區塊怎麼被排除** —— 目前檔內的 fenced code block 起訖可用
     ``` 圍籬配對取得（實測：7 組，v3 原文為第 1 組）；blockquote 形式的 v1 封存則沒有機器邊界，
     需要另立錨點（例如在 §-1.5.1 前後加不可見標記，或改用行號區間常數並由測試自我校驗）。
  2. 排除之後，再把 `Reference.is_tier1` 的判定放寬到「裸檔名 ＋ 能在 repo 內唯一 basename 解析」，
     多重 basename 命中維持 warning（那是真的沒辦法判定的）。
  3. **不要**用「把 78 筆塞進 EXEMPTIONS」的方式讓它變綠 —— 那是本檔明令禁止的作法。

### 缺口 2｜只驗「檔案在不在、行號界不界內」，**不驗語意**

* 憲法說「符號 X 住在檔 Y」而 **Y 存在、行號也在界內、但那一行根本不是 X**，
  本守衛**不會**發現。
* **這不是假設，本輪就踩到一個**：§3.2／§4.1 原寫 `services/portfolio_service.py:424`
  （該檔 933 行，行號完全界內 → 守衛綠燈），但 `sed -n '424p'` 實測那一行是
  `# ── 最大回撤 ──` 註解，**不是**它自稱的 jaccard/cosine 實作。
  那一筆是**人工實測補上的，不是守衛抓到的**。
* **要補的人，從這裡開始（觸發點）**：需要「路徑 ＋ 符號名」形式的引用（`檔案::符號`）
  才可能機器驗 —— 而憲法目前**混用**行號式與符號式。合理的順序是
  **先把行號式引用逐步換成符號式**（§8.2.A.0 規則 1 本來就要求這樣寫），
  換完之後再加一條「`::符號` 必須真的在該檔內以 AST 找得到」的守衛。
  **在那之前，任何『憲法的 evidence 已經驗過了』的宣稱都只涵蓋存在性與行號界線兩件事。**
"""

from __future__ import annotations

import bisect
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# ══════════════════════════════════════════════════════════════════════════
# 憲法**不只一個檔**(2026-09-08 拆檔)
# ══════════════════════════════════════════════════════════════════════════
# `§8.2.A` 例外表與 `§8.3.P` 待判定表已搬到 `EXCEPTIONS.md`,`CLAUDE.md` 原位置
# 只留指標段。**兩個都要讀。**
#
# ⚠️ **這裡是本檔最容易安靜壞掉的地方,講清楚為什麼**:
# 拆檔當下若只留 `CLAUDE.md`,本守衛**不會紅燈** —— `hard` 照樣是 0、測試照樣綠。
# 它只是**少看了 229 筆活的 Tier-1 引用**(拆檔前全檔 413 筆的 **55.4%**),
# warning 由 80 掉到 57。**一支綠燈但少看一半的守衛,比一支紅燈的守衛危險得多** ——
# 下一個人會從綠燈推論出「憲法的檔案引用已經全部查過了」,而那個推論是錯的。
# → 故本檔除了讀多檔之外,另備一條 **liveness 下限**
#   (`test_guard_still_sees_the_whole_constitution`),見該處。
CONSTITUTION_FILES: tuple[Path, ...] = (
    REPO_ROOT / "CLAUDE.md",         # ← 短入口（GOV-SINGLE-1：規則本文已併入 PROJECT_RULES.md）
    REPO_ROOT / "PROJECT_RULES.md",  # ← 唯一可編修規則本文：附錄 A（原 CLAUDE.md）／B（原 PROCESS.md）／C（原 EXCEPTIONS.md：`8.2.A`／`8.3.P`）
)

# 向後相容:檔內既有敘述與外部引用仍以 `CLAUDE.md` 為憲法主檔。
CONSTITUTION = CONSTITUTION_FILES[0]


def _read_constitution_files() -> list[tuple[str, str]]:
    """回 [(顯示用檔名, 內容)]。**缺檔一律 raise,不得靜默跳過**(§1 Fail Loud)。

    ⚠️ 這個 `raise` 是拆檔之後**唯一**擋得住「路徑寫錯 / 檔案被改名」的東西。
    若改成 `if p.exists()` 靜默跳過,把 `EXCEPTIONS.md` 打成任何錯字都不會有人發現:
    那一半的引用默默不再被檢查,而測試**照樣綠**。**寧可炸掉,不可假裝有讀到。**
    """
    missing = [str(p.relative_to(REPO_ROOT)) for p in CONSTITUTION_FILES
               if not p.is_file()]
    if missing:
        raise FileNotFoundError(
            "憲法檔不見了:" + "、".join(missing) + "\n"
            "本守衛的全部價值來自「真的把憲法讀完」。讀不到其中一個檔,"
            "它就會少檢查那個檔裡的所有引用,而且**不會紅燈** —— 故此處直接炸掉。\n"
            "若檔案是**刻意**改名或再拆,請同步改 `CONSTITUTION_FILES`,"
            "並重新量測 `_MIN_LIVE_TIER1_REFS` 的下限。")
    return [(str(p.relative_to(REPO_ROOT)), p.read_text(encoding="utf-8"))
            for p in CONSTITUTION_FILES]

# --------------------------------------------------------------------------
# 刪除線解析
# --------------------------------------------------------------------------
# 實測（量測日 2026-09-05，`CLAUDE.md` @ origin/main 3909339）：
#   130 組 `~~` 配對、全部平衡；跨行的只有 1 組（§-1.5.5 盲點 1，橫跨 2 行）；
#   最長一組 432 字元。
# 下面兩個上限給了充裕餘裕，但**刻意有限** —— 若日後有人寫出單邊 `~~`，
# 全域貪婪配對會讓它後面所有引用一起翻面（該檢查的變成不檢查）。
# 有上限的話，配不到伴的 `~~` 會被當成普通文字，影響只留在原地。
_MAX_STRIKE_NEWLINES = 2
_MAX_STRIKE_CHARS = 1500


def strike_mask(text: str) -> bytearray:
    """回傳與 ``text`` 等長的遮罩，被 ``~~ ~~`` 包住的位置為 1。"""
    mask = bytearray(len(text))
    i = 0
    while True:
        open_at = text.find("~~", i)
        if open_at < 0:
            return mask
        limit = min(len(text), open_at + 2 + _MAX_STRIKE_CHARS)
        close_at = text.find("~~", open_at + 2, limit)
        if close_at < 0 or text.count("\n", open_at, close_at) > _MAX_STRIKE_NEWLINES:
            # 配不到伴 → 視為普通文字，不吃掉後面的內容
            i = open_at + 2
            continue
        for k in range(open_at, close_at + 2):
            mask[k] = 1
        i = close_at + 2


# --------------------------------------------------------------------------
# 路徑抽取
# --------------------------------------------------------------------------
_EXT = "py|md|yml|yaml|json|txt|toml|cfg|ini|parquet|html|csv"

# 前置的 negative lookbehind 擋掉 glob 前綴（`ui/tab*.py`、`docs/*.md`）與
# 半個識別字被切開的情形；結尾的 lookahead 擋掉 `shared/schemas.SOME_CONST`
# 這種「有斜線但結尾不是副檔名」的模組路徑。
_PATH_RE = re.compile(
    r"(?<![\w/.*?\[\]-])"
    r"((?:\.?[\w.-]+/)*[\w.-]+\.(?:" + _EXT + r"))"
    r"(?![\w.])"
    r"(?::(\d+(?:[-,]\d+)*))?"
)


class Reference:
    __slots__ = ("md_line", "path", "linespec", "struck")

    def __init__(self, md_line: int, path: str, linespec: str | None, struck: bool):
        self.md_line = md_line
        self.path = path
        self.linespec = linespec
        self.struck = struck

    @property
    def cited(self) -> str:
        return f"{self.path}:{self.linespec}" if self.linespec else self.path

    @property
    def is_tier1(self) -> bool:
        return "/" in self.path

    def max_cited_line(self) -> int | None:
        if not self.linespec:
            return None
        return max(int(n) for n in re.findall(r"\d+", self.linespec))


def parse_references(text: str) -> list[Reference]:
    mask = strike_mask(text)
    starts = [0]
    for idx, ch in enumerate(text):
        if ch == "\n":
            starts.append(idx + 1)
    out = []
    for m in _PATH_RE.finditer(text):
        out.append(
            Reference(
                md_line=bisect.bisect_right(starts, m.start()),
                path=m.group(1),
                linespec=m.group(2),
                struck=bool(mask[m.start()]),
            )
        )
    return out


# --------------------------------------------------------------------------
# 豁免清單
# --------------------------------------------------------------------------
# ⚠️ 依 `CLAUDE.md` §8.2.A.0 規則 5：理由必須說明「**為什麼這個位置是對的**」，
#    不是「它長得像什麼」。豁免**不得**用來塞真違規。
# ⚠️ 未被用到的豁免會讓 `test_every_exemption_is_still_needed` 紅燈 ——
#    這是刻意的：清單只能因為「現在還需要」而存在，不能因為「以前需要過」而留著。
EXEMPTIONS: dict[str, str] = {
    "test_schemas_phase_a/b/b2/b3/b_foreign_flow/c.py": (
        "§3.1 的散文列舉縮寫，指 6 個檔（test_schemas_phase_a.py、…_b.py、…）。"
        "此處的 `/` 是**選項分隔符，不是目錄分隔符** —— 它從來不是一個路徑，"
        "是本守衛 parser 的形態誤判，不是憲法的錯。"
    ),
}

# ⛔ **一個被考慮過、而且刻意否決的豁免類別，寫在這裡免得下一個人重新發明它**
#
# 檔內有一整類引用，長成「這句話本身就在說該檔已經不存在」，例如：
#   * §2.1「**實測**：`ls repositories/fund_repository.py` → No such file」
#   * §8.3「`repositories/tw_macro_repository.py` 已因 production 0 caller 實體刪除」
#   * §8.2.A.1「`.github/workflows/fetch_nav_cache.yml` 在本次量測時已不存在」
#
# 這些敘述**為真且現行**，直覺上會想豁免它們。本守衛**不豁免**，三個理由：
#
# 1. **憲法自己已經有正解，而且已經在用。** §-1.5.1c 判定 4 與 §8.2 的
#    `~~repositories/tw_macro_repository.py~~ / …` 就是把**路徑本身**劃掉、
#    **句子照留**。劃掉的是「這個路徑現在指得到東西」這個宣稱，不是那句話的內容。
#    所以這一類根本不需要豁免 —— 它需要的是**把既有慣例套用完整**。
#    本守衛抓到的正是「同一個檔，§8.2 劃掉了、§8.3 沒劃掉」這種**憲法自己的不一致**。
#
# 2. **判定它需要讀懂語意，而語意規則會被繞過。** 若改成偵測「不存在／已刪除／
#    No such file」等字樣就放行，那任何人只要在句子裡加四個字就能讓守衛閉嘴 ——
#    比起「在豁免清單加一行」，這是更隱蔽、更難稽核的逃生口。
#
# 3. **不對稱地用同一把尺，是本 repo 點名過的失效模式。** §8.2.A.1 驗證段 ④ 記載：
#    「例外表最常見的失效模式不是『條件寫錯』，是『**條件只往外用、不往內用**』。」
#    豁免了 `.github/workflows/…`、卻讓形態完全相同的 `tw_macro_repository.py` 紅燈，
#    就是那個失效模式本身。要嘛三個都豁免，要嘛三個都不豁免 —— 本守衛選後者。


# --------------------------------------------------------------------------
# 檢查
# --------------------------------------------------------------------------
def _line_count(path: Path) -> int:
    data = path.read_bytes()
    if not data:
        return 0
    return data.count(b"\n") + (0 if data.endswith(b"\n") else 1)


def audit(text: str, root: Path):
    """回傳 (hard_violations, tier2_warnings, used_exemptions)。"""
    hard, warns, used = [], [], set()
    for ref in parse_references(text):
        if ref.struck:
            continue
        if ref.path in EXEMPTIONS:
            used.add(ref.path)
            continue
        target = root / ref.path
        if not ref.is_tier1:
            if not target.exists():
                warns.append((ref, "裸檔名，repo 根目錄下找不到（Tier 2：只提醒，不紅燈）"))
            continue
        if not target.exists():
            hard.append((ref, "檔案不存在"))
            continue
        cited = ref.max_cited_line()
        if cited is not None:
            actual = _line_count(target)
            if cited > actual:
                hard.append((ref, f"行號超出檔尾：引用第 {cited} 行，該檔實際只有 {actual} 行"))
    return hard, warns, used


_FIX_GUIDE = """
================================================================================
怎麼修（下面三條都合法，挑一條；**不要**自創第四條）
================================================================================
(a) **更正成現行路徑／行號** —— 該檔只是被搬走或改名，把引用指到它現在的位置。
    ⚠️ 依 `CLAUDE.md` §8.2.A.0 規則 1，**新的引用請不要再寫行號** ——
       行號在任何一次重構後就失效，而重構不會觸發本清單更新。
       改用「檔案路徑 ＋ 符號名 ＋ 模式描述」。

(b) **依本檔慣例退役** —— 該引用講的是一段已經結束的歷史，那就
    **加刪除線保留**（`~~舊路徑~~`）＋ 註明「**有意識的更正，不是漏刪**」
    ＋ 日期 ＋ 決策者 ＋ **兩邊理由並陳**（舊表述當時為什麼是對的、被權衡掉的是什麼）。
    劃掉之後本守衛就不再檢查它 —— 那正是它該有的行為。

(c) **這句話本來就是在說「該檔已經沒了」** —— 那就只把**路徑**劃掉、**句子照留**：
    `~~repositories/tw_macro_repository.py~~ 已因 production 0 caller 實體刪除`。
    劃掉的是「這個路徑現在指得到東西」這個宣稱，不是那句話的內容 ——
    敘述仍然為真、仍然看得到，而守衛不再把它當成一個活的路徑。
    ⚠️ 這不是新發明的寫法：`CLAUDE.md` §8.2 對**同一個檔**已經是這樣寫的，
       只是 §8.3 那一處沒跟上。本守衛抓到的就是這種**憲法自己的前後不一致**。

⛔ **禁止**：直接把那一行刪掉。
   本 repo 的慣例是「舊條文保留不刪」；刪掉紀錄會讓後人失去「為什麼會變成這樣」的線索，
   而且是**不可逆**的。

⛔ **禁止**：把它加進本檔的 `EXEMPTIONS` 了事。
   豁免只給「引用本身沒有錯、是守衛看錯」的情形（例如散文縮寫被誤判成路徑），
   **不給**「這個檔真的不見了但我不想處理」。
================================================================================
"""


def test_constitution_has_no_dangling_file_references():
    """憲法各檔內**活的**路徑引用，必須指向存在的檔案與界內的行號。

    ⚠️ 2026-09-08 起憲法是多個檔（見 `CONSTITUTION_FILES`）—— **每一個都要掃**。
    """
    all_hard: list[tuple[str, Reference, str]] = []
    all_warns: list[tuple[str, Reference, str]] = []
    for fname, text in _read_constitution_files():
        hard, warns, _ = audit(text, REPO_ROOT)
        all_hard += [(fname, r, w) for r, w in hard]
        all_warns += [(fname, r, w) for r, w in warns]

    if all_warns:
        print(f"\n[warning] Tier 2 裸檔名引用 {len(all_warns)} 筆（不影響成敗，僅供追蹤）：")
        for fname, ref, why in all_warns[:20]:
            print(f"  {fname}:{ref.md_line}  {ref.cited}  — {why}")
        if len(all_warns) > 20:
            print(f"  …另有 {len(all_warns) - 20} 筆未列出")

    if all_hard:
        lines = [
            "",
            f"憲法有 {len(all_hard)} 筆**活的**引用指向不存在的檔案或界外的行號。",
            "（被 `~~刪除線~~` 包住的引用不算 —— 那是已正確退役的紀錄，本守衛不碰。）",
            "",
        ]
        for fname, ref, why in sorted(all_hard, key=lambda x: (x[0], x[1].md_line)):
            lines.append(f"  {fname}:{ref.md_line}\t{ref.cited}\n\t\t→ {why}")
        lines.append(_FIX_GUIDE)
        raise AssertionError("\n".join(lines))


# ══════════════════════════════════════════════════════════════════════════
# ⭐ PROJECT_RULES.md 分區下限（B1／B2；P0 根源糾正 c7499492820；AI2 派工 2026-12-07）
# ══════════════════════════════════════════════════════════════════════════
# 舊制把 `PROJECT_RULES.md` 當一整塊設總量下限（bytes 484686／活引用 543／總 566），
# 附錄 A／B／C（受保護、約 398KB）與第 0～17 節（可全文取代）互相抵銷：本文縮小時，
# 附錄必須被迫「不准動」才能維持總量——B 類守衛因此擋住合法全文取代。
# 新制：**附錄 A／B／C 各自獨立下限**（現值×0.8，與舊法同比例；比舊制嚴——舊制附錄可被本文長大所抵銷，
# 新制不行），**第 0～17 節（本文）另設獨立、合理的下限**，不再綁舊總量。
# 本文下限＝舊制隱含的最小本文量（舊總下限 − 附錄實測：bytes 484686−398295≈86K；
# 活引用 543−487≈56），即**不比舊制隱含值低**。分區邊界用結構錨點（`## 附錄 A｜`／`B｜`／`C｜` 標題行），
# 不用固定行號。量測日 2026-12-07（基準 main 5d866d18）：
#   bytes  本文 213,211／A 167,706／B 24,922／C 205,667；活 Tier-1 引用 本文 199／A 175／B 7／C 305。
# ⚠️ 附錄下限只升不降；調整須附新量測並走 Gate（AI2／客戶核可）。⚠️ 數值會漂移，引用前現場量。
_ZONE_NAMES = ("body", "appendix_A", "appendix_B", "appendix_C")
_APPENDIX_ZONES = ("appendix_A", "appendix_B", "appendix_C")
_ZONE_MARKERS = (("appendix_A", "## 附錄 A｜"), ("appendix_B", "## 附錄 B｜"), ("appendix_C", "## 附錄 C｜"))
_MIN_BYTES_PER_ZONE: dict[str, int] = {
    "body": 86_000, "appendix_A": 134_000, "appendix_B": 19_900, "appendix_C": 164_500,
}
_MIN_LIVE_TIER1_PER_ZONE: dict[str, int] = {
    "body": 56, "appendix_A": 140, "appendix_B": 5, "appendix_C": 244,
}
_ZONED_FILE = "PROJECT_RULES.md"

# G #1440 c7499945209 M1：只用附錄標題行切邊界時，把標題上移 ~120KB（讓本文被算進附錄）再掏空附錄內容仍全綠。
# 修法：以**內容錨點**固定邊界——各附錄的頂層節標題必須落在該附錄範圍內、依序出現，
# 標題行到第一個節標題之間的前言不得膨脹（`_PREAMBLE_MAX_BYTES`），且**每一節各有 bytes 下限**（節實測×0.8，
# 節段＝該節標題起算到下一個節標題前）。標題上移會使前言超限或節缺錨點；掏空會使節低於下限。
# 錨點是標題文字（結構），非固定行號。⚠️ 下限只升不降；合法修訂須同 PR 重新量測並走 Gate。
_ZONE_SECTIONS: dict[str, tuple[tuple[str, int], ...]] = {
    "appendix_A": (
        ("## §-2. ", 19_064), ("## §-1.5. ", 52_880), ("## §-1. ", 1_204), ("## §0. ", 425),
        ("## §1. ", 872), ("## §2. ", 26_690), ("## §3. ", 8_724), ("## §4. ", 6_076),
        ("## §5. ", 404), ("## §6. ", 1_729), ("## §7. ", 2_151), ("## §8. ", 13_413),
    ),
    "appendix_B": (
        ("### 附錄 B §1 ", 865), ("### 附錄 B §2 ", 382), ("### 附錄 B §3 ", 1_741),
        ("### 附錄 B §4 ", 8_345), ("### 附錄 B §5 ", 1_331), ("### 附錄 B §6 ", 1_758),
        ("### 附錄 B §7 ", 3_233), ("### 附錄 B §8 ", 1_096),
    ),
    "appendix_C": (
        ("#### 本附錄內「本檔」", 1_219), ("#### 8.2.A 前言", 2_076),
        ("**8.2.A 已知例外清單**", 55_950), ("#### 8.3.P 尚未判定", 104_119),
    ),
}
_PREAMBLE_MAX_BYTES = {"appendix_A": 3_000, "appendix_B": 4_000, "appendix_C": 4_000}


# G #1440 c7500089298 殘餘 R1：附錄某一節可整段換成本文的複製品（bytes 夠、標題在、錨點在，仍全綠）。
# 修法：每個附錄頂層節以 main `5d866d18` 的**正規化非空行 sha256 指紋集合**為基準（存 `tests/appendix_section_fingerprints.json`，
# 指紋＝去除所有空白後 sha256 的前 16 hex），要求每節至少 90% 的基準行仍在該節內（保留約 10% 給客戶核准的最小修正，
# c7486534197 第 1～5 項）；基準行數 <10 的短節不留空間（須全數保留）。
# ⚠️ 合法修訂（例如客戶核准的最小修正）須在同 PR 重生清單並走 Gate（AI2／客戶核可）；不得為了轉綠逕自重生。
# 已知限制（nit）：換詞類改寫（同量級、少數句改字）屬詞法守衛的固有限制，最終由人工非作者驗收補位。
_FINGERPRINTS = Path(__file__).resolve().parent / "appendix_section_fingerprints.json"
_FP_KEEP_RATIO = 0.9
_FP_SHORT_SECTION_LINES = 10


def _line_fp(line: str) -> str:
    import hashlib
    return hashlib.sha256(re.sub(r"\s+", "", line).encode("utf-8")).hexdigest()[:16]


def section_fingerprint_problems(text: str, baseline: dict | None = None) -> list[str]:
    import json
    if baseline is None:
        baseline = json.loads(_FINGERPRINTS.read_text("utf-8"))
    zones = split_rules_zones(text)
    if zones is None:
        return []  # 邊界缺失由 zone_floor_problems 另報
    lines = text.split("\n")
    problems: list[str] = []
    for z, sections in _ZONE_SECTIONS.items():
        zs, ze = zones[z][0] - 1, zones[z][1]
        pos = []
        for anchor, _f in sections:
            pos.append(next((i for i in range(zs, ze) if lines[i].startswith(anchor)), -1))
        if any(p < 0 for p in pos) or pos != sorted(pos):
            continue  # 缺錨點／次序由 zone_anchor_problems 另報
        for k, (anchor, _f) in enumerate(sections):
            base = baseline.get(z, {}).get(anchor)
            if base is None:
                problems.append(f"{z} 節 `{anchor.strip()}` 無指紋基準")
                continue
            end = pos[k + 1] if k + 1 < len(pos) else ze
            have = {_line_fp(l) for l in lines[pos[k]:end] if l.strip()}
            missing = [h for h in base if h not in have]
            allowed = int(len(base) * (1 - _FP_KEEP_RATIO)) if len(base) >= _FP_SHORT_SECTION_LINES else 0
            if len(missing) > allowed:
                problems.append(
                    f"{z} 節 `{anchor.strip()}` 基準行保留 {len(base) - len(missing)}/{len(base)}，"
                    f"缺 {len(missing)} 行 > 容許 {allowed}（內容被換掉或大量刪改）")
    return problems


def zone_anchor_problems(text: str) -> list[str]:
    """內容錨點檢查：附錄各節標題須在該附錄內、依序、前言不膨脹、各節 ≥ 下限。"""
    zones = split_rules_zones(text)
    if zones is None:
        return []  # 邊界缺失由 zone_floor_problems 另報
    lines = text.split("\n")
    problems: list[str] = []
    for z, sections in _ZONE_SECTIONS.items():
        first, last = zones[z]  # 1-based 含頭含尾；zone 首行＝附錄標題行
        zs, ze = first - 1, last  # 0-based [zs, ze)
        pos: list[int] = []
        for anchor, _floor in sections:
            hit = next((i for i in range(zs, ze) if lines[i].startswith(anchor)), -1)
            if hit < 0:
                problems.append(f"{z} 缺內容錨點 `{anchor.strip()}`（標題被刪、改名或移出附錄範圍）")
            pos.append(hit)
        if any(p < 0 for p in pos):
            continue
        if pos != sorted(pos) or len(set(pos)) != len(pos):
            problems.append(f"{z} 內容錨點次序錯亂")
            continue
        pre = len("\n".join(lines[zs:pos[0]]).encode("utf-8"))
        if pre > _PREAMBLE_MAX_BYTES[z]:
            problems.append(f"{z} 標題到第一節之間的前言 {pre:,} bytes > 上限 {_PREAMBLE_MAX_BYTES[z]:,}（附錄標題疑被上移）")
        for k, (anchor, floor) in enumerate(sections):
            end = pos[k + 1] if k + 1 < len(pos) else ze
            n = len("\n".join(lines[pos[k]:end]).encode("utf-8"))
            if n < floor:
                problems.append(f"{z} 節 `{anchor.strip()}` {n:,} bytes < 下限 {floor:,}（疑似被掏空）")
    return problems


def split_rules_zones(text: str) -> dict[str, tuple[int, int]] | None:
    """回傳各區的 1-based 行範圍 (first, last)；附錄標題缺失或次序錯亂回 None（呼叫端須判紅）。"""
    lines = text.split("\n")
    idx = []
    for _name, prefix in _ZONE_MARKERS:
        hits = [i for i, l in enumerate(lines) if l.startswith(prefix)]
        if len(hits) != 1:
            return None
        idx.append(hits[0])
    if not idx[0] < idx[1] < idx[2]:
        return None
    n = len(lines)
    return {"body": (1, idx[0]), "appendix_A": (idx[0] + 1, idx[1]),
            "appendix_B": (idx[1] + 1, idx[2]), "appendix_C": (idx[2] + 1, n)}


def zone_measure(text: str) -> dict[str, tuple[int, int]] | None:
    """各區 (bytes, 活 Tier-1 引用數)。"""
    zones = split_rules_zones(text)
    if zones is None:
        return None
    lines = text.split("\n")
    refs = [r for r in parse_references(text) if not r.struck and r.is_tier1]
    out = {}
    for name, (a, b) in zones.items():
        body = "\n".join(lines[a - 1:b])
        out[name] = (len(body.encode("utf-8")), sum(1 for r in refs if a <= r.md_line <= b))
    return out


def zone_floor_problems(text: str) -> list[str]:
    """分區下限檢查（下限＋附錄餘裕 ratchet）；純函式，供負控直接餵篡改文字。"""
    m = zone_measure(text)
    if m is None:
        return ["找不到唯一且依序的 `## 附錄 A｜`／`B｜`／`C｜` 標題錨點（附錄邊界被改動）"]
    problems = []
    for z in _ZONE_NAMES:
        nbytes, nrefs = m[z]
        if nbytes < _MIN_BYTES_PER_ZONE[z]:
            problems.append(f"{z} bytes {nbytes:,} < 下限 {_MIN_BYTES_PER_ZONE[z]:,}")
        if nrefs < _MIN_LIVE_TIER1_PER_ZONE[z]:
            problems.append(f"{z} 活 Tier-1 引用 {nrefs} < 下限 {_MIN_LIVE_TIER1_PER_ZONE[z]}")
    problems += zone_anchor_problems(text)
    problems += section_fingerprint_problems(text)
    for z in _APPENDIX_ZONES:  # 本文刻意不設上界 ratchet（全文取代期間本文可大幅改寫）
        nbytes, nrefs = m[z]
        if nbytes > _MIN_BYTES_PER_ZONE[z] * _PER_FILE_FLOOR_MAX_SLACK:
            problems.append(f"{z} bytes {nbytes:,} 已遠高於下限（保護力衰減），請依 max(現行下限, 現值×0.8) 上調")
        if nrefs > _MIN_LIVE_TIER1_PER_ZONE[z] * _PER_FILE_FLOOR_MAX_SLACK:
            problems.append(f"{z} 引用 {nrefs} 已遠高於下限（保護力衰減），請上調")
    return problems


_ZONE_HOW = ("合法修訂時，請在同一 PR 現場重新量測、更新 `_MIN_*_PER_ZONE` 並走 Gate（AI2／客戶核可）；"
             "附錄下限只升不降；⛔ 不得為了轉綠而逕自調低。")


# ══════════════════════════════════════════════════════════════════════════
# ⭐ liveness 下限 —— 本檔在 2026-09-08 拆檔前**沒有**這一條，而那正是它最大的洞
# ══════════════════════════════════════════════════════════════════════════
# 量測（量測日 2026-09-08，拆檔前 `CLAUDE.md` @ ba3b06d）：
#     活的 Tier-1 引用 **413** 筆 = `CLAUDE.md` 其餘各節 184 ＋ §8.2.A 124 ＋ §8.3.P 105。
# 也就是說：**拆檔時若漏掉 `EXCEPTIONS.md`，這支守衛會少看 229 筆（55.4%）而照樣綠燈。**
#
# 下限刻意設在 **300**，理由據實寫出（不是隨手挑一個數）：
#   * 它**擋得住結構性損失** —— 掉任一個憲法檔都會跌破它
#     （少了 `EXCEPTIONS.md` → 184；少了 `CLAUDE.md` → 229；兩者都 < 300）。
#   * 它**擋不住、也刻意不擋逐筆的正常增減** —— 本 repo 鼓勵把過期引用
#     加刪除線退役（那會讓活的引用變少），把下限貼著現值會把「正確退役」變成紅燈，
#     逼人不敢退役。**那是反效果。**
# ⚠️ 若哪天憲法真的瘦到 300 以下：**請改這個常數並在此寫下新的量測與理由**，
#    不要把這條測試刪掉或改成 `>= 0`。刪掉它 = 把 2026-09-08 這個教訓一起刪掉。
_MIN_LIVE_TIER1_REFS = 23 + sum(_MIN_LIVE_TIER1_PER_ZONE.values())  # 23＝CLAUDE.md 短入口；PROJECT_RULES 改依分區下限（見上）
# ⬆️ GOV-SINGLE-1（2026-12-06）重設（O 條件式同意 c7448593684／G 書面同意 c7448675387 第四節）：
#    `PROJECT_RULES.md` 併入 `CLAUDE.md` 正文／`PROCESS.md`／`EXCEPTIONS.md` 後，**一律以實測×0.8**（量測日 2026-12-06）：
#    活 Tier-1：PROJECT_RULES 679→543、CLAUDE.md（短入口＋封存區）29→23、總和 708→566（≥ 原 300，只升不降）；
#    位元組：PROJECT_RULES 605,858→484,686、CLAUDE.md 24,216→19,372；`_PER_FILE_FLOOR_MAX_SLACK` 仍 1.6。
#    ⚠️ 數值會漂移：引用前請現場量，不要引用本註。

# ── 第二道：per-file 下限 ──────────────────────────────────────────────
# ⛔⛔ **射程：這三道數量下限（總／per-file／ratchet）擋的是「引用被靜默漏檢」，
#      不是「內容完整性」。** 2026-09-08 第三輪稽核實測：
#        * `§-1.5` 整節（**全檔 49.6%**、客戶三份逐字頒布原文）只含 28 筆引用
#          ⇒ 剪掉它，三道下限**一個都不會動**；
#        * 以現行下限，最大可靜默搬走的**連續**區塊是 `CLAUDE.md` 的 **56.9%**（實測）。
#      ⇒ **內容完整性由 `test_declared_sections_all_present` 與
#          `test_declared_registry_ids_all_present` 負責，不是由這三道。**
#      ⛔ 本檔任何地方都不得再暗示數量下限保護內容完整性。
# 總下限擋的是「**整個檔**沒被讀到」。它擋**不住**「**一半內容**被搬到第三個檔、
# 而那個檔忘了登記」—— 2026-09-08 實測該情境：守衛看得到 315、看不到 111（26.1%），
# `315 >= 300` ⇒ **全綠**。故補這一道：**每個已登記的檔，各自不得縮到下限以下。**
#
# ⚠️ **這些數字會漂移，本檔刻意不寫「現在是幾筆」**（`CLAUDE.md` 引的姊妹 repo
#    §8.2.A.0 規則 4：會漂移的量測值一律標日期或不寫）。上一版在註解裡寫了
#    「`EXCEPTIONS.md` 242」，**在同一個 PR 內就過期了**（變成 251）——
#    一個會自己說謊的註解，比沒有註解糟。**要現值請跑下面那條指令。**
#
#    現場量測：
#        python3 -c "import importlib.util as u,pathlib; \
#          s=u.spec_from_file_location('g','tests/test_constitution_file_refs.py'); \
#          g=u.module_from_spec(s); s.loader.exec_module(g); \
#          print({f: sum(1 for r in g.parse_references(pathlib.Path(f).read_text('utf-8')) \
#                        if not r.struck and r.is_tier1) for f in g._MIN_LIVE_TIER1_PER_FILE})"
#
# 下限的選法（2026-09-08 訂）：取當時實測值向下留約 20~25% 餘裕。餘裕**不能是 0**——
# 本 repo 鼓勵把過期引用加刪除線退役，那會讓活的引用變少；貼著現值會把「正確退役」
# 變成紅燈，逼人不敢退役。實測 `CLAUDE.md` 最近 25 個 commit 只有 1 步是負的、幅度 −6。
_MIN_LIVE_TIER1_PER_FILE: dict[str, int] = {
    "CLAUDE.md": 23,
    "PROJECT_RULES.md": sum(_MIN_LIVE_TIER1_PER_ZONE.values()),  # 分區制（各區下限另在 test 內逐區檢查）
}

# ⚠️ **餘裕的 ratchet（雙向）** —— 這一條解的是稽核點名的「**餘裕隨檔案長大而增加**」：
# 下限是絕對值，檔案越長，「可以靜默搬走多少」就越多，而**沒有人會回頭調它**。
# 故加一個上界：**實測值不得超過下限的 `_PER_FILE_FLOOR_MAX_SLACK` 倍**。
# 檔案長大到超出這個帶寬時，CI 會**要求你把下限往上調**（而不是安靜地讓保護力衰減）。
# ⚠️ 這是**刻意的維護負擔**，不是 bug：本 repo 已有同型前例（`test_every_exemption_is_still_needed`
# 逼你清掉沒用的豁免；`test_wf05_settings_skeleton` 的「放寬條文已經沒有用途，請把它降回來」
# 也自稱雙向 ratchet）。**把衰減變成一次看得見的紅燈，是這條的全部意義。**
#
# ⛔⛔ **本常數是一個【已登記的待判定項】：`EXCEPTIONS.md §8.3.P` 的 `P-FLOORSLACK-1`。**
#    **它自己可以被一行改掉，而它守的正是「不要一行改掉」** ——
#    實測（#835 第二輪，三道正對照齊全）：`1.6` → `99.0` ⇒ 本檔 **18 passed、突變存活**。
#    `test_guard_still_sees_the_whole_constitution` 那條 assert 的**失敗訊息**寫著
#    「⛔ 不要改大它來閉嘴」，**但那是一句訊息，不是一條規則** —— 沒有東西在守這個數字。
#    ⚠️ 而它寫在**失敗訊息**裡，比寫在註解裡**更沒有牙**：只有紅燈時才看得到，
#    而來改這個常數的人，正是**為了讓紅燈消失**才來的。
# ⚠️ **要改它之前請先讀 `P-FLOORSLACK-1`**（該列有「待答問題／由誰查／觸發點」三欄，
#    觸發點 (2) 逐字寫著「**有人被那條紅燈擋住**」—— 那就是你現在的處境）。
# ⛔ **#835 未動工**（`CLAUDE.md §-1` 無觸發、`§8.4 步驟 4` 不擴大 scope）；
#    本註只是把那份登記**接回程式碼** —— 一份在程式碼裡零回指的登記，讀不到的人等於沒有。
#    （`EXCEPTIONS.md §8.2.A.1` 要求新增例外必須「對應檔案加註解指回此表」；
#     #835 第三輪實測：全 repo **36 列 `P-` 登記，35 列有程式碼回指，只有這一列是 0**。）
_PER_FILE_FLOOR_MAX_SLACK = 1.6


# ── 第二道之二：per-file **位元組**下限（2026-09-08 第四輪稽核逼出來的）──────
# **為什麼引用筆數不夠、非得再加一個位元組下限**：
#   引用筆數擋不住「**留下標題、把內文搬走**」—— 而那**不是規避形狀，正是本 PR 自己
#   建立的慣例**（母檔留指標段、節號不改）。第四輪稽核把本 PR 寫進 `CLAUDE.md` 的
#   指標段句子**逐字拿去、只改日期與檔名**，保留全部 10 個 `§-1.5*` 標題、
#   把內文搬進未登記的檔 ⇒ **139,089 bytes（48.9%）消失，23 passed 全綠**。
#   對照組（同樣的突變，只少留一個標題）→ **紅**。**紅與隱形之間只差一行。**
#   ⇒ **章節清單只驗「標題在不在」，位元組下限才驗「內文還在不在」。兩條缺一不可。**
#
# ⚠️ **我原本反對用位元組數，理由是「它會隨檔案長大而失效」——那個理由已經不成立**：
#   `_PER_FILE_FLOOR_MAX_SLACK` 這個 ratchet 就是為了解那個問題而存在的，
#   位元組下限**沿用同一個機制**（只升不降）。**反對的理由被自己三段之前的程式碼解掉了。**
#
# ⚠️ **刻意不在註解裡寫「現在是幾 bytes」**（同 `_MIN_LIVE_TIER1_PER_FILE`，
#    §8.2.A.0 規則 4：會漂移的量測值一律不寫）。要現值請跑：
#        wc -c CLAUDE.md EXCEPTIONS.md
# 下限訂法：**現值 × 0.8**（第四輪稽核實測此值可讓三組掏空突變全紅、且基線零誤報）。
_MIN_BYTES_PER_FILE: dict[str, int] = {
    "CLAUDE.md": 19372,
    # ⬆️ **2026-09-08 上調（#835）**：`131167` → `169138`。
    #    **這是收緊，不是放寬** —— 本表是**下限**（防掏空），只升不降。
    #    上調的**理由是這條守衛自己開的處方**：它在
    #    `現值 > 下限 × 1.6` 時轉紅並要求「取 `max(現行下限, 現值×0.8)`」——
    #    因為下限離現值太遠時，**它擋得住「整檔清空」，擋不住「刪掉一半」**。
    #    ⚠️ **舊值 `131167` 在 `origin/main` 上就已經過期**（該處現值 204,716 bytes，
    #    ×0.8 應為 163,772）—— 本輪的追加只是**把它推過 1.6 倍的門檻而已**，
    #    不是本輪造成的衰減。**量測日 2026-09-08。**
    #    ⚠️⚠️ **2026-09-09 就地講清楚（第三輪稽核登記；有意識的補充，值一格未改）**：
    #    **上面那個算式【不是】下面這個值的來源 —— 兩個數字都對，但它們不同源。**
    #        `204,716 × 0.8 = 163,772`  ← `origin/main` 的現值（上面那句在講的）
    #        `211,423 × 0.8 = 169,138`  ← **本 PR `444f7a0` 當下**的現值（實際設的值）
    #    照字面讀會以為前者導出後者，**它沒有**。取的是處方裡
    #    「`max(現行下限, 現值×0.8)`」**較大的那一個**，也就是後者。
    #    ⇒ **記這一筆的理由**：一個看起來像推導、實際不是推導的算式，
    #      會讓下一個人拿 `163772` 來「訂正」這裡 —— **那會是一次放寬。**
    "PROJECT_RULES.md": sum(_MIN_BYTES_PER_ZONE.values()),  # 分區制（各區下限另在 test 內逐區檢查）
}


# ══════════════════════════════════════════════════════════════════════════
# ⛔⛔ 讀這一段再改下面任何一行 —— 這道守衛的歷史
# ══════════════════════════════════════════════════════════════════════════
# **這道守衛已經被三組獨立稽核分別繞過 5 次、1 次、7 次，每一次都是在前一組
#   「全部轉紅」之後。**
# ⛔ **任何人看到它全綠，都不得據此推論「憲法不會被靜默搬走」。**
#
# 每一輪都是同一個劇本：作者想得到的突變全部轉紅 → 換一組人來 → 當場繞過。
# 第三輪最貴的一課是：**前兩輪都在調門檻，而門檻量的東西從一開始就是錯的**——
# 下限數的是「**引用筆數**」，我們真正怕的是「**內容被搬走**」，兩者不成比例：
#   實測（2026-09-08）：`CLAUDE.md` 的 `§-1.5` 整節 ＝ **141,198 bytes ＝ 全檔 49.6%**
#   （裡面是客戶三份逐字頒布原文 v1/v2/v3、兩則裁決、七個判定），
#   但它只含 **28 筆**活的 Tier-1 引用 ⇒ 整節剪進一個沒登記的檔 → **20 passed 全綠**。
#   **半部憲法可以無聲消失，而所有數量下限都不會動。**
#
# → 故本檔的**主防線不是數量，是內容清單**（`test_declared_sections_all_present`）。
#   數量下限**保留**，但它們擋的是「**引用被靜默漏檢**」，**不是**「內容完整性」。
# ══════════════════════════════════════════════════════════════════════════

# ── 第三道：檔案集合綁定（**檔頭標記**，不依賴任何散文措辭）───────────────
# **帶標記的 `.md/.markdown`（全 repo、大小寫不敏感）與 `CONSTITUTION_FILES`
#   兩份名單必須完全相等。**
#
# ⚠️ 這一道 2026-09-08 被換過兩次，兩次的原因都寫在這裡，免得有人改回去：
#   **第一版**靠「搬至 `X.md`」這個**散文句式**建白名單 → 第二輪稽核五組繞過全綠
#   （`搬至 X 與 Y` 非貪婪只抓第一個／`移至` 換動詞／不寫指標／`現住址`（守衛自己的詞）／
#     移進 `docs/` 讓 per-file key 對不上）。**根因是「靠人寫的散文」。**
#   **第二版**（標記 ＋ `Path.glob("*.md")`）→ 第三輪稽核再兩組：
#     **(A1)** `Path.glob` **大小寫敏感** ⇒ 帶標記的 `GOVERNANCE.MD` 完全隱形（實測全綠）。
#             ⚠️ `.MD` 在 macOS／Windows 上**會自然發生，不必有人故意**。
#     **(A2)** 標記用**子字串**比對 ⇒ 任何根目錄 `.md` 只要**提到**這個標記就誤紅（實測）。
#   → 現行版：**全 repo 掃、副檔名與大小寫都不敏感、標記必須是檔頭的獨立一行**。
_CONSTITUTION_MARKER = "<!-- CONSTITUTION-FILE -->"

# 副檔名一律小寫比對；`.markdown` 一併涵蓋。⚠️ 不要改回單一 `"*.md"` glob（見 A1）。
_MARKDOWN_SUFFIXES = {".md", ".markdown"}
# 標記必須出現在檔頭前 N 行、且是**獨立一行**（見 A2：子字串比對會誤殺說明文件）。
_MARKER_HEAD_LINES = 20
_SCAN_SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__",
                   ".pytest_cache", "site-packages", ".mypy_cache", ".ruff_cache"}


def _iter_markdown_files():
    """全 repo 的 markdown 檔（副檔名大小寫不敏感）。"""
    for p in REPO_ROOT.rglob("*"):
        if not p.is_file():
            continue
        if any(part in _SCAN_SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in _MARKDOWN_SUFFIXES:
            yield p


def _has_marker(path: Path) -> bool:
    """標記必須是**檔頭前 N 行內的獨立一行** —— 不是「檔案裡有提到這串字」。"""
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh):
                if i >= _MARKER_HEAD_LINES:
                    return False
                if line.strip() == _CONSTITUTION_MARKER:
                    return True
    except OSError:
        return False
    return False


def _marked_files() -> set[str]:
    return {str(p.relative_to(REPO_ROOT)) for p in _iter_markdown_files() if _has_marker(p)}


def _registered_files() -> set[str]:
    return {str(p.relative_to(REPO_ROOT)) for p in CONSTITUTION_FILES}


def test_constitution_file_set_is_bidirectionally_bound():
    """**雙向綁定**：帶標記的檔 ＝ 已登記的檔。少一個或多一個都紅。"""
    marked, registered = _marked_files(), _registered_files()
    assert marked, (
        f"全 repo 找不到任何檔頭帶 `{_CONSTITUTION_MARKER}` 的 markdown。\n"
        "**這幾乎一定是標記被刪掉，而不是憲法真的不存在** —— 本條會因此安靜地停止工作。")
    only_marked, only_reg = sorted(marked - registered), sorted(registered - marked)
    assert not only_marked and not only_reg, (
        "憲法檔名單對不上：\n"
        + (f"  **帶標記但沒登記**：{only_marked}\n"
           "    ⇒ 這些檔完全沒有被檢查。修法：加進 `CONSTITUTION_FILES`，"
           "並在 `_MIN_LIVE_TIER1_PER_FILE` 替它設下限。\n" if only_marked else "")
        + (f"  **登記了但檔頭沒有標記**：{only_reg}\n"
           "    ⇒ 檔案被改名／搬走／標記被刪，或標記不在檔頭前"
           f"{_MARKER_HEAD_LINES} 行、不是獨立一行。\n" if only_reg else ""))


def test_per_file_floor_keys_match_registered_files_exactly():
    """`_MIN_LIVE_TIER1_PER_FILE` 的 key **必須恰好等於** `CONSTITUTION_FILES`。

    ⚠️ 擋一個實測過的靜默失效：把 `EXCEPTIONS.md` 移到 `docs/`、**兩支守衛路徑都同步改對**
    → key 變成 `docs/EXCEPTIONS.md`、字典裡是 `EXCEPTIONS.md` ⇒ 舊寫法 `if f in dict`
    讓它**直接沒有下限**，全綠、112 筆不再受保護。
    """
    registered = _registered_files()
    for name, d in (("_MIN_LIVE_TIER1_PER_FILE", _MIN_LIVE_TIER1_PER_FILE),
                    ("_MIN_BYTES_PER_FILE", _MIN_BYTES_PER_FILE)):
        keys = set(d)
        assert keys == registered, (
            f"`{name}` 的 key 與 `CONSTITUTION_FILES` 不一致：\n"
            f"  有登記但沒下限：{sorted(registered - keys)}\n"
            f"  有下限但沒登記：{sorted(keys - registered)}\n"
            "「不在字典裡就等於沒有下限」是一個會安靜生效的漏洞。")


# ══════════════════════════════════════════════════════════════════════════
# ⭐ 主防線：內容清單 —— 章節名不見了就紅，不看任何量測值
# ══════════════════════════════════════════════════════════════════════════
# **為什麼這是主防線、而數量下限不是**（2026-09-08 第三輪稽核逼出來的結論）：
#   * 我們真正怕的是「**某一節整個消失**」。**章節是內容形狀的，不會因為檔案長大而失效。**
#   * 數量下限量的是引用筆數，而引用密度與內容量**不成比例** ——
#     `§-1.5` 佔全檔 49.6% 卻只有 28 筆引用，剪掉它所有下限都不動。
#   * ⛔ **刻意不用位元組數當主防線**：那同樣是量測值，同樣要有人回頭調，
#     同樣會在檔案長大之後變鬆 —— 那正是前兩輪失敗的原因。
#
# **兩個方向都要紅**（同標記綁定的精神：比對兩份名單，不是比對一個門檻）：
#   * 清單裡有、憲法裡找不到 → 有人把那一節搬走／刪掉了；
#   * 憲法裡有、清單裡沒有   → 新增了頂層章節，**請有意識地把它加進清單**。
#
# ⚠️ **這一條擋得到什麼、擋不到什麼，講清楚**：
#   擋得到「**整節連標題一起消失**」（B1 那種：`§-1.5` 整段剪走 → 標題沒了 → 紅）。
#   **擋不到「留下標題、把內文掏空」** —— 那需要另一種檢查，本檔沒有做。
#   ⛔ 不得從本條全綠推論出「每一節的內容都還在」。
_DECLARED_SECTIONS: tuple[str, ...] = (
    # `CLAUDE.md` 頂層（`^## §…`）
    "§-2", "§-1.5", "§-1", "§0", "§1", "§2", "§3", "§4", "§5", "§6", "§7", "§8",
    # `§-1.5` 底下承載**客戶逐字頒布原文與總管裁決**的小節 —— 這幾節是 B1 那次
    # 被整段剪走的東西，單看頂層 `§-1.5` 在不在並不夠。
    "§-1.5.0", "§-1.5.1", "§-1.5.1a", "§-1.5.1b", "§-1.5.1c",
    "§-1.5.2", "§-1.5.3", "§-1.5.4", "§-1.5.5",
    # 2026-09-08 搬到 `EXCEPTIONS.md` 的兩張表（`CLAUDE.md` 原位置留有同名指標段，
    # 兩邊任一個在即可 —— 這正是「留指標」這個慣例該有的效果）。
    "8.2.A", "8.3.P",
)

# ⚠️ 刻意用字串串接而不是 `.format()` —— regex 裡的 `{1,6}` 會被 `.format()` 當成欄位名
#    （初稿就是這樣炸的：`KeyError: '1,6'`）。
_SECTION_ANCHOR_PREFIX = r"^(?:#{1,6}[ \t]*|\*\*)"   # markdown 標題，或本檔慣用的粗體行
# 邊界：`§-2.` 這種「ID 後面接句點再接空白」要命中；`§-1` 不得命中 `§-1.5`、
# `§-1.5.1` 不得命中 `§-1.5.1a`。⇒ 不可被字母數字/連字號接續，且不可被「點＋字母數字」接續。
_SECTION_ANCHOR_SUFFIX = r"(?![0-9A-Za-z\-])(?!\.[0-9A-Za-z])"


def _sections_present() -> set[str]:
    import re as _re
    texts = [txt for _f, txt in _read_constitution_files()]
    found = set()
    for sec in _DECLARED_SECTIONS:
        pat = _re.compile(_SECTION_ANCHOR_PREFIX + _re.escape(sec) + _SECTION_ANCHOR_SUFFIX, _re.M)
        if any(pat.search(txt) for txt in texts):
            found.add(sec)
    return found


def test_declared_sections_all_present():
    """⭐ **主防線**：清單裡的每一個章節，都必須在某一個憲法檔裡找得到標題。

    **這一條是 2026-09-08 第三輪稽核逼出來的。** 在它之前，把 `§-1.5`（全檔 **49.6%**，
    客戶三份逐字頒布原文 ＋ 兩則裁決 ＋ 七個判定）整段剪進一個沒標記、沒登記的
    `GOVERNANCE.md`，**所有守衛 20 passed 全綠** —— 因為那一整節只含 28 筆引用，
    數量下限一個都沒被觸發。
    """
    missing = [s for s in _DECLARED_SECTIONS if s not in _sections_present()]
    assert not missing, (
        f"下列憲法章節在**所有**憲法檔裡都找不到標題：{missing}\n"
        "⇒ 最可能的原因：**那幾節被搬到一個沒有登記的檔，或被刪掉了。**\n"
        "**數量下限擋不住這個** —— 引用密度與內容量不成比例"
        "（實測：`§-1.5` 佔全檔 49.6%，卻只有 28 筆引用）。\n"
        "修法：把它搬回來，或（若是**有意識**的拆檔）把新檔加標記 ＋ 登記進 "
        "`CONSTITUTION_FILES`，章節標題就會重新被找到。\n"
        "⛔ 不要為了讓測試變綠而把章節名從 `_DECLARED_SECTIONS` 刪掉。")


def test_declared_section_list_has_no_unlisted_top_level_sections():
    """反向：憲法裡出現了清單沒有的**頂層**章節 → 紅，逼人有意識地更新清單。

    只有兩份名單互相綁死，這條規則才不會隨時間鬆掉 —— 同標記綁定的道理。
    """
    import re as _re
    seen = set()
    for _f, txt in _read_constitution_files():
        for m in _re.finditer(r"^##\s+(§-?[0-9][0-9A-Za-z.\-]*)\.", txt, _re.M):
            seen.add(m.group(1))
    unlisted = sorted(seen - set(_DECLARED_SECTIONS))
    assert not unlisted, (
        f"憲法裡有頂層章節不在 `_DECLARED_SECTIONS` 清單裡：{unlisted}\n"
        "新增頂層章節時請**同時**把它加進清單 —— 否則它從一開始就不受主防線保護。")


# ── 主防線之二：登記簿的**每一列**（`EX-*` / `P-*` / `GAP-*` ID）────────────
# **為什麼章節清單還不夠**（2026-09-08 第三輪稽核 B3）：
#   章節清單擋得住「整節連標題一起消失」，**擋不住「從一節的尾巴剪掉一半的列」** ——
#   實測：把 `8.3.P` 尾端 **53 筆引用 / 38,634 bytes** 剪進未登記的 `PENDING.md`
#   （標題還在、per-file 259→206 仍高於下限 200）⇒ **22 passed 全綠**。
#
# → 兩張表的**內容單位就是那些 ID**，而它們是機器可讀的（`test_retired_exception_ids.py`
#   早就在解析同一批東西）。**ID 消失 ＝ 那一列被搬走或刪掉，直接紅。**
#   這仍然是「**比對兩份名單**」，不是門檻 —— 不會因為檔案長大而失效。
#
# ⚠️ **方向刻意只有一個（不得消失，可以新增）**，理由據實寫明：
#   新增 `P-*` 列是**常態**（本 PR 自己就加了 3 列），要求每加一列就改測試會製造
#   高頻 churn，而「多一個 ID」**不會讓任何內容消失** —— 它不是我們怕的那件事。
#   ⇒ 這裡的不對稱是**有理由的**，與章節清單的雙向綁定不同，不要「順手對齊」。
_DECLARED_REGISTRY_IDS: frozenset[str] = frozenset({
    # `8.2.A` 例外表 —— 生效中的
    "EX-CACHE-1", "EX-AI-1", "EX-CRUD-1", "EX-PASSTHRU-1",
    "EX-UICACHE-1", "EX-CISCRIPT-1",
    # 同表**已退役**、依本 repo 慣例加刪除線保留在表上的兩列。**這裡列它們不是拿它們當授權**，
    # 是要確保那兩列**不會被人順手刪掉** —— 退役紀錄消失，就沒有人知道當初為什麼豁免過。
    # （⚠️ 本行的「已退役」三個字是 `test_retired_exception_ids.py` 要求的退役標記；
    #   初稿沒寫，被那支守衛當場抓到 —— 一個守衛抓到另一個守衛的作者，照實記在這裡。）
    "EX-POLICY-1", "EX-L1ORCH-1",  # ← 兩者皆**已退役**（此處只保護該列不被刪，不是引用其授權）
    # `8.3.P` 待判定表
    "P-NAVCACHE-1", "P-NDCCACHE-1", "P-UIHTTP-1", "P-UIGSPREAD-1", "P-UISUBPROC-1",
    "P-YFDUPE-1", "P-BENCHTZ-1", "P-WHERECONTENT-1", "P-GREYSCENARIO-1",
    "P-SINKGRAIN-1", "P-RETRYKIND-1", "P-WSTOREWRITE-1", "P-AIKEYCI-1",
    "P-CONCURGUARD-1", "P-GRIDPRESENCE-1", "P-CALLSTATIC-1",
    "GAP-SEARCH-CACHE-1", "P-AIFLAG-1", "P-POOLCACHE-1", "P-LEDGERNAV-1",
    "P-PASSTHRUSCOPE-1",
    # 2026-09-08 拆檔輪新增
    "P-PHANTOMSEC-1", "P-FROZENTABREF-1", "P-SPLITSLACK-1",
    # 2026-09-08 #833 新增（第三輪 3 列 ＋ 第五輪 2 列）。
    # ⚠️ 前三列在 #833 第三輪就登記了，**但沒有人把它們加進這份清單** ——
    #    也就是說它們有五輪的時間可以被靜默搬走而這條主防線看不到。
    #    **新增登記簿列的人要同時更新這裡**，否則新的一列天生不受保護。
    "P-CNHALIAS-1", "P-NAVSERIES-1", "P-ADRUNKNOWN-1",
    # GOV-SINGLE-1（O 驗收 M2）：搬移當下最可能被靜默遺失的 5 列，**只增不減**（強化）
    "P-FLOORSLACK-1", "P-GATEDLAYOUT-1", "P-HEDGESEMANTIC-1", "P-P05VERDICT-1", "P-POLICYREADDUPE-1",
    "P-ALIASSHAPE-1", "P-STALEDIV-1",
    # 2026-09-08 #833 第六輪（第四輪差異稽核抓出的三項）。
    # ⚠️ `P-COUNTGUARD-1` 記的正是「數這張表的那道守衛是 **fail-open**」——
    #    **本清單是比對名單、不是門檻**，所以它擋得住「這一列被刪掉」，
    #    但擋不住「上表被塞進一列它認不出來的」。兩者不要混為一談。
    "P-COUNTGUARD-1", "P-MIXEDROWDATE-1", "P-SAMESOURCE-1",
    # 2026-09-08 隨 #834 併入 main 的三列。**本清單是「內容不得靜默消失」的比對名單**，
    # ⇒ 別人加的列同樣該進來；漏掉它們，就是重演 #833 那三列「五輪沒被保護」的同一個缺口。
    "P-SECLABEL-1", "P-TILEARGS-1", "P-FETCHPOINTER-1",
})

_REGISTRY_ID_RE = __import__("re").compile(r"\b(?:EX|P|GAP)-[A-Z0-9]+(?:-[A-Z0-9]+)*\b")


def _registry_ids_present() -> set[str]:
    """憲法各檔裡**以該 ID 開頭**的表格第一格 —— 也就是「**它的定義列**」。

    ⚠️ **「開頭 token」這個較嚴的條件是 2026-09-08 第四輪稽核逼出來的**，理由：
    舊版只問「這個 ID 有沒有出現在**某個**第一格」，而那可以被**交叉引用**滿足 ——
    例如 `P-POOLCACHE-1` 那一列的第一格裡就寫著「起因見 … `EX-CRUD-1` 該列 …」。
    ⇒ 把 `EX-CRUD-1` 的**定義列整列刪掉**，舊版**照樣綠**。
    **實測（量測日 2026-09-08）：32 個 ID 裡有 6 個處於這種「別名狀態」**
    （`EX-AI-1` / `EX-CRUD-1` / `EX-PASSTHRU-1` / `EX-UICACHE-1` /
      `P-AIKEYCI-1` / `P-WSTOREWRITE-1`），它們的定義列**合計佔 `EXCEPTIONS.md` 約三分之一**。
    ⚠️ **而且本 PR 自己把別名數從 3 提到 6** —— 靠它新增的那張指代宣告表。
    改成「必須是開頭 token」之後 **32/32 仍然滿足**（drop-in，零誤報）。

    ⛔ **這只堵住「交叉引用」那一半，堵不住「指標列」那一半** ——
       一列刻意寫成 `| **EX-CRUD-1** —— 已搬至 X |` 的指標列照樣是開頭 token。
       **那一半登記在 `EXCEPTIONS.md` 的 `8.3.P` → `P-SPLITSLACK-1` 缺口 (d)。**
    """
    out: set[str] = set()
    for _f, txt in _read_constitution_files():
        for line in txt.split("\n"):
            s = line.lstrip()
            if not s.startswith("|"):
                continue
            cell = s[1:].split("|", 1)[0].strip()
            # 允許前置的刪除線／粗體／反引號標記（退役列寫成 `~~**EX-POLICY-1**~~`）
            head = cell.lstrip("~*` ")
            for _id in _REGISTRY_ID_RE.findall(cell):
                if head.startswith(_id):
                    out.add(_id)
    return out


def test_declared_registry_ids_all_present():
    """⭐ **主防線之二**：登記簿的每一列都不得靜默消失。

    **這一條是 2026-09-08 第三輪稽核 B3 逼出來的。** 在它之前，把 `8.3.P` 尾端
    53 筆引用 / 38,634 bytes 剪進未登記的檔（**逐字照著約定的措辭寫指標**）
    → **22 passed 全綠**：章節標題還在、per-file 下限還沒破。
    """
    missing = sorted(_DECLARED_REGISTRY_IDS - _registry_ids_present())
    assert not missing, (
        f"下列登記簿 ID 在**所有**憲法檔的表格裡都找不到了：{missing}\n"
        "⇒ 最可能的原因：**那幾列被搬到一個沒有登記的檔，或被刪掉了。**\n"
        "數量下限與章節清單都擋不住這個（實測：剪掉 53 筆引用、標題還在 ⇒ 全綠）。\n"
        "修法：搬回來，或（若是**有意識**的拆檔）把新檔加標記 ＋ 登記進 `CONSTITUTION_FILES`。\n"
        "⛔ 退役一列請照本 repo 慣例**加刪除線保留在表上**，不要把 ID 整個刪掉 ——"
        "本條讀的是表格第一格，劃線的列**照樣算存在**。")


def test_guard_still_sees_the_whole_constitution():
    """**反空轉**：確認本守衛真的還在看整部憲法，而不是安靜地只看了一半。

    這一條擋的不是「憲法寫錯」，是「**守衛自己壞了但沒人發現**」。
    2026-09-08 拆檔實測：只讀 `CLAUDE.md` 的話 `hard` 仍是 0、測試全綠，
    但覆蓋率掉掉 55.4%。**沒有這一條，那次退化不會有任何訊號。**
    """
    per_file: dict[str, int] = {}
    for fname, text in _read_constitution_files():
        per_file[fname] = sum(
            1 for r in parse_references(text) if not r.struck and r.is_tier1
        )
    total = sum(per_file.values())

    empty = sorted(f for f, n in per_file.items() if n == 0)
    assert not empty, (
        f"下列憲法檔**一筆活的 Tier-1 引用都沒有**：{empty}\n"
        "這幾乎一定是「檔案被讀到了，但內容不是預期的那份」——"
        "例如路徑指到一個空殼、或內容被搬走而 `CONSTITUTION_FILES` 沒跟著改。\n"
        f"各檔實測：{per_file}")

    # ⚠️ 這裡**不寫** `if f in _MIN_LIVE_TIER1_PER_FILE` —— 「不在字典裡就等於沒有下限」
    #    正是 2026-09-08 實測過的靜默漏洞（把檔案移進 `docs/` 之後 key 對不上、全綠）。
    #    key 一致性由 `test_per_file_floor_keys_match_registered_files_exactly` 保證，
    #    此處直接索引：真的少了 key 就 `KeyError` 炸掉，**不會安靜跳過**。
    shrunk = sorted(
        (f, n, _MIN_LIVE_TIER1_PER_FILE[f])
        for f, n in per_file.items()
        if n < _MIN_LIVE_TIER1_PER_FILE[f]
    )
    assert not shrunk, (
        "下列憲法檔的活 Tier-1 引用掉到它自己的下限以下："
        + "、".join(f"{f} {n} < {lo}" for f, n, lo in shrunk) + "\n"
        "最可能的原因：**這個檔的一部分被搬到別的檔了，而那個檔沒有被登記** ——"
        "總下限擋不住這種『搬走一半』（2026-09-08 實測：看得到 315、看不到 111，仍然全綠）。\n"
        "先確認 `CONSTITUTION_FILES` 列全了；確認之後若真的是有意識的瘦身，"
        "再現場重新量測並下修這個檔的下限，**同時註明量測日與理由**。")

    assert total >= _MIN_LIVE_TIER1_REFS, (
        f"本守衛目前只看得到 {total} 筆活的 Tier-1 引用，低於下限 "
        f"{_MIN_LIVE_TIER1_REFS}（各檔：{per_file}）。\n"
        "最可能的原因：**憲法內容被搬走了，但 `CONSTITUTION_FILES` 沒跟著更新** ——"
        "那會讓本守衛安靜地少檢查一整批引用，而其他測試**全部照樣綠燈**。\n"
        "先確認 `CONSTITUTION_FILES` 列全了；確認之後若憲法是真的變小了，"
        "再**有意識地**下修 `_MIN_LIVE_TIER1_REFS` 並就地寫明新的量測與理由。")

    # ── 餘裕 ratchet：檔案長大時，逼下限跟著長 ──────────────────────────
    too_slack = sorted(
        (f, n, _MIN_LIVE_TIER1_PER_FILE[f])
        for f, n in per_file.items()
        if f != _ZONED_FILE and n > _MIN_LIVE_TIER1_PER_FILE[f] * _PER_FILE_FLOOR_MAX_SLACK
    )
    assert not too_slack, (
        "下列憲法檔已經長到遠高於它自己的下限，**保護力正在安靜地衰減**："
        + "、".join(f"{f} 實測 {n} > 下限 {lo} × {_PER_FILE_FLOOR_MAX_SLACK}" for f, n, lo in too_slack)
        + "\n下限是絕對值：檔案越大，『可以被靜默搬走而不觸發紅燈』的量就越多。\n"
        "**請把該檔的下限往上調**，並就地註明量測日與理由。\n"
        "⚠️ **新下限必須「只升不降」：取 `max(現行下限, 現值×0.8)`。**\n"
        "   ⛔ **不要**照舊版寫的「取現值的 75~80%」直接算 —— 那句話 2026-09-08 被實測推翻：\n"
        "   `CLAUDE.md` 現值 185、現行下限 150，而 185×0.75 ＝ 138 **比現行下限還低**，\n"
        "   照著做等於**放寬**。實測後果：最大可靜默搬走的連續區塊由 **56.9% 變成 73.8%**。\n"
        "   **一條寫在守衛裡的補救建議，自己是個放寬指令 —— 這是本檔踩過最貴的一次。**\n"
        "⛔ 不要改大 `_PER_FILE_FLOOR_MAX_SLACK` 來閉嘴 —— 那正好是這條要防的動作。")

    # ── PROJECT_RULES 分區下限（附錄 A／B／C 各自獨立；本文另設）──
    rules_text = dict(_read_constitution_files())[_ZONED_FILE]
    zone_bad = [p for p in zone_floor_problems(rules_text) if "引用" in p or "錨點" in p]
    assert not zone_bad, "PROJECT_RULES 分區活引用下限未過：\n" + "\n".join(zone_bad) + "\n" + _ZONE_HOW


def test_constitution_files_have_not_been_gutted():
    """⭐ **位元組下限**：章節標題還在，不代表內文還在。

    2026-09-08 第四輪稽核：保留全部 `§-1.5*` 標題、內文搬進未登記的檔
    ⇒ **48.9% 消失、23 passed 全綠**。章節清單看不到這種掏空，**只有位元組數看得到**。
    """
    sizes = {f: (REPO_ROOT / f).stat().st_size for f in _MIN_BYTES_PER_FILE}

    gutted = sorted((f, n, _MIN_BYTES_PER_FILE[f]) for f, n in sizes.items()
                    if n < _MIN_BYTES_PER_FILE[f])
    assert not gutted, (
        "下列憲法檔小於它自己的位元組下限："
        + "、".join(f"{f} {n:,} < {lo:,}" for f, n, lo in gutted) + "\n"
        "⇒ 最可能的原因：**有人保留了標題、把內文搬走了**（章節清單看不到這種掏空）。\n"
        "若這是**有意識**的拆檔：把新檔加標記 ＋ 登記，並**重新量測**下限"
        "（`wc -c`，取 `max(現行下限, 新現值×0.8)`）。\n"
        "⛔ 不要為了讓測試變綠而直接把下限調到剛好通過。")

    too_slack = sorted((f, n, _MIN_BYTES_PER_FILE[f]) for f, n in sizes.items()
                       if f != _ZONED_FILE and n > _MIN_BYTES_PER_FILE[f] * _PER_FILE_FLOOR_MAX_SLACK)
    assert not too_slack, (
        "下列憲法檔已遠大於它自己的位元組下限，**保護力正在安靜地衰減**："
        + "、".join(f"{f} {n:,} > {lo:,}×{_PER_FILE_FLOOR_MAX_SLACK}" for f, n, lo in too_slack)
        + "\n**請把下限往上調**：取 `max(現行下限, 現值×0.8)`（**只升不降**），並註明量測日。")

    # ── PROJECT_RULES 分區 bytes 下限（附錄 A／B／C 各自獨立；本文另設）──
    zone_bad = [p for p in zone_floor_problems((REPO_ROOT / _ZONED_FILE).read_text("utf-8"))
                if "bytes" in p or "錨點" in p]
    assert not zone_bad, "PROJECT_RULES 分區位元組下限未過：\n" + "\n".join(zone_bad) + "\n" + _ZONE_HOW


def test_every_exemption_is_still_needed():
    """豁免清單不得腐爛：列在 EXEMPTIONS 卻已經用不到的，必須移除。

    沒有這條，豁免清單會變成一個只進不出的垃圾桶 —— 而一份會說謊的豁免清單，
    正是 §8.2.A.0 規則 2/3 點名的失效模式（人工維護的窮舉清單必然過期）。
    """
    used: set[str] = set()
    for _fname, text in _read_constitution_files():
        _, _, u = audit(text, REPO_ROOT)
        used |= u
    stale = sorted(set(EXEMPTIONS) - used)
    assert not stale, (
        "下列豁免已經沒有作用（CLAUDE.md 內已經沒有這個活的引用了），請從 EXEMPTIONS 移除：\n  "
        + "\n  ".join(stale)
    )


# --------------------------------------------------------------------------
# 合成樣本：刪除線判定的兩個方向
# --------------------------------------------------------------------------
# 這兩條是本檔的核心行為守衛。**兩個方向都要測**：
#   * 只測「會紅」→ 守衛可能過緊，會逼人刪歷史紀錄（不可逆傷害）。
#   * 只測「不會紅」→ 守衛可能全程空轉，等於沒有守衛。
_GHOST = "services/this_file_does_not_exist_zzz.py"


def test_struck_through_reference_to_missing_file_does_not_fire(tmp_path):
    """劃掉的引用即使指向不存在的檔案，也**不得**紅燈 —— 那是已正確退役的紀錄。"""
    text = f"| ~~舊欄位~~ | ~~`{_GHOST}:33-38`~~ | **v19.251 退役** |"
    hard, _, _ = audit(text, tmp_path)
    assert hard == [], f"劃掉的引用被誤判為違規：{[(r.cited, w) for r, w in hard]}"


def test_live_reference_to_missing_file_does_fire(tmp_path):
    """沒劃掉的引用指向不存在的檔案，**必須**紅燈。"""
    text = f"見 `{_GHOST}` 的實作。"
    hard, _, _ = audit(text, tmp_path)
    assert [r.cited for r, _ in hard] == [_GHOST]


def test_same_line_mixed_struck_and_live_are_separated(tmp_path):
    """同一行同時有劃掉與沒劃掉的引用時，只有沒劃掉的那個算數。

    這是 `CLAUDE.md` §2.1 表格最常見的形態（一格劃掉、隔壁格還活著），
    也是「整行含 `~~` 就跳過」這種偷懶作法會漏掉真違規的地方。
    """
    text = f"| ~~`{_GHOST}`~~ 已退役 | 現行見 `services/still_missing_zzz.py` |"
    hard, _, _ = audit(text, tmp_path)
    assert [r.cited for r, _ in hard] == ["services/still_missing_zzz.py"]


def test_multiline_strikethrough_is_honoured(tmp_path):
    """刪除線可以跨行（`CLAUDE.md` §-1.5.5 盲點 1 就是這種寫法）。"""
    text = f"1. 本次授權僅此一檔。~~見 `{_GHOST}`\n   （詳見末列）；~~ 其餘未掃。"
    hard, _, _ = audit(text, tmp_path)
    assert hard == []


def test_unpaired_strikethrough_does_not_swallow_later_references(tmp_path):
    """單邊 `~~` 不得把後面的內容整片吃掉變成「不檢查」。

    若採全域貪婪配對，一個手滑的單邊 `~~` 會讓它之後所有引用集體翻面 ——
    守衛會安靜地停止工作，而且沒有人會發現。
    """
    # 樣本刻意這樣排：單邊 `~~` → 中間一個**活的**壞引用 → 後面一組正常的 `~~…~~`。
    # 全域貪婪配對會把「單邊 `~~`」跟後面那組的**開頭** `~~` 配成一對，
    # 於是中間那個活的壞引用被整片吃掉、安靜地不再被檢查。
    text = (
        "一個手滑的 ~~ 單邊標記\n"
        + ("填充說明文字\n" * 40)
        + f"這個是活的、必須被抓到 `{_GHOST}`\n"
        + ("更多填充\n" * 40)
        + "| ~~services/already_retired_zzz.py~~ | 已退役 |"
    )
    hard, _, _ = audit(text, tmp_path)
    assert [r.cited for r, _ in hard] == [_GHOST]


def test_line_number_beyond_eof_fires(tmp_path):
    """行號超出檔尾要紅燈；界內則不紅。"""
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "mod.py").write_text("a\nb\nc\n", encoding="utf-8")
    over, _, _ = audit("見 `pkg/mod.py:99`", tmp_path)
    assert len(over) == 1 and "行號超出檔尾" in over[0][1]
    ok, _, _ = audit("見 `pkg/mod.py:2`", tmp_path)
    assert ok == []


def test_globs_and_dotted_module_paths_are_not_treated_as_files(tmp_path):
    """glob 與模組路徑不是檔案引用，不得誤判。

    `ui/tab*.py`、`docs/*.md` 是樣式；`shared/schemas.TW_PMI_RACE_SOURCES` 是
    「路徑 + 符號名」，結尾不是副檔名。三者都不該進入存在性檢查。
    """
    text = "`ui/tab*.py` 與 `docs/*.md`，以及 `shared/schemas.TW_PMI_RACE_SOURCES`"
    hard, warns, _ = audit(text, tmp_path)
    assert hard == [] and warns == []


def test_bare_filename_is_warning_not_failure(tmp_path):
    """裸檔名只給 warning —— 理由見本檔 docstring（Tier 2 段）。"""
    hard, warns, _ = audit("如 tab1_macro.py 或 tab3_portfolio.py 中的私有取數", tmp_path)
    assert hard == []
    assert {r.cited for r, _ in warns} == {"tab1_macro.py", "tab3_portfolio.py"}


# ═══════════════════════════════════════════════════════════
# ⭐ `8.3.P` 待判定表的**計數**，機器數一次（GOV-SINGLE-1：兩段合為單表）
#
# **這一條是被真事故逼出來的**（#833 第五輪）：往一張自稱「逐位元組搬過來」的表塞了
# 三列新登記，而旁邊那段計數一個字都沒改，**四輪 CI 全綠**，因為沒有任何守衛在數它。
# **一個只寫在散文裡的不變式，等於沒有不變式。**
#
# GOV-SINGLE-1 把原 `EXCEPTIONS.md` 併入 `PROJECT_RULES.md` 附錄 C 之後，「上表／本段」
# 兩段分列取消（那兩段的區分只為了讓「上表是純搬移」可以用 `diff` 驗；檔案已不存在，
# 該性質由 git 歷史承擔）；本守衛仍然 fail-closed：恰好 1 行生效宣告、宣告值＝機器實數。
# ═══════════════════════════════════════════════════════════

_ROW_ID_RE = __import__("re").compile(r"^\|\s*~*\*\*((?:EX|P|GAP)-[A-Z0-9]+(?:-[A-Z0-9]+)*)\*\*")
_COUNT_RE = __import__("re").compile(r"\*\*計數\*\*：本表共 \*\*(\d+) 列\*\*")


def _p_table_count(text: str) -> int:
    """`PROJECT_RULES.md` 附錄 C `#### 8.3.P` 底下有幾列登記（行首 `#` 會被當成章節標題）。"""
    n = 0
    sec = ""
    for line in text.split("\n"):
        if line.startswith("#"):
            sec = line
        if _ROW_ID_RE.match(line) and sec.startswith("#### 8.3.P"):
            n += 1
    return n


def test_the_p_table_declared_count_matches_what_is_actually_there():
    """⭐ 「本表共 N 列」必須與**實際列數**相符，且生效宣告恰好 1 行。"""
    _pr = [f for f in CONSTITUTION_FILES if f.name == "PROJECT_RULES.md"]
    assert _pr, f"CONSTITUTION_FILES 裡沒有 PROJECT_RULES.md：{[f.name for f in CONSTITUTION_FILES]}"
    _txt = _pr[0].read_text(encoding="utf-8")
    # 只讀**沒有被劃掉**的那一行計數（劃掉的是歷史，不是現況）。
    _live = [m for line in _txt.split("\n") if not line.lstrip("> ").startswith("~~")
             for m in [_COUNT_RE.search(line)] if m]
    assert len(_live) == 1, (
        f"找到 {len(_live)} 行**生效中**的計數宣告，應該恰好 1 行。\n"
        "（0 行 ＝ 有人把它刪了或改了句式；>1 行 ＝ 有人新增一行卻沒把舊的劃掉。）")
    _declared = int(_live[0].group(1))
    _actual = _p_table_count(_txt)
    assert _declared == _actual, (
        f"計數對不上 —— 宣告：本表共 {_declared} 列；實際：{_actual} 列。\n"
        "新增／移除 `8.3.P` 登記列時，請同批更新「**計數**：本表共 **N 列**」那一行。")


# ═══════════════════════════════════════════════════════════
# ⭐ GOV-SINGLE-1：前綴錨點存在性斷言（附錄 A／B／C）
#
# 全 repo 他處寫的「`CLAUDE.md` §X」「`PROCESS.md` §X」「`EXCEPTIONS.md` 8.2.A／8.3.P」，
# 靠 `PROJECT_RULES.md` 附錄的前綴錨點承接（見 `CLAUDE.md`「錨點宣告」）。
# 錨點標題消失 ＝ 舊引用整批懸空 → 本斷言紅燈。
# ═══════════════════════════════════════════════════════════
_APPENDIX_HEADINGS = ("## 附錄 A｜", "## 附錄 B｜", "## 附錄 C｜")
_APPENDIX_B_SECTIONS = tuple(f"### 附錄 B §{n} " for n in range(1, 9))


def test_prefixed_appendix_anchors_present():
    import re as _re
    _pr = [f for f in CONSTITUTION_FILES if f.name == "PROJECT_RULES.md"]
    assert _pr, "CONSTITUTION_FILES 裡沒有 PROJECT_RULES.md"
    txt = _pr[0].read_text(encoding="utf-8")
    missing = [h for h in _APPENDIX_HEADINGS if h not in txt]
    missing += [h for h in _APPENDIX_B_SECTIONS if h not in txt]
    # 附錄 A：§-2 … §8 標題（`## §…` 頂層形式）
    for sec in ("§-2", "§-1.5", "§-1", "§1", "§2", "§3", "§4", "§5", "§6", "§7", "§8"):
        if not _re.search(r"^##\s+" + _re.escape(sec) + r"[.\s]", txt, _re.M):
            missing.append("附錄 A " + sec)
    # 附錄 C：8.2.A／8.3.P
    for sec in ("8.2.A", "8.3.P"):
        if not _re.search(_SECTION_ANCHOR_PREFIX + _re.escape(sec) + _SECTION_ANCHOR_SUFFIX, txt, _re.M):
            missing.append("附錄 C " + sec)
    assert not missing, f"PROJECT_RULES.md 前綴錨點缺失：{missing}\n舊引用（「CLAUDE.md §X」等）會整批懸空。"


# ── GOV-SINGLE-1：入口檔與客戶逐字原文保護（總管2 裁示 c7448687941；G 條件 c7448675387 第四節）──────────
_CLIENT_VERBATIM_SHA256 = {
    "§-1.5.1": "e171601f82355f57b855f1992d293635aa66330d1a7fce17561017bd3e9dbd76",   # v1（2026-08-27 第一版）
    "§-1.5.1a": "a2c00af92c50e3c6fc02e7c09a060f031f7632066b26ea0b1b5913d3d591e7b1",  # v2 精煉版
    "§-1.5.1c": "3b4cbfde46004241ed12c1a39f1e9c6aa2320a712fbe09567d5e59b0d5cfa7fc",  # v3 運行手冊
}
_ENTRY_REQUIRED_MARKERS = (
    "開工必讀順序 ＝ 本檔 → `PROJECT_RULES.md` → `docs/HANDOFF.md`",
    "本行為 Claude 唯一啟動入口原文",          # 開工必讀順序原句（HANDOFF §0 第 4 點指向此處）
    "**附錄 A §X**",                              # D1 前綴宣告（錨點宣告表）
    "凌駕 `PROJECT_RULES.md` 其餘各節",           # 位階單句
    "Governance Sync V1.0",
    "不覆蓋產品藍圖、金融語意、資料權利、安全或既有 Gate",
    "第 0 節永遠不准刪＝客戶 2026-09-28 裁示",
)


def _entry_text() -> str:
    return (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")


def test_entry_file_keeps_its_load_bearing_content():
    """入口檔不得只靠位元組撐場：必讀順序原句、D1 前綴宣告、位階單句、Governance Sync 區塊與
    「不覆蓋…資料權利、安全或既有 Gate」定位句，缺一即紅（G-3）。"""
    txt = _entry_text()
    missing = [m for m in _ENTRY_REQUIRED_MARKERS if m not in txt]
    assert not missing, f"入口檔缺必要內容：{missing}"


def test_client_verbatim_blocks_unchanged():
    """⭐ G-8 / 總管2 裁示：客戶逐字頒布原文（v1／v2／v3）**不搬、不改**，留在 `CLAUDE.md` 封存區；
    逐塊 sha256 必須與 `8666d2df:CLAUDE.md` 的原文塊一致（三個標題守衛＋位元組守衛）。"""
    import hashlib
    import re as _re
    txt = _entry_text()
    for sec, want in _CLIENT_VERBATIM_SHA256.items():
        m = _re.search(r"^### " + _re.escape(sec) + r" 客戶逐字頒布原文[^\n]*\n\n(.*?)\n(?=\n### §|\n---|\Z)",
                       txt, _re.S | _re.M)
        assert m, f"CLAUDE.md 找不到封存區標題 `### {sec} 客戶逐字頒布原文`（客戶原文被搬走或標題被改）"
        got = hashlib.sha256(m.group(1).encode("utf-8")).hexdigest()
        assert got == want, (
            f"{sec} 客戶逐字原文位元組已改變：{got} != {want}\n"
            "⛔ 這三塊是客戶頒布原文，不得刪、改、搬、「優化」（Gate：BL-0538／DEC-2026-12-06-02）。")


def test_tombstones_present_for_retired_sections():
    """D5 墓碑（總管2 裁示 c7448687941；O 條件 c7448888066）：`§0`／`§-1.5.2`／`§-1.5.5` 標題必須還在，
    且標題下一行是 `〔GOV-SINGLE-1 墓碑` 一行（取代出處＋`8666d2df` 錨點）。"""
    import re as _re
    txt = (REPO_ROOT / "PROJECT_RULES.md").read_text(encoding="utf-8")
    for head in (r"## §0\. ", r"### §-1\.5\.2 ", r"### §-1\.5\.5 "):
        m = _re.search(r"^" + head + r"[^\n]*\n(〔GOV-SINGLE-1 墓碑[^\n]*8666d2df:CLAUDE\.md:[^\n]*)", txt, _re.M)
        assert m, f"墓碑缺失或格式不符：{head}（標題下一行須為〔GOV-SINGLE-1 墓碑…8666d2df:CLAUDE.md:行段…〕）"


def test_position_declaration_is_not_flattened():
    """G-5／P1／P2：0.1 必須同時保有——唯一可編修本文與保護區位階句、附錄 C 已登錄 EX 例外不因『牴觸取嚴』失效。"""
    txt = (REPO_ROOT / "PROJECT_RULES.md").read_text(encoding="utf-8")
    i = txt.index("### 0.1 位階宣告")
    j = txt.index("### 0.2 射程")
    sec = txt[i:j]
    for must in ("唯一可編修的規則本文", "保護區位階等同附錄 A", "不因上述「牴觸取嚴」而失效",
                 "不凌駕附錄 A 的任何一節", "`§-1.5` **不**凌駕 `§-1`"):
        assert must in sec, f"0.1 位階宣告缺必要句：{must}"


# ── C5：附錄關鍵原句存在斷言（O NB1 c7448888066／c7449155930；總管2 指示）──────────────────
# 守衛原本攔不住「單一附錄小節本文被掏空（含等長填充）」；PROCESS 獨有規則（防幻覺 >10 輪重讀、
# 迴圈至多 3 次、同一報錯連 2 次停機）在原檔也無機器守護。本斷言對「小節＋關鍵原句」雙重定位：
# 句子必須出現在**該小節範圍內**（不是全檔任一處），所以把句子搬到別處或填充小節都會紅。
_APPENDIX_KEY_SENTENCES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    # key: (小節起始標題 regex, 下一個同級標題 regex, 必含原句)
    "附錄 B §1（防幻覺）": (
        r"^### 附錄 B §1 ", r"^### 附錄 B §2 ",
        ("對話超過 10 輪時，修改程式碼前**必須重新讀取目標檔**（不准信任記憶）",)),
    "附錄 B §5（停機門檻）": (
        r"^### 附錄 B §5 ", r"^### 附錄 B §6 ",
        ("針對同一個報錯，若連續重試 2 次未果，**立即停機**",)),
    "附錄 B §7（迴圈上限）": (
        r"^### 附錄 B §7 ", r"^### 附錄 B §8 ",
        ("（同一問題至多 3 次）",)),
    "附錄 A §2（Freshness／is_stale）": (
        r"^## §2\. ", r"^## §3\. ",
        ("過期 cache 回傳須帶 `is_stale` 旗標,**禁止**靜默返回",)),
}


def test_appendix_key_sentences_present_in_their_sections():
    import re as _re
    txt = (REPO_ROOT / "PROJECT_RULES.md").read_text(encoding="utf-8")
    problems = []
    for name, (start, nxt, sentences) in _APPENDIX_KEY_SENTENCES.items():
        ms = _re.search(start, txt, _re.M)
        if not ms:
            problems.append(f"{name}：找不到小節標題")
            continue
        me = _re.search(nxt, txt[ms.end():], _re.M)
        body = txt[ms.end(): ms.end() + me.start()] if me else txt[ms.end():]
        for sent in sentences:
            if sent not in body:
                problems.append(f"{name}：小節內缺關鍵原句「{sent}」")
    assert not problems, "附錄關鍵原句遺失（小節被掏空或原句被搬走）：\n" + "\n".join(problems)


# --------------------------------------------------------------------------
# 分區下限的負控（B1／B2；P0 根源糾正 c7499492820）：突變後轉紅、還原後轉綠
def _rules_text() -> str:
    return (REPO_ROOT / _ZONED_FILE).read_text("utf-8")


def _replace_zone(text: str, zone: str, new_body: str) -> str:
    lines = text.split("\n")
    a, b = split_rules_zones(text)[zone]
    return "\n".join(lines[:a - 1] + new_body.split("\n") + lines[b:])


def _zone_text(text: str, zone: str) -> str:
    a, b = split_rules_zones(text)[zone]
    return "\n".join(text.split("\n")[a - 1:b])


def test_zone_floors_baseline_green_and_restorable():
    t = _rules_text()
    assert zone_floor_problems(t) == []
    gutted = _replace_zone(t, "appendix_C", _zone_text(t, "appendix_C")[:50_000])
    assert zone_floor_problems(gutted)
    assert zone_floor_problems(t) == []  # 還原後轉綠


def test_zone_floor_each_appendix_gutted_turns_red():
    t = _rules_text()
    for zone in _APPENDIX_ZONES:
        z = _zone_text(t, zone)
        head = z.split("\n", 1)[0]
        mutated = _replace_zone(t, zone, head + "\n\n（已刪）")
        assert any(zone in p for p in zone_floor_problems(mutated)), zone


def test_zone_floor_blocks_old_offset_loophole():
    """舊制漏洞：附錄縮小可被本文長大抵銷。新制各區獨立，仍須紅。"""
    t = _rules_text()
    half = _zone_text(t, "appendix_A")[:70_000]
    padded_body = _zone_text(t, "body") + "\n" + ("填充 " * 40_000)
    mutated = _replace_zone(_replace_zone(t, "appendix_A", half), "body", padded_body)
    assert len(mutated.encode("utf-8")) > len(t.encode("utf-8"))  # 總量反而更大
    assert any("appendix_A" in p for p in zone_floor_problems(mutated))


def test_zone_floor_allows_legit_body_full_rewrite_but_not_emptying():
    t = _rules_text()
    rewritten = "# PROJECT_RULES（全文取代後）\n" + "\n".join(
        f"規則 {i}｜`tests/test_constitution_file_refs.py` 引用" for i in range(2600))
    ok = _replace_zone(t, "body", rewritten)
    assert zone_floor_problems(ok) == [], zone_floor_problems(ok)  # 本文大幅改寫（縮至約 150KB）不誤紅
    emptied = _replace_zone(t, "body", "# PROJECT_RULES\n（本文已刪）")
    problems = zone_floor_problems(emptied)
    assert any("body" in p for p in problems)  # 清空本文仍紅


def test_zone_floor_body_citation_loss_turns_red():
    t = _rules_text()
    no_refs = _replace_zone(t, "body", "\n".join("規則說明" * 10 for _ in range(4000)))
    assert any("body 活 Tier-1" in p for p in zone_floor_problems(no_refs))


def test_zone_floor_anchor_tampering_turns_red():
    t = _rules_text()
    assert zone_floor_problems(t.replace("## 附錄 B｜", "## 附錄 X｜", 1))
    assert zone_floor_problems(t + "\n## 附錄 C｜重複\n")  # 錨點不唯一
    swapped = t.replace("## 附錄 A｜", "## 附錄 Q｜", 1).replace("## 附錄 B｜", "## 附錄 A｜", 1).replace("## 附錄 Q｜", "## 附錄 B｜", 1)
    assert zone_floor_problems(swapped)  # 次序錯亂


def test_zone_anchor_heading_shift_plus_hollowing_turns_red():
    """G #1440 M1：把「## 附錄 A｜」標題上移約 120KB（本文被算進附錄）並掏空附錄 A 近半內容 → 必須紅。"""
    t = _rules_text()
    lines = t.split("\n")
    a_first, _ = split_rules_zones(t)["appendix_A"]
    a_idx = a_first - 1
    head = lines[a_idx]
    # 往上找約 120KB 的位置放標題
    acc, k = 0, a_idx - 1
    while k > 0 and acc < 120_000:
        acc += len(lines[k].encode("utf-8")) + 1
        k -= 1
    shifted = lines[:k] + [head] + lines[k:a_idx] + lines[a_idx + 1:]
    t2 = "\n".join(shifted)
    # 掏空 A 約 48%：刪掉 §-1.5 的大半
    zl = t2.split("\n")
    s0 = next(i for i, l in enumerate(zl) if l.startswith("## §-1.5. "))
    s1 = next(i for i, l in enumerate(zl) if l.startswith("## §-1. "))
    cut = zl[:s0 + 1] + zl[s0 + 1 + (s1 - s0) * 3 // 4: s1] + zl[s1:]
    t3 = "\n".join(cut)
    old_style = [p for p in zone_floor_problems(t3) if "前言" not in p and "內容錨點" not in p and "節 " not in p]
    assert zone_floor_problems(t3), "標題上移＋掏空仍全綠"
    assert zone_anchor_problems(t3), "內容錨點未偵測到標題上移＋掏空"
    # 只上移、不掏空：前言膨脹即紅
    assert zone_anchor_problems("\n".join(shifted))
    # 基準仍綠
    assert zone_anchor_problems(t) == [] and zone_floor_problems(t) == []
    del old_style


def test_zone_anchor_each_section_hollowed_turns_red():
    t = _rules_text()
    lines = t.split("\n")
    for z, sections in _ZONE_SECTIONS.items():
        for anchor, floor in sections:
            if floor < 800:
                continue  # 極短節（<1KB）不逐節掏空，僅靠存在性與次序
            zstart = split_rules_zones(t)[z][0] - 1
            i = next(k for k in range(zstart, len(lines)) if lines[k].startswith(anchor))
            j = i + 1
            while j < len(lines) and not any(lines[j].startswith(a) for a, _ in sections if a != anchor) \
                    and not lines[j].startswith("## 附錄"):
                j += 1
            mutated = "\n".join(lines[:i + 1] + ["（已刪）"] + lines[j:])
            assert any(anchor.strip() in p for p in zone_anchor_problems(mutated)), (z, anchor)


def test_zone_anchor_missing_or_reordered_heading_turns_red():
    t = _rules_text()
    assert zone_anchor_problems(t.replace("### 附錄 B §4 ", "### 附錄 B 第四 ", 1))
    assert zone_anchor_problems(t.replace("#### 8.3.P 尚未判定", "#### 8.3.P 待判", 1))
    swapped = t.replace("## §3. ", "## §Z. ", 1).replace("## §4. ", "## §3. ", 1).replace("## §Z. ", "## §4. ", 1)
    assert zone_anchor_problems(swapped)


def _section_span(text: str, zone: str, anchor: str) -> tuple[int, int]:
    """(起, 迄) 0-based 行索引：該節自標題起到下一個節標題前。"""
    zones = split_rules_zones(text)
    lines = text.split("\n")
    zs, ze = zones[zone][0] - 1, zones[zone][1]
    anchors = [a for a, _ in _ZONE_SECTIONS[zone]]
    pos = [next(i for i in range(zs, ze) if lines[i].startswith(a)) for a in anchors]
    k = anchors.index(anchor)
    return pos[k], (pos[k + 1] if k + 1 < len(pos) else ze)


def test_fingerprint_baseline_green():
    assert section_fingerprint_problems(_rules_text()) == []


def test_fingerprint_whole_section_replaced_by_body_copy_turns_red():
    """G R1：附錄 A §-1.5（約 66KB、含客戶逐字原文）整節換成約 53KB 的本文副本 → 必須紅。"""
    t = _rules_text()
    lines = t.split("\n")
    a, b = _section_span(t, "appendix_A", "## §-1.5. ")
    body_first, body_last = split_rules_zones(t)["body"]
    copy = lines[body_first + 100: body_first + 100 + 400]
    while len("\n".join(copy).encode("utf-8")) < 53_000:  # 湊到約 53KB（≥ bytes 下限，標題與錨點仍在）
        copy = copy + lines[body_first + 100: body_first + 300]
    n = 0
    clip = []
    for l in copy:
        clip.append(l); n += len(l.encode("utf-8")) + 1
        if n >= 53_000:
            break
    mutated = "\n".join(lines[:a + 1] + clip + lines[b:])
    problems = zone_floor_problems(mutated)
    assert any("基準行保留" in p and "§-1.5" in p for p in problems), problems


def test_fingerprint_deleting_15_percent_of_sentences_turns_red():
    t = _rules_text()
    lines = t.split("\n")
    for zone, anchor in (("appendix_A", "## §-1.5. "), ("appendix_A", "## §2. "), ("appendix_B", "### 附錄 B §4 "), ("appendix_C", "#### 8.3.P 尚未判定")):
        a, b = _section_span(t, zone, anchor)
        idxs = [i for i in range(a + 1, b) if lines[i].strip()]
        drop = set(idxs[:: max(1, round(1 / 0.15))])  # 約 15% 的非空行
        mutated = "\n".join(l for i, l in enumerate(lines) if i not in drop)
        assert any(anchor.strip() in p and "基準行保留" in p for p in zone_floor_problems(mutated)), (zone, anchor)


def test_fingerprint_minor_edits_of_one_or_two_sentences_stay_green():
    """客戶核准的最小修正（改 1～2 句）不得誤紅。"""
    t = _rules_text()
    lines = t.split("\n")
    for zone, anchor in (("appendix_A", "## §-1.5. "), ("appendix_A", "## §2. "), ("appendix_C", "**8.2.A 已知例外清單**")):
        a, b = _section_span(t, zone, anchor)
        idxs = [i for i in range(a + 1, b) if len(lines[i].strip()) > 40][:2]
        mutated_lines = list(lines)
        for i in idxs:
            mutated_lines[i] = lines[i] + "（核准更正）"
        mutated = "\n".join(mutated_lines)
        assert section_fingerprint_problems(mutated) == [], (zone, anchor)
        assert zone_floor_problems(mutated) == [], (zone, anchor, zone_floor_problems(mutated))


def test_fingerprint_short_section_requires_full_retention():
    t = _rules_text()
    lines = t.split("\n")
    a, b = _section_span(t, "appendix_B", "### 附錄 B §1 ")
    victim = next(i for i in range(a + 1, b) if lines[i].strip())
    mutated = "\n".join(lines[:victim] + lines[victim + 1:])
    assert any("§1" in p and "基準行保留" in p for p in section_fingerprint_problems(mutated))

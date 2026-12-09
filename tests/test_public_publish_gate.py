"""公開發布閘門守衛（2026-12-09 本人核准暫停公開發布；GPT 補充裁示第 1～3 點）。

公開 repo 中把資料推到任何分支或上傳 artifact 的步驟，必須受 `vars.PUBLIC_PUBLISH_ENABLED == 'true'`
閘門控制（未設＝關），權利確認前預設不公開發布；取數、內部運算與通知步驟不受影響。
已暫停之排程不得在 `on:` 出現（cron 以註解保留供還原，各自檔案測試核對）。
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"
GATE = "vars.PUBLIC_PUBLISH_ENABLED == 'true'"

#: 檔名 → 必須受閘門控制的步驟名
GATED_STEPS = {
    "export_db.yml": ["Publish fund.db → data 分支"],
    "update_macro_history.yml": ["Commit and push cache"],
    "moneydj_nav_equivalence_probe.yml": ["Upload report artifact", "Commit report to probe/moneydj-nav-results"],
    "twse_eps_probe.yml": ["Commit report to probe/twse-eps-results"],
    "fx_obs_date_probe.yml": ["Commit report to probe/fx-obs-date-results"],
    "moneydj_basic_probe.yml": ["Commit report to probe/moneydj-basic-results"],
    "yahoo_indices_sp_probe.yml": ["Commit report to probe/yahoo-indices-sp-results"],
}
#: 具名豁免（檔名, 步驟名）：只推一次性授權宣告檔、不含資料（G #1507 判可接受；待 GPT 確認）
EXEMPT_STEPS = {("yahoo_indices_sp_probe.yml", "Claim authorization (push claim.json before any request)")}


def _gated(cond: str) -> bool:
    """閘門須為頂層 AND 條件：不得含 `||`（避免 `always() || x && gate` 類旁路），且以 `&& gate` 結尾或僅為 gate。"""
    c = " ".join(str(cond or "").split())
    if "||" in c:
        return False
    return c == GATE or c.endswith(f" && {GATE}")


PAUSED_SCHEDULES = ["export_db.yml", "update_macro_history.yml",
                    "moneydj_nav_equivalence_probe.yml", "twse_eps_probe.yml"]


def _load(name: str) -> dict:
    return yaml.safe_load((WF / name).read_text(encoding="utf-8"))


def _on(wf: dict) -> dict:
    return wf.get("on", wf.get(True)) or {}


def _steps(wf: dict):
    for job in (wf.get("jobs") or {}).values():
        for s in job.get("steps") or []:
            yield s


@pytest.mark.parametrize("name,steps", sorted(GATED_STEPS.items()))
def test_publish_steps_are_gated(name, steps):
    wf = _load(name)
    by_name = {s.get("name"): s for s in _steps(wf)}
    for step in steps:
        assert step in by_name, f"{name} 缺步驟 {step}"
        cond = str(by_name[step].get("if") or "")
        assert _gated(cond), f"{name}「{step}」未受公開發布閘門控制：if={cond!r}"


@pytest.mark.parametrize("name", PAUSED_SCHEDULES)
def test_paused_schedules_absent(name):
    assert "schedule" not in _on(_load(name)), f"{name} 排程應已暫停"
    assert "workflow_dispatch" in _on(_load(name)), f"{name} 應保留手動觸發"


def test_every_branch_push_or_artifact_step_is_gated():
    """新增或漏列的公開出口（git push 到分支／upload-artifact）一律須過閘門；pr-check 測試產物除外。"""
    offenders = []
    for path in sorted(WF.glob("*.yml")):
        if path.name == "pr-check.yml":
            continue
        for s in _steps(yaml.safe_load(path.read_text(encoding="utf-8"))):
            run = str(s.get("run") or "")
            uses = str(s.get("uses") or "")
            publishes = "upload-artifact" in uses or any(
                "git push" in ln and not ln.strip().startswith("#") for ln in run.splitlines())
            if not publishes:
                continue
            if (path.name, s.get("name")) in EXEMPT_STEPS:
                continue
            if not _gated(str(s.get("if") or "")):
                offenders.append(f"{path.name}:{s.get('name')}")
    assert not offenders, f"未受閘門控制的公開出口：{offenders}"


def test_dividend_calendar_token_gated():
    """月曆圖經 infra.asset_publish 推公開 push-assets；未開閘不給 token → 程式退 Flex，LINE 通知照常。"""
    wf = _load("dividend_calendar_notify.yml")
    envs = [s.get("env") or {} for s in _steps(wf)]
    toks = [e["GITHUB_TOKEN"] for e in envs if "GITHUB_TOKEN" in e]
    assert toks == ["${{ vars.PUBLIC_PUBLISH_ENABLED == 'true' && secrets.GITHUB_TOKEN || '' }}"], toks
    assert "schedule" in _on(wf), "通知排程保留（只停公開發布）"


# ── 具名豁免步驟內容釘住（O #1507 c7551505313 第 5 點）：只得 add 一次性授權宣告檔 ─────────────
_CLAIM_ADD = 'git add "results/${AUTH_CODE}/claim.json"'


def _exempt_run(name: str, step: str) -> str:
    by_name = {s.get("name"): s for s in _steps(_load(name))}
    assert step in by_name, f"{name} 缺豁免步驟 {step}"
    return str(by_name[step].get("run") or "")


def _exempt_lines(run: str) -> list[str]:
    return [" ".join(ln.split()) for ln in run.splitlines() if ln.strip() and not ln.strip().startswith("#")]


@pytest.mark.parametrize("name,step", sorted(EXEMPT_STEPS))
def test_exempt_step_only_adds_claim_json(name, step):
    lines = _exempt_lines(_exempt_run(name, step))
    adds = [ln for ln in lines if ln.startswith("git add") or " git add " in f" {ln} "]
    assert adds == [_CLAIM_ADD], f"豁免步驟的 git add 只得 {_CLAIM_ADD!r}，實為 {adds!r}"
    # 不得有其他把內容納入 commit 的捷徑
    for ln in lines:
        assert "commit -a" not in ln and "--all" not in ln and "commit -am" not in ln, ln
        assert "--force" not in ln and " -f " not in f" {ln} " or ln.startswith("git clean"), ln
    # 只得推一次、且只推結果分支
    pushes = [ln for ln in lines if " push " in f" {ln} "]
    assert pushes == ['agit push origin "HEAD:refs/heads/$RESULT_BRANCH"'], pushes


@pytest.mark.parametrize("name,step", sorted(EXEMPT_STEPS))
def test_exempt_step_claim_payload_has_fixed_keys_only(name, step):
    """claim.json 只含授權識別欄位（不含資料）：printf 範本的鍵集合固定。"""
    import re
    run = _exempt_run(name, step)
    keys = set(re.findall(r'\\"?([a-z_]+)\\"?:\\"?%s', run.replace('"', '\\"'))) or set(
        re.findall(r'"([a-z_]+)":"%s"', run))
    assert keys == {"auth_code", "run_id", "run_attempt", "trigger_sha", "executed_sha", "claimed_at_utc"}, keys


def test_exempt_guard_mutants_are_caught():
    """突變：把 add 改成 `git add -A`／多一行 `git add .` → 上列斷言必紅（本測內以字串突變演練）。"""
    base = _exempt_lines(_exempt_run(*sorted(EXEMPT_STEPS)[0]))

    def _adds(lines):
        return [ln for ln in lines if ln.startswith("git add")]
    assert _adds(base) == [_CLAIM_ADD]
    assert _adds([ln.replace(_CLAIM_ADD, "git add -A") for ln in base]) != [_CLAIM_ADD]
    assert _adds(base + ["git add ."]) != [_CLAIM_ADD]

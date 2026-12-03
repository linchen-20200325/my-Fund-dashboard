"""CTRL-01 控制器測試。全部在暫存 git repo（本機 bare origin ＋ 多個 clone）內執行真 CLI；
測試資料只在 tests/fixtures；不碰產品程式、不連外網。"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
DC = HERE.parent
BR = "pilot/delivery-controller"
T0 = "2026-12-03T00:00:00Z"
T_PLUS_2H = "2026-12-03T02:00:00Z"
T_PLUS_3D = "2026-12-06T00:00:00Z"

sys.path.insert(0, str(DC))
import controller as C  # 真實 repo 內的模組（僅供純函式測試）


def git(cwd, *args, env=None, check=True):
    e = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t", **(env or {})}
    p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=e)
    if check and p.returncode != 0:
        raise AssertionError(f"git {args}: {p.stderr}")
    return p.stdout.strip()


class Env:
    def __init__(self, base: Path, tasks_fixture: str = "tasks_trial.yaml"):
        self.base = base
        self.origin = base / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", BR, str(self.origin)], check=True)
        seed = base / "seed"
        seed.mkdir()
        git(seed, "init", "-q", "-b", BR)
        d = seed / "delivery_controller"
        d.mkdir()
        shutil.copy(DC / "controller.py", d / "controller.py")
        shutil.copy(HERE / "fixtures" / tasks_fixture, d / "TASKS.yaml")
        (d / "LEDGER.jsonl").write_text("")
        for f, c in {"src/code.txt": "v1\n", "deps.txt": "d1\n", "config.txt": "c1\n", "spec.md": "s1\n"}.items():
            (seed / f).parent.mkdir(exist_ok=True)
            (seed / f).write_text(c)
        git(seed, "add", "-A")
        git(seed, "commit", "-q", "-m", "seed")
        subprocess.run([sys.executable, str(d / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
        git(seed, "add", "-A")
        git(seed, "commit", "-q", "-m", "state")
        git(seed, "remote", "add", "origin", str(self.origin))
        git(seed, "push", "-q", "origin", BR)
        self.clones = {}

    def clone(self, name: str) -> Path:
        c = self.base / name
        git(self.base, "clone", "-q", "-b", BR, str(self.origin), str(c))
        self.clones[name] = c
        return c

    def run(self, clone: Path, *args, now: str = T0, expect: int | None = 0):
        p = subprocess.run([sys.executable, str(clone / "delivery_controller" / "controller.py"), *args, "--json"], capture_output=True, text=True, env={**os.environ, "DC_NOW": now})
        if expect is not None:
            assert p.returncode == expect, f"{args} → {p.returncode}\n{p.stdout}\n{p.stderr}"
        try:
            return p.returncode, json.loads(p.stdout or p.stderr or "{}")
        except json.JSONDecodeError:
            return p.returncode, {"raw": p.stdout + p.stderr}

    def checkpoint(self, clone: Path, branch: str, files: dict | None = None, trailers: str = "") -> str:
        base = git(clone, "rev-parse", "--verify", f"refs/remotes/origin/{branch}", check=False) or git(clone, "rev-parse", BR)
        git(clone, "checkout", "-q", "-B", branch, base)
        for f, c in (files or {"work.txt": os.urandom(4).hex()}).items():
            (clone / f).parent.mkdir(parents=True, exist_ok=True)
            (clone / f).write_text(c)
        git(clone, "add", "-A")
        git(clone, "commit", "-q", "-m", "work" + ("\n\n" + trailers if trailers else ""))
        git(clone, "push", "-q", "origin", branch)
        sha = git(clone, "rev-parse", "HEAD")
        git(clone, "checkout", "-q", BR)
        return sha


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)


# ─────────── 無舊對話啟動 ───────────
def test_cold_start_new_clone_reads_everything_from_git(env):
    a = env.clone("A")
    _, st = env.run(a, "status")
    assert st["ledger_integrity"] == "OK" and st["state_drift"] is False
    assert st["capabilities"]["start_other_ai"].startswith("NOT_SUPPORTED")
    assert st["capabilities"]["merge_gate"] == "NOT_INSTALLED"
    _, nx = env.run(a, "next")
    assert nx["next"] == "T-A" and "T-S" in nx["shadow_not_dispatched"]
    _, rs = env.run(a, "resume", "T-A")
    assert rs["status"] == "OPEN" and rs["next_step"].startswith("claim")


# ─────────── claim：租約／fencing／CAS ───────────
def test_claim_sets_fence_and_blocks_second_actor(env):
    a, b = env.clone("A"), env.clone("B")
    _, r = env.run(a, "claim", "T-A", "--actor", "alice")
    assert r["fence"] == 1 and "DC-Fence: 1" in r["commit_trailers"]
    code, r2 = env.run(b, "claim", "T-A", "--actor", "bob", expect=2)
    assert r2["refused"] == "LEASE_HELD"
    # 同持有者續租：同 fence
    _, r3 = env.run(a, "claim", "T-A", "--actor", "alice", now="2026-12-03T00:30:00Z")
    assert r3["fence"] == 1 and r3["renew"] is True


def test_competing_claim_race_is_rejected_by_git_cas(env):
    """兩個 agent 同時 fetch 同一 tip；後 push 者非 fast-forward → CONFLICT(3)，遠端零污染。"""
    a, b = env.clone("A"), env.clone("B")
    spec = importlib.util.spec_from_file_location("ctrl_a", a / "delivery_controller" / "controller.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def b_wins_first():
        p = subprocess.run([sys.executable, str(b / "delivery_controller" / "controller.py"), "claim", "T-A", "--actor", "bob"], capture_output=True, text=True, env={**os.environ, "DC_NOW": T0})
        assert p.returncode == 0, p.stderr

    mod._BEFORE_PUSH_HOOK = b_wins_first
    os.environ["DC_NOW"] = T0
    try:
        rc = mod.main(["claim", "T-A", "--actor", "alice"])
    finally:
        os.environ.pop("DC_NOW", None)
    assert rc == 3
    ledger = git(a, "show", f"origin/{BR}:delivery_controller/LEDGER.jsonl", check=False)
    git(a, "fetch", "-q", "origin")
    ledger = git(a, "show", f"origin/{BR}:delivery_controller/LEDGER.jsonl")
    evs = [json.loads(x) for x in ledger.splitlines()]
    assert len(evs) == 1 and evs[0]["actor"] == "bob"      # 只有勝者


def test_fail_closed_when_remote_unreachable(env):
    a = env.clone("A")
    git(a, "remote", "set-url", "origin", str(env.base / "nowhere.git"))
    code, r = env.run(a, "claim", "T-A", "--actor", "alice", expect=4)
    assert r["refused"] == "CAS_UNAVAILABLE"
    _, st = env.run(a, "status")           # 讀取可降級但明示 stale
    assert st["view_stale"] is True


# ─────────── 租約過期／舊 writer 拒收／中斷恢復 ───────────
def test_expired_lease_takeover_and_stale_writer_rejected(env):
    a, b = env.clone("A"), env.clone("B")
    env.run(a, "claim", "T-A", "--actor", "alice")
    old = env.checkpoint(a, "work/ta", trailers="DC-Task: T-A\nDC-Fence: 1")
    env.run(a, "claim", "T-A", "--actor", "alice", "--checkpoint-branch", "work/ta", "--checkpoint-commit", old, now="2026-12-03T00:10:00Z")
    # alice 中斷。逾時後 bob 接手 → fence 2，從 checkpoint 續做
    _, rs = env.run(b, "resume", "T-A", now=T_PLUS_2H)
    assert rs["status"] == "LEASE_EXPIRED" and rs["checkpoint"]["commit"] == old
    _, c2 = env.run(b, "claim", "T-A", "--actor", "bob", now=T_PLUS_2H)
    assert c2["fence"] == 2 and c2["checkpoint"]["commit"] == old
    # 舊持有者 alice 以 fence 1 想完成 → 拒收
    code, r = env.run(a, "complete", "T-A", "--actor", "alice", "--fence", "1", now=T_PLUS_2H, expect=2)
    assert r["refused"] == "NOT_HOLDER"
    # 舊 writer 在租約失效後仍推 commit（fence 1）→ 合併邊界 verify --range 拒收
    git(a, "checkout", "-q", "work/ta")
    (a / "late.txt").write_text("late")
    git(a, "add", "-A")
    git(a, "commit", "-q", "-m", "late\n\nDC-Task: T-A\nDC-Fence: 1", env={"GIT_COMMITTER_DATE": "2026-12-03T03:00:00Z"})
    git(a, "push", "-q", "origin", "work/ta")
    git(a, "checkout", "-q", BR)
    git(a, "fetch", "-q", "origin")
    code, v = env.run(a, "verify", "--range", f"{git(a, 'rev-parse', 'origin/' + BR)}..origin/work/ta", now=T_PLUS_2H, expect=2)
    assert any(p.startswith("STALE_WRITER") for p in v["problems"])


def test_forced_interrupt_resume_keeps_checkpoint_without_old_chat(env):
    a, b = env.clone("A"), env.clone("B")
    env.run(a, "claim", "T-X", "--actor", "alice")
    cp = env.checkpoint(a, "work/tx")
    env.run(a, "claim", "T-X", "--actor", "alice", "--checkpoint-branch", "work/tx", "--checkpoint-commit", cp)
    _, rs = env.run(b, "resume", now=T_PLUS_2H)           # 無任務參數：自動找進行中任務
    assert rs["task"] == "T-X" and rs["checkpoint"]["commit"] == cp


def test_checkpoint_must_be_pushed_and_not_protected(env):
    a = env.clone("A")
    env.run(a, "claim", "T-X", "--actor", "alice")
    local_only = git(a, "rev-parse", "HEAD")
    code, r = env.run(a, "claim", "T-X", "--actor", "alice", "--checkpoint-branch", "work/none", "--checkpoint-commit", local_only, expect=2)
    assert r["refused"] == "CHECKPOINT_NOT_PUSHED"
    code, r = env.run(a, "claim", "T-X", "--actor", "alice", "--checkpoint-branch", "main", "--checkpoint-commit", local_only, expect=2)
    assert r["refused"] == "CHECKPOINT_BRANCH_FORBIDDEN"


# ─────────── 證據指紋 ───────────
def _engineer_to_done(env, clone, task="T-A", actor="alice", branch="work/ta"):
    env.run(clone, "claim", task, "--actor", actor)
    cp = env.checkpoint(clone, branch)
    env.run(clone, "claim", task, "--actor", actor, "--checkpoint-branch", branch, "--checkpoint-commit", cp)
    return cp


def test_evidence_reuse_and_invalidation_by_category(env):
    a = env.clone("A")
    cp = _engineer_to_done(env, a)
    _, v = env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1")
    assert v["ran"] == [{"E1": "RECORDED"}]
    _, v2 = env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1")
    assert v2["ran"] == [{"E1": "SKIP(證據有效，不重驗)"}]
    # 受影響程式變更 → 該證據失效（精確到類別）
    env.checkpoint(a, "work/ta", files={"src/code.txt": "v2\n"})
    _, v3 = env.run(a, "verify", "T-A")
    assert v3["evidence"]["E1"] == "STALE_code"
    env.checkpoint(a, "work/ta", files={"config.txt": "c2\n", "src/code.txt": "v1\n"})
    _, v4 = env.run(a, "verify", "T-A")
    assert v4["evidence"]["E1"] in ("STALE_config", "STALE_code+config")
    # 無關檔變更不失效（不重驗）
    _, v5 = env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1")
    assert v5["ran"] == [{"E1": "RECORDED"}]
    env.checkpoint(a, "work/ta", files={"unrelated.txt": "x"})
    _, v6 = env.run(a, "verify", "T-A")
    assert v6["evidence"]["E1"] == "VALID"


def test_evidence_expires_by_age(env):
    a = env.clone("A")
    _engineer_to_done(env, a)
    env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1")
    _, v = env.run(a, "verify", "T-A", now=T_PLUS_3D)
    assert v["evidence"]["E1"] == "EXPIRED"


def test_failing_evidence_command_is_not_recorded(env):
    a = env.clone("A")
    env.run(a, "claim", "T-FAIL", "--actor", "alice")
    code, r = env.run(a, "verify", "T-FAIL", "--run", "--actor", "alice", "--fence", "1", expect=2)
    assert r["refused"] == "EVIDENCE_CMD_FAILED"
    _, v = env.run(a, "verify", "T-FAIL")
    assert v["evidence"]["EF"] == "MISSING"


def test_verify_run_requires_valid_holder_and_fence(env):
    a, b = env.clone("A"), env.clone("B")
    env.run(a, "claim", "T-A", "--actor", "alice")
    code, r = env.run(b, "verify", "T-A", "--run", "--actor", "bob", "--fence", "1", expect=2)
    assert r["refused"] == "NOT_HOLDER"
    code, r = env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "9", expect=2)
    assert r["refused"] == "NOT_HOLDER"


# ─────────── 完成不重派／工程與產品分離／驗收隔離 ───────────
def _to_engineering_done(env, a, task="T-A", branch="work/ta"):
    cp = _engineer_to_done(env, a, task=task, branch=branch)
    env.run(a, "verify", task, "--run", "--actor", "alice", "--fence", "1")
    env.run(a, "complete", task, "--actor", "alice", "--fence", "1")
    return cp


def test_complete_is_idempotent_and_never_redispatched(env):
    a, b = env.clone("A"), env.clone("B")
    _to_engineering_done(env, a)
    _, again = env.run(a, "complete", "T-A", "--actor", "alice", "--fence", "1")
    assert "noop" in again
    code, r = env.run(b, "claim", "T-A", "--actor", "bob", expect=2)
    assert r["refused"] == "ALREADY_COMPLETE"
    _, nx = env.run(b, "next")
    assert nx["next"] not in ("T-A",)         # T-B 需 T-A DELIVERED；故派 T-X
    assert nx["next"] == "T-X"


def test_builder_cannot_self_deliver_and_acceptor_isolation(env):
    a, w = env.clone("A"), env.clone("W")
    cp = _to_engineering_done(env, a)
    # 施工者即使有 acceptors 身分之外：根本沒有路徑能把自己標 DELIVERED
    code, r = env.run(a, "complete", "T-A", "--actor", "alice", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x", expect=2)
    assert r["refused"] == "NOT_ACCEPTOR"
    # 無名單任務 → fail closed
    # 候選 SHA 不符
    code, r = env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", "0" * 40, "--evidence-ref", "https://x", expect=2)
    assert r["refused"] == "CANDIDATE_MISMATCH"
    code, r = env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, expect=2)
    assert r["refused"] == "EVIDENCE_REF_REQUIRED"
    _, ok = env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x/accept")
    assert ok["delivered"] == "T-A"
    _, st = env.run(w, "status")
    assert st["tasks"]["T-A"]["status"] == "DELIVERED"
    _, nx = env.run(w, "next")
    assert nx["next"] == "T-B"                # 相依已滿足


def test_holder_who_is_also_listed_acceptor_is_rejected(env, tmp_path):
    """施工者不得驗收自己：把 holder 放進 acceptors 也拒（SELF_ACCEPT）。"""
    a = env.clone("A")
    cp = _to_engineering_done(env, a)
    # 以 alice 之名也在 acceptors 的情境：改 TASKS（人工 commit/push）
    t = (a / "delivery_controller" / "TASKS.yaml").read_text().replace("acceptors: [W1]\n    evidence:\n      - id: E1", "acceptors: [W1, alice]\n    evidence:\n      - id: E1", 1)
    (a / "delivery_controller" / "TASKS.yaml").write_text(t)
    subprocess.run([sys.executable, str(a / "delivery_controller" / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "edit tasks"); git(a, "push", "-q", "origin", BR)
    code, r = env.run(a, "complete", "T-A", "--actor", "alice", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x", expect=2)
    assert r["refused"] == "SELF_ACCEPT"


def test_task_without_acceptors_fails_closed(env):
    a = env.clone("A")
    env.run(a, "claim", "T-NOACC", "--actor", "alice")
    cp = env.checkpoint(a, "work/noacc")
    env.run(a, "claim", "T-NOACC", "--actor", "alice", "--checkpoint-branch", "work/noacc", "--checkpoint-commit", cp)
    env.run(a, "complete", "T-NOACC", "--actor", "alice", "--fence", "1")
    code, r = env.run(a, "complete", "T-NOACC", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x", expect=2)
    assert r["refused"] == "ACCEPTORS_UNSET"


def test_acceptor_cannot_claim(env):
    a = env.clone("A")
    code, r = env.run(a, "claim", "T-X", "--actor", "W1", "--role", "acceptor", expect=2)
    assert r["refused"] == "ROLE_FORBIDDEN"


def test_engineering_done_requires_valid_evidence(env):
    a = env.clone("A")
    _engineer_to_done(env, a)
    code, r = env.run(a, "complete", "T-A", "--actor", "alice", "--fence", "1", expect=2)
    assert r["refused"] == "EVIDENCE_NOT_VALID"          # 尚未 verify --run
    env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1")   # 證據有效後，錯 fence 必須單獨被拒
    code, r = env.run(a, "complete", "T-A", "--actor", "alice", "--fence", "7", expect=2)
    assert r["refused"] == "STALE_FENCE"


def test_evidence_change_after_done_invalidates_and_blocks_acceptance(env):
    a, w = env.clone("A"), env.clone("W")
    cp = _to_engineering_done(env, a)
    env.checkpoint(a, "work/ta", files={"src/code.txt": "changed\n"})
    _, st = env.run(w, "status")
    assert st["tasks"]["T-A"]["status"] == "ENGINEERING_DONE_EVIDENCE_STALE"
    code, r = env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x", expect=2)
    assert r["refused"] == "NOT_READY"
    _, nx = env.run(w, "next")
    assert nx["next"] == "T-A" and "重驗" in nx["action"]


# ─────────── 局部 BLOCKED ───────────
def test_local_blocked_does_not_stop_other_tasks(env):
    a = env.clone("A")
    env.run(a, "complete", "T-A", "--actor", "alice", "--blocked", "資料權利未證")
    _, st = env.run(a, "status")
    assert st["tasks"]["T-A"]["status"] == "BLOCKED"
    _, nx = env.run(a, "next")
    assert nx["next"] == "T-X"                            # 不被 T-A 擋住；T-B 因相依不派
    code, r = env.run(a, "claim", "T-A", "--actor", "alice", expect=2)
    assert r["refused"] == "BLOCKED"
    env.run(a, "complete", "T-A", "--actor", "alice", "--unblock", "權利已證")
    _, st = env.run(a, "status")
    assert st["tasks"]["T-A"]["status"] == "OPEN"


# ─────────── shadow／product 切換鎖 ───────────
def test_shadow_and_unswitched_product_tasks_cannot_be_controlled(env):
    a = env.clone("A")
    code, r = env.run(a, "claim", "T-S", "--actor", "alice", expect=2)
    assert r["refused"] == "SHADOW_READONLY"
    code, r = env.run(a, "claim", "T-P", "--actor", "alice", expect=2)
    assert r["refused"] == "NOT_SWITCHED"
    code, r = env.run(a, "complete", "T-S", "--actor", "alice", "--blocked", "x", expect=2)
    assert r["refused"] == "SHADOW_READONLY"


def test_product_delivery_fail_closed_without_merge_gate_then_allowed_with_it(env):
    a, w = env.clone("A"), env.clone("W")
    d = a / "delivery_controller"
    t = (d / "TASKS.yaml").read_text().replace("product_enabled: false", "product_enabled: true")
    (d / "TASKS.yaml").write_text(t)
    subprocess.run([sys.executable, str(d / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "switch"); git(a, "push", "-q", "origin", BR)
    cp = _to_engineering_done(env, a, task="T-P", branch="work/tp")
    git(w, "pull", "-q", "origin", BR)
    code, r = env.run(w, "complete", "T-P", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x", expect=2)
    assert r["refused"] == "CAPABILITY_MISSING"
    wf = w / ".github" / "workflows"
    wf.mkdir(parents=True)
    (wf / "dc-gate.yml").write_text("run: python3 delivery_controller/controller.py verify --range $BASE..$HEAD --require-trailers\n")
    _, ok = env.run(w, "complete", "T-P", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x")
    assert ok["delivered"] == "T-P"


# ─────────── STATE 衍生／不可手改 ───────────
def test_hand_edited_state_is_detected_and_regenerable(env):
    a = env.clone("A")
    p = a / "delivery_controller" / "STATE.json"
    s = json.loads(p.read_text())
    s["tasks"]["T-A"]["fence"] = 99
    p.write_text(json.dumps(s))
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "hand edit"); git(a, "push", "-q", "origin", BR)
    code, v = env.run(a, "verify", expect=2)
    assert any(x.startswith("STATE_DRIFT") for x in v["problems"])
    subprocess.run([sys.executable, str(a / "delivery_controller" / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "regen"); git(a, "push", "-q", "origin", BR)
    code, v = env.run(a, "verify")
    assert v["problems"] == []


def test_ledger_tamper_detected(env):
    a = env.clone("A")
    env.run(a, "claim", "T-X", "--actor", "alice")
    p = a / "delivery_controller" / "LEDGER.jsonl"
    git(a, "pull", "-q", "origin", BR)
    p.write_text(p.read_text().replace('"seq": 1', '"seq": 5'))
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "tamper"); git(a, "push", "-q", "origin", BR)
    code, v = env.run(a, "verify", expect=2)
    assert any("LEDGER_BROKEN" in x for x in v["problems"])


# ─────────── 真實 repo 內容檢查（不連網）───────────
def test_real_tasks_state_ledger_consistent_and_all_shadow():
    tasks = (DC / "TASKS.yaml").read_text(encoding="utf-8")
    ledger = (DC / "LEDGER.jsonl").read_text(encoding="utf-8")
    view = C.View(C.Git(DC), "origin", BR, "-", tasks, ledger, None, False)
    assert (DC / "STATE.json").read_text(encoding="utf-8") == C.canon(C.derive(view))
    assert view.control["product_enabled"] is False
    assert {t["mode"] for t in view.tasks.values()} == {"shadow"}        # 試行期：真產品只影子映射，禁止雙寫
    assert "PROD-A-P6" in view.tasks and view.tasks["PROD-A-P6"]["unknown"]

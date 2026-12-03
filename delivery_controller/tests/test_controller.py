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
        p = subprocess.run([sys.executable, str(clone / "delivery_controller" / "controller.py"), *args, "--json"], capture_output=True, text=True, env={**os.environ, "DC_NOW": now, "DC_ALLOW_TEST_CLOCK": "1"})
        if expect is not None:
            assert p.returncode == expect, f"{args} → {p.returncode}\n{p.stdout}\n{p.stderr}"
        try:
            return p.returncode, json.loads(p.stdout or p.stderr or "{}")
        except json.JSONDecodeError:
            return p.returncode, {"raw": p.stdout + p.stderr}

    def checkpoint(self, clone: Path, branch: str, files: dict | None = None, task: str = "T-A", fence: int = 1, when: str = "2026-12-03T00:05:00Z", trailers: str | None = None) -> str:
        base = git(clone, "rev-parse", "--verify", f"refs/remotes/origin/{branch}", check=False) or git(clone, "rev-parse", BR)
        git(clone, "checkout", "-q", "-B", branch, base)
        for f, c in (files or {"work.txt": os.urandom(4).hex()}).items():
            (clone / f).parent.mkdir(parents=True, exist_ok=True)
            (clone / f).write_text(c)
        git(clone, "add", "-A")
        tr = f"DC-Task: {task}\nDC-Fence: {fence}" if trailers is None else trailers
        git(clone, "commit", "-q", "-m", "work" + ("\n\n" + tr if tr else ""), env={"GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when})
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
        p = subprocess.run([sys.executable, str(b / "delivery_controller" / "controller.py"), "claim", "T-A", "--actor", "bob"], capture_output=True, text=True, env={**os.environ, "DC_NOW": T0, "DC_ALLOW_TEST_CLOCK": "1"})
        assert p.returncode == 0, p.stderr

    mod._BEFORE_PUSH_HOOK = b_wins_first
    os.environ["DC_NOW"], os.environ["DC_ALLOW_TEST_CLOCK"] = T0, "1"
    try:
        rc = mod.main(["claim", "T-A", "--actor", "alice"])
    finally:
        os.environ.pop("DC_NOW", None)
        os.environ.pop("DC_ALLOW_TEST_CLOCK", None)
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
    old = env.checkpoint(a, "work/ta")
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
    code, v = env.run(a, "verify", "--range", f"{old}..origin/work/ta", now=T_PLUS_2H, expect=2)   # 只含 late
    assert [p.split()[0] for p in v["problems"]] == ["STALE_WRITER"]
    # 前持有者在其有效租約內的合法 commit（old）與新持有者的 commit 不得誤報（接手流程可用）
    bob_commit = env.checkpoint(a, "work/ta2", task="T-A", fence=2, when="2026-12-03T02:30:00Z")
    git(a, "fetch", "-q", "origin")
    code, v = env.run(a, "verify", "--range", f"{git(a, 'rev-parse', 'origin/' + BR)}..{bob_commit}", now=T_PLUS_2H)
    assert v["problems"] == []


def test_forced_interrupt_resume_keeps_checkpoint_without_old_chat(env):
    a, b = env.clone("A"), env.clone("B")
    env.run(a, "claim", "T-X", "--actor", "alice")
    cp = env.checkpoint(a, "work/tx", task="T-X")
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
    cp = env.checkpoint(clone, branch, task=task)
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
    cpf = env.checkpoint(a, "work/tf", task="T-FAIL")
    env.run(a, "claim", "T-FAIL", "--actor", "alice", "--checkpoint-branch", "work/tf", "--checkpoint-commit", cpf)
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
    cp = env.checkpoint(a, "work/noacc", task="T-NOACC")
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
    code, r = env.run(a, "complete", "T-A", "--actor", "stranger", "--blocked", "x", expect=2)
    assert r["refused"] == "NOT_AUTHORIZED"
    env.run(a, "complete", "T-A", "--actor", "OWN", "--blocked", "資料權利未證")
    _, st = env.run(a, "status")
    assert st["tasks"]["T-A"]["status"] == "BLOCKED"
    _, nx = env.run(a, "next")
    assert nx["next"] == "T-X"                            # 不被 T-A 擋住；T-B 因相依不派
    code, r = env.run(a, "claim", "T-A", "--actor", "alice", expect=2)
    assert r["refused"] == "BLOCKED"
    code, r = env.run(a, "complete", "T-A", "--actor", "alice", "--unblock", "自己解", expect=2)
    assert r["refused"] == "NOT_AUTHORIZED"
    env.run(a, "complete", "T-A", "--actor", "OWN", "--unblock", "權利已證")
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


def _switch_product(env, a, extra=""):
    d = a / "delivery_controller"
    t = (d / "TASKS.yaml").read_text().replace("product_enabled: false", "product_enabled: true" + extra)
    (d / "TASKS.yaml").write_text(t)
    subprocess.run([sys.executable, str(d / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "switch"); git(a, "push", "-q", "origin", BR)


def _publish_gate_on_main(a):
    git(a, "checkout", "-q", "-B", "main", BR)
    wf = a / ".github" / "workflows"
    wf.mkdir(parents=True, exist_ok=True)
    (wf / "dc-gate.yml").write_text("run: python3 delivery_controller/controller.py verify --range $BASE..$HEAD --require-trailers\n")
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "gate"); git(a, "push", "-q", "origin", "main")
    git(a, "checkout", "-q", BR)


def test_product_delivery_requires_remote_gate_and_attestation(env):
    a, w = env.clone("A"), env.clone("W")
    _switch_product(env, a)
    cp = _to_engineering_done(env, a, task="T-P", branch="work/tp")
    args = ("complete", "T-P", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x")
    assert env.run(w, *args, expect=2)[1]["refused"] == "CAPABILITY_MISSING"
    # 本機（含已 commit 在 BR 分支）的 workflow 檔不算：偵測只讀遠端 main
    wf = w / ".github" / "workflows"
    wf.mkdir(parents=True)
    (wf / "fake.yml").write_text("run: python3 delivery_controller/controller.py verify --range x\n")
    assert env.run(w, *args, expect=2)[1]["refused"] == "CAPABILITY_MISSING"
    shutil.rmtree(w / ".github")
    # main 上有 gate，但未證明被設為必過檢查 → 仍拒（註解行不算）
    _publish_gate_on_main(a)
    _, st = env.run(w, "status")
    assert st["capabilities"]["merge_gate"].startswith("PRESENT_NOT_ATTESTED")
    assert env.run(w, *args, expect=2)[1]["refused"] == "CAPABILITY_MISSING"
    # 總管附 attestation（證明 required check 已設）後才放行
    git(a, "pull", "-q", "origin", BR)
    d = a / "delivery_controller"
    (d / "TASKS.yaml").write_text((d / "TASKS.yaml").read_text().replace("product_enabled: true", 'product_enabled: true, merge_gate_attestation: "https://example.invalid/attest"'))
    subprocess.run([sys.executable, str(d / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "attest"); git(a, "push", "-q", "origin", BR)
    _, ok = env.run(w, *args)
    assert ok["delivered"] == "T-P"


def test_product_task_without_declared_evidence_fails_closed(env):
    a = env.clone("A")
    _switch_product(env, a)
    env.run(a, "claim", "T-PNE", "--actor", "alice")
    cp = env.checkpoint(a, "work/tpne", task="T-PNE")
    env.run(a, "claim", "T-PNE", "--actor", "alice", "--checkpoint-branch", "work/tpne", "--checkpoint-commit", cp)
    assert env.run(a, "complete", "T-PNE", "--actor", "alice", "--fence", "1", expect=2)[1]["refused"] == "NO_EVIDENCE_DECLARED"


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


# ─────────── 稽核回補（獨立稽核 a5ab2f83：B1–B5／I1–I9）───────────
def _push_ledger_line(a, line_dict):
    """模擬能 push 的惡意者：直接附加 LEDGER 一行（含正確 seq/prev）並重生 STATE。"""
    d = a / "delivery_controller"
    git(a, "pull", "-q", "origin", BR)
    lines = [x for x in (d / "LEDGER.jsonl").read_text().splitlines() if x.strip()]
    prev = C.sha256(lines[-1]) if lines else "0" * 64
    ev = {"seq": len(lines) + 1, "prev": prev, "ts": T0, **line_dict}
    (d / "LEDGER.jsonl").write_text("\n".join([*lines, json.dumps(ev, sort_keys=True)]) + "\n")
    subprocess.run([sys.executable, str(d / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "forge"); git(a, "push", "-q", "origin", BR)


def test_forged_delivered_event_is_detected_and_blocks_further_writes(env):
    a = env.clone("A")
    _push_ledger_line(a, {"type": "delivered", "task": "T-X", "actor": "W1", "commit": "0" * 40, "ref": "forged"})
    _, v = env.run(a, "verify", expect=2)
    assert any("LEDGER_BROKEN" in p and "delivered" in p for p in v["problems"])
    _, st = env.run(a, "status")
    assert st["ledger_integrity"].startswith("BROKEN")
    assert env.run(a, "claim", "T-A", "--actor", "alice", expect=2)[1]["refused"] == "LEDGER_BROKEN"      # 不在損壞的帳上續寫


def test_forged_delivered_without_acceptor_or_by_holder_is_detected(env):
    a = env.clone("A")
    cp = _to_engineering_done(env, a)
    _push_ledger_line(a, {"type": "delivered", "task": "T-A", "actor": "alice", "commit": cp, "ref": "self"})   # 施工者自標
    _, v = env.run(a, "verify", expect=2)
    assert any("LEDGER_BROKEN" in p for p in v["problems"])


def test_tasks_edit_without_state_regen_cannot_launder_drift(env):
    a = env.clone("A")
    d = a / "delivery_controller"
    (d / "TASKS.yaml").write_text((d / "TASKS.yaml").read_text().replace("owners: [OWN]", "owners: [OWN, mallory]"))
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "sneaky"); git(a, "push", "-q", "origin", BR)
    assert env.run(a, "verify", expect=2)[1]["problems"][0].startswith("STATE_DRIFT")
    assert env.run(a, "claim", "T-X", "--actor", "alice", expect=2)[1]["refused"] == "STATE_DRIFT"   # 寫入不會把漂移洗掉


def test_evidence_runs_in_clean_checkout_of_checkpoint_not_local_worktree(env):
    a = env.clone("A")
    env.run(a, "claim", "T-WT", "--actor", "alice")
    cp = env.checkpoint(a, "work/twt", task="T-WT")                     # checkpoint 沒有 marker.txt
    env.run(a, "claim", "T-WT", "--actor", "alice", "--checkpoint-branch", "work/twt", "--checkpoint-commit", cp)
    (a / "marker.txt").write_text("local only")                          # 本機髒樹有，但 checkpoint 沒有
    assert env.run(a, "verify", "T-WT", "--run", "--actor", "alice", "--fence", "1", expect=2)[1]["refused"] == "EVIDENCE_CMD_FAILED"
    cp2 = env.checkpoint(a, "work/twt", files={"marker.txt": "in checkpoint"}, task="T-WT")
    env.run(a, "claim", "T-WT", "--actor", "alice", "--checkpoint-branch", "work/twt", "--checkpoint-commit", cp2)
    (a / "marker.txt").unlink(missing_ok=True)                           # 本機沒有，checkpoint 有 → 應通過
    _, v = env.run(a, "verify", "T-WT", "--run", "--actor", "alice", "--fence", "1")
    assert v["ran"] == [{"EW": "RECORDED"}]


def test_evidence_bound_to_candidate_content_not_to_head_equality(env):
    a = env.clone("A")
    _engineer_to_done(env, a)
    env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1")
    # 候選 commit 往前走但未動受影響內容 → 證據對候選仍成立：不重驗、可完成（無 verify 死結）
    cp_same = env.checkpoint(a, "work/ta", files={"unrelated.txt": "x"})
    env.run(a, "claim", "T-A", "--actor", "alice", "--checkpoint-branch", "work/ta", "--checkpoint-commit", cp_same)
    _, v = env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1")
    assert v["ran"] == [{"E1": "SKIP(證據有效，不重驗)"}]
    _, done = env.run(a, "complete", "T-A", "--actor", "alice", "--fence", "1")
    assert done["commit"] == cp_same


def test_evidence_for_old_content_cannot_complete_a_changed_candidate(env):
    a = env.clone("A")
    _engineer_to_done(env, a)
    env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1")
    cp_changed = env.checkpoint(a, "work/ta", files={"src/code.txt": "changed\n"})
    env.run(a, "claim", "T-A", "--actor", "alice", "--checkpoint-branch", "work/ta", "--checkpoint-commit", cp_changed)
    assert env.run(a, "complete", "T-A", "--actor", "alice", "--fence", "1", expect=2)[1]["refused"] == "EVIDENCE_NOT_VALID"


def test_delivered_cannot_be_washed_back_by_reverify_new_candidate_needs_new_acceptance(env):
    a, b, w = env.clone("A"), env.clone("B"), env.clone("W")
    cp1 = _to_engineering_done(env, a)
    env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp1, "--evidence-ref", "https://x/1")
    cp2 = env.checkpoint(a, "work/ta", files={"src/code.txt": "v2\n"}, fence=2, when="2026-12-03T01:30:00Z")
    _, st = env.run(w, "status")
    assert st["tasks"]["T-A"]["status"] == "DELIVERED_EVIDENCE_STALE"
    env.run(b, "claim", "T-A", "--actor", "bob", "--checkpoint-branch", "work/ta", "--checkpoint-commit", cp2, now="2026-12-03T01:20:00Z")
    env.run(b, "verify", "T-A", "--run", "--actor", "bob", "--fence", "2", now="2026-12-03T01:21:00Z")
    _, st = env.run(w, "status", now="2026-12-03T01:22:00Z")
    assert st["tasks"]["T-A"]["status"] == "DELIVERED_EVIDENCE_STALE"        # 重驗不能把舊驗收洗回 DELIVERED
    env.run(b, "complete", "T-A", "--actor", "bob", "--fence", "2", now="2026-12-03T01:23:00Z")
    _, st = env.run(w, "status", now="2026-12-03T01:24:00Z")
    assert st["tasks"]["T-A"]["status"] == "ENGINEERING_DONE"                # 新候選：舊驗收失效，等新驗收
    assert env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp1, "--evidence-ref", "https://x", now="2026-12-03T01:25:00Z", expect=2)[1]["refused"] == "CANDIDATE_MISMATCH"
    _, ok = env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp2, "--evidence-ref", "https://x/2", now="2026-12-03T01:26:00Z")
    assert ok["commit"] == cp2


def test_range_gate_all_branches(env):
    a = env.clone("A")
    env.run(a, "claim", "T-X", "--actor", "alice")                      # fence 1，租約至 01:00
    base = git(a, "rev-parse", "HEAD")
    env.checkpoint(a, "work/r", files={"a": "1"}, task="T-X", fence=1, when="2026-12-03T05:00:00Z")      # 租約結束後仍帶現行 fence
    env.checkpoint(a, "work/r", files={"b": "1"}, trailers="", when="2026-12-03T00:06:00Z")              # 無 trailer
    env.checkpoint(a, "work/r", files={"c": "1"}, trailers="DC-Task: T-X", when="2026-12-03T00:07:00Z")  # trailer 不完整
    env.checkpoint(a, "work/r", files={"d": "1"}, task="T-S", fence=1, when="2026-12-03T00:08:00Z")      # shadow
    env.checkpoint(a, "work/r", files={"e": "1"}, task="T-X", fence=9, when="2026-12-03T00:09:00Z")      # 未知 fence
    env.checkpoint(a, "work/r", files={"f": "1"}, task="NOPE", fence=1, when="2026-12-03T00:10:00Z")     # 未知任務
    env.checkpoint(a, "work/r", files={"g": "1"}, task="T-X", fence=1, when="2026-12-03T00:11:00Z")      # 合法
    git(a, "fetch", "-q", "origin")
    _, v = env.run(a, "verify", "--range", f"{base}..origin/work/r", "--require-trailers", expect=2)
    kinds = sorted(p.split()[0] for p in v["problems"])
    assert kinds == sorted(["LEASE_NOT_VALID_AT_COMMIT", "NO_TRAILER", "TRAILER_INCOMPLETE", "SHADOW_TASK_COMMIT", "UNKNOWN_FENCE", "UNKNOWN_TASK"])
    _, v2 = env.run(a, "verify", "--range", f"{base}..origin/work/r", expect=2)      # 不開 --require-trailers：無 trailer 者放行
    assert "NO_TRAILER" not in [p.split()[0] for p in v2["problems"]]


def test_range_gate_fails_closed_when_view_is_stale(env):
    a = env.clone("A")
    git(a, "remote", "set-url", "origin", str(env.base / "nowhere.git"))
    assert env.run(a, "verify", "--range", "HEAD~1..HEAD", expect=4)[1]["refused"] == "CAS_UNAVAILABLE"


def test_checkpoint_commit_must_carry_task_and_fence_trailers(env):
    a = env.clone("A")
    env.run(a, "claim", "T-X", "--actor", "alice")
    bad = env.checkpoint(a, "work/nt", task="T-X", trailers="")
    assert env.run(a, "claim", "T-X", "--actor", "alice", "--checkpoint-branch", "work/nt", "--checkpoint-commit", bad, expect=2)[1]["refused"] == "CHECKPOINT_TRAILER_MISMATCH"
    other = env.checkpoint(a, "work/nt2", task="T-A")
    assert env.run(a, "claim", "T-X", "--actor", "alice", "--checkpoint-branch", "work/nt2", "--checkpoint-commit", other, expect=2)[1]["refused"] == "CHECKPOINT_TRAILER_MISMATCH"
    future = env.checkpoint(a, "work/nt3", task="T-X", fence=5)
    assert env.run(a, "claim", "T-X", "--actor", "alice", "--checkpoint-branch", "work/nt3", "--checkpoint-commit", future, expect=2)[1]["refused"] == "CHECKPOINT_TRAILER_MISMATCH"


def test_remote_hook_rejection_is_unavailable_not_retryable_conflict(env):
    a = env.clone("A")
    hook = env.origin / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho denied by policy >&2\nexit 1\n")
    hook.chmod(0o755)
    code, r = env.run(a, "claim", "T-X", "--actor", "alice", expect=4)
    assert r["refused"] == "CAS_UNAVAILABLE"


def test_tasks_schema_is_validated_fail_closed():
    base = "version: 1\ncontrol: {}\ntasks:\n"
    for bad in ("  - title: no id\n", "  - id: X\n    mode: weird\n", "  - id: X\n    acceptors: W1\n",
                "  - id: X\n    evidence: [{id: E, kind: external, cmd: c, fingerprint: {}}]\n"):
        with pytest.raises(C.Refused) as ei:
            C.View(C.Git(DC), "origin", BR, "-", base + bad, "", None, False)
        assert ei.value.code == "TASKS_INVALID"


def test_clock_override_is_ignored_outside_test_mode(monkeypatch):
    monkeypatch.delenv("DC_ALLOW_TEST_CLOCK", raising=False)
    monkeypatch.setenv("DC_NOW", "2000-01-01T00:00:00Z")
    assert abs((C.now() - __import__("datetime").datetime.now(__import__("datetime").timezone.utc)).total_seconds()) < 5
    monkeypatch.setenv("DC_ALLOW_TEST_CLOCK", "1")
    assert C.now().year == 2000


def test_control_cannot_be_redirected_by_editing_tasks(env):
    a = env.clone("A")
    d = a / "delivery_controller"
    (d / "TASKS.yaml").write_text((d / "TASKS.yaml").read_text().replace("branch: pilot/delivery-controller", "branch: other"))
    subprocess.run([sys.executable, str(d / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "redirect"); git(a, "push", "-q", "origin", BR)
    assert env.run(a, "status", expect=2)[1]["refused"] == "CONTROL_MISMATCH"


def test_ledger_hash_chain_detects_rewritten_history(env):
    a = env.clone("A")
    env.run(a, "claim", "T-X", "--actor", "alice")
    env.run(a, "claim", "T-A", "--actor", "bob")
    git(a, "pull", "-q", "origin", BR)
    d = a / "delivery_controller"
    lines = (d / "LEDGER.jsonl").read_text().splitlines()
    first = json.loads(lines[0])
    first["actor"] = "mallory"                       # 改寫歷史（seq 不動）
    lines[0] = json.dumps(first, ensure_ascii=False, sort_keys=True)
    (d / "LEDGER.jsonl").write_text("\n".join(lines) + "\n")
    subprocess.run([sys.executable, str(d / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "rewrite"); git(a, "push", "-q", "origin", BR)
    _, v = env.run(a, "verify", expect=2)
    assert any("hash 鏈" in x for x in v["problems"])


def test_range_ignores_controller_own_ledger_commits(env):
    """N5：checkpoint 分支自 pilot tip 切出時，範圍會含控制器的 dc: commit（DC-Event／DC-Task、無 DC-Fence）→ 不得誤報。"""
    a = env.clone("A")
    base = git(a, "rev-parse", "HEAD")
    env.run(a, "claim", "T-X", "--actor", "alice")                         # 產生 dc: commit
    git(a, "pull", "-q", "origin", BR)
    env.checkpoint(a, "work/own", files={"o": "1"}, task="T-X", fence=1)
    git(a, "fetch", "-q", "origin")
    _, v = env.run(a, "verify", "--range", f"{base}..origin/work/own", "--require-trailers")
    assert v["problems"] == []


def test_gate_script_copy_from_base_runs_outside_repo_with_cwd(env, tmp_path):
    """N4：閘門執行取自 base 的 controller.py 副本（在 repo 外），以 cwd 定位 repo。"""
    a = env.clone("A")
    copy = tmp_path / "dc_from_base.py"
    copy.write_text(git(a, "show", f"origin/{BR}:delivery_controller/controller.py"))
    p = subprocess.run([sys.executable, str(copy), "verify", "--json"], cwd=a, capture_output=True, text=True, check=False)
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout)["problems"] == []


def test_ledger_replay_survives_later_acceptor_list_change_and_task_removal(env):
    """N1：驗收後把驗收者移出名單／刪任務，歷史帳不得因此永久損壞（delivered 以事件當下快照判斷）。"""
    a, w = env.clone("A"), env.clone("W")
    cp = _to_engineering_done(env, a)
    env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x")
    git(a, "pull", "-q", "origin", BR)
    d = a / "delivery_controller"
    t = (d / "TASKS.yaml").read_text().replace("acceptors: [W1]\n    evidence:\n      - id: E1", "acceptors: [W2]\n    evidence:\n      - id: E1", 1)
    (d / "TASKS.yaml").write_text(t)
    subprocess.run([sys.executable, str(d / "controller.py"), "verify", "--write-state"], check=True, capture_output=True)
    git(a, "add", "-A"); git(a, "commit", "-q", "-m", "acceptors changed"); git(a, "push", "-q", "origin", BR)
    _, v = env.run(a, "verify")
    assert v["problems"] == []
    env.run(a, "claim", "T-X", "--actor", "alice")           # 後續寫入仍可進行


def test_evidence_run_on_branch_tip_cannot_certify_an_older_candidate(env):
    """證據對 tip 內容有效，但宣告完成的候選是更早、內容不同的 commit → 拒（指紋須對候選 commit 成立）。"""
    a = env.clone("A")
    env.run(a, "claim", "T-A", "--actor", "alice")
    cp_old = env.checkpoint(a, "work/ta")                                   # code v1
    env.checkpoint(a, "work/ta", files={"src/code.txt": "v2\n"})            # tip：code v2
    env.run(a, "claim", "T-A", "--actor", "alice", "--checkpoint-branch", "work/ta", "--checkpoint-commit", cp_old)
    env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1")   # 在 tip（v2）上記證據
    r = env.run(a, "complete", "T-A", "--actor", "alice", "--fence", "1", expect=2)[1]
    assert r["refused"] == "EVIDENCE_NOT_VALID"


# ─────────── Work #7380174221 第 8 項：完成後證據失效 × 合法 BLOCKED ───────────
def test_blocked_takes_precedence_over_completed_stale_task(env):
    a, w, fresh = env.clone("A"), env.clone("W"), None
    cp = _to_engineering_done(env, a)
    env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x/1")
    env.checkpoint(a, "work/ta", files={"spec.md": "s2\n"})                     # 規格變更 → 證據失效
    env.run(a, "complete", "T-A", "--actor", "OWN", "--blocked", "規格待總管裁示")
    fresh = env.clone("F")                                                       # 無記憶新 clone
    _, st = env.run(fresh, "status")
    ta = st["tasks"]["T-A"]
    assert ta["status"] == "BLOCKED" and ta["underlying"] == "DELIVERED_EVIDENCE_STALE"
    assert ta["evidence"]["E1"].startswith("STALE_spec")                          # 失效證據原樣保留，不洗白
    _, nx = env.run(fresh, "next")
    assert nx["next"] == "T-X"                                                   # 被阻塞者不派；無關任務照派；T-B 相依不放行
    assert env.run(fresh, "claim", "T-A", "--actor", "bob", expect=2)[1]["refused"] == "BLOCKED"
    assert env.run(fresh, "claim", "T-B", "--actor", "bob", expect=2)[1]["refused"] == "DEP_UNMET"
    assert env.run(fresh, "complete", "T-A", "--actor", "alice", "--unblock", "自解", expect=2)[1]["refused"] == "NOT_AUTHORIZED"
    assert env.run(fresh, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x", expect=2)[1]["refused"] == "NOT_READY"
    env.run(fresh, "claim", "T-X", "--actor", "bob")
    env.run(fresh, "complete", "T-A", "--actor", "OWN", "--unblock", "已裁示")   # 合法解除
    _, st = env.run(fresh, "status")
    assert st["tasks"]["T-A"]["status"] == "DELIVERED_EVIDENCE_STALE"            # 回到應重驗狀態
    _, nx = env.run(fresh, "next")
    assert nx["next"] == "T-A" and "重驗" in nx["action"]
    _, c = env.run(fresh, "claim", "T-A", "--actor", "bob")
    assert c["fence"] == 2


def test_blocked_engineering_done_task_cannot_be_verified_completed_or_accepted(env):
    a, w = env.clone("A"), env.clone("W")
    cp = _to_engineering_done(env, a)
    env.run(a, "complete", "T-A", "--actor", "W1", "--blocked", "驗收前發現資料權利疑義")      # 驗收者可標
    _, st = env.run(w, "status")
    assert st["tasks"]["T-A"]["status"] == "BLOCKED" and st["tasks"]["T-A"]["underlying"] == "ENGINEERING_DONE"
    assert env.run(w, "complete", "T-A", "--actor", "W1", "--role", "acceptor", "--accept-commit", cp, "--evidence-ref", "https://x", expect=2)[1]["refused"] == "NOT_READY"
    _, nx = env.run(w, "next")
    assert nx["next"] == "T-X"


def test_blocked_holder_cannot_verify_or_complete_during_lease(env):
    a = env.clone("A")
    _engineer_to_done(env, a)                                                    # alice 持有有效租約＋checkpoint
    env.run(a, "complete", "T-A", "--actor", "alice", "--blocked", "外部依賴")   # 持有者可標
    assert env.run(a, "verify", "T-A", "--run", "--actor", "alice", "--fence", "1", expect=2)[1]["refused"] == "BLOCKED"
    assert env.run(a, "complete", "T-A", "--actor", "alice", "--fence", "1", expect=2)[1]["refused"] == "BLOCKED"

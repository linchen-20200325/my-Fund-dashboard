#!/usr/bin/env python3
"""delivery_controller/controller.py — 最小施工控制器（CTRL-01；僅標準函式庫 ＋ PyYAML）。

六命令：status / next / claim / resume / verify / complete。
權威：TASKS.yaml ＝ 唯一試行任務權威；LEDGER.jsonl ＝ 附加式事件；STATE.json ＝ 自動衍生（不可手改）。
共享寫入：唯一路徑 ＝ Git 非強推 push（fast-forward 才成功）＝ CAS；衝突一律拒絕，不自動合併。
任務／事件／狀態的讀取以遠端分支 tip（fetch 後）為準，能力偵測讀遠端 main；例外：`verify --write-state` 寫本機 STATE；fetch 失敗時以舊的本機遠端 ref 讀取並標 stale（寫入與閘門檢查 fail closed）。
未具備的能力 fail closed（見 `capabilities()`）。本控制器**不**啟動任何其他 AI、不建服務。
詳見 ARCHITECTURE.md / RULES.md。
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

try:
    import yaml  # PyYAML；缺少則 fail closed（見 _load_yaml）
except ImportError:  # pragma: no cover
    yaml = None

VERSION = "1"
HERE = Path(__file__).resolve().parent
DIRNAME = "delivery_controller"
TASKS_PATH = f"{DIRNAME}/TASKS.yaml"
LEDGER_PATH = f"{DIRNAME}/LEDGER.jsonl"
STATE_PATH = f"{DIRNAME}/STATE.json"
PROTECTED_BRANCHES = {"main", "master"}
REMOTE = "origin"                      # 控制面固定於程式碼常數，不從可被本機改寫的 TASKS 取（防改道）
BRANCH = "pilot/delivery-controller"
GATE_REF = "main"                      # 合併閘門 workflow 必須存在於此遠端基底分支（不信工作樹）
EXIT_OK, EXIT_REFUSED, EXIT_CONFLICT, EXIT_UNAVAILABLE = 0, 2, 3, 4
CATEGORIES = ("code", "deps", "config", "spec")
TRAILER_TASK = re.compile(r"^DC-Task:\s*(\S+)\s*$", re.M)
TRAILER_EVENT = re.compile(r"^DC-Event:\s*\S+\s*$", re.M)
TRAILER_FENCE = re.compile(r"^DC-Fence:\s*(\d+)\s*$", re.M)

# 測試掛鉤：在 push 之前呼叫（模擬競爭）。正式路徑為 None。
_BEFORE_PUSH_HOOK = None


class Refused(Exception):
    """規則拒絕（fail closed）。code 供機器判讀。"""

    def __init__(self, code: str, msg: str, exit_code: int = EXIT_REFUSED):
        super().__init__(f"{code}: {msg}")
        self.code, self.msg, self.exit_code = code, msg, exit_code


# ───────────────────────── 時間 ─────────────────────────
def now() -> dt.datetime:
    raw = os.environ.get("DC_NOW") if os.environ.get("DC_ALLOW_TEST_CLOCK") == "1" else None  # 時鐘覆寫僅測試用
    if raw:
        return dt.datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(dt.timezone.utc)
    return dt.datetime.now(dt.timezone.utc)


def iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(dt.timezone.utc)


# ───────────────────────── Git 工具 ─────────────────────────
class Git:
    def __init__(self, root: Path):
        self.root = root

    def run(self, *args: str, check: bool = True, env: dict | None = None, inp: str | None = None) -> subprocess.CompletedProcess:
        e = {**os.environ, "LC_ALL": "C"}
        if env:
            e.update(env)
        p = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, env=e, input=inp)
        if check and p.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.strip()}")
        return p

    def out(self, *args: str, **kw) -> str:
        return self.run(*args, **kw).stdout.strip()

    def show(self, rev: str, path: str) -> str | None:
        p = self.run("show", f"{rev}:{path}", check=False)
        return p.stdout if p.returncode == 0 else None

    def has_object(self, sha: str) -> bool:
        return self.run("cat-file", "-e", f"{sha}^{{commit}}", check=False).returncode == 0


def repo_root() -> Path:
    p = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False)
    if p.returncode != 0:      # 合併閘門可能執行取自 base 的腳本副本（位於 repo 外）→ 改以 cwd 定位
        p = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise Refused("NOT_A_GIT_REPO", "controller.py 必須位於 git repo 內", EXIT_UNAVAILABLE)
    return Path(p.stdout.strip())


def _load_yaml(text: str) -> Any:
    if yaml is None:
        raise Refused("YAML_UNAVAILABLE", "缺 PyYAML；fail closed（requirements-dev.txt 已含 pyyaml）", EXIT_UNAVAILABLE)
    return yaml.safe_load(text)


def canon(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ───────────────────────── 載入 ─────────────────────────
def _validate_task(t: Any) -> None:
    """TASKS schema 驗證（fail closed）：格式錯誤不得以 KeyError／子字串比對默默通過。"""
    if not isinstance(t, dict) or not isinstance(t.get("id"), str) or not t["id"]:
        raise Refused("TASKS_INVALID", f"task 缺 id：{t!r}")
    if t.get("mode", "trial") not in ("trial", "shadow", "product"):
        raise Refused("TASKS_INVALID", f"{t['id']} mode 不合法")
    acc = t.get("acceptors", [])
    if not isinstance(acc, list) or not all(isinstance(x, str) for x in acc):
        raise Refused("TASKS_INVALID", f"{t['id']} acceptors 必須是字串清單")
    for e in t.get("evidence", []) or []:
        if not isinstance(e, dict) or not isinstance(e.get("id"), str) or not isinstance(e.get("cmd"), str) or e.get("kind", "cmd") != "cmd":
            raise Refused("TASKS_INVALID", f"{t['id']} evidence 僅支援 kind=cmd 且需 id/cmd（external 證據無寫入路徑，一律 fail closed）")
        if not isinstance(e.get("fingerprint"), dict):
            raise Refused("TASKS_INVALID", f"{t['id']}.{e['id']} 缺 fingerprint")


class View:
    """以遠端分支 tip 為準的一致性快照。"""

    def __init__(self, git: Git, remote: str, branch: str, tip: str, tasks_text: str, ledger_text: str, state_text: str | None, stale: bool):
        self.git, self.remote, self.branch, self.tip = git, remote, branch, tip
        self.tasks_text, self.ledger_text, self.state_text, self.stale = tasks_text, ledger_text, state_text, stale
        doc = _load_yaml(tasks_text) or {}
        self.doc = doc
        self.tasks: dict[str, dict] = {}
        self.order: list[str] = []
        for t in doc.get("tasks", []):
            _validate_task(t)
            if t["id"] in self.tasks:
                raise Refused("TASKS_DUPLICATE_ID", t["id"])
            self.tasks[t["id"]] = t
            self.order.append(t["id"])
        self.events = [json.loads(line) for line in ledger_text.splitlines() if line.strip()]

    @property
    def control(self) -> dict:
        return self.doc.get("control", {}) or {}

    @property
    def defaults(self) -> dict:
        return self.doc.get("defaults", {}) or {}


def load_view(root: Path | None = None, *, fetch: bool = True, require_fresh: bool = False) -> View:
    root = root or repo_root()
    git = Git(root)
    remote, branch = REMOTE, BRANCH
    stale = False
    if fetch:
        git.run("fetch", "--quiet", remote, f"+refs/heads/{GATE_REF}:refs/remotes/{remote}/{GATE_REF}", check=False)  # best-effort：能力偵測用
        p = git.run("fetch", "--quiet", remote, f"+refs/heads/{branch}:refs/remotes/{remote}/{branch}", check=False)
        if p.returncode != 0:
            if require_fresh:
                raise Refused("CAS_UNAVAILABLE", f"無法 fetch {remote}/{branch}（fail closed）：{p.stderr.strip()}", EXIT_UNAVAILABLE)
            stale = True
    tipref = f"refs/remotes/{remote}/{branch}"
    tip = git.out("rev-parse", "--verify", tipref, check=False)
    if not tip:
        raise Refused("NO_TIP", f"找不到 {tipref}；fail closed", EXIT_UNAVAILABLE)
    tasks_text = git.show(tip, TASKS_PATH)
    if tasks_text is None:
        raise Refused("NO_TASKS", f"{tipref} 上沒有 {TASKS_PATH}", EXIT_UNAVAILABLE)
    ledger_text = git.show(tip, LEDGER_PATH) or ""
    state_text = git.show(tip, STATE_PATH)
    view = View(git, remote, branch, tip, tasks_text, ledger_text, state_text, stale)
    if (view.control.get("remote", REMOTE), view.control.get("branch", BRANCH)) != (REMOTE, BRANCH):
        raise Refused("CONTROL_MISMATCH", f"TASKS.control 與控制器常數不符（{REMOTE}/{BRANCH}）；拒絕改道")
    return view


# ───────────────────────── 指紋 ─────────────────────────
def fingerprint(git: Git, rev: str, evidence: dict) -> dict:
    """依 evidence.fingerprint {code,deps,config,spec: [path...]} 以 rev 的 git tree 計算；缺路徑 ＝ UNKNOWN（fail closed）。"""
    spec = evidence.get("fingerprint") or {}
    out = {}
    for cat in CATEGORIES:
        paths = spec.get(cat) or []
        if not paths:
            out[cat] = "UNKNOWN"
            continue
        lines, missing = [], False
        for pat in paths:
            p = git.run("ls-tree", "-r", rev, "--", pat, check=False)
            ents = [x for x in p.stdout.splitlines() if x.strip()]
            if p.returncode != 0 or not ents:
                missing = True
            lines += ents
        out[cat] = "UNKNOWN" if missing else hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()
    return out


# ───────────────────────── 狀態衍生（純函式：TASKS ＋ LEDGER）─────────────────────────
def derive(view: View) -> dict:
    """STATE.json 的內容；只依 (TASKS, LEDGER)，不含現在時間，故可驗證是否被手改。"""
    state: dict[str, dict] = {}
    for tid in view.order:
        state[tid] = {
            "fence": 0, "lease": None, "checkpoint": None, "blocked": None,
            "engineering_done": None, "delivered": None, "evidence": {}, "holders": [], "lease_history": [],
        }
    last_seq = 0
    for ev in view.events:
        last_seq = ev["seq"]
        s = state.get(ev["task"])
        if s is None:
            continue
        typ = ev["type"]
        if typ == "claim":
            if ev["renew"]:
                if s["lease"]:
                    s["lease"]["expires_at"] = ev["expires_at"]
                    s["lease_history"][-1]["end"] = ev["expires_at"]
            else:
                s["fence"] = ev["fence"]
                s["lease"] = {"holder": ev["actor"], "fence": ev["fence"], "since": ev["ts"], "expires_at": ev["expires_at"], "closed_at": None}
                s["lease_history"].append({"fence": ev["fence"], "holder": ev["actor"], "since": ev["ts"], "end": ev["expires_at"]})
                if ev["actor"] not in s["holders"]:
                    s["holders"].append(ev["actor"])
            if ev.get("checkpoint"):
                s["checkpoint"] = ev["checkpoint"]
        elif typ == "evidence":
            s["evidence"][ev["evidence_id"]] = {k: ev[k] for k in ("fingerprint", "head", "ts", "expires_at", "kind", "ref", "actor") if k in ev}
        elif typ == "engineering_done":
            s["engineering_done"] = {"actor": ev["actor"], "fence": ev["fence"], "commit": ev["commit"], "ts": ev["ts"], "fingerprints": ev.get("fingerprints", {})}
            s["delivered"] = None  # 新候選必須重新獨立驗收
            if s["lease"] and s["lease"]["fence"] == ev["fence"]:
                s["lease"]["closed_at"] = ev["ts"]
                s["lease_history"][-1]["end"] = ev["ts"]
            if ev.get("checkpoint"):
                s["checkpoint"] = ev["checkpoint"]
        elif typ == "delivered":
            s["delivered"] = {"actor": ev["actor"], "commit": ev["commit"], "ref": ev["ref"], "ts": ev["ts"]}
        elif typ == "blocked":
            s["blocked"] = {"reason": ev["reason"], "actor": ev["actor"], "ts": ev["ts"]}
        elif typ == "unblock":
            s["blocked"] = None
    return {
        "_do_not_edit": "衍生檔：由 controller.py 依 TASKS.yaml ＋ LEDGER.jsonl 產生；手改會被 verify 判為 STATE_DRIFT。",
        "derived_from": {"controller_version": VERSION, "tasks_sha256": sha256(view.tasks_text), "ledger_sha256": sha256(view.ledger_text), "last_seq": last_seq},
        "tasks": state,
    }


def _evidence_rev(view: View, st: dict) -> str:
    """指紋基準：任務 checkpoint 分支的遠端現況（變更即失效）；尚無 checkpoint 則用控制器 tip。"""
    cp = st.get("checkpoint")
    if cp:
        r = view.git.out("rev-parse", "--verify", f"refs/remotes/{view.remote}/{cp['branch']}", check=False)
        if r:
            return r
    return view.tip


def refresh_checkpoints(view: View, st_all: dict) -> None:
    """best-effort 取回各 checkpoint 分支，讓 evidence 指紋反映遠端現況。"""
    for tid in view.order:
        cp = st_all["tasks"][tid]["checkpoint"]
        if cp:
            view.git.run("fetch", "--quiet", view.remote, f"+refs/heads/{cp['branch']}:refs/remotes/{view.remote}/{cp['branch']}", check=False)


def evidence_status(view: View, tid: str, st: dict, at: dt.datetime) -> dict:
    """逐 evidence 判 VALID / MISSING / STALE_<cat> / EXPIRED / UNKNOWN。cmd 類才用 HEAD 指紋；external 類只驗存在與時效。"""
    res = {}
    for ev in view.tasks[tid].get("evidence", []) or []:
        eid = ev["id"]
        rec = st["evidence"].get(eid)
        if not rec:
            res[eid] = "MISSING"
            continue
        if rec.get("expires_at") and at > parse_iso(rec["expires_at"]):
            res[eid] = "EXPIRED"
            continue
        cur = fingerprint(view.git, _evidence_rev(view, st), ev)
        bad = [c for c in CATEGORIES if cur[c] == "UNKNOWN" or cur[c] != rec["fingerprint"].get(c)]
        if bad:
            res[eid] = "STALE_" + "+".join(bad)
            continue
        ed = st.get("engineering_done")
        cand = (ed or {}).get("fingerprints", {}).get(eid)
        badc = [c for c in CATEGORIES if cand and cur[c] != cand.get(c)]
        # 已完成／已驗收的候選：目前 checkpoint 現況與候選指紋不同 → 失效；重跑 verify 不能把舊驗收洗回有效
        res[eid] = "VALID" if not badc else "STALE_CANDIDATE_" + "+".join(badc)
    return res


def live(view: View, st_all: dict, at: dt.datetime) -> dict:
    """含現在時間的即時視圖（status/next 用）。"""
    out = {}
    for tid in view.order:
        t, st = view.tasks[tid], st_all["tasks"][tid]
        lease = st["lease"]
        active = bool(lease and not lease["closed_at"] and at <= parse_iso(lease["expires_at"]))
        ev = evidence_status(view, tid, st, at)
        ev_ok = all(v == "VALID" for v in ev.values()) if ev else True
        mode = t.get("mode", "trial")
        if st["delivered"]:
            status = "DELIVERED" if ev_ok else "DELIVERED_EVIDENCE_STALE"
        elif st["engineering_done"]:
            status = "ENGINEERING_DONE" if ev_ok else "ENGINEERING_DONE_EVIDENCE_STALE"
        elif active:
            status = "LEASED"
        elif lease:
            status = "LEASE_EXPIRED"
        else:
            status = "OPEN"
        # BLOCKED 優先於一切完成／租約狀態（Work #7380174221 第 8 項）：完成旗標、STALE 證據與歷史原樣保留於 underlying，
        # 但被阻塞期間不可派、不可領、不可完成／驗收、不放行相依任務；合法解除後回到 underlying 狀態（含應重驗的 STALE）。
        underlying = status
        if st["blocked"]:
            status = "BLOCKED"
        out[tid] = {"status": status, "underlying": underlying, "mode": mode, "lease_active": active, "evidence": ev, "dep_unmet": [], "fence": st["fence"]}
    for tid in view.order:
        deps = view.tasks[tid].get("depends_on", []) or []
        out[tid]["dep_unmet"] = [d for d in deps if not (d in out and out[d]["status"] == "DELIVERED")]
    return out


def capabilities(view: View, root: Path) -> dict:
    """能力偵測一律讀遠端基底分支（GATE_REF）的 git tree，不信本機工作樹；存在 ≠ 已被設為必過檢查（需 attestation）。"""
    ref = f"refs/remotes/{view.remote}/{GATE_REF}"
    present = False
    for n in view.git.out("ls-tree", "--name-only", ref, ".github/workflows/", check=False).splitlines():
        if not n.endswith((".yml", ".yaml")):
            continue
        txt = view.git.show(ref, n) or ""
        live_lines = "\n".join(x for x in txt.splitlines() if not x.lstrip().startswith("#"))
        if f"{DIRNAME}/controller.py verify" in live_lines and "--range" in live_lines:
            present = True
    attested = bool(view.control.get("merge_gate_attestation"))
    gate = "NOT_INSTALLED" if not present else ("INSTALLED_ATTESTED" if attested else "PRESENT_NOT_ATTESTED_REQUIRED(未證明被設為必過檢查 → 視同未具備)")
    return {
        "remote_cas": "STALE_VIEW(fetch 失敗，寫入會拒絕)" if view.stale else "AVAILABLE(寫入時以非強推 push 驗證)",
        "merge_gate": gate,
        "identity_binding": "UNPROVEN(actor 為自報字串；真實隔離須靠 GitHub 帳號/CODEOWNERS/branch protection)",
        "ledger_server_side_validation": "NOT_INSTALLED(pilot 分支可被一般 push 竄改；verify 只能事後偵測)",
        "start_other_ai": "NOT_SUPPORTED(控制器不啟動任何 AI；回存 ≠ 啟動)",
    }


# ───────────────────────── 共享寫入（Git CAS）─────────────────────────
def _write_files_commit(view: View, files: dict[str, str], msg: str, actor: str) -> str:
    with tempfile.TemporaryDirectory() as td:
        idx = os.path.join(td, "index")
        env = {"GIT_INDEX_FILE": idx}
        view.git.run("read-tree", view.tip, env=env)
        for path, text in files.items():
            blob = view.git.out("hash-object", "-w", "--stdin", inp=text)
            view.git.run("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = view.git.out("write-tree", env=env)
    cenv = {"GIT_AUTHOR_NAME": actor, "GIT_AUTHOR_EMAIL": "controller@delivery-controller.invalid", "GIT_COMMITTER_NAME": "delivery-controller", "GIT_COMMITTER_EMAIL": "controller@delivery-controller.invalid"}
    return view.git.out("commit-tree", tree, "-p", view.tip, "-m", msg, env=cenv)


def append_event(view: View, ev: dict, actor: str) -> dict:
    """附加事件 ＋ 重生 STATE.json，同一個 commit，非強推 push。非 fast-forward → CONFLICT（零變更）。"""
    ev = dict(ev)
    if view.state_text != canon(derive(view)):
        raise Refused("STATE_DRIFT", "tip 上 STATE.json 與 TASKS＋LEDGER 不一致；拒絕寫入以免洗白（先 verify --write-state 並經審視後 push）")
    integ = _ledger_integrity(view)
    if integ != "OK":
        raise Refused("LEDGER_BROKEN", f"{integ}；拒絕在損壞的帳上續寫")
    lines = [x for x in view.ledger_text.splitlines() if x.strip()]
    ev["prev"] = sha256(lines[-1]) if lines else "0" * 64
    ev["seq"] = (view.events[-1]["seq"] if view.events else 0) + 1
    ev["ts"] = iso(now())
    new_ledger = view.ledger_text + json.dumps(ev, ensure_ascii=False, sort_keys=True) + "\n"
    nv = View(view.git, view.remote, view.branch, view.tip, view.tasks_text, new_ledger, None, False)
    new_state = canon(derive(nv))
    msg = f"dc: {ev['type']} {ev['task']} seq={ev['seq']} actor={actor}\n\nDC-Event: {ev['type']}\nDC-Task: {ev['task']}\n"
    commit = _write_files_commit(view, {LEDGER_PATH: new_ledger, STATE_PATH: new_state}, msg, actor)
    if _BEFORE_PUSH_HOOK:
        _BEFORE_PUSH_HOOK()
    p = view.git.run("push", "--quiet", view.remote, f"{commit}:refs/heads/{view.branch}", check=False)  # 無 --force
    if p.returncode != 0:
        err = p.stderr.strip()
        if "non-fast-forward" in err or "fetch first" in err or "cannot lock ref" in err or "failed to update ref" in err:
            raise Refused("CONFLICT", f"遠端 tip 已前進（CAS 失敗，零變更）；請重新讀取後重試。{err.splitlines()[-1] if err else ''}", EXIT_CONFLICT)
        raise Refused("CAS_UNAVAILABLE", f"push 失敗（fail closed）：{err}", EXIT_UNAVAILABLE)
    view.git.run("fetch", "--quiet", view.remote, f"+refs/heads/{view.branch}:refs/remotes/{view.remote}/{view.branch}", check=False)
    _fast_forward_local(view, commit)
    return ev


def _fast_forward_local(view: View, commit: str) -> None:
    cur = view.git.out("rev-parse", "--abbrev-ref", "HEAD", check=False)
    if cur == view.branch and not view.git.out("status", "--porcelain", "--untracked-files=no", check=False):
        view.git.run("merge", "--ff-only", "--quiet", commit, check=False)


# ───────────────────────── 共用檢查 ─────────────────────────
def _task(view: View, tid: str) -> dict:
    if tid not in view.tasks:
        raise Refused("UNKNOWN_TASK", f"{tid} 不在 TASKS.yaml（TASKS ＝ 唯一任務權威）")
    return view.tasks[tid]


def _controllable(view: View, t: dict) -> None:
    mode = t.get("mode", "trial")
    if mode == "shadow":
        raise Refused("SHADOW_READONLY", f"{t['id']} 為影子映射（現役權威仍在 #1296）；控制器不得控制（禁止雙寫）")
    if mode == "product" and not view.control.get("product_enabled", False):
        raise Refused("NOT_SWITCHED", f"{t['id']} 為產品任務，但 control.product_enabled=false（未完成切換不得控制產品任務）")
    if mode not in ("trial", "product"):
        raise Refused("BAD_MODE", f"{t['id']} mode={mode!r}")


def _validate_checkpoint(view: View, cp: dict, tid: str | None = None, max_fence: int | None = None) -> dict:
    br, commit = cp.get("branch"), cp.get("commit")
    if not br or not commit:
        raise Refused("CHECKPOINT_INCOMPLETE", "checkpoint 需 branch ＋ commit")
    if br in PROTECTED_BRANCHES or br == view.branch:
        raise Refused("CHECKPOINT_BRANCH_FORBIDDEN", f"checkpoint 不得為 {br}（保護分支或控制器分支）")
    p = view.git.run("fetch", "--quiet", view.remote, f"+refs/heads/{br}:refs/remotes/{view.remote}/{br}", check=False)
    if p.returncode != 0:
        raise Refused("CHECKPOINT_NOT_PUSHED", f"遠端無分支 {br}（checkpoint 必須已 push；fail closed）")
    full = view.git.out("rev-parse", "--verify", f"{commit}^{{commit}}", check=False)
    if not full:
        raise Refused("CHECKPOINT_COMMIT_MISSING", f"找不到 commit {commit}")
    if view.git.run("merge-base", "--is-ancestor", full, f"refs/remotes/{view.remote}/{br}", check=False).returncode != 0:
        raise Refused("CHECKPOINT_NOT_ON_REMOTE", f"{commit[:10]} 不在 {view.remote}/{br} 上")
    if tid is not None:
        body = view.git.out("log", "-1", "--format=%B", full)
        tm, fm = TRAILER_TASK.search(body), TRAILER_FENCE.search(body)
        if not (tm and fm and tm.group(1) == tid and (max_fence is None or int(fm.group(1)) <= max_fence)):
            raise Refused("CHECKPOINT_TRAILER_MISMATCH", f"checkpoint commit 須帶 'DC-Task: {tid}' 與 fence ≤ {max_fence} 的 'DC-Fence'")
    return {"branch": br, "commit": full}


def _actor(a: str | None) -> str:
    if not a or not re.fullmatch(r"[A-Za-z0-9_.@-]{1,64}", a):
        raise Refused("ACTOR_REQUIRED", "--actor 必填（字母數字 . _ @ -，≤64）")
    return a


# ───────────────────────── 六命令 ─────────────────────────
def cmd_status(a, root) -> int:
    view = load_view(root)
    st = derive(view)
    refresh_checkpoints(view, st)
    lv = live(view, st, now())
    drift = view.state_text != canon(st)
    caps = capabilities(view, root)
    integ = _ledger_integrity(view)
    res = {
        "tip": view.tip, "branch": f"{view.remote}/{view.branch}", "view_stale": view.stale,
        "state_drift": drift, "ledger_integrity": integ, "capabilities": caps,
        "product_enabled": bool(view.control.get("product_enabled", False)),
        "tasks": {tid: {"mode": lv[tid]["mode"], "status": lv[tid]["status"], "underlying": lv[tid]["underlying"], "fence": lv[tid]["fence"], "holder": (st["tasks"][tid]["lease"] or {}).get("holder") if lv[tid]["lease_active"] else None, "evidence": lv[tid]["evidence"], "dep_unmet": lv[tid]["dep_unmet"]} for tid in view.order},
    }
    _emit(res, a.json, lambda r: "\n".join([f"tip={r['tip'][:10]} {r['branch']} stale={r['view_stale']} state_drift={r['state_drift']} ledger={r['ledger_integrity']}", *(f"  {k}: {v}" for k, v in r["capabilities"].items()), *(f"  [{v['mode']}] {tid}: {v['status']} fence={v['fence']} holder={v['holder']}" + (f" dep_unmet={v['dep_unmet']}" if v["dep_unmet"] else "") for tid, v in r["tasks"].items())]))
    return EXIT_OK


def _ledger_integrity(view: View) -> str:
    """重放驗證：seq 連續、hash 鏈、事件轉移合法（claim/fence、持有者、驗收者名單與排除、候選 SHA）。
    這是**事後偵測**，不是防竄改：能 push 的人仍可寫入，只是 verify／後續控制器寫入會拒絕。"""
    seq, prev = 0, "0" * 64
    lines = [x for x in view.ledger_text.splitlines() if x.strip()]
    st: dict[str, dict] = {}
    for line, ev in zip(lines, view.events):
        if ev.get("seq") != seq + 1:
            return f"BROKEN(seq {seq}→{ev.get('seq')})"
        if ev.get("prev") != prev:
            return f"BROKEN(hash 鏈 @seq {ev['seq']})"
        prev, seq = sha256(line), ev["seq"]
        tid, typ, actor = ev.get("task"), ev.get("type"), ev.get("actor")
        s = st.setdefault(tid, {"fence": 0, "holder": None, "holders": set(), "ed": None})
        if typ == "claim":
            if ev["renew"]:
                if not (s["holder"] == actor and ev["fence"] == s["fence"]):
                    return f"BROKEN(renew 非持有者 @seq {seq})"
            elif ev["fence"] != s["fence"] + 1:
                return f"BROKEN(fence {tid})"
            else:
                s["fence"], s["holder"] = ev["fence"], actor
                s["holders"].add(actor)
        elif typ == "evidence":
            if actor not in s["holders"]:
                return f"BROKEN(evidence 非持有者 @seq {seq})"
        elif typ == "engineering_done":
            if not (s["holder"] == actor and ev["fence"] == s["fence"]):
                return f"BROKEN(engineering_done 非持有者/舊 fence @seq {seq})"
            s["ed"] = ev["commit"]
        elif typ == "delivered":
            # 以事件當下快照的 acceptors 判斷（之後改 TASKS／移除任務不會讓歷史帳永久損壞）
            if not (s["ed"] and ev["commit"] == s["ed"] and actor in (ev.get("acceptors") or []) and actor not in s["holders"]):
                return f"BROKEN(delivered 不合法：無工程完成/候選不符/非驗收者/施工者自驗 @seq {seq})"
        elif typ in ("blocked", "unblock"):
            pass
        else:
            return f"BROKEN(未知事件 {typ})"
    return "OK"


def cmd_next(a, root) -> int:
    view = load_view(root)
    st = derive(view)
    refresh_checkpoints(view, st)
    lv = live(view, st, now())
    shadow = [tid for tid in view.order if lv[tid]["mode"] == "shadow"]
    for tid in view.order:
        i = lv[tid]
        if i["mode"] == "shadow" or (i["mode"] == "product" and not view.control.get("product_enabled", False)):
            continue
        if i["dep_unmet"] or i["status"] in ("BLOCKED", "LEASED", "DELIVERED", "ENGINEERING_DONE"):
            continue
        action = {"OPEN": "claim", "LEASE_EXPIRED": "claim(takeover;resume 先讀)", "ENGINEERING_DONE_EVIDENCE_STALE": "claim 後 verify --run 重驗", "DELIVERED_EVIDENCE_STALE": "claim 後 verify --run 重驗並重新驗收"}[i["status"]]
        _emit({"next": tid, "action": action, "status": i["status"], "shadow_not_dispatched": shadow}, a.json, lambda r: f"next: {r['next']}  →  {r['action']}  (shadow 不派: {r['shadow_not_dispatched']})")
        return EXIT_OK
    why = {tid: (lv[tid]["status"] if not lv[tid]["dep_unmet"] else f"DEP:{lv[tid]['dep_unmet']}") for tid in view.order}
    _emit({"next": None, "why": why, "shadow_not_dispatched": shadow}, a.json, lambda r: f"next: 無可派任務  {r['why']}")
    return EXIT_OK


def cmd_claim(a, root) -> int:
    actor = _actor(a.actor)
    view = load_view(root, require_fresh=True)
    t = _task(view, a.task)
    _controllable(view, t)
    if a.role and a.role != "engineer":
        raise Refused("ROLE_FORBIDDEN", "只有 engineer 可 claim；acceptor 不得持有施工租約（驗收權限隔離）")
    st = derive(view)
    refresh_checkpoints(view, st)
    lv = live(view, st, now())
    s, i = st["tasks"][a.task], lv[a.task]
    if i["status"] in ("DELIVERED", "ENGINEERING_DONE"):
        raise Refused("ALREADY_COMPLETE", f"{a.task} 已 {i['status']}（不重派）")
    if i["status"] == "BLOCKED":
        raise Refused("BLOCKED", f"{a.task} BLOCKED：{s['blocked']['reason']}")
    if i["dep_unmet"]:
        raise Refused("DEP_UNMET", f"相依任務未 DELIVERED：{i['dep_unmet']}")
    ttl = int(t.get("lease_seconds") or view.defaults.get("lease_seconds") or 3600)
    exp = iso(now() + dt.timedelta(seconds=ttl))
    new_fence = s["fence"] if i["lease_active"] else s["fence"] + 1
    cp = _validate_checkpoint(view, {"branch": a.checkpoint_branch, "commit": a.checkpoint_commit}, a.task, new_fence) if (a.checkpoint_branch or a.checkpoint_commit) else None
    if i["lease_active"]:
        if s["lease"]["holder"] != actor:
            raise Refused("LEASE_HELD", f"{a.task} 由 {s['lease']['holder']} 持有至 {s['lease']['expires_at']}（fence={s['fence']}）")
        ev = {"type": "claim", "task": a.task, "actor": actor, "renew": True, "fence": s["fence"], "expires_at": exp, "checkpoint": cp}
    else:
        ev = {"type": "claim", "task": a.task, "actor": actor, "renew": False, "fence": s["fence"] + 1, "expires_at": exp, "checkpoint": cp or s["checkpoint"]}
    out = append_event(view, ev, actor)
    _emit({"claimed": a.task, "fence": out["fence"], "renew": out["renew"], "expires_at": exp, "checkpoint": out["checkpoint"], "commit_trailers": [f"DC-Task: {a.task}", f"DC-Fence: {out['fence']}"]}, a.json, lambda r: f"claimed {r['claimed']} fence={r['fence']} until {r['expires_at']}  commit 須帶 trailer: {r['commit_trailers']}")
    return EXIT_OK


def cmd_resume(a, root) -> int:
    """唯讀：無舊對話也能接手。"""
    view = load_view(root)
    st = derive(view)
    refresh_checkpoints(view, st)
    lv = live(view, st, now())
    tid = a.task
    if not tid:
        cand = [x for x in view.order if lv[x]["status"] in ("LEASED", "LEASE_EXPIRED") and (a.actor is None or a.actor in st["tasks"][x]["holders"])]
        if not cand:
            _emit({"resume": None, "hint": "無進行中任務；用 next"}, a.json, lambda r: r["hint"])
            return EXIT_OK
        tid = cand[-1]
    t = _task(view, tid)
    s, i = st["tasks"][tid], lv[tid]
    steps = {
        "OPEN": "claim 後施工", "LEASED": "持有者續租用 claim（同 actor）；他人不得介入", "LEASE_EXPIRED": "claim 接手（新 fence，舊持有者之後的提交將於 verify --range 被拒）；自 checkpoint 起繼續",
        "ENGINEERING_DONE": "等獨立驗收（complete --role acceptor）", "DELIVERED": "已交付，勿重做", "BLOCKED": "先解除阻塞（complete --unblock）", "SHADOW": "影子映射，僅讀",
    }
    status = i["status"] if i["mode"] != "shadow" else "SHADOW"
    pkt = {
        "task": tid, "title": t.get("title"), "mode": i["mode"], "status": status, "fence": s["fence"], "lease": s["lease"],
        "checkpoint": s["checkpoint"], "authority_links": t.get("authority_links", []), "acceptance": t.get("acceptance", []), "unknown": t.get("unknown", []),
        "evidence": i["evidence"], "dep_unmet": i["dep_unmet"], "next_step": steps.get(status, "evidence 失效：claim 後 verify --run"),
        "recent_events": [e for e in view.events if e["task"] == tid][-5:],
    }
    _emit(pkt, a.json, lambda r: "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in r.items()))
    return EXIT_OK


def _run_in_checkout(git: Git, rev: str, cmd: str, timeout: int) -> tuple[int, str]:
    """證據指令在 **該 commit 的乾淨 checkout**（臨時 detached worktree）執行，指紋與執行對象同一個 rev；不用本機工作樹。"""
    with tempfile.TemporaryDirectory() as td:
        wt = os.path.join(td, "wt")
        git.run("worktree", "add", "--detach", "--quiet", wt, rev)
        try:
            try:
                p = subprocess.run(shlex.split(cmd), cwd=wt, capture_output=True, text=True, timeout=timeout, check=False)
            except (OSError, subprocess.TimeoutExpired) as e:
                return 127, f"{type(e).__name__}: {e}"
            return p.returncode, (p.stdout + p.stderr)[-2000:]
        finally:
            git.run("worktree", "remove", "--force", wt, check=False)


def _write_state_local(root: Path) -> int:
    """人工改 TASKS.yaml 後重生衍生檔：只寫本機工作樹的 STATE.json（不是共享寫入；仍須 commit/push 通過 CAS）。"""
    d = root / DIRNAME
    tasks_text = (d / "TASKS.yaml").read_text(encoding="utf-8")
    ledger_path = d / "LEDGER.jsonl"
    ledger_text = ledger_path.read_text(encoding="utf-8") if ledger_path.exists() else ""
    git = Git(root)
    v = View(git, "origin", "-", "-", tasks_text, ledger_text, None, False)
    (d / "STATE.json").write_text(canon(derive(v)), encoding="utf-8")
    print("STATE.json 已由 TASKS.yaml ＋ LEDGER.jsonl 重生（本機；請連同變更一併 commit）")
    return EXIT_OK


def cmd_verify(a, root) -> int:
    if a.write_state:
        return _write_state_local(root)
    view = load_view(root, require_fresh=bool(a.run or a.range))   # 閘門檢查在過期視圖上 fail closed
    st = derive(view)
    refresh_checkpoints(view, st)
    problems: list[str] = []
    if view.state_text != canon(st):
        problems.append("STATE_DRIFT: STATE.json 與 TASKS＋LEDGER 衍生結果不一致（疑似手改或遺漏重生）")
    integ = _ledger_integrity(view)
    if integ != "OK":
        problems.append(f"LEDGER_{integ}")
    report: dict[str, Any] = {"tip": view.tip[:10]}
    if a.range:
        problems += _verify_range(view, st, a.range, a.require_trailers)
    if a.task:
        t = _task(view, a.task)
        ev = evidence_status(view, a.task, st["tasks"][a.task], now())
        report["evidence"] = ev
        if a.run:
            actor = _actor(a.actor)
            _controllable(view, t)
            s = st["tasks"][a.task]
            lv = live(view, st, now())[a.task]
            if not (lv["lease_active"] and s["lease"]["holder"] == actor and a.fence == s["fence"]):
                raise Refused("NOT_HOLDER", f"verify --run 需持有有效租約且 --fence={s['fence']}（stale writer 拒收）")
            if s["blocked"]:
                raise Refused("BLOCKED", f"{a.task} BLOCKED：{s['blocked']['reason']}（先由有權者解除）")
            if not s["checkpoint"]:
                raise Refused("NO_CHECKPOINT", "verify --run 需先以 claim 登記已 push 的 checkpoint（證據只對特定 commit 成立）")
            ran = []
            for e in t.get("evidence", []) or []:
                if ev[e["id"]] == "VALID" and not a.force:
                    ran.append({e["id"]: "SKIP(證據有效，不重驗)"})
                    continue
                fp = fingerprint(view.git, _evidence_rev(view, s), e)
                if "UNKNOWN" in fp.values():
                    raise Refused("FINGERPRINT_UNKNOWN", f"{e['id']} 指紋含 UNKNOWN（{fp}）；fail closed")
                rev = _evidence_rev(view, s)
                code, tail = _run_in_checkout(view.git, rev, e["cmd"], int(e.get("timeout", 600)))
                if code != 0:
                    raise Refused("EVIDENCE_CMD_FAILED", f"{e['id']} exit={code}\n{tail}")
                hours = e.get("max_age_hours")
                rec = {"type": "evidence", "task": a.task, "actor": actor, "evidence_id": e["id"], "kind": "cmd", "fingerprint": fp, "head": rev, "ref": e["cmd"], "expires_at": iso(now() + dt.timedelta(hours=hours)) if hours else None}
                append_event(view, rec, actor)
                view = load_view(root, require_fresh=True)
                ran.append({e["id"]: "RECORDED"})
            report["ran"] = ran
            ev = evidence_status(view, a.task, derive(view)["tasks"][a.task], now())
            report["evidence"] = ev
        bad = {k: v for k, v in ev.items() if v != "VALID"}
        if bad and a.require_valid:
            problems.append(f"EVIDENCE_NOT_VALID: {bad}")
    report["problems"] = problems
    _emit(report, a.json, lambda r: json.dumps(r, ensure_ascii=False, indent=2))
    return EXIT_OK if not problems else EXIT_REFUSED


def _verify_range(view: View, st: dict, rng: str, require_trailers: bool) -> list[str]:
    """合併邊界檢查（事後偵測；trailer 與提交時間皆由提交者填寫，惡意者可偽造 —— 見 RULES.md 第 5、10 條）。
    每個帶 trailer 的非 merge commit：任務須存在且非 shadow、fence 須存在於租約史，且提交時間須落在該租約 [since, end]。"""
    probs = []
    p = view.git.run("log", "--no-merges", "--format=%H%x1f%ct%x1f%B%x1e", rng, "--", check=False)
    if p.returncode != 0:
        return [f"RANGE_UNREADABLE: {rng}"]
    for rec in p.stdout.split("\x1e"):
        rec = rec.strip("\n")
        if not rec.strip():
            continue
        sha, ct, body = rec.split("\x1f", 2)
        sha = sha.strip()
        if TRAILER_EVENT.search(body):
            continue          # 控制器自己的 ledger commit（DC-Event）不屬施工提交
        tm, fm = TRAILER_TASK.search(body), TRAILER_FENCE.search(body)
        if not tm and not fm:
            if require_trailers:
                probs.append(f"NO_TRAILER {sha[:10]}")
            continue
        if not (tm and fm):
            probs.append(f"TRAILER_INCOMPLETE {sha[:10]}")
            continue
        tid, fence = tm.group(1), int(fm.group(1))
        t = view.tasks.get(tid)
        if t is None:
            probs.append(f"UNKNOWN_TASK {sha[:10]} {tid}")
            continue
        if t.get("mode", "trial") == "shadow":
            probs.append(f"SHADOW_TASK_COMMIT {sha[:10]} {tid}")
            continue
        s = st["tasks"][tid]
        hist = [h for h in s["lease_history"] if h["fence"] == fence]
        if not hist:
            probs.append(f"UNKNOWN_FENCE {sha[:10]} {tid} fence={fence}")
            continue
        when = dt.datetime.fromtimestamp(int(ct), dt.timezone.utc)
        if not (parse_iso(hist[0]["since"]) <= when <= parse_iso(hist[0]["end"])):
            probs.append(f"{'STALE_WRITER' if fence != s['fence'] else 'LEASE_NOT_VALID_AT_COMMIT'} {sha[:10]} {tid} fence={fence} current={s['fence']}")
    return probs


def cmd_complete(a, root) -> int:
    actor = _actor(a.actor)
    view = load_view(root, require_fresh=True)
    t = _task(view, a.task)
    _controllable(view, t)
    st = derive(view)
    refresh_checkpoints(view, st)
    s, i = st["tasks"][a.task], live(view, st, now())[a.task]
    if a.blocked or a.unblock:
        if a.blocked and a.unblock:
            raise Refused("BAD_ARGS", "--blocked 與 --unblock 擇一")
        owners = view.control.get("owners", []) or []
        is_holder = i["lease_active"] and s["lease"]["holder"] == actor
        if a.blocked and not (is_holder or actor in owners or actor in (t.get("acceptors") or [])):
            raise Refused("NOT_AUTHORIZED", "標 BLOCKED 限：現任持有者／驗收者／control.owners")
        if a.unblock and not (actor in owners or actor in (t.get("acceptors") or [])):
            raise Refused("NOT_AUTHORIZED", "解除 BLOCKED 限：驗收者／control.owners（施工者不得自行解除）")
        if a.blocked:
            if s["blocked"]:
                _emit({"noop": "already BLOCKED"}, a.json, lambda r: r["noop"])
                return EXIT_OK
            append_event(view, {"type": "blocked", "task": a.task, "actor": actor, "reason": a.blocked}, actor)
            _emit({"blocked": a.task, "reason": a.blocked, "scope": "僅此任務；無相依任務照派"}, a.json, lambda r: f"{r['blocked']} BLOCKED（局部）")
        else:
            if not s["blocked"]:
                raise Refused("NOT_BLOCKED", a.task)
            append_event(view, {"type": "unblock", "task": a.task, "actor": actor, "reason": a.unblock}, actor)
            _emit({"unblocked": a.task}, a.json, lambda r: f"{r['unblocked']} 已解除")
        return EXIT_OK
    role = a.role or "engineer"
    if role == "engineer":
        return _complete_engineering(a, view, t, st, s, i, actor)
    if role == "acceptor":
        return _complete_acceptance(a, root, view, t, st, s, i, actor)
    raise Refused("BAD_ROLE", role)


def _complete_engineering(a, view, t, st, s, i, actor) -> int:
    if s["blocked"]:
        raise Refused("BLOCKED", f"{a.task} BLOCKED：{s['blocked']['reason']}（先由有權者解除）")
    if i["status"] == "DELIVERED":
        raise Refused("ALREADY_COMPLETE", f"{a.task} 已 DELIVERED（證據仍有效；不重派）")
    cpd = {"branch": a.checkpoint_branch or (s["checkpoint"] or {}).get("branch"), "commit": a.checkpoint_commit or (s["checkpoint"] or {}).get("commit")}
    cp = _validate_checkpoint(view, cpd, a.task, s["fence"])
    ed = s["engineering_done"]
    if ed and ed["commit"] == cp["commit"] and i["status"] == "ENGINEERING_DONE":
        _emit({"noop": "已 ENGINEERING_DONE 於同一候選（不重複寫入、不重派）"}, a.json, lambda r: r["noop"])
        return EXIT_OK
    if not (i["lease_active"] and s["lease"]["holder"] == actor):
        raise Refused("NOT_HOLDER", "需持有未過期租約（過期持有者拒收）")
    if a.fence != s["fence"]:
        raise Refused("STALE_FENCE", f"--fence={a.fence} ≠ 現行 {s['fence']}（失效持有者拒收）")
    if t.get("mode") == "product" and not t.get("evidence"):
        raise Refused("NO_EVIDENCE_DECLARED", "產品任務必須宣告至少一條 cmd 證據（fail closed）")
    # 證據必須是對「這個候選 commit」實跑的（不接受跑在別的 commit 上的舊證據）；且當前（非舊候選）指紋仍有效
    bad = {k: v for k, v in i["evidence"].items() if v != "VALID" and not v.startswith("STALE_CANDIDATE_")}
    defs = {e["id"]: e for e in t.get("evidence", []) or []}
    fps, wrong = {}, []
    for k in i["evidence"]:
        fp_c = fingerprint(view.git, cp["commit"], defs[k])          # 候選 commit 上受影響內容的指紋
        rec_fp = (s["evidence"].get(k) or {}).get("fingerprint")
        if "UNKNOWN" in fp_c.values() or rec_fp != fp_c:
            wrong.append(k)
        fps[k] = fp_c
    if bad or wrong:
        raise Refused("EVIDENCE_NOT_VALID", f"工程完成需證據對候選 {cp['commit'][:10]} 受影響內容有效：{bad or ''} 與候選指紋不符：{wrong}（先 verify --run [--force]）")
    append_event(view, {"type": "engineering_done", "task": a.task, "actor": actor, "fence": s["fence"], "commit": cp["commit"], "checkpoint": cp, "fingerprints": fps}, actor)
    _emit({"engineering_done": a.task, "commit": cp["commit"], "note": "僅工程完成；產品完成須獨立驗收（complete --role acceptor）"}, a.json, lambda r: f"{r['engineering_done']} ENGINEERING_DONE @ {r['commit'][:10]} — {r['note']}")
    return EXIT_OK


def _complete_acceptance(a, root, view, t, st, s, i, actor) -> int:
    if s["delivered"] and i["status"] == "DELIVERED":
        _emit({"noop": "已 DELIVERED"}, a.json, lambda r: r["noop"])
        return EXIT_OK
    acceptors = t.get("acceptors") or []
    if not acceptors:
        raise Refused("ACCEPTORS_UNSET", "TASKS 未宣告 acceptors（未具備獨立驗收名單 → fail closed）")
    if actor not in acceptors:
        raise Refused("NOT_ACCEPTOR", f"{actor} 不在 {a.task} 的 acceptors")
    if actor in s["holders"] or (s["engineering_done"] and s["engineering_done"]["actor"] == actor):
        raise Refused("SELF_ACCEPT", "施工者不得驗收自己的成果（驗收權限隔離）")
    if not s["engineering_done"] or i["status"] != "ENGINEERING_DONE":
        raise Refused("NOT_READY", f"需先 ENGINEERING_DONE 且證據有效（現為 {i['status']}）")
    full = view.git.out("rev-parse", "--verify", f"{a.accept_commit}^{{commit}}", check=False) if a.accept_commit else ""
    if full != s["engineering_done"]["commit"]:
        raise Refused("CANDIDATE_MISMATCH", "--accept-commit 必須等於工程完成的精確候選 SHA")
    if not a.evidence_ref:
        raise Refused("EVIDENCE_REF_REQUIRED", "--evidence-ref（驗收證據連結）必填")
    _validate_checkpoint(view, {"branch": (s["checkpoint"] or {}).get("branch"), "commit": s["engineering_done"]["commit"]}, a.task, s["fence"])  # 驗收當下候選仍在遠端
    mode = t.get("mode", "trial")
    caps = capabilities(view, root)
    if mode == "product":
        need = sorted(set(view.control.get("required_capabilities", []) or []) | {"merge_gate"})   # merge_gate 不可被 TASKS 移除
        miss = [c for c in need if not str(caps.get(c, "")).startswith(("INSTALLED", "AVAILABLE"))]
        if miss:
            raise Refused("CAPABILITY_MISSING", f"產品任務 DELIVERED 需能力 {need}；缺：{miss}（fail closed）")
    append_event(view, {"type": "delivered", "task": a.task, "actor": actor, "commit": s["engineering_done"]["commit"], "ref": a.evidence_ref, "acceptors": sorted(acceptors)}, actor)
    _emit({"delivered": a.task, "commit": s["engineering_done"]["commit"]}, a.json, lambda r: f"{r['delivered']} DELIVERED @ {r['commit'][:10]}")
    return EXIT_OK


# ───────────────────────── CLI ─────────────────────────
def _emit(obj: Any, as_json: bool, fmt) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2) if as_json else fmt(obj))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="controller.py", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, **kw):
        sp = sub.add_parser(name, **kw)
        sp.add_argument("--json", action="store_true")
        sp.set_defaults(fn=fn)
        return sp

    add("status", cmd_status)
    add("next", cmd_next)
    sp = add("claim", cmd_claim)
    sp.add_argument("task"); sp.add_argument("--actor"); sp.add_argument("--role")
    sp.add_argument("--checkpoint-branch"); sp.add_argument("--checkpoint-commit")
    sp = add("resume", cmd_resume)
    sp.add_argument("task", nargs="?"); sp.add_argument("--actor")
    sp = add("verify", cmd_verify)
    sp.add_argument("task", nargs="?"); sp.add_argument("--actor"); sp.add_argument("--fence", type=int)
    sp.add_argument("--run", action="store_true"); sp.add_argument("--force", action="store_true")
    sp.add_argument("--require-valid", action="store_true"); sp.add_argument("--range"); sp.add_argument("--require-trailers", action="store_true")
    sp.add_argument("--write-state", action="store_true")
    sp = add("complete", cmd_complete)
    sp.add_argument("task"); sp.add_argument("--actor"); sp.add_argument("--role", choices=["engineer", "acceptor"])
    sp.add_argument("--fence", type=int); sp.add_argument("--checkpoint-branch"); sp.add_argument("--checkpoint-commit")
    sp.add_argument("--accept-commit"); sp.add_argument("--evidence-ref")
    sp.add_argument("--blocked"); sp.add_argument("--unblock")
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return a.fn(a, repo_root())
    except Refused as r:
        print(json.dumps({"refused": r.code, "message": r.msg}, ensure_ascii=False) if getattr(a, "json", False) else f"REFUSED {r.code}: {r.msg}", file=sys.stderr)
        return r.exit_code
    except RuntimeError as e:
        print(f"UNAVAILABLE: {e}", file=sys.stderr)
        return EXIT_UNAVAILABLE


if __name__ == "__main__":
    sys.exit(main())

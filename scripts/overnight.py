"""Overnight driver: tuning task, then held-out A / B / Best, one trial at a time (scripts/harbor-run.sh uses -n 1).

Rules (user, 12 Dec, in chat):
- skip (task, config) pairs already completed in runs/
- B and Best first while OpenRouter quota lasts; A on all 5 tasks (also caches the Docker images)
- OpenRouter daily 429 before 03:00 EAT -> run A meanwhile, resume B/Best after 03:05 EAT;
  daily 429 again (or first seen after 03:00) -> stop OpenRouter runs, log the cutoff
Writes only run outputs and OVERNIGHT_LOG.md lines copied from run files. Never reads or prints keys.
Run: .venv/Scripts/python.exe -I scripts/overnight.py
"""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "OVERNIGHT_LOG.md"
EAT = dt.timezone(dt.timedelta(hours=3))
HELD = [
    "nesquena__hermes-webui-330_interface",
    "pyinfra-dev__pyinfra-1679_interface",
    "copier-org__copier-2646",
    "olofk__fusesoc-776_interface",
    "sigma67__ytmusicapi-909_interface",
]
TUNING = "BerriAI__litellm-14715"
GIT_BASH = r"C:\Program Files\Git\bin\bash.exe"  # Git wrapper sets PATH (usr\bin\bash.exe lacks coreutils -> exit 127); not WSL bash
ENV_ERRORS = {"EnvironmentStartTimeoutError"}
DAILY_429 = re.compile(r"free-models-per-day|per[- ]day|daily limit", re.I)
RATE_429 = re.compile(r"\b429\b")


def now() -> dt.datetime:
    return dt.datetime.now(EAT)


def log(msg: str) -> None:
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"- {now():%Y-%m-%d %H:%M:%S} {msg}\n")


def trial_dirs(job_root: Path) -> list[Path]:
    return sorted(p.parent for p in job_root.glob("*/*/result.json"))


def summarize(job_root: Path) -> dict:
    """Facts copied from the run files of the newest trial under job_root."""
    trials = trial_dirs(job_root)
    if not trials:
        return {"trial": None}
    t = trials[-1]
    r = json.loads((t / "result.json").read_text(encoding="utf-8"))
    exc = (r.get("exception_info") or {}).get("exception_type")
    rewards = ((r.get("verifier_result") or {}).get("rewards")) or {}
    calls, models, errors = 0, {}, 0
    text = ""
    pi_txt = t / "agent" / "pi.txt"
    if pi_txt.exists():
        text = pi_txt.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            m = ev.get("message") if isinstance(ev, dict) else None
            if ev.get("type") == "message_end" and isinstance(m, dict) and m.get("role") == "assistant":
                calls += 1
                key = f"{m.get('provider')}/{m.get('model')}"
                models[key] = models.get(key, 0) + 1
                if m.get("stopReason") == "error":
                    errors += 1
    trace = t / "agent" / "route" / "route-decisions.jsonl"
    switches = None
    if trace.exists():
        ttext = trace.read_text(encoding="utf-8", errors="replace")
        text += ttext
        switches = sum(1 for l in ttext.splitlines() if '"switched":true' in l and '"applied":true' in l)
    daily = bool(RATE_429.search(text) and DAILY_429.search(text))
    return {
        "trial": t.name, "exception": exc, "rewards": rewards, "calls": calls, "byModel": models,
        "errorCalls": errors, "switches": switches, "daily429": daily,
        "started": r.get("started_at"), "finished": r.get("finished_at"),
    }


def completed(cfg: str, task: str) -> bool:
    for attempt in sorted((ROOT / "runs" / cfg / task).glob("attempt-*")):
        s = summarize(attempt)
        if s["trial"] and s["exception"] not in ENV_ERRORS and not s["daily429"]:
            return True
    return False


def run(cfg: str, task: str, base: str = "runs") -> dict:
    root = ROOT / base / cfg / task
    n = len(list(root.glob("attempt-*"))) + 1
    out = root / f"attempt-{n}"
    out.mkdir(parents=True, exist_ok=True)
    log(f"START {cfg} {task} ({base}, attempt {n})")
    t0 = time.time()
    with (out / "harbor-stdout.log").open("w", encoding="utf-8") as f:
        p = subprocess.run(
            [GIT_BASH, "scripts/harbor-run.sh", cfg, str(out.relative_to(ROOT)).replace("\\", "/"), "-i", f"swe-rebench/{task}"],  # Harbor names carry the dataset prefix (dry-run checked 12 Dec)
            cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=4 * 3600,
        )
    s = summarize(out)
    s["exit"] = p.returncode
    s["wallMin"] = round((time.time() - t0) / 60, 1)
    log(f"END {cfg} {task}: {json.dumps(s)}")
    return s


def pull_image(name: str, tries: int = 3) -> bool:
    """docker pull with retries (one 75-min pull failed with no message on 12 Dec, KNOWN_GAPS 34)."""
    for i in range(1, tries + 1):
        t0 = time.time()
        p = subprocess.run(["docker", "pull", "-q", name], capture_output=True, text=True, timeout=3 * 3600)
        mins = round((time.time() - t0) / 60, 1)
        if p.returncode == 0:
            log(f"image ready: {name} (pull try {i}, {mins} min)")
            return True
        log(f"image pull failed: {name} (try {i}, {mins} min, exit {p.returncode}): {(p.stderr or '').strip()[:200]}")
        time.sleep(30)
    return False


def main() -> None:
    log("driver started (tag heldout-freeze-2)")
    pull_image("swerebench/sweb.eval.x86_64.berriai_1776_litellm-14715:latest")
    if not list((ROOT / "tuning" / "Best" / TUNING).glob("attempt-*/*/*/result.json")):
        s = run("Best", TUNING, base="tuning")
        if s.get("trial") is None and s.get("wallMin", 0) < 1:
            log("ABORT: tuning run died in under a minute with no trial; see harbor-stdout.log")
            return
        if s.get("exception") in ENV_ERRORS:
            run("Best", TUNING, base="tuning")

    or_queue = [(c, t) for t in HELD for c in ("Best", "B")]
    a_queue = [("A", t) for t in HELD]
    blocked_until: dt.datetime | None = None
    or_stopped = False
    env_retries: dict[tuple[str, str], int] = {}
    fast_fails = 0

    while True:
        or_queue = [x for x in or_queue if not completed(*x)]
        a_queue = [x for x in a_queue if not completed(*x)]
        if or_stopped:
            or_queue = []
        if not or_queue and not a_queue:
            break
        or_ready = or_queue and (blocked_until is None or now() >= blocked_until)
        if or_ready:
            item = or_queue[0]
        elif a_queue:
            item = a_queue[0]
        else:
            wait = (blocked_until - now()).total_seconds()
            log(f"waiting {int(wait // 60)} min for the OpenRouter daily reset (until {blocked_until:%H:%M})")
            time.sleep(max(60, wait))
            continue

        s = run(*item)
        if s.get("trial") is None and s.get("wallMin", 0) < 1:
            fast_fails += 1
            if fast_fails >= 3:
                log(f"ABORT: 3 runs in a row died in under a minute with no trial (last exit {s.get('exit')}); see harbor-stdout.log")
                return
        else:
            fast_fails = 0
        if s.get("exception") in ENV_ERRORS or s.get("trial") is None:
            env_retries[item] = env_retries.get(item, 0) + 1
            if env_retries[item] >= 2:
                log(f"GIVE UP {item}: no usable trial twice (environment error or no trial)")
                (or_queue if item in or_queue else a_queue).remove(item)
            continue
        if item[0] in ("B", "Best") and s.get("daily429"):
            reset = now().replace(hour=3, minute=5, second=0, microsecond=0)
            if now() < reset.replace(minute=0) and blocked_until is None:
                blocked_until = reset
                log(f"OpenRouter DAILY 429 during {item}; OpenRouter runs paused until 03:05 EAT, running A meanwhile")
            else:
                or_stopped = True
                log(f"OpenRouter DAILY 429 again during {item} at {now():%H:%M} EAT: OpenRouter runs STOPPED (cutoff)")
    log("driver finished: queue empty or OpenRouter stopped")


if __name__ == "__main__":
    main()

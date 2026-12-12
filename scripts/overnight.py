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
GOOGLE_DAILY = re.compile(r"PerDay[A-Za-z-]*FreeTier|requests per day limit exceeded on Free Tier", re.I)  # tuning attempt 2
OR_DAILY = re.compile(r"free-models-per-day", re.I)
USES = {"A": {"google"}, "B": {"openrouter"}, "Best": {"google", "openrouter"}}
RESET = {"google": (11, 5), "openrouter": (3, 5)}  # EAT: Google midnight Pacific (11:00), OpenRouter 00:00 UTC (03:00)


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
    capped = sorted({"google"} if GOOGLE_DAILY.search(text) else set()) + (["openrouter"] if OR_DAILY.search(text) else [])
    return {"cappedBy": capped,
        "trial": t.name, "exception": exc, "rewards": rewards, "calls": calls, "byModel": models,
        "errorCalls": errors, "switches": switches, "daily429": daily,
        "started": r.get("started_at"), "finished": r.get("finished_at"),
    }


def completed(cfg: str, task: str) -> bool:
    for attempt in sorted((ROOT / "runs" / cfg / task).glob("attempt-*")):
        s = summarize(attempt)
        if s["trial"] and s["exception"] not in ENV_ERRORS and not s["cappedBy"]:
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


def next_reset(provider: str) -> dt.datetime:
    h, m = RESET[provider]
    r = now().replace(hour=h, minute=m, second=0, microsecond=0)
    return r if r > now() else r + dt.timedelta(days=1)


def main() -> None:
    log("driver started (tag heldout-freeze-3)")
    deadline = now().replace(hour=22, minute=0, second=0, microsecond=0)  # leave the last hour for write-up
    # User order (12 Dec, 08:31): Best and B across all 5 tasks first, then A.
    # User decision (12 Dec, ~09:00, after gap 38: Flash free tier is 20 req/day): no more Best runs; B on all 5;
    # the ~20 Flash calls left after the 11:05 reset go to A on the task Best already ran (hermes-webui).
    queue = [("B", t) for t in HELD] + [("A", HELD[0])]
    # A run started by the previous driver may still be going (its harbor.exe outlives the driver): wait, then log it.
    while "harbor.exe" in subprocess.run(["tasklist"], capture_output=True, text=True).stdout:
        time.sleep(30)
    for c, t in queue:
        for a in sorted((ROOT / "runs" / c / t).glob("attempt-*")):
            if not any(f"END {c} {t}" in l and f"attempt {a.name.split('-')[1]}" in l for l in (ROOT / "OVERNIGHT_LOG.md").read_text(encoding="utf-8").splitlines()):
                log(f"END {c} {t} (attempt {a.name.split('-')[1]}, finished under the previous driver): {json.dumps(summarize(a))}")
    blocked: dict[str, dt.datetime] = {}  # provider -> time its daily cap resets
    tries: dict[tuple[str, str], int] = {}
    fast_fails = 0
    while True:
        queue = [x for x in queue if not completed(*x)]
        if not queue:
            log("driver finished: every pair has a usable trial")
            return
        if now() >= deadline:
            log(f"driver stopped at the 22:00 EAT cutoff; not run: {queue}")
            return
        ready = [x for x in queue if not any(blocked.get(pv, now()) > now() for pv in USES[x[0]])]
        if not ready:
            until = min(max(blocked[pv] for pv in USES[c] if pv in blocked) for c, _ in queue)
            if until >= deadline:
                log(f"STOP: daily caps {dict((k, f'{v:%H:%M}') for k, v in blocked.items())} reset after the deadline; not run: {queue}")
                return
            log(f"all remaining pairs wait for a daily-cap reset; sleeping until {until:%H:%M} EAT")
            time.sleep(max(60, (until - now()).total_seconds()))
            continue
        item = ready[0]
        s = run(*item)
        tries[item] = tries.get(item, 0) + 1
        if s.get("trial") is None and s.get("wallMin", 0) < 1:
            fast_fails += 1
            if fast_fails >= 3:
                log(f"ABORT: 3 runs in a row died in under a minute with no trial (last exit {s.get('exit')})")
                return
        else:
            fast_fails = 0
        for pv in s.get("cappedBy") or []:
            blocked[pv] = next_reset(pv)
            log(f"DAILY CAP: {pv} during {item}; {pv} runs paused until {blocked[pv]:%H:%M} EAT (run kept as evidence, will rerun if time allows)")
        if tries[item] >= 3 and not completed(*item):
            log(f"GIVE UP {item}: no usable trial after 3 attempts")
            queue.remove(item)


if __name__ == "__main__":
    main()

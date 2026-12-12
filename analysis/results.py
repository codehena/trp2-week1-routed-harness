"""Generate RESULTS.md from run files. Nothing here is typed by hand: every number comes from runs/<cfg>/<task>/.

Usage: python -m analysis.results [runs-dir] [out-file]     (defaults: runs, RESULTS.md)
Test it on tuning runs with: python -m analysis.results tuning tuning/RESULTS-test.md

Per (config, task) pair the script uses the latest attempt with a usable trial: one that has a result.json, no
environment error and no daily-cap 429. If there is none, it reports the latest trial with its status. "Latest" is
the highest attempt-N folder, then the newest Harbor job folder name (a timestamp), never file modification time,
so a fresh clone gives the same table.

Sources per trial:
- result.json: reward (verifier); trial started_at/finished_at (wall-clock); agent_execution (agent minutes).
- agent/pi.txt: one assistant `message_end` event per LLM call, with provider, model, stopReason and usage
  (input = uncached input, cacheRead, cacheWrite, output).
- agent/pi/sessions/*.jsonl: each assistant entry has its start (message.timestamp, ms) and the time Pi appended it
  when the call ended (entry timestamp). Their difference is the call duration. It includes any pacing wait
  (KNOWN_GAPS 35), which is reported separately.
- agent/route/route-decisions.jsonl (Best only): applied model switches.
- agent/pace/pace.jsonl: pacing waits.
Reference cost = tokens x config/prices.json prices (analysis/prices.py). Actual spend is $0 (free tiers).
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from analysis.prices import ROOT, Usage, load_prices

CONFIGS = ("A", "B", "Best")
GOOGLE_DAILY = re.compile(r"PerDay[A-Za-z-]*FreeTier|requests per day limit exceeded on Free Tier", re.I)
OR_DAILY = re.compile(r"free-models-per-day", re.I)
ENV_ERRORS = {"EnvironmentStartTimeoutError"}


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


@dataclass
class Trial:
    cfg: str
    task: str
    path: Path | None = None
    attempt: str = "-"
    status: str = "not run"
    reward: float | None = None
    calls: int = 0
    error_calls: int = 0
    by_model: dict[str, int] = field(default_factory=dict)
    uncached: int = 0
    cache_read: int = 0
    cache_write: int = 0
    output: int = 0
    usd_uncached: float = 0.0  # uncached input + cache writes
    usd_cached: float = 0.0
    usd_output: float = 0.0
    call_durations_s: list[float] = field(default_factory=list)  # successful calls only
    agent_min: float | None = None
    wall_min: float | None = None
    switches: int | None = None
    pace_wait_s: float = 0.0
    capped_by: list[str] = field(default_factory=list)
    ended_on_error: str | None = None

    @property
    def ref_usd(self) -> float:
        return self.usd_uncached + self.usd_cached + self.usd_output

    @property
    def usable(self) -> bool:
        return self.status.startswith(("passed", "failed"))


def held_ids() -> list[str]:
    text = (ROOT / "HELDOUT.md").read_text(encoding="utf-8")
    ids = [m for m in re.findall(r"[A-Za-z0-9-]+__[A-Za-z0-9_.-]+", text)]
    return list(dict.fromkeys(ids))


def minutes(span: dict | None) -> float | None:
    if span and span.get("started_at") and span.get("finished_at"):
        return round((ts(span["finished_at"]) - ts(span["started_at"])).total_seconds() / 60, 1)
    return None


def read_trial(cfg: str, task: str, tdir: Path) -> Trial:
    prices = load_prices()
    t = Trial(cfg, task, tdir, attempt=tdir.parent.parent.name)
    r = json.loads((tdir / "result.json").read_text(encoding="utf-8"))
    exc = (r.get("exception_info") or {}).get("exception_type")
    rewards = (r.get("verifier_result") or {}).get("rewards") or {}
    t.reward = rewards.get("reward")
    t.agent_min = minutes(r.get("agent_execution"))
    t.wall_min = minutes(r)
    text = ""
    pi_txt = tdir / "agent" / "pi.txt"
    if pi_txt.exists():
        text = pi_txt.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            m = ev.get("message") if isinstance(ev, dict) else None
            if ev.get("type") != "message_end" or not isinstance(m, dict) or m.get("role") != "assistant":
                continue
            t.calls += 1
            key = f"{m.get('provider')}/{m.get('model')}"
            t.by_model[key] = t.by_model.get(key, 0) + 1
            if m.get("stopReason") == "error":
                t.error_calls += 1
                em = str(m.get("errorMessage") or "")
                code = re.search(r"\b(4\d\d|5\d\d)\b", em)
                t.ended_on_error = f"HTTP {code.group(1)}" if code else "error"
            else:
                t.ended_on_error = None
            u = m.get("usage") or {}
            usage = Usage(
                uncachedInput=u.get("input", 0), cacheRead=u.get("cacheRead", 0),
                cacheWrite=u.get("cacheWrite", 0), output=u.get("output", 0),
            )
            t.uncached += usage.uncachedInput
            t.cache_read += usage.cacheRead
            t.cache_write += usage.cacheWrite
            t.output += usage.output
            if key in prices:
                p = prices[key]
                t.usd_uncached += (usage.uncachedInput * p.input + usage.cacheWrite * p.cacheWrite) / 1e6
                t.usd_cached += usage.cacheRead * p.cachedInput / 1e6
                t.usd_output += usage.output * p.output / 1e6
            elif usage.uncachedInput or usage.output:
                raise KeyError(f"no price for {key} in config/prices.json ({tdir})")
    for sess in sorted((tdir / "agent" / "pi" / "sessions").glob("*.jsonl")):
        for line in sess.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            m = e.get("message") or {}
            if m.get("role") == "assistant" and m.get("stopReason") != "error" and isinstance(m.get("timestamp"), int) \
                    and e.get("timestamp"):
                t.call_durations_s.append(round(ts(e["timestamp"]).timestamp() - m["timestamp"] / 1000, 3))
    trace = tdir / "agent" / "route" / "route-decisions.jsonl"
    if trace.exists():
        recs = [json.loads(l) for l in trace.read_text(encoding="utf-8").splitlines() if l.strip()]
        t.switches = sum(1 for x in recs if x.get("switched") is True and x.get("applied") is True)
    pace = tdir / "agent" / "pace" / "pace.jsonl"
    if pace.exists():
        t.pace_wait_s = sum(json.loads(l)["waitedMs"] for l in pace.read_text().splitlines() if l.strip()) / 1000
    if GOOGLE_DAILY.search(text):
        t.capped_by.append("google")
    if OR_DAILY.search(text):
        t.capped_by.append("openrouter")
    if exc in ENV_ERRORS:
        t.status = f"environment error ({exc})"
    elif exc:
        t.status = f"error ({exc})"
    elif t.capped_by:
        t.status = f"cut by daily cap ({', '.join(t.capped_by)})"
    elif t.reward is None:
        t.status = "no verifier result"
    else:
        t.status = "passed" if t.reward >= 1 else "failed"
        if t.ended_on_error:
            t.status += f" (last call ended on {t.ended_on_error})"
    return t


def attempt_key(p: Path) -> tuple[int, str]:
    """result.json at <attempt-N>/<job timestamp>/<trial>/: order by N, then by the job folder's timestamp name."""
    m = re.match(r"attempt-(\d+)$", p.parent.parent.parent.name)
    return (int(m.group(1)) if m else 0, p.parent.parent.name)


def all_trials(runs: Path, cfg: str, task: str) -> list[Trial]:
    paths = sorted((runs / cfg / task).glob("attempt-*/*/*/result.json"), key=attempt_key)
    return [read_trial(cfg, task, p.parent) for p in paths]


def pick(runs: Path, cfg: str, task: str) -> Trial:
    read = all_trials(runs, cfg, task)
    usable = [t for t in read if t.usable]
    if usable:
        return usable[-1]
    return read[-1] if read else Trial(cfg, task)


def usd(x: float) -> str:
    return f"${x:.4f}"


def med(xs: list[float]) -> str:
    return f"{statistics.median(xs):.1f}" if xs else "n/a"


def opt(x: object) -> str:
    return "-" if x is None else str(x)


def best_vs_a(rows: dict[tuple[str, str], Trial], tasks: list[str]) -> list[str]:
    """The brief asks RESULTS.md to say plainly where Best did worse than A. Generated from the same rows."""
    both = [t for t in tasks if rows[("A", t)].usable and rows[("Best", t)].usable]
    if not both:
        return [
            "No held-out task has a usable run for both A and Best, so this file cannot show where Best did better "
            "or worse than A on pass rate or cost per task. On every task, Best's result equals A's: "
            f"{sum(1 for t in tasks if rows[('Best', t)].status.startswith('passed'))} passed for Best, "
            f"{sum(1 for t in tasks if rows[('A', t)].status.startswith('passed'))} for A. Best did not do better "
            "than A on any held-out task."
        ]
    out = []
    for t in both:
        a, b = rows[("A", t)], rows[("Best", t)]
        worse = []
        if (b.reward or 0) < (a.reward or 0):
            worse.append("reward")
        if b.ref_usd > a.ref_usd:
            worse.append(f"reference cost ({usd(b.ref_usd)} vs {usd(a.ref_usd)})")
        out.append(f"- {t}: Best worse than A on {', '.join(worse)}." if worse else f"- {t}: Best not worse than A.")
    return out


def render(runs: Path, tasks: list[str]) -> str:
    rows = {(c, t): pick(runs, c, t) for c in CONFIGS for t in tasks}
    out = [
        "# RESULTS (generated by `python -m analysis.results`; do not edit by hand)",
        "",
        f"Source: `{runs.relative_to(ROOT).as_posix()}/<config>/<task>/attempt-*/` (Harbor result.json, agent/pi.txt, "
        "Pi session file, route and pace logs).",
        "Actual spend: **$0** for every run (free tiers). Reference cost = reported tokens x `config/prices.json` prices.",
        "",
        "## Per configuration (usable runs only)",
        "",
        "| Config | Passed | Usable runs | Not usable or not run | Calls | Uncached in | Cached in | Output | Cache hit | "
        "Reference cost: uncached in / cached in / output = total | Cost per passed task | "
        "Median LLM call duration (s) | Wall-clock min | Agent min | Switches |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in CONFIGS:
        use = [x for x in (rows[(c, t)] for t in tasks) if x.usable]
        passed = sum(1 for x in use if x.status.startswith("passed"))
        unc, cr = sum(x.uncached for x in use), sum(x.cache_read for x in use)
        hit = f"{cr / (unc + cr):.1%}" if unc + cr else "n/a"
        total = sum(x.ref_usd for x in use)
        cost = (f"{usd(sum(x.usd_uncached for x in use))} / {usd(sum(x.usd_cached for x in use))} / "
                f"{usd(sum(x.usd_output for x in use))} = {usd(total)}")
        per_pass = usd(total / passed) if passed else "n/a (0 passed)"
        sw = sum(x.switches or 0 for x in use) if c == "Best" else "n/a"
        out.append(
            f"| {c} | {passed}/{len(tasks)} | {len(use)} | {len(tasks) - len(use)} | {sum(x.calls for x in use)} | "
            f"{unc} | {cr} | {sum(x.output for x in use)} | {hit} | {cost} | {per_pass} | "
            f"{med([d for x in use for d in x.call_durations_s])} | {sum(x.wall_min or 0 for x in use):.1f} | "
            f"{sum(x.agent_min or 0 for x in use):.1f} | {sw} |"
        )
    out += [
        "",
        "Definitions: **Passed** = verifier reward 1, out of all 5 held-out tasks (not-run and cut-off runs count as not "
        "passed). **Usable run** = a trial with a verifier result, no environment error, not cut off by a daily cap. "
        "**Cache hit** = cached input / all input tokens. **Cost per passed task** = total reference cost / tasks "
        "passed. **LLM call duration** = from the call's start to the moment Pi stored the finished reply (Pi session "
        "file), successful calls only; it includes any pacing wait (KNOWN_GAPS 35, shown per trial below). "
        "**Wall-clock** = Harbor trial start to end (environment setup, agent and verifier). **Agent min** = the "
        "agent's own run time inside the trial.",
        "",
        "## Where Best did worse than A",
        "",
        *best_vs_a(rows, tasks),
        "",
        "## Per task (the attempt each row uses: latest usable, else latest)",
        "",
        "| Config | Task | Attempt | Status | Reward | Calls (errors) | Calls by model | Reference cost | "
        "Median call (s) | Pacing wait (s) | Wall-clock min | Agent min | Switches |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in CONFIGS:
        for t in tasks:
            x = rows[(c, t)]
            models = ", ".join(f"{k.split('/')[-1]}: {v}" for k, v in x.by_model.items()) or "-"
            out.append(
                f"| {c} | {t} | {x.attempt} | {x.status} | {opt(x.reward)} | {x.calls} ({x.error_calls}) | {models} | "
                f"{usd(x.ref_usd)} | {med(x.call_durations_s)} | {x.pace_wait_s:.0f} | {opt(x.wall_min)} | "
                f"{opt(x.agent_min)} | {opt(x.switches)} |"
            )
    out += [
        "",
        "## All attempts",
        "",
        "Every trial on disk, in attempt order, including runs cut off by a daily cap (none is hidden by the pick rule above).",
        "",
        "| Config | Task | Attempt | Status | Reward | Calls (errors) | Calls by model | Uncached in | Cached in | "
        "Output | Reference cost: uncached / cached / output = total | Median call (s) | Wall-clock min | Agent min | "
        "Switches | Trial |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in CONFIGS:
        for t in tasks:
            for x in all_trials(runs, c, t):
                models = ", ".join(f"{k.split('/')[-1]}: {v}" for k, v in x.by_model.items()) or "-"
                cost = f"{usd(x.usd_uncached)} / {usd(x.usd_cached)} / {usd(x.usd_output)} = {usd(x.ref_usd)}"
                trial = x.path.relative_to(ROOT).as_posix() if x.path else "-"
                out.append(
                    f"| {c} | {t} | {x.attempt} | {x.status} | {opt(x.reward)} | {x.calls} ({x.error_calls}) | "
                    f"{models} | {x.uncached} | {x.cache_read} | {x.output} | {cost} | {med(x.call_durations_s)} | "
                    f"{opt(x.wall_min)} | {opt(x.agent_min)} | {opt(x.switches)} | `{trial}` |"
                )
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> None:
    runs = ROOT / (argv[1] if len(argv) > 1 else "runs")
    out = ROOT / (argv[2] if len(argv) > 2 else "RESULTS.md")
    tasks = held_ids() if runs.name == "runs" else sorted({p.name for c in CONFIGS for p in (runs / c).glob("*")})
    out.write_text(render(runs, tasks), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT).as_posix()} from {runs.relative_to(ROOT).as_posix()} ({len(tasks)} tasks)")


if __name__ == "__main__":
    main(sys.argv)

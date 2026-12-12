"""Generate RESULTS.md from run files. Nothing here is typed by hand: every number comes from runs/<cfg>/<task>/.

Usage: python -m analysis.results [runs-dir] [out-file]     (defaults: runs, RESULTS.md)
Test it on tuning runs with: python -m analysis.results tuning tuning/RESULTS-test.md

Per (config, task) pair the script uses the newest attempt with a usable trial: one that has a result.json, no
environment error and no daily-cap 429. If there is none, it reports the newest trial with its status.

Sources per trial:
- result.json: reward (verifier), timestamps.
- agent/pi.txt: one assistant `message_end` event per LLM call, with provider, model, stopReason and usage
  (input = uncached input, cacheRead, cacheWrite, output) and the call's start time (message.timestamp, ms).
- agent/route/route-decisions.jsonl (Best only): applied model switches.
- agent/pace/pace.jsonl: pacing waits (KNOWN_GAPS 35).
Reference cost = tokens x config/prices.json prices (analysis/prices.py). Actual spend is $0 (free tiers).
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path

from analysis.prices import ROOT, Usage, load_prices, reference_cost_usd

CONFIGS = ("A", "B", "Best")
HELD_RE = re.compile(r"^- `?([A-Za-z0-9_.-]+__[A-Za-z0-9_.-]+)`?\s*$", re.M)
GOOGLE_DAILY = re.compile(r"PerDay[A-Za-z-]*FreeTier|requests per day limit exceeded on Free Tier", re.I)
OR_DAILY = re.compile(r"free-models-per-day", re.I)
ENV_ERRORS = {"EnvironmentStartTimeoutError"}


@dataclass
class Trial:
    cfg: str
    task: str
    path: Path | None = None
    status: str = "not run"
    reward: float | None = None
    calls: int = 0
    error_calls: int = 0
    by_model: dict[str, int] = field(default_factory=dict)
    uncached: int = 0
    cache_read: int = 0
    cache_write: int = 0
    output: int = 0
    ref_usd: float = 0.0
    call_gaps_s: list[float] = field(default_factory=list)
    agent_min: float | None = None
    switches: int | None = None
    pace_wait_s: float = 0.0
    capped_by: list[str] = field(default_factory=list)
    ended_on_error: str | None = None


def held_ids() -> list[str]:
    text = (ROOT / "HELDOUT.md").read_text(encoding="utf-8")
    ids = [m for m in re.findall(r"[A-Za-z0-9-]+__[A-Za-z0-9_.-]+", text)]
    return list(dict.fromkeys(ids))


def read_trial(cfg: str, task: str, tdir: Path) -> Trial:
    prices = load_prices()
    t = Trial(cfg, task, tdir)
    r = json.loads((tdir / "result.json").read_text(encoding="utf-8"))
    exc = (r.get("exception_info") or {}).get("exception_type")
    rewards = (r.get("verifier_result") or {}).get("rewards") or {}
    t.reward = rewards.get("reward")
    ae = r.get("agent_execution") or {}
    if ae.get("started_at") and ae.get("finished_at"):
        from datetime import datetime

        f = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))  # noqa: E731
        t.agent_min = round((f(ae["finished_at"]) - f(ae["started_at"])).total_seconds() / 60, 1)
    text = ""
    pi_txt = tdir / "agent" / "pi.txt"
    starts: list[int] = []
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
                t.ref_usd += reference_cost_usd(prices[key], usage)
            elif usage.uncachedInput or usage.output:
                raise KeyError(f"no price for {key} in config/prices.json ({tdir})")
            if isinstance(m.get("timestamp"), int):
                starts.append(m["timestamp"])
    t.call_gaps_s = [(b - a) / 1000 for a, b in zip(starts, starts[1:])]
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


def pick(runs: Path, cfg: str, task: str) -> Trial:
    trials = sorted((runs / cfg / task).glob("attempt-*/*/*/result.json"), key=lambda p: p.stat().st_mtime)
    read = [read_trial(cfg, task, p.parent) for p in trials]
    usable = [t for t in read if t.status.startswith(("passed", "failed"))]
    if usable:
        return usable[-1]
    return read[-1] if read else Trial(cfg, task)


def fmt_usd(x: float) -> str:
    return f"${x:.4f}"


def render(runs: Path, tasks: list[str]) -> str:
    rows = {(c, t): pick(runs, c, t) for c in CONFIGS for t in tasks}
    out = [
        "# RESULTS (generated by `python -m analysis.results`; do not edit by hand)",
        "",
        f"Source: `{runs.as_posix()}/<config>/<task>/attempt-*/` (Harbor result.json, agent/pi.txt, route and pace logs).",
        "Actual spend: **$0** for every run (free tiers). Reference cost = tokens x `config/prices.json` prices.",
        "",
        "## Per configuration",
        "",
        "| Config | Passed | Usable runs | Not usable or not run | Calls | Uncached in | Cached in | Output | "
        "Cache hit | Reference cost | Median gap between calls (s) | Agent minutes | Switches |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in CONFIGS:
        ts = [rows[(c, t)] for t in tasks]
        use = [x for x in ts if x.status.startswith(("passed", "failed"))]
        passed = sum(1 for x in use if x.status.startswith("passed"))
        unc = sum(x.uncached for x in use)
        cr = sum(x.cache_read for x in use)
        gaps = [g for x in use for g in x.call_gaps_s]
        hit = f"{cr / (unc + cr):.1%}" if unc + cr else "n/a"
        sw = sum(x.switches or 0 for x in use) if c == "Best" else "n/a"
        mins = sum(x.agent_min or 0 for x in use)
        out.append(
            f"| {c} | {passed}/{len(tasks)} | {len(use)} | {len(tasks) - len(use)} | {sum(x.calls for x in use)} | "
            f"{unc} | {cr} | {sum(x.output for x in use)} | {hit} | {fmt_usd(sum(x.ref_usd for x in use))} | "
            f"{statistics.median(gaps):.1f} | {mins:.1f} | {sw} |" if gaps else
            f"| {c} | {passed}/{len(tasks)} | {len(use)} | {len(tasks) - len(use)} | {sum(x.calls for x in use)} | "
            f"{unc} | {cr} | {sum(x.output for x in use)} | {hit} | {fmt_usd(sum(x.ref_usd for x in use))} | "
            f"n/a | {mins:.1f} | {sw} |"
        )
    out += [
        "",
        "Definitions: **Passed** = verifier reward 1 out of all 5 held-out tasks (not-run and cut runs count as not "
        "passed). **Usable run** = a trial with a verifier result, no environment error, not cut by a daily cap. "
        "**Cache hit** = cached input / all input tokens. **Gap between calls** = time between the starts of "
        "consecutive LLM calls; it includes model latency, tool execution and pacing waits (KNOWN_GAPS 35), so it is "
        "an upper bound on model latency, not model latency itself. Totals cover usable runs only.",
        "",
        "## Per task",
        "",
        "| Config | Task | Status | Reward | Calls (errors) | Calls by model | Reference cost | Agent min | "
        "Pacing wait (s) | Switches | Trial |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in CONFIGS:
        for t in tasks:
            x = rows[(c, t)]
            models = ", ".join(f"{k.split('/')[-1]}: {v}" for k, v in x.by_model.items()) or "-"
            trial = x.path.relative_to(ROOT).as_posix() if x.path else "-"
            out.append(
                f"| {c} | {t} | {x.status} | {x.reward if x.reward is not None else '-'} | {x.calls} ({x.error_calls}) | "
                f"{models} | {fmt_usd(x.ref_usd)} | {x.agent_min if x.agent_min is not None else '-'} | "
                f"{x.pace_wait_s:.0f} | {x.switches if x.switches is not None else '-'} | `{trial}` |"
            )
    out += [
        "",
        "## All attempts",
        "",
        "Every trial on disk, oldest first, including runs cut by a daily cap (none is hidden by the pick rule above).",
        "",
        "| Config | Task | Attempt | Status | Reward | Calls (errors) | Calls by model | Uncached in | Cached in | "
        "Output | Reference cost | Agent min | Switches |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in CONFIGS:
        for t in tasks:
            paths = sorted((runs / c / t).glob("attempt-*/*/*/result.json"), key=lambda p: p.stat().st_mtime)
            for p in paths:
                x = read_trial(c, t, p.parent)
                attempt = p.parent.parent.parent.name
                models = ", ".join(f"{k.split('/')[-1]}: {v}" for k, v in x.by_model.items()) or "-"
                out.append(
                    f"| {c} | {t} | {attempt} | {x.status} | {x.reward if x.reward is not None else '-'} | "
                    f"{x.calls} ({x.error_calls}) | {models} | {x.uncached} | {x.cache_read} | {x.output} | "
                    f"{fmt_usd(x.ref_usd)} | {x.agent_min if x.agent_min is not None else '-'} | "
                    f"{x.switches if x.switches is not None else '-'} |"
                )
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> None:
    runs = ROOT / (argv[1] if len(argv) > 1 else "runs")
    out = ROOT / (argv[2] if len(argv) > 2 else "RESULTS.md")
    tasks = held_ids() if runs.name == "runs" else sorted({p.name for c in CONFIGS for p in (runs / c).glob("*")})
    out.write_text(render(runs, tasks), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} from {runs.relative_to(ROOT)} ({len(tasks)} tasks)")


if __name__ == "__main__":
    main(sys.argv)

"""Build traces/ from the Best runs: one JSONL file per Best trial, one line per plugin decision record.

Usage: python -m analysis.build_traces [runs-dir]     (default: runs)

Each line is the record the plugin wrote (agent/route/route-decisions.jsonl: engine inputs = signals, engine
output = advice, policyRule, stayUsd/switchUsd, reported usage) plus `taskOutcome` from Harbor's result.json
(reward and the status analysis/results.py assigns). Records are copied, never edited.
"""

from __future__ import annotations

import json
import sys

from analysis.results import ROOT, read_trial


def main(argv: list[str]) -> None:
    runs = ROOT / (argv[1] if len(argv) > 1 else "runs")
    out_dir = ROOT / "traces"
    out_dir.mkdir(exist_ok=True)
    n = 0
    for res in sorted((runs / "Best").glob("*/attempt-*/*/*/result.json")):
        tdir = res.parent
        trace = tdir / "agent" / "route" / "route-decisions.jsonl"
        if not trace.exists():
            continue
        task, attempt = tdir.parent.parent.parent.name, tdir.parent.parent.name
        t = read_trial("Best", task, tdir)
        outcome = {"reward": t.reward, "status": t.status, "trial": tdir.relative_to(ROOT).as_posix()}
        lines = [l for l in trace.read_text(encoding="utf-8").splitlines() if l.strip()]
        dest = out_dir / f"{task}__{attempt}.jsonl"
        with dest.open("w", encoding="utf-8") as f:
            for l in lines:
                rec = json.loads(l)
                rec["taskOutcome"] = outcome
                f.write(json.dumps(rec) + "\n")
        n += 1
        print(f"wrote {dest.relative_to(ROOT).as_posix()} ({len(lines)} records)")
    print(f"{n} Best trial(s)")


if __name__ == "__main__":
    main(sys.argv)

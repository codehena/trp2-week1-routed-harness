"""Check each PREDICTIONS.md scenario's frozen "It happened if" rule against our run files. Prints evidence.

Usage: python -m analysis.predictions_check [--md]

Scope (PREDICTIONS.md line 4): tuning and held-out runs of the plugin, i.e. runs/ and tuning/. Scenario 3 is
about any trial (A, B or Best), so it reads every result.json in both folders. Smoke runs (experiments/smoke) are
printed as context only and do not decide a verdict.

Rules, as frozen at the interim:
1. A decision record shows a model change within a session, and the next LLM call of that session ends with a
   provider 400 naming a thought signature (stopReason "error").
2. A reported cost (end-of-task receipt or RESULTS.md cell) differs by more than 10% from the same calls priced
   from their reported usage. Here: receipt.json referenceUsd vs the pi.txt usage priced by analysis/prices.py.
3. A per-minute quota 429 while at least two trials ran at the same time (overlapping agent execution).
4. For some call, the decided effort differs from the effort in the request Pi actually sent (same record).
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

from analysis.results import ROOT, read_trial

SCOPES = ("runs", "tuning")
PER_MINUTE = re.compile(r"PerMinute[A-Za-z-]*FreeTier|RequestsPerMinute|TokensPerMinute")


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def trial_dirs(scope: str) -> list[Path]:
    return sorted(p.parent for p in (ROOT / scope).glob("*/*/attempt-*/*/*/result.json"))


def route_records(tdir: Path) -> list[dict]:
    f = tdir / "agent" / "route" / "route-decisions.jsonl"
    if not f.exists():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def sent_effort(rec: dict) -> str | None:
    s = rec.get("sentEffort")
    if isinstance(s, str):
        return s.lower()
    if isinstance(s, dict):
        for k in ("thinkingLevel", "effort", "reasoning_effort"):
            if isinstance(s.get(k), str):
                return s[k].lower()
        r = s.get("reasoning")
        if isinstance(r, dict) and isinstance(r.get("effort"), str):
            return r["effort"].lower()
    return None


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def check() -> dict[int, dict]:
    out: dict[int, dict] = {i: {"happened": False, "evidence": [], "checked": 0} for i in (1, 2, 3, 4)}
    trials = [(s, d) for s in SCOPES for d in trial_dirs(s)]
    best = [(s, d) for s, d in trials if "/Best/" in d.as_posix()]

    # 1 and 4: Best decision records.
    for _, d in best:
        calls = [r for r in route_records(d) if r.get("kind") == "call"]
        for prev, cur in zip(calls, calls[1:]):
            out[1]["checked"] += 1
            if prev.get("ranModel") != cur.get("ranModel") or (prev.get("nextModel") and prev.get("nextModel") != prev.get("ranModel")):
                err = str(cur.get("error") or "")
                if cur.get("stopReason") == "error" and cur.get("httpStatus") == 400 and "signature" in err.lower():
                    out[1]["happened"] = True
                    out[1]["evidence"].append(f"{rel(d)} call {cur.get('call')}")
                else:
                    out[1]["evidence"].append(
                        f"model change before call {cur.get('call')} in {rel(d)}: "
                        f"{prev.get('ranModel')} -> {cur.get('ranModel')}, stopReason {cur.get('stopReason')}")
        for r in calls:
            out[4]["checked"] += 1
            se = sent_effort(r)
            de = str(r.get("decidedEffort") or "").lower() or None
            if se is None or de is None:
                out[4]["evidence"].append(f"{rel(d)} call {r.get('call')}: decided {de}, sent {r.get('sentEffort')} (not comparable)")
            elif se != de:
                out[4]["happened"] = True
                out[4]["evidence"].append(f"{rel(d)} call {r.get('call')}: decided {de}, sent {se}")
        last = calls[-1] if calls else None
        if last and last.get("routerAction", {}).get("kind") == "switch_provider" and last is calls[-1]:
            out[1]["evidence"].append(
                f"router decided {last['routerAction']['kind']} to {last['routerAction'].get('toModel')} after call "
                f"{last.get('call')} in {rel(d)}, but no later call ran, so no model change took effect")

    # 2: receipt vs reported usage.
    for _, d in best:
        rf = d / "agent" / "route" / "receipt.json"
        if not rf.exists():
            out[2]["evidence"].append(f"{rel(d)}: no receipt.json")
            continue
        receipt = json.loads(rf.read_text(encoding="utf-8"))
        rep = receipt["referenceSpendUsd"]
        recomputed = read_trial("Best", d.parent.parent.parent.name, d).ref_usd
        out[2]["checked"] += 1
        diff = abs(rep - recomputed) / recomputed if recomputed else (0.0 if not rep else float("inf"))
        line = f"{rel(d)}: receipt ${rep:.4f}, from usage ${recomputed:.4f}, diff {diff:.1%}"
        out[2]["evidence"].append(line)
        if diff > 0.10:
            out[2]["happened"] = True

    # 3: per-minute 429 with overlapping trials.
    spans = []
    for s, d in trials:
        r = json.loads((d / "result.json").read_text(encoding="utf-8"))
        ae = r.get("agent_execution") or {}
        if ae.get("started_at") and ae.get("finished_at"):
            spans.append((ts(ae["started_at"]), ts(ae["finished_at"]), rel(d)))
    overlaps = [(a[2], b[2]) for i, a in enumerate(spans) for b in spans[i + 1:] if a[0] < b[1] and b[0] < a[1]]
    out[3]["checked"] = len(spans)
    for s, d in trials:
        pi = d / "agent" / "pi.txt"
        if pi.exists() and PER_MINUTE.search(pi.read_text(encoding="utf-8", errors="replace")):
            mine = [o for o in overlaps if rel(d) in o]
            out[3]["evidence"].append(f"per-minute 429 in {rel(d)}; overlapping trials: {len(mine)}")
            if mine:
                out[3]["happened"] = True
    out[3]["evidence"].append(f"{len(spans)} trials with agent timestamps; overlapping pairs: {len(overlaps)}")
    return out


def frozen_p() -> dict[int, float]:
    text = (ROOT / "PREDICTIONS.md").read_text(encoding="utf-8")
    return {int(n): float(v) for n, v in re.findall(r"^\| (\d) \| [^|]+\| ([0-9.]+) \|", text, re.M)}


def main() -> None:
    res = check()
    probs = frozen_p()
    names = {1: "Sessions die after the upgrade", 2: "The savings that weren't",
             3: "Four trials, one quota", 4: "Cheap calls, expensive thinking"}
    for i, r in res.items():
        print(f"## {i}. {names[i]}: happened = {r['happened']} (items checked: {r['checked']})")
        for e in r["evidence"]:
            print(f"- {e}")
        print()
    terms = {i: (probs[i] - (1.0 if res[i]["happened"] else 0.0)) ** 2 for i in res}
    for i in res:
        print(f"scenario {i}: p = {probs[i]}, outcome = {int(res[i]['happened'])}, (p - outcome)^2 = {terms[i]:.4f}")
    print(f"Brier score (mean over {len(terms)} scenarios): {sum(terms.values()) / len(terms):.4f}")


if __name__ == "__main__":
    main()

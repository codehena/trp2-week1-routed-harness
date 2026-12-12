# The Routed Harness: per-call model routing for Pi (TRP2 Week 1)

A Pi plugin that picks the model and reasoning effort for each LLM call. It prices every switch against the warm
prompt cache, explains itself (`/route`, a receipt per task) and can be switched off. It is measured on held-out
SWE-rebench tasks through Harbor. **Result:** inconclusive. Free-tier daily limits cut every held-out run short,
and the recommendation is not to adopt it yet (MEMO.md).

## Read in this order
| File | What it holds |
|---|---|
| MEMO.md | One page for Copperline's VP of Engineering: recommendation first |
| RESULTS.md | A, B and Best on the held-out ids, generated from `runs/` by a script |
| CLAIMS.md | Each claim with its confidence and evidence |
| FAILURES.md | Every plugin failure seen, matched to PREDICTIONS.md scenarios; Brier score |
| KNOWN_GAPS.md | Every known gap (1-46) |
| DESIGN.md | Engines, routing levels, switch-cost model, what a switch loses, compaction |
| POLICY.md | The routing rules in words (`config/policy.json`, version 1.1.0) |
| PREDICTIONS.md, HELDOUT.md | Frozen at the interim / unchanged as shared |
| interim/ | Interim deliverables: Sim Hours world and scenarios, SOURCES.md, ADMISSION.md |

## Layout
- `src/core/`: pure TypeScript functions, no Pi imports. These are the engine, policy, switch pricer, error
  router, prices and pacing, with unit tests in `core.test.ts`.
- `src/extensions/`: the Pi plugins. `router.ts` is the router (config Best), and `pace.ts` spaces requests in
  every config. `switch-experiment.ts` and `usage-log.ts` are for Experiment 1.
- `config/`: `policy.json`, `prices.json` (one price table for TypeScript and Python, with sources and dates) and `pace.json`.
- `harbor_agent/copperline_pi.py`: Harbor agents. `KeyedPi` runs A and B, and `CopperlinePi` runs Best (KeyedPi plus the router).
- `analysis/`: Python scripts.
  - `results.py` builds RESULTS.md.
  - `predictions_check.py` produces the scenario verdicts and the Brier score.
  - `build_traces.py` builds `traces/`.
  - `prices.py` holds the prices and `test_parity.py` the parity test.
- `runs/`: Harbor output of every held-out attempt. `tuning/`: tuning runs on a non-held-out task (Best evidence only).
- `traces/`: one JSONL record per decision in the Best runs, with the task outcome added.
- `experiments/exp1/`: does a mid-run model or effort change apply at the next call (raw logs plus README).
- `scripts/`: test, run and smoke scripts, and the overnight driver (`overnight.py`, log in OVERNIGHT_LOG.md).

## Run it
Requirements: Docker, Git Bash, Python 3.13 (`.venv` for analysis, `.venv-harbor` with Harbor 0.28.0), and a
gitignored `.env` holding `GEMINI_API_KEY` and `OPENROUTER_API_KEY` (free-tier keys; never committed or logged).
Pi only ever runs in a container (`docker/pi/Dockerfile`: Pi 1.8.0, pinned base image).

Build the container image:

```bash
docker build -t trp2-pi:1.8.0 docker/pi
```

Run all tests (TypeScript in the container, then Python):

```bash
bash scripts/test.sh
```

Smoke-test the router on a tiny local task (writes `sandbox/smoke/<name>/.trp2/`, gitignored; the smoke and probe traces cited in the documents are committed copies in `experiments/smoke/` and `experiments/probe/`):

```bash
bash scripts/route-smoke.sh demo
```

Run one config through Harbor, always one trial at a time (`-n 1`):

```bash
bash scripts/harbor-run.sh Best runs-test -i swe-rebench/<task-id>
```

Regenerate the result files from the run files:

```bash
python -m analysis.results
python -m analysis.predictions_check
python -m analysis.build_traces
```

Turn routing off with `ROUTER_OFF=1`, with `"enabled": false` in `config/policy.json`, or by typing `/route off`
in a session.

## Credits: what is mine and what is not
- **Not mine, used as is:**
  - Pi coding agent 1.8.0 (`@earendil-works/pi-coding-agent`).
  - Harbor 0.28.0, including its SWE-rebench dataset and its Pi agent. `harbor_agent/copperline_pi.py`
    subclasses `harbor.agents.installed.pi.Pi`; it does not copy it.
  - The `node:22-slim` image.
  - The Sim Hours authoring skills supplied by the program (gitignored, not redistributed).
  - No third-party code is forked or copied into this repository.
- **Mine:** everything else in `src/`, `config/`, `analysis/`, `harbor_agent/`, `scripts/` and the documents.
  The code was written with Claude Code (Opus 5.5) as a pair. These decisions are mine:
  - the model pool
  - the policy thresholds and floors
  - the probabilities in PREDICTIONS.md
  - the confidence levels in CLAIMS.md
  - the recommendation in MEMO.md
  - the scope cuts (KNOWN_GAPS 25)

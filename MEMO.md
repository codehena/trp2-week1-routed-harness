# MEMO: model routing for Pi sessions

**To:** VP of Engineering, Copperline · **From:** Henok Husen · **Date:** 12 Dec 2026

## Recommendation: do not adopt the router yet
Our runs did not measure whether routing saves money or keeps tasks passing. As built, the router cannot move to the
cheaper model once an agent has gone 6 calls without editing a file. Its fallback to a second provider did not work in the Pi version we
tested. "Not yet" is a statement about the evidence. It does not say that routing cannot pay.

## What routing saved and cost on these tasks
- **Measured: nothing comparable.** We planned to run A (strong model only), B (cheap model only) and Best (the
  router) on 5 held-out SWE-rebench tasks. The setup had to cost $0, so it used free API tiers. Those allow 20
  requests per model per day (Google) and 50 per day (OpenRouter). Only 1 of the 5 tasks ran, and every run on it
  was cut off by these daily limits before finishing. Pass rate: 0 of 5 for every configuration, because no
  run could finish (RESULTS.md).
- **Actual spend: $0.** Reference spend (reported tokens × published prices) of the cut-off runs: router $0.0530
  (18 calls), strong model only $0.0977 (22 calls), cheap model only $0.0768 (58 calls). The runs stopped at
  different points, so these are not savings figures.
- **Saved by routing: $0 on the one router run.** All 18 calls stayed on the strong model, so its cost equals the
  strong-only cost of the same calls (receipt.json).
- **Cost of routing:** it makes no extra LLM calls (the rules engine needs none). Its latency overhead was not measured.

## Why it did not switch (FAILURES.md, KNOWN_GAPS 40, 42)
- The policy counts only a file edit as "progress". An agent that reads code for 6 or more calls before its
  first edit (as on our held-out task) trips a "no progress" rule, and that rule blocks the step-down to the
  cheap model. In our router run, the agent made no edit in 17 calls and never stepped down.
- When Google returned a quota error, the router chose to switch to the second provider, but Pi 1.8.0 had
  already ended the session. This happened in all 3 router runs (2 tuning, 1 held-out).

## What an engineer will see
- One line per task in the agent log: `[route] receipt: 18 calls, 1 switches, actual $0, reference $0.0530`.
  Known bug: it counts a decided switch that never ran (KNOWN_GAPS 41).
- `/route` in a session explains the last decision: model, the rule that fired, and stay-vs-switch cost.
- One JSONL record per LLM call in `traces/`: signals, advice, rule, cost estimates, reported tokens.

## How to turn it off
Set `"enabled": false` in `config/policy.json`; it works in every setup. `/route off` stops switching mid-session but
keeps the current model, which may be the cheap one (KNOWN_GAPS 55).

## What would change this answer
1. Count reading and test runs as progress, then retest on tasks the policy was not tuned on (KNOWN_GAPS 42, 43).
2. Run A, B and the router to completion on paid keys with a spending cap. Use the model Copperline actually
   runs as the strong model: ours was Gemini 3.8 Flash, so even full results would not carry over directly.
3. Recommend adoption only if the router saves money at the same pass rate on those held-out tasks.

Evidence: RESULTS.md, FAILURES.md, CLAIMS.md (confidence per claim), POLICY.md, KNOWN_GAPS.md.

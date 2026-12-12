# CLAIMS (2026-12-12; confidence levels set by Henok, challenged and agreed)

Each claim gives its scope (which runs it rests on), the file behind it and the command that reproduces it.
Held-out evidence is thin: one of five held-out tasks ran, and every held-out run was cut short by a free daily
quota (RESULTS.md, KNOWN_GAPS 38, 39). No claim below reaches beyond the runs named in its scope.

**Confidence scale**
- **High:** the run files show it directly, and rerunning would show it again (the cause is known).
- **Medium:** the run files show it, but the sample is small, or it rests on smoke or tuning runs, not held-out runs.
- **Low:** consistent with the evidence, but the evidence is thin or indirect.

| # | Claim | Scope | Evidence (file, command) | Confidence |
|---|---|---|---|---|
| 1 | These runs cannot tell whether routing pays. No config has a usable held-out run (0 of 5 each), so pass rate, cost per solved task and savings are not measured for A, B or Best. | Held-out | RESULTS.md (`python -m analysis.results`) | **High** |
| 2 | In our runs, the $0 free tiers did not let any SWE-rebench session finish. Google caps each model at 20 requests per day and OpenRouter `:free` at 50 per day. Our held-out attempts used 1 to 58 calls (the 1- and 4-call attempts hit the cap at once) and all ended unfinished on those 429s. Not claimed: that no task could finish under the caps (a task solved in fewer than 20 calls could). | Held-out + tuning | runs/*/…/agent/pi.txt (429 bodies: quotaId, X-RateLimit-Limit); KNOWN_GAPS 36, 38, 39 | **High** |
| 3 | Actual spend was $0 for every run. Reference spend (reported tokens x published prices) of the partial held-out runs: Best $0.0530 (18 calls), A $0.0977 (22 calls, attempt 2), B $0.0768 (58 calls, attempt 1). The runs stopped at different points, so these figures are not comparable as savings. Assumption: the `:free` model is priced at its paid endpoint's published rates (config/prices.json). | Held-out | RESULTS.md, All attempts table; config/prices.json | **High** |
| 4 | The receipt's reference spend equals the spend recomputed from each call's reported usage (0.0% difference on all 3 Best trials). | Held-out + tuning (3 trials) | receipt.json vs pi.txt; `python -m analysis.predictions_check` (scenario 2) | **High** |
| 5 | The plugin sent the reasoning effort it decided on every call (32 of 32 Best call records). All 32 went through Pi's Google adapter; on the OpenRouter path this is shown only in 3 smoke calls. | Held-out + tuning; smoke for OpenRouter | traces/, tuning route-decisions.jsonl; experiments/smoke/s3-newpool; predictions_check (scenario 4) | **Medium** |
| 6 | The error router's provider fallback does not rescue a session in Pi 1.8.0 when Google returns a quota 429. The switch was decided in 3 of 3 Best runs, and no call ran after it. | Held-out + tuning | route-decisions.jsonl (last record); pi-ai/dist/utils/retry.js; FAILURES F1; KNOWN_GAPS 40 | **High** |
| 7a | In the one held-out Best run the policy never stepped down: 18 of 18 calls ran on the strong model, so Best behaved like A. From call 7 the engine advised "step-up: no progress" while already on strong. | Held-out (1 run) | traces/nesquena__hermes-webui-330_interface__attempt-1.jsonl; FAILURES F3; KNOWN_GAPS 38 | **High** |
| 7b | Cause of 7a: the agent made no edit in 17 calls, and the plugin counts progress only as a successful edit or write, so `callsWithoutProgress` reached 6 at call 7; the "no progress" step-up rule is checked before step-down and blocked it from then on (calls 5-6: blocked by a failed tool result). | Held-out (1 run) | trace `signals` (maxEditsToOneFile 0 on every record); src/extensions/router.ts, src/core/engine.ts; KNOWN_GAPS 42 | **Medium** |
| 8 | A model switch set by the plugin applies at the next LLM call, and the switch pricer chose to switch when switching was priced lower. In smoke s3: at call 5, stay $0.002049 vs switch $0.000386, then step-down from Flash to Nemotron, and calls 6 to 8 ran on Nemotron with no error. | Smoke only (1 run) | experiments/smoke/s3-newpool/route-decisions.jsonl | **Medium** |
| 9 | Switching mid-session INTO a Gemini model breaks the session with HTTP 400 "Function call is missing a thought_signature". The policy floor blocks that direction. | Experiment 1 (n = 2) + unit tests | experiments/exp1; KNOWN_GAPS 30; src/core/core.test.ts (floor tests) | **Medium** |
| 10 | The off switch keeps the current model whatever the engine advises. | Unit test only | src/core/core.test.ts "off switch…" (`bash scripts/test.sh`, 13/13 pass) | **Low** |
| 11 | Trials never ran in parallel: 7 trials, 0 overlapping pairs. | Held-out + tuning | result.json timestamps; predictions_check (scenario 3) | **High** |
| 12 | Routing saved $0 on the one held-out Best run: all 18 calls stayed on the strong model, so its reference spend equals the all-on-strong estimate for the same tokens ($0.053014 both). | Held-out (1 run) | runs/Best/…/agent/route/receipt.json (`referenceSpendUsd`, `referenceSpendIfAllOnStrongUsd_estimate`); claim 7a | **High** |

## Weakest claim: 9
Claim 9 is the one most likely to break at its stated confidence. The 400 was seen twice (Experiment 1), and
the floor that blocks it is shown only by unit tests. We never established whether Gemini rejected the thought
signature or Pi dropped it on the switch (KNOWN_GAPS 30). If Pi dropped it, a newer Pi might make the switch
safe and the floor unnecessary. Claim 10 is rated lower, but it is calibrated: at Low it states exactly what a
unit test shows.

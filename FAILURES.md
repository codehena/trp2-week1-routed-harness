# FAILURES (DRAFT for review, 2026-12-12)

Every failure of the plugin seen in our runs (tuning and held-out), each matched to a PREDICTIONS.md scenario
where one fits. Evidence is the run files; the scenario verdicts and the Brier score come from
`python -m analysis.predictions_check`, which applies each scenario's frozen "It happened if" rule to every
trial in `runs/` and `tuning/`. Held-out traces were read only to record what happened, not to tune anything.

## Runs this covers

| Run | Trial | Calls | Reward | How it ended |
|---|---|---|---|---|
| Tuning Best, BerriAI__litellm-14715, attempt 1 | `tuning/Best/BerriAI__litellm-14715/attempt-1/` | 8 (1 error) | 0 | per-minute 429 (Google) |
| Tuning Best, same task, attempt 2 | `tuning/Best/BerriAI__litellm-14715/attempt-2/` | 6 | 0 | daily 429 (Google, 20/day) |
| Held-out Best, nesquena__hermes-webui-330_interface | `runs/Best/.../attempt-1/` | 18 (2 errors) | 0 | daily 429 (Google, 20/day) |
| Held-out A, same task, attempts 1-2 | `runs/A/.../attempt-1/`, `attempt-2/` | 1, 22 | 0, 0 | daily 429 (Google) |
| Held-out B, same task, attempts 1-2 | `runs/B/.../attempt-1/`, `attempt-2/` | 58, 4 | 0, 0 | daily 429 (OpenRouter, 50/day) |

The other 4 held-out tasks were not run on any config (KNOWN_GAPS 38, 39). A and B do not load the routing
plugin (they load only the pacing extension), so failures of the plugin come from the Best runs; A and B are
listed because their runs were cut the same way.

## Failures of the plugin

### F1. The provider switch on a 429 never took effect (3 of 3 Best runs). Scenario: none fits.
- **Seen:** in all three Best trials, the last decision record has `routerAction.kind = "switch_provider"` to the
  OpenRouter model with `applied: true`, and no call follows it (tuning a1 call 8, tuning a2 call 6, held-out
  call 18; `agent/route/route-decisions.jsonl`). Every call in these runs ran on the Google model.
- **Cause:** Pi 1.8.0 classes Google's "quota exceeded" 429 as non-retryable, so the agent turn ends on the
  error. Our switch applies to the next call, which never happens. Verified in Pi's source
  (`pi-ai/dist/utils/retry.js`: Google's message "...check your plan and billing details" matches `"billing"` in `NON_RETRYABLE_PROVIDER_LIMIT_ERROR_PATTERN`, checked first at line 265; excerpt in experiments/pi-source/retry-patterns.txt).
- **Effect:** each Best run ended with reward 0 on the cap instead of continuing on the second provider. The
  tutor rule "413 or repeated 503 / 429 → switch provider" exists in the decision only. KNOWN_GAPS 40.
- **Why no scenario:** the four scenarios are about what a switch breaks (1), cost figures (2), parallel trials
  (3) and effort (4). None predicted that a switch would not happen at all.

### F2. The receipt reports a switch that did not happen (held-out Best). Scenario: none fits.
- **Seen:** `receipt.json` says `"switches": 1`; its own `byModel` shows 18 calls, all on gemini-3.8-flash.
  RESULTS.md, which counts switches from records with `switched` and `applied` true, shows 0.
- **Cause:** router.ts counts a switch when it applies a router action (line 121), before any call uses the new
  model. Follows from F1. KNOWN_GAPS 41.
- **Why not scenario 2:** scenario 2 is about cost figures. The cost on the same receipt matches the recomputed
  cost exactly (below). This is a count, not a cost.

### F3. The policy never stepped down (held-out Best). Scenario: none fits.
- **Seen:** `signals.maxEditsToOneFile` is 0 on all 17 call records: the agent made no edit. The plugin counts
  progress only as a successful edit or write, so `callsWithoutProgress` rose 1, 2, ... 16. Step-down was blocked
  at calls 5-6 by a failed tool result in the last 3, and from call 7 by "step-up: no progress" (6+ calls without
  progress), which the engine checks before step-down. All 18 calls ran on the strong model. The 503 at call 4
  changed no signal. KNOWN_GAPS 42 (corrects gap 38's explanation), 43.
- **Effect:** for this run Best behaved like A (one model throughout), so it shows nothing about savings.
- **Not tuned:** this was seen on a held-out task, so the rules were not changed.

## Other failures in these runs (not the plugin)
- **Daily free-tier caps cut every held-out run** (Google 20 requests/day per model, OpenRouter :free 50/day).
  All 5 held-out trials end on a daily 429; the 4 other tasks were never run. KNOWN_GAPS 36, 38, 39.
- **Per-minute 429 in tuning attempt 1** (`GenerateRequestsPerMinutePerProjectPerModel-FreeTier`), with one
  trial running. Led to the pacing extension (KNOWN_GAPS 35). Not scenario 3: no other trial overlapped it.

## Scenario by scenario (PREDICTIONS.md, frozen 2026-12-10)

| # | Scenario | p | Happened | Evidence (`python -m analysis.predictions_check`) |
|---|---|---|---|---|
| 1 | Sessions die after the upgrade | 0.15 | No | 29 consecutive call pairs in Best traces; no model change took effect, so no call followed one |
| 2 | The savings that weren't | 0.15 | No | receipt vs usage priced from pi.txt: $0.0337 vs $0.0337, $0.0242 vs $0.0242, $0.0530 vs $0.0530 (0.0% each) |
| 3 | Four trials, one quota | 0.10 | No | 7 trials, 0 overlapping pairs; the one per-minute 429 had no other trial running |
| 4 | Cheap calls, expensive thinking | 0.30 | No | 32 call records; decided effort equals sent effort in every one |

Brier score (mean of (p - outcome)^2 over the 4 scenarios): **0.0362**, from the same command.

### Why each predicted failure did not happen
1. **Never tested.** The condition needs a model change followed by a call. Because of F1 and F3, no model change
   took effect in any tuning or held-out run. Its risk is not shown to be gone. (The one switch that did run was a
   smoke test, experiments/smoke/s3-newpool: Flash → Nemotron, 3 calls, no error. Smoke runs do not count toward the score.)
2. **The guard worked.** The receipt and the results script read one price table (`config/prices.json`), and
   both priced the same reported usage. The parity test ran before the freeze.
3. **The plan held.** Harbor ran with `-n 1`, the driver started one run at a time, and on a restart it waited
   for the in-flight harbor.exe to finish. No two trials overlapped.
4. **The risky path was barely used.** In tuning and held-out Best runs every call went to Gemini through Pi's
   Google adapter, which sent `thinkingLevel` equal to the decided effort. The r6 mismatch happened behind the
   OpenAI-compatible adapter. Nemotron is reached through OpenRouter (which Pi adapter it uses is not verified
   here), and no tuning or held-out Best call reached Nemotron (F1).

**Caveat on the score:** the low Brier score is partly due to how short the runs were. Best made 32 calls in
total, and scenarios 1 and 4 got almost no chance to happen. That says little about how well the predictions
were calibrated.

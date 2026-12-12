# Known gaps

Written the moment each gap is found. Newest last.

1. **Usage logger has no automated tests.** `src/extensions/usage-log.ts` was checked only by running real tasks
   (2026-12-08). Found: step 1.
2. **Failed provider calls look like LLM calls.** A 503/429 retry ends as an assistant message with zero usage; the
   loggers record it as a reply. Any call count or median latency must filter `stopReason == "error"`. Found: step 1.
3. **Usage is Pi's normalised numbers.** `input` = Google `promptTokenCount - cachedContentTokenCount`. The
   experiment logger also stores the provider's raw usage object; the step-1 logger does not. Found: step 1.
4. **A crashing extension does not stop Pi.** Pi prints "Extension error" and carries on, so a missing log is
   silent. Found: step 1 BREAK.
5. **A mid-run switch from Gemini 3.1 Flash-Lite to Gemini 4 Hydrogen fails** with HTTP 400 (missing
   thought_signature) and ends the run. Seen once (Experiment 1, r1). Until understood, no Google-to-Google model
   switch is safe mid-session.
6. **Gemini's implicit cache is best-effort.** A cache hit is not guaranteed even with an unchanged prefix a few
   seconds later (Experiment 1, r0). Stay/switch estimates that assume "warm" will sometimes be wrong.
7. **Free-tier limits.** Gemini 3.1 Flash-Lite: 250,000 input tokens/minute per model (seen in a 429). Other free
   limits not yet recorded. Held-out runs may not fit in the time available.
8. **Groq's free plan cannot serve a coding-agent prompt.** `groq/openai/gpt-oss-120b` returned 413 "request too
   large" at ~13k tokens (Experiment 1, r2 and r4). The pool's second provider is not settled.
9. **Experiment 1 is n = 1 per condition.** Every behaviour in `experiments/exp1/README.md` was seen once.
10. **OpenCode Zen free models refuse API use from Pi** (429 FreeUsageLimitError, Experiment 1 r5/r6). Not a usable
    second provider.
11. **A model switch can silently change reasoning effort.** Switching to `opencode/deepseek-v4.1-flash-free` sent
    `reasoning_effort:"high"` though the session was at medium (r6). The router must log the effort actually sent,
    not the effort it asked for.
12. **The interim world and scenarios are checked offline only so far.** `check.py` passes all four. The first
    engine check failed on the world id (`software/...` is not a slug; interim/ADMISSION.md attempt 1); fixed to
    `copperline-routing`. Whether the engine places a slug-only v1 world in the `software` domain is not yet
    confirmed. The world's `description` field was dropped because the bundled checker refuses it.
   Update 2026-12-09: superseded. The world is now a v2 world `software/copperline-routing`, and the engine admitted
   3 of 4 scenarios (interim/ADMISSION.md). The offline `check.py` cannot read v2 worlds.
13. **The plugin-caused scenarios are not modelled on the plugin component.** No catalogued mechanism with a driver
    can target the static `route-plugin` service, so M2 sits on the cost dashboard and M3 on the Google adapter
    (interim/SOURCES.md, "Where the world simplifies").
14. **Gemini prices in the world come from Pi 1.8.0's catalogue**, not yet checked against Google's price sheet.
    CLAUDE.md requires that check before the pricer is frozen.
   Partly checked 2026-12-10 (aistudio.google.com/docs/pricing, read via a fetch tool): Gemini 4 Hydrogen $1.50 input,
   $0.075 cached, $7.50 output per 1M, read verbatim, matching the world. Gemini 3.1 Flash-Lite $0.25 / $0.025 / $1.50
   came only from a summarised part of the page: NOT VERIFIED. Implicit caching: no write charge (caching page).
15. **Harbor concurrency is unverified.** The scenario "Four trials, one quota" assumes Harbor runs several Pi
    trials at once (`--n-concurrent`); neither the feature nor the flag name has been checked in Harbor's docs.
   Update 2026-12-10: we will set concurrency to 1 explicitly (proposed name `n_concurrent_trials`, also unverified)
   and prove with a test run that trials are sequential, before the held-out runs (PREDICTIONS.md s3).
16. **The world's Groq is not our Groq.** The world gives Copperline a Groq plan that serves step-down calls; our own
    free Groq plan returns 413 on coding-agent prompts (gap 8). M4's cause is a hypothesis (interim/SOURCES.md M4).
17. **No decided-vs-sent effort check exists yet.** The decision record must hold both the effort the plugin chose
    and the effort in the request Pi actually sent, per call, so a mismatch (gap 11) is visible in `traces/`.
    Not built. PREDICTIONS.md scenario 4's "it happened" test depends on it. Found: 2026-12-09, interim.
18. **Scenario "Four trials, one quota" is not admitted.** Its fix check `callers_within_rate_limit` still fails
    after the oracle's `limiter-shared` (1.0.2, and 1.0.3 with the quota raised to 200/min). The check takes only
    `component_id`; its formula is not documented. Left out by the user's decision, 2026-12-09.
19. **Pi's own thinking level read "high" at session start despite `--thinking medium`** (r5; experiments/exp1/logs/r5-deepseekfree-baseline.jsonl and experiments/exp1/README.md;
    the OWNERSHIP note O6 is gitignored). Cause not verified (Docker was off; Pi's source not read). Found: 2026-12-09.
20. **A mid-session switch from a non-Gemini model into Gemini is untested.** Policy decided 2026-12-10: block every
    mid-session switch into a Gemini model. One cheap Grok -> Flash-Lite run is planned before the held-out runs.
21. **The admitted scenario switch-kills-session says Pi tries a failing call three times.** In real r1 Pi did not
    retry the 400 (one attempt, then exit). The world's queue models 3 attempts (interim/SOURCES.md, "Where the
    world simplifies" 1). Not changed: the scenario is admitted. Found: 2026-12-10 pre-flight audit.
22. **Google's docs say a mid-session model switch is supported** ("The backend manages compatibility", Interactions
    API page) while our r1 got a 400 on generateContent. The generateContent page has not been read.
23. **The model pool changed after PREDICTIONS.md was frozen.** On 11 Dec the tutors required $0 spend, two
    providers and a 3x price gap on BOTH input and output. The pool is now A = Gemini 4 Hydrogen (Google direct),
    B = Nemotron 3 Ultra (OpenRouter `:free`). PREDICTIONS.md (frozen) still names Grok as the strong model; its
    commitments are remapped: the "Grok -> Flash-Lite" check becomes a Nemotron -> Hydrogen check, and "which adapter
    Grok uses" becomes "which adapter OpenRouter uses". Gaps 8 and 10 no longer affect the pool. Found: 2026-12-11.
24. **The brief and the tutors' rule differ.** The brief asks for "three times as much per token" (most expensive vs
    cheapest) and "cost per passed task at the prices you paid". The tutors' 11 Dec guide is stricter: $0 spend,
    3x on input AND output, and reference spend (tokens x published price) reported next to actual spend ($0). We
    follow the stricter rule and report both. At $0 the brief's "prices you paid" figure is $0 for every config.
    Found: 2026-12-11.
25. **Scope cut by the user (11 Dec, "Lean").** No second engine and no sub-task routing. Compaction is handled
    only as "the cache resets"; no special compaction routing. DESIGN.md must say so. Found: 2026-12-11.
26. **Cache lifetime and Nemotron's cache minimum are assumptions.** `config/prices.json` uses a 300 s cache
    lifetime for both models and a 1,024-token minimum for Nemotron. Neither provider publishes these for our
    routes. The pricer's "warm" is therefore a guess; the trace records the real `cacheRead` next to it.
    Found: 2026-12-11.
27. **The error router is only partly wired into Pi.** `src/core/errorRouter.ts` is unit-tested for 413/429/503,
    but in the plugin: (a) each provider has ONE key slot (Pi reads one env key per provider), so "next key" never
    fires; (b) `after_provider_response` gave no HTTP status for Google in smoke run s1 (`httpStatus: null`), so
    the status is parsed from the error text; (c) whether a `setModel` made after an error applies to Pi's own
    automatic retry is NOT verified (no real 413/429/503 seen yet with the plugin on). Found: 2026-12-11.
28. **Harbor runs 4 trials at once by default.** `harbor run --help` (Harbor 0.28.0) shows `--n-concurrent / -n`,
    default 4. Every run command must pass `-n 1` (PREDICTIONS s3). Gap 15's flag name is now verified;
    sequential running is not yet shown by a run. Found: 2026-12-11.
29. **Harbor's built-in Pi agent cannot load our plugin.** `harbor/agents/installed/pi.py` (0.28.0) passes only
    its own MCP and max-turns extensions. Best needs a small custom agent class (`--agent module:Class`) that
    uploads `src/` and `config/` and adds `--extension`. Not built yet. Found: 2026-12-11.
    Update 2026-12-11: built as `harbor_agent/copperline_pi.py` (CopperlinePi; KeyedPi for A and B, which also
    needed our keys passed into the container). First real Harbor run pending (tuning/t1).
30. **Gap 20 answered: a mid-session switch from Nemotron into Hydrogen fails.** Probe p2 (2026-12-11,
    `experiments/probe/p2-nemotron-to-hydrogen/` (copied from sandbox/ on 2026-12-12)): Nemotron call 1 ok, `setModel` returned true, Hydrogen call 2 got
    HTTP 400 "Function call is missing a thought_signature". Same error as r1 (Flash-Lite -> Hydrogen). n = 2 runs
    across two source models. The policy floor "no mid-session switch into Gemini" stays. The opposite direction
    (Hydrogen -> Nemotron) worked in smoke run s2 (calls 5-10 on Nemotron, no error), n = 1.
31. **With policy 1.0.0, step-up can never happen after a step-down.** The engine advises step-up after 3 failed
    commands, but the only strong model is Gemini and the floor blocks every mid-session switch into Gemini. So
    Best runs Hydrogen for the first calls, then Nemotron to the end of the task; a step-up advice is recorded in
    the trace with `policyRule: floor: ...` and not applied. Accepted by the user 2026-12-11 with the policy.
32. **The cached-input price gap is only 1.25x.** Hydrogen cached input $0.075/1M vs Nemotron $0.06/1M
    (config/prices.json). The 3x rule holds for input (5.0x) and output (6.25x), but a warm Hydrogen prefix costs
    almost the same per token as Nemotron's cache, so most of a step-down's saving comes from output tokens.
33. **Experiment logger blind spot.** `src/extensions/switch-experiment.ts` reads effort from `reasoning_effort` and
    Gemini fields only; OpenRouter requests carry it in `reasoning` (probe p1 payload keys). Probe p1's
    `payloadEffort: null` therefore does NOT mean no effort was sent. The router (`router.ts`) reads `reasoning`
    and logged `{effort: "medium"}` on Nemotron in s2.
34. **First Harbor tuning run never reached the agent.** tuning/t1 (non-held-out task BerriAI__litellm-14715,
    config Best, 2026-12-11 23:22-23:52 UTC+3): `EnvironmentStartTimeoutError: Environment start timed out after
    1800.0 seconds` during `docker compose build`, while pulling the task's base image
    `swerebench/sweb.eval.x86_64.berriai_1776_litellm-14715` (~2.3 GB in build cache at timeout). Zero LLM calls.
    Cause: slow image download on this machine, not the plugin. Mitigation: `--environment-build-timeout-multiplier 4`
    in scripts/harbor-run.sh, and pulling images before a run. Each held-out task needs its own image, so image
    download time is part of every first run and must be in the time estimate.
35. **Gemini free tier: 5 requests per minute, and Pi does not retry it, so every config is now paced.** Tuning
    run 2026-12-12 (non-held-out BerriAI__litellm-14715, Best): call 8 got HTTP 429 "Quota exceeded for metric
    ...generate_content_free_tier_requests, limit: 5 ... per minute". Pi 1.8.0 lists "quota exceeded" as never
    retryable (`pi-ai/dist/utils/retry.js`, NON_RETRYABLE_PROVIDER_LIMIT_ERROR_PATTERN; checked in the trp2-pi:1.8.0
    image), so the run ended after 8 calls with reward 0. Fix, after the first freeze tag and before any held-out
    run: `src/extensions/pace.ts` waits before each request so requests to one provider are at least
    `config/pace.json` apart (google 13 s, openrouter 3.5 s). It is loaded in A, B and Best alike and logs every
    wait to `agent/pace/pace.jsonl`. Consequences: (a) wall-clock includes pacing waits; (b) Pi calls that do not go
    through `before_provider_request` (if any, e.g. compaction) are not paced (not verified); (c) Gemini's free
    DAILY request limit is unknown to us, so A and Best may still stop on a daily cap; (d) the router's
    `latencyMs` may or may not include the wait (checked on the paced tuning run, see OVERNIGHT_LOG.md).
    New freeze tag: `heldout-freeze-2`.
36. **Gemini 4 Hydrogen free tier allows only 20 requests per day per project, and that blocks A and Best.**
    Tuning attempt 2 (2026-12-12, paced) ended on call 6 with HTTP 429, quotaId
    `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, quotaValue 20, retryDelay 28137 s (agent/pi.txt). The
    tutor guide warned that Gemini counts per project, not per key. With one reset left before the deadline (~11:02
    EAT, 12 Dec), the whole remaining Hydrogen budget is about 20 calls. That is fewer than one tuning run used
    (8 + 6 calls, both stopped by 429s, both reward 0). Config A (Hydrogen only) and Best (starts on Hydrogen) on 5
    held-out tasks cannot finish on the free tier. Which runs happen, and whether the pool changes, is the user's
    decision (open as of 03:15 EAT).
37. **Pool changed again on 2026-12-12, before any held-out run: A = Gemini 3.8 Flash, B = Nemotron 3.5 Super VL
    :free.** The user's choice, after gap 36. Google's free models other than Hydrogen are under 3x Nemotron 3 Ultra
    on input (3.8 Flash $0.75 vs $0.30 = 2.5x), so B changed too.
    - A `google/gemini-3.8-flash`: $0.75 in / $0.075 cached / $3.75 out per 1M through 2026 ($1.50/$0.15/$7.50 from
      2027), from https://aistudio.google.com/docs/pricing read 2026-12-12; Pi 1.8.0's catalogue has the same prices.
    - B `openrouter/nvidia/nemotron-3.5-super-vl:free`: reference = paid endpoint, $0.15 in / $0.02 cached / $0.47
      out, from https://openrouter.ai/api/v1/models fetched 2026-12-12.
    - Gaps: input 5.0x, cached input 3.75x, output 7.98x (test "current pool" in src/core/core.test.ts).
    - Free daily limits: NOT published for either model. Google's rate-limits page has no text-model table (points
      to the login-only AI Studio page); OpenRouter :free is ~50 requests/day per the tutor guide. A daily cap may
      still stop runs; any cutoff is logged in OVERNIGHT_LOG.md.
    - Tested at $0 on a toy task only (smoke s3-newpool, 8 calls: 5 Flash, switch, 3 Nemotron, no error, bug fixed).
      The floor "no mid-session switch into Gemini" is kept; we did NOT test Nemotron 3.5 -> Flash (assumed to
      fail like gap 30, since it is the same Gemini thought_signature requirement).
    - Neither new model was used in PREDICTIONS.md, tuning or Experiment 1. Policy thresholds are unchanged (1.1.0
      changes only the models). No held-out tuning on either model. New freeze tag: `heldout-freeze-3`.
38. **Gemini 3.8 Flash's free tier is also 20 requests per day, so A and Best still cannot finish at $0.** First
    held-out run (Best, nesquena__hermes-webui-330_interface, 2026-12-12 08:31-08:52 EAT) ended at call 18 with
    a 429: quotaId `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, quotaValue 20, retryDelay 7659 s
    (agent/pi.txt). With the 5 smoke calls, that is about 20 Flash requests today. Two Gemini models on this key now
    show a 20/day free cap, counted per model. After the ~11:00 EAT reset, about 20 Flash calls remain before the
    deadline, shared by A and Best across 5 tasks. Best and A results will be partial; every pair not run or cut by
    the cap is listed as such in RESULTS.md. Also seen in this run (recorded, NOT tuned on: held-out): the policy
    never stepped down. A 503 at call 4 counted as a failure, and `callsWithoutProgress` then rose every call (16
    by call 17), so the engine advised step-up while already on strong.
39. **OpenRouter's :free daily cap stopped B after 58 calls, and it resets after the deadline.** B on
    nesquena__hermes-webui-330_interface (2026-12-12 08:52-09:03 EAT): 58 Nemotron 3.5 Super calls; the last 5
    are 429 "Rate limit exceeded: free-models-per-day" (X-RateLimit-Limit 50, Remaining 0, Reset 1797120000000 =
    2026-12-13 00:00 UTC = 03:00 EAT, after the 23:00 deadline). Pi retried these 429s (its retry list includes
    "rate limit"), so the 5 error calls are retries, not 5 separate decisions. Reward 0, cut by the cap. This file
    does not explain why 53 calls succeeded under a 50/day limit. B on the other 4 tasks cannot run before the
    deadline. The 429 body says 10 credits unlock 1,000 free requests per day; that is a spend, so it is the
    user's decision under the $0 rule and was not done.
40. **The error router's provider switch never took effect in any measured run.** On a Google 429 the router
    decided `switch_provider` to the OpenRouter model and marked it `applied` (tuning attempt 1 call 8, a
    per-minute 429; tuning attempt 2 call 6 and held-out Best call 18, daily 429s; agent/route/route-decisions.jsonl).
    No call ran after it. Pi 1.8.0 treats Google's "quota exceeded" 429 as non-retryable
    (`NON_RETRYABLE_PROVIDER_LIMIT_ERROR_PATTERN`, pi-ai/dist/utils/retry.js: the message contains "billing", line 18; excerpt in experiments/pi-source/retry-patterns.txt), so the agent
    turn ends on that error, and our switch only applies to a next call that never comes. The 413/429/503 rule
    ("switch provider") is implemented in the decision but does not rescue a session in Pi 1.8.0 when the provider
    error is non-retryable. Found 2026-12-12 while drafting FAILURES.md (`python -m analysis.predictions_check`).
    Not fixed: fixing it means changing the plugin after the freeze (heldout-freeze-3), which would need Best rerun
    on every id, and the free caps make that impossible before the deadline.
41. **The receipt counts a decided switch that never ran.** Held-out Best receipt.json says `"switches": 1`, but
    all 18 calls ran on google/gemini-3.8-flash (same file, byModel). router.ts adds to `totals.switches` when
    it applies a router action (line 121), before any call uses the new model. RESULTS.md counts switches from
    decision records with `switched` and `applied` true, and shows 0 for this run. The two figures disagree; the
    RESULTS.md figure matches the calls. Not fixed, same reason as 40.
42. **Correction to gap 38: the 503 did not cause the missing step-down.** In the held-out Best trace
    (traces/nesquena__hermes-webui-330_interface__attempt-1.jsonl) `signals.maxEditsToOneFile` is 0 on all 17
    call records: the agent made no edit. The plugin counts progress only as a successful `edit` or `write` tool
    result (src/extensions/router.ts, message_end), so `callsWithoutProgress` rose 1, 2, ... 16. Step-down was
    blocked at calls 5-6 by a failed tool result (`failuresInLast3Calls` = 1), and from call 7 by the
    "step-up: no progress" rule, which engine.ts checks before step-down. The 503 at call 4 changes no signal (the
    error branch returns first). Consequence: with these thresholds, a session that explores for 6+ calls without
    editing can never step down. Found 2026-12-12 while writing POLICY.md. Not tuned (held-out).
43. **Code and comment disagree on "progress".** engine.ts says `callsWithoutProgress` counts "calls since the last
    successful edit or passing test"; router.ts resets it only on a successful edit or write. A passing test is not
    detected. POLICY.md describes what the code does. Found 2026-12-12.
44. **Two policy.json fields are not read by the code.** `stepDown.requireNoFailuresInLast` (3): engine.ts uses
    the fixed signal `failuresInLast3Calls === 0`, so the value matches today but changing it does nothing.
    `latencyTargetMsPerCall` (60000): no code reads it. POLICY.md marks both. Found 2026-12-12.
45. **Compaction is not handled in code (corrects gap 25's wording).** Gap 25 says compaction is "handled only as
    the cache resets". No code in `src/` detects a compaction: the pricer's warm/cold guess uses only prefix size
    and the time since the last call, so right after a compaction it would still assume a warm cache and
    underprice staying. No compaction happened in any tuning or held-out run (0 compaction events in the 7 trials'
    agent/pi.txt), so no recorded decision is affected. DESIGN.md describes what a fix would do. Found 2026-12-12.
46. **No minimum tier for sensitive paths.** Requirement 1 of the brief lists "minimum tiers for sensitive work
    (for example, changes under payments/ or auth/)". policy.json and policy.ts have no such rule. With sessions
    starting on strong, the effect is that a step-down could move work under payments/ to the cheap model. Not
    implemented; found 2026-12-12 while drafting DESIGN.md.

# Interim admission log

Each scenario's result from Sim Hours (project card → Upload package (zip) → Check). The engine's
verdict counts; `scripts/interim_pack.py` runs the skill's offline `check.py` first.

## Attempt 1: 2026-12-08, about 22:45 UTC: did not compile (nothing kept)

Bundle: `interim/copperline-routing-bundle.zip` (world 1.0.0 + 4 scenarios), offline check.py clean on
copies without the domain prefix.

Engine output, verbatim:

```
world/software/henokhusen6-copperline-routing: does not compile
- id: schema.string_pattern_mismatch (String should match pattern '^[a-z0-9][a-z0-9._-]{0,99}$')
scenario/henokhusen6-cache-savings-mirage: does not compile
- world: world_compile (1 world issue(s))
scenario/henokhusen6-shared-quota-429: does not compile
- world: world_compile (1 world issue(s))
scenario/henokhusen6-step-down-thinks-high: does not compile
- world: world_compile (1 world issue(s))
scenario/henokhusen6-switch-kills-session: does not compile
- world: world_compile (1 world issue(s))
```

Cause: the world `id` was `software/copperline-routing`. The skill and guide (§10.1) describe ids as
`<domain>/<slug>`, but the v1 world schema's `id` field accepts only a slug. The engine adds the
project's domain and the author's handle itself (it showed `software/henokhusen6-...`). The scenario
failures were only this world issue.

Fix: world `id: copperline-routing`, and each scenario's `world: {id: copperline-routing, version: 1.0.0}`.
Re-packed; offline check clean for all four.

## Attempt 2: 2026-12-09, about 00:00 UTC: check failed (nothing kept)

Bundle: world `id: copperline-routing` (v1, built-in kinds only) + 4 scenarios.

Engine output, verbatim:

```
The check failed. world id 'henokhusen6-copperline-routing' puts it in domain 'data-platforms', but your
assignment grants 'software': set "domain": "software" and the id software/henokhusen6-copperline-routing,
and use at least one software component (component_palette with domain software; units may stay beside
it): a world of units only is a data-platforms (v1) world. A world's domain is the part of its id before
'/'; an id without one is in data-platforms.
```

Cause: a world in any domain other than data-platforms must be a world v2 (`domain`, components with
`use: <ref>@<version>`) with at least one composed component from that domain. The skill says so (SKILL.md,
"SwanScript components"); we had read it as optional. The v1 schema has no `domain` field, which is why
attempt 1's `software/` id failed as a v1 world.

Fix: convert the world to v2 (units `builtin/<kind>@1` for the existing components, plus at least one
published `software` component from the engine's component palette). Needs the palette, which the offline
skill does not ship.

## Attempt 3: 2026-12-08, about 23:50 UTC (02:50 UTC+3): world v2

Change: world converted to v2 (`id: software/copperline-routing`, `domain: software`). The 14 existing
nodes became `builtin/<kind>@1` units with the same ids, so no scenario fault or evidence target moved.
Two published software components added: `gemini-models` and `groq-models`, both
`software/llm-provider@1.0.0`, fed by `google-ai.out` and `groq-api.out`. Scenarios now point at
`world: {id: software/copperline-routing, version: 1.0.0}`.

`world_validate` (MCP, swan), verbatim summary: `ok: true`, `issues: []`, `storable: true`,
composed `[gemini-models, groq-models]`, 14 units,
world_hash `sha256:1002cb2a146038b254d341aa6016e2840c2697dfd3e227e1fa3bba7bbc75fbc5`.

Engine check (`scenario_check`, world + switch-kills-session, files sent as minified JSON):

```
{"error": {"code": "admission_busy", "message": "an admission is already running; try again shortly"}}
```

Not a verdict: the engine did not read the files.
Retried once a few minutes later: the same `admission_busy` reply. Still no verdict.

Offline `check.py` (skill copy) cannot read a world v2: it crashes in `world()` with
`AttributeError: 'str' object has no attribute 'get'`, because v2 connectors are `"component.port"`
strings and the script expects v1 `{component_id, port_id}` objects. Bundle packed with
`interim_pack.py --force`; the engine is the verdict (skill: "the engine is right").

## Attempt 4: 2026-12-09, about 00:40 UTC (03:40 UTC+3): drafts saved, world checks pass

Bundle: `interim/copperline-routing-bundle.zip` (world v2 + 4 scenarios), uploaded by Henok on the Sim
Hours page. First Import & check: parsed all five items as `new item -> 1.0.0`, "Checked: nothing was kept
yet", project checklist "no world yet" (nothing stored; MCP `content_versions` for
`software/henokhusen6-copperline-routing` returned `not_found`). Then **Save drafts** clicked.

Page output after saving, verbatim (screenshot):

```
scenario/henokhusen6-shared-quota-429: new item -> 1.0.0 · sealed sent
scenario/henokhusen6-step-down-thinks-high: new item -> 1.0.0 · sealed sent
scenario/henokhusen6-switch-kills-session: new item -> 1.0.0 · sealed sent
Drafts saved. Check each scenario below to admit it.
Your world: Copperline agent platform (routed Pi) (16 components) · up to 10 scenarios
✓ The world compiles · the newest version compiles
✓ The world is in the target domain · in software
✓ The world has observability (dashboards, traces, logs, metrics, alerts or CI) · observed through cost-dashboard, decision-records
✓ Enough components · 16 of 6 components
✗ Enough admitted scenarios · 0 of 3 admitted
✗ Every admitted scenario's sealed half is complete · no admitted scenario yet
The savings that weren't        not checked   [Check]
Four trials, one quota          not checked   [Check]
Cheap calls, expensive thinking not checked   [Check]
Sessions die after the upgrade  not checked   [Check]
```

(The screenshot starts below the world line and the cache-savings-mirage line; the earlier Import & check
screenshot showed both as `new item -> 1.0.0`.)

State: world draft `software/henokhusen6-copperline-routing` 1.0.0 is the project's world. 4 scenario drafts
saved, none admitted yet. Admission runs per scenario from its **Check** button.

| Scenario | Page title | Compile | Schema + lints | Oracle 5× | No-op, no drift | Baselines fail | Browser = headless | No leak | Admitted |
|---|---|---|---|---|---|---|---|---|---|
| switch-kills-session | Sessions die after the upgrade | | | | | | | | not checked |
| cache-savings-mirage | The savings that weren't | | | | | | | | not checked |
| shared-quota-429 | Four trials, one quota | | | | | | | | not checked |
| step-down-thinks-high | Cheap calls, expensive thinking | | | | | | | | not checked |

## Attempt 5: 2026-12-09, about 00:45 UTC: Check on switch-kills-session timed out

Clicked **Check** on "Sessions die after the upgrade". Page answered `HTTP 504` (gateway timeout); the row
still says `not checked`. MCP `content_versions` right after: scenario `henokhusen6-switch-kills-session`
1.0.0, `state: draft`, hash `sha256:e70ba86d9885f29230c583e09d351bb2b6d4a74058e61cd7c6900d8aaa337b63`.
No admission verdict. Not yet known whether the check kept running on the server.

## Attempt 6: 2026-12-09, about 08:35 UTC: switch-kills-session ADMITTED; three scenarios crash before admission

Page (screenshot): checklist 5 of 6 green; "Enough admitted scenarios · 1 of 3 admitted"; "Every admitted
scenario's sealed half is complete · 1 sealed half complete". Sessions die after the upgrade: `admitted`.
The other three: "Not checked: error.attributeerror. Check again."

MCP `project_status` / `project_scenario_check_status`, verbatim fields:

| Scenario | status | error_code | started -> finished (UTC) | failed_checks | admission |
|---|---|---|---|---|---|
| switch-kills-session | (no newest check) | - | - | - | `admitted`, sealed_complete true |
| step-down-thinks-high | `error` | `error.attributeerror` | 08:35:55.462 -> 08:35:55.541 | `[]` | `not_run` |
| shared-quota-429 | `error` | `error.attributeerror` | 08:35:56.305 -> 08:35:56.353 | `[]` | `not_run` |
| cache-savings-mirage | `error` | `error.attributeerror` | 08:35:57.450 -> 08:35:57.546 | `[]` | `not_run` |

Project: due_at `2026-12-09T20:00:00Z` (23:00 UTC+3), min_admitted 3, submissions_left 2, world hash
`sha256:d9a0fb09391db135907797d14bfb57f3ae822a1fc168736e5951eb41dd067177`.

Reading: each crash took under 0.1 s and no admission check ran, so the error is raised while the run is set
up, not by a failing check. `error.attributeerror` is a Python exception name, not one of the admission
codes (guide §8).

Diff against the admitted scenario (script output, 09 Dec): no generator, beat effect, action effect or
fix-check kind is shared by all three failing scenarios and absent from the admitted one. What differs in
kind: the admitted scenario's fault (`gemini-adapter` / `poison-message`) and fix checks (`store_no_dead`,
`deliveries_complete`) name every component explicitly. Each failing one uses a fault and a fix check that
must find a NEIGHBOUR component in the world graph:
- cache-savings-mirage: `cost-dashboard` / `wrong-join-in-tile`, fix `dashboard_consistent` (the tile's source)
- shared-quota-429: `gemini-adapter` / `rate-limit-per-process`, fix `callers_within_rate_limit` (callers of an API)
- step-down-thinks-high: `groq-adapter` / `renamed-field-read-as-default`, fix `reader_schema_current` (the writer)

HYPOTHESIS, NOT VERIFIED: the engine finds neighbours by reading `world.connectors` as v1 objects
(`{component_id, port_id}`), while our world v2 writes them as `"component.port"` strings. The skill's offline
check.py crashes the same way on our world: `AttributeError: 'str' object has no attribute 'get'` at
`ref_end.get("port_id")` (attempt 3). The engine source is not available to confirm it.

## Test 7a: 2026-12-09 ~08:45 UTC: can a world v2 use v1 connector objects? No.

`world_validate` (writes nothing) on a 4-node probe with connectors as `{component_id, port_id}` objects:
`ok: false`, `storable: false`, issues `schema.type: fails type` at `connectors[0..2].from` and `.to`.
A world v2 must write connectors as `"component.port"` strings, so the world cannot work around the crash.

## Attempt 7: 2026-12-09 ~08:46 UTC: shared-quota-429 1.0.1 (fix check swapped)

Change (sealed.yaml only, plus version 1.0.0 -> 1.0.1): fix check `callers_within_rate_limit(google-ai)` replaced
by `store_fresh(component_id: gemini-calls, max_age_min: 30)`. Fault, oracle, milestones unchanged. Purpose:
test the attempt-6 hypothesis (a check that looks up neighbours crashes; one that names its component does not).

MCP `project_save_package` (world + this scenario as one zip): dry run clean, then saved. World `unchanged`
(sha256:d9a0fb09...); scenario `new_version` 1.0.1, sha256:d5d731dc35498d5f553011f51ab426ff0f5b46b81a475a515277ced5d133fcdf.
Warning (not blocking): `persona_few_facts`: joseph has 1 fact, wants 2.
`project_scenario_check`: job ef23e736-baa2-4c40-9780-017811b72820, queued at position 6, eta 427 s.
Result: pending. At 09:02 UTC still queued (position moved 6 -> 9 -> 13 -> 12, eta 427 -> 949 -> 793 s).

## Attempt 8: 2026-12-09 ~09:02 UTC: step-down-thinks-high 1.0.1 (fix check swapped), queued in parallel

Change (sealed.yaml + version 1.0.1): `reader_schema_current(groq-adapter, min_version 3)` replaced by
`fields_read_correctly(component_id: groq-adapter, since_min: 760)`; 760 = 10 sim min after the page (750).
Saved (`new_version` 1.0.1, sha256:e8e08cee8ce0629c252f6567f87486b93a9165660f2271f25a9d00fe518d3195; warning
`persona_few_facts`: lena has 1 fact). Check job 3a224e38-bcab-44c1-8550-e36205faec4d, queued position 34, eta 2135 s.
Risk: fields_read_correctly also compares with the writer's version, so it may hit the same lookup.
Result: pending.

## 2026-12-09 ~12:50 UTC+3: tutor answer, attempt-6 hypothesis WITHDRAWN

Tutor (Slack): the `error.attributeerror` crashes "came from a short platform issue and it has since been
resolved, so there is no need to change your fix checks." Pressing Check again on the same version reuses its
existing check (no extra queue entry).

So the attempt-6 hypothesis (neighbour lookups crash on v2 connector strings) was wrong: the crash was a
platform fault, not our content. The fix-check swaps in shared-quota-429 1.0.1 and step-down-thinks-high 1.0.1
were not needed. They stay queued as they are (their checks are valid kinds); if either fails a real admission
check, revert that scenario to its original fix check as 1.0.2.

Page after refresh (screenshot), all three re-checks queued:
- The savings that weren't (cache-savings-mirage 1.0.0): Queued (#83, ~59 min)
- Four trials, one quota (shared-quota-429 1.0.1): Queued (#98, ~69 min)
- Cheap calls, expensive thinking (step-down-thinks-high 1.0.1): Queued (#106, ~75 min)
- Sessions die after the upgrade: admitted

## Attempt 9: 2026-12-09 ~14:10 UTC: 2 of 3 admitted; the 1.0.1 swaps failed; reverted as 1.0.2

Page (screenshot): checklist "2 of 3 admitted", "2 sealed halves complete".
- The savings that weren't (cache-savings-mirage 1.0.0, ORIGINAL fix check `dashboard_consistent`): admitted.
- Four trials, one quota (shared-quota-429 1.0.1): admission failed. Verbatim: "The answer key solves it: the fix
  checks already pass when the solver is paged (fix check 1 (store_fresh) passes): inject the fault before the
  page, or make the check read what the fault breaks `symptom_not_observed`"
- Cheap calls, expensive thinking (step-down-thinks-high 1.0.1): admission failed, same reason with
  "fix check 1 (fields_read_correctly) passes", `symptom_not_observed`.

Lesson: the replacement checks did not read what each fault breaks, so they were already true before the fix.
The original checks did (and cache-savings-mirage passed with its original, unchanged one).

Action: both sealed.yaml restored from commit 7d274b4 (original fix checks `callers_within_rate_limit(google-ai)`
and `reader_schema_current(groq-adapter, min_version 3)`), version -> 1.0.2. Saved one scenario per zip
(a combined zip was refused once as `bundle_entry_unreadable`, most likely a transcription error in my upload).
- shared-quota-429 1.0.2 sha256:1fc3ed12eb01ac4817e5315d0d098d07a36875e1a0858be9d6985d406ed8061d,
  check job deabbb76-6b37-43dd-90c6-70506f80b627, queued position 38, eta 690 s.
- step-down-thinks-high 1.0.2 sha256:4df7ba58943e4ea7af4b37e1b27885c0aa089c8692662bc7119503265654fa37,
  check job ffcf954a-73b3-4626-b436-40402ee824ea, queued position 79, eta 1415 s.

Results (MCP `project_scenario_check_status` / `project_status`, ~15:05 UTC = 18:05 UTC+3):
- step-down-thinks-high 1.0.2: `passed`, `admitted: true` (report 01a25b51-a7e3-74b4-9f4f-8ab8bf859a51).
- shared-quota-429 1.0.2: `failed`. failed_checks [oracle_5x, noop_no_drift, baselines_fail, browser_headless_match,
  leakage]; reason verbatim: `oracle_did_not_repair`: "the fix checks still fail after the oracle run (fix check 1
  (callers_within_rate_limit) fails): give the oracle the action that repairs it, or let the check pass once
  repaired (e.g. window_min)" (report 01a25b4b-bcbf-703f-9de6-64ac747fb625).
- Project: checklist all green, "3 of 3 admitted", "3 sealed halves complete", `can_submit: true`,
  submissions_left 2, due 2026-12-09T20:00:00Z.

Admitted set: switch-kills-session 1.0.0, cache-savings-mirage 1.0.0, step-down-thinks-high 1.0.2.
NOT admitted: shared-quota-429 (the oracle's limiter-shared action does not make callers_within_rate_limit pass).

## Submitted: 2026-12-09 15:14:24 UTC (18:14 UTC+3), attempt 1 of 2, not late

MCP `project_submit`: submission id 81e52eda-636f-48f8-8d55-3b4d9cc82517, `late: false`, checklist all green.
World software/henokhusen6-copperline-routing sha256:d9a0fb09391db135907797d14bfb57f3ae822a1fc168736e5951eb41dd067177.
Snapshot: cache-savings-mirage (admitted), step-down-thinks-high 1.0.2 (admitted), switch-kills-session (admitted),
shared-quota-429 1.0.2 (included, admitted: false). One submission left.

## Graded: attempt 1, Grade 60/100 (final, AI grader). Read from the user's screenshot of the project page, 9 Dec evening

- Realism (58% weight): 60. Sealed half (42%): 60. Each admitted scenario scored realism 60 and sealed_half 60.
  shared-quota-429: "not admitted: scores 0 and does not count".
- Grader's reasons, in summary:
  - Realism: plausible and coherent, but the cited sources do not confirm the specifics (Gemini cache billing,
    provider API behaviour, Pi routing design, the 503 pattern). "Realistic in the main with unverified specifics."
  - Sealed half: milestones, a decoy and an unsafe move are present, but trails are short or linear, fixes are a
    single step, and there are no player-play signals showing the temptation or decoy actually worked.
  - One per-scenario summary (switch-kills-session) was shown as "redacted: references the answer key".
- Tutor announcement (Slack, pasted by the user): the submission deadline is extended to Thu 10 Dec 23:00 EAT (UTC+3).
  No need to play against the baseline agent or submit GitHub links.

## Attempt 2 prep: public-half realism edits, 2026-12-09 ~17:35 UTC (20:35 UTC+3)

Why: the grade said realism was "unverified" because the grader saw no sources (SOURCES.md is not passed to it;
`research_source_create` is not on this connection), and `project_status` shows `player.agent: null`, so no play
signals can exist. `can_submit` was false with `unchanged_since: 1`.
Changes, public halves only (sealed halves unchanged):
- All three admitted scenarios: new evidence `ev-kb-provider-notes` (platform-kb, static.lines) with dated provider-doc
  links and values from our own Experiment 1 logs (checked against experiments/exp1/logs on 2026-12-09).
- switch-kills-session 1.0.1: `/route` attempts show `400 INVALID_ARGUMENT`; Amara's second death moved to 11:05,
  inside the 10:50-11:15 503 window (the decoy now overlaps one death); Joseph gets fact f-302 (keys, per-project limits).
- step-down-thinks-high 1.0.3: `/route` calls 20-21 show latency and reasoning tokens (consistent with the receipt).
- cache-savings-mirage 1.0.1: citations only.
Saved (MCP project_save_package, dry_run false):
- switch-kills-session 1.0.1 sha256:bea2a068de41b9bb84bf224e8cb84346bd39602fa09c081f43602b4cde41f786, check job 8cc70052-60e5-4256-af39-b8ff969d336f
- step-down-thinks-high 1.0.3 sha256:d7a2a3f8734ce6d840497655ef1c6d50aa2ff6f193ff4e62c23b33b378eae785, check job 92a3a3d2-3aad-41e4-899d-12c904219841
- cache-savings-mirage 1.0.1 sha256:5e40c967c0b1a64210d861bed790c489ee463d40150fa411590f5648637cad2a, check job ab52b8a3-7c79-44e5-ab3d-f5ea17732fb5
Found while doing this: r5's log shows Pi's own thinking level read "high" at session start despite `--thinking medium`
(notes/OWNERSHIP.md O6). README and SOURCES M4 corrected.

## Attempt-2 prep results, and shared-quota-429 1.0.3 (2026-12-09 ~19:33 UTC)
Re-checks of the realism edits: all `passed`, `admitted: true`:
- switch-kills-session 1.0.1 (job 8cc70052, report 01a25be2-04d9-714c-a731-5a9c11d8f980)
- step-down-thinks-high 1.0.3 (job 92a3a3d2, report 01a25be4-cb79-71d4-a2c8-2a88319bb04f)
- cache-savings-mirage 1.0.1 (job ab52b8a3, report 01a25be4-ca8f-7325-92fc-05cc8b78ebfd)

shared-quota-429 1.0.3. The 1.0.2 failure advice suggested `window_min`. A dry run refused it:
"chk-limit: Extra inputs are not permitted" (path answer_key.fix_checks[0].params.window_min). The skill's
catalog.json says `callers_within_rate_limit` takes only `component_id`, and 04-grading.md:142 defines it as a
STATE check: "the running callers' maximum call rate together is within the API's rate limit".

Hypothesis (not verified until the check runs): with quota 40/min, one adapter process at batch_per_min 120 is
already over the limit, so `limiter-shared` (4 x 120 down to one shared 120) could never pass.
Change: quota beat `b-quota` per_min 40 -> 200. Faulted: 4 x 120 = 480 > 200, so it fails. After the fix: 120 <= 200,
so it passes. Before the 10:00 scale-up, 1 x 120 is within the limit, so the world is healthy. The fix check is unchanged.
Saved sha256:a3dae16c6657f8e33988cd34616de541ef496cb2492085331764a1dedfc97013. Check job
22a2199b-a5d7-47e2-8767-83fe11057fc0 queued.
- Result: `failed` (report 01a25c4c-9a4a-7038-8ccd-38b64b30adbe), failed_checks [oracle_5x, noop_no_drift,
  baselines_fail, browser_headless_match, leakage]. Same reason as 1.0.2: "fix check 1 (callers_within_rate_limit)
  fails" after the oracle. The hypothesis was wrong: at 200/min, the shared limiter still does not bring the check's
  rate within the limit. The `window_min` hint is the engine's generic advice text. This check takes no such param.
  The check's exact formula is not known (not in the skill's docs).
- Decision (user, 2026-12-09 ~19:40 UTC): shared-quota-429 stays NOT admitted (1.0.3 saved, failed). Interim counts 3 admitted.

## cache-savings-mirage 1.0.2: tile definition evidence (2026-12-10 ~11:58 UTC)
Attempt-1 grader point not yet addressed: "the dashboard contents and query details are not provided". Public half only:
new static evidence `ev-tile-spec` ("Spend tile definition (dashboards repo)") lists the dashboard's tiles, the refresh,
and the rev 0.2 query text, and points to the live tile view for rev 0.3. The diagnostic evidence (ev-tile-query,
ev-dash-hourly) is unchanged, and sealed.yaml is unchanged (empty git diff). Saved
sha256:760498f01f12bc8bf4a3d2c8461952dc39c92c476292828bdc7ac354c28e4f05; check job dd08e021-8a29-43da-9e25-e2319376f132.
- Result: `passed`, `admitted: true` (report 01a25fd4-83e7-7752-8cd0-3e5642f6a54d, finished 12:01:32 UTC).

## Submitted: attempt 2 of 2 (2026-12-10 12:02:26 UTC = 15:02 UTC+3, not late)
Submission id 5c8203e7-b1e0-4604-8c78-f98a7d9dbdee. Snapshot hashes: cache-savings-mirage sha256:760498f0... (admitted),
step-down-thinks-high sha256:d7a2a3f8... (admitted), switch-kills-session sha256:bea2a068... (admitted),
shared-quota-429 sha256:a3dae16c... (not admitted). World sha256:d9a0fb09.... No submissions left. Grade pending.

# POLICY: how the Copperline router picks a model (version 1.1.0)

The policy file is `config/policy.json`. This page says in words what each rule does and where the code
does it. The thresholds and floors were set by Henok on 2026-12-11. Version 1.1.0 (2026-12-12) changed only the two
models (KNOWN_GAPS 36, 37). Frozen at git tag `heldout-freeze-3` for the held-out runs.

## The two models
| Tier | Model | Reference price per 1M tokens (input / cached input / output) | Free daily limit seen |
|---|---|---|---|
| strong (config A) | `google/gemini-3.8-flash` | $0.75 / $0.075 / $3.75 | 20 requests per model per day (429 body, KNOWN_GAPS 38) |
| cheap (config B) | `openrouter/nvidia/nemotron-3.5-super-vl:free` | $0.15 / $0.02 / $0.47 (paid endpoint of the same model) | 50 requests per day (429 headers, KNOWN_GAPS 39) |

Price gap: 5.0x on input, 3.75x on cached input, 7.98x on output. Actual spend is $0, because both run on free tiers.
Sources and dates are in `config/prices.json`. Former pool (until 2026-12-12): Gemini 4 Hydrogen and Nemotron 3
Ultra `:free`, dropped because Hydrogen's free tier allows 20 requests per day.

## What happens on every LLM call
1. **Start.** Every session starts on the **strong** model at **medium** effort (`startTier`, `effort`).
2. **Read signals** from the session so far (router.ts): failed commands in the last 5 tool results, failed tool
   results in the last 3, the most edits to one file, and calls since the last successful edit or write
   ("progress").
3. **Engine advises** (engine.ts, rules only, no LLM). The first rule that matches wins:

   | Order | Rule | When | Advice |
   |---|---|---|---|
   | 1 | step-up: failed commands | 3 or more of the last 5 tool results failed | strong |
   | 2 | step-up: repeated edits | 3+ edit attempts on one file (failed attempts count) | strong |
   | 3 | step-up: no progress | 6+ calls with no successful edit or write | strong |
   | 4 | step-down: steady progress | on strong, past call 4, no failed tool result in the last 3 | cheap |
   | 5 | stay | nothing above matched | current tier |

   Effort is **medium** on both tiers. The engine never changes effort. Rule 2's code also requires "no progress
   since", but that is always true when the engine runs, so 3 edit attempts on one file is enough (KNOWN_GAPS 51).
4. **Price the switch** (pricer.ts), only when the advice differs from the current tier. Staying costs the
   conversation so far at the cached price, if the cache is warm (gap under 300 s and prefix over the model's
   minimum). Switching costs the whole conversation at the new model's uncached price, plus the expected output on
   each model. Both numbers go into the trace (`stayUsd`, `switchUsd`). The prefix is the last call's input and
   output; tool results added since are not priced (KNOWN_GAPS 50).
5. **Policy decides, floors last** (policy.ts). It checks these in order; the first that applies keeps the
   current model:

   | Order | Rule | Effect |
   |---|---|---|
   | 1 | Off switch | Routing disabled: keep the current model, whatever the engine says |
   | 2 | Allowed models | Only the two models above can be chosen |
   | 3 | Cost ceiling | No step-up once the task's reference spend reaches **$2.00** |
   | 4 | **Floor: no mid-session switch INTO Gemini** | After call 1, never switch to a Gemini model (Experiment 1 and gap 30: HTTP 400 "missing thought_signature") |
   | 5 | Pricer floor | No step-down if switching costs more than staying (`minStepDownSavingUsd` = $0.00) |

   Otherwise the engine's advice goes through. Rule 4 means a step-down to the cheap model is **one-way**: once on
   Nemotron, the session stays there.
6. **Apply and record.** The plugin sets the model and effort for the **next** call and writes one JSONL
   record: signals, advice, the rule that fired, stay and switch estimates, reported usage, actual $0 and reference
   spend (`traces/`).

## When a call fails (errorRouter.ts)
| Error | Rule | In practice (Pi 1.8.0, one key per provider) |
|---|---|---|
| 429 | next key; with no unused key, switch provider | We have one key per provider, so this always means switch provider (KNOWN_GAPS 27) |
| 503 | retry with backoff (2 s, doubling, max 60 s); after 2 in a row, other key, then other provider | Pi retries 503 itself; the plugin records the decision |
| 413 | switch provider at once | Not seen in our runs |
| other | give up; do not hide errors we do not understand | |

These switches are not priced and do not go through the policy checks above; only the Gemini floor is checked
(KNOWN_GAPS 49). The switch target is the other tier's model, unless the Gemini floor forbids it. From Nemotron the fallback
would be Gemini, so the router gives up. **Known limit (KNOWN_GAPS 40):** Pi 1.8.0 ends the session on Google's
quota 429, so in all 3 Best runs the decided switch to Nemotron never ran. Every switch decision is logged with
the key slot number, never the key.

## Pacing (all configs, config/pace.json)
Requests to one provider are spaced at least **13 s** apart for Google (5 per minute on the free tier) and
**3.5 s** for OpenRouter (about 20 per minute). This is a separate extension (`src/extensions/pace.ts`), loaded
in A, B and Best alike, so it does not favour Best (KNOWN_GAPS 35).

## Off switch
- `"enabled": false` in `config/policy.json`: works everywhere, including Harbor runs (config/ is uploaded).
  Sessions then start on whatever model Pi was given and stay on it.
- `ROUTER_OFF=1`: works only where Pi sees the variable (a local run); Harbor does not pass it into the container.
- `/route off` (and `/route on`) during a session: stops further switches but **keeps the current model**, which
  may be the cheap one. It does not return Pi to config A's model, as requirement 7 asks (KNOWN_GAPS 55).

With routing off, call records are still written, but no `session_start` record. `/route` alone explains the last
decision only; it was not run in any committed run.

## Fields in policy.json that the code does not use (KNOWN_GAPS 44)
- `stepDown.requireNoFailuresInLast` (3): the engine uses a fixed "last 3" signal. The value matches, but
  editing it changes nothing.
- `latencyTargetMsPerCall` (60000): not read by any code.

## Required by the brief but not in this policy
- **Minimum tier for sensitive paths** (for example `payments/`, `auth/`): no such rule. A step-down could move
  such work to the cheap model (KNOWN_GAPS 46).
- **Latency target:** present in the file, not used (above).

## What this policy got wrong in our runs (not tuned: held-out; FAILURES.md)
"Progress" means only a successful edit or write. A session that explores for 6 or more calls before its first
edit trips "step-up: no progress", and that rule is checked before step-down. In the one held-out Best run the
agent made no edit in 17 calls, so the policy never stepped down (KNOWN_GAPS 42, 43).

## Changing the policy
Edit `config/policy.json`, bump `version`, run `bash scripts/test.sh` (the floor tests check both directions), and
re-tag before any measured run. Change it only when held-out evidence says the new version is better.

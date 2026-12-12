# DESIGN: the Copperline router (Pi plugin, policy 1.1.0)

## Shape
```
Pi session ─ message_end ─> signals ─> engine (advice) ─> switch pricer ─> policy (floors last) ─> setModel / setThinkingLevel
                                                                                                    └> one JSONL record (traces/)
provider error ─> error router (413/429/503) ─> switch provider / retry / give up ─> JSONL record
```
`src/core/` holds pure functions with no Pi imports, unit-tested offline (`bash scripts/test.sh`, 13 tests).
`src/extensions/router.ts` is the only file that talks to Pi. `src/extensions/pace.ts` spaces requests per
provider in every config (A, B, Best), so pacing does not favour Best.

## Engines and their shared interface
An engine is a function `(Signals, Thresholds) -> Advice`. `Advice` = `{ tier, effort, confidence, rule }`
(`src/core/engine.ts`). The policy reads only `Advice`, so an engine cannot set a model, skip a floor or see the
task text. router.ts calls the engine on one line, so swapping engines changes no policy code.
- **Engine 1 (built): rules, no LLM.** The first matching rule wins: step up on failed commands, repeated edits or
  no progress; step down after call 4 with no recent failures; else stay. Thresholds live in `config/policy.json`.
- **Engine 2: not built.** The user cut it on 11 Dec ("Lean" scope, KNOWN_GAPS 25). A second engine would
  implement the same signature. The requirement for two engines is not met.

## Levels of routing and the context each receives
- **Level 1, between LLM calls in one session (built).** The next call gets Pi's full history unchanged: the plugin
  never rewrites requests. Cost of a switch: the new model reads the whole prefix uncached (next section).
- **Level 2, sub-tasks in a fresh context with a written spec: not built** (KNOWN_GAPS 25). It would cost only the
  spec's tokens, without the history, and would avoid every switch loss below, because no thinking or tool
  history crosses models.

## Switch-cost model (`src/core/pricer.ts`)
Before a change of model that the engine advises, the plugin estimates the **next call** both ways and logs both
(`stayUsd`, `switchUsd`). Switches made by the error router are **not** priced and skip the policy (KNOWN_GAPS 49).
- **Stay:** if the cache is warm (prefix ≥ the model's minimum cache size, and time since the last call < cache
  lifetime), prefix × cached price + new tokens × input price. If cold, everything at the input price. In the
  plugin the prefix is the last call's input + output, and new tokens are passed as 0, so tool results added since
  the last call are not priced (KNOWN_GAPS 50).
- **Switch:** the new model has never seen this prefix: (prefix + new) × (input price + cache-write premium).
- **Both:** + expected output (median of the last 5 calls' output) × that model's output price.
- After the call, the record holds the provider-reported uncached, cached and output tokens, so each estimate
  can be checked against it.

**Worked example (smoke run s3, call 5; experiments/smoke/s3-newpool/route-decisions.jsonl).** Prefix
2,312 tokens on Flash, below Flash's 4,096-token cache minimum, so stay is cold: 2,312 × $0.75/M + 84 × $3.75/M =
**$0.00205**. Switch to Nemotron: 2,312 × $0.15/M + 84 × $0.47/M = **$0.00039**. The policy switched. Call 6 on
Nemotron reported 2,184 uncached and 70 output tokens, priced **$0.00036**, 7% under the switch estimate.

**When a switch pays (Flash → Nemotron, one call ahead).** If Flash's cache is cold, switching is always cheaper:
Nemotron costs less per token on every line. If it is warm, staying costs $0.075/M on the prefix vs $0.15/M after
a switch, and switching saves $3.28/M on output. So a switch pays when expected output > prefix ÷ 44. Warm needs
a prefix of at least 4,096 tokens, so with a warm cache a switch pays only if the next reply is expected to exceed
about 94 output tokens (at 4,096) or about 390 (at ~17,000, the held-out prefix at call 17). Held-out replies
were far shorter (1,035 output tokens over 18 calls), so there staying warm wins on the next call. **Limit:** the pricer looks one call ahead. It ignores that
Nemotron's cache warms after the switch and that a cheaper model may then win on every later call. Cache minimum
and lifetime are assumptions (KNOWN_GAPS 26), and Gemini's cache missed on about 1 in 3 warm prefixes in
Experiment 1.

## What each switch loses
- **The prompt cache.** The new provider starts cold: the first call after a switch pays full input price.
- **Thinking.** Pi drops the previous model's thinking blocks after a switch: in Experiment 1 r1 the request after the switch shrank 270 bytes and its prefix hash changed (experiments/exp1/logs/r1-flashlite-to-hydrogen.jsonl). Which part of Pi strips them is not verified.
- **Gemini's thought signatures.** Switching INTO Gemini mid-session ended the run with HTTP 400 "missing
  thought_signature" (Experiment 1 r1; gap 30). Hence the policy floor: no mid-session switch into Gemini, so a
  step-down to Nemotron is one-way.
- **Effort format.** Google receives `thinkingLevel`, OpenRouter `effort`. The record logs the decided and the sent
  effort side by side. All 32 Best calls matched (CLAIMS 5).

## Compaction
Pi compacts (summarises) old history when the context gets full. That changes the prefix, so the next call is a
cache miss whatever the timer says. **This is not handled in code** (KNOWN_GAPS 45): the pricer would still
assume a warm cache after a compaction. The fix is to mark the cache cold on Pi's compaction event, so the next
stay estimate is priced at full input. No compaction happened in any tuning or held-out run, so no recorded
decision is affected.

## Does a model change take effect at the next LLM call? Yes.
- **How tested (Experiment 1, experiments/exp1/README.md):** `src/extensions/switch-experiment.ts` calls
  `pi.setModel` / `pi.setThinkingLevel` in `message_end` after reply 3, and logs every outgoing request's model
  and effort in `before_provider_request`. In r1, r2 and r6 the very next request went to the new model; in r3
  the next request carried the new effort. n = 1 per run.
- **In the plugin:** smoke s3: switch decided after call 5, and call 6 ran on Nemotron (`ranModel`).
- **Not covered:** a switch decided after an error. Pi 1.8.0 ends the session on Google's quota 429 before any
  next call (KNOWN_GAPS 40).

## Error routing (`src/core/errorRouter.ts`)
429: next key, otherwise the other provider. 503: retry with backoff, then another key, then the other provider. 413: the
other provider at once. Anything else: give up. Logs name a key slot, never a key. One key per provider, so
"next key" never fires (KNOWN_GAPS 27). These switches are not priced and do not pass through `applyPolicy`;
only the Gemini floor is checked inline (KNOWN_GAPS 49).

## Explanation and off switch
`/route` explains the last decision (model, rule, stay vs switch). A receipt per task gives actual $0 and the
reference spend (no cache hit rate: KNOWN_GAPS 52). Off switch and its limits: POLICY.md, KNOWN_GAPS 55.

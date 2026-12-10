# Interim sources: where each mechanism comes from

Aliases in **bold** are the brief's references (week1_brief.txt, REFERENCES). Pages marked "read"
were opened on the date shown; nothing below is quoted from memory. "Own run" means one of our
Experiment 1 runs: Pi 1.8.0 in a container, free-tier keys, n = 1 per row
(`experiments/exp1/README.md`, raw logs in `experiments/exp1/logs/`).

## Scenario → mechanism → source

| # | Scenario (id) | Caused in | Sim Hours mechanism (catalog) | Real mechanism it stands for | Source type |
|---|---|---|---|---|---|
| M1 | Sessions die after the upgrade (`switch-kills-session`) | Pi (triggered by the plugin's switch) | `poison-message` on `gemini-adapter` | After a mid-session switch Flash-Lite → Hydrogen, Pi resends earlier tool calls without the new model's thought signatures; Gemini answers 400 every time | **Own run** r1 + provider doc |
| M2 | The savings that weren't (`cache-savings-mirage`) | Our plugin (its cost tile and pricer assumption) | `wrong-join-in-tile` on `cost-dashboard` | A cost view that treats "prefix unchanged" as "cache hit" drops or misprices the calls a best-effort cache missed | **Own run** r0, r3 + provider doc |
| M3 | Four trials, one quota (`shared-quota-429`) | Our plugin (its token budget is per Pi process) | `rate-limit-per-process` on `gemini-adapter` | A per-minute token quota counted once per model per project, enforced by N separate in-process budgets | **Own run** r0a + provider doc + **Harbor agents** |
| M4 | Cheap calls, expensive thinking (`step-down-thinks-high`) | Pi (exposed by a plugin release) | `renamed-field-read-as-default` on `groq-adapter` | The effort the plugin set is not what the provider receives; a default ("high") is sent instead | **Own run** r5, r6 (symptom only; cause NOT verified) |

## M1. A mid-session model switch is refused with 400

- **Own run, r1** (`experiments/exp1/logs/r1-flashlite-to-hydrogen.jsonl`): the switch was made after reply 3
  and applied at request 4, which went out as `gemini-4-hydrogen`. The request prefix hash changed and the
  payload shrank by 270 bytes. Gemini answered `400 INVALID_ARGUMENT: "Function call is missing a
  thought_signature in functionCall parts"` and the run ended. The scenario's adapter log reason quotes this
  text.
- **Provider doc** (Google AI Studio, *Thought signatures*, https://aistudio.google.com/docs/thought-signatures,
  read 2026-12-08, Interactions API page): it says to resend the previous model's thought blocks when switching
  models in a session, and that "the backend manages compatibility". Pi 1.8.0 appears to drop them (the request
  shrank and the error names the missing signature; Pi's conversion code is not read, so NOT VERIFIED), and the
  backend did not manage it: a 400. Logged as a surprise in `notes/OWNERSHIP.md` (O1). The generateContent version of the
  page has not been read.
- **Pi extensions**: `pi.setModel` applies at the next LLM call (shown in r1, r2, r3 and r6). That is why
  the failure lands on the first call after the switch.
- Decoy (503 "high demand", retries succeed): **own run**, free-tier 503 retries seen as zero-token replies
  (`notes/OWNERSHIP.md` O4).

## M2. "Warm" is not guaranteed, so cache-based savings can be overstated

- **Own run, r0** (`r0-flashlite-baseline.jsonl`): the prefix hash was identical on requests 2-7, and
  cacheRead was 0, 16,382, 0, 16,364, 16,356, 16,347. Request 2 was the first with that prefix (a cold
  start), so 1 of the 5 warm requests missed.
- **Own run, r3** (`r3-flashlite-effort-medium-to-high.jsonl`): an effort change kept the prefix
  hash unchanged; cacheRead after it was 0, 0, 16,302, 0, so 3 of 4 missed.
- **Provider doc** (Google, *Context caching*, https://aistudio.google.com/docs/caching, read 2026-12-08):
  implicit caching applies to 2.5 and later models, with a minimum prompt length; hits are not
  guaranteed.
- **Prompt caching prices A / B**: Anthropic and OpenAI bill a cached prefix at a fraction of the input
  price; Anthropic adds a cache-write premium. They are cited for the general economics; neither is in
  this world's pool.
- The world's figure of "about a third of calls missed" (`share_bp: 3300`) is **a choice for the world,
  informed by these small samples**. It is not a measured rate. We have 2 runs and 10 warm requests.
- The tile and the receipt in the scenario are **not built yet**. M2 describes a risk in the plugin we
  are about to build, whose pricer marks a call "warm" when its prefix is unchanged.

## M3. One per-minute quota, several processes

- **Own run, r0a** (`r0a-flashlite-bigfile-429.jsonl`; the raw error was in the sandbox output): one Pi process
  sending prompts of about 39k tokens got `429 RESOURCE_EXHAUSTED`, quotaId
  `GenerateContentInputTokensPerModelPerMinute-FreeTier`, quotaValue 250000.
  Whether cached tokens count toward it is NOT verified (`notes/OWNERSHIP.md` O3).
- **Provider doc** (Google, *Rate limits*, https://aistudio.google.com/docs/rate-limits, read 2026-12-08):
  limits apply per project, not per key, which supports the decoy's dismissal (rotating the key keeps the
  quota). The per-model free-tier numbers live on a page we did not fetch; our 250k figure comes from the
  429 body itself.
- **Harbor agents**: Pi is one of Harbor's pre-integrated agents. That Harbor runs several trials at once,
  and the flag name `--n-concurrent` used in the scenario, are **not yet verified** against Harbor's docs
  (KNOWN_GAPS 15). Running trials concurrently is our plan for the final; we have not run it yet.
- **Gateway free-tier limits**: shows that free tiers cap requests per minute and per day. Cited for
  context; there is no gateway in this world.
- In the model, the 429 limit is `api.rate_limit per_min: 40` (requests per minute). It stands in for
  Google's tokens-per-minute quota, which the simulation cannot express.

## M4. The effort sent is not the effort set

- **Own run, r5** (`r5-deepseekfree-baseline.jsonl`): Pi was started with `--thinking medium`
  (`scripts/exp1.sh:25`), yet `pi.getThinkingLevel()` already read `"high"` at session start, and the request
  carried `reasoning_effort: "high"`. So the change is in Pi's own thinking level, before the adapter builds the
  request (found 2026-12-09, `notes/OWNERSHIP.md` O6).
- **Own run, r6** (`r6-flashlite-to-deepseekfree.jsonl`): after a model switch the effort went from medium to high
  at the switch, though nobody asked for it.
- **What we have not verified:** why. Both runs were against OpenCode's OpenAI-compatible endpoint, not Groq,
  and both failed with 429 FreeUsageLimitError, so we never saw a successful reply at that effort. The
  renamed-field reader is **one plausible cause, written as a hypothesis**. The world puts it on the
  Groq adapter because OpenCode's free models are not usable from Pi (KNOWN_GAPS 10).
- Groq's reasoning-effort values for gpt-oss-120b (low, medium, high) come from Pi's catalogue and the
  scenario text; **Groq's model page was not read** for this.

## World facts and their sources

| World fact | Source | Status |
|---|---|---|
| Hydrogen $1.50 in, Flash-Lite $0.25 in, cache read $0.075 / $0.025 per 1M | Pi 1.8.0 model catalogue in the image (`pi-ai` models.generated) | **Not yet checked against Google's price sheet** (KNOWN_GAPS 14) |
| Gemini: no cache-write charge | Google caching doc (read 2026-12-08) | doc |
| Groq gpt-oss-120b $0.33 / $0.71 / cache read $0.17, 131k context | Pi catalogue; Groq caching doc says 50% off cached input | doc + catalogue |
| Groq free plan rejects large prompts (413) | **Own run** r2/r4, `notes/OWNERSHIP.md` O5 | observed, n = 1 |
| Gemini free tier 250k input tokens / model / minute | **Own run** r0a (429 body) | observed |
| Effort and model changes apply at the next call | **Pi extensions** + **own runs** r1, r2, r3, r6 | observed |
| A switch rebuilds the cache | **Auto routers** (prefers effort over model changes for this reason); **own run** r1 (prefix hash changed) | doc + observed |

## Where the world simplifies (said plainly, for the interview)

1. **Calls as messages on a queue.** Real Pi makes each LLM call as a direct HTTPS request from the session.
   The world models "calls in flight" as a queue with 3 attempts, so that retries, failures and
   throughput can be simulated. In real r1, Pi did NOT retry the 400: it exited after one attempt
   (notes/OWNERSHIP.md O1). The personas' "three tries" in switch-kills-session follow the world's model, not r1.
2. **The plugin's own logic is not a simulated component.** `route-plugin` is static, because no catalogued
   mechanism with a driver can target it. So the plugin-caused faults sit where their effect lands: the
   per-process budget on the adapter (M3) and the pricing join on the dashboard (M2). The cards and
   scenario text say the plugin owns them.
3. **Rate limit in requests, not tokens** (M3), and **one fixed cache-miss share** (M2) instead of a
   per-call best-effort cache.
4. **Rollback fixes M1.** In reality the fix is "do not switch Gemini thinking models mid-session" (or a
   Pi fix that keeps signatures). The world expresses that as rolling back to the image whose plugin
   never switches mid-session.
5. **Fictional people, teams and times.** Copperline is the brief's company; Amara, Dawit, Joseph, Lena,
   Priya and Kofi are invented.

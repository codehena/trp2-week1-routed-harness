# Experiment 1: does a mid-run model or effort change apply at the next LLM call?

Run 2026-12-08, Pi 1.8.0 (`trp2-pi:1.8.0`), free tiers (Gemini API, Groq). Cost paid: $0.

## How it was tested
- Extension `src/extensions/switch-experiment.ts`: after the Nth successful assistant reply (`message_end`), call
  `pi.setModel(...)` and/or `pi.setThinkingLevel(...)`. Log every outgoing request (`before_provider_request`:
  `ctx.model`, thinking level, payload size, hash of the first 4,000 chars, effort field in the payload) and every
  reply (Pi usage + the provider's raw usage object).
- Runner `scripts/exp1.sh`: each run gets its own folder with a ~46 KB `big.py` whose first line is a unique nonce,
  so runs cannot share a prompt cache. Same prompt every run: read the file, then 5 separate bash calls, then DONE.
- Logs (org id redacted): `logs/*.jsonl`. Print one: `node scripts/exp1_summary.js experiments/exp1/logs/<run>.jsonl`.

## Results (each a single run: n = 1)
| Run | Change after reply 3 | Applied at next request? | What happened |
|---|---|---|---|
| r0 | none (Flash-Lite baseline) | n/a | 7 replies OK. Same prefix hash on req 2-7; cacheRead 0, 16,382, 0, 16,364, 16,356, 16,347 |
| r1 | model -> `google/gemini-4-hydrogen` | yes: req 4 sent as Hydrogen | prefix hash changed, payload shrank 270 bytes; **400 missing thought_signature; run ended** |
| r2 | model -> `groq/openai/gpt-oss-120b` | yes: req 4 sent as Groq, `reasoning_effort:"medium"` | **413 request too large** (free plan); run ended |
| r3 | effort medium -> high | yes: req 4 payload `thinkingLevel:"HIGH"` | prefix hash unchanged; cacheRead 0, 0, 16,302, 0 after the change |
| r4 | none (Groq baseline) | n/a | req 2 (~13k tokens) **413 request too large**; run ended |
| r0a | none, larger file | n/a | req 8 **429**: free tier 250,000 input tokens/min per model |

## What this shows, and what it does not
- **Shown:** a change made between calls (in `message_end`) is used by the very next request, for both model and
  effort. (Requirement 9.)
- **Shown:** an effort change on Gemini kept the request prefix identical, and a cache hit happened after it (r3
  req 6). One run; not shown that effort changes never cost a cache miss.
- **Shown:** Gemini implicit caching works on the free tier but missed on about 1 in 3 requests with an unchanged
  prefix (r0, r3). Warm is not guaranteed.
- **Shown:** switching models mid-run can end the run (r1, r2), for two unrelated reasons.
- **Not tested:** a change made while a reply is still streaming; switching back; Cerebras; compaction.

## Part 2 (2026-12-09): OpenCode Zen free model as second provider
| Run | Change | Applied at next request? | What happened |
|---|---|---|---|
| r5 | none (`opencode/deepseek-v4.1-flash-free`) | n/a | req 1 **429 FreeUsageLimitError**: "Free models work in OpenCode (https://opencode.ai)" |
| r6 | Flash-Lite -> `opencode/deepseek-v4.1-flash-free` after reply 3 | yes | req 4 **429** as r5. Thinking level also changed **medium -> high** at the switch without being asked |

- OpenCode's free models are not usable from Pi with an API key: zero successful calls.
- r5 was started with `--thinking medium` (scripts/exp1.sh:25), yet `pi.getThinkingLevel()` already read "high" at session start, and the request sent `reasoning_effort:"high"`; r6 read "high" right after the switch. The change is in Pi's own level (notes/OWNERSHIP.md O6); why is not verified.
  Pi appears to remap the level per model. Cause NOT verified (Pi source not read).

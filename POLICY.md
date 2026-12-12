# POLICY (DRAFT: the user reviews and finalizes)

The routing policy is `config/policy.json` (version 1.1.0). This page will explain it in words once the user reviews it.

## Pool (from 2026-12-12; KNOWN_GAPS 36-37)
| Tier | Model | Reference price per 1M (in / cached / out) | Free daily limit |
|---|---|---|---|
| strong (A) | google/gemini-3.8-flash | $0.75 / $0.075 / $3.75 (through 2026) | not published |
| cheap (B) | openrouter/nvidia/nemotron-3.5-super-vl:free | $0.15 / $0.02 / $0.47 (paid endpoint) | ~50 req/day (tutor guide) |

Former pool (until 2026-12-12): Gemini 4 Hydrogen + Nemotron 3 Ultra :free. Dropped because Hydrogen's free tier
allows 20 requests per day per project (429 body, tuning attempt 2).

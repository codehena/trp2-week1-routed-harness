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

Running in auto mode overnight (12 Dec), approved by the user in chat: tuning task first, then held-out A/B/Best sequentially with -n 1.
Rules: skip (task, config) pairs already done in runs/; OpenRouter daily 429 before 03:00 EAT -> run A, resume B/Best after 03:05; second daily 429 -> stop OpenRouter runs, log the cutoff.
No numbers are typed by hand: everything below is copied from run files by scripts/overnight.py; RESULTS.md/FAILURES.md are drafted from runs/ and traces only.

# Overnight log (times EAT = UTC+3)

- 2026-12-12 00:27:12 driver started (tag heldout-freeze-1)
- 2026-12-12 01:25:47 driver restarted after a session crash (first driver died at the image wait; first pull failed after 75 min)
- 2026-12-12 01:25:49 driver started (tag heldout-freeze-1)
- 2026-12-12 02:47:37 image ready: swerebench/sweb.eval.x86_64.berriai_1776_litellm-14715:latest (pull try 1, 81.8 min)
- 2026-12-12 02:47:37 to 02:48:40 BUG: the driver called Git's usr/bin/bash.exe, which has no coreutils on PATH; harbor-run.sh failed at `dirname` (exit 127) before Harbor started. The loop did not count runs with no trial, so it retried 608 times in 1 min (tuning once, then Best hermes-webui). No container started and no model call was made. The process was stopped, the empty attempt folders were deleted and these 608 identical lines were collapsed into this one.
- 2026-12-12 02:49:37 FIX: GIT_BASH now Git/bin/bash.exe (checked: dirname and harbor.exe 0.28.0 resolve); the driver counts no-trial runs as failures and aborts after 3 sub-minute failures in a row.
- 2026-12-12 02:49:47 driver started (tag heldout-freeze-1)
- 2026-12-12 02:49:50 image ready: swerebench/sweb.eval.x86_64.berriai_1776_litellm-14715:latest (pull try 1, 0.1 min)
- 2026-12-12 02:49:50 START Best BerriAI__litellm-14715 (tuning, attempt 1)
- 2026-12-12 02:50:14 END Best BerriAI__litellm-14715: {"trial": null, "exit": 1, "wallMin": 0.4}
- 2026-12-12 02:50:14 ABORT: tuning run died in under a minute with no trial; see harbor-stdout.log
- 2026-12-12 02:52:31 FIX 2: Harbor rejected '-i BerriAI__litellm-14715' ("No tasks matched"; names are 'swe-rebench/<id>'). Driver now passes the prefix; harbor --dry-run gives '1 trial' for the tuning id and all 5 held-out ids (metadata only, no task contents opened). Failed attempt folder (no trial, no model call) deleted.
- 2026-12-12 02:52:35 driver started (tag heldout-freeze-1)
- 2026-12-12 02:52:38 image ready: swerebench/sweb.eval.x86_64.berriai_1776_litellm-14715:latest (pull try 1, 0.1 min)
- 2026-12-12 02:52:38 START Best BerriAI__litellm-14715 (tuning, attempt 1)
- 2026-12-12 03:02:01 END Best BerriAI__litellm-14715 (tuning attempt 1, logged after the driver was stopped): {"trial": "BerriAI__litellm-14715__pDZu8bE", "exception": null, "rewards": {"reward": 0.0}, "calls": 8, "byModel": {"google/gemini-4-hydrogen": 8}, "errorCalls": 1, "switches": 0, "daily429": false, "started": "2026-12-11T23:52:52.018961Z", "finished": "2026-12-12T00:01:40.350607Z", "wallMin": null}
- 2026-12-12 03:02:01 FINDING: call 8 got Google 429 "Quota exceeded ... generate_content_free_tier_requests, limit: 5" (per MINUTE). Pi 1.8.0 never retries errors containing "quota exceeded" (pi-ai/dist/utils/retry.js), so the run ended after 8 calls. Router chose switch_provider->Nemotron but the session had already ended. Driver stopped before any held-out run. Fix: pacing extension in ALL configs (google 13 s, openrouter 3.5 s gap), KNOWN_GAPS 35.
- 2026-12-12 03:02:26 tuning attempt 2 with pacing (tag heldout-freeze-2)
- 2026-12-12 03:02:26 START Best BerriAI__litellm-14715 (tuning, attempt 2)
- 2026-12-12 03:13:51 END Best BerriAI__litellm-14715: {"trial": "BerriAI__litellm-14715__cXVE6uN", "exception": null, "rewards": {"reward": 0.0}, "calls": 6, "byModel": {"google/gemini-4-hydrogen": 6}, "errorCalls": 1, "switches": 0, "daily429": true, "started": "2026-12-12T00:02:48.130411Z", "finished": "2026-12-12T00:13:50.559620Z", "exit": 0, "wallMin": 11.4}
- 2026-12-12 03:14:42 FINDING: tuning attempt 2 (paced; pace.jsonl 6 requests, 1 wait of 3718 ms, no per-minute 429) ended at call 6 on a DAILY Google 429: quotaId GenerateRequestsPerDayPerProjectPerModel-FreeTier, quotaValue 20, retryDelay 28137s (from agent/pi.txt). Gemini 4 Hydrogen free tier = 20 requests/day per project; next reset ~11:02 EAT 12 Dec, the only reset before the 23:00 deadline. Driver NOT relaunched: A and Best both need Hydrogen calls; how to spend the remaining quota is a user decision. KNOWN_GAPS 36.
- 2026-12-12 08:31:34 driver started (tag heldout-freeze-3)
- 2026-12-12 08:31:34 START Best nesquena__hermes-webui-330_interface (runs, attempt 1)
- 2026-12-12 08:33:54 POOL CHANGE (user decision, morning 12 Dec): A = google/gemini-3.8-flash, B = openrouter/nvidia/nemotron-3.5-super-vl:free (gaps 5.0x in, 3.75x cached, 7.98x out; KNOWN_GAPS 37). Policy 1.1.0 (models only). Tests 13 TS + 2 Py pass. Smoke s3-newpool: 8 calls (5 Flash, 1 switch, 3 Nemotron), no error. Tag heldout-freeze-3. Driver now tracks Google and OpenRouter daily caps separately; order Best+B on all 5, then A; stops at 22:00 EAT.
- 2026-12-12 08:52:36 END Best nesquena__hermes-webui-330_interface: {"cappedBy": ["google"], "trial": "nesquena__hermes-webui-330_inter__SCLUWyJ", "exception": null, "rewards": {"reward": 0.0}, "calls": 18, "byModel": {"google/gemini-3.8-flash": 18}, "errorCalls": 2, "switches": 0, "daily429": true, "started": "2026-12-12T05:31:51.413723Z", "finished": "2026-12-12T05:52:34.984258Z", "exit": 0, "wallMin": 21.0}
- 2026-12-12 08:52:36 DAILY CAP: google during ('Best', 'nesquena__hermes-webui-330_interface'); google runs paused until 11:05 EAT (run kept as evidence, will rerun if time allows)
- 2026-12-12 08:52:36 START B nesquena__hermes-webui-330_interface (runs, attempt 1)

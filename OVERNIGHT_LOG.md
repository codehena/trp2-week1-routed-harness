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

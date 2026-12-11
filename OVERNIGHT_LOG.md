Running in auto mode overnight (12 Dec), approved by the user in chat: tuning task first, then held-out A/B/Best sequentially with -n 1.
Rules: skip (task, config) pairs already done in runs/; OpenRouter daily 429 before 03:00 EAT -> run A, resume B/Best after 03:05; second daily 429 -> stop OpenRouter runs, log the cutoff.
No numbers are typed by hand: everything below is copied from run files by scripts/overnight.py; RESULTS.md/FAILURES.md are drafted from runs/ and traces only.

# Overnight log (times EAT = UTC+3)


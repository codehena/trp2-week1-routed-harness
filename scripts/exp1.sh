#!/usr/bin/env bash
# Experiment 1 runner. Usage: scripts/exp1.sh <run-name> <start-model> [switch-after] [switch-to] [effort-to]
# Each run gets its own folder with a ~40 KB file whose first line is unique to the run,
# so no run can hit another run's prompt cache.
set -euo pipefail
cd "$(dirname "$0")/.."
RUN=$1; START=$2; AFTER=${3:-}; TO=${4:-}; EFFORT=${5:-}
W=sandbox/exp1/$RUN
rm -rf "$W"; mkdir -p "$W"
{
  echo "# run=$RUN nonce=$(date +%s%N)"
  for i in $(seq 1 300); do
    echo "def handler_$i(amount_cents: int, currency: str) -> dict:  # payment step $i"
    echo "    return {'step': $i, 'amount': amount_cents * $i, 'currency': currency}"
  done
} > "$W/big.py"

PROMPT="Read big.py completely with the read tool. Then do these as SEPARATE bash tool calls, one per message: \
(1) wc -l big.py  (2) grep -c '^def ' big.py  (3) head -2 big.py  (4) tail -2 big.py  (5) ls -la. \
Then reply with the single word DONE."

MSYS_NO_PATHCONV=1 docker run --rm --env-file .env \
  -e EXP_RUN="$RUN" -e EXP_SWITCH_AFTER="$AFTER" -e EXP_SWITCH_TO="$TO" -e EXP_EFFORT_TO="$EFFORT" \
  -v "$(pwd -W)/$W:/work" -v "$(pwd -W)/src:/plugin:ro" \
  trp2-pi:1.8.0 -p --model "$START" --thinking medium \
  -e /plugin/extensions/switch-experiment.ts --session-dir /work/.trp2/sessions -nc "$PROMPT" 2>&1 | tail -5
echo "--- log: $W/.trp2/exp/$RUN.jsonl"

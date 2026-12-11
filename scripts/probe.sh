#!/usr/bin/env bash
# Pool probe (tutor checklist): one ~33K-token FIRST request (file attached with @) plus one tool call.
# Usage: scripts/probe.sh <run-name> <model> [switch-after] [switch-to]. Logs via switch-experiment.ts.
set -euo pipefail
cd "$(dirname "$0")/.."
RUN=$1; MODEL=$2; AFTER=${3:-}; TO=${4:-}
W=sandbox/probe/$RUN; rm -rf "$W"; mkdir -p "$W"
{ echo "# probe $RUN nonce=$(date +%s%N)"
  for i in $(seq 1 1500); do echo "def step_$i(amount_cents: int) -> int:  # ledger step $i"; echo "    return amount_cents + $i"; done
} > "$W/ledger.py"
PROMPT="Use the bash tool to run: grep -c '^def ' ledger.py . Then use the bash tool to run: tail -1 ledger.py . Then reply with the two outputs and the word DONE."
MSYS_NO_PATHCONV=1 docker run --rm --env-file .env \
  -e EXP_RUN="$RUN" -e EXP_SWITCH_AFTER="$AFTER" -e EXP_SWITCH_TO="$TO" \
  -v "$(pwd -W)/$W:/work" -v "$(pwd -W)/src:/plugin:ro" \
  trp2-pi:1.8.0 -p --model "$MODEL" --thinking medium \
  -e /plugin/extensions/switch-experiment.ts --session-dir /work/.trp2/sessions -nc @ledger.py "$PROMPT" 2>&1 | tail -6
echo "--- log: $W/.trp2/exp/$RUN.jsonl"

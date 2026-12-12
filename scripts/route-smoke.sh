#!/usr/bin/env bash
# Smoke run of the router extension on a tiny local task (not a SWE-rebench task). Usage: scripts/route-smoke.sh <name> [model]
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=$1; MODEL=${2:-google/gemini-3.8-flash}
W=sandbox/smoke/$NAME; rm -rf "$W"; mkdir -p "$W"
printf 'exports.add = (a, b) => a - b;\n' > "$W/calc.js"
printf 'const {add} = require("./calc");\nif (add(2, 3) !== 5) { console.error("FAIL"); process.exit(1); }\nconsole.log("ok");\n' > "$W/test_calc.js"
PROMPT=${3:-"Run node test_calc.js, read calc.js, fix the bug, run the test again, then reply DONE."}
MSYS_NO_PATHCONV=1 docker run --rm --env-file .env \
  -v "$(pwd -W)/$W:/work" -v "$(pwd -W)/src:/plugin/src:ro" -v "$(pwd -W)/config:/plugin/config:ro" \
  --entrypoint bash trp2-pi:1.8.0 -c "pi -p --model $MODEL -e /plugin/src/extensions/pace.ts -e /plugin/src/extensions/router.ts --session-dir /work/.trp2/sessions -nc '$PROMPT'" 2>&1 | tail -8
echo "--- trace: $W/.trp2/route-decisions.jsonl"

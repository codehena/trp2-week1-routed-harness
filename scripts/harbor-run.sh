#!/usr/bin/env bash
# Run one configuration through Harbor, ALWAYS one trial at a time (-n 1; Harbor's default is 4, KNOWN_GAPS 28).
# Usage: scripts/harbor-run.sh <A|B|Best> <jobs-dir> <harbor task-selection args...>
#   A    = Pi pinned to Gemini 3.8 Flash (strong, from 2026-12-12), default effort, no plugin
#   B    = Pi pinned to Nemotron 3.5 Super VL :free (cheap, from 2026-12-12), no plugin
#   Best = Pi + copperline-route plugin (rules engine, policy config/policy.json)
# Keys come from the gitignored .env via --env-file and are passed by harbor_agent/ (never on the command line).
set -euo pipefail
cd "$(dirname "$0")/.."
CFG=$1; OUT=$2; shift 2
case "$CFG" in
  A)    AGENT=harbor_agent.copperline_pi:KeyedPi;      MODEL=google/gemini-3.8-flash ;;
  B)    AGENT=harbor_agent.copperline_pi:KeyedPi;      MODEL=openrouter/nvidia/nemotron-3.5-super-vl:free ;;
  Best) AGENT=harbor_agent.copperline_pi:CopperlinePi; MODEL=google/gemini-3.8-flash ;;
  *) echo "config must be A, B or Best" >&2; exit 2 ;;
esac
export PYTHONUTF8=1 PYTHONPATH="$(pwd)"
exec .venv-harbor/Scripts/harbor.exe run -d swe-rebench/swe-rebench-leaderboard \
  -a "$AGENT" -m "$MODEL" --ak version=1.8.0 -n 1 --environment-build-timeout-multiplier 4 --env-file .env -o "$OUT" --skip-credential-checks "$@"

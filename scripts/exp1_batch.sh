#!/usr/bin/env bash
# Remaining Experiment 1 runs, spaced out to stay under the Gemini free-tier 250k input tokens/minute limit.
cd "$(dirname "$0")/.."
run() { bash scripts/exp1.sh "$@" || echo "RUN $1 EXITED NONZERO"; }
run r2-flashlite-to-groq google/gemini-3.1-flash-lite 3 groq/openai/gpt-oss-120b
sleep 65
run r3-flashlite-effort-medium-to-high google/gemini-3.1-flash-lite 3 "" high
run r4-groq-baseline groq/openai/gpt-oss-120b
echo "BATCH FINISHED"

#!/usr/bin/env bash
# Experiment 1, part 2 (2026-12-09): OpenCode Zen free DeepSeek as the second provider.
cd "$(dirname "$0")/.."
run() { bash scripts/exp1.sh "$@" || echo "RUN $1 EXITED NONZERO"; }
run r5-deepseekfree-baseline opencode/deepseek-v4.1-flash-free
run r6-flashlite-to-deepseekfree google/gemini-3.1-flash-lite 3 opencode/deepseek-v4.1-flash-free
echo "BATCH FINISHED"

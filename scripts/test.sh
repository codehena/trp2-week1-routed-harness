#!/usr/bin/env bash
# Run all tests. TypeScript: node --test in the pinned node image (no npm packages, Node 22 strips types).
# Python: pytest in the local .venv. No keys are passed to either.
set -euo pipefail
cd "$(dirname "$0")/.."
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W 2>/dev/null || pwd):/repo:ro" -w /repo \
  --entrypoint node trp2-pi:1.8.0 --test src/core/core.test.ts
.venv/Scripts/python.exe -m pytest -q analysis

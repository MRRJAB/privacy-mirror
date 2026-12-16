#!/usr/bin/env bash
# Run every check. Tests that need a missing component are reported as skipped, never as passed.
#   scripts/test.sh [--fast]    --fast leaves out the tests that need the real models, and the browser tests
. "$(dirname "$0")/common.sh"
[ -x "$PYTHON" ] || fail "Not installed yet. Run scripts/setup.sh first."
fast="${1:-}"
cd "$ROOT/backend"
step "Backend"
"$PYTHON" -m ruff check . ../scripts ../datasets ../benchmarks --config pyproject.toml
if [ "$fast" = "--fast" ]; then filter="not models and not video and not llm"; else filter="not llm"; fi
"$PYTHON" -m pytest -q -rs -m "$filter"
cd "$ROOT/frontend"
step "Interface"
npm run typecheck --silent && npm run lint --silent && npm test --silent && npm run build --silent
if [ "$fast" != "--fast" ]; then step "Browser tests"; npx playwright test; npm run site:build --silent && npm run site:test --silent; fi
echo "All checks passed."

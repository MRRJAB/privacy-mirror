#!/usr/bin/env bash
# Install Privacy Mirror inside this folder. No root, no system-wide change.
#   scripts/setup.sh                 asks before downloading the models
#   scripts/setup.sh --models yes|no does not ask
. "$(dirname "$0")/common.sh"
models=ask
if [ "${1:-}" = "--models" ]; then models="${2:-}"; fi
case "$models" in ask | yes | no) ;; *) fail "Use --models yes or --models no." ;; esac

base=""
for candidate in python3.12 python3.13 python3 python; do
  if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; sys.exit(sys.version_info[:2] not in ((3, 12), (3, 13)))'; then base="$candidate"; break; fi
done
[ -x "$PYTHON" ] || [ -n "$base" ] || fail "Python 3.12 or 3.13 is required: https://www.python.org/downloads/"
command -v node >/dev/null || fail "Node.js 22 or later is required: https://nodejs.org/"
[ "$(node -p 'process.versions.node.split(".")[0]')" -ge 22 ] || fail "Node.js 22 or later is required."
command -v ffmpeg >/dev/null || echo "FFmpeg was not found: everything works except Video Protection."

if [ ! -x "$PYTHON" ]; then step "Create the Python environment in backend/.venv"; "$base" -m venv "$ROOT/backend/.venv"; fi
step "Install the Python packages (pinned and checked by hash)"
"$PYTHON" -m pip install --disable-pip-version-check --quiet --require-hashes -r "$ROOT/backend/requirements.lock"
step "Install and build the interface"
(cd "$ROOT/frontend" && npm ci --no-fund && npm run build --silent)

step "Optional models"
if [ "$models" = no ]; then echo "Skipped. Names and faces are not detected until you run scripts/download_models.py."
else
  arguments=(); [ "$models" = yes ] && arguments=(--yes)
  "$PYTHON" "$ROOT/scripts/download_models.py" "${arguments[@]+"${arguments[@]}"}" || echo "Without these models, names and faces are not detected. The application says so on every result."
fi
printf '\nReady. Start with: scripts/start.sh\n'

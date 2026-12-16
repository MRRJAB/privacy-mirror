#!/usr/bin/env bash
# Start Privacy Mirror. Ctrl+C stops it.   scripts/start.sh [port]
. "$(dirname "$0")/common.sh"
load_dotenv
[ -z "${1:-}" ] || export PM_PORT="$1"
port="${PM_PORT:-8765}"
[ -x "$PYTHON" ] || fail "Not installed yet. Run scripts/setup.sh first."
[ -f "$ROOT/frontend/dist/index.html" ] || fail "The interface is not built. Run scripts/setup.sh first."
"$PYTHON" - "$port" <<'PY' || fail "Port $port is already in use. Privacy Mirror may already be running at http://127.0.0.1:$port, or choose another one: scripts/start.sh 8766"
import socket, sys
with socket.socket() as s:
    sys.exit(s.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0)
PY
echo "Privacy Mirror: http://127.0.0.1:$port   (Ctrl+C to stop)"
cd "$ROOT/backend"
exec "$PYTHON" -m app.main

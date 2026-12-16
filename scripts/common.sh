# Shared by setup.sh, start.sh and test.sh. Nothing here needs root.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/backend/.venv/bin/python"
fail() { printf 'ERROR: %s\n' "$1" >&2; exit 1; }
step() { printf '\n== %s\n' "$1"; }
load_dotenv() {
  [ -f "$ROOT/.env" ] || return 0
  while IFS= read -r line || [ -n "$line" ]; do
    if [[ "$line" =~ ^[[:space:]]*(PM_[A-Z_]+)[[:space:]]*=[[:space:]]*(.*[^[:space:]]) ]]; then
      local name="${BASH_REMATCH[1]}" value="${BASH_REMATCH[2]}"
      [ -n "${!name:-}" ] || export "$name=$value"
    fi
  done < "$ROOT/.env"
}

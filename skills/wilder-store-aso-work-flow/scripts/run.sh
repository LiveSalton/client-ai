#!/usr/bin/env bash
set -euo pipefail

# Resolve real script directory across symlinks (~/.agents/skills, .agent/skills, etc.)
SOURCE="${BASH_SOURCE[0]}"
while [[ -L "$SOURCE" ]]; do
  DIR="$(cd -P "$(dirname "$SOURCE")" && pwd)"
  SOURCE="$(readlink "$SOURCE")"
  [[ "$SOURCE" != /* ]] && SOURCE="$DIR/$SOURCE"
done
SCRIPT_DIR="$(cd -P "$(dirname "$SOURCE")" && pwd)"
RUNNER="$SCRIPT_DIR/analytics_runner.py"

# Detect target project root from --project-root or current working directory
PROJ_DIR="$(pwd)"
ARGS=("$@")
for ((i=0; i<${#ARGS[@]}; i++)); do
  if [[ "${ARGS[$i]}" == "--project-root" ]] && (( i + 1 < ${#ARGS[@]} )); then
    PROJ_DIR="${ARGS[$((i+1))]}"
    break
  elif [[ "${ARGS[$i]}" == --project-root=* ]]; then
    PROJ_DIR="${ARGS[$i]#--project-root=}"
    break
  fi
done

find_git_root() {
  local d="$1"
  while [[ "$d" != "/" && "$d" != "." && -n "$d" ]]; do
    if [[ -e "$d/.git" ]]; then
      echo "$d"
      return 0
    fi
    d="$(dirname "$d")"
  done
  echo "$1"
}

GIT_ROOT="$(find_git_root "$PROJ_DIR")"

has_core_deps() {
  "$1" -c "import google.analytics.data_v1beta, google.cloud.storage" >/dev/null 2>&1
}

if [[ -x "$GIT_ROOT/tools/analytics/.venv/bin/python" ]] && has_core_deps "$GIT_ROOT/tools/analytics/.venv/bin/python"; then
  exec "$GIT_ROOT/tools/analytics/.venv/bin/python" "$RUNNER" "$@"
elif [[ -x "$GIT_ROOT/.venv/bin/python" ]] && has_core_deps "$GIT_ROOT/.venv/bin/python"; then
  exec "$GIT_ROOT/.venv/bin/python" "$RUNNER" "$@"
elif command -v uv >/dev/null 2>&1; then
  exec uv run "$RUNNER" "$@"
elif [[ -x "$GIT_ROOT/tools/analytics/.venv/bin/python" ]]; then
  exec "$GIT_ROOT/tools/analytics/.venv/bin/python" "$RUNNER" "$@"
else
  exec python3 "$RUNNER" "$@"
fi

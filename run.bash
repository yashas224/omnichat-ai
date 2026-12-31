#!/usr/bin/env bash
# Start the Docker Compose services, wait until they are ready, then run the
# FastAPI backend and the Streamlit frontend together.
# Usage: ./run.bash
# Ctrl+C stops both servers. If either one exits, the other is stopped too.
# The containers keep running; stop them with `docker compose down`.
# Ports can be overridden with BACKEND_PORT and FRONTEND_PORT.

set -euo pipefail

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-8501}"

# Run from the project root so paths and .env resolve from any directory
cd "$(dirname "${BASH_SOURCE[0]}")"

# Make sure uv is installed
if ! command -v uv >/dev/null 2>&1; then
  echo "Error: uv is not installed."
  exit 1
fi

# Make sure Docker is installed and running
if ! docker info >/dev/null 2>&1; then
  echo "Error: Docker is not installed or not running."
  exit 1
fi

# Retry a command every second until it succeeds, for up to 60 tries
wait_for() {
  local name="$1" tries=0
  shift
  until "$@" >/dev/null 2>&1; do
    tries=$((tries + 1))
    if [ "$tries" -ge 60 ]; then
      echo "Error: $name did not become ready. Check: docker compose logs $name"
      exit 1
    fi
    sleep 1
  done
  echo "$name is ready."
}

echo "Starting containers..."
docker compose up -d --wait

# --wait only checks that the containers are running, so check that each service responds.
# Postgres is checked over TCP because its first-run setup only listens on the socket.
wait_for postgres docker compose exec -T postgres pg_isready -h 127.0.0.1 -U omnichat -d omnichat
wait_for qdrant curl -sf --max-time 2 http://127.0.0.1:6333/readyz
# Any HTTP response will do, since S3 rejects unsigned requests
wait_for seaweedfs curl -s --max-time 2 http://127.0.0.1:8333/

cleanup() {
  trap - EXIT INT TERM
  kill "${backend_pid:-}" "${frontend_pid:-}" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

uv run fastapi dev -e omnichat_ai.backend.main:app --port "$BACKEND_PORT" &
backend_pid=$!

OMNICHAT_BACKEND_URL="http://localhost:$BACKEND_PORT" \
  uv run streamlit run src/omnichat_ai/frontend/app.py --server.port "$FRONTEND_PORT" &
frontend_pid=$!

# Poll because macOS ships bash 3.2, which has no `wait -n`
while kill -0 "$backend_pid" 2>/dev/null && kill -0 "$frontend_pid" 2>/dev/null; do
  sleep 1
done

echo "A server stopped; shutting down."
exit 1

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-1234}"
LOG_FILE="${LOG_FILE:-server.log}"
PID_FILE="${PID_FILE:-server.pid}"
CMD="${1:-start}"

is_mlx_healthy() {
  local body
  body="$(curl -fsS --max-time 3 "http://$HOST:$PORT/v1/models" 2>/dev/null)" || return 1
  grep -q "amiga-playground-asm" <<<"$body"
}

stop_server() {
  if [[ -f "$PID_FILE" ]]; then
    local pid
    pid="$(cat "$PID_FILE")"
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid"
      for _ in $(seq 1 10); do
        kill -0 "$pid" 2>/dev/null || break
        sleep 0.5
      done
      echo "Stopped MLX server (PID $pid)."
    else
      echo "No running process for PID $pid."
    fi
    rm -f "$PID_FILE"
  else
    echo "No PID file found at $PID_FILE."
  fi
}

status_server() {
  if is_mlx_healthy; then
    echo "ONLINE http://$HOST:$PORT/v1  model id: amiga-playground-asm"
    return 0
  fi
  echo "OFFLINE http://$HOST:$PORT/v1"
  return 1
}

case "$CMD" in
  stop)
    stop_server
    exit 0
    ;;
  status)
    status_server
    exit $?
    ;;
  start)
    ;;
  *)
    echo "Usage: $0 [start|stop|status]" >&2
    exit 2
    ;;
esac

echo "=========================================================="
echo "Amiga Playground MLX — amiga-playground-asm"
echo "=========================================================="

if [[ ! -d runtime/base ]] || [[ ! -f runtime/adapter/adapters.safetensors ]]; then
  echo "Missing runtime/. Run: ./download_model.sh" >&2
  exit 1
fi

if lsof -Pi :"$PORT" -sTCP:LISTEN -t >/dev/null 2>&1; then
  if is_mlx_healthy; then
    echo "Already up on http://$HOST:$PORT/v1"
    exit 0
  fi
  echo "Port $PORT busy by non-MLX or unhealthy process" >&2
  exit 1
fi

nohup uv run python serve_playground.py --host "$HOST" --port "$PORT" >"$LOG_FILE" 2>&1 &
PID=$!
echo "$PID" >"$PID_FILE"
echo "PID $PID — waiting..."

for _ in $(seq 1 30); do
  if is_mlx_healthy; then
    echo "ONLINE http://$HOST:$PORT/v1  model id: amiga-playground-asm"
    curl -fsS "http://$HOST:$PORT/v1/models" | head -c 500
    echo
    exit 0
  fi
  if ! kill -0 "$PID" 2>/dev/null; then
    echo "Server died:" >&2
    tail -30 "$LOG_FILE" >&2
    rm -f "$PID_FILE"
    exit 1
  fi
  sleep 2
done
echo "Timeout waiting for http://$HOST:$PORT/v1:" >&2
tail -30 "$LOG_FILE" >&2
exit 1

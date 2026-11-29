#!/usr/bin/env sh
set -eu

repo_root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
backend_dir="$repo_root/backend"
frontend_dir="$repo_root/frontend"
backend_template="$backend_dir/.env.example"
frontend_template="$frontend_dir/.env.example"
backend_env="$backend_dir/.env"
frontend_env="$frontend_dir/.env"

for template in "$backend_template" "$frontend_template"; do
  if [ ! -f "$template" ]; then
    printf 'Required environment template is missing: %s\n' "$template" >&2
    exit 1
  fi
done

if ! command -v npm >/dev/null 2>&1; then
  printf 'npm is required but was not found on PATH.\n' >&2
  exit 1
fi
if ! command -v curl >/dev/null 2>&1; then
  printf 'curl is required for startup health checks but was not found on PATH.\n' >&2
  exit 1
fi

backend_python="$backend_dir/.venv/bin/python"
if [ ! -x "$backend_python" ]; then
  if ! command -v python3.12 >/dev/null 2>&1; then
    printf 'Python 3.12 is required to create backend/.venv but python3.12 was not found on PATH.\n' >&2
    exit 1
  fi
  python3.12 -m venv "$backend_dir/.venv"
fi

if [ ! -f "$backend_env" ]; then
  cp "$backend_template" "$backend_env"
  printf 'Created backend/.env from its template.\n'
else
  printf 'Keeping existing backend/.env.\n'
fi
if [ ! -f "$frontend_env" ]; then
  cp "$frontend_template" "$frontend_env"
  printf 'Created frontend/.env from its template.\n'
else
  printf 'Keeping existing frontend/.env.\n'
fi

"$backend_python" -m pip install -r "$backend_dir/requirements.txt"
npm --prefix "$frontend_dir" install
(cd "$backend_dir" && "$backend_python" -m app.init_db)

if ! "$backend_python" -c 'import socket, sys
for port in (8000, 5173):
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", port))
    except OSError:
        print(f"Port {port} is already in use. Stop the existing service and retry.", file=sys.stderr)
        sys.exit(1)
    finally:
        sock.close()'; then
  exit 1
fi

log_dir=$(mktemp -d "${TMPDIR:-/tmp}/cropretain-dev.XXXXXX")
backend_log="$log_dir/backend.log"
frontend_log="$log_dir/frontend.log"
backend_pid=
frontend_pid=

show_logs() {
  for log in "$backend_log" "$frontend_log"; do
    if [ -f "$log" ]; then
      printf '\n--- %s ---\n' "$log" >&2
      tail -n 40 "$log" >&2
    fi
  done
}

# Stop a server AND its children: `npm run dev` wraps Vite and `uvicorn
# --reload` spawns a worker, so killing only the top PID can leave a child
# holding port 5173/8000 after the script exits.
stop_tree() {
  pid=$1
  [ -n "$pid" ] || return 0
  if command -v pkill >/dev/null 2>&1; then
    pkill -P "$pid" 2>/dev/null || true
  fi
  kill "$pid" 2>/dev/null || true
}

cleanup() {
  stop_tree "$frontend_pid"
  stop_tree "$backend_pid"
  wait 2>/dev/null || true
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

cd "$backend_dir"
"$backend_python" -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 >"$backend_log" 2>&1 &
backend_pid=$!

wait_for_endpoint() {
  url=$1
  process_id=$2
  description=$3
  attempts=30
  while [ "$attempts" -gt 0 ]; do
    if ! kill -0 "$process_id" 2>/dev/null; then
      printf '%s process exited before becoming ready.\n' "$description" >&2
      show_logs
      exit 1
    fi
    if curl --silent --show-error --fail --max-time 2 "$url" >/dev/null 2>&1; then
      return 0
    fi
    attempts=$((attempts - 1))
    sleep 2
  done
  printf '%s did not become ready at %s within 60 seconds.\n' "$description" "$url" >&2
  show_logs
  exit 1
}

wait_for_endpoint "http://127.0.0.1:8000/health" "$backend_pid" "Backend"

cd "$frontend_dir"
npm run dev -- --host 127.0.0.1 --strictPort >"$frontend_log" 2>&1 &
frontend_pid=$!
wait_for_endpoint "http://127.0.0.1:5173/" "$frontend_pid" "Frontend"

printf '\nCropRetain is ready:\n'
printf '  Backend:  http://127.0.0.1:8000 (health: /health)\n'
printf '  Frontend: http://127.0.0.1:5173\n'
printf '  Logs:     %s\n' "$log_dir"
printf 'Press Ctrl+C to stop both development servers.\n'

while :; do
  if ! kill -0 "$backend_pid" 2>/dev/null; then
    printf 'Backend process exited unexpectedly.\n' >&2
    show_logs
    exit 1
  fi
  if ! kill -0 "$frontend_pid" 2>/dev/null; then
    printf 'Frontend process exited unexpectedly.\n' >&2
    show_logs
    exit 1
  fi
  sleep 2
done

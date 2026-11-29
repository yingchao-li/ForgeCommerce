#!/usr/bin/env bash
# Stop the services started by run.sh (PostgreSQL is left running).
#   bash stop.sh          stops the processes recorded in .run/*.pid
#   bash stop.sh --force  additionally stops leftovers still listening on our ports 8000/9000/3000/3001,
#                         but only if they look like ForgeCommerce processes (uvicorn, erp_sim, next/node server.js)
cd "$(dirname "$0")"

# Ask a process to stop, wait until it is really gone (servers shut down gracefully and keep the port for a moment),
# and only force-kill it if it has not exited after ~8 seconds.
stop_pid() {
  local pid="$1" i
  kill "$pid" 2>/dev/null || return 1
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16; do kill -0 "$pid" 2>/dev/null || return 0; sleep 0.5; done
  kill -9 "$pid" 2>/dev/null; sleep 0.3
  return 0
}

for f in .run/*.pid; do
  [ -f "$f" ] || continue
  stop_pid "$(cat "$f")" && echo "stopped $(basename "$f" .pid)"
  rm -f "$f"
done

if [ "${1:-}" = "--force" ]; then
  for port in 8000 9000 3000 3001; do
    for pid in $(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null); do
      cmd="$(ps -o command= -p "$pid" 2>/dev/null)"
      case "$cmd" in
        *uvicorn*|*erp_sim*|*forge_api*|*server.js*|*next-server*|*next*) stop_pid "$pid" && echo "stopped leftover on port $port (PID $pid: $(echo "$cmd" | cut -c1-70))" ;;
        *) echo "port $port is used by something else (PID $pid: $(echo "$cmd" | cut -c1-70)); not touching it. Stop it yourself if it is in the way." ;;
      esac
    done
  done
fi
exit 0

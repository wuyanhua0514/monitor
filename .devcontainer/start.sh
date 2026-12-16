#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
unset PYTHONPATH SUPERSET_APP_ROOT BOTLAB_MONITOR_ENABLED
export PATH="$PWD/.venv/bin:$PATH" FLASK_APP=superset
export SUPERSET_HOME="$PWD/native" SUPERSET_CONFIG_PATH="$PWD/native_config.py"
export MONITOR_PORT="${MONITOR_PORT:-18088}"
port="$MONITOR_PORT"
mkdir -p native
if [[ -s native/metadata.db && ! -f native/.cloud-init ]]; then
  echo 'Existing local demo detected. Use a fresh Codespace for cloud credentials.' >&2
  exit 1
fi
if [[ ! -f native/.cloud-init ]]; then
  openssl rand -hex 32 > native/secret
  openssl rand -hex 18 > native/password
  touch native/.cloud-init
fi
[[ -s native/secret && -s native/password ]]
export SUPERSET_SECRET_KEY="$(cat native/secret)"
if [[ "${1:-}" == "--restart" && -s native/monitor.pid ]]; then
  pid=$(cat native/monitor.pid)
  if [[ ! "$pid" =~ ^[1-9][0-9]+$ ]]; then
    echo 'Invalid Monitor PID.' >&2
    exit 1
  fi
  if kill -0 "$pid" 2>/dev/null; then
    if [[ "$(readlink "/proc/$pid/cwd")" != "$PWD" ]] || ! grep -aq gunicorn "/proc/$pid/cmdline"; then
      echo 'PID does not belong to this Monitor service. Restart cancelled.' >&2
      exit 1
    fi
    kill -TERM "$pid"
    for _ in {1..35}; do
      [[ ! -e native/monitor.pid ]] && break
      sleep 1
    done
    if [[ -e native/monitor.pid ]]; then
      echo 'Timed out waiting for Monitor to stop.' >&2
      exit 1
    fi
  fi
fi
if curl -fsS --max-time 3 "http://127.0.0.1:$port/health" 2>/dev/null | grep -qx OK; then
  echo 'Monitor is already running.'
  exit 0
fi
if [[ ! -f native/.cloud-ready || ! -s native/metadata.db ]]; then
  superset db upgrade
  superset init
  python - <<'PY'
import os
from pathlib import Path
from superset.app import create_app

with create_app().app_context():
    from superset import security_manager as sm
    if not sm.find_user(username="admin"):
        password = (Path(os.environ["SUPERSET_HOME"]) / "password").read_text().strip()
        user = sm.add_user("admin", "Monitor", "Admin", "admin@example.invalid",
                           sm.find_role("Admin"), password=password)
        if not user:
            raise RuntimeError("Could not create Monitor admin")
PY
  touch native/.cloud-ready
fi
python monitor_seed.py
python -m gunicorn --daemon --bind "127.0.0.1:$port" --workers 1 --threads 6 \
  --capture-output --access-logfile "$PWD/native/server.log" \
  --access-logformat '%(t)s %(m)s %(U)s %(s)s' \
  --timeout 120 --pid native/monitor.pid --error-logfile "$PWD/native/server.log" \
  'superset.app:create_app()'
for _ in {1..90}; do
  if curl -fsS --max-time 3 "http://127.0.0.1:$port/health" 2>/dev/null | grep -qx OK; then
    echo "Monitor ready on port $port. Login: admin. Initial password only: cat native/password"
    exit 0
  fi
  sleep 1
done
echo 'Monitor failed to start. Check native/server.log.' >&2
exit 1

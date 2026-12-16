#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${CODESPACES:-}" == true ]]; then
  exec bash .devcontainer/start.sh "$@"
fi
umask 077
unset PYTHONPATH SUPERSET_APP_ROOT BOTLAB_MONITOR_ENABLED
if [ ! -x .venv/bin/python ]; then
  uv venv --python 3.11 .venv
fi
if [ ! -f .venv/lib/python3.11/site-packages/superset/__init__.py ]; then
  if [ "$(uname -sm)" = "Darwin arm64" ] && [ -f environment/SHA256SUMS ]; then
    LC_ALL=C shasum -a 256 -c environment/SHA256SUMS
    cat environment/macos-arm64-py311.tar.gz.* | tar -xzf - -C .venv
  else
    uv pip install --python .venv/bin/python -r requirements.txt
  fi
fi
export PATH="$PWD/.venv/bin:$PATH"
export SUPERSET_HOME="$PWD/native" SUPERSET_CONFIG_PATH="$PWD/native_config.py" FLASK_APP=superset
mkdir -p native
if [ ! -s native/secret ]; then openssl rand -hex 32 > native/secret; fi
export SUPERSET_SECRET_KEY="$(cat native/secret)"
if [ ! -s native/monitor.duckdb ]; then cp demo/monitor.duckdb native/monitor.duckdb; fi
if [ ! -s native/metadata.db ]; then
  cp demo/password native/password
  cp demo/metadata.db native/metadata.db
fi
python - <<'PY'
import sqlite3
from pathlib import Path
with sqlite3.connect("native/metadata.db") as db:
    uri = "duckdb:///" + str(Path("native/monitor.duckdb").resolve())
    db.execute("UPDATE dbs SET sqlalchemy_uri=? WHERE database_name='Monitor DuckDB' AND sqlalchemy_uri<>?", (uri, uri))
PY
python monitor_seed.py
exec python -m gunicorn -b "127.0.0.1:${MONITOR_PORT:-18088}" -w 1 --threads 6 -t 120 'superset.app:create_app()'

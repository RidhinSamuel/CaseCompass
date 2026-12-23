#!/bin/bash
# Start the API for the tester runs: serve.sh PORT [REDIS_URL] [extra uvicorn args]. Own database case_td8,
# own Redis db 7. Prints nothing; the caller stores $! and stops that pid only.
# Needs JWT_SECRET_KEY in the environment (a random value; never written to a file).
PORT=$1; REDIS=$2; shift 2
cd "${BACKEND_DIR:-$(dirname "$0")/../../../../backend}" || exit 1
export DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:15444/case_r4 APP_ENV=test
export JWT_SECRET_KEY=${JWT_SECRET_KEY:?set a random JWT_SECRET_KEY}
[ -n "$REDIS" ] && export REDIS_URL="$REDIS"
exec "${PYBIN:-/home/user/wt-D13/backend/.venv/bin/python}" -m uvicorn app.main:app --workers 2 --port "$PORT" --log-level warning "$@"

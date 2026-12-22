#!/bin/bash
# Start the API for the measurements: serve.sh WORKTREE_BACKEND PORT [REDIS_URL]; stop it with kill $(cat pidfile).
cd "$1" || exit 1
export DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/case_d8 APP_ENV=test
export JWT_SECRET_KEY=${JWT_SECRET_KEY:?set a random JWT_SECRET_KEY}
[ -n "$3" ] && export REDIS_URL="$3"
exec /home/user/wt-D8/backend/.venv/bin/python -m uvicorn app.main:app --workers 2 --port "$2" --log-level warning

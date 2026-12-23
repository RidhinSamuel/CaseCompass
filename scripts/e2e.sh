#!/usr/bin/env bash
# Docker-free end-to-end smoke against a stub LLM (CC-044). See scripts/e2e.py for the steps and
# the E2E_* settings. Needs Postgres (pgvector), Redis and RabbitMQ reachable, and `uv sync`.
# Extra arguments go to e2e.py (e.g. --no-restart).
set -euo pipefail
cd "$(dirname "$0")/../backend"
exec uv run python ../scripts/e2e.py "$@"

#!/usr/bin/env bash
# Teardown script for local LiteLLM testing environment.
# Usage: ./scripts/teardown_local.sh [--volumes]
set -euo pipefail

if [ "${1:-}" = "--volumes" ] || [ "${1:-}" = "-v" ]; then
    echo "==> Stopping containers and removing volumes..."
    docker compose down -v
else
    echo "==> Stopping containers (keeping volumes)..."
    docker compose down
fi

echo "==> Local environment torn down."

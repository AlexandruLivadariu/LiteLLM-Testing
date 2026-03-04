#!/usr/bin/env bash
# Setup script for local LiteLLM testing environment.
# Usage: ./scripts/setup_local.sh
set -euo pipefail

PROXY_URL="http://localhost:4000"
MASTER_KEY="${LITELLM_MASTER_KEY:-sk-local-master-key}"
ENV_FILE=".env"

echo "==> Ensuring LiteLLM + PostgreSQL containers are running..."
docker compose up -d 2>/dev/null || true

echo "==> Waiting for LiteLLM proxy to be healthy..."
MAX_RETRIES=30
RETRY_COUNT=0
until curl -sf "$PROXY_URL/health/liveliness" > /dev/null 2>&1; do
    RETRY_COUNT=$((RETRY_COUNT + 1))
    if [ "$RETRY_COUNT" -ge "$MAX_RETRIES" ]; then
        echo "ERROR: LiteLLM proxy did not become healthy after ${MAX_RETRIES} attempts"
        echo "Check logs with: docker compose logs litellm"
        exit 1
    fi
    echo "    Waiting... (attempt $RETRY_COUNT/$MAX_RETRIES)"
    sleep 5
done
echo "==> LiteLLM proxy is healthy!"

echo "==> Creating test API key..."
RESPONSE=$(curl -sf -X POST "$PROXY_URL/key/generate" \
    -H "Authorization: Bearer $MASTER_KEY" \
    -H "Content-Type: application/json" \
    -d '{
        "max_budget": 1000.0,
        "metadata": {"purpose": "local-testing"}
    }')

TEST_KEY=$(echo "$RESPONSE" | python3 -c "import sys, json; print(json.load(sys.stdin)['key'])" 2>/dev/null || echo "")

if [ -n "$TEST_KEY" ]; then
    echo "==> Test API key created: ${TEST_KEY:0:10}..."
    # Update .env with the generated key
    if [ -f "$ENV_FILE" ]; then
        if grep -q "^LITELLM_TEST_API_KEY=" "$ENV_FILE"; then
            sed -i "s|^LITELLM_TEST_API_KEY=.*|LITELLM_TEST_API_KEY=$TEST_KEY|" "$ENV_FILE"
        else
            echo "LITELLM_TEST_API_KEY=$TEST_KEY" >> "$ENV_FILE"
        fi
        echo "==> Updated $ENV_FILE with test API key"
    fi
else
    echo "WARNING: Could not create test API key. Set LITELLM_TEST_API_KEY in .env manually."
fi

echo ""
echo "========================================"
echo " Local environment is ready!"
echo "========================================"
echo " Proxy URL:  $PROXY_URL"
echo " Master Key: $MASTER_KEY"
if [ -n "$TEST_KEY" ]; then
echo " Test Key:   ${TEST_KEY:0:10}..."
fi
echo ""
echo " Run tests:"
echo "   pytest -m smoke -v"
echo "   pytest -m regression -v"
echo "   pytest -m regression --run-destructive -v"
echo ""
echo " Tear down:"
echo "   docker compose down"
echo "   docker compose down -v  (also removes DB data)"
echo "========================================"

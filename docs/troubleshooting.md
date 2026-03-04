# Troubleshooting

## Common Issues

### Tests fail with "LITELLM_TEST_API_KEY environment variable is required"

**Cause**: The `.env` file is missing or has an empty `LITELLM_TEST_API_KEY`.

**Fix**: Run the setup script which generates a key automatically:

```bash
make setup
```

Or generate a key manually:

```bash
curl -X POST http://localhost:4000/key/generate \
  -H "Authorization: Bearer sk-local-master-key" \
  -H "Content-Type: application/json" \
  -d '{"max_budget": 1000.0}'
```

Copy the returned `key` value into `.env`.

---

### Docker containers fail to start

**Cause**: Port 4000 or 5432 already in use, or Docker daemon not running.

**Fix**:

```bash
# Check what's using the ports
lsof -i :4000
lsof -i :5432

# Or on Windows
netstat -ano | findstr :4000

# Stop conflicting processes, then retry
make up
```

---

### LiteLLM proxy never becomes healthy

**Cause**: PostgreSQL connection failed, or the config file has errors.

**Fix**: Check the proxy logs:

```bash
docker compose logs litellm
```

Common issues:
- PostgreSQL not ready yet (the healthcheck has retries, but sometimes needs more time)
- Invalid `litellm_config.yaml` syntax
- Master key mismatch between `docker-compose.yml` and `litellm_config.yaml`

---

### `RuntimeError: Event loop is closed` on Windows

**Cause**: Windows `ProactorEventLoop` doesn't cleanly close httpx async clients during pytest teardown.

**Fix**: This is already handled in `conftest.py` with two mechanisms:

1. `WindowsSelectorEventLoopPolicy` is applied at module level
2. All async fixtures use `try/except RuntimeError` on `aclose()`

If you still see this error, ensure you're using function-scoped (not session-scoped) httpx fixtures.

---

### Tests pass locally but fail in CI

**Cause**: Usually a missing secret or variable in GitHub Actions.

**Fix**: Verify all required secrets are configured in your repository:

1. Go to **Settings > Secrets and variables > Actions**
2. Ensure these secrets exist:
   - `LITELLM_PROXY_BASE_URL_STAGING`
   - `LITELLM_MASTER_KEY_STAGING`
   - `LITELLM_TEST_API_KEY_STAGING`
3. Ensure these variables exist:
   - `LITELLM_CHAT_MODELS`
   - `LITELLM_EMBEDDING_MODELS`

---

### `test_rate_limit_triggers_429` fails

**Cause**: Rate limiting may not trigger instantly. The proxy tracks RPM asynchronously.

**Fix**: This test creates a key with `rpm_limit=2` and sends 5 requests. If it still doesn't get a 429:

- Check that the proxy has rate limiting enabled (it's on by default with a database)
- Increase the request count in the test loop
- Add a small sleep between requests to allow the counter to update

---

### `test_budget_exceeded_blocks_requests` shows as xfail

**This is expected behavior** when running against fake/mock models. Fake endpoints report $0 cost per request, so the budget is never exceeded. The test correctly marks itself as `xfail` (expected failure) in this case.

When run against **real models** with actual API costs, this test will pass normally.

---

### `test_empty_messages_array_returns_error` shows as xfail

**This is expected behavior** with fake backends. The mock endpoint accepts empty messages and returns a 200 response. Real LLM providers would reject this. The test correctly marks itself as `xfail`.

---

### Embedding batch test only gets 1 result

**This is expected behavior** with some fake backends. The mock endpoint returns a single embedding regardless of batch size. The test is relaxed to accept `>= 1` embeddings with a comment explaining why.

With real models, the test validates the full expected batch count.

---

### Authentication tests fail with 403 instead of 401

**Cause**: Different LiteLLM versions may return 403 (Forbidden) instead of 401 (Unauthorized) for invalid keys.

**Fix**: Check which version you're running:

```bash
docker compose exec litellm pip show litellm | grep Version
```

The tests accept both 401 and 403 where applicable. If your version returns a different code, update the assertion.

---

## Timeout Issues

### Individual test timeout

Override per-test with a marker:

```python
@pytest.mark.timeout(120)
async def test_slow_operation(...):
```

### Global timeout

The default timeout is 60 seconds, set in `pyproject.toml`. Override at the CLI:

```bash
pytest --timeout=120 -v
```

### Streaming test timeouts

Streaming tests may take longer due to SSE connection setup. The `STREAMING_TIMEOUT` constant (60s) is available in `helpers/constants.py`.

---

## Docker Compose Issues

### Reset everything

```bash
make down-clean   # Stops containers and removes volumes
make setup        # Fresh start
```

### View real-time logs

```bash
make logs         # Follows LiteLLM proxy logs
```

### Rebuild after config change

After editing `litellm_config.yaml`:

```bash
docker compose restart litellm
```

After changing `docker-compose.yml`:

```bash
make down && make up
```

---

## Fake Backend Behavior Reference

The default local configuration uses fake models pointing to an external mock OpenAI endpoint. Here's how fake backends differ from real ones:

| Behavior | Real models | Fake backend |
|----------|------------|--------------|
| Response content | Dynamic, context-aware | Canned "Hello there" style responses |
| Token costs | Real pricing ($) | $0 per request |
| Batch embeddings | One per input | May return only 1 |
| Empty messages | Rejected (400) | Accepted (200) |
| max_tokens enforcement | Strict | May ignore |
| Budget tracking | Accurate | Always $0 |
| Multi-turn context | Preserved | Ignored |

Tests are designed to handle both cases. When a behavioral difference makes a test meaningless, `pytest.xfail()` is used to signal expected failure without hiding real issues.

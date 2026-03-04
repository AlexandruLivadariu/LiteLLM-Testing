# Contributing

## Adding a New Test

### Step 1: Choose the Right File

Place your test in the existing module that matches its category:

| Category | File |
|----------|------|
| Health/connectivity | `tests/test_health.py` |
| Authentication/authorization | `tests/test_auth.py` |
| Chat completions | `tests/test_chat_completions.py` |
| Embeddings | `tests/test_embeddings.py` |
| Model management | `tests/test_model_management.py` |
| Rate limiting/budgets | `tests/test_rate_limiting.py` |
| Error handling | `tests/test_error_handling.py` |
| Admin API (keys, teams) | `tests/test_admin_api.py` |
| Response schema validation | `tests/test_response_schema.py` |
| Image generation | `tests/test_image_generation.py` |
| Logging/observability | `tests/test_logging_observability.py` |

If your test doesn't fit any existing category, create a new `tests/test_<category>.py` file and register a new marker in `pyproject.toml`.

### Step 2: Write the Test

```python
@pytest.mark.regression        # Always add at least one tier marker
@pytest.mark.chat              # Add the category marker
async def test_chat_completion_with_tools(authed_client, chat_model):
    """Tool calling returns a response with tool_calls in the message.

    Sends a chat completion with a simple tool definition. Validates
    the proxy forwards the tool schema and the response contains
    tool_calls when the model decides to use the tool.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={
            "model": chat_model,
            "messages": [{"role": "user", "content": "What's the weather?"}],
            "tools": [{"type": "function", "function": {"name": "get_weather", ...}}],
        },
    )
    assert response.status_code == 200
    data = response.json()
    # Validate response structure
    ...
```

### Step 3: Apply Markers

Every test must have:

1. **A tier marker** — `smoke` (critical path) or `regression` (everything else)
2. **A category marker** — `chat`, `auth`, `errors`, etc.
3. **Optional flags**:
   - `destructive` if it creates/modifies/deletes proxy resources
   - `slow` if it takes > 30 seconds
   - `@pytest.mark.timeout(N)` for custom timeout

```python
@pytest.mark.smoke              # Tier: critical path
@pytest.mark.regression         # Tier: full coverage (add both if smoke)
@pytest.mark.chat               # Category
@pytest.mark.timeout(30)        # Custom timeout (optional)
```

**Rule**: Only add `smoke` to tests that validate core deployment health. If the test fails, the deployment should be considered broken.

### Step 4: Verify

```bash
# Run just your new test
pytest tests/test_chat_completions.py::test_chat_completion_with_tools -v

# Run the full category
pytest -m chat -v

# Run the full suite to check for regressions
make test-all
```

## Naming Conventions

### Test Functions

```
test_<subject>_<behavior>
```

| Pattern | Example |
|---------|---------|
| Smoke tests | `test_smoke_health_readiness` |
| Positive behavior | `test_chat_completion_streaming` |
| Error behavior | `test_invalid_model_name_returns_error` |
| Security | `test_model_info_does_not_expose_credentials` |

### Test Docstrings

Every test must have a docstring with:

1. **First line**: One sentence describing what is validated
2. **Body** (optional): Additional context about the test approach, edge cases, or fake backend behavior

```python
async def test_invalid_api_key_rejected(http_client, chat_model, invalid_api_key):
    """POST /v1/chat/completions with an invalid API key returns 401.

    Verifies the proxy enforces key validation and rejects unknown keys
    with an appropriate authentication error.
    """
```

## Choosing a Client

| Use this client... | When you need to... |
|---------------------|---------------------|
| `openai_client` | Test user-facing behavior via the OpenAI SDK (sync) |
| `async_openai_client` | Test user-facing behavior via the OpenAI SDK (async) |
| `authed_client` | Inspect raw HTTP (status codes, headers, JSON) with a regular API key |
| `admin_client` | Inspect raw HTTP with admin-level access |
| `http_client` | Make unauthenticated requests (e.g., testing missing auth) |
| `litellm_client` | Use proxy-specific endpoints (health, models) with a regular key |
| `litellm_admin_client` | Use proxy-specific endpoints (key mgmt, callbacks) with admin access |

**General rule**: Use the OpenAI SDK for chat/embedding/image tests. Use httpx for admin endpoints, error handling, and schema inspection.

## Using Fixtures

### Accessing Models

```python
def test_something(chat_model):
    # chat_model = first model from LITELLM_CHAT_MODELS
    pass

def test_across_models(all_chat_models):
    for model in all_chat_models:
        # iterate all configured models
        pass

def test_conditional(image_model):
    if image_model is None:
        pytest.skip("No image model configured")
```

### Creating Temporary Resources

Tests that create resources (keys, teams) must clean up after themselves:

```python
async def test_something(litellm_admin_client):
    gen_resp = await litellm_admin_client.generate_key(max_budget=10.0)
    temp_key = gen_resp.json()["key"]

    try:
        # ... test logic using temp_key ...
        pass
    finally:
        await litellm_admin_client.delete_key([temp_key])
```

Always use `try/finally` to ensure cleanup happens even on test failure.

## Handling Fake Backend Differences

The local Docker stack uses fake/mock models that return canned responses. Some tests behave differently:

| Situation | Approach |
|-----------|----------|
| Fake returns $0 cost | Use `pytest.xfail("reason")` — don't silently pass |
| Fake accepts invalid input | Use `pytest.xfail("reason")` — explain in the message |
| Fake returns fewer items | Relax assertion with `>= 1` and add a comment |
| Different content format | Validate structure, not content (e.g., "non-empty" not "contains Alice") |

```python
if response.status_code == 200:
    pytest.xfail(
        "Empty messages returned 200 — likely a fake/mock backend "
        "that does not validate input."
    )
```

## Adding New Helper Constants

Add shared test data to `helpers/constants.py`:

```python
# New prompt for a specific test scenario
TOOL_CALLING_MESSAGES = [
    {"role": "user", "content": "What's the weather in London?"},
]
```

## Adding New Pydantic Schemas

Add response models to `helpers/schemas.py`:

```python
class ToolCallFunction(BaseModel):
    name: str
    arguments: str

class ToolCall(BaseModel):
    id: str
    type: Literal["function"]
    function: ToolCallFunction
```

## PR Checklist

Before submitting a pull request:

- [ ] All tests pass locally: `make test-all`
- [ ] New test has appropriate markers (`smoke`/`regression` + category)
- [ ] New test has a descriptive docstring
- [ ] Test cleans up any resources it creates (keys, teams)
- [ ] No hardcoded API keys, URLs, or secrets
- [ ] Fake backend differences are handled with `xfail` (not silent acceptance)
- [ ] New markers (if any) are registered in `pyproject.toml`
- [ ] New environment variables (if any) are documented in `.env.example`

# Architecture

## Design Principles

1. **No mocking** — all tests run against a live LiteLLM proxy for real deployment validation
2. **Dual client approach** — OpenAI SDK for user-experience testing, raw httpx for HTTP-level inspection
3. **Strict schema validation** — Pydantic v2 models catch subtle type mismatches in API responses
4. **Cost-aware prompts** — short prompts minimize LLM API costs in CI
5. **Gated destructive tests** — tests that create/delete resources require `--run-destructive`
6. **Environment-agnostic** — same tests run against local, staging, and production

## Directory Layout

```
liteLLM-tests/
├── conftest.py              # [1] Root fixtures and test configuration
├── pyproject.toml           # [2] Dependencies and pytest settings
│
├── helpers/                 # [3] Shared utilities
│   ├── __init__.py
│   ├── client.py            #     HTTP client wrapper
│   ├── schemas.py           #     Pydantic response models
│   ├── assertions.py        #     Reusable assertion functions
│   └── constants.py         #     Prompts, timeouts, status codes
│
├── tests/                   # [4] Test modules (11 files)
│   └── test_*.py
│
├── docker-compose.yml       # [5] Local dev stack
├── litellm_config.yaml      # [6] LiteLLM model routing
├── scripts/                 # [7] Shell automation
└── .github/workflows/       # [8] CI/CD pipelines
```

## Helper Modules

### `helpers/client.py` — LiteLLMClient

A thin wrapper around `httpx.AsyncClient` that provides typed methods for every proxy endpoint:

```
LiteLLMClient
├── Health:     get_health(), get_readiness(), get_liveness()
├── Chat:       chat_completion(), stream_chat_completion()  [context manager]
├── Embeddings: embedding()
├── Images:     image_generation()
├── Models:     get_models(), get_model_info()
├── Keys:       generate_key(), delete_key(), get_key_info()
├── Teams:      create_team()
├── Observe:    get_callbacks(), get_spend_logs()
├── Raw:        raw_post(), raw_get()
└── SSE:        iter_sse()  [static, parses SSE streams]
```

The `stream_chat_completion()` method is an async context manager that ensures the streaming HTTP connection is properly closed:

```python
async with client.stream_chat_completion(model, messages) as response:
    async for chunk in LiteLLMClient.iter_sse(response):
        process(chunk)
# Connection is guaranteed closed here
```

### `helpers/schemas.py` — Pydantic Models

Strict Pydantic v2 models that validate API responses match the OpenAI specification:

| Model | Validates |
|-------|-----------|
| `ChatCompletionResponse` | Non-streaming chat response |
| `ChatCompletionChunk` | Individual SSE streaming chunk |
| `EmbeddingResponse` | Embedding API response |
| `ModelListResponse` | `/v1/models` listing |
| `ErrorResponse` | OpenAI error format `{"error": {...}}` |
| `ImageResponse` + `ImageData` | Image generation response (with url/b64 validation) |
| `KeyGenerateResponse` | `/key/generate` response |

`ImageData` includes a model validator ensuring at least one of `url` or `b64_json` is present.

### `helpers/assertions.py` — Assertion Helpers

Reusable validation functions that parse + assert in one call:

| Function | Returns | Validates |
|----------|---------|-----------|
| `assert_chat_completion_valid(json)` | `ChatCompletionResponse` | Non-empty choices, content, positive token counts, total = prompt + completion |
| `assert_streaming_complete(chunks)` | concatenated content `str` | Non-empty chunks, content, finish_reason present |
| `assert_embedding_valid(json, dims?)` | `EmbeddingResponse` | Non-empty embeddings, optional dimension match |
| `assert_error_response(json, type?, code?)` | `ErrorResponse` | Non-empty message/type, optional type/code match |

### `helpers/constants.py` — Shared Constants

| Constant | Purpose |
|----------|---------|
| `SIMPLE_MESSAGES` | Minimal one-message prompt for cost-effective testing |
| `MULTI_TURN_MESSAGES` | 4-message conversation (system + user + assistant + user) |
| `EMBEDDING_INPUT` / `EMBEDDING_BATCH_INPUT` | Single and batch embedding inputs |
| `IMAGE_PROMPT` | Simple image generation prompt |
| `DEFAULT_TIMEOUT`, `STREAMING_TIMEOUT`, etc. | Timeout values in seconds |
| `HTTP_OK`, `HTTP_BAD_REQUEST`, etc. | HTTP status code constants |

## Fixture Hierarchy

All fixtures are defined in the root `conftest.py`:

```
Session-scoped (created once per test run)
├── litellm_base_url          # From LITELLM_PROXY_BASE_URL env var
├── master_key                # From LITELLM_MASTER_KEY env var
├── test_api_key              # From LITELLM_TEST_API_KEY env var
├── invalid_api_key           # From LITELLM_INVALID_API_KEY env var
├── chat_model                # First model from LITELLM_CHAT_MODELS
├── all_chat_models           # All models from LITELLM_CHAT_MODELS
├── embedding_model           # First model from LITELLM_EMBEDDING_MODELS
├── image_model               # First model from LITELLM_IMAGE_MODELS (or None)
├── openai_client             # openai.OpenAI (sync)
└── async_openai_client       # openai.AsyncOpenAI

Function-scoped (created per test)
├── http_client               # httpx.AsyncClient (no auth)
├── authed_client             # httpx.AsyncClient (with test_api_key)
├── admin_client              # httpx.AsyncClient (with master_key)
├── litellm_client            # LiteLLMClient (with test_api_key)
└── litellm_admin_client      # LiteLLMClient (with master_key)
```

**Why function-scoped httpx clients?** Windows `ProactorEventLoop` does not handle cleanup of session-scoped async fixtures gracefully. Function scope avoids `RuntimeError: Event loop is closed` errors during teardown.

## Client Usage Guide

The test suite uses three types of HTTP clients. Choose based on what you need to validate:

| Client | Use when |
|--------|----------|
| `openai_client` (OpenAI SDK) | Testing user-facing behavior — the SDK handles parsing, typing, and error wrapping |
| `authed_client` / `admin_client` (httpx) | Testing HTTP-level details — status codes, raw JSON, headers, SSE wire format |
| `litellm_client` / `litellm_admin_client` (LiteLLMClient) | Testing proxy-specific endpoints not in the OpenAI SDK (health, keys, teams, callbacks) |

## Pytest Configuration

Key settings in `pyproject.toml`:

| Setting | Value | Purpose |
|---------|-------|---------|
| `asyncio_mode` | `auto` | All `async def test_*` functions are automatically async |
| `asyncio_default_fixture_loop_scope` | `session` | Session-scoped fixtures share one event loop |
| `--strict-markers` | enabled | Typos in markers cause errors instead of silent failures |
| `--strict-config` | enabled | Invalid config keys cause errors |
| `--import-mode=importlib` | enabled | Modern import resolution (no `sys.path` hacks) |
| `--tb=short` | enabled | Concise tracebacks in CI output |
| `timeout` | `60` | Default per-test timeout in seconds |

## Windows Compatibility

The `conftest.py` applies `WindowsSelectorEventLoopPolicy` on Windows to avoid `ProactorEventLoop` issues:

```python
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
```

All httpx async fixtures include a `try/except RuntimeError` on teardown for Windows event loop edge cases.

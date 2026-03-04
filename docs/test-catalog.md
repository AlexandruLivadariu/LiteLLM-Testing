# Test Catalog

Complete inventory of all tests in the suite, organized by category.

## Summary

| Category | Module | Tests | Markers |
|----------|--------|-------|---------|
| Health & Connectivity | `test_health.py` | 3 | smoke, regression |
| Authentication | `test_auth.py` | 5 | smoke, regression, auth |
| Chat Completions | `test_chat_completions.py` | 6 | smoke, regression, chat |
| Embeddings | `test_embeddings.py` | 3 | smoke, regression, embeddings |
| Model Management | `test_model_management.py` | 3 | smoke, regression, models |
| Rate Limiting | `test_rate_limiting.py` | 2 | regression, ratelimit, destructive |
| Error Handling | `test_error_handling.py` | 4 | regression, errors |
| Admin API | `test_admin_api.py` | 3 | regression, admin, destructive |
| Schema Compliance | `test_response_schema.py` | 3 | regression, schema |
| Image Generation | `test_image_generation.py` | 1 | regression, images |
| Observability | `test_logging_observability.py` | 2 | regression, observability |
| **Total** | **11 modules** | **35** | |

## Marker Reference

| Marker | Purpose | When to use |
|--------|---------|-------------|
| `smoke` | Must-pass for deployment health | On critical-path tests only |
| `regression` | Full functionality coverage | On all functional tests |
| `destructive` | Creates/modifies/deletes resources | Gated by `--run-destructive` flag |
| `slow` | Takes > 30 seconds | On timeout-sensitive tests |
| `auth` | Authentication and authorization | Auth-related tests |
| `chat` | Chat completions | Chat endpoint tests |
| `embeddings` | Embedding endpoint | Embedding tests |
| `models` | Model management | Model listing/routing tests |
| `ratelimit` | Rate limiting | Rate limit and budget tests |
| `errors` | Error handling | Error/edge case tests |
| `admin` | Admin API | Admin management tests |
| `schema` | Schema compliance | Response format validation |
| `images` | Image generation | Image endpoint tests |
| `observability` | Logging | Callback and spend tests |

## Detailed Test Inventory

### Health & Connectivity (`test_health.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_smoke_health_readiness` | smoke, regression | `GET /health/readiness` returns 200 with `status: connected`. Confirms proxy is running and database is connected. |
| `test_smoke_health_liveness` | smoke, regression | `GET /health/liveliness` returns 200 with alive message. Validates Kubernetes liveness probe endpoint. |
| `test_health_full_model_check` | regression, slow | `GET /health` with master key returns per-model health. Makes real LLM calls to verify backend reachability. |

### Authentication & Authorization (`test_auth.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_smoke_valid_api_key` | smoke, regression, auth | Valid API key is accepted, returns 200 on chat completion. |
| `test_invalid_api_key_rejected` | regression, auth | Invalid key returns 401 authentication error. |
| `test_no_api_key_rejected` | regression, auth | Missing Authorization header returns 401. |
| `test_master_key_has_admin_access` | regression, auth | Master key can access admin endpoints like `/key/info`. |
| `test_non_admin_key_cannot_access_admin_endpoints` | regression, auth | Non-admin key receives 401/403 on `/key/generate`. RBAC enforcement. |

### Chat Completions (`test_chat_completions.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_smoke_chat_completion_non_streaming` | smoke, regression, chat | Non-streaming response has correct `id`, `object`, `choices`, `usage`, `finish_reason=stop`. |
| `test_smoke_chat_completion_streaming` | smoke, regression, chat | Streaming SSE chunks have delta content, final chunk has `finish_reason`, concatenated content is non-empty. |
| `test_chat_completion_multiple_models` | regression, chat | Chat completion works across all models in `LITELLM_CHAT_MODELS`. |
| `test_chat_completion_system_message` | regression, chat | Multi-turn conversation with system/user/assistant/user messages is accepted and forwarded correctly. |
| `test_chat_completion_max_tokens` | regression, chat | `max_tokens=5` produces <= 10 completion tokens, `finish_reason` is `stop` or `length`. |
| `test_chat_completion_temperature` | regression, chat | `temperature=0` is accepted without error. |

### Embeddings (`test_embeddings.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_smoke_embedding_single_input` | smoke, regression, embeddings | Single-string input returns one embedding with float vector, `index=0`, positive `prompt_tokens`. |
| `test_embedding_batch_input` | regression, embeddings | Batch input returns matching number of embeddings with consistent dimensions. |
| `test_embedding_dimension_consistency` | regression, embeddings | Same model returns identical dimensions across separate calls with different inputs. |

### Model Management (`test_model_management.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_smoke_model_list` | smoke, regression, models | `GET /v1/models` returns list containing the primary chat model with correct schema. |
| `test_model_info_returns_metadata` | regression, models | `GET /v1/model/info` returns `model_name`, `model_info` dict, non-negative cost fields. |
| `test_model_aliases_resolve` | regression, models | Alternative model names route to working backends. |

### Rate Limiting & Budget (`test_rate_limiting.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_rate_limit_triggers_429` | regression, ratelimit, slow, destructive | Creates key with `rpm_limit=2`, sends 5 requests, asserts at least one 429 response. |
| `test_budget_exceeded_blocks_requests` | regression, ratelimit, destructive | Creates key with near-zero budget, sends requests until budget error. Xfails on fake backends with $0 cost. |

### Error Handling (`test_error_handling.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_invalid_model_name_returns_error` | regression, errors | Non-existent model returns 400/404 with `error` key. |
| `test_malformed_request_body_returns_400` | regression, errors | Missing `messages` field returns 400/422/500. |
| `test_empty_messages_array_returns_error` | regression, errors | Empty `messages=[]` returns error. Xfails if fake backend accepts it. |
| `test_invalid_json_body_returns_error` | regression, errors | Invalid JSON body returns 400/422 without crashing. |

### Admin API (`test_admin_api.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_key_generate_and_delete_lifecycle` | regression, admin, destructive | Full lifecycle: generate key, verify via `/key/info`, delete, confirm deletion. |
| `test_key_info_returns_correct_metadata` | regression, admin | `/key/info` returns `spend` (numeric >= 0) and metadata fields. |
| `test_model_info_does_not_expose_credentials` | regression, admin | `/v1/model/info` does not leak `api_key`, `api_secret`, or `aws_secret_access_key` in plaintext. |

### Schema Compliance (`test_response_schema.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_chat_completion_matches_openai_schema` | regression, schema | Raw JSON response validates against strict Pydantic ChatCompletionResponse model. |
| `test_error_response_matches_openai_schema` | regression, schema | Error response has `{"error": {"message": ..., "type": ...}}` structure. |
| `test_streaming_chunks_match_openai_sse_format` | regression, schema | SSE lines follow `data: {json}` format, chunks validate against ChatCompletionChunk model, stream ends with `data: [DONE]`. |

### Image Generation (`test_image_generation.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_image_generation_basic` | regression, images | Returns `created` timestamp and `data` with either `url` or `b64_json`. Skips if `LITELLM_IMAGE_MODELS` is empty. |

### Observability (`test_logging_observability.py`)

| Test | Markers | What it validates |
|------|---------|-------------------|
| `test_callbacks_list_returns_configured_callbacks` | regression, observability | `/callbacks/list` returns configured callback name. Skips if `LITELLM_CALLBACKS_ENABLED` not set. |
| `test_spend_is_tracked_after_completion` | regression, observability, destructive | Creates temp key, sends completion, waits, verifies `spend >= 0`. Cleans up key. |

## Fake Backend Caveats

When running against the default fake/mock models, some tests behave differently:

| Test | Behavior with fake backend |
|------|---------------------------|
| `test_budget_exceeded_blocks_requests` | Xfails (fake endpoints report $0 cost) |
| `test_empty_messages_array_returns_error` | Xfails (fake endpoint accepts empty messages) |
| `test_embedding_batch_input` | Relaxed: accepts 1 embedding instead of expected 2 |
| `test_spend_is_tracked_after_completion` | Asserts `spend >= 0` (not `> 0`) |

These tests pass fully when run against real LLM providers.

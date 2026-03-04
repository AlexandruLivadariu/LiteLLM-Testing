"""Response schema compliance tests for OpenAI-compatible format."""

import json

import pytest

from helpers.constants import HTTP_OK, SIMPLE_MESSAGES
from helpers.schemas import ChatCompletionChunk, ChatCompletionResponse, ErrorResponse


@pytest.mark.regression
@pytest.mark.schema
async def test_chat_completion_matches_openai_schema(authed_client, chat_model):
    """Raw JSON chat completion response validates against OpenAI schema.

    Uses httpx (not the OpenAI SDK) to inspect the raw JSON response.
    Validates all required fields: id, object, created, model, choices,
    usage with strict Pydantic parsing. Asserts created is a valid
    Unix timestamp.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES},
    )
    assert response.status_code == HTTP_OK
    data = response.json()

    # Strict validation
    parsed = ChatCompletionResponse.model_validate(data)

    assert parsed.id, "id must be non-empty"
    # Fake endpoints may return a hardcoded timestamp (e.g. 1677652288).
    # Just verify it's a plausible Unix timestamp (after 2020).
    assert parsed.created > 1_577_836_800, (
        f"created timestamp looks invalid: {parsed.created}"
    )
    assert len(parsed.choices) >= 1
    assert parsed.usage.prompt_tokens >= 0
    assert parsed.usage.completion_tokens >= 0
    assert parsed.usage.total_tokens >= 0


@pytest.mark.regression
@pytest.mark.schema
async def test_error_response_matches_openai_schema(authed_client):
    """Error response follows OpenAI error format with top-level 'error' key.

    Triggers a known error (invalid model) and validates the response
    has the structure: {"error": {"message": "...", "type": "...", ...}}.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={
            "model": "nonexistent-model-xyz-99999",
            "messages": SIMPLE_MESSAGES,
        },
    )
    assert response.status_code != HTTP_OK
    data = response.json()

    assert "error" in data, (
        f"Expected top-level 'error' key, got keys: {list(data.keys())}"
    )
    parsed = ErrorResponse.model_validate(data)
    assert parsed.error.message, "Error message must be non-empty"
    assert parsed.error.type, "Error type must be non-empty"


@pytest.mark.regression
@pytest.mark.schema
async def test_streaming_chunks_match_openai_sse_format(authed_client, chat_model):
    """Streaming response follows SSE wire format with valid JSON chunks.

    Validates each line follows 'data: {json}' format, each chunk
    validates against ChatCompletionChunk schema, and the stream ends
    with 'data: [DONE]'.
    """
    async with authed_client.stream(
        "POST",
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES, "stream": True},
    ) as response:
        assert response.status_code == HTTP_OK

        chunks_parsed = []
        found_done = False

        async for line in response.aiter_lines():
            line = line.strip()
            if not line:
                continue
            assert line.startswith("data: "), (
                f"SSE line must start with 'data: ', got: {line[:50]}"
            )
            data_str = line[len("data: "):]
            if data_str == "[DONE]":
                found_done = True
                continue
            data = json.loads(data_str)
            parsed = ChatCompletionChunk.model_validate(data)
            chunks_parsed.append(parsed)

        assert len(chunks_parsed) > 0, "Expected at least one parsed chunk"
        assert found_done, "Expected stream to end with 'data: [DONE]'"

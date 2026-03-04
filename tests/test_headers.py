"""Response header validation tests for LiteLLM proxy."""

import pytest

from helpers.constants import HTTP_OK, SIMPLE_MESSAGES


@pytest.mark.regression
@pytest.mark.headers
@pytest.mark.schema
async def test_non_streaming_response_content_type(authed_client, chat_model):
    """Non-streaming chat completion returns Content-Type: application/json.

    Validates the proxy sets the correct content type header for
    standard JSON responses.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES},
    )
    assert response.status_code == HTTP_OK
    content_type = response.headers.get("content-type", "")
    assert "application/json" in content_type, (
        f"Expected application/json content-type, got: {content_type}"
    )


@pytest.mark.regression
@pytest.mark.headers
@pytest.mark.schema
async def test_streaming_response_content_type(authed_client, chat_model):
    """Streaming chat completion returns Content-Type: text/event-stream.

    Validates the proxy sets the correct SSE content type for
    streaming responses.
    """
    async with authed_client.stream(
        "POST",
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES, "stream": True},
    ) as response:
        assert response.status_code == HTTP_OK
        content_type = response.headers.get("content-type", "")
        assert "text/event-stream" in content_type, (
            f"Expected text/event-stream content-type, got: {content_type}"
        )


@pytest.mark.regression
@pytest.mark.headers
@pytest.mark.schema
async def test_response_has_request_id_header(authed_client, chat_model):
    """Chat completion response includes a request ID header.

    LiteLLM typically returns x-litellm-call-id or x-request-id to
    enable request tracing. Validates at least one tracing header exists.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES},
    )
    assert response.status_code == HTTP_OK

    tracing_headers = [
        "x-litellm-call-id",
        "x-request-id",
        "x-litellm-model-id",
    ]
    found = [h for h in tracing_headers if h in response.headers]
    assert len(found) > 0, (
        f"Expected at least one tracing header from {tracing_headers}, "
        f"got headers: {dict(response.headers)}"
    )


@pytest.mark.regression
@pytest.mark.headers
@pytest.mark.schema
async def test_error_response_content_type(authed_client):
    """Error responses return Content-Type: application/json.

    Even error responses must return proper JSON content type so
    clients can parse the error body reliably.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={
            "model": "nonexistent-model-xyz-99999",
            "messages": SIMPLE_MESSAGES,
        },
    )
    assert response.status_code != HTTP_OK
    content_type = response.headers.get("content-type", "")
    assert "application/json" in content_type, (
        f"Expected application/json for error response, got: {content_type}"
    )

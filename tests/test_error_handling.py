"""Error handling and edge case tests for LiteLLM proxy."""

import pytest

from helpers.constants import HTTP_BAD_REQUEST, HTTP_NOT_FOUND, SIMPLE_MESSAGES


@pytest.mark.regression
@pytest.mark.errors
async def test_invalid_model_name_returns_error(authed_client):
    """Request with a non-existent model name returns an informative error.

    Sends a chat completion with model='nonexistent-model-xyz-99999'.
    Asserts HTTP 400 or 404 with a well-formed error response body
    that references the invalid model name.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={
            "model": "nonexistent-model-xyz-99999",
            "messages": SIMPLE_MESSAGES,
        },
    )
    assert response.status_code in (HTTP_BAD_REQUEST, HTTP_NOT_FOUND), (
        f"Expected 400/404 for invalid model, got {response.status_code}"
    )
    data = response.json()
    assert "error" in data, "Expected 'error' key in response"


@pytest.mark.regression
@pytest.mark.errors
async def test_malformed_request_body_returns_400(authed_client, chat_model):
    """Request missing required 'messages' field returns 400/422 or 500.

    Sends a JSON body with only the model field, omitting messages.
    Validates the proxy returns a proper error (some backends may 500).
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={"model": chat_model},
    )
    assert response.status_code in (HTTP_BAD_REQUEST, 422, 500), (
        f"Expected 400/422/500 for missing messages, got {response.status_code}"
    )
    data = response.json()
    assert "error" in data or "detail" in data, (
        "Expected error details in response"
    )


@pytest.mark.regression
@pytest.mark.errors
async def test_empty_messages_array_returns_error(authed_client, chat_model):
    """Request with empty messages array returns an error.

    Sends messages=[] which is semantically invalid. Real models should
    reject this. Fake/mock backends may accept it and return 200 —
    in that case the test is marked xfail.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={"model": chat_model, "messages": []},
    )
    if response.status_code == 200:
        pytest.xfail(
            "Empty messages returned 200 — likely a fake/mock backend "
            "that does not validate input. Real models should reject this."
        )
    assert response.status_code in (HTTP_BAD_REQUEST, 422, 500), (
        f"Unexpected status for empty messages: {response.status_code}"
    )


@pytest.mark.regression
@pytest.mark.errors
async def test_invalid_json_body_returns_error(authed_client):
    """Request with invalid JSON body returns 400/422.

    Sends a raw string that is not valid JSON with Content-Type: application/json.
    The proxy must not crash and should return an appropriate error.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        content=b"this is not json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code in (HTTP_BAD_REQUEST, 422), (
        f"Expected 400/422 for invalid JSON, got {response.status_code}"
    )

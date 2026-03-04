"""Authentication and authorization tests for LiteLLM proxy."""

import pytest

from helpers.constants import HTTP_OK, HTTP_UNAUTHORIZED, HTTP_FORBIDDEN, SIMPLE_MESSAGES


@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.auth
async def test_smoke_valid_api_key(authed_client, chat_model):
    """POST /v1/chat/completions with a valid API key returns 200.

    Confirms the test API key is recognized and authorized to make
    chat completion requests through the proxy.
    """
    response = await authed_client.post(
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES},
    )
    assert response.status_code == HTTP_OK, (
        f"Valid key rejected with {response.status_code}: {response.text}"
    )


@pytest.mark.regression
@pytest.mark.auth
async def test_invalid_api_key_rejected(http_client, chat_model, invalid_api_key):
    """POST /v1/chat/completions with an invalid API key returns 401.

    Verifies the proxy enforces key validation and rejects unknown keys
    with an appropriate authentication error.
    """
    response = await http_client.post(
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES},
        headers={"Authorization": f"Bearer {invalid_api_key}"},
    )
    assert response.status_code == HTTP_UNAUTHORIZED, (
        f"Expected 401, got {response.status_code}: {response.text}"
    )


@pytest.mark.regression
@pytest.mark.auth
async def test_no_api_key_rejected(http_client, chat_model):
    """POST /v1/chat/completions with no Authorization header returns 401.

    Confirms the proxy does not allow anonymous access to LLM endpoints.
    """
    response = await http_client.post(
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES},
    )
    assert response.status_code == HTTP_UNAUTHORIZED, (
        f"Expected 401 for missing key, got {response.status_code}"
    )


@pytest.mark.regression
@pytest.mark.auth
async def test_master_key_has_admin_access(admin_client):
    """GET /v1/model/info with master key returns model metadata.

    Confirms the master key has admin-level access to management
    endpoints. Uses /v1/model/info which is admin-only and does not
    require the master key to be stored as a DB record.
    """
    response = await admin_client.get("/v1/model/info")
    assert response.status_code == HTTP_OK, (
        f"Master key admin access failed: {response.status_code}: {response.text}"
    )
    data = response.json()
    assert "data" in data, (
        f"Expected 'data' in model info response, got: {list(data.keys())}"
    )


@pytest.mark.regression
@pytest.mark.auth
async def test_non_admin_key_cannot_access_admin_endpoints(authed_client, test_api_key, master_key):
    """POST /key/generate with a non-admin key returns 403 or 401.

    Validates RBAC enforcement: regular API keys must not be able
    to invoke admin management endpoints like key generation.
    Skipped when test_api_key is the master key, since the master
    key has admin access by definition.
    """
    if test_api_key == master_key:
        pytest.skip("test_api_key is the master key — cannot test non-admin restriction")
    response = await authed_client.post(
        "/key/generate", json={"max_budget": 10.0}
    )
    assert response.status_code in (HTTP_UNAUTHORIZED, HTTP_FORBIDDEN), (
        f"Expected 401/403 for non-admin, got {response.status_code}"
    )

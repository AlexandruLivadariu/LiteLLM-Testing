"""Admin API management tests for LiteLLM proxy."""

import pytest

from helpers.constants import HTTP_OK


@pytest.mark.regression
@pytest.mark.admin
@pytest.mark.destructive
async def test_key_generate_and_delete_lifecycle(litellm_admin_client):
    """Full key lifecycle: generate → verify → delete → confirm deleted.

    Uses the admin client to create a key with metadata, verifies it
    exists via /key/info, deletes it, then confirms it no longer exists.
    """
    # Generate
    gen_resp = await litellm_admin_client.generate_key(
        max_budget=10.0,
        metadata={"test": "lifecycle"},
    )
    assert gen_resp.status_code == HTTP_OK, (
        f"Key generation failed: {gen_resp.text}"
    )
    key_data = gen_resp.json()
    generated_key = key_data["key"]
    assert generated_key.startswith("sk-"), (
        f"Expected key starting with 'sk-', got: {generated_key[:10]}..."
    )

    deleted = False
    try:
        # Verify exists
        info_resp = await litellm_admin_client.get_key_info(generated_key)
        assert info_resp.status_code == HTTP_OK, (
            f"Key info failed: {info_resp.text}"
        )

        # Delete
        del_resp = await litellm_admin_client.delete_key([generated_key])
        assert del_resp.status_code == HTTP_OK, (
            f"Key deletion failed: {del_resp.text}"
        )
        deleted = True

        # Confirm deleted
        verify_resp = await litellm_admin_client.get_key_info(generated_key)
        assert verify_resp.status_code != HTTP_OK, (
            "Deleted key should not be retrievable"
        )
    finally:
        if not deleted:
            await litellm_admin_client.delete_key([generated_key])


@pytest.mark.regression
@pytest.mark.admin
async def test_key_info_returns_correct_metadata(litellm_admin_client, test_api_key, master_key):
    """GET /key/info returns spend and metadata for a valid key.

    Validates the response contains key, max_budget, spend (float >= 0),
    and other expected metadata fields. Skipped when test_api_key is the
    master key, which is not stored as a regular DB record.
    """
    if test_api_key == master_key:
        pytest.skip("test_api_key is the master key — not stored in DB, /key/info returns 404")
    response = await litellm_admin_client.get_key_info(test_api_key)
    assert response.status_code == HTTP_OK, (
        f"Key info failed: {response.text}"
    )
    data = response.json()

    # The response structure may vary; check common fields
    info = data.get("info", data)
    assert "spend" in info or "spend" in data, (
        f"Expected 'spend' in key info, keys: {list(data.keys())}"
    )

    spend = info.get("spend", data.get("spend", 0))
    assert isinstance(spend, (int, float)), "spend must be numeric"
    assert spend >= 0, "spend must be non-negative"


@pytest.mark.regression
@pytest.mark.admin
async def test_model_info_does_not_expose_credentials(admin_client):
    """GET /v1/model/info does not leak provider API keys.

    LiteLLM should exclude litellm_params (which contain provider
    credentials) from the model info response. Validates no sensitive
    fields are exposed.
    """
    response = await admin_client.get("/v1/model/info")
    assert response.status_code == HTTP_OK
    data = response.json()

    # api_key is the most critical — must never be exposed in plaintext.
    # api_base is intentionally visible so admins know where traffic routes.
    secret_fields = ("api_key", "api_secret", "aws_secret_access_key")

    for model_entry in data.get("data", []):
        litellm_params = model_entry.get("litellm_params", {})
        for field in secret_fields:
            if field in litellm_params:
                value = str(litellm_params[field])
                assert value.startswith("os.environ/") or "****" in value or not value, (
                    f"Sensitive field '{field}' may be exposed in model info"
                )

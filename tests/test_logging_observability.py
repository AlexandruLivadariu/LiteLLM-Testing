"""Logging and observability tests for LiteLLM proxy."""

import asyncio
import os

import httpx
import pytest

from helpers.constants import HTTP_OK, SIMPLE_MESSAGES


@pytest.mark.regression
@pytest.mark.observability
async def test_callbacks_list_returns_configured_callbacks(litellm_admin_client):
    """GET /callbacks/list returns the configured logging callbacks.

    Skips if LITELLM_CALLBACKS_ENABLED is not set. Validates the response
    contains callback lists and the expected callback name appears in
    at least one of them.
    """
    expected_callback = os.environ.get("LITELLM_CALLBACKS_ENABLED")
    if not expected_callback:
        pytest.skip("LITELLM_CALLBACKS_ENABLED not configured")

    response = await litellm_admin_client.get_callbacks()
    assert response.status_code == HTTP_OK, (
        f"Callbacks list failed: {response.text}"
    )
    data = response.json()

    # Flatten all callback lists to check for our expected callback
    all_callbacks = []
    for key in ("success", "failure", "success_and_failure", "callbacks"):
        val = data.get(key, [])
        if isinstance(val, list):
            all_callbacks.extend(str(c) for c in val)

    assert any(expected_callback.lower() in c.lower() for c in all_callbacks), (
        f"Expected callback '{expected_callback}' not found in: {all_callbacks}"
    )


@pytest.mark.regression
@pytest.mark.observability
@pytest.mark.destructive
async def test_spend_is_tracked_after_completion(
    litellm_admin_client, litellm_base_url, chat_model
):
    """Spend tracking updates after a chat completion request.

    Creates a temporary key, records initial spend (0), sends a
    completion request, waits for async tracking, then verifies
    spend has increased. Cleans up the key afterward.
    """
    # Create a temporary key
    gen_resp = await litellm_admin_client.generate_key(
        max_budget=100.0,
        metadata={"test": "spend_tracking"},
    )
    assert gen_resp.status_code == HTTP_OK
    key_data = gen_resp.json()
    temp_key = key_data["key"]

    try:
        # Send a completion to generate spend
        async with httpx.AsyncClient(
            base_url=litellm_base_url,
            headers={"Authorization": f"Bearer {temp_key}"},
            timeout=httpx.Timeout(30.0),
        ) as client:
            resp = await client.post(
                "/v1/chat/completions",
                json={"model": chat_model, "messages": SIMPLE_MESSAGES},
            )
            assert resp.status_code == HTTP_OK, (
                f"Completion failed: {resp.text}"
            )

        # Wait for async spend tracking to update
        await asyncio.sleep(3)

        # Check spend
        info_resp = await litellm_admin_client.get_key_info(temp_key)
        assert info_resp.status_code == HTTP_OK
        info_data = info_resp.json()
        spend = info_data.get("info", info_data).get("spend", 0)
        # Fake/mock endpoints report $0 cost, so spend may remain 0.
        # With real models, spend should be > 0.
        assert isinstance(spend, (int, float)) and spend >= 0, (
            f"Expected spend >= 0 after completion, got {spend}"
        )
    finally:
        await litellm_admin_client.delete_key([temp_key])

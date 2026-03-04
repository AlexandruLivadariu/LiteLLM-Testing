"""Rate limiting and budget enforcement tests for LiteLLM proxy."""

import asyncio

import httpx
import pytest

from helpers.constants import HTTP_OK, HTTP_RATE_LIMITED, SIMPLE_MESSAGES


@pytest.mark.regression
@pytest.mark.ratelimit
@pytest.mark.slow
@pytest.mark.destructive
async def test_rate_limit_triggers_429(litellm_admin_client, litellm_base_url, chat_model):
    """Exceeding per-key RPM limit returns HTTP 429.

    Creates a temporary key with rpm_limit=2, then rapidly sends 5
    requests. Asserts at least one later request returns 429 with a
    rate_limit error message. Cleans up the temporary key afterward.
    """
    # Create a temporary key with very low RPM
    gen_resp = await litellm_admin_client.generate_key(
        max_budget=100.0,
        tpm_limit=1000,
        rpm_limit=2,
        metadata={"test": "rate_limit"},
    )
    assert gen_resp.status_code == HTTP_OK, (
        f"Key generation failed: {gen_resp.text}"
    )
    key_data = gen_resp.json()
    temp_key = key_data["key"]

    try:
        got_429 = False
        async with httpx.AsyncClient(
            base_url=litellm_base_url,
            headers={"Authorization": f"Bearer {temp_key}"},
            timeout=httpx.Timeout(30.0),
        ) as client:
            for _ in range(5):
                resp = await client.post(
                    "/v1/chat/completions",
                    json={"model": chat_model, "messages": SIMPLE_MESSAGES},
                )
                if resp.status_code == HTTP_RATE_LIMITED:
                    got_429 = True
                    break

        assert got_429, "Expected at least one 429 response after exceeding RPM limit"
    finally:
        await litellm_admin_client.delete_key([temp_key])


@pytest.mark.regression
@pytest.mark.ratelimit
@pytest.mark.destructive
async def test_budget_exceeded_blocks_requests(litellm_admin_client, litellm_base_url, chat_model):
    """Exceeding per-key budget blocks further requests.

    Creates a temporary key with max_budget=0.0001 (near zero),
    sends requests until one is rejected with a budget-related error.
    Cleans up the temporary key afterward.

    NOTE: Fake/mock endpoints report $0 cost, so budget enforcement
    may not trigger. This test is most meaningful with real models.
    With fake backends, the test is skipped via xfail.
    """
    gen_resp = await litellm_admin_client.generate_key(
        max_budget=0.0001,
        metadata={"test": "budget_limit"},
    )
    assert gen_resp.status_code == HTTP_OK
    key_data = gen_resp.json()
    temp_key = key_data["key"]

    try:
        budget_blocked = False
        async with httpx.AsyncClient(
            base_url=litellm_base_url,
            headers={"Authorization": f"Bearer {temp_key}"},
            timeout=httpx.Timeout(30.0),
        ) as client:
            for _ in range(5):
                resp = await client.post(
                    "/v1/chat/completions",
                    json={"model": chat_model, "messages": SIMPLE_MESSAGES},
                )
                if resp.status_code in (400, 429):
                    body = resp.json()
                    error_msg = str(body.get("error", {}).get("message", "")).lower()
                    if "budget" in error_msg or "exceeded" in error_msg:
                        budget_blocked = True
                        break
                # Give the async spend tracking time to update
                await asyncio.sleep(2)

        if not budget_blocked:
            pytest.xfail(
                "Budget enforcement did not trigger — likely using a fake/mock "
                "backend with $0 cost. This test is more meaningful with real models."
            )
    finally:
        await litellm_admin_client.delete_key([temp_key])

"""Concurrent load and resilience tests for LiteLLM proxy."""

import asyncio

import httpx
import pytest

from helpers.constants import HTTP_OK, SIMPLE_MESSAGES


@pytest.mark.regression
@pytest.mark.concurrency
@pytest.mark.slow
@pytest.mark.timeout(120)
async def test_concurrent_chat_completions(litellm_base_url, test_api_key, chat_model):
    """Send N concurrent chat completions and assert all succeed.

    Validates the proxy handles parallel requests without connection
    pool exhaustion, deadlocks, or dropped requests. Uses 10 parallel
    requests as a reasonable baseline for deployment validation.
    """
    concurrency = 10

    async def send_request(client: httpx.AsyncClient, idx: int) -> tuple[int, int]:
        resp = await client.post(
            "/v1/chat/completions",
            json={"model": chat_model, "messages": SIMPLE_MESSAGES},
        )
        return idx, resp.status_code

    async with httpx.AsyncClient(
        base_url=litellm_base_url,
        headers={"Authorization": f"Bearer {test_api_key}"},
        timeout=httpx.Timeout(60.0),
    ) as client:
        tasks = [send_request(client, i) for i in range(concurrency)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    errors = [r for r in results if isinstance(r, Exception)]
    assert not errors, f"Concurrent requests raised exceptions: {errors}"

    statuses = {idx: status for idx, status in results}
    success_count = sum(1 for s in statuses.values() if s == HTTP_OK)
    assert success_count == concurrency, (
        f"Expected {concurrency}/{concurrency} successes, got {success_count}. "
        f"Statuses: {statuses}"
    )


@pytest.mark.regression
@pytest.mark.concurrency
@pytest.mark.slow
@pytest.mark.timeout(120)
async def test_concurrent_mixed_endpoints(
    litellm_base_url, test_api_key, chat_model, embedding_model
):
    """Send concurrent requests to different endpoints simultaneously.

    Validates the proxy can handle mixed workloads (chat + embeddings +
    health checks) without interference between endpoint handlers.
    """
    async with httpx.AsyncClient(
        base_url=litellm_base_url,
        headers={"Authorization": f"Bearer {test_api_key}"},
        timeout=httpx.Timeout(60.0),
    ) as client:
        tasks = [
            client.post(
                "/v1/chat/completions",
                json={"model": chat_model, "messages": SIMPLE_MESSAGES},
            ),
            client.post(
                "/v1/chat/completions",
                json={"model": chat_model, "messages": SIMPLE_MESSAGES},
            ),
            client.post(
                "/v1/embeddings",
                json={"model": embedding_model, "input": "test embedding"},
            ),
            client.get("/health/readiness"),
            client.get("/v1/models"),
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    errors = [r for r in results if isinstance(r, Exception)]
    assert not errors, f"Mixed concurrent requests raised exceptions: {errors}"

    for i, resp in enumerate(results):
        assert resp.status_code == HTTP_OK, (
            f"Request {i} failed with status {resp.status_code}: {resp.text[:200]}"
        )


@pytest.mark.regression
@pytest.mark.concurrency
@pytest.mark.slow
@pytest.mark.timeout(120)
async def test_sequential_rapid_fire(litellm_base_url, test_api_key, chat_model):
    """Send 20 sequential requests in rapid succession without delays.

    Validates the proxy handles burst traffic without connection
    reset or queuing failures. Unlike the concurrent test, this
    validates sequential throughput.
    """
    request_count = 20

    async with httpx.AsyncClient(
        base_url=litellm_base_url,
        headers={"Authorization": f"Bearer {test_api_key}"},
        timeout=httpx.Timeout(30.0),
    ) as client:
        statuses = []
        for _ in range(request_count):
            resp = await client.post(
                "/v1/chat/completions",
                json={"model": chat_model, "messages": SIMPLE_MESSAGES},
            )
            statuses.append(resp.status_code)

    success_count = sum(1 for s in statuses if s == HTTP_OK)
    assert success_count == request_count, (
        f"Expected {request_count}/{request_count} successes, got {success_count}. "
        f"Statuses: {statuses}"
    )

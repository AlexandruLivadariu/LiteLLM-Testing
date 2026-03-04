"""Latency and performance validation tests for LiteLLM proxy."""

import time

import pytest

from helpers.constants import HTTP_OK, SIMPLE_MESSAGES


@pytest.mark.regression
@pytest.mark.latency
@pytest.mark.timeout(30)
async def test_health_endpoint_latency(http_client):
    """Health endpoints respond within 2 seconds.

    Health probes are used by Kubernetes and load balancers. They must
    respond quickly to avoid false-positive unhealthy signals.
    """
    max_latency_seconds = 2.0

    start = time.monotonic()
    response = await http_client.get("/health/liveliness")
    elapsed = time.monotonic() - start

    assert response.status_code == HTTP_OK
    assert elapsed < max_latency_seconds, (
        f"Health endpoint took {elapsed:.2f}s, expected < {max_latency_seconds}s"
    )


@pytest.mark.regression
@pytest.mark.latency
@pytest.mark.timeout(30)
async def test_readiness_endpoint_latency(http_client):
    """Readiness endpoint responds within 5 seconds.

    Readiness checks involve a database query, so allow more headroom
    than the simple liveness probe.
    """
    max_latency_seconds = 5.0

    start = time.monotonic()
    response = await http_client.get("/health/readiness")
    elapsed = time.monotonic() - start

    assert response.status_code == HTTP_OK
    assert elapsed < max_latency_seconds, (
        f"Readiness endpoint took {elapsed:.2f}s, expected < {max_latency_seconds}s"
    )


@pytest.mark.regression
@pytest.mark.latency
@pytest.mark.timeout(60)
async def test_model_list_latency(authed_client):
    """Model list endpoint responds within 5 seconds.

    /v1/models is called frequently by client SDKs for model discovery.
    Slow responses here degrade the overall user experience.
    """
    max_latency_seconds = 5.0

    start = time.monotonic()
    response = await authed_client.get("/v1/models")
    elapsed = time.monotonic() - start

    assert response.status_code == HTTP_OK
    assert elapsed < max_latency_seconds, (
        f"Model list took {elapsed:.2f}s, expected < {max_latency_seconds}s"
    )


@pytest.mark.regression
@pytest.mark.latency
@pytest.mark.timeout(60)
async def test_chat_completion_latency(authed_client, chat_model):
    """Chat completion responds within 30 seconds.

    Validates the proxy + backend round-trip stays within the configured
    request_timeout. This is a sanity check — actual SLA thresholds
    depend on the backend provider.
    """
    max_latency_seconds = 30.0

    start = time.monotonic()
    response = await authed_client.post(
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES},
    )
    elapsed = time.monotonic() - start

    assert response.status_code == HTTP_OK
    assert elapsed < max_latency_seconds, (
        f"Chat completion took {elapsed:.2f}s, expected < {max_latency_seconds}s"
    )


@pytest.mark.regression
@pytest.mark.latency
@pytest.mark.timeout(60)
async def test_time_to_first_byte_streaming(authed_client, chat_model):
    """Streaming response delivers first byte within 10 seconds.

    Time-to-first-byte (TTFB) is the most important latency metric for
    streaming UIs. Users perceive responsiveness based on how quickly
    the first token appears.
    """
    max_ttfb_seconds = 10.0

    start = time.monotonic()
    async with authed_client.stream(
        "POST",
        "/v1/chat/completions",
        json={"model": chat_model, "messages": SIMPLE_MESSAGES, "stream": True},
    ) as response:
        assert response.status_code == HTTP_OK

        # Read just the first line to measure TTFB
        async for line in response.aiter_lines():
            if line.strip().startswith("data: "):
                break

        ttfb = time.monotonic() - start

    assert ttfb < max_ttfb_seconds, (
        f"Time-to-first-byte was {ttfb:.2f}s, expected < {max_ttfb_seconds}s"
    )

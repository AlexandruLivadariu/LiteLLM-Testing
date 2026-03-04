"""Health and connectivity tests for LiteLLM proxy."""

import warnings

import pytest

from helpers.constants import HTTP_OK


@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.timeout(10)
async def test_smoke_health_readiness(http_client):
    """GET /health/readiness returns 200 with status 'connected'.

    This is the most fundamental check — validates the proxy is running
    and its database connection is healthy. If this fails, the proxy
    is not operational.
    """
    response = await http_client.get("/health/readiness")
    assert response.status_code == HTTP_OK
    data = response.json()
    assert data.get("status") == "connected", (
        f"Expected status 'connected', got {data}"
    )


@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.timeout(10)
async def test_smoke_health_liveness(http_client):
    """GET /health/liveliness returns 200 with 'I'm alive!'.

    Validates the Kubernetes liveness probe endpoint. This endpoint
    confirms the proxy process is running (not that backends are healthy).
    """
    response = await http_client.get("/health/liveliness")
    assert response.status_code == HTTP_OK
    assert "alive" in response.text.lower(), (
        f"Expected liveness response, got: {response.text}"
    )


@pytest.mark.regression
@pytest.mark.slow
@pytest.mark.timeout(120)
async def test_health_full_model_check(admin_client, all_chat_models):
    """GET /health with master key returns per-model health status.

    Makes actual LLM calls to each configured model to verify
    they are reachable. Asserts at least one healthy endpoint exists.
    Logs warnings for unhealthy models (degraded, not broken).
    """
    response = await admin_client.get("/health")
    assert response.status_code == HTTP_OK
    data = response.json()

    healthy = data.get("healthy_endpoints", [])
    unhealthy = data.get("unhealthy_endpoints", [])

    assert isinstance(healthy, list), "healthy_endpoints must be a list"
    assert isinstance(unhealthy, list), "unhealthy_endpoints must be a list"
    assert len(healthy) > 0, (
        f"No healthy endpoints found. Unhealthy: {unhealthy}"
    )

    if unhealthy:
        for endpoint in unhealthy:
            warnings.warn(f"Unhealthy endpoint detected: {endpoint}")

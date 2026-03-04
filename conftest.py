"""Root-level pytest configuration: fixtures, CLI options, and environment loading."""

from __future__ import annotations

import asyncio
import os
import sys

import dotenv
import httpx
import openai
import pytest

# Windows ProactorEventLoop doesn't handle cleanup of session-scoped async
# fixtures gracefully. Use the Selector policy instead.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from helpers.client import LiteLLMClient


# ---------------------------------------------------------------------------
# CLI options
# ---------------------------------------------------------------------------

def pytest_addoption(parser):
    parser.addoption(
        "--env",
        default="default",
        help="Environment to test against: default, staging, production",
    )
    parser.addoption(
        "--run-destructive",
        action="store_true",
        default=False,
        help="Run tests that create/modify/delete proxy resources (keys, teams)",
    )


# ---------------------------------------------------------------------------
# Hooks
# ---------------------------------------------------------------------------

def pytest_configure(config):
    env_name = config.getoption("--env")
    env_file = ".env" if env_name == "default" else f".env.{env_name}"
    dotenv.load_dotenv(env_file, override=True)


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--run-destructive"):
        skip_destructive = pytest.mark.skip(reason="need --run-destructive to run")
        for item in items:
            if "destructive" in item.keywords:
                item.add_marker(skip_destructive)


# ---------------------------------------------------------------------------
# Environment variable fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def litellm_base_url() -> str:
    url = os.environ.get("LITELLM_PROXY_BASE_URL", "http://localhost:4000")
    return url.rstrip("/")


@pytest.fixture(scope="session")
def master_key() -> str:
    key = os.environ.get("LITELLM_MASTER_KEY")
    if not key:
        pytest.fail("LITELLM_MASTER_KEY environment variable is required")
    return key


@pytest.fixture(scope="session")
def test_api_key() -> str:
    key = os.environ.get("LITELLM_TEST_API_KEY")
    if not key:
        pytest.fail("LITELLM_TEST_API_KEY environment variable is required")
    return key


@pytest.fixture(scope="session")
def invalid_api_key() -> str:
    return os.environ.get("LITELLM_INVALID_API_KEY", "sk-invalid-00000000")


# ---------------------------------------------------------------------------
# Model fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def chat_model() -> str:
    models = os.environ.get("LITELLM_CHAT_MODELS", "gpt-4o")
    return models.split(",")[0].strip()


@pytest.fixture(scope="session")
def all_chat_models() -> list[str]:
    models = os.environ.get("LITELLM_CHAT_MODELS", "gpt-4o")
    return [m.strip() for m in models.split(",") if m.strip()]


@pytest.fixture(scope="session")
def embedding_model() -> str:
    models = os.environ.get("LITELLM_EMBEDDING_MODELS", "text-embedding-3-small")
    return models.split(",")[0].strip()


@pytest.fixture(scope="session")
def image_model() -> str | None:
    models = os.environ.get("LITELLM_IMAGE_MODELS", "")
    if not models.strip():
        return None
    return models.split(",")[0].strip()


# ---------------------------------------------------------------------------
# HTTP client fixtures (httpx)
# ---------------------------------------------------------------------------

@pytest.fixture
async def http_client(litellm_base_url) -> httpx.AsyncClient:
    client = httpx.AsyncClient(
        base_url=litellm_base_url, timeout=httpx.Timeout(30.0)
    )
    yield client
    try:
        await client.aclose()
    except RuntimeError:
        pass  # event loop already closed on Windows teardown


@pytest.fixture
async def authed_client(litellm_base_url, test_api_key) -> httpx.AsyncClient:
    client = httpx.AsyncClient(
        base_url=litellm_base_url,
        headers={"Authorization": f"Bearer {test_api_key}"},
        timeout=httpx.Timeout(30.0),
    )
    yield client
    try:
        await client.aclose()
    except RuntimeError:
        pass


@pytest.fixture
async def admin_client(litellm_base_url, master_key) -> httpx.AsyncClient:
    client = httpx.AsyncClient(
        base_url=litellm_base_url,
        headers={"Authorization": f"Bearer {master_key}"},
        timeout=httpx.Timeout(30.0),
    )
    yield client
    try:
        await client.aclose()
    except RuntimeError:
        pass


# ---------------------------------------------------------------------------
# LiteLLMClient fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
async def litellm_client(litellm_base_url, test_api_key) -> LiteLLMClient:
    client = LiteLLMClient(litellm_base_url, test_api_key)
    yield client
    try:
        await client.close()
    except RuntimeError:
        pass


@pytest.fixture
async def litellm_admin_client(litellm_base_url, master_key) -> LiteLLMClient:
    client = LiteLLMClient(litellm_base_url, master_key)
    yield client
    try:
        await client.close()
    except RuntimeError:
        pass


# ---------------------------------------------------------------------------
# OpenAI SDK fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def openai_client(litellm_base_url, test_api_key) -> openai.OpenAI:
    client = openai.OpenAI(
        base_url=f"{litellm_base_url}/v1",
        api_key=test_api_key,
    )
    yield client
    client.close()


@pytest.fixture(scope="session")
def async_openai_client(litellm_base_url, test_api_key) -> openai.AsyncOpenAI:
    client = openai.AsyncOpenAI(
        base_url=f"{litellm_base_url}/v1",
        api_key=test_api_key,
    )
    yield client
    client.close()


# ---------------------------------------------------------------------------
# Key lifecycle fixture (for destructive tests)
# ---------------------------------------------------------------------------

@pytest.fixture
async def generated_test_key(litellm_admin_client):
    """Create a temporary API key and clean it up after the test."""
    resp = await litellm_admin_client.generate_key(
        max_budget=100.0,
        metadata={"purpose": "test-fixture"},
    )
    assert resp.status_code == 200, f"Key generation failed: {resp.text}"
    key = resp.json()["key"]
    yield key
    try:
        await litellm_admin_client.delete_key([key])
    except RuntimeError:
        pass

"""HTTP client wrapper for LiteLLM proxy API interactions."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

import httpx


class LiteLLMClient:
    """Thin wrapper around httpx for LiteLLM proxy API calls."""

    def __init__(self, base_url: str, api_key: str, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=httpx.Timeout(self.timeout),
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # --- Health endpoints ---

    async def get_health(self) -> httpx.Response:
        client = await self._get_client()
        return await client.get("/health")

    async def get_readiness(self) -> httpx.Response:
        client = await self._get_client()
        return await client.get("/health/readiness")

    async def get_liveness(self) -> httpx.Response:
        client = await self._get_client()
        return await client.get("/health/liveliness")

    # --- Chat completions ---

    async def chat_completion(
        self, model: str, messages: list[dict], **kwargs: Any
    ) -> httpx.Response:
        """Non-streaming chat completion. For streaming, use stream_chat_completion()."""
        client = await self._get_client()
        payload = {"model": model, "messages": messages, "stream": False, **kwargs}
        return await client.post("/v1/chat/completions", json=payload)

    @asynccontextmanager
    async def stream_chat_completion(
        self, model: str, messages: list[dict], **kwargs: Any
    ):
        """Context manager for streaming chat completions — ensures connection cleanup."""
        client = await self._get_client()
        payload = {"model": model, "messages": messages, "stream": True, **kwargs}
        req = client.build_request("POST", "/v1/chat/completions", json=payload)
        response = await client.send(req, stream=True)
        try:
            yield response
        finally:
            await response.aclose()

    # --- Embeddings ---

    async def embedding(
        self, model: str, input: str | list[str], **kwargs: Any
    ) -> httpx.Response:
        client = await self._get_client()
        payload = {"model": model, "input": input, **kwargs}
        return await client.post("/v1/embeddings", json=payload)

    # --- Image generation ---

    async def image_generation(
        self, model: str, prompt: str, **kwargs: Any
    ) -> httpx.Response:
        client = await self._get_client()
        payload = {"model": model, "prompt": prompt, **kwargs}
        return await client.post("/v1/images/generations", json=payload)

    # --- Models ---

    async def get_models(self) -> httpx.Response:
        client = await self._get_client()
        return await client.get("/v1/models")

    async def get_model_info(self) -> httpx.Response:
        client = await self._get_client()
        return await client.get("/v1/model/info")

    # --- Key management ---

    async def generate_key(self, **params: Any) -> httpx.Response:
        client = await self._get_client()
        return await client.post("/key/generate", json=params)

    async def delete_key(self, keys: list[str]) -> httpx.Response:
        client = await self._get_client()
        return await client.post("/key/delete", json={"keys": keys})

    async def get_key_info(self, key: str) -> httpx.Response:
        client = await self._get_client()
        return await client.get("/key/info", params={"key": key})

    # --- Team management ---

    async def create_team(self, **params: Any) -> httpx.Response:
        client = await self._get_client()
        return await client.post("/team/new", json=params)

    # --- Observability ---

    async def get_callbacks(self) -> httpx.Response:
        client = await self._get_client()
        return await client.get("/callbacks/list")

    async def get_spend_logs(self, **params: Any) -> httpx.Response:
        client = await self._get_client()
        return await client.get("/spend/logs", params=params)

    # --- Raw HTTP ---

    async def raw_post(
        self, path: str, data: Any = None, headers: dict | None = None
    ) -> httpx.Response:
        client = await self._get_client()
        kwargs: dict[str, Any] = {}
        if isinstance(data, (dict, list)):
            kwargs["json"] = data
        elif isinstance(data, str):
            kwargs["content"] = data
        if headers:
            kwargs["headers"] = headers
        return await client.post(path, **kwargs)

    async def raw_get(self, path: str, **params: Any) -> httpx.Response:
        client = await self._get_client()
        return await client.get(path, params=params)

    # --- SSE streaming helper ---

    @staticmethod
    async def iter_sse(response: httpx.Response) -> AsyncGenerator[dict, None]:
        """Yield parsed SSE data chunks from a streaming response."""
        async for line in response.aiter_lines():
            line = line.strip()
            if not line or not line.startswith("data: "):
                continue
            data_str = line[len("data: "):]
            if data_str == "[DONE]":
                return
            try:
                yield json.loads(data_str)
            except json.JSONDecodeError:
                continue

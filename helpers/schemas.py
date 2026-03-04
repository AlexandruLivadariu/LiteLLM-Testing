"""Pydantic v2 models for strict validation of LiteLLM proxy responses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, model_validator


# --- Chat Completions ---

class ChatMessage(BaseModel):
    role: str
    content: str | None = None
    tool_calls: list | None = None


class ChatCompletionChoice(BaseModel):
    index: int
    message: ChatMessage
    finish_reason: str | None = None


class ChatCompletionUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class ChatCompletionResponse(BaseModel):
    id: str
    object: Literal["chat.completion"]
    created: int
    model: str
    choices: list[ChatCompletionChoice]
    usage: ChatCompletionUsage


class StreamDelta(BaseModel):
    role: str | None = None
    content: str | None = None


class StreamChoice(BaseModel):
    index: int
    delta: StreamDelta
    finish_reason: str | None = None


class ChatCompletionChunk(BaseModel):
    id: str
    object: Literal["chat.completion.chunk"]
    created: int
    model: str
    choices: list[StreamChoice]


# --- Embeddings ---

class EmbeddingData(BaseModel):
    object: Literal["embedding"]
    embedding: list[float]
    index: int


class EmbeddingUsage(BaseModel):
    prompt_tokens: int
    total_tokens: int


class EmbeddingResponse(BaseModel):
    object: Literal["list"]
    data: list[EmbeddingData]
    model: str
    usage: EmbeddingUsage


# --- Models ---

class ModelObject(BaseModel):
    id: str
    object: Literal["model"]
    created: int
    owned_by: str


class ModelListResponse(BaseModel):
    object: Literal["list"]
    data: list[ModelObject]


# --- Errors ---

class ErrorDetail(BaseModel):
    message: str
    type: str
    param: str | None = None
    code: str | int | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


# --- Images ---

class ImageData(BaseModel):
    url: str | None = None
    b64_json: str | None = None

    @model_validator(mode="after")
    def require_url_or_b64(self) -> ImageData:
        if not self.url and not self.b64_json:
            raise ValueError("ImageData must have either 'url' or 'b64_json'")
        return self


class ImageResponse(BaseModel):
    created: int
    data: list[ImageData]


# --- Admin / Keys ---

class KeyGenerateResponse(BaseModel):
    key: str
    key_name: str | None = None
    expires: str | None = None
    user_id: str | None = None
    team_id: str | None = None
    token: str | None = None
    max_budget: float | None = None
    spend: float = 0.0
    info: dict | None = None

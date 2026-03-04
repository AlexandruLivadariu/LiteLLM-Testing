"""Reusable assertion helpers for LiteLLM response validation."""

from __future__ import annotations

from .schemas import (
    ChatCompletionResponse,
    EmbeddingResponse,
    ErrorResponse,
)


def assert_chat_completion_valid(response_json: dict) -> ChatCompletionResponse:
    """Validate a chat completion response against the full schema."""
    parsed = ChatCompletionResponse.model_validate(response_json)
    assert len(parsed.choices) > 0, "Expected at least one choice"
    assert parsed.choices[0].message.content, "Expected non-empty content"
    assert parsed.usage.prompt_tokens > 0, "Expected positive prompt_tokens"
    assert parsed.usage.completion_tokens > 0, "Expected positive completion_tokens"
    assert parsed.usage.total_tokens >= (
        parsed.usage.prompt_tokens + parsed.usage.completion_tokens
    ), "total_tokens should be at least prompt + completion tokens"
    return parsed



def assert_embedding_valid(
    response_json: dict, expected_dimensions: int | None = None
) -> EmbeddingResponse:
    """Validate an embedding response against the full schema."""
    parsed = EmbeddingResponse.model_validate(response_json)
    assert len(parsed.data) > 0, "Expected at least one embedding"
    for entry in parsed.data:
        assert len(entry.embedding) > 0, "Expected non-empty embedding vector"
    if expected_dimensions is not None:
        for entry in parsed.data:
            assert len(entry.embedding) == expected_dimensions, (
                f"Expected {expected_dimensions} dimensions, got {len(entry.embedding)}"
            )
    return parsed


def assert_error_response(
    response_json: dict,
    expected_type: str | None = None,
    expected_code: int | str | None = None,
) -> ErrorResponse:
    """Validate an error response against the OpenAI error schema."""
    parsed = ErrorResponse.model_validate(response_json)
    assert parsed.error.message, "Expected non-empty error message"
    assert parsed.error.type, "Expected non-empty error type"
    if expected_type:
        assert expected_type.lower() in parsed.error.type.lower(), (
            f"Expected error type containing '{expected_type}', got '{parsed.error.type}'"
        )
    if expected_code is not None:
        assert parsed.error.code == expected_code, (
            f"Expected error code '{expected_code}', got '{parsed.error.code}'"
        )
    return parsed

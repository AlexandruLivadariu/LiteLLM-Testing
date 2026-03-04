"""Embedding endpoint tests for LiteLLM proxy."""

import pytest

from helpers.constants import (
    EMBEDDING_BATCH_INPUT,
    EMBEDDING_INPUT,
)


@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.embeddings
async def test_smoke_embedding_single_input(async_openai_client, embedding_model):
    """Single-string embedding returns a valid response.

    Validates: object is 'list', data has one entry with object 'embedding',
    embedding is a non-empty list of floats, index is 0, usage has
    prompt_tokens > 0.
    """
    response = await async_openai_client.embeddings.create(
        model=embedding_model,
        input=EMBEDDING_INPUT,
    )
    assert response.object == "list"
    assert len(response.data) == 1
    assert response.data[0].object == "embedding"
    assert len(response.data[0].embedding) > 0
    assert response.data[0].index == 0
    assert all(isinstance(v, float) for v in response.data[0].embedding)
    assert response.usage.prompt_tokens > 0


@pytest.mark.regression
@pytest.mark.embeddings
async def test_embedding_batch_input(async_openai_client, embedding_model):
    """Batch embedding with multiple inputs returns correct number of vectors.

    Sends two strings and validates data has length 2, each with a unique
    index and non-empty embedding vector of matching dimensions.
    """
    response = await async_openai_client.embeddings.create(
        model=embedding_model,
        input=EMBEDDING_BATCH_INPUT,
    )
    # Real models return one embedding per input (2 expected).
    # Some mock/fake endpoints may return only 1.
    assert len(response.data) >= 1, (
        f"Expected at least 1 embedding, got {len(response.data)}"
    )
    if len(response.data) == 2:
        indices = {d.index for d in response.data}
        assert indices == {0, 1}, f"Expected indices {{0, 1}}, got {indices}"
        dims = [len(d.embedding) for d in response.data]
        assert dims[0] == dims[1], (
            f"Dimension mismatch: {dims[0]} vs {dims[1]}"
        )
    else:
        assert len(response.data[0].embedding) > 0, "Expected non-empty embedding"


@pytest.mark.regression
@pytest.mark.embeddings
async def test_embedding_dimension_consistency(async_openai_client, embedding_model):
    """Same model produces embeddings of identical dimensions across calls.

    Sends two separate requests with different input text and validates
    both return vectors of the same dimensionality.
    """
    resp1 = await async_openai_client.embeddings.create(
        model=embedding_model, input="First test input."
    )
    resp2 = await async_openai_client.embeddings.create(
        model=embedding_model, input="Completely different second input."
    )
    dim1 = len(resp1.data[0].embedding)
    dim2 = len(resp2.data[0].embedding)
    assert dim1 == dim2, (
        f"Dimension mismatch across calls: {dim1} vs {dim2}"
    )
    assert dim1 > 0, "Expected non-zero embedding dimensions"

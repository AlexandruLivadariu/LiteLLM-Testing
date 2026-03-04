"""Model management and routing tests for LiteLLM proxy."""

import pytest

from helpers.constants import HTTP_OK, SIMPLE_MESSAGES
from helpers.schemas import ModelListResponse


@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.models
async def test_smoke_model_list(authed_client, chat_model):
    """GET /v1/models returns a list containing the configured chat model.

    Validates: object is 'list', data is non-empty, each item has id,
    object='model', created (int), owned_by. The primary chat model
    must appear in the model IDs.
    """
    response = await authed_client.get("/v1/models")
    assert response.status_code == HTTP_OK
    data = response.json()
    parsed = ModelListResponse.model_validate(data)
    assert len(parsed.data) > 0, "Expected at least one model"

    model_ids = {m.id for m in parsed.data}
    assert chat_model in model_ids, (
        f"Primary chat model '{chat_model}' not found in model list: {model_ids}"
    )


@pytest.mark.regression
@pytest.mark.models
async def test_model_info_returns_metadata(admin_client):
    """GET /v1/model/info returns model metadata with cost info.

    Validates each model entry has model_name (string) and model_info (dict).
    If cost fields are present, they must be non-negative floats.
    """
    response = await admin_client.get("/v1/model/info")
    assert response.status_code == HTTP_OK
    data = response.json()
    assert "data" in data, "Expected 'data' key in model info response"
    assert len(data["data"]) > 0, "Expected at least one model in info"

    for model_entry in data["data"]:
        assert "model_name" in model_entry, "Missing model_name"
        model_info = model_entry.get("model_info", {})
        assert isinstance(model_info, dict), "model_info must be a dict"

        for cost_field in ("input_cost_per_token", "output_cost_per_token"):
            if cost_field in model_info:
                assert isinstance(model_info[cost_field], (int, float)), (
                    f"{cost_field} must be numeric"
                )
                assert model_info[cost_field] >= 0, (
                    f"{cost_field} must be non-negative"
                )


@pytest.mark.regression
@pytest.mark.models
async def test_model_aliases_resolve(authed_client, chat_model):
    """Model aliases (if configured) resolve to working models.

    Fetches the model list and checks for any model IDs that differ
    from the primary chat model. If found, sends a completion request
    using one to validate alias routing works.
    """
    response = await authed_client.get("/v1/models")
    data = response.json()
    model_ids = [m["id"] for m in data.get("data", [])]

    # Find a model ID different from the primary to test routing
    other_models = [m for m in model_ids if m != chat_model]
    if not other_models:
        pytest.skip("No alternative models available to test alias resolution")

    # Test the first alternative model
    alt_model = other_models[0]
    response = await authed_client.post(
        "/v1/chat/completions",
        json={"model": alt_model, "messages": SIMPLE_MESSAGES},
    )
    assert response.status_code == HTTP_OK, (
        f"Alternative model '{alt_model}' failed: {response.status_code}: {response.text}"
    )

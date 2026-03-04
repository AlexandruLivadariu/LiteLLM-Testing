"""Image generation endpoint tests for LiteLLM proxy."""

import pytest

from helpers.constants import HTTP_OK, IMAGE_PROMPT
from helpers.schemas import ImageResponse


@pytest.mark.regression
@pytest.mark.images
@pytest.mark.timeout(120)
async def test_image_generation_basic(authed_client, image_model):
    """Basic image generation returns a valid response with a URL or base64.

    Skips if no image model is configured. Sends a simple prompt and
    validates the response has created (Unix timestamp) and data with
    at least one entry containing either a URL or b64_json.
    """
    if image_model is None:
        pytest.skip("No image model configured (LITELLM_IMAGE_MODELS)")

    response = await authed_client.post(
        "/v1/images/generations",
        json={
            "model": image_model,
            "prompt": IMAGE_PROMPT,
            "n": 1,
            "size": "1024x1024",
        },
    )
    assert response.status_code == HTTP_OK, (
        f"Image generation failed: {response.status_code}: {response.text}"
    )

    data = response.json()
    parsed = ImageResponse.model_validate(data)

    assert parsed.created > 1_700_000_000, "Invalid created timestamp"
    assert len(parsed.data) == 1, f"Expected 1 image, got {len(parsed.data)}"

    image = parsed.data[0]
    assert image.url or image.b64_json, (
        "Expected either url or b64_json in image response"
    )
    if image.url:
        assert image.url.startswith("http"), (
            f"Image URL looks invalid: {image.url[:50]}"
        )

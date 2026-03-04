"""Shared test constants for LiteLLM deployment validation."""

# Minimal prompt for cost-effective testing
SIMPLE_PROMPT = "Say hello in exactly one word."
SIMPLE_MESSAGES = [{"role": "user", "content": SIMPLE_PROMPT}]

# Longer prompt for testing token counting
LONGER_PROMPT = "Explain the concept of recursion in computer science in exactly three sentences."
LONGER_MESSAGES = [{"role": "user", "content": LONGER_PROMPT}]

# Multi-turn conversation for context testing
MULTI_TURN_MESSAGES = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "My name is Alice."},
    {"role": "assistant", "content": "Hello Alice! How can I help you today?"},
    {"role": "user", "content": "What is my name?"},
]

# Embedding input
EMBEDDING_INPUT = "The quick brown fox jumps over the lazy dog."
EMBEDDING_BATCH_INPUT = [
    "The quick brown fox jumps over the lazy dog.",
    "A journey of a thousand miles begins with a single step.",
]

# Image generation
IMAGE_PROMPT = "A simple red circle on a white background"

# Timeouts (seconds)
DEFAULT_TIMEOUT = 30
STREAMING_TIMEOUT = 60
HEALTH_CHECK_TIMEOUT = 10
IMAGE_TIMEOUT = 120

# Expected HTTP status codes
HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
HTTP_RATE_LIMITED = 429

# Configuration

## Environment Variables

All configuration is driven by environment variables loaded from `.env` files.

### Required Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `LITELLM_PROXY_BASE_URL` | `http://localhost:4000` | Base URL of the LiteLLM proxy |
| `LITELLM_MASTER_KEY` | _(none)_ | Admin master key for the proxy (required) |
| `LITELLM_TEST_API_KEY` | _(none)_ | Non-admin API key for standard test operations (required) |

### Optional Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `LITELLM_INVALID_API_KEY` | `sk-invalid-00000000` | Known-bad key for auth rejection tests |
| `LITELLM_CHAT_MODELS` | `gpt-4o` | Comma-separated chat model names to test |
| `LITELLM_EMBEDDING_MODELS` | `text-embedding-3-small` | Comma-separated embedding model names |
| `LITELLM_IMAGE_MODELS` | _(empty)_ | Comma-separated image model names (skips image tests if empty) |
| `LITELLM_CALLBACKS_ENABLED` | _(empty)_ | Expected callback name for observability tests (e.g. `langfuse`) |
| `LITELLM_TEAM_ID` | _(empty)_ | Team ID for RBAC tests |
| `LITELLM_TEAM_API_KEY` | _(empty)_ | Team-scoped API key for RBAC tests |

### Model Variables

The first model in each comma-separated list is the **primary model** used by most tests. All models are used by multi-model iteration tests.

```bash
# Example: two chat models, one embedding model, no image models
LITELLM_CHAT_MODELS=gpt-4o,claude-3-5-sonnet
LITELLM_EMBEDDING_MODELS=text-embedding-3-small
LITELLM_IMAGE_MODELS=
```

## .env File Setup

### Automated (Recommended)

```bash
cp .env.example .env
make setup
```

`make setup` starts Docker, waits for health, generates a test API key via the proxy's `/key/generate` endpoint, and writes it into `.env` automatically.

### Manual

1. Copy the template:

   ```bash
   cp .env.example .env
   ```

2. Set your master key (must match what the proxy is configured with):

   ```
   LITELLM_MASTER_KEY=sk-local-master-key
   ```

3. Generate a test API key:

   ```bash
   curl -X POST http://localhost:4000/key/generate \
     -H "Authorization: Bearer sk-local-master-key" \
     -H "Content-Type: application/json" \
     -d '{"max_budget": 1000.0, "metadata": {"purpose": "local-testing"}}'
   ```

4. Copy the returned `key` value into `.env`:

   ```
   LITELLM_TEST_API_KEY=sk-xxxxxxxxxxxxxxxx
   ```

## Multi-Environment Setup

The `--env` CLI flag controls which `.env` file is loaded:

| Flag | File loaded |
|------|-------------|
| `--env default` (or omitted) | `.env` |
| `--env staging` | `.env.staging` |
| `--env production` | `.env.production` |

Create environment-specific files as needed:

```bash
# .env.staging
LITELLM_PROXY_BASE_URL=https://litellm-staging.yourcompany.com
LITELLM_MASTER_KEY=sk-staging-master-key
LITELLM_TEST_API_KEY=sk-staging-test-key
LITELLM_CHAT_MODELS=gpt-4o,claude-3-5-sonnet
LITELLM_EMBEDDING_MODELS=text-embedding-3-small
```

## Docker Compose

The local development stack consists of two services:

### Services

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| `postgres` | `postgres:16-alpine` | 5432 | LiteLLM metadata database |
| `litellm` | `ghcr.io/berriai/litellm:main-v1.67.2-stable` | 4000 | LiteLLM proxy server |

### Environment Overrides

Docker Compose reads variables from the shell environment with fallback defaults:

| Variable | Default | Description |
|----------|---------|-------------|
| `LITELLM_MASTER_KEY` | `sk-local-master-key` | Master key for the proxy |
| `POSTGRES_PASSWORD` | `litellm-local-only` | PostgreSQL password |

Override at startup:

```bash
LITELLM_MASTER_KEY=my-custom-key docker compose up -d
```

### Health Checks

- **PostgreSQL**: `pg_isready` every 5s, 5 retries
- **LiteLLM**: `curl /health/liveliness` every 10s, 10 retries, 30s start period

## LiteLLM Model Configuration

Models are defined in `litellm_config.yaml`. The default configuration uses **fake models** that point to a mock OpenAI endpoint, enabling zero-cost local testing.

### Switching to Real Models

Edit `litellm_config.yaml`:

```yaml
model_list:
  - model_name: gpt-4o
    litellm_params:
      model: openai/gpt-4o
      api_key: os.environ/OPENAI_API_KEY

  - model_name: claude-3-5-sonnet
    litellm_params:
      model: anthropic/claude-3-5-sonnet-20241022
      api_key: os.environ/ANTHROPIC_API_KEY

  - model_name: text-embedding-3-small
    litellm_params:
      model: openai/text-embedding-3-small
      api_key: os.environ/OPENAI_API_KEY
```

Add the required API keys to the Docker environment in `docker-compose.yml`:

```yaml
environment:
  OPENAI_API_KEY: ${OPENAI_API_KEY}
  ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
```

### Key Settings

| Setting | Value | Purpose |
|---------|-------|---------|
| `drop_params` | `true` | Silently drops unsupported params instead of erroring |
| `num_retries` | `2` | Automatic retry on transient failures |
| `request_timeout` | `60` | Max seconds per LLM request |
| `cache` | `false` | Disabled for testing (ensures fresh responses) |

## Security Notes

- **Never commit `.env` files** — they are in `.gitignore`
- The master key in `litellm_config.yaml` reads from `os.environ/LITELLM_MASTER_KEY` (not hardcoded)
- Docker Compose uses environment variable substitution with local-only defaults
- For CI/CD, all secrets are stored in GitHub Secrets (see [CI/CD docs](ci-cd.md))

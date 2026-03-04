# LiteLLM Deployment Tests

Enterprise deployment validation test suite for [LiteLLM](https://github.com/BerriAI/litellm) proxy. Validates that an OpenAI-compatible LLM gateway is correctly configured, secured, and operational after every deployment or configuration change.

## Prerequisites

| Tool | Version |
|------|---------|
| Python | 3.11+ |
| Docker & Docker Compose | Latest stable |
| Git | Any |

## Quick Start

```bash
# 1. Install test dependencies
pip install -e .

# 2. Start local LiteLLM proxy + PostgreSQL, create a test API key
make setup

# 3. Run smoke tests
make smoke
```

That's it. The `make setup` command starts Docker containers, waits for the proxy to become healthy, generates a test API key, and writes it to `.env`.

## Running Tests

| Command | What it runs |
|---------|-------------|
| `make smoke` | Smoke tests only (health, auth, basic chat, model list, embedding) |
| `make test` | Regression tests (non-destructive) |
| `make regression` | Full regression including destructive tests (key CRUD, rate limits) |
| `make test-all` | Every test in the suite |

Run a specific category:

```bash
python3 -m pytest -m chat -v          # Chat completion tests only
python3 -m pytest -m auth -v          # Authentication tests only
python3 -m pytest -m "smoke and chat" # Smoke-level chat tests
```

## Test Categories

| Marker | Tests | Description |
|--------|-------|-------------|
| `smoke` | 7 | Critical path — must pass for deployment to be healthy |
| `regression` | 47 | Full functionality coverage |
| `auth` | 5 | API key validation, RBAC enforcement |
| `chat` | 6 | Streaming, non-streaming, multi-turn, parameters |
| `embeddings` | 3 | Single, batch, dimension consistency |
| `models` | 3 | Model listing, metadata, alias routing |
| `ratelimit` | 2 | RPM limits, budget enforcement |
| `errors` | 4 | Invalid models, malformed requests, edge cases |
| `admin` | 3 | Key lifecycle, credential security |
| `schema` | 3 | OpenAI response format compliance |
| `headers` | 4 | Response header and content-type validation |
| `latency` | 5 | Response time and performance SLA validation |
| `concurrency` | 3 | Concurrent load and resilience tests |
| `images` | 1 | Image generation (skips if not configured) |
| `observability` | 2 | Callbacks, spend tracking |
| `destructive` | 4 | Creates/deletes proxy resources (gated by `--run-destructive`) |

## Project Structure

```
liteLLM-tests/
├── conftest.py                 # Shared fixtures, CLI options, env loading
├── pyproject.toml              # Dependencies, pytest configuration
├── docker-compose.yml          # Local dev: LiteLLM proxy + PostgreSQL
├── litellm_config.yaml         # LiteLLM model routing configuration
├── Makefile                    # Convenience targets
├── .env.example                # Environment variable template
│
├── helpers/
│   ├── client.py               # HTTP client wrapper (httpx)
│   ├── schemas.py              # Pydantic v2 response models
│   ├── assertions.py           # Reusable assertion helpers
│   └── constants.py            # Shared prompts, timeouts, status codes
│
├── tests/
│   ├── test_health.py          # Health & connectivity (3)
│   ├── test_auth.py            # Authentication & authorization (5)
│   ├── test_chat_completions.py # Chat completions (6)
│   ├── test_embeddings.py      # Embeddings (3)
│   ├── test_model_management.py # Model routing & info (3)
│   ├── test_rate_limiting.py   # Rate limits & budgets (2)
│   ├── test_error_handling.py  # Error handling (4)
│   ├── test_admin_api.py       # Admin API (3)
│   ├── test_response_schema.py # Schema compliance (3)
│   ├── test_image_generation.py # Image generation (1)
│   └── test_logging_observability.py # Observability (2)
│
├── scripts/
│   ├── setup_local.sh          # Automated local environment setup
│   └── teardown_local.sh       # Clean shutdown
│
├── .github/workflows/
│   ├── litellm-tests.yml       # CI: push/PR smoke, manual regression
│   └── scheduled-regression.yml # Nightly full regression
│
└── docs/                       # Documentation
    ├── configuration.md
    ├── test-catalog.md
    ├── architecture.md
    ├── ci-cd.md
    ├── contributing.md
    └── troubleshooting.md
```

## Environment Setup

Copy the template and run setup:

```bash
cp .env.example .env
make setup
```

Or configure manually — see [Configuration](docs/configuration.md) for all environment variables.

## Targeting Different Environments

```bash
# Local (default)
pytest -m smoke -v

# Staging
pytest -m smoke -v --env staging    # reads .env.staging

# Production
pytest -m smoke -v --env production # reads .env.production
```

## Documentation

| Document | Description |
|----------|-------------|
| [Configuration](docs/configuration.md) | Environment variables, Docker, model setup |
| [Test Catalog](docs/test-catalog.md) | Complete test inventory with descriptions |
| [Architecture](docs/architecture.md) | Project structure, design decisions, helpers |
| [CI/CD](docs/ci-cd.md) | GitHub Actions pipelines, secrets, notifications |
| [Contributing](docs/contributing.md) | How to add tests, conventions, PR checklist |
| [Troubleshooting](docs/troubleshooting.md) | Common issues and fixes |

## CI/CD

GitHub Actions runs the same Docker Compose stack on every push/PR — no external proxy needed. See [CI/CD docs](docs/ci-cd.md) for secrets setup.

| Trigger | Jobs |
|---------|------|
| Push to `main` | Smoke → Regression |
| Pull request | Smoke only |
| Manual dispatch | Smoke, or Smoke → Regression (selectable) |
| Daily 06:00 UTC | Full nightly regression |

## Teardown

```bash
make down         # Stop containers, keep data
make down-clean   # Stop containers and remove volumes
```

# CI/CD

## Overview

The project has two GitHub Actions workflows:

| Workflow | File | Trigger | Purpose |
|----------|------|---------|---------|
| Main Pipeline | `litellm-tests.yml` | Push to main, PRs, manual dispatch | Smoke + regression tests |
| Nightly Regression | `scheduled-regression.yml` | Daily cron (06:00 UTC), manual | Full regression against staging |

Both workflows spin up the full LiteLLM + PostgreSQL stack via Docker Compose on the GitHub-hosted runner before running tests, so no external proxy is required. Tests run against `localhost:4000` — identical to local development.

## Main Pipeline (`litellm-tests.yml`)

### Trigger Matrix

| Event | Runs smoke? | Runs regression? |
|-------|-------------|------------------|
| Push to `main` | Yes | Yes |
| Pull request to `main` | Yes | No |
| `workflow_dispatch` (scope=smoke) | Yes | No |
| `workflow_dispatch` (scope=regression) | Yes | Yes |

### Pipeline Stages

```
┌──────────────┐     ┌────────────────────┐     ┌──────────────┐
│  Smoke Tests │────>│  Regression Tests   │────>│  Notify      │
│  (always)    │     │  (main + dispatch   │     │  (disabled)  │
│              │     │   w/ scope=regr.)   │     │              │
└──────────────┘     └────────────────────┘     └──────────────┘
        │                      │
        ▼                      ▼
   Upload JUnit XML      Upload JUnit XML
   Upload HTML report    Upload HTML report
   Publish check report  Publish check report
```

Regression tests only run after smoke tests pass.

### Manual Dispatch

Trigger via GitHub UI: **Actions → LiteLLM Deployment Tests → Run workflow**.

| Input | Options | Effect |
|-------|---------|--------|
| `environment` | `staging`, `production` | Which secret set to use |
| `test_scope` | `smoke`, `regression` | `smoke` skips the regression job entirely |

### Environment Selection

Push and PR triggers always use `staging`. Manual dispatch uses the selected environment:

| Environment | URL Secret | Master Key Secret | Test Key Secret |
|-------------|-----------|-------------------|-----------------|
| `staging` | `LITELLM_PROXY_BASE_URL_STAGING` | `LITELLM_MASTER_KEY_STAGING` | `LITELLM_TEST_API_KEY_STAGING` |
| `production` | `LITELLM_PROXY_BASE_URL_PROD` | `LITELLM_MASTER_KEY_PROD` | `LITELLM_TEST_API_KEY_PROD` |

## Nightly Regression (`scheduled-regression.yml`)

Runs the full regression suite (including destructive tests) against **staging** every day at 06:00 UTC. Sends a Slack alert only on failure.

```
Daily 06:00 UTC
      │
      ▼
┌─────────────────────┐     ┌─────────────────────┐
│  Full Regression    │────>│  Notify on Failure   │
│  (staging, --run-   │     │  (Slack, disabled)   │
│   destructive)      │     │                      │
└─────────────────────┘     └─────────────────────┘
```

## Docker Compose Setup in CI

Each job starts a fresh LiteLLM + PostgreSQL stack before running tests:

```
1. actions/checkout          → repo available (includes docker-compose.yml + litellm_config.yaml)
2. pip install -e .          → test dependencies installed
3. docker compose up -d      → LiteLLM + PostgreSQL start in background
4. health-check loop         → waits up to 2.5 min for localhost:4000 to respond
5. pytest ...                → tests run against localhost:4000
6. docker compose logs       → dumped only on failure, for debugging
```

Because jobs run on isolated VMs, each job (smoke and regression) starts its own Docker stack independently.

The `litellm_config.yaml` uses a fake/mock backend — no real LLM provider API keys are required for CI.

## Required GitHub Configuration

### Secrets (Settings → Secrets and variables → Actions → Secrets)

| Secret | Required | Description | Local-dev value |
|--------|----------|-------------|-----------------|
| `LITELLM_PROXY_BASE_URL_STAGING` | Yes | Proxy URL | `http://localhost:4000` |
| `LITELLM_MASTER_KEY_STAGING` | Yes | Admin master key | `sk-local-master-key` |
| `LITELLM_TEST_API_KEY_STAGING` | Yes | Non-admin test key | `sk-local-master-key` |
| `LITELLM_PROXY_BASE_URL_PROD` | For prod dispatch | Production proxy URL | — |
| `LITELLM_MASTER_KEY_PROD` | For prod dispatch | Production admin key | — |
| `LITELLM_TEST_API_KEY_PROD` | For prod dispatch | Production test key | — |
| `SLACK_WEBHOOK_URL` | Optional | Slack incoming webhook | — |

> **Local-dev values**: Because CI spins up Docker Compose itself, the `_STAGING` secrets can use the same values as `.env` (`http://localhost:4000`, `sk-local-master-key`). These are not sensitive — the fake backend has no real credentials.

### Variables (Settings → Secrets and variables → Actions → Variables)

| Variable | Example value | Description |
|----------|---------------|-------------|
| `LITELLM_CHAT_MODELS` | `gpt-4o,claude-3-5-sonnet` | Comma-separated chat model names |
| `LITELLM_EMBEDDING_MODELS` | `text-embedding-3-small` | Comma-separated embedding model names |
| `LITELLM_IMAGE_MODELS` | _(leave blank)_ | Comma-separated image model names; leave empty to skip image tests |

## Test Artifacts

Both workflows upload test results as GitHub Actions artifacts:

| Artifact | Contents | Retention |
|----------|----------|-----------|
| `smoke-test-results` | JUnit XML + HTML report | 30 days |
| `regression-test-results` | JUnit XML + HTML report | 30 days |
| `nightly-regression-results` | JUnit XML + HTML report | 30 days |

Artifacts are uploaded even when tests fail (`if: always()`).

## Test Reports

Both workflows use [dorny/test-reporter@v2](https://github.com/dorny/test-reporter) to publish JUnit results as GitHub check annotations. Failed tests appear directly in the PR checks tab.

## Slack Notifications

Slack notifications are currently **disabled** via `if: false` on the notify jobs.

To re-enable:

- **Main pipeline** (`litellm-tests.yml`): change `if: false` → `if: always()` on the `notify` job
- **Nightly pipeline** (`scheduled-regression.yml`): change `if: false` → `if: failure()` on the `notify-on-failure` job

Then add the `SLACK_WEBHOOK_URL` secret:

1. Create an [Incoming Webhook](https://api.slack.com/messaging/webhooks) in your Slack workspace
2. Add the webhook URL as the `SLACK_WEBHOOK_URL` secret in GitHub

**Main pipeline** sends a summary after every run (success or failure):
```
LiteLLM Deployment Tests (staging)
Smoke: success | Regression: success
Commit: abc1234 by username
[View Run]
```

**Nightly pipeline** sends an alert only on failure:
```
🔴 Nightly LiteLLM Regression FAILED
[View Run]
```

## Dependency Updates (Dependabot)

Dependabot is configured in `.github/dependabot.yml` and opens weekly PRs on Monday 08:00 UTC:

- **Python packages** (`pip`) — bumps versions in `pyproject.toml`
- **GitHub Actions** — bumps action versions in workflow files

Current pinned versions:

| Action | Version |
|--------|---------|
| `actions/checkout` | v6 |
| `actions/setup-python` | v6 |
| `actions/cache` | v4 |
| `actions/upload-artifact` | v7 |
| `dorny/test-reporter` | v2 |
| `slackapi/slack-github-action` | v2.1.1 |

## Concurrency Control

Both workflows use `concurrency` groups to prevent duplicate runs:

- **Main pipeline**: cancels in-progress runs on the same branch/PR when a new commit is pushed
- **Nightly pipeline**: queues a new run if one is already in progress (does not cancel)

## Timeouts

| Job | Timeout | Includes Docker startup |
|-----|---------|------------------------|
| Smoke tests | 15 minutes | Yes |
| Regression tests | 30 minutes | Yes |
| Nightly regression | 30 minutes | Yes |

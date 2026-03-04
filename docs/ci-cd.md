# CI/CD

## Overview

The project has two GitHub Actions workflows:

| Workflow | File | Trigger | Purpose |
|----------|------|---------|---------|
| Main Pipeline | `litellm-tests.yml` | Push to main, PRs, manual dispatch | Smoke + regression tests |
| Nightly Regression | `scheduled-regression.yml` | Daily cron (06:00 UTC), manual | Full regression against staging |

## Main Pipeline (`litellm-tests.yml`)

### Trigger Matrix

| Event | Runs smoke? | Runs regression? |
|-------|-------------|------------------|
| Push to `main` | Yes | Yes |
| Pull request to `main` | Yes | No |
| Manual dispatch | Yes | Yes |

### Pipeline Stages

```
┌──────────────┐     ┌────────────────────┐     ┌──────────┐
│  Smoke Tests │────>│  Regression Tests   │────>│  Notify  │
│  (always)    │     │  (main + dispatch)  │     │  (Slack) │
└──────────────┘     └────────────────────┘     └──────────┘
        │                      │
        ▼                      ▼
   Upload JUnit XML      Upload JUnit XML
   Upload HTML report    Upload HTML report
```

Regression tests only run after smoke tests pass, and only on push to `main` or manual dispatch.

### Manual Dispatch

The workflow supports manual triggers with two inputs:

| Input | Options | Purpose |
|-------|---------|---------|
| `environment` | `staging`, `production` | Which secrets/URL to use |
| `test_scope` | `smoke`, `regression` | Which test markers to run |

Trigger via GitHub UI: **Actions > LiteLLM Deployment Tests > Run workflow**.

### Environment Selection

The workflow defaults to `staging` for push/PR triggers. For manual dispatch, the selected environment determines which secrets are used:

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
│  (staging, --run-   │     │  (Slack alert)       │
│   destructive)      │     │                      │
└─────────────────────┘     └─────────────────────┘
```

## Required GitHub Configuration

### Secrets (Settings > Secrets and variables > Actions)

| Secret | Required | Description |
|--------|----------|-------------|
| `LITELLM_PROXY_BASE_URL_STAGING` | Yes | Staging proxy URL |
| `LITELLM_MASTER_KEY_STAGING` | Yes | Staging admin master key |
| `LITELLM_TEST_API_KEY_STAGING` | Yes | Staging non-admin test key |
| `LITELLM_PROXY_BASE_URL_PROD` | For production | Production proxy URL |
| `LITELLM_MASTER_KEY_PROD` | For production | Production admin master key |
| `LITELLM_TEST_API_KEY_PROD` | For production | Production non-admin test key |
| `SLACK_WEBHOOK_URL` | Optional | Slack incoming webhook for notifications |

### Variables (Settings > Secrets and variables > Actions > Variables)

| Variable | Default | Description |
|----------|---------|-------------|
| `LITELLM_CHAT_MODELS` | _(none)_ | Comma-separated chat model names |
| `LITELLM_EMBEDDING_MODELS` | _(none)_ | Comma-separated embedding model names |
| `LITELLM_IMAGE_MODELS` | _(none)_ | Comma-separated image model names (leave empty to skip image tests) |

These are non-secret repository variables, shared across all environments.

## Test Artifacts

Both workflows upload test results as GitHub Actions artifacts:

| Artifact | Contents | Retention |
|----------|----------|-----------|
| `smoke-test-results` | JUnit XML + HTML report | 30 days |
| `regression-test-results` | JUnit XML + HTML report | 30 days |
| `nightly-regression-results` | JUnit XML + HTML report | 30 days |

Artifacts are uploaded even when tests fail (`if: always()`).

## Test Reports

Both workflows use [dorny/test-reporter](https://github.com/dorny/test-reporter) to publish JUnit test results as GitHub check annotations. Failed tests appear directly in the PR checks tab.

## Slack Notifications

### Main Pipeline

Sends a summary after every run (success or failure) if `SLACK_WEBHOOK_URL` is configured:

```
LiteLLM Deployment Tests (staging)
Smoke: success | Regression: success
Commit: abc1234 by username
[View Run]
```

### Nightly Pipeline

Sends a notification **only on failure**:

```
Nightly LiteLLM Regression FAILED
[View Run]
```

### Setting Up Slack

1. Create an [Incoming Webhook](https://api.slack.com/messaging/webhooks) in your Slack workspace
2. Add the webhook URL as the `SLACK_WEBHOOK_URL` secret in GitHub
3. Notifications will start automatically

## Caching

Both workflows cache pip dependencies using `actions/cache@v4` keyed on `pyproject.toml`:

```yaml
key: pip-${{ hashFiles('pyproject.toml') }}
```

This avoids re-downloading packages on every run. The cache is invalidated when dependencies change.

## Timeouts

| Job | Timeout |
|-----|---------|
| Smoke tests | 10 minutes |
| Regression tests | 30 minutes |
| Nightly regression | 30 minutes |

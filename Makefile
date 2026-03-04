.PHONY: help up down down-clean logs setup install smoke test regression test-all clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Docker
# ---------------------------------------------------------------------------

up: ## Start LiteLLM + PostgreSQL containers
	docker compose up -d

down: ## Stop containers (keep data)
	docker compose down

down-clean: ## Stop containers and remove volumes
	docker compose down -v

logs: ## Tail LiteLLM proxy logs
	docker compose logs -f litellm

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

install: ## Install Python test dependencies
	python3 -m pip install -e .

setup: up ## Full local setup: start Docker, wait for healthy, create test key
	bash scripts/setup_local.sh

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

smoke: ## Run smoke tests only
	python3 -m pytest -m smoke -v --timeout=30

test: ## Run regression tests (non-destructive)
	python3 -m pytest -m regression -v --timeout=60

regression: ## Run full regression including destructive tests
	python3 -m pytest -m regression --run-destructive -v --timeout=60

test-all: ## Run all tests
	python3 -m pytest --run-destructive -v --timeout=60

# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------

clean: ## Remove test artifacts and caches
	rm -rf results/ .pytest_cache __pycache__ tests/__pycache__ helpers/__pycache__

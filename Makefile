.PHONY: help install test lint format build local invoke deploy-dev deploy-prod clean

help:  ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install:  ## Install dependencies
	uv venv
	uv pip install -e ".[dev,test]"

test:  ## Run tests
	pytest

test-cov:  ## Run tests with coverage
	pytest --cov=src --cov-report=term-missing

lint:  ## Run linter
	ruff check src/ tests/

format:  ## Auto-format code
	ruff format src/ tests/

build:  ## SAM build
	sam build

local:  ## Start local API (requires Docker)
	sam local start-api

invoke:  ## Invoke function locally with test event
	sam local invoke HelloFunction --event events/hello.json

deploy-dev:  ## Deploy to dev environment
	sam build
	sam deploy --config-env dev

deploy-prod:  ## Deploy to prod environment (requires approval)
	sam build
	sam deploy --config-env prod

clean:  ## Remove build artifacts
	rm -rf .aws-sam __pycache__ .pytest_cache .coverage
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

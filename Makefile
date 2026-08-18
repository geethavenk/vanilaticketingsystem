.DEFAULT_GOAL := help
SHELL := /bin/bash

BACKEND := backend
FRONTEND := frontend
VENV := $(BACKEND)/.venv/bin

.PHONY: help
help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# --- setup --------------------------------------------------------------

.PHONY: install
install: ## Install backend and frontend dependencies
	python3 -m venv $(BACKEND)/.venv
	$(VENV)/pip install -q -e "$(BACKEND)[dev]"
	cd $(FRONTEND) && npm install

.PHONY: db
db: ## Start local Postgres and create the test database
	docker compose up -d
	@until docker compose exec -T db pg_isready -U ticketing -q; do sleep 1; done
	@docker compose exec -T db psql -U ticketing -d postgres \
		-c "CREATE DATABASE ticketing_test;" 2>/dev/null || true

.PHONY: migrate
migrate: ## Apply database migrations
	cd $(BACKEND) && .venv/bin/alembic upgrade head

.PHONY: seed
seed: ## Load demo categories, teams and users (local only)
	cd $(BACKEND) && .venv/bin/python -m app.seed

.PHONY: setup
setup: install db migrate seed ## Full first-time setup

# --- running ------------------------------------------------------------

.PHONY: run-api
run-api: ## Run the API on :8000
	cd $(BACKEND) && .venv/bin/uvicorn app.main:app --reload

.PHONY: run-web
run-web: ## Run the frontend on :5173
	cd $(FRONTEND) && npm run dev

.PHONY: up
up: ## Run the whole stack in containers (:8080 web, :8000 api)
	docker compose --profile full up --build -d
	@echo "web → http://localhost:8080   api → http://localhost:8000/docs"

.PHONY: down
down: ## Stop the containerised stack
	docker compose --profile full down

.PHONY: access-check
access-check: ## Read-only: does .env.access match the accounts you're logged into?
	@bash scripts/check_access.sh

.PHONY: smoke
smoke: ## End-to-end check against a running environment (BASE=... for remote)
	$(VENV)/python scripts/smoke_test.py $(BASE)

# --- aws ----------------------------------------------------------------

TF_ENV := infra/aws/envs/dev

.PHONY: aws-plan
aws-plan: ## Show what would change in AWS (creates nothing)
	cd $(TF_ENV) && terraform plan -input=false -out=tfplan

.PHONY: aws-up
aws-up: ## Apply the reviewed plan (asks Terraform to confirm)
	cd $(TF_ENV) && terraform apply tfplan

.PHONY: aws-password
aws-password: ## Copy the admin password to the clipboard (never printed)
	@aws secretsmanager get-secret-value \
		--secret-id $(or $(PROJECT_NAME),ticketing)-$(or $(ENVIRONMENT),dev)/admin-password \
		--region $(or $(AWS_REGION),eu-central-1) \
		--profile $(or $(AWS_PROFILE),personal) \
		--query SecretString --output text | tr -d '\n' | pbcopy \
		&& echo "Admin password copied to clipboard. Paste it into the login form." \
		|| echo "Could not read the secret — is the environment deployed?"

.PHONY: aws-status
aws-status: ## What's running in AWS and roughly what it costs
	@bash scripts/aws_status.sh

.PHONY: aws-pause
aws-pause: ## Stop compute charges, keep everything configured
	@bash scripts/aws_pause.sh pause

.PHONY: aws-resume
aws-resume: ## Start it again after aws-pause
	@bash scripts/aws_pause.sh resume

.PHONY: aws-down
aws-down: ## Destroy the environment, then verify nothing still bills
	@bash scripts/aws_down.sh

# --- quality ------------------------------------------------------------

.PHONY: test
test: test-backend test-frontend ## Run all tests

.PHONY: test-backend
test-backend: ## Run backend tests (needs `make db`)
	cd $(BACKEND) && .venv/bin/pytest

.PHONY: test-frontend
test-frontend: ## Run frontend tests
	cd $(FRONTEND) && npm test

.PHONY: coverage
coverage: ## Backend coverage report
	cd $(BACKEND) && .venv/bin/pytest --cov=app

.PHONY: lint
lint: ## Lint everything
	cd $(BACKEND) && .venv/bin/ruff check app tests alembic
	cd $(BACKEND) && .venv/bin/ruff format --check app tests alembic
	cd $(FRONTEND) && npx eslint .
	cd $(FRONTEND) && npx prettier --check .

.PHONY: format
format: ## Auto-format everything
	cd $(BACKEND) && .venv/bin/ruff check --fix app tests alembic
	cd $(BACKEND) && .venv/bin/ruff format app tests alembic
	cd $(FRONTEND) && npx eslint . --fix
	cd $(FRONTEND) && npx prettier --write .

.PHONY: check
check: lint test ## What CI runs

# --- teardown -----------------------------------------------------------

.PHONY: clean
clean: ## Stop local services (keeps the database volume)
	docker compose down

.PHONY: help build up down logs test lint format type-check clean

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-15s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

build: ## Build all Docker images
	docker-compose build

up: ## Start all services
	docker-compose up -d

down: ## Stop all services
	docker-compose down

logs: ## Show logs from all services
	docker-compose logs -f

test: ## Run all tests
	docker-compose -f docker-compose.test.yml up --build --abort-on-container-exit
	docker-compose -f docker-compose.test.yml down

test-unit: ## Run unit tests for all services
	@for service in api-gateway scraper parser embeddings ranking gap-analyzer dialogue reports user-profile; do \
		echo "Testing $$service..."; \
		cd services/$$service && python -m pytest tests/ -v || true; \
		cd ../..; \
	done

lint: ## Run linting for all services
	@for service in api-gateway scraper parser embeddings ranking gap-analyzer dialogue reports user-profile; do \
		echo "Linting $$service..."; \
		cd services/$$service && flake8 . --max-line-length=127 || true; \
		cd ../..; \
	done

format: ## Format code for all services
	@for service in api-gateway scraper parser embeddings ranking gap-analyzer dialogue reports user-profile; do \
		echo "Formatting $$service..."; \
		cd services/$$service && black . || true; \
		cd ../..; \
	done

type-check: ## Run type checking for all services
	@for service in api-gateway scraper parser embeddings ranking gap-analyzer dialogue reports user-profile; do \
		echo "Type checking $$service..."; \
		cd services/$$service && mypy . --ignore-missing-imports || true; \
		cd ../..; \
	done

clean: ## Clean up Docker resources
	docker-compose down -v
	docker system prune -f
	docker volume prune -f

setup: ## Initial setup - copy env file and build
	cp .env.example .env
	@echo "Please edit .env file with your configuration"
	@echo "Then run: make build && make up"

db-migrate: ## Run database migrations
	docker-compose exec api-gateway python -m alembic upgrade head

db-reset: ## Reset database (WARNING: destroys all data)
	docker-compose down -v
	docker-compose up -d postgres redis
	sleep 5
	docker-compose exec api-gateway python -m alembic upgrade head

dev-setup: ## Setup development environment
	@echo "Setting up development environment..."
	cp .env.example .env
	@echo "Installing pre-commit hooks..."
	pip install pre-commit
	pre-commit install
	@echo "Development environment ready!"
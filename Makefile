.PHONY: help setup install test test-docker test-cov run docker-build docker-up docker-down clean update update-check update-auto

help:
	@echo "MoClo Library Tool - Available Commands"
	@echo "========================================"
	@echo "setup        - Create virtual environment and install dependencies"
	@echo "install      - Install dependencies only"
	@echo "test         - Run all tests"
	@echo "test-docker  - Run all tests in a container (includes the JavaScript ones)"
	@echo "test-cov     - Run tests with coverage report"
	@echo "run          - Run the Flask application locally"
	@echo "docker-build - Build Docker image"
	@echo "docker-up    - Start Docker container"
	@echo "docker-down  - Stop Docker container"
	@echo "update-check - Report whether a newer published version exists"
	@echo "update       - Pull new image, health-check, auto-rollback on failure"
	@echo "update-auto  - Enable Watchtower so the container updates itself"
	@echo "clean        - Remove generated files and caches"

setup:
	python3 -m venv venv
	./venv/bin/pip install --upgrade pip
	./venv/bin/pip install -r requirements.txt
	mkdir -p data

install:
	./venv/bin/pip install -r requirements.txt

test:
	./venv/bin/pytest

# Everything, in a container that also carries node, so the tests covering the
# browser-side JavaScript actually run instead of skipping. This is what CI should use.
test-docker:
	docker build --target test -t moclo-library-tool:test .
	docker run --rm -v "$(CURDIR)":/src -w /src moclo-library-tool:test python -m pytest -q

test-cov:
	./venv/bin/pytest --cov=app --cov-report=html --cov-report=term

run:
	export FLASK_APP=app.main && \
	export DATABASE_PATH=./data/moclo.db && \
	export DYLD_LIBRARY_PATH=/opt/homebrew/lib:$$DYLD_LIBRARY_PATH && \
	./venv/bin/flask run

docker-build:
	docker-compose build

docker-up:
	docker-compose up

docker-down:
	docker-compose down

update-check:
	./scripts/update.sh --check

update:
	./scripts/update.sh

update-auto:
	docker compose -f docker-compose.prod.yml -f docker-compose.watchtower.yml up -d
	@echo "Watchtower is running; the container will update itself when a new image is published."

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".hypothesis" -exec rm -rf {} +
	find . -type d -name "htmlcov" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name ".coverage" -delete
	rm -rf venv

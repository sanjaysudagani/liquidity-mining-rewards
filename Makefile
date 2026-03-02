PYTHON ?= python3

.PHONY: install format lint test-python test-solidity samples run ci-local docker-build docker-up docker-down

install:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements-dev.txt

format:
	ruff format app tests scripts
	forge fmt src test

lint:
	ruff check app tests scripts
	ruff format --check app tests scripts
	forge fmt --check src test

test-python:
	python -m pytest -q

test-solidity:
	forge build
	forge test -vv

samples:
	python -m scripts.generate_reward_plans --output data/sample-reward-plans.json

run:
	$(PYTHON) -m app.main

ci-local:
	python -m compileall app tests scripts
	ruff format --check app tests scripts
	ruff check app tests scripts
	forge fmt --check src test
	forge build
	forge test -vv
	python -m pytest -q

docker-build:
	docker build -t liquidity-mining-rewards .

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down --remove-orphans

PYTHON ?= .venv/bin/python

.PHONY: help install test lint

help:
	@echo "make install | test | lint"

install:
	python3 -m venv .venv
	.venv/bin/pip install -e ".[dev]"

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check src tests


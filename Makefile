# Agent Drift Eval — Makefile
# Usage:
#   make eval SYSTEM=skymem SCENARIO=A
#   make all
#   make report
#   make replay TARGET=results/2026-05-15-skymem-A.json JUDGE=opus

SYSTEM   ?= skymem
SCENARIO ?= A
OUT_DIR  ?= results

.PHONY: help eval all report replay test lint fmt clean install install-dev

help:
	@echo "Agent Drift Eval — make targets:"
	@echo "  eval     — run ONE system × ONE scenario   (vars: SYSTEM, SCENARIO)"
	@echo "  all      — run every system × every scenario"
	@echo "  report   — regenerate README leaderboard from results/"
	@echo "  replay   — re-judge a saved transcript with a different judge"
	@echo "  test     — run pytest"
	@echo "  lint     — ruff + mypy"
	@echo "  fmt      — ruff format"
	@echo "  clean    — remove results/ + __pycache__"
	@echo ""
	@echo "Setup:"
	@echo "  install      — pip install -e .         (core only)"
	@echo "  install-dev  — pip install -e .[dev]    (with pytest / ruff / mypy)"
	@echo ""
	@echo "Example:  make eval SYSTEM=skymem SCENARIO=A"

eval:
	python -m harness.eval --system=$(SYSTEM) --scenario=$(SCENARIO) --out-dir=$(OUT_DIR)

all:
	@for sys in skymem zep mem0 letta memori rag-baseline no-memory; do \
	  for scn in A B C D E; do \
	    echo "==> $$sys × $$scn"; \
	    python -m harness.eval --system=$$sys --scenario=$$scn --out-dir=$(OUT_DIR) || true; \
	  done; \
	done

report:
	python -m harness.reporting --in-dir=$(OUT_DIR) --out=README.md

replay:
	@test -n "$(TARGET)" || (echo "TARGET=path/to/result.json required" && exit 1)
	@test -n "$(JUDGE)"  || (echo "JUDGE=opus|gpt4 required" && exit 1)
	python -m harness.replay --target=$(TARGET) --judge=$(JUDGE)

test:
	pytest -q

lint:
	ruff check .
	mypy harness runners judges

fmt:
	ruff format .

clean:
	rm -rf $(OUT_DIR)/__pycache__ */__pycache__ */*/__pycache__

install:
	pip install -e .

install-dev:
	pip install -e .[dev]

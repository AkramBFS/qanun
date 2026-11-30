.PHONY: setup dev-backend dev-frontend test lint format index where demo drill eval db-init db-load audit-gray llm-ping llm-stats llm-ask llm-baseline llm-cache-export llm-cache-import search export-articles embed dump-embeddings import-embeddings embed-stats retrieval-compare ask collect register-local ocr-eval ocr-pdf jo-index split-issue validate-law corpus-stats bm25-audit hybrid-depth-check testset-build smoke

setup:
	python tools/run.py setup

dev-backend:
	python tools/run.py dev-backend

dev-frontend:
	python tools/run.py dev-frontend

test:
	python tools/run.py test

smoke:
	python tools/run.py smoke

lint:
	python tools/run.py lint

format:
	python tools/run.py format

index:
	python tools/run.py index

where:
	python tools/run.py where $(F)

demo:
	python tools/run.py demo $(F)

drill:
	python tools/run.py drill

eval:
	python tools/run.py eval

db-init:
	python tools/run.py db-init

db-load:
	python tools/run.py db-load

audit-gray:
	python tools/run.py audit-gray

llm-ping:
	python tools/run.py llm-ping

llm-stats:
	python tools/run.py llm-stats

llm-ask:
	python tools/run.py llm-ask $(Q)

search:
	python tools/run.py search $(Q)

export-articles:
	python tools/run.py export-articles

embed:
	python tools/run.py embed

dump-embeddings:
	python tools/run.py dump-embeddings

import-embeddings:
	python tools/run.py import-embeddings

embed-stats:
	python tools/run.py embed-stats

retrieval-compare:
	python tools/run.py retrieval-compare

ask:
	python tools/run.py ask $(Q)

llm-baseline:
	python tools/run.py llm-baseline

llm-cache-export:
	python tools/run.py llm-cache-export

llm-cache-import:
	python tools/run.py llm-cache-import

collect:
	python tools/run.py collect

register-local:
	python tools/run.py register-local

ocr-eval:
	python tools/run.py ocr-eval

ocr-pdf:
	python tools/run.py ocr-pdf

jo-index:
	python tools/run.py jo-index

split-issue:
	python tools/run.py split-issue

validate-law:
	python tools/run.py validate-law

corpus-stats:
	python tools/run.py corpus-stats

bm25-audit:
	python tools/run.py bm25-audit

hybrid-depth-check:
	python tools/run.py hybrid-depth-check

testset-build:
	python tools/run.py testset-build

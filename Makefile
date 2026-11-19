.PHONY: setup dev-backend dev-frontend test lint format index where demo drill eval db-init db-load audit-gray llm-ping llm-stats llm-ask llm-baseline llm-cache-export llm-cache-import search ask collect register-local ocr-eval ocr-pdf smoke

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

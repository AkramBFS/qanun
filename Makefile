.PHONY: setup dev-backend dev-frontend test lint format index where demo drill eval db-init db-load audit-gray llm-ping llm-stats smoke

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

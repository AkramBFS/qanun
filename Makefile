.PHONY: setup dev-backend dev-frontend test lint format index where demo drill eval db-init audit-gray

setup:
	python tools/run.py setup

dev-backend:
	python tools/run.py dev-backend

dev-frontend:
	python tools/run.py dev-frontend

test:
	python tools/run.py test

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

audit-gray:
	python tools/run.py audit-gray

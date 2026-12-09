.PHONY: help env-check lint lint-java lint-py lint-web test dev build

# 可选：项目级环境覆盖（如 JAVA_HOME 指向 JDK 21），不纳入版本库
-include .env.local
export JAVA_HOME

help:
	@echo "make lint        - 全量静态检查（Java Spotless + Python ruff + 前端 ESLint）"
	@echo "make test        - 全量单元测试"
	@echo "make dev         - 拉起本地依赖（M0-T0.3 提供）"
	@echo "make build       - 构建全部模块"

env-check:
	@echo "JAVA_HOME=$(JAVA_HOME)"
	@echo "python=$$(python --version 2>&1)  uv=$$(uv --version 2>&1)  node=$$(node --version 2>&1)"

lint: lint-java lint-py lint-web

lint-java:
	cd cs-java && mvn -q -B spotless:check

lint-py:
	cd ai-python && uv run ruff check . && uv run ruff format --check .

lint-web:
	cd web-console && npm run lint
	cd web-widget && npm run lint

test:
	cd ai-python && uv run pytest -q
	cd cs-java && mvn -q -B test

dev:
	@echo "T0.3 提供 docker compose dev 环境后可用"
	@exit 1

build:
	cd cs-java && mvn -q -B package -DskipTests
	cd web-console && npm run build
	cd web-widget && npm run build
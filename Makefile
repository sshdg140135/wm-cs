.PHONY: help env-check lint lint-java lint-py lint-web test dev dev-down dev-logs db-migrate db-seed kb-reindex build staging staging-down staging-logs loadtest

# 可选：项目级环境覆盖（如 JAVA_HOME 指向 JDK 21），不纳入版本库
-include .env.local
export JAVA_HOME

COMPOSE_DEV := docker compose -f deploy/docker-compose.dev.yml

help:
	@echo "make lint        - 全量静态检查（Java Spotless + Python ruff + 前端 ESLint）"
	@echo "make test        - 全量单元测试"
	@echo "make dev         - 拉起本地依赖（MySQL/Redis/RocketMQ/ES，--wait 至 healthy）"
	@echo "make dev-down    - 停止本地依赖（保留数据卷）"
	@echo "make dev-logs    - 跟踪本地依赖日志"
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
	$(COMPOSE_DEV) up -d --wait
	$(MAKE) db-migrate
	$(MAKE) db-seed
	bash deploy/es/init-es.sh
	@echo "依赖环境就绪：MySQL :3306  Redis :6379  RocketMQ :9876/:10911  ES :9200"

db-migrate:
	cd cs-java && mvn -q -B -pl cs-server -am install -DskipTests
	cd cs-java/cs-server && mvn -q -B flyway:migrate

db-seed:
	# 必须显式 utf8mb4：docker exec 的 mysql 客户端默认 latin1，会把阿语等种子内容双重编码
	docker exec -i wmcs-mysql mysql --default-character-set=utf8mb4 -uroot -proot wmcs < deploy/seed/seed.sql

# 种子内容写入 ES（seed 绕过发布链路，需手动触发摄取；需 Python 服务在跑）
kb-reindex:
	bash deploy/seed/reindex-kb.sh

dev-down:
	$(COMPOSE_DEV) down

dev-logs:
	$(COMPOSE_DEV) logs -f

build:
	cd cs-java && mvn -q -B package -DskipTests
	cd web-console && npm run build
	cd web-widget && npm run build

# ---------- staging 全栈（M4-T4.4）：本地 Docker VM 即 staging，与 deploy/k8s 同构 ----------
staging:
	bash deploy/staging/up.sh

staging-down:
	docker compose -f deploy/docker-compose.staging.yml --env-file deploy/staging.env down

staging-logs:
	docker compose -f deploy/docker-compose.staging.yml --env-file deploy/staging.env logs -f

# 压测（M4-T4.3）：STAGING=1 时经 web 反代（:8088），否则直连 cs-server
loadtest:
	cd ai-python && uv run python ../deploy/load/loadtest.py --base $${BASE:-http://localhost:8088} --concurrency $${CONCURRENCY:-500} --messages $${MESSAGES:-3}
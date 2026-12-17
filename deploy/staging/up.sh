#!/usr/bin/env bash
# staging 一键部署（M4-T4.4）：本地 Docker VM 即 staging，与 deploy/k8s 同构。
#
# 用法（仓库根目录）：bash deploy/staging/up.sh [--no-build] [--no-ai-keys] [--no-reindex]
#   --no-build    跳过镜像构建（镜像未变时加速）
#   --no-ai-keys  不从本机 dev 库同步 ai_* 后台配置（默认同步，便于真实向量/LLM 验收）
#   --no-reindex  跳过 ES 全量回灌（默认执行；增量摄取由发布链路负责）
#
# 产物：
#   deploy/staging.env        随机密钥（首次生成，已 git 忽略）
#   deploy/data-staging/      RocketMQ bind mount（已 git 忽略）
# 验收：
#   http://localhost:8088/        管理后台（admin / admin123）
#   http://localhost:8088/demo/   Widget 演示
#   curl http://localhost:8088/api/u/v1/sessions -X POST -H 'Content-Type: application/json' -d '{"locale":"en_US"}'
set -euo pipefail
cd "$(dirname "$0")/../.."

COMPOSE="docker compose -f deploy/docker-compose.staging.yml --env-file deploy/staging.env"
BUILD=1
SYNC_AI_KEYS=1
REINDEX=1
for arg in "$@"; do
  case "$arg" in
    --no-build) BUILD=0 ;;
    --no-ai-keys) SYNC_AI_KEYS=0 ;;
    --no-reindex) REINDEX=0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

# ---------- 1. 环境文件（随机密钥） ----------
if [ ! -f deploy/staging.env ]; then
  echo "==> generating deploy/staging.env (random secrets)"
  rand() { openssl rand -hex "${1:-24}" 2>/dev/null || head -c 48 /dev/urandom | od -An -tx1 | tr -d ' \n' | head -c 48; }
  cat > deploy/staging.env <<EOF
MYSQL_ROOT_PASSWORD=$(rand 16)
MYSQL_PASSWORD=$(rand 16)
JWT_SECRET=$(rand 32)
INTERNAL_TOKEN=$(rand 24)
EOF
  echo "    done (git-ignored)"
fi
# shellcheck disable=SC1091
set -a; . deploy/staging.env; set +a

mkdir -p deploy/data-staging/rocketmq/namesrv-logs deploy/data-staging/rocketmq/broker-store deploy/data-staging/rocketmq/broker-logs

# ---------- 2. 构建与拉起 ----------
if [ "$BUILD" = "1" ]; then
  echo "==> building images (cs-server / ai-python / web)"
  $COMPOSE build
fi
echo "==> starting dependencies"
$COMPOSE up -d --wait mysql redis rocketmq-namesrv rocketmq-broker elasticsearch
echo "==> starting applications (cs-server 启动时自动 Flyway 迁移)"
$COMPOSE up -d --wait cs-server ai-api web

# ---------- 3. ES 索引 ----------
echo "==> ensuring ES indices"
bash deploy/es/init-es.sh http://localhost:9201

# ---------- 4. 种子（幂等） ----------
echo "==> seeding (idempotent, utf8mb4)"
$COMPOSE --profile tools run --rm db-seed

# ---------- 5. 后台 AI 配置同步（可选） ----------
if [ "$SYNC_AI_KEYS" = "1" ]; then
  echo "==> syncing ai_* config from local dev DB (set --no-ai-keys to skip)"
  # 本机 dev 库（:3306）的 ai_llm/ai_embedding/ai_rerank 若已配置密钥，复制到 staging 库，
  # 让 staging 的 LLM/向量/重排与本地验收口径一致（密钥属于本机配置，不写入仓库）。
  for key in ai_llm ai_embedding ai_rerank kb_settings; do
    value=$(docker exec wmcs-mysql mysql -uroot -proot wmcs -N -e \
      "SELECT CAST(value_json AS CHAR) FROM config_entry WHERE config_key='$key'" 2>/dev/null || true)
    if [ -n "$value" ] && [ "$value" != "NULL" ]; then
      esc=${value//\'/\'\'}
      docker exec -i wmcs-stg-mysql mysql -uwmcs -p"$MYSQL_PASSWORD" wmcs --default-character-set=utf8mb4 -e \
        "UPDATE config_entry SET value_json='$esc' WHERE config_key='$key'" 2>/dev/null \
        && echo "    $key synced" || echo "    $key skipped (staging db not ready?)"
    fi
  done
fi

# ---------- 6. 索引回灌 ----------
if [ "$REINDEX" = "1" ]; then
  echo "==> rebuilding search index (app.worker, uses backend ai config)"
  $COMPOSE --profile tools run --rm reindex
fi

# ---------- 7. 验收 ----------
echo "==> smoke checks"
curl -fs http://localhost:8081/healthz >/dev/null && echo "    cs-server /healthz OK"
curl -fs http://localhost:8001/healthz >/dev/null && echo "    ai-api /healthz OK"
curl -fs http://localhost:8088/healthz >/dev/null && echo "    web /healthz OK"
curl -fs http://localhost:9201 >/dev/null && echo "    es OK"

echo
echo "staging ready:"
echo "  console   http://localhost:8088/         (admin / admin123)"
echo "  widget    http://localhost:8088/demo/"
echo "  api       http://localhost:8081  (直连；经 web 同源走 http://localhost:8088/api)"
echo "  press     bash deploy/load/loadtest.py --base http://localhost:8088 --concurrency 500"
echo "  stop      docker compose -f deploy/docker-compose.staging.yml --env-file deploy/staging.env down"

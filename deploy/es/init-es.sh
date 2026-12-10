#!/usr/bin/env bash
# ES 索引初始化（幂等）：kb_chunks_v1 / faq_variants_v1 + 别名 kb_chunks / faq_variants
# 用法：deploy/es/init-es.sh [ES_URL]，默认 http://localhost:9200
set -euo pipefail

ES_URL="${1:-http://localhost:9200}"
DIR="$(cd "$(dirname "$0")" && pwd)"

wait_es() {
  for _ in $(seq 1 60); do
    if curl -fs "$ES_URL" >/dev/null 2>&1; then return 0; fi
    sleep 2
  done
  echo "ES not reachable at $ES_URL" >&2
  return 1
}

create_index_if_absent() {
  local index="$1" mapping="$2" alias="$3"
  if curl -fs "$ES_URL/$index" >/dev/null 2>&1; then
    echo "index $index exists, skip create"
  else
    curl -fs -X PUT "$ES_URL/$index" -H 'Content-Type: application/json' -d "@$mapping" >/dev/null
    echo "index $index created"
  fi
  # 别名指向当前版本索引（原子操作，幂等）
  curl -fs -X POST "$ES_URL/_aliases" -H 'Content-Type: application/json' \
    -d "{\"actions\":[{\"add\":{\"index\":\"$index\",\"alias\":\"$alias\"}}]}" >/dev/null
  echo "alias $alias -> $index ensured"
}

wait_es
create_index_if_absent "kb_chunks_v1"    "$DIR/kb_chunks_v1.json"    "kb_chunks"
create_index_if_absent "faq_variants_v1" "$DIR/faq_variants_v1.json" "faq_variants"
echo "ES init done: $ES_URL"
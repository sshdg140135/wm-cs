#!/usr/bin/env bash
# 种子内容重摄取（M4-T4.1）：直接写库的 seed 内容绕过发布链路，需手动触发 Python 摄取写入 ES。
# 用法：deploy/seed/reindex-kb.sh [AI_URL] [INTERNAL_TOKEN]，默认 http://localhost:8000 + dev-internal-token
# 幂等：摄取按 (article_version_id, seq) 覆盖写，重复执行安全。
set -euo pipefail

AI_URL="${1:-http://localhost:8000}"
TOKEN="${2:-dev-internal-token}"

ingest() {
  local body="$1" label="$2"
  code=$(curl -s -o /tmp/reindex-out.json -w '%{http_code}' \
    -X POST "$AI_URL/internal/rag/ingest" \
    -H "Content-Type: application/json" \
    -H "X-Internal-Token: $TOKEN" \
    -d "$body")
  if [ "$code" != "200" ]; then
    echo "FAIL $label (HTTP $code): $(cat /tmp/reindex-out.json)" >&2
    return 1
  fi
  echo "OK $label: $(cat /tmp/reindex-out.json)"
}

fail=0
# 文章：遍历 MySQL 中当前发布版本（与 Python 全量重建口径一致）
versions=$(docker exec wmcs-mysql mysql -uroot -proot wmcs -N -e \
  "SELECT a.id, a.current_version_id FROM kb_article a WHERE a.status='published'" 2>/dev/null)
while read -r aid vid; do
  [ -z "$aid" ] && continue
  ingest "{\"type\":\"article\",\"id\":$aid,\"versionId\":$vid}" "article $aid v$vid" || fail=1
done <<< "$versions"

# FAQ：全部 published 条目
faqs=$(docker exec wmcs-mysql mysql -uroot -proot wmcs -N -e \
  "SELECT id FROM faq_entry WHERE status='published'" 2>/dev/null)
while read -r fid; do
  [ -z "$fid" ] && continue
  ingest "{\"type\":\"faq\",\"id\":$fid}" "faq $fid" || fail=1
done <<< "$faqs"

[ "$fail" = "0" ] && echo "reindex done" || { echo "reindex had failures" >&2; exit 1; }

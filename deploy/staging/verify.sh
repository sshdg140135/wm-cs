#!/usr/bin/env bash
# staging 验收（M4-T4.3/T4.4/T4.5）：冒烟 + 端到端 + 黄金路径 E2E + 压测。
# 用法：bash deploy/staging/verify.sh [--concurrency 500] [--skip-load]
# 前置：bash deploy/staging/up.sh 已完成（栈已起、种子已灌、索引已回灌）。
set -euo pipefail
cd "$(dirname "$0")/../.."

CONCURRENCY=500
SKIP_LOAD=0
for arg in "$@"; do
  case "$arg" in
    --concurrency=*) CONCURRENCY="${arg#*=}" ;;
    --concurrency) shift; CONCURRENCY="$1" ;;
    --skip-load) SKIP_LOAD=1 ;;
  esac
done

WEB=${STAGING_WEB_URL:-http://localhost:8088}
CS=${STAGING_CS_URL:-http://localhost:8081}
AI=${STAGING_AI_URL:-http://localhost:8001}
fail=0
step() { printf '\n== %s\n' "$*"; }
ok() { printf '   OK  %s\n' "$*"; }
bad() { printf '   FAIL %s\n' "$*"; fail=1; }

step "healthz（三层）"
curl -fs "$CS/healthz" >/dev/null && ok "cs-server" || bad "cs-server"
curl -fs "$AI/healthz" >/dev/null && ok "ai-api" || bad "ai-api"
curl -fs "$WEB/healthz" >/dev/null && ok "web" || bad "web"

step "管理端登录"
TOKEN=$(curl -fs -X POST "$CS/api/admin/v1/auth/login" -H 'Content-Type: application/json' \
  -d '{"userCode":"admin","password":"admin123"}' | python -c "import sys,json; print(json.load(sys.stdin)['data']['token'])")
[ -n "$TOKEN" ] && ok "login -> JWT" || bad "login"

step "用户端端到端（SSE：started → delta → completed）"
OUT=$(python - "$CS" <<'PY'
import json, sys, uuid, urllib.request
base = sys.argv[1]
def post(path, body, headers):
    req = urllib.request.Request(base + path, json.dumps(body).encode(),
                                 {"Content-Type": "application/json", **headers})
    return json.load(urllib.request.urlopen(req))
s = post("/api/u/v1/sessions", {"locale": "en_US"}, {})
tok = s["data"]["sessionToken"]
c = post("/api/u/v1/conversations", {"locale": "en_US"}, {"Authorization": f"Bearer {tok}"})
cid = c["data"]["conversationId"]
req = urllib.request.Request(
    f"{base}/api/u/v1/conversations/{cid}/messages",
    json.dumps({"clientMsgId": str(uuid.uuid4()), "type": "text",
                "text": "How long does delivery to the UAE take?"}).encode(),
    {"Content-Type": "application/json", "Authorization": f"Bearer {tok}",
     "Accept": "text/event-stream"})
events, reply = [], None
for raw in urllib.request.urlopen(req, timeout=120):
    line = raw.decode().strip()
    if line.startswith("event: "):
        events.append(line[7:])
    elif line.startswith("data: "):
        d = json.loads(line[6:])
        if d.get("reply"):
            reply = d["reply"]
print(json.dumps({"events": events, "reply": (reply or "")[:120]}))
PY
)
echo "   $OUT"
echo "$OUT" | grep -q '"message.completed"' && ok "SSE 回合完成" || bad "SSE 回合"
echo "$OUT" | grep -q '"reply": "[^"]' && ok "回复非空" || bad "回复为空"

step "ES 内容（检索可达）"
COUNT=$(curl -fs "http://localhost:9201/kb_chunks/_count" | python -c "import sys,json; print(json.load(sys.stdin)['count'])")
[ "$COUNT" -gt 0 ] && ok "kb_chunks=$COUNT docs" || bad "kb_chunks 为空（reindex 未执行？）"
FAQ=$(curl -fs "http://localhost:9201/faq_variants/_count" | python -c "import sys,json; print(json.load(sys.stdin)['count'])")
[ "$FAQ" -gt 0 ] && ok "faq_variants=$FAQ docs" || bad "faq_variants 为空"

step "黄金路径 E2E（Playwright，对 web 容器）"
( cd web-widget && STAGING_WEB_URL="$WEB/demo/" npx playwright test --config playwright.staging.config.ts ) \
  && ok "3 条黄金路径" || bad "E2E"

if [ "$SKIP_LOAD" = "0" ]; then
  step "压测（$CONCURRENCY 并发，经 web 反代 $WEB）"
  ( cd ai-python && uv run python ../deploy/load/loadtest.py --base "$WEB" \
      --concurrency "$CONCURRENCY" --messages 3 ) && ok "压测达标" || bad "压测未达标"
fi

step "汇总"
if [ "$fail" = "0" ]; then echo "STAGING VERIFY: PASS"; else echo "STAGING VERIFY: FAIL"; exit 1; fi

# staging 部署（M4-T4.4）：本地 Docker VM 即 staging

与 `deploy/k8s/` 同构的本地 staging：同一套应用镜像（cs-server / ai-python / web 静态站）、同样的
环境变量契约（Secret → 环境变量）、同样的 SSE 反代语义（Ingress ↔ nginx）。K8s 清单是生产目标形态，
本地 Docker 栈是它的「单机验证形态」——先在这里把 staging 验收跑绿，迁移 K8s 时只换编排不缺依赖。

## 一键部署

```bash
bash deploy/staging/up.sh            # 首次：生成随机密钥 → 构建镜像 → 拉起依赖与应用 → ES 索引 → 种子 → 回灌索引 → 冒烟
bash deploy/staging/up.sh --no-build # 镜像未变时加速
bash deploy/staging/up.sh --no-ai-keys  # 不把本机 dev 库的 ai_* 后台配置同步过来
```

默认会把本机 dev 库（`wmcs-mysql`，:3306）已配置的 `ai_llm/ai_embedding/ai_rerank/kb_settings`
同步进 staging 库，让 staging 的 LLM / 向量 / 重排与本地验收口径一致（密钥属于本机配置，不入仓库）。

## 访问入口

| 入口 | 地址 | 说明 |
|---|---|---|
| 管理后台 | http://localhost:8088/ | `admin / admin123`（seed） |
| Widget 演示 | http://localhost:8088/demo/ | 经 nginx 同源 `/api` 反代 |
| cs-server | http://localhost:8081 | 直连（调试） |
| ai-api | http://localhost:8001 | 直连（调试） |
| MySQL | localhost:3307 | `wmcs` / 密码见 `deploy/staging.env` |
| Redis | localhost:6380 | |
| ES | http://localhost:9201 | |
| RocketMQ namesrv | localhost:9877 | broker 仅容器网络可达（brokerIP1=rocketmq-broker） |

## 验收

```bash
# 端到端：发一条消息，应收到 SSE：message.started → delta… → message.completed
curl -N -X POST http://localhost:8081/api/u/v1/conversations/<id>/messages \
  -H 'Authorization: Bearer <sessionToken>' -H 'Content-Type: application/json' \
  -d '{"clientMsgId":"k1","type":"text","text":"How long does delivery take?"}'

# 压测（经 web 反代与直连各跑一次，对比反代开销）
python deploy/load/loadtest.py --base http://localhost:8088 --concurrency 500 --messages 3
python deploy/load/loadtest.py --base http://localhost:8081 --concurrency 500 --messages 3
```

结果记录到 `deploy/load/last-run.md`；达标后勾选 `.docs/launch-checklist.md` 的 C/D 段。

## 与 K8s（生产目标）的映射

| staging（compose） | k8s |
|---|---|
| `cs-server` 服务 + Dockerfile | `deploy/k8s/cs-server.yaml`（replicas=2） |
| `ai-api` 服务（--workers 4） | `deploy/k8s/ai-api.yaml`（replicas=2 × 镜像内 --workers 2） |
| `web`（nginx 静态站 + /api 反代） | `deploy/k8s/web.yaml` + `ingress.yaml` |
| `reindex` 作业（`python -m app.worker`） | `deploy/k8s/ai-worker-cron.yaml`（每日 CronJob） |
| `db-seed` 作业 | 迁移由 cs-server 启动时 Flyway 执行；种子按需手工 |
| `deploy/staging.env` | `deploy/k8s/secret.example.yaml` → Secret |

## 停止 / 清理

```bash
docker compose -f deploy/docker-compose.staging.yml --env-file deploy/staging.env down       # 停
docker compose -f deploy/docker-compose.staging.yml --env-file deploy/staging.env down -v    # 停并清数据卷
```

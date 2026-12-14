# staging K8s 部署（M4-T4.4）

## 交付物

| 文件 | 说明 |
|---|---|
| `kustomization.yaml` | 入口（`kubectl apply -k`）；镜像名/标签在这里改 |
| `app-config.yaml` | ConfigMap：非敏感配置（DB/ES/MQ 地址、内部 token 之外的项） |
| `secret.example.yaml` | Secret 模板（替换占位符后 apply，或改用 sealed-secrets） |
| `cs-server.yaml` | Deployment×2 副本 + Service（`/healthz` 探针） |
| `ai-api.yaml` | Deployment×2 副本 + Service（压测结论驱动，见 deploy/load/last-run.md） |
| `ai-worker-cron.yaml` | CronJob：每日 03:17 全量回灌索引（`python -m app.worker`） |
| `ingress.yaml` | Ingress（nginx；SSE 关闭缓冲、120s 读超时） |
| `../../cs-java/cs-server/Dockerfile` | cs-server 镜像（multi-stage maven → jre 21） |
| `../../ai-python/Dockerfile` | ai-python 镜像（uv 锁文件安装；默认 2 worker） |

镜像构建（仓库根目录，Dockerfile 需要看到整个仓库上下文）：

```bash
docker build -f cs-java/cs-server/Dockerfile -t wmcs/cs-server:0.1.0 .
docker build -f ai-python/Dockerfile -t wmcs/ai-python:0.1.0 .
```

## 部署步骤（staging）

1. 集群：命名空间 `wm-cs`；托管或自建 MySQL/Redis/ES/RocketMQ，地址写入 `app-config.yaml`；
2. Secret：复制 `secret.example.yaml` 填值后 apply（不要提交真实值）；
3. 镜像推送到 `kustomization.yaml` 里的 registry（修改 newName/newTag）；
4. `kubectl apply -k deploy/k8s`；`kubectl -n wm-cs rollout status deploy/cs-server deploy/ai-api`；
5. DB 迁移：`kubectl -n wm-cs run flyway --image=...` 或 CI job 执行 `mvn flyway:migrate`（V1–V3）；
6. 种子：`kubectl -n wm-cs exec ...` 或对 MySQL 直接执行 `deploy/seed/seed.sql`（utf8mb4！）；
7. ES 索引：`deploy/es/init-es.sh <ES_URL>`；
8. 验收：`curl https://staging.wmcs.example.com/healthz`；T4.3 的 500 并发压测对 staging 域名执行。

## 离线校验（无需集群）

```bash
kubectl kustomize deploy/k8s   # 渲染全部清单，CI 可直接跑
```

## 已知取舍

- 本目录不含 MySQL/ES/RocketMQ 的自建清单（建议托管服务）；若需自建，复用 `deploy/docker-compose.dev.yml` 的镜像版本另行编排；
- ai-api 的 2 副本是 T4.3 压测结论的直接响应（单进程瓶颈），500 并发正式验收时按需再调；
- 镜像内 ai-api 默认 `--workers 2`，与副本数的组合按 staging 实测再优化。

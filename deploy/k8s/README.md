# staging K8s 部署（M4-T4.4）

本地 Docker staging（`deploy/docker-compose.staging.yml`）是这套清单的单机验证形态：
同镜像、同环境变量契约、同 SSE 反代语义。先在本地把 staging 验收跑绿，再切到本清单。

## 交付物

| 文件 | 说明 |
|---|---|
| `kustomization.yaml` | 入口（`kubectl apply -k`）；镜像名/标签在这里改 |
| `app-config.yaml` | ConfigMap：非敏感配置（依赖分片地址、内部服务 URL；密码不进 ConfigMap） |
| `secret.example.yaml` | Secret 模板（替换占位符后 apply，或改用 sealed-secrets） |
| `cs-server.yaml` | Deployment×2 副本 + Service（`/healthz` 探针；启动时自动 Flyway 迁移） |
| `ai-api.yaml` | Deployment×2 副本 + Service（压测结论驱动，见 deploy/load/last-run.md） |
| `web.yaml` | Web 静态站（管理后台 + Widget 演示），Ingress 的 `/` 指向它 |
| `ai-worker-cron.yaml` | CronJob：每日 03:17 全量回灌索引（`python -m app.worker`，读取后台 AI 配置） |
| `ingress.yaml` | Ingress（nginx；`/api`→cs-server，`/`→web；SSE 关闭缓冲、120s 读超时） |
| `../../cs-java/cs-server/Dockerfile` | cs-server 镜像（multi-stage maven → jre 21） |
| `../../ai-python/Dockerfile` | ai-python 镜像（uv 锁文件安装；默认 2 worker） |
| `../web/Dockerfile` | web 镜像（console + widget 构建 → nginx） |

镜像构建（仓库根目录，Dockerfile 需要看到整个仓库上下文）：

```bash
docker build -f cs-java/cs-server/Dockerfile -t wmcs/cs-server:0.1.0 .
docker build -f ai-python/Dockerfile -t wmcs/ai-python:0.1.0 .
docker build -f deploy/web/Dockerfile -t wmcs/web:0.1.0 .
```

## 部署步骤（staging）

1. 集群：命名空间 `wm-cs`；托管或自建 MySQL/Redis/ES/RocketMQ，地址写入 `app-config.yaml`；
2. Secret：复制 `secret.example.yaml` 填值后 apply（不要提交真实值）；
3. 镜像推送到 `kustomization.yaml` 里的 registry（修改 newName/newTag）；
4. `kubectl apply -k deploy/k8s`；`kubectl -n wm-cs rollout status deploy/cs-server deploy/ai-api deploy/web`；
5. DB 迁移：无需单独执行——cs-server 启动时 Flyway 自动迁移（V1–V3，幂等）；
6. 种子：`kubectl -n wm-cs exec deploy/ai-api -- python -m app.worker` 不可代替 seed；
   种子 SQL 对 MySQL 执行：`kubectl -n wm-cs exec -i <mysql-pod> -- mysql --default-character-set=utf8mb4 ... < deploy/seed/seed.sql`；
7. ES 索引：`deploy/es/init-es.sh <ES_URL>`，随后执行第 6 步的 worker 回灌或触发发布链路；
8. 验收：`curl https://staging.wmcs.example.com/healthz`；T4.3 的 500 并发压测对 staging 域名执行。

## 离线校验（无需集群）

```bash
kubectl kustomize deploy/k8s   # 渲染全部清单，CI 可直接跑
```

## 已知取舍

- 本目录不含 MySQL/ES/RocketMQ 的自建清单（建议托管服务）；若需自建，复用 `deploy/docker-compose.dev.yml` 的镜像版本另行编排；
- ai-api 的 2 副本是 T4.3 压测结论的直接响应（单进程瓶颈），500 并发正式验收时按需再调；
- 镜像内 ai-api 默认 `--workers 2`，与副本数的组合按 staging 实测再优化；
- ConfigMap 不会展开 `$(VAR)`：MySQL 密码必须经 Secret → 环境变量（Python 侧用 MYSQL_HOST/PORT/USER/PASSWORD/DATABASE 分片拼装 DSN）。

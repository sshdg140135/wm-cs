# 部署资源

| 目录/文件 | 说明 |
|---|---|
| `docker-compose.dev.yml` | 本地开发依赖（MySQL/Redis/RocketMQ/ES），应用在宿主机跑（M0-T0.3） |
| `docker-compose.staging.yml` | **staging 全栈**：依赖 + 应用（cs-server/ai-api/web），本地 Docker VM 即 staging（M4-T4.4） |
| `staging/` | 一键部署脚本与说明（`bash deploy/staging/up.sh`），与 K8s 清单同构 |
| `staging.env.example` | staging 密钥模板（`up.sh` 首次自动生成 `staging.env`，已 git 忽略） |
| `web/` | Web 静态站镜像（管理后台 + Widget 演示 + `/api` 反代，SSE 不缓冲） |
| `es/` | ES 索引 mapping（M0-T0.5） |
| `k8s/` | staging / prod 清单（M4-T4.4，生产目标形态；与 compose.staging 同镜像同契约） |
| `seed/` | 种子数据、重摄取脚本、migrate 修复 |
| `load/` | 压测脚本与基线记录（M4-T4.3） |
| `drill/` | 故障演练脚本与记录（M4-T4.2） |

## 本地 staging 一键部署

```bash
bash deploy/staging/up.sh     # 等价 make staging
```

细节见 [staging/README.md](./staging/README.md)。

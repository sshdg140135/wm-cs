# 跨境物流客服系统（wm-cs）

[![CI](https://github.com/sshdg140135/wm-cs/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/sshdg140135/wm-cs/actions/workflows/ci.yml)

单实例机器人 MVP：Java 业务中台 + Python AI 平台 + 用户端 Widget + 管理后台。

- 产品设计：[.docs/design.md](.docs/design.md)（v0.8）
- 开发方案：[.docs/mvp-development-plan.md](.docs/mvp-development-plan.md)（v0.3）
- **任务台账与开发入口：[.docs/dev-tasks.md](.docs/dev-tasks.md)**

## 目录

| 目录 | 说明 |
|---|---|
| `cs-java/` | Java 业务中台（Maven 多模块：cs-common + cs-server） |
| `ai-python/` | Python AI 平台（FastAPI + LangGraph） |
| `web-widget/` | 用户端聊天组件（TS + Web Components + Vite） |
| `web-console/` | 管理后台（React + Vite + AntD） |
| `api/` | OpenAPI 契约（单一事实来源） |
| `deploy/` | docker-compose / ES mapping / K8s |

## 工具链要求

JDK 21、Maven 3.6+、Python 3.12 + uv、Node.js 20+。

本机若默认 `java` 不是 21，在根目录建 `.env.local` 覆盖（Makefile 会自动读取，该文件已被 git 忽略）：

```text
JAVA_HOME=D:/path/to/jdk21
```

## 常用命令

```bash
make env-check   # 查看当前工具链
make lint        # 静态检查（Java / Python / 前端）
make test        # 单元测试
```

## 开发方式

按 [.docs/dev-tasks.md](.docs/dev-tasks.md) 逐任务推进；每个任务完成即在台账标记状态并追加进度日志。
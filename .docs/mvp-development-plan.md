# 跨境物流客服系统 — MVP 开发方案

| 项目 | 内容 |
|---|---|
| 文档版本 | v0.3（**单实例机器人版**） |
| 更新日期 | 2026-12-09 |
| 关联文档 | [design.md](./design.md)（v0.8）、design.md 附录 E（单实例机器人 MVP 清单）、[dev-tasks.md](./dev-tasks.md)（52 项任务台账，**逐任务开发时以此文件为会话入口**） |
| 范围 | **单实例机器人** MVP（19 项）：单套机器人后台配置 + 用户端 Widget。**不做多国家/站点/渠道配置，无转人工、无坐席工作台** |
| 本文定位 | 工程落地文档：仓库结构、DDL、ES mapping、接口契约、LangGraph 实现、排期。与 design.md 冲突时以 design.md 为准；对 design.md 的落地细化在 §2.1 列明 |

---

## 1. 范围与目标

### 1.1 MVP 交付边界（v0.3 变更：单实例机器人）

- **部署形态**：单实例，一个机器人、一套知识库、一套配置；**不区分国家/站点/渠道**（`site_id`/`channel_id` 固定默认值，不对外暴露）
- 语言：`en_US` + `ar_SA`（含 RTL），用户可切换
- 渠道：Web Widget（匿名会话）
- 机器人：FAQ 直答、RAG 问答（带引用）、查件/时效/异常三件套（Mock）、翻译兜底、无答案兜底
- **管理后台：Bot 配置、Prompt、知识库（文章 + FAQ）、模型与成本视图**
- **用户端：会话、流式、语言切换、断线恢复**
- **不做（二期）**：多国家/站点/渠道配置、转人工、坐席工作台、SOP、AI 坐席草稿、质检、主管看板、CSAT、工单、WhatsApp、预算熔断、SSO/MFA

> **保留扩展位**：`conversation` 表保留 `site_id`/`channel_id`（填默认值）与 `queued`/`agent` 状态；`handoff`、`staff*`、`assignment`、`sop_*` 表在 V1 DDL 中建好但 MVP 不写入；`POST /handoff` 保留返回 `501`；LangGraph 中保留 `handoff` 节点占位。二期开启多站点/人工能力时无需改表结构与图骨架。

### 1.2 验收基线

| 维度 | 验收标准 |
|---|---|
| 功能 | 附录 E 19 项逐项通过验收（§14 给出里程碑 DoD） |
| 时延 | 机器人首 token P95 ≤ 1.5s；FAQ 直答 P95 ≤ 400ms |
| 质量 | 冒烟集（每语言 50–100 条）通过率 ≥ 90%；幻觉抽检 < 5%（一期放宽） |
| 可用性 | staging 连续 72h 无 P0/P1 故障；LLM/ES/工具三类故障注入后按 design.md §13.3 降级 |
| 多语言 | en_US/ar_SA 全链路可用；ar_SA 正确 RTL；未配置语种由 LLM 翻译且回复语种正确 |

---

## 2. 关键实现决策（对 design.md 的落地细化）

### 2.1 细化项（不改变产品设计，仅工程取舍）

| # | design.md 原文 | 本方案落地 | 理由 |
|---|---|---|---|
| 1 | Python 侧图状态用 checkpointer 持久化 | **Python 完全无状态**：Java 每轮传最近 N 条历史 + 会话槽位；LangGraph 仅在单轮内使用内存 checkpointer | 历史 Source of Truth 已在 Java；去掉跨轮状态可避免 Redis 状态漂移、简化回放与排障 |
| 2 | RocketMQ 双向事件 | **RocketMQ 只在 Java 侧生产/消费**；Python 摄取由 Java 消费者经内部 HTTP 触发 | Python 的 RocketMQ 客户端生态薄弱（多为旧版 C++ 封装），避免引入不稳定依赖 |
| 3 | `llm_call_log` 由网关记录 | Python LLM 网关**直写 MySQL 的 `llm_call_log` 单表**（该表由 AI 侧独占写） | 省一次内部调用；单表所有权清晰 |
| 4 | 会话槽位由图维护 | Java 在 `conversation.state_json` 维护跨轮槽位（`last_tracking_no`、`last_intent` 等），随请求下发 | 与 #1 配套；管理端排查也能直接读到槽位 |
| 5 | 「配置四层继承」 | 已按 v0.6 落为**三层**（平台 → 站点 → 渠道） | 已在 design.md 修订，此处仅为提醒 |
| 6 | 人工能力 | 表/接口/图节点**留位不实现**：`handoff` 等表 V1 建好不写入；`/handoff` 返回 501；`handoff` 节点短路 | 二期接入不改表结构、不改图骨架 |
| 7 | 多国家/站点 | **MVP 不做**：`site_id`/`channel_id` 固定默认值；无站点/渠道 CRUD；`config_entry.scope` 固定 `platform` | 二期开启多站点时只加 CRUD 与解析，不改表 |

### 2.2 版本与镜像

| 组件 | 版本 |
|---|---|
| JDK | 21（LTS） |
| Spring Boot | 3.3.x |
| MyBatis-Plus | 3.5.x |
| Python | 3.12 |
| FastAPI / Uvicorn | 最新稳定 |
| LangGraph / langchain-core | 最新稳定（锁定 minor） |
| MySQL | 8.0+（推荐 8.4 LTS） |
| Redis | 7.x |
| RocketMQ | 5.x |
| Elasticsearch | 8.15.x（`dense_vector` + kNN 必需 8.x） |
| Node.js | 20 LTS |

---

## 3. 仓库结构

单仓多模块（monorepo），目录即边界：

```text
wm-cs/
├── .docs/                          # 设计与方案文档（本文件所在）
├── api/                            # OpenAPI 契约（单一事实来源）
│   ├── openapi-user.yaml           # 用户端
│   ├── openapi-admin.yaml          # 管理端（MVP）；坐席端二期加 openapi-agent.yaml
│   └── openapi-internal.yaml       # Java ↔ Python 内部契约
├── cs-java/                        # Java 业务中台（Maven，模块化单体）
│   ├── pom.xml                     # parent
│   ├── cs-common/                  # 通用：错误码、DTO、雪花 ID、工具类
│   ├── cs-server/                  # 唯一可部署单元（Spring Boot 3）
│   │   └── src/main/java/com/wmcs/
│   │       ├── api/user/           # 用户端 REST + SSE
│   │       ├── api/admin/          # 管理端 REST
│   │       ├── api/internal/       # 内部服务（工具调用、运行时配置）
│   │       ├── conversation/       # 会话/消息/切语言（切国家与转人工二期）
│   │       ├── knowledge/          # 文章/FAQ CRUD、发布、事件
│   │       ├── tool/               # 工具运行时 + Mock 适配器
│   │       ├── config/             # 单套配置（scope=platform；三层解析二期）
│   │       ├── staff/              # 管理端账号（MVP 仅管理员；坐席二期）
│   │       ├── infra/              # MySQL/Redis/RocketMQ/ES 客户端、OTel
│   │       └── worker/             # RocketMQ 消费者（知识索引、审计）
│   └── cs-server/src/main/resources/
│       ├── db/migration/           # Flyway V1__init.sql ...
│       └── application.yml
├── ai-python/                      # Python AI 平台（单镜像，双进程）
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py                 # FastAPI 入口（api 进程）
│   │   ├── worker.py               # 摄取 worker 入口（worker 进程）
│   │   ├── routers/
│   │   │   ├── respond.py          # POST /internal/ai/respond（SSE）
│   │   │   ├── rag.py              # /internal/rag/query|faq-match|ingest
│   │   │   ├── llm.py              # /internal/llm/chat|translate
│   │   │   └── health.py
│   │   ├── graph/                  # LangGraph 定义
│   │   │   ├── state.py
│   │   │   ├── build.py
│   │   │   └── nodes/              # ingest/guard/understand/router/faq/rag/tool/postprocess
│   │   ├── llm/
│   │   │   ├── gateway.py          # 档位路由、重试、降级、日志
│   │   │   └── providers/openai.py
│   │   ├── embedding/
│   │   │   ├── aliyun_embedding.py # text-embedding-v4
│   │   │   └── aliyun_rerank.py    # qwen3.7-text-rerank
│   │   ├── retrieval/
│   │   │   ├── es_client.py
│   │   │   ├── hybrid.py           # kNN + BM25 → RRF
│   │   │   └── faq.py
│   │   ├── ingest/
│   │   │   ├── pipeline.py         # 解析→切分→向量化→写 ES
│   │   │   └── parsers.py          # md/html/pdf/docx
│   │   ├── java_client.py          # 调 Java 内部接口（工具、运行时配置）
│   │   └── settings.py
│   └── tests/
├── web-widget/                     # 用户端组件（TS + Web Components + Vite）
│   └── src/
│       ├── element.ts              # <wm-cs-widget> custom element
│       ├── sse.ts                  # fetch-based SSE 解析
│       ├── i18n/ (en_US.json, ar_SA.json)
│       └── styles/ (rtl.css, theme.css)
├── web-console/                    # 管理后台（React 18 + Vite + AntD）；坐席工作台二期
│   └── src/
│       ├── pages/agent/            # 工作台
│       ├── pages/admin/            # 管理后台
│       ├── api/                    # 生成自 OpenAPI
│       └── i18n/
├── deploy/
│   ├── docker-compose.dev.yml      # mysql/redis/rocketmq/es + apps
│   ├── es/kb_chunks_v1.json        # 索引 mapping
│   ├── es/faq_variants_v1.json
│   └── k8s/                        # deployment/service/configmap/secret
└── Makefile                        # 一键：make dev / make test / make e2e
```

**模块化单体的边界纪律**：`cs-server` 内按包分模块，禁止跨模块直接访问对方的 Mapper；跨模块只经 Service 接口。P2 若拆分微服务，按包边界平移即可。

---

## 4. 技术约定

| 项 | 约定 |
|---|---|
| ID | 数据库主键 `BIGINT UNSIGNED` 雪花 ID；对外暴露 `public_id CHAR(26)`（ULID） |
| 时间 | 全库存 UTC `DATETIME(3)`；展示层按 `site.timezone` 转换 |
| 编码 | MySQL `utf8mb4_0900_ai_ci`；API 全量 UTF-8；阿拉伯语不做 NFC/NFD 规范化（ES 侧处理） |
| 错误码 | `CS-<域>-<三位数>`，如 `CS-CONV-409`（已关闭会话不可切站点）、`CS-CONV-501`（转人工未开放）；统一响应体 `{code, message, traceId}` |
| Trace | W3C `traceparent`；`trace_id` 贯穿 Java → Python → LLM，落 `message.trace_id` 与 `llm_call_log.trace_id` |
| 鉴权（用户） | `POST /sessions` 发 `session_token`（UUID，Redis TTL 7d 滑动）；`Authorization: Bearer`；匿名 |
| 鉴权（管理端） | `POST /api/admin/v1/auth/login`（userCode + 密码 bcrypt）→ HS256 JWT（8h），claims：`userId, role, siteCode`；坐席端认证二期随 `/api/a/v1` 加入 |
| 内部鉴权 | 请求头 `X-Internal-Token: ${INTERNAL_TOKEN}`（密钥由 K8s Secret 注入） |
| 消息幂等 | 客户端带 `clientMsgId`；服务端按 `(conversation_id, client_msg_id)` 去重 |
| 单会话串行 | 同一会话的机器人回合串行处理：Java 侧 Redis 锁 `lock:conv:{id}`（TTL 30s） |
| 流式协议 | 用户端 SSE；事件类型见 §7.3；Python → Java 亦为 SSE（同一事件词汇） |

---

## 5. 数据库设计（MySQL 8 DDL）

> 完整脚本落 `cs-java/cs-server/src/main/resources/db/migration/V1__init.sql`（Flyway）。以下为 MVP 全量表，字段取值与 design.md §11 一致。

### 5.1 单套配置（MVP：无站点/渠道表）

> **MVP 不建 `site` / `channel` 表**。多语言由全局配置承担；`conversation.site_id`/`channel_id` 固定为 `0`（默认实例）。二期开启多站点时再引入下表（保留为设计参考，MVP 不执行）。

```sql
-- 全局配置（单实例）：key/value，scope 固定 platform
CREATE TABLE config_entry (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  config_key  VARCHAR(128)    NOT NULL,
  value_json  JSON            NOT NULL,
  version     INT             NOT NULL DEFAULT 1,
  updated_by  VARCHAR(64)     NOT NULL,
  created_at  DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at  DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_config (config_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='全局配置（单实例）';

-- MVP seed：写入一次即可
-- config_key='locales'  value={"primary":"en_US","supported":["en_US","ar_SA"],"rtl":["ar_SA"]}
-- config_key='brand'    value={"name":"XX Logistics","tone":"professional, courteous, concise"}
-- config_key='welcome'  value={"en_US":"Hi! How can I help?","ar_SA":"..."}
-- config_key='quick_replies' value=[...]
-- config_key='thresholds' value={"faq_direct_answer":0.86,"rag_min_score":0.55,"groundedness_min":0.70,"max_fallback_turns":2}
-- config_key='privacy_notice' value={"en_US":"...","ar_SA":"..."}
```

> **二期预留（不执行）**：`site`、`channel` 表；`config_entry` 追加 `scope`/`site_id`/`channel_id` 并按三层解析。届时通过一次迁移补字段与默认值即可，不改现有 key。

### 5.2 智能体配置

```sql
CREATE TABLE bot (
  id                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code               VARCHAR(64)     NOT NULL,
  name               VARCHAR(128)    NOT NULL,
  status             TINYINT         NOT NULL DEFAULT 1,
  current_version_id BIGINT UNSIGNED NULL,
  created_at         DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at         DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_bot_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='智能体实例（MVP 单实例）';

CREATE TABLE bot_version (
  id                  BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  bot_id              BIGINT UNSIGNED NOT NULL,
  version             INT             NOT NULL,
  flow_ref            VARCHAR(128)    NOT NULL COMMENT 'flow code@version',
  prompt_set_ref      VARCHAR(128)    NOT NULL COMMENT 'prompt code@version',
  model_policy_json   JSON            NOT NULL COMMENT '{intent:small, answer:large, translate:small...}',
  thresholds_json     JSON            NOT NULL,
  tools_json          JSON            NOT NULL COMMENT '[{name, enabled, mode}]',
  handoff_rule_set_ref VARCHAR(128)   NOT NULL,
  snapshot_json       JSON            NOT NULL COMMENT '发布时全量快照，会话回溯用',
  status              ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  published_at        DATETIME(3)     NULL,
  created_by          VARCHAR(64)     NOT NULL,
  created_at          DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_bot_version (bot_id, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Bot 版本（不可变快照）';

CREATE TABLE flow_definition (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code       VARCHAR(64)     NOT NULL,
  version    INT             NOT NULL,
  graph_json JSON            NOT NULL COMMENT '节点/边/路由规则（声明式）',
  status     ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  created_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_flow (code, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='流程定义';

CREATE TABLE prompt_template (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code       VARCHAR(64)     NOT NULL,
  scene      VARCHAR(32)     NOT NULL COMMENT 'system/rag_answer/tool_answer/handoff_summary/assist_draft/translate',
  locale     VARCHAR(10)     NOT NULL COMMENT 'll_CC；骨架可用 * 表示通用',
  content    MEDIUMTEXT      NOT NULL,
  version    INT             NOT NULL,
  status     ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  created_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_prompt (code, scene, locale, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Prompt 模板';

CREATE TABLE tool_definition (
  id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code          VARCHAR(64)     NOT NULL,
  contract_json JSON            NOT NULL COMMENT '入参/出参 JSON Schema',
  mode          ENUM('mock','real') NOT NULL DEFAULT 'mock',
  status        TINYINT         NOT NULL DEFAULT 1,
  updated_at    DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_tool_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='工具定义';

CREATE TABLE handoff_rule_set (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  code       VARCHAR(64)     NOT NULL,
  version    INT             NOT NULL,
  rules_json JSON            NOT NULL,
  status     ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  created_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_handoff (code, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='转人工规则集';
```

### 5.3 知识库

```sql
CREATE TABLE kb_article (
  id                 BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  category           VARCHAR(64)     NULL,
  tags               JSON            NULL,
  status             ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  current_version_id BIGINT UNSIGNED NULL,
  created_by         VARCHAR(64)     NOT NULL,
  created_at         DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at         DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_kb_article_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='RAG 文章（MVP 单套，无站点）';

CREATE TABLE kb_article_version (
  id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  article_id   BIGINT UNSIGNED NOT NULL,
  locale       VARCHAR(10)     NOT NULL COMMENT 'll_CC',
  title        VARCHAR(256)    NOT NULL,
  content_md   MEDIUMTEXT      NOT NULL,
  version      INT             NOT NULL,
  review_state ENUM('draft','reviewed','stale') NOT NULL DEFAULT 'draft',
  published_at DATETIME(3)     NULL,
  created_at   DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_kb_av (article_id, locale, version),
  KEY idx_kb_av_state (review_state)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='文章语言版本';

CREATE TABLE kb_chunk_index (
  chunk_id          CHAR(26)        NOT NULL COMMENT 'ULID',
  article_version_id BIGINT UNSIGNED NOT NULL,
  es_doc_id         VARCHAR(64)     NOT NULL,
  seq               INT             NOT NULL,
  meta_json         JSON            NOT NULL COMMENT '首部/章节路径/长度',
  created_at        DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (chunk_id),
  KEY idx_chunk_av (article_version_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='ES 文档关联表';

CREATE TABLE faq_entry (
  id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  category       VARCHAR(64)     NULL,
  priority       INT             NOT NULL DEFAULT 0,
  status         ENUM('draft','published','archived') NOT NULL DEFAULT 'draft',
  effective_from DATE            NULL,
  effective_to   DATE            NULL,
  created_at     DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at     DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_faq_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='FAQ 条目（MVP 单套）';

CREATE TABLE faq_variant (
  id       BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  faq_id   BIGINT UNSIGNED NOT NULL,
  locale   VARCHAR(10)     NOT NULL,
  question VARCHAR(512)    NOT NULL,
  PRIMARY KEY (id),
  KEY idx_variant_faq (faq_id, locale)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='FAQ 问法';

CREATE TABLE faq_answer (
  id        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  faq_id    BIGINT UNSIGNED NOT NULL,
  locale    VARCHAR(10)     NOT NULL,
  answer_md TEXT            NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_faq_answer (faq_id, locale)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='FAQ 答案';

CREATE TABLE unanswered_question (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  locale      VARCHAR(10)     NOT NULL,
  question    VARCHAR(1024)   NOT NULL,
  cluster_id  VARCHAR(64)     NULL,
  resolved    TINYINT         NOT NULL DEFAULT 0,
  created_at  DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_unanswered (resolved, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='未命中问题';
```

### 5.4 会话与消息（MVP 核心）

> MVP 只用 `status` 的 `bot` / `closed` 两态；`queued`/`agent`、`assigned_agent_id`、`queued_at`、`agent_joined_at` 为二期预留字段，DDL 一次建好。

```sql
CREATE TABLE conversation (
  id                BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  public_id         CHAR(26)        NOT NULL COMMENT 'ULID，对外暴露',
  bot_version_id    BIGINT UNSIGNED NOT NULL COMMENT '会话快照版本',
  anonymous_token   CHAR(36)        NOT NULL COMMENT '匿名会话 token',
  reply_locale      VARCHAR(10)     NOT NULL COMMENT '当前回复语种（只影响后续消息）',
  state_json        JSON            NOT NULL COMMENT '跨轮槽位：last_tracking_no/last_intent…',
  status            ENUM('bot','queued','agent','closed') NOT NULL DEFAULT 'bot',
  closed_reason     VARCHAR(32)     NULL COMMENT 'user_closed/agent_closed/timeout',
  assigned_agent_id BIGINT UNSIGNED NULL COMMENT '二期',
  started_at        DATETIME(3)     NOT NULL,
  queued_at         DATETIME(3)     NULL COMMENT '二期',
  agent_joined_at   DATETIME(3)     NULL COMMENT '二期',
  closed_at         DATETIME(3)     NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uk_conv_public (public_id),
  KEY idx_conv_token (anonymous_token, status),
  KEY idx_conv_started (status, started_at),
  KEY idx_conv_agent (assigned_agent_id, status)   -- 二期
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='会话';

CREATE TABLE message (
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  conversation_id BIGINT UNSIGNED NOT NULL,
  seq             INT             NOT NULL COMMENT '会话内自增序号',
  client_msg_id   VARCHAR(64)     NULL COMMENT '客户端幂等键',
  sender_type     ENUM('user','bot','agent','system') NOT NULL,
  sender_id       VARCHAR(64)     NULL COMMENT '坐席 userCode / bot code',
  content_type    VARCHAR(16)     NOT NULL DEFAULT 'text' COMMENT 'text/card/attachment',
  content_json    JSON            NOT NULL,
  locale          VARCHAR(10)     NULL COMMENT '本条消息实际语种',
  trace_id        CHAR(32)        NULL,
  created_at      DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_msg_seq (conversation_id, seq),
  UNIQUE KEY uk_msg_client (conversation_id, client_msg_id),
  KEY idx_msg_conv_time (conversation_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='消息（量大，后续按月分区）';

CREATE TABLE message_attachment (
  id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  message_id BIGINT UNSIGNED NOT NULL,
  type       VARCHAR(16)     NOT NULL,
  oss_key    VARCHAR(512)    NOT NULL,
  meta_json  JSON            NULL,
  PRIMARY KEY (id),
  KEY idx_att_msg (message_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE handoff (   -- 二期表：MVP 建表但不写入
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  conversation_id BIGINT UNSIGNED NOT NULL,
  reason          VARCHAR(32)     NOT NULL COMMENT 'user_request/low_confidence/sentiment/sensitive/tool_failure/unresolved',
  priority        ENUM('normal','high') NOT NULL DEFAULT 'normal',
  package_json    JSON            NOT NULL COMMENT '交接包：summary/entities/attempts/suggested_reply',
  status          ENUM('queued','accepted','cancelled') NOT NULL DEFAULT 'queued',
  queued_at       DATETIME(3)     NOT NULL,
  accepted_at     DATETIME(3)     NULL,
  agent_id        BIGINT UNSIGNED NULL,
  PRIMARY KEY (id),
  KEY idx_handoff_conv (conversation_id),
  KEY idx_handoff_queue (status, priority, queued_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='转人工';

CREATE TABLE conversation_summary (
  conversation_id BIGINT UNSIGNED NOT NULL,
  summary         TEXT            NOT NULL,
  intent          VARCHAR(64)     NULL,
  result          VARCHAR(32)     NULL,
  tags            JSON            NULL,
  generated_by    VARCHAR(16)     NOT NULL COMMENT 'ai/agent',
  edited_by       VARCHAR(64)     NULL,
  updated_at      DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (conversation_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='会话小结';
```

### 5.5 坐席与路由（**二期表，V1 建表但不写入**）

```sql
CREATE TABLE staff (
  id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_code     VARCHAR(64)     NOT NULL COMMENT '登录标识',
  name          VARCHAR(64)     NOT NULL,
  password_hash VARCHAR(128)    NOT NULL COMMENT 'bcrypt',
  role          ENUM('admin','supervisor','agent') NOT NULL DEFAULT 'agent',
  status        TINYINT         NOT NULL DEFAULT 1,
  created_at    DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_staff_code (user_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='坐席/管理员';

-- 一个坐席只绑定一个站点（PK 即约束）
CREATE TABLE staff_site_binding (
  staff_id BIGINT UNSIGNED NOT NULL,
  site_id  BIGINT UNSIGNED NOT NULL,
  PRIMARY KEY (staff_id),
  KEY idx_ssb_site (site_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='坐席站点绑定（唯一）';

CREATE TABLE staff_skill (
  staff_id   BIGINT UNSIGNED NOT NULL,
  skill_code VARCHAR(32)     NOT NULL COMMENT 'tracking/customs/claims',
  level      TINYINT         NOT NULL DEFAULT 1,
  PRIMARY KEY (staff_id, skill_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE staff_presence (
  staff_id   BIGINT UNSIGNED NOT NULL,
  state      ENUM('offline','idle','busy','away') NOT NULL DEFAULT 'offline',
  capacity   TINYINT         NOT NULL DEFAULT 5,
  active_cnt TINYINT         NOT NULL DEFAULT 0,
  updated_at DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (staff_id),
  KEY idx_presence_state (state)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE routing_queue (
  id               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  site_id          BIGINT UNSIGNED NOT NULL,
  name             VARCHAR(64)     NOT NULL,
  skill_filter_json JSON           NULL,
  priority         INT             NOT NULL DEFAULT 0,
  status           TINYINT         NOT NULL DEFAULT 1,
  PRIMARY KEY (id),
  KEY idx_queue_site (site_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE assignment (
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  conversation_id BIGINT UNSIGNED NOT NULL,
  agent_id        BIGINT UNSIGNED NOT NULL,
  accepted_at     DATETIME(3)     NOT NULL,
  ended_at        DATETIME(3)     NULL,
  end_reason      VARCHAR(32)     NULL,
  PRIMARY KEY (id),
  KEY idx_assign_conv (conversation_id),
  KEY idx_assign_agent (agent_id, ended_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
```

### 5.6 平台表

```sql
CREATE TABLE llm_call_log (
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  trace_id        CHAR(32)        NOT NULL,
  conversation_id BIGINT UNSIGNED NULL,
  site_id         BIGINT UNSIGNED NOT NULL DEFAULT 0,
  task            VARCHAR(32)     NOT NULL COMMENT 'intent/rag_answer/tool/translate/handoff_summary/assist_draft/guard',
  provider        VARCHAR(32)     NOT NULL DEFAULT 'openai',
  model           VARCHAR(64)     NOT NULL,
  prompt_version  VARCHAR(64)     NULL,
  input_tokens    INT             NOT NULL DEFAULT 0,
  output_tokens   INT             NOT NULL DEFAULT 0,
  cost_usd        DECIMAL(12,6)   NOT NULL DEFAULT 0,
  latency_ms      INT             NOT NULL DEFAULT 0,
  status          VARCHAR(16)     NOT NULL COMMENT 'ok/error/fallback',
  error_code      VARCHAR(64)     NULL,
  created_at      DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_llm_site_time (site_id, created_at),
  KEY idx_llm_trace (trace_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='LLM 调用审计（AI 侧独占写）';

CREATE TABLE audit_log (
  id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  site_id     BIGINT UNSIGNED NOT NULL DEFAULT 0,
  actor_type  VARCHAR(16)     NOT NULL COMMENT 'staff/system/user',
  actor_id    VARCHAR(64)     NOT NULL,
  action      VARCHAR(64)     NOT NULL,
  object_type VARCHAR(32)     NOT NULL,
  object_id   VARCHAR(64)     NOT NULL,
  diff_json   JSON            NULL,
  created_at  DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_audit_time (created_at),
  KEY idx_audit_obj (object_type, object_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE outbox_event (
  id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  aggregate_type VARCHAR(32)     NOT NULL,
  aggregate_id   VARCHAR(64)     NOT NULL,
  event_type     VARCHAR(64)     NOT NULL,
  payload_json   JSON            NOT NULL,
  status         ENUM('pending','sent','failed') NOT NULL DEFAULT 'pending',
  retry_count    TINYINT         NOT NULL DEFAULT 0,
  created_at     DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  published_at   DATETIME(3)     NULL,
  PRIMARY KEY (id),
  KEY idx_outbox_status (status, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='事务性发件箱';
```

---

## 6. Elasticsearch 设计

### 6.1 索引与 mapping

**`kb_chunks_v1`（文章切片）**

```json
PUT kb_chunks_v1
{
  "settings": { "number_of_shards": 1, "number_of_replicas": 1 },
  "mappings": {
    "properties": {
      "chunk_id":      { "type": "keyword" },
      "article_id":    { "type": "keyword" },
      "article_version_id": { "type": "keyword" },
      "title":         { "type": "text", "fields": { "kw": { "type": "keyword", "ignore_above": 256 } } },
      "section_path":  { "type": "text" },
      "content":       { "type": "text" },
      "locale":        { "type": "keyword" },
      "tags":          { "type": "keyword" },
      "status":        { "type": "keyword" },
      "effective_from":{ "type": "date" },
      "effective_to":  { "type": "date" },
      "embedding": {
        "type": "dense_vector", "dims": 1024,
        "index": true, "similarity": "cosine",
        "index_options": { "type": "hnsw", "m": 16, "ef_construction": 100 }
      }
    }
  }
}
```

- `dims`：按 `text-embedding-v4` 官方支持维度确定（默认 1024，**开工首日核对官方文档并锁定**；维度变更需全量重建索引，提前定死）；
- 分词：MVP 用 `standard` 分词器（对 en/ar 基本可用）；若 BM25 召回质量不足，二期引入 `analysis-icu` 插件做多语言分词；
- **索引别名**：所有读写走别名 `kb_chunks` → `kb_chunks_v1`，重建索引时原子切换。

**`faq_variants_v1`（FAQ 问法）**

```json
PUT faq_variants_v1
{
  "settings": { "number_of_shards": 1, "number_of_replicas": 1 },
  "mappings": {
    "properties": {
      "faq_id":   { "type": "keyword" },
      "locale":   { "type": "keyword" },
      "question": { "type": "text" },
      "status":   { "type": "keyword" },
      "effective_from": { "type": "date" },
      "effective_to":   { "type": "date" },
      "embedding": {
        "type": "dense_vector", "dims": 1024,
        "index": true, "similarity": "cosine",
        "index_options": { "type": "hnsw", "m": 16, "ef_construction": 100 }
      }
    }
  }
}
```

### 6.2 检索策略（Python `retrieval/hybrid.py`）

1. 对查询做 embedding（text-embedding-v4）；
2. 并行两路：
   - kNN：`embedding` 余弦 top-40，filter：`status=published AND (effective_from<=now OR null) AND (effective_to>=now OR null)`；
   - BM25：`multi_match(title^2, content)` top-40，同一 filter；
3. Python 侧实现 RRF（`score = Σ 1/(k+rank), k=60`）融合为 top-20；
4. 调 **qwen3.7-text-rerank** 重排取 top-6；
5. 返回片段 + 来源（title、section_path、locale、article_id）。

FAQ 匹配独立：同一 embedding 查询 `faq_variants_v1`，top-1 相似度 ≥ `thresholds.faq_direct_answer`（默认 0.86）→ 直答；`[0.72, 0.86)` → 只作为「猜你想问」+ 进入 RAG。

> 注意：kNN 的 filter 在 ES 中是近邻后过滤（保障精度会降低召回速度），数据量 < 10 万 chunk 时可接受；量级上来后改用 `filter` + `num_candidates` 调参或按 site 拆索引。

---

## 7. 接口契约

> 完整定义见 `api/openapi-*.yaml`；以下为关键接口与语义。所有响应含 `traceId`。

### 7.1 用户端

```text
POST /api/u/v1/sessions
  body: { "locale": "en_US", "hostDomain": "shop.example.com" }
  → { "sessionToken": "...", "locales": {"primary":"en_US","supported":["en_US","ar_SA"],"rtl":["ar_SA"]},
      "channel": {"theme":{...},"welcome":{"en_US":"...","ar_SA":"..."},"quickReplies":[...]},
      "conversationId": null }

POST /api/u/v1/conversations
  header: Authorization: Bearer <sessionToken>
  body: { "locale": "en_US" }
  → { "conversationId": "01J...", "botVersionId": 12, "replyLocale": "en_US", "welcomeMessage": {...} }

POST /api/u/v1/conversations/{cid}/messages        (Accept: text/event-stream)
  body: { "clientMsgId": "uuid", "type": "text", "text": "where is my parcel UAE123" }
  → SSE（事件见 §7.3）

POST /api/u/v1/conversations/{cid}/switch-site
  → 501 { "code":"CS-CONV-501","message":"多国家切换暂未开放" }   // MVP 不提供；二期实现

PUT  /api/u/v1/conversations/{cid}/reply-locale
  body: { "locale": "ar_SA" }
  → 200 { "replyLocale": "ar_SA" }   // 只影响后续回复，历史消息不改

POST /api/u/v1/conversations/{cid}/handoff        → 501 { "code":"CS-CONV-501","message":"人工客服暂未开放" }
                                                    // 接口与错误码保留；二期实现为 202 入队
GET  /api/u/v1/conversations/{cid}/messages?beforeSeq=&limit=20 → 分页
```

### 7.2 管理端（MVP）

```text
POST /api/admin/v1/auth/login   { userCode, password } → { token, user:{userCode, role} }

管理端（/api/admin/v1，role=admin，MVP 单角色）：
  configs（全局 key/value）
  bots / bot-versions(:publish,:rollback,:diff) / prompts / tools（含 mock 故障开关）
  kb/articles(:publish,:rollback,:import,:reindex) / faq / unanswered-questions
  model-usage（llm_call_log 聚合：按日/任务）
  audit-logs
  统一 CRUD + 发布动作

### 7.2b 坐席端（**二期**，MVP 不实现）
  /api/a/v1/... + WS /ws/agent：登录、presence、会话列表、接起、发消息、备注、转接、小结、关闭。
  契约在二期补 openapi-agent.yaml；MVP 不部署该路由。

### 7.3 SSE 事件协议（用户端）

```text
event: message.started   data: { "messageId": "01J..." }
event: message.delta     data: { "messageId": "01J...", "text": "部分文本" }
event: tool.step         data: { "name": "track_shipment", "status": "running|done|failed", "summary": "已查到运单" }
event: citation          data: { "title": "清关指南", "section": "滞留处理" }
event: handoff.queued    data: { "position": 2, "estimatedWaitSec": 180 }   // 二期；MVP 不发出
event: agent.joined      data: { "agentName": "Sara" }
event: message.completed data: { "messageId": "01J...", "locale": "en_US", "citations": [...] }
event: error             data: { "code": "CS-AI-503", "message": "..." }
```

### 7.4 内部契约（Java ↔ Python）

```text
# Java → Python：机器人回合（流式）
POST /internal/ai/respond   (Accept: text/event-stream)
{
  "conversationId": "01J...",
  "botVersionId": 12,
  "replyLocale": "en_US",
  "supportedLocales": ["en_US","ar_SA"],
  "message": { "type": "text", "text": "..." },
  "history": [ {"senderType":"user","text":"...","locale":"en_US"}, ... ],   // 最近 20 条
  "slots": { "last_tracking_no": "UAE123" },
  "traceId": "4bf92f..."
}
→ SSE: delta / tool / citation / handoff / done / error
   done 事件携带: { "reply": "...", "locale": "en_US", "intent": "...", "entities": {...},
                   "citations": [...], "slots": {...}, "handoff": null }   // MVP handoff 恒为 null；二期填 {reason,priority,package}

# Python → Java：工具调用（同步）
POST /internal/tools/{toolCode}:invoke
{ "conversationId": "01J...", "params": { "trackingNo": "UAE123" } }
→ { "ok": true, "data": {...} } | { "ok": false, "errorCode": "TOOL_TIMEOUT" }

# Python → Java：运行时配置（按版本缓存，TTL 5min）
GET /internal/bots/versions/{botVersionId}/runtime-config?locale=en_US
→ { "thresholds": {...}, "tools": [{"code":"track_shipment","mode":"mock"}],
    "modelPolicy": {...},
    "prompts": { "system": "...", "ragAnswer": "...", "translate": "..." },
    "brand": {...}, "timezone": "UTC" }
    // 多站点 siteConfig 与 handoffRules 二期加入

# Java → Python：检索
POST /internal/rag/query      { locale, query, topK }
POST /internal/rag/faq-match  { locale, query, threshold }
POST /internal/rag/ingest     { "type": "article"|"faq", "id": 123 }   // 幂等，Java worker 触发
POST /internal/llm/translate  { text, targetLocale, sourceLocale? }

# 会话关闭（清理任何服务端缓存）
DELETE /internal/ai/conversations/{conversationId}
```

### 7.5 Mock 工具契约与样例数据

| 工具 | 入参 | 出参 |
|---|---|---|
| `track_shipment` | `{trackingNo}` | `{status, statusCode, events:[{time,location,desc}], estimatedDelivery, exception:{type,desc}?}` |
| `estimate_delivery` | `{origin,dest,service}` | `{minDays,maxDays}` |
| `list_exceptions` | `{trackingNo}` | `{exceptions:[{type,desc,actions}]}` |

**Mock 运单号规则**（固定语料，评测可用）：

| 运单号 | 场景 |
|---|---|
| `UAE1000000001` | 在途，预计 3 天后送达 |
| `UAE1000000002` | 清关滞留 3 天 |
| `UAE1000000003` | 派送失败（收件人不在） |
| `UAE1000000004` | 已签收 |
| `UAE1000000005` | 丢件（敏感场景 → MVP 返回说明并给替代建议；二期转人工） |
| 其他 | `not_found` |

故障注入：`tool_definition.status` 旁的配置项 `mock.fault` 支持 `timeout` / `error` / `empty` 三档，管理端可切换，用于演练与评测。

---

## 8. LangGraph 编排实现

### 8.1 状态定义（`app/graph/state.py`）

```python
from typing import TypedDict, Literal

Route = Literal["faq", "rag", "tool", "smalltalk", "handoff"]

class BotState(TypedDict, total=False):
    # 输入（Java 下发）
    conversation_id: str
    site_code: str
    reply_locale: str
    supported_locales: list[str]
    bot_version_id: int
    user_text: str
    history: list[dict]          # 最近 20 条
    slots: dict                  # 跨轮槽位
    trace_id: str
    config: dict                 # runtime-config（带缓存）

    # 处理中间态
    language: str
    guard_input: dict            # {pass_, reason}
    intent: str
    entities: dict
    sentiment: float
    route: Route
    faq_hit: dict | None
    chunks: list[dict]
    tool_calls: list[dict]       # [{name, params, result}]
    groundedness: float | None

    # 输出
    answer: str
    citations: list[dict]
    handoff: dict | None
    slots_out: dict
    errors: list[str]
```

### 8.2 图定义（`app/graph/build.py`）

```python
from langgraph.graph import StateGraph, END
from .state import BotState
from .nodes import ingest, guard_input, understand, route_node, \
                   faq_fast, rag_answer, tool_subgraph, smalltalk, no_answer, \
                   handoff_node, postprocess, guard_output

def build_graph(deps) -> StateGraph:
    g = StateGraph(BotState)
    g.add_node("ingest", lambda s: ingest(s, deps))
    g.add_node("guard_input", lambda s: guard_input(s, deps))
    g.add_node("understand", lambda s: understand(s, deps))
    g.add_node("router", route_node)
    g.add_node("faq_fast", lambda s: faq_fast(s, deps))
    g.add_node("rag_answer", lambda s: rag_answer(s, deps))
    g.add_node("tool_subgraph", lambda s: tool_subgraph(s, deps))
    g.add_node("smalltalk", lambda s: smalltalk(s, deps))
    g.add_node("no_answer", lambda s: no_answer(s, deps))          # MVP 兜底
    g.add_node("handoff", lambda s: handoff_node(s, deps))         # MVP 短路
    g.add_node("postprocess", lambda s: postprocess(s, deps))
    g.add_node("guard_output", lambda s: guard_output(s, deps))

    g.set_entry_point("ingest")
    g.add_edge("ingest", "guard_input")
    g.add_conditional_edges("guard_input", lambda s: "blocked" if not s["guard_input"]["pass_"] else "ok",
                            {"blocked": "postprocess", "ok": "understand"})
    g.add_edge("understand", "router")
    g.add_conditional_edges("router", lambda s: s["route"], {
        "faq": "faq_fast", "rag": "rag_answer", "tool": "tool_subgraph",
        "smalltalk": "smalltalk", "handoff": "handoff",
    })
    g.add_edge("faq_fast", "postprocess")
    g.add_conditional_edges("rag_answer",
        lambda s: "low" if (s.get("groundedness") or 0) < s["config"]["thresholds"]["groundedness_min"] else "ok",
        {"low": "no_answer", "ok": "postprocess"})   # 二期: "low" -> "handoff"
    g.add_edge("tool_subgraph", "postprocess")
    g.add_edge("smalltalk", "postprocess")
    g.add_edge("no_answer", "postprocess")
    g.add_edge("handoff", "postprocess")
    g.add_edge("postprocess", "guard_output")
    g.add_edge("guard_output", END)
    return g.compile()   # 单轮内存执行，无跨轮 checkpointer（见 §2.1-1）
```

### 8.3 关键节点实现要点

| 节点 | 实现 |
|---|---|
| `ingest` | 语言识别（先规则后小模型）；PII 标记（运单号正则 `[A-Z]{2,3}\d{9,12}[A-Z]{0,2}`）；合并 `history` 为上下文 |
| `guard_input` | 提示注入规则（"ignore previous" 等）+ 小模型分类；命中 → 直接安全话术（`postprocess` 走兜底分支） |
| `understand` | 小模型结构化输出（JSON Schema）：`intent/entities/sentiment`；解析失败重试 1 次后降级为 `other` |
| `router` | 纯规则：`request_human` → handoff（**MVP 短路**）；FAQ 命中 ≥ 阈值 → faq；命中 `tracking_no` 或 `tracking_*` 意图 → tool；`smalltalk` → smalltalk；其余 → rag |
| `faq_fast` | 调 `/internal/rag/faq-match`；命中直答（**不经过生成模型**）；答案语种 ≠ `reply_locale` 时走翻译任务 |
| `rag_answer` | `/internal/rag/query` → 组装 `system` prompt（注入 `<knowledge>`）→ 大模型流式生成 → Groundedness 自检（小模型判定+规则）；不达标 → `no_answer`（明确说明 + 替代问法） |
| `tool_subgraph` | 参数抽取 → `POST /internal/tools/{code}:invoke`（最多 2 个工具）→ 携带结果让大模型解释；工具失败重试 1 次后 → `no_answer` |
| `handoff` | **MVP 短路节点**：直接返回「人工客服暂未开放」话术 + 替代建议，不生成交接包；二期替换为生成交接包并触发队列 |
| `no_answer` | **MVP 新增**：给出明确说明 + 2–3 个替代问法/快捷问题，不编造 |
| `postprocess` | 语言校验（输出语种 ≠ `reply_locale` → 翻译）；引用标注；运单号脱敏规则；卡片化（查件结果转 card） |
| `guard_output` | 禁用话术检查（禁止承诺送达时间/赔付）+ 合规声明注入 |

### 8.4 LLM 网关（`app/llm/gateway.py`）

```python
TIERS = {
    "small":  settings.openai_model_small,    # 意图/护栏/翻译/判定
    "medium": settings.openai_model_medium,   # 交接包/草稿
    "large":  settings.openai_model_large,    # RAG/工具编排
}

async def chat(task: str, tier: str, messages, stream=True, trace=None):
    # 1) 记录开始；2) 调 OpenAI；3) 失败重试 1 次（指数退避）
    # 4) 仍失败 → 同档位降级模型（settings.openai_model_fallback）
    # 5) 写 llm_call_log（直接 INSERT MySQL，异步 fire-and-forget）
```

- 前缀缓存：system prompt 保持稳定前缀（语言规则/工具说明在前，`<knowledge>` 在末尾），命中 OpenAI prompt caching；
- 成本：按官方单价表在网关内置 `MODEL_PRICE` 映射，落库 `cost_usd`；
- 翻译任务：`task="translate"` 走 `small` 档；固定文案按 `sha256(text+locale)` 缓存译文（Redis，TTL 7d）。

---

## 9. 关键流程实现

### 9.1 消息主链路（Java 侧）

```text
1. 鉴权 → 会话归属校验（anonymous_token 匹配）→ 会话状态检查（bot 状态才走机器人）
2. 幂等检查（client_msg_id）→ 用户消息落库（seq 自增）
3. 抢会话锁 lock:conv:{id}（30s）
4. 组装上下文：history（最近 20 条）+ slots + botVersionId + replyLocale
5. 调 Python /internal/ai/respond（SSE 透传）
6. 转发事件给客户端；收到 done：
   - 机器人消息落库（含 citations、locale）
   - 更新 conversation.state_json（slots_out）
   - handoff 字段 MVP 恒为 null（节点短路，不触发队列）
7. 放锁；异常 → error 事件 + 审计
```

**降级**（design §13.3 落地）：
- Python 5xx/超时（连接 3s，首字节 10s，总时长 60s）→ 返回兜底话术 + 替代问法；
- 全部 LLM 不可用 → Python 返回 `CS-AI-503`，Java 侧仍可 FAQ 精确匹配（Java 内置 FAQ 精确查 MySQL 兜底）；
- ES 不可用 → Python 只走 BM25 失败 → 返回 `CS-RAG-503` → Java 兜底同上。

### 9.2 转人工（**二期**，MVP 不实现）

```text
MVP 行为：Python handoff 节点短路 → 返回「人工客服暂未开放」话术；
          POST /handoff 返回 501；conversation 状态只经历 bot → closed。

二期实现（保留设计）：done.handoff = { reason, priority, package } →
  1. conversation.status: bot → queued；写 handoff（queued）
  2. 路由：本站点在线坐席池，技能匹配 → 空闲度 → 最近接起时间；无在线坐席保持 queued
  3. 分配成功 → WS 推送坐席端（含交接包）；用户端收到 handoff.queued / agent.joined
  4. 坐席接起 → conversation.status=agent；写 assignment；通知用户
```

### 9.3 切换国家（仅机器人阶段）

```text
用户点选新国家 → Widget 弹确认「将结束当前会话并重新开始」→ 确认后：
Java：
  1. 校验 conversation.status == bot，否则 409 CS-CONV-409
  2. 旧会话：status=closed, closed_reason=site_switched, closed_at=now
  3. 新建会话：新 site_id / bot_version_id（新站点当前发布版本）/ reply_locale=新站点主语言
  4. 异步 DELETE /internal/ai/conversations/{oldId}（清理任何服务端缓存）
  5. 返回新会话 + 新站点 bootstrap
Widget：清空消息区，渲染新站点欢迎语与快捷问题
```

### 9.4 切换语言

```text
PUT reply-locale → 校验 locale ∈ site.supported_locales → 更新 conversation.reply_locale
历史消息：不做任何修改（message.locale 保持原值）
后续回复：Python 按 reply_locale 输出；固定文案/翻译按最新值
自动跟随：仅当用户从未手动切换过（conversation.state_json.locale_manual=false）时，识别结果才写回 reply_locale
```

### 9.5 知识发布 → 索引（RocketMQ 链路）

```text
管理端发布文章/FAQ → Java 事务内写 outbox_event(kb.published) → 事务提交
→ Outbox 轮询（500ms）发 RocketMQ topic: kb.events
→ Java worker 消费 → 调 Python POST /internal/rag/ingest {type, id}（幂等）
→ Python 摄取：读 MySQL 源内容 → 切分 → text-embedding-v4（批量 ≤10/请求）→ 写 ES
→ 成功后删除旧版本文档；失败 → 重试 3 次（退避）→ 审计告警
```

---

## 10. 配置模型落地

### 10.1 配置项 key 规范（MVP 全部为全局 key）

| key | 示例值 |
|---|---|
| `brand` | `{"name":"XX Logistics","logoUrl":"...","tone":"professional"}` |
| `locales` | `{"primary":"en_US","supported":["en_US","ar_SA"],"rtl":["ar_SA"]}` |
| `welcome` | `{"en_US":"Hi! How can I help?","ar_SA":"..."}` |
| `quick_replies` | `[{"id":"track","labels":{"en_US":"Track my parcel"}}]` |
| `web.allowed_domains` | `["shop.example.com"]` |
| `web.theme` | `{"primary":"#0B5FFF","radius":12}` |
| `thresholds` | `{"faq_direct_answer":0.86,"rag_min_score":0.55,"groundedness_min":0.70,"max_fallback_turns":2}` |
| `privacy_notice` | `{"en_US":"...","ar_SA":"..."}` |

> 二期多站点时，上表 key 追加 `site`/`channel` 维度的覆盖记录（见 §5.1 预留说明）。

### 10.2 解析顺序

```text
# MVP：单层，直接读取
resolve(key): return config_entry[key]

# 二期（三层）：
resolve(key, siteId, channelId):
  v = platform_entry(key)
  v = merge(v, site_entry(key, siteId))
  v = merge(v, channel_entry(key, channelId))
  return v
```

- 深合并（对象逐 key、数组整体替换）；
- 结果缓存：Caffeine 本地缓存（TTL 60s）+ 版本号失效（发布事件广播）；
- **Bot 版本快照**：发布 bot_version 时，把当时生效的 thresholds/modelPolicy/tools 全量写入 `snapshot_json`，会话只认 `bot_version_id`。

---

## 11. 前端实现要点

### 11.1 web-widget（用户端）

- 交付物：`<script src="https://cdn.../widget.js">` + `<wm-cs-widget locale="en_US">`（MVP 无 `site-code`）；
- iframe 或 Shadow DOM 二选一：**MVP 用 Shadow DOM**（样式隔离够用，避免 iframe 通信成本）；
- 结构：Launcher（气泡按钮）→ Panel（聊天窗）→ 顶部**「语言」选择器**（en_US / ar_SA）；
- 语言切换：即时生效，无提示；仅更新 `reply_locale`；**MVP 不做国家切换**；
- RTL：`dir` 属性按 locale 设置；`ar_SA` 使用 `Noto Naskh Arabic`；间距用 logical properties（`margin-inline-start` 等）；
- SSE：`fetch` + `ReadableStream` 解析（不用 EventSource，便于带 Header）；
- 断线重连：断线后重连 `messages?afterSeq=` 补齐；`sessionToken` 存 `localStorage`（匿名）；
- 弱网降级：SSE 连续失败 3 次 → 轮询 `GET messages?afterSeq=`。

### 11.2 web-console（坐席 + 管理）

- React 18 + Vite + TS + Ant Design 5 + Zustand（轻状态）；
- **管理后台页面（MVP）**：Bot 版本（发布/回滚）、Prompt、工具（含 Mock 故障开关）、文章（编辑/导入/发布）、FAQ、未命中问题、成本视图（无站点/渠道页）；
- 配置页为**单一套全局配置**（无「按国家」Tab，无双入口）；
- **坐席工作台为二期**：`pages/agent/` 目录 MVP 不创建，二期补。

---

## 12. 测试策略

| 层 | 工具 | 范围 |
|---|---|---|
| Java 单测 | JUnit 5 + AssertJ | Service 层；路由算法、配置合并、状态机 |
| Java 集成 | Testcontainers（MySQL/Redis/RocketMQ/ES） | Repository、消息链路、Outbox、SSE 转发 |
| Python 单测 | pytest | 节点逻辑（mock LLM/ES）、RRF 融合、切分器、出参校验 |
| Python 集成 | pytest + httpx + respx | SSE 输出、工具调用回环、降级路径 |
| 契约测试 | OpenAPI diff（CI） | `api/*.yaml` 变更必须 diff 通过 |
| E2E | Playwright | 3 条黄金路径：查件成功、FAQ 直答、切语言生效（+ 二期：切国家、转人工） |
| 评测冒烟 | Python 脚本 + 黄金集 JSON | 每次 Prompt/模型/流程变更跑 50–100 条/语言（en_US、ar_SA） |

**黄金集格式**（`ai-python/tests/eval/cases/core.jsonl`）：

```json
{"id":"core-001","locale":"en_US","input":"where is my parcel UAE1000000002",
 "expect":{"intent":"exception_status","must_contain":["customs"],"handoff":false},
 "assert":{"groundedness_min":0.7}}
```

CI 门槛（MVP 放宽）：冒烟通过率 ≥ 90%；P95 时延回归不超过基线 20%。

---

## 13. 部署与环境

### 13.1 本地开发（docker-compose.dev.yml）

```yaml
services:
  mysql:        { image: mysql:8.4, ports: ["3306:3306"], environment: [MYSQL_DATABASE=wmcs, MYSQL_ROOT_PASSWORD=root] }
  redis:        { image: redis:7, ports: ["6379:6379"] }
  rocketmq-namesrv: { image: apache/rocketmq:5.3.0, command: sh mqnamesrv, ports: ["9876:9876"] }
  rocketmq-broker:  { image: apache/rocketmq:5.3.0, depends_on: [rocketmq-namesrv], ports: ["10911:10911"] }
  elasticsearch: { image: docker.elastic.co/elasticsearch/elasticsearch:8.15.3, environment: [discovery.type=single-node, xpack.security.enabled=false], ports: ["9200:9200"] }
```

- 应用本体在宿主机跑（Java `./mvnw spring-boot:run`，Python `uv run uvicorn app.main:app`），热重载友好；
- `make dev` = compose 起依赖 + 建库 + 建索引 + 灌 Bot/知识样例数据（`deploy/seed/`）。

### 13.2 staging / prod（K8s）

| 工作负载 | 副本 | 说明 |
|---|---|---|
| cs-server | 2 | 无状态；HPA 按 CPU/连接数 |
| ai-api | 2 | SSE 长连接，按连接数 HPA |
| ai-worker | 1 | 摄取任务 |
| web-widget / web-console | — | 静态资源上 CDN / Nginx |
| mysql / redis / rocketmq / es | 托管或自建 | 主备 + 备份（RPO 15min） |

- 配置：`application.yml` + 环境变量；密钥（OpenAI Key、阿里云 AK/SK、INTERNAL_TOKEN、JWT Secret）走 Secret；
- 探针：`/healthz`（存活）、`/readyz`（依赖就绪）；
- 日志：JSON 结构化 + trace_id；OTel → Prometheus/Grafana/Loki。

### 13.3 关键环境变量

```text
OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL_SMALL|MEDIUM|LARGE|FALLBACK
ALIYUN_ACCESS_KEY_ID / ALIYUN_ACCESS_KEY_SECRET / ALIYUN_EMBEDDING_MODEL=text-embedding-v4
ALIYUN_RERANK_MODEL=qwen3.7-text-rerank
INTERNAL_TOKEN / JWT_SECRET
MYSQL_DSN / REDIS_ADDR / ROCKETMQ_NAMESRV / ES_URLS
```

---

## 14. 里程碑与排期

**人力假设**：1 Java + 1 Python + 1 前端 + 兼职 QA/产品。若单人开发，总周期约 ×2。

| 里程碑 | 周次 | 内容（附录 E 编号） | DoD |
|---|---|---|---|
| M0 基建 | W1–W2 | 1–4 | staging 可部署；compose 一键起依赖；全局配置 key/value API 可读写；ES 索引与别名就绪；CI 绿 |
| M1 配置与知识 | W2–W4 | 5–8 | 管理端可配置 Bot/Prompt/工具；文章与 FAQ 可编辑发布；发布后 30s 内 ES 可检索到 |
| M2 AI 闭环 | W4–W7 | 9–14 | 黄金路径：问答（FAQ/RAG 带引用/查件/翻译兜底/无答案兜底）跑通；冒烟集 ≥ 90%；LLM/ES 故障注入降级可用 |
| M3 用户端 | W5–W7（并行） | 15–17 | Widget 可嵌入 demo 页；en/ar 双语 + RTL；切语言符合 §9.4；断线恢复 |
| M4 上线 | W7–W8 | 18–19 | 内容完备；故障演练 + 压测（500 并发机器人会话）通过；72h 稳定性观察；上线 checklist 签核 |

**周级节奏**：周一计划 30min；周三中途对齐；周五 demo（staging）+ 更新本方案 §15 风险板。

**关键路径**：8（摄取）→ 10（检索）→ 11（主流程）→ 16（Widget）。M1 的摄取管道若延期，M2 起用「手写 chunk 直灌 ES」的临时脚本解除阻塞（脚本保留，作为评测工具）。

> v0.3 单实例化后总周期约 **8 周**：去掉多站点与坐席端后，配置与知识管理合一，M0 从 3 周缩到 2 周。

**逐任务开发**：上述 5 个里程碑已拆为 **52 个原子任务**，见 [dev-tasks.md](./dev-tasks.md)。每个任务的交付物、验收命令、依赖、前置阅读章节都在该台账中；日常开发（含 AI 会话接力）以台账为入口，完成一个任务即在台账标记 ✅ 并追加进度日志，本节的里程碑 DoD 作为阶段性验收总纲。

---

## 15. 风险与依赖（开发视角）

| 风险 | 影响 | 应对 |
|---|---|---|
| `text-embedding-v4` 维度/批量限制与假设不符 | 索引重建 | **W1 首日核对官方文档**锁定维度；索引带版本号可重建 |
| 阿里云 API 跨境可达性/限流 | 摄取慢、检索失败 | 重试 + 并发控制；BM25-only 兜底路径；staging 压测验证 |
| OpenAI 访问稳定性 | 机器人不可用 | 网关重试 + 降级模型；FAQ 直答不依赖 LLM；兜底话术 |
| ES kNN + filter 召回质量 | 答非所问 | 先跑 100 条真实问法调 `num_candidates`/`ef_search`；不足则 rerank 前置（先 rerank 后生成） |
| RocketMQ 本地开发门槛 | 开发效率 | compose 打包好；单机 namesrv+broker 够用；文档写死启动命令 |
| 阿语分词/检索质量 | BM25 召回差 | MVP 用 standard 分词 + 向量为主；二期评估 analysis-icu |
| SSE 长连接经代理被截断 | 流式中断 | Nginx `proxy_buffering off`、`proxy_read_timeout 300s`；客户端重连补拉 |
| Widget 样式被宿主污染 | 体验不一致 | Shadow DOM + 全部样式作用域内；提供 `theme` 变量覆盖白名单 |
| Mock 契约与真实接口偏差 | 二期返工 | Mock 的 OpenAPI 即真实接口契约草案，W2 前与物流接口方过一次评审 |
| 范围收窄后二期返工 | 多站点/人工接入改动大 | DDL 已建全部表（site/channel 表二期补）、`conversation` 留位、`/handoff` 与图节点留位；二期仅填实现 |

---

## 16. 开发启动清单（Day-1 ~ Day-3）

1. **仓初始化**：目录骨架（§3）、`Makefile`、ESLint/Prettier、Checkstyle/Spotless、ruff/black、CI（GitHub Actions 或 GitLab CI）；
2. **依赖起箱**：`make dev` 拉起 MySQL/Redis/RocketMQ/ES；建库（Flyway V1）+ 建索引（`deploy/es/*.json`）+ seed 数据（全局配置、Bot v1、2 篇 en_US 文章 + 1 篇 ar_SA、3 条 FAQ）；
3. **两条骨架链路先通**：
   - Java：`/api/u/v1/sessions` → `conversations` → 假 SSE 回「echo」；
   - Python：`/internal/ai/respond` → 固定回复 SSE；
   Java 接 Python 打通端到端（假数据，不接 LLM）；
4. **核对两件外部事实**：text-embedding-v4 维度与批量上限；qwen3.7-text-rerank 的调用方式与限额。写入 `README` 的 decisions 区；
5. **建黄金集空壳**：`ai-python/tests/eval/cases/core.jsonl`（先 20 条手写，M2 补到 100）。

---

## 17. 附录：与设计文档的对照

| design.md 章节 | 本方案对应 |
|---|---|
| §3 多国家站点模型（**二期目标形态**） | §5.1 单套配置（MVP）、预留说明 |
| §4 总体架构 | §3 仓库结构、§13 部署 |
| §5 用户端 | §7.1 API、§7.3 SSE、§11.1 Widget |
| §6.2 LangGraph 编排 | §8 图定义与节点 |
| §6.4 工具 Mock | §7.5 契约与样例 |
| §6.6 LLM 网关 | §8.4 网关实现 |
| §7 知识库 | §6 ES 设计、§9.5 索引链路 |
| §8 坐席工作台（**二期**） | §7.2b 接口占位、§11.2 说明 |
| §11 数据模型 | §5 DDL（含二期表） |
| §13.3 降级 | §9.1 降级段 |
| 附录 E MVP 清单（19 项单实例机器人） | §14 排期映射 |
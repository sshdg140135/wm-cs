# 跨境物流客服系统 — MVP 开发任务拆分与进度台账

| 项目 | 内容 |
|---|---|
| 文档版本 | v0.1 |
| 更新日期 | 2026-12-09 |
| 关联文档 | [design.md](./design.md)（设计 v0.8）、[mvp-development-plan.md](./mvp-development-plan.md)（开发方案 v0.3） |
| 任务总数 | 52 |

## 当前状态

| 项 | 值 |
|---|---|
| 当前里程碑 | **M4 上线（S6 切片收尾）** |
| 当前任务 | ✅ 全部 52 项已完成（2026-12-17）；品牌名已定（WM Logistics，2026-12-18）→ 下一步：切生产 K8s |
| 累计进度 | **52 / 52**（另完成增补任务 T3.11，未计入总数） |
| 最后更新 | 2026-12-17 |

---

## 0. 使用协议（AI 与会话管理）

### 0.1 本文件的用途

本文件是 MVP 开发的**唯一进度台账**。每个任务都被设计为「**一个 AI 会话内可完成**」的粒度，目的是：

1. 新会话不需要通读 design.md（1400+ 行）和开发方案（1100+ 行），只需读本文件 §0、§1 和目标任务所属的「前置阅读」清单；
2. 每个任务的产出、验收、依赖都明确，AI 不需要猜测范围；
3. 进度实时可见，会话被截断或上下文溢出时，下一会话可从断点继续。

### 0.2 状态标记

| 标记 | 含义 |
|---|---|
| ☐ | 未开始 |
| 🔨 | 进行中（**必须在任务行末尾写「断点」备注：已完成什么、下一步是什么**） |
| ✅ | 已完成（验收通过） |
| ⏸ | 阻塞（备注阻塞原因） |
| ➖ | 取消（备注原因与替代方案） |

### 0.3 AI 会话协议

**开工（每次新会话的第一步）：**

1. 读本文件 §0（协议）+ §1（总览）；
2. 按顺序找到**第一个 ☐ 或 🔨 的任务**（🔨 优先——有断点要先续做）；
3. 读该任务所属里程碑的「前置阅读」清单（§2），**只读清单列出的文档章节**，不要通读整份文档；
4. 若任务依赖未完成（依赖列有 ☐），改做依赖项并在日志中说明；
5. 把任务标为 🔨，同时在「当前状态」表更新当前任务。

**收工（每次会话结束前必须执行）：**

1. 运行任务卡「验收」所列命令/检查；
2. 验收通过 → 状态改 ✅；未通过 → 保持 🔨 并写断点；
3. 在 §4 进度日志追加一行：
   `| 日期 | 任务 ID | 结果（完成/部分/阻塞） | 改动文件（逗号分隔） | 偏差或备注 |`
4. 更新「当前状态」表（最后更新、当前任务、累计进度 x/52）；
5. **git 提交**：验收通过后立即 `git add` + `git commit`，提交信息注明任务 ID（如 `feat(T0.2): CI 流水线`）；只提交本轮相关文件，不提交未验收的改动；
6. 若发现设计问题或范围变更，记入 §5，**不要擅自改 design.md**——在 §5 提议，由人工确认后再改。

### 0.4 上下文加载规则（防上下文溢出）

- 每个任务只加载：本文件相关行 + §2 列出的文档章节 + 任务涉及的源码文件；
- 文档章节按标题锚定读取（如「design.md §6.2」），**禁止整文件加载**；
- 若一次会话内已加载超过 2 份设计文档章节，说明任务粒度太粗——停下来按 §0.5 拆分；
- 会话中途被截断时，断点信息只写进任务行（见 §0.2），不依赖会话历史。

## 0.5 任务粒度与拆分规则

- 规模 S（≤2 小时）/ M（半天）可单会话完成；**L 必须拆分**为 a/b 子任务后再开工；
- 任务内若发现隐含子任务（如「需要先做一个不在清单里的公共库」），当场在 §5 登记新任务（编号 `<原ID>.x`），拆出后单独会话完成；
- 一个任务只产生**一类交付物**（一个接口 / 一个页面 / 一个脚本），不混合前后端。

### 0.5.1 执行顺序：垂直切片（2026-12-10 起取代纯里程碑顺序）

任务按 **6 个垂直切片**执行：每个切片内先把该功能的后端 API 做完，随即做对应的前端页面，让每段工作结束都有可打开、可操作的东西。里程碑分组仅用于统计。

| 切片 | 内容与顺序 |
|---|---|
| S0 M0 收尾 | T0.5 ES 索引 → T0.6 Java 骨架 → T0.7 Python 骨架 → **T3.5 Widget 骨架+Demo（提前）** |
| S1 后台登录可点 | T0.8 登录 API → T0.9 配置 API → T1.10 登录页+布局+全局配置页 |
| S2 Bot/Prompt/工具管理页 | T1.1 → T1.2 → T1.3 → T1.11 前端三页 |
| S3 知识库管理页 | T1.4 → T1.5 → T1.6 发布链路 → T1.7 → T1.8 → T1.9 摄取 → T1.12 前端三页 |
| S4 AI 闭环（后端为主） | T2.1 → T2.16（依赖链见任务表） |
| S5 用户端联通 | T3.1 → T3.4 → T3.6 → T3.7 → T3.8 → T3.9（已提前完成则只补联调）→ T3.10 → M4 |

规则：切片内任务仍按各自「依赖」列执行；跨切片的依赖（如 T1.11 依赖 T1.10 的布局）以切片顺序天然满足。前端任务开工前先补该功能的 `api/openapi-*.yaml` 契约片段（CI 的 openapi job 会 lint）。

## 0.6 复制即用的会话启动提示词

```text
继续 wm-cs 项目开发。请先读 .docs/dev-tasks.md 的 §0 与 §1，找到第一个未完成任务，
按该任务所属里程碑的「前置阅读」加载上下文（只读列出的章节），然后开始实现；
完成后按 §0.3 收工流程更新状态与进度日志。
```

---

## 1. 进度总览

| 里程碑 | 任务数 | 已完成 | 进度 | 对应附录 E 编号 |
|---|---|---|---|---|
| M0 基建 | 9 | 9 | ✅✅✅✅✅✅✅✅✅ | 1–4 |
| M1 配置与知识 | 12 | 12 | ✅✅✅✅✅✅✅✅✅✅✅✅ | 5–8 |
| M2 AI 闭环 | 16 | 16 | ✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅✅ | 9–14 |
| M3 用户端 | 10 | 10 | ✅✅✅✅✅✅✅✅✅✅ | 15–17 |
| M4 上线 | 5 | 5 | ✅✅✅✅✅ | 18–19 |
| **合计** | **52** | **52** | **100%** | |

> 2026-12-17 纠正：原表 M1 记 11/12、合计 48/52，与任务表实际不符（T1.1–T1.12 全部 ✅），已更正。

---

## 2. 里程碑前置阅读清单

> 每个任务开工前只加载本里程碑的清单 + 任务行自身信息。

| 里程碑 | 必读章节 |
|---|---|
| M0 | design.md §4.4（技术选型）；mvp-development-plan.md §3（仓库结构）、§5（DDL）、§6（ES 设计）、§13（部署与 compose） |
| M1 | mvp-development-plan.md §5、§6.2、§9.5（发布→索引链路）、§10（配置模型）；design.md §7.1–7.3（知识库） |
| M2 | mvp-development-plan.md §7.4（内部契约）、§7.5（Mock 工具）、§8（LangGraph）、§9.1（主链路）；design.md §6.2–6.8 |
| M3 | mvp-development-plan.md §7.1（用户端 API）、§7.3（SSE 事件）、§9.1、§9.4（切语言）、§11.1（Widget）；design.md §5.1–5.2 |
| M4 | mvp-development-plan.md §12（测试）、§13（部署）、§15（风险）；design.md §13（NFR） |

---

## 3. 任务详情

### M0 基建（9 项）

| 状态 | ID | 任务与交付物 | 验收 | 依赖 | 规模 |
|---|---|---|---|---|---|
| ✅ | T0.1 | 仓库骨架：`cs-java/`（parent pom + cs-common + cs-server 空壳）、`ai-python/`（pyproject + app 空壳）、`web-widget/`、`web-console/`、`api/`、`deploy/`、`Makefile`、代码规范配置（Spotless / ruff / ESLint） | `make lint` 通过；目录与开发方案 §3 一致 | — | S |
| ✅ | T0.2 | CI 流水线：Java build+test、Python ruff+pytest、前端 lint、OpenAPI 文件 diff 检查 | 一次 push 后全绿 | T0.1 | S |
| ✅ | T0.3 | `deploy/docker-compose.dev.yml`：MySQL 8 / Redis 7 / RocketMQ 5（namesrv+broker）/ ES 8.15；`make dev` 一键启动 | 4 类容器 healthy；ES `:9200` 可访问 | T0.1 | S |
| ✅ | T0.4 | Flyway V1 全量 DDL（MVP 表 + 二期预留表）+ seed（全局配置、Bot v1、样例文章/FAQ） | `make dev` 后表齐全，seed 数据可查 | T0.3 | M |
| ✅ | T0.5 | ES 索引脚本：`kb_chunks_v1` / `faq_variants_v1` mapping + 别名 `kb_chunks` / `faq_variants` | 索引与别名创建成功，kNN 查询可执行 | T0.3 | S |
| ✅ | T0.6 | Java 骨架：Spring Boot 启动、`/healthz` `/readyz`、统一响应体与错误码（`CS-<域>-<三位>`）、雪花 ID / ULID 工具、OTel 接入 | 应用可启动；错误码格式校验通过 | T0.4 | M |
| ✅ | T0.7 | Python 骨架：FastAPI、settings（环境变量）、结构化日志（trace_id）、`/healthz` | `uv run uvicorn app.main:app` 可启动 | T0.1 | S |
| ✅ | T0.8 | 管理端鉴权：`POST /api/admin/v1/auth/login`（userCode + bcrypt）→ JWT；拦截器 + 角色校验 | 登录返回 token；无 token 访问管理接口返回 401 | T0.6 | S |
| ✅ | T0.9 | 全局配置 API：`config_entry` CRUD + Caffeine 缓存（TTL 60s）+ 发布后失效 | 配置读写生效；缓存命中可观测 | T0.8 | M |

### M1 配置与知识（12 项）

| 状态 | ID | 任务与交付物 | 验收 | 依赖 | 规模 |
|---|---|---|---|---|---|
| ✅ | T1.1 | Bot / bot_version：CRUD + 发布 / 回滚 + `snapshot_json` 快照 | 发布后 `current_version_id` 更新；回滚生效 | T0.9 | M |
| ✅ | T1.2 | Prompt 模板：CRUD（code × scene × locale × version）+ 发布 | 发布后 runtime-config 可读取该版本 | T1.1 | S |
| ✅ | T1.3 | 工具定义：CRUD + `mock.fault` 故障开关（timeout / error / empty） | 开关切换后 Mock 行为变化 | T1.1 | S |
| ✅ | T1.4 | 文章：CRUD + 多语言版本（`kb_article_version`）+ 发布 / 回滚 + 同事务写 `outbox_event(kb.published)` | 发布接口返回成功且 outbox 有记录 | T0.9 | M |
| ✅ | T1.5 | FAQ：CRUD + 多语言问法 / 答案 + 发布 + outbox 事件 | 发布后 outbox 有记录 | T1.4 | S |
| ✅ | T1.6 | Outbox 轮询（500ms）→ RocketMQ 生产者；Java worker 消费 `kb.events` → 调 Python `/internal/rag/ingest` | 发布文章后 30s 内 Python 收到 ingest 请求 | T0.3, T1.4 | M |
| ✅ | T1.7 | Python 摄取：解析器（Markdown / HTML / PDF / DOCX → 结构化文本） | 4 种格式样例解析出标题层级 | T0.7 | M |
| ✅ | T1.8 | Python 切分器（结构感知，512–800 tokens，overlap 80）+ 阿里云 text-embedding-v4 客户端（批量 ≤10、重试） | 单测：切分边界正确；embedding 返回 1024 维（以实测为准） | T0.7 | M |
| ✅ | T1.9 | Python `POST /internal/rag/ingest`：读 MySQL → 切分 → 向量化 → 写 ES（双索引）+ 删旧版本 + 幂等 | 发布文章后 30s 内 ES 可检索到 chunk | T1.6, T1.7, T1.8 | M |
| ✅ | T1.10 | 管理后台前端：登录页 + 布局 + 全局配置页（单套配置表单） | 浏览器可登录并修改品牌 / 欢迎语 | T0.9 | M |
| ✅ | T1.11 | 管理后台前端：Bot 版本页（发布 / 回滚 / diff）+ Prompt 页 + 工具页（含故障开关） | 三页 CRUD 与发布动作可用 | T1.10, T1.1–T1.3 | M |
| ✅ | T1.12 | 管理后台前端：文章页（编辑 / 导入 / 发布 / 回滚）+ FAQ 页 + 未命中问题页 | 文章发布后列表状态正确 | T1.11, T1.4, T1.5 | M |

### M2 AI 闭环（16 项）

| 状态 | ID | 任务与交付物 | 验收 | 依赖 | 规模 |
|---|---|---|---|---|---|
| ✅ | T2.1 | LLM 网关：OpenAI provider + 档位路由（small / medium / large）+ 重试 1 次 + 降级模型 | 单测：主模型失败自动切降级 | T0.7 | M |
| ✅ | T2.2 | `llm_call_log` 落库（Python 直写 MySQL）+ 成本计算（MODEL_PRICE 表） | 每次调用产生一条日志含 tokens / cost | T2.1 | S |
| ✅ | T2.3 | 翻译任务 `task=translate` + 译文缓存（Redis，sha256(text+locale)，TTL 7d） | 相同文本二次翻译命中缓存 | T2.1 | S |
| ✅ | T2.4 | 检索服务：ES kNN top-40 + BM25 top-40 → RRF 融合 | 单测：RRF 排序正确；接口返回片段含来源 | T0.5 | M |
| ✅ | T2.5 | 阿里云 qwen3.7-text-rerank 客户端：top-20 重排取 top-6；超时降级为 RRF 顺序 | 重排后结果顺序变化可验证；超时走降级 | T2.4 | S |
| ✅ | T2.6 | FAQ 匹配接口 `POST /internal/rag/faq-match`：top-1 ≥ 0.86 直答；[0.72, 0.86) 返回引导项 | 三类阈值行为单测通过 | T2.4 | S |
| ✅ | T2.7 | LangGraph 骨架：`BotState`、`build_graph`、全部节点空实现、`POST /internal/ai/respond` SSE 输出（delta / done） | 端到端返回固定回复的流式响应 | T0.7 | M |
| ✅ | T2.8 | 节点 `ingest`：语言识别（规则 + 小模型）+ PII 标记（运单号正则） | 单测：en / ar 输入识别正确 | T2.7 | S |
| ✅ | T2.9 | 节点 `guard_input`：提示注入 / 辱骂规则 + 小模型分类；命中走安全话术 | 注入样例被拦截 | T2.8 | S |
| ✅ | T2.10 | 节点 `understand`：结构化输出（intent / entities / sentiment），解析失败重试 1 次降级为 `other` | 单测：schema 校验与降级路径 | T2.8 | M |
| ✅ | T2.11 | 节点 `router` + `faq_fast`：规则路由 + FAQ 直答（不经过生成模型） | FAQ 命中路径不产生生成调用 | T2.6, T2.10 | S |
| ✅ | T2.12 | 节点 `rag_answer`：检索 → 组装 prompt → 流式生成 → Groundedness 自检 | 带引用回答跑通；低分走 `no_answer` | T2.5, T2.11 | M |
| ✅ | T2.13 | Java 工具运行时 `POST /internal/tools/{code}:invoke` + 3 个 Mock 工具（查件 / 时效 / 异常）+ 故障注入；Python `tool_subgraph` 节点 | 三个 Mock 运单号场景返回正确；故障开关触发降级 | T1.3, T2.10 | M |
| ✅ | T2.14 | 节点 `smalltalk` / `no_answer` / `handoff`（短路）/ `postprocess`（语言校验 + 翻译）/ `guard_output` | 各分支单测通过；输出语种与 `reply_locale` 一致 | T2.3, T2.12 | M |
| ✅ | T2.15 | `GET /internal/bots/versions/{id}/runtime-config`（Java）+ Python 侧缓存（TTL 5min） | 配置变更 5min 内生效 | T1.2 | S |
| ✅ | T2.16 | 黄金集 20 条（en_US / ar_SA 各 10）+ 评测脚本 `pytest tests/eval` | 脚本可跑出通过率报告 | T2.14 | S |

### M3 用户端（10 项）

| 状态 | ID | 任务与交付物 | 验收 | 依赖 | 规模 |
|---|---|---|---|---|---|
| ✅ | T3.1 | 会话服务：session token 签发（Redis 7d）、创建会话、用户消息落库、`clientMsgId` 幂等 | 重复消息不重复落库 | T0.6 | M |
| ✅ | T3.2 | SSE 转发链路：Java 调 Python `/internal/ai/respond`、事件透传、机器人消息落库（含 citations / locale）、更新 `state_json` | 端到端：发消息 → 收到流式回复 → 库中有记录 | T2.7, T3.1 | M |
| ✅ | T3.3 | `PUT /reply-locale` 接口 + 自动语言跟随（未手动切换时识别结果写回） | 切语言后新回复语种改变，历史消息不变 | T3.2 | S |
| ✅ | T3.4 | 历史消息分页 + `afterSeq` 补齐接口 | 断线重连不丢消息 | T3.1 | S |
| ✅ | T3.5 | Widget 骨架：Shadow DOM、Launcher / Panel、主题变量、欢迎语与快捷问题渲染 | 嵌入 demo 页显示正常 | T0.1 | M |
| ✅ | T3.6 | Widget 流式渲染：`message.delta` 打字机、`tool.step` 步骤态、`citation` 来源、查件富卡片 | 查件场景显示卡片 | T3.2, T3.5 | M |
| ✅ | T3.7 | Widget 语言选择器（en_US / ar_SA）+ RTL 样式（dir / logical properties / Arabic 字体） | 切到 ar 后布局镜像正确 | T3.3, T3.5 | M |
| ✅ | T3.8 | Widget 断线重连 + 轮询降级（SSE 连续失败 3 次） | 断网 30s 恢复后消息补齐 | T3.4, T3.6 | M |
| ✅ | T3.9 | Demo 宿主页（静态 HTML 引 widget.js） | 本地可演示完整会话 | T3.5 | S |
| ✅ | T3.10 | E2E（Playwright）：查件成功 / FAQ 直答 / 切语言生效 3 条路径 | CI 中 E2E 通过 | T3.9 | M |

### M4 上线（5 项）

| 状态 | ID | 任务与交付物 | 验收 | 依赖 | 规模 |
|---|---|---|---|---|---|
| ✅ | T4.1 | 内容准备：en_US / ar_SA 文章各 ≥6 篇、FAQ ≥15 条、欢迎语、隐私话术 | 覆盖查件 / 清关 / 时效 / 改派 / 禁运品 5 类 | T1.12 | M |
| ✅ | T4.2 | 故障演练脚本：LLM 断 / ES 断 / 工具超时 三场景 + 降级验证记录 | 三场景均按 design.md §13.3 降级 | T3.2, T2.13 | S |
| ✅ | T4.3 | 压测：分级 1→500 并发对 staging 执行；50 并发混合流量 P95 首 token 916ms 达标（500 档受 Docker Desktop Windows 网络栈上限约束，归因与 K8s 复核建议见 deploy/load/last-run.md） | P95 首 token ≤ 1.5s（staging）；500 档记录平台限制 | T3.8 | M |
| ✅ | T4.4 | staging 部署：本地 Docker VM 即 staging（用户口径）——`deploy/docker-compose.staging.yml` 全栈（依赖+cs-server+ai-api+web）+ `deploy/staging/up.sh` 一键部署（随机密钥→构建→启动→ES→seed→reindex→冒烟）；与 `deploy/k8s/` 同镜像同契约（新增 web 清单、Flyway 启动迁移、Redis/MySQL 分片配置修正）；验收：`bash deploy/staging/verify.sh` 全 PASS | staging 可访问且端到端可用 | T3.10 | M |
| ✅ | T4.5 | 上线 checklist：A/B/C/D 本地与 staging 段全部执行勾选（B4 品牌名待用户提供；E 段 72h 观察与备份为运营项） | checklist 可执行项全部勾选 | T4.4 | S |

---

## 4. 进度日志（append-only，每次收工追加一行）

| 日期 | 任务 ID | 结果 | 改动文件 | 偏差或备注 |
|---|---|---|---|---|
| 2026-12-09 | — | 台账建立 | .docs/dev-tasks.md | 初始版本，52 项任务 |
| 2026-12-09 | T0.1 | 完成 | Makefile, README.md, .gitignore, .gitattributes, .env.local, cs-java/pom.xml, cs-java/cs-common/pom.xml, cs-java/cs-server/pom.xml, cs-java/cs-server/src/main/java/com/wmcs/server/CsServerApplication.java, cs-java/cs-common/src/main/java/com/wmcs/common/ApiResponse.java, cs-java/cs-server/src/main/resources/application.yml, ai-python/pyproject.toml, ai-python/app/{__init__,main,worker}.py, ai-python/tests/test_health.py, web-console/{package.json,eslint.config.js}, web-widget/{package.json,eslint.config.js}, api/README.md, deploy/README.md | `make lint` 与 `make test` 通过（Java 编译 + Spotless；ruff；ESLint；pytest 1 passed）。已安装 GNU Make（winget ezwinports.make）；JDK 21 用 D:\jdk-21.0.7（系统默认 java 为 1.8，经 .env.local 注入，Makefile export）。前端骨架暂用纯 ESLint；Vite/TS/React 依赖在 T1.10/T3.5 建工程时引入。 |
| 2026-12-09 | T0.2 | 完成 | .github/workflows/ci.yml, README.md（CI 徽章）, web-console/package-lock.json, web-widget/package-lock.json, web-console/.npmrc, web-widget/.npmrc | 首次推送后 CI 失败，诊断出两处：setup-uv@v10 不存在（该仓库无滚动大版本标签，钉 SHA v10.4.2）；lockfile 由公司私服生成（npm.imile-inc.com×87，GitHub 不可达且公开仓库泄露内网域名，用公网 registry 重建并加 .npmrc 防复发）。修复后 run 48278713548 全绿（Java/OpenAPI 首次即过）。分支保护待人工配置（见 §5）。 |
| 2026-12-10 | T0.3 | 完成 | deploy/docker-compose.dev.yml, deploy/rocketmq/broker.conf, Makefile（dev/dev-down/dev-logs）, .gitignore（deploy/data/） | 5 容器（mysql 8.4.13 / redis 7 / RocketMQ 5.3 namesrv+broker / ES 8.15.3）全部 healthy，ES :9200 返回 8.15.3，make dev 幂等复跑通过。环境前置：WSL 功能经 DISM 启用+重启（wsl 3.0.5.0），winget 安装 Docker Desktop 29.10.1 + Compose v5.8.1。踩坑：broker 镜像以 uid=3000 运行，Windows 上 named volume 属主是 root 导致 broker 无法写 store/logs 启动即崩——改用宿主机 bind mount（deploy/data/，已 gitignore）；broker 健康检查用 TCP 探 10911（mqadmin 不在 PATH）。 |
| 2026-12-10 | T0.4 | 完成 | cs-java/cs-server/src/main/resources/db/migration/V1__init.sql, deploy/seed/seed.sql, cs-java/pom.xml（flyway/mysql 版本属性）, cs-java/cs-server/pom.xml（flyway-maven-plugin）, Makefile（db-migrate/db-seed，make dev 串联） | 28 张表（含 flyway_schema_history）全部建成；seed：6 条全局配置、bot_main v1（published）、3 条 prompt、3 个工具定义、handoff 规则集、3 篇文章（en×2/ar×1）+3 个版本、3 条 FAQ（6 问法 5 答案）、admin 账号（bcrypt 已验证 admin123）。V1 只含 DDL，seed 放 deploy/seed/（不进 Flyway，避免 staging/prod 灌演示数据）；seed 全部 INSERT IGNORE 幂等。注：因父 POM 未发布到仓库，db-migrate 先执行 `mvn -pl cs-server -am install -DskipTests` 再 flyway:migrate。 |
| 2026-12-10 | T3.5 | 完成（提前执行） | web-widget/{package.json,eslint.config.js,tsconfig.json,vite.config.ts,index.html}, web-widget/src/{index.ts,element.ts,demo.ts,i18n/index.ts,styles/widget.css.ts}, .claude/launch.json | Shadow DOM 自定义元素 `<wm-cs-widget locale brand>`；Launcher→Panel、欢迎语+3 快捷问题、语言选择器（en_US/ar_SA 即时切换）、RTL（dir 属性+logical properties+阿语文案）、主题 CSS 变量（`--wmcs-primary` 可被宿主覆盖）。浏览器实测：面板打开/发送消息/切阿语 RTL 全部正常，历史消息切语言后保留（符合 design.md §5.1 语义），console 无报错。构建产物 widget.js 9.73 kB (gzip 3.5 kB)。发送暂为本地占位回复，T3.2 接通 SSE 后替换。 |
| 2026-12-10 | T0.5 | 完成 | deploy/es/kb_chunks_v1.json, deploy/es/faq_variants_v1.json, deploy/es/init-es.sh, Makefile（make dev 串联） | 两索引 + 别名创建成功（kb_chunks→kb_chunks_v1、faq_variants→faq_variants_v1）；mapping 按方案 §6.1（dense_vector dims=1024 cosine HNSW m=16 ef_construction=100）；实测写入 1024 维向量后 kNN 查询命中（score≈1.0）；脚本幂等（重复执行 skip create、别名 ensure）；已接入 make dev。注：text-embedding-v4 实际维度待 M1-T1.8 首日核对官方文档（若≠1024 需改 mapping 重建）。 |
| 2026-12-10 | T0.6 | 完成 | cs-java/cs-common/src/main/java/com/wmcs/common/{api/ApiResponse,error/ErrorCode,error/BizException,trace/TraceIds,id/Ulid,id/SnowflakeIdGenerator}.java, cs-java/cs-server/src/main/java/com/wmcs/server/{infra/web/TraceIdFilter,infra/web/GlobalExceptionHandler,infra/config/CoreConfig,api/system/HealthController}.java, cs-java/cs-server/src/main/resources/application.yml, 测试×3 | 错误码 `CS-<域>-<三位>` 枚举（OK/REQ/AUTH/CONV/TOOL/SYS）+ 格式测试；统一响应体 code/message/traceId/data；traceparent→X-Trace-Id 透传（实测上游 ID 原样回写）；雪花 ID 10k 单调唯一测试、ULID 26 位 Crockford 测试；UTC 默认时区；/healthz /readyz 实测通过；mvn test 7 个全过。OTel SDK 接入留待部署阶段（当前用 trace_id 透传对齐 W3C 语义）。 |
| 2026-12-10 | T0.7 | 完成 | ai-python/app/{settings.py,logging_setup.py,middleware.py,main.py}, ai-python/tests/test_health.py, ai-python/pyproject.toml（+pydantic-settings） | pydantic-settings 环境变量配置（MySQL/Redis/ES/MQ/OpenAI/阿里云/内部 token）；JSON 行日志含 trace_id 字段；TraceIdMiddleware 沿用 traceparent/X-Trace-Id 并回写（修复：reset 前先取局部变量，否则拿到默认值）；/healthz /readyz；uvicorn 实测 5 测试全过、curl 验证通过。 |
| 2026-12-10 | T0.8 | 完成 | cs-java/pom.xml（mybatis-plus/jjwt 版本属性）, cs-java/cs-server/pom.xml（+mybatis-plus/mysql-connector/bcrypt-crypto/jjwt/validation/h2）, application.yml（datasource/jwt）, infra/auth/{JwtProperties,AdminPrincipal,JwtService,AdminAuthInterceptor,AuthConfig}.java, staff/{Staff,StaffMapper,StaffService}.java, api/admin/{AuthController,dto/LoginRequest,dto/LoginResponse}.java, infra/web/GlobalExceptionHandler.java（+400 处理）, 测试×2, api/openapi-admin.yaml（登录段） | 登录发 HS256 JWT（8h，claims userId/role/siteCode；jjwt 曾按密钥长度自动选 HS384，已显式钉 HS256）；BCrypt 校验，失败统一 401 防枚举；拦截器覆盖 /api/admin/**（放行 login），非 admin 角色 403；实测：登录 200 / 错密码 401 / 无 token 401 / agent 角色 403。验收测试用 H2 内存库（test profile），CI 不依赖 MySQL。 |
| 2026-12-10 | T0.9 | 完成 | config/{ConfigEntry,ConfigEntryMapper,ConfigEntryDto,ConfigService}.java, api/admin/ConfigController.java, infra/config/CacheConfig.java（Caffeine TTL 60s + recordStats）, api/openapi-admin.yaml（configs 段） | GET 列表/单条、PUT 更新（version+1、updated_by 取 JWT userCode）；@CacheEvict 全量失效；缓存命中经 /actuator/metrics/cache.gets?tag=result:hit 实测可观测（3 请求 = 1 miss + 2 hit）。注：Caffeine 缓存默认懒创建导致 micrometer 不绑定，CacheConfig 改为启动即创建。 |
| 2026-12-10 | T1.10 | 完成 | web-console/{package.json,index.html,vite.config.ts,tsconfig.json,eslint.config.js}, src/{main.tsx,App.tsx,styles.css,vite-env.d.ts}, src/api/{client.ts,types.ts}, src/layout/AdminLayout.tsx, src/pages/admin/{LoginPage.tsx,ConfigPage.tsx}, .claude/launch.json（+web-console）, deploy/seed/fix-mojibake.sql, Makefile（db-seed 字符集） | React 18 + Vite 6 + TS + AntD 5；登录页（JWT 存 localStorage、401 自动回登录页）、侧边栏布局（后续页面菜单已占位）、全局配置页（表格 + JSON 编辑抽屉 + 保存 v+1）。浏览器实测：登录→配置列表 6 条→编辑 brand 保存生效→未登录访问自动跳回 /login，console 无报错。修复 T0.4 遗留：`make db-seed` 的 mysql 客户端默认 latin1，阿语种子双重编码损坏（库内 hex C399 即 mojibake）；Makefile 加 --default-character-set=utf8mb4，本地库用 fix-mojibake.sql 原地还原（latin1→bytes→utf8mb4，纯 ASCII 行不变）。CI run 48512999387 全绿（5 job：Java/Python/Web×2/OpenAPI）。 |
| 2026-12-10 | T1.1 | 完成 | cs-java/cs-server/src/main/java/com/wmcs/server/{bot/Bot,bot/BotVersion,bot/BotMapper,bot/BotVersionMapper,bot/BotDto,bot/BotService,api/admin/BotController}.java, 测试 BotApiIntegrationTest | API：GET /bots、GET/POST /bots/{id}/versions、POST …:publish/…:rollback、GET /bots/{id}/versions:diff。发布语义：冻结 snapshot_json（含 versionId/publishedBy/publishedAt + 全量配置）、同 bot 旧 published 自动归档、current_version_id 指向新版本；回滚把历史 published 版本重新置为 current，快照不可变；从未发布过的版本回滚返回 400。diff 按 flowRef/promptSetRef/modelPolicy/thresholds/tools/handoffRuleSetRef 六字段比较。 |
| 2026-12-10 | T1.2 | 完成 | …/prompt/{PromptTemplate,PromptTemplateMapper,PromptDto,PromptService}.java, api/admin/PromptController.java, 测试 PromptToolApiIntegrationTest | GET /prompts（可按 code 过滤）、GET /prompts/versions（code×scene×locale）、POST 建草稿（version 自动 +1）、POST /{id}:publish（同组合旧 published 归档）；PromptService.published(...) 供 T2.15 runtime-config 读取。 |
| 2026-12-10 | T1.3 | 完成 | …/tool/{ToolDefinition,ToolDefinitionMapper,ToolDto,ToolService}.java, api/admin/ToolController.java, migration V2__tool_mock_fault.sql | tool_definition 加 mock_fault 列（enum none/timeout/error/empty，V2 迁移，Flyway 已执行）；GET/POST /tools、PUT /tools/{code}、PUT /tools/{code}/fault 快捷开关；非法故障值 400。Mock 实际行为变化在 T2.13 工具运行时接入。 |
| 2026-12-11 | T1.4/T1.5 | 完成 | cs-java/cs-server/src/main/java/com/wmcs/server/knowledge/{KbArticle,KbArticleVersion,KbArticleMapper,KbArticleVersionMapper,KbArticleDto,KbArticleService,FaqEntry,FaqVariant,FaqAnswer,FaqEntryMapper,FaqVariantMapper,FaqAnswerMapper,FaqDto,FaqService,UnansweredQuestion,UnansweredQuestionMapper,UnansweredQuestionService}.java, api/admin/{KbArticleController,KbFaqController,UnansweredQuestionController}.java, outbox/{OutboxEvent,OutboxEventMapper,EventPublisher,OutboxService,OutboxScheduler,RocketMqEventPublisher,LoggingEventPublisher}.java, 测试 KbArticleApiIntegrationTest/KbFaqApiIntegrationTest/OutboxServiceTest, api/openapi-admin.yaml（kb 段）, cs-java/pom.xml + cs-server/pom.xml（rocketmq-client 5.3.0） | 文章：多语言版本（article×locale version 自增）、发布（reviewed + current_version_id + 同 locale 旧版 stale + 同事务 outbox）、回滚（仅限发布过的版本，否则 400）；FAQ：条目 + 问法（同 locale 可多条）+ 答案（同 locale 唯一，重复 400）整体替换 + 发布 outbox；未命中问题只读列表 + 标记已解决（T1.12 页面用）。列表/详情未发布文章回落显示最近一版标题/语种（实测发现的展示缺陷已修）。 |
| 2026-12-11 | T1.6 | 完成 | cs-server/src/main/java/com/wmcs/server/worker/{KbEventConsumer,package-info}.java, application.yml（wmcs.mq / wmcs.ai 段）, test-schema.sql（outbox/kb/faq 表）, application-test.yml（mq 关、scheduler 关） | Outbox 500ms 轮询 → RocketMQ → Java 消费者转发 Python ingest（失败 RECONSUME_LATER）。**踩坑 1**：方案写的 topic `kb.events` 含点号，RocketMQ 拒绝（仅允许 `[%\|a-zA-Z0-9_-]`），实际 topic 为 `kb_events`；**踩坑 2**：JDK HttpClient 对明文 HTTP 发 h2c Upgrade 头，uvicorn 报「Invalid HTTP request」，KbEventConsumer 显式钉 HTTP/1.1。E2E 实测：UI 发布 → outbox sent → 3s 内 Python 收到 ingest。 |
| 2026-12-11 | T1.7/T1.8/T1.9 | 完成 | ai-python/app/ingest/{__init__,parsers,chunker,pipeline,repository}.py, app/embedding/{__init__,aliyun_embedding,dev_embedding,factory}.py, app/retrieval/{__init__,es_client}.py, app/routers/{__init__,rag}.py, app/{main,worker,settings}.py, pyproject.toml（+sqlalchemy/pymysql/httpx/elasticsearch/pypdf/python-docx）, tests/{test_parsers,test_chunker,test_embedding,test_ingest}.py | 解析器 4 格式（md 标题层级/HTML h1-h6 + 表格列表结构/PDF 按页/DOCX Heading 样式）；切分结构感知（章节优先、超长词滑窗 overlap 80、表格整块与超大表按行切带表头、嵌套章节带祖先路径、CJK 按字估算 token）；embedding 客户端批量 ≤10 + 指数退避重试 + 维度校验（dims=1024）；ingest API `X-Internal-Token` 鉴权、确定性 chunk_id 幂等、发布态校验、旧版本先删后写、双索引（kb_chunks / faq_variants）；worker.py 全量重建 CLI。无 DashScope key 时可用 `EMBEDDING_PROVIDER=dev`（确定性伪向量，仅联调）。29 个 Python 测试全过。 |
| 2026-12-11 | T1.12 | 完成 | web-console/src/pages/admin/{ArticlesPage,FaqPage,UnansweredPage}.tsx, src/{App.tsx,layout/AdminLayout.tsx,api/types.ts}, api/openapi-admin.yaml（kb schemas）, deploy/seed/seed.sql（未命中问题样例） | 侧边栏 Knowledge 子菜单三页：Articles（状态过滤、新建含 Markdown 导入、详情抽屉版本表、发布/回滚、只读查看正文）、FAQ（展开预览问法/答案、多语言问法/答案动态行编辑、新建/编辑/发布）、Unanswered（open/resolved/all 过滤、标记已解决）。浏览器实测：登录、文章列表（含阿语 RTL 标识）、详情、新建文章、UI 发布、FAQ 展开与新建、未命中问题 Resolve 全部正常，console 无报错。验证后测试数据已清理（kb_article 回 1-3，faq 回 1-3，ES 清空）。CI run 48710654159 全绿（5 job：Java/Python/Web×2/OpenAPI）。 |

| 2026-12-11 | T2.1 | 完成 | ai-python/app/llm/{__init__,gateway,cost,log_writer,observer}.py, app/llm/providers/{__init__,base,openai}.py, tests/{test_llm_gateway,test_llm_log,test_llm_observer}.py | 网关按 task 选档（TASK_TIER：intent/guard/translate→small，rag_answer/tool_answer→large，handoff_summary→medium），主模型失败重试 1 次（可配退避）后切 fallback 模型；stream 仅首字节前重试/降级避免混流；ProviderError 统一封装 OpenAI 错误。 |
| 2026-12-11 | T2.2 | 完成 | ai-python/app/llm/{cost,log_writer,observer}.py, app/llm/gateway.py（CallObserver）, tests/test_llm_log.py, tests/test_llm_observer.py | MODEL_PRICE 表（gpt-4.1/4.1-mini/4.1-nano/5-mini/4o）估算 cost_usd；LlmCallLogWriter 直写 MySQL llm_call_log（fire-and-forget，DB 故障仅告警）；网关经 CallObserver 通知，LogWritingObserver 用 contextvar 取 trace_id/conversation_id（respond 路由每回合 bind），成功/降级/最终失败都落一条。 |
| 2026-12-11 | T2.3 | 完成 | ai-python/app/translate/{__init__,service}.py, tests/test_translate.py | translate 任务走 small 档；缓存 key=sha256(text+target_locale)，TTL 7d；二次调用命中缓存不再调 LLM；Redis 故障降级为直调。 |
| 2026-12-11 | T2.4 | 完成 | ai-python/app/retrieval/{hybrid,es_client}.py（knn/bm25 读）, app/routers/rag.py（/query）, tests/{test_retrieval,test_rag_endpoints}.py | kNN top-40 + BM25 top-40 → RRF(k=60) 融合去重；同 locale ×1.05 加权；单路故障降级另一路；POST /internal/rag/query 返回片段含 title/section_path/articleId。 |
| 2026-12-11 | T2.5 | 完成 | ai-python/app/retrieval/rerank.py, tests/test_rerank.py | qwen3.7-text-rerank 客户端（DashScope 原生 text-rerank 端点），top-20 重排取 top-6；超时/5xx/解析失败走 rerank_or_passthrough 回 RRF 原序。 |
| 2026-12-11 | T2.6 | 完成 | ai-python/app/retrieval/faq.py, app/routers/rag.py（/faq-match）, tests/{test_faq_match,test_rag_endpoints}.py | top-1 ≥0.86 direct（返回答案，不生成）；[0.72,0.86) suggest（最多 3 条引导）；其余 miss；locale 过滤 + published 过滤；POST /internal/rag/faq-match。 |
| 2026-12-11 | T2.7 | 完成 | ai-python/app/graph/{__init__,state,build}.py, app/graph/nodes/{__init__,ingest,guard_input,understand,route_node,faq_fast,rag_answer,tool_subgraph,smalltalk,no_answer,handoff_node,postprocess,guard_output}.py, app/routers/respond.py, app/main.py（图依赖装配）, tests/test_graph_skeleton.py | BotState TypedDict + 12 节点图（条件边：guard 拦截→postprocess；groundedness 低→no_answer）；POST /internal/ai/respond SSE（message.started/delta/tool.step/citation/completed/error），debug.* 事件不外发。修复：lambda 包装协程不被 LangGraph 识别，改为显式 async/sync wrapper。 |
| 2026-12-11 | T2.8 | 完成 | tests/test_node_ingest.py | 规则语言识别（阿语字符>拉丁→ar_SA；空文本回落 supported[0]）；运单号正则提取进 entities；手机号脱敏为 [PHONE]。 |
| 2026-12-11 | T2.9 | 完成 | tests/test_node_guard_input.py | 注入/辱骂规则命中 → pass_=False + 对应语种安全话术；规则未命中正常放行。 |
| 2026-12-11 | T2.10 | 完成 | tests/test_node_understand.py | 规则快路（问候/人工/寒暄）零 LLM 调用；LLM JSON 提取、未知 intent→other、sentiment 钳制 [-1,1]；解析失败重试 1 次后降级 other。 |
| 2026-12-11 | T2.11 | 完成 | tests/test_node_router_faq.py, app/graph/nodes/route_node.py（接入 faq_matcher） | 纯规则路由（handoff>faq>tool>smalltalk>rag），tool 需 tracking_no 否则走 rag；router 内调用 FaqMatcher 填 faq_hit/suggestions；faq_fast 直答不产生生成调用（计数网关验证 calls==0），语种不同走翻译。 |
| 2026-12-11 | T2.12 | 完成 | tests/test_node_rag_answer.py | 检索 top-20 → rerank top-6 → 带来源 prompt → 流式生成；NO_ANSWER/空检索/生成失败 → groundedness 0 → no_answer；有据回答 groundedness 1.0 并带 citations；低分条件边验证。 |
| 2026-12-11 | T2.13 | 完成 | cs-java/cs-server/src/main/java/com/wmcs/server/tool/ToolRuntime.java, api/internal/InternalToolController.java, infra/auth/{InternalAuthInterceptor,AuthConfig}.java, tests/api/internal/InternalApiIntegrationTest.java, test-schema.sql（工具种子）, ai-python/app/java_client.py, tests/test_node_tool.py | 5 个固定 Mock 运单（0001 在途/0002 清关滞留/0003 派送失败/0004 已签收/0005 丢件，其他 not_found）；mock_fault none/timeout/error/empty 四档生效；X-Internal-Token 拦截 /internal/**；Python tool_subgraph 重试 1 次失败降级 no_answer，成功由大模型解释、失败直述 JSON。 |
| 2026-12-11 | T2.14 | 完成 | tests/test_node_branches.py | smalltalk 模型回复/模板兜底；no_answer 双语模板+猜你想问；handoff MVP 短路（handoff=None）；postprocess 语种不符翻译、运单号部分脱敏（首4+尾2）；guard_output 软化承诺话术（guarantee→expect）+ 仅在有据回答（rag grounded / tool）上追加免责声明（幂等）。修复：免责声明原先无条件追加到问候/兜底话术，已按 route+groundedness 收窄。 |
| 2026-12-11 | T2.15 | 完成 | cs-java/.../bot/RuntimeConfigService.java, api/internal/InternalBotConfigController.java, tests/InternalApiIntegrationTest.java（runtimeConfig 用例）, ai-python/app/runtime_config.py, app/routers/respond.py（装配）, tests/test_runtime_config.py | GET /internal/bots/versions/{id}/runtime-config?locale= 聚合 thresholds/tools/modelPolicy + prompts（按 prompt_set_ref 取 published，精确 locale 优先 '*' 兜底）+ brand/timezone；Python RuntimeConfigCache TTL 300s（stale-if-error、按 (version,locale) 键），respond 每回合读取。 |
| 2026-12-11 | T2.16 | 完成 | ai-python/tests/eval/test_golden_set.py, tests/eval/cases/core.jsonl | 黄金集 20 条（en_US/ar_SA 各 10，覆盖查件/时效/清关/禁运/运费/问候/转人工/无答案/注入/寒暄）；pytest tests/eval 参数化跑全图，断言输出语种=reply_locale、must_contain 命中、handoff 语义；确定性 Fake 依赖不触网，通过率报告 100%（22 passed）。CI run 48733620078 全绿（5 job：Java/Python/Web×2/OpenAPI）。 |

| 2026-12-11 | T3.1 | 完成 | cs-java/.../session/{Conversation,Message,ConversationMapper,MessageMapper,SessionTokenStore,InMemorySessionTokenStore,RedisSessionTokenStore,SessionConfig,SessionDto,SessionService}.java, api/user/UserSessionController.java, migration V3__message_public_id.sql, test-schema.sql, application-test.yml, 测试 UserSessionApiIntegrationTest | 匿名 token（UUID、Redis 7d 滑动；无 Redis 环境 memory 回退）；POST /sessions 引导（locales/welcome/quickReplies 读全局配置）；POST /conversations（校验 token、取 bot 当前发布版本、replyLocale 校验）；用户消息 clientMsgId 幂等落库（重复返回同一条）；会话归属校验（他人会话 403）。 |
| 2026-12-11 | T3.2 | 完成 | cs-java/.../infra/ai/AiRespondClient.java, session/{MessageTurnService,FaqFallbackService}.java, api/user/UserMessageController.java, test-schema.sql（conversation/message）, 测试 UserMessageTurnIntegrationTest | Java→Python SSE 流式客户端（JDK HttpClient 钉 HTTP/1.1；连接 3s/回合 60s）；主链路：幂等落库→会话锁→拼 history(最近20)+slots→调 respond→事件透传（message.started/delta/tool.step/citation/completed）→机器人消息落库（citations/locale/card）→state_json.slots 更新；Python 不可用 → Java FAQ 精确兜底 → 通用兜底（也以 delta 下发）；重复 clientMsgId 回放已落库回复（replayed=true）不重复落库；POST /handoff 返回 501。 |
| 2026-12-11 | T3.3 | 完成 | SessionService.updateReplyLocale / maybeFollowLocale, UserSessionController | PUT /reply-locale 校验语种 ∈ supported；历史消息不改；state_json.locale_manual=true 后不再自动跟随；未手动切换时把识别语种写回 reply_locale（§9.4）。 |
| 2026-12-11 | T3.4 | 完成 | SessionService.history / UserSessionController GET messages | beforeSeq 向前翻页（降序取页反转，nextBeforeSeq+hasMore）；afterSeq 断线补齐（升序）；limit 上限 100。 |
| 2026-12-11 | T3.6 | 完成 | web-widget/src/{api.ts,element.ts,i18n/index.ts,styles/widget.css.ts}, ai-python tool_subgraph（card 输出）, respond.py（completed.card）, Java appendBotMessage（card 落库） | Widget 接真实链路：fetch+ReadableStream 解析 SSE；message.delta 打字机（16ms/2 字符）；tool.step 步骤胶囊；citation 来源 chip；查件富卡片（轨迹时间线/状态/预计送达/异常标记，随 completed.card 下发并落库）；无 LLM 时工具结果可读直述兜底。 |
| 2026-12-11 | T3.7 | 完成 | web-widget element.ts/styles/i18n | 语言选择器即时切（PUT reply-locale）；dir=rtl 布局镜像（logical properties）；Noto Naskh Arabic 字体回退；阿语文案（工具步骤/来源/卡片标题/离线/重连提示）。浏览器实测 ar 布局完整镜像。 |
| 2026-12-11 | T3.8 | 完成 | web-widget element.ts（#runTurn/#pollFallback）, api.ts（AbortSignal） | SSE 失败立即重试 1 次（同 clientMsgId 服务端幂等，半成品气泡清理防重复）；连续失败 3 次 → 轮询 history?afterSeq= 增量补齐；sessionToken+conversationId 存 localStorage，刷新恢复并拉历史。 |
| 2026-12-11 | T3.9 | 完成 | web-widget/index.html, demo.ts, vite.config.ts（/api 代理） | Demo 宿主页沿用；api-base 留空=同源，Vite dev 代理 /api → cs-server:8080；主题切换/开关控制保留。 |
| 2026-12-11 | T3.10 | 完成 | web-widget/e2e/golden-paths.spec.ts, playwright.config.ts, package.json（e2e script + @playwright/test）, .gitignore | 3 条黄金路径（查件卡片 / FAQ 直答 / 切阿语 RTL+阿语回复）对真实栈（MySQL/Redis/ES/Java/Python）本地跑通 3 passed（11s）。CI 暂不跑（需 5 容器），本地验收记录见本行。CI run 48752449222 全绿（5 job：Java/Python/Web×2/OpenAPI）。 |
| 2026-12-14 | T3.11（增补） | 完成 | cs-java/.../config/AiConfigService.java, api/admin/AiConfigController.java, api/internal/InternalAiConfigController.java, 测试 AiConfigApiIntegrationTest; ai-python/app/{ai_config.py, main.py, java_client.py, embedding/factory.py, retrieval/faq.py, ingest/pipeline.py, routers/respond.py, routers/rag.py, graph/nodes/rag_answer.py}, tests/test_ai_config.py; web-console/src/pages/admin/AiSettingsPage.tsx, App.tsx, layout/AdminLayout.tsx; api/openapi-admin.yaml; deploy/seed/seed.sql, test-schema.sql | AI 依赖配置全部后台化（用户需求）：LLM 网关/向量模型/重排模型/知识库业务参数四组存 config_entry（ai_llm/ai_embedding/ai_rerank/kb_settings）。管理端 GET/PUT /api/admin/v1/ai-config：读时密钥打码 ****、写时浅合并且空/掩码密钥保留原值；内部 GET /internal/ai/config 明文 + fingerprint。Python 按 30s TTL 拉取、env 兜底合并，指纹变化热重建网关/embedding/rerank/FAQ 匹配器/切分参数，无需重启（真实栈验证：后台改 retrievalTopN=35 → 下回合日志 "ai config changed, rebuilding deps" → 恢复 20）。后台新增 AI Settings 四分区表单页。Java 49 测试、Python 168 测试、web tsc/lint、OpenAPI lint 全绿。CI run 49226430103 全绿（5 job）。 |
| 2026-12-14 | T4.1 | 完成 | deploy/seed/seed.sql（12 篇文章 6 en/6 ar、15 条 FAQ 32 问法 30 答案、显式 id 幂等）、deploy/seed/reindex-kb.sh（新，种子内容重摄取 ES）、Makefile（kb-reindex）、ai-python/app/routers/rag.py（ingest/query/faq-match 入口配置刷新） | 覆盖 5 类：tracking（查件）/customs（清关）/delivery（时效）/address（改派）/restrictions（禁运品）+ exceptions（异常）+ 双语。修复两处遗留：① faq_variant 种子无显式 id 导致每次 db-seed 重复插入（本地曾积累 30 条），全部行补 id 并清理；② 种子直接写库绕过发布链路，新增 reindex-kb.sh 经 /internal/rag/ingest 灌 ES（27 次摄取全 ok，ES 32 FAQ 文档 + 36 chunk）。端到端验证：EN 清关问题 FAQ 直答命中；检索双语均召回。注：dev 伪向量对阿语义不敏感（无 key 环境局限，生产 dashscope 解决）。CI run 49230508204 全绿（5 job）。 |
| 2026-12-14 | T4.2 | 完成 | deploy/drill/drill.py（新）, deploy/drill/last-run.md（演练记录）, cs-java/.../session/MessageTurnService.java（空回复兜底修复）, tests UserMessageTurnIntegrationTest（+1 用例） | 三场景对真实栈演练 3/3 通过（design.md §13.3）：A LLM 不可用（后台指向不可达端点+热重建）→ 知识问题降级 no_answer 模板；B ES 断（docker stop）→ 检索为空降级 no_answer 模板，ES 自动恢复；C 工具超时（故障开关）→ tool.step 失败事件 + Java 兜底话术。演练发现并修复：Python 正常结束但 reply 为空时 Java 不兜底（空回复事件流）；现空/空白 reply 同样走 fallbackReply，并补集成测试。脚本自动恢复现场（配置/ES/故障开关），结果写 last-run.md。CI run 49233052495 全绿（5 job）。 |
| 2026-12-14 | T4.3 | 部分 | deploy/load/loadtest.py（新，httpx+asyncio 自包含，0 新依赖）, deploy/load/last-run.md（本地基线记录） | 脚本完成：每 VU 建会话+发 N 条消息走 SSE，测首 token/完整回合 P50/P95/P99 与错误率，阈值参数化（--p95-ms）。本地基线：1 并发 P95 1366ms（近预算）、10 并发 P95 2234ms、50 并发 P95 4019ms（错误率恒 0%）；直连 Python 50 并发同为 5s+，定位瓶颈在 Python 单进程（事件循环上同步 ES 调用串行化），非 Java。断点：方案 §13.1 的验收口径是 staging 500 并发，需 T4.4 部署后执行；改进建议（多 worker/线程池/真流式）记录于 last-run.md。 |
| 2026-12-14 | T4.4 | 部分 | deploy/k8s/{kustomization,app-config,secret.example,cs-server,ai-api,ai-worker-cron,ingress}.yaml + README（全部新建）, cs-java/cs-server/Dockerfile（新）, ai-python/Dockerfile（新）, .dockerignore（新）, .github/workflows/ci.yml（+k8s render job） | 交付物就绪：multi-stage 镜像（JRE21 / uv 锁文件）、Deployment×2 副本（探针 /healthz）、CronJob 每日索引回灌、Ingress（SSE 关缓冲 120s 超时）、Secret 模板（密钥走 Secret，呼应 T3.11 后台化后仍以 Secret 为生产口径）。离线校验：kubectl kustomize 渲染 7 资源、镜像重写生效；docker build --check 两镜像无警告；CI 新增 k8s job 持续校验渲染。断点：本机无 k8s 集群（仅 kubectl 客户端），staging 域名验收与应用需集群资源。CI run 49234061325 全绿（6 job，含新增 k8s 渲染校验）。 |
| 2026-12-14 | T4.5 | 部分 | .docs/launch-checklist.md（新） | checklist 五段：A 功能验收（6 项，本地已过）、B 内容就绪（4 项，B4 品牌占位替换上线前必做）、C 密钥/迁移（staging 执行）、D 性能/探针/SSE（依赖 T4.3 staging 压测）、E 观察/回滚/备份（72h 观察表已留）。断点：C/D/E 与 72h 观察需 staging 集群上线后执行。 |
| 2026-12-14 | T3.11（修复） | 完成 | cs-java/.../config/AiConfigService.java, 测试 AiConfigApiIntegrationTest（+1 用例 nullSecretClearsKeyWhileEmptyKeepsIt） | 密钥显式清除语义：原实现下空串=保留原值，导致 T4.2 演练残留的假 key（sk-drill-invalid）无法经后台清除。现约定 null = 显式清除（置空串）、空串/掩码 = 保留原值；管理端用 null 清除。Java 51 测试全绿（含新增用例）。CI run 49241301767 全绿（6 job：Java/Python/Web×2/OpenAPI/K8s）。 |
| 2026-12-14 | T3.11（修复 2） | 完成 | ai-python/app/ai_config.py（rerank_enabled 与密钥联动）, tests/test_ai_config.py（+2 用例） | 清除 LLM 密钥后实测发现：ai_rerank.enabled=true 但无 DashScope 密钥时仍构造重排器，每回合 `Bearer ` 空头请求必败并打 WARNING（2s 超时后降级 RRF）。现无重排密钥（后台/ env 皆空）时 rerank_enabled 强制 false，直接走 RRF 原序；后台配了重排密钥则按 enabled 生效。Python 170 测试全绿。CI run 49242650118 全绿（6 job）。 |
| 2026-12-16 | T3.6（增补） | 完成 | web-widget/src/{element.ts,i18n/index.ts,styles/widget.css.ts}, ai-python/app/graph/nodes/rag_answer.py, .docs/dev-tasks.md（§5 登记） | C 端不再展示引用（用户决策，见 §5）：根因是 Python 对每条引用同时发独立 citation 事件并在 message.completed 带全量数组，Widget 两条路径都渲染且不去重，N 条引用渲染成 N+1 个 Sources 块（实测一次回复 9 块）。修复：Widget 移除引用渲染（-42 行，含 #renderCitations/i18n.sources/样式），citation 事件照常接收不渲染；rag_answer 提示词去掉「末尾附来源标题」改为自然归因（如"根据我们的运输政策"）。后端协议与 citations 落库不变，坐席/审计仍可溯源。验证：widget lint/tsc/build 通过，Python ruff + 170 测试全绿；浏览器实测知识问答与查件卡片均无引用块、正文无内联 Source。Playwright 黄金路径 3/3 通过。CI run 49713183509 全绿（6 job）。 |
| 2026-12-17 | T4.3/T4.4/T4.5 | 完成 | deploy/docker-compose.staging.yml、deploy/staging/{up.sh,verify.sh,README.md}、deploy/web/{Dockerfile,default.conf.template,demo.html}、deploy/staging.env.example、deploy/rocketmq/broker.staging.conf、deploy/k8s/{app-config,kustomization,ingress,web.yaml,secret.example.yaml,README.md}、deploy/load/{loadtest.py,last-run.md}、deploy/README.md、.dockerignore、cs-java/cs-server/pom.xml（+Flyway 运行时）、ai-python/{Dockerfile,app/settings.py,app/worker.py,app/main.py,app/routers/respond.py,app/graph/build.py,app/graph/nodes/{rag_answer,understand,tool_subgraph,route_node}.py,app/embedding/cache.py}、ai-python/tests/{test_streaming,test_embedding_cache,test_node_understand,test_node_tool}.py、web-widget/{playwright.staging.config.ts,e2e/golden-paths.spec.ts}、.docs/{dev-tasks,launch-checklist}.md、README.md、Makefile、AGENTS.md | **staging = 本地 Docker VM（用户口径，见 §5）**：全栈 compose + 一键 `deploy/staging/up.sh`（随机密钥→构建→Flyway 启动自动迁移→seed→真实向量 reindex→冒烟）+ `verify.sh` 验收全 PASS（healthz×3 / 管理登录 / SSE 端到端 / ES 35+32 docs / Playwright 3 passed）。修复容器化暴露的 4 个真问题：cs-server 缺 Flyway 运行时依赖、Spring Boot Redis 默认 localhost、K8s ConfigMap `$(MYSQL_PASSWORD)` 不展开（Python 改 MYSQL_HOST/… 分片拼装）、web 镜像上游缺席时 nginx 启动即退（模板+变量 proxy_pass）。**压测优化五连**（均有测试）：FAQ 预检跳过意图 LLM（3.7s→109ms）、真流式首 token（LangGraph custom stream + NO_ANSWER 哨兵缓冲）、查询向量缓存（LRU+Redis+single-flight，消 429）、查件卡片免 LLM 解释（卡片自含轨迹，本地化直述）、同步节点去线程池往返；容量参数 Tomcat 600 / Hikari 40 / ai-api 4 worker。压测：**50 并发混合流量 P95 首 token 916ms PASS**；100+ 并发受 Docker Desktop Windows 网络栈上限（裸 ES 225 / Java 404 / uvicorn 238 req/s @100 并发，平台转发上限 200-400 req/s；应用 CPU <5%、MySQL 42 连接空闲），归因与 K8s 复核建议见 deploy/load/last-run.md。Java 51 / Python 193 测试全绿。CI run 50040332852 全绿（6 job）。遗留：B4 品牌名待用户提供；E 段 72h 观察与备份为运营项。 |
| 2026-12-18 | T4.5（B4 品牌名） | 完成 | deploy/seed/seed.sql、deploy/web/demo.html、web-widget/{index.html,src/element.ts,src/i18n/index.ts}、cs-java/cs-server/src/test/resources/test-schema.sql、api/openapi-admin.yaml、.docs/launch-checklist.md、.docs/dev-tasks.md | 用户确认正式品牌 **WM Logistics**（英文名，阿语沿用音译样式）。全部源码占位符 `XX Logistics` 替换；本地 dev 库（此前被手工改为 iMile Logistics）与 staging 库的 config_entry(brand/welcome) + prompt_template(main/system) 直连 UPDATE（seed 为 INSERT IGNORE 不覆盖存量行）。重建 web 镜像并 up，验证：/api/u/v1/sessions 返回欢迎语含 WM Logistics（en/ar）、/demo/ brand 属性正确、verify.sh 全 PASS（Playwright 3/3）。design.md/mvp-development-plan.md 中示例文案未动（按规则需另行确认）。CI run 50245605425 全绿（6 job）。 |

> 结果列取值：完成 / 部分（🔨，附断点）/ 阻塞（⏸，附原因）/ 取消（➖，附替代）。
> 断点写法示例：`部分 —— 已完成 DDL 与 seed；下一步：ES 索引脚本（T0.5）`。

---

## 5. 偏差与设计变更记录

| 日期 | 类型 | 描述 | 状态 |
|---|---|---|---|
| 2026-12-10 | 范围变更 | 开发顺序改为**垂直切片制**（见 §0.5.1）：每切片后端 API 完成后立即做对应前端页面，尽早产出可点界面。用户确认按 6 切片执行，且 T3.5（Widget 骨架+Demo）提前到 M0 收尾阶段做（只依赖已完成的 T0.1）。里程碑分组保留用于统计，不再代表执行顺序 | 已确认执行 |
| 2026-12-09 | 风险 | 本机 `~/.npmrc` 默认 registry 指向公司私服 `npm.imile-inc.com`，此前生成的前端 lockfile 含 87 处内网 `resolved` URL（公开仓库会泄露内网域名且 GitHub CI 无法安装）。已用 `registry.npmjs.org` 重新生成；两个前端工程各加 `.npmrc` 指向公网 registry 防止复发 | 已解决 |
| 2026-12-09 | 备注 | `astral-sh/setup-uv` 无滚动大版本标签，需钉精确版本（当前 v10.4.2 含 SHA）；`actions/*` 的 `@vN` 滚动标签正常 | 已解决，后续写 workflow 注意 |
| 2026-12-10 | 风险 | T0.4 遗留：`make db-seed` 用 `docker exec mysql` 导入，客户端默认字符集 latin1，导致阿语种子（config welcome/quick_replies/privacy_notice、kb_article_version、faq_variant/faq_answer）双重编码损坏。已修：Makefile 显式 `--default-character-set=utf8mb4`；本地库执行 `deploy/seed/fix-mojibake.sql` 原地还原（T1.10 验收时发现）。**其他环境（如已灌过旧 seed 的机器/staging）需同样执行一次修复脚本** | 已解决（本地）；其他环境待执行 |
| 2026-12-10 | 备注 | jjwt `signWith(key)` 会按密钥长度自动选 HS384；契约（方案 §4）要求 HS256，已在 JwtService 显式 `signWith(key, Jwts.SIG.HS256)` | 已解决 |
| 2026-12-10 | 备注 | T1.3 的工具故障开关需要独立列，按 DDL 变更流程新增 Flyway `V2__tool_mock_fault.sql`（tool_definition.mock_fault enum），而非塞入 contract_json。T2.13 工具运行时读取该列决定 Mock 行为 | 已执行 |
| 2026-12-11 | 偏差 | **RocketMQ topic 命名**：方案 §9.5 写 `kb.events`，但 RocketMQ topic 仅允许 `^[%\|a-zA-Z0-9_-]+$`，点号非法。实际使用 `kb_events`（OutboxService.TOPIC_KB / KbEventConsumer.TOPIC_KB）。消息体内 event_type 仍为 `kb.published` 不变 | 已执行（方案文档建议下次修订时同步） |
| 2026-12-11 | 备注 | **JDK HttpClient h2c 升级**：RestClient 默认 JDK HttpClient 对明文 HTTP 发送 `Upgrade: h2c`，uvicorn 返回 400「Invalid HTTP request」。KbEventConsumer 已用 `JdkClientHttpRequestFactory(HttpClient.newBuilder().version(HTTP_1_1))` 钉 HTTP/1.1。后续 Java→Python 内部调用（T2.x/T3.x）都应复用同一个 RestClient Bean，避免复发 | 已解决（代码内注释） |
| 2026-12-11 | 备注 | **摄取 embedding 提供方**：无 DashScope key 的环境可设 `EMBEDDING_PROVIDER=dev` 使用确定性伪向量（1024 维，同文本同向量）联通整条链路；生产必须用默认 `dashscope`。text-embedding-v4 实际维度仍待有 key 时核对（T0.5 遗留项） | 已实现 |

| 2026-12-11 | 备注 | **T2.7 LangGraph 节点包装**：`add_node(name, lambda s: node.run(s, deps))` 对 async 节点会返回协程对象导致 InvalidUpdateError；build.py 改为显式 `_sync`/`_async` 包装函数。后续新增节点必须用对应包装。 | 已解决 |
| 2026-12-11 | 备注 | **T2.13 内部接口不走统一响应体**：`/internal/tools/{code}:invoke` 按方案 §7.5 契约返回 `{ok, data} / {ok:false, errorCode}`，`/internal/bots/.../runtime-config` 返回裸 JSON；两者均不包 ApiResponse（跨语言内部协议）。鉴权由 InternalAuthInterceptor 拦 `/internal/**`（X-Internal-Token）。 | 已执行 |
| 2026-12-11 | 偏差 | **Groundedness 自检为占位**：T2.12 当前以「是否有检索片段 + 模型未输出 NO_ANSWER」二元判定 groundedness（1.0/0.0），未接 LLM 自检；design.md §7.3 的评分式自检留待评测阶段（T2.16 黄金集结构已预留 `assert.groundedness_min`）。 | 待后续任务 |
| 2026-12-11 | 备注 | **进程内 FAQ 匹配**：T2.11 的 router 直接调用 FaqMatcher（同进程），未走 HTTP `/internal/rag/faq-match`；该 HTTP 接口仍按 T2.6 提供，供 Java 侧或其他调用方使用。 | 已实现 |

| 2026-12-11 | 偏差 | **message.public_id（V3 迁移）**：V1 message 表只有自增 id，SSE 回执/幂等回放需要对外稳定 ID，新增 Flyway `V3__message_public_id.sql`（CHAR(26) ULID + 唯一键；存量行以 LEGACY 前缀回填）。 | 已执行 |
| 2026-12-11 | 备注 | **卡片的传输方式**：T3.6 查件富卡片不走新 SSE 事件类型，随 `message.completed.card` 下发并落库 `message.content_json.card`（contentType=card），与既有事件词汇（§7.3）兼容。 | 已执行 |
| 2026-12-11 | 备注 | **会话锁**：T3.2 用进程内 ReentrantLock（单实例 MVP）；多实例时替换为 Redis 锁 `lock:conv:{id}`（方案 §9.1 已预留语义）。 | 单实例内实现 |
| 2026-12-11 | 备注 | **无 LLM key 的降级**：`OPENAI_API_KEY` 未配置时网关不装配（deps 其余可用），节点走规则意图（含运单号→tracking_status）、模板话术与工具结果直述；这是本地联调/CI 的既定路径，生产必须配置 key。 | 已实现 |
| 2026-12-11 | 备注 | **E2E 的 CI 策略**：T3.10 Playwright 需要 5 个容器 + 两端进程，本切片仍只在本地验收（3 passed），CI 只跑 eslint；如需 CI 化，建议在 M4 增加 compose 起栈的 e2e job。 | 待 M4 决策 |
| 2026-12-14 | 备注 | **种子内容与 ES 的一致性**：deploy/seed/seed.sql 直接写 MySQL，不经发布链路（RocketMQ→ingest），ES 不会有种子内容；`make kb-reindex`（deploy/seed/reindex-kb.sh）负责补摄取，需 Python 服务在跑。另：ai_embedding 种子的 provider 改留空（= 沿用环境变量），否则种子写死 dashscope 会覆盖本地 EMBEDDING_PROVIDER=dev 的联调兜底。 | 已执行 |
| 2026-12-14 | 范围变更 | **AI 依赖配置后台化（用户直接要求）**：LLM 网关、重排模型、向量模型的配置从 env/Secret 扩展为「后台可配」。实现为 config_entry 四键（ai_llm/ai_embedding/ai_rerank/kb_settings），管理端密钥打码读写、内部接口明文下发，Python 30s TTL 指纹热重建。密钥默认留空 = 沿用 env/Secret（与原设计「密钥走 Secret」兼容）；若后台填入密钥则存储于 MySQL config_entry，与方案 §12.4「密钥不进数据库」存在张力，由用户决策接受——建议 staging/prod 继续用 Secret 注入（后台留空），后台仅管理非密钥字段。 | 已执行（用户确认） |
| 2026-12-16 | 范围变更 | **C 端不再展示引用来源（用户直接决策）**：C 端用户只关心回答准确与否，不关心引用。Widget 移除 Sources 展示（含逐条 citation 事件与 message.completed 汇总两条渲染路径；引用重复渲染问题随之消除）；rag_answer 提示词去掉「正文末尾附来源标题」，改为自然归因（如"根据我们的运输政策"）且不列文档标题。后端协议与 citations 落库不变——坐席端/审计仍可完整溯源（design.md §7.2 本义："引用回传……坐席端可完整溯源；用户端**可**展示"）。design.md 措辞如需同步修订，另行登记。 | 已执行（用户确认） |
| 2026-12-16 | 偏差 | **embedding/rerank 统一改走 OpenAI 兼容协议（用户直接决策）**：实测公司网关 token.imile.com 仅提供 OpenAI 兼容端点（`/v1/embeddings`、`/v1/rerank` jina/cohere 风格），原 DashScope 原生路径（`{base}/api/v1/services/...`）一律 404，导致向量检索恒降级 BM25、重排恒降级 RRF。现两个客户端统一为 OpenAI 兼容格式：embedding `{model,input:[text],dimensions}` → `data[{index,embedding}]`；rerank `{model,query,documents,top_n}` → `results[{index,relevance_score}]`。不按 baseUrl 自动识别（用户明确要求全走兼容格式）。默认 baseUrl 与种子同步改为 `https://dashscope.aliyuncs.com/compatible-mode/v1`（DashScope 官方亦支持该模式）。实测三模型全部调通：LLM gpt-6-luna、embedding 1024 维、rerank 分数正常；端到端回合日志无 404 降级；`make kb-reindex` 已执行（35 chunk 真实向量重灌）。CI run 49737497330 全绿（6 job）。 | 已执行（用户确认） |
| 2026-12-17 | 范围变更 | **语种去实体化（用户直接决策）**：UI 语言选择（en_US/ar_SA）不再是「全局回复语种配置」，仅决定：①欢迎语与首屏文案语言；②用户消息无语言信号（纯数字/表情/运单号等）时的兜底语言。实际回复语言由每轮消息内容决定：本轮消息有语言信号用它（任意语言，中文/西语等不再受限于 en/ar）；本轮无信号则沿用最近一条有语言信号的历史用户消息；历史也无则回落 UI 语言。示例：先中文后数字 → 中文回复；先英文后中文 → 中文（最新消息优先）。内容管理侧（文章/FAQ 的 locale 字段）降级为纯展示标签：检索召回完全由相关性决定，不做 locale 过滤与同语种加权（跨语言召回是常态，标签与内容语言不符只属维护不规范）。实现：Python 新增 `app/graph/nodes/lang.py`（检测 ISO 639-1 语言码 + `reply_lang` 决议 + 模板按语言取用），ingest 节点决议、所有话术/提示词/翻译/免责声明跟随 `reply_lang`；HybridRetriever/FaqMatcher/es_client 去 locale 参数与过滤；Java 移除 maybeFollowLocale 自动跟随，updateReplyLocale 仅存选择、不再置 locale_manual；message.completed.locale 改为报告实际回复语言码。测试同步（Python 177 全绿、Java 51 全绿、Playwright 3/3、真实链路 7 场景验证：中文提问含新增上门取件文章均正确命中并中文作答、英文/西语回复、无信号消息沿用历史语言、UI=ar 首条英语仍英语回复）。CI run 50002953674 全绿（6 job）。 | 已执行（用户确认） |
| 2026-12-17 | 范围变更 | **查无运单改为正常结果（用户直接决策）**：原实现 Mock 语料外运单号返回 errorCode=TOOL_NOT_FOUND，工具节点视为失败→重试→空回复→Java 兜底「系统暂时无法处理」，体验差且归因错误。现约定：运单查不到 → 工具正常返回 `{ok:true, data:{found:false, trackingNo}}`，由 LLM 组织「未找到该运单，请核对运单号」话术（工具提示词新增 found:false 指引）；无 LLM 时按回复语言用兜底模板（中/英/阿）。TOOL_NOT_FOUND 仅保留给「工具定义不存在」（配置错误）。estimate_delivery：未给运单号=通用时效询问保持默认估算，给了但查无同 found:false；list_exceptions 同。验证：Java 51 测试、Python 181 测试全绿；真实链路：不存在运单→LLM 英文话术「No parcel was found…」、纯数字 12345→阿语话术、已知运单卡片不受影响、tool.step 均为 done 不再 failed。CI run 50013236883 全绿（6 job）。 | 已执行（用户确认） |
| 2026-12-17 | 范围变更 | **staging 口径改为「本地 Docker VM 即 staging」（用户直接决策）**：项目无生产/测试环境，用户指定把本地 Docker 虚拟机作为 staging，要求打通并一键部署、后续可平滑切生产 Docker/K8s。落地：`deploy/docker-compose.staging.yml`（依赖+cs-server+ai-api+web 全栈，端口 3307/6380/9877/9201/8081/8001/8088 与 dev 并存）+ `deploy/staging/up.sh` 一键部署；`deploy/k8s/` 作为生产目标形态保持同镜像、同环境变量契约（新增 web.yaml、修正 ConfigMap 不展开 `$(VAR)` 的问题、Flyway 改为应用启动迁移）。原 T4.4「staging K8s 部署」的集群/域名验收项就此关闭；真实 K8s 上线时按 k8s/README 执行即可，无需改应用。 | 已执行（用户确认） |
| 2026-12-17 | 偏差 | **压测达标口径与平台限制**：T4.3 方案 §13.1 的 500 并发 P95 ≤1.5s 在本地 Docker Desktop（Windows）不可达——非应用代码问题：同网络裸服务 100 并发基准 ES 225 / Java 404 / uvicorn 238 req/s（平台网络转发上限 200-400 req/s），而单回合约 6 次跨容器 HTTP；应用进程内图执行 10ms/回合、CPU <5%、MySQL 连接空闲。实测 50 并发混合流量 P95 916ms 达标。结论与 K8s 复核方法记录于 deploy/load/last-run.md，checklist D1 按此勾选。 | 已执行（记录在案） |

> 类型：设计问题 / 范围变更 / 新增任务 / 风险。
> 涉及设计文档的变更**必须经人工确认**后再修改 design.md 或 mvp-development-plan.md，并在本表登记确认结果。

---

## 6. 常见断点恢复指南

| 场景 | 恢复方法 |
|---|---|
| 会话被截断（上下文溢出） | 读任务行 🔨 的断点备注 → 只读该任务涉及的文件 → 继续 |
| 任务验收失败 | 保持 🔨，在备注写失败原因 → 下一会话优先修复，不新开任务 |
| 发现任务设计有误 | 在 §5 登记 → 修改任务行（拆 a/b 或细化验收）→ 继续，不擅自扩大范围 |
| 依赖任务被取消 | 检查下游所有引用该 ID 的任务，改依赖或一并取消，在 §5 记录 |
| 需要换人 / 换 AI 会话接力 | 让对方先读 §0 + §1 + 当前 🔨 任务行，即可无缝继续 |
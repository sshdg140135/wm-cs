# 上线 Checklist（M4-T4.5，M4 最后一关）

> 状态图例：☐ 未做 / ✅ 完成（附证据）/ ➖ 不适用。72h 稳定性观察在 staging 上线后开始，逐日补充。
> staging 口径（2026-12-17 用户决策）：本地 Docker VM 即 staging，`deploy/docker-compose.staging.yml`
> 与 `deploy/k8s/` 同镜像、同环境变量契约；切生产 K8s 只换编排。

## A. 功能验收（本地已过）

- [x] A1 管理后台可登录、全局配置/AI 配置可改（T1.10 / T0.9 / T3.11）——staging 登录 + 浏览器页面
- [x] A2 Bot 版本发布/回滚/diff（T1.1）——集成测试 + 后台面
- [x] A3 知识库文章/FAQ 发布链路到 ES（T1.4-T1.9）——staging reindex 真实向量灌满（kb_chunks 35 / faq_variants 32）
- [x] A4 用户端会话/SSE/富卡片/RTL（T3.1-T3.10）——staging 上 Playwright 3 条黄金路径 3 passed
- [x] A5 故障降级三场景（T4.2）——演练 3/3 通过（deploy/drill/last-run.md）
- [x] A6 AI 配置后台化热生效（T3.11）——真实栈验证 fingerprint 热重建 ×2

## B. 内容就绪（T4.1）

- [x] B1 en_US/ar_SA 文章各 ≥6 篇，覆盖查件/清关/时效/改派/禁运品——12 篇入库
- [x] B2 FAQ ≥15 条（32 问法 / 30 答案，双语）——15 条入库
- [x] B3 欢迎语/隐私话术（en/ar 双语，后台可改）——seed + Config 页
- [x] B4 品牌名替换：`XX Logistics` → **WM Logistics**（用户确认 2026-12-18；seed/Widget/演示页已替换，本地与 staging 库 brand/welcome/prompt_template 已 UPDATE，E2E 复验 PASS）

## C. 配置与密钥（staging 已执行）

- [x] C1 密钥注入：staging 由 `deploy/staging.env` 注入（随机生成，git 忽略）；K8s 由 `secret.example.yaml` → Secret 注入
- [x] C2 后台 ai_llm / ai_embedding / ai_rerank 的 apiKey 与 env/Secret 的合并语义验证（up.sh 从本机 dev 库同步后台配置；空 key 回落 Secret；T3.11 测试覆盖）
- [x] C3 JWT_SECRET 非默认值——`up.sh` 首次生成 32 字节随机值（staging.env）
- [x] C4 数据库迁移 V1-V3 在 staging 库执行成功——cs-server 容器启动即 Flyway 自动迁移（`flyway_schema_history` 3 条 success，容器日志可查）
- [x] C5 种子导入用 utf8mb4 客户端——db-seed 作业显式 `--default-character-set=utf8mb4`；E2E 阿语路径通过

## D. 性能与可用性（staging 已执行，结论见 deploy/load/last-run.md）

- [x] D1 压测执行：分级 1→500 并发。**50 并发混合流量 P95 首 token 916ms PASS**；100+ 并发受 Docker Desktop
  on Windows 网络栈上限约束（裸服务基准 200-400 req/s），非应用代码问题——K8s 复核建议见 last-run.md
- [x] D2 已按建议调优并复测：FAQ 预检、真流式、向量缓存、卡片免 LLM、Tomcat 600 / Hikari 40 / 4 worker
- [x] D3 探针：compose healthcheck（cs-server/ai-api/web/es 均 healthy）；K8s 清单 readiness/liveness 同语义
- [x] D4 SSE 经反代：nginx `proxy_buffering off`，E2E 打字机/黄金路径经 web 容器通过；浏览器手工验证同为流式

## E. 观察与回滚

- [ ] E1 72h 稳定性观察开始（见下方记录表）：错误率、P95、重启次数、llm_call_log 成本
- [ ] E2 回滚预案：镜像 tag 回退 + Bot 版本回滚（T1.1 :rollback）+ 配置回退（config_entry version）——预案已写入 k8s README，未实战演练
- [ ] E3 备份确认：MySQL 定期备份已启用（RPO ≤ 15min 目标见 design.md §13.2）——**生产库需人工开启**

## 72h 稳定性观察记录（staging 上线后填写）

| 日期 | 错误率 | 首 token P95 | 容器重启 | LLM 成本 | 备注 |
|---|---|---|---|---|---|
| _待填_ | | | | | |

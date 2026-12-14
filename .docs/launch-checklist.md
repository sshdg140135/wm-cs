# 上线 Checklist（M4-T4.5，M4 最后一关）

> 状态图例：☐ 未做 / ✅ 完成（附证据）/ ➖ 不适用。72h 稳定性观察在 staging 上线后开始，逐日补充。

## A. 功能验收（本地已过）

- [x] A1 管理后台可登录、全局配置/AI 配置可改（T1.10 / T0.9 / T3.11）——浏览器实测
- [x] A2 Bot 版本发布/回滚/diff（T1.1）——集成测试 + 后台页面
- [x] A3 知识库文章/FAQ 发布链路到 ES（T1.4-T1.9）——reindex 27 次摄取全 ok
- [x] A4 用户端会话/SSE/富卡片/RTL（T3.1-T3.10）——Playwright 3 条黄金路径 3 passed
- [x] A5 故障降级三场景（T4.2）——演练 3/3 通过（deploy/drill/last-run.md）
- [x] A6 AI 配置后台化热生效（T3.11）——真实栈验证 fingerprint 热重建 ×2

## B. 内容就绪（T4.1）

- [x] B1 en_US/ar_SA 文章各 ≥6 篇，覆盖查件/清关/时效/改派/禁运品——12 篇入库
- [x] B2 FAQ ≥15 条（32 问法 / 30 答案，双语）——15 条入库
- [x] B3 欢迎语/隐私话术（en/ar 双语，后台可改）——seed + Config 页
- [ ] B4 品牌名占位符替换：seed 中 `XX Logistics` → 正式品牌（上线前必须）

## C. 配置与密钥（staging 执行）

- [ ] C1 Secret 注入：MYSQL_PASSWORD / JWT_SECRET（≥32 字节）/ INTERNAL_TOKEN / OPENAI_API_KEY / DASHSCOPE_API_KEY
- [ ] C2 后台 ai_llm / ai_embedding / ai_rerank 的 apiKey 保持留空（沿用 Secret），确认 provider=dashscope
- [ ] C3 JWT_SECRET 非默认值（默认值仅限本地）
- [ ] C4 数据库迁移 V1-V3 在 staging 库执行成功（flyway_schema_history 3 条 success）
- [ ] C5 种子导入用 utf8mb4 客户端（阿语不 mojibake，抽查 config welcome）

## D. 性能与可用性（staging 执行）

- [ ] D1 T4.3 压测：500 并发 P95 首 token ≤ 1.5s（deploy/load/loadtest.py --concurrency 500）
- [ ] D2 如 D1 未达标：按 deploy/load/last-run.md 建议调 ai-api 副本数/workers 后复测
- [ ] D3 探针：/healthz 就绪 + liveness 正常（kubectl describe 无重启）
- [ ] D4 Ingress SSE：浏览器经域名收到流式回复（无缓冲延迟）

## E. 观察与回滚

- [ ] E1 72h 稳定性观察开始（见下方记录表）：错误率、P95、重启次数、llm_call_log 成本
- [ ] E2 回滚预案：镜像 tag 回退 + Bot 版本回滚（T1.1 :rollback）+ 配置回退（config_entry version）
- [ ] E3 备份确认：MySQL 定期备份已启用（RPO ≤ 15min 目标见 design.md §13.2）

## 72h 稳定性观察记录（staging 上线后填写）

| 日期 | 错误率 | 首 token P95 | 容器重启 | LLM 成本 | 备注 |
|---|---|---|---|---|---|
| _待填_ | | | | | |

# 压测记录（M4-T4.3）

## 2026-12-17 staging 验收（本地 Docker VM = staging，`deploy/docker-compose.staging.yml`）

环境：Windows 11 + Docker Desktop 29（WSL2，VM 16 vCPU / 15.4 GiB）；cs-server（Tomcat 600 线程）+
ai-api（uvicorn ×4 worker）+ web（nginx 反代）+ MySQL/Redis/ES/RocketMQ 全容器化；
LLM/embedding/rerank 走公司网关 token.imile.com（gpt-6-luna，实测单次意图/生成 3-8s）。
脚本：`deploy/load/loadtest.py`（`--fast-path` = 仅 FAQ/规则/工具快路径，不触发生成模型）。

### 分级结果（经 web 反代 :8088）

| 并发 × 消息 | 流量 | 错误率 | 首 token P50 | 首 token P95 | 结论 |
|---|---|---|---|---|---|
| 1 × 5 | 混合（含真 LLM 生成） | 0% | 144ms | 1686ms | 仅 LLM 生成回合超 1.5s；FAQ/卡片回合亚秒 |
| 10 × 3 | 混合 | 0% | 148ms | 240ms | PASS |
| 50 × 3 | 混合 | 0% | 333ms | **916ms** | **PASS（验收档位）** |
| 10 × 3 | 快路径 | 0% | 135ms | 1810ms | 冷启动首轮（向量缓存未热）；复跑同档 1.27s PASS |
| 50 × 3 | 快路径 | 0% | 354ms | **1270ms** | **PASS** |
| 100 × 3 | 快路径 | 0% | 732ms | 2448ms | FAIL（平台上限，见下） |
| 200 × 3 | 快路径 | 0% | 1545ms | 5939ms | FAIL（平台上限） |
| 500 × 3 | 快路径 | 0% | 5150ms | 25015ms | FAIL（平台上限；直连 Java 同结果 26.7s） |

### 优化前 → 后（同为 50 并发混合流量）

| 项 | 优化前 | 优化后 |
|---|---|---|
| 首 token P95 | 4019ms（2026-12-14 无 LLM 本地基线 2234ms@10 并发） | **916ms** |
| 500 并发 P95 | 32129ms | 23603ms（平台上限内） |

### 已实施的优化（均已入代码+测试）

1. **FAQ 预检前置**（understand 节点）：FAQ 直答不依赖意图分类，命中直答跳过云端意图 LLM——FAQ 路径首 token 3.7s → 109ms；
2. **真流式首 token**（rag_answer + custom stream）：LLM 生成边产边发 delta（NO_ANSWER 哨兵缓冲），不再整轮跑完再切块；
3. **查询向量缓存**（进程内 LRU + Redis + single-flight）：每回合两次同文本向量化合并为一次，消除网关 429；
4. **查件卡片免 LLM 解释**：卡片自含轨迹/状态/ETA/异常，直接本地化直述（曾 860 次 × 3.4s 的 tool_answer 调用归零）；
5. **同步节点去线程池往返**：graph 的同步节点改为事件循环内直接执行（LangGraph 每次 astream 新建线程池，每节点一次提交）；
6. **检索线程卸载**：同步 ES/embedding 调用经 `asyncio.to_thread`，不再阻塞事件循环；
7. **容量参数**：Tomcat 600 线程、Hikari 40、ai-api 4 worker。

### 100+ 并发未达标的原因（平台限制，非应用代码）

- 同网络内**裸服务**基准（100 并发）：ES 225 req/s、Java /healthz 404 req/s、uvicorn /healthz 238 req/s——
  Docker Desktop for Windows 的容器网络转发吞吐上限约 200-400 req/s；
- 单回合需约 6 次跨容器 HTTP 往返（Java→Python SSE、Python→ES ×2、Python→Java 工具、Java→MySQL ×3），
  500 并发即 3000 req/s 的内部流量，超出平台网络容量 → 排队放大（P95≈并发数/吞吐）；
- 进程内直测图执行 10ms/回合（单 worker 可达 128 turns/s），MySQL 连接 42 空闲、CPU 全程 <5%——
  应用本身没有饱和。

### 迁移到真实 K8s / 生产环境的预期

- 排除 Docker Desktop 网络转发后，瓶颈回到应用与外部依赖；ai-api 副本×worker 可水平扩展（K8s 清单已 2 副本，压测后可调）；
- 真实 LLM 延迟（3-8s/次）是首 token 的主要构成之一；生产建议评估更近的模型端点或缓存策略；
- 验收口径建议：staging（K8s）跑 `--concurrency 500 --fast-path` 复核平台上限；混合流量以「非 LLM 回合 P95 ≤ 1.5s」为达标线。

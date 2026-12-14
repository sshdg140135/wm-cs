# 压测基线记录（2026-12-14，本地开发栈）

环境：Windows 本机；Java 单实例（8080）+ Python 单 worker uvicorn（8000）+ Docker MySQL/ES；
`OPENAI_API_KEY` 未配置（规则/模板降级路径）；ES 为 dev 伪向量。
脚本：`deploy/load/loadtest.py`（httpx+asyncio 自包含，见 --help）。

| 并发 × 消息 | 错误率 | 首 token P50 | 首 token P95 | 完整回合 P95 | 吞吐 |
|---|---|---|---|---|---|
| 1 × 3 | 0% | 1342ms | 1366ms | 1407ms | 0.7 turns/s |
| 10 × 2 | 0% | 1713ms | 2234ms | 2257ms | 4.9 turns/s |
| 50 × 2 | 0% | 3589ms | 4019ms | 4207ms | 12.3 turns/s |
| 直连 Python 50 | — | 5001ms | 5046ms | 5027ms | 9.8 turns/s |

## 结论

1. **单用户地板 ≈ 1.34s**：即使零并发也接近 1.5s 预算——首 token 与完整回合几乎相等，
   原因是既定架构「图整轮跑完再按段落切 delta 下发」（T2.7），首 token 时间 = 整图时间。
2. **扩展性瓶颈在 Python 单进程**：50 并发时直连 Python 与经 Java 转发同样 5s+，
   说明瓶颈不在 Java；图节点内 ES 检索/FAQ 匹配为同步调用（同步 httpx），
   在事件循环上串行化，并发放大即排队。
3. **本地基线不能替代验收**：方案 §13.1 的口径是「staging、500 并发、P95 ≤ 1.5s」，
   需 T4.4 staging 部署（多 worker/多副本 + 真实环境）后执行。本地结论如实记录于此。

## 建议（待 staging 验证后再决定是否实施）

- Python 多 worker（uvicorn --workers / K8s 多副本）——立即缓解并发排队；
- 检索/FAQ 同步调用改线程池（anyio.to_thread）或 async 客户端——消除事件循环阻塞；
- 真正的流式首 token（LLM 边生成边下发）——LLM key 接入后重新评估首 token 口径。

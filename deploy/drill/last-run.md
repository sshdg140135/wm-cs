# 故障演练记录（2026-12-14 07:05 UTC）

| 场景 | 结果 | 证据 |
|---|---|---|
| A. LLM 不可用 | PASS | events=['message.started', 'message.delta', 'message.delta', 'message.delta', 'message.delta', 'message.completed'] reply_len=157 reply_snippet="I couldn't find a reliable answer to that. You can try one of these instead:\n- T" |
| B. ES 断 | PASS | events=['message.started', 'message.delta', 'message.delta', 'message.delta', 'message.delta', 'message.completed'] reply_len=157 reply_snippet="I couldn't find a reliable answer to that. You can try one of these instead:\n- T" |
| C. 工具超时 | PASS | events=['message.started', 'tool.step', 'message.delta', 'message.delta', 'message.completed'] reply_len=161 reply_snippet="Sorry, I can't process your request right now. You can try one of these instead:" |

通过 3/3，标准：design.md §13.3 降级策略。

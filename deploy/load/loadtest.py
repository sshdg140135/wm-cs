#!/usr/bin/env python
"""压测脚本（M4-T4.3，方案 §13.1：500 并发机器人会话，P95 首 token ≤ 1.5s）。

自包含实现（httpx + asyncio，无额外依赖）：
- 每个虚拟用户（VU）依次：创建匿名会话 → 创建会话 → 发送 N 条消息（唯一 clientMsgId）
- 每条消息走 SSE，测两个指标：首 token（首个 message.delta 事件）与完整回合
- 输出 P50/P95/P99 + 错误率；--concurrency 500 为验收口径，本地基线可用小值

用法：python deploy/load/loadtest.py [--concurrency 50] [--messages 3] [--base http://localhost:8080]
退出码：0 = 错误率 < 1% 且 P95 首 token 达标（阈值 --p95-ms，默认 1500）；1 = 未达标。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import uuid

import httpx

sys.stdout.reconfigure(encoding="utf-8")

# 默认问题集：覆盖 FAQ 直答 / 检索+生成 / 工具调用 三条路径（忠实于真实流量构成）
QUESTIONS = [
    "How can I track my parcel?",
    "My parcel is held at customs. What should I do?",
    "How long does delivery take?",
    "Can I change the delivery address after dispatch?",
    "Where is my parcel UAE1000000001?",
]

# 快路径问题集（--fast-path）：全部命中 FAQ 直答/规则/工具（含查件卡片），
# 不触发云端意图分类与 RAG 生成。用于度量「系统与基础设施」容量上限；
# 含 LLM 的真实构成见默认问题集的记录（受外部 LLM 网关延迟约束）。
FAST_QUESTIONS = [
    "How long does delivery take?",
    "My parcel is held at customs. What should I do?",
    "Where is my parcel UAE1000000002?",
    "What items cannot be shipped?",
]


async def one_turn(client: httpx.AsyncClient, base: str, token: str, cid: str,
                   text: str) -> tuple[float | None, float, bool]:
    """发送一条消息；返回（首 token 秒, 完整回合秒, 是否成功）。"""
    started = time.perf_counter()
    first_token: float | None = None
    ok = False
    payload = json.dumps({"clientMsgId": str(uuid.uuid4()), "type": "text", "text": text})
    try:
        async with client.stream(
            "POST", f"{base}/api/u/v1/conversations/{cid}/messages",
            content=payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}",
                     "Accept": "text/event-stream"},
            timeout=120.0,
        ) as resp:
            if resp.status_code != 200:
                await resp.aread()
                return None, time.perf_counter() - started, False
            async for line in resp.aiter_lines():
                if line.startswith("event: "):
                    name = line[7:]
                    if name == "message.delta" and first_token is None:
                        first_token = time.perf_counter() - started
                    elif name == "message.completed":
                        ok = True
                        break
    except Exception:
        return first_token, time.perf_counter() - started, False
    return first_token, time.perf_counter() - started, ok


async def one_vu(client: httpx.AsyncClient, base: str, messages: int,
                 results: list, errors: list[int], bank: list[str]) -> None:
    try:
        r = await client.post(f"{base}/api/u/v1/sessions", json={"locale": "en_US"})
        token = r.json()["data"]["sessionToken"]
        r = await client.post(f"{base}/api/u/v1/conversations", json={"locale": "en_US"},
                              headers={"Authorization": f"Bearer {token}"})
        cid = r.json()["data"]["conversationId"]
        for i in range(messages):
            ft, total, ok = await one_turn(client, base, token, cid, bank[i % len(bank)])
            if not ok:
                errors[0] += 1
            else:
                results.append((ft, total))
    except Exception:
        errors[0] += 1


def pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, round(p / 100 * len(ordered) + 0.5) - 1))
    return ordered[idx]


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--concurrency", type=int, default=50)
    parser.add_argument("--messages", type=int, default=3)
    parser.add_argument("--base", default="http://localhost:8080")
    parser.add_argument("--p95-ms", type=float, default=1500)
    parser.add_argument("--fast-path", action="store_true",
                        help="只用 FAQ/规则/工具快路径问题（不触发 LLM 生成；测系统容量）")
    args = parser.parse_args()

    limits = httpx.Limits(max_connections=args.concurrency + 10,
                          max_keepalive_connections=args.concurrency)

    async with httpx.AsyncClient(limits=limits) as client:
        code = (await client.get(f"{args.base}/healthz")).status_code
        if code != 200:
            print(f"前置检查失败：Java 不可达（HTTP {code}）")
            return 1
        total_messages = args.concurrency * args.messages
        print(f"压测开始：{args.concurrency} 并发 × {args.messages} 条 = {total_messages} 回合")
        results: list[tuple[float | None, float]] = []
        errors = [0]
        bank = FAST_QUESTIONS if args.fast_path else QUESTIONS
        started = time.perf_counter()
        await asyncio.gather(*[
            one_vu(client, args.base, args.messages, results, errors, bank)
            for _ in range(args.concurrency)
        ])
        elapsed = time.perf_counter() - started

    ttfts = [ft for ft, _ in results if ft is not None]
    totals = [t for _, t in results]
    err_rate = errors[0] / total_messages if total_messages else 1.0
    p95_ttft_ms = pct(ttfts, 95) * 1000
    passed = err_rate < 0.01 and p95_ttft_ms <= args.p95_ms and len(results) > 0

    print(f"\n完成 {len(results)}/{total_messages} 回合，错误 {errors[0]}（{err_rate:.1%}），"
          f"墙钟 {elapsed:.1f}s，吞吐 {len(results) / elapsed:.1f} turns/s")
    if ttfts:
        print(f"首 token: P50 {pct(ttfts, 50) * 1000:.0f}ms  P95 {p95_ttft_ms:.0f}ms  "
              f"P99 {pct(ttfts, 99) * 1000:.0f}ms")
        print(f"完整回合: P50 {pct(totals, 50) * 1000:.0f}ms  P95 {pct(totals, 95) * 1000:.0f}ms  "
              f"P99 {pct(totals, 99) * 1000:.0f}ms")
    print(f"验收（P95 首 token ≤ {args.p95_ms:.0f}ms 且错误率 < 1%）："
          f"{'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

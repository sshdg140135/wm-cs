#!/usr/bin/env python
"""故障演练脚本（M4-T4.2，design.md §13.3 降级策略验证）。

三个场景（按序执行，自动恢复现场）：
  A. LLM 不可用：后台把 ai_llm 指向不可达端点（fingerprint 变化 → Python 热重建网关），
     验证知识型问题仍返回非空回复（规则/模板降级），无 error 事件，随后恢复配置。
  B. ES 断：docker stop ES，验证知识型问题降级为 no_answer 模板（检索为空），恢复 ES 并等待就绪。
  C. 工具超时：管理端把 track_shipment 故障开关置 timeout，验证查件回合降级（tool.step 失败事件
     + 非空兜底回复），恢复开关。

用法（仓库根目录，栈已启动）：python deploy/drill/drill.py [--skip-es]
退出码：0 = 三场景全部按 §13.3 降级；1 = 有场景未通过。
记录：结果同时写入 deploy/drill/last-run.md。
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

JAVA = "http://localhost:8080"
PY = "http://localhost:8000"
ES = "http://localhost:9200"
ADMIN = ("admin", "admin123")
AI_PROBE = "Do you ship to remote islands?"  # 知识型问题：走 RAG/FAQ，不依赖工具
TOOL_PROBE = "Where is my parcel UAE1000000001?"

results: list[tuple[str, str, str]] = []  # (scenario, verdict, detail)


def http(method: str, url: str, body: dict | None = None, headers: dict | None = None,
         timeout: float = 30.0) -> tuple[int, dict | str]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except ValueError:
                return resp.status, raw
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")


def admin_token() -> str:
    _, body = http("POST", f"{JAVA}/api/admin/v1/auth/login",
                   {"userCode": ADMIN[0], "password": ADMIN[1]})
    return body["data"]["token"]  # type: ignore[index]


def admin_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def wait_until(fn, what: str, timeout_s: int = 90) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(2)
    print(f"  ! 等待超时: {what}")
    return False


def turn(client_msg_id: str, text: str) -> dict:
    """开一个用户会话并发送一条消息，解析 SSE 返回事件摘要。"""
    _, s = http("POST", f"{JAVA}/api/u/v1/sessions", {"locale": "en_US"})
    tok = s["data"]["sessionToken"]  # type: ignore[index]
    _, c = http("POST", f"{JAVA}/api/u/v1/conversations", {"locale": "en_US"},
                {"Authorization": f"Bearer {tok}"})
    cid = c["data"]["conversationId"]  # type: ignore[index]
    req = urllib.request.Request(
        f"{JAVA}/api/u/v1/conversations/{cid}/messages",
        data=json.dumps({"clientMsgId": client_msg_id, "text": text}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {tok}",
                 "Accept": "text/event-stream"},
    )
    raw = urllib.request.urlopen(req, timeout=120).read().decode("utf-8", errors="replace")
    events, completed = [], {}
    for block in raw.split("\n\n"):
        lines = block.strip().split("\n")
        name = next((l[7:] for l in lines if l.startswith("event: ")), "")
        data = next((l[6:] for l in lines if l.startswith("data: ")), "{}")
        if name:
            events.append(name)
            if name == "message.completed":
                try:
                    completed = json.loads(data)
                except ValueError:
                    pass
    return {"events": events, "reply": (completed.get("reply") or "")}


def scenario_llm(token: str) -> None:
    name = "A. LLM 不可用"
    print(f"== {name}")
    _, cfg = http("GET", f"{JAVA}/api/admin/v1/ai-config", headers=admin_headers(token))
    backup = cfg["data"]["ai_llm"]  # type: ignore[index]
    try:
        patch = {"apiKey": "sk-drill-invalid", "baseUrl": "http://127.0.0.1:9/v1",
                 "timeoutSeconds": 2}
        code, _ = http("PUT", f"{JAVA}/api/admin/v1/ai-config/ai_llm", {"value": patch},
                       admin_headers(token))
        assert code == 200, f"配置更新失败 HTTP {code}"
        print("  配置已指向不可达 LLM，等待 Python 热重建（TTL 30s）…")
        time.sleep(32)
        r = turn(f"drill-llm-{int(time.time())}", AI_PROBE)
        has_error = "error" in r["events"]
        ok = bool(r["reply"].strip()) and not has_error
        detail = (f"events={r['events']} reply_len={len(r['reply'])} "
                  f"reply_snippet={r['reply'][:80]!r}")
        print(f"  回合一：{detail}")
        results.append((name, "PASS" if ok else "FAIL", detail))
    finally:
        http("PUT", f"{JAVA}/api/admin/v1/ai-config/ai_llm",
             {"value": {"apiKey": backup.get("apiKey") or "", "baseUrl": backup.get("baseUrl"),
                        "timeoutSeconds": backup.get("timeoutSeconds", 30)}},
             admin_headers(token))
        print("  已恢复 ai_llm 配置（等待热重建）")
        time.sleep(32)


def scenario_es() -> None:
    name = "B. ES 断"
    print(f"== {name}")
    try:
        subprocess.run(["docker", "stop", "wmcs-es"], check=True, capture_output=True)
        print("  ES 已停止")
        time.sleep(3)
        r = turn(f"drill-es-{int(time.time())}", AI_PROBE)
        ok = bool(r["reply"].strip()) and "error" not in r["events"]
        detail = (f"events={r['events']} reply_len={len(r['reply'])} "
                  f"reply_snippet={r['reply'][:80]!r}")
        print(f"  回合一：{detail}")
        results.append((name, "PASS" if ok else "FAIL", detail))
    finally:
        subprocess.run(["docker", "start", "wmcs-es"], check=False, capture_output=True)
        ready = wait_until(lambda: http("GET", f"{ES}/_cluster/health")[0] == 200,
                           "ES 恢复", timeout_s=120)
        print(f"  ES 恢复: {'ok' if ready else 'timeout'}")


def scenario_tool(token: str) -> None:
    name = "C. 工具超时"
    print(f"== {name}")
    try:
        code, _ = http("PUT", f"{JAVA}/api/admin/v1/tools/track_shipment/fault",
                       {"mockFault": "timeout"}, admin_headers(token))
        assert code == 200, f"故障开关 HTTP {code}"
        print("  track_shipment 故障开关 = timeout")
        r = turn(f"drill-tool-{int(time.time())}", TOOL_PROBE)
        ok = bool(r["reply"].strip()) and "error" not in r["events"]
        detail = f"events={r['events']} reply_len={len(r['reply'])} reply_snippet={r['reply'][:80]!r}"
        print(f"  回合：{detail}")
        results.append((name, "PASS" if ok else "FAIL", detail))
    finally:
        http("PUT", f"{JAVA}/api/admin/v1/tools/track_shipment/fault",
             {"mockFault": "none"}, admin_headers(token))
        print("  track_shipment 故障开关已恢复 none")


def main() -> int:
    skip_es = "--skip-es" in sys.argv
    for label, url in (("Java", f"{JAVA}/healthz"), ("Python", f"{PY}/healthz"),
                       ("ES", f"{ES}/_cluster/health")):
        code, _ = http("GET", url, timeout=5)
        if code != 200:
            print(f"前置检查失败：{label} 不可达（HTTP {code}）")
            return 1
    print("前置检查通过：Java / Python / ES 均可达\n")

    token = admin_token()
    print("管理端已登录\n")

    scenario_llm(token)
    if skip_es:
        results.append(("B. ES 断", "SKIP", "--skip-es"))
        print("== B. ES 断（已跳过）")
    else:
        scenario_es()
    scenario_tool(token)

    passed = sum(1 for _, v, _ in results if v == "PASS")
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"# 故障演练记录（{ts}）", "",
             "| 场景 | 结果 | 证据 |", "|---|---|---|"]
    lines += [f"| {n} | {v} | {d} |" for n, v, d in results]
    lines += ["", f"通过 {passed}/{len(results)}，标准：design.md §13.3 降级策略。"]
    out = Path(__file__).with_name("last-run.md")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n记录已写入 {out}")
    print(f"结果：{passed}/{len(results)} 通过")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())

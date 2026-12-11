"""结构感知切分（M1-T1.8）：按章节切分，超长再按词滑窗，chunk 512-800 tokens、overlap 80。

规则（design.md §7.2 摄取管道第 3 步）：
- 优先按标题层级切（每个 Section 一个起始块），chunk 带上「祖先标题路径」做检索上下文；
- 超长按空白分词滑窗；表格整块保留，超大表按行切且每块重复表头；
- token 估算：拉丁/阿语按词数，CJK 按字符数（近似值，仅用于预算控制）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ingest.parsers import Section

MAX_TOKENS_DEFAULT = 600
OVERLAP_DEFAULT = 80

_CJK = re.compile(r"[㐀-鿿぀-ヿ가-힯]")


@dataclass
class Chunk:
    section_path: str
    text: str
    token_estimate: int = 0
    # 表格整块标记：检索时可整块注入
    is_table: bool = False


def estimate_tokens(text: str) -> int:
    """粗略 token 数：CJK 每字 1 token，其余按空白分词计数。"""
    cjk = len(_CJK.findall(text))
    remainder = _CJK.sub(" ", text)
    return cjk + len(remainder.split())


def _is_table(text: str) -> bool:
    lines = [line for line in text.strip().split("\n") if line.strip()]
    return bool(lines) and all(line.strip().startswith("|") for line in lines)


def _with_prelude(section: Section, body: str) -> str:
    # 嵌套章节带上祖先路径；顶层章节 path == heading，不重复
    if section.path and section.path != section.heading:
        return f"{section.path}\n{body}"
    return body


def _split_words(body: str, budget: int, overlap: int) -> list[str]:
    words = body.split()
    if not words or budget <= 0:
        return [body]
    step = max(1, budget - overlap)
    out: list[str] = []
    start = 0
    while start < len(words):
        out.append(" ".join(words[start : start + budget]))
        if start + budget >= len(words):
            break
        start += step
    return out


def _split_table(body: str, budget: int) -> list[str]:
    lines = [line for line in body.strip().split("\n") if line.strip()]
    if len(lines) <= 2:
        return [body]
    header, rest = lines[:2], lines[2:]
    out: list[str] = []
    current = list(header)
    for row in rest:
        if estimate_tokens("\n".join([*current, row])) > budget and len(current) > 2:
            out.append("\n".join(current))
            current = [*header, row]
        else:
            current.append(row)
    if len(current) > 2:
        out.append("\n".join(current))
    return out or [body]


def split_sections(
    sections: list[Section],
    max_tokens: int = MAX_TOKENS_DEFAULT,
    overlap: int = OVERLAP_DEFAULT,
) -> list[Chunk]:
    """把解析出的章节列表切成带上下文的 chunk 序列。"""
    chunks: list[Chunk] = []
    for section in sections:
        body = section.text.strip()
        if not body:
            continue
        prelude = _with_prelude(section, body)
        if estimate_tokens(prelude) <= max_tokens:
            chunks.append(Chunk(section.path, prelude, estimate_tokens(prelude), _is_table(body)))
            continue

        if _is_table(body):
            for piece in _split_table(body, max_tokens):
                text = _with_prelude(section, piece)
                chunks.append(Chunk(section.path, text, estimate_tokens(text), True))
            continue

        prefix = _with_prelude(section, "")
        budget = max(1, max_tokens - estimate_tokens(prefix))
        for piece in _split_words(body, budget, overlap):
            text = _with_prelude(section, piece)
            chunks.append(Chunk(section.path, text, estimate_tokens(text)))
    return chunks

"""文档解析（M1-T1.7）：Markdown / HTML / PDF / DOCX → 结构化文本（标题层级 + 章节路径）。

统一输出 :class:`ParsedDoc`：标题 + 有序的 :class:`Section` 列表（level / heading / path / text）。
path 为祖先标题用 `` > `` 连接的路径，供切分与引用定位（design.md §7.2 摄取管道第 1 步）。
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path


@dataclass
class Section:
    level: int
    heading: str
    path: str
    text: str


@dataclass
class ParsedDoc:
    title: str
    sections: list[Section] = field(default_factory=list)


_MD_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def parse_markdown(content: str, title: str | None = None) -> ParsedDoc:
    """按 Markdown 标题（#..######）切分章节；无标题时整篇归入文档标题一节。"""
    lines = content.replace("\r\n", "\n").split("\n")
    sections: list[Section] = []
    stack: list[tuple[int, str]] = []  # (level, heading)
    current_heading: str | None = None
    current_level = 1
    buffer: list[str] = []

    def flush() -> None:
        nonlocal buffer
        text = "\n".join(buffer).strip()
        if current_heading is not None and text:
            path = " > ".join(h for _, h in stack) or current_heading
            sections.append(Section(current_level, current_heading, path, text))
        buffer = []

    doc_title = title
    for line in lines:
        m = _MD_HEADING.match(line)
        if m:
            flush()
            level = len(m.group(1))
            heading = m.group(2).strip()
            if doc_title is None and level == 1:
                doc_title = heading
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, heading))
            current_heading = heading
            current_level = level
        else:
            buffer.append(line)
    flush()

    if not sections:
        body = content.strip()
        doc_title = doc_title or title or "Untitled"
        if body:
            sections.append(Section(1, doc_title, doc_title, body))
        return ParsedDoc(title=doc_title, sections=sections)

    # 有标题但没有任何正文时，至少保留标题本身作为一节
    return ParsedDoc(title=doc_title or sections[0].heading, sections=sections)


class _HtmlOutlineParser(HTMLParser):
    """把 HTML 转成 (level, heading, block_text) 序列；表格保留为管道表，列表保留为行项。"""

    _HEADING_TAGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}  # noqa: RUF012 - 类级只读常量
    _SKIP_TAGS = {"script", "style", "noscript", "template"}  # noqa: RUF012

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.blocks: list[tuple[int, str, str]] = []  # (level, heading, text)
        self._skip_depth = 0
        self._in_title = False
        self._heading_level = 0
        self._heading_text: list[str] = []
        self._body: list[str] = []
        self._current_heading: str | None = None
        self._current_level = 1
        self._list_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if tag == "title":
            self._in_title = True
        elif tag in self._HEADING_TAGS:
            self._flush_block()
            self._heading_level = self._HEADING_TAGS[tag]
            self._heading_text = []
        elif tag == "tr":
            self._body.append("\n")
        elif tag in ("td", "th"):
            if self._body and not self._body[-1].endswith("\n"):
                self._body.append(" | ")
            else:
                self._body.append("| ")
        elif tag in ("ul", "ol"):
            self._list_depth += 1
        elif tag == "li":
            self._body.append("\n" + "  " * self._list_depth + "- ")
        elif tag in ("p", "div", "br", "table"):
            self._body.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if tag == "title":
            self._in_title = False
        elif tag in self._HEADING_TAGS and self._heading_level:
            self._flush_block()
            heading = "".join(self._heading_text).strip()
            self._heading_level = 0
            self._heading_text = []
            if heading:
                self._current_heading = heading
                self._current_level = self._HEADING_TAGS[tag]
        elif tag in ("ul", "ol"):
            self._list_depth = max(0, self._list_depth - 1)
        elif tag in ("p", "div", "tr", "table"):
            self._body.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_title:
            self.title += data.strip()
        elif self._heading_level:
            self._heading_text.append(data)
        elif self._current_heading is not None:
            self._body.append(data)

    def _flush_block(self) -> None:
        text = "\n".join(line.strip() for line in "".join(self._body).split("\n") if line.strip())
        if self._current_heading is not None and text:
            self.blocks.append((self._current_level, self._current_heading, text))
            self._current_heading = None
        self._body = []


def parse_html(content: str) -> ParsedDoc:
    """HTML → 标题层级（h1..h6）；跳过 script/style；表格/列表保留结构。"""
    p = _HtmlOutlineParser()
    p.feed(content)
    p.close()
    p._flush_block()

    stack: list[tuple[int, str]] = []
    sections: list[Section] = []
    for level, heading, text in p.blocks:
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, heading))
        path = " > ".join(h for _, h in stack)
        sections.append(Section(level, heading, path, text))

    title = sections[0].heading if sections else (p.title or "Untitled")
    return ParsedDoc(title=title, sections=sections)


def parse_pdf(content: bytes, filename: str) -> ParsedDoc:
    """PDF → 按页抽取文本；PDF 无标题结构时整篇一页一节，标题取文件名。"""
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    pages: list[str] = []
    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(text)
    title = Path(filename).stem
    body = "\n\n".join(pages).strip()
    sections = [Section(1, title, title, body)] if body else []
    return ParsedDoc(title=title, sections=sections)


def parse_docx(content: bytes, filename: str) -> ParsedDoc:
    """DOCX → Heading 1..N 样式转标题层级；普通段落归入当前章节。"""
    import docx

    d = docx.Document(io.BytesIO(content))
    stack: list[tuple[int, str]] = []
    sections: list[Section] = []
    title: str | None = None

    current_heading: str | None = None
    current_level = 1
    buffer: list[str] = []

    def flush() -> None:
        nonlocal buffer
        text = "\n".join(buffer).strip()
        if current_heading is not None and text:
            path = " > ".join(h for _, h in stack) or current_heading
            sections.append(Section(current_level, current_heading, path, text))
        buffer = []

    for para in d.paragraphs:
        style = (para.style.name or "") if para.style else ""
        m = re.match(r"Heading (\d+)", style)
        text = para.text.strip()
        if m:
            flush()
            level = int(m.group(1))
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, text))
            current_heading = text
            current_level = level
            if title is None:
                title = text
        elif text:
            buffer.append(text)
    flush()

    title = title or Path(filename).stem
    if not sections and buffer:
        sections = [Section(1, title, title, "\n".join(buffer))]
    return ParsedDoc(title=title, sections=sections)


_PARSERS = {
    ".md": lambda raw, name: parse_markdown(raw.decode("utf-8"), title=Path(name).stem),
    ".markdown": lambda raw, name: parse_markdown(raw.decode("utf-8"), title=Path(name).stem),
    ".html": lambda raw, name: parse_html(raw.decode("utf-8")),
    ".htm": lambda raw, name: parse_html(raw.decode("utf-8")),
    ".pdf": parse_pdf,
    ".docx": parse_docx,
}


def parse_document(content: bytes, filename: str) -> ParsedDoc:
    """按扩展名分发到具体解析器（管理端“导入”入口用，T1.12）。"""
    suffix = Path(filename).suffix.lower()
    parser = _PARSERS.get(suffix)
    if parser is None:
        raise ValueError(f"unsupported document type: {suffix}")
    return parser(content, filename)

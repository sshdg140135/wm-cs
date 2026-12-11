"""T1.8 验收：结构感知切分边界正确（512-800 tokens 目标、overlap 80）。"""

from app.ingest.chunker import Chunk, split_sections
from app.ingest.parsers import ParsedDoc, Section


def _ascii_words(n: int, start: int = 0) -> str:
    return " ".join(f"word{i}" for i in range(start, start + n))


def test_short_section_becomes_single_chunk() -> None:
    sections = [Section(level=1, heading="Intro", path="Intro", text="short text here")]
    chunks = split_sections(sections)
    assert len(chunks) == 1
    assert chunks[0].section_path == "Intro"
    assert chunks[0].text == "short text here"


def test_long_section_is_split_with_overlap_and_path() -> None:
    body = _ascii_words(1200)
    sections = [Section(level=2, heading="Big", path="Doc > Big", text=body)]
    chunks = split_sections(sections, max_tokens=600, overlap=80)
    assert len(chunks) >= 2
    for c in chunks:
        assert c.section_path == "Doc > Big"
        assert c.token_estimate <= 600
    # 重叠：后一个 chunk 的开头应能在前一个 chunk 里找到尾部词
    first_tail = chunks[0].text.split()[-1]
    assert first_tail in chunks[1].text.split()


def test_tables_kept_whole_within_token_limit() -> None:
    table = "| Item | Allowed |\n|---|---|\n| Battery | No |\n| Charger | Yes |"
    sections = [Section(level=2, heading="Table", path="Table", text=table)]
    chunks = split_sections(sections, max_tokens=600, overlap=80)
    assert len(chunks) == 1
    assert chunks[0].text == table


def test_oversized_table_splits_by_rows_not_characters() -> None:
    rows = "\n".join(f"| item{i} | {'x' * 30} |" for i in range(300))
    table = "| Item | Desc |\n|---|---|\n" + rows
    sections = [Section(level=2, heading="BigTable", path="BigTable", text=table)]
    chunks = split_sections(sections, max_tokens=200, overlap=20)
    assert len(chunks) > 1
    # 每一块都以表头开头，保证行自解释
    for c in chunks:
        assert c.text.startswith("| Item | Desc |")


def test_chunk_carries_heading_prelude() -> None:
    sections = [
        Section(level=1, heading="Root", path="Root", text="root intro. " * 100),
        Section(level=2, heading="Child", path="Root > Child", text="child body"),
    ]
    chunks = split_sections(sections, max_tokens=600, overlap=80)
    child_chunk = next(c for c in chunks if c.section_path == "Root > Child")
    # 子章节块带上父级标题路径，提升检索时的上下文
    assert child_chunk.text.startswith("Root > Child")


def test_chunk_estimates_tokens_for_cjk_and_latin() -> None:
    latin = Chunk(section_path="p", text=_ascii_words(10), token_estimate=0)
    assert latin.token_estimate == 0  # 构造时传 0，split 时计算
    sections = [Section(level=1, heading="h", path="h", text="跨境物流清关指南" * 50)]
    chunks = split_sections(sections)
    assert all(c.token_estimate > 0 for c in chunks)


def test_empty_document_yields_no_chunks() -> None:
    doc = ParsedDoc(title="Empty", sections=[])
    assert split_sections(doc.sections) == []
